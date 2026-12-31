"""Hvem der skal give det købte, PostMates egne administratorer og flere skraldeadresser."""

from datetime import timedelta

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockUser
from test_game import KID, TODAY, home, press
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate import mates
from custom_components.postmate.book import MAX_ADDRESSES, Book, BookError
from custom_components.postmate.const import SERVED


def thing(book, shelf="things", **more):
    return book.save_item({"name": f"Bog {shelf}", "price": 5, "shelf": shelf, **more}, ANNA)


def test_hvem_giver_det() -> None:
    book = home()
    for who in (BO, KID):
        book.give(who, 100, 0, "", ANNA, TODAY)
    key = thing(book, to=[ANNA, BO, "skidt"])
    assert book.shop[key]["to"] == [ANNA, BO]
    # Den, der plejer, men aldrig køberen selv
    assert book.buy(key, BO, BO, TODAY)["to"] == [ANNA]
    assert book.buy(key, BO, BO, TODAY, [])["to"] == []
    row = book.buy(key, BO, BO, TODAY, [KID, BO])
    assert row["to"] == [KID]
    # Barnet, der har fået opgaven, kan give det, men ikke sende pointene tilbage
    with pytest.raises(BookError, match="adult"):
        book.serve(row["id"], False, KID)
    other = book.buy(key, KID, KID, TODAY, [BO])
    with pytest.raises(BookError, match="adult"):
        book.serve(other["id"], True, KID)
    book.serve(row["id"], True, KID)
    with pytest.raises(BookError, match="gone"):
        book.set_givers(row["id"], [ANNA], ANNA)
    # Køberen, den, der har den, og de voksne kan give den videre
    assert book.set_givers(other["id"], [ANNA, KID], KID)["to"] == [ANNA]
    row = book.buy(key, BO, BO, TODAY, [ANNA])
    with pytest.raises(BookError, match="adult"):
        book.set_givers(row["id"], [KID], KID)
    # Et barn får ikke noget at vide om kærestehylden, og en superkraft skal ingen give
    couple = thing(book, "couple", to=[ANNA, KID])
    assert book.buy(couple, BO, BO, TODAY)["to"] == [ANNA]
    assert book.buy(couple, BO, BO, TODAY, [KID])["to"] == []
    power = next(k for k, x in book.shop.items() if x["effect"] == "double")
    book.give(BO, 1000, 0, "", ANNA, TODAY)
    assert book.buy(power, BO, BO, TODAY, [ANNA])["to"] == []
    # Det kommer med i backuppen, og en gammel fil uden feltet kan læses
    again = Book.restore(Book(book.dump()).dump(), TODAY)
    assert again.stars == book.stars and again.shop == book.shop
    old = book.dump()
    for row in [*old["stars"], *old["shop"].values()]:
        del row["to"]
    assert all(r["to"] == [] for r in Book.restore(old, TODAY).stars)


async def test_beskeder_til_dem_der_giver(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})
    mate.book.give(KID, 100, 0, "", ANNA, TODAY)
    key = thing(mate.book)

    async def settle() -> None:
        await hass.async_block_till_done(wait_background_tasks=True)

    got = (await ask(ws, "buy", {"id": key, "who": KID, "to": [BO]}))["result"]
    await settle()
    [told] = phones["bo"]
    assert told.data["title"] == "Please give: 🎁 Bog things" and not phones["anna"]
    assert told.data["data"]["actions"][0]["action"] == SERVED + got["id"]
    assert mate.public()["bought"][0]["to"] == [BO]
    # Den går videre til Anna, så den forsvinder hos Bo
    assert (await ask(ws, "givers", {"id": got["id"], "to": [ANNA]}))["success"]
    await settle()
    assert phones["bo"][-1].data["message"] == "clear_notification" and len(phones["bo"]) == 2
    assert not phones["anna"]  # hun gjorde det selv
    await mate.set_givers(got["id"], [ANNA, BO], ANNA)
    await settle()
    row = mate.book.bought(got["id"])
    row["day"] = (mate.today - timedelta(days=1)).isoformat()
    await mate.remind_waiting()
    assert phones["anna"][-1].data["title"] == "Still to be given: 1"
    assert "Bog things to" in phones["bo"][-1].data["message"]
    await press(hass, SERVED + got["id"])
    assert not mate.public()["bought"]
    assert phones["bo"][-1].data["message"] == "clear_notification"
    # Et fortrudt køb forsvinder også hos dem, der skulle give det
    mate.book.set_settings({"phones": []})
    got = (await ask(ws, "buy", {"id": key, "who": KID, "to": [BO]}))["result"]
    await settle()
    assert await mate.undo(got["undo"])
    await settle()
    assert phones["bo"][-1].data == {
        "message": "clear_notification", "data": {"tag": f"postmate-{got['id']}"},
    }  # fmt: skip


async def test_egne_administratorer(
    hass, entry, phones, hass_ws_client, hass_client, hass_admin_user  # noqa: F811
) -> None:  # fmt: skip
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    web, url = await hass_client(), "/api/postmate/backup"
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})
    boss = MockUser(name="Bo").add_to_hass(hass)  # ikke administrator i Home Assistant
    hass.states.async_set(BO, "home", {"friendly_name": "Bo", "user_id": boss.id})
    assert mate.boss(hass_admin_user) and not mate.boss(boss) and mate.pays(boss)

    async def do(action, **data):
        answer = await ask(ws, action, data)
        return "ok" if answer["success"] else answer["error"]["code"]

    # Man kan ikke låse sig selv ude, og et barn kan ikke være administrator
    assert await do("settings", settings={"admins": [BO]}) == "admins"
    assert mate.book.settings["admins"] == []
    assert await do("settings", settings={"admins": [ANNA, BO, KID]}) == "ok"
    assert mate.book.settings["admins"] == [ANNA, BO] and mate.boss(boss)
    assert (await web.get(url)).status == 200

    # Nu er det kun Bo, og Anna er stadig administrator i Home Assistant
    await mate.save_settings({"admins": [BO]}, BO, False)
    assert await do("settings", settings={"days": 3}) == "admin"
    assert await do("suggest") == "admin"
    assert await do("share_wishes", id="demo") == "admin"
    assert (await web.get(url)).status == (await web.post(url, data=b"x")).status == 401
    for action in ("give", "pay", "item", "remove_item", "pack", "machine"):
        assert await do(action) == "admin", action
    mate.book.give(BO, 50, 0, "", ANNA, TODAY)
    key = thing(mate.book)
    row = mate.book.buy(key, BO, BO, TODAY)
    assert await do("serve", id=row["id"], ok=False) == "admin"
    assert await do("serve", id=row["id"], ok=True) == "ok"
    # Opgaven får de point, en ny plejer at give, og beholder dem, den havde
    [task] = (await ask(ws, "task", {"task": {"text": "Støvsug", "stars": 999, "own": {ANNA: 9}}}))[
        "result"
    ]["ids"]
    assert mate.book.task(task)["stars"] == 10 and mate.book.task(task)["own"] == {}
    mate.book.save_task({"id": task, "text": "Støvsug", "stars": 40}, BO, TODAY)
    assert await do("task", task={"id": task, "text": "Støvsug nu", "stars": 1}) == "ok"
    assert mate.book.task(task)["stars"] == 40
    await ws.send_json_auto_id({"type": "postmate/subscribe"})
    while (seen := await ws.receive_json())["type"] != "event":
        pass
    assert seen["event"]["admin"] is False and seen["event"]["pays"] is False

    # Heller ikke gennem handlinger eller ✨-menuen. En automation må gerne
    async def points(user) -> None:
        await hass.services.async_call(
            "postmate", "give_points", {"who": BO, "points": 3}, blocking=True,
            context=user and Context(user_id=user.id),
        )  # fmt: skip

    with pytest.raises(ServiceValidationError):
        await points(hass_admin_user)
    before = mate.book.balance(BO)
    await points(None)
    assert mate.book.balance(BO) == before + 3

    async def menu(action, **data):
        await ws.send_json_auto_id({"type": "mates/do", "action": action, "data": data})
        while (answer := await ws.receive_json())["type"] == "event":
            pass
        return answer

    assert (await menu("setup", picked={"postmate": ["phones"]}))["error"]["code"] == "admin"
    assert (await menu("restore", apps=["postmate"]))["error"]["code"] == "admin"
    assert (await menu("setup", picked={}))["success"]
    # Uden hak ved point må de andre voksne selv bestemme dem
    await mate.save_settings({"admin_points": False}, BO, False)
    assert await do("give", who=BO, stars=5) == "ok"
    # En gammel backup giver ikke rettighederne tilbage, og ejeren kan altid
    mate.seen = Book()
    await mate.use_import(True)
    assert mate.book.settings["admins"] == [BO]
    hass_admin_user.is_owner = True
    assert await do("settings", settings={"admins": []}) == "ok"
    assert mates.has(hass, "postmate", "boss")


def test_gammel_adresse_og_flere() -> None:
    home_ = {"town": "Aarhus", "id": "7", "name": "Testvej 1, 8000 Aarhus C"}
    old = Book().dump()
    old["settings"].pop("addresses")
    old["settings"]["address"] = home_
    old["bins"] = {"id": "7", "days": [["2027-01-02", "Rest"]]}
    book = Book(old)
    assert book.settings["addresses"] == [home_] and "address" not in book.settings
    assert book.bins == {"7": [["2027-01-02", "Rest"]]}
    assert Book.restore(old, TODAY).settings["addresses"] == [home_]
    book.set_settings({"addresses": [home_, home_]})
    assert book.settings["addresses"] == [home_]
    many = [{**home_, "id": str(n)} for n in range(MAX_ADDRESSES + 1)]
    with pytest.raises(BookError, match="full"):
        book.set_settings({"addresses": many})


async def test_to_adresser(hass, entry, aioclient_mock, freezer) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.set_settings({"waste": []})
    url = "https://portal-api.kredslob.dk/api/calendar/address/"
    for place, what in (("7", "Rest"), ("8", "Pap")):
        loads = [{"date": "2027-01-02", "fractions": [what]}]
        aioclient_mock.get(url + place, json=[{"plannedLoads": loads}])
    places = [
        {"town": "Aarhus", "id": "7", "name": "Testvej 1, 8000 Aarhus C"},
        {"town": "Aarhus", "id": "8", "name": "Testvej 9, 8000 Aarhus C"},
    ]
    mate.book.set_settings({"addresses": places[:1]})
    await mate.refresh()
    assert mate.waste() == [{"day": "2027-01-02", "what": ["Rest"]}]
    aioclient_mock.clear_requests()
    loads = [{"date": "2027-01-02", "fractions": ["Pap"]}]
    aioclient_mock.get(url + "7", status=500)
    aioclient_mock.get(url + "8", json=[{"plannedLoads": loads}])
    mate.book.set_settings({"addresses": places})
    await mate.refresh()
    # Den ene svarer ikke, så dens gamle dage bliver stående, og den anden kommer med
    assert mate.waste()[0]["what"] == ["Rest (Testvej 1)", "Pap (Testvej 9)"]
    assert mate.public()["late"] == ["bins"] and mate._bins_late == {"7"}
    mate._late, mate._pause = {"calendar.x"}, {"gls": (mate.now, 6), "budbee": (mate.now, 2)}
    assert set(mate.problems()) == {"bins", "calendar:calendar.x", "carrier:gls"}
    mate._late, mate._pause = set(), {}
    calls = aioclient_mock.call_count
    await mate.fetch()
    assert aioclient_mock.call_count == calls  # der bliver ikke spurgt igen med det samme
    mate.book.set_settings({"addresses": places[1:]})
    await mate.fetch()
    assert mate.waste()[0]["what"] == ["Pap"] and not mate._bins_late
