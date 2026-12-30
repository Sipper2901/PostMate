"""Afhentningsfrist, pakkeshoppen i nærheden, stjerner, rejse, gæster, kom i gang og stemmen."""

from datetime import date, timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service
from test_integration import entry  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import STAR_OK
from custom_components.postmate.game import MAX_STARS

TODAY = date(2026, 12, 28)
KID, MUM = "person.ida", "person.mor"


def parcel(**more):
    raw = {"name": "Sko", "number": "ABC123456", "status": "at_pickup_point", "place": "Netto"}
    return {**raw, **more}


def test_stjernekontoen() -> None:
    book = Book()
    book.set_settings({"kids": [KID], "star_value": "2,5", "owner_check": ""})
    [key] = book.save_task({"text": "Støvsug", "who": [KID], "stars": 3}, MUM, TODAY)
    assert book.settings["star_value"] == 2.5
    book.move_task(key, "done", KID, TODAY)
    assert book.balance(KID) == 3
    book.move_task(key, "open", KID, TODAY)
    assert book.balance(KID) == 0 and not book.stars
    book.move_task(key, "done", "", TODAY)  # stemmen ved ikke, hvem der taler
    assert book.balance(KID) == 3
    with pytest.raises(BookError, match="adult"):
        book.pay(KID, 1, "", KID, TODAY)
    with pytest.raises(BookError, match="stars"):
        book.pay(KID, 4, "", MUM, TODAY)
    book.pay(KID, 2, "Is", MUM, TODAY)
    assert book.balance(KID) == 1
    again = Book.restore(book.dump(), TODAY)
    assert again.stars == book.stars and again.settings["kids"] == [KID]
    # Et barn kan ikke selv sætte lønnen op
    book.save_task({"id": key, "text": "Støvsug", "stars": 10}, KID, TODAY)
    assert book.task(key)["stars"] == 3
    [own] = book.save_task({"text": "Leg", "stars": 10}, KID, TODAY)
    assert book.task(own)["stars"] == 0


def test_en_voksen_siger_ja() -> None:
    book = Book()
    book.set_settings({"kids": [KID], "star_check": True})
    raw = {"text": "Bord", "who": [KID], "stars": 1, "every": "day"}
    [key] = book.save_task(raw, MUM, TODAY)
    book.move_task(key, "done", KID, TODAY)
    [row] = book.stars
    assert row["wait"] and book.balance(KID) == 0
    with pytest.raises(BookError, match="adult"):
        book.approve(row["id"], True, KID)
    book.approve(row["id"], True, MUM)
    assert book.balance(KID) == 1
    book.undo_task(key)
    assert book.balance(KID) == 0


def test_kontoen_bliver_aldrig_for_lang() -> None:
    book = Book()
    book.set_settings({"kids": [KID], "owner_check": ""})
    [key] = book.save_task({"text": "Bord", "stars": 1, "who": [KID], "every": "day"}, MUM, TODAY)
    for _ in range(MAX_STARS + 50):
        book.move_task(key, "done", KID, TODAY)
    assert book.balance(KID) == MAX_STARS + 50 and len(book.stars) <= MAX_STARS


def test_frist() -> None:
    book = Book()
    row = {"id": "A", "status": "at_pickup_point", "until": "2026-12-30"}
    assert book.hurry([row], TODAY)[0]["left"] == 2
    assert not book.hurry([row], TODAY + timedelta(days=1))
    assert book.hurry([row], TODAY + timedelta(days=2))[0]["left"] == 0
    assert not book.hurry([{**row, "status": "in_transit"}], TODAY)
    book.known["A"] = {"status": "at_pickup_point", "day": "2026-12-23"}
    assert book.hurry([{**row, "until": None}], TODAY)[0]["left"] is None


async def test_beskeder_om_pakken(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    sent = async_mock_service(hass, "notify", "mobile_app_a")
    hass.config.language = "da"
    phones = {"phones": ["mobile_app_a"], "shops": ["zone.netto"]}
    people = {"people": [{"id": MUM, "phone": "mobile_app_a"}]}
    mate.book.set_settings({**phones, **people})
    mate.book.save_parcel(parcel(until="2026-12-28", code="1234"), mate.today)
    await mate.urge()
    assert "ellers bliver den sendt retur" in sent[0].data["title"]
    home = {"latitude": 55.0, "longitude": 12.0}
    hass.states.async_set("zone.netto", "0", {**home, "radius": 100, "friendly_name": "Netto"})
    hass.states.async_set(MUM, "not_home", {"latitude": 55.1, "longitude": 12.0})
    await hass.async_block_till_done()
    assert len(sent) == 1
    hass.states.async_set(MUM, "not_home", {"latitude": 55.002, "longitude": 12.0})
    await hass.async_block_till_done()
    assert "tæt på" in sent[1].data["title"] and "1234" not in str(sent[1].data)
    hass.states.async_set(MUM, "not_home", {"latitude": 55.1, "longitude": 12.0})
    hass.states.async_set(MUM, "Netto", {})
    await hass.async_block_till_done()
    assert len(sent) == 2  # kun én gang om dagen


async def test_godkend_fra_telefonen(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    sent = async_mock_service(hass, "notify", "mobile_app_a")
    mate.book.set_settings({"phones": ["mobile_app_a"], "kids": [KID], "star_check": True})
    [key] = await mate.save_task({"text": "Bord", "stars": 2, "who": [KID]}, MUM)
    await mate.move_task(key, "done", KID)
    await hass.async_block_till_done(wait_background_tasks=True)
    action = sent[-1].data["data"]["actions"][0]["action"]
    assert action.startswith(STAR_OK)
    for _ in range(2):  # to tryk er ét
        hass.bus.async_fire("mobile_app_notification_action", {"action": action})
        await hass.async_block_till_done()
    assert mate.book.balance(KID) == 2


async def test_rejse_og_gaester(hass, entry, monkeypatch) -> None:  # noqa: F811
    mate = entry.runtime_data
    hass.config.language = "da"
    mate.book.set_settings({"plans": [{"name": "Pap", "start": "2026-12-30", "weeks": 2}]})
    mate.book.save_parcel(parcel(), mate.today)
    mate.book.save_task({"text": "Vand blomster"}, "", mate.today)
    lines = await mate.trip(True, date(2027, 1, 5))
    assert lines[0] == "Den 30/12 bliver Pap tømt. Bed en nabo stille det ud."
    assert "Sko" in lines[1] and "på pause" in lines[2] and mate.public()["away"]
    assert Book(mate.book.dump()).away == {"back": "2027-01-05"}
    assert len(await mate.trip(False)) == 1 and not mate.book.away
    assert await mate.party({"adults": 4, "children": 2, "tidy": True}) == [
        "4 opgaver er lagt på tavlen"
    ]
    assert any(t["text"] == "Dæk bord til 6" for t in mate.book.tasks.values())
    assert await mate.party({"adults": 4, "children": 2, "tidy": True}) == []
    assert await mate.party({"adults": 4, "tidy": False}) == []
    monkeypatch.setattr("custom_components.postmate.book.MAX_TASKS", len(mate.book.tasks))
    assert "ikke plads" in (await mate.party({"adults": 9, "tidy": True}))[0]


async def test_kom_i_gang(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    hass.states.async_set("weather.hjem", "sunny", {"friendly_name": "Hjem"})
    rows = {r["id"]: r for r in mate.setup()}
    assert rows["waste"]["value"] == ["calendar.affald"] and not rows["waste"]["done"]
    await mate.use_setup(["waste", "weather", "calendars"])
    assert mate.book.settings["waste"] == ["calendar.affald"]
    assert mate.book.settings["weather"] == "weather.hjem"
    assert all(r["done"] for r in mate.setup())


async def test_stemmen(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    hass.config.language = "da"
    hass.states.async_set(KID, "home", {"friendly_name": "Ida"})
    assert "ingen tømmedage" in await mate.spoken("waste", {})
    mate.book.set_settings(
        {
            "plans": [{"name": "Pap", "start": "2026-12-29", "weeks": 2}],
            "kids": [KID],
            "owner_check": "",
        }
    )
    assert await mate.spoken("waste", {}) == "i morgen bliver Pap tømt."
    await mate.spoken("out", {})
    assert mate.book.out == ["2026-12-29"]
    assert "ingen pakker" in await mate.spoken("parcels", {})
    mate.book.save_parcel(parcel(), mate.today)
    assert await mate.spoken("parcels", {}) == "Sko er klar til afhentning."
    raw = {"text": "Tøm opvaskeren", "who": [KID], "stars": 2, "day": "2026-12-28"}
    mate.book.save_task(raw, MUM, mate.today)
    assert await mate.spoken("tasks", {}) == "I dag: Tøm opvaskeren."
    assert "lavet" in await mate.spoken("done", {"task": "tøm opvaskeren"})
    assert "2 point og er på niveau 1" in await mate.spoken("stars", {"who": "Ida"})
    await mate.spoken("note", {"text": "husk mælk"})
    assert [n["text"] for n in mate.book.notes.values()] == ["Husk mælk"]


def test_fortryd_tager_kun_de_rigtige_stjerner() -> None:
    book = Book()
    book.set_settings({"kids": [KID], "owner_check": ""})
    [key] = book.save_task({"text": "Bord", "stars": 2, "every": "day"}, MUM, TODAY)
    book.move_task(key, "done", KID, TODAY)
    book.move_task(key, "done", MUM, TODAY)  # en voksen får ingen stjerner
    book.undo_task(key)
    assert book.balance(KID) == 2
    book.save_task({"id": key, "text": "Bord", "every": "day"}, MUM, TODAY)
    assert book.task(key)["stars"] == 2  # en ændring uden stjerner lader dem stå


def test_gavens_pris_med_tusinder() -> None:
    from custom_components.postmate.gifts import money  # noqa: PLC0415

    assert [money(x) for x in ("1.500", "1.250,50", "1,250.50", "99,95", 1.234, "", "0.125")] == [
        1500, 1250.5, 1250.5, 99.95, 1.23, None, 0.12,
    ]  # fmt: skip
