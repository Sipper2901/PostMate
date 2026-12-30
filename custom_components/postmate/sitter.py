"""Barnepigesiden: det, den, der passer børnene, skal vide, på et link, der udløber af sig selv.

Siden har ingen kode i sig og kender ikke resten af PostMate. Det eneste, den kan ændre, er
fluebenet ved aftenens opgaver. Linket har en lang, tilfældig nøgle, og et nyt link gør det gamle
ugyldigt."""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import re
import secrets
from collections.abc import Mapping
from datetime import datetime, timedelta
from html import escape
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .fields import BookError, clock, text, whole

URL = "/api/postmate/sitter"
MAX_NUMBERS, MAX_KIDS, MAX_HOURS = 10, 8, 168
KEEP = re.compile(r"[^\d+]")  # det, en telefon kan ringe op til
HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"
    ),
}
WORDS = {
    "title": ("Når I passer børnene", "While you look after the kids"),
    "numbers": ("Vigtige numre", "Important numbers"),
    "address": ("Adressen her", "The address here"),
    "kids": ("Børnene", "The kids"),
    "bed": ("Sengetid", "Bedtime"),
    "allergy": ("Allergi", "Allergies"),
    "dinner": ("Aftensmad", "Dinner"),
    "jobs": ("I aften", "This evening"),
    "did": ("Lavet {time}", "Done at {time}"),
    "tick": ("Marker som lavet", "Mark as done"),
    "untick": ("Fjern markeringen", "Remove the mark"),
    "info": ("Godt at vide", "Good to know"),
    "until": ("Siden kan ses til {when}.", "This page can be seen until {when}."),
    "over": ("Linket virker ikke længere", "The link no longer works"),
    "ask": ("Bed om et nyt.", "Ask for a new one."),
}
STYLE = """*{box-sizing:border-box;margin:0}
body{background:#f6f1e7;color:#2b2622;font:18px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,
sans-serif;padding:max(18px,env(safe-area-inset-top)) 16px calc(32px + env(safe-area-inset-bottom))}
main{max-width:640px;margin:0 auto;display:grid;gap:14px}
h1{font-size:26px;line-height:1.2}h2{font-size:18px;margin-bottom:8px}
section{background:#fff;border-radius:16px;padding:16px;overflow-wrap:anywhere}
.call{display:flex;justify-content:space-between;gap:12px;min-height:48px;align-items:center;
padding:8px 14px;margin-top:8px;border-radius:12px;background:#1f6b45;color:#fff;
text-decoration:none;font-weight:650}
.call:focus-visible{outline:3px solid #2b2622;outline-offset:2px}
.kid+.kid{border-top:1px solid #ddd3c2;margin-top:12px;padding-top:12px}
.alert{background:#ffe1dc;color:#7a1508;border-radius:10px;padding:8px 12px;margin-top:6px;
font-weight:650}
.job{display:flex;gap:12px;align-items:center;width:100%;min-height:48px;padding:8px 4px;border:0;
background:none;color:inherit;font:inherit;text-align:left;cursor:pointer}
.job i{flex:none;width:28px;height:28px;border:2px solid #1f6b45;border-radius:8px;color:#fff;
font-style:normal;text-align:center;line-height:24px}.job.on i{background:#1f6b45}
.job:focus-visible{outline:3px solid #2b2622;border-radius:8px}
.text{white-space:pre-line}small{color:#6a5f54}
@media (prefers-color-scheme:dark){body{background:#1b1815;color:#f3ece0}section{background:#2a2622}
.kid+.kid{border-color:#4a433b}small{color:#bdb1a1}.alert{background:#5b1a10;color:#ffe1dc}
.call:focus-visible,.job:focus-visible{outline-color:#f3ece0}.job i{border-color:#4fae7d}}"""


def lines(value: Any, size: int) -> str:
    """Tekst med linjer, uden tomme i enderne."""
    return str(value or "").replace("\r\n", "\n").strip()[:size].strip()


def job_rows(jobs: str) -> dict[str, str]:
    """{nøgle: opgave}. Nøglen følger teksten, så et flueben ikke flytter sig, når listen rettes."""
    rows = [x.strip() for x in jobs.splitlines() if x.strip()]
    return {hashlib.sha256(x.encode()).hexdigest()[:12]: x for x in rows}


def _rows(value: Any) -> list[Mapping[str, Any]]:
    return [x for x in value if isinstance(x, Mapping)] if isinstance(value, list) else []


class Sitter:
    """Den del af bogen, der handler om at få børnene passet."""

    settings: dict[str, Any]

    def open_sitter(self, data: Mapping[str, Any]) -> None:
        # {address, numbers: [{name, number}], kids: [{name, bed, allergy, note}], jobs, info}
        self.sitter: dict[str, Any] = data.get("sitter") or {}
        # Linket, mens det virker: {token, until (UTC), done: {opgavens nøgle: klokken}}
        self.sitter_link: dict[str, Any] = data.get("sitter_link") or {}

    def _grown(self, by: str) -> None:
        if by and by in self.settings["kids"]:
            raise BookError("adult")

    def save_sitter(self, raw: Mapping[str, Any], by: str = "") -> None:
        self._grown(by)
        numbers = [
            {"name": text(r.get("name"), 60), "number": text(r.get("number"), 30)}
            for r in _rows(raw.get("numbers"))
        ]
        kids = [
            {
                "name": text(r.get("name"), 60),
                "bed": clock(r.get("bed")),
                "allergy": text(r.get("allergy"), 200),
                "note": lines(r.get("note"), 500),
            }
            for r in _rows(raw.get("kids"))
        ]
        numbers = [r for r in numbers if r["name"] or r["number"]]
        kids = [r for r in kids if r["name"] or r["bed"] or r["allergy"] or r["note"]]
        if len(numbers) > MAX_NUMBERS or len(kids) > MAX_KIDS:
            raise BookError("full")
        if any(not KEEP.sub("", r["number"]) for r in numbers):
            raise BookError("phone")
        if any(r["bed"] == "now" for r in kids):
            raise BookError("time")
        new = {
            "address": text(raw.get("address"), 200),
            "numbers": numbers,
            "kids": kids,
            "jobs": lines(raw.get("jobs"), 1500),
            "info": lines(raw.get("info"), 3000),
        }
        self.sitter = new if any(new.values()) else {}

    def share_sitter(self, hours: Any, now: datetime, by: str = "") -> None:
        """Et nyt link. Nul timer lukker siden."""
        self._grown(by)
        if not (time := whole(hours, 0, MAX_HOURS)):
            self.sitter_link = {}
            return
        if not self.sitter:
            raise BookError("sitter")
        until = (now + timedelta(hours=time)).isoformat(timespec="seconds")
        self.sitter_link = {"token": secrets.token_urlsafe(18), "until": until, "done": {}}

    def tick_job(self, job: str, on: bool, now: datetime) -> None:
        """Barnepigen har lavet en af aftenens opgaver."""
        if job not in job_rows(self.sitter["jobs"]):
            raise BookError("gone")
        done = self.sitter_link.setdefault("done", {})
        if on:
            done.setdefault(job, f"{now:%H:%M}")
        else:
            done.pop(job, None)

    def sitter_open(self, now: datetime) -> bool:
        link = self.sitter_link
        return bool(self.sitter and link and datetime.fromisoformat(link["until"]) > now)

    def restore_sitter(self, raw: Sitter) -> None:
        """Et gammelt link bliver ikke åbnet igen."""
        if raw.sitter:
            self.save_sitter(raw.sitter)

    def add_sitter(self, other: Sitter) -> None:
        if not self.sitter:
            self.sitter = other.sitter


def links(hass: HomeAssistant, token: str) -> list[dict[str, str]]:
    """Hjemme og ude. Er adresserne ens, er der kun én."""
    found: list[dict[str, str]] = []
    for kind in ("external", "internal"):
        out = kind == "external"
        try:
            base = get_url(hass, allow_internal=not out, allow_external=out, allow_cloud=out)
        except NoURLAvailableError:
            continue
        url = f"{base}{URL}/{token}"
        if url not in [x["url"] for x in found]:
            found.append({"kind": kind, "url": url})
    return found


def _html(title: str, body: str, lang: int) -> str:
    return (
        f'<!doctype html><html lang="{("da", "en")[lang]}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
        f'<meta name="robots" content="noindex"><title>{escape(title)}</title>'
        f"<style>{STYLE}</style></head><body><main><h1>{escape(title)}</h1>{body}</main></body>"
        "</html>"
    )


def page(
    sitter: Mapping[str, Any], until: str, lang: int, done: Mapping[str, str], dinner: str = ""
) -> str:
    """Hele siden. Alt, nogen har skrevet, bliver gjort sikkert til HTML."""

    def say(key: str) -> str:
        return WORDS[key][lang]

    def box(key: str, body: str) -> str:
        return f"<section><h2>{say(key)}</h2>{body}</section>" if body else ""

    calls = "".join(
        f'<a class="call" href="tel:{KEEP.sub("", r["number"])}"><span>'
        f"{escape(r['name'] or r['number'])}</span><span>📞 {escape(r['number'])}</span></a>"
        for r in sitter["numbers"]
    )
    kids = "".join(
        f'<div class="kid"><b>{escape(r["name"])}</b>'
        + (f" · {say('bed')} {r['bed']}" if r["bed"] else "")
        + (
            f'<p class="alert">⚠️ {say("allergy")}: {escape(r["allergy"])}</p>'
            if r["allergy"]
            else ""
        )
        + (f'<p class="text">{escape(r["note"])}</p>' if r["note"] else "")
        + "</div>"
        for r in sitter["kids"]
    )
    jobs = "".join(
        ('<button class="job on" name="undo"' if key in done else '<button class="job" name="job"')
        + f' value="{key}" title="{say("untick" if key in done else "tick")}">'
        f'<i aria-hidden="true">{"✓" if key in done else ""}</i><span>{escape(x)}'
        + (f"<br><small>{say('did').format(time=done[key])}</small>" if key in done else "")
        + "</span></button>"
        for key, x in job_rows(sitter["jobs"]).items()
    )
    body = (
        box("numbers", calls)
        + box("address", f"<p>{escape(sitter['address'])}</p>" if sitter["address"] else "")
        + box("kids", kids)
        + box("dinner", f"<p>🍽️ {escape(dinner)}</p>" if dinner else "")
        + box("jobs", f'<form method="post">{jobs}</form>' if jobs else "")
        + box("info", f'<p class="text">{escape(sitter["info"])}</p>' if sitter["info"] else "")
        + f"<small>{escape(say('until').format(when=until))}</small>"
    )
    return _html(say("title"), body, lang)


class SitterView(HomeAssistantView):
    """Siden bag linket."""

    url = URL + "/{token}"
    name = "api:postmate:sitter"
    requires_auth = False

    def _mate(self, request: web.Request, token: str) -> Any:
        """PostMate, hvis nøglen passer, og linket ikke er udløbet."""
        mate = request.app[KEY_HASS].data.get(DOMAIN, {}).get("mate")
        if mate is None or not mate.book.sitter_open(dt_util.utcnow()):
            return None
        good = hmac.compare_digest(mate.book.sitter_link["token"].encode(), token.encode())
        return mate if good else None

    async def get(self, request: web.Request, token: str) -> web.Response:
        if (mate := self._mate(request, token)) is None:
            some = request.app[KEY_HASS].data.get(DOMAIN, {}).get("mate")
            lang = 0 if not some or some.danish else 1
            body = f"<p>{WORDS['ask'][lang]}</p>"
            html, status = _html(WORDS["over"][lang], body, lang), 404
        else:
            link = mate.book.sitter_link
            until = datetime.fromisoformat(link["until"]).astimezone(mate.zone)
            when, done = mate.when(f"{until:%Y-%m-%dT%H:%M}"), link.get("done", {})
            html = page(mate.book.sitter, when, 0 if mate.danish else 1, done, mate.dish())
            status = 200
        return web.Response(text=html, status=status, content_type="text/html", headers=HEADERS)

    async def post(self, request: web.Request, token: str) -> web.Response:
        """Et flueben. Bagefter bliver siden hentet igen, så et nyt kig ikke sender det to gange."""
        if (mate := self._mate(request, token)) is None:
            return await self.get(request, token)
        if (request.content_length or 0) <= 1000:
            form = await request.post()
            job = str(form.get("job") or form.get("undo") or "")
            with contextlib.suppress(BookError):  # opgaven er lige rettet derhjemme
                await mate.tick_job(job, "job" in form)
        raise web.HTTPSeeOther(f"{URL}/{token}", headers=HEADERS)
