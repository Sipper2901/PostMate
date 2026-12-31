"""Det, PostMate selv husker: egne pakker, noter, affald der er stillet ud, og indstillinger."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from copy import deepcopy
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlsplit

from .cases import Cases
from .fields import EVERY, NOW, BookError, after, clock, new_id
from .fields import day as _day
from .fields import own_points as _own
from .fields import people as _people
from .fields import person as _who
from .fields import text as _text
from .fields import whole as _whole
from .game import MAX_POINTS, MAX_XP, Game
from .gifts import Gifts
from .lists import Lists
from .machines import MAX_MACHINES, Machines
from .pets import Pets
from .pills import Pills
from .rides import Rides
from .school import School
from .sick import Sick
from .sitter import Sitter
from .sources import STATUSES
from .votes import MAX_VOTES, MIN_VOTES, Votes
from .waste import TOWNS

MAX_PARCELS, MAX_NOTES, MAX_CALENDARS = 200, 50, 40
MAX_TASKS, MAX_WORDS = 300, 50
MAX_BIRTHDAYS, MAX_RETURNS = 100, 100
MAX_ADDRESSES = 5
RETURN_DAYS = 14  # fortrydelsesretten, når noget er købt på nettet
LYING = 5  # dage i pakkeshoppen, før vi siger til, når ingen kender den sidste dag
PAPERS = ("yellow", "pink", "blue", "green", "orange", "white")
TASK = ("open", "doing", "done")
MAIL_ORDER = ("registered", "in_transit", "out_for_delivery", "at_pickup_point", "delivered")
ROW_ID = re.compile(r"^[0-9a-f]{12}$")
COLOR = re.compile(r"^#[0-9a-f]{6}$")
SETTINGS: dict[str, Any] = {
    "waste": [], "calendars": [], "weather": "", "phones": [], "waste_hour": 19, "morning": None,
    "parcels": True, "days": 7, "hide": True, "ready": False,
    # {town, id, name} hos kommunens selskab, egne tømmeplaner, mailkonti og hvem der har hvad
    # Der kan være flere adresser, for skraldespanden står ikke altid ved ens eget nummer
    "addresses": [], "plans": [], "mails": [], "people": [], "track": True,
    "tasks": True, "task_hour": 8,
    "overview": True,  # det, de andre Mate-apps ved om i dag
    # MenuMates aftensmad og hvem der laver den. dinner_own: kun den må skifte retten
    "dinner": False, "dinner_own": False,
    "voice": True, "shops": [],  # zoner med ens pakkeshop
    # Dem, der samler XP og point, og hvem af dem der er børn. Hvad et point er værd i penge, om en
    # voksen siger ja til børnenes opgaver, og hvad en ny opgave giver, når ingen skriver andet
    "players": [], "kids": [], "star_value": 0.0, "star_check": False,
    # Den, der lavede opgaven, skal sige ja, når en anden har klaret den: "photo" (med et billede),
    # "yes" (uden) eller "" (nej)
    "owner_check": "photo",
    "std_points": 10, "std_xp": 10,
    "goal_xp": 0, "goal_text": "",  # ugens fælles mål, og hvad I får for det
    "dare_points": 20,  # point og XP for ugens udfordring. 0: ingen udfordring
    "team_points": 30,  # til hver, når alle klarer familiens udfordring sammen. 0: ingen
    # Dem, der er administratorer i PostMate. Tom: alle, der er det i Home Assistant. admin_points:
    # kun de bestemmer også point, priser og bonus
    "admins": [], "admin_points": True,
    "returns": True,  # husk fristen for at sende noget retur
    "birthday_days": 14,  # så længe før en fødselsdag kommer der besked
    "school_hour": 19, "school_off": "",  # beskeden om skoletasken, og ferie til og med den dag
    "ride_early": 30,  # minutter før en skal hente eller bringe. 0: ingen besked
}  # fmt: skip
TELL = ("at_pickup_point", "out_for_delivery", "delivered", "problem", "returning")


def barcode(number: Any) -> str:
    return re.sub(r"\W", "", str(number or "")).upper()


def _some(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise BookError("invalid")
    return value[:MAX_CALENDARS]


def _address(raw: Any) -> dict[str, str]:
    if raw["town"] not in TOWNS or not raw["id"]:
        raise BookError("address")
    return {"town": raw["town"], "id": str(raw["id"])[:120], "name": _text(raw["name"], 120)}


def _plan(raw: Mapping[str, Any]) -> dict[str, Any]:
    name, start, weeks = _text(raw["name"]), _day(raw["start"]), _whole(raw["weeks"], 0, 52)
    if not name:
        raise BookError("plan")
    if start is None or weeks is None:
        raise BookError("date")
    return {"name": name, "start": start, "weeks": weeks}


def _new(mine: Mapping[str, Any], other: Mapping[str, Any], most: int) -> dict[str, Any]:
    """Det, der ikke er her i forvejen, så længe der er plads."""
    rows = [k for k in other if k not in mine][: max(0, most - len(mine))]
    return {k: other[k] for k in rows}


def _birthday(born: date, year: int) -> date:
    """Er man født den 29. februar, er det den 28. i de andre år."""
    try:
        return born.replace(year=year)
    except ValueError:
        return date(year, 2, 28)


class Book(Game, Machines, School, Pills, Cases, Lists, Votes, Sitter, Gifts, Sick, Pets,
           Rides):  # fmt: skip
    """Al data som almindelige ordbøger, så den kan gemmes direkte."""

    def __init__(self, data: Mapping[str, Any] | None = None) -> None:
        data = deepcopy(dict(data or {}))
        self.parcels: dict[str, dict[str, Any]] = data.get("parcels") or {}
        self.notes: dict[str, dict[str, Any]] = data.get("notes") or {}
        self.tasks: dict[str, dict[str, Any]] = data.get("tasks") or {}
        for note in self.notes.values():  # fra før, man kunne svare
            for name, empty in (("by", ""), ("to", []), ("ask", False), ("choices", [])):
                note.setdefault(name, deepcopy(empty))
            note.setdefault("replies", {})
            for name, empty in (("vote", False), ("closed", ""), ("told", False)):
                note.setdefault(name, empty)
        for task in self.tasks.values():
            task.setdefault("stars", 0)
            task.setdefault("xp", 10)
            task.setdefault("own", {})  # {person: point}, når de ikke får det samme
            task.setdefault("time", "")  # "17:30", eller "now", når den skal laves nu
        # Leverede pakker, der kan sendes retur: {id: {name, shop, day, last}}
        self.returns: dict[str, dict[str, Any]] = data.get("returns") or {}
        self.birthdays: dict[str, dict[str, Any]] = data.get("birthdays") or {}  # {name, day, year}
        self.away: dict[str, Any] | None = data.get("away")  # vi er på rejse: {"back": dag}
        self.out: list[str] = data.get("out") or []  # tømmedage, hvor spandene er stillet ud
        # Den seneste tilstand, vi har sagt til om: {stregkode: {status, day}}
        self.known: dict[str, dict[str, str]] = data.get("known") or {}
        # Leverede pakker, hvor man har svaret på, hvad der var i: {id: dag}
        self.placed: dict[str, str] = data.get("placed") or {}
        # Tømmedage hentet hos kommunen: {adressens id: [[dag, navn]]}
        self.bins: dict[str, list[list[str]]] = data.get("bins") or {}
        if isinstance(self.bins.get("id"), str):  # fra dengang, der kun var én adresse
            self.bins = {str(self.bins["id"]): self.bins.get("days") or []}
        self.mails: dict[str, str] = data.get("mails") or {}  # den sidst læste mail pr. konto
        chosen = data.get("settings") or {}
        if (one := chosen.pop("address", None)) and "addresses" not in chosen:
            chosen["addresses"] = [one]
        self.settings: dict[str, Any] = {**deepcopy(SETTINGS), **chosen}
        if chosen.get("kids") and "players" not in chosen:
            # Fra dengang, kun børn samlede stjerner. En stjerne kan være penge værd, så nye
            # opgaver giver ikke noget af sig selv her
            self.settings.update(players=list(chosen["kids"]), std_points=0)
        if chosen.get("star_value") and "dare_points" not in chosen:
            self.settings["dare_points"] = 0  # point er penge her, så vælg det selv
        if chosen.get("star_value") and "team_points" not in chosen:
            self.settings["team_points"] = 0
        self.open_game(data)
        self.open_machines(data)
        self.open_school(data)
        self.open_pills(data)
        self.open_cases(data)
        self.open_lists(data)
        self.open_sitter(data)
        self.open_gifts(data)
        self.open_sick(data)
        self.open_pets(data)
        self.open_rides(data)

    def dump(self) -> dict[str, Any]:
        return {
            "parcels": self.parcels,
            "notes": self.notes,
            "tasks": self.tasks,
            "out": self.out,
            "known": self.known,
            "placed": self.placed,
            "bins": self.bins,
            "mails": self.mails,
            "returns": self.returns,
            "birthdays": self.birthdays,
            **self.dump_game(),
            "machines": self.machines,
            **self.dump_school(),
            "pills": self.pills,
            "cases": self.cases,
            "lists": self.lists,
            "sitter": self.sitter,
            "sitter_link": self.sitter_link,
            "gifts": self.gifts,
            "sick": self.sick,
            "pets": self.pets,
            **self.dump_rides(),
            "away": self.away,
            "settings": self.settings,
        }

    # --- egne pakker -----------------------------------------------------------------------

    def save_parcel(self, raw: Mapping[str, Any], today: date) -> str:
        """En pakke, man selv skriver ind. Med et nummer lægger den sig oven i den rigtige."""
        key = str(raw.get("id") or "")
        if key and key not in self.parcels:
            raise BookError("gone")
        if not key and len(self.parcels) >= MAX_PARCELS:
            raise BookError("full")
        name, number = _text(raw.get("name")), _text(raw.get("number"), 60)
        if not name and not number:
            raise BookError("name")
        code = barcode(number)
        if code and any(k != key and barcode(p["number"]) == code for k, p in self.parcels.items()):
            raise BookError("twice")
        url = str(raw.get("url") or "").strip()[:500]
        status = raw.get("status") if raw.get("status") in STATUSES else "registered"
        old = self.parcels.get(key, {})
        done = old.get("done") if status == "delivered" else None
        key = key or new_id()
        self.parcels[key] = parcel = {
            "name": name,
            "carrier": _text(raw.get("carrier"), 40),
            "number": number,
            "status": status,
            "day": _day(raw.get("day")),
            "place": _text(raw.get("place"), 120),
            "code": _text(raw.get("code"), 40),
            "until": _day(raw.get("until")),
            "who": _who(raw.get("who")),
            "mail": bool(old.get("mail")),
            "url": url if url.startswith("https://") else "",
            "done": done or (today.isoformat() if status == "delivered" else None),
        }
        if status == "delivered":
            self._quiet(parcel, today)
        return key

    def parcel(self, key: str) -> dict[str, Any]:
        if key not in self.parcels:
            raise BookError("gone")
        return self.parcels[key]

    def got_parcel(self, key: str, today: date) -> None:
        """Man har den selv i hånden, så det skal telefonen ikke fortælle én."""
        parcel = self.parcel(key)
        parcel.update(status="delivered", done=today.isoformat())
        self._quiet(parcel, today)

    def _quiet(self, parcel: Mapping[str, Any], today: date) -> None:
        if code := barcode(parcel["number"]):
            self.known[code] = {"status": "delivered", "day": today.isoformat()}

    def learn(self, found: Iterable[Mapping[str, Any]], today: date) -> bool:
        """Husk, hvor langt ens egne pakker er, til fragtfirmaet ikke viser dem mere."""
        rows, changed = {r["id"]: r for r in found}, False
        for mine in self.parcels.values():
            row = rows.get(barcode(mine["number"]))
            if not row or row["status"] in ("unknown", mine["status"]):
                continue
            if mine["status"] == "delivered":
                continue
            mine["status"], changed = row["status"], True
            if row["status"] == "delivered":
                mine["done"] = row["delivered"] or today.isoformat()
        return changed

    def from_mail(self, found: Mapping[str, str], who: str, today: date) -> bool:
        """En mail om en pakke. Den kan kun føje til og flytte pakken frem, aldrig tilbage."""
        code = barcode(found["number"])
        mine = next((p for p in self.parcels.values() if barcode(p["number"]) == code), None)
        if mine is None:
            if found["status"] == "delivered":
                return False  # en kvittering for noget, der allerede er kommet
            key = self.save_parcel({**found, "who": who}, today)
            self.parcels[key]["mail"] = True
            return True
        before = dict(mine)
        for name in ("carrier", "name", "place", "code", "who"):
            mine[name] = mine.get(name) or ({"who": who}.get(name) or found.get(name) or "")
        old, new = mine["status"], found["status"]
        if old not in MAIL_ORDER or MAIL_ORDER.index(new) > MAIL_ORDER.index(old):
            mine["status"] = new
            if new == "delivered":
                mine["done"] = today.isoformat()
        if mine != before:
            mine["mail"] = True
        return mine != before

    def remove_parcel(self, key: str) -> None:
        self.parcel(key)
        del self.parcels[key]

    def all_parcels(self, found: Iterable[Mapping[str, Any]], today: date) -> list[dict[str, Any]]:
        """Egne pakker og dem fra fragtfirmaerne som én liste. Leverede bliver der dagen ud."""
        empty = {"own": None, "code": "", "until": None, "who": "", "mail": False}
        rows = {r["id"]: {**r, **empty} for r in found}
        for key, row in rows.items():
            if row["status"] == "delivered" and not row["delivered"]:
                # Uden dato er den leveret den dag, vi så det. En, vi ikke kender, er gammel
                known = self.known.get(key)
                seen = known and known["status"] == "delivered"
                row["delivered"] = (known["day"] if seen else today.isoformat()) if known else None
        for key, mine in self.parcels.items():
            code = barcode(mine["number"])
            row = rows.get(code) if code else None
            if row is None:
                rows[code or key] = {
                    **{k: mine[k] for k in ("name", "carrier", "number", "status", "day")},
                    **{k: mine[k] for k in ("place", "code", "until", "url")},
                    "who": mine.get("who", ""),
                    "mail": mine.get("mail", False),
                    "from": "",
                    "to": "",
                    "delivered": mine["done"],
                    "id": code or key,
                    "own": key,
                    "auto": False,
                }
                continue
            # Fragtfirmaet kender tilstanden bedst, men navnet og koden er ens egne
            row.update(own=key, auto=True, code=mine["code"], until=mine["until"])
            row.update(who=mine.get("who", ""), mail=mine.get("mail", False))
            row["name"] = mine["name"] or row["name"]
            row["place"] = row["place"] or mine["place"]
            row["day"] = row["day"] or mine["day"]
            row["url"] = mine["url"] or row["url"]
            if mine["status"] == "delivered" and row["status"] != "delivered":
                row.update(status="delivered", delivered=mine["done"])
        kept = [
            {"auto": True, **r}
            for r in rows.values()
            if r["status"] != "delivered" or r["delivered"] == today.isoformat()
        ]
        order = {s: i for i, s in enumerate(STATUSES)}
        return sorted(kept, key=lambda r: (order[r["status"]], r["day"] or "9999", r["name"]))

    def news(self, rows: Iterable[Mapping[str, Any]], today: date) -> list[dict[str, Any]]:
        """Pakker, der har flyttet sig. Første gang bliver de kun husket."""
        first, out, here = not self.settings["ready"], [], set()
        for row in rows:
            here.add(row["id"])
            old = self.known.get(row["id"], {}).get("status")
            if row["status"] in ("unknown", old):
                continue
            self.known[row["id"]] = {"status": row["status"], "day": today.isoformat()}
            # Det, man selv har skrevet ind, og det, der allerede var leveret, er ikke nyt
            told = row["auto"] or row["mail"]
            if first or not told or (old is None and row["status"] == "delivered"):
                continue
            if row["status"] in TELL:
                out.append(dict(row))
        gone = (today - timedelta(days=60)).isoformat()
        self.known = {k: v for k, v in self.known.items() if v["day"] >= gone or k in here}
        self.settings["ready"] = True
        return out

    def backup(self) -> dict[str, Any]:
        """Det, der kommer i en fil. Linket til barnepigesiden er en nøgle og bliver hjemme."""
        return {**self.dump(), "sitter_link": {}}

    # --- noter og affald -------------------------------------------------------------------

    def add_note(self, raw: Any, by: str = "") -> str:
        """Et opslag: {text, until, color, to, ask, choices, vote}. Dem i "to" kan svare."""
        raw = raw if isinstance(raw, Mapping) else {"text": raw}
        words = _text(raw.get("text"), 300)
        if not words:
            raise BookError("note")
        if len(self.notes) >= MAX_NOTES:
            raise BookError("full")
        to, choices = _people(raw.get("to") or []), raw.get("choices") or []
        found = [c for x in (choices if isinstance(choices, list) else []) if (c := _text(x, 30))]
        found, vote = list(dict.fromkeys(found)), bool(raw.get("vote"))
        if vote and not to:
            raise BookError("voters")
        if vote and not MIN_VOTES <= len(found) <= MAX_VOTES:
            raise BookError("choices")
        key = new_id()
        self.notes[key] = {
            "text": words,
            "until": _day(raw.get("until")),
            "color": raw.get("color") if raw.get("color") in PAPERS else "",
            "by": _who(by),
            "to": to,
            "ask": bool(to) and (vote or bool(raw.get("ask", True))),
            "choices": found if vote else found[:3],
            "replies": {},
            "vote": vote,
            "closed": "",  # den dag, afstemningen sluttede
            "told": False,
        }
        return key

    def answer(self, key: Any, who: Any, text: Any) -> dict[str, Any]:
        """Et svar på et opslag. Det seneste gælder."""
        if key not in self.notes:
            raise BookError("gone")
        note, person, said = self.notes[key], _who(who), _text(text, 300)
        if not said:
            raise BookError("note")
        if person not in note.get("to", []):
            raise BookError("person")
        if note["vote"] and note["closed"]:
            raise BookError("closed")
        if note["vote"] and said not in note["choices"]:
            raise BookError("choice")
        note["replies"][person] = said
        return note

    def remove_note(self, key: str) -> None:
        if self.notes.pop(key, None) is None:
            raise BookError("gone")

    # --- opgaver ---------------------------------------------------------------------------

    def task(self, key: Any) -> dict[str, Any]:
        if key not in self.tasks:
            raise BookError("gone")
        return self.tasks[key]

    def save_task(self, raw: Mapping[str, Any], by: str, today: date) -> list[str]:
        """Skriv en opgave ind eller ret den. Flere linjer bliver til flere opgaver."""
        key = str(raw.get("id") or "")
        old = self.task(key) if key else {}
        lines = [str(raw.get("text") or "")] if key else str(raw.get("text") or "").splitlines()
        texts = [text for line in lines if (text := _text(line, 200))]
        if not texts:
            raise BookError("task")
        if not key and len(self.tasks) + len(texts) > MAX_TASKS:
            raise BookError("full")
        every = raw.get("every") if raw.get("every") in EVERY else ""
        day = _day(raw.get("day")) or (today.isoformat() if every else None)
        time = clock(raw["time"]) if "time" in raw else old.get("time", "") if day else ""
        if time and (not day or (time == NOW and old.get("time") != NOW)):
            day = today.isoformat()  # et klokkeslæt uden en dag er i dag
        fields = {
            "note": str(raw.get("note") or "").strip()[:1000].strip(),
            "who": _people(raw.get("who") or []),
            "day": day,
            "time": time,
            # Går den over fra hver måned til hver uge, tælles der fra den dag, den står til
            "start": old["start"] if old and (old["day"], old["every"]) == (day, every) else day,
            "every": every,
            "turn": bool(raw.get("turn")) and bool(every),
            "high": bool(raw.get("high")),
        }
        for name, std, top in (("stars", "std_points", MAX_POINTS), ("xp", "std_xp", MAX_XP)):
            was = old.get(name, self.settings[std])
            now = _whole(raw.get(name), 0, top)
            fields[name] = was if now is None else now
        fields["own"] = _own(raw["own"]) if "own" in raw else old.get("own", {})
        if by in self.settings["kids"]:  # et barn bestemmer ikke selv lønnen
            fields["stars"] = old.get("stars", 0)
            fields["xp"] = old.get("xp", self.settings["std_xp"])
            fields["own"] = old.get("own", {})
        if key:
            old.update(fields, text=texts[0])
            return [key]
        keys = []
        for text in texts:
            keys.append(new_id())
            self.tasks[keys[-1]] = {
                "text": text, **deepcopy(fields), "status": "open", "by": _who(by),
                "made": today.isoformat(), "done": None, "last": None, "words": [],
            }  # fmt: skip
        return keys

    def move_task(
        self, key: Any, status: Any, by: str, today: date, hour: int | None = None, photo: str = "",
        minute: int = 0,
    ) -> bool:  # fmt: skip
        """Sæt i gang, lavet eller åben igen. En, der gentages, venter på næste gang."""
        task = self.task(key)
        if status not in TASK:
            raise BookError("invalid")
        if status == task["status"] and not (task["every"] and status == "done"):
            return False
        now = today.isoformat()
        if status != "done" and task["status"] == "done":
            self._regret(key)
        if status == "done":
            turn = task["who"][:1] if task["turn"] else task["who"]
            star = self.award(key, task, by, turn, today, hour, photo, minute)
            task["last"] = {"day": now, "by": _who(by)}
            if star:
                task["last"]["star"] = star
            if task["every"]:
                task["last"].update(before=task["day"], time=task["time"], who=list(task["who"]))
                if task["time"] == NOW:  # det var kun denne gang, det hastede
                    task["time"] = ""
                due = date.fromisoformat(task["day"])
                start = date.fromisoformat(task["start"])
                task["day"] = after(start, task["every"], max(today, due)).isoformat()
                if task["turn"]:
                    task["who"] = [*task["who"][1:], *task["who"][:1]]
                status = "open"
        task["status"] = status
        task["done"] = now if status == "done" else None
        return True

    def undo_task(self, key: Any) -> None:
        """Den, der gentages, var alligevel ikke lavet."""
        task = self.task(key)
        last = task["last"] or {}
        if not last.get("before"):
            raise BookError("gone")
        self._regret(key)
        task.update(day=last["before"], who=last["who"], last=None, status="open", done=None)
        task["time"] = last.get("time", task["time"])

    def approve(self, key: Any, ok: bool, by: str) -> str:
        """Et nej åbner opgaven igen, så den kan blive lavet rigtigt."""
        row = self.pending(key)
        who = super().approve(key, ok, by)
        task = self.tasks.get(row["task"])
        if ok or task is None or (task["last"] or {}).get("star") != key:
            return who
        if task["last"].get("before"):
            self.undo_task(row["task"])
        elif task["done"]:
            task.update(status="open", done=None, last=None)
        return who

    def show(self, key: Any, photo: str, by: str) -> dict[str, Any]:
        """Billedet kom først bagefter."""
        row = self.pending(key)
        if by != row["who"] and by in self.settings["kids"]:
            raise BookError("adult")
        row["photo"] = photo
        return row

    def take_task(self, key: Any, who: Any) -> None:
        self.task(key)["who"] = _people(who)

    def add_word(self, key: Any, text: Any, by: str, today: date) -> None:
        """En kommentar til opgaven."""
        words = self.task(key)["words"]
        if not (said := str(text or "").strip()[:500].strip()):
            raise BookError("note")
        words.append({"by": _who(by), "text": said, "day": today.isoformat()})
        del words[:-MAX_WORDS]

    def remove_task(self, key: Any) -> None:
        self.task(key)
        del self.tasks[key]

    def all_tasks(self) -> list[dict[str, Any]]:
        """Det, der haster mest, øverst, og det, der er lavet, nederst."""
        rows = [{"id": k, **t} for k, t in self.tasks.items()]
        rows.sort(
            key=lambda t: (
                t["day"] or "9999", t["time"] != NOW, not t["high"], t["time"] or "99", t["made"],
            )
        )  # fmt: skip
        done = sorted((t for t in rows if t["done"]), key=lambda t: t["done"], reverse=True)
        return [t for t in rows if not t["done"]] + done

    def _regret(self, key: str) -> None:
        self.take_back((self.tasks[key]["last"] or {}).get("star"))

    # --- returfrist og fødselsdage ---------------------------------------------------------

    def can_return(self, parcel: Mapping[str, Any], today: date) -> None:
        """Pakken er kommet, så fristen for at fortryde købet løber nu."""
        key = _text(parcel["id"], 200)
        if not self.settings["returns"] or key in self.returns or len(self.returns) >= MAX_RETURNS:
            return
        self.returns[key] = {
            "name": _text(parcel.get("name")), "shop": _text(parcel.get("from")),
            "day": today.isoformat(),
            "last": (today + timedelta(days=RETURN_DAYS)).isoformat(), "keep": False,
        }  # fmt: skip

    def keep(self, key: Any) -> None:
        """Den bliver, så der skal ikke mindes om fristen."""
        if key not in self.returns:
            raise BookError("gone")
        self.returns[key]["keep"] = True

    def move_return(self, key: Any, last: Any) -> None:
        """Nogle butikker giver længere tid."""
        if key not in self.returns:
            raise BookError("gone")
        if (when := _day(last)) is None:
            raise BookError("date")
        self.returns[key].update(last=when, keep=False)

    def open_returns(self, today: date) -> list[dict[str, Any]]:
        now = today.isoformat()
        rows = [{"id": k, **r} for k, r in self.returns.items() if not r["keep"]]
        return sorted((r for r in rows if r["last"] >= now), key=lambda r: r["last"])

    def save_birthday(self, raw: Mapping[str, Any]) -> str:
        key = str(raw.get("id") or "")
        if key and key not in self.birthdays:
            raise BookError("gone")
        if not key and len(self.birthdays) >= MAX_BIRTHDAYS:
            raise BookError("full")
        if not (name := _text(raw.get("name"))):
            raise BookError("name")
        if (when := _day(raw.get("day"))) is None:
            raise BookError("date")
        key = key or new_id()
        old = self.birthdays.get(key, {})
        lines = raw.get("wishlist", old.get("wishlist", []))
        if (
            not isinstance(lines, list)
            or len(lines) > 30
            or any(not isinstance(w, str) or len(w) > 160 for w in lines)
        ):
            raise BookError("full")
        wishes = list(dict.fromkeys(w.strip() for w in lines if w.strip()))
        metadata = raw.get("details", old.get("details", {}))
        details = {}
        for w in wishes:
            info = metadata.get(w, {})
            record = {}
            for field in ("url", "image"):
                url = str(info.get(field) or "").strip()
                if url:
                    parsed = urlsplit(url)
                    if (
                        len(url) > 500
                        or not url.startswith("https://")
                        or not parsed.hostname
                        or parsed.username
                        or "\\" in url
                    ):
                        raise BookError("invalid")
                    record[field] = url
            price = float(info.get("price") or 0)
            shares = int(info.get("shares") or 1)
            if not 0 <= price <= 1000000 or not 1 <= shares <= 30:
                raise BookError("invalid")
            if price:
                record["price"] = round(price, 2)
            if shares > 1:
                record["shares"] = shares
            if info.get("priority") is True:
                record["priority"] = True
            if record:
                details[w] = record
        self.birthdays[key] = {
            "details": details,
            "occasion": _text(raw.get("occasion", old.get("occasion", "")), 60),
            "interest": _text(raw.get("interest", old.get("interest", "")), 60),
            "budget": _text(raw.get("budget", old.get("budget", "")), 20),
            "name": name,
            "day": when,
            "year": raw.get("year") is not False,
            "wishlist": wishes,
        }
        return key

    def remove_birthday(self, key: Any) -> None:
        if self.birthdays.pop(key, None) is None:
            raise BookError("gone")

    def next_birthdays(self, today: date) -> list[dict[str, Any]]:
        """Hver fødselsdag næste gang, den nærmeste først. Er årstallet ukendt, er age None."""
        rows = []
        for key, row in self.birthdays.items():
            born = date.fromisoformat(row["day"])
            at = _birthday(born, today.year)
            at = at if at >= today else _birthday(born, today.year + 1)
            age = at.year - born.year
            current = today.year - born.year - int(today < _birthday(born, today.year))
            rows.append(
                {"id": key, "name": row["name"], "born": row["day"], "year": row["year"],
                 "day": at.isoformat(), "left": (at - today).days,
                 "age": age if row["year"] and age > 0 else None,
                 "current_age":current if row["year"] and current>=0 else None,
                 "wishlist":row.get("wishlist",[]),"details":row.get("details",{}),
                 "occasion":row.get("occasion",""),"interest":row.get("interest",""),
                 "budget":row.get("budget","")}
            )  # fmt: skip
        return sorted(rows, key=lambda r: (r["left"], r["name"]))

    # --- det, der haster -------------------------------------------------------------------

    def hurry(self, rows: Iterable[Mapping[str, Any]], today: date) -> list[dict[str, Any]]:
        """Pakker, der snart bliver sendt retur: to dage før og på den sidste dag."""
        out = []
        for row in rows:
            if row["status"] != "at_pickup_point":
                continue
            if row["until"]:
                left = (date.fromisoformat(row["until"]) - today).days
                if left in (0, 2):
                    out.append({**row, "left": left})
            elif (known := self.known.get(row["id"])) and known["status"] == row["status"]:
                if (today - date.fromisoformat(known["day"])).days == LYING:
                    out.append({**row, "left": None})
        return out

    def _old_task(self, raw: Mapping[str, Any], today: date) -> dict[str, Any]:
        """En opgave fra en backup, tjekket som var den skrevet ind."""
        made = _day(raw["made"]) or today.isoformat()
        text = _text(raw["text"], 200)
        task = self.tasks.pop(self.save_task({**raw, "id": "", "text": text}, raw["by"], today)[0])
        status = raw["status"] if raw["status"] in TASK else "open"
        done = (_day(raw["done"]) or today.isoformat()) if status == "done" else None
        words = [
            {"by": _who(w["by"]), "text": str(w["text"])[:500], "day": _day(w["day"]) or made}
            for w in raw["words"][:MAX_WORDS]
        ]
        last = raw.get("last") and {"day": _day(raw["last"]["day"]), "by": _who(raw["last"]["by"])}
        if last and ROW_ID.match(str(raw["last"].get("star"))):
            last["star"] = raw["last"]["star"]
        if last and (before := _day(raw["last"].get("before"))):  # så den stadig kan tages tilbage
            last.update(before=before, who=_people(raw["last"].get("who") or []))
            last["time"] = clock(raw["last"].get("time"))
        start = _day(raw.get("start"))
        task.update(status=status, done=done, words=words, made=made, last=last or None)
        task["day"] = _day(raw.get("day")) or task["day"]  # "nu" var, da den blev skrevet
        return {**task, "start": start or task["day"]}

    def put_out(self, day: Any, out: bool = True) -> None:
        """Spandene er stillet ud til den dag."""
        when = _day(day)
        if when is None:
            raise BookError("date")
        self.out = [d for d in self.out if d != when] + ([when] if out else [])

    def place(self, key: Any, today: date) -> None:
        """Pakken er pakket ud, så der bliver ikke spurgt igen."""
        self.placed[_text(key)] = today.isoformat()

    def tidy(self, today: date) -> bool:
        """Fjern det, der er forbi. Sandt, hvis noget blev fjernet."""
        now, before = today.isoformat(), self.dump()
        self.notes = {k: n for k, n in self.notes.items() if not n["until"] or n["until"] >= now}
        self.out = [d for d in self.out if d >= now]
        old = (today - timedelta(days=14)).isoformat()
        self.placed = {k: day for k, day in self.placed.items() if day >= old}
        self.parcels = {k: p for k, p in self.parcels.items() if not p["done"] or p["done"] >= old}
        self.packed = {who: day for who, day in self.packed.items() if day >= now}
        self.tidy_pills(today)
        self.tidy_pets(today)
        self.tidy_rides(today)
        late = (today - timedelta(days=30)).isoformat()  # så den samme pakke ikke kommer igen
        self.returns = {k: r for k, r in self.returns.items() if r["last"] >= late}
        month = (today - timedelta(days=30)).isoformat()
        self.tasks = {k: t for k, t in self.tasks.items() if not t["done"] or t["done"] >= month}
        return self.dump() != before

    # --- indstillinger og backup -----------------------------------------------------------

    def set_settings(self, raw: Mapping[str, Any]) -> None:
        new = dict(self.settings)
        for name in ("phones", "waste"):
            if name in raw:
                if not isinstance(raw[name], list):
                    raise BookError("invalid")
                new[name] = [str(x)[:255] for x in raw[name]][:MAX_CALENDARS]
        if "calendars" in raw:
            if not isinstance(raw["calendars"], list):
                raise BookError("invalid")
            new["calendars"] = [
                {
                    "id": _text(c["id"], 255),
                    "color": c["color"] if COLOR.match(str(c.get("color"))) else "#4a7fb5",
                }
                for c in raw["calendars"][:MAX_CALENDARS]
            ]
        if "weather" in raw:
            new["weather"] = _text(raw["weather"], 255)
        for name in ("waste_hour", "morning", "task_hour", "school_hour"):
            if name in raw:
                new[name] = _whole(raw[name], 0, 23)
        if "days" in raw:
            new["days"] = _whole(raw["days"], 1, 31) or 7
        if "addresses" in raw:
            rows = [_address(a) for a in _some(raw["addresses"])]
            new["addresses"] = list({(a["town"], a["id"]): a for a in rows}.values())
            if len(new["addresses"]) > MAX_ADDRESSES:
                raise BookError("full")
        if "plans" in raw:
            new["plans"] = [_plan(p) for p in _some(raw["plans"])]
        if "mails" in raw:
            rows = _some(raw["mails"])
            new["mails"] = [{"id": _text(m["id"]), "who": _who(m.get("who"))} for m in rows]
        if "people" in raw:
            rows = [
                {"id": _who(p["id"]), "phone": _text(p["phone"], 255)} for p in _some(raw["people"])
            ]
            new["people"] = [p for p in rows if p["id"] and p["phone"]]
        for name in ("parcels", "hide", "track", "overview", "tasks", "dinner", "dinner_own",
                     "voice", "star_check", "returns", "admin_points"):  # fmt: skip
            if name in raw:
                new[name] = bool(raw[name])
        if "owner_check" in raw:
            if raw["owner_check"] not in ("photo", "yes", ""):
                raise BookError("invalid")
            new["owner_check"] = raw["owner_check"]
        if "kids" in raw:
            new["kids"] = _people(raw["kids"] or [])
        if "players" in raw:
            new["players"] = _people(raw["players"] or [])
        if "kids" in raw or "players" in raw:  # børn er altid med
            new["players"] = list(dict.fromkeys([*new["players"], *new["kids"]]))
        if "admins" in raw:
            new["admins"] = _people(raw["admins"] or [])
        new["admins"] = [w for w in new["admins"] if w not in new["kids"]]
        for name, top in (("std_points", MAX_POINTS), ("std_xp", MAX_XP), ("goal_xp", 100_000),
                          ("dare_points", MAX_POINTS), ("team_points", MAX_POINTS),
                          ("birthday_days", 60), ("ride_early", 120)):  # fmt: skip
            if name in raw:
                new[name] = _whole(raw[name], 0, top) or 0
        if "school_off" in raw:
            new["school_off"] = _day(raw["school_off"]) or ""
        if "goal_text" in raw:
            new["goal_text"] = _text(raw["goal_text"], 120)
        if "shops" in raw:
            new["shops"] = [z for x in _some(raw["shops"]) if (z := _text(x, 255))[:5] == "zone."]
        if "star_value" in raw:
            try:
                value = float(str(raw["star_value"] or 0).replace(",", "."))
            except ValueError as err:
                raise BookError("number") from err
            if not 0 <= value <= 10_000:
                raise BookError("number")
            new["star_value"] = round(value, 2)
        self.settings = new

    @classmethod
    def restore(cls, data: Any, today: date) -> Book:
        """En bog fra en fil, man selv har valgt. Alt bliver tjekket, som var det skrevet ind."""
        try:
            raw, book = cls(data), cls()
            for key, parcel in raw.parcels.items():
                if not ROW_ID.match(key):
                    raise BookError("backup")
                row = book.parcels.pop(book.save_parcel({**parcel, "id": ""}, today))
                mail = bool(parcel.get("mail"))
                book.parcels[key] = {**row, "done": _day(parcel["done"]), "mail": mail}
            for key, note in raw.notes.items():
                if not ROW_ID.match(key):
                    raise BookError("backup")
                book.notes[key] = book.notes.pop(book.add_note(note, note.get("by") or ""))
                for who, said in (note.get("replies") or {}).items():
                    book.answer(key, who, said)
                book.notes[key]["closed"] = _day(note["closed"]) or ""
                book.notes[key]["told"] = bool(note["told"])
            for key, task in raw.tasks.items():
                if not ROW_ID.match(key):
                    raise BookError("backup")
                book.tasks[key] = book._old_task(task, today)
            for day in raw.out:
                book.put_out(day)
            for key, row in list(raw.returns.items())[:MAX_RETURNS]:
                when, last = _day(row["day"]), _day(row["last"])
                if not when or not last:
                    raise BookError("backup")
                book.returns[_text(key, 200)] = {
                    "name": _text(row["name"]), "shop": _text(row["shop"]), "day": when,
                    "last": last, "keep": bool(row["keep"]),
                }  # fmt: skip
            for key, row in raw.birthdays.items():
                if not ROW_ID.match(key):
                    raise BookError("backup")
                book.birthdays[key] = book.birthdays.pop(book.save_birthday(row))
            book.restore_game(raw)
            book.restore_machines(raw)
            book.restore_school(raw)
            book.restore_pills(raw)
            book.restore_cases(raw)
            book.restore_lists(raw)
            book.restore_sitter(raw)
            book.restore_gifts(raw)
            book.restore_sick(raw)
            book.restore_pets(raw)
            book.restore_rides(raw)
            book.set_settings(raw.settings)
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            raise BookError("backup") from err
        return book

    def add_missing(self, other: Book) -> None:
        """Tag det med fra en backup, som ikke er her i forvejen. Intet bliver ændret."""
        have = {barcode(p["number"]) for p in self.parcels.values()} - {""}
        parcels = {
            k: p
            for k, p in other.parcels.items()
            if k not in self.parcels and barcode(p["number"]) not in have
        }
        parcels, notes = {**self.parcels, **parcels}, {**other.notes, **self.notes}
        tasks = {**other.tasks, **self.tasks}
        if len(parcels) > MAX_PARCELS or len(notes) > MAX_NOTES or len(tasks) > MAX_TASKS:
            raise BookError("full")
        # To konti kan ikke lægges sammen uden at tælle noget to gange
        if not self.stars and not self.tally:
            self.stars, self.tally = deepcopy(other.stars), deepcopy(other.tally)
            self.won, self.pots = deepcopy(other.won), deepcopy(other.pots)
            self.dared, self.teamed = deepcopy(other.dared), deepcopy(other.teamed)
        self.add_goods(other)
        self.add_lessons(other)
        self.add_pills(other)
        self.add_cases(other)
        self.add_lists(other)
        self.add_sitter(other)
        self.add_gifts(other)
        self.add_sick(other)
        self.add_pets(other)
        self.add_rides(other)
        self.returns = {**self.returns, **_new(self.returns, other.returns, MAX_RETURNS)}
        born = {(b["name"].casefold(), b["day"]) for b in self.birthdays.values()}
        more = {
            k: b for k, b in other.birthdays.items() if (b["name"].casefold(), b["day"]) not in born
        }
        self.birthdays |= _new(self.birthdays, more, MAX_BIRTHDAYS)
        machines = {**other.machines, **self.machines}
        mine = sorted(machines, key=lambda k: k not in self.machines)[:MAX_MACHINES]
        self.machines = {k: machines[k] for k in mine}
        self.parcels, self.notes, self.tasks = parcels, notes, tasks
