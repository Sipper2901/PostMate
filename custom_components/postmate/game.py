"""XP, niveauer, trofæer og pointbutikken.

Alt ligger på én konto (stars): {id, who, stars (point, minus når de bruges), xp, text, day, task,
wait, tags, item, open, owner, photo, to, at,
shelf}. wait: nogen skal sige ja først, og owner er den, der
lavede opgaven, når det er en anden. photo: billedet af det. open: købt, men ikke fået endnu, og to
er dem, der skal give det. Er to tom, er det de voksne. at: hvornår det skal gives, som i moment().
shelf: "couple" eller "adult", når ikke alle må se, hvad der er købt.
XP kan ikke bruges, kun samles, så et køb gør aldrig ens niveau lavere. Det, der tæller med i
trofæerne, står i tally, for de ældste linjer på kontoen bliver lagt sammen.
"""

from __future__ import annotations

import random
import re
from collections.abc import Mapping
from copy import deepcopy
from datetime import date, timedelta
from typing import Any

from .fields import NOW, BookError, day, moment, new_id, people, person, text, whole
from .goods import EFFECTS, GOODS, POWERS, PRIVATE, SHELVES, STANDARD
from .together import MAX_PACKS, MAX_WISHES, Together
from .trophies import DARES, DATES, DAYS, KINDS, TEAM, TROPHIES, chores, dare_text, when

MAX_STARS = 400  # linjer på kontoen. De ældste bliver lagt sammen, så intet går tabt
MAX_ITEMS, MAX_POINTS, MAX_XP, MAX_PRICE = 1500, 1000, 500, 100_000
OLD_STAR = 10  # XP for en stjerne fra før, der var XP
TAGS = ("high", "big", "ontime", "early", "late", "weekend", "help", *KINDS)
COUNTS = ("xp", "done", "active", "earned", "spent", "bought", "bonus", "goals", *TAGS, *DATES)
PHOTO = re.compile(r"[0-9a-f]{32}")
BIG = 50  # XP for en stor opgave
STREAK_DAYS = 400

# Fra hvilket niveau man hedder det
TITLES = [
    (1, "Nybegynder", "Beginner"), (3, "Hjælper", "Helper"), (5, "Handy", "Handy"),
    (8, "Ekspert", "Expert"), (12, "Mester", "Master"), (16, "Stormester", "Grand master"),
    (20, "Helt", "Hero"), (30, "Legende", "Legend"), (45, "Myte", "Myth"),
]  # fmt: skip


def floor(level: int) -> int:
    """De XP, der skal til for at nå et niveau: 0, 50, 150, 300, 500 …"""
    return 25 * level * (level - 1)


def level(xp: int) -> int:
    found = 1
    while floor(found + 1) <= xp:
        found += 1
    return found


def title(at: int) -> tuple[str, str]:
    return next((da, en) for low, da, en in reversed(TITLES) if at >= low)


def streak(days: Mapping[str, int], today: date) -> int:
    """Dage i træk til og med i dag. Er dagen ikke gået endnu, tæller den, der var i går."""
    at = today if today.isoformat() in days else today - timedelta(days=1)
    count = 0
    while at.isoformat() in days:
        count, at = count + 1, at - timedelta(days=1)
    return count


def empty() -> dict[str, Any]:
    return {**dict.fromkeys(COUNTS, 0), "days": {}}


class Game(Together):
    """Den del af bogen, der handler om XP og point."""

    stars: list[dict[str, Any]]

    def open_game(self, data: Mapping[str, Any]) -> None:
        self.open_together(data)
        self.stars = data.get("stars") or []
        self.shop: dict[str, dict[str, Any]] | None = data.get("shop")  # None: ikke fyldt endnu
        self.won: dict[str, dict[str, str]] = data.get("won") or {}
        self.boost: dict[str, str] = data.get("boost") or {}  # {person: dagen med dobbelt XP}
        self.goal_met: str = data.get("goal_met") or ""  # ugen, hvor det fælles mål blev nået
        # Ugens udfordring: {person: {"week", "row" (bonussen på kontoen), "dare" (hvilken)}}
        self.dared: dict[str, dict[str, Any]] = data.get("dared") or {}
        self.dare_skip: int = data.get("dare_skip") or 0  # så mange er sprunget over
        # Familiens udfordring, der er klaret: {mandagen: {"dare", "people", "rows" (bonusserne)}}
        self.teamed: dict[str, dict[str, Any]] = data.get("teamed") or {}
        # De standardvarer, der har været på hylderne. Er en af dem der ikke mere, er den slettet
        self.stocked: list[str] | None = data.get("stocked")
        for item in (self.shop or {}).values():
            item.setdefault("to", [])
            item.setdefault("std", "")
        if self.shop is not None and self.stocked is None:
            self._know_goods()
        old = "tally" not in data
        self.tally: dict[str, dict[str, Any]] = {
            who: {**empty(), **row} for who, row in (data.get("tally") or {}).items()
        }
        for row in self.stars:  # fra dengang, det kun var stjerner til børn
            item = (self.shop or {}).get(row.get("item") or "") or {}
            row.setdefault("shelf", "couple" if item.get("shelf") == "couple" else "")
            for name, value in (("xp", 0), ("tags", []), ("item", ""), ("open", False),
                                ("owner", ""), ("photo", ""), ("to", []), ("at", "")):  # fmt: skip
                row.setdefault(name, deepcopy(value))
            if old and row["stars"] > 0:
                row["xp"] = min(MAX_XP, row["stars"] * OLD_STAR) if row["text"] else 0
                if not row["wait"]:
                    self._earn(row)
                    if not row["text"]:  # flere gamle, der er lagt sammen
                        self.tally[row["who"]]["xp"] += row["stars"] * OLD_STAR
            elif old and row["stars"] < 0:
                self._tally(row["who"])["spent"] -= row["stars"]

    def dump_game(self) -> dict[str, Any]:
        return {"stars": self.stars, "shop": self.shop, "stocked": self.stocked,
                "won": self.won, "tally": self.tally,
                "dared": self.dared, "dare_skip": self.dare_skip, "teamed": self.teamed,
                "goal_met": self.goal_met, "boost": self.boost,
                **self.dump_together()}  # fmt: skip

    # --- det, der tæller -------------------------------------------------------------------

    def _tally(self, who: str) -> dict[str, Any]:
        return self.tally.setdefault(who, empty())

    @staticmethod
    def _names(row: Mapping[str, Any]) -> list[str]:
        """De tællere, en opgave hører til."""
        return ["done", *row["tags"], *when(date.fromisoformat(row["day"]))]

    def _earn(self, row: Mapping[str, Any]) -> None:
        tally = self._tally(row["who"])
        tally["xp"] += row["xp"]
        tally["earned"] += row["stars"]
        self.count_in(row)
        if not row["task"]:
            tally["bonus"] += 1  # ikke en opgave
            return
        for name in self._names(row):
            tally[name] += 1
        days = tally["days"]
        tally["active"] += row["day"] not in days
        days[row["day"]] = days.get(row["day"], 0) + 1
        for old in sorted(days)[:-STREAK_DAYS]:
            del days[old]

    def _lose(self, row: Mapping[str, Any]) -> None:
        """Det var alligevel ikke lavet. Trofæer, det gav, går tilbage igen."""
        who = row["who"]
        tally = self._tally(who)
        for name, value in (("xp", row["xp"]), ("earned", row["stars"])):
            tally[name] = max(0, tally[name] - value)
        self.count_in(row, -1)
        if row["task"]:
            for name in self._names(row):
                tally[name] = max(0, tally[name] - 1)
            left = tally["days"].get(row["day"], 0) - 1
            if left > 0:
                tally["days"][row["day"]] = left
            elif tally["days"].pop(row["day"], None):
                tally["active"] = max(0, tally["active"] - 1)
        for _ in range(2):  # anden gang dem, man får for at have mange trofæer
            have = self.measure(who, date.fromisoformat(row["day"]))
            self.won[who] = {
                key: when
                for key, when in self.won.get(who, {}).items()
                if key in TROPHIES
                and (when < row["day"] or have[TROPHIES[key]["metric"]] >= TROPHIES[key]["n"])
            }

    def measure(self, who: str, today: date) -> dict[str, int]:
        """Hvor langt man er mod hvert trofæ."""
        tally = self.tally.get(who) or empty()
        days = tally["days"]
        dates = {d[5:] for d in days}
        return {
            **{name: tally[name] for name in COUNTS},
            "streak": streak(days, today),
            "most": max(days.values(), default=0),
            "level": level(tally["xp"]),
            "saved": max(0, self.balance(who)),
            "cups": len(self.won.get(who, {})),
            **{f"day{m:02}{d:02}": int(f"{m:02}-{d:02}" in dates) for m, d, *_ in DAYS},
        }

    def check_won(self, who: str, today: date) -> list[str]:
        """Skriv nye trofæer ned, og svar med dem."""
        won, new = self.won.setdefault(who, {}), []
        while True:  # et trofæ kan være det, der giver det næste
            have = self.measure(who, today)
            more = [k for k, t in TROPHIES.items() if k not in won and have[t["metric"]] >= t["n"]]
            if not more:
                break
            won.update(dict.fromkeys(more, today.isoformat()))
            new += more
        return new

    def week(self, today: date) -> dict[str, int]:
        """XP siden mandag for hver, der er med."""
        monday = (today - timedelta(days=today.weekday())).isoformat()
        sums = dict.fromkeys(self.settings["players"], 0)
        for row in self.stars:
            if row["who"] in sums and row["day"] >= monday and not row["wait"]:
                sums[row["who"]] += row["xp"]
        return sums

    def goal(self, today: date) -> bool:
        """Er det fælles mål lige nået? Sandt højst én gang om ugen."""
        monday = (today - timedelta(days=today.weekday())).isoformat()
        want = self.settings["goal_xp"]
        if not want or self.goal_met == monday or sum(self.week(today).values()) < want:
            return False
        self.goal_met = monday
        for who, xp in self.week(today).items():
            if xp:
                self._tally(who)["goals"] += 1
        return True

    # --- ugens udfordring ------------------------------------------------------------------

    @staticmethod
    def _monday(today: date) -> str:
        return (today - timedelta(days=today.weekday())).isoformat()

    def _dare(self, today: date, among: list[tuple[str, int]] | None = None) -> int:
        """Nummeret på ugens udfordring. Den er den samme for alle."""
        return (today.toordinal() - today.weekday() + 7 * self.dare_skip) // 7 % len(among or DARES)

    def dare(self, today: date) -> dict[str, Any] | None:
        """Ugens udfordring til skærmen, eller None, når de er slået fra."""
        points = self.settings["dare_points"]
        if not points:
            return None
        metric, count = DARES[self._dare(today)]
        rows = {
            who: {"have": min(count, self._dare_have(who, metric, today)), "won": won}
            for who in self.settings["players"]
            for won in (self._dared(who, today) is not None,)
        }
        return {"text": dare_text(metric, count), "n": count, "points": points, "who": rows}

    def _dared(self, who: str, today: date) -> dict[str, Any] | None:
        monday = today - timedelta(days=today.weekday())
        row = self.dared.get(who)
        return row if row and row["week"] == monday.isoformat() else None

    def _dare_have(self, who: str, metric: str, today: date) -> int:
        """Hvor mange, man har lavet i den uge, dagen er i."""
        monday = today - timedelta(days=today.weekday())
        first, last = monday.isoformat(), (monday + timedelta(days=6)).isoformat()
        rows = [
            r for r in self.stars
            if r["who"] == who and r["task"] and not r["wait"] and first <= r["day"] <= last
        ]  # fmt: skip
        if metric in ("active", "most"):
            days: dict[str, int] = {}
            for row in rows:
                days[row["day"]] = days.get(row["day"], 0) + 1
            return len(days) if metric == "active" else max(days.values(), default=0)
        return sum(metric == "done" or metric in r["tags"] for r in rows)

    def dare_won(self, today: date) -> dict[str, int]:
        """Giv bonussen til dem, der lige har klaret ugens udfordring. Svarer med pointene."""
        out: dict[str, int] = {}
        at, points = self._dare(today), self.settings["dare_points"]
        metric, count = DARES[at]
        for who in self.settings["players"] if points else ():
            if self._dared(who, today) or self._dare_have(who, metric, today) < count:
                continue
            row = self._row(who, points, min(points, MAX_XP), "🎯", today)
            self._earn(row)
            monday = today - timedelta(days=today.weekday())
            self.dared[who] = {"week": monday.isoformat(), "row": row["id"], "dare": at}
            out[who] = points
        return out

    def _dare_lost(self, who: str, when: date) -> None:
        """En opgave var alligevel ikke lavet. Så er udfordringen det måske heller ikke."""
        if not (won := self._dared(who, when)):
            return
        metric, count = DARES[won["dare"]]
        if self._dare_have(who, metric, when) >= count:
            return
        # Er linjen lagt sammen med andre, kan den ikke tages tilbage, og så er den klaret
        if row := next((r for r in self.stars if r["id"] == won["row"]), None):
            del self.dared[who]
            self._bonus_back(row)

    def _bonus_back(self, row: dict[str, Any]) -> None:
        self.stars.remove(row)
        self._lose(row)
        tally = self._tally(row["who"])
        tally["bonus"] = max(0, tally["bonus"] - 1)

    # --- familiens udfordring --------------------------------------------------------------

    def _team_have(self, metric: str, people: list[str], today: date) -> dict[str, int]:
        return {who: self._dare_have(who, metric, today) for who in people}

    @staticmethod
    def _team_done(have: Mapping[str, int], count: int) -> bool:
        """Nok i alt, og alle har hjulpet med mindst én."""
        return len(have) > 1 and min(have.values()) > 0 and sum(have.values()) >= count * len(have)

    def team(self, today: date) -> dict[str, Any] | None:
        """Familiens udfordring til skærmen. Man skal være mindst to."""
        points, people = self.settings["team_points"], self.settings["players"]
        won = self.teamed.get(self._monday(today))
        if won:  # den er klaret, også når den er byttet, eller der er kommet en ny med siden
            at, people = won["dare"], won["people"]
        else:
            at = self._dare(today, TEAM)
        if not points or len(people) < 2:
            return None
        metric, count = TEAM[at]
        return {
            "text": dare_text(metric, count * len(people)), "n": count * len(people),
            "points": points, "won": bool(won), "who": self._team_have(metric, people, today),
        }  # fmt: skip

    def team_won(self, today: date) -> dict[str, int]:
        """Giv alle bonussen, når de lige har klaret det sammen. Svarer med pointene."""
        points, people = self.settings["team_points"], self.settings["players"]
        monday, at = self._monday(today), self._dare(today, TEAM)
        metric, count = TEAM[at]
        if not points or monday in self.teamed:
            return {}
        if not self._team_done(self._team_have(metric, people, today), count):
            return {}
        rows = [self._row(w, points, min(points, MAX_XP), "🤝", today) for w in people]
        for row in rows:
            self._earn(row)
        won = {"dare": at, "people": list(people), "rows": [r["id"] for r in rows]}
        self.teamed = {monday: won}  # kun den nyeste uge
        return dict.fromkeys(people, points)

    def _team_lost(self, when: date) -> None:
        """En opgave var alligevel ikke lavet. Mangler den i det fælles, går bonusserne tilbage."""
        if not (won := self.teamed.get(self._monday(when))):
            return
        metric, count = TEAM[won["dare"]]
        if self._team_done(self._team_have(metric, won["people"], when), count):
            return
        rows = [r for r in self.stars if r["id"] in won["rows"]]
        if len(rows) == len(won["rows"]):  # ellers er de lagt sammen med andre linjer
            del self.teamed[self._monday(when)]
            for row in rows:
                self._bonus_back(row)

    def next_dare(self, by: str) -> None:
        """Den passer ikke til os. Tag den næste."""
        self.grown(by)
        self.dare_skip += 1

    def standing(self, today: date) -> dict[str, dict[str, Any]]:
        """Alt om hver person til skærmen."""
        out, week = {}, self.week(today)
        for who in self.settings["players"]:
            have = self.measure(who, today)
            at = level(have["xp"])
            out[who] = {
                "points": self.balance(who),
                "boost": self.boost.get(who) == today.isoformat(),
                "xp": have["xp"], "level": at, "from": floor(at),
                "to": floor(at + 1), "title": title(at), "week": week[who], "have": have,
                "won": self.won.get(who, {}),
            }  # fmt: skip
        return out

    # --- kontoen ---------------------------------------------------------------------------

    def _row(self, who: str, stars: int, xp: int, words: Any, today: date, **more: Any) -> dict:
        row = {
            "id": new_id(), "who": who, "stars": stars, "xp": xp, "text": text(words, 200),
            "day": today.isoformat(), "task": "", "wait": False, "tags": [], "item": "",
            "open": False, "owner": "", "photo": "", "to": [], "at": "", "shelf": "", **more,
        }  # fmt: skip
        self.stars.append(row)
        if len(self.stars) > MAX_STARS:
            self._fold()
        return row

    def award(
        self, key: str, task: Mapping[str, Any], by: str, turn: list[str], today: date, hour: Any,
        photo: str = "", minute: int = 0,
    ) -> str:  # fmt: skip
        """XP og point går til den, der gjorde det. Sætter en voksen krydset for et barn, får
        barnet dem. Har en anden lavet opgaven, siger de ja først. Svarer med linjens id."""
        players, kids = self.settings["players"], self.settings["kids"]
        by, mine = person(by), [w for w in turn if w in players]
        doer = by if by in players and (by in mine or by in kids or not mine) else ""
        who = doer or next(iter(mine), "")
        # Den samme opgave kan give den ene mere end den anden
        stars = (task.get("own") or {}).get(who, task["stars"])
        if not who or not (stars or task["xp"]):
            return ""
        kid = self.settings["star_check"] and who in kids
        owner = task["by"] if self.settings["owner_check"] else ""
        if owner in (who, by) or (kid and owner in kids):
            owner = ""
        due, xp = task["day"], task["xp"]
        at = "" if hour is None else f"{hour:02}:{minute:02}"
        last = task["time"] if task["time"] not in ("", NOW) else "24:00"
        if self.boost.get(who) == today.isoformat():
            xp *= 2
        tags: dict[str, Any] = {
            **dict.fromkeys(chores(task["text"]), True),
            "high": task["high"], "big": task["xp"] >= BIG,
            "ontime": due and (today.isoformat(), at) <= (due, last),
            "early": hour is not None and 4 <= hour < 8, "late": hour is not None and hour >= 21,
            "weekend": today.weekday() >= 5, "help": who not in turn and task["by"] != who,
        }  # fmt: skip
        row = self._row(
            who, stars, xp, task["text"], today, task=key, tags=[t for t in TAGS if tags.get(t)],
            wait=bool(kid or owner), owner=owner, photo=photo if kid or owner else "",
        )  # fmt: skip
        if not row["wait"]:
            self._earn(row)
        return row["id"]

    def take_back(self, star: Any) -> None:
        """Opgaven var alligevel ikke lavet, så det, den gav sidst, går tilbage."""
        row = next((r for r in self.stars if star and r["id"] == star), None)
        if row:
            self.stars.remove(row)
            if not row["wait"]:
                self._lose(row)
                self._dare_lost(row["who"], date.fromisoformat(row["day"]))
                self._team_lost(date.fromisoformat(row["day"]))

    def _fold(self) -> None:
        """Læg de ældste linjer sammen til én for hver person."""
        old, new = self.stars[: MAX_STARS // 2], self.stars[MAX_STARS // 2 :]
        keep = [r for r in old if r["wait"] or r["open"]]
        sums: dict[str, int] = {}
        for row in old:
            if row not in keep:
                sums[row["who"]] = sums.get(row["who"], 0) + row["stars"]
        first = {"text": "", "day": old[-1]["day"], "task": "", "wait": False, "xp": 0,
                 "tags": [], "item": "", "open": False, "owner": "", "photo": "",
                 "to": [], "at": "", "shelf": ""}  # fmt: skip
        self.stars = [
            *({"id": new_id(), "who": w, "stars": n, **deepcopy(first)} for w, n in sums.items()),
            *keep,
            *new,
        ]

    def balance(self, who: str) -> int:
        return sum(r["stars"] for r in self.stars if r["who"] == who and not r["wait"])

    def adult(self, who: str) -> bool:
        """En voksen, der er med, og som vi ved, hvem er. Kun de ser hylden 18+."""
        return who in self.settings["players"] and who not in self.settings["kids"]

    def grown(self, by: str) -> None:
        """Kun en voksen må det her."""
        if by in self.settings["kids"]:
            raise BookError("adult")

    def pending(self, key: Any) -> dict[str, Any]:
        row = next((r for r in self.stars if r["id"] == key and r["wait"]), None)
        if row is None:
            raise BookError("gone")
        return row

    def may_approve(self, row: Mapping[str, Any], by: str) -> bool:
        """Den, der lavede opgaven, eller en anden voksen. Aldrig den, der skal have pointene."""
        kids = self.settings["kids"]
        if not row["owner"] or not self.settings["owner_check"]:
            return by not in kids
        if by in (row["who"], row["owner"]):
            return by == row["owner"]
        return by not in kids and (row["who"] in kids or by in self.settings["players"])

    def approve(self, key: Any, ok: bool, by: str) -> str:
        """Sig ja eller nej til, at opgaven er lavet. Svarer med, hvem det gælder."""
        row = self.pending(key)
        if not self.may_approve(row, by):
            raise BookError("adult" if by in self.settings["kids"] else "owner")
        if ok:
            row.update(wait=False, photo="")
            self._earn(row)
        else:
            self.stars.remove(row)
        return row["who"]

    def pay(self, who: Any, stars: Any, words: Any, by: str, today: date) -> None:
        """Udbetal eller brug point."""
        self.grown(by)
        count = whole(stars, 1, MAX_PRICE)
        if who not in self.settings["players"] or not count or count > self.balance(who):
            raise BookError("stars")
        self._row(who, -count, 0, words, today)
        self._tally(who)["spent"] += count

    def give(self, who: Any, stars: Any, xp: Any, words: Any, by: str, today: date) -> str:
        """En bonus uden en opgave. Man kan ikke give til sig selv."""
        self.grown(by)
        points, more = whole(stars, 0, MAX_POINTS) or 0, whole(xp, 0, MAX_XP) or 0
        if who not in self.settings["players"] or not (points or more):
            raise BookError("give")
        if who == by:
            raise BookError("self")
        self._earn(self._row(who, points, more, words, today))
        return str(who)

    # --- butikken --------------------------------------------------------------------------

    @staticmethod
    def _item(
        icon: str, name: str, price: int, on: bool, shelf: str, effect: str = "",
        to: list[str] | None = None, std: str = "",
    ) -> dict[str, Any]:  # fmt: skip
        return {
            "icon": icon, "name": name, "price": price, "on": on, "shelf": shelf, "effect": effect,
            "to": to or [], "std": std,
        }  # fmt: skip

    def _know_goods(self) -> None:
        """En butik fra før, der blev holdt styr på standardvarerne. Dem, man selv har slettet
        eller givet et nyt navn, kommer ikke igen. Kun priser, ingen har rettet, bliver sat op."""
        old = {en: (shelf, da, en, count, "") for shelf, rows in GOODS.items()
               for _, da, en, count in rows}  # fmt: skip
        old |= {en: ("power", da, en, count, effect) for _, da, en, count, effect in POWERS}
        names = {name: en for en, row in old.items() for name in row[1:3]}
        powers = {effect: en for _, _, en, _, effect in POWERS}
        left = set(old)
        for item in (self.shop or {}).values():
            std = powers.get(item["effect"]) or names.get(item["name"], "")
            if std not in left:
                continue
            left.remove(std)
            item["std"] = std
            if item["price"] == old[std][3]:
                item["price"] = STANDARD[std][4]
        self.stocked = list(old)

    def stock(self, language: int) -> bool:
        """Fyld butikken op, og læg det nye fra en opdatering på hylderne. 0 er dansk, 1 er
        engelsk. Det, man har slettet, bliver væk."""
        self.stock_packs(language)
        known = set(self.stocked or ())
        new = [std for std in STANDARD if std not in known]
        # Den, der har slettet alle standardvarer, får heller ikke de nye. De kan hentes
        empty = self.shop is not None and not any(x["std"] for x in self.shop.values())
        if self.shop is None:
            self.shop = {}
        if not empty:
            self._put_goods(new, language)
        self.stocked = [*(self.stocked or ()), *new]
        return bool(new)

    def _put_goods(self, names: list[str], language: int) -> int:
        shop, count = self.shop if self.shop is not None else {}, 0
        for std in names:
            if len(shop) >= MAX_ITEMS:
                break
            shelf, icon, da, en, price, effect = STANDARD[std]
            name = (da, en)[language]
            shop[new_id()] = self._item(icon, name, price, True, shelf, effect, std=std)
            count += 1
        return count

    def gone_goods(self) -> list[str]:
        """De standardvarer, der er slettet."""
        here = {item["std"] for item in (self.shop or {}).values()}
        return [std for std in STANDARD if std not in here]

    def restore_goods(self, names: Any, by: str, language: int) -> int:
        """Læg slettede standardvarer tilbage: dem i names, eller alle, når den er None."""
        self.grown(by)
        gone = self.gone_goods()
        wanted = gone if names is None else [n for n in gone if n in (names or ())]
        if not wanted:
            raise BookError("gone")
        if self.shop is None:
            self.shop = {}
        if not (count := self._put_goods(wanted, language)):
            raise BookError("full")
        return count

    def clear_goods(self, by: str) -> int:
        """Slet alle standardvarer på én gang. Ens egne bliver."""
        self.grown(by)
        shop = self.shop or {}
        keep = {key: item for key, item in shop.items() if not item["std"]}
        if len(keep) == len(shop):
            raise BookError("gone")
        self.shop = keep
        return len(shop) - len(keep)

    def save_item(self, raw: Mapping[str, Any], by: str) -> str:
        self.grown(by)
        if self.shop is None:
            self.shop = {}
        shop = self.shop
        key = str(raw.get("id") or "")
        if key and key not in shop:
            raise BookError("gone")
        if not key and len(shop) >= MAX_ITEMS:
            raise BookError("full")
        if not (name := text(raw.get("name"))):
            raise BookError("name")
        if not (price := whole(raw.get("price"), 1, MAX_PRICE)):
            raise BookError("price")
        key = key or new_id()
        shelf = raw.get("shelf") if raw.get("shelf") in SHELVES else "things"
        icon = text(raw.get("icon"), 8) or "🎁"
        # En superkraft bliver ved med at være den samme, selv om navn og pris er rettet
        effect, std = (shop[key][k] for k in ("effect", "std")) if key in shop else ("", "")
        to = people(raw.get("to") or [])  # dem, der plejer at give den
        on = raw.get("on") is not False
        shop[key] = self._item(icon, name, price, on, shelf, effect, to, std)
        self.wishes.pop(str(raw.get("wish") or ""), None)  # ønsket er gået i opfyldelse
        return key

    def remove_item(self, key: Any, by: str) -> None:
        self.grown(by)
        if not self.shop or self.shop.pop(key, None) is None:
            raise BookError("gone")

    def _givers(self, to: Any, who: str, item: Any) -> list[str]:
        """Dem, der skal give det købte. Aldrig køberen selv, og kærestehylden er ikke for børn."""
        couple = ((self.shop or {}).get(item) or {}).get("shelf") in PRIVATE
        but = {who, *(self.settings["kids"] if couple else ())}
        return [w for w in people(to or []) if w not in but]

    def set_givers(self, key: Any, to: Any, by: str, at: Any = None) -> dict[str, Any]:
        """Giv opgaven videre, eller flyt den. Det kan køberen, den, der har den, og de voksne."""
        row = self.bought(key)
        if by != row["who"] and by not in row["to"]:
            self.grown(by)
        row["at"] = row["at"] if at is None else moment(at)
        chosen = self._givers(to, row["who"], row["item"])
        # Varen kan være slettet, siden den blev købt
        row["to"] = [w for w in chosen if not (row["shelf"] and w in self.settings["kids"])]
        return row

    def bought(self, key: Any) -> dict[str, Any]:
        row = next((r for r in self.stars if r["id"] == key and r["open"]), None)
        if row is None:
            raise BookError("gone")
        return row

    def buy(
        self, key: Any, who: Any, by: str, today: date, to: Any = None, at: Any = ""
    ) -> dict[str, Any]:
        """Køb noget for sine point. Et barn kan kun købe til sig selv. Uden to er det dem, der
        plejer at give den, og uden at er det lige meget, hvornår de gør det."""
        at = moment(at)
        item = (self.shop or {}).get(key)
        if item is None or not item["on"]:
            raise BookError("gone")
        if who not in self.settings["players"] or (by in self.settings["kids"] and who != by):
            raise BookError("buyer")
        if item["shelf"] in PRIVATE and {who, by} & {*self.settings["kids"]}:
            raise BookError("adult")
        if item["shelf"] == "adult" and not self.adult(by):
            raise BookError("adult")
        if item["price"] > self.balance(who):
            raise BookError("stars")
        name, effect = f"{item['icon']} {item['name']}", item["effect"]
        if effect == "double" and self.boost.get(who) == today.isoformat():
            raise BookError("boost")
        lost = self._lost(who, today) if effect == "freeze" else None
        if effect == "freeze" and lost is None:
            raise BookError("freeze")
        if effect == "mystery" and not (prizes := self._prizes(who, item["price"])):
            raise BookError("gone")
        if effect == "mystery":
            prize = random.choice(prizes)
            name = f"{item['icon']} → {prize['icon']} {prize['name']}"
        elif effect == "double":
            self.boost[who] = today.isoformat()
        elif lost:
            self._tally(who)["days"][lost] = 0
        now = effect in ("double", "freeze")  # virker med det samme, så ingen skal give det
        givers = [] if now else self._givers(item["to"] if to is None else to, who, key)
        row = self._row(who, -item["price"], 0, name, today, item=key, open=not now, to=givers)
        row["at"] = "" if now else at
        row["shelf"] = item["shelf"] if item["shelf"] in PRIVATE else ""
        self._tally(who)["spent"] += item["price"]
        self._tally(who)["bought"] += 1
        return row

    def _lost(self, who: str, today: date) -> str | None:
        """Gårsdagen, hvis der ikke blev lavet noget, og der var en stribe at redde."""
        days, gone = self._tally(who)["days"], today - timedelta(days=1)
        saved = gone.isoformat() in days
        return None if saved or not streak(days, gone) else gone.isoformat()

    def _prizes(self, who: str, price: int) -> list[dict[str, Any]]:
        """Det, der kan være i posen: noget fra halvdelen af prisen til det tredobbelte."""
        kid = who in self.settings["kids"]
        # 18+ er aldrig en overraskelse, og med børn i huset er kæreste heller ikke
        hidden = ("power", *(PRIVATE if kid or self.settings["kids"] else ("adult",)))
        return [
            x for x in (self.shop or {}).values()
            if x["on"] and x["shelf"] not in hidden and price / 2 <= x["price"] <= price * 3
        ]  # fmt: skip

    def serve(self, key: Any, ok: bool, by: str) -> dict[str, Any]:
        """Købet er givet, eller det blev ikke til noget, og pointene går tilbage."""
        row = self.bought(key)
        if not ok or by not in row["to"]:  # et barn, der har fået opgaven, kan godt give det
            self.grown(by)
        if ok:
            row["open"] = False
            return row
        self.stars.remove(row)
        tally = self._tally(row["who"])
        tally["spent"] = max(0, tally["spent"] + row["stars"])
        tally["bought"] = max(0, tally["bought"] - 1)
        return row

    # --- backup ----------------------------------------------------------------------------

    def add_goods(self, other: Game) -> None:
        """Egne varer, pakker og ønsker fra en backup. Dem med samme navn er her allerede."""
        for mine, more, most in (
            (self.shop, other.shop, MAX_ITEMS),
            (self.packs, other.packs, MAX_PACKS),
            (self.wishes, other.wishes, MAX_WISHES),
        ):
            if mine is None or not more:
                continue
            names = {row["name"].casefold() for row in mine.values()}
            known = {row.get("std") for row in mine.values()} - {None, ""}
            for key, row in more.items():
                if row.get("std") in known:
                    continue
                if key not in mine and row["name"].casefold() not in names and len(mine) < most:
                    mine[key] = deepcopy(row)

    def restore_game(self, raw: Game) -> None:
        """Tag det med fra en fil. Hver linje bliver tjekket."""
        for row in raw.stars[-MAX_STARS * 5 :]:
            who, when = person(row["who"]), day(row["day"])
            count = whole(row["stars"], -(10**9), 10**9)
            if not who or not when or count is None or len(str(row["id"])) != 12:
                raise BookError("backup")
            self.stars.append(
                {
                    "id": str(row["id"]), "who": who, "stars": count, "day": when,
                    "xp": whole(row["xp"], 0, MAX_XP * 2) or 0, "text": text(row["text"], 200),
                    "task": text(row["task"], 12), "wait": bool(row["wait"]),
                    "tags": [t for t in TAGS if t in row["tags"]], "item": text(row["item"], 12),
                    "open": bool(row["open"]), "owner": person(row["owner"]),
                    "photo": row["photo"] if PHOTO.fullmatch(str(row["photo"])) else "",
                    "to": people(row["to"]), "at": moment(row["at"]),
                    "shelf": row["shelf"] if row["shelf"] in PRIVATE else "",
                }
            )  # fmt: skip
        for who, tally in raw.tally.items():
            if not person(who):
                raise BookError("backup")
            days = {day(d): whole(n, 0, 10_000) or 0 for d, n in tally["days"].items()}
            counts = {name: whole(tally.get(name), 0, 10**9) or 0 for name in COUNTS}
            self.tally[who] = {**counts, "days": {d: days[d] for d in sorted(filter(None, days))}}
        for who, won in raw.won.items():
            if not person(who):
                raise BookError("backup")
            self.won[who] = {k: w for k in won if k in TROPHIES and (w := day(won[k]))}
        self.goal_met = day(raw.goal_met) or ""
        self.dare_skip = whole(raw.dare_skip, 0, 10**6) or 0
        for who, won in raw.dared.items():
            week, at = day(won["week"]), whole(won["dare"], 0, len(DARES) - 1)
            if person(who) and week and at is not None:
                self.dared[who] = {"week": week, "row": text(won["row"], 12), "dare": at}
        for monday, won in raw.teamed.items():
            week, at = day(monday), whole(won["dare"], 0, len(TEAM) - 1)
            who, rows = people(won["people"]), [text(r, 12) for r in won["rows"][:20]]
            if week and at is not None and len(who) > 1:
                self.teamed[week] = {"dare": at, "people": who, "rows": rows}
        self.boost = {who: w for who, d in raw.boost.items() if person(who) and (w := day(d))}
        self.restore_together(raw)
        if raw.shop is not None:
            self.shop = {}
            for key, item in list(raw.shop.items())[:MAX_ITEMS]:
                if len(key) != 12:
                    raise BookError("backup")
                new = self.shop.pop(self.save_item(item, ""))
                known = item.get("effect") in EFFECTS
                std = item["std"] if item["std"] in STANDARD else ""
                self.shop[key] = {**new, "effect": item["effect"] if known else "", "std": std}
            self.stocked = [std for std in raw.stocked or () if std in STANDARD]
