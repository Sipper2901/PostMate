"""Opvaskemaskiner, vaskemaskiner og tørretumblere, der selv lægger en opgave på tavlen.

Når maskinen er færdig, kommer opgaven med at tømme den. Er der valgt flere, går den på skift. Den,
der ikke er hjemme, bliver sprunget over og står stadig først næste gang.

Maskinerne findes på deres egen sensor: Home Connect, Miele, LG, Samsung og andre har alle en, der
viser et ord som "finished", når de er færdige. Kender ikke Home Assistant.
"""

from __future__ import annotations

import re
from collections.abc import Container, Mapping
from datetime import date
from typing import Any

from .fields import BookError, own_points, people, text, whole

MAX_MACHINES = 20
MACHINE = re.compile(r"(sensor\.[a-z0-9_]{1,250}|wattmate:[a-z0-9]{1,40})")
DONE = {
    "finished", "finish", "end", "ended", "complete", "completed", "done", "programended",
    "programmeended", "programfinished", "cyclecomplete", "cyclecompleted", "endofcycle",
    "cyclefinished", "færdig",
}  # fmt: skip
GONE = (None, "", "unknown", "unavailable")
DISH, WASH = re.compile(r"dish|opvask"), re.compile(r"wash|vask")
DRY = re.compile(r"(?<!laun)dry|tumbl|tørre")
SAY = {
    "dishwasher": ("Tøm opvaskemaskinen", "Empty the dishwasher"),
    "washer": ("Tøm vaskemaskinen", "Empty the washing machine"),
    "dryer": ("Tøm tørretumbleren", "Empty the dryer"),
}


def is_done(state: Any) -> bool:
    return re.sub(r"[\W_]", "", str(state or "").casefold()) in DONE


def kind(*words: Any) -> str:
    """Hvad det er for en maskine, efter navnene. De første tæller mest."""
    for word in words:
        name = str(word or "").casefold()
        if DISH.search(name):
            return "dishwasher"
        if WASH.search(name):  # en vaskemaskine, der også kan tørre, er en vaskemaskine
            return "washer"
        if DRY.search(name):
            return "dryer"
    return ""


class Machines:
    """Den del af bogen, der handler om maskinerne."""

    tasks: dict[str, dict[str, Any]]

    def open_machines(self, data: Mapping[str, Any]) -> None:
        # {id: {name, text, who (den næste først), turn, stars, xp, own, task (den sidste)}}
        self.machines: dict[str, dict[str, Any]] = data.get("machines") or {}

    def grown(self, by: str) -> None:
        raise NotImplementedError

    def save_task(self, raw: Mapping[str, Any], by: str, today: date) -> list[str]:
        raise NotImplementedError

    def save_machine(self, raw: Mapping[str, Any], by: str) -> str:
        self.grown(by)
        key, name, words = str(raw.get("id") or ""), text(raw.get("name")), text(raw["text"], 200)
        if not MACHINE.fullmatch(key):
            raise BookError("invalid")
        if not words:
            raise BookError("task")
        old = self.machines.get(key)
        if old is None and len(self.machines) >= MAX_MACHINES:
            raise BookError("full")
        chosen = people(raw.get("who") or [])
        before = [w for w in old["who"] if w in chosen] if old else []  # turen bliver, som den er
        self.machines[key] = {
            "name": name or key, "text": words,
            "who": [*before, *(w for w in chosen if w not in before)],
            "turn": bool(raw.get("turn", True)),
            "stars": whole(raw.get("stars"), 0, 1000) or 0, "xp": whole(raw.get("xp"), 0, 500) or 0,
            "own": own_points(raw.get("own")), "task": old["task"] if old else "",
        }  # fmt: skip
        return key

    def remove_machine(self, key: Any, by: str) -> None:
        self.grown(by)
        if key not in self.machines:
            raise BookError("gone")
        del self.machines[key]

    def machine_done(self, key: str, home: Container[str], today: date) -> str:
        """Læg opgaven på tavlen. Står den der stadig fra sidst, kommer der ikke en mere."""
        machine = self.machines[key]
        if (last := self.tasks.get(machine["task"])) and not last["done"]:
            return ""
        who = machine["who"]
        if machine["turn"] and who:
            pick = next((w for w in who if w in home), who[0])
            after, who = [*(w for w in who if w != pick), pick], [pick]
        else:
            after = who
        fields = {k: machine[k] for k in ("text", "stars", "xp", "own")}
        raw = {**fields, "who": who, "day": today.isoformat()}
        machine["task"] = self.save_task(raw, "", today)[0]
        machine["who"] = after
        return str(machine["task"])

    def restore_machines(self, raw: Machines) -> None:
        for key, row in list(raw.machines.items())[:MAX_MACHINES]:
            self.machines[self.save_machine({**row, "id": key}, "")]["task"] = text(row["task"], 12)
