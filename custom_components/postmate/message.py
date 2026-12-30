"""Forstå en sms eller mail fra et fragtfirma. Kender ikke Home Assistant."""

from __future__ import annotations

import html
import re
from typing import Any

CARRIERS = (
    (r"post\s?nord", "PostNord"), (r"\bgls\b", "GLS"), (r"\bdao\b", "DAO"),
    (r"danske fragtm|fragt\.dk", "Danske Fragtmænd"), (r"\bbring\b", "Bring"),
    (r"\bposten\b", "Posten"), (r"\bdhl\b", "DHL"), (r"\bups\b", "UPS"), (r"\bfed\s?ex\b", "FedEx"),
    (r"budbee", "Budbee"), (r"insta(box|bee)", "Instabee"), (r"airmee", "Airmee"),
    (r"\bburd\b", "Burd"), (r"helthjem", "Helthjem"), (r"hermes|\bevri\b", "Evri"),
    (r"\bdpd\b", "DPD"), (r"royal mail", "Royal Mail"), (r"postnl", "PostNL"),
    (r"\busps\b", "USPS"),
)  # fmt: skip
READY = re.compile(
    r"klar til (?:af)?hent|kan (?:nu )?(?:af)?hentes|ligger klar|ready (?:for|to) (?:pick|collect)"
    r"|picked up at|waiting for you",
    re.I,
)
TODAY = re.compile(
    r"(?:leveres|kommer|ankommer|leverer vi)[^.!\n]*\bi dag\b|i dag mellem|out for delivery"
    r"|(?:arriv|deliver)[^.!\n]*\btoday\b",
    re.I,
)
DONE = re.compile(
    r"(?:er|blevet) (?:nu )?(?:leveret|afleveret|udleveret)|(?:has been|was|is) delivered", re.I
)
CODE = re.compile(
    r"(?:kode|\bpin|\bcode)\w*\s*(?:er|is)?\s*[:=]?\s*((?=[A-Z-]*\d)[A-Z0-9-]{3,10})\b", re.I
)
LABEL = re.compile(
    r"(?:pakke|forsendelses?|sporings|tracking|track|shipment|parcel|package|stregkode)[\s-]*"
    r"(?:nummer|number|nr|no|id)?\.?\s*[:#]?\s*((?=[A-Z]*\d)[A-Z0-9]{8,35})\b",
    re.I,
)
SHAPES = [
    re.compile(x)
    for x in (
        r"\b1Z[0-9A-Z]{16}\b",
        r"\b[A-Z]{2}\d{9}[A-Z]{2}\b",
        r"\bJJD\d{10,30}\b",
        r"(?<![+\d])\d{10,24}(?!\d)",
    )
]
STOP = r"(?=\.(?:\s|$)|[,!\n]|"
PLACES = [
    re.compile(
        r"[Hh]ent(?:es|e|et|ning)?\b[^.!\n]{0,25}?\b(?:hos|i|ved|på)\s+(?!dag\b|morgen\b)"
        r"([A-ZÆØÅ0-9][^,!\n]{2,60}?)" + STOP + r" med | inden | senest | fra | indtil |$)"
    ),
    re.compile(
        r"(?:[Pp]ick(?:ed)?[ -]?up|[Cc]ollect(?:ion|ed)?)\b[^.!\n]{0,20}?\b(?:at|from)\s+"
        r"([A-Z0-9][^,!\n]{2,60}?)" + STOP + r" with | before | by | until |$)"
    ),
]
SHOP = re.compile(
    r"(?:[Pp]akken?|[Ff]orsendelsen?|[Oo]rdren?|[Pp]arcel|[Pp]ackage|[Oo]rder)\b[^.!\n]{0,20}?"
    r"\b(?:fra|from)\s+([A-ZÆØÅ0-9][^,.!:\n]{1,40}?)(?=[,.!:\n]| er | is | kan | can | bliver "
    r"| leveres | kommer | has | with | med | will | arrives |$)"
)


def carrier_of(text: str) -> str:
    return next((name for find, name in CARRIERS if re.search(find, text, re.I)), "")


def plain(text: str) -> str:
    """Mails kan være HTML. Kun teksten er tilbage bagefter, og kun den første del af den."""
    text = text[:200_000]
    if re.search(r"<(?:html|body|table|div|p|br)\b", text, re.I):
        text = re.sub(r"(?is)<(style|script|head)\b.*?</\1\s*>", " ", text)
        text = re.sub(r"(?i)<(?:br|/p|/div|/tr|/h\d|/li)\b[^>]*>", "\n", text)
        text = html.unescape(re.sub(r"(?s)<[^>]*>", " ", text))
    lines = (
        " ".join(x.split()) for x in re.sub(r"[\u200b-\u200f\ufeff\u00ad]", "", text).split("\n")
    )
    return "\n".join(x for x in lines if x)[:20_000]


def read(raw: str) -> dict[str, str]:
    """Firma, nummer, kode, sted, butik, link og tilstand. Det, der ikke står, er tomt."""
    link = re.search(r"https://[^\s<>\"]+", raw)
    url = re.sub(r"[.,!)]+$", "", link[0]) if link else ""
    text = plain(re.sub(r"https?://\S+", " ", raw))
    code = found[1].rstrip("-") if (found := CODE.search(text)) else ""
    number = found[1] if (found := LABEL.search(text)) else ""
    if not number or number == code:
        shapes = (m[0] for s in SHAPES for m in s.finditer(text))
        number = next((x for x in shapes if x != code), "")
    place = next((m[1].strip() for p in PLACES if (m := p.search(text))), "")
    shop = found[1].strip() if (found := SHOP.search(text)) else ""
    status = "registered"
    for find, name in (
        (READY, "at_pickup_point"),  # først, for "leveret i pakkeshoppen" er ikke hentet endnu
        (DONE, "delivered"),
        (TODAY, "out_for_delivery"),
    ):
        if find.search(text):
            status = name
            break
    return {
        "carrier": carrier_of(text) or carrier_of(url),
        "number": number.upper(),
        "code": code,
        "url": url,
        "place": place,
        "name": "" if carrier_of(shop) else shop,
        "status": status,
    }


def read_mail(sender: Any, subject: Any, text: Any) -> dict[str, str] | None:
    """En mail om en pakke, eller None. Links i mails bruges ikke, for de kan være falske."""
    sender, subject = str(sender or ""), str(subject or "")
    domain = sender.rsplit("@", 1)[-1].strip(" <>").casefold()
    # "postnord.dk" og "mail.gls-group.eu" er fra firmaet selv
    own = carrier_of(re.sub(r"[.-]", " ", domain))
    found = read(f"{subject}\n{plain(str(text or ''))}")
    if not found["number"] or not (own or found["carrier"]):
        return None
    if not own and not LABEL.search(plain(f"{subject}\n{text}")):
        return None  # et langt tal i en tilfældig mail er ikke en pakke
    return {**found, "carrier": own or found["carrier"], "url": ""}
