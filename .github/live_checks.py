"""Affaldskalenderne, læst med appens egen kode. Der spørges til offentlige adresser."""

import sys
import types
from datetime import UTC, datetime
from pathlib import Path

import aiohttp

# Kun de filer, der ikke kender Home Assistant, så det ikke skal installeres
app = types.ModuleType("postmate")
app.__path__ = [str(Path(__file__).parents[1] / "custom_components/postmate")]
sys.modules["postmate"] = app

from postmate import waste  # noqa: E402

PLACES = {  # én kommune for hver slags kalender
    "Aarhus": ("8000", "Mejlgade", "28"),
    "København": ("1550", "Rådhuspladsen", "1"),
    "Herlev": ("2730", "Herlev Hovedgade", "100"),
    "Roskilde": ("4000", "Algade", "10"),
    "Holstebro": ("7500", "Nørregade", "10"),
    "Nordfyns": ("5400", "Østergade", "10"),
}


def of(town: str):
    async def check() -> str:
        today = datetime.now(UTC).date()
        head = {"User-Agent": "PostMate (+https://github.com/Sipper2901/PostMate)"}
        async with aiohttp.ClientSession(headers=head) as session:
            hits = await waste.search(session, town, *PLACES[town])
            assert hits, "adressen blev ikke fundet"
            if waste.TOWNS[town][0] == "perfect":
                return f"{len(hits)} adresser"  # dagene kræver, at adressen bliver gemt hos dem
            most = 0
            for hit in hits[:4]:  # en butik har ikke altid sin egen spand
                try:
                    most = max(most, len(await waste.collections(session, town, hit["id"], today)))
                except waste.WasteError as err:
                    if str(err) == "shape" and hit is not hits[:4][-1]:
                        continue
                    raise
            return f"{len(hits)} adresser, {most} tømmedage" + ("" if most else " (ingen spand?)")

    return check


CHECKS = {f"Affald i {town}": of(town) for town in PLACES}
