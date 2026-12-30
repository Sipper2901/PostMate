"""Skoleskemaet: hvem der har hvad hvilke dage, og hvad der skal med i tasken.

Et fag står her én gang, også når det er flere dage om ugen. Nogle skoler har lige og ulige uger."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .fields import BookError, clock, day, new_id, person, text, whole

MAX_LESSONS = 200
WEEKS = ("", "even", "odd")


class School:
    """Den del af bogen, der handler om skolen."""

    settings: dict[str, Any]

    def open_school(self, data: Mapping[str, Any]) -> None:
        # {id: {who, name, bag, days (0 er mandag), weeks ("", "even" eller "odd"), at}}
        self.lessons: dict[str, dict[str, Any]] = data.get("lessons") or {}
        self.packed: dict[str, str] = (
            data.get("packed") or {}
        )  # {person: dagen, tasken er klar til}

    def dump_school(self) -> dict[str, Any]:
        return {"lessons": self.lessons, "packed": self.packed}

    def save_lesson(self, raw: Mapping[str, Any]) -> str:
        key = str(raw.get("id") or "")
        if key and key not in self.lessons:
            raise BookError("gone")
        if not key and len(self.lessons) >= MAX_LESSONS:
            raise BookError("full")
        if not (who := person(raw.get("who"))):
            raise BookError("pupil")
        if not (name := text(raw.get("name"))):
            raise BookError("lesson")
        days = raw.get("days")
        days = sorted({whole(d, 0, 6) for d in days[:7]} - {None}) if isinstance(days, list) else []
        if not days:
            raise BookError("days")
        if (weeks := raw.get("weeks") or "") not in WEEKS:
            raise BookError("invalid")
        at = clock(raw.get("at"))
        if at == "now":
            raise BookError("time")
        key = key or new_id()
        self.lessons[key] = {
            "who": who, "name": name, "bag": text(raw.get("bag"), 200), "days": days,
            "weeks": weeks, "at": at,
        }  # fmt: skip
        return key

    def remove_lesson(self, key: Any) -> None:
        if self.lessons.pop(key, None) is None:
            raise BookError("gone")

    def school_day(self, when: date) -> list[dict[str, Any]]:
        """Dagens fag, det tidligste først. I ferien er der ingen."""
        if when.isoformat() <= (self.settings["school_off"] or ""):
            return []
        week = "odd" if when.isocalendar().week % 2 else "even"
        rows = [
            {"id": key, **row}
            for key, row in self.lessons.items()
            if when.weekday() in row["days"] and row["weeks"] in ("", week)
        ]
        return sorted(rows, key=lambda r: (r["who"], r["at"] or "99", r["name"].casefold()))

    def bags(self, when: date) -> dict[str, list[dict[str, Any]]]:
        """{person: fagene, der skal noget med til}. Er tasken pakket, er personen her ikke."""
        out: dict[str, list[dict[str, Any]]] = {}
        for row in self.school_day(when):
            if row["bag"] and self.packed.get(row["who"], "") < when.isoformat():
                out.setdefault(row["who"], []).append(row)
        return out

    def pack_bag(self, who: Any, when: Any, today: date, on: bool = True) -> None:
        """Tasken er pakket til den dag, eller det er den alligevel ikke."""
        at = day(when)
        if at not in (today.isoformat(), (today + timedelta(days=1)).isoformat()):
            raise BookError("date")
        if who not in {row["who"] for row in self.lessons.values()}:
            raise BookError("gone")
        if on:
            self.packed[who] = max(at, self.packed.get(who, ""))
        elif self.packed.get(who) == at:
            del self.packed[who]

    def restore_school(self, raw: School) -> None:
        for key, row in list(raw.lessons.items())[:MAX_LESSONS]:
            if len(key) != 12:
                raise BookError("backup")
            self.lessons[key] = self.lessons.pop(self.save_lesson({**row, "id": ""}))
        self.packed = {who: at for who, d in raw.packed.items() if person(who) and (at := day(d))}

    def add_lessons(self, other: School) -> None:
        """Det fra en backup, der ikke er her i forvejen."""
        have = {(r["who"], r["name"].casefold(), *r["days"]) for r in self.lessons.values()}
        for key, row in other.lessons.items():
            if key in self.lessons or (row["who"], row["name"].casefold(), *row["days"]) in have:
                continue
            if len(self.lessons) < MAX_LESSONS:
                self.lessons[key] = row
