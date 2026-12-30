"""Medicin og pakkelister."""

import json
from datetime import date, datetime, timedelta

import pytest
from test_game import KID, TODAY, press
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import PILL

NOW = datetime(2027, 1, 4, 7, 30)  # en mandag
DAY = list(range(7))
PILL_ROW = {"who": ANNA, "name": "Panodil", "times": ["20:00", "08:00", ""], "days": DAY}


def test_medicin() -> None:
    book = Book()
    book.set_settings({"players": [ANNA, BO], "kids": [KID]})
    key = book.save_pill({**PILL_ROW, "left": "7,5", "per": "0.5"}, ANNA, NOW)
    row = book.pills[key]
    assert row["times"] == ["08:00", "20:00"] and row["left"] == 7.5
    book.take_pill(key, "2027-01-04T08:00", True, BO, NOW)
    book.take_pill(key, "2027-01-04T08:00", True, BO, NOW)  # to tryk er ét
    assert row["left"] == 7 and book.lasts(row, NOW) == 7
    book.take_pill(key, "2027-01-04T08:00", False, "", NOW)
    assert row["left"] == 7.5 and not row["taken"]
    for dose in ("2027-01-02T08:00", "2027-01-05T08:00", "2027-01-04T09:00", None, ["x"]):
        with pytest.raises(BookError, match="gone"):
            book.take_pill(key, dose, True, ANNA, NOW)
    # Den sidste bliver lagt tilbage, som den var
    row["left"] = 0.25
    book.take_pill(key, "2027-01-04T08:00", True, ANNA, NOW)
    assert row["left"] == 0 and book.lasts(row, NOW) == 0
    book.take_pill(key, "2027-01-04T08:00", False, ANNA, NOW)
    assert row["left"] == 0.25
    # En kur, der er slut, før der ikke er mere
    book.save_pill({**PILL_ROW, "id": key, "left": 4, "until": "2027-01-05"}, ANNA, NOW)
    row = book.pills[key]
    assert book.lasts(row, NOW) is None and not book.doses(row, date(2027, 1, 6))
    seen = book.show_pills(BO, NOW)[0]
    assert "taken" not in seen and [d["dose"][11:] for d in seen["today"]] == ["08:00", "20:00"]
    book.take_pill(key, "2027-01-04T08:00", True, ANNA, NOW + timedelta(hours=1))
    assert book.show_pills(BO, NOW + timedelta(hours=1))[0]["week"] == [1, 1]
    copy = Book.restore(json.loads(json.dumps(book.dump())), TODAY)
    assert copy.pills == book.pills
    copy.save_pill({**PILL_ROW, "name": "Vitamin"}, "", NOW)
    book.add_missing(copy)
    book.add_missing(copy)
    assert len(book.pills) == 2
    book.tidy(date(2027, 3, 1))
    assert not book.pills[key]["taken"]


def test_hvem_maa_se_medicinen() -> None:
    book = Book()
    book.set_settings({"players": [ANNA, BO], "kids": [KID]})
    mine = book.save_pill({**PILL_ROW, "private": True}, ANNA, NOW)
    child = book.save_pill({**PILL_ROW, "who": KID, "private": True}, ANNA, NOW)
    open_one = book.save_pill({**PILL_ROW, "private": True}, "", NOW)  # ingen ville kunne finde den
    see = {who: {r["id"] for r in book.show_pills(who, NOW)} for who in (ANNA, BO, KID, "")}
    assert see == {
        ANNA: {mine, child, open_one}, BO: {child, open_one}, KID: {child, open_one},
        "": {open_one},
    }  # fmt: skip
    for work in (
        lambda: book.save_pill({**PILL_ROW, "id": mine}, BO, NOW),
        lambda: book.remove_pill(mine, ""),
        lambda: book.take_pill(mine, "2027-01-04T08:00", True, BO, NOW),
    ):
        with pytest.raises(BookError, match="gone"):
            work()
    for work in (
        lambda: book.save_pill(PILL_ROW, KID, NOW),
        lambda: book.remove_pill(child, KID),
    ):
        with pytest.raises(BookError, match="adult"):
            work()
    book.take_pill(child, "2027-01-04T08:00", True, KID, NOW)


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        ({"who": "x"}, "pupil"), ({"name": " "}, "pill"), ({"times": []}, "time"),
        ({"times": ["now"]}, "time"), ({"times": ["25:00"]}, "time"), ({"days": []}, "days"),
        ({"times": [f"0{n}:00" for n in range(7)]}, "time"), ({"left": "nan"}, "number"),
        ({"left": -1}, "number"), ({"id": "nej"}, "gone"), ({"until": "x"}, "date"),
    ],
)  # fmt: skip
def test_skaev_medicin(raw, why) -> None:
    with pytest.raises(BookError, match=why):
        Book().save_pill({**PILL_ROW, **raw}, ANNA, NOW)


async def test_besked_om_medicin(hass, entry, phones, freezer, hass_ws_client) -> None:  # noqa: F811
    mate = entry.runtime_data
    anna, bo = phones.values()
    zone = mate.zone
    at = datetime(2027, 1, 4, 7, 50, tzinfo=zone)
    freezer.move_to(at)
    mate.book.set_settings({"phones": ["mobile_app_bo"]})
    key = mate.book.save_pill({**PILL_ROW, "left": 3, "dose": "1 tablet"}, ANNA, mate.local)

    async def tick(minutes: int) -> int:
        freezer.move_to(at + timedelta(minutes=minutes))
        await mate.remind_pills()
        await hass.async_block_till_done()
        return len(anna)

    assert [await tick(n) for n in (5, 10, 11, 39, 40, 41, 100)] == [0, 1, 1, 1, 2, 2, 2]
    said = anna[0].data
    assert "Panodil" in said["title"] and "1 tablet" in said["message"]
    assert said["data"]["actions"][0]["action"] == f"{PILL}{key}:2027-01-04T08:00"
    assert not bo
    await press(hass, said["data"]["actions"][0]["action"])
    assert mate.book.pills[key]["left"] == 2
    await press(hass, said["data"]["actions"][0]["action"])
    assert mate.book.pills[key]["left"] == 2
    # En ny med et klokkeslæt, der er gået, minder først i morgen
    mate.book.save_pill({**PILL_ROW, "name": "Ny", "times": ["09:20"]}, ANNA, mate.local)
    count = len(anna)
    assert await tick(101) == count
    # Uden egen telefon får de fælles kun at vide, at det er tid
    mate.book.pills.clear()
    bo.clear()
    mate.book.save_pill(
        {**PILL_ROW, "who": "person.gaest", "times": ["10:00"], "private": True}, ANNA, mate.local
    )
    await tick(130)
    assert len(bo) == 1 and "Panodil" not in str(bo[0].data)


def test_pakkeliste() -> None:
    book = Book()
    book.set_settings({"kids": [KID]})
    raw = {"name": "Skagen", "day": "2027-01-05", "kind": "sun", "people": [ANNA, KID], "baby": 1}
    key = book.save_case(raw)
    things = book.cases[key]["things"]
    assert {t["who"] for t in things} == {ANNA, KID, ""}
    assert {"Badetøj", "Solcreme", "Skiftetøj"} <= {t["text"] for t in things}
    assert "Sunscreen" in {t["text"] for t in book.cases[book.save_case(raw, 1)]["things"]}
    count = len(things)
    assert book.add_things(key, "Kikkert, kortspil\nkikkert; 1,5 liter vand", "") == 3
    assert book.add_things(key, "KIKKERT", "") == 0 and book.add_things(key, "kikkert", ANNA) == 1
    assert len(book.cases[key]["things"]) == count + 4
    one = book.cases[key]["things"][0]["id"]
    book.tick_thing(key, one, True)
    book.save_case({"id": key, "name": "Skagen", "day": "2027-01-05"})
    assert book.cases[key]["things"][0]["done"]
    left = book.unpacked(date(2027, 1, 5), date(2027, 1, 5))
    assert len(left[key]) == count + 3 and not book.unpacked(date(2027, 1, 6), date(2027, 1, 9))
    copy = Book.restore(json.loads(json.dumps(book.dump())), TODAY)
    assert copy.cases == book.cases
    book.remove_thing(key, one)
    book.reset_case(key)
    assert book.cases[key]["day"] == "" and not any(t["done"] for t in book.cases[key]["things"])
    book.remove_case(key)
    book.add_missing(copy)
    assert len(book.cases) == 2
    for work, why in (
        (lambda: book.save_case({"name": ""}), "case"),
        (lambda: book.save_case({"name": "x", "kind": "maane"}), "invalid"),
        (lambda: book.case(["x"]), "gone"),
        (lambda: book.add_things(key, " , ", ""), "thing"),
        (lambda: book.add_things(key, ",".join(f"ting {n}" for n in range(300)), ""), "full"),
        (lambda: book.tick_thing(key, "x", True), "gone"),
    ):
        with pytest.raises(BookError, match=why):
            work()


async def test_besked_foer_turen(hass, entry, phones, freezer, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    anna, bo = phones.values()
    mate.book.set_settings({"phones": ["mobile_app_bo"]})
    day = (mate.today + timedelta(days=1)).isoformat()
    made = (await ask(ws, "case", {"case": {"name": "Skagen", "day": day}}))["result"]
    await ask(ws, "add_things", {"id": made["id"], "text": "Kikkert", "who": ANNA})
    await mate.remind_cases()
    await hass.async_block_till_done()
    assert len(anna) == len(bo) == 1 and "Skagen" in bo[0].data["title"]
    assert any(r["id"].startswith("case-") for r in mate.for_today())
    assert any("Skagen" in line for line in await mate.trip(True))
    thing = mate.book.cases[made["id"]]["things"][0]["id"]
    await ask(ws, "tick_thing", {"id": made["id"], "thing": thing})
    await mate.remind_cases()
    await hass.async_block_till_done()
    assert len(bo) == 1
