"""Point efter et ja fra den, der lavede opgaven, egne point og maskiner, der siger til."""

import os
from datetime import timedelta

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_game import KID, TODAY, home, press
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import STAR_NO, STAR_OK
from custom_components.postmate.machines import MAX_MACHINES, is_done, kind

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200


def made(book, by, who, **more):
    """En opgave fra by, som who klarer. Svarer med opgaven og linjen på kontoen."""
    [key] = book.save_task({"text": "Støvsug", "who": [who], "stars": 5, **more}, by, TODAY)
    book.move_task(key, "done", who, TODAY, 12)
    return key, book.stars[-1]


def test_den_anden_skal_sige_ja() -> None:
    book = home(owner_check="photo")
    key, row = made(book, ANNA, BO)
    assert row["wait"] and row["owner"] == ANNA and book.balance(BO) == 0 and BO not in book.tally
    for by, why in ((BO, "owner"), ("", "owner"), ("person.fremmed", "owner"), (KID, "adult")):
        with pytest.raises(BookError, match=why):
            book.approve(row["id"], True, by)
    book.approve(row["id"], True, ANNA)
    assert book.balance(BO) == 5 and book.tally[BO]["done"] == 1
    # Ens egne opgaver, og dem fra en automation, skal ingen sige ja til
    for by in (BO, ""):
        assert not made(book, by, BO)[1]["wait"]
    # Sætter den, der lavede opgaven, selv krydset, er det et ja
    [key] = book.save_task({"text": "Bord", "who": [BO], "stars": 1}, ANNA, TODAY)
    book.move_task(key, "done", ANNA, TODAY)
    assert not book.stars[-1]["wait"] and book.stars[-1]["who"] == BO
    # Et barn må svare på sine egne opgaver, men ikke på de andres
    _, row = made(book, KID, BO)
    book.approve(row["id"], True, KID)
    # Den anden forælder kan også svare for et barn
    _, row = made(book, ANNA, KID)
    with pytest.raises(BookError, match="adult"):
        book.approve(row["id"], True, KID)
    book.approve(row["id"], True, BO)
    # Skal en voksen sige ja til børnene, er et andet barn ikke nok
    book.set_settings({"star_check": True, "kids": [KID, "person.eva"]})
    _, row = made(book, "person.eva", KID, xp=20)
    assert row["wait"] and not row["owner"]
    with pytest.raises(BookError, match="adult"):
        book.approve(row["id"], True, "person.eva")
    # Slås det fra, kan det, der venter, stadig godkendes
    _, row = made(book, ANNA, BO)
    book.set_settings({"owner_check": ""})
    book.approve(row["id"], True, BO)
    with pytest.raises(BookError, match="invalid"):
        book.set_settings({"owner_check": "måske"})


def test_et_nej_aabner_opgaven_igen() -> None:
    book = home(owner_check="yes")
    key, row = made(book, ANNA, BO)
    book.approve(row["id"], False, ANNA)
    task = book.task(key)
    assert task["status"] == "open" and task["done"] is None and task["last"] is None
    assert not book.stars
    key, row = made(book, ANNA, BO, every="day", turn=False)
    assert book.task(key)["day"] == (TODAY + timedelta(days=1)).isoformat()
    book.approve(row["id"], False, ANNA)
    assert book.task(key)["day"] == TODAY.isoformat() and not book.stars
    # Er den lavet igen siden, bliver den ikke åbnet, og er den slettet, sker der ikke mere
    book.move_task(key, "done", BO, TODAY)
    first = book.stars[-1]
    book.move_task(key, "done", BO, TODAY)
    day = book.task(key)["day"]
    book.approve(first["id"], False, ANNA)
    assert book.task(key)["day"] == day and len(book.stars) == 1
    book.remove_task(key)
    book.approve(book.stars[0]["id"], False, ANNA)
    assert not book.stars


def test_ikke_det_samme_til_alle() -> None:
    book = home(owner_check="yes")
    raw = {"text": "Vask op", "stars": 5, "xp": 7, "own": {KID: "20", BO: 0, ANNA: ""}}
    [key] = book.save_task(raw, "", TODAY)
    assert book.task(key)["own"] == {KID: 20, BO: 0}
    for who, points in ((KID, 20), (BO, 0), (ANNA, 5)):
        book.move_task(key, "done", who, TODAY)
        assert (book.stars[-1]["who"], book.balance(who)) == (who, points)
        assert book.stars[-1]["xp"] == 7
        book.move_task(key, "open", ANNA, TODAY)
    # Et barn kan ikke give sig selv mere, og en ændring uden feltet lader dem stå
    book.save_task({"id": key, "text": "Vask op", "own": {KID: 900}}, KID, TODAY)
    book.save_task({"id": key, "text": "Vask op nu"}, ANNA, TODAY)
    assert book.task(key)["own"] == {KID: 20, BO: 0}
    for wrong, why in (({KID: 1001}, "number"), ({KID: "x"}, "number"), ([1], "invalid")):
        with pytest.raises(BookError, match=why):
            book.save_task({**raw, "own": wrong}, ANNA, TODAY)
    assert Book.restore(Book(book.dump()).dump(), TODAY).task(key)["own"] == {KID: 20, BO: 0}


def test_maskiner_paa_skift() -> None:
    book = home()
    row = {"id": "sensor.opvask", "name": "Bosch", "text": "Tøm den", "who": [ANNA, BO, KID],
           "stars": 5, "xp": 5, "own": {KID: 9}}  # fmt: skip
    book.save_machine(row, ANNA)
    everyone = {ANNA, BO, KID}

    def next_one(home_now) -> str:
        key = book.machine_done("sensor.opvask", home_now, TODAY)
        assert not book.machine_done("sensor.opvask", home_now, TODAY)  # den står der allerede
        [who] = book.task(key)["who"]
        book.move_task(key, "done", who, TODAY)
        return who

    # Bo er ude, så Ida tager den, og Bo står først næste gang
    turns = [next_one(everyone), next_one({ANNA, KID}), next_one(everyone), next_one(everyone)]
    assert turns == [ANNA, KID, BO, ANNA]
    assert next_one(set()) == KID  # ingen er hjemme, så den næste i rækken
    assert book.balance(KID) == 18 and book.balance(BO) == 5
    assert not any(r["wait"] for r in book.stars)
    book.save_machine({**row, "who": [KID, ANNA, BO]}, ANNA)  # turen begynder ikke forfra
    assert book.machines["sensor.opvask"]["who"] == [BO, ANNA, KID]
    again = Book.restore(Book(book.dump()).dump(), TODAY)
    assert again.machines == book.machines
    book.save_machine({**row, "turn": False}, ANNA)
    key = book.machine_done("sensor.opvask", everyone, TODAY)
    assert set(book.task(key)["who"]) == everyone
    for wrong, by, why in (
        ({"id": "light.x"}, ANNA, "invalid"), ({"text": " "}, ANNA, "task"),
        ({"stars": 1001}, ANNA, "number"), ({}, KID, "adult"),
    ):  # fmt: skip
        with pytest.raises(BookError, match=why):
            book.save_machine({**row, **wrong}, by)
    with pytest.raises(BookError, match="gone"):
        book.remove_machine("sensor.x", ANNA)
    other = home()
    for n in range(MAX_MACHINES):
        other.save_machine({**row, "id": f"sensor.m{n}"}, ANNA)
    with pytest.raises(BookError, match="full"):
        other.save_machine(row, ANNA)
    book.add_missing(other)
    assert len(book.machines) == MAX_MACHINES and "sensor.opvask" in book.machines
    book.remove_machine("sensor.opvask", ANNA)


def test_ordene_fra_maskinerne() -> None:
    for word in ("finished", "Finish", "END", "program_ended", "Cycle complete", "end_of_cycle"):
        assert is_done(word), word
    for word in ("run", "pause", "ready", "idle", None, "unavailable", "extended"):
        assert not is_done(word), word
    for name, what in (
        ("Opvaskemaskine", "dishwasher"), ("sensor.dishwasher_state", "dishwasher"),
        ("Vaskemaskine", "washer"), ("Washer dryer", "washer"), ("Tørretumbler", "dryer"),
        ("LaundryCare.Dryer.Option", "dryer"), ("LaundryCare", ""), ("Ender 3 printer", ""),
    ):  # fmt: skip
        assert kind(name) == what, name
    assert kind("Bosch", None, "xx-Dishcare.Dishwasher.Option.HalfLoad") == "dishwasher"


async def test_fra_billede_til_point(hass, entry, phones, hass_client, hass_ws_client) -> None:  # noqa: F811
    mate, web, ws = entry.runtime_data, await hass_client(), await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO, KID], "kids": [KID]})

    async def settle():
        await hass.async_block_till_done(wait_background_tasks=True)

    async def upload(data=JPEG):
        return await web.post("/api/postmate/photo", data=data)

    assert (await upload(b"<svg onload=alert(1)>")).status == 415
    assert (await upload(b"\xff\xd8\xff" + b"0" * 6 * 1024 * 1024)).status == 413
    photo = (await (await upload()).json())["id"]
    assert (await web.get(f"/api/postmate/photo/{photo}")).status == 404  # ikke brugt endnu
    raw = {"text": "Slå græs", "who": [BO], "stars": 5, "xp": 5}
    [key] = await mate.save_task(raw, ANNA)
    for wrong in ("../../secrets.yaml", "a" * 32, 7):
        with pytest.raises(BookError, match="photo"):
            await mate.move_task(key, "done", BO, wrong)
    await mate.move_task(key, "done", BO, photo)
    await settle()
    told = phones["anna"][-1].data
    [row] = mate.public()["waiting"]
    assert told["title"] == "Bo did: Slå græs" and len(phones["anna"]) == 1  # kun én besked om den
    assert told["data"]["url"] == f"/postmate?points={row['id']}"
    assert [a["action"] for a in told["data"]["actions"]] == [
        STAR_OK + row["id"],
        STAR_NO + row["id"],
    ]
    seen = await web.get(told["data"]["image"], headers={"Authorization": ""})
    assert seen.status == 200 and await seen.read() == JPEG
    assert seen.headers["Content-Type"] == "image/jpeg"
    # Det samme billede kan ikke bruges to gange
    [other] = await mate.save_task({**raw, "text": "Igen"}, ANNA)
    with pytest.raises(BookError, match="photo"):
        await mate.move_task(other, "done", BO, photo)
    # Uden et login på telefonen er det ingen
    await press(hass, STAR_OK + row["id"])
    assert mate.book.balance(BO) == 0
    done = await ask(ws, "star", {"id": row["id"], "ok": True})
    await settle()
    assert done["success"] and mate.book.balance(BO) == 5
    assert "Approved: Slå græs" in [c.data.get("title") for c in phones["bo"]]
    assert {"message": "clear_notification", "data": {"tag": f"postmate-{row['id']}"}} in [
        c.data for c in phones["anna"]
    ]
    assert (await web.get(f"/api/postmate/photo/{photo}")).status == 404
    # Et nej, og et billede, der kommer bagefter
    await mate.move_task(other, "done", BO)
    [row] = mate.public()["waiting"]
    late = (await (await upload()).json())["id"]
    with pytest.raises(BookError, match="photo"):
        await mate.show(row["id"], "", BO)
    with pytest.raises(BookError, match="adult"):
        await mate.show(row["id"], late, KID)
    await mate.show(row["id"], late, BO)
    await settle()
    assert late in phones["anna"][-1].data["data"]["image"]
    assert (await ask(ws, "star", {"id": row["id"], "ok": False}))["success"]
    await settle()
    assert "Not approved yet: Igen" in [c.data.get("title") for c in phones["bo"]]
    assert mate.book.task(other)["status"] == "open"
    # Billederne bliver slettet, når de er en time gamle og ikke bruges
    mate._sweep()
    assert (mate.folder / late).exists()
    for path in mate.folder.iterdir():
        os.utime(path, (1, 1))
    (mate.folder / "min egen fil.txt").write_text("x")
    await mate.move_task(other, "done", BO, late)
    mate._sweep()
    assert {p.name for p in mate.folder.iterdir()} == {late, "min egen fil.txt"}
    for path in mate.folder.iterdir():
        path.unlink()


async def test_mind_om_et_svar(hass, entry, phones) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.set_settings({"players": [ANNA, BO]})
    _, row = made(mate.book, ANNA, BO)
    row["day"] = mate.today.isoformat()
    await mate.remind_waiting()
    assert not phones["anna"]  # den er lige lavet
    row["day"] = (mate.today - timedelta(days=1)).isoformat()
    await mate.remind_waiting()
    [told] = phones["anna"]
    assert told.data["title"] == "Waiting for your answer: 1" and not phones["bo"]
    assert "Bo did: Støvsug" in told.data["message"]
    mate.book.settings["phones"] = []
    assert await mate.test() == 2  # hver persons egen telefon bliver også prøvet


async def test_maskinen_siger_selv_til(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"players": [ANNA, BO]})
    owner = MockConfigEntry(domain="miele")
    owner.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("miele", "1")}, name="Køkken"
    )
    sensor = er.async_get(hass).async_get_or_create(
        "sensor", "miele", "Dishcare.Dishwasher.state", device_id=device.id, config_entry=owner,
        suggested_object_id="koekken",
    ).entity_id  # fmt: skip
    options = {"options": ["in_use", "program_ended", "off"]}
    hass.states.async_set(sensor, "in_use", options)
    hass.states.async_set("sensor.printer", "finished", {"friendly_name": "3D printer"})
    [found] = (await ask(ws, "machines", {}))["result"]["found"]
    assert found == {"id": sensor, "name": "Køkken", "kind": "dishwasher",
                     "text": "Empty the dishwasher"}  # fmt: skip
    machine = {**found, "who": [BO, ANNA], "stars": 5, "xp": 5}
    assert (await ask(ws, "machine", {"machine": machine}))["success"]
    assert mate.public()["machines"][0]["name"] == "Køkken"

    async def state(value) -> int:
        hass.states.async_set(sensor, value, options)
        await hass.async_block_till_done(wait_background_tasks=True)
        return len(mate.book.tasks)

    assert await state("program_ended") == 1
    [task] = mate.book.tasks.values()
    assert task["who"] == [BO] and task["day"] == mate.today.isoformat()
    assert phones["bo"][-1].data["title"] == "New task for you: Empty the dishwasher"
    # Den bliver ved med at melde det samme, og forsvinder undervejs
    assert [await state(x) for x in ("off", "in_use", "program_ended")] == [1, 1, 1]
    mate._ran.clear()
    await mate.move_task(next(iter(mate.book.tasks)), "done", BO)
    assert [await state(x) for x in ("unavailable", "program_ended")] == [1, 1]
    assert [await state(x) for x in ("in_use", "unavailable", "program_ended")] == [1, 1, 2]
    # En almindelig maskine, som WattMate følger på strømmen. Er der ingen valgt, spørges alle
    mate.book.save_machine({"id": "wattmate:abc", "text": "Tøm tumbleren", "stars": 4}, ANNA)
    hass.bus.async_fire("wattmate_run_done", {"machine": "abc", "name": "Tumbler"})
    hass.bus.async_fire("wattmate_run_done", {"machine": "ukendt"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(mate.book.tasks) == 3
    for phone in ("anna", "bo"):
        assert phones[phone][-1].data["message"] == "The first one to do it gets 4 points."
    assert (await ask(ws, "remove_machine", {"id": sensor}))["success"]
    mate._ran.clear()
    assert [await state(x) for x in ("in_use", "program_ended")] == [3, 3]
