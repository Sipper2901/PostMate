"""Standardvarerne: nye fra en opdatering, slettede, der bliver væk, og hylderne for de voksne."""

import pytest
from homeassistant.core import Context
from pytest_homeassistant_custom_component.common import MockUser, async_capture_events
from test_game import KID, TODAY
from test_integration import ask, entry  # noqa: F401
from test_rights import thing
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.goods import GOODS, POWERS, SHELVES, STANDARD, price
from custom_components.postmate.goods_more import MORE

HOME = {"settings": {"players": [ANNA, BO, KID], "kids": [KID]}}


def filled(language: int = 0) -> Book:
    book = Book(HOME)
    book.stock(language)
    return book


def find(book: Book, std: str) -> str:
    return next(k for k, x in book.shop.items() if x["std"] == std)


def test_listerne() -> None:
    rows = [r for goods in (GOODS, MORE) for shelf in goods.values() for r in shelf]
    assert len(STANDARD) == len(rows) + len(POWERS)  # intet navn står to gange
    assert {*GOODS, *MORE, "power"} == {*SHELVES}
    assert all(icon and len(icon) <= 8 and da != en for icon, da, en, _ in rows if da != en)
    assert [price(n) for n in (15, 20, 30, 80, 400, 1000, 1500, 10000)] == [
        25, 30, 45, 120, 600, 1500, 2300, 15000,
    ]  # fmt: skip
    assert all(price(r[3]) > r[3] for r in rows)
    assert all(len(GOODS.get(s, [])) + len(MORE[s]) >= 30 for s in MORE)


def test_slettede_bliver_vaek_og_kan_hentes_igen() -> None:
    book = filled()
    assert book.gone_goods() == [] and not book.stock(0)
    for std in ("An ice cream", "A long kiss"):
        book.remove_item(find(book, std), ANNA)
    mine = thing(book)
    book = Book(book.dump())  # som efter en opdatering
    assert not book.stock(0) and book.gone_goods() == ["An ice cream", "A long kiss"]
    # En backup husker det også
    again = Book.restore(book.dump(), TODAY)
    assert again.gone_goods() == book.gone_goods() and not again.stock(0)
    with pytest.raises(BookError, match="adult"):
        book.restore_goods(None, KID, 0)
    assert book.restore_goods(["An ice cream", "findes ikke"], ANNA, 0) == 1
    assert book.shop[find(book, "An ice cream")]["name"] == "En is"
    assert book.restore_goods(None, ANNA, 1) == 1 and book.gone_goods() == []
    with pytest.raises(BookError, match="gone"):
        book.restore_goods(None, ANNA, 0)
    # Alle på én gang. Ens egen bliver
    assert book.clear_goods(ANNA) == len(STANDARD) and list(book.shop) == [mine]
    assert not book.stock(0)
    # Nye varer fra en senere opdatering fylder heller ikke den tømte butik
    book.stocked.remove("A lollipop")
    assert book.stock(0) and list(book.shop) == [mine]
    with pytest.raises(BookError, match="gone"):
        book.clear_goods(ANNA)
    assert book.restore_goods(None, ANNA, 0) == len(STANDARD)
    # En rettet vare er stadig den samme
    key = find(book, "An ice cream")
    book.save_item({"id": key, "name": "Kæmpe is", "price": 99}, ANNA)
    assert book.shop[key]["std"] == "An ice cream" and book.gone_goods() == []


@pytest.mark.parametrize("language", [0, 1])
def test_en_butik_fra_foer(language: int) -> None:
    """Den, der er i gang, får det nye. Egne priser bliver, og de slettede kommer ikke igen."""
    old = {}
    for i, (shelf, row) in enumerate((s, r) for s, rows in GOODS.items() for r in rows):
        old[f"{i:012}"] = {
            "icon": row[0], "name": row[1 + language], "price": row[3], "on": True,
            "shelf": shelf, "effect": "",
        }  # fmt: skip
    for i, (icon, da, en, count, effect) in enumerate(POWERS):
        old[f"p{i:011}"] = {
            "icon": icon, "name": (da, en)[language], "price": count, "on": True,
            "shelf": "power", "effect": effect,
        }  # fmt: skip
    first, second, third = list(old)[:3]
    names = [r[2] for r in GOODS["food"][:3]]
    old[first]["price"] = 7
    old[second]["name"] = "Mit eget"
    del old[third]
    star = {"id": "a" * 12, "who": BO, "stars": -20, "text": "💋", "day": "2026-12-20", "task": "",
            "wait": False, "item": next(k for k, x in old.items() if x["shelf"] == "couple"),
            "open": True}  # fmt: skip
    book = Book({**HOME, "shop": old, "stars": [star]})
    assert book.stock(language)
    assert book.gone_goods() == names[1:]
    assert book.shop[first]["price"] == 7 and book.shop[second]["price"] == GOODS["food"][1][3]
    fourth = GOODS["food"][3]
    assert book.shop[find(book, fourth[2])]["price"] == price(fourth[3])
    assert len(book.shop) == len(STANDARD) - 1
    assert book.stars[0]["shelf"] == "couple"


def test_18_plus_er_kun_for_voksne() -> None:
    book = filled()
    for who in (ANNA, BO, KID):
        for _ in range(3):
            book.give(who, 1000, 0, "", ANNA if who != ANNA else BO, TODAY)
    key = find(book, "A blindfold")
    for who, by in ((KID, KID), (KID, ANNA), (BO, KID), (BO, "")):
        with pytest.raises(BookError):
            book.buy(key, who, by, TODAY)
    row = book.buy(key, BO, BO, TODAY, [ANNA, KID])
    assert (row["to"], row["shelf"]) == ([ANNA], "adult")
    book.remove_item(key, ANNA)
    assert book.set_givers(row["id"], [KID, ANNA], BO)["to"] == [ANNA]
    assert Book.restore(book.dump(), TODAY).stars == book.stars
    alone = Book({"settings": {"players": [ANNA, BO]}})
    alone.stock(0)
    assert not [x for x in alone._prizes(BO, 200) if x["shelf"] in ("adult", "power")]


async def test_hvad_hver_kan_se(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})
    mate.book.give(BO, 1000, 0, "", ANNA, TODAY)
    hot, sweet = find(mate.book, "A blindfold"), find(mate.book, "A foot massage")
    events = async_capture_events(hass, "postmate_bought")
    for key in (hot, sweet):
        await mate.buy(key, BO, BO, [ANNA])
    await hass.async_block_till_done(wait_background_tasks=True)
    titles = [c.data["title"] for c in phones["anna"]]
    assert titles == ["Please give: 🔥 something from 18+", "Please give: 🦶 A foot massage"]
    assert events[0].data["item"] == "🔥 something from 18+"

    def seen(who: str) -> tuple:
        data = mate.seen_by(mate.public(), who)
        assert all("std" not in x for x in data["shop"])
        texts = [r["text"] for r in data["star_rows"][-2:]]
        return {x["shelf"] for x in data["shop"]}, [r["text"] for r in data["bought"]], texts

    secret, foot = "🔥 something from 18+", "🦶 A foot massage"
    assert seen(BO) == ({*SHELVES}, ["🙈 A blindfold", foot], ["🙈 A blindfold", foot])
    assert seen("") == ({*SHELVES} - {"adult"}, [secret, foot], [secret, foot])
    assert seen(KID) == ({*SHELVES} - {"adult", "couple"}, [], [secret, secret])
    assert mate.book.stars[-2]["text"] == "🙈 A blindfold"  # det gemte er ikke ændret

    # Slet, og hent igen fra skærmen
    assert (await ask(ws, "remove_item", {"id": hot}))["success"]
    assert (await ask(ws, "remove_item", {"id": sweet}))["success"]
    gone = (await ask(ws, "goods", {}))["result"]["gone"]
    assert [g["id"] for g in gone] == ["A foot massage", "A blindfold"]
    assert (await ask(ws, "restore_goods", {"ids": "x"}))["error"]["code"] == "invalid"
    got = await ask(ws, "restore_goods", {"ids": ["A blindfold"]})
    assert got["result"]["count"] == 1 and len(mate.book.gone_goods()) == 1
    assert (await ask(ws, "restore_goods", {}))["result"]["count"] == 1
    did = (await ask(ws, "clear_goods", {}))["result"]
    assert mate.book.shop == {} and await mate.undo(did["undo"])
    assert len(mate.book.shop) == len(STANDARD)

    # Et barn må ikke, heller ikke selv om det er administrator i Home Assistant
    kid = MockUser(name="Emil").add_to_hass(hass)
    hass.states.async_set(KID, "home", {"user_id": kid.id})
    assert mate.person(Context(user_id=kid.id).user_id) == KID
