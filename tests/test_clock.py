"""Klokkeslæt på opgaverne, hvornår det købte skal gives, og "nu"."""

from datetime import date, datetime, timedelta

import pytest
from test_game import KID, TODAY, press
from test_integration import ask, entry  # noqa: F401
from test_rights import thing
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import SERVED, TASK_DONE
from custom_components.postmate.fields import clock, moment

DAY = TODAY.isoformat()


@pytest.mark.parametrize("bad", ["24:00", "7:5", "nej", "12:60", 5, ["now"], "12:00\n"])
def test_skaeve_klokkeslaet(bad) -> None:
    with pytest.raises(BookError):
        clock(bad)
    with pytest.raises(BookError):
        moment(f"{DAY}T{bad}")


def test_hvornaar() -> None:
    assert [clock(x) for x in (None, "", "now", "07:30:00")] == ["", "", "now", "07:30"]
    assert [moment(x) for x in (None, "now", DAY, f"{DAY}T17:30")] == [
        "", "now", DAY, f"{DAY}T17:30",
    ]  # fmt: skip
    for bad in ("nej", f"{DAY}Tnow"):
        with pytest.raises(BookError):
            moment(bad)


def test_opgave_med_klokkeslaet() -> None:
    book = Book()
    [key] = book.save_task({"text": "Kat", "time": "17:30"}, ANNA, TODAY)
    assert (book.task(key)["day"], book.task(key)["time"]) == (DAY, "17:30")
    # En, der ikke kender klokkeslæt, ændrer det ikke. Uden dag er der intet klokkeslæt
    book.save_task({"id": key, "text": "Katten", "day": "2026-12-30"}, ANNA, TODAY)
    assert book.task(key)["time"] == "17:30"
    book.save_task({"id": key, "text": "Katten", "day": ""}, ANNA, TODAY)
    assert (book.task(key)["day"], book.task(key)["time"]) == (None, "")
    book.save_task({"id": key, "text": "Katten", "day": "2026-12-30", "time": "now"}, ANNA, TODAY)
    assert (book.task(key)["day"], book.task(key)["time"]) == (DAY, "now")
    # Senere rettelser flytter ikke dagen
    raw = {**book.task(key), "id": key}
    book.save_task(raw, ANNA, TODAY + timedelta(days=1))
    assert book.task(key)["day"] == DAY
    book.save_task({"text": "Vigtig", "day": DAY, "high": True}, ANNA, TODAY)
    book.save_task({"text": "Sent", "day": DAY, "time": "20:00"}, ANNA, TODAY)
    book.save_task({"text": "Tidligt", "day": DAY, "time": "08:00"}, ANNA, TODAY)
    book.save_task({"text": "Dagen", "day": DAY}, ANNA, TODAY)
    order = ["Katten", "Vigtig", "Tidligt", "Sent", "Dagen"]
    assert [t["text"] for t in book.all_tasks()] == order
    later = TODAY + timedelta(days=9)
    assert Book.restore(book.dump(), later).tasks == book.tasks


def test_nu_gaelder_kun_en_gang_og_til_tiden() -> None:
    book = Book({"settings": {"players": [ANNA, BO]}})
    [key] = book.save_task({"text": "Kat", "every": "day", "time": "now"}, ANNA, TODAY)
    book.move_task(key, "done", ANNA, TODAY, 12)
    assert book.task(key)["time"] == "" and "ontime" in book.stars[-1]["tags"]
    again = Book.restore(book.dump(), TODAY)
    again.undo_task(key)
    assert again.task(key)["time"] == "now"
    for minute, late in ((30, False), (31, True)):
        [key] = book.save_task({"text": "Hund", "day": DAY, "time": "17:30"}, ANNA, TODAY)
        book.move_task(key, "done", ANNA, TODAY, 17, "", minute)
        assert ("ontime" not in book.stars[-1]["tags"]) is late


def test_koeb_med_tidspunkt() -> None:
    book = Book({"settings": {"players": [ANNA, BO, KID], "kids": [KID]}})
    book.stock(0)
    key = thing(book)
    book.give(BO, 100, 0, "", ANNA, TODAY)
    with pytest.raises(BookError, match="date"):
        book.buy(key, BO, BO, TODAY, [ANNA], "i morgen")
    assert book.balance(BO) == 100  # intet er købt
    row = book.buy(key, BO, BO, TODAY, [ANNA], f"{DAY}T18:00")
    assert row["at"] == f"{DAY}T18:00"
    assert book.set_givers(row["id"], [ANNA], BO)["at"] == f"{DAY}T18:00"
    with pytest.raises(BookError, match="time"):
        book.set_givers(row["id"], [KID], BO, f"{DAY}T99:00")
    assert row["to"] == [ANNA]
    assert book.set_givers(row["id"], [ANNA], ANNA, "now")["at"] == "now"
    old = book.dump()
    assert Book.restore(old, TODAY).stars == book.stars
    for one in old["stars"]:
        del one["at"]
    assert all(r["at"] == "" for r in Book.restore(old, TODAY).stars)


async def test_beskeder_med_klokkeslaet(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID], "phones": []})
    mate.book.give(KID, 100, 0, "", ANNA, TODAY)

    async def settle() -> None:
        await hass.async_block_till_done(wait_background_tasks=True)

    def at(minutes: int) -> datetime:
        return (mate.now + timedelta(minutes=minutes)).astimezone(mate.zone)

    # En, der skal laves nu, går til alle, når den er for alle
    task = {"text": "Hunden", "time": "now"}
    [urgent] = (await ask(ws, "task", {"task": task}))["result"]["ids"]
    await settle()
    assert phones["bo"][-1].data["message"].splitlines()[0] == "⚡ It needs doing now"
    assert not phones["anna"]
    [row] = [r for r in mate.for_today() if r["id"] == urgent]
    assert (row["icon"], row["when"]) == ("⚡", "")

    # Et klokkeslæt: en halv time før og på slaget, men ikke to gange
    when = at(40)
    task = {
        "text": "Maden", "who": [BO], "day": when.date().isoformat(), "time": f"{when:%H:%M}",
    }  # fmt: skip
    [key] = (await ask(ws, "task", {"task": task}))["result"]["ids"]
    await settle()
    assert f"at {when:%H:%M}" in phones["bo"][-1].data["message"]
    due = mate.at(mate.book.task(key))
    count = len(phones["bo"])

    async def tick(moment_: datetime) -> list[str]:
        nonlocal count
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(type(mate), "now", property(lambda _: moment_))
            await mate.remind_clock()
        new = [c.data["title"] for c in phones["bo"][count:]]
        count = len(phones["bo"])
        return new

    early = due - timedelta(minutes=30)
    assert await tick(early - timedelta(minutes=1)) == []
    assert await tick(early) == [f"Soon, at {when:%H:%M}: Maden"]
    assert phones["bo"][-1].data["data"]["actions"][0]["action"] == TASK_DONE + key
    assert await tick(early + timedelta(minutes=1)) == []
    assert await tick(due) == ["It's time: Maden"]
    assert await tick(due + timedelta(minutes=1)) == []

    # Det købte: hvornår det skal gives
    item, words = thing(mate.book), due.strftime("%Y-%m-%dT%H:%M")
    got = (await ask(ws, "buy", {"id": item, "who": KID, "to": [BO], "at": words}))["result"]
    await settle()
    assert f"To be given today at {when:%H:%M}" in phones["bo"][-1].data["message"]
    count, mate._clock = len(phones["bo"]), early - timedelta(minutes=1)
    mate.book.remove_task(key)
    assert await tick(due) == ["It's time: 🎁 Bog things to ?"]
    assert phones["bo"][-1].data["data"]["actions"][0]["action"] == SERVED + got["id"]
    # Den bliver flyttet til nu, og Bo får det at vide
    assert (await ask(ws, "givers", {"id": got["id"], "to": [BO], "at": "now"}))["success"]
    await settle()
    assert "now" in phones["bo"][-1].data["message"]
    # Er det planlagt til en anden dag, bliver der ikke mindet om det før
    row = mate.book.bought(got["id"])
    row.update(day="2026-12-01", at=(mate.today + timedelta(days=2)).isoformat())
    count = len(phones["bo"])
    await mate.remind_givers()
    assert len(phones["bo"]) == count
    row.update(day=mate.today.isoformat(), at=mate.today.isoformat())
    await mate.remind_givers()
    assert len(phones["bo"]) == count + 1
    await press(hass, SERVED + got["id"])
    assert not mate.public()["bought"]


async def test_handling_og_huskeliste(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    day = (mate.today + timedelta(days=1)).isoformat()
    data = {"text": "Post", "day": day, "time": "16:15:00"}
    await hass.services.async_call("postmate", "add_task", data, blocking=True)
    await hass.services.async_call("postmate", "add_task", {"text": "Ild", "now": True}, True)
    tasks = {t["text"]: t for t in mate.book.tasks.values()}
    assert (tasks["Post"]["time"], tasks["Ild"]["time"]) == ("16:15", "now")
    await hass.async_block_till_done()
    [todo] = hass.states.async_entity_ids("todo")

    async def update(item: str, **more: object) -> None:
        data = {"entity_id": todo, "item": item, **more}
        await hass.services.async_call("todo", "update_item", data, blocking=True)

    await update("Post", rename="Posten")
    assert (tasks["Post"]["text"], tasks["Post"]["time"]) == ("Posten", "16:15")
    await update("Ild", rename="Ilden")
    assert tasks["Ild"]["time"] == "now"
    await update("Posten", due_datetime=f"{day} 09:05:00")
    assert (tasks["Post"]["day"], tasks["Post"]["time"]) == (day, "09:05")
    await update("Posten", due_date=day)
    assert tasks["Post"]["time"] == ""
    past = (mate.today - timedelta(days=1)).isoformat()
    tasks["Post"].update(day=past)
    assert mate.overdue(tasks["Post"]) and not mate.overdue(tasks["Ild"])
    tasks["Post"].update(day=mate.today.isoformat(), time="00:00")
    assert mate.overdue(tasks["Post"]) and "overdue" in mate._task_line(tasks["Post"])
    assert date.fromisoformat(tasks["Ild"]["day"]) == mate.today
