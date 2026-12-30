"""Hente og bringe, og familiens mål, hvor alles point tæller med."""

from datetime import date, datetime, timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_capture_events
from test_game import KID, TODAY, do, home, press
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import CANT, RIDE
from custom_components.postmate.rides import MAX_RIDES

MONDAY = date(2027, 1, 4)  # uge 1, så den er ulige
RIDE1 = {"what": "fetch", "name": "Ida", "place": "Børnehaven", "at": "15:30", "days": [0, 1, 2],
         "who": ANNA}  # fmt: skip


def test_plan() -> None:
    book = Book()
    key = book.save_ride(RIDE1)
    early = book.save_ride({**RIDE1, "what": "bring", "at": "07:45", "who": BO, "weeks": "odd"})
    assert [r["id"] for r in book.rides_on(MONDAY)] == [early, key]
    later = MONDAY + timedelta(days=7)
    assert [r["id"] for r in book.rides_on(later)] == [key]
    assert not book.rides_on(MONDAY + timedelta(days=3))
    # Kun den ene dag
    assert book.swap_ride(key, MONDAY, BO, MONDAY)["who"] == BO
    assert book.rides_on(later)[0]["who"] == ANNA
    assert book.swap_ride(key, MONDAY, "", MONDAY)["who"] == ""
    row = book.swap_ride(key, MONDAY, "off", MONDAY)
    assert row["off"] and row["who"] == "" and row["usual"] == ANNA
    copy = Book.restore(book.dump(), MONDAY)
    assert (copy.rides, copy.swaps) == (book.rides, book.swaps)
    assert not book.swap_ride(key, MONDAY, ANNA, MONDAY)["off"] and not book.swaps
    # I skoleferien holder den pause, medmindre man har sagt noget andet
    book.set_settings({"school_off": str(MONDAY)})
    assert not book.rides_on(MONDAY)
    book.save_ride({**RIDE1, "id": key, "pause": False})
    assert [r["id"] for r in book.rides_on(MONDAY)] == [key]
    # En aftale om en dag, der er gået, bliver ryddet væk, og den slettedes gør også
    book.swap_ride(key, later, BO, MONDAY)
    book.swap_ride(key, MONDAY, BO, MONDAY)
    book.tidy(MONDAY + timedelta(days=1))
    assert book.swaps == {key: {str(later): BO}}
    # En backup lægger kun det til, der mangler
    book.remove_ride(early)
    copy.save_ride({**RIDE1, "at": "16:00"})
    book.add_missing(copy)
    assert len(book.rides) == 3
    book.remove_ride(key)
    assert not book.swaps
    for _ in range(MAX_RIDES - 2):
        book.save_ride(RIDE1)
    with pytest.raises(BookError, match="full"):
        book.save_ride(RIDE1)


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        ({"name": " "}, "ride"), ({"what": "x"}, "invalid"), ({"days": []}, "days"),
        ({"days": None}, "days"), ({"days": [7]}, "number"), ({"weeks": "third"}, "invalid"),
        ({"at": ""}, "time"), ({"at": "now"}, "time"), ({"at": "25:00"}, "time"),
        ({"id": "nej"}, "gone"),
    ],
)  # fmt: skip
def test_skaeve_ture(raw, why) -> None:
    book = Book()
    with pytest.raises(BookError, match=why):
        book.save_ride({**RIDE1, **raw})
    assert not book.rides


def test_skaeve_bytter() -> None:
    book = Book()
    key = book.save_ride(RIDE1)
    for one, day, who, why in (
        ("x", MONDAY, BO, "gone"), (key, MONDAY - timedelta(days=7), BO, "date"),
        (key, "", BO, "date"), (key, "x", BO, "date"), (key, MONDAY, "Bo", "person"),
        (key, MONDAY + timedelta(days=4), BO, "gone"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=why):
            book.swap_ride(one, day, who, MONDAY)
    assert not book.swaps
    data = book.dump()
    for bad in ({"rides": {"x": RIDE1}}, {"rides": {key: 5}}, {"swaps": {key: {"x": BO}}},
                {"swaps": {key: 7}}):  # fmt: skip
        with pytest.raises(BookError, match="backup"):
            Book.restore({**data, **bad}, MONDAY)


async def test_besked_og_bytte(hass, entry, phones, hass_ws_client, freezer) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"kids": [KID]})
    zone = mate.zone
    freezer.move_to(datetime(2027, 1, 3, 19, tzinfo=zone))
    key = (await ask(ws, "ride", {"ride": RIDE1}))["result"]["id"]
    assert any("Børnehaven" in r["text"] for r in mate.for_night())
    assert any(r["icon"] == "🚗" and r["time"] == "15:30" for r in mate.week())
    assert any(r["url"].endswith("rides=1") for r in mate.find())
    assert "15:30" in await mate.spoken("ride_next", {"name": "ida"})
    assert "15:30" not in await mate.spoken("ride", {"name": "ida"})
    trips = mate.public()["trips"]
    assert [d["day"] for d in trips][:2] == ["2027-01-04", "2027-01-05"]

    def sent() -> list:
        rows = [(p, c.data) for p, calls in phones.items() for c in calls]
        return [(p, d) for p, d in rows if d["data"].get("tag") == f"postmate-ride-{key}"]

    await mate.remind_open_rides()
    assert not sent()  # Anna har den
    mate._clock = mate.now
    freezer.move_to(datetime(2027, 1, 4, 15, tzinfo=zone))
    assert any(r["id"] == f"ride-{key}" for r in mate.for_today())
    await mate.remind_clock()
    await hass.async_block_till_done()
    [(phone, data)] = sent()
    assert "Ida" in data["title"] and data["message"] == "Børnehaven"
    [button] = data["data"]["actions"]
    assert button["action"] == f"{CANT}{key}:2027-01-04"
    await mate.remind_clock()
    assert len(sent()) == 1  # kun én gang
    # Hun kan ikke, så de andre bliver spurgt, men hun gør ikke selv
    await press(hass, button["action"])
    await hass.async_block_till_done()
    asked = sent()[1:]
    assert asked and mate.book.swaps == {key: {"2027-01-04": ""}}
    assert all(d["data"]["actions"][0]["action"].startswith(RIDE) for _, d in asked)
    before = len(sent())
    await press(hass, button["action"])  # to tryk er ét
    await hass.async_block_till_done()
    assert len(sent()) == before
    # Bo tager den, og Anna får det at vide
    await mate.swap_ride(key, "2027-01-04", BO, BO)
    assert mate.book.rides_on(MONDAY)[0]["who"] == BO
    await mate._ride_pressed(f"{RIDE}{key}:2027-01-04", ANNA)  # for sent
    assert mate.book.rides_on(MONDAY)[0]["who"] == BO
    assert (await ask(ws, "swap_ride", {"id": key, "day": "2027-01-04", "who": "off"}))["success"]
    assert not [r for r in mate.for_today() if r["id"].startswith("ride")]
    # På rejse er der stille
    mate.book.away = {"back": None}
    assert not mate.trips(MONDAY + timedelta(days=1))
    mate.book.away = None
    assert (await ask(ws, "remove_ride", {"id": key}))["result"]["undo"]
    assert not mate.book.rides and not mate.book.swaps


def test_familiemaal() -> None:
    book = home(star_check=False, owner_check="")
    book.give(KID, 30, 0, "", ANNA, TODAY)  # før målet tæller ikke
    pot = book.save_pot({"name": "Biograf", "price": 100, "auto": True}, ANNA, TODAY)
    with pytest.raises(BookError, match="autoPot"):
        book.put(pot, KID, 5, KID, TODAY)
    book.give(KID, 40, 0, "", ANNA, TODAY)
    book.give(BO, 50, 0, "", ANNA, TODAY)
    assert book.pots[pot]["paid"] == {KID: 40, BO: 50} and not book.reached(TODAY)
    assert book.balance(KID) == 70  # pointene er der endnu
    # En opgave, der alligevel ikke var lavet, tæller ikke
    do(book, KID)
    last = book.stars[-1]
    assert last["stars"] and book.pots[pot]["paid"][KID] == min(50, 40 + last["stars"])
    book.take_back(last["id"])
    assert book.pots[pot]["paid"][KID] == 40
    assert Book.restore(book.dump(), TODAY).pots == book.pots
    book.give(BO, 500, 0, "", ANNA, TODAY)
    copy = Book.restore(book.dump(), TODAY)  # fuld, men ikke fejret endnu
    assert [r["id"] for r in copy.reached(TODAY)] == [pot]
    [row] = book.reached(TODAY)
    assert row["id"] == pot and sum(row["paid"].values()) == 100 and not book.reached(TODAY)
    book.give(KID, 10, 0, "", ANNA, TODAY)
    assert sum(book.pots[pot]["paid"].values()) == 100
    have = book.balance(KID)
    # Bliver det dyrere, er det ikke nået. Slettes det, koster det ikke noget
    book.save_pot({"id": pot, "name": "Biograf", "price": 150, "auto": False}, ANNA, TODAY)
    assert book.pots[pot]["auto"] and not book.pots[pot]["day"]
    assert book.remove_pot(pot, ANNA, TODAY) == {} and book.balance(KID) == have


async def test_familiemaal_bliver_fejret(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO], "owner_check": "", "dare_points": 0,
                            "team_points": 0})  # fmt: skip
    events = async_capture_events(hass, "postmate_pot_full")
    pot = {"name": "Biograf", "price": 20, "auto": True}
    key = (await ask(ws, "pot", {"pot": pot}))["result"]["id"]
    for text in ("Bord", "Gulv", "Kat"):
        [task] = await mate.save_task({"text": text, "stars": 10, "xp": 1, "who": [BO]}, ANNA)
        await mate.move_task(task, "done", BO)
    await hass.async_block_till_done()
    assert [e.data["points"] for e in events] == [20]
    assert mate.book.pots[key]["day"] == mate.today.isoformat()
