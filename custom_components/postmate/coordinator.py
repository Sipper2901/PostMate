"""PostMate i Home Assistant: samler pakker, affald og aftaler og sender beskeder."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import sources
from .book import Book, BookError
from .const import OUT, SIGNAL, STORAGE_KEY, STORAGE_VERSION

_LOGGER = logging.getLogger(__name__)
AHEAD = 45  # dage, der ses frem efter den næste tømning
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
    "nothing": ("Der er ikke noget i kalenderen.", "There is nothing in the calendar."),
}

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

    async def load(self) -> None:
        self.book = Book(await self.store.async_load())
        self.entry.async_on_unload(
            self.hass.bus.async_listen("state_changed", self._moved, event_filter=self._ours)
        )
        self.entry.async_on_unload(async_track_time_change(self.hass, self._minute, second=0))
        self.entry.async_on_unload(
            self.hass.bus.async_listen("mobile_app_notification_action", self._pressed)
        )
        # Kalendere kan være langsomme og må ikke forsinke starten
        self.entry.async_create_background_task(self.hass, self.fetch(), "postmate fetch")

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
        self.tell()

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

    # --- det samlede billede ---------------------------------------------------------------

    def found_parcels(self) -> list[dict[str, Any]]:
        """Pakker på vej til huset fra alle sensorer med det fælles format, og fra 17TRACK."""
        rows: list[dict[str, Any]] = []
        for state in self.hass.states.async_all("sensor"):
            if "parcels" in state.attributes and "outgoing" not in state.entity_id:
                rows += sources.parcels(state.attributes, self.zone)
        return sources.merge([*rows, *self._track17])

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
        return [
            {"day": day, "what": list(dict.fromkeys(w for w in what if w))}
            for day, what in sorted(days.items())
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
        return {
            "today": self.today.isoformat(),
            "parcels": self.parcels(),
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
            "late": sorted(self._late),
            "settings": {k: v for k, v in self.book.settings.items() if k != "ready"},
        }

    def suggest(self) -> dict[str, list[dict[str, str]]]:
        """Kalendere og sensorer, der ligner affald, og alle andre kalendere."""
        registry = er.async_get(self.hass)
        waste, calendars = [], []
        for state in self.hass.states.async_all(("calendar", "sensor")):
            entry = registry.async_get(state.entity_id)
            platform = entry.platform if entry else ""
            row = {"id": state.entity_id, "name": state.name}
            alike = sources.looks_like_waste(state.entity_id, state.name, platform)
            if state.domain == "calendar":
                calendars.append({**row, "waste": alike})
            elif alike and sources.waste_day(state.state, state.attributes, self.today):
                waste.append(row)
        return {
            "calendars": sorted(calendars, key=lambda r: r["name"].casefold()),
            "waste": sorted(waste, key=lambda r: r["name"].casefold()),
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
            await self._push(title, text or "PostMate", f"postmate-{row['id']}")
        if learned or (self.book.known, self.book.settings["ready"]) != before:
            await self.store.async_save(self.book.dump())

    async def remind_waste(self) -> None:
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        for row in self.waste():
            if row["day"] == tomorrow and tomorrow not in self.book.out:
                title = self.say("waste", what=", ".join(row["what"]))
                actions = [{"action": OUT + tomorrow, "title": self.say("out")}]
                await self._push(title, self.say("waste_text"), "postmate-waste", actions)

    async def good_morning(self) -> None:
        """Dagens overblik på telefonen. Koder til pakker kommer aldrig med."""
        today, rows = self.today.isoformat(), []
        for row in self.waste():
            if row["day"] == today:
                rows.append("🗑️ " + self.say("collected", what=", ".join(row["what"])))
        for row in self.events():
            if row["day"] == today:
                rows.append(f"📅 {row['from']} {row['title']}".replace("  ", " "))
        parcels = self.parcels()
        for status, icon in (("out_for_delivery", "🚚"), ("at_pickup_point", "📦")):
            for row in parcels:
                if row["status"] == status:
                    name = row["name"] or row["carrier"] or self.say("parcel")
                    rows.append(f"{icon} {self.say(status, name=name)}")
        text = "\n".join(rows[:15]) or self.say("nothing")
        await self._push(self.say("morning"), text, "postmate-morning")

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
        await self.changed()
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
        await self.fetch()

    # --- beskeder --------------------------------------------------------------------------

    async def test(self) -> int:
        return await self._push("PostMate", "📬 ✓", "postmate-test")

    async def _push(
        self, title: str, message: str, tag: str, actions: list[dict[str, str]] | None = None
    ) -> int:
        """Send til de valgte telefoner. Svarer med, hvor mange der fik den."""
        data: dict[str, Any] = {"tag": tag, "url": "/postmate", "clickAction": "/postmate"}
        if actions:
            data["actions"] = actions
        sent = 0
        for phone in self.book.settings["phones"]:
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
