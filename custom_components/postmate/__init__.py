"""PostMate: pakker, affald og aftaler på én skærm i entréen."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.components.http.const import KEY_HASS_USER
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from . import hub, mates
from .book import Book, BookError
from .const import BACKUP, DOMAIN, PANEL_URL, SIGNAL, STATIC_URL
from .coordinator import PostMate, PostMateEntry
from .fields import NOW
from .game import MAX_POINTS, MAX_XP
from .message import read
from .sitter import SitterView
from .trophies import GROUPS, TROPHIES
from .wishlist import WishlistView

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = ["sensor", "todo"]
FRONTEND = Path(__file__).parent / "frontend"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Det, der kun må registreres én gang: filer, kommandoer og handlinger."""
    version = (await async_get_integration(hass, DOMAIN)).version
    # Versionen står i stien, så browseren henter alle filer igen efter en opdatering
    url = f"{STATIC_URL}/{version}"
    await hass.http.async_register_static_paths([StaticPathConfig(url, str(FRONTEND), True)])
    hass.data[DOMAIN] = {"url": f"{url}/postmate.js"}
    for command in (ws_subscribe, ws_do):
        websocket_api.async_register_command(hass, command)
    hass.http.register_view(BackupView())
    hass.http.register_view(PhotosView())
    hass.http.register_view(PhotoView())
    hass.http.register_view(SitterView())
    hass.http.register_view(WishlistView())
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PostMateEntry) -> bool:
    mate = entry.runtime_data = PostMate(hass, entry)
    await mate.load()
    await hub.attach(hass, entry)
    url = hass.data[DOMAIN]["url"]
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="postmate-panel",
        sidebar_title="PostMate",
        sidebar_icon="mdi:mailbox-up-outline",
        module_url=url,
        embed_iframe=False,
        require_admin=False,
    )
    entry.async_on_unload(lambda: frontend.async_remove_panel(hass, PANEL_URL))
    frontend.add_extra_js_url(hass, url)  # kortet til dashboards
    entry.async_on_unload(lambda: frontend.remove_extra_js_url(hass, url))
    hass.data[DOMAIN]["mate"] = mate
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    mate.join()
    mate.tell()  # skærme, der allerede er åbne, får alt nu
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PostMateEntry) -> bool:
    """Pakker, noter og indstillinger bliver liggende, så de er der igen ved en ny installation."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    hass.data[DOMAIN].pop("mate", None)
    return True


def _mate(hass: HomeAssistant) -> PostMate | None:
    return hass.data.get(DOMAIN, {}).get("mate")


# ---- skærmen ----


@websocket_api.websocket_command({vol.Required("type"): "postmate/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send alt nu, og hver gang noget ændres."""

    @callback
    def send() -> None:
        if mate := _mate(hass):
            user = connection.user
            seen = mate.seen_by(mate.public(), mate.person(user.id))
            data = {**seen, "admin": mate.boss(user), "pays": mate.pays(user)}
            connection.send_message(websocket_api.event_message(msg["id"], data))

    mates.watch(connection, msg["id"], async_dispatcher_connect(hass, SIGNAL, send))
    connection.send_result(msg["id"])
    send()


type Action = Callable[[PostMate, dict[str, Any]], Awaitable[Any]]


async def _parcel(mate: PostMate, data: dict[str, Any]) -> Any:
    return await mate.add_parcel(data["parcel"], str(data.get("follow") or ""))


async def _got_parcel(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.got_parcel(data["id"], mate.today)
    mate.book.can_return({"id": data["id"], **mate.book.parcel(data["id"])}, mate.today)
    await mate.changed()


async def _remove_parcel(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_parcel(data["id"])
    await mate.changed()


async def _note(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.add_note(data, data["by"])


async def _answer(mate: PostMate, data: dict[str, Any]) -> None:
    note = mate.book.notes.get(data["id"])
    who = data.get("who") or data["by"]
    if note and note["vote"] and data["by"]:
        who = data["by"]  # man stemmer kun for sig selv
    await mate.answer(data["id"], who, data["text"])


async def _end_vote(mate: PostMate, data: dict[str, Any]) -> None:
    asked = mate.book.vote(data["id"])["by"]
    if asked and data["by"] not in ("", asked) and not data["pays"]:
        raise BookError("vote_owner")
    await mate.end_vote(data["id"])


async def _ask_again(mate: PostMate, data: dict[str, Any]) -> None:
    mate.ask(data["id"])


async def _remove_note(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_note(data["id"])
    await mate.changed()


def _unpaid(task: Mapping[str, Any]) -> dict[str, Any]:
    """Opgaven uden point, så den får dem, den havde, eller dem, en ny opgave plejer at give."""
    return {k: v for k, v in task.items() if k not in ("stars", "xp", "own")}


async def _task(mate: PostMate, data: dict[str, Any]) -> Any:
    task = data["task"] if data["pays"] else _unpaid(data["task"])
    return {"ids": await mate.save_task(task, data["by"])}


async def _move_task(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.move_task(data["id"], data["status"], data["by"], data.get("photo"))


async def _undo_task(mate: PostMate, data: dict[str, Any]) -> None:
    mate.late(data["id"], data["by"])
    mate.book.undo_task(data["id"])
    await mate.changed()


async def _take_task(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.take_task(data["id"], data["by"])
    await mate.changed()


async def _task_word(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.add_word(data["id"], data["text"], data["by"])


async def _remove_task(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_task(data["id"])
    await mate.changed()


async def _star(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.approve(data["id"], bool(data["ok"]), data["by"])


async def _photo(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.show(data["id"], data["photo"], data["by"])


async def _machines(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"found": mate.find_machines()}


async def _machine(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_machine(data["machine"], data["by"])
    await mate.changed()
    return {"id": key}


async def _remove_machine(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_machine(data["id"], data["by"])
    await mate.changed()


async def _pay(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.pay(data["who"], data["stars"], data.get("text"), data["by"], mate.today)
    await mate.changed()


async def _give(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.give(data, data["by"])


async def _buy(mate: PostMate, data: dict[str, Any]) -> Any:
    return await mate.buy(data["id"], data["who"], data["by"], data.get("to"), data.get("at"))


async def _givers(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.set_givers(data["id"], data["to"], data["by"], data.get("at"))


async def _serve(mate: PostMate, data: dict[str, Any]) -> None:
    if not data["ok"] and not data["pays"]:
        raise BookError("admin")
    await mate.serve(data["id"], bool(data["ok"]), data["by"])


async def _item(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"id": await mate.save_item(data["item"], data["by"])}


async def _pot(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_pot(data["pot"], data["by"], mate.today)
    await mate.changed()
    return {"id": key}


async def _put(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"full": await mate.put(data["id"], data["who"], data["points"], data["by"])}


async def _remove_pot(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_pot(data["id"], data["by"], mate.today)
    await mate.changed()


async def _wish(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.wish(data["wish"], data["by"])


async def _remove_wish(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_wish(data["id"], data["by"])
    await mate.changed()


async def _pack(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_pack(data["pack"], data["by"])
    await mate.changed()
    return {"id": key}


async def _use_pack(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"ids": await mate.use_pack(data["id"], data, data["by"])}


async def _remove_pack(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_pack(data["id"], data["by"])
    await mate.changed()


async def _remove_item(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_item(data["id"], data["by"])
    await mate.changed()


async def _goods(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"gone": mate.gone_goods(data["by"])}


async def _restore_goods(mate: PostMate, data: dict[str, Any]) -> Any:
    """Uden ids er det alle, der er slettet."""
    ids = data.get("ids")
    if ids is not None and not isinstance(ids, list):
        raise BookError("invalid")
    count = mate.book.restore_goods(ids, data["by"], 0 if mate.danish else 1)
    await mate.changed()
    return {"count": count}


async def _clear_goods(mate: PostMate, data: dict[str, Any]) -> Any:
    count = mate.book.clear_goods(data["by"])
    await mate.changed()
    return {"count": count}


async def _next_dare(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.next_dare(data["by"])
    await mate.changed()


async def _trophies(mate: PostMate, data: dict[str, Any]) -> Any:
    """Alle trofæer med navn på dansk og engelsk. De ændrer sig ikke, så de hentes én gang."""
    return {"trophies": [{"id": k, **t} for k, t in TROPHIES.items()], "groups": GROUPS}


async def _keep(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.keep(data["id"])
    await mate.changed()


async def _move_return(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.move_return(data["id"], data["last"])
    await mate.changed()


async def _share_wishes(mate: PostMate, data: dict[str, Any]) -> Any:
    return await mate.invitations.invite(
        data["id"],
        data.get("close") is True,
        data.get("items", []),
        update=data.get("update") is True,
        details=data.get("details", {}),
        occasion=data.get("occasion", ""),
    )


async def _birthday(mate: PostMate, data: dict[str, Any]) -> Any:
    raw = data["birthday"]
    old = mate.book.birthdays.get(raw.get("id"), {})
    key = mate.book.save_birthday(raw)
    new = mate.book.birthdays[key]
    if old and (not new["wishlist"] or any(old.get(k) != new[k] for k in ("name", "day", "year"))):
        await mate.invitations.invite(key, True, [])
    await mate.changed()
    return {"id": key}


async def _remove_birthday(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_birthday(data["id"])
    await mate.invitations.invite(data["id"], True, [])
    await mate.changed()


async def _lesson(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_lesson(data["lesson"])
    await mate.changed()
    return {"id": key}


async def _remove_lesson(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_lesson(data["id"])
    await mate.changed()


async def _pack_bag(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.pack_bag(data["who"], data["day"], mate.today, bool(data.get("on", True)))
    await mate.changed()


async def _school_off(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.set_settings({"school_off": data["last"]})
    await mate.changed()


async def _ride(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_ride(data["ride"])
    await mate.changed()
    return {"id": key}


async def _remove_ride(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_ride(data["id"])
    await mate.changed()


async def _swap_ride(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.swap_ride(data["id"], data["day"], data["who"], data["by"])


async def _pill(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_pill(data["pill"], data["by"], mate.local)
    await mate.changed()
    return {"id": key}


async def _take_pill(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.take_pill(data["id"], data["dose"], bool(data.get("on", True)), data["by"])


async def _remove_pill(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_pill(data["id"], data["by"])
    await mate.changed()


async def _list(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"id": await mate.save_list(data["list"], data["by"])}


async def _solve_list(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"day": await mate.solve_list(data["id"], bool(data.get("on", True)))}


async def _remove_list(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_list(data["id"])
    await mate.changed()


async def _add_points(mate: PostMate, data: dict[str, Any]) -> Any:
    count = mate.book.add_points(data["id"], data["text"])
    await mate.changed()
    return {"count": count}


async def _tick_point(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.tick_point(data["id"], data["thing"], bool(data.get("on", True)))
    await mate.changed()


async def _remove_point(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_point(data["id"], data["thing"])
    await mate.changed()


async def _case(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_case(data["case"], 0 if mate.danish else 1)
    await mate.changed()
    return {"id": key}


async def _gift_idea(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_gift(data["gift"], data["by"], mate.people)
    await mate.changed()
    return {"id": key}


async def _got_gift(mate: PostMate, data: dict[str, Any]) -> None:
    on = bool(data.get("on", True))
    mate.book.got_gift(data["id"], on, data["by"], mate.people, mate.today)
    await mate.changed()


async def _remove_gift(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_gift(data["id"], data["by"], mate.people)
    await mate.changed()


async def _sick(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.start_sick(data["who"], data["by"], mate.local)
    await mate.changed()
    return {"id": key}


async def _sick_note(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.note_sick(data["id"], data["note"], data["by"], mate.local)
    await mate.changed()
    return {"id": key}


async def _remove_sick_note(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_sick_row(data["id"], data["note"], data["by"])
    await mate.changed()


async def _well(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.well(data["id"], bool(data.get("on", True)), data["by"], mate.local)
    await mate.changed()


async def _remove_sick(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_sick(data["id"], data["by"])
    await mate.changed()


async def _pet(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_pet(data["pet"], mate.local)
    await mate.changed()
    return {"id": key}


async def _remove_pet(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_pet(data["id"])
    await mate.changed()


async def _feed(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.feed(data["id"], data["meal"], bool(data.get("on", True)), data["by"])


async def _care(mate: PostMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_care(data["id"], data["care"])
    await mate.changed()
    return {"id": key}


async def _cared(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.cared(data["id"], data["care"], mate.today)
    await mate.changed()


async def _remove_care(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_care(data["id"], data["care"])
    await mate.changed()


async def _sitter(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.save_sitter(data["sitter"], data["by"])
    await mate.changed()


async def _sitter_link(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.share_sitter(data["hours"], mate.now, data["by"])
    await mate.changed()


async def _remove_case(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_case(data["id"])
    await mate.changed()


async def _reset_case(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.reset_case(data["id"])
    await mate.changed()


async def _add_things(mate: PostMate, data: dict[str, Any]) -> Any:
    count = mate.book.add_things(data["id"], data["text"], data.get("who"))
    await mate.changed()
    return {"count": count}


async def _tick_thing(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.tick_thing(data["id"], data["thing"], bool(data.get("on", True)))
    await mate.changed()


async def _remove_thing(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.remove_thing(data["id"], data["thing"])
    await mate.changed()


async def _gift(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"new": bool(await mate.buy_gift(data["id"], data["by"]))}


async def _out(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.put_out(data["day"], bool(data.get("out", True)))
    await mate.changed()


async def _place(mate: PostMate, data: dict[str, Any]) -> None:
    mate.book.place(data["id"], mate.today)
    await mate.changed()


async def _guests(mate: PostMate, data: dict[str, Any]) -> None:
    if not await mate.guests():
        raise BookError("guests")


async def _dinner(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.set_dinner(data, data["by"])


async def _settings(mate: PostMate, data: dict[str, Any]) -> None:
    await mate.save_settings(data["settings"], data["by"], data["owner"])


async def _import(mate: PostMate, data: dict[str, Any]) -> None:
    if data["how"] not in ("add", "replace"):
        raise BookError("invalid")
    await mate.use_import(data["how"] == "replace")


async def _suggest(mate: PostMate, data: dict[str, Any]) -> Any:
    return mate.suggest()


async def _address(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"found": await mate.find_address(data)}


async def _read(mate: PostMate, data: dict[str, Any]) -> Any:
    return read(str(data["text"])[:5000])


async def _trackers(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"trackers": mate.trackers()}


async def _test(mate: PostMate, data: dict[str, Any]) -> Any:
    return {"sent": await mate.test()}


# Det, der flytter point, kan kun fortrydes kort, og kun hvis alt kan lægges tilbage
REGRET = {"move_task", "star", "pay", "give", "buy", "serve", "put", "remove_pot", "solve_list"}
MINUTES = 2
ACTIONS: dict[str, Action] = {
    "parcel": _parcel,
    "got_parcel": _got_parcel,
    "remove_parcel": _remove_parcel,
    "note": _note,
    "answer": _answer,
    "ask_again": _ask_again,
    "end_vote": _end_vote,
    "remove_note": _remove_note,
    "task": _task,
    "move_task": _move_task,
    "undo_task": _undo_task,
    "take_task": _take_task,
    "task_word": _task_word,
    "remove_task": _remove_task,
    "star": _star,
    "photo": _photo,
    "machines": _machines,
    "machine": _machine,
    "remove_machine": _remove_machine,
    "pay": _pay,
    "give": _give,
    "buy": _buy,
    "givers": _givers,
    "serve": _serve,
    "item": _item,
    "remove_item": _remove_item,
    "goods": _goods,
    "restore_goods": _restore_goods,
    "clear_goods": _clear_goods,
    "pot": _pot,
    "put": _put,
    "remove_pot": _remove_pot,
    "wish": _wish,
    "remove_wish": _remove_wish,
    "pack": _pack,
    "use_pack": _use_pack,
    "remove_pack": _remove_pack,
    "next_dare": _next_dare,
    "trophies": _trophies,
    "keep": _keep,
    "move_return": _move_return,
    "birthday": _birthday,
    "share_wishes": _share_wishes,
    "remove_birthday": _remove_birthday,
    "lesson": _lesson,
    "remove_lesson": _remove_lesson,
    "pack_bag": _pack_bag,
    "school_off": _school_off,
    "ride": _ride,
    "remove_ride": _remove_ride,
    "swap_ride": _swap_ride,
    "pill": _pill,
    "take_pill": _take_pill,
    "remove_pill": _remove_pill,
    "list": _list,
    "solve_list": _solve_list,
    "remove_list": _remove_list,
    "add_points": _add_points,
    "tick_point": _tick_point,
    "remove_point": _remove_point,
    "case": _case,
    "gift_idea": _gift_idea,
    "got_gift": _got_gift,
    "remove_gift": _remove_gift,
    "sick": _sick,
    "sick_note": _sick_note,
    "remove_sick_note": _remove_sick_note,
    "well": _well,
    "remove_sick": _remove_sick,
    "pet": _pet,
    "remove_pet": _remove_pet,
    "feed": _feed,
    "care": _care,
    "cared": _cared,
    "remove_care": _remove_care,
    "sitter": _sitter,
    "sitter_link": _sitter_link,
    "remove_case": _remove_case,
    "reset_case": _reset_case,
    "add_things": _add_things,
    "tick_thing": _tick_thing,
    "remove_thing": _remove_thing,
    "gift": _gift,
    "out": _out,
    "place": _place,
    "guests": _guests,
    "dinner": _dinner,
    "settings": _settings,
    "import": _import,
    "suggest": _suggest,
    "address": _address,
    "read": _read,
    "trackers": _trackers,
    "test": _test,
}
ADMIN = ("share_wishes", "settings", "import", "suggest", "address", "test")
# Kræver også en administrator, når de alene bestemmer point og priser
PAYS = ("pay", "give", "item", "remove_item", "pack", "remove_pack", "machine", "remove_machine",
        "goods", "restore_goods", "clear_goods", "next_dare")  # fmt: skip


@websocket_api.websocket_command(
    {
        vol.Required("type"): "postmate/do",
        vol.Required("action"): vol.In(list(ACTIONS)),
        vol.Optional("data", default={}): dict,
    }
)
@websocket_api.async_response
async def ws_do(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (mate := _mate(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "PostMate is not set up")
        return
    user = connection.user
    pays = mate.pays(user)
    if (msg["action"] in ADMIN and not mate.boss(user)) or (msg["action"] in PAYS and not pays):
        connection.send_error(msg["id"], "admin", "Only administrators can change this")
        return
    try:
        mine = {"by": mate.person(user.id), "pays": pays, "owner": user.is_owner}
        work = ACTIONS[msg["action"]](mate, {**msg["data"], **mine})
        if msg["action"] in REGRET:
            result = await mate.regrets.run(work, MINUTES * 60, whole=True)
        elif msg["action"].startswith(("remove_", "clear_")):
            result = await mate.regrets.run(work)
        else:
            result = await work
    except BookError as err:
        connection.send_error(msg["id"], str(err), str(err))
    except (KeyError, TypeError, ValueError, AttributeError):
        connection.send_error(msg["id"], "invalid", "invalid")
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "failed", str(err))
    else:
        connection.send_result(msg["id"], result)


# ---- backup ----

MAX_BACKUP = 10 * 1024 * 1024


class BackupView(HomeAssistantView):
    """Hent alt som en fil, eller se, hvad der er i en."""

    url = "/api/postmate/backup"
    name = "api:postmate:backup"

    async def get(self, request: web.Request) -> web.Response:
        if (mate := _mate(request.app[KEY_HASS])) is None:
            return self.json_message("not_loaded", 404)
        if not mate.boss(request[KEY_HASS_USER]):
            raise Unauthorized
        made = dt_util.now()
        head = {"app": "postmate", "version": BACKUP, "made": made.isoformat()}
        text = json.dumps({**head, "data": mate.book.backup()}, ensure_ascii=False, indent=1)
        name = f"postmate-{made:%Y-%m-%d}.json"
        return web.Response(
            text=text,
            content_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{name}"',
                "Cache-Control": "no-store",
            },
        )

    async def post(self, request: web.Request) -> web.Response:
        """Tag imod en backup, og svar med, hvad der er i den. Intet bliver ændret endnu."""
        if (mate := _mate(request.app[KEY_HASS])) is None:
            return self.json_message("not_loaded", 404)
        if not mate.boss(request[KEY_HASS_USER]):
            raise Unauthorized
        raw = bytearray()
        async for chunk in request.content.iter_chunked(65536):
            raw += chunk
            if len(raw) > MAX_BACKUP:
                return self.json_message("backup", 413)
        try:
            head = json.loads(raw)
            if head["app"] != "postmate":
                raise BookError("backup")
            if int(head["version"]) > BACKUP:
                raise BookError("newer")
            made = datetime.fromisoformat(head["made"]).isoformat()
            book = Book.restore(head["data"], mate.today)
        except BookError as err:
            return self.json_message(str(err), 400)
        except (KeyError, TypeError, ValueError, RecursionError):
            return self.json_message("backup", 400)
        mate.seen = book
        return self.json(
            {
                "made": made,
                "parcels": len(book.parcels),
                "notes": len(book.notes),
                "tasks": len(book.tasks),
            }
        )


# ---- billeder af det, der er lavet ----

MAX_PHOTO = 5 * 1024 * 1024


class PhotosView(HomeAssistantView):
    """Tag imod et billede. Skærmen gør det altid til en jpeg, så andet bliver ikke gemt."""

    url = "/api/postmate/photo"
    name = "api:postmate:photos"

    async def post(self, request: web.Request) -> web.Response:
        if (mate := _mate(request.app[KEY_HASS])) is None:
            return self.json_message("not_loaded", 404)
        raw = bytearray()
        async for chunk in request.content.iter_chunked(65536):
            raw += chunk
            if len(raw) > MAX_PHOTO:
                return self.json_message("photo", 413)
        if not raw.startswith(b"\xff\xd8\xff"):
            return self.json_message("photo", 415)
        try:
            return self.json({"id": await mate.save_photo(bytes(raw))})
        except BookError as err:
            return self.json_message(str(err), 400)
        except OSError:
            return self.json_message("failed", 500)


class PhotoView(HomeAssistantView):
    """Vis et billede, mens det venter på et ja."""

    url = "/api/postmate/photo/{photo}"
    name = "api:postmate:photo"

    async def get(self, request: web.Request, photo: str) -> web.StreamResponse:
        mate = _mate(request.app[KEY_HASS])
        if mate is None or not any(photo and r["photo"] == photo for r in mate.book.stars):
            return self.json_message("gone", 404)
        path = mate.folder / photo
        if not await mate.hass.async_add_executor_job(path.is_file):
            return self.json_message("gone", 404)
        return web.FileResponse(
            path,
            headers={
                "Content-Type": "image/jpeg",
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "private, max-age=3600",
            },
        )


# ---- handlinger ----


def _register_services(hass: HomeAssistant) -> None:
    def mate() -> PostMate:
        if (found := _mate(hass)) is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
        return found

    def refuse(err: BookError) -> ServiceValidationError:
        return ServiceValidationError(translation_domain=DOMAIN, translation_key=str(err))

    async def add_parcel(call: ServiceCall) -> None:
        raw = {k: v.isoformat() if k == "day" else v for k, v in call.data.items()}
        try:
            await mate().add_parcel(raw, "")
        except BookError as err:
            raise refuse(err) from err

    async def add_note(call: ServiceCall) -> None:
        until = call.data.get("until")
        try:
            raw = {**call.data, "to": call.data.get("who"), "until": until and until.isoformat()}
            await mate().add_note(raw, mate().person(call.context.user_id))
        except BookError as err:
            raise refuse(err) from err

    async def add_task(call: ServiceCall) -> None:
        day = call.data.get("day")
        raw = {**call.data, "day": day and day.isoformat(), "stars": call.data.get("points")}
        at = call.data.get("time")
        raw["time"] = NOW if call.data.get("now") else at and f"{at:%H:%M}"
        if not await mate().user_pays(call.context.user_id):
            raw = _unpaid(raw)
        try:
            await mate().save_task(raw, mate().person(call.context.user_id))
        except BookError as err:
            raise refuse(err) from err

    async def give_points(call: ServiceCall) -> None:
        by = mate().person(call.context.user_id)
        try:
            if not await mate().user_pays(call.context.user_id):
                raise BookError("admin")
            await mate().give({**call.data, "stars": call.data["points"]}, by)
        except BookError as err:
            raise refuse(err) from err

    async def get_overview(call: ServiceCall) -> ServiceResponse:
        """Alt på skærmen, men uden koder til pakkerne."""
        data = mate().public()
        parcels = [{k: v for k, v in p.items() if k != "code"} for p in data["parcels"]]
        return {
            "parcels": parcels,
            "waste": data["waste"],
            "events": data["events"],
            "notes": data["notes"],
            "tasks": data["tasks"],
        }

    text = {vol.Optional(k): cv.string for k in ("number", "carrier", "place", "code")}
    hass.services.async_register(
        DOMAIN,
        "add_parcel",
        add_parcel,
        vol.Schema(
            {
                vol.Required("name"): cv.string,
                **text,
                vol.Optional("day"): cv.date,
                vol.Optional("who"): cv.entity_id,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "add_note",
        add_note,
        vol.Schema(
            {
                vol.Required("text"): cv.string,
                vol.Optional("until"): cv.date,
                vol.Optional("who"): vol.All(vol.Any(str, [str]), cv.entity_ids),
                vol.Optional("ask"): cv.boolean,
                vol.Optional("choices"): vol.All(cv.ensure_list, [cv.string]),
                vol.Optional("vote"): cv.boolean,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "add_task",
        add_task,
        vol.Schema(
            {
                vol.Required("text"): cv.string,
                vol.Optional("note"): cv.string,
                vol.Optional("who"): vol.All(vol.Any(str, [str]), cv.entity_ids),
                vol.Optional("day"): cv.date,
                vol.Optional("time"): cv.time,
                vol.Optional("now"): cv.boolean,
                vol.Optional("every"): vol.In(["day", "week", "weeks", "month"]),
                vol.Optional("turn"): cv.boolean,
                vol.Optional("high"): cv.boolean,
                vol.Optional("points"): vol.All(vol.Coerce(int), vol.Range(0, MAX_POINTS)),
                vol.Optional("xp"): vol.All(vol.Coerce(int), vol.Range(0, MAX_XP)),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "give_points",
        give_points,
        vol.Schema(
            {
                vol.Required("who"): cv.entity_id,
                vol.Optional("points", default=0): vol.All(
                    vol.Coerce(int), vol.Range(0, MAX_POINTS)
                ),
                vol.Optional("xp", default=0): vol.All(vol.Coerce(int), vol.Range(0, MAX_XP)),
                vol.Optional("text", default=""): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "get_overview",
        get_overview,
        vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )
