"""Tilfældige handlinger i bogen. Alt, der er gemt, skal være der igen, når en backup hentes."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from typing import Any

import pytest

from custom_components.postmate.book import Book
from custom_components.postmate.fields import BookError

ANNA, BO, KID = PEOPLE = ["person.anna", "person.bo", "person.emil"]
START = datetime(2027, 1, 20, 6)
LONG = "x" * 79 + " y"
NOT_SAVED = ("known", "placed", "bins", "mails", "away", "out")  # hentes igen eller er forældet


def _tasks(rnd: random.Random, book: Book, now: datetime) -> None:
    today, what, by = now.date(), rnd.randint(0, 9), rnd.choice([*PEOPLE, ""])
    key = rnd.choice([*book.tasks, "nej"])
    if what <= 2:
        raw: dict[str, Any] = {
            "id": rnd.choice(["", "", key]), "text": rnd.choice(["Støvsug", "x" * 199 + " y"]),
            "who": rnd.sample(PEOPLE, rnd.randint(0, 3)), "note": "x" * 999 + " y",
            "day": rnd.choice([None, str(today), "2027-01-31"]), "turn": rnd.random() < 0.5,
            "every": rnd.choice(["", "day", "week", "weeks", "month"]), "stars": 1000, "xp": 500,
            "time": rnd.choice(["", "now", "17:30"]), "own": rnd.choice([{}, {BO: 3}]),
        }  # fmt: skip
        book.save_task(raw, by, today)
    elif what <= 6:
        status = rnd.choice(["open", "doing", "done", "done", "done"])
        book.move_task(key, status, by, today, now.hour, rnd.choice(["", "a" * 32]))
    elif what == 7:
        book.undo_task(key)
    elif what == 8:
        rnd.choice([lambda: book.remove_task(key), lambda: book.add_word(key, "Ja", by, today)])()
    else:
        row = rnd.choice([r["id"] for r in book.stars if r["wait"]] or ["nej"])
        book.approve(row, rnd.random() < 0.6, by)


def _points(rnd: random.Random, book: Book, now: datetime) -> None:
    today, what, who = now.date(), rnd.randint(0, 10), rnd.choice(PEOPLE)
    shop, pot = rnd.choice([*(book.shop or {}), "nej"]), rnd.choice([*book.pots, "nej"])
    if what <= 2:
        book.give(who, 1000, 500, LONG, "person.far", today)
    elif what <= 4:
        book.buy(shop, who, ANNA, today, rnd.choice([None, [BO]]), rnd.choice(["", "now"]))
    elif what == 5:
        row = rnd.choice([r["id"] for r in book.stars if r["open"]] or ["nej"])
        book.serve(row, rnd.random() < 0.5, ANNA)
    elif what == 6:
        price = rnd.choice([1, 50_000, 1_000_000])
        book.save_pot({"name": LONG, "price": price, "auto": rnd.random() < 0.5}, ANNA, today)
    elif what <= 8:
        book.put(pot, who, max(1, book.balance(who)), ANNA, today)
    elif what == 9:
        book.remove_pot(pot, ANNA, today)
    else:
        book.pay(who, max(1, book.balance(who) // 2), "Penge", ANNA, today)
    book.check_won(who, today)
    book.dare_won(today)
    book.team_won(today)
    book.reached(today)


def _rest(rnd: random.Random, book: Book, now: datetime) -> None:
    today, what = now.date(), rnd.randint(0, 11)
    pill, case = rnd.choice([*book.pills, "nej"]), rnd.choice([*book.cases, "nej"])
    if what <= 1:
        raw = {
            "id": rnd.choice(["", pill]), "who": rnd.choice(PEOPLE), "name": LONG, "per": "0,5",
            "times": ["08:00", "20:00"], "days": list(range(7)), "private": rnd.random() < 0.5,
            "left": rnd.choice([None, 0, 1, 10_000]),
        }  # fmt: skip
        book.save_pill(raw, ANNA, now)
    elif what <= 3:
        book.take_pill(pill, f"{today}T08:00", rnd.random() < 0.6, ANNA, now)
    elif what == 4:
        kind = rnd.choice(["sun", "camping"])
        book.save_case({"name": LONG, "day": str(today), "kind": kind, "people": PEOPLE})
    elif what == 5:
        book.add_things(case, "Bog, 1,5 l vand", rnd.choice(["", BO]))
        book.tick_thing(case, book.cases[case]["things"][-1]["id"], True)
    elif what == 11:
        one = rnd.choice([*book.lists, "nej"])
        raw = {"id": rnd.choice(["", one]), "name": LONG, "who": PEOPLE, "text": "Gave\nKage"}
        when = {"day": str(today), "time": "17:30", "early": rnd.choice([None, 0, 7])}
        when["every"] = rnd.choice(["", "week", "month"])
        one = book.save_list({**raw, **rnd.choice([when, {}])}, ANNA)
        book.tick_point(one, book.lists[one]["things"][0]["id"], rnd.random() < 0.5)
        book.solve_list(one, rnd.random() < 0.5, today)
    elif what == 6:
        number = str(rnd.randint(1, 30)) * 3
        book.save_parcel({"name": LONG, "number": number, "status": "delivered"}, today)
    elif what == 7:
        note = book.add_note({"text": "x" * 299 + " y", "to": [BO], "choices": ["Ja"]}, ANNA)
        book.answer(note, BO, "Ja")
        vote = {"text": "Lørdag?", "to": PEOPLE, "choices": ["Bio", "Zoo"], "vote": True}
        vote = book.add_note({**vote, "until": rnd.choice([None, str(today)])}, ANNA)
        for who in PEOPLE:
            book.answer(vote, who, rnd.choice(["Bio", "Zoo"]))
        if rnd.random() < 0.5:
            book.end_vote(vote, today)
        rows = [{"name": LONG, "number": "112"}]
        book.save_sitter({"numbers": rows, "kids": [{"name": "Eva", "bed": "19:00"}], "jobs": LONG})
    elif what == 8:
        book.can_return({"id": str(rnd.random()), "name": LONG, "from": "Shop"}, today)
        book.save_birthday({"name": LONG, "day": "2000-02-29"})
    elif what == 9:
        book.save_lesson({"who": KID, "name": LONG, "days": [0, 4], "bag": "Tøj", "at": "08:00"})
        ride = {"what": "fetch", "name": LONG, "place": LONG, "at": "15:30", "days": [0, 2, 4]}
        ride = book.save_ride({**ride, "who": rnd.choice([*PEOPLE, ""])})
        when = today + timedelta(days=rnd.choice([0, 1, 7]))
        if book.rides_on(when):
            book.swap_ride(
                rnd.choice([ride, *book.rides]), when, rnd.choice([BO, "", "off"]), today
            )
        if rnd.random() < 0.3:
            book.remove_ride(ride)
        book.pack_bag(KID, today, today)
        book.save_machine({"id": "sensor.opvask", "text": "Tøm", "who": [ANNA, KID]}, "")
        book.machine_done("sensor.opvask", [KID], today)
    else:
        book.wish({"name": str(rnd.randint(1, 99))}, KID, today)
        book.tidy(today)


def _home(rnd: random.Random, book: Book, now: datetime) -> None:
    """Gaver, sygedage og kæledyr."""
    today, what, by = now.date(), rnd.randint(0, 9), rnd.choice([*PEOPLE, ""])
    names = {ANNA: "Anna", BO: "Bo Jensen", KID: "Emil"}
    gift, ill = rnd.choice([*book.gifts, "nej"]), rnd.choice([*book.sick, "nej"])
    pet = rnd.choice([*book.pets, "nej"])
    cares = book.pets[pet]["cares"] if pet in book.pets else []
    care = rnd.choice([c["id"] for c in cares] or ["nej"])
    if what <= 1:
        raw = {"id": rnd.choice(["", gift]), "name": rnd.choice(["Bo", LONG]), "text": LONG,
               "who": rnd.choice([*PEOPLE, ""]), "price": "99,5",
               "url": "https://a.dk/x"}  # fmt: skip
        book.save_gift(raw, by, names)
        book.got_gift(gift, rnd.random() < 0.5, by, names, today)
    elif what == 2:
        book.remove_gift(gift, by, names)
    elif what == 3:
        book.start_sick(rnd.choice(PEOPLE), by, now)
    elif what <= 5:
        at = (now - timedelta(hours=rnd.randint(0, 90))).isoformat()
        heat = rnd.choice(["", "38,25", 45, 101])
        book.note_sick(ill, {"at": at, "heat": heat, "med": LONG}, by, now)
        book.well(ill, rnd.random() < 0.5, by, now)
    elif what == 6:
        meals = rnd.sample(["07:00", "17:00", "", "12:30"], 3)
        raw = {"id": rnd.choice(["", pet]), "name": LONG, "kind": "dog", "meals": meals}
        book.save_pet({**raw, "remind": rnd.random() < 0.5, "phone": "12 34 56 78"}, now)
    elif what == 7:
        book.feed(pet, f"{today}T07:00", rnd.random() < 0.7, by, now)
    elif what == 8:
        raw = {"id": rnd.choice(["", care]), "kind": "worm", "day": str(today), "every": 3}
        book.save_care(pet, {**raw, "every": rnd.choice([0, 1, 12])})
    else:
        book.care_news(today)
        book.cared(pet, care, today)
    for who in (*PEOPLE, ""):
        assert all(g["who"] == "" or who not in ("", g["who"]) for g in book.show_gifts(who, names))
        assert who != KID or all(s["who"] == KID for s in book.show_sick(who))
    book.show_pets(today)


@pytest.mark.parametrize("seed", range(12))
def test_alt_er_der_efter_en_backup(seed: int) -> None:
    rnd, book, now = random.Random(seed), Book(), START
    book.set_settings({"players": PEOPLE, "kids": [KID], "star_check": True, "goal_xp": 100})
    book.stock(seed % 2)
    for n in range(400):
        now += timedelta(hours=rnd.choice([0, 1, 9]))
        try:
            rnd.choice([_tasks, _tasks, _points, _rest, _home])(rnd, book, now)
        except BookError:
            continue
        if n % 25 == 0:
            saved = json.loads(json.dumps(book.dump()))
            back = Book.restore(saved, now.date()).dump()
            back["settings"]["ready"] = book.settings["ready"]
            assert {k: v for k, v in back.items() if k not in NOT_SAVED} == {
                k: v for k, v in saved.items() if k not in NOT_SAVED
            }
            book.standing(now.date())
