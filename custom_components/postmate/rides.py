"""Hente og bringe: hvem der kører børnene hvornår, og hvem der tager den i dag i stedet.

En tur står her én gang, også når den er flere dage om ugen. Skifter den hænder en enkelt dag, står
det i swaps, så planen er uændret i næste uge."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from .fields import BookError, clock, day, new_id, person, text, whole
from .school import WEEKS

MAX_RIDES = 60
OFF = "off"  # turen er aflyst den dag


class Rides:
    """Den del af bogen, der handler om at hente og bringe."""

    settings: dict[str, Any]

    def open_rides(self, data: Mapping[str, Any]) -> None:
        # {id: {what ("bring" eller "fetch"), name, place, at, days (0 er mandag), weeks,
        #  who (den, der plejer), pause (ikke i skoleferien)}}
        self.rides: dict[str, dict[str, Any]] = data.get("rides") or {}
        # {id: {dag: personen, der tager den i stedet, tom, når ingen har den, eller "off"}}
        self.swaps: dict[str, dict[str, str]] = data.get("swaps") or {}

    def dump_rides(self) -> dict[str, Any]:
        return {"rides": self.rides, "swaps": self.swaps}

    def ride(self, key: Any) -> dict[str, Any]:
        if key not in self.rides:
            raise BookError("gone")
        return self.rides[key]

    def save_ride(self, raw: Mapping[str, Any]) -> str:
        key = str(raw.get("id") or "")
        if key:
            self.ride(key)
        elif len(self.rides) >= MAX_RIDES:
            raise BookError("full")
        if not (name := text(raw.get("name"))):
            raise BookError("ride")
        if (what := raw.get("what")) not in ("bring", "fetch"):
            raise BookError("invalid")
        days = raw.get("days")
        days = sorted({whole(d, 0, 6) for d in days[:7]} - {None}) if isinstance(days, list) else []
        if not days:
            raise BookError("days")
        if (weeks := raw.get("weeks") or "") not in WEEKS:
            raise BookError("invalid")
        if (at := clock(raw.get("at"))) in ("", "now"):
            raise BookError("time")
        key = key or new_id()
        self.rides[key] = {
            "what": what, "name": name, "place": text(raw.get("place")), "at": at, "days": days,
            "weeks": weeks, "who": person(raw.get("who")), "pause": raw.get("pause") is not False,
        }  # fmt: skip
        return key

    def remove_ride(self, key: Any) -> None:
        self.ride(key)
        del self.rides[key]
        self.swaps.pop(key, None)

    def rides_on(self, when: date) -> list[dict[str, Any]]:
        """Dagens ture med den, der har dem lige den dag. usual er den, der plejer."""
        now, week = when.isoformat(), "odd" if when.isocalendar().week % 2 else "even"
        away = now <= (self.settings["school_off"] or "")
        rows = []
        for key, row in self.rides.items():
            if when.weekday() not in row["days"] or row["weeks"] not in ("", week):
                continue
            if away and row["pause"]:
                continue
            who = self.swaps.get(key, {}).get(now, row["who"])
            rows.append({**row, "id": key, "day": now, "usual": row["who"], "off": who == OFF,
                         "who": "" if who == OFF else who})  # fmt: skip
        return sorted(rows, key=lambda r: (r["at"], r["name"].casefold()))

    def ride_on(self, key: Any, when: Any, today: date) -> dict[str, Any]:
        self.ride(key)
        at = day(when)
        if at is None or at < today.isoformat():
            raise BookError("date")
        rows = self.rides_on(date.fromisoformat(at))
        if (row := next((r for r in rows if r["id"] == key), None)) is None:
            raise BookError("gone")
        return row

    def swap_ride(self, key: Any, when: Any, who: Any, today: date) -> dict[str, Any]:
        """Kun den dag: en anden tager den, ingen kan, eller den er aflyst."""
        row = self.ride_on(key, when, today)
        new = OFF if who == OFF else person(who)
        if who and not new:
            raise BookError("person")
        if new == row["usual"]:
            self.swaps.get(key, {}).pop(row["day"], None)
            if not self.swaps.get(key):
                self.swaps.pop(key, None)
        else:
            self.swaps.setdefault(key, {})[row["day"]] = new
        return self.ride_on(key, when, today)

    def tidy_rides(self, today: date) -> None:
        now = today.isoformat()
        kept = {k: {d: w for d, w in row.items() if d >= now} for k, row in self.swaps.items()}
        self.swaps = {k: row for k, row in kept.items() if row and k in self.rides}

    def restore_rides(self, raw: Rides) -> None:
        for key, row in list(raw.rides.items())[:MAX_RIDES]:
            if len(key) != 12:
                raise BookError("backup")
            self.rides[key] = self.rides.pop(self.save_ride({**row, "id": ""}))
            swaps = {
                at: OFF if who == OFF else person(who)
                for d, who in (raw.swaps.get(key) or {}).items()
                if (at := day(d))
            }
            if swaps:
                self.swaps[key] = swaps

    def add_rides(self, other: Rides) -> None:
        """Det fra en backup, der ikke er her i forvejen."""

        def same(row: Mapping[str, Any]) -> tuple[Any, ...]:
            return (row["what"], row["name"].casefold(), row["at"], *row["days"])

        have = {same(r) for r in self.rides.values()}
        for key, row in other.rides.items():
            if key not in self.rides and same(row) not in have and len(self.rides) < MAX_RIDES:
                self.rides[key] = row
