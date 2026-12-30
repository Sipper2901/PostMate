"""PostMate i Home Assistant."""

import json

import pytest
import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.postmate.carriers import GLS
from custom_components.postmate.const import DOMAIN

EVENTS = {
    "calendar.affald": [
        {"start": "2026-12-29", "end": "2026-12-30", "summary": "Restaffald"},
        {"start": "2026-12-29", "end": "2026-12-30", "summary": "Madaffald"},
    ],
    "calendar.hjem": [
        {"start": "2026-12-29", "end": "2026-12-30", "summary": "🗑️ Skrald: Rest, Mad"},
        {
            "start": "2026-12-28T18:00:00+01:00",
            "end": "2026-12-28T19:00:00+01:00",
            "summary": "Svømning",
        },
    ],
}


@pytest.fixture
async def entry(hass, hass_storage, freezer):
    await hass.config.async_set_time_zone("Europe/Copenhagen")
    freezer.move_to("2026-12-28T11:00:00+00:00")
    await async_setup_component(hass, "homeassistant", {})

    async def answer(call):
        entity = call.data["entity_id"]
        if entity not in EVENTS:
            raise HomeAssistantError("nej")
        return {entity: {"events": EVENTS[entity]}}

    hass.services.async_register(
        "calendar", "get_events", answer, supports_response=SupportsResponse.ONLY
    )
    hass.states.async_set("calendar.affald", "off", {"friendly_name": "Affald"})
    hass.states.async_set("calendar.hjem", "off", {"friendly_name": "Hjem"})
    row = MockConfigEntry(domain=DOMAIN, title="PostMate")
    row.add_to_hass(hass)
    assert await hass.config_entries.async_setup(row.entry_id)
    await hass.async_block_till_done()
    return row


async def ask(client, action, data=None):
    await client.send_json_auto_id({"type": "postmate/do", "action": action, "data": data or {}})
    while (answer := await client.receive_json())["type"] == "event":
        pass
    return answer


def gls(hass, status, number="123"):
    row = {"carrier": "GLS", "barcode": number, "sender": "Butik", "status": status}
    hass.states.async_set("sensor.gls_incoming_parcels", "1", {"parcels": [row]})


async def test_opsaetning(hass) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert done["type"] == "create_entry"


async def test_kalendere_og_affald(hass, entry, hass_ws_client, freezer) -> None:
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    found = (await ask(ws, "suggest"))["result"]["calendars"]
    assert [(c["name"], c["waste"]) for c in found] == [("Affald", True), ("Hjem", False)]
    settings = {
        "waste": ["calendar.affald"],
        "calendars": [{"id": "calendar.hjem", "color": "#ff0000"}, {"id": "calendar.vaek"}],
        "phones": ["mobile_app_a"],
        "morning": "7",
    }
    assert (await ask(ws, "settings", {"settings": settings}))["success"]
    data = mate.public()
    assert data["waste"] == [
        {"day": "2026-12-29", "what": ["Restaffald", "Madaffald"], "out": False}
    ]
    assert [e["title"] for e in data["events"]] == ["Svømning"]  # skrald vises ikke to gange
    assert data["events"][0]["from"] == "18:00" and data["late"] == ["calendar.vaek"]
    state = hass.states.get("sensor.postmate_next_waste_collection")
    assert state.state == "2026-12-29" and state.attributes["types"] == ["Restaffald", "Madaffald"]

    settings["calendars"].pop()
    assert (await ask(ws, "settings", {"settings": settings}))["success"]
    assert mate.public()["late"] == []

    sent = async_mock_service(hass, "notify", "mobile_app_a")
    freezer.move_to("2026-12-28T18:00:00+00:00")  # kl. 19
    await mate._minute(mate.now)
    assert "Restaffald, Madaffald" in sent[0].data["title"]
    press = {"action": sent[0].data["data"]["actions"][0]["action"]}
    hass.bus.async_fire("mobile_app_notification_action", press)
    hass.bus.async_fire("mobile_app_notification_action", {"action": "POSTMATE_OUT:x"})
    await hass.async_block_till_done()
    assert mate.public()["waste"][0]["out"]
    await mate._minute(mate.now)
    assert len(sent) == 1  # de er stillet ud, så der bliver ikke spurgt igen
    freezer.move_to("2026-12-29T06:00:00+00:00")
    await mate._minute(mate.now)
    assert "Restaffald" in sent[1].data["message"]


async def test_pakker(hass, entry, hass_ws_client) -> None:
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings({"phones": ["mobile_app_a"]})
    sent = async_mock_service(hass, "notify", "mobile_app_a")
    gls(hass, "in_transit")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.postmate_parcels_coming").state == "1" and not sent
    parcel = {"name": "Sko", "number": "123", "code": "9876"}
    key = (await ask(ws, "parcel", {"parcel": parcel}))["result"]["id"]
    gls(hass, "at_pickup_point")
    await hass.async_block_till_done()
    assert len(sent) == 1 and sent[0].data["title"].startswith("Sko")
    assert "9876" not in str(sent[0].data)
    assert hass.states.get("sensor.postmate_parcels_ready_to_collect").state == "1"
    found = await hass.services.async_call(
        DOMAIN, "get_overview", {}, blocking=True, return_response=True
    )
    assert found["parcels"][0]["name"] == "Sko" and "code" not in found["parcels"][0]
    # Udgående pakker er ikke på vej til huset
    hass.states.async_set("sensor.x_outgoing_parcels", "1", {"parcels": [{"barcode": "9"}]})
    await hass.async_block_till_done()
    assert len(mate.parcels()) == 1
    # Efter en genstart kommer der ikke den samme besked igen
    assert await hass.config_entries.async_reload(entry.entry_id)
    await entry.runtime_data.check_parcels()
    assert len(sent) == 1
    assert (await ask(ws, "got_parcel", {"id": key}))["success"]
    assert hass.states.get("sensor.postmate_parcels_coming").state == "0"


async def test_fragtfirmaet_foelger_selv(hass, entry, hass_ws_client) -> None:
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    calls = async_mock_service(hass, "gls", "track_parcel")
    assert (await ask(ws, "trackers"))["result"]["trackers"] == ["gls"]
    data = {"parcel": {"name": "Sko", "number": "123"}, "follow": "gls"}
    assert (await ask(ws, "parcel", data))["success"]
    assert calls[0].data == {"tracking_code": "123"}
    data = {"parcel": {"name": "X", "number": "9"}, "follow": "light"}
    assert (await ask(ws, "parcel", data))["error"]["code"] == "follow"
    assert len(mate.book.parcels) == 1


async def test_handlinger_og_vejr(hass, entry) -> None:
    async def forecast(call):
        rows = [{"datetime": "2026-12-28T14:00:00+00:00", "precipitation": 2}]
        return {"weather.hjem": {"forecast": rows}}

    hass.services.async_register(
        "weather", "get_forecasts", forecast, supports_response=SupportsResponse.ONLY
    )
    hass.states.async_set("weather.hjem", "rainy", {"temperature": 4, "temperature_unit": "°C"})
    mate = entry.runtime_data
    mate.book.set_settings({"weather": "weather.hjem"})
    await mate.fetch()
    assert mate.public()["weather"]["rain"].startswith("2026-12-28T14:00")
    parcel = {"name": "Bog", "day": "2026-12-30"}
    await hass.services.async_call(DOMAIN, "add_parcel", parcel, blocking=True)
    await hass.services.async_call(DOMAIN, "add_note", {"text": "Husk nøgler"}, blocking=True)
    data = mate.public()
    assert data["parcels"][0]["day"] == "2026-12-30" and data["notes"][0]["text"] == "Husk nøgler"
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "add_parcel", {"name": " "}, blocking=True)


async def test_backup_og_rettigheder(
    hass, entry, hass_client, hass_ws_client, hass_read_only_access_token
) -> None:
    mate = entry.runtime_data
    mate.book.add_note("Hej")
    http, ws = await hass_client(), await hass_ws_client(hass)
    data = await (await http.get("/api/postmate/backup")).read()
    mate.book.notes = {}
    found = await (await http.post("/api/postmate/backup", data=data)).json()
    assert found["notes"] == 1 and not mate.book.notes
    assert (await ask(ws, "import", {"how": "replace"}))["success"]
    assert len(mate.book.notes) == 1
    assert (await http.post("/api/postmate/backup", data=b"nej")).status == 400
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    assert (await ask(guest, "settings", {"settings": {}}))["error"]["code"] == "admin"
    assert (await ask(guest, "note", {"text": "Fra gangen"}))["success"]


async def test_foelger_selv_pakken(hass, entry, hass_ws_client, aioclient_mock, freezer) -> None:
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    mate.book.set_settings(
        {
            "phones": ["mobile_app_a", "mobile_app_b"],
            "people": [{"id": "person.anna", "phone": "mobile_app_a"}],
        }
    )
    anna = async_mock_service(hass, "notify", "mobile_app_a")
    bo = async_mock_service(hass, "notify", "mobile_app_b")

    def answer(info):
        aioclient_mock.clear_requests()
        aioclient_mock.get(GLS, json={"tuStatus": [{"progressBar": {"statusInfo": info}}]})

    answer("INTRANSIT")
    parcel = {"name": "Sko", "number": "123", "carrier": "GLS", "who": "person.anna"}
    assert (await ask(ws, "parcel", {"parcel": parcel}))["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mate.parcels()[0]["status"] == "in_transit" and mate.parcels()[0]["auto"]
    answer("DELIVEREDPS")
    await mate.follow()
    assert aioclient_mock.call_count == 0  # det er ikke tid endnu
    freezer.tick(3000)
    await mate.follow()
    assert len(anna) == 1 and not bo and "Sko" in anna[0].data["title"]
    # Et firma, der ikke svarer, bliver ladt i fred en time
    aioclient_mock.clear_requests()
    aioclient_mock.get(GLS, status=503)
    freezer.tick(3000)
    await mate.follow()
    freezer.tick(3000)
    await mate.follow()
    assert aioclient_mock.call_count == 1 and mate.parcels()[0]["status"] == "at_pickup_point"
    await mate.good_morning()
    assert "Sko" in anna[-1].data["message"] and "Sko" not in bo[-1].data["message"]


async def test_mail(hass, entry, aioclient_mock) -> None:
    mate = entry.runtime_data
    aioclient_mock.get(GLS, status=404)
    asked = []

    async def fetch(call):
        asked.append(call.data["uid"])
        return {"text": "<p>Pakkenummer: 12345678901</p><p>Klar til afhentning</p>"}

    hass.services.async_register("imap", "fetch", fetch, supports_response=SupportsResponse.ONLY)
    mate.book.set_settings({"mails": [{"id": "konto", "who": "person.anna"}], "phones": ["p"]})
    sent = async_mock_service(hass, "notify", "p")
    await mate.check_parcels()

    async def mail(uid, sender, account="konto"):
        data = {"entry_id": account, "uid": uid, "sender": sender, "subject": "Hej", "text": "x"}
        hass.bus.async_fire("imap_content", data)
        await hass.async_block_till_done()

    await mail("1", "ven@example.com")
    await mail("2", "info@gls-group.eu", "fremmed")
    assert not asked and not mate.book.parcels  # private mails bliver aldrig hentet
    await mail("3", "info@gls-group.eu")
    assert asked == ["3"] and mate.parcels()[0]["who"] == "person.anna" and len(sent) == 1
    mate.book.remove_parcel(mate.parcels()[0]["own"])
    await mail("3", "info@gls-group.eu")  # den samme igen efter en genstart
    assert asked == ["3"] and not mate.book.parcels


async def test_affald_uden_andre(hass, entry, hass_ws_client, aioclient_mock, freezer) -> None:
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    url = "https://portal-api.kredslob.dk/api/calendar/address/7"
    loads = [{"date": "2027-01-02", "fractions": ["Rest"]}]
    aioclient_mock.get(url, json=[{"plannedLoads": loads}])
    settings = {
        "addresses": [{"town": "Aarhus", "id": "7", "name": "Testvej 1"}],
        "plans": [{"name": "Pap", "start": "2026-12-29", "weeks": 4}],
    }
    assert (await ask(ws, "settings", {"settings": settings}))["success"]
    want = [("2026-12-29", ["Pap"]), ("2027-01-02", ["Rest"]), ("2027-01-26", ["Pap"])]
    assert [(r["day"], r["what"]) for r in mate.waste()] == want
    await mate.fetch()
    assert aioclient_mock.call_count == 1  # to gange i døgnet er nok
    aioclient_mock.clear_requests()
    aioclient_mock.get(url, status=500)
    freezer.tick(50000)
    await mate.fetch()
    assert [(r["day"], r["what"]) for r in mate.waste()] == want  # de gamle dage bliver stående
    assert mate.public()["late"] == ["bins"]
    aioclient_mock.get("https://adressevaelger.dk/adresser/soeg", status=500)
    where = {"town": "Aarhus", "post": "8000", "street": "Testvej", "number": "1"}
    assert (await ask(ws, "address", where))["error"]["code"] == "lookup"
    found = await ask(ws, "read", {"text": "GLS pakke 12345678901"})
    assert found["result"]["carrier"] == "GLS"


async def test_finder_selv_skraldespandene(hass, entry, hass_ws_client) -> None:
    """Sensorer fra Waste Collection Schedule bliver budt til med ét tryk."""
    hass.states.async_remove("calendar.affald")
    registry = er.async_get(hass)
    for name, day in (("Restaffald", "2027-01-05"), ("Glas", "2027-01-12")):
        row = registry.async_get_or_create(
            "sensor", "waste_collection_schedule", name, suggested_object_id=f"affald_{name}"
        )
        hass.states.async_set(row.entity_id, "om 3 dage", {day: name})
    hass.states.async_set("sensor.waste_bin_fill", "40", {"unit_of_measurement": "%"})
    ws = await hass_ws_client(hass)
    auto = (await ask(ws, "suggest"))["result"]["auto"]
    assert auto["ids"] == ["sensor.affald_restaffald", "sensor.affald_glas"]
    assert auto["days"] == [["2027-01-05", "Restaffald"], ["2027-01-12", "Glas"]]


async def test_et_navn_der_er_et_tal(hass, entry, hass_ws_client) -> None:
    """Et script kan give en enhed et tal som navn. Det må ikke vælte listerne."""
    hass.states.async_set("calendar.a", "off", {"friendly_name": 2})
    hass.states.async_set("calendar.b", "off", {"friendly_name": "Skrald"})
    hass.states.async_set("person.a", "home", {"friendly_name": 3})
    answer = await ask(await hass_ws_client(hass), "suggest")
    assert {"2", "Skrald"} <= {r["name"] for r in answer["result"]["calendars"]}
    assert entry.runtime_data.name("person.a") == "3"


async def test_med_i_den_samlede_backup(hass, entry, tmp_path) -> None:
    """Gennem ✨-menuen: lav filen, ødelæg alt, og hent det ind igen."""
    hass.config.language = "da"
    mate, menu = entry.runtime_data, hass.data["mates_hub"]
    mate.book.add_note("Hej")
    before = json.loads(json.dumps(mate.book.dump()))
    assert (await menu.backup())["apps"] == ["PostMate"]
    mate.book.notes = {}
    mate.book.away = {"back": "2026-12-31"}  # rejsen er begyndt siden
    seen = await menu.look(menu.made[0])
    assert seen["apps"][0]["state"] == "ok" and "1 sedler" in seen["apps"][0]["text"]
    assert len(await menu.restore(["postmate"], True, seen["preview"])) == 2
    now = json.loads(json.dumps(mate.book.dump()))
    assert now.pop("away") and before.pop("away") is None
    assert now["settings"].pop("ready") and not before["settings"].pop("ready")  # er hentet nu
    assert now == before


async def test_det_der_er_galt_staar_under_reparationer(hass, entry) -> None:
    mate = entry.runtime_data
    assert mate.problems() == {}
    mate.book.settings["phones"] = ["mobile_app_væk"]
    mate._bins_late = True
    assert set(mate.problems()) == {"phone:mobile_app_væk", "bins"}


async def test_et_tal_som_person_bliver_afvist(hass, entry) -> None:
    for service in ("add_note", "add_task"):
        for bad in (1, 0.5, True, [3]):
            with pytest.raises(vol.Invalid):
                await hass.services.async_call(
                    "postmate", service, {"text": "Hej", "who": bad}, blocking=True
                )
