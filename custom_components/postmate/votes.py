"""Afstemninger på opslagstavlen: hvem har stemt på hvad, og hvad blev det til?"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .fields import BookError

MIN_VOTES, MAX_VOTES = 2, 8  # det, der kan vælges imellem
STAYS = 7  # dage, resultatet bliver hængende


def leaders(note: Mapping[str, Any]) -> tuple[list[str], int]:
    """(det, der fik flest stemmer, hvor mange). Står det lige, er der flere."""
    count = Counter(said for said in note["replies"].values() if said in note["choices"])
    most = max(count.values(), default=0)
    return [c for c in note["choices"] if most and count[c] == most], most


class Votes:
    """Den del af bogen, der handler om at stemme. En afstemning er et opslag med "vote"."""

    notes: dict[str, dict[str, Any]]

    def vote(self, key: Any) -> dict[str, Any]:
        note = self.notes.get(key) if isinstance(key, str) else None
        if note is None or not note["vote"]:
            raise BookError("gone")
        return note

    def end_vote(self, key: Any, today: date) -> dict[str, Any]:
        """Slut nu. Resultatet hænger lidt, så alle kan se det."""
        note = self.vote(key)
        if note["closed"]:
            raise BookError("closed")
        note["closed"] = today.isoformat()
        note["until"] = (today + timedelta(days=STAYS)).isoformat()
        return note

    def end_votes(self, today: date) -> list[str]:
        """Dem, hvor den sidste dag er gået."""
        now = today.isoformat()
        rows = [
            k for k, n in self.notes.items()
            if n["vote"] and not n["closed"] and n["until"] and n["until"] < now
        ]  # fmt: skip
        for key in rows:
            self.end_vote(key, today)
        return rows

    def untold(self) -> list[str]:
        """Afsluttede, som ikke er meldt ud endnu."""
        return [k for k, n in self.notes.items() if n["closed"] and not n["told"]]
