"""Svar fra fragtfirmaerne. De er skrevet i den form, firmaerne bruger, med opfundne numre."""

from zoneinfo import ZoneInfo

import pytest

from custom_components.postmate import carriers

DK = ZoneInfo("Europe/Copenhagen")


def postnord(status, **more):
    events = [
        {"status": "INFORMED", "eventTime": "2026-12-27T20:00:00Z", "eventCode": "68"},
        {"status": "DELIVERED", "eventTime": "2026-12-28T23:30:00Z", "eventCode": "40"},
    ]
    ship = {"status": status, "consignor": {"name": "Butik"}, "items": [{"events": events}], **more}
    return {"TrackingInformationResponse": {"shipments": [ship]}}


def test_postnord() -> None:
    row = carriers.postnord(postnord("DELIVERED"), "1", DK)
    assert row["status"] == "delivered" and row["delivered"] == "2026-12-29"
    when = {"estimatedTimeOfArrival": "2026-12-29T12:00:00Z"}
    row = carriers.postnord(postnord("DELIVERY", **when), "1", DK)
    assert (row["day"], row["from"], row["name"]) == ("2026-12-29", "13:00", "Butik")
    shop = {"destinationDeliveryPoint": {"name": "Kiosken"}}
    row = carriers.postnord(postnord("AVAILABLE_FOR_DELIVERY", **shop), "1", DK)
    assert row["place"] == "Kiosken" and row["status"] == "at_pickup_point" and row["day"] is None
    out = [{"status": "EN_ROUTE", "eventTime": "2026-12-28T07:00:00Z", "eventCode": 113}]
    row = carriers.postnord(postnord("EN_ROUTE", items=[{"events": out}]), "1", DK)
    assert row["status"] == "out_for_delivery"
    assert carriers.postnord({"TrackingInformationResponse": {"shipments": []}}, "1", DK) is None
    assert carriers.postnord(None, "1", DK) is None


def test_gls() -> None:
    def ask(info, **more):
        bar = {"statusInfo": info, **more}
        return carriers.gls({"tuStatus": [{"progressBar": bar}]}, "1", DK)["status"]

    assert ask("DELIVEREDPS") == "at_pickup_point" and ask("INDELIVERY") == "out_for_delivery"
    assert ask("DELIVERED", retourFlag=True) == "returning" and ask("NYT") == "unknown"
    assert carriers.gls({"lastError": "E206"}, "1", DK) is None


def test_danske_fragtmaend() -> None:
    data = {
        "ConsignmentNote": {
            "Sender": {"Name": "Møbelhus"},
            "DeliveryTime": {
                "DotIntervalStart": "2026-12-29T08:00:00",
                "DotIntervalEnd": "2026-12-29T12:00:00",
            },
        },
        "ConsignmentNoteTraces": [
            {"Status": 2, "EventCode": "OMX", "Date": "2026-12-29T07:00:00"},
            {"Status": 1, "EventCode": "DAT", "Date": "2026-12-28T07:00:00"},
        ],
        "State": "Klar",
    }
    row = carriers.fragt(data, "1", DK)
    assert row["status"] == "out_for_delivery" and (row["from"], row["to"]) == ("08:00", "12:00")
    data["ConsignmentNote"]["DeliveryTime"] = {
        "DotIntervalStart": "0001-01-01T00:00:00",
        "ExpectedDeliveryDate": "2026-12-30T00:00:00",
    }
    row = carriers.fragt(data, "1", DK)
    assert row["day"] == "2026-12-30" and row["from"] == ""
    assert carriers.fragt({}, "1", DK) is None


def test_budbee_boks_og_doer() -> None:
    box = {"status": "Delivered", "lockerAddress": {"name": "Boks 1"}}
    row = carriers.budbee(box, "1", DK, True)
    assert row["status"] == "at_pickup_point" and row["place"] == "Boks 1"
    assert carriers.budbee({"status": {"state": "Delivered"}}, "1", DK, False)["status"] == (
        "delivered"
    )
    assert carriers.budbee(None, "1", DK, True) is None


@pytest.mark.parametrize(
    ("name", "key"),
    [("PostNord", "postnord"), ("gls", "gls"), ("Danske Fragtmænd", "danskefragtmænd"),
     ("Budbee", "budbee"), ("DAO", None), ("", None)],
)  # fmt: skip
def test_hvem_vi_kan_foelge(name, key) -> None:
    assert carriers.key_of(name) == key


async def test_opslag(hass, aioclient_mock) -> None:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    http = async_get_clientsession(hass)
    aioclient_mock.get(carriers.POSTNORD, json=postnord("DELIVERED"))
    assert (await carriers.FOLLOW["postnord"](http, "1", DK))["carrier"] == "PostNord"
    aioclient_mock.get(carriers.GLS, status=404, json={"lastError": "E206"})
    assert await carriers.FOLLOW["gls"](http, "1", DK) is None
    aioclient_mock.get(carriers.FRAGT, status=429)
    with pytest.raises(carriers.CarrierError, match="429"):
        await carriers.FOLLOW["danskefragtmænd"](http, "1", DK)
    base = "https://tracking.budbee.com/api"
    aioclient_mock.get(f"{base}/v3/orders/A1/meta", json={"payload": {"type": "BOX"}})
    aioclient_mock.get(f"{base}/box/A1", json={"status": "PickedUp"})
    assert (await carriers.FOLLOW["budbee"](http, "A1", DK))["status"] == "delivered"
