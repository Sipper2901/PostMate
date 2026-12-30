"""Huskelister: punkter, der skal være klar til en dag. Det løste bliver, til man sletter det."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .fields import EVERY, NOW, BookError, after, clock, day, new_id, people, person, text, whole

MAX_LISTS, MAX_POINTS = 100, 100
# Tegnene fra en liste, der er sat ind
BULLET = re.compile(r"^\s*(?:(?:[-–•*·](?=\s|\[)|\[[ xX]?\])\s*)+")
NUMBER = re.compile(r"^\s*(\d{1,3})[.)]\s+")


def points(words: Any) -> list[str]:
    """Et punkt på hver linje. Kommaer må gerne være en del af punktet."""
    lines = [w for w in str(words or "")[:8000].splitlines() if w.strip()]
    # "1. 2. 3." er numre på punkterne, men "3. sal" er en del af teksten
    if len(lines) > 1 and all(
        (n := NUMBER.match(w)) and int(n[1]) == i for i, w in enumerate(lines, 1)
    ):
        lines = [NUMBER.sub("", w) for w in lines]
    return [line for w in lines if (line := text(BULLET.sub("", w), 200))]


class Lists:
    """Den del af bogen, der handler om huskelister."""

    def open_lists(self, data: Mapping[str, Any]) -> None:
        # {id: {name, who, day, time, early, by, done: dag eller "", things: [{id, text, done}],
        #       every, start: hvor rækken begynder, last: da den sidst blev løst,
        #       of: den liste, der gentages, og som den her er en løst gang af}}
        self.lists: dict[str, dict[str, Any]] = data.get("lists") or {}
        for row in self.lists.values():  # fra før, de kunne gentages
            for name in ("every", "start", "last", "of"):
                row.setdefault(name, "")

    def one_list(self, key: Any) -> dict[str, Any]:
        if not isinstance(key, str) or key not in self.lists:
            raise BookError("gone")
        return self.lists[key]

    def save_list(self, raw: Mapping[str, Any], by: str) -> str:
        key = str(raw.get("id") or "")
        old = self.one_list(key) if key else {}
        if not key and len(self.lists) >= MAX_LISTS:
            raise BookError("full")
        if not (name := text(raw.get("name"))):
            raise BookError("list")
        when, at = day(raw.get("day")) or "", clock(raw.get("time"))
        if at == NOW:
            raise BookError("time")
        every = raw.get("every") if raw.get("every") in EVERY else ""
        if (at or every) and not when:
            raise BookError("list_day")
        early = whole(raw.get("early"), 0, 30)
        row = {
            "name": name, "who": people(raw.get("who") or []), "day": when, "time": at,
            "early": 1 if early is None else early, "by": old.get("by", person(by)),
            "done": old.get("done", ""), "things": old.get("things", []), "every": every,
            "start": old["start"] if old and (old["day"], old["every"]) == (when, every) else when,
            "last": old.get("last", ""), "of": old.get("of", ""),
        }  # fmt: skip
        if new := points(raw.get("text")):
            row["things"] = self._more(row["things"], new)
        key = key or new_id()
        self.lists[key] = row
        return key

    @staticmethod
    def _more(have: list[dict[str, Any]], names: list[str]) -> list[dict[str, Any]]:
        """Det, der står der i forvejen, kommer ikke igen."""
        seen = {t["text"].casefold() for t in have}
        unique = {n.casefold(): n for n in reversed(names)}
        new = [n for k, n in reversed(unique.items()) if k not in seen]
        if len(have) + len(new) > MAX_POINTS:
            raise BookError("full")
        return [*have, *({"id": new_id(), "text": n, "done": False} for n in new)]

    def add_points(self, key: Any, words: Any) -> int:
        row, names = self.one_list(key), points(words)
        if not names:
            raise BookError("point")
        before = len(row["things"])
        row["things"] = self._more(row["things"], names)
        return len(row["things"]) - before

    def _point(self, key: Any, thing: Any) -> dict[str, Any]:
        rows = self.one_list(key)["things"]
        if (row := next((t for t in rows if t["id"] == thing), None)) is None:
            raise BookError("gone")
        return row

    def tick_point(self, key: Any, thing: Any, on: bool) -> None:
        self._point(key, thing)["done"] = on

    def remove_point(self, key: Any, thing: Any) -> None:
        gone, row = self._point(key, thing), self.one_list(key)
        row["things"] = [t for t in row["things"] if t is not gone]

    def solve_list(self, key: Any, on: bool, today: date) -> str:
        """Løst: listen ryger ned under Løst med alt det, der står på den.

        Gentager den sig, kommer den igen uden krydser. Svarer med dagen. Af dem, der gentages,
        ligger kun den seneste under Løst, så der ikke kommer en ny hver uge for altid.
        """
        row, now = self.one_list(key), today.isoformat()
        if not on or not row["every"]:
            row["done"] = (row["done"] or now) if on else ""
            return ""
        for old in [k for k, r in self.lists.items() if r["of"] == key and r["done"]]:
            del self.lists[old]
        if len(self.lists) < MAX_LISTS:
            same = {"every": "", "start": row["day"], "last": "", "of": key, "done": now}
            self.lists[new_id()] = {**row, **same, "things": [{**t} for t in row["things"]]}
        due, start = date.fromisoformat(row["day"]), date.fromisoformat(row["start"])
        row["day"], row["last"] = after(start, row["every"], max(today, due)).isoformat(), now
        row["things"] = [{**t, "done": False} for t in row["things"]]
        return row["day"]

    def remove_list(self, key: Any) -> None:
        self.one_list(key)
        del self.lists[key]

    def missing(self, first: date | None, last: date) -> dict[str, list[str]]:
        """{liste: punkterne, der mangler} for det, der skal være klar i de dage.

        En liste uden punkter mangler, til den er løst. Er alt krydset af, er der ikke mere at
        huske på.
        """
        low, out = first.isoformat() if first else "0", {}
        for key, row in self.lists.items():
            left = [t["text"] for t in row["things"] if not t["done"]]
            if row["done"] or not low <= row["day"] <= last.isoformat():
                continue
            if left or not row["things"]:
                out[key] = left
        return out

    def early_lists(self, today: date) -> dict[str, list[str]]:
        """Dem, der skal mindes om i aften: så lang tid før, som der er valgt, og aftenen før."""
        return {
            k: left
            for k, left in self.missing(today + timedelta(days=1), today + timedelta(30)).items()
            if (early := self.lists[k]["early"])
            and (date.fromisoformat(self.lists[k]["day"]) - today).days in (1, early)
        }

    def restore_lists(self, raw: Lists) -> None:
        for key, row in list(raw.lists.items())[:MAX_LISTS]:
            if len(key) != 12:
                raise BookError("backup")
            things = [
                {
                    "id": text(t["id"], 12) or new_id(), "text": text(t["text"], 200) or "?",
                    "done": bool(t["done"]),
                }
                for t in row["things"][:MAX_POINTS]
            ]  # fmt: skip
            new = self.lists.pop(self.save_list({**row, "id": "", "text": ""}, row["by"]))
            things = list({t["id"]: t for t in things}.values())
            self.lists[key] = {
                **new, "done": day(row["done"]) or "", "things": things,
                "start": day(row["start"]) or new["day"], "last": day(row["last"]) or "",
                "of": text(row["of"], 12),
            }  # fmt: skip

    def add_lists(self, other: Lists) -> None:
        """Det fra en backup, der ikke er her i forvejen."""
        for key, row in other.lists.items():
            if key not in self.lists and len(self.lists) < MAX_LISTS:
                self.lists[key] = row
