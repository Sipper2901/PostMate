"""Medicin: hvem der skal have hvad hvornår, om den er taget, og hvor længe der er til endnu.

En dosis hedder det klokkeslæt, den hører til, fx "2027-01-04T08:00"."""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from .fields import NOW, BookError, clock, day, new_id, person, text, whole

MAX_PILLS, MAX_TIMES = 60, 6
MOST = 10_000  # så mange kan der højst være tilbage
SEEN = 31  # så mange dage huskes det, om den blev taget
LOW = 7  # er der til så få dage, står det i beskeden


def _amount(value: Any, top: float) -> float | None:
    """En halv tablet er også noget."""
    if value in (None, ""):
        return None
    try:
        number = float(str(value).replace(",", "."))
    except ValueError as err:
        raise BookError("number") from err
    if not math.isfinite(number) or not 0 <= number <= top:
        raise BookError("number")
    return round(number, 2)


class Pills:
    """Den del af bogen, der handler om medicin."""

    settings: dict[str, Any]

    def open_pills(self, data: Mapping[str, Any]) -> None:
        # {id: {who, name, dose, times, days (0 er mandag), until, left, per, private, by, since,
        # taken: {dosis: [klokken, så meget der blev brugt]}}}
        self.pills: dict[str, dict[str, Any]] = data.get("pills") or {}

    def sees_pill(self, row: Mapping[str, Any], who: str) -> bool:
        """Den, der skal have den, den, der skrev den ind, og de voksne, når det er et barns."""
        kids = self.settings["kids"]
        return (
            not row["private"]
            or (bool(who) and who in (row["who"], row["by"]))
            or (bool(who) and row["who"] in kids and who not in kids)
        )

    def pill(self, key: Any, by: str) -> dict[str, Any]:
        row = self.pills.get(key) if isinstance(key, str) else None
        if row is None or not self.sees_pill(row, by):
            raise BookError("gone")
        return row

    def save_pill(self, raw: Mapping[str, Any], by: str, now: datetime) -> str:
        """now er lokal tid. Doser fra før nu bliver der ikke mindet om."""
        if by and by in self.settings["kids"]:
            raise BookError("adult")
        key = str(raw.get("id") or "")
        old = self.pill(key, by) if key else {}
        if not key and len(self.pills) >= MAX_PILLS:
            raise BookError("full")
        if not (who := person(raw.get("who"))):
            raise BookError("pupil")
        if not (name := text(raw.get("name"))):
            raise BookError("pill")
        times = raw.get("times")
        times = [clock(t) for t in times[:20]] if isinstance(times, list) else []
        times = sorted({t for t in times if t})
        if not times or NOW in times or len(times) > MAX_TIMES:
            raise BookError("time")
        days = raw.get("days")
        days = sorted({whole(d, 0, 6) for d in days[:7]} - {None}) if isinstance(days, list) else []
        if not days:
            raise BookError("days")
        writer = old.get("by", "") or by
        same = old.get("times") == times and old.get("days") == days
        key = key or new_id()
        self.pills[key] = {
            "who": who, "name": name, "dose": text(raw.get("dose"), 120), "times": times,
            "days": days, "until": day(raw.get("until")) or "",
            "left": _amount(raw.get("left"), MOST), "per": _amount(raw.get("per"), 100) or 1.0,
            # Uden en person bag den, der skriver, ville ingen kunne finde den igen
            "private": bool(raw.get("private")) and bool(writer), "by": writer,
            "since": old["since"] if same else f"{now:%Y-%m-%dT%H:%M}",
            "taken": old.get("taken", {}),
        }  # fmt: skip
        return key

    def remove_pill(self, key: Any, by: str) -> None:
        if by and by in self.settings["kids"]:
            raise BookError("adult")
        self.pill(key, by)
        del self.pills[key]

    @staticmethod
    def doses(row: Mapping[str, Any], when: date) -> list[str]:
        """Dagens doser, også dem, der er taget."""
        at = when.isoformat()
        if when.weekday() not in row["days"] or (row["until"] and at > row["until"]):
            return []
        return [f"{at}T{t}" for t in row["times"]]

    def take_pill(self, key: Any, dose: Any, on: bool, by: str, now: datetime) -> None:
        """Den er taget, eller det er den alligevel ikke. To tryk tæller kun én gang."""
        row, today = self.pill(key, by), now.date()
        if dose not in (*self.doses(row, today - timedelta(days=1)), *self.doses(row, today)):
            raise BookError("gone")
        if on == (dose in row["taken"]):
            return
        if on:
            used = 0.0 if row["left"] is None else min(row["left"], row["per"])
            row["taken"][dose] = [f"{now:%H:%M}", used]
            used = -used
        else:
            used = row["taken"].pop(dose)[1]
        if row["left"] is not None:
            row["left"] = min(MOST, round(row["left"] + used, 2))

    def lasts(self, row: Mapping[str, Any], now: datetime) -> int | None:
        """Så mange hele dage er der til endnu. None: det vides ikke, eller der er nok."""
        if row["left"] is None:
            return None
        left, today = row["left"], now.date()
        for n in range(60):
            when = today + timedelta(days=n)
            if row["until"] and when.isoformat() > row["until"]:
                return None
            left -= row["per"] * sum(d not in row["taken"] for d in self.doses(row, when))
            if left < -1e-6:
                return n
        return None

    def missed(self, row: Mapping[str, Any], now: datetime) -> tuple[int, int]:
        """(taget, i alt) de sidste syv dage, talt fra den blev skrevet ind."""
        clock_now = f"{now:%Y-%m-%dT%H:%M}"
        due = [
            d
            for n in range(7)
            for d in self.doses(row, now.date() - timedelta(days=n))
            if (row["since"] <= d <= clock_now) or d in row["taken"]
        ]
        return sum(d in row["taken"] for d in due), len(due)

    def show_pills(self, who: str, now: datetime) -> list[dict[str, Any]]:
        """Det, den, der ser på, må se."""
        rows = []
        for key, row in self.pills.items():
            if not self.sees_pill(row, who):
                continue
            taken, due = self.missed(row, now)
            rows.append(
                {
                    **{k: v for k, v in row.items() if k not in ("taken", "since")},
                    "id": key,
                    "lasts": self.lasts(row, now),
                    "week": [taken, due],
                    "today": [
                        {"dose": d, "taken": (row["taken"].get(d) or [""])[0]}
                        for d in self.doses(row, now.date())
                    ],
                }  # fmt: skip
            )
        return sorted(rows, key=lambda r: (r["who"], r["name"].casefold()))

    def tidy_pills(self, today: date) -> None:
        old = (today - timedelta(days=SEEN)).isoformat()
        for row in self.pills.values():
            row["taken"] = {d: v for d, v in row["taken"].items() if d >= old}

    def restore_pills(self, raw: Pills) -> None:
        for key, row in list(raw.pills.items())[:MAX_PILLS]:
            if len(key) != 12:
                raise BookError("backup")
            since = datetime.fromisoformat(row["since"])
            mine = person(row["by"])
            new = self.pills.pop(self.save_pill({**row, "id": ""}, mine, since))
            for dose, (at, used) in list(row["taken"].items())[-SEEN * MAX_TIMES :]:
                when = f"{datetime.fromisoformat(dose):%Y-%m-%dT%H:%M}"
                new["taken"][when] = [clock(at), _amount(used, 100) or 0.0]
            self.pills[key] = new

    def add_pills(self, other: Pills) -> None:
        """Det fra en backup, der ikke er her i forvejen."""
        have = {(r["who"], r["name"].casefold()) for r in self.pills.values()}
        for key, row in other.pills.items():
            if key not in self.pills and (row["who"], row["name"].casefold()) not in have:
                if len(self.pills) < MAX_PILLS:
                    self.pills[key] = row
