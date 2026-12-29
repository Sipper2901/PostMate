"""Fælles opsparing, ønsker til butikken og pakker med opgaver."""

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_capture_events
from test_game import KID, TODAY, home
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.game import MAX_POINTS, MAX_XP
from custom_components.postmate.packs import PACKS
from custom_components.postmate.together import MAX_MINE, MAX_PACKS, MAX_POTS


def test_faelles_opsparing() -> None:
    book = home()
    for who in (KID, BO):
        book.give(who, 50, 0, "", ANNA, TODAY)
    pot = book.save_pot({"name": "Tivoli", "price": "80", "icon": "🎡"}, ANNA, TODAY)
    for key, who, points, by, why in (
        (pot, KID, 51, KID, "stars"), (pot, BO, 5, KID, "buyer"), (pot, "person.x", 5, BO, "buyer"),
        ("x", KID, 5, KID, "gone"), (pot, KID, 0, KID, "number"), (pot, KID, "", KID, "stars"),
        (pot, KID, "x", KID, "number"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=why):
            book.put(key, who, points, by, TODAY)
    assert not book.put(pot, KID, 50, KID, TODAY) and book.balance(KID) == 0
    with pytest.raises(BookError, match="saved"):
        book.save_pot({"id": pot, "name": "Tivoli", "price": 49}, ANNA, TODAY)
    assert book.put(pot, BO, 50, BO, TODAY)  # kun de 30, der mangler
    assert book.balance(BO) == 20 and book.pots[pot]["day"] == TODAY.isoformat()
    with pytest.raises(BookError, match="potFull"):
        book.put(pot, BO, 1, BO, TODAY)
    # Bliver den dyrere, er den ikke nået længere. Bliver den billigere igen, er den
    book.save_pot({"id": pot, "name": "Tivoli", "price": 90}, ANNA, TODAY)
    assert book.pots[pot]["day"] is None
    book.save_pot({"id": pot, "name": "Tivoli", "price": 80}, ANNA, TODAY + timedelta(days=1))
    assert book.pots[pot]["day"] == "2026-12-29"
    assert book.remove_pot(pot, ANNA, TODAY) == {} and book.balance(KID) == 0  # den er brugt
    # En, der ikke blev til noget, giver pointene igen
    pot = book.save_pot({"name": "Is", "price": 80}, ANNA, TODAY)
    book.put(pot, BO, 15, BO, TODAY)
    with pytest.raises(BookError, match="adult"):
        book.remove_pot(pot, KID, TODAY)
    assert book.remove_pot(pot, ANNA, TODAY) == {BO: 15} and book.balance(BO) == 20
    for raw, why in (
        ({"price": 5}, "name"), ({"name": "x"}, "price"), ({"name": "x", "price": 0}, "number"),
        ({"id": "x", "name": "x", "price": 1}, "gone"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=why):
            book.save_pot(raw, ANNA, TODAY)
    for _ in range(MAX_POTS):
        book.save_pot({"name": "x", "price": 1}, ANNA, TODAY)
    with pytest.raises(BookError, match="full"):
        book.save_pot({"name": "x", "price": 1}, ANNA, TODAY)


def test_oensker() -> None:
    book = home()
    book.wish({"name": " Slime  til mig "}, KID, TODAY)
    [(key, row)] = book.wishes.items()
    assert row == {"icon": "🌟", "name": "Slime til mig", "who": KID, "day": "2026-12-28"}
    with pytest.raises(BookError, match="wished"):
        book.wish({"name": "slime TIL mig"}, BO, TODAY)
    with pytest.raises(BookError, match="price"):
        book.save_item({"name": "Slime", "wish": key}, ANNA)
    assert book.wishes  # et nej fjerner ikke ønsket
    with pytest.raises(BookError, match="adult"):
        book.save_item({"name": "Slime", "price": 1, "wish": key}, KID)
    item = book.save_item({"name": "Slime", "price": 40, "wish": key}, ANNA)
    assert not book.wishes and book.shop[item]["price"] == 40
    book.wish({"name": "Kat"}, ANNA, TODAY)
    with pytest.raises(BookError, match="adult"):
        book.remove_wish(next(iter(book.wishes)), KID)
    book.wish({"name": "Hund"}, KID, TODAY)
    book.remove_wish(list(book.wishes)[1], KID)  # ens eget må man gerne
    for n in range(MAX_MINE):
        book.wish({"name": f"Ting {n}"}, KID, TODAY)
    with pytest.raises(BookError, match="full"):
        book.wish({"name": "En til"}, KID, TODAY)


def test_pakker() -> None:
    for lang in (0, 1):
        book = Book()
        book.stock(lang)
        assert [p["name"] for p in book.packs.values()] == [p[1 + lang] for p in PACKS]
        for pack in book.packs.values():  # alle kan gemmes, som de er
            assert all(
                0 <= r["stars"] <= MAX_POINTS and 0 <= r["xp"] <= MAX_XP for r in pack["rows"]
            )
    old = Book({"shop": {}})  # en butik fra før, der var pakker
    old.stock(0)
    assert old.shop == {} and len(old.packs) == len(PACKS)
    empty = Book({"packs": {}})  # alle er slettet, og de kommer ikke igen
    empty.stock(0)
    assert empty.packs == {}
    book = home()
    rows = [{"text": " Fej ", "stars": "5", "xp": ""}, {"text": ""}]
    key = book.save_pack({"name": "Min", "rows": rows}, ANNA)
    assert book.packs[key] == {
        "icon": "📋", "name": "Min", "rows": [{"text": "Fej", "stars": 5, "xp": 0}],
    }  # fmt: skip
    for raw, why in (
        ({"rows": rows}, "name"), ({"name": "x", "rows": [{"text": " "}]}, "task"),
        ({"name": "x", "rows": "x"}, "invalid"), ({"id": "x", "name": "x", "rows": rows}, "gone"),
        ({"name": "x", "rows": [{"text": "x", "stars": 1001}]}, "number"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=why):
            book.save_pack(raw, ANNA)
    with pytest.raises(BookError, match="adult"):
        book.remove_pack(key, KID)
    book.remove_pack(key, ANNA)
    for _ in range(MAX_PACKS - len(PACKS)):
        book.save_pack({"name": "x", "rows": rows}, ANNA)
    with pytest.raises(BookError, match="full"):
        book.save_pack({"name": "x", "rows": rows}, ANNA)


async def test_fra_skaermen(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})
    mate.book.give(BO, 100, 0, "", ANNA, TODAY)
    full = async_capture_events(hass, "postmate_pot_full")

    async def undo(key):
        data = {"app": "postmate", "key": key}
        await ws.send_json_auto_id({"type": "mates/do", "action": "undo", "data": data})
        return (await ws.receive_json())["success"]

    pot = (await ask(ws, "pot", {"pot": {"name": "Zoo", "price": 60, "icon": "🦁"}}))["result"][
        "id"
    ]
    put = (await ask(ws, "put", {"id": pot, "who": BO, "points": 40}))["result"]
    assert not put["full"] and mate.book.balance(BO) == 60
    assert await undo(put["undo"]) and mate.book.balance(BO) == 100
    assert mate.public()["pots"][0]["paid"] == {}
    await ask(ws, "put", {"id": pot, "who": BO, "points": 40})
    gone = (await ask(ws, "remove_pot", {"id": pot}))["result"]
    assert mate.book.balance(BO) == 100 and await undo(gone["undo"])
    assert mate.book.balance(BO) == 60 and mate.public()["pots"][0]["paid"] == {BO: 40}
    assert (await ask(ws, "put", {"id": pot, "who": BO, "points": 40}))["result"]["full"]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mate.book.balance(BO) == 40 and full[0].data == {"name": "🦁 Zoo", "points": 60}
    assert phones["bo"][-1].data["title"] == "You made it! 🦁 Zoo"

    await mate.wish({"name": "Slime"}, BO)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "wishes for 🌟 Slime" in phones["anna"][-1].data["title"]
    count = len(phones["bo"])
    [wish] = mate.public()["wishes"]
    await ask(ws, "item", {"item": {"name": "Slime", "price": 30, "wish": wish["id"]}})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert phones["bo"][count].data["title"] == "Your wish is in the shop: 🎁 Slime"
    assert not mate.public()["wishes"]

    pack = next(p for p in mate.public()["packs"] if p["name"] == "Friday cleaning")
    use = {"id": pack["id"], "who": [BO], "day": "2026-12-31", "every": "week"}
    ids = (await ask(ws, "use_pack", use))["result"]["ids"]
    assert [mate.book.tasks[k]["text"] for k in ids] == [r["text"] for r in pack["rows"]]
    assert mate.book.tasks[ids[2]]["stars"] == 40 and mate.book.tasks[ids[0]]["every"] == "week"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(phones["bo"]) == count + 2  # én besked om dem alle
    for wrong, why in (({"day": "x"}, "date"), ({"id": "x"}, "gone")):
        before = len(mate.book.tasks)
        assert (await ask(ws, "use_pack", {**use, **wrong}))["error"]["code"] == why, wrong
        assert len(mate.book.tasks) == before


async def test_de_voksne_bliver_spurgt_uden_faelles_telefoner(hass, entry, phones) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.set_settings(
        {"players": [ANNA, BO, KID], "kids": [KID], "star_check": True, "phones": []}
    )
    [key] = await mate.save_task({"text": "Bord", "stars": 2, "who": [KID]}, ANNA)
    await mate.move_task(key, "done", KID)
    await hass.async_block_till_done(wait_background_tasks=True)
    for who in ("anna", "bo"):
        asked = [a["action"] for c in phones[who] for a in c.data["data"].get("actions", [])]
        assert any(a.startswith("POSTMATE_STAR") for a in asked)


async def test_slettet_mens_der_bliver_gemt(hass, entry, phones) -> None:  # noqa: F811
    """En anden skærm kan slette det samme, før der er gemt. Det må ikke give en fejl."""
    mate = entry.runtime_data
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})
    save = mate.store.async_save

    async def slow(data):
        await save(data)
        for rows in (mate.book.tasks, mate.book.pots, mate.book.shop):
            rows.clear()
        mate.book.stars.append({**mate.book.stars[-1], "stars": 999, "text": "en anden"})

    await mate.give({"who": BO, "stars": 50, "text": "Tak"}, ANNA)
    mate.store.async_save = slow
    [key] = mate.book.save_task({"text": "Bord", "who": [BO]}, ANNA, TODAY)
    await mate.move_task(key, "done", BO)
    await mate.save_task({"text": "Bord", "who": [BO]}, ANNA)
    [key] = mate.book.save_task({"text": "Bord", "who": [BO]}, ANNA, TODAY)
    await mate.add_word(key, "Husk hjørnerne", ANNA)
    mate.book.save_pot({"name": "Zoo", "price": 5}, ANNA, TODAY)
    assert await mate.put(next(iter(mate.book.pots)), BO, 5, BO)
    mate.book.wish({"name": "Slim"}, BO, TODAY)
    await mate.save_item({"name": "Slim", "price": 5, "wish": next(iter(mate.book.wishes))}, ANNA)
    await mate.give({"who": BO, "stars": 7, "text": "Bravo"}, ANNA)
    await hass.async_block_till_done(wait_background_tasks=True)
    said = phones["bo"][-1].data
    assert "7" in said["title"] and said["message"] == "Bravo"


def test_tilfoej_fra_backup_tager_egne_ting_med() -> None:
    old = home()
    old.save_item({"name": "Bål i haven", "price": 50}, ANNA)
    old.save_pack({"name": "Sommerhus", "rows": [{"text": "Tøm køleskab"}]}, ANNA)
    old.wish({"name": "Slim"}, BO, TODAY)
    copy, new = Book.restore(old.dump(), TODAY), home()
    shop, packs = len(new.shop), len(new.packs)
    for _ in range(2):  # to gange giver ikke dobbelt
        new.add_missing(copy)
        assert len(new.shop) == shop + 1 and len(new.packs) == packs + 1
        assert [w["name"] for w in new.wishes.values()] == ["Slim"]
    assert "Bål i haven" in [x["name"] for x in new.shop.values()]
