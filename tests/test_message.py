"""Sms'er og mails fra fragtfirmaer."""

import pytest

from custom_components.postmate.message import plain, read, read_mail


@pytest.mark.parametrize(
    ("text", "want"),
    [
        (
            "Hej. Din pakke fra Zalando er klar til afhentning hos Rema 1000, Testvej 2. "
            "Pakkenummer: 00370712345678901234. Kode: 4821. PostNord https://example.com/x?id=1.",
            {
                "carrier": "PostNord", "number": "00370712345678901234", "code": "4821",
                "url": "https://example.com/x?id=1", "name": "Zalando", "place": "Rema 1000",
                "status": "at_pickup_point",
            },
        ),
        (
            "GLS: Pakke 12345678901 leveres i dag mellem 10:00 og 12:00",
            {"carrier": "GLS", "number": "12345678901", "code": "", "status": "out_for_delivery"},
        ),
        (
            "Din pakke kan nu hentes i Nærboks 1234 inden 3 dage. Afhentningskode er A7K-29. dao",
            {
                "carrier": "DAO", "code": "A7K-29", "number": "", "place": "Nærboks 1234",
                "status": "at_pickup_point",
            },
        ),
        (
            "Your parcel from Example Shop is ready for pickup at Corner Store. Code 99123. "
            "UPS 1Z999AA10123456784",
            {
                "carrier": "UPS", "number": "1Z999AA10123456784", "code": "99123",
                "name": "Example Shop", "place": "Corner Store", "status": "at_pickup_point",
            },
        ),
        ("Ring på +4512345678901 eller 87654321", {"number": "", "code": "", "carrier": ""}),
        (
            "Din pakke er leveret i GLS PakkeShop og klar til afhentning",
            {"carrier": "GLS", "status": "at_pickup_point"},
        ),
        ("Din pakke er leveret. Bring", {"carrier": "Bring", "status": "delivered"}),
        ("Pakken fra GLS kommer i morgen", {"name": "", "status": "registered"}),
        ("Se http://usikker.dk", {"url": ""}),
        ("", {"status": "registered", "number": "", "place": ""}),
    ],
)  # fmt: skip
def test_beskeder(text, want) -> None:
    found = read(text)
    assert {k: found[k] for k in want} == want


def test_html_bliver_til_tekst() -> None:
    page = "<html><style>p{}</style><p>Pakke&nbsp;<b>12345678901</b></p><div>GLS\u200b</div></html>"
    assert plain(page) == "Pakke 12345678901\nGLS"


def test_mails() -> None:
    page = "<p>Din pakke er klar til afhentning.</p><p>Pakkenummer: 00370712345678901234</p>"
    page += '<a href="https://falsk.example/x">https://falsk.example/x</a>'
    found = read_mail("PostNord <noreply@mail.postnord.com>", "Din pakke", page)
    assert found["carrier"] == "PostNord" and found["status"] == "at_pickup_point"
    assert found["url"] == ""  # links fra mails bliver aldrig brugt
    shop = "Din ordre er sendt med GLS. Pakkenummer: 12345678901"
    assert read_mail("butik@example.com", "Sendt", shop)["carrier"] == "GLS"
    # Et langt tal ved siden af et firmanavn er ikke nok, og mails uden nummer springes over
    assert read_mail("x@example.com", "Faktura", "Fakturanr 12345678901, sendt med GLS") is None
    assert read_mail("nyheder@postnord.com", "Nyt fra os", "Læs mere") is None
    assert read_mail("ven@example.com", "Hej", "Pakkenummer 12345678901") is None
    assert read_mail(None, None, None) is None
