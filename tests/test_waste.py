"""Tømmedage fra kommunernes selskaber og efter ens egen plan."""

from datetime import date

import pytest

from custom_components.postmate import waste

DAY = date(2026, 12, 28)


def test_egen_plan() -> None:
    plans = [
        {"name": "Rest", "start": "2026-01-01", "weeks": 2},
        {"name": "Pap", "start": "2027-01-04", "weeks": 4},
        {"name": "Flyttet", "start": "2026-12-30", "weeks": 0},
        {"name": "Forbi", "start": "2026-12-01", "weeks": 0},
    ]
    rows = waste.planned(plans, DAY, date(2027, 2, 3))
    assert [(d.isoformat(), n) for d, n in rows] == [
        ("2026-12-30", "Flyttet"),
        ("2026-12-31", "Rest"),
        ("2027-01-04", "Pap"),
        ("2027-01-14", "Rest"),
        ("2027-01-28", "Rest"),
        ("2027-02-01", "Pap"),
    ]
    today = [{"name": "I dag", "start": "2026-12-14", "weeks": 1}]
    assert waste.planned(today, DAY, DAY) == [(DAY, "I dag")]


async def test_kommuner(hass, aioclient_mock) -> None:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    http = async_get_clientsession(hass)

    async def days(town):
        rows = await waste.collections(http, town, "7", DAY, first=True)
        return [(d.isoformat(), n) for d, n in rows]

    title = {"type": "adresse", "id": "7", "titel": "Testvej 1, 8000 Aarhus C"}
    aioclient_mock.get(waste.ADDRESS, json={"fund": [title, {"type": "vej"}]})
    found = await waste.search(http, "Aarhus", "8000", "Testvej", "1")
    assert found == [{"id": "7", "name": "Testvej 1, 8000 Aarhus C"}]
    loads = [
        {"date": "2027-01-02T00:00:00", "fractions": ["Restaffald", "Madaffald"]},
        {"date": "2026-12-01T00:00:00", "fractions": ["Forbi"]},
    ]
    aioclient_mock.get(f"{waste.AARHUS}/7", json=[{"plannedLoads": loads}])
    assert await days("Aarhus") == [("2027-01-02", "Madaffald"), ("2027-01-02", "Restaffald")]

    both = [
        {"addressID": 7, "displayName": "Testvej 1, 4000 Roskilde"},
        {"addressID": 8, "displayName": "Testvej 1, 4040 Jyllinge"},
    ]
    aioclient_mock.post(f"{waste.PERFECT}/searchExternalAddresses", json={"result": both})
    found = await waste.search(http, "Roskilde", "4000", "Testvej", "1")
    assert [r["id"] for r in found] == ["7"]
    aioclient_mock.post(f"{waste.PERFECT}/fetchAddressAndSaveToDb", json={})
    rows = [{"date": "2027-01-05", "fractions": [{"fractionName": "Papir"}]}]
    aioclient_mock.post(f"{waste.PERFECT}/getAddressCollections", json={"result": rows})
    assert await days("Roskilde") == [("2027-01-05", "Papir")]

    aioclient_mock.get(f"{waste.VESTFOR}/Home/MinSide", text="ok")
    rows = [{"start": "2027-01-06T00:00:00", "title": "Plast"}]
    aioclient_mock.get(f"{waste.VESTFOR}/Adresse/ToemmeDates", json=rows)
    assert await days("Herlev") == [("2027-01-06", "Plast")]

    rows = {"collections": [{"dates": ["2027-01-07"], "fraction": {"name": "Glas"}}]}
    aioclient_mock.get(f"https://{waste.NOMI}/address/7/collections", json=rows)
    assert await days("Skive") == [("2027-01-07", "Glas")]

    page = """<div class="x calendar-waste-date"><div class="date">
      Torsdag, 7. januar 2027
      Restaffald
      Madaffald</div></div><div>12. januar</div>"""
    aioclient_mock.get(waste.KK_DAYS, text=page)
    assert await days("København") == [("2027-01-07", "Madaffald"), ("2027-01-07", "Restaffald")]


async def test_naar_tjenesten_aendrer_sig(hass, aioclient_mock) -> None:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    http = async_get_clientsession(hass)
    aioclient_mock.get(f"{waste.AARHUS}/7", json=[])
    with pytest.raises(waste.WasteError, match="shape"):
        await waste.collections(http, "Aarhus", "7", DAY)
    aioclient_mock.get(f"{waste.AARHUS}/8", status=500)
    with pytest.raises(waste.WasteError, match="500"):
        await waste.collections(http, "Aarhus", "8", DAY)
    with pytest.raises(waste.WasteError, match="town"):
        await waste.search(http, "Atlantis", "1", "x", "1")


def test_dato_uden_aar() -> None:
    page = '<div class="calendar-waste-date">Mandag, 4. januar\nRest</div>'
    assert waste.parse_kk(page, DAY) == [(date(2027, 1, 4), "Rest")]
