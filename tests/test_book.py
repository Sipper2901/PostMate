"""Det, PostMate selv husker."""

from datetime import date, timedelta

import pytest

from custom_components.postmate.book import Book, BookError

DAY = date(2026, 12, 28)


def found(number="GLS1", status="in_transit", **x):
    base = {"carrier": "GLS", "number": number, "name": "Butik", "status": status, "day": None}
    more = {"from": "", "to": "", "place": "", "url": "", "delivered": None, "id": number}
    return {**base, **more, **x}


def test_egen_pakke_laegger_sig_oven_i_den_rigtige() -> None:
    book = Book()
    raw = {"name": "Løbesko", "number": "gls 1", "code": "4321", "place": "Kiosk"}
    key = book.save_parcel(raw, DAY)
    (row,) = book.all_parcels([found(status="at_pickup_point")], DAY)
    assert row["name"] == "Løbesko" and row["status"] == "at_pickup_point" and row["auto"]
    assert row["code"] == "4321" and row["own"] == key and row["place"] == "Kiosk"
    (row,) = book.all_parcels([], DAY)
    assert row["status"] == "registered" and not row["auto"]
    with pytest.raises(BookError, match="twice"):
        book.save_parcel({"number": "GLS-1"}, DAY)
    book.save_parcel({**raw, "id": key, "name": "Sko"}, DAY)
    # Hentet: vises dagen ud, også når fragtfirmaet er bagud, og ryddes efter to uger
    book.got_parcel(key, DAY)
    assert book.all_parcels([found(status="at_pickup_point")], DAY)[0]["status"] == "delivered"
    assert book.all_parcels([], DAY + timedelta(days=1)) == []
    assert not book.tidy(DAY + timedelta(days=14)) and book.tidy(DAY + timedelta(days=15))
    assert not book.parcels


def test_raekkefoelge() -> None:
    rows = [
        found("A"),
        found("B", "at_pickup_point"),
        found("C", "out_for_delivery"),
        found("D", "delivered", delivered="2026-12-27"),
        found("E", "delivered", delivered="2026-12-28"),
    ]
    assert [r["id"] for r in Book().all_parcels(rows, DAY)] == ["B", "C", "A", "E"]


def test_kun_nyheder_giver_besked() -> None:
    book = Book()

    def news(*rows):
        return [r["id"] for r in book.news(book.all_parcels(rows, DAY), DAY)]

    assert news(found("A", "at_pickup_point")) == []  # det første blik huskes bare
    assert news(found("A", "at_pickup_point"), found("B")) == []
    assert news(found("A", "unknown"), found("B", "out_for_delivery")) == ["B"]
    assert news(found("A", "at_pickup_point"), found("B", "out_for_delivery")) == []
    book.save_parcel({"name": "Min egen", "status": "at_pickup_point"}, DAY)
    assert news() == []
    assert Book(book.dump()).known == book.known


def test_fragtfirmaet_glemmer_pakken() -> None:
    book = Book()
    key = book.save_parcel({"name": "Sko", "number": "A"}, DAY)
    assert book.learn([found("A", "delivered", delivered="2026-12-27")], DAY)
    assert book.parcels[key]["done"] == "2026-12-27"
    assert book.all_parcels([], DAY) == []  # den bliver ikke til "Bestilt" igen
    assert not book.learn([found("A", "in_transit")], DAY)


def test_hentet_selv_og_leveret_uden_dato() -> None:
    book = Book()

    def news(*rows, day=DAY):
        return [r["id"] for r in book.news(book.all_parcels(rows, day), day)]

    old = found("GAMMEL", "delivered")
    assert news(old, found("A", "at_pickup_point"), found("B")) == []
    assert book.all_parcels([old], DAY) == []
    # Tryk på "Jeg har den" giver ikke en besked om det samme
    key = book.save_parcel({"number": "A", "status": "delivered"}, DAY)
    assert news(found("A", "at_pickup_point"), found("B", "delivered")) == ["B"]
    assert [r["id"] for r in book.all_parcels([found("B", "delivered")], DAY)] == ["A", "B"]
    later = DAY + timedelta(days=1)
    assert news(found("A", "delivered"), found("B", "delivered"), day=later) == []
    assert book.all_parcels([found("B", "delivered")], later) == [] and key in book.parcels
    # Helt nye pakker: på vej ud giver besked, allerede leveret gør ikke
    new = found("C", "out_for_delivery"), found("D", "delivered", delivered="2026-12-29")
    assert news(*new, day=later) == ["C"]


def test_noter_og_spande() -> None:
    book = Book()
    book.add_note(" Husk   nøgler ")
    book.add_note({"text": "Kun i dag", "until": "2026-12-28"})
    book.put_out("2026-12-28")
    book.put_out("2026-12-29")
    book.put_out("2026-12-29", False)
    assert book.out == ["2026-12-28"]
    assert book.tidy(DAY + timedelta(days=1))
    assert [n["text"] for n in book.notes.values()] == ["Husk nøgler"] and not book.out


@pytest.mark.parametrize(
    ("call", "code"),
    [
        (lambda b: b.save_parcel({}, DAY), "name"),
        (lambda b: b.save_parcel({"name": "x", "day": "i morgen"}, DAY), "date"),
        (lambda b: b.save_parcel({"name": "x", "id": "nej"}, DAY), "gone"),
        (lambda b: b.add_note(" "), "note"),
        (lambda b: b.put_out(""), "date"),
        (lambda b: b.set_settings({"waste_hour": 24}), "number"),
        (lambda b: b.set_settings({"calendars": 3}), "invalid"),
        (lambda b: b.remove_note("x"), "gone"),
    ],
)
def test_forkerte_ting(call, code) -> None:
    book = Book()
    before = book.dump()
    with pytest.raises(BookError, match=code):
        call(book)
    assert book.dump() == before


def test_backup() -> None:
    book = Book()
    key = book.save_parcel({"name": "Sko", "number": "A1", "url": "javascript:x"}, DAY)
    assert book.parcels[key]["url"] == ""
    book.add_note({"text": "Hej", "until": "2027-01-01"})
    book.put_out("2026-12-29")
    book.set_settings({"calendars": [{"id": "calendar.a", "color": "x"}], "waste_hour": ""})
    copy = Book.restore(book.dump(), DAY)
    assert copy.dump() == book.dump() and copy.settings["waste_hour"] is None
    book.remove_parcel(key)
    other = book.save_parcel({"number": "a-1"}, DAY)
    book.add_missing(copy)
    assert list(book.parcels) == [other] and len(book.notes) == 1
    for change in (
        lambda d: d.update(parcels=3),
        lambda d: d["parcels"].update(x=copy.parcels[key]),
        lambda d: d["parcels"][key].update(day="x"),
        lambda d: d["settings"].update(days=99),
        lambda d: d["settings"].update(days=float("inf")),
        lambda d: d.update(out=[3]),
    ):
        data = Book(copy.dump()).dump()
        change(data)
        with pytest.raises(BookError, match="backup"):
            Book.restore(data, DAY)


def test_pakker_fra_mails() -> None:
    book = Book()
    mail = {"carrier": "GLS", "number": "GLS1", "name": "Butik", "place": "", "code": "", "url": ""}
    assert book.from_mail({**mail, "status": "registered"}, "person.anna", DAY)
    ((key, row),) = book.parcels.items()
    assert row["who"] == "person.anna" and row["mail"]
    assert book.from_mail({**mail, "status": "at_pickup_point", "code": "77"}, "person.bo", DAY)
    assert book.parcels[key]["code"] == "77" and book.parcels[key]["who"] == "person.anna"
    # En gammel mail flytter ikke pakken tilbage, og en kvittering laver ikke en ny pakke
    assert not book.from_mail({**mail, "status": "in_transit"}, "", DAY)
    assert not book.from_mail({**mail, "number": "X9", "status": "delivered"}, "", DAY)
    assert Book.restore(book.dump(), DAY).parcels == book.parcels


def test_affald_og_personer() -> None:
    book = Book()
    book.set_settings(
        {
            "addresses": [{"town": "Aarhus", "id": "7", "name": "Testvej 1"}],
            "plans": [{"name": "Rest", "start": "2027-01-01", "weeks": "2"}],
            "mails": [{"id": "abc", "who": "person.anna"}],
            "people": [{"id": "person.anna", "phone": "mobile_app_a"}, {"id": "x", "phone": "y"}],
        }
    )
    assert book.settings["plans"][0]["weeks"] == 2 and len(book.settings["people"]) == 1
    for bad, code in (
        ({"addresses": [{"town": "Atlantis", "id": "1", "name": ""}]}, "address"),
        ({"plans": [{"name": "", "start": "2027-01-01", "weeks": 1}]}, "plan"),
        ({"plans": [{"name": "x", "start": "", "weeks": 1}]}, "date"),
        ({"mails": 3}, "invalid"),
    ):
        with pytest.raises(BookError, match=code):
            book.set_settings(bad)
