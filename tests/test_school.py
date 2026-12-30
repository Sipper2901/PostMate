"""Skoleskemaet og familiens udfordring."""

from datetime import date, datetime, timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_capture_events
from test_game import KID, TODAY, do, home, press
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import BAG
from custom_components.postmate.trophies import TEAM, dare_text

MONDAY = date(2027, 1, 4)  # uge 1, så den er ulige
PE = {"who": KID, "name": "Idræt", "bag": "gymnastiktøj", "days": [0, 2], "at": "10:00"}


def test_skema() -> None:
    book = Book()
    key = book.save_lesson(PE)
    even = book.save_lesson({**PE, "name": "Svømning", "bag": "badetøj", "weeks": "even", "at": ""})
    book.save_lesson({**PE, "name": "Dansk", "bag": "", "at": "08:00", "days": [0, 0, "3"]})
    assert [r["name"] for r in book.school_day(MONDAY)] == ["Dansk", "Idræt"]
    later = MONDAY + timedelta(days=7)
    assert [r["name"] for r in book.school_day(later)] == ["Dansk", "Idræt", "Svømning"]
    assert not book.school_day(MONDAY + timedelta(days=1))
    assert [r["id"] for r in book.bags(later)[KID]] == [key, even]
    # Ferie til og med mandag i næste uge
    book.set_settings({"school_off": later.isoformat()})
    assert not book.school_day(later) and book.school_day(later + timedelta(days=2))
    book.set_settings({"school_off": ""})
    # Pakket gælder kun den dag, man siger
    book.pack_bag(KID, later.isoformat(), later - timedelta(days=1))
    assert not book.bags(later) and book.bags(later + timedelta(days=2))
    copy = Book.restore(book.dump(), later)
    assert (copy.lessons, copy.packed) == (book.lessons, book.packed)
    book.pack_bag(KID, later.isoformat(), later, False)
    assert book.bags(later)
    book.pack_bag(KID, later.isoformat(), later)
    book.tidy(later + timedelta(days=1))
    assert not book.packed
    # En backup lægger kun det til, der mangler
    copy.save_lesson({**PE, "id": key, "bag": "sko"})
    copy.save_lesson({**PE, "who": BO})
    book.remove_lesson(even)
    book.add_missing(copy)
    assert len(book.lessons) == 4 and book.lessons[key]["bag"] == "gymnastiktøj"


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        ({"who": "x"}, "pupil"), ({"name": " "}, "lesson"), ({"days": []}, "days"),
        ({"days": None}, "days"), ({"days": [7]}, "number"), ({"days": ["x"]}, "number"),
        ({"weeks": "third"}, "invalid"), ({"at": "25:00"}, "time"), ({"at": "now"}, "time"),
        ({"id": "nej"}, "gone"),
    ],
)  # fmt: skip
def test_skaeve_fag(raw, why) -> None:
    book = Book()
    with pytest.raises(BookError, match=why):
        book.save_lesson({**PE, **raw})
    assert not book.lessons


def test_skaev_taske() -> None:
    book = Book()
    key = book.save_lesson(PE)
    for who, day, why in (
        (KID, "2027-01-06", "date"), (KID, "", "date"), (KID, "x", "date"),
        (BO, "2027-01-04", "gone"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=why):
            book.pack_bag(who, day, MONDAY)
    with pytest.raises(BookError, match="gone"):
        book.remove_lesson("x")
    data = book.dump()
    for bad in ({"x": data["lessons"][key]}, {key: {**PE, "days": "0"}}, {key: 5}):
        with pytest.raises(BookError, match="backup"):
            Book.restore({**data, "lessons": bad}, MONDAY)


async def test_besked_om_tasken(hass, entry, phones, hass_ws_client, freezer) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    friday, night = date(2027, 1, 8), datetime(2027, 1, 7, 19, tzinfo=mate.zone)
    freezer.move_to(night)
    lesson = {**PE, "days": [4], "weeks": ""}
    hass.states.async_set(KID, "home", {"friendly_name": "Ida"})
    key = (await ask(ws, "lesson", dict(lesson=lesson)))["result"]["id"]
    row = next(r for r in mate.for_today() if r["id"] == f"bag-{KID}")
    assert {k: row[k] for k in ("icon", "text", "note")} in mate.for_night()
    assert "gymnastiktøj" in row["text"] and row["icon"] == "🎒"
    assert any(r["icon"] == "🎒" and r["day"] == friday.isoformat() for r in mate.week())
    assert any(r["text"] == "Idræt" for r in mate.find())
    assert mate.public()["school"][0]["day"] == friday.isoformat()
    assert "gymnastiktøj" in await mate.spoken("bag", {"who": "Ida"})
    assert "gymnastiktøj" in await mate.spoken("bag_next", {"who": "Ida"})
    assert "?" not in await mate.spoken("bag", {"who": "Ingen"})
    await mate._minute(night)
    await hass.async_block_till_done()
    rows = [call.data for calls in phones.values() for call in calls]
    sent = [d for d in rows if d["data"].get("tag") == f"postmate-bag-{KID}"]
    assert sent and sent[0]["message"] == "10:00 Idræt: gymnastiktøj"
    [button] = sent[0]["data"]["actions"]
    assert button["action"] == f"{BAG}{friday}:{KID}"
    await press(hass, button["action"])
    await hass.async_block_till_done()
    assert mate.book.packed == {KID: friday.isoformat()}
    assert not [r for r in mate.for_today() if r["id"].startswith("bag")]
    # Nu er den pakket, så der kommer ikke en besked mere
    before = sum(map(len, phones.values()))
    await mate.remind_bags()
    assert sum(map(len, phones.values())) == before
    assert (await ask(ws, "pack_bag", dict(who=KID, day=str(friday), on=False)))["success"]
    mate.book.away = {"back": None}
    await mate.remind_bags()
    assert sum(map(len, phones.values())) == before
    mate.book.away = None
    freezer.move_to(datetime(2027, 1, 8, 7, tzinfo=mate.zone))
    assert mate.bag_day == friday  # om morgenen er det dagens taske
    assert (await ask(ws, "school_off", dict(last=str(friday))))["success"]
    assert not mate.public()["school"][:1] or mate.public()["school"][0]["day"] > str(friday)
    assert (await ask(ws, "remove_lesson", dict(id=key)))["result"]["undo"]
    assert not mate.book.lessons


def test_familiens_udfordring() -> None:
    book = home(team_points=30, dare_points=0)
    people = book.settings["players"]
    while TEAM[book._dare(TODAY, TEAM)] != ("done", 4):
        book.next_dare(ANNA)
    want, before = 4 * len(people), {w: book.balance(w) for w in people}
    for _ in range(want):  # den ene kan ikke klare det hele selv
        do(book, KID)
    assert book.team(TODAY)["n"] == want and not book.team_won(TODAY)
    for who in people:
        if who != KID:
            assert not book.team_won(TODAY)
            do(book, who)
    last, xp = book.stars[-1]["id"], {w: book.tally[w]["xp"] for w in people}
    assert book.team_won(TODAY) == dict.fromkeys(people, 30) and not book.team_won(TODAY)
    assert book.team(TODAY)["won"] and all(book.tally[w]["xp"] == xp[w] + 30 for w in people)
    assert Book.restore(book.dump(), TODAY).teamed == book.teamed
    assert not book.team(TODAY + timedelta(days=7))["won"]
    # Den sidste var alligevel ikke lavet, så alle mister bonussen. Også når der er valgt en ny
    book.next_dare(ANNA)
    assert book.team(TODAY)["text"] == dare_text("done", want)
    book.take_back(last)
    assert not book.teamed and not [r for r in book.stars if r["text"] == "🤝"]
    for who in people:
        assert book.tally[who]["bonus"] == 0
        assert book.balance(who) == before[who] + sum(
            r["stars"] for r in book.stars if r["who"] == who and r["task"]
        )
    book.set_settings({"team_points": 0})
    assert book.team(TODAY) is None and not book.team_won(TODAY)
    book.set_settings({"team_points": 5, "players": [ANNA], "kids": []})
    assert book.team(TODAY) is None and not book.team_won(TODAY)  # alene er det ikke en familie
    assert Book({"settings": {"star_value": 2.0}}).settings["team_points"] == 0
    for metric, count in TEAM:
        assert all(str(count * 3) in words for words in dare_text(metric, count * 3))


async def test_besked_om_udfordringen(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO], "dare_points": 0, "owner_check": ""})
    while TEAM[mate.book._dare(mate.today, TEAM)] != ("done", 4):
        mate.book.next_dare("")
    events = async_capture_events(hass, "postmate_family_challenge")
    for i in range(8):
        task = {"text": f"Ting {i}", "who": [BO if i else ANNA]}
        [key] = (await ask(ws, "task", dict(task=task)))["result"]["ids"]
        await mate.move_task(key, "done", BO if i else ANNA)
    await hass.async_block_till_done()
    assert len(events) == 1 and events[0].data["who"] == [ANNA, BO]
    told = [c.data for c in phones["bo"] if c.data["data"].get("tag") == "postmate-team"]
    assert len(told) == 1 and "8 " in told[0]["message"]
