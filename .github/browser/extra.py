"""Point og trofæer fra ende til anden, som man selv ville. Med SHOTS=mappe gemmes billeder."""

from __future__ import annotations

import base64
import os
from typing import Any

import __main__ as main

PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


async def sign_in(house: Any, name: str) -> tuple[Any, str]:
    """En mere i huset med sit eget login. Svarer med forbindelsen og personen."""
    user = (await house.ask({"type": "config/auth/create", "name": name,
                             "group_ids": ["system-users"]}))["user"]["id"]  # fmt: skip
    login = {"username": name.lower(), "password": "test1234"}
    await house.ask({"type": "config/auth_provider/homeassistant/create", "user_id": user, **login})
    row = {"type": "person/create", "name": name, "user_id": user, "device_trackers": []}
    person = await house.ask(row)
    new, client = main.House(house.session), {"client_id": main.BASE + "/"}
    flow = {**client, "handler": ["homeassistant", None], "redirect_uri": main.BASE + "/"}
    step = await new.post("/auth/login_flow", json=flow)
    done = await new.post(f"/auth/login_flow/{step['flow_id']}", json={**client, **login})
    form = {**client, "grant_type": "authorization_code", "code": done["result"]}
    new.token = (await new.post("/auth/token", data=form))["access_token"]
    new.head = {"Authorization": f"Bearer {new.token}"}
    await new.connect()
    return new, f"person.{person['id']}"


async def at_home(page: Any, base: str, shot: Any) -> None:
    """Stem om lørdagen, og del barnepigesiden med en, der ikke er logget ind."""
    dialog = page.locator("dialog[open]")
    await page.goto(f"{base}/postmate", timeout=90000)
    await page.locator("[data-act=new-vote]").first.click()
    await dialog.locator("[name=text]").fill("Hvad skal vi lave lørdag?")
    await dialog.locator("[name=options]").fill("Bowling\nBiograf\nHjemme med spil")
    await shot("afstemning")
    await dialog.locator("button.go").click()
    slip = page.locator(".slip", has_text="Hvad skal vi lave lørdag?")
    await slip.locator("[data-act=reply]").click()
    await dialog.locator("[data-act=answer]", has_text="Biograf").click()
    await slip.locator(".vote", has_text="Biograf").wait_for()
    end = slip.locator("[data-act=end_vote]")
    await end.click()
    await end.click()
    await slip.get_by_text("🏆 Biograf").wait_for()
    await shot("resultat")

    await page.locator("[data-act=sitter]").first.click()
    await dialog.locator("[name=number]").first.fill("12 34 56 78")
    await dialog.locator("[name=address]").fill("Prøvevej 1")
    await dialog.locator("[name=kname]").last.fill("Eva")
    await dialog.locator("[name=bed]").last.fill("19:00")
    await dialog.locator("[name=allergy]").last.fill("Nødder")
    await dialog.locator("[name=jobs]").fill("Børst tænder\nLæs en historie")
    await dialog.locator("button.go").click()
    await dialog.locator("[name=hours]").wait_for()
    await dialog.locator("button.go").click()
    await dialog.locator(".qrbox svg").wait_for()
    await shot("barnepige")
    link = await dialog.locator("[data-act=sitter-send]").get_attribute("data-url")
    guest = await page.context.browser.new_context(viewport={"width": 390, "height": 800})
    sitter = await guest.new_page()
    await sitter.goto(base + link[link.index("/api/") :])
    await sitter.get_by_text("Allergi: Nødder").wait_for()
    assert await sitter.locator("a[href='tel:12345678']").count() == 1
    await sitter.locator("button.job", has_text="Børst tænder").click()
    await sitter.locator("button.job.on", has_text="Lavet").wait_for()
    await sitter.reload()
    assert await sitter.locator("button.job.on").count() == 1
    await shot("barnepigeside", sitter)
    await dialog.locator(".x").first.click()
    await page.locator("[data-act=sitter]").first.click()
    await dialog.get_by_text("✅ Børst tænder").wait_for()
    stop = dialog.locator("[data-act=sitter-stop]")
    await stop.click()
    await stop.click()
    await dialog.locator("[name=hours]").wait_for()
    assert (await sitter.reload()).status == 404
    await guest.close()
    await dialog.locator(".x").first.click()


async def care(page: Any, base: str, shot: Any) -> None:
    """En gaveidé, en sygedag med en kurve, og hunden, der har fået mad."""
    dialog = page.locator("dialog[open]")
    await page.goto(f"{base}/postmate?gifts", timeout=90000)
    await dialog.locator("[data-act=gift-idea]").click(timeout=60000)
    await dialog.locator("[name=name]").fill("Farmor <b>")
    await dialog.locator("[name=text]").fill("Et tæppe")
    await dialog.locator("[name=price]").fill("349,50")
    await dialog.locator("[name=url]").fill("https://example.com/taeppe")
    await dialog.locator("button.go").click()
    await dialog.locator("[data-act=got-gift]").click()
    await dialog.get_by_text("Købt i dag").wait_for()
    await shot("gaveideer")

    await page.goto(f"{base}/postmate", timeout=90000)
    await page.locator("[data-act=sick]").first.click()
    await dialog.locator("[data-act=sick-new]").first.click()
    for heat, at in (("38,2", "2026-12-27T08:00"), ("39,6", "2026-12-28T02:00"), ("55", ""),
                     ("37,4", "2026-12-28T20:00")):  # fmt: skip
        if await dialog.locator("[data-act=sick-note]").count():
            await dialog.locator("[data-act=sick-note]").click()
        await dialog.locator("[name=heat]").fill(heat)
        await dialog.locator("[name=med]").fill("Panodil <b>")
        if at:
            await dialog.locator("[name=at]").fill(at)
        await dialog.locator("button.go").click()
        if at:
            await dialog.locator("[data-act=well]").wait_for()
        else:
            await dialog.locator(".err:not(:empty)").wait_for()
    assert await dialog.locator("svg circle").count() == 3
    await shot("sygedage")
    await dialog.locator("[data-act=well]").click()
    await dialog.get_by_text("Stadig syg").wait_for()

    await page.goto(f"{base}/postmate?pets", timeout=90000)
    await dialog.locator("[data-act=edit-pet]").click(timeout=60000)
    await dialog.locator("[name=name]").fill("Fido <b>")
    await dialog.locator("[name=food]").fill("2 dl tørfoder")
    await dialog.locator("button.go").click()
    await dialog.locator("[data-act=feed]").first.click()
    await dialog.locator("[data-act=feed][aria-pressed=true]").wait_for()
    await dialog.locator("[data-act=care]").click()
    today = await page.evaluate("new Date().toLocaleDateString('sv')")
    await dialog.locator("[name=day]").fill(today)
    await dialog.locator("button.go").click()
    await dialog.locator("[data-act=cared]").wait_for()
    await shot("kaeledyr")
    await dialog.locator("[data-act=cared]").click()
    await dialog.locator("[data-act=cared]").wait_for(state="detached")
    await dialog.locator(".x").first.click()
    await page.locator(".card", has_text="Fido").locator("[data-act=feed]").first.wait_for()
    await shot("kaeledyr-forside")


async def together(page: Any, house: Any, base: str, me: str, shot: Any) -> None:
    """Bo klarer en opgave fra mig, sender et billede og får først pointene, når jeg siger ja."""

    async def do(who: Any, action: str, **data: Any) -> Any:
        return await who.ask({"type": "postmate/do", "action": action, "data": data})

    (bo, person), bad = await sign_in(house, "Bo"), []
    await do(house, "settings", settings={"players": [me, person]})
    task = {"text": "Slå græsset", "who": [person], "stars": 5, "own": {person: 20}}
    await do(house, "task", task=task)
    his = await main.new_page(page.context.browser, bo, 390, "Bos telefon", bad, [])
    await his.goto(f"{base}/postmate?tasks", timeout=90000)
    row = his.locator(".task", has_text="Slå græsset").first
    await row.get_by_text("⭐ 20").wait_for(timeout=60000)
    await row.locator("[data-act=task-done]").click()
    files = his.locator("dialog[open] input[type=file]")
    await files.first.set_input_files({"name": "x.jpg", "mimeType": "image/jpeg", "buffer": b"no"})
    await his.get_by_text("Billedet kan ikke bruges").wait_for()
    await files.first.set_input_files({"name": "x.png", "mimeType": "image/png", "buffer": PIXEL})
    await his.locator("[data-act=send-photo]").click()
    await his.locator("dialog[open]").wait_for(state="hidden")
    await his.get_by_text("venter på et ja fra").first.wait_for()
    await shot("venter", his)

    await page.goto(f"{base}/postmate?points", timeout=90000)
    await page.locator(".dare").first.wait_for(timeout=60000)
    await shot("udfordring", page)
    await page.locator("h2", has_text="Familiens udfordring").scroll_into_view_if_needed()
    await shot("familie", page)
    await page.locator("[data-act=proof]").first.click(timeout=60000)
    await page.locator("dialog[open] img.proof").wait_for()
    assert await page.locator("dialog[open] img.proof").evaluate("(x) => x.naturalWidth") == 1
    await shot("godkend")
    await page.locator("dialog[open] [data-act=star][data-ok]").click()
    await his.goto(f"{base}/postmate?points", timeout=90000)
    await his.locator(".player", has_text="Bo").get_by_text("⭐ 20").wait_for(timeout=60000)
    assert not bad, bad

    # Opvaskemaskinen er færdig, og opgaven kommer af sig selv
    async def machine(state: str) -> None:
        words = {"friendly_name": "Opvaskemaskine", "options": ["run", "finished"]}
        await house.post("/api/states/sensor.opvask", json={"state": state, "attributes": words})

    await machine("run")
    await page.goto(f"{base}/postmate?tasks", timeout=90000)
    await page.locator("[data-act=machines]").click(timeout=60000)
    await page.locator("dialog[open] [data-act=machine]").click()
    await shot("maskine")
    await page.locator("dialog[open] button.go").click()
    await page.locator("dialog[open]", has_text="næste gang").wait_for()
    await shot("maskiner")
    await page.locator("dialog[open] .x").click()
    await machine("finished")
    await page.locator(".task", has_text="Tøm opvaskemaskinen").first.wait_for()
    await his.context.close()


async def run(page: Any, house: Any, base: str) -> None:
    async def shot(name: str, where: Any = page) -> None:
        if folder := os.environ.get("SHOTS"):
            await where.wait_for_timeout(400)
            await where.screenshot(path=f"{folder}/{name}.png")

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
    await page.locator("dialog[open] [name=quick][value='-']").check(force=True)
    await page.locator("dialog[open] [name=time]").fill("18:30")
    await shot("koeb")
    await page.locator("[data-act=buy-now]").click()
    await page.locator("[data-act=serve][data-ok]").first.wait_for()
    await page.locator(".post", has_text="18.30").first.wait_for()  # hvornår det skal gives
    await page.locator("[data-act=givers]").first.click()
    assert await page.locator("dialog[open] [name=time]").input_value() == "18:30"
    await page.locator("dialog[open] [name=quick][value=now]").check(force=True)
    assert await page.locator("dialog[open] [name=time]").is_hidden()
    await shot("hvornaar")
    await page.locator("dialog[open] button.go").click()
    await page.locator(".post", has_text="⚡ Nu").first.wait_for()
    await shot("point")
    await page.locator("[data-act=serve][data-ok]").first.click()

    await page.locator(".good [data-act=item]").first.click()
    await page.locator("dialog[open] [name=price]").fill("33")
    await shot("vare")
    await page.locator("dialog[open] button.go").click()
    await page.locator(".good", has_text="33").first.wait_for()

    # Skoleskemaet: skriv et fag ind til i morgen, og pak tasken
    await page.goto(f"{base}/postmate", timeout=90000)
    await page.locator("[data-act=lessons]").click(timeout=60000)
    await page.locator("dialog[open] [data-act=lesson]").click()
    await page.locator("dialog[open] [name=name]").fill("Idræt")
    await page.locator("dialog[open] [name=bag]").fill("gymnastiktøj og håndklæde")
    for box in await page.locator("dialog[open] [name=days]").all():
        await box.check(force=True)
    await shot("fag")
    await page.locator("dialog[open] button.go").click()
    await page.locator("dialog[open] [data-act=lesson][data-id]").nth(6).wait_for()
    await shot("skema")
    await page.locator("dialog[open] .x").click()
    await page.locator("[data-act=pack-bag]").first.click()
    await page.locator("[data-act=pack-bag][aria-pressed=true]").first.wait_for()
    await page.locator("[data-act=lessons]").scroll_into_view_if_needed()
    await shot("skole")

    # Hente og bringe: lav en tur, og aflys den i morgen
    await page.locator("[data-act=rides]").click()
    dialog = page.locator("dialog[open]")
    await dialog.locator("[data-act=ride]").click()
    await dialog.locator("[name=name]").fill("Ida")
    await dialog.locator("[name=place]").fill("Børnehaven")
    await dialog.locator("[name=at]").fill("23:59")
    for box in await dialog.locator("[name=days]").all():
        await box.check(force=True)
    await shot("tur")
    await dialog.locator("button.go").click()
    await dialog.locator("[data-act=trip]").nth(1).click()
    await dialog.locator("[name=who]").select_option("off")
    await dialog.locator("button.go").click()
    await page.locator("[data-act=trip] s").wait_for()
    await page.locator("[data-act=rides]").scroll_into_view_if_needed()
    await shot("hente")

    # Medicin: skriv en ind, og tag den. Så en pakkeliste med det, der er i forvejen
    await page.locator("[data-act=pills]").click()
    await page.locator("dialog[open] [data-act=pill]").click()
    await page.locator("dialog[open] [name=name]").fill("Vitamin D")
    await page.locator("dialog[open] [name=dose]").fill("1 tablet")
    await page.locator("dialog[open] [name=left]").fill("4,5")
    await shot("medicin-ny")
    await page.locator("dialog[open] button.go").click()
    await page.locator("dialog[open] [data-act=pill][data-id]").first.wait_for()
    await shot("medicin")
    await page.locator("dialog[open] .x").click()
    await page.locator("[data-act=take-pill]").first.click()
    await page.locator("[data-act=take-pill][aria-pressed=true]").first.wait_for()
    # En huskeliste: kryds et punkt af på sedlen, og løs den. Den ligger så under Løst
    await page.locator("[data-act=new-list]").first.click()
    await page.locator("dialog[open] [name=name]").fill("Fødselsdag på lørdag")
    await page.locator("dialog[open] [name=text]").fill("- Køb gave\n- Bestil kage, 12 personer")
    assert await page.locator("dialog[open] [name=time]").is_hidden()
    day = await page.evaluate("new Date(Date.now() + 2 * 864e5).toISOString().slice(0, 10)")
    await page.locator("dialog[open] [name=day]").fill(day)
    await page.locator("dialog[open] [name=time]").fill("17:30")
    await shot("huskeliste-ny")
    await page.locator("dialog[open] button.go").click()
    await page.locator("dialog[open] .point", has_text="kage, 12").wait_for()
    await page.locator("dialog[open] [name=text]").fill("Pynt")
    await page.locator("dialog[open] [data-act=tick-point]").first.click()
    await page.locator("dialog[open] s").first.wait_for()  # det, man er ved at skrive, bliver
    assert await page.locator("dialog[open] [name=text]").input_value() == "Pynt"
    await page.locator("dialog[open] form .btn").first.click()
    await page.locator("dialog[open] .point", has_text="Pynt").wait_for()
    await shot("huskeliste")
    await page.locator("dialog[open] .x").first.click()
    await page.locator(".memo [data-act=tick-point]").nth(1).click()
    await page.locator(".memo s").nth(1).wait_for()
    await page.locator("[data-act=lists]").scroll_into_view_if_needed()
    await shot("huskeliste-kort")
    await page.locator("[data-act=lists]").click()
    await page.locator(".lanes [data-act=solve-list][data-on='1']").click()
    await page.locator(".lanes .memo.done", has_text="Fødselsdag").wait_for()
    assert await page.locator(".lanes .memo.done .point").count() == 3
    await shot("huskeliste-loest")
    await page.locator(".lanes .memo.done [data-act=solve-list]").click()
    await page.locator(".lanes [data-act=solve-list][data-on='1']").wait_for()
    # En, der gentager sig, kommer igen uden krydser
    await do("list", list={"name": "Hver fredag", "day": day, "every": "week", "text": "Vask"})
    weekly = page.locator(".lanes .memo:not(.done)", has_text="Hver fredag")
    await weekly.locator("[data-act=tick-point]").click()
    await weekly.locator("s").wait_for()
    await weekly.locator("[data-act=solve-list]").click()
    await page.locator(".lanes .memo.done", has_text="Hver fredag").wait_for()
    await weekly.locator("s").wait_for(state="detached")
    await shot("huskeliste-gentag")
    await page.locator("[data-act=view][data-id='']").click()
    await page.locator("[data-act=cases]").click()
    await page.locator("dialog[open] [data-act=new-case]").click()
    await page.locator("dialog[open] [name=name]").fill("Sommerhus")
    await shot("pakke-ny")
    await page.locator("dialog[open] button.go").click()
    ticks = page.locator("dialog[open] [data-act=tick-thing]")
    await ticks.first.wait_for()
    await page.locator("dialog[open] [name=text]").fill("Kikkert, kortspil")
    await ticks.first.click()
    await page.locator("dialog[open] s").first.wait_for()  # det, man er ved at skrive, bliver
    assert await page.locator("dialog[open] [name=text]").input_value() == "Kikkert, kortspil"
    await page.locator("dialog[open] button.go").click()
    await page.locator("dialog[open] .post", has_text="kortspil").wait_for()
    assert await page.locator("dialog[open] [name=text]").input_value() == ""
    await shot("pakkeliste")
    await page.locator("dialog[open] .x").first.click()
    await page.locator("[data-act=pills]").scroll_into_view_if_needed()
    await shot("medicin-kort")
    await page.goto(f"{base}/postmate?points", timeout=90000)
    await page.locator(".good").first.wait_for(timeout=60000)

    # Slet en standardvare, og hent den igen. 18+ er en hylde for sig
    await page.locator("[data-act=shop-shelf][data-id=adult]").click()
    await shot("voksen")
    await page.locator(".good [data-act=item]").first.click()
    await page.locator("dialog[open] .bad").click()
    await page.locator("dialog[open] .bad").click()
    await page.locator("dialog[open]").wait_for(state="hidden")
    await page.locator("[data-act=goods]").click()
    await page.locator("dialog[open]", has_text="1 er slettet").wait_for()
    await shot("standardvarer")
    await page.locator("dialog[open] .post [data-act=restore-goods]").click()
    await page.locator("dialog[open]", has_text="Alle standardvarer er i butikken").wait_for()
    await page.locator("dialog[open] .x").click()

    # Fælles opsparing
    await page.locator("[data-act=pot]").first.click()
    await page.locator("dialog[open] [name=name]").fill("En tur i Tivoli")
    await page.locator("dialog[open] [data-icon='🎡']").click()
    await page.locator("dialog[open] [name=price]").fill("40")
    await page.locator("dialog[open] button.go").click()
    await page.locator("[data-act=put]").click()
    await page.locator("dialog[open] [name=points]").fill("15")
    await page.locator("dialog[open] button.go").click()
    await page.locator(".pot", has_text="15 af 40").wait_for()
    # Et familiemål, hvor alles point tæller med
    await page.locator("[data-act=pot]").first.click()
    await page.locator("dialog[open] [name=name]").fill("En tur i biografen")
    await page.locator("dialog[open] [name=price]").fill("200")
    await page.locator("dialog[open] label:has([name=auto][value='1'])").click()
    await shot("familiemaal")
    await page.locator("dialog[open] button.go").click()
    await page.locator(".pot", has_text="0 af 200").wait_for()
    # Et ønske, der får en pris og kommer i butikken
    await page.locator("[data-act=wish]").last.click()
    await page.locator("dialog[open] [name=name]").fill("Slim")
    await page.locator("dialog[open] button.go").click()
    await page.locator("[data-act=wish-yes]").wait_for()
    await shot("opsparing")
    await page.locator("[data-act=wish-yes]").click()
    await page.locator("dialog[open] [name=price]").fill("37")
    await page.locator("dialog[open] button.go").click()
    await page.locator("[data-act=wish-yes]").wait_for(state="hidden")
    # Opgavepakker
    await page.locator("[data-act=view][data-id='1']").click()
    # En opgave, der skal laves nu. Kommentaren kan ses uden at åbne den
    await page.locator("[data-act=new-task]").first.click()
    await page.locator("dialog[open] [name=text]").fill("Luk vinduet")
    await page.locator("dialog[open] [name=quick][value=now]").check(force=True)
    await shot("opgave")
    await page.locator("dialog[open] button.go").click()
    urgent = page.locator(".task", has_text="Luk vinduet")
    await urgent.get_by_text("⚡ Nu").wait_for()
    await urgent.locator("[data-act=task]").click()
    await page.locator("dialog[open] [name=word]").fill("Det regner ind")
    await page.locator("dialog[open] form button").click()
    await urgent.get_by_text("Det regner ind").wait_for()
    await page.locator("dialog[open] .x").click()
    await shot("kommentar")
    await page.locator("[data-act=packs]").click()
    await shot("pakker")
    await page.locator("dialog[open] [data-act=pack]").first.click()
    await page.locator("dialog[open] [data-act=pack-row]").click()
    await page.locator("dialog[open] [name=text]").last.fill("Puds vinduer")
    await shot("pakke")
    await page.locator("dialog[open] button.go").click()
    await page.locator("dialog[open]", has_text="Puds vinduer").wait_for()
    await page.locator("[data-act=use-pack]").first.click()
    await page.locator("dialog[open] button.go").click()
    await page.locator("#main", has_text="Puds vinduer").wait_for()
    await page.locator("[data-act=view][data-id=points]").click()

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
    await page.locator("dialog[open] .x").first.click()
    await together(page, house, base, me, shot)
    await at_home(page, base, shot)
    await care(page, base, shot)
    # Er siden forladt, når svaret kommer, må en besked eller et vindue ikke give en fejl
    await page.evaluate("""() => {
        const el = document.createElement("postmate-card");
        const find = (root) => [...root.querySelectorAll("*")].flatMap((x) =>
            [x, ...(x.shadowRoot ? find(x.shadowRoot) : [])]);
        el._hass = find(document).find((x) => x.localName === "postmate-panel")._hass;
        el.toast("x"); el.open("<p>x</p>");
    }""")
