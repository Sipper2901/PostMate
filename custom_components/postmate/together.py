"""Det, man er fælles om: en opsparing af point, ønsker til butikken og pakker med opgaver.

pots: {id: {icon, name, price, paid: {person: point}, day, auto, made}}. day er dagen, hvor den
blev fuld. auto: et familiemål, hvor det, alle tjener efter made, tæller med af sig selv, og ingen
skal betale.
wishes: {id: {icon, name, who, day}}.
packs: {id: {icon, name, rows: [{text, stars, xp}]}}. None: ikke fyldt endnu.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from .fields import BookError, day, new_id, person, text, whole
from .packs import PACKS

MAX_POTS, MAX_WISHES, MAX_MINE, MAX_PACKS, MAX_ROWS = 20, 100, 20, 60, 30


class Together:
    settings: dict[str, Any]

    def open_together(self, data: Mapping[str, Any]) -> None:
        self.pots: dict[str, dict[str, Any]] = data.get("pots") or {}
        for pot in self.pots.values():  # fra før, der var familiemål
            pot.setdefault("auto", False)
            pot.setdefault("made", "")
        self.wishes: dict[str, dict[str, Any]] = data.get("wishes") or {}
        self.packs: dict[str, dict[str, Any]] | None = data.get("packs")

    def dump_together(self) -> dict[str, Any]:
        return {"pots": self.pots, "wishes": self.wishes, "packs": self.packs}

    # Findes i Game, som er den, der har kontoen
    def grown(self, by: str) -> None:
        raise NotImplementedError

    def balance(self, who: str) -> int:
        raise NotImplementedError

    def _tally(self, who: str) -> dict[str, Any]:
        raise NotImplementedError

    def _row(self, who: str, stars: int, xp: int, words: Any, today: date, **more: Any) -> dict:
        raise NotImplementedError

    # --- fælles opsparing ------------------------------------------------------------------

    def pot(self, key: Any) -> dict[str, Any]:
        if (row := self.pots.get(str(key))) is None:
            raise BookError("gone")
        return row

    def save_pot(self, raw: Mapping[str, Any], by: str, today: date) -> str:
        self.grown(by)
        key = str(raw.get("id") or "")
        now = today.isoformat()
        old = self.pot(key) if key else {"paid": {}, "day": None, "made": now}
        if not key and len(self.pots) >= MAX_POTS:
            raise BookError("full")
        if not (name := text(raw.get("name"))):
            raise BookError("name")
        if not (price := whole(raw.get("price"), 1, 1_000_000)):
            raise BookError("price")
        saved = sum(old["paid"].values())
        if price < saved:
            raise BookError("saved")
        key = key or new_id()
        self.pots[key] = {
            "icon": text(raw.get("icon"), 8) or "🎯",
            "name": name,
            "price": price,
            "paid": old["paid"],
            "day": (old["day"] or now) if price == saved else None,
            "auto": bool(old["auto"] if key in self.pots else raw.get("auto")),
            "made": old["made"],
        }
        return key

    def put(self, key: Any, who: Any, points: Any, by: str, today: date) -> bool:
        """Læg point i. Aldrig flere, end der mangler. Svarer med, om den nu er fuld."""
        pot = self.pot(key)
        if pot["auto"]:
            raise BookError("autoPot")
        kids = self.settings["kids"]
        if who not in self.settings["players"] or (by in kids and who != by):
            raise BookError("buyer")
        left = pot["price"] - sum(pot["paid"].values())
        if left <= 0:
            raise BookError("potFull")
        count = min(whole(points, 1, 1_000_000) or 0, left)
        if not count or count > self.balance(who):
            raise BookError("stars")
        self._row(who, -count, 0, f"{pot['icon']} {pot['name']}", today)
        self._tally(who)["spent"] += count
        pot["paid"][who] = pot["paid"].get(who, 0) + count
        if count == left:
            pot["day"] = today.isoformat()
        return count == left

    def remove_pot(self, key: Any, by: str, today: date) -> dict[str, int]:
        """Er den fuld, er den brugt. Ellers får alle det, de har betalt, igen. Svarer med det."""
        self.grown(by)
        pot = self.pot(key)
        back = {} if pot["day"] or pot["auto"] else dict(pot["paid"])
        for who, count in back.items():
            self._row(who, count, 0, f"{pot['icon']} {pot['name']}", today)
            tally = self._tally(who)
            tally["spent"] = max(0, tally["spent"] - count)
        del self.pots[str(key)]
        return back

    # --- familiemål ------------------------------------------------------------------------

    def count_in(self, row: Mapping[str, Any], sign: int = 1) -> None:
        """Det, en har tjent, tæller med i familiens mål, eller gør det alligevel ikke."""
        for pot in self.pots.values():
            if not pot["auto"] or pot["day"] or row["day"] < pot["made"] or not row["stars"]:
                continue
            paid = pot["paid"]
            left = pot["price"] - sum(paid.values())
            have = paid.get(row["who"], 0)
            paid[row["who"]] = max(0, have + min(left, sign * row["stars"]))

    def reached(self, today: date) -> list[dict[str, Any]]:
        """De mål, familien lige har nået. Hvert mål kommer kun med én gang."""
        new = [
            {"id": key, **pot}
            for key, pot in self.pots.items()
            if pot["auto"] and not pot["day"] and sum(pot["paid"].values()) >= pot["price"]
        ]
        for row in new:
            self.pots[row["id"]]["day"] = today.isoformat()
        return new

    # --- ønsker ----------------------------------------------------------------------------

    def wish(self, raw: Mapping[str, Any], by: str, today: date) -> dict[str, Any]:
        if not (name := text(raw.get("name"))):
            raise BookError("name")
        mine = sum(w["who"] == by for w in self.wishes.values())
        if mine >= MAX_MINE or len(self.wishes) >= MAX_WISHES:
            raise BookError("full")
        if any(w["name"].casefold() == name.casefold() for w in self.wishes.values()):
            raise BookError("wished")
        row = {"icon": text(raw.get("icon"), 8) or "🌟", "name": name, "who": by,
               "day": today.isoformat()}  # fmt: skip
        self.wishes[new_id()] = row
        return row

    def remove_wish(self, key: Any, by: str) -> dict[str, Any]:
        """Ens eget ønske kan man selv tage væk. De andres kræver en voksen."""
        row = self.wishes.get(str(key))
        if row is None:
            raise BookError("gone")
        if row["who"] != by:
            self.grown(by)
        return self.wishes.pop(str(key))

    # --- opgavepakker ----------------------------------------------------------------------

    def stock_packs(self, language: int) -> None:
        """Læg pakkerne klar første gang. 0 er dansk, 1 er engelsk."""
        if self.packs is not None:
            return
        self.packs = {
            new_id(): {
                "icon": icon,
                "name": names[language],
                "rows": [{"text": r[language], "stars": r[2], "xp": r[3]} for r in rows],
            }
            for icon, *names, rows in PACKS
        }

    def pack(self, key: Any) -> dict[str, Any]:
        if (row := (self.packs or {}).get(str(key))) is None:
            raise BookError("gone")
        return row

    def save_pack(self, raw: Mapping[str, Any], by: str) -> str:
        self.grown(by)
        key = str(raw.get("id") or "")
        if key:
            self.pack(key)
        elif len(self.packs or {}) >= MAX_PACKS:
            raise BookError("full")
        if not (name := text(raw.get("name"))):
            raise BookError("name")
        given = raw.get("rows")
        if not isinstance(given, list):
            raise BookError("invalid")
        rows = [
            {
                "text": words,
                "stars": whole(r.get("stars"), 0, 1000) or 0,
                "xp": whole(r.get("xp"), 0, 500) or 0,
            }
            for r in given[:MAX_ROWS]
            if (words := text(r.get("text"), 200))
        ]
        if not rows:
            raise BookError("task")
        key = key or new_id()
        icon = text(raw.get("icon"), 8) or "📋"
        self.packs = {**(self.packs or {}), key: {"icon": icon, "name": name, "rows": rows}}
        return key

    def remove_pack(self, key: Any, by: str) -> None:
        self.grown(by)
        self.pack(key)
        del (self.packs or {})[str(key)]

    # --- backup ----------------------------------------------------------------------------

    def restore_together(self, raw: Together) -> None:
        """Tag det med fra en fil. Hver ting bliver tjekket."""

        def known(key: str) -> str:
            if len(key) != 12:
                raise BookError("backup")
            return key

        for key, pot in list(raw.pots.items())[:MAX_POTS]:
            paid = {person(w): whole(n, 0, 1_000_000) or 0 for w, n in pot["paid"].items()}
            price = whole(pot["price"], 1, 1_000_000)
            if not price or "" in paid or sum(paid.values()) > price or not text(pot["name"]):
                raise BookError("backup")
            when, full, auto = day(pot["day"]), sum(paid.values()) == price, bool(pot["auto"])
            if full and not when and not auto:
                raise BookError("backup")
            self.pots[known(key)] = {
                "icon": text(pot["icon"], 8), "name": text(pot["name"]), "price": price,
                "paid": paid, "day": when if full else None, "auto": auto,
                "made": day(pot["made"]) or "",
            }  # fmt: skip
        for key, wish in list(raw.wishes.items())[:MAX_WISHES]:
            self.wishes[known(key)] = {
                "icon": text(wish["icon"], 8), "name": text(wish["name"]),
                "who": person(wish["who"]), "day": day(wish["day"]),
            }  # fmt: skip
        if raw.packs is not None:
            self.packs = {}
            for key, pack in list(raw.packs.items())[:MAX_PACKS]:
                new = self.save_pack({**pack, "id": ""}, "")
                self.packs[known(key)] = self.packs.pop(new)
