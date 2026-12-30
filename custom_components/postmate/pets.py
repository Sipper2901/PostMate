"""Kæledyrene: om de har fået mad, og hvornår der er vaccine, ormekur og dyrlæge.

Et måltid hedder det klokkeslæt, det hører til, fx "2027-01-04T07:00"."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from .fields import NOW, BookError, after, clock, day, new_id, person, text, whole

MAX_PETS, MAX_MEALS, MAX_CARES = 20, 6, 20
SEEN = 14  # så mange dage huskes det, hvem der gav mad
CARE_DAYS = (0, 7)  # dage før, der kommer besked
KINDS = ("dog", "cat", "rabbit", "bird", "fish", "horse", "other")
CARES = ("vaccine", "worm", "flea", "vet", "claws", "other")
PHONE = re.compile(r"^\+?[\d ()./-]{3,30}$")


def _add(start: date, months: int) -> date:
    """Så mange måneder senere. Den 31. bliver til den sidste dag i korte måneder."""
    at = start
    for _ in range(months):
        at = after(start, "month", at)
    return at


class Pets:
    """Den del af bogen, der handler om kæledyr."""

    def open_pets(self, data: Mapping[str, Any]) -> None:
        # {id: {name, kind, meals: [klokkeslæt], food, vet, phone, chip, note, remind, since,
        #       fed: {måltid: [klokken, person]},
        #       cares: [{id, kind, name, day: næste gang, every: måneder (0: kun én gang),
        #                last, told}]}}
        self.pets: dict[str, dict[str, Any]] = data.get("pets") or {}

    def pet(self, key: Any) -> dict[str, Any]:
        if not isinstance(key, str) or key not in self.pets:
            raise BookError("gone")
        return self.pets[key]

    def save_pet(self, raw: Mapping[str, Any], now: datetime) -> str:
        key = str(raw.get("id") or "")
        old = self.pet(key) if key else {}
        if not key and len(self.pets) >= MAX_PETS:
            raise BookError("full")
        if not (name := text(raw.get("name"))):
            raise BookError("name")
        rows = raw.get("meals")
        meals = sorted({t for x in rows[:20] if (t := clock(x))} if isinstance(rows, list) else ())
        if NOW in meals or len(meals) > MAX_MEALS:
            raise BookError("time")
        phone = text(raw.get("phone"), 30)
        if phone and not PHONE.match(phone):
            raise BookError("phone")
        self.pets[key := key or new_id()] = {
            "name": name, "kind": raw["kind"] if raw.get("kind") in KINDS else "other",
            "meals": meals, "food": text(raw.get("food"), 200), "vet": text(raw.get("vet")),
            "phone": phone, "chip": text(raw.get("chip"), 40), "note": text(raw.get("note"), 500),
            "remind": raw.get("remind") is True,
            "since": old["since"] if old.get("meals") == meals else f"{now:%Y-%m-%dT%H:%M}",
            "fed": old.get("fed", {}), "cares": old.get("cares", []),
        }  # fmt: skip
        return key

    def remove_pet(self, key: Any) -> None:
        self.pet(key)
        del self.pets[key]

    # --- mad -------------------------------------------------------------------------------

    @staticmethod
    def feeds(row: Mapping[str, Any], when: date) -> list[str]:
        return [f"{when.isoformat()}T{t}" for t in row["meals"]]

    def feed(self, key: Any, meal: Any, on: bool, by: str, now: datetime) -> None:
        """Den har fået mad, eller det har den alligevel ikke. To tryk tæller kun én gang."""
        row, today = self.pet(key), now.date()
        if meal not in (*self.feeds(row, today - timedelta(days=1)), *self.feeds(row, today)):
            raise BookError("gone")
        if on:
            row["fed"].setdefault(meal, [f"{now:%H:%M}", by])
        else:
            row["fed"].pop(meal, None)

    # --- vaccine, ormekur og dyrlæge -------------------------------------------------------

    def care(self, key: Any, care: Any) -> dict[str, Any]:
        if (row := next((c for c in self.pet(key)["cares"] if c["id"] == care), None)) is None:
            raise BookError("gone")
        return row

    def save_care(self, key: Any, raw: Mapping[str, Any]) -> str:
        pet, care = self.pet(key), str(raw.get("id") or "")
        old = self.care(key, care) if care else {}
        if not care and len(pet["cares"]) >= MAX_CARES:
            raise BookError("full")
        kind = raw["kind"] if raw.get("kind") in CARES else "other"
        if not (name := text(raw.get("name"))) and kind == "other":
            raise BookError("name")
        if not (at := day(raw.get("day"))):
            raise BookError("date")
        new = {
            "id": care or new_id(), "kind": kind, "name": name, "day": at,
            "every": whole(raw.get("every"), 0, 120) or 0, "last": old.get("last", ""),
            "told": old["told"] if old and old["day"] == at else None,
        }  # fmt: skip
        rows = [new if c["id"] == care else c for c in pet["cares"]] if care else [
            *pet["cares"], new,
        ]  # fmt: skip
        pet["cares"] = sorted(rows, key=lambda c: c["day"] or "9999")
        return new["id"]

    def remove_care(self, key: Any, care: Any) -> None:
        row, pet = self.care(key, care), self.pet(key)
        pet["cares"] = [c for c in pet["cares"] if c is not row]

    def cared(self, key: Any, care: Any, today: date) -> None:
        """Det er gjort i dag. Skal det ikke gøres igen, er det væk fra listen over det næste."""
        row, pet = self.care(key, care), self.pet(key)
        row["last"], row["told"] = today.isoformat(), None
        row["day"] = _add(today, row["every"]).isoformat() if row["every"] else ""
        # Uden en ny dag kommer det til sidst
        pet["cares"] = sorted(pet["cares"], key=lambda c: c["day"] or "9999")

    def care_soon(self, today: date, within: int = max(CARE_DAYS)) -> list[tuple[str, str]]:
        """(dyr, det, der skal gøres) inden for så mange dage, eller det, der er for sent."""
        rows = [
            (c["day"], k, c["id"])
            for k, p in self.pets.items()
            for c in p["cares"]
            if c["day"] and (date.fromisoformat(c["day"]) - today).days <= within
        ]
        return [(k, c) for _, k, c in sorted(rows)]

    def care_news(self, today: date) -> list[tuple[str, str]]:
        """Det, der skal siges nu: en uge før og på dagen. Det huskes som sagt."""
        found = []
        for key, care in self.care_soon(today):
            row = self.care(key, care)
            left = (date.fromisoformat(row["day"]) - today).days
            step = next(n for n in CARE_DAYS if left <= n)
            if row["told"] is None or row["told"] > step:
                row["told"] = step
                found.append((key, care))
        return found

    # --- skærm og backup -------------------------------------------------------------------

    def show_pets(self, today: date) -> list[dict[str, Any]]:
        rows = []
        for key, row in self.pets.items():
            shown = {k: v for k, v in row.items() if k not in ("fed", "since", "cares")}
            meals = []
            for meal in self.feeds(row, today):
                at, by = row["fed"].get(meal) or ("", "")
                meals.append({"meal": meal, "at": at, "by": by})
            cares = [{k: v for k, v in c.items() if k != "told"} for c in row["cares"]]
            rows.append({**shown, "id": key, "today": meals, "cares": cares})
        return sorted(rows, key=lambda r: r["name"].casefold())

    def tidy_pets(self, today: date) -> None:
        old = (today - timedelta(days=SEEN)).isoformat()
        for row in self.pets.values():
            row["fed"] = {m: v for m, v in row["fed"].items() if m >= old}

    def restore_pets(self, raw: Pets) -> None:
        for key, row in list(raw.pets.items())[:MAX_PETS]:
            if len(key) != 12:
                raise BookError("backup")
            since = datetime.fromisoformat(row["since"])
            new = self.pets.pop(self.save_pet({**row, "id": ""}, since))
            for meal, (at, by) in list(row["fed"].items())[-SEEN * MAX_MEALS :]:
                when = f"{datetime.fromisoformat(meal):%Y-%m-%dT%H:%M}"
                new["fed"][when] = [clock(at), person(by)]
            self.pets[key] = new
            for care in row["cares"][:MAX_CARES]:
                # Det, der er gjort og ikke skal gøres igen, har ingen dag
                made = self.care(key, self.save_care(key, {**care, "id": "", "day": care["day"]
                                                            or "2000-01-01"}))  # fmt: skip
                told = care["told"] if care["told"] in CARE_DAYS else None
                last = day(care["last"]) or ""
                made.update(id=text(care["id"], 12) or made["id"], last=last, told=told)
                made["day"] = made["day"] if care["day"] else ""
            cares = {c["id"]: c for c in new["cares"]}
            new["cares"] = sorted(cares.values(), key=lambda c: c["day"] or "9999")

    def add_pets(self, other: Pets) -> None:
        """Det fra en backup, der ikke er her i forvejen."""
        have = {p["name"].casefold() for p in self.pets.values()}
        for key, row in other.pets.items():
            if key not in self.pets and row["name"].casefold() not in have:
                if len(self.pets) < MAX_PETS:
                    self.pets[key] = row
