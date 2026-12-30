"""Følg en pakke hos fragtfirmaet selv med nummeret alene, som på firmaets egen hjemmeside.

Hvordan svarene er bygget op, er lært af ha-parcel-integrations (MIT, se THIRD_PARTY.md).
"""

from __future__ import annotations

import re
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import tzinfo
from typing import Any
from urllib.parse import quote

import aiohttp

from .sources import day_of

WAIT = aiohttp.ClientTimeout(total=20)
NO_WINDOW = ("at_pickup_point", "returning", "delivered")


class CarrierError(Exception):
    """Firmaet svarede ikke, som det plejer. Teksten er aldrig nummeret eller adressen."""


async def _json(
    session: aiohttp.ClientSession,
    url: str,
    missing: tuple[int, ...] = (404,),
    **more: Any,
) -> Any:
    """Svaret som JSON, eller None når nummeret ikke findes."""
    try:
        async with session.get(url, timeout=WAIT, allow_redirects=False, **more) as answer:
            if answer.status in missing:
                return None
            if answer.status != 200:
                raise CarrierError(f"HTTP {answer.status}")
            return await answer.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise CarrierError(type(err).__name__) from err


def _dict(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _rows(value: Any) -> list[Mapping[str, Any]]:
    return [x for x in value if isinstance(x, Mapping)] if isinstance(value, list) else []


def _row(
    carrier: str, number: str, status: str, zone: tzinfo, url: str, **more: Any
) -> dict[str, Any]:
    """Den samme form, som pakker fra andre steder har."""
    day, start, end = None, "", ""
    if status not in NO_WINDOW:
        day, start = day_of(more.get("start"), zone)
        end = day_of(more.get("end"), zone)[1]
    done = day_of(more.get("done"), zone)[0] if status == "delivered" else None
    text = {k: " ".join(str(more.get(k) or "").split())[:120] for k in ("name", "place")}
    return {
        "carrier": carrier,
        "number": number,
        **text,
        "status": status,
        "day": day.isoformat() if day else None,
        "from": "" if start == "00:00" else start,
        "to": "" if end in ("23:59", "00:00") else end,
        "url": url,
        "delivered": done.isoformat() if done else None,
    }


# --- PostNord ---------------------------------------------------------------------------------

POSTNORD = "https://api2.postnord.com/rest/shipment/v5/trackandtrace/recipientview"
POSTNORD_STATUS = {
    "CREATED": "registered", "INFORMED": "registered", "EN_ROUTE": "in_transit",
    "AVAILABLE_FOR_DELIVERY": "at_pickup_point", "DELIVERY": "out_for_delivery",
    "DELIVERED": "delivered", "DELIVERY_IMPOSSIBLE": "problem", "EXPECTED_DELAY": "problem",
    "DELAYED": "problem", "STOPPED": "problem", "RETURNED": "returning",
    "DELIVERY_REFUSED": "returning",
}  # fmt: skip


def postnord(data: Any, number: str, zone: tzinfo) -> dict[str, Any] | None:
    rows = _rows(_dict(_dict(data).get("TrackingInformationResponse")).get("shipments"))
    if not rows:
        return None
    ship = rows[0]
    events = [e for item in _rows(ship.get("items")) for e in _rows(item.get("events"))]
    events.sort(key=lambda e: str(e.get("eventTime") or ""), reverse=True)
    status = POSTNORD_STATUS.get(str(ship.get("status")), "unknown")
    if status == "in_transit" and events and str(events[0].get("eventCode")) == "113":
        status = "out_for_delivery"
    done = next((e.get("eventTime") for e in events if e.get("status") == "DELIVERED"), None)
    place = next(
        (
            name
            for spot in ("destinationDeliveryPoint", "deliveryPoint")
            if (name := _dict(ship.get(spot)).get("name"))
        ),
        next(
            (
                _dict(e.get("location")).get("locationName")
                for e in events
                if e.get("status") == "AVAILABLE_FOR_DELIVERY"
            ),
            "",
        ),
    )
    return _row(
        "PostNord",
        number,
        status,
        zone,
        f"https://tracking.postnord.com/da/tracking?id={quote(number)}",
        name=_dict(ship.get("consignor")).get("name"),
        place=place,
        start=ship.get("estimatedTimeOfArrival"),
        done=done,
    )


async def _postnord(session: aiohttp.ClientSession, number: str, zone: tzinfo) -> Any:
    ask = {"params": {"id": number, "locale": "da"}, "headers": {"X-Bap-Key": "web-ncp"}}
    return postnord(await _json(session, POSTNORD, **ask), number, zone)


# --- GLS --------------------------------------------------------------------------------------

GLS = "https://gls-group.com/app/service/open/rest/DK/en/rstt029"
GLS_STATUS = {
    "PREADVICE": "registered", "PROCESSING": "registered", "INTRANSIT": "in_transit",
    "INWAREHOUSE": "in_transit", "INPICKUP": "in_transit", "MULTIPACK": "in_transit",
    "INDELIVERY": "out_for_delivery", "DELIVEREDPS": "at_pickup_point", "DELIVERED": "delivered",
    "NOTPICKEDUP": "returning", "RETURNED": "returning", "NOTDELIVERED": "problem",
    "CANCELLED": "problem", "CANCELED": "problem", "UNAVAILABLE": "problem",
}  # fmt: skip


def gls(data: Any, number: str, zone: tzinfo) -> dict[str, Any] | None:
    rows = _rows(_dict(data).get("tuStatus"))
    if not rows:
        return None
    bar = _dict(rows[0].get("progressBar"))
    status = GLS_STATUS.get(str(bar.get("statusInfo")), "unknown")
    if bar.get("retourFlag"):
        status = "returning"
    done = next(
        (
            f"{e.get('date')}T{e.get('time')}"
            for e in _rows(rows[0].get("history"))
            if e.get("evtNo") == "3.0"
        ),
        None,
    )
    url = f"https://gls-group.com/DK/da/find-pakke/?match={quote(number)}"
    return _row("GLS", number, status, zone, url, done=done)


async def _gls(session: aiohttp.ClientSession, number: str, zone: tzinfo) -> Any:
    data = None
    for kind in ("", "NAT"):  # nogle numre findes kun som nationale
        now = str(int(time.time() * 1000))
        ask = {"match": number, "type": kind, "caller": "witt002", "millis": now}
        data = await _json(session, GLS, missing=(404, 500), params=ask)
        if data and _dict(data).get("tuStatus"):
            break
    return gls(data, number, zone)


# --- Danske Fragtmænd -------------------------------------------------------------------------

FRAGT = "https://trace.fragt.dk/backend/api/tracktrace/GetByConsignmentNumber"
FRAGT_STATUS = {
    1: "registered", 2: "in_transit", 3: "delivered", 4: "problem", 5: "in_transit", 7: "problem",
}  # fmt: skip


def fragt(data: Any, number: str, zone: tzinfo) -> dict[str, Any] | None:
    note = _dict(_dict(data).get("ConsignmentNote"))
    if not note:
        return None
    status = "unknown"
    traces = sorted(_rows(data.get("ConsignmentNoteTraces")), key=lambda t: str(t.get("Date")))
    done = None
    for trace in traces:
        status = FRAGT_STATUS.get(trace.get("Status"), status)
        if trace.get("EventCode") == "OMX":
            status = "out_for_delivery"
        if trace.get("Status") == 3:
            done = trace.get("Date")
    if data.get("State") == "Annulleret":
        status = "problem"
    times = _dict(note.get("DeliveryTime"))
    start, end = times.get("DotIntervalStart"), times.get("DotIntervalEnd")
    if not start or str(start).startswith("0001"):
        start, end = str(times.get("ExpectedDeliveryDate") or "")[:10], None
    if str(start).startswith("0001"):
        start = None
    return _row(
        "Danske Fragtmænd",
        number,
        status,
        zone,
        f"https://trace.fragt.dk/#/trackTrace/{quote(number)}",
        name=_dict(note.get("Sender")).get("Name"),
        place=_dict(data.get("Parcelshop")).get("Name"),
        start=start,
        end=end,
        done=done,
    )


async def _fragt(session: aiohttp.ClientSession, number: str, zone: tzinfo) -> Any:
    ask = {"consignmentNumber": number, "language": "da"}
    return fragt(await _json(session, FRAGT, params=ask), number, zone)


# --- Budbee og Instabee -----------------------------------------------------------------------

BUDBEE_DOOR = {
    "NotStarted": "registered", "OnRouteCollection": "in_transit", "Collected": "in_transit",
    "CrossDocked": "in_transit", "OnRouteDelivery": "out_for_delivery", "Delivered": "delivered",
    "Miss": "problem", "Backordered": "problem", "ReturnedToTerminal": "in_transit",
    "ReturnedToMerchant": "returning",
}  # fmt: skip
# I en boks betyder "Delivered", at den ligger klar, og "PickedUp", at man har hentet den
BUDBEE_BOX = {
    "NotStarted": "registered", "Pending": "registered", "Collected": "in_transit",
    "DroppedOff": "in_transit", "Delivered": "at_pickup_point", "PickedUp": "delivered",
    "Undelivered": "problem", "ReturnedToTerminal": "in_transit", "ReturnedToMerchant": "returning",
}  # fmt: skip


def budbee(data: Any, number: str, zone: tzinfo, box: bool) -> dict[str, Any] | None:
    if not isinstance(data, Mapping):
        return None
    state = data.get("status")
    if isinstance(state, Mapping):
        state = state.get("state")
    status = (BUDBEE_BOX if box else BUDBEE_DOOR).get(str(state), "unknown")
    window = _dict(data.get("consignment"))
    address = _dict(data.get("lockerAddress") or _dict(data.get("lockerAttributes")).get("address"))
    shop = _dict(data.get("merchant")).get("name")
    return _row(
        "Budbee",
        number,
        status,
        zone,
        f"https://track.budbee.com/{quote(number)}",
        name=shop,
        place=address.get("name"),
        start=data.get("eta") if box else window.get("start"),
        end=None if box else window.get("stop"),
        done=data.get("deliveredAt"),
    )


async def _budbee(session: aiohttp.ClientSession, number: str, zone: tzinfo) -> Any:
    base, code = "https://tracking.budbee.com/api", quote(number, safe="")
    kind = _dict(_dict(await _json(session, f"{base}/v3/orders/{code}/meta")).get("payload"))
    if kind.get("type") == "BOX":
        return budbee(await _json(session, f"{base}/box/{code}"), number, zone, True)
    if not kind:
        return None
    payload = _dict(_dict(await _json(session, f"{base}/v3/orders/{code}")).get("payload"))
    return budbee(payload.get("conspectus"), number, zone, False)


type Fetch = Callable[[aiohttp.ClientSession, str, tzinfo], Awaitable[dict[str, Any] | None]]
FOLLOW: dict[str, Fetch] = {
    "postnord": _postnord,
    "gls": _gls,
    "danskefragtmænd": _fragt,
    "budbee": _budbee,
}


NAMES = {"postnord": "PostNord", "gls": "GLS", "danskefragtmænd": "Danske Fragtmænd",
         "budbee": "Budbee"}  # fmt: skip


def key_of(carrier: str) -> str | None:
    """Firmaets navn, som man har skrevet det, til det, vi kan følge."""
    name = re.sub(r"\W", "", carrier).casefold()
    return next((k for k in FOLLOW if name.startswith(k)), None)
