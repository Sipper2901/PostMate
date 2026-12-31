"""XP, niveauer, trofæer, butikken, returfrister og fødselsdage."""

import random
from copy import deepcopy
from datetime import date, timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_capture_events
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate import game
from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import GIFT, KEEP, SERVED
from custom_components.postmate.game import floor, level, streak, title
from custom_components.postmate.goods import GOODS, STANDARD
from custom_components.postmate.trophies import (
    CHORES,
    DARES,
    GROUPS,
    TROPHIES,
    chores,
    dare_text,
)
from custom_components.postmate.undo import Undo

TODAY = date(2026, 12, 28)  # en mandag
KID = "person.ida"
WARES = len(STANDARD)


def home(**more) -> Book:
    book = Book()
    book.stock(0)
    book.set_settings({"players": [ANNA, BO], "kids": [KID], "owner_check": "", **more})
    return book


def do(book: Book, who: str, today=TODAY, by=ANNA, hour=12, **more) -> str:
    [key] = book.save_task({"text": "Støvsug", "who": [who], **more}, by, today)
    book.move_task(key, "done", who, today, hour)
    return key


def test_niveauer() -> None:
    assert [floor(n) for n in (1, 2, 3, 4)] == [0, 50, 150, 300]
    assert [level(x) for x in (0, 49, 50, 149, 150, 50_000)] == [1, 1, 2, 2, 3, 45]
    assert title(1)[0] == "Nybegynder" and title(4)[0] == "Hjælper" and title(99)[0] == "Myte"
    assert min(len(rows) for rows in GOODS.values()) >= 20
    for lang in (1, 2):
        assert len({row[lang + 1] for row in STANDARD.values()}) == WARES > 590


def test_alle_trofaeer() -> None:
    """Hvert trofæ har sit eget navn og kan vindes, og de står i rækkefølge."""
    assert 800 <= len(TROPHIES) <= 1000
    assert {t["group"] for t in TROPHIES.values()} == set(GROUPS)
    for lang in (0, 1):
        assert len({t["name"][lang] for t in TROPHIES.values()}) == len(TROPHIES)
    can, last = home().measure(ANNA, TODAY), {}
    for trophy in TROPHIES.values():
        metric = trophy["metric"]
        assert metric in can and -1 <= trophy["tier"] < 6
        assert (
            trophy["n"] > last.get(metric, (0, -1))[0]
            and trophy["tier"] >= last.get(metric, (0, -1))[1]
        )
        last[metric] = trophy["n"], trophy["tier"]


def test_husarbejde_kendes_paa_ordene() -> None:
    for words, kinds in (
        ("Støvsug stuen", ["vacuum"]), ("Tøm opvaskeren", ["dishes"]), ("Vask bilen", ["wheels"]),
        ("Støv af", ["dusting"]), ("Kattebakken", ["pets"]), ("Gå ud med skraldet", ["trash"]),
        ("Vasketøj og gulve", ["laundry", "floors"]), ("Slå græsset", ["garden"]),
        ("Take out the bins", ["trash"]), ("Water the plants", ["plants"]), ("Leg", []),
        ("Hent børnene", ["school"]), ("We have to talk", []), ("Ring til lægen", ["paperwork"]),
    ):  # fmt: skip
        assert chores(words) == kinds, words
    assert len(CHORES) == 20


def test_opgaver_giver_xp_og_point() -> None:
    book = home()
    assert set(book.settings["players"]) == {ANNA, BO, KID}
    do(book, BO, stars=25, xp=60, high=True, day="2026-12-28")
    me = book.standing(TODAY)[BO]
    assert (me["points"], me["xp"], me["level"], me["week"]) == (25, 60, 2, 60)
    assert me["have"]["high"] == me["have"]["ontime"] == me["have"]["done"] == 1
    won = set(book.check_won(BO, TODAY))
    want = {"xp10", "xp50", "level2", "done1", "high1", "big1", "ontime1", "cups5", "cups10"}
    assert won >= {*want, "vacuum1", "weekday0-1", "month12-1"} and "xp75" not in won
    assert not book.check_won(BO, TODAY)
    # Uden tal giver en opgave det, der er valgt under indstillingerne
    book.set_settings({"std_points": 7, "std_xp": 3})
    do(book, BO)
    assert (book.balance(BO), book.tally[BO]["xp"]) == (32, 63)
    # En, der ikke er med, får ingenting
    do(book, "person.gaest")
    assert "person.gaest" not in book.tally


def test_fortrudt_tager_det_hele_tilbage() -> None:
    book = home()
    key = do(book, BO, stars=5, xp=100)
    assert "xp100" in book.check_won(BO, TODAY)
    book.move_task(key, "open", BO, TODAY)
    assert book.tally[BO]["xp"] == 0 and not book.tally[BO]["days"] and not book.won[BO]
    # Et trofæ fra en tidligere dag bliver
    do(book, BO, today=TODAY - timedelta(days=1), xp=100)
    book.check_won(BO, TODAY - timedelta(days=1))
    book.move_task(do(book, BO), "open", BO, TODAY)
    assert "xp100" in book.won[BO] and book.balance(BO) == 10


def test_hvem_faar_det() -> None:
    book = home()
    # Sætter en voksen krydset for et barn, får barnet det
    [key] = book.save_task({"text": "Bord", "who": [KID], "stars": 5}, ANNA, TODAY)
    book.move_task(key, "done", ANNA, TODAY)
    assert book.balance(KID) == 5 and ANNA not in book.tally
    # En fri opgave går til den, der tager den, og det er en hjælpende hånd
    [key] = book.save_task({"text": "Alles", "stars": 5}, ANNA, TODAY)
    book.move_task(key, "done", BO, TODAY)
    assert book.balance(BO) == 5 and book.tally[BO]["help"] == 1


def test_dage_i_traek() -> None:
    book = home()
    for back in range(6, -1, -1):
        do(book, BO, today=TODAY - timedelta(days=back), hour=6)
    tally = book.tally[BO]
    assert streak(tally["days"], TODAY) == 7
    assert streak(tally["days"], TODAY + timedelta(days=1)) == 7  # dagen er ikke gået endnu
    assert streak(tally["days"], TODAY + timedelta(days=2)) == 0
    assert tally["early"] == 7 and tally["weekend"] == 2
    won = book.check_won(BO, TODAY)
    want = {"streak3", "streak7", "day1224", "early5", "active5", "weekend1", "cups10"}
    assert want <= set(won) and "weekend5" not in won and tally["active"] == 7


def test_butikken() -> None:
    book = home()
    key = book.save_item({"name": "Is", "price": "15", "icon": "🍦"}, ANNA)
    with pytest.raises(BookError, match="adult"):
        book.save_item({"name": "Gratis", "price": 1}, KID)
    with pytest.raises(BookError, match="stars"):
        book.buy(key, KID, KID, TODAY)
    do(book, KID, stars=20)
    with pytest.raises(BookError, match="buyer"):
        book.buy(key, BO, KID, TODAY)
    row = book.buy(key, KID, KID, TODAY)
    assert book.balance(KID) == 5 and row["open"] and row["text"] == "🍦 Is"
    assert book.tally[KID]["bought"] == 1 and book.tally[KID]["xp"] == 10  # XP bruges aldrig
    with pytest.raises(BookError, match="adult"):
        book.serve(row["id"], True, KID)
    book.serve(row["id"], False, ANNA)  # det blev ikke til noget
    assert book.balance(KID) == 20 and book.tally[KID]["bought"] == 0
    row = book.buy(key, KID, ANNA, TODAY)
    book.serve(row["id"], True, ANNA)
    with pytest.raises(BookError, match="gone"):
        book.serve(row["id"], False, ANNA)
    # Kæresteting er kun for de voksne
    kiss = next(k for k, x in book.shop.items() if x["shelf"] == "couple")
    book.give(KID, 100, 0, "", ANNA, TODAY)
    book.give(BO, 100, 0, "", ANNA, TODAY)
    with pytest.raises(BookError, match="adult"):
        book.buy(kiss, KID, ANNA, TODAY)
    assert book.buy(kiss, BO, BO, TODAY)["text"] == "💋 Et langt kys"
    # Prisen kan rettes, og en vare kan skjules og slettes
    book.save_item({"id": key, "name": "Stor is", "price": 30, "on": False}, ANNA)
    with pytest.raises(BookError, match="gone"):
        book.buy(key, BO, BO, TODAY)
    book.remove_item(key, ANNA)
    assert len(book.shop) == WARES
    for raw, why in (
        ({"price": 5}, "name"),
        ({"name": "x"}, "price"),
        ({"name": "x", "price": 0}, "number"),
    ):
        with pytest.raises(BookError, match=why):
            book.save_item(raw, ANNA)


def test_superkraefter() -> None:
    book = home()
    book.give(BO, 1000, 0, "", ANNA, TODAY)
    powers = {x["effect"]: k for k, x in book.shop.items() if x["effect"]}
    assert not book.buy(powers["double"], BO, BO, TODAY)["open"]
    with pytest.raises(BookError, match="boost"):
        book.buy(powers["double"], BO, BO, TODAY)
    do(book, BO, xp=10)
    assert book.tally[BO]["xp"] == 20
    do(book, BO, today=TODAY + timedelta(days=1), xp=10)
    assert book.tally[BO]["xp"] == 30
    # En dag uden opgaver kan reddes dagen efter, men kun hvis der var en stribe
    later = TODAY + timedelta(days=3)
    with pytest.raises(BookError, match="freeze"):
        book.buy(powers["freeze"], BO, BO, later + timedelta(days=5))
    assert streak(book.tally[BO]["days"], later) == 0
    book.buy(powers["freeze"], BO, BO, later)
    assert streak(book.tally[BO]["days"], later) == 3
    with pytest.raises(BookError, match="freeze"):
        book.buy(powers["freeze"], BO, BO, later)
    # Posen giver noget, der skal gives som alt andet, og aldrig kæresteting, når der er børn
    prizes = book._prizes(BO, 120)
    assert len(prizes) > 50 and not [x for x in prizes if x["shelf"] in ("couple", "power")]
    row = book.buy(powers["mystery"], BO, BO, later)
    assert row["open"] and "→" in row["text"]
    # Navn og pris kan rettes, uden at kraften forsvinder, og den kommer med i en backup
    book.save_item({"id": powers["double"], "name": "Turbo", "price": 5, "shelf": "power"}, ANNA)
    again = Book.restore(book.dump(), later)
    assert again.shop == book.shop and again.shop[powers["double"]]["effect"] == "double"
    assert again.tally == book.tally


def test_bonus() -> None:
    book = home()
    book.give(BO, 50, 20, "Du hjalp mormor", ANNA, TODAY)
    assert (book.balance(BO), book.tally[BO]["xp"], book.tally[BO]["done"]) == (50, 20, 0)
    for who, by, why in ((BO, BO, "self"), (BO, KID, "adult"), ("person.x", ANNA, "give")):
        with pytest.raises(BookError, match=why):
            book.give(who, 5, 5, "", by, TODAY)


def test_ugens_maal() -> None:
    book = home(goal_xp=30, goal_text="Pizza")
    do(book, BO, today=TODAY - timedelta(days=1), xp=100)  # sidste uge
    do(book, BO, xp=20)
    assert not book.goal(TODAY)
    do(book, KID, xp=10)
    assert book.goal(TODAY) and not book.goal(TODAY)
    assert book.tally[BO]["goals"] == book.tally[KID]["goals"] == 1
    assert "goals1" in book.check_won(KID, TODAY)
    assert not book.goal(TODAY + timedelta(days=7))


def test_ugens_udfordring() -> None:
    book = home(dare_points=30)
    while DARES[book._dare(TODAY)] != ("active", 4):
        book.next_dare(ANNA)
    with pytest.raises(BookError, match="adult"):
        book.next_dare(KID)
    monday = TODAY - timedelta(days=TODAY.weekday())
    do(book, KID, today=monday - timedelta(days=1))  # sidste uge
    for i in (0, 1, 1, 2):
        do(book, KID, today=monday + timedelta(days=i))
    book.give(KID, 5, 5, "", ANNA, monday + timedelta(days=4))  # er ikke en opgave
    at = monday + timedelta(days=3)
    assert book.dare(at)["who"][KID] == {"have": 3, "won": False} and not book.dare_won(at)
    before = book.balance(KID), book.tally[KID]["xp"], book.tally[KID]["bonus"]
    do(book, KID, today=at)
    assert book.dare_won(at) == {KID: 30} and not book.dare_won(at)
    assert book.balance(KID) == before[0] + 30 + book.stars[-2]["stars"]
    assert book.dare(at)["who"][KID]["won"] and Book.restore(book.dump(), at).dared == book.dared
    # Den sidste var alligevel ikke lavet, så bonussen går tilbage. Også efter et nyt valg
    book.next_dare(ANNA)
    assert not book.dare_won(at)
    book.take_back(book.stars[-2]["id"])
    after = book.balance(KID), book.tally[KID]["xp"], book.tally[KID]["bonus"]
    assert after == before and not book.dared
    assert not book.dare(monday + timedelta(days=7))["who"][KID]["have"]
    book.set_settings({"dare_points": 0})
    assert book.dare(at) is None and not book.dare_won(at)
    # Er et point penge værd, vælger man det selv
    assert Book({"settings": {"star_value": 2.0}}).settings["dare_points"] == 0


def test_alle_udfordringer_har_en_tekst() -> None:
    for metric, count in DARES:
        assert all(str(count) in words for words in dare_text(metric, count))
        assert Book()._dare_have(KID, metric, TODAY) == 0
    assert dare_text("vacuum", 1) == ("Lav 1 opgave med støvsugning", "Do 1 task with vacuuming")


def test_stjerner_fra_foer_bliver_til_point() -> None:
    row = {"id": "a" * 12, "who": KID, "text": "Bord", "day": "2026-12-01", "task": "b" * 12}
    old = {
        "stars": [
            {**row, "stars": 3, "wait": False},
            {**row, "stars": -1, "text": "", "wait": False},
        ],
        "settings": {"kids": [KID], "star_value": 5.0},
        "tasks": {},
    }
    book = Book(old)
    assert book.balance(KID) == 2 and book.settings["players"] == [KID]
    assert book.tally[KID]["xp"] == 30 and book.tally[KID]["spent"] == 1
    assert book.settings["std_points"] == 0  # en stjerne var penge værd
    assert Book(book.dump()).tally == book.tally
    assert Book.restore(old, TODAY).balance(KID) == 2


def test_backup_af_det_hele() -> None:
    book = home(goal_xp=5)
    do(book, KID, stars=100)
    book.check_won(KID, TODAY)
    book.buy(next(iter(book.shop)), KID, KID, TODAY)
    book.goal(TODAY)
    book.give(KID, 60, 0, "", ANNA, TODAY)
    for name, price in (("Tivoli", 500), ("Is", 20)):
        book.put(book.save_pot({"name": name, "price": price}, ANNA, TODAY), KID, 20, KID, TODAY)
    book.wish({"name": "Slime"}, KID, TODAY)
    book.save_birthday({"name": "Mormor", "day": "1950-02-03"})
    book.can_return({"id": "A", "name": "Sko", "from": "Zalando"}, TODAY)
    again = Book.restore(book.dump(), TODAY)
    for name in ("stars", "shop", "won", "tally", "boost", "goal_met", "birthdays", "returns",
                 "pots", "wishes", "packs"):  # fmt: skip
        assert getattr(again, name) == getattr(book, name), name
    other = Book()
    other.add_missing(book)
    assert other.balance(KID) == book.balance(KID) and other.birthdays == book.birthdays
    for broken in (
        {"tally": {"x": {}}},
        {"shop": {"kort": {"name": "x", "price": 1}}},
        {"won": [1]},
        {"pots": {"a" * 12: {"name": "x", "icon": "", "price": 5, "paid": {ANNA: 6}, "day": None}}},
        {"pots": {"a" * 12: {"name": "x", "icon": "", "price": 5, "paid": {ANNA: 5}, "day": None}}},
        {"pots": {"kort": {"name": "x", "icon": "", "price": 5, "paid": {}, "day": None}}},
        {"wishes": {"a" * 12: {"name": "x"}}},
        {"packs": {"a" * 12: {"name": "x", "rows": []}}},
    ):
        with pytest.raises(BookError, match="backup"):
            Book.restore({**book.dump(), **broken}, TODAY)


def test_returfrist() -> None:
    book = home()
    book.can_return({"id": "A", "name": "Sko"}, TODAY)
    [row] = book.open_returns(TODAY)
    assert row["last"] == "2027-01-11"
    book.move_return("A", "2027-01-30")
    book.can_return({"id": "A", "name": "Sko"}, TODAY)  # den samme igen ændrer intet
    assert book.open_returns(TODAY)[0]["last"] == "2027-01-30"
    book.keep("A")
    assert not book.open_returns(TODAY)
    book.tidy(TODAY + timedelta(days=90))
    assert not book.returns
    book.set_settings({"returns": False})
    book.can_return({"id": "B", "name": "Hat"}, TODAY)
    assert not book.returns


def test_foedselsdage() -> None:
    book = home()
    book.save_birthday({"name": "Skud", "day": "2004-02-29"})
    book.save_birthday({"name": "Ukendt", "day": "2000-12-28", "year": False})
    first, second = book.next_birthdays(TODAY)
    assert (first["name"], first["left"], first["age"]) == ("Ukendt", 0, None)
    assert (second["day"], second["age"]) == ("2027-02-28", 23)
    assert book.next_birthdays(date(2028, 1, 1))[0]["day"] == "2028-02-29"
    with pytest.raises(BookError, match="name"):
        book.save_birthday({"day": "2000-01-01"})


async def press(hass, action) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_beskeder_og_skaerm(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO], "owner_check": ""})
    levels = async_capture_events(hass, "postmate_level")
    sold = async_capture_events(hass, "postmate_bought")
    task = {"text": "Vask bilen", "who": [BO], "stars": 90, "xp": 60}
    [key] = (await ask(ws, "task", {"task": task}))["result"]["ids"]
    await mate.move_task(key, "done", BO)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert phones["bo"][-1].data["title"] == "⬆️ Level 2: Beginner!"
    assert "First steps" in phones["bo"][-1].data["message"]
    assert levels[0].data["who"] == BO and levels[0].data["level"] == 2
    shown = mate.public()
    assert shown["game"][BO]["points"] == 90 and len(shown["shop"]) == WARES
    item = next(x for x in shown["shop"] if x["name"] == "A piece of candy")
    assert (await ask(ws, "buy", {"id": item["id"], "who": BO}))["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "bought: 🍬" in phones["anna"][-1].data["title"] and sold[0].data["points"] == 30
    [row] = mate.public()["bought"]
    await press(hass, SERVED + row["id"])
    await press(hass, SERVED + row["id"])
    assert not mate.public()["bought"]
    assert phones["bo"][-1].data["title"] == "You got: 🍬 A piece of candy"
    assert (await ask(ws, "give", {"who": BO, "stars": 5}))["success"]
    assert (await ask(ws, "give", {"who": ANNA, "stars": 5}))["error"]["code"] == "self"
    assert (await ask(ws, "pay", {"who": BO, "stars": 5}))["success"]
    assert mate.book.balance(BO) == 60
    found = (await ask(ws, "trophies", {}))["result"]["trophies"]
    assert found[0]["name"] == ["Første skridt", "First steps"] and len(found) == len(TROPHIES)
    wanted = {"text": "Mere", "stars": "x"}
    assert (await ask(ws, "task", {"task": wanted}))["error"]["code"] == "number"
    data = {"who": BO, "points": 10, "text": "Tak"}
    await hass.services.async_call("postmate", "give_points", data, blocking=True)
    assert mate.book.balance(BO) == 70


async def test_besked_om_ugens_udfordring(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO], "owner_check": ""})
    while DARES[mate.book._dare(mate.today)] != ("done", 5):
        assert (await ask(ws, "next_dare"))["success"]
    done = async_capture_events(hass, "postmate_challenge")
    keys = []
    for _ in range(5):
        assert not done
        keys += (await ask(ws, "task", {"task": {"text": "Leg", "who": [BO]}}))["result"]["ids"]
        await mate.move_task(keys[-1], "done", BO)
    await hass.async_block_till_done(wait_background_tasks=True)
    [note] = [c.data for c in phones["bo"] if "challenge" in c.data["title"]]
    assert note["message"] == "Do 5 tasks. +20 points and 20 XP" and done[0].data["who"] == BO
    assert mate.public()["dare"]["who"][BO] == {"have": 5, "won": True}
    assert mate.book.balance(BO) == 70
    await mate.move_task(keys[0], "open", BO)
    assert mate.book.balance(BO) == 40 and not mate.public()["dare"]["who"][BO]["won"]


async def test_mind_om_retur_og_foedselsdag(hass, entry, phones) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.can_return({"id": "own:1", "name": "Sko"}, mate.today - timedelta(days=11))
    mate.book.save_birthday({"name": "Mormor", "day": "1947-01-11"})
    await mate.remind_returns()
    await mate.remind_birthdays()
    back, cake = (c.data for c in phones["anna"])
    assert back["title"] == "Sending Sko back? The deadline is on 31/12"
    assert cake["title"] == "🎂 Mormor turns 80 on 11/1"
    await press(hass, KEEP + "own:1")
    assert not mate.book.open_returns(mate.today)
    for _ in range(2):
        await press(hass, cake["data"]["actions"][0]["action"])
    [task] = mate.book.tasks.values()
    assert (task["text"], task["day"]) == ("Buy a present for Mormor", "2027-01-08")
    await press(hass, GIFT + "findes ikke")
    assert {r["icon"] for r in mate.find()} >= {"☑️", "🎂"}
    assert [r["text"] for r in mate.week()] == []
    mate.book.save_birthday({"name": "Far", "day": "1980-01-01", "year": False})
    assert mate.week()[-1] == {"icon": "🎂", "text": "Far's birthday", "day": "2027-01-01"}


async def test_fortryd(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})
    mate.book.give(BO, 500, 0, "", ANNA, TODAY)
    shop = {x["name"]: x["id"] for x in mate.public()["shop"]}

    async def undo(key):
        data = {"app": "postmate", "key": key}
        await ws.send_json_auto_id({"type": "mates/do", "action": "undo", "data": data})
        return (await ws.receive_json())["success"]

    # Et køb kan fortrydes, og de andres besked forsvinder igen
    candy = {"id": shop["A piece of candy"], "who": BO}
    bought = (await ask(ws, "buy", candy))["result"]
    assert mate.book.balance(BO) == 470
    assert await undo(bought["undo"]) and not await undo(bought["undo"])
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mate.book.balance(BO) == 500 and not mate.public()["bought"]
    assert mate.book.tally[BO]["bought"] == mate.book.tally[BO]["spent"] == 0
    clear = phones["anna"][-1].data
    assert clear == {"message": "clear_notification", "data": {"tag": f"postmate-{bought['id']}"}}
    # men ikke, når den er givet, og en superkraft slet ikke
    bought = (await ask(ws, "buy", candy))["result"]
    given = (await ask(ws, "serve", {"id": bought["id"], "ok": True}))["result"]
    assert not await undo(bought["undo"])
    assert await undo(given["undo"]) and mate.public()["bought"]
    power = {"id": shop["Double XP for the rest of the day"], "who": BO}
    assert "undo" not in (await ask(ws, "buy", power))["result"]
    # En opgave: krydset, pointene og trofæet går tilbage sammen
    task = {"text": "Vask bilen", "who": [BO], "stars": 9, "xp": 60}
    [key] = (await ask(ws, "task", {"task": task}))["result"]["ids"]
    before = mate.book.balance(BO), set(mate.book.won.get(BO, {}))
    done = (await ask(ws, "move_task", {"id": key, "status": "done"}))["result"]
    assert mate.book.tasks[key]["done"] and await undo(done["undo"])
    assert not mate.book.tasks[key]["done"]
    assert (mate.book.balance(BO), set(mate.book.won.get(BO, {}))) == before
    # Det slettede kommer tilbage
    gone = (await ask(ws, "remove_task", {"id": key}))["result"]
    assert key not in mate.book.tasks and await undo(gone["undo"]) and key in mate.book.tasks


async def test_et_barn_kan_ikke_fortryde_for_laenge(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.set_settings({"players": [ANNA, KID], "kids": [KID], "star_ok": False})
    row = {"text": "Bed", "who": [KID], "stars": 5, "day": mate.today.isoformat(), "every": "day"}
    [key] = await mate.save_task(row, ANNA)
    await mate.move_task(key, "done", KID)
    mate.late(key, KID)
    mate.did[key] -= timedelta(minutes=11)
    with pytest.raises(BookError, match="late"):
        mate.late(key, KID)
    mate.late(key, ANNA)
    mate.did.clear()  # efter en genstart ved man ikke hvornår
    with pytest.raises(BookError, match="late"):
        mate.late(key, KID)


@pytest.mark.parametrize("seed", range(3))
async def test_regnskabet_passer_altid(seed, monkeypatch) -> None:
    """Mange tilfældige opgaver, køb, bonusser og fortrydelser. Der må aldrig mangle et point."""
    luck, today = random.Random(seed), TODAY
    book = home(
        star_check=seed % 2 == 0, owner_check=("", "yes", "photo")[seed], std_points=30, std_xp=20
    )
    everyone = [ANNA, BO, KID]
    book.set_settings({"players": everyone})
    names = ("tasks", "shop", "stars", "tally", "won", "pots", "dared", "teamed")
    regrets, keys, bought = Undo(lambda: book, names), [], 0
    filled = 0

    def one() -> None:
        nonlocal bought, filled
        who, by = luck.choice(everyone), luck.choice((ANNA, BO))
        key = luck.choice(keys) if keys else ""
        rows = [r["id"] for r in book.stars]
        match luck.choice(
            (
                "new",
                "done",
                "done",
                "open",
                "buy",
                "buy",
                "serve",
                "yes",
                "give",
                "pay",
                "pot",
                "put",
                "put",
                "put",
                "gone",
            )  # fmt: skip
        ):
            case "new":
                every = luck.choice(("", "", "day"))
                keys.extend(
                    book.save_task({"text": "Støvsug", "who": [who], "every": every}, by, today)
                )
            case "done":
                book.move_task(key, "done", who, today, 12)
            case "open":
                if book.task(key)["every"]:
                    book.undo_task(key)
                else:
                    book.move_task(key, "open", who, today)
            case "buy":
                book.buy(luck.choice(list(book.shop)), who, by, today)
                bought += 1
            case "serve":
                book.serve(
                    luck.choice([r["id"] for r in book.stars if r["open"]] or rows or [""]),
                    luck.random() < 0.5,
                    by,
                )
            case "yes":
                book.approve(
                    luck.choice([r["id"] for r in book.stars if r["wait"]] or rows or [""]),
                    luck.random() < 0.8,
                    by,
                )
            case "give":
                book.give(who, luck.randint(0, 200), luck.randint(0, 50), "", by, today)
            case "pot":
                raw = {"name": "Tivoli", "price": luck.randint(20, 400)}
                book.save_pot({**raw, "auto": luck.random() < 0.3}, by, today)
            case "put":
                pot = luck.choice(list(book.pots) or [""])
                if book.put(pot, who, luck.randint(1, 90), by, today):
                    filled += 1
            case "gone":
                book.remove_pot(luck.choice(list(book.pots) or [""]), by, today)
            case "pay":
                book.pay(who, luck.randint(1, 60), "", by, today)

    async def work() -> None:
        one()
        book.dare_won(today)
        book.team_won(today)
        book.reached(today)
        for person in everyone:
            book.check_won(person, today)

    # Lette mål, så de bliver både nået og tabt igen
    teams, singles, teamwork = set(), set(), [("done", 1), ("done", 2), ("active", 1)]
    monkeypatch.setattr(game, "DARES", dares := [("done", 2), ("active", 2), ("vacuum", 3)])
    monkeypatch.setattr(game, "TEAM", teamwork)
    for turn in range(1800):
        if turn % 25 == 24:
            today += timedelta(days=luck.choice((1, 1, 2)))
        before = deepcopy([getattr(book, n) for n in names])
        try:
            answer = await regrets.run(work(), 120, whole=True)
        except BookError:
            assert [getattr(book, n) for n in names] == before  # et nej ændrer ikke noget
            continue
        if answer and luck.random() < 0.3:
            assert regrets.use(answer["undo"])
            assert [getattr(book, n) for n in names] == before
            keys = [k for k in keys if k in book.tasks]
        for person in everyone:
            tally = book.tally.get(person) or {"earned": 0, "spent": 0, "xp": 0, "bought": 0}
            assert book.balance(person) == tally["earned"] - tally["spent"]
            assert tally["xp"] >= 0 and tally["bought"] >= 0
            if won := book._dared(person, today):
                metric, count = dares[won["dare"]]
                singles.add(won["week"])
                assert book._dare_have(person, metric, today) >= count
        if won := book.teamed.get(book._monday(today)):
            metric, count = teamwork[won["dare"]]
            assert book._team_done(book._team_have(metric, won["people"], today), count)
            teams.add(book._monday(today))
        if turn % 20 == 0:  # og en backup kan altid læses igen
            again = Book.restore(book.dump(), today)
            assert again.stars == book.stars and again.tasks == book.tasks
        for pot in book.pots.values():
            saved = sum(pot["paid"].values())
            assert saved <= pot["price"] and (saved == pot["price"]) == bool(pot["day"])
    assert len(teams) > 1 < len(singles) and bought > 30 and filled > 3 and len(book.stars) > 100
    again = Book(deepcopy(book.dump()))
    assert [again.balance(p) for p in everyone] == [book.balance(p) for p in everyone]


async def test_guest_reservations(hass, entry, hass_client_no_auth, freezer) -> None:  # noqa: F811
    import asyncio

    mate, client = entry.runtime_data, await hass_client_no_auth()
    wishes = ["Tegnesæt", "Bog"]
    key = mate.book.save_birthday({"name": "Demo", "day": "2016-02-29", "wishlist": wishes})
    assert mate.book.next_birthdays(date(2027, 2, 27))[0]["current_age"] == 10
    assert mate.book.next_birthdays(date(2027, 2, 28))[0]["current_age"] == 11
    invite = await mate.invitations.invite(key, False, wishes)
    path, token = invite["path"].split("#")
    assert (await client.get(path)).status == 200

    async def visit(**args):
        return await client.post(path, json={"token": token, **args})

    assert (await visit(token="bad")).status == 404
    initial = await (await visit()).json()
    assert [x["text"] for x in initial["items"]] == wishes
    assert all(not x["taken"] and not x["mine"] for x in initial["items"])
    assert "Demo" not in str(initial)
    receipts = ["a" * 40, "b" * 40]
    results = await asyncio.gather(*(visit(action="reserve", index=0, receipt=r) for r in receipts))
    assert sorted(x.status for x in results) == [200, 409]
    owner = next(i for i, x in enumerate(results) if x.status == 200)
    assert (await visit(action="cancel", index=0, receipt=receipts[1 - owner])).status == 409
    assert (await (await visit(codes={"0": receipts[owner]})).json())["items"][0]["mine"]
    assert (await visit(action="cancel", index=0, receipt=receipts[owner])).status == 200
    assert (await visit(action="reserve", index=0, receipt=receipts[owner])).status == 200
    assert (await visit(action="buy", index=0, receipt=receipts[owner])).status == 200
    extra = ["Bog", "Tegnesæt", "Fælles"]
    detail = {"Fælles": {"shares": 2}}
    mate.book.save_birthday(
        {"id": key, "name": "Demo", "day": "2016-02-29", "wishlist": extra, "details": detail}
    )
    assert len((await (await visit()).json())["items"]) == 2
    await mate.invitations.invite(key, False, extra, update=True, details=detail)
    snapshot = await (await visit(codes={initial["items"][0]["item"]: receipts[owner]})).json()
    assert snapshot["items"][1]["mine"] and snapshot["items"][1]["bought"]
    assert (await visit(action="cancel", index=0, receipt=receipts[owner])).status == 409
    for code in receipts:
        response = await visit(action="reserve", index=2, receipt=code, version=snapshot["version"])
        assert response.status == 200
    assert (
        await visit(action="reserve", index=2, receipt="c" * 40, version=snapshot["version"])
    ).status == 409
    await mate.invitations.invite(key, True, [])
    assert (await visit()).status == 404
    fresh = await mate.invitations.invite(key, False, extra, details=detail)
    token = fresh["path"].split("#")[1]
    freezer.tick(timedelta(days=31))
    assert (await visit()).status == 404
