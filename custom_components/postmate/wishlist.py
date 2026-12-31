"""Time-limited, revocable guest reservations separate from birthdays and backups."""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import time
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .fields import BookError

PATH = "/api/postmate/wishlist"
HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Invitations:
    def __init__(self, mate: Any):
        self.mate = mate
        self.store = Store(mate.hass, 1, "postmate.wishlinks")
        self.lock = asyncio.Lock()
        self.entries: dict | None = None

    async def active(self) -> dict:
        if self.entries is None:
            self.entries = await self.store.async_load() or {}
        entries = self.entries
        return {
            k: v
            for k, v in entries.items()
            if v["until"] > time.time() and k in self.mate.book.birthdays
        }

    async def invite(self, key: str, close: bool, preview: list[str]) -> dict:
        async with self.lock:
            entries = await self.active()
            entries.pop(key, None)
            if close:
                await self.store.async_save(entries)
                self.entries = entries
                return {}
            wishes = self.mate.book.birthdays.get(key, {}).get("wishlist", [])
            if not wishes or wishes != preview:
                raise BookError("gone")
            token = secrets.token_urlsafe(32)
            entries[key] = {
                "digest": digest(token),
                "until": time.time() + 30 * 86400,
                "items": wishes,
                "held": {},
            }
            await self.store.async_save(entries)
            self.entries = entries
            try:
                base = get_url(
                    self.mate.hass, allow_internal=False, allow_cloud=True, require_ssl=True
                )
            except NoURLAvailableError:
                base = ""
            return {"path": PATH + "#" + token, "external": base}

    async def visit(self, payload: dict) -> tuple[int, dict]:
        token = payload.get("token")
        if not isinstance(token, str) or len(token) != 43:
            return 404, {}
        async with self.lock:
            entries = await self.active()
            for key, info in entries.items():
                if not secrets.compare_digest(info["digest"], digest(token)):
                    continue
                wishes = self.mate.book.birthdays.get(key, {}).get("wishlist", [])
                if not wishes or wishes != info["items"]:
                    return 404, {}
                held = dict(info["held"])
                action = payload.get("action", "read")
                if action != "read":
                    pos = payload.get("index")
                    receipt = payload.get("receipt")
                    if (
                        type(pos) is not int
                        or not 0 <= pos < len(wishes)
                        or not isinstance(receipt, str)
                        or not 32 <= len(receipt) <= 80
                    ):
                        return 400, {}
                    item = digest(wishes[pos])
                    owner = digest(receipt)
                    if action == "reserve" and held.get(item, owner) == owner:
                        held[item] = owner
                    elif action == "cancel" and held.get(item) == owner:
                        del held[item]
                    else:
                        return 409, {}
                    entries[key] = {**info, "held": held}
                    await self.store.async_save(entries)
                    self.entries = entries
                codes = payload.get("codes", {})
                return 200, {
                    "items": [
                        {
                            "text": w,
                            "taken": digest(w) in held,
                            "mine": isinstance(codes, dict)
                            and isinstance(codes.get(str(i)), str)
                            and held.get(digest(w)) == digest(codes[str(i)]),
                        }
                        for i, w in enumerate(wishes)
                    ]
                }
        return 404, {}


class WishlistView(HomeAssistantView):
    url = PATH
    name = "api:postmate:wishlist"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        nonce = secrets.token_urlsafe(18)
        policy = (
            f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; "
            "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        )
        return web.Response(
            text=PAGE.replace("NONCE", nonce),
            content_type="text/html",
            headers={**HEADERS, "Content-Security-Policy": policy},
        )

    async def post(self, request: web.Request) -> web.Response:
        mate = request.app[KEY_HASS].data.get(DOMAIN, {}).get("mate")
        if (
            not mate
            or request.content_type != "application/json"
            or not 0 < (request.content_length or 0) <= 8192
            or request.headers.get("Content-Encoding")
        ):
            return web.json_response({}, status=400, headers=HEADERS)
        try:
            data = json.loads((await request.read()).decode())
            if not isinstance(data, dict):
                raise ValueError
            status, reply = await mate.invitations.visit(data)
        except (ValueError, RecursionError):
            status, reply = 400, {}
        return web.json_response(reply, status=status, headers=HEADERS)


PAGE = """<!doctype html><html lang="da"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PostMate · Ønskeliste</title>
<style>
body{font:1rem/1.5 system-ui;background:#f8f5ee;color:#153a34;margin:6vh auto;padding:18px;
max-width:38rem}article{display:flex;align-items:center;justify-content:space-between;
flex-wrap:wrap;gap:12px;padding:18px;background:white;border-radius:20px;margin:12px 0;
overflow-wrap:anywhere}button{background:#175849;border:0;color:white;border-radius:24px;
font:inherit;padding:12px 20px;cursor:pointer}button:disabled{background:#576260}
small{font-weight:bold;letter-spacing:.14em}
</style><small>POSTMATE</small><h1>Ønskeliste</h1>
<p>Reservér uden navn. Du kan fortryde i samme browser, så længe du beholder browserdata.</p>
<p role="status"></p><main></main><button id="refresh">Opdatér</button>
<script nonce="NONCE">
const token=location.hash.slice(1),main=document.querySelector("main"),
message=document.querySelector("p[role]"),refresh=document.querySelector("#refresh");
let busy=false,codes={};
const key="postmate.receipts."+token.slice(-16);
try{codes=JSON.parse(localStorage.getItem(key))||{}}catch{}
async function run(action="read",index){
 if(busy)return;
 busy=true;
 message.textContent="Henter…";
 try{
  if(action==="reserve"&&!codes[index]){
   codes[index]=Array.from(crypto.getRandomValues(new Uint8Array(20)))
    .map(x=>x.toString(16).padStart(2,"0")).join("");
   try{localStorage.setItem(key,JSON.stringify(codes))}
   catch{delete codes[index];message.textContent="Tillad lokal lagring og prøv igen.";return}
  }
  const reply=await fetch(location.pathname,{method:"POST",credentials:"omit",
   headers:{"Content-Type":"application/json"},
   body:JSON.stringify({token,action,index,codes,receipt:codes[index]})});
  if(!reply.ok){
   main.replaceChildren();
   message.textContent=reply.status===409?"Ønsket er ændret. Tryk Opdatér.":
    reply.status===404?"Linket er lukket eller udløbet.":"Prøv igen.";
   return;
  }
  const result=await reply.json();
  main.replaceChildren();
  result.items.forEach((item,i)=>{
   const row=document.createElement("article"),btn=document.createElement("button");
   row.textContent=item.text;
   btn.disabled=item.taken&&!item.mine;
   btn.textContent=item.mine?"Fortryd reservation":item.taken?"Reserveret":"Reservér";
   btn.onclick=()=>run(item.mine?"cancel":"reserve",i);
   row.append(btn);main.append(row);
  });
  message.textContent=action==="read"?"":action==="reserve"?"Reserveret":"Reservation fjernet";
 }catch{message.textContent="Ingen forbindelse. Tryk Opdatér for at tjekke."}
 finally{busy=false}
}
refresh.onclick=()=>run();run();
</script></html>"""
