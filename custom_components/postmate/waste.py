"""Tømmedage uden andre integrationer: fra kommunens selskab eller efter ens egen plan.

Hvilken tjeneste hver kommune bruger, og hvordan svarene er bygget op, er lært af
briis/affalddk (MIT, se THIRD_PARTY.md). Kender ikke Home Assistant.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from html.parser import HTMLParser
from typing import Any
from urllib.parse import quote

import aiohttp

WAIT = aiohttp.ClientTimeout(total=30)
PERFECT = "https://europe-west3-perfect-waste.cloudfunctions.net"
VESTFOR = "https://selvbetjening.vestfor.dk"
AARHUS = "https://portal-api.kredslob.dk/api/calendar/address"
ADDRESS = "https://adressevaelger.dk/adresser/soeg"
TOKEN = "adressevaelger123"  # noqa: S105 - Klimadatastyrelsens åbne nøgle til alle
KK_SEARCH = "https://datascience.kk.dk/affaldkbh/adresse/address"
KK_DAYS = "https://affald.kk.dk/din-kalender"
NOMI = "renomatic.nomi4s.dk/app/appservice"
NORDFYN = "reno.nordfynskommune.dk/app/AppService/AppService"
# Kommunens navn -> (tjeneste, det den skal kende)
TOWNS: dict[str, tuple[str, Any]] = {
    "Aarhus": ("aarhus", None),
    "København": ("kk", None),
    **{t: ("vestfor", None) for t in ("Albertslund", "Furesø", "Herlev", "Ishøj", "Vallensbæk")},
    **{t: ("open", NOMI) for t in ("Holstebro", "Lemvig", "Skive", "Struer")},
    "Nordfyns": ("open", NORDFYN),
    **{
        name: ("perfect", code)
        for name, code in {
            "Allerød": 201, "Ballerup": 151, "Faxe": 320, "Frederiksberg": 147,
            "Frederikssund": 250, "Gladsaxe": 159, "Greve": 253, "Gribskov": 270,
            "Guldborgsund": 376, "Halsnæs": 260, "Helsingør": 217, "Hillerød": 219, "Horsens": 615,
            "Hvidovre": 167, "Høje-Taastrup": 169, "Hørsholm": 223, "Kalundborg": 326, "Køge": 259,
            "Lejre": 350, "Lolland": 360, "Lyngby-Taarbæk": 173, "Næstved": 370, "Odsherred": 306,
            "Ringkøbing-Skjern": 760, "Roskilde": 265, "Rudersdal": 230, "Slagelse": 330,
            "Solrød": 269, "Stevns": 336, "Tårnby": 185, "Vejen": 575,
        }.items()
    },
}  # fmt: skip
MONTHS = "januar februar marts april maj juni juli august september oktober november december"

type Days = list[tuple[date, str]]


class WasteError(Exception):
    """Tjenesten svarede ikke, som den plejer. Teksten er aldrig adressen."""


async def _ask(session: aiohttp.ClientSession, method: str, url: str, **more: Any) -> Any:
    text = more.pop("text", False)
    try:
        async with session.request(method, url, timeout=WAIT, **more) as answer:
            if answer.status != 200:
                raise WasteError(f"HTTP {answer.status}")
            return await (answer.text() if text else answer.json(content_type=None))
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise WasteError(type(err).__name__) from err


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


# --- find adressen ----------------------------------------------------------------------------


async def search(
    session: aiohttp.ClientSession, town: str, post: str, street: str, number: str
) -> list[dict[str, str]]:
    """Adresser hos kommunens selskab: [{id, name}]."""
    if town not in TOWNS:
        raise WasteError("town")
    kind, key = TOWNS[town]
    text = f"{street} {number}".strip()
    if kind == "aarhus":
        ask = {
            "vejnavn": street, "postnummer": post, "husnummer": number, "maksimum": "60",
            "token": TOKEN,
        }  # fmt: skip
        data = await _ask(session, "GET", ADDRESS, params=ask)
        rows = [
            (r.get("id"), r.get("titel")) for r in _list(data.get("fund")) if r["type"] == "adresse"
        ]
    elif kind == "kk":
        data = await _ask(session, "POST", KK_SEARCH, data={"searchQuery": f"{text} "})
        rows = [
            (r.get("id"), f"{r.get('searchQuery')}".strip())
            for r in _list(data.get("addresses"))
            if not r.get("postalCode") or post in str(r["postalCode"])
        ]
    elif kind == "vestfor":
        ask = {"term": text, "numberOfResults": "100"}
        data = await _ask(session, "GET", f"{VESTFOR}/Adresse/AddressByName", params=ask)
        rows = [
            (r.get("Id"), r.get("FuldtVejnavn"))
            for r in _list(data)
            if post in str(r.get("Postnr"))
        ]
    elif kind == "perfect":
        ask = {"query": text, "municipality": key, "page": 1, "onlyManual": False}
        data = await _ask(session, "POST", f"{PERFECT}/searchExternalAddresses", json={"data": ask})
        rows = [
            (r.get("addressID"), r.get("displayName"))
            for r in _list(data.get("result"))
            if post in str(r.get("displayName"))
        ]
    else:
        url = f"https://{key}/search/address/{quote(text, safe='')}/limit/200"
        data = await _ask(session, "GET", url)
        rows = [
            (r.get("addressId"), r.get("displayName"))
            for r in _list(data.get("results"))
            if post in str(r.get("displayName"))
        ]
    return [{"id": str(i), "name": str(n)[:120]} for i, n in rows if i and n][:60]


# --- tømmedage --------------------------------------------------------------------------------


async def collections(
    session: aiohttp.ClientSession, town: str, place: str, today: date, first: bool = False
) -> Days:
    if town not in TOWNS:
        raise WasteError("town")
    kind, key = TOWNS[town]
    try:
        if kind == "aarhus":
            url = f"{AARHUS}/{quote(place, safe='')}"
            rows = parse_aarhus(await _ask(session, "GET", url))
        elif kind == "kk":
            ask = {"address_id": place}
            page = await _ask(session, "GET", KK_DAYS, params=ask, text=True)
            rows = parse_kk(page, today)
        elif kind == "vestfor":
            # Siden husker adressen i en cookie, og så kan dagene hentes
            page = f"{VESTFOR}/Home/MinSide"
            await _ask(session, "GET", page, params={"address-selected-id": place}, text=True)
            last = today + timedelta(days=180)
            ask = {"start": today.isoformat(), "end": last.isoformat()}
            rows = parse_vestfor(
                await _ask(session, "GET", f"{VESTFOR}/Adresse/ToemmeDates", params=ask)
            )
        elif kind == "perfect":
            ask = {"addressID": place, "municipality": key}
            if first:  # tjenesten kender først adressen, når den er gemt dér
                more = {**ask, "caretakerCode": None, "isCaretaker": None}
                await _ask(
                    session, "POST", f"{PERFECT}/fetchAddressAndSaveToDb", json={"data": more}
                )
            data = await _ask(
                session, "POST", f"{PERFECT}/getAddressCollections", json={"data": ask}
            )
            rows = parse_perfect(data)
        else:
            url = f"https://{key}/address/{quote(place, safe='')}/collections"
            rows = parse_open(await _ask(session, "GET", url))
    except (AttributeError, IndexError, KeyError, TypeError) as err:
        raise WasteError("shape") from err
    return sorted({(d, " ".join(n.split())[:80]) for d, n in rows if d and d >= today and n})


def parse_aarhus(data: Any) -> list[tuple[date | None, str]]:
    return [(_day(r["date"]), str(f)) for r in data[0]["plannedLoads"] for f in r["fractions"]]


def parse_vestfor(data: Any) -> list[tuple[date | None, str]]:
    return [(_day(r["start"]), str(r["title"])) for r in data]


def parse_perfect(data: Any) -> list[tuple[date | None, str]]:
    return [
        (_day(r["date"]), str(f["fractionName"])) for r in data["result"] for f in r["fractions"]
    ]


def parse_open(data: Any) -> list[tuple[date | None, str]]:
    return [(_day(d), str(r["fraction"]["name"])) for r in data["collections"] for d in r["dates"]]


class _Kk(HTMLParser):
    """Teksten i hver <div class="calendar-waste-date">."""

    def __init__(self) -> None:
        super().__init__()
        self.found: list[list[str]] = []
        self.depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "div":
            return
        if self.depth:
            self.depth += 1
        elif "calendar-waste-date" in (dict(attrs).get("class") or "").split():
            self.depth = 1
            self.found.append([])

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.depth:
            self.found[-1] += [x.strip() for x in data.split("\n") if x.strip()]


def parse_kk(page: str, today: date) -> list[tuple[date | None, str]]:
    """ "Torsdag, 7. januar 2027" og derefter en linje for hver slags."""
    reader = _Kk()
    reader.feed(page)
    out: list[tuple[date | None, str]] = []
    for lines in reader.found:
        for i, line in enumerate(lines):
            when = re.search(r"(\d{1,2})\.?\s+([a-zæøå]+)(?:\s+(\d{4}))?", line.casefold())
            if when and when[2] in MONTHS.split():
                month = MONTHS.split().index(when[2]) + 1
                year = int(when[3] or today.year)
                if not when[3] and month < today.month:
                    year += 1
                try:
                    day = date(year, month, int(when[1]))
                except ValueError:
                    break
                out += [(day, name) for name in lines[i + 1 :]]
                break
    return out


# --- ens egen plan ----------------------------------------------------------------------------


def planned(plans: Iterable[Mapping[str, Any]], first: date, last: date) -> Days:
    """Hver anden torsdag og den slags. 0 uger er en enkelt dag, fx en flyttet tømning."""
    out: Days = []
    for plan in plans:
        day, weeks = date.fromisoformat(plan["start"]), plan["weeks"]
        if weeks and day < first:
            day += timedelta(weeks=weeks * -(-(first - day).days // (7 * weeks)))
        while first <= day <= last:
            out.append((day, plan["name"]))
            if not weeks:
                break
            day += timedelta(weeks=weeks)
    return sorted(out)
