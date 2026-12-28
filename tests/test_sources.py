"""Pakker, affald og aftaler fra andre integrationer."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.postmate.sources import (
    day_of,
    is_waste_event,
    looks_like_waste,
    merge,
    parcels,
    rain,
    spread,
    track17,
    waste_day,
)

DK = ZoneInfo("Europe/Copenhagen")
DAY = date(2026, 12, 28)


def parcel(**x):
    """Formatet, GLS, PostNord, DAO, Bring og mange andre deler."""
    base = {"carrier": "GLS", "barcode": "123 456", "sender": "Butik", "contents": None}
    more = {"status": "out_for_delivery", "delivered": False, "delivered_at": None, "raw": {}}
    window = {"planned_from": "2026-12-28T09:00:00Z", "planned_to": "2026-12-28T11:30:00Z"}
    return {**base, **more, **window, "pickup_point": None, "url": "https://x.dk/1", **x}


def test_faelles_pakkeformat() -> None:
    (row,) = parcels({"parcels": [parcel()]}, DK)
    assert (row["name"], row["status"], row["day"]) == ("Butik", "out_for_delivery", "2026-12-28")
    assert (row["from"], row["to"]) == ("10:00", "12:30")
    rows = [
        parcel(contents="Sko", status="nyt", url="javascript:x"),
        parcel(delivered=True, delivered_at="2026-12-28T23:30:00Z"),
        parcel(barcode=None),
        "x",
    ]
    odd, done = parcels({"parcels": rows}, DK)
    assert odd["name"] == "Sko" and odd["status"] == "unknown" and odd["url"] == ""
    assert done["status"] == "delivered" and done["delivered"] == "2026-12-29"
    assert parcels({"parcels": 3}, DK) == [] and parcels({}, DK) == []


def test_17track_og_dubletter() -> None:
    rows = [
        {"tracking_number": "123456", "friendly_name": "Sko", "status": "Ready to be Picked Up"},
        {"tracking_number": None},
    ]
    found = track17(rows)
    assert found[0]["status"] == "at_pickup_point" and len(found) == 1
    gls = parcels({"parcels": [parcel(status="registered", sender=None)]}, DK)
    (row,) = merge([*gls, *gls, *found])
    assert row["name"] == "Sko" and row["status"] == "at_pickup_point" and row["id"] == "123456"
    assert row["carrier"] == "GLS"


def test_affald() -> None:
    assert looks_like_waste("calendar.x", "Hjemme", "waste_collection_schedule")
    assert looks_like_waste("sensor.affald_rest", "Rest", "mqtt")
    assert not looks_like_waste("calendar.arbejde", "Arbejde", "caldav")
    assert is_waste_event("🗑️ Skrald: Rest, Mad") and not is_waste_event("Tandlæge")
    dates = {"2027-01-07": "Mad", "2027-01-02": "Mad", "friendly_name": "x"}
    assert waste_day("on Sat", dates, DAY)[0] == (date(2027, 1, 2), "Mad")
    assert waste_day("", {"2027-13-40": "Mad"}, DAY) == []
    name = {"friendly_name": "Rest"}
    assert waste_day("2027-01-05", name, DAY) == [(date(2027, 1, 5), "Rest")]
    assert waste_day("3", name, DAY) == [(date(2026, 12, 31), "Rest")]
    assert waste_day("unavailable", name, DAY) == [] == waste_day("2027-99-99", name, DAY)


@pytest.mark.parametrize(
    ("start", "end", "days"),
    [
        # Heldags: slutter dagen efter i kalenderen
        ("2026-12-29", "2026-12-30", [("2026-12-29", "", "", True)]),
        # Begyndt før i dag og varer ved
        ("2026-12-20", "2026-12-30", [("2026-12-28", "", "", True), ("2026-12-29", "", "", True)]),
        (
            "2026-12-28T18:00:00+01:00",
            "2026-12-28T20:00:00+01:00",
            [("2026-12-28", "18:00", "20:00", False)],
        ),
        # Hen over midnat, og en, der slutter præcis ved midnat
        (
            "2026-12-28T22:00:00+01:00",
            "2026-12-29T02:00:00+01:00",
            [("2026-12-28", "22:00", "", False), ("2026-12-29", "", "02:00", False)],
        ),
        (
            "2026-12-28T22:00:00+01:00",
            "2026-12-29T00:00:00+01:00",
            [("2026-12-28", "22:00", "24:00", False)],
        ),
        ("2027-02-01", "2027-02-02", []),
        ("nej", "", []),
    ],
)
def test_aftaler_over_flere_dage(start, end, days) -> None:
    event = {"start": start, "end": end, "summary": "X"}
    rows = spread(event, DAY, date(2027, 1, 3), DK)
    assert [(r["day"], r["from"], r["to"], r["all_day"]) for r in rows] == days


def test_tid_og_regn() -> None:
    assert day_of("2026-12-28T23:30:00Z", DK) == (date(2026, 12, 29), "00:30")
    now = datetime(2026, 12, 28, 12, tzinfo=UTC)
    rows = [
        {"datetime": "2026-12-28T08:00:00+00:00", "precipitation": 5},
        {"datetime": "2026-12-28T13:00:00+00:00", "precipitation": 0.1},
        {"datetime": "x"},
        {"datetime": "2026-12-28T15:00:00+00:00", "precipitation": 1.2},
    ]
    assert rain(rows, now) == "2026-12-28T15:00:00+00:00"
    assert rain(rows[:2], now) is None and rain(None, now) is None
