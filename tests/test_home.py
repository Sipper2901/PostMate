"""Gaveidéer, sygedage, kæledyr og barnepigens flueben."""

import json
from datetime import date, datetime, timedelta

import pytest
from test_game import KID, TODAY, press
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import CARED, FED
from custom_components.postmate.sitter import job_rows

NOW = datetime(2027, 1, 4, 7, 30)
NAMES = {ANNA: "Anna", BO: "Bo Jensen", KID: "Emil"}


def test_gaver_er_en_hemmelighed() -> None:
    book = Book()
    to_bo = book.save_gift({"who": BO, "text": "Bog", "price": "149,5"}, ANNA, NAMES)
    by_name = book.save_gift({"name": "Bo", "text": "Kniv"}, ANNA, NAMES)
    outside = book.save_gift({"name": "Farmor", "text": "Te"}, "", NAMES)
    see = {w: {g["id"] for g in book.show_gifts(w, NAMES)} for w in (ANNA, BO, "")}
    assert see == {ANNA: {to_bo, by_name, outside}, BO: {outside}, "": {outside}}
    for work in (
        lambda: book.remove_gift(to_bo, BO, NAMES),
        lambda: book.got_gift(by_name, True, BO, NAMES, TODAY),
        lambda: book.save_gift({"id": to_bo, "name": "Farmor", "text": "x"}, BO, NAMES),
    ):
        with pytest.raises(BookError, match="^gone$"):
            work()
    for raw, why in (
        ({"who": BO, "text": "Bil"}, "gift_self"), ({"name": "Eva"}, "gift"), ({}, "name"),
        ({"name": "Eva", "text": "x", "url": "javascript:alert(1)"}, "url"),
        ({"name": "Eva", "text": "x", "price": "nan"}, "number"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=f"^{why}$"):
            book.save_gift(raw, BO, NAMES)
    book.got_gift(to_bo, True, ANNA, NAMES, TODAY)
    assert [g["text"] for g in book.ideas("Bo Jensen")] == ["Kniv"]
    copy = Book.restore(json.loads(json.dumps(book.dump())), TODAY)
    assert copy.gifts == book.gifts
    copy.add_missing(book)
    assert copy.gifts == book.gifts


def test_sygedage() -> None:
    book = Book()
    book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})
    kid, mine = book.start_sick(KID, ANNA, NOW), book.start_sick(ANNA, ANNA, NOW)
    assert book.start_sick(KID, BO, NOW) == kid
    assert {s["id"] for s in book.show_sick(KID)} == {kid} and len(book.show_sick(BO)) == 2
    later = book.note_sick(kid, {"heat": "39,44", "at": "2027-01-04T07:00"}, ANNA, NOW)
    book.note_sick(kid, {"med": "Panodil", "at": "2027-01-03T20:00"}, KID, NOW)
    assert [r["heat"] for r in book.sick[kid]["rows"]] == [None, 39.4]
    assert book.sick[kid]["since"] == "2027-01-03"
    for raw, why in (
        ({}, "sick"), ({"heat": 60}, "heat"), ({"heat": "varm"}, "heat"),
        ({"heat": 38, "at": "2027-01-04T09:00"}, "time"), ({"heat": 38, "at": "x"}, "time"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=f"^{why}$"):
            book.note_sick(kid, raw, ANNA, NOW)
    with pytest.raises(BookError, match="^gone$"):
        book.note_sick(mine, {"heat": 38}, KID, NOW)
    for work in (lambda: book.remove_sick(kid, KID), lambda: book.start_sick(BO, KID, NOW)):
        with pytest.raises(BookError, match="^adult$"):
            work()
    book.well(kid, True, BO, NOW)
    again = book.start_sick(KID, ANNA, NOW)
    with pytest.raises(BookError, match="^sick_twice$"):
        book.well(kid, False, BO, NOW)
    book.remove_sick_row(kid, later, BO)
    copy = Book.restore(json.loads(json.dumps(book.dump())), TODAY)
    assert copy.sick == book.sick
    book.remove_sick(again, ANNA)
    book.add_missing(copy)
    assert again in book.sick


def test_kaeledyr() -> None:
    book = Book()
    key = book.save_pet({"name": "Fido", "kind": "drage", "meals": ["17:00", "07:00", ""]}, NOW)
    assert book.pets[key]["kind"] == "other"
    book.feed(key, "2027-01-04T07:00", True, KID, NOW)
    book.feed(key, "2027-01-04T07:00", True, BO, NOW)  # den første tæller
    assert book.show_pets(NOW.date())[0]["today"][0] == {
        "meal": "2027-01-04T07:00", "at": "07:30", "by": KID,
    }  # fmt: skip
    for meal in ("2027-01-01T07:00", "2027-01-04T08:00", None):
        with pytest.raises(BookError, match="^gone$"):
            book.feed(key, meal, True, BO, NOW)
    worm = book.save_care(key, {"kind": "worm", "day": "2027-01-10", "every": 1})
    once = book.save_care(key, {"kind": "vet", "day": "2027-03-01"})
    told = [n for n in range(12) if book.care_news(date(2027, 1, 1) + timedelta(days=n))]
    assert told == [2, 9]
    book.cared(key, worm, date(2027, 1, 31))
    book.cared(key, once, date(2027, 1, 31))
    assert [(c["id"], c["day"]) for c in book.pets[key]["cares"]] == [
        (worm, "2027-02-28"), (once, ""),
    ]  # fmt: skip
    copy = Book.restore(json.loads(json.dumps(book.dump())), TODAY)
    assert copy.pets == book.pets
    book.tidy(date(2027, 2, 27))
    assert not book.pets[key]["fed"]
    for raw, why in (
        ({"name": ""}, "name"), ({"name": "x", "meals": ["now"]}, "time"),
        ({"name": "x", "phone": "ring"}, "phone"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=f"^{why}$"):
            book.save_pet(raw, NOW)


async def test_dyret_og_gaven_paa_telefonen(  # noqa: F811
    hass, entry, phones, hass_ws_client, freezer  # noqa: F811
) -> None:  # fmt: skip
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"phones": ["mobile_app_anna", "mobile_app_bo"]})
    key = (await ask(ws, "pet", {"pet": {"name": "Fido", "meals": ["07:00"], "remind": True}}))[
        "result"
    ]["id"]
    mate.book.pets[key]["since"] = "2020-01-01T00:00"
    day = mate.today + timedelta(days=1)
    freezer.move_to(datetime(day.year, day.month, day.day, 7, 29, tzinfo=mate.zone))
    await mate.remind_pets()
    assert not phones["anna"]
    freezer.move_to(datetime(day.year, day.month, day.day, 7, 31, tzinfo=mate.zone))
    await mate.remind_pets()
    await mate.remind_pets()
    assert len(phones["anna"]) == 1
    action = phones["anna"][0].data["data"]["actions"][0]["action"]
    assert action == f"{FED}{key}:{day}T07:00"
    await press(hass, action)
    assert mate.book.pets[key]["fed"]

    care = mate.book.save_care(key, {"kind": "vaccine", "day": day.isoformat(), "every": 12})
    phones["anna"].clear()
    await mate.remind_cares()
    assert "Fido" in phones["anna"][0].data["title"]
    assert [r["icon"] for r in mate.for_today()].count("🐾") == 1
    assert any(r["icon"] == "🐾" for r in mate.week()) and any(
        r["icon"] == "🐾" for r in mate.find()
    )
    for _ in range(2):  # det andet tryk er på en gammel besked
        await press(hass, f"{CARED}{key}:{care}")
    assert mate.book.pets[key]["cares"][0]["day"][:4] == str(day.year + 1)

    # Bo må ikke få at vide, hvad der er tænkt på
    soon = date(1990, day.month, day.day) + timedelta(days=mate.book.settings["birthday_days"])
    mate.book.save_birthday({"name": "Bo", "day": soon.isoformat()})
    mate.book.save_gift({"who": BO, "text": "Kajak"}, ANNA, mate.people)
    phones["anna"].clear()
    phones["bo"].clear()
    await mate.remind_birthdays()
    assert not phones["bo"] and "1 " in phones["anna"][0].data["message"]
    assert "Kajak" not in json.dumps([dict(c.data) for c in phones["anna"]])
    mine, his = (mate.seen_by(mate.public(), who) for who in (ANNA, BO))
    assert len(mine["gifts"]) == 1 and not his["gifts"]
    assert "Kajak" not in json.dumps([mate.public(), mate.find(), mate.week(), mate.for_today()])


async def test_barnepigen_saetter_flueben(hass, entry, hass_client_no_auth) -> None:  # noqa: F811
    mate, client = entry.runtime_data, await hass_client_no_auth()
    mate.book.save_sitter({"jobs": "Børst tænder\n\nGodnat"})
    mate.book.share_sitter(6, mate.now)
    url = mate._sitter_link()["path"]
    first, last = job_rows("Børst tænder\nGodnat")
    page = await (await client.post(url, data={"job": first})).text()
    assert page.count('class="job on"') == 1 and page.count('class="job"') == 1
    assert [bool(x["at"]) for x in mate._sitter_link()["done"]] == [True, False]
    for data in ({"job": "x"}, {}, {"job": "y" * 5000}):
        assert (await client.post(url, data=data)).status == 200
    assert list(mate.book.sitter_link["done"]) == [first] != [last]
    await client.post(url, data={"undo": first})
    assert not mate.book.sitter_link["done"]
    assert (await client.post(url[:-1] + "!", data={"job": first})).status == 404
    mate.book.share_sitter(0, mate.now)
    assert (await client.post(url, data={"job": first})).status == 404
    assert not mate.book.sitter_link


async def test_aftaler_i_ugens_overblik(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.settings["calendars"] = [{"id": "calendar.hjem", "color": ""}]
    today = mate.today

    def day(n: int) -> str:
        return (today + timedelta(days=n)).isoformat()

    mate._events = {"calendar.hjem": [
        {"start": day(1), "end": day(6), "summary": "Ferie"},
        {"start": f"{day(2)}T18:30:00+00:00", "end": f"{day(2)}T19:00:00+00:00", "summary": "Tand"},
        {"start": day(20), "end": day(21), "summary": "Senere"},
        {"start": day(3), "end": day(4)},
    ]}  # fmt: skip
    rows = [r for r in mate.week() if r["icon"] == "📅"]
    assert [(r["text"], r["day"]) for r in rows] == [("Ferie", day(1)), ("Tand", day(2))]
    assert rows[0]["time"] == "" and len(rows[1]["time"]) == 5
