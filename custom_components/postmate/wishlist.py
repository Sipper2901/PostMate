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

    async def invite(
        self,
        key: str,
        close: bool,
        preview: list[str],
        *,
        update: bool = False,
        details: dict | None = None,
        occasion: str = "",
    ) -> dict:
        async with self.lock:
            entries = await self.active()
            old = entries.pop(key, None)
            if close:
                await self.store.async_save(entries)
                self.entries = entries
                return {}
            wishes = self.mate.book.birthdays.get(key, {}).get("wishlist", [])
            profile = self.mate.book.birthdays.get(key, {})
            if (
                not wishes
                or wishes != preview
                or profile.get("details", {}) != (details or {})
                or profile.get("occasion", "") != occasion
            ):
                raise BookError("gone")
            if update and not old:
                raise BookError("gone")
            token = secrets.token_urlsafe(32)
            entries[key] = {
                "digest": digest(token),
                "until": time.time() + 30 * 86400,
                "details": details or {},
                "occasion": occasion,
                "items": wishes,
                "held": {},
            }
            if update and old:
                ids = {digest(w) for w in wishes}
                keep = {k: v for k, v in old["held"].items() if k in ids}
                entries[key].update(
                    digest=old["digest"],
                    until=old["until"],
                    held=keep,
                    version=secrets.token_hex(8),
                    bought=old.get("bought", []),
                )
            await self.store.async_save(entries)
            self.entries = entries
            if update:
                return {"updated": True}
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
                # Only wishes explicitly published by an administrator can reach guests.
                current = self.mate.book.birthdays.get(key, {}).get("wishlist", [])
                wishes = info["items"]
                if not current:
                    return 404, {}
                held = dict(info["held"])
                bought = set(info.get("bought", []))
                details = info.get("details", {})
                version = info.get("version", "")

                def owners(w: str, held=held) -> list[str]:
                    old = held.get(digest(w), [])
                    return [old] if isinstance(old, str) else list(old)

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
                    wish = wishes[pos]
                    if payload.get("version", "") != version or wish not in current:
                        return 409, {}
                    item = digest(wish)
                    owner = digest(receipt)
                    group = owners(wish)
                    ticket = digest(item + owner)
                    if action == "reserve" and owner not in group:
                        if len(group) >= details.get(wish, {}).get("shares", 1):
                            return 409, {}
                        group.append(owner)
                    elif owner not in group:
                        return 409, {}
                    elif action == "cancel":
                        group.remove(owner)
                        bought.discard(ticket)
                    elif action == "buy":
                        bought.add(ticket)
                    elif action == "unbuy":
                        bought.discard(ticket)
                    elif action != "reserve":
                        return 400, {}
                    held[item] = group
                    entries[key] = {**info, "held": held, "bought": sorted(bought)}
                    await self.store.async_save(entries)
                    self.entries = entries
                codes = payload.get("codes", {})
                rows = []
                for i, w in enumerate(wishes):
                    if w not in current:
                        continue
                    item = digest(w)
                    code = codes.get(item, codes.get(str(i))) if isinstance(codes, dict) else None
                    owner = digest(code) if isinstance(code, str) else ""
                    group = owners(w)
                    extra = details.get(w, {})
                    total = extra.get("shares", 1)
                    rows.append(
                        {
                            "text": w,
                            "taken": len(group) >= total,
                            "mine": owner in group,
                            "index": i,
                            "item": item,
                            "bought": digest(item + owner) in bought,
                            "available": max(0, total - len(group)),
                            **extra,
                        }
                    )
                return 200, {
                    "items": rows,
                    "version": version,
                    "occasion": info.get("occasion", ""),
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
let busy=false,codes={},version="";
const key="postmate.receipts."+token.slice(-16);
try{codes=JSON.parse(localStorage.getItem(key))||{}}catch{}
async function run(action="read",index,id){
 if(busy)return;
 busy=true;
 message.textContent="Henter…";
 try{
  if(action==="reserve"&&!codes[id]){
   codes[id]=Array.from(crypto.getRandomValues(new Uint8Array(20)))
    .map(x=>x.toString(16).padStart(2,"0")).join("");
   try{localStorage.setItem(key,JSON.stringify(codes))}
   catch{delete codes[id];message.textContent="Tillad lokal lagring og prøv igen.";return}
  }
  const reply=await fetch(location.pathname,{method:"POST",credentials:"omit",
   headers:{"Content-Type":"application/json"},
   body:JSON.stringify({token,action,index,version,codes,receipt:codes[id]})});
  if(!reply.ok){
   main.replaceChildren();
   message.textContent=reply.status===409?"Ønsket er ændret. Tryk Opdatér.":
    reply.status===404?"Linket er lukket eller udløbet.":"Prøv igen.";
   return;
  }
  const result=await reply.json();
  version=result.version;
  document.querySelector("h1").textContent=result.occasion||"Ønskeliste";
  main.replaceChildren();
  const next={};
  result.items.forEach((item,i)=>{
   const row=document.createElement("article"),btn=document.createElement("button");
   const id=item.item||String(i),idx=item.index??i;
   if(codes[id])next[id]=codes[id];
   else if(item.mine&&codes[idx])next[id]=codes[idx];
   const title=document.createElement("strong");
   title.textContent=(item.priority?"★ ":"")+item.text;
   row.append(title);
   if(item.price)row.append(document.createTextNode(item.price+" kr."));
   if(item.shares>1)row.append(document.createTextNode(item.available+" af "+item.shares+
    " andele ledige"+(item.price?" · "+(item.price/item.shares).toFixed(2)+" kr. pr. andel":"")));
   for(const [field,label] of [["url","Produkt ↗"],["image","Billede ↗"]]){
    if(!item[field]?.startsWith("https://"))continue;
    const link=document.createElement("a");
    link.textContent=label;link.href=item[field];
    link.target="_blank";link.rel="noopener noreferrer";
    row.append(link);
   }
   if(item.mine){
    const paid=document.createElement("button");
    paid.textContent=item.bought?"✓ Købt · fortryd":"Markér købt";
    paid.onclick=()=>run(item.bought?"unbuy":"buy",idx,id);
    row.append(paid);
   }
   btn.disabled=item.taken&&!item.mine;
   btn.textContent=item.mine?"Fortryd reservation":item.taken?"Reserveret":"Reservér";
   btn.onclick=()=>run(item.mine?"cancel":"reserve",idx,id);
   row.append(btn);main.append(row);
  });
  codes=next;
  try{localStorage.setItem(key,JSON.stringify(next))}catch{}
  message.textContent=action==="read"?"":action==="reserve"?"Reserveret":
    action==="cancel"?"Reservation fjernet":"Opdateret";
 }catch{message.textContent="Ingen forbindelse. Tryk Opdatér for at tjekke."}
 finally{busy=false}
}
refresh.onclick=()=>run();run();
</script></html>"""
