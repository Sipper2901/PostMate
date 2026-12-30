"""Opgavetavlen: hvem, hvornår, igen og igen, og beskeder til dem, det gælder."""

from datetime import date

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from test_integration import ask, entry  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import DOMAIN, TASK_DONE
from custom_components.postmate.fields import after

TODAY = date(2026, 12, 28)
ANNA, BO = "person.anna", "person.bo"


def test_linjer_ret_og_flyt() -> None:
    book = Book()
    one, two = book.save_task({"text": " Støvsug \n\n Vask gulv", "who": [ANNA, "x"]}, BO, TODAY)
    assert book.task(two)["text"] == "Vask gulv" and book.task(one)["who"] == [ANNA]
    book.save_task({"id": one, "text": "Støvsug\nstuen", "day": "2026-12-27"}, ANNA, TODAY)
    assert book.task(one)["text"] == "Støvsug stuen" and book.task(one)["by"] == BO
    assert book.move_task(one, "doing", ANNA, TODAY)
    assert book.move_task(one, "done", ANNA, TODAY)
    assert not book.move_task(one, "done", ANNA, TODAY)
    assert book.task(one)["done"] == "2026-12-28" and book.all_tasks()[-1]["id"] == one
    book.move_task(one, "open", ANNA, TODAY)
    assert book.task(one)["done"] is None
    book.move_task(one, "done", ANNA, TODAY)
    book.tidy(date(2027, 1, 20))
    assert one in book.tasks
    assert book.tidy(date(2027, 2, 1)) and list(book.tasks) == [two]


def test_igen_og_paa_skift() -> None:
    book = Book()
    raw = {"text": "Tøm", "who": [ANNA, BO], "every": "week", "turn": True, "day": "2026-12-14"}
    [key] = book.save_task(raw, ANNA, TODAY)
    assert book.move_task(key, "done", ANNA, TODAY)
    task = book.task(key)
    assert (task["day"], task["who"], task["status"]) == ("2027-01-04", [BO, ANNA], "open")
    book.undo_task(key)
    assert (task["day"], task["who"], task["last"]) == ("2026-12-14", [ANNA, BO], None)
    with pytest.raises(BookError):
        book.undo_task(key)
    # Lavet før tid flytter også til næste gang
    book.save_task({**raw, "id": key, "day": "2027-01-01"}, ANNA, TODAY)
    book.move_task(key, "done", ANNA, TODAY)
    assert book.task(key)["day"] == "2027-01-08"
    [daily] = book.save_task({"text": "Kat", "every": "day"}, ANNA, TODAY)
    assert book.task(daily)["day"] == "2026-12-28"


@pytest.mark.parametrize(
    ("start", "every", "last", "want"),
    [
        ("2026-01-31", "month", "2026-01-31", "2026-02-28"),
        ("2026-01-31", "month", "2026-02-28", "2026-03-31"),
        ("2026-12-28", "month", "2026-12-28", "2027-01-28"),
        ("2026-12-28", "weeks", "2027-01-11", "2027-01-25"),
        ("2026-12-28", "day", "2026-12-28", "2026-12-29"),
        ("2027-02-01", "week", "2026-12-28", "2027-02-01"),
    ],
)
def test_naeste_gang(start, every, last, want) -> None:
    got = after(date.fromisoformat(start), every, date.fromisoformat(last))
    assert got.isoformat() == want


def test_backup() -> None:
    book = Book()
    raw = {"text": "Tøm", "who": [ANNA], "every": "month", "day": "2026-12-01", "high": True}
    [key] = book.save_task(raw, ANNA, TODAY)
    book.add_word(key, "Husk filteret", BO, TODAY)
    book.move_task(key, "done", ANNA, TODAY)
    [gone] = book.save_task({"text": "Færdig"}, "", TODAY)
    book.move_task(gone, "done", "", TODAY)
    back = Book.restore(book.dump(), date(2027, 1, 5))
    assert back.tasks[gone] == book.tasks[gone]
    assert back.tasks[key] == book.tasks[key]
    other = Book()
    other.add_missing(back)
    assert set(other.tasks) == {key, gone}
    broken = {**book.dump(), "tasks": {key: {"text": "x"}}}
    with pytest.raises(BookError, match="backup"):
        Book.restore(broken, TODAY)
    assert not Book.restore({k: v for k, v in book.dump().items() if k != "tasks"}, TODAY).tasks


@pytest.mark.parametrize("raw", [{"text": " \n "}, {"text": "x", "day": "nej"}])
def test_nej(raw) -> None:
    with pytest.raises(BookError):
        Book().save_task(raw, "", TODAY)


@pytest.fixture
def phones(hass, entry, hass_admin_user):  # noqa: F811
    who = {"friendly_name": "Anna", "user_id": hass_admin_user.id}
    hass.states.async_set(ANNA, "home", who)
    hass.states.async_set(BO, "home", {"friendly_name": "Bo"})
    entry.runtime_data.book.set_settings(
        {
            "phones": ["mobile_app_anna", "mobile_app_bo"],
            "people": [
                {"id": ANNA, "phone": "mobile_app_anna"},
                {"id": BO, "phone": "mobile_app_bo"},
            ],
        }
    )
    return {x: async_mock_service(hass, "notify", f"mobile_app_{x}") for x in ("anna", "bo")}


async def test_beskeder(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    raw = {"text": "Tøm opvasker", "who": [BO], "day": "2026-12-28"}
    [key] = (await ask(ws, "task", {"task": raw}))["result"]["ids"]
    await hass.async_block_till_done(wait_background_tasks=True)
    [told] = phones["bo"]
    assert told.data["title"] == "New task for you: Tøm opvasker"
    assert told.data["message"] == "From Anna\nDue 28/12"
    assert told.data["data"]["url"] == f"/postmate?task={key}"
    assert not phones["anna"]
    # At rette den siger ikke noget igen
    await ask(ws, "task", {"task": {**raw, "id": key, "note": "Også filteret"}})
    # Bo trykker "Lavet" på beskeden, to gange
    for _ in range(2):
        hass.bus.async_fire("mobile_app_notification_action", {"action": TASK_DONE + key})
        await hass.async_block_till_done(wait_background_tasks=True)
    assert len(phones["bo"]) == 1 and mate.book.task(key)["done"]
    assert [c.data["title"] for c in phones["anna"]] == ["Done: Tøm opvasker"]
    await ask(ws, "task_word", {"id": key, "text": "Tak!"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert phones["bo"][-1].data["message"] == "Anna: Tak!"
    # Slået fra er slået fra
    mate.book.set_settings({"tasks": False})
    await ask(ws, "task", {"task": raw})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(phones["bo"]) == 2


async def test_mind_om(hass, entry, phones) -> None:  # noqa: F811
    mate = entry.runtime_data
    today = mate.today
    mate.book.save_task({"text": "Alles", "day": "2026-12-28"}, "", today)
    mate.book.save_task({"text": "Bos", "who": [BO], "day": "2026-12-26"}, "", today)
    mate.book.save_task({"text": "Senere", "day": "2026-12-29"}, "", today)
    await mate.remind_tasks()
    assert phones["anna"][0].data["message"] == "☑️ Alles"
    assert phones["bo"][0].data["message"] == "☑️ Bos (overdue)\n☑️ Alles"
    await mate.good_morning()
    assert "☑️ Bos" in phones["bo"][1].data["message"]
    assert "Bos" not in phones["anna"][1].data["message"]
    assert [r["text"] for r in mate.for_today()] == ["Bos", "Alles"]


async def test_skaermen(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    [key] = (await ask(ws, "task", {"task": {"text": "Kat", "every": "day"}}))["result"]["ids"]
    await ask(ws, "take_task", {"id": key})
    assert mate.book.task(key)["who"] == [ANNA]
    await ask(ws, "move_task", {"id": key, "status": "done"})
    assert mate.book.task(key)["last"]["by"] == ANNA
    assert mate.public()["tasks"][0]["day"] == "2026-12-29"
    await ask(ws, "undo_task", {"id": key})
    assert mate.book.task(key)["day"] == "2026-12-28"
    wrong = await ask(ws, "move_task", {"id": key, "status": "x"})
    assert wrong["error"]["code"] == "invalid"
    assert (await ask(ws, "remove_task", {"id": key}))["success"]
    assert (await ask(ws, "remove_task", {"id": key}))["error"]["code"] == "gone"
    assert (await ask(ws, "task", {"task": {"text": ""}}))["error"]["code"] == "task"


async def test_huskelisten(hass, entry, phones) -> None:  # noqa: F811
    todo = {"entity_id": "todo.postmate_tasks"}

    async def do(name, **data):
        await hass.services.async_call("todo", name, {**todo, **data}, blocking=True)

    await do("add_item", item="Køb pærer", due_date="2026-12-28")
    raw = {"text": "Klip hæk", "who": [BO], "every": "month"}
    await hass.services.async_call(DOMAIN, "add_task", raw, blocking=True)
    assert hass.states.get("todo.postmate_tasks").state == "2"
    count = hass.states.get("sensor.postmate_tasks")
    assert count.state == "2" and count.attributes["due"] == 2
    assert count.attributes["people"] == {BO: 1}
    await do("update_item", item="Køb pærer", status="completed", description="E27")
    task = next(t for t in entry.runtime_data.book.tasks.values() if t["text"] == "Køb pærer")
    assert task["done"] == "2026-12-28" and task["note"] == "E27"
    await do("update_item", item="Klip hæk", rename="Klip hækken")
    hedge = next(t for t in entry.runtime_data.book.tasks.values() if "hækken" in t["text"])
    assert hedge["who"] == [BO] and hedge["every"] == "month"
    await do("remove_completed_items")
    assert hass.states.get("todo.postmate_tasks").state == "1"
    assert len(entry.runtime_data.book.tasks) == 1


async def test_opslag_med_svar(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    raw = {"text": "Er du hjemme til mad?", "to": [BO], "choices": ["Ja", "Nej"], "color": "pink"}
    assert (await ask(ws, "note", raw))["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    [key] = mate.book.notes
    sent = phones["bo"][0].data
    assert (sent["title"], sent["message"]) == ("Anna asks", "Er du hjemme til mad?")
    yes, no, own = sent["data"]["actions"]
    assert (yes["title"], no["title"], own["behavior"]) == ("Ja", "Nej", "textInput")

    async def press(action, **data):
        event = {"action": action, **data}
        hass.bus.async_fire("mobile_app_notification_action", event)
        await hass.async_block_till_done(wait_background_tasks=True)

    await press(no["action"])
    assert mate.book.notes[key]["replies"] == {BO: "Nej"}
    assert phones["anna"][-1].data["title"] == "Bo replies: Nej"
    await press(own["action"], reply_text=" Kl. 19 ")
    assert mate.public()["notes"][0]["replies"] == {BO: "Kl. 19"}
    for wrong in ("x:0:0", f"{key}:9:0", f"{key}:0:7", f"{key}:0:x", key, f"{key}:0:-"):
        await press("POSTMATE_ANSWER:" + wrong)
    assert mate.book.notes[key]["replies"] == {BO: "Kl. 19"}
    # Den, der har svaret, bliver ikke spurgt igen
    await ask(ws, "ask_again", {"id": key})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(phones["bo"]) == 1
    wrong = await ask(ws, "answer", {"id": key, "text": "Hej"})
    assert wrong["error"]["code"] == "person"
    assert Book.restore(mate.book.dump(), TODAY).notes == mate.book.notes
    # Kun til orientering: ingen knapper
    data = {"text": "Katten er fodret", "who": [BO], "ask": False}
    await hass.services.async_call(DOMAIN, "add_note", data, blocking=True)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert phones["bo"][-1].data["data"].get("actions") is None


async def test_finder_selv_telefonen(hass, entry) -> None:  # noqa: F811
    mobile = MockConfigEntry(domain="mobile_app", data={"device_name": "Bos iPhone"})
    mobile.add_to_hass(hass)
    row = er.async_get(hass).async_get_or_create(
        "device_tracker", "mobile_app", "1", config_entry=mobile
    )
    hass.states.async_set(BO, "home", {"device_trackers": [row.entity_id, "device_tracker.x"]})
    mate = entry.runtime_data
    assert mate.own_phones() == {}
    async_mock_service(hass, "notify", "mobile_app_bos_iphone")
    assert mate.own_phones() == {BO: "mobile_app_bos_iphone"}
    mate.book.set_settings({"people": [{"id": BO, "phone": "mobile_app_ny"}]})
    # Den valgte telefon er ikke i Home Assistant (mere), så beskeden går til den, der er
    assert mate.phones_of(BO) == ["mobile_app_bos_iphone"]
    assert "phone:mobile_app_ny" in mate.problems()
    async_mock_service(hass, "notify", "mobile_app_ny")
    assert mate.phones_of(BO) == ["mobile_app_ny"] and not mate.problems()


async def test_mind_om_naar_morgenbeskeden_kommer_paa_samme_tid(
    hass,
    entry,  # noqa: F811
    phones,  # noqa: F811
    freezer,
) -> None:
    mate = entry.runtime_data
    mate.book.set_settings({"phones": ["mobile_app_anna"], "morning": 8, "task_hour": 8})
    mate.book.save_task({"text": "Alles", "day": "2026-12-28"}, "", mate.today)
    mate.book.save_task({"text": "Bos", "who": [BO], "day": "2026-12-28"}, "", mate.today)
    freezer.move_to(mate.now.astimezone(mate.zone).replace(hour=8, minute=0, second=0))
    await mate._minute(mate.now)
    # Anna har opgaven i sin morgenbesked. Bos egen telefon er ikke på den fælles liste
    assert len(phones["anna"]) == 1 and "Alles" in phones["anna"][0].data["message"]
    assert [c.data["message"] for c in phones["bo"]] == ["☑️ Bos"]


def test_ny_gentagelse_taeller_fra_den_dag_den_staar_til():
    """Fra hver måned til hver uge må ikke flytte ugedagen."""
    book, today = Book(), date(2027, 2, 19)
    key = book.save_task({"text": "Rens", "every": "month", "day": "2027-02-19"}, "", today)[0]
    book.move_task(key, "done", "", today)
    assert book.tasks[key]["day"] == "2027-03-19"
    book.move_task(key, "done", "", date(2027, 3, 19))
    raw = {**book.tasks[key], "id": key, "every": "week"}
    book.save_task(raw, "", date(2027, 3, 20))
    book.move_task(key, "done", "", date(2027, 4, 19))
    assert book.tasks[key]["day"] == "2027-04-26"  # en mandag ligesom den 19.
