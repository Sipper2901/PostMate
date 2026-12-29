"""Point og trofæer fra ende til anden, som man selv ville. Med SHOTS=mappe gemmes billeder."""

from __future__ import annotations

import os
from typing import Any


async def run(page: Any, house: Any, base: str) -> None:
    async def shot(name: str) -> None:
        if folder := os.environ.get("SHOTS"):
            await page.wait_for_timeout(400)
            await page.screenshot(path=f"{folder}/{name}.png")

    async def do(action: str, **data: Any) -> Any:
        return await house.ask({"type": "postmate/do", "action": action, "data": data})

    states = await house.ask({"type": "get_states"})
    me = next(s["entity_id"] for s in states if s["entity_id"].startswith("person."))
    await page.goto(f"{base}/postmate?points", timeout=90000)
    await page.get_by_role("button", name="Kom i gang").click(timeout=60000)
    await page.locator("[data-play]").first.select_option("adult")
    await shot("start")
    await page.locator("dialog[open] button.go").click()
    await page.locator(".player").first.wait_for()

    task = {"text": "Støvsug stuen", "who": [me], "stars": 90, "xp": 60}
    key = (await do("task", task=task))["ids"][0]
    await do("move_task", id=key, status="done")
    await page.locator("#cheer:popover-open").wait_for()  # tillykke med niveau og trofæer
    await shot("tillykke")
    await page.locator("[data-act=cheered]").click()
    await page.locator("#cheer:popover-open").wait_for(state="hidden")

    await page.locator("[data-act=buy]:not([disabled])").first.click()
    await page.locator("[data-act=buy-now]").click()
    await page.locator("[data-act=serve][data-ok]").first.wait_for()
    await shot("point")
    await page.locator("[data-act=serve][data-ok]").first.click()

    await page.locator(".good [data-act=item]").first.click()
    await page.locator("dialog[open] [name=price]").fill("33")
    await shot("vare")
    await page.locator("dialog[open] button.go").click()
    await page.locator(".good", has_text="33").first.wait_for()

    await page.locator(".player").first.click()
    await page.locator(".cup.won").first.wait_for()
    await shot("person")
    await page.locator("[data-act=cabinet]").click()
    assert await page.locator("[data-act=shelf]").count() == 59
    await shot("skab")
    await page.locator("[data-group=vacuum]").click()
    assert await page.locator("dialog[open] .cup.won").count() == 1
    await shot("hylde")
    await page.locator("dialog[open] .x").click()

    for i, name in enumerate(("Mormor", "Bo", "Clara")):
        await do("birthday", birthday={"name": name, "day": f"1980-0{i + 1}-15"})
    await page.goto(f"{base}/postmate", timeout=90000)
    await page.get_by_text("Mormor").first.wait_for()
    await shot("overblik")
    await page.locator("[data-act=settings]").first.click()
    await page.locator("[data-play]").first.scroll_into_view_if_needed()
    await shot("opsaetning")
