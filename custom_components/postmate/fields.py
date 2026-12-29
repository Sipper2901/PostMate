"""Det, der er skrevet ind, gjort pænt og tjekket."""

from __future__ import annotations

import re
import uuid
from datetime import date
from typing import Any


class BookError(ValueError):
    """Noget er ikke skrevet rigtigt. Teksten er en nøgle, skærmen oversætter."""


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def text(value: Any, size: int = 80) -> str:
    return " ".join(str(value or "").split())[:size]


def day(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError as err:
        raise BookError("date") from err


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


def people(value: Any) -> list[str]:
    rows = value if isinstance(value, list) else [value]
    return list(dict.fromkeys(who for x in rows[:20] if (who := person(x))))
