"""Huskelister: punkter, en dag, beskeder inden og det løste."""

import json
from datetime import timedelta

import pytest
from test_game import TODAY, press
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import SOLVED
from custom_components.postmate.lists import points


def test_punkter() -> None:
    assert points("- køb mel, sukker\n• [ ] kage\n\n* [x] lys\n-5 grader\n[ ]") == [
        "køb mel, sukker", "kage", "lys", "-5 grader",
    ]  # fmt: skip
    assert points("1. mel\n2) æg") == ["mel", "æg"]
    assert points("3. sal skal støvsuges\nmel") == ["3. sal skal støvsuges", "mel"]
    assert points("3. sal skal støvsuges") == ["3. sal skal støvsuges"]
    assert points(None) == []


def test_en_liste() -> None:
    book, day = Book(), (TODAY + timedelta(days=3)).isoformat()
    raw = {
        "name": "Fest",
        "day": day,
        "time": "17:30",
        "early": 2,
        "who": [BO],
        "text": "Gave\nKage",
    }
    key = book.save_list(raw, ANNA)
    gift, cake = (t["id"] for t in book.lists[key]["things"])
    assert book.add_points(key, "gave\nLys\nLYS") == 1 and book.add_points(key, "Kage") == 0
    # Et kryds streger ud, men punktet bliver stående, også når resten rettes
    book.tick_point(key, gift, True)
    book.save_list({"id": key, "name": "Festen", "day": day, "early": 2}, BO)
    row = book.lists[key]
    assert [t["done"] for t in row["things"]] == [True, False, False] and row["by"] == ANNA
    assert book.missing(None, TODAY + timedelta(days=3)) == {key: ["Kage", "Lys"]}
    assert not book.missing(None, TODAY + timedelta(days=2))
    asked = [n for n in range(5) if book.early_lists(TODAY + timedelta(days=n))]
    assert asked == [1, 2]  # to dage før og aftenen før
    row["early"] = 0
    assert not book.early_lists(TODAY + timedelta(days=2))
    # Løst: den bliver med alt det, der står på den, og kan åbnes igen
    book.solve_list(key, True, TODAY)
    book.solve_list(key, True, TODAY + timedelta(days=1))
    book.tidy(TODAY + timedelta(days=900))
    row = book.lists[key]
    assert row["done"] == TODAY.isoformat() and len(row["things"]) == 3
    assert not book.missing(None, TODAY + timedelta(days=9))
    copy = Book.restore(json.loads(json.dumps(book.dump())), TODAY)
    assert copy.lists == book.lists
    book.solve_list(key, False, TODAY)
    assert book.missing(None, TODAY + timedelta(days=9))
    # Er alt krydset af, er der ikke mere at spørge om. En liste uden punkter venter på Løst
    for thing in [t["id"] for t in row["things"]]:
        book.tick_point(key, thing, True)
    assert not book.missing(None, TODAY + timedelta(days=9))
    book.remove_point(key, cake)
    assert len(row["things"]) == 2
    book.remove_list(key)
    empty = book.save_list({"name": "Ring til mormor", "day": day}, "")
    assert book.missing(None, TODAY + timedelta(days=9)) == {empty: []}
    book.add_missing(copy)
    book.add_missing(copy)
    assert len(book.lists) == 2
    for work, why in (
        (lambda: book.save_list({"name": " "}, ""), "list"),
        (lambda: book.save_list({"name": "x", "time": "17:30"}, ""), "list_day"),
        (lambda: book.save_list({"name": "x", "day": day, "time": "now"}, ""), "time"),
        (lambda: book.save_list({"name": "x", "day": "i morgen"}, ""), "date"),
        (lambda: book.save_list({"name": "x", "early": 31}, ""), "number"),
        (lambda: book.save_list({"id": "nej", "name": "x"}, ""), "gone"),
        (lambda: book.add_points(empty, " \n- "), "point"),
        (lambda: book.add_points(empty, "\n".join(map(str, range(101)))), "full"),
        (lambda: book.tick_point(empty, "x", True), "gone"),
        (lambda: book.solve_list(["x"], True, TODAY), "gone"),
    ):
        with pytest.raises(BookError, match=why):
            work()


def test_en_der_gentager_sig() -> None:
    book, day = Book(), TODAY + timedelta(days=2)
    raw = {"name": "Fredag", "day": day.isoformat(), "every": "week", "text": "Skrald\nVask"}
    key = book.save_list(raw, ANNA)
    book.tick_point(key, book.lists[key]["things"][0]["id"], True)
    # Løst før tid: den hopper til gangen efter, og denne gang ligger under Løst med sine krydser
    week = timedelta(days=7)
    assert book.solve_list(key, True, TODAY) == (day + week).isoformat()
    (old,) = [r for r in book.lists.values() if r["done"]]
    assert [t["done"] for t in old["things"]] == [True, False] and old["day"] == day.isoformat()
    assert not old["every"] and not any(t["done"] for t in book.lists[key]["things"])
    # Er den glemt i tre uger, kommer den ikke igen for hver af dem, og kun den seneste er der
    assert book.solve_list(key, True, day + 4 * week) == (day + 5 * week).isoformat()
    assert [r["day"] for r in book.lists.values() if r["done"]] == [(day + week).isoformat()]
    copy = Book.restore(json.loads(json.dumps(book.dump())), TODAY)
    assert copy.lists == book.lists
    # Den 31. bliver ved med at være den sidste i måneden
    key = book.save_list({"name": "Måned", "day": "2027-01-31", "every": "month"}, "")
    assert book.solve_list(key, True, TODAY) == "2027-02-28"
    assert book.solve_list(key, True, TODAY) == "2027-03-31"
    with pytest.raises(BookError, match="list_day"):
        book.save_list({"name": "x", "every": "week"}, "")
    # Fra før, de kunne gentages
    raw = book.dump()
    for row in raw["lists"].values():
        for name in ("every", "start", "last", "of"):
            del row[name]
    assert Book.restore(raw, TODAY).lists


async def test_tal_om_listen(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    hass.config.language = "da"
    assert "Husk" in await mate.spoken("list", {"text": "gave"})
    (key,) = mate.book.lists
    assert [t["text"] for t in mate.book.lists[key]["things"]] == ["Gave"]
    mate.book.save_list({"name": "Fødselsdag"}, "")
    assert "Husk og Fødselsdag" in await mate.spoken("list", {"text": "kage"})
    assert "Fødselsdag" in await mate.spoken("list", {"text": "kage", "name": "fødsel"})
    assert "ikke finde" in await mate.spoken("list", {"text": "kage", "name": "ferie"})
    mate.book.save_case({"name": "Skagen", "day": mate.today.isoformat()})
    assert "Skagen" in {r["text"] for r in mate.week()}


async def test_to_tryk_springer_ikke_en_gang_over(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    raw = {"name": "Fest", "day": mate.today.isoformat(), "every": "day"}
    key = mate.book.save_list(raw, "")
    await press(hass, SOLVED + key)
    await press(hass, SOLVED + key)
    assert mate.book.lists[key]["day"] == (mate.today + timedelta(days=1)).isoformat()


async def test_beskeder(hass, entry, phones, freezer, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    anna, bo = phones.values()
    now = mate.local

    other = (await ask(ws, "list", {"list": {"name": "Indkøb"}}))["result"]["id"]
    assert (await ask(ws, "add_points", {"id": other, "text": "mel"}))["result"]["count"] == 1
    thing = mate.book.lists[other]["things"][0]["id"]
    await ask(ws, "tick_point", {"id": other, "thing": thing})
    assert mate.book.lists[other]["things"][0]["done"]
    await ask(ws, "remove_point", {"id": other, "thing": thing})
    await ask(ws, "solve_list", {"id": other})
    assert mate.book.lists[other]["done"]
    assert (await ask(ws, "remove_list", {"id": other}))["result"]["undo"]
    assert not mate.book.lists

    def asked(rows):
        return [c.data for c in rows if "Fest" in c.data.get("title", "")]

    async def at(days: int, clock: str) -> set[str]:
        """Det, Bo bliver spurgt om lige da. Uret kan også selv nå at gå, så ens tæller for én."""
        hour, minute = map(int, clock.split(":"))
        then = (now + timedelta(days=days)).replace(hour=hour, minute=minute, second=0)
        mate._clock = then - timedelta(minutes=1)
        bo.clear()
        freezer.move_to(then)
        await mate._minute(then)
        await hass.async_block_till_done()
        return {d["message"] for d in asked(bo)}

    day = (mate.today + timedelta(days=3)).isoformat()
    raw = {
        "name": "Fest",
        "day": day,
        "time": "20:00",
        "who": [BO],
        "early": 2,
        "text": "Gave\nKage",
    }
    key = (await ask(ws, "list", {"list": raw}))["result"]["id"]
    await hass.async_block_till_done()
    assert len(asked(bo)) == 1 and not asked(anna)  # han har fået den
    await ask(ws, "list", {"list": {**raw, "id": key, "text": ""}})
    await hass.async_block_till_done()
    assert len(asked(bo)) == 1
    assert not await at(0, "18:00")
    for days in (1, 2):
        assert ["Kage" in text for text in await at(days, "18:00")] == [True]
    gift = mate.book.lists[key]["things"][0]["id"]
    mate.book.tick_point(key, gift, True)
    assert any(r["id"] == f"list-{key}" for r in mate.for_today())
    assert any(r["text"] == "Fest" for r in mate.week())
    hour = mate.book.settings["task_hour"]
    for clock in (f"{hour}:00", "19:00", "20:00"):
        (text,) = await at(3, clock)
        assert "Gave" not in text and "Kage" in text and "20:00" in text
    assert not await at(3, "18:00")  # der er et klokkeslæt, så aftenen springes over
    assert len(await at(4, f"{hour}:00")) == 1  # for sent, og stadig ikke løst
    await press(hass, SOLVED + key)
    await hass.async_block_till_done()
    assert mate.book.lists[key]["done"] == mate.today.isoformat()
    await press(hass, SOLVED + "nej")
    assert not await at(5, f"{hour}:00") and mate.find()


async def test_for_alle(hass, entry, phones) -> None:  # noqa: F811
    """Uden navne går den til de fælles telefoner. Er der ingen, så til den, der lavede den."""
    mate = entry.runtime_data
    mate.book.set_settings({"phones": []})
    key = mate.book.save_list({"name": "Fest", "day": mate.today.isoformat()}, ANNA)
    own = mate.own_phones()
    assert mate._list_phones(key) == [own[ANNA]]
    mate.book.set_settings({"phones": ["mobile_app_bo"]})
    assert mate._list_phones(key) == ["mobile_app_bo"]
