"""Det, der er skrevet ind, gjort pænt og tjekket."""

from __future__ import annotations

import re
import uuid
from calendar import monthrange
from datetime import date, timedelta
from typing import Any

EVERY = {"day": 1, "week": 7, "weeks": 14, "month": 0}  # dage mellem to gange
NOW = "now"  # det skal gøres med det samme


class BookError(ValueError):
    """Noget er ikke skrevet rigtigt. Teksten er en nøgle, skærmen oversætter."""


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def text(value: Any, size: int = 80) -> str:
    return " ".join(str(value or "").split())[:size].strip()


def day(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError as err:
        raise BookError("date") from err


def clock(value: Any) -> str:
    """Et klokkeslæt som "17:30", "now", når det haster, eller tomt."""
    if value in (None, "", NOW):
        return value or ""
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?", str(value)):
        raise BookError("time")
    return str(value)[:5]


def moment(value: Any) -> str:
    """Hvornår noget skal ske: "now", en dag, "2027-01-02T17:30" eller tomt."""
    when, _, at = str(value or "").partition("T")
    if when in ("", NOW):
        return when
    at = clock(at)
    if at == NOW:
        raise BookError("time")
    return f"{day(when)}T{at}" if at else day(when) or ""


def after(start: date, every: str, last: date) -> date:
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


def whole(value: Any, low: int, top: int) -> int | None:
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (OverflowError, TypeError, ValueError) as err:
        raise BookError("number") from err
    if not low <= number <= top:
        raise BookError("number")
    return number


def person(value: Any) -> str:
    who = str(value or "")
    return who if re.fullmatch(r"person\.[a-z0-9_]{1,200}", who) else ""


def own_points(value: Any) -> dict[str, int]:
    """Point, der kun gælder for den ene: {person: point}. En tom linje er det samme som ingen."""
    if value in (None, ""):
        return {}
    if not isinstance(value, dict):
        raise BookError("invalid")
    rows = {person(who): whole(n, 0, 1000) for who, n in list(value.items())[:20]}
    return {who: n for who, n in rows.items() if who and n is not None}


def people(value: Any) -> list[str]:
    rows = value if isinstance(value, list) else [value]
    return list(dict.fromkeys(who for x in rows[:20] if (who := person(x))))
