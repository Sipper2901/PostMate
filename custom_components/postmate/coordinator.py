"""PostMate i Home Assistant: samler pakker, affald og aftaler og sender beskeder."""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import quote, urlencode

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import carriers, mates, sources, waste
from .book import Book, BookError, barcode
from .const import DOMAIN, OUT, PANEL_URL, SIGNAL, STORAGE_KEY, STORAGE_VERSION
from .message import carrier_of, read_mail

_LOGGER = logging.getLogger(__name__)
AHEAD = 45  # dage, der ses frem efter den næste tømning
GAP = 2  # sekunder mellem to opslag, så fragtfirmaerne ikke bliver spurgt for hurtigt
NIGHT = range(6)  # timer, hvor der ikke bliver spurgt
SAY = {
    "waste": ("Stil ud i aften: {what}", "Put out tonight: {what}"),
    "waste_text": ("Den bliver tømt i morgen.", "It is collected tomorrow."),
    "out": ("Stillet ud", "Put out"),
    "at_pickup_point": ("{name} er klar til afhentning", "{name} is ready to collect"),
    "out_for_delivery": ("{name} kommer i dag", "{name} arrives today"),
    "delivered": ("{name} er leveret", "{name} has been delivered"),
    "problem": ("Der er et problem med {name}", "There is a problem with {name}"),
    "returning": ("{name} er på vej retur", "{name} is being returned"),
    "parcel": ("Din pakke", "Your parcel"),
    "morning": ("I dag", "Today"),
    "collected": ("Tømmes i dag: {what}", "Collected today: {what}"),
    "filament": ("Det er filament", "It's filament"),
    "bottle": ("Det er en flaske", "It's a bottle"),
    "new": ("Det er en ny ting", "It's a new thing"),
    "nothing": ("Der er ikke noget i kalenderen.", "There is nothing in the calendar."),
}

# En leveret pakke kan være noget til en af de andre apps
UNPACK = {"printmate": "filament", "barmate": "bottle", "fixmate": "new"}
LEVELS = {"now": 0, "today": 1, "running": 2, "info": 3}

type PostMateEntry = ConfigEntry[PostMate]


class PostMate:
    def __init__(self, hass: HomeAssistant, entry: PostMateEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.book = Book()
        self.seen: Book | None = None  # en backup, der er set, men ikke valgt endnu
        self.store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._events: dict[str, list[dict[str, Any]]] = {}  # kalender -> aftaler
        self._late: set[str] = set()  # kalendere, der ikke svarede sidst
        self._track17: list[dict[str, Any]] = []
        self._rain: str | None = None
        self._followed: dict[str, dict[str, Any]] = {}  # stregkode -> svar fra fragtfirmaet
        self._due: dict[str, datetime] = {}  # hvornår en pakke skal slås op igen
        self._pause: dict[str, tuple[datetime, int]] = {}  # firma -> (til, timer)
        self._following = asyncio.Lock()
        self._mailing = asyncio.Lock()
        self._bins_due = dt_util.utcnow()
        self._shift = timedelta(seconds=random.randrange(600))  # ikke alle hjem på én gang
        self._bins_late = False
        self._http: Any = None
        self._soon: CALLBACK_TYPE | None = None

    async def load(self) -> None:
        self.book = Book(await self.store.async_load())
        self.entry.async_on_unload(
            self.hass.bus.async_listen("state_changed", self._moved, event_filter=self._ours)
        )
        self.entry.async_on_unload(async_track_time_change(self.hass, self._minute, second=0))
        self.entry.async_on_unload(
            self.hass.bus.async_listen("mobile_app_notification_action", self._pressed)
        )
        self.entry.async_on_unload(self.hass.bus.async_listen("imap_content", self._mail))
        for signal in (mates.APPS, mates.NEWS):
            self.entry.async_on_unload(async_dispatcher_connect(self.hass, signal, self._mates))
        self.entry.async_on_unload(self._forget_mates)
        # Kalendere kan være langsomme og må ikke forsinke starten
        self.entry.async_create_background_task(self.hass, self._start(), "postmate fetch")

    async def _start(self) -> None:
        await self.fetch()
        await self.follow()

    @property
    def http(self) -> Any:
        """Egen forbindelse, for nogle tjenester husker adressen i en cookie."""
        if self._http is None:
            self._http = async_create_clientsession(self.hass)
        return self._http

    @property
    def now(self) -> datetime:
        return dt_util.utcnow()

    @property
    def zone(self):
        return dt_util.get_default_time_zone()

    @property
    def today(self) -> date:
        return self.now.astimezone(self.zone).date()

    def say(self, key: str, **values: Any) -> str:
        danish = (self.hass.config.language or "en").startswith("da")
        return SAY[key][0 if danish else 1].format(**values)

    async def changed(self) -> None:
        """Gem, og fortæl det til skærme og enheder."""
        await self.store.async_save(self.book.dump())
        self.tell()

    @callback
    def tell(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL)
        mates.news(self.hass, DOMAIN)

    # --- de andre Mate-apps ----------------------------------------------------------------

    @callback
    def join(self) -> None:
        self.entry.async_on_unload(
            mates.join(self.hass, DOMAIN, "PostMate", f"/{PANEL_URL}", today=self.for_today)
        )

    @callback
    def _mates(self, domain: str = "") -> None:
        """Noget er nyt i en anden app. Flere nyheder lige efter hinanden bliver til én."""
        if domain == DOMAIN or self._soon:
            return

        @callback
        def send(_now: datetime) -> None:
            self._soon = None
            async_dispatcher_send(self.hass, SIGNAL)

        self._soon = async_call_later(self.hass, 1, send)

    @callback
    def _forget_mates(self) -> None:
        if self._soon:
            self._soon()
            self._soon = None

    def for_today(self) -> list[dict[str, Any]]:
        """Affald og pakker til de andre apps. Koder kommer aldrig med."""
        rows = []
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        for row in self.waste():
            if row["day"] == tomorrow and tomorrow not in self.book.out:
                what = ", ".join(row["what"])
                rows.append({"id": "waste", "icon": "🗑️", "text": self.say("waste", what=what)})
        icons = {"at_pickup_point": "📦", "out_for_delivery": "🚚"}
        for row in self.parcels():
            if icon := icons.get(row["status"]):
                name = row["name"] or row["carrier"] or self.say("parcel")
                text = self.say(row["status"], name=name)
                rows.append({"id": row["id"], "icon": icon, "text": text})
        return [{**row, "level": "today", "url": f"/{PANEL_URL}"} for row in rows]

    def overview(self) -> list[dict[str, Any]]:
        """Det, de andre apps har til i dag, med det vigtigste først."""
        if not self.book.settings["overview"]:
            return []
        rows = []
        for app, found in mates.ask(self.hass, "today", DOMAIN).items():
            for row in found:
                if row.get("text"):
                    keep = ("icon", "text", "note", "when", "url", "entity")
                    level = row.get("level") if row.get("level") in LEVELS else "info"
                    data = {k: row.get(k) or "" for k in keep}
                    rows.append(
                        {**data, "id": f"{app}:{row.get('id')}", "app": app, "level": level}
                    )
        return sorted(rows, key=lambda r: (LEVELS[r["level"]], r["when"] or "9999"))[:30]

    def unpack(self, parcel: Mapping[str, Any]) -> list[dict[str, str]]:
        """Hvor en leveret pakke kan høre til: kun de apps, der er her."""
        here = mates.apps(self.hass, DOMAIN)
        found = []
        for app, kind in UNPACK.items():
            if app in here:
                new = {"new": parcel["name"] or ""}
                if app == "fixmate" and parcel.get("from"):
                    new["shop"] = parcel["from"]
                url = f"{here[app]['url']}?{urlencode(new, quote_via=quote)}"
                found.append({"app": app, "kind": kind, "url": url})
        return found

    async def guests(self) -> bool:
        """Gæsteknappen: MenuMate laver resten. Det tager lidt tid, så der bliver ikke ventet."""
        if not mates.has(self.hass, "menumate", "guests"):
            return False
        job = self.entry.async_create_background_task(
            self.hass, mates.call(self.hass, "menumate", "guests", {}), "postmate guests"
        )
        done, _ = await asyncio.wait({job}, timeout=2)
        return not done or job.result() is not None

    # --- hent ------------------------------------------------------------------------------

    async def fetch(self) -> None:
        """Hent aftaler, tømmedage, 17TRACK og vejr. En, der fejler, stopper ikke de andre."""
        settings = self.book.settings
        wanted = [c["id"] for c in settings["calendars"]]
        wanted += [w for w in settings["waste"] if w.startswith("calendar.")]
        self._events = {k: v for k, v in self._events.items() if k in wanted}
        self._late &= set(wanted)
        for calendar in dict.fromkeys(wanted):
            await self._fetch_calendar(calendar)
        await self._fetch_track17()
        await self._fetch_weather()
        await self._fetch_bins()
        self.tell()

    async def refresh(self) -> None:
        """Efter nye indstillinger skal alt hentes nu, også når det lige har fejlet."""
        self._bins_due, self._bins_late = self.now, False
        await self.fetch()
        await self.check_parcels()

    async def _ask(self, domain: str, service: str, data: dict[str, Any]) -> Any:
        try:
            return await self.hass.services.async_call(
                domain, service, data, blocking=True, return_response=True
            )
        except (HomeAssistantError, ValueError, KeyError) as err:
            _LOGGER.debug("%s.%s svarede ikke: %s", domain, service, type(err).__name__)
        except Exception as err:  # noqa: BLE001 - en andens integration må ikke stoppe skærmen
            _LOGGER.debug("%s.%s fejlede: %s", domain, service, type(err).__name__)
        return None

    async def _fetch_calendar(self, calendar: str) -> None:
        first = dt_util.start_of_local_day()
        answer = await self._ask(
            "calendar",
            "get_events",
            {
                "entity_id": calendar,
                "start_date_time": first.isoformat(),
                "end_date_time": (first + timedelta(days=AHEAD)).isoformat(),
            },
        )
        rows = ((answer or {}).get(calendar) or {}).get("events")
        if isinstance(rows, list):
            self._events[calendar] = rows
            self._late.discard(calendar)
        else:  # behold det, vi havde
            self._late.add(calendar)

    async def _fetch_track17(self) -> None:
        rows: list[dict[str, Any]] = []
        for entry in self.hass.config_entries.async_loaded_entries("seventeentrack"):
            ask = {"config_entry_id": entry.entry_id}
            answer = await self._ask("seventeentrack", "get_packages", ask)
            rows += sources.track17((answer or {}).get("packages"))
        self._track17 = rows

    async def _fetch_weather(self) -> None:
        self._rain = None
        if weather := self.book.settings["weather"]:
            ask = {"entity_id": weather, "type": "hourly"}
            answer = await self._ask("weather", "get_forecasts", ask)
            forecast = ((answer or {}).get(weather) or {}).get("forecast")
            self._rain = sources.rain(forecast, self.now)

    async def _fetch_bins(self) -> None:
        """Kommunens tømmedage to gange i døgnet. Går det galt, bliver de gamle stående."""
        place = self.book.settings["address"]
        if not place:
            self.book.bins, self._bins_late = {}, False
            return
        fresh = self.book.bins.get("id") != place["id"]
        if self.now < self._bins_due and not fresh and not self._bins_late:
            return
        if self._bins_late and self.now < self._bins_due:
            return
        try:
            rows = await waste.collections(
                self.http, place["town"], place["id"], self.today, first=fresh
            )
        except waste.WasteError as err:
            _LOGGER.warning("Tømmedagene kunne ikke hentes: %s", err)
            self._bins_due = self.now + timedelta(hours=1)
            self._bins_late = True
            if fresh:
                self.book.bins = {}
            return
        self._bins_late = False
        self._bins_due = self.now + timedelta(hours=12) + self._shift
        self.book.bins = {"id": place["id"], "days": [[d.isoformat(), n] for d, n in rows]}
        await self.store.async_save(self.book.dump())

    async def find_address(self, raw: dict[str, Any]) -> list[dict[str, str]]:
        words = [str(raw[k]).strip()[:80] for k in ("town", "post", "street", "number")]
        try:
            return await waste.search(self.http, *words)
        except (waste.WasteError, AttributeError, KeyError, TypeError) as err:
            _LOGGER.warning("Adressen kunne ikke slås op: %s", type(err).__name__)
            raise BookError("lookup") from err

    # --- følg pakkerne ---------------------------------------------------------------------

    async def follow(self) -> None:
        """Slå de pakker op, det er tid til. En ad gangen og med luft imellem."""
        if not self.book.settings["track"] or self._following.locked():
            return
        asked = False
        async with self._following:
            for mine in list(self.book.parcels.values()):
                code, key = barcode(mine["number"]), carriers.key_of(mine["carrier"])
                if not code or key is None or mine["status"] == "delivered":
                    continue
                if self.now < self._due.get(code, self.now):
                    continue
                if key in self._pause and self.now < self._pause[key][0]:
                    continue
                if asked:
                    await asyncio.sleep(GAP)
                asked = True
                await self._look_up(code, key)
        if asked:
            await self.check_parcels()
            self.tell()

    async def _look_up(self, code: str, key: str) -> None:
        try:
            row = await carriers.FOLLOW[key](self.http, code, self.zone)
        except carriers.CarrierError as err:
            hours = min(6, self._pause.get(key, (self.now, 0))[1] * 2 or 1)
            self._pause[key] = (self.now + timedelta(hours=hours), hours)
            _LOGGER.debug("%s svarede ikke: %s", key, err)
            return
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            self._pause[key] = (self.now + timedelta(hours=6), 6)
            _LOGGER.warning("%s svarer anderledes end før: %s", key, type(err).__name__)
            return
        self._pause.pop(key, None)
        wait = 120  # minutter, når firmaet ikke kender nummeret endnu
        if row:
            self._followed[code] = row
            wait = 15 if row["status"] == "out_for_delivery" else 40
        self._due[code] = self.now + timedelta(minutes=wait)

    # --- det samlede billede ---------------------------------------------------------------

    def found_parcels(self) -> list[dict[str, Any]]:
        """Pakker på vej til huset fra alle sensorer med det fælles format, og fra 17TRACK."""
        rows: list[dict[str, Any]] = []
        for state in self.hass.states.async_all("sensor"):
            if "parcels" in state.attributes and "outgoing" not in state.entity_id:
                rows += sources.parcels(state.attributes, self.zone)
        mine = {barcode(p["number"]) for p in self.book.parcels.values()}
        self._followed = {k: v for k, v in self._followed.items() if k in mine}
        return sources.merge([*rows, *self._track17, *self._followed.values()])

    def parcels(self) -> list[dict[str, Any]]:
        return self.book.all_parcels(self.found_parcels(), self.today)

    def waste(self) -> list[dict[str, Any]]:
        """[{day, what: [...]}] med den næste tømning først."""
        today, days = self.today, {}
        last = today + timedelta(days=AHEAD)
        for entity in self.book.settings["waste"]:
            if entity.startswith("calendar."):
                for event in self._events.get(entity, []):
                    for row in sources.spread(event, today, last, self.zone):
                        days.setdefault(row["day"], []).append(row["title"])
            elif state := self.hass.states.get(entity):
                for day, name in sources.waste_day(state.state, state.attributes, today):
                    if today <= day <= last:
                        days.setdefault(day.isoformat(), []).append(name)
        for day, name in self.book.bins.get("days", []):
            if today.isoformat() <= day <= last.isoformat():
                days.setdefault(day, []).append(name)
        for day, name in waste.planned(self.book.settings["plans"], today, last):
            days.setdefault(day.isoformat(), []).append(name)
        return [
            {"day": day, "what": list(dict.fromkeys(w for w in what if w))}
            for day, what in sorted(days.items())
            if any(what)  # en aftale uden navn siger ikke noget
        ]

    def events(self) -> list[dict[str, Any]]:
        """Aftaler de næste dage. Affald fra ens egen kalender vises ikke to gange."""
        settings, today = self.book.settings, self.today
        last = today + timedelta(days=settings["days"] - 1)
        emptied = {row["day"] for row in self.waste()}
        rows = []
        for calendar in settings["calendars"]:
            state = self.hass.states.get(calendar["id"])
            for event in self._events.get(calendar["id"], []):
                for row in sources.spread(event, today, last, self.zone):
                    if row["day"] in emptied and sources.is_waste_event(row["title"]):
                        continue
                    name = state.name if state else calendar["id"]
                    rows.append({**row, "calendar": name, "color": calendar["color"]})
        # Den samme aftale kan ligge i flere kalendere
        unique = {(r["day"], r["from"], r["title"].casefold()): r for r in reversed(rows)}
        return sorted(unique.values(), key=lambda r: (r["day"], r["from"], r["title"].casefold()))

    def public(self) -> dict[str, Any]:
        weather = self.hass.states.get(self.book.settings["weather"] or "weather.-")
        parcels = [
            {**p, "unpack": self.unpack(p)}
            if p["status"] == "delivered" and p["id"] not in self.book.placed
            else p
            for p in self.parcels()
        ]
        return {
            "today": self.today.isoformat(),
            "mates": mates.apps(self.hass, DOMAIN),
            "overview": self.overview(),
            "can_guests": mates.has(self.hass, "menumate", "guests"),
            "parcels": parcels,
            "waste": [{**row, "out": row["day"] in self.book.out} for row in self.waste()[:12]],
            "events": self.events(),
            "notes": [{"id": k, **n} for k, n in self.book.notes.items()],
            "weather": weather
            and {
                "state": weather.state,
                "temperature": weather.attributes.get("temperature"),
                "unit": weather.attributes.get("temperature_unit"),
                "rain": self._rain,
            },
            "late": sorted(self._late) + (["bins"] if self._bins_late else []),
            "settings": {k: v for k, v in self.book.settings.items() if k != "ready"},
        }

    def suggest(self) -> dict[str, Any]:
        """Kalendere og sensorer, der ligner affald, og alle andre kalendere."""
        registry = er.async_get(self.hass)
        bins, calendars = [], []
        for state in self.hass.states.async_all(("calendar", "sensor")):
            entry = registry.async_get(state.entity_id)
            platform = entry.platform if entry else ""
            row = {"id": state.entity_id, "name": state.name}
            alike = sources.looks_like_waste(state.entity_id, state.name, platform)
            if state.domain == "calendar":
                calendars.append({**row, "waste": alike})
            elif alike and sources.waste_day(state.state, state.attributes, self.today):
                bins.append(row)
        return {
            "calendars": sorted(calendars, key=lambda r: r["name"].casefold()),
            "waste": sorted(bins, key=lambda r: r["name"].casefold()),
            "towns": sorted(waste.TOWNS),
            "mails": [
                {"id": e.entry_id, "name": e.title}
                for e in self.hass.config_entries.async_entries("imap")
            ],
        }

    def trackers(self) -> list[str]:
        """Fragtfirmaer, hvis integration selv kan følge et nummer."""
        services = self.hass.services.async_services()
        return sorted(d for d, rows in services.items() if "track_parcel" in rows)

    # --- når noget sker --------------------------------------------------------------------

    @callback
    def _ours(self, data: EventStateChangedData) -> bool:
        """Kun pakker, affald og valgte kalendere. Alt andet i huset bliver sprunget over."""
        entity, new, settings = data["entity_id"], data["new_state"], self.book.settings
        if entity.startswith("sensor.") and new and "parcels" in new.attributes:
            return True
        return entity in settings["waste"] or any(entity == c["id"] for c in settings["calendars"])

    async def _moved(self, event: Event[EventStateChangedData]) -> None:
        if event.data["entity_id"].startswith("calendar."):
            await self._fetch_calendar(event.data["entity_id"])
        else:
            await self.check_parcels()
        self.tell()

    async def _minute(self, moment: datetime) -> None:
        local = self.now.astimezone(self.zone)
        if local.minute % 15 == 0:
            await self.fetch()
            await self.check_parcels()
        if local.minute % 5 == 0 and local.hour not in NIGHT:
            # Uden for minuttets gang, så beskeder ikke venter på et fragtfirma
            self.entry.async_create_background_task(self.hass, self.follow(), "postmate follow")
        if local.hour == 0 and local.minute == 0:
            self.book.tidy(self.today)
            await self.changed()
        if local.minute == 0:
            settings = self.book.settings
            if local.hour == settings["waste_hour"]:
                await self.remind_waste()
            if local.hour == settings["morning"]:
                await self.good_morning()

    async def check_parcels(self) -> None:
        rows = self.parcels()
        before = dict(self.book.known), self.book.settings["ready"]
        learned = self.book.learn(self.found_parcels(), self.today)
        for row in self.book.news(rows, self.today):
            if not self.book.settings["parcels"]:
                continue
            name = row["name"] or self.say("parcel")
            text = " · ".join(x for x in (row["carrier"], row["place"]) if x)
            title = self.say(row["status"], name=name)
            phones = self.phones_of(row["who"])
            actions = [
                {"action": "URI", "title": self.say(x["kind"]), "uri": x["url"]}
                for x in (self.unpack(row) if row["status"] == "delivered" else [])
            ]
            tag = f"postmate-{row['id']}"
            await self._push(title, text or "PostMate", tag, actions, phones)
        if learned or (self.book.known, self.book.settings["ready"]) != before:
            await self.store.async_save(self.book.dump())

    def phones_of(self, who: str) -> list[str]:
        """Telefonen hos den, pakken er til. Har ingen fået den, går beskeden til alle."""
        settings = self.book.settings
        own = [p["phone"] for p in settings["people"] if who and p["id"] == who]
        return own or settings["phones"]

    async def _mail(self, event: Event) -> None:
        """En ny mail på en konto, man selv har valgt. Kun mails om pakker bliver læst helt."""
        entry, uid = event.data.get("entry_id"), str(event.data.get("uid") or "")
        account = next((m for m in self.book.settings["mails"] if m["id"] == entry), None)
        if account is None or not uid:
            return
        sender, subject = event.data.get("sender"), event.data.get("subject")
        text = str(event.data.get("text") or "")
        async with self._mailing:
            if self.book.mails.get(entry) == uid:
                return  # den kommer igen, når Home Assistant starter
            self.book.mails[entry] = uid
            if carrier_of(f"{sender} {subject} {text}".replace(".", " ")):
                full = await self._ask("imap", "fetch", {"entry": entry, "uid": uid})
                found = read_mail(sender, subject, (full or {}).get("text") or text)
                if found:
                    try:
                        self.book.from_mail(found, account["who"], self.today)
                    except BookError as err:
                        _LOGGER.warning("En pakke fra en mail kunne ikke gemmes: %s", err)
            await self.changed()
        await self.check_parcels()
        await self.follow()

    async def remind_waste(self) -> None:
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        for row in self.waste():
            if row["day"] == tomorrow and tomorrow not in self.book.out:
                title = self.say("waste", what=", ".join(row["what"]))
                actions = [{"action": OUT + tomorrow, "title": self.say("out")}]
                await self._push(title, self.say("waste_text"), "postmate-waste", actions)

    async def good_morning(self) -> None:
        for phone in dict.fromkeys(self.book.settings["phones"]):
            await self._good_morning(phone)

    async def _good_morning(self, phone: str) -> None:
        """Dagens overblik med ens egne pakker. Koder til pakker kommer aldrig med."""
        today, rows = self.today.isoformat(), []
        for row in self.waste():
            if row["day"] == today:
                rows.append("🗑️ " + self.say("collected", what=", ".join(row["what"])))
        for row in self.events():
            if row["day"] == today:
                rows.append(f"📅 {row['from']} {row['title']}".replace("  ", " "))
        parcels = [p for p in self.parcels() if phone in self.phones_of(p["who"])]
        for status, icon in (("out_for_delivery", "🚚"), ("at_pickup_point", "📦")):
            for row in parcels:
                if row["status"] == status:
                    name = row["name"] or row["carrier"] or self.say("parcel")
                    rows.append(f"{icon} {self.say(status, name=name)}")
        for row in self.overview():
            if row["level"] != "running":
                note = f" ({row['note']})" if row["note"] else ""
                rows.append(f"{row['icon']} {row['text']}{note}".strip())
        text = "\n".join(rows[:15]) or self.say("nothing")
        await self._push(self.say("morning"), text, "postmate-morning", phones=[phone])

    async def _pressed(self, event: Event) -> None:
        action = str(event.data.get("action") or "")
        day = action.removeprefix(OUT)
        if day == action:
            return
        try:
            self.book.put_out(day)
        except BookError:
            return
        await self.changed()

    async def add_parcel(self, raw: dict[str, Any], follow: str) -> dict[str, Any]:
        """Gem pakken, og bed fragtfirmaets integration følge den, hvis den kan."""
        if follow and (follow not in self.trackers() or not raw.get("number")):
            raise BookError("follow")
        key, refused = self.book.save_parcel(raw, self.today), False
        if follow:
            try:
                await self.hass.services.async_call(
                    follow, "track_parcel", {"tracking_code": raw["number"]}, blocking=True
                )
            except Exception as err:  # noqa: BLE001 - pakken er gemt, også når firmaet siger nej
                _LOGGER.debug("%s ville ikke følge pakken: %s", follow, type(err).__name__)
                refused = True
        self._due.pop(barcode(raw.get("number")), None)
        await self.changed()
        self.entry.async_create_background_task(self.hass, self.follow(), "postmate follow")
        return {"id": key, "refused": refused}

    async def use_import(self, replace: bool) -> None:
        """Hent den backup, der lige er set."""
        if self.seen is None:
            raise BookError("gone")
        if replace:
            self.book = self.seen
        else:
            self.book.add_missing(self.seen)
        self.seen = None
        await self.changed()
        await self.refresh()

    # --- beskeder --------------------------------------------------------------------------

    async def test(self) -> int:
        return await self._push("PostMate", "📬 ✓", "postmate-test")

    async def _push(
        self,
        title: str,
        message: str,
        tag: str,
        actions: list[dict[str, str]] | None = None,
        phones: list[str] | None = None,
    ) -> int:
        """Send til de valgte telefoner. Svarer med, hvor mange der fik den."""
        data: dict[str, Any] = {"tag": tag, "url": "/postmate", "clickAction": "/postmate"}
        if actions:
            data["actions"] = actions
        sent = 0
        for phone in dict.fromkeys(self.book.settings["phones"] if phones is None else phones):
            if not self.hass.services.has_service("notify", phone):
                continue
            try:
                await self.hass.services.async_call(
                    "notify", phone, {"title": title, "message": message, "data": data}, True
                )
                sent += 1
            except HomeAssistantError as err:
                _LOGGER.warning("Beskeden til %s kunne ikke sendes: %s", phone, err)
        return sent
