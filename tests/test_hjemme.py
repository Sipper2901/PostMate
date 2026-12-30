"""Afstemninger og barnepigesiden."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from test_integration import ask, entry  # noqa: F401
from test_tasks import ANNA, BO, TODAY, phones  # noqa: F401

from custom_components.postmate.book import Book, BookError
from custom_components.postmate.const import DOMAIN
from custom_components.postmate.sitter import page

EVA = "person.eva"
VOTE = {"text": "Lørdag?", "to": [ANNA, BO], "vote": True}
VOTE["choices"] = ["Bio", "Zoo", "Spil", "Svøm"]
PAGE = {
    "address": "Vej <1>",
    "numbers": [{"name": "Mor", "number": "+45 12 34 56 78"}, {"name": "", "number": ""}],
    "kids": [
        {"name": "Eva", "bed": "19:00", "allergy": "Nødder & æg", "note": "<b>Bamse</b>\nBog"}
    ],
    "jobs": "Børst tænder\n\nLæs",
    "info": "Wi-fi: hemmelig",
}


def test_linket_kommer_ikke_med_i_en_backup() -> None:
    book = Book()
    book.save_sitter(PAGE)
    book.share_sitter(6, datetime(2026, 5, 1, tzinfo=UTC))
    assert book.dump()["sitter_link"]["token"] and not book.backup()["sitter_link"]
    assert Book.restore(book.backup(), TODAY).sitter == book.sitter


def test_en_afstemning() -> None:
    book = Book()
    for wrong, code in (({"to": []}, "voters"), ({"choices": ["A", "A"]}, "choices"),
                        ({"choices": list("abcdefghi")}, "choices")):  # fmt: skip
        with pytest.raises(BookError, match=f"^{code}$"):
            book.add_note({**VOTE, **wrong}, ANNA)
    key = book.add_note({**VOTE, "until": TODAY.isoformat(), "ask": False}, ANNA)
    assert book.notes[key]["ask"] and len(book.notes[key]["choices"]) == 4
    with pytest.raises(BookError, match="^choice$"):
        book.answer(key, BO, "Hjemme")
    book.answer(key, BO, "Bio")
    book.answer(key, BO, "Zoo")  # man må gerne skifte
    assert book.end_votes(TODAY) == []
    tomorrow = TODAY + timedelta(days=1)
    assert book.end_votes(tomorrow) == [key]
    book.tidy(tomorrow)
    assert book.notes[key]["closed"] == tomorrow.isoformat()
    for act in (lambda: book.answer(key, ANNA, "Bio"), lambda: book.end_vote(key, tomorrow)):
        with pytest.raises(BookError, match="^closed$"):
            act()
    assert Book.restore(json.loads(json.dumps(book.dump())), TODAY).notes == book.notes
    book.tidy(tomorrow + timedelta(days=8))
    assert not book.notes
    old = {"notes": {"a" * 12: {"text": "Fra før", "until": None, "color": ""}}}
    assert not Book(old).notes["a" * 12]["vote"]


async def test_stem_fra_mobilen(hass, entry, phones, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)

    async def press(action):
        hass.bus.async_fire("mobile_app_notification_action", {"action": action})
        await hass.async_block_till_done(wait_background_tasks=True)

    assert (await ask(ws, "note", {**VOTE, "choices": ["Bio", "Zoo"]}))["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    [key] = mate.book.notes
    sent = phones["bo"][0].data
    assert sent["message"] == "Lørdag?\nVote for: Bio, Zoo"
    first, second = sent["data"]["actions"]
    # Man stemmer kun for sig selv, også når man siger, man er en anden
    assert (await ask(ws, "answer", {"id": key, "who": BO, "text": "Zoo"}))["success"]
    assert mate.book.notes[key]["replies"] == {ANNA: "Zoo"}
    await press(first["action"])
    note = mate.book.notes[key]
    assert note["closed"] and note["told"]
    assert phones["bo"][-1].data["message"] == "It is a tie between Bio, Zoo."
    await press(second["action"])  # for sent
    assert note["replies"][BO] == "Bio"
    assert (await ask(ws, "ask_again", {"id": key}))["error"]["code"] == "closed"
    # Fire valg er der ikke plads til på en besked
    await ask(ws, "note", VOTE)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not phones["bo"][-1].data["data"].get("actions")
    key = list(mate.book.notes)[-1]
    await ask(ws, "answer", {"id": key, "text": "Svøm"})
    assert (await ask(ws, "end_vote", {"id": key}))["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert phones["bo"][-1].data["message"] == "The result is Svøm with 1 vote."


def test_siden_er_sikker() -> None:
    book = Book({"settings": {"kids": [EVA]}})
    with pytest.raises(BookError, match="^adult$"):
        book.save_sitter(PAGE, EVA)
    for wrong, code in (({"numbers": [{"name": "Mor", "number": "ring"}]}, "phone"),
                        ({"kids": [{"name": "Eva", "bed": "now"}]}, "time"),
                        ({"numbers": [{"number": "1"}] * 11}, "full")):  # fmt: skip
        with pytest.raises(BookError, match=f"^{code}$"):
            book.save_sitter(wrong)
    book.save_sitter(PAGE)
    html = page(book.sitter, "i dag kl. 23:00", 0, {}, "Lasagne <b>")
    assert "Lasagne &lt;b&gt;" in html and "<script" not in html
    assert 'href="tel:+4512345678"' in html
    assert "<b>Bamse" not in html and "&lt;b&gt;Bamse" in html and "Vej &lt;1&gt;" in html
    assert html.count('name="job"') == 2
    book.save_sitter({"numbers": "x", "kids": [1]})
    assert book.sitter == {}


async def test_linket_udloeber(  # noqa: F811
    hass, entry, phones, hass_ws_client, hass_client_no_auth, freezer  # noqa: F811
) -> None:  # fmt: skip
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    client = await hass_client_no_auth()
    assert (await ask(ws, "sitter_link", {"hours": 6}))["error"]["code"] == "sitter"
    assert (await ask(ws, "sitter", {"sitter": PAGE}))["success"]
    assert (await ask(ws, "sitter_link", {"hours": 999}))["error"]["code"] == "number"
    assert (await ask(ws, "sitter_link", {"hours": 6}))["success"]
    path = mate.seen_by(mate.public(), ANNA)["sitter_link"]["path"]
    answer = await client.get(path)
    assert answer.status == 200 and "Nødder &amp; æg" in await answer.text()
    assert "default-src 'none'" in answer.headers["Content-Security-Policy"]
    assert (await client.get(path + "x")).status == 404
    mate.book.settings["kids"] = [BO]
    seen = mate.seen_by(mate.public(), BO)
    assert seen["sitter"] == seen["sitter_link"] == {}
    # En backup åbner ikke et gammelt link igen
    back = Book.restore(mate.book.dump(), TODAY)
    assert back.sitter == mate.book.sitter and not back.sitter_link
    await ask(ws, "sitter_link", {"hours": 12})  # et nyt lukker det gamle
    assert (await client.get(path)).status == 404
    path = mate.seen_by(mate.public(), ANNA)["sitter_link"]["path"]
    freezer.tick(timedelta(hours=12, seconds=1))
    gone = await client.get(path)
    assert gone.status == 404 and "hemmelig" not in await gone.text()
    assert mate.seen_by(mate.public(), ANNA)["sitter_link"] == {}
    assert (await client.get(f"/api/{DOMAIN}/sitter/")).status == 404
