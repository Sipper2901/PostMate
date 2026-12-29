"""Det, PostMate selv husker: egne pakker, noter, affald der er stillet ud, og indstillinger."""

from __future__ import annotations

import re
import uuid
from calendar import monthrange
from collections.abc import Iterable, Mapping
from copy import deepcopy
from datetime import date, timedelta
from typing import Any

from .sources import STATUSES
from .waste import TOWNS

MAX_PARCELS, MAX_NOTES, MAX_CALENDARS = 200, 50, 40
MAX_TASKS, MAX_WORDS = 300, 50
MAX_STARS = 400  # linjer på stjernekontoen. De ældste bliver lagt sammen, så intet går tabt
LYING = 5  # dage i pakkeshoppen, før vi siger til, når ingen kender den sidste dag
PAPERS = ("yellow", "pink", "blue", "green", "orange", "white")
TASK = ("open", "doing", "done")
EVERY = {"day": 1, "week": 7, "weeks": 14, "month": 0}
MAIL_ORDER = ("registered", "in_transit", "out_for_delivery", "at_pickup_point", "delivered")
ROW_ID = re.compile(r"^[0-9a-f]{12}$")
COLOR = re.compile(r"^#[0-9a-f]{6}$")
SETTINGS: dict[str, Any] = {
    "waste": [], "calendars": [], "weather": "", "phones": [], "waste_hour": 19, "morning": None,
    "parcels": True, "days": 7, "hide": True, "ready": False,
    # {town, id, name} hos kommunens selskab, egne tømmeplaner, mailkonti og hvem der har hvad
    "address": None, "plans": [], "mails": [], "people": [], "track": True,
    "tasks": True, "task_hour": 8,
    "overview": True,  # det, de andre Mate-apps ved om i dag
    # MenuMates aftensmad og hvem der laver den. dinner_own: kun den må skifte retten
    "dinner": False, "dinner_own": False,
    "voice": True, "shops": [],  # zoner med ens pakkeshop
    # Børn, der får stjerner for opgaver, hvad en stjerne er værd, og om en voksen siger ja først
    "kids": [], "star_value": 0.0, "star_check": False,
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
    except (OverflowError, TypeError, ValueError) as err:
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


def _people(value: Any) -> list[str]:
    rows = value if isinstance(value, list) else [value]
    return list(dict.fromkeys(who for x in rows[:20] if (who := _who(x))))


def _after(start: date, every: str, last: date) -> date:
    """Den første dag i rækken fra start, der ligger efter last."""
    if step := EVERY[every]:
        return start + timedelta(days=step * max(0, (last - start).days // step + 1))
    months = max(0, (last.year - start.year) * 12 + last.month - start.month)
    while True:
        year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
        # Den 31. bliver til den sidste dag i korte måneder, og er den 31. igen bagefter
        day = date(year, month + 1, min(start.day, monthrange(year, month + 1)[1]))
        if day > last:
            return day
        months += 1


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class Book:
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
        for task in self.tasks.values():
            task.setdefault("stars", 0)
        # Stjernekontoen: {id, who, stars, text, day, task, wait}. En udbetaling er minus
        self.stars: list[dict[str, Any]] = data.get("stars") or []
        self.away: dict[str, Any] | None = data.get("away")  # vi er på rejse: {"back": dag}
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
            "tasks": self.tasks,
            "out": self.out,
            "known": self.known,
            "placed": self.placed,
            "bins": self.bins,
            "mails": self.mails,
            "stars": self.stars,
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

    # --- noter og affald -------------------------------------------------------------------

    def add_note(self, raw: Any, by: str = "") -> str:
        """Et opslag: {text, until, color, to, ask, choices}. Dem i "to" kan svare."""
        raw = raw if isinstance(raw, Mapping) else {"text": raw}
        words = _text(raw.get("text"), 300)
        if not words:
            raise BookError("note")
        if len(self.notes) >= MAX_NOTES:
            raise BookError("full")
        to, choices = _people(raw.get("to") or []), raw.get("choices") or []
        found = [c for x in (choices if isinstance(choices, list) else []) if (c := _text(x, 30))]
        key = new_id()
        self.notes[key] = {
            "text": words,
            "until": _day(raw.get("until")),
            "color": raw.get("color") if raw.get("color") in PAPERS else "",
            "by": _who(by),
            "to": to,
            "ask": bool(to) and bool(raw.get("ask", True)),
            "choices": list(dict.fromkeys(found))[:3],
            "replies": {},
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
        fields = {
            "note": str(raw.get("note") or "").strip()[:1000],
            "who": _people(raw.get("who") or []),
            "day": day,
            "start": old["start"] if old and old["day"] == day else day,
            "every": every,
            "turn": bool(raw.get("turn")) and bool(every),
            "high": bool(raw.get("high")),
            "stars": _whole(raw.get("stars", old.get("stars")), 0, 10) or 0,
        }
        if by in self.settings["kids"]:  # et barn bestemmer ikke selv lønnen
            fields["stars"] = old.get("stars", 0)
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

    def move_task(self, key: Any, status: Any, by: str, today: date) -> bool:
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
            star = self._award(key, by, task["who"][:1] if task["turn"] else task["who"], today)
            task["last"] = {"day": now, "by": _who(by)}
            if star:
                task["last"]["star"] = star
            if task["every"]:
                task["last"].update(before=task["day"], who=list(task["who"]))
                due = date.fromisoformat(task["day"])
                start = date.fromisoformat(task["start"])
                task["day"] = _after(start, task["every"], max(today, due)).isoformat()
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

    def take_task(self, key: Any, who: Any) -> None:
        self.task(key)["who"] = _people(who)

    def add_word(self, key: Any, text: Any, by: str, today: date) -> None:
        """En kommentar til opgaven."""
        words = self.task(key)["words"]
        if not (said := str(text or "").strip()[:500]):
            raise BookError("note")
        words.append({"by": _who(by), "text": said, "day": today.isoformat()})
        del words[:-MAX_WORDS]

    def remove_task(self, key: Any) -> None:
        self.task(key)
        del self.tasks[key]

    def all_tasks(self) -> list[dict[str, Any]]:
        """Det, der haster mest, øverst, og det, der er lavet, nederst."""
        rows = [{"id": k, **t} for k, t in self.tasks.items()]
        rows.sort(key=lambda t: (t["day"] or "9999", not t["high"], t["made"]))
        done = sorted((t for t in rows if t["done"]), key=lambda t: t["done"], reverse=True)
        return [t for t in rows if not t["done"]] + done

    # --- stjerner --------------------------------------------------------------------------

    def _award(self, key: str, by: str, turn: list[str], today: date) -> str:
        """Stjernerne går til barnet, der gjorde det, eller til det, der havde opgaven.
        Svarer med linjens id."""
        task, kids = self.tasks[key], self.settings["kids"]
        who = next((w for w in [_who(by), *turn] if w in kids), "")
        if not task["stars"] or not who:
            return ""
        star = new_id()
        self.stars.append(
            {
                "id": star, "who": who, "stars": task["stars"], "text": task["text"],
                "day": today.isoformat(), "task": key, "wait": self.settings["star_check"],
            }
        )  # fmt: skip
        if len(self.stars) > MAX_STARS:
            self._fold()
        return star

    def _fold(self) -> None:
        """Læg de ældste linjer sammen til én for hvert barn."""
        old, new = self.stars[: MAX_STARS // 2], self.stars[MAX_STARS // 2 :]
        sums: dict[str, int] = {}
        for row in old:
            if not row["wait"]:
                sums[row["who"]] = sums.get(row["who"], 0) + row["stars"]
        first = {"text": "", "day": old[-1]["day"], "task": "", "wait": False}
        folded = [{"id": new_id(), "who": w, "stars": n, **first} for w, n in sums.items()]
        self.stars = [*folded, *(r for r in old if r["wait"]), *new]

    def _regret(self, key: str) -> None:
        """Opgaven var alligevel ikke lavet, så de stjerner, den gav sidst, går tilbage."""
        star = (self.tasks[key]["last"] or {}).get("star")
        self.stars = [r for r in self.stars if not star or r["id"] != star]

    def balance(self, who: str) -> int:
        return sum(r["stars"] for r in self.stars if r["who"] == who and not r["wait"])

    def grown(self, by: str) -> None:
        """Kun en voksen må det her."""
        if by in self.settings["kids"]:
            raise BookError("adult")

    def approve(self, key: Any, ok: bool, by: str) -> None:
        self.grown(by)
        row = next((r for r in self.stars if r["id"] == key and r["wait"]), None)
        if row is None:
            raise BookError("gone")
        if ok:
            row["wait"] = False
        else:
            self.stars.remove(row)

    def pay(self, who: Any, stars: Any, text: Any, by: str, today: date) -> None:
        """Udbetal eller brug stjerner."""
        self.grown(by)
        count = _whole(stars, 1, 100_000)
        if who not in self.settings["kids"] or not count or count > self.balance(who):
            raise BookError("stars")
        self.stars.append(
            {
                "id": new_id(), "who": who, "stars": -count, "text": _text(text),
                "day": today.isoformat(), "task": "", "wait": False,
            }
        )  # fmt: skip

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
        start = _day(raw.get("start")) if task["every"] else None
        task.update(status=status, done=done, words=words, made=made, last=last or None)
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
        for name in ("waste_hour", "morning", "task_hour"):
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
        for name in ("parcels", "hide", "track", "overview", "tasks", "dinner", "dinner_own",
                     "voice", "star_check"):  # fmt: skip
            if name in raw:
                new[name] = bool(raw[name])
        if "kids" in raw:
            new["kids"] = _people(raw["kids"] or [])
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
            for key, task in raw.tasks.items():
                if not ROW_ID.match(key):
                    raise BookError("backup")
                book.tasks[key] = book._old_task(task, today)
            for day in raw.out:
                book.put_out(day)
            for row in raw.stars[-MAX_STARS:]:
                who, day = _who(row["who"]), _day(row["day"])
                count = _whole(row["stars"], -100_000, 100_000)
                if not who or not day or not count or not ROW_ID.match(row["id"]):
                    raise BookError("backup")
                task = row["task"] if ROW_ID.match(str(row["task"])) else ""
                keep = {"id": row["id"], "text": _text(row["text"], 200), "wait": bool(row["wait"])}
                book.stars.append({**keep, "who": who, "day": day, "stars": count, "task": task})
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
        if not self.stars:  # to konti kan ikke lægges sammen uden at tælle noget to gange
            self.stars = deepcopy(other.stars)
        self.parcels, self.notes, self.tasks = parcels, notes, tasks
