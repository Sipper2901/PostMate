"""Gaveidéer, der bliver skrevet ned hele året. Den, der skal have gaven, ser dem ikke."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import date
from typing import Any

from .fields import BookError, day, new_id, person, text

MAX_GIFTS = 300
LINK = re.compile(r"https?://[^\s\"'<>]{3,1990}", re.IGNORECASE)


DOTS = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?")
COMMAS = re.compile(r"[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?")


def _plain(value: Any) -> Any:
    """Beløb, som folk skriver dem: "1.500", "1.250,50", "1,500" og "1,250.50" med tusinder."""
    if not isinstance(value, str):
        return value
    found = "".join(value.split())
    if COMMAS.fullmatch(found):
        return found.replace(",", "")
    return found.replace(".", "") if DOTS.fullmatch(found) else found


def money(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(str(_plain(value)).replace(",", "."))
    except ValueError as err:
        raise BookError("number") from err
    if not math.isfinite(number) or not 0 <= number <= 1_000_000:
        raise BookError("number")
    return round(number, 2)


def same_person(one: str, other: str) -> bool:
    """Er "Anna" i MenuMate den samme som "Anna Jensen" i Home Assistant?"""
    a, b = one.casefold().split(), other.casefold().split()
    return bool(a and b) and (a == b or (a[0] == b[0] and 1 in (len(a), len(b))))


class Gifts:
    """Den del af bogen, der ved, hvad folk ønsker sig."""

    birthdays: dict[str, dict[str, Any]]

    def open_gifts(self, data: Mapping[str, Any]) -> None:
        # {id: {name: til hvem, who: personen, når det er en i huset, text, price, url, by,
        #       got: dagen, den blev købt}}
        self.gifts: dict[str, dict[str, Any]] = data.get("gifts") or {}

    @staticmethod
    def hidden_from(row: Mapping[str, Any], names: Mapping[str, str]) -> set[str]:
        """Dem, der ikke må se idéen: den, den er til, også når kun navnet er skrevet."""
        found = {who for who, name in names.items() if same_person(name, row["name"])}
        return found | ({row["who"]} if row["who"] else set())

    def sees_gift(self, row: Mapping[str, Any], who: str, names: Mapping[str, str]) -> bool:
        """En fælles skærm ser kun det, der er til nogen uden for huset."""
        hidden = self.hidden_from(row, names)
        return who not in hidden if who else not hidden

    def gift(self, key: Any, by: str, names: Mapping[str, str]) -> dict[str, Any]:
        row = self.gifts.get(key) if isinstance(key, str) else None
        if row is None or not self.sees_gift(row, by, names):
            raise BookError("gone")
        return row

    def save_gift(self, raw: Mapping[str, Any], by: str, names: Mapping[str, str]) -> str:
        key = str(raw.get("id") or "")
        old = self.gift(key, by, names) if key else {}
        if not key and len(self.gifts) >= MAX_GIFTS:
            raise BookError("full")
        who = person(raw.get("who"))
        if not (name := text(names.get(who) or raw.get("name"))):
            raise BookError("name")
        if not (what := text(raw.get("text"), 200)):
            raise BookError("gift")
        if (url := str(raw.get("url") or "").strip()) and not LINK.fullmatch(url):
            raise BookError("url")
        row = {
            "name": name, "who": who, "text": what, "price": money(raw.get("price")), "url": url,
            "by": old.get("by", "") or by, "got": old.get("got", ""),
        }  # fmt: skip
        if by and by in self.hidden_from(row, names):
            raise BookError("gift_self")
        self.gifts[key := key or new_id()] = row
        return key

    def remove_gift(self, key: Any, by: str, names: Mapping[str, str]) -> None:
        self.gift(key, by, names)
        del self.gifts[key]

    def got_gift(self, key: Any, on: bool, by: str, names: Mapping[str, str], today: date) -> None:
        self.gift(key, by, names)["got"] = today.isoformat() if on else ""

    def show_gifts(self, who: str, names: Mapping[str, str]) -> list[dict[str, Any]]:
        rows = [{**r, "id": k} for k, r in self.gifts.items() if self.sees_gift(r, who, names)]
        return sorted(rows, key=lambda r: (r["name"].casefold(), bool(r["got"]), r["text"]))

    def ideas(self, name: str) -> list[dict[str, Any]]:
        """Det, der er tænkt på til en, der har fødselsdag, og som ikke er købt."""
        return [r for r in self.gifts.values() if not r["got"] and same_person(r["name"], name)]

    def restore_gifts(self, raw: Gifts) -> None:
        for key, row in list(raw.gifts.items())[:MAX_GIFTS]:
            if len(key) != 12:
                raise BookError("backup")
            new = self.gifts.pop(self.save_gift({**row, "id": ""}, "", {}))
            self.gifts[key] = {**new, "by": person(row["by"]), "got": day(row["got"]) or ""}

    def add_gifts(self, other: Gifts) -> None:
        """Det fra en backup, der ikke er her i forvejen."""
        for key, row in other.gifts.items():
            if key not in self.gifts and len(self.gifts) < MAX_GIFTS:
                self.gifts[key] = row
