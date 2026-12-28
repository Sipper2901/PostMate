"""Det, PostMate selv husker: egne pakker, noter, affald der er stillet ud, og indstillinger."""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterable, Mapping
from copy import deepcopy
from datetime import date, timedelta
from typing import Any

from .sources import STATUSES
from .waste import TOWNS

MAX_PARCELS, MAX_NOTES, MAX_CALENDARS = 200, 50, 40
MAIL_ORDER = ("registered", "in_transit", "out_for_delivery", "at_pickup_point", "delivered")
ROW_ID = re.compile(r"^[0-9a-f]{12}$")
COLOR = re.compile(r"^#[0-9a-f]{6}$")
SETTINGS: dict[str, Any] = {
    "waste": [], "calendars": [], "weather": "", "phones": [], "waste_hour": 19, "morning": None,
    "parcels": True, "days": 7, "hide": True, "ready": False,
    # {town, id, name} hos kommunens selskab, egne tømmeplaner, mailkonti og hvem der har hvad
    "address": None, "plans": [], "mails": [], "people": [], "track": True,
    "overview": True,  # det, de andre Mate-apps ved om i dag
}  # fmt: skip
TELL = ("at_pickup_point", "out_for_delivery", "delivered", "problem", "returning")


class BookError(ValueError):
    """Noget er ikke skrevet rigtigt. Teksten er en nøgle, skærmen oversætter."""


def _text(value: Any, size: int = 80) -> str:
    return " ".join(str(value or "").split())[:size]


def _day(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError as err:
        raise BookError("date") from err


def _whole(value: Any, low: int, top: int) -> int | None:
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError) as err:
        raise BookError("number") from err
    if not low <= number <= top:
        raise BookError("number")
    return number


def _who(value: Any) -> str:
    who = str(value or "")
    return who if re.fullmatch(r"person\.[a-z0-9_]{1,200}", who) else ""


def barcode(number: Any) -> str:
    return re.sub(r"\W", "", str(number or "")).upper()


def _some(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise BookError("invalid")
    return value[:MAX_CALENDARS]


def _address(raw: Any) -> dict[str, str] | None:
    if not raw:
        return None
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


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class Book:
    """Al data som almindelige ordbøger, så den kan gemmes direkte."""

    def __init__(self, data: Mapping[str, Any] | None = None) -> None:
        data = deepcopy(dict(data or {}))
        self.parcels: dict[str, dict[str, Any]] = data.get("parcels") or {}
        self.notes: dict[str, dict[str, Any]] = data.get("notes") or {}
        self.out: list[str] = data.get("out") or []  # tømmedage, hvor spandene er stillet ud
        # Den seneste tilstand, vi har sagt til om: {stregkode: {status, day}}
        self.known: dict[str, dict[str, str]] = data.get("known") or {}
        # Leverede pakker, hvor man har svaret på, hvad der var i: {id: dag}
        self.placed: dict[str, str] = data.get("placed") or {}
        self.bins: dict[str, Any] = data.get("bins") or {}  # tømmedage hentet hos kommunen
        self.mails: dict[str, str] = data.get("mails") or {}  # den sidst læste mail pr. konto
        self.settings: dict[str, Any] = {**SETTINGS, **(data.get("settings") or {})}

    def dump(self) -> dict[str, Any]:
        return {
            "parcels": self.parcels,
            "notes": self.notes,
            "out": self.out,
            "known": self.known,
            "placed": self.placed,
            "bins": self.bins,
            "mails": self.mails,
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

    # --- noter og affald -------------------------------------------------------------------

    def add_note(self, text: Any, until: Any = None) -> str:
        words = _text(text, 300)
        if not words:
            raise BookError("note")
        if len(self.notes) >= MAX_NOTES:
            raise BookError("full")
        key = new_id()
        self.notes[key] = {"text": words, "until": _day(until)}
        return key

    def remove_note(self, key: str) -> None:
        if self.notes.pop(key, None) is None:
            raise BookError("gone")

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
        for name in ("waste_hour", "morning"):
            if name in raw:
                new[name] = _whole(raw[name], 0, 23)
        if "days" in raw:
            new["days"] = _whole(raw["days"], 1, 31) or 7
        if "address" in raw:
            new["address"] = _address(raw["address"])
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
        for name in ("parcels", "hide", "track", "overview"):
            if name in raw:
                new[name] = bool(raw[name])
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
                book.notes[key] = book.notes.pop(book.add_note(note["text"], note["until"]))
            for day in raw.out:
                book.put_out(day)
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
        if len(parcels) > MAX_PARCELS or len(notes) > MAX_NOTES:
            raise BookError("full")
        self.parcels, self.notes = parcels, notes
