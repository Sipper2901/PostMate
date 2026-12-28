"""Aftensmaden sammen med MenuMate: hvem laver den, og hvad skal den være?"""

import asyncio

import pytest
from homeassistant.util import dt as dt_util
from test_integration import entry  # noqa: F401

from custom_components.postmate import mates
from custom_components.postmate.book import BookError
from custom_components.postmate.coordinator import same_person


def kitchen(hass, answer=True):
    """En MenuMate med to retter i dag."""
    today = dt_util.now().date().isoformat()
    row = {"id": today, "day": today, "dish": "Lasagne", "cook": "", "people": ["Anna", "Bo"]}
    row |= {"options": [{"dish": "Suppe", "minutes": 20}], "can_change": True, "done": False}
    row |= {"busy": False, "minutes": 40, "start": None}
    asked = []

    async def change(data):
        asked.append(data)
        await asyncio.sleep(0)
        if "cook" in data:
            row["cook"] = data["cook"]
        elif answer and data.get("dish"):
            row["dish"] = data["dish"]
        elif not answer:
            raise RuntimeError("nej")
        return True

    note = [{"id": "dinner", "icon": "🍽️", "text": "Lasagne", "note": "Start kl. 17"}]
    offers = {"dinner": lambda: [row], "set_dinner": change, "today": lambda: note}
    mates.join(hass, "menumate", "MenuMate", "", **offers)
    return today, row, asked


def test_same_person():
    assert same_person("Anna", "Anna Jensen") and same_person("anna jensen", "Anna  Jensen")
    assert not same_person("Anna Holm", "Anna Jensen") and not same_person("", "Anna")


async def test_off_until_chosen(hass, entry):  # noqa: F811
    mate = entry.runtime_data
    today, _, asked = kitchen(hass)
    data = mate.public()
    assert data["dinner"] == [] and data["can_dinner"]
    with pytest.raises(BookError):
        await mate.set_dinner({"day": today, "cook": "Anna"}, "")
    assert asked == []


async def test_take_the_role_and_change_the_dish(hass, entry):  # noqa: F811
    mate = entry.runtime_data
    hass.states.async_set("person.anna", "home", {"friendly_name": "Anna Jensen"})
    hass.states.async_set("person.bo", "home", {"friendly_name": "Bo"})
    today, row, asked = kitchen(hass)
    mate.book.set_settings({"dinner": True, "dinner_own": True})
    await mate.set_dinner({"day": today, "cook": "Anna"}, "person.anna")
    [dinner] = mate.public()["dinner"]
    assert (dinner["cook"], dinner["who"]) == ("Anna", "person.anna")
    assert "Anna" in mate.overview()[0]["note"] and "17" in mate.overview()[0]["note"]
    with pytest.raises(BookError, match="not_cook"):
        await mate.set_dinner({"day": today, "dish": "Suppe"}, "person.bo")
    await mate.set_dinner({"day": today, "dish": "Suppe"}, "person.anna")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert row["dish"] == "Suppe" and mate.dinner()[0]["state"] == ""
    assert asked[-1] == {"day": today, "dish": "Suppe"}
    with pytest.raises(BookError):
        await mate.set_dinner({"day": "2020-01-01", "cook": "Anna"}, "")


async def test_a_failed_change_is_told(hass, entry):  # noqa: F811
    mate = entry.runtime_data
    today, *_ = kitchen(hass, answer=False)
    mate.book.set_settings({"dinner": True})
    await mate.set_dinner({"day": today, "wish": "noget med kylling"}, "")
    assert mate.dinner()[0]["state"] == "busy"
    with pytest.raises(BookError):  # to tryk er ét
        await mate.set_dinner({"day": today, "wish": ""}, "")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mate.dinner()[0]["state"] == "failed"


async def test_the_new_cook_is_told_on_their_own_phone(hass, entry):  # noqa: F811
    mate = entry.runtime_data
    sent = []
    hass.services.async_register("notify", "mobile_app_bo", lambda call: sent.append(call.data))
    hass.states.async_set("person.bo", "home", {"friendly_name": "Bo"})
    today, *_ = kitchen(hass)
    people = [{"id": "person.bo", "phone": "mobile_app_bo"}]
    mate.book.set_settings({"dinner": True, "people": people})
    await mate.set_dinner({"day": today, "cook": "Bo"}, "person.anna")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(sent) == 1 and "Lasagne" in sent[0]["message"]
    await mate.set_dinner({"day": today, "cook": ""}, "person.anna")
    await mate.set_dinner({"day": today, "cook": "Bo"}, "person.bo")  # ens eget valg siger intet
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(sent) == 1
