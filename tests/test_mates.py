"""Samspillet med de andre Mate-apps, også når de ikke er her."""

from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)
from test_integration import ask, entry  # noqa: F401

from custom_components.postmate import mates


def delivered(mate, **more):
    parcel = {"name": "PLA & sort", "carrier": "GLS", "status": "delivered", **more}
    mate.book.save_parcel(parcel, mate.today)


async def test_uden_de_andre(hass, entry, hass_ws_client) -> None:  # noqa: F811
    mate = entry.runtime_data
    delivered(mate)
    data = mate.public()
    assert data["mates"] == {} and data["overview"] == [] and not data["can_guests"]
    assert data["parcels"][0]["unpack"] == []
    client = await hass_ws_client(hass)
    assert (await ask(client, "guests"))["error"]["code"] == "guests"


async def test_overblik_fra_de_andre(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    later, note = "2026-12-28T17:00:00+01:00", "Start 17"
    rows = [
        {"id": 1, "icon": "⚡", "text": "Billig strøm", "level": "info"},
        {"id": 2, "icon": "🧺", "text": "Vask kører", "level": "running"},
        {"id": 3, "icon": "🍽️", "text": "Lasagne", "note": note, "level": "today", "when": later},
        {"id": 4, "icon": "🔧", "text": "Skift filter", "level": "now", "url": "/fixmate"},
        {"id": 5},
    ]  # fmt: skip

    def broken():
        raise RuntimeError("nej")

    mates.join(hass, "fixmate", "FixMate", "/fixmate", today=lambda: rows)
    mates.join(hass, "wattmate", "WattMate", "/wattmate", today=broken)
    found = [r["text"] for r in mate.public()["overview"]]
    assert found == ["Skift filter", "Lasagne", "Vask kører", "Billig strøm"]
    calls = async_mock_service(hass, "notify", "p")
    mate.book.set_settings({"phones": ["p"]})
    await mate.good_morning()
    text = calls[0].data["message"]
    assert "🔧 Skift filter" in text and "Lasagne (Start 17)" in text and "Vask" not in text
    mate.book.set_settings({"overview": False})
    assert mate.public()["overview"] == []


async def test_nyt_fra_en_anden_app_naar_skaermen(hass, entry, hass_ws_client) -> None:  # noqa: F811
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "postmate/subscribe"})
    assert not (await client.receive_json()).get("error")
    assert (await client.receive_json())["event"]["overview"] == []
    leave = mates.join(hass, "fixmate", "F", "/f", today=lambda: [{"id": 1, "text": "Filter"}])
    mates.news(hass, "fixmate")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    assert (await client.receive_json())["event"]["overview"][0]["text"] == "Filter"
    leave()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=4))
    for _ in range(3):  # andet kan også sende i mellemtiden
        if not (seen := (await client.receive_json())["event"]["overview"]):
            break
    assert seen == []


async def test_hvad_var_der_i_pakken(hass, entry, hass_ws_client) -> None:  # noqa: F811
    mate = entry.runtime_data
    delivered(mate)
    for app in ("printmate", "fixmate"):
        mates.join(hass, app, app, f"/{app}")
    parcel = mate.public()["parcels"][0]
    assert [x["url"] for x in parcel["unpack"]] == [
        "/printmate?new=PLA%20%26%20sort",
        "/fixmate?new=PLA%20%26%20sort",
    ]
    client = await hass_ws_client(hass)
    assert (await ask(client, "place", {"id": parcel["id"]}))["success"]
    assert "unpack" not in mate.public()["parcels"][0]
    mate.book.tidy(mate.today + timedelta(days=20))
    assert mate.book.placed == {}


@pytest.mark.parametrize("answer", [{"ok": 1}, None])
async def test_gaesteknappen(hass, entry, answer) -> None:  # noqa: F811
    async def guests(data):
        return answer

    mates.join(hass, "menumate", "MenuMate", "", guests=guests)
    assert entry.runtime_data.public()["can_guests"]
    assert await entry.runtime_data.guests() is (answer is not None)


async def test_det_postmate_selv_ved(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.set_settings({"waste": ["calendar.affald"]})
    await mate.refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    mate.book.save_parcel({"name": "Sko", "status": "at_pickup_point", "code": "9999"}, mate.today)
    rows = mates.ask(hass, "today")["postmate"]
    assert [r["id"] for r in rows][0] == "waste" and "Sko" in rows[1]["text"]
    assert "9999" not in str(rows)


async def test_foedselsdage_til_de_andre(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    for days in (2, 20):
        born = (mate.today + timedelta(days=days)).replace(year=1990)
        mate.book.save_birthday({"name": f"P{days}", "day": born.isoformat()})
    [row] = mates.ask(hass, "birthdays")["postmate"]
    assert row["name"] == "P2" and row["days"] == 2 and row["age"] > 30 and "P2" in row["text"]
