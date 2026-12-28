"""Forstå pakker, affald og aftaler fra andre integrationer. Kender ikke Home Assistant."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta, tzinfo
from typing import Any

# De fælles ord fra ha-parcel-integrations. Rækkefølgen er den, skærmen viser dem i
STATUSES = (
    "at_pickup_point", "out_for_delivery", "problem", "returning", "in_transit", "registered",
    "unknown", "delivered",
)  # fmt: skip
TRACK17 = {
    "ready to be picked up": "at_pickup_point",
    "ready_to_be_picked_up": "at_pickup_point",
    "in transit": "in_transit",
    "delivered": "delivered",
    "not found": "registered",
    "undelivered": "problem",
    "expired": "problem",
    "alert": "problem",
    "returned": "returning",
}
WASTE_PLATFORMS = ("waste_collection_schedule", "affalddk", "renoweb", "afvalbeheer")
WASTE_NAME = re.compile(r"affald|skrald|renovation|waste|trash|garbage|recycling|abfall|avfall")
WASTE_EVENT = re.compile(r"🗑|affald|skrald|tømning|waste|garbage|trash|recycling|bins? day")


def _text(value: Any, size: int = 120) -> str:
    return " ".join(str(value).split())[:size] if isinstance(value, str | int) else ""


def day_of(value: Any, zone: tzinfo) -> tuple[date | None, str]:
    """("2027-01-02" eller et tidspunkt) til (dag, "HH:MM"). Tiden er tom for en hel dag."""
    if isinstance(value, datetime):
        when: datetime | date = value
    elif isinstance(value, date):
        return value, ""
    else:
        text = str(value or "")
        try:
            if len(text) == 10:
                return date.fromisoformat(text), ""
            when = datetime.fromisoformat(text)
        except ValueError:
            return None, ""
    local = when.astimezone(zone) if when.tzinfo else when
    return local.date(), f"{local:%H:%M}"


def parcels(attributes: Mapping[str, Any], zone: tzinfo) -> list[dict[str, Any]]:
    """Pakkerne i en sensors "parcels", som GLS, PostNord, DAO, Bring og mange andre har."""
    rows = attributes.get("parcels")
    out = []
    for row in rows if isinstance(rows, list | tuple) else []:
        if not isinstance(row, Mapping) or not (number := _text(row.get("barcode"), 60)):
            continue
        status = row.get("status") if row.get("status") in STATUSES else "unknown"
        if row.get("delivered") is True:
            status = "delivered"
        day, start = day_of(row.get("planned_from"), zone)
        _, end = day_of(row.get("planned_to"), zone)
        done, _ = day_of(row.get("delivered_at"), zone)
        url = _text(row.get("url"), 500)
        out.append(
            {
                "carrier": _text(row.get("carrier"), 40),
                "number": number,
                "name": _text(row.get("contents")) or _text(row.get("sender")),
                "status": status,
                "day": day.isoformat() if day else None,
                "from": start,
                "to": end if end not in ("23:59", "00:00") else "",
                "place": _text(row.get("pickup_point")),
                "url": url if url.startswith("https://") else "",
                "delivered": done.isoformat() if done else None,
            }
        )
    return out


def track17(rows: Any) -> list[dict[str, Any]]:
    """Pakkerne fra Home Assistants 17TRACK."""
    out = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, Mapping) or not (number := _text(row.get("tracking_number"), 60)):
            continue
        out.append(
            {
                "carrier": "17TRACK",
                "number": number,
                "name": _text(row.get("friendly_name")),
                "status": TRACK17.get(str(row.get("status")).casefold(), "unknown"),
                "day": None,
                "from": "",
                "to": "",
                "place": _text(row.get("location")),
                "url": f"https://t.17track.net/en#nums={number}",
                "delivered": str(row.get("timestamp") or "")[:10] or None,
            }
        )
    return out


def merge(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Den samme pakke kan stå hos fragtfirmaet, i en samlet sensor og hos 17TRACK."""
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = re.sub(r"\W", "", row["number"]).upper()
        old = out.get(key)
        if old is None:
            out[key] = {**row, "id": key}
            continue
        # En kendt tilstand slår en ukendt, og ellers fylder den nye kun hullerne
        unsure = old["status"] in ("unknown", "registered") and row["status"] != "unknown"
        if unsure or row["status"] == "delivered":
            old["status"] = row["status"]
        for name, value in row.items():
            if value and not old.get(name):
                old[name] = value
    return list(out.values())


def looks_like_waste(entity_id: str, name: str, platform: str) -> bool:
    return platform in WASTE_PLATFORMS or bool(WASTE_NAME.search(f"{entity_id} {name}".casefold()))


def is_waste_event(summary: str) -> bool:
    return bool(WASTE_EVENT.search(summary.casefold()))


def waste_day(state: Any, attributes: Mapping[str, Any], today: date) -> list[tuple[date, str]]:
    """Tømmedage fra en sensor: datoer i attributterne, en dato eller et antal dage."""
    name = _text(attributes.get("friendly_name"))
    dates = []
    for key, value in attributes.items():
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(key)):
            with contextlib.suppress(ValueError):  # ligner en dato, men er det ikke
                dates.append((date.fromisoformat(key), _text(value) or name))
    if dates:
        return sorted(dates)
    for value in (attributes.get("next_date"), attributes.get("date"), state):
        found = re.search(r"\d{4}-\d{2}-\d{2}", str(value or ""))
        if found:
            try:
                return [(date.fromisoformat(found[0]), name)]
            except ValueError:
                continue
    text = str(state).strip()
    if re.fullmatch(r"\d{1,3}", text):
        return [(today + timedelta(days=int(text)), name)]
    return []


def spread(event: Mapping[str, Any], first: date, last: date, zone: tzinfo) -> list[dict[str, Any]]:
    """En aftale til de dage, den varer, inden for det, der vises."""
    start, begins = day_of(event.get("start"), zone)
    end, ends = day_of(event.get("end"), zone)
    if start is None:
        return []
    end = end or start
    # En heldagsaftale slutter dagen efter, og en, der slutter kl. 00.00, gør det samme
    if end > start and ends in ("", "00:00"):
        end -= timedelta(days=1)
        ends = "" if not begins else "24:00"
    out = []
    day = max(start, first)
    while day <= min(end, last):
        out.append(
            {
                "day": day.isoformat(),
                "title": _text(event.get("summary"), 200),
                "place": _text(event.get("location"), 200),
                "from": begins if day == start else "",
                "to": ends if day == end and begins else "",
                "all_day": not begins or start < day < end,
            }
        )
        day += timedelta(days=1)
    return out


def rain(forecast: Any, now: datetime, hours: int = 12) -> str | None:
    """Klokkeslættet for den første regn i de næste timer, fra en time-for-time-udsigt."""
    for row in forecast if isinstance(forecast, list) else []:
        try:
            when = datetime.fromisoformat(row["datetime"])
            amount = float(row.get("precipitation") or 0)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if when.tzinfo is None:
            continue
        if amount >= 0.3 and now - timedelta(hours=1) < when <= now + timedelta(hours=hours):
            return max(when, now).isoformat()
    return None
