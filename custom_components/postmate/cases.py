"""Pakkelister til ferie og weekend. En færdig liste kan bruges igen til næste tur."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from typing import Any

from .fields import BookError, day, new_id, people, person, text

MAX_CASES, MAX_THINGS = 20, 200
type Names = list[tuple[str, str]]

# Det, man altid skal have med: (til hver person, fælles), på dansk og engelsk
EACH: Names = [
    ("Undertøj", "Underwear"), ("Strømper", "Socks"), ("Bluser og bukser", "Tops and trousers"),
    ("Nattøj", "Nightwear"), ("Tandbørste", "Toothbrush"),
]  # fmt: skip
SHARED: Names = [
    ("Tandpasta", "Toothpaste"), ("Shampoo og sæbe", "Shampoo and soap"),
    ("Opladere", "Chargers"), ("Medicin", "Medicine"), ("Nøgler", "Keys"),
]  # fmt: skip
KINDS: dict[str, tuple[Names, Names]] = {
    "weekend": ([], [("Snacks til turen", "Snacks for the trip")]),
    "sun": (
        [("Badetøj", "Swimwear"), ("Solbriller", "Sunglasses"), ("Sandaler", "Sandals"),
         ("Solhat", "Sun hat"), ("Pas", "Passport")],
        [("Solcreme", "Sunscreen"), ("Aftersun", "After-sun"), ("Rejsedokumenter", "Travel papers"),
         ("Det blå sygesikringskort", "Health insurance cards"),
         ("Adapter til stikkontakten", "Plug adapter"), ("Håndklæder", "Towels")],
    ),
    "snow": (
        [("Skitøj", "Ski clothes"), ("Skiundertøj", "Thermal underwear"), ("Handsker", "Gloves"),
         ("Hue", "Hat"), ("Skibriller", "Goggles"), ("Hjelm", "Helmet"), ("Pas", "Passport")],
        [("Solcreme", "Sunscreen"), ("Læbepomade", "Lip balm"),
         ("Det blå sygesikringskort", "Health insurance cards"),
         ("Rejsedokumenter", "Travel papers")],
    ),
    "camping": (
        [("Sovepose", "Sleeping bag"), ("Liggeunderlag", "Sleeping mat"), ("Regntøj", "Rainwear"),
         ("Gummistøvler", "Wellies"), ("Lygte", "Torch"), ("Håndklæde", "Towel")],
        [("Telt", "Tent"), ("Pløkker og hammer", "Pegs and mallet"),
         ("Kogegrej", "Cooking gear"), ("Service og bestik", "Plates and cutlery"),
         ("Myggespray", "Insect repellent"), ("Førstehjælpskasse", "First aid kit"),
         ("Lighter", "Lighter")],
    ),
}  # fmt: skip
BABY: Names = [
    ("Bleer og vådservietter", "Nappies and wipes"), ("Skiftetøj", "Spare clothes"),
    ("Sut og sovedyr", "Dummy and soft toy"), ("Barnevogn eller klapvogn", "Pram or pushchair"),
    ("Mad og flasker", "Food and bottles"),
]  # fmt: skip


class Cases:
    """Den del af bogen, der handler om at pakke."""

    def open_cases(self, data: Mapping[str, Any]) -> None:
        # {id: {name, day, things: [{id, text, who ("" er til alle), done}]}}
        self.cases: dict[str, dict[str, Any]] = data.get("cases") or {}

    def case(self, key: Any) -> dict[str, Any]:
        if not isinstance(key, str) or key not in self.cases:
            raise BookError("gone")
        return self.cases[key]

    def save_case(self, raw: Mapping[str, Any], lang: int = 0) -> str:
        """En ny liste kan begynde med det, man plejer at have med på den slags tur."""
        key = str(raw.get("id") or "")
        things = self.case(key)["things"] if key else []
        if not key and len(self.cases) >= MAX_CASES:
            raise BookError("full")
        if not (name := text(raw.get("name"))):
            raise BookError("case")
        when = day(raw.get("day")) or ""
        if not key and raw.get("kind"):
            if raw["kind"] not in KINDS:
                raise BookError("invalid")
            each, shared = KINDS[raw["kind"]]
            rows = [(row, who) for who in people(raw.get("people") or []) for row in EACH + each]
            rows += [(row, "") for row in SHARED + shared + (BABY if raw.get("baby") else [])]
            things = [
                {"id": new_id(), "text": row[lang], "who": who, "done": False} for row, who in rows
            ][:MAX_THINGS]
        key = key or new_id()
        self.cases[key] = {"name": name, "day": when, "things": things}
        return key

    def remove_case(self, key: Any) -> None:
        self.case(key)
        del self.cases[key]

    def add_things(self, key: Any, words: Any, who: Any) -> int:
        """Flere ting på én gang med komma eller linjeskift. Det, der står der, kommer ikke igen."""
        case, who = self.case(key), person(who)
        names = [n for w in re.split(r"[\n;]|,(?!\d)", str(words or "")[:4000]) if (n := text(w))]
        if not names:
            raise BookError("thing")
        have = {(t["text"].casefold(), t["who"]) for t in case["things"]}
        unique = {n.casefold(): n for n in reversed(names)}
        new = [n for k, n in reversed(unique.items()) if (k, who) not in have]
        if len(case["things"]) + len(new) > MAX_THINGS:
            raise BookError("full")
        rows = [{"id": new_id(), "text": n, "who": who, "done": False} for n in new]
        case["things"] = [*case["things"], *rows]
        return len(rows)

    def _thing(self, key: Any, thing: Any) -> dict[str, Any]:
        if (row := next((t for t in self.case(key)["things"] if t["id"] == thing), None)) is None:
            raise BookError("gone")
        return row

    def tick_thing(self, key: Any, thing: Any, on: bool) -> None:
        self._thing(key, thing)["done"] = on

    def remove_thing(self, key: Any, thing: Any) -> None:
        row, case = self._thing(key, thing), self.case(key)
        case["things"] = [t for t in case["things"] if t is not row]

    def reset_case(self, key: Any) -> None:
        """Klar til næste tur: alt skal pakkes igen."""
        case = self.case(key)
        case["things"] = [{**t, "done": False} for t in case["things"]]
        case["day"] = ""

    def unpacked(self, first: date, last: date) -> dict[str, list[dict[str, Any]]]:
        """{liste: det, der mangler} for de ture, der begynder i de dage."""
        rows = {k: [t for t in c["things"] if not t["done"]] for k, c in self.cases.items()}
        return {
            k: left for k, left in rows.items()
            if left and first.isoformat() <= self.cases[k]["day"] <= last.isoformat()
        }  # fmt: skip

    def restore_cases(self, raw: Cases) -> None:
        for key, row in list(raw.cases.items())[:MAX_CASES]:
            if len(key) != 12:
                raise BookError("backup")
            things = [
                {
                    "id": text(t["id"], 12) or new_id(), "text": text(t["text"]) or "?",
                    "who": person(t["who"]), "done": bool(t["done"]),
                }
                for t in row["things"][:MAX_THINGS]
            ]  # fmt: skip
            things = list({t["id"]: t for t in things}.values())
            new = self.cases.pop(self.save_case({"name": row["name"], "day": row["day"]}))
            self.cases[key] = {**new, "things": things}

    def add_cases(self, other: Cases) -> None:
        """Det fra en backup, der ikke er her i forvejen."""
        for key, row in other.cases.items():
            if key not in self.cases and len(self.cases) < MAX_CASES:
                self.cases[key] = row
