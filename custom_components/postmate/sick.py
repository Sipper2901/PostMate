"""Når en er syg: temperatur og medicin time for time, så den anden og lægen kan se forløbet."""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from .fields import BookError, day, new_id, person, text

MAX_SICK, MAX_ROWS = 100, 500
WARM = ((30, 45), (86, 113))  # celsius og fahrenheit
FORM = "%Y-%m-%dT%H:%M"


def _heat(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(str(value).replace(",", "."))
    except ValueError as err:
        raise BookError("heat") from err
    if not math.isfinite(number) or not any(low <= number <= top for low, top in WARM):
        raise BookError("heat")
    return round(number, 1)


def _moment(value: Any) -> str:
    try:
        return f"{datetime.fromisoformat(str(value)).replace(tzinfo=None):{FORM}}"
    except ValueError as err:
        raise BookError("time") from err


class Sick:
    """Den del af bogen, der handler om sygedage."""

    settings: dict[str, Any]

    def open_sick(self, data: Mapping[str, Any]) -> None:
        # {id: {who, since: dagen, until: den dag, det var forbi, by,
        #       rows: [{id, at, heat, med, note, by}]}}
        self.sick: dict[str, dict[str, Any]] = data.get("sick") or {}

    def sees_sick(self, row: Mapping[str, Any], who: str) -> bool:
        """Et barn ser kun sit eget."""
        return who not in self.settings["kids"] or who == row["who"]

    def one_sick(self, key: Any, by: str) -> dict[str, Any]:
        row = self.sick.get(key) if isinstance(key, str) else None
        if row is None or not self.sees_sick(row, by):
            raise BookError("gone")
        return row

    def start_sick(self, who: Any, by: str, now: datetime) -> str:
        """En ny sygdom. Er den allerede begyndt, er det den samme."""
        if not (who := person(who)):
            raise BookError("pupil")
        if not self.sees_sick({"who": who}, by):
            raise BookError("adult")
        for key, row in self.sick.items():
            if row["who"] == who and not row["until"]:
                return key
        if len(self.sick) >= MAX_SICK:
            raise BookError("full")
        self.sick[key := new_id()] = {
            "who": who, "since": now.date().isoformat(), "until": "", "by": by, "rows": [],
        }  # fmt: skip
        return key

    def note_sick(self, key: Any, raw: Mapping[str, Any], by: str, now: datetime) -> str:
        """En måling, noget medicin eller en bemærkning."""
        row = self.one_sick(key, by)
        new = {
            "id": new_id(),
            "at": _moment(raw["at"]) if raw.get("at") else f"{now:{FORM}}",
            "heat": _heat(raw.get("heat")),
            "med": text(raw.get("med"), 120),
            "note": text(raw.get("note"), 300),
            "by": by,
        }
        if new["heat"] is None and not new["med"] and not new["note"]:
            raise BookError("sick")
        # Et ur kan gå lidt forkert, men i morgen er ikke sket endnu
        if new["at"] > f"{now + timedelta(minutes=10):{FORM}}":
            raise BookError("time")
        if len(row["rows"]) >= MAX_ROWS:
            raise BookError("full")
        row["rows"] = sorted([*row["rows"], new], key=lambda r: r["at"])
        row["since"] = min(row["since"], new["at"][:10])
        return new["id"]

    def remove_sick_row(self, key: Any, note: Any, by: str) -> None:
        row = self.one_sick(key, by)
        left = [r for r in row["rows"] if r["id"] != note]
        if len(left) == len(row["rows"]):
            raise BookError("gone")
        row["rows"] = left

    def well(self, key: Any, on: bool, by: str, now: datetime) -> None:
        """Rask igen, eller alligevel ikke."""
        row = self.one_sick(key, by)
        if not on and any(
            r["who"] == row["who"] and not r["until"] for k, r in self.sick.items() if k != key
        ):
            raise BookError("sick_twice")
        row["until"] = now.date().isoformat() if on else ""

    def remove_sick(self, key: Any, by: str) -> None:
        if by and by in self.settings["kids"]:
            raise BookError("adult")
        self.one_sick(key, by)
        del self.sick[key]

    def show_sick(self, who: str) -> list[dict[str, Any]]:
        """Dem, der er syge nu, først, og så de seneste."""
        rows = [{**r, "id": k} for k, r in self.sick.items() if self.sees_sick(r, who)]
        rows.sort(key=lambda r: r["since"], reverse=True)
        return sorted(rows, key=lambda r: bool(r["until"]))

    def restore_sick(self, raw: Sick) -> None:
        for key, row in list(raw.sick.items())[:MAX_SICK]:
            if (
                len(key) != 12
                or not (who := person(row["who"]))
                or not (since := day(row["since"]))
            ):
                raise BookError("backup")
            rows = [
                {
                    "id": text(r["id"], 12) or new_id(), "at": _moment(r["at"]),
                    "heat": _heat(r["heat"]), "med": text(r["med"], 120),
                    "note": text(r["note"], 300), "by": person(r["by"]),
                }
                for r in row["rows"][:MAX_ROWS]
            ]  # fmt: skip
            self.sick[key] = {
                "who": who, "since": since, "until": day(row["until"]) or "",
                "by": person(row["by"]),
                "rows": sorted({r["id"]: r for r in rows}.values(), key=lambda r: r["at"]),
            }  # fmt: skip

    def add_sick(self, other: Sick) -> None:
        """Det fra en backup, der ikke er her i forvejen."""
        ill = {r["who"] for r in self.sick.values() if not r["until"]}
        for key, row in other.sick.items():
            twice = not row["until"] and row["who"] in ill
            if key not in self.sick and not twice and len(self.sick) < MAX_SICK:
                self.sick[key] = row
                if not row["until"]:
                    ill.add(row["who"])
