"""PostMate i Home Assistant: samler pakker, affald og aftaler og sender beskeder."""

from __future__ import annotations

import asyncio
import logging
import random
import secrets
import time
from collections.abc import Iterable, Mapping
from contextlib import suppress
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

from homeassistant.auth.models import User
from homeassistant.components.http.auth import async_sign_path
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify
from homeassistant.util.location import distance

from . import carriers, copies, hub, machines, mates, post, problems, sitter, sources, waste
from .book import MAX_TASKS, Book, BookError, barcode
from .const import (
    ANSWER,
    BACKUP,
    BAG,
    CANT,
    CARED,
    DOMAIN,
    FED,
    FILES,
    GIFT,
    KEEP,
    OUT,
    PANEL_URL,
    PILL,
    RIDE,
    SERVED,
    SIGNAL,
    SOLVED,
    STAR_NO,
    STAR_OK,
    STORAGE_KEY,
    STORAGE_VERSION,
    TASK_DONE,
)  # fmt: skip
from .fields import NOW
from .game import MAX_XP, PHOTO, level
from .gifts import same_person
from .goods import PRIVATE, STANDARD
from .message import carrier_of, read_mail
from .pills import LOW
from .speak import Speak, listed
from .trophies import TROPHIES
from .undo import Undo
from .votes import leaders
from .wishlist import Invitations

_LOGGER = logging.getLogger(__name__)
AHEAD = 45  # dage, der ses frem efter den næste tømning
PET_WAIT = timedelta(minutes=30)  # så længe er der til at sige, at dyret har fået mad
PILL_AGAIN = timedelta(minutes=30)  # er medicinen ikke taget, bliver der mindet igen én gang
PILL_LATE = timedelta(hours=2)  # derefter er det for sent at minde om den
CASE_HOUR = 18  # aftenen før turen, og når der spørges til en huskeliste
LIST_SOON = (timedelta(hours=1), timedelta(0))  # så længe før et klokkeslæt på en huskeliste
GAP = 2  # sekunder mellem to opslag, så fragtfirmaerne ikke bliver spurgt for hurtigt
VOTE_HOUR = 8  # her siges resultatet af det, der sluttede i nat
URGE_HOUR = 15  # så kan man nå pakkeshoppen på vej hjem
REGRET = timedelta(minutes=10)  # så længe kan et barn selv fjerne krydset ved en opgave
MAX_PHOTOS, LOOSE = 300, 3600  # sekunder, før et billede, ingen bruger, bliver slettet
SOON = (timedelta(minutes=30), timedelta(0))  # så længe før et klokkeslæt bliver der mindet om det
PAUSE = timedelta(minutes=10)  # nogle maskiner melder færdig flere gange i træk
NEAR = 400  # meter fra pakkeshoppen
NIGHT = range(6)  # timer, hvor der ikke bliver spurgt
SAY = {
    "backup": (
        "{parcels} pakker, {tasks} opgaver og {notes} sedler",
        "{parcels} parcels, {tasks} tasks and {notes} notes",
    ),
    "waste": ("Stil ud i aften: {what}", "Put out tonight: {what}"),
    "waste_text": ("Den bliver tømt i morgen.", "It is collected tomorrow."),
    "out": ("Stillet ud", "Put out"),
    "at_pickup_point": ("{name} er klar til afhentning", "{name} is ready to collect"),
    "out_for_delivery": ("{name} kommer i dag", "{name} arrives today"),
    "delivered": ("{name} er leveret", "{name} has been delivered"),
    "problem": ("Der er et problem med {name}", "There is a problem with {name}"),
    "returning": ("{name} er på vej retur", "{name} is being returned"),
    "parcel": ("Din pakke", "Your parcel"),
    "morning": ("I dag", "Today"),
    "collected": ("Tømmes i dag: {what}", "Collected today: {what}"),
    "filament": ("Det er filament", "It's filament"),
    "bottle": ("Det er en flaske", "It's a bottle"),
    "new": ("Det er en ny ting", "It's a new thing"),
    "task_new": ("Ny opgave til dig: {text}", "New task for you: {text}"),
    "task_for": ("Ny opgave til {who}: {text}", "New task for {who}: {text}"),
    "task_from": ("Fra {who}", "From {who}"),
    "task_day": ("Senest {day}", "Due {day}"),
    "task_time": ("Senest {day} kl. {time}", "Due {day} at {time}"),
    "now": ("Nu", "Now"),
    "now_line": ("⚡ Det skal gøres nu", "⚡ It needs doing now"),
    "now_all": ("⚡ Nu: {text}", "⚡ Now: {text}"),
    "at_time": ("kl. {time}", "at {time}"),
    "at_day": ("{day} kl. {time}", "{day} at {time}"),
    "soon": ("Om lidt, kl. {time}: {text}", "Soon, at {time}: {text}"),
    "its_time": ("Det er nu: {text}", "It's time: {text}"),
    "soon_text": ("Mangler stadig at blive gjort", "Still to be done"),
    "give_at": ("Skal gives {when}", "To be given {when}"),
    "give_now": ("⚡ Det skal gives nu", "⚡ It should be given now"),
    "task_done": ("Lavet: {text}", "Done: {text}"),
    "task_did": ("{who} har lavet den.", "{who} did it."),
    "task_closed": ("Den er lavet.", "It is done."),
    "tasks_today": ("Opgaver i dag", "Tasks today"),
    "task_late": ("{text} (skulle være lavet)", "{text} (overdue)"),
    "ask": ("{who} spørger", "{who} asks"),
    "ask_all": ("Opslagstavlen", "The notice board"),
    "ask_for": ("Til {who}: {title}", "For {who}: {title}"),
    "reply": ("Skriv et svar", "Write a reply"),
    "send": ("Send", "Send"),
    "vote_title": ("🗳️ {text}", "🗳️ {text}"),
    "vote_text": ("Stem på: {what}", "Vote for: {what}"),
    "vote_won": ("Det blev {what} med {n} stemmer.", "The result is {what} with {n} votes."),
    "vote_won1": ("Det blev {what} med 1 stemme.", "The result is {what} with 1 vote."),
    "vote_tie": ("Det står lige mellem {what}.", "It is a tie between {what}."),
    "vote_none": ("Ingen stemte.", "Nobody voted."),
    "replied": ("{who} svarer: {said}", "{who} replies: {said}"),
    "did": ("Lavet", "Done"),
    "dinner_you": ("Du laver aftensmad {day}", "You're making dinner {day}"),
    "dinner_by": ("{who} laver maden", "{who} is cooking"),
    "dinner_pick": ("Vælg selv retten i PostMate.", "Pick the dish yourself in PostMate."),
    "tonight": ("i dag", "today"),
    "on_day": ("den {day}", "on {day}"),
    "last_day": (
        "{name} skal hentes i dag, ellers bliver den sendt retur",
        "{name} must be collected today, or it is sent back",
    ),
    "two_days": ("{name} skal hentes inden {day}", "{name} must be collected by {day}"),
    "lying": ("{name} venter stadig på at blive hentet", "{name} is still waiting to be collected"),
    "last_today": ("Sidste dag i dag", "Last day today"),
    "last_by": ("Senest {day}", "By {day}"),
    "near": ("Du er tæt på pakkeshoppen", "You're near the parcel shop"),
    "near_text": ("Hent {names}", "Collect {names}"),
    "star_wait": ("{who} har lavet: {text}", "{who} did: {text}"),
    "star_text": ("Giv {n} point og {xp} XP", "Give {n} points and {xp} XP"),
    "star_ok": ("Godkend", "Approve"),
    "star_no": ("Ikke lavet", "Not done"),
    "star_waits": ("Mangler dit svar: {n}", "Waiting for your answer: {n}"),
    "star_yes": ("Godkendt: {text}", "Approved: {text}"),
    "star_got": ("Du fik {n} point og {xp} XP.", "You got {n} points and {xp} XP."),
    "star_again": ("Ikke godkendt endnu: {text}", "Not approved yet: {text}"),
    "star_try": (
        "Kig på den igen, og sig til, når den er lavet.",
        "Have another look, and tick it off when it's done.",
    ),
    "machine": (
        "Den første, der gør det, får {n} point.",
        "The first one to do it gets {n} points.",
    ),
    "machine_free": ("Hvem gør det?", "Who will do it?"),
    "away_waste": ("Bed en nabo stille ud: {what}", "Ask a neighbour to put out: {what}"),
    "away_waste_day": (
        "{day} bliver {what} tømt. Bed en nabo stille det ud.",
        "{what} is collected {day}. Ask a neighbour to put it out.",
    ),
    "away_parcels": (
        "{n} pakker er på vej eller venter: {names}. Bed en nabo hente dem.",
        "{n} parcels are coming or waiting: {names}. Ask a neighbour to collect them.",
    ),
    "away_tasks": ("Husets opgaver er på pause", "Household tasks are paused"),
    "home_tasks": ("Husets opgaver er i gang igen", "Household tasks are back on"),
    "tidy1": ("Støvsug til gæsterne", "Vacuum for the guests"),
    "tidy2": ("Gør toilettet rent", "Clean the toilet"),
    "tidy3": ("Tøm skraldespanden i køkkenet", "Empty the kitchen bin"),
    "tidy4": ("Dæk bord til {n}", "Set the table for {n}"),
    "board_full": (
        "Der er ikke plads til flere opgaver på tavlen",
        "There is no room for more tasks on the board",
    ),
    "tidied": ("{n} opgaver er lagt på tavlen", "{n} tasks added to the board"),
    "use_waste": ("Husk skraldespandene med {names}", "Remember the bins with {names}"),
    "use_calendars": ("Vis aftaler fra {names}", "Show events from {names}"),
    "use_weather": ("Vis vejret fra {name}", "Show the weather from {name}"),
    "v_waste": ("{day} bliver {what} tømt.", "{what} is collected {day}."),
    "v_no_waste": ("Jeg kender ingen tømmedage.", "I don't know any collection days."),
    "v_out": ("Godt. Så minder jeg dig ikke om det.", "Good. I won't remind you."),
    "v_parcels": ("Der er ingen pakker på vej.", "There are no parcels on the way."),
    "v_way": ("{names} er på vej", "On the way: {names}"),
    "v_tasks": ("I dag: {names}.", "Today: {names}."),
    "v_no_tasks": ("Der er ingen opgaver i dag.", "There are no tasks today."),
    "v_no_task": ("Den opgave kan jeg ikke finde.", "I can't find that task."),
    "v_did": ("Godt gået. {text} er lavet.", "Well done. {text} is done."),
    "v_note": ("Det hænger på opslagstavlen.", "It's on the notice board."),
    "v_no_note": ("Der er ikke plads på opslagstavlen.", "There is no room on the notice board."),
    "v_list": ("{text} står på huskelisten {name}.", "{text} is on the checklist {name}."),
    "v_which": ("Hvilken huskeliste? Der er {names}.", "Which checklist? There is {names}."),
    "v_no_list": ("Den huskeliste kan jeg ikke finde.", "I can't find that checklist."),
    "v_full": ("Der er ikke plads på huskelisten.", "There is no room on the checklist."),
    "list_own": ("Husk", "Remember"),
    "v_star": (
        "{who} har 1 point{money} og er på niveau {level}.",
        "{who} has 1 point{money} and is at level {level}.",
    ),
    "v_stars": (
        "{who} har {n} point{money} og er på niveau {level}.",
        "{who} has {n} points{money} and is at level {level}.",
    ),
    "v_no_kid": ("Det navn samler ikke point.", "That name doesn't collect points."),
    "level_up": ("Niveau {n}: {title}!", "Level {n}: {title}!"),
    "trophy": ("Nyt trofæ: {names}", "New trophy: {names}"),
    "keep_going": ("Godt gået! Du har nu {xp} XP.", "Well done! You now have {xp} XP."),
    "goal_met": ("I nåede ugens mål! 🎉", "You reached this week's goal! 🎉"),
    "dare_met": ("Du klarede ugens udfordring! 🎯", "You beat this week's challenge! 🎯"),
    "dare_text": ("{how}. +{n} point og {xp} XP", "{how}. +{n} points and {xp} XP"),
    "team_met": ("I klarede familiens udfordring! 🤝", "You beat the family challenge! 🤝"),
    "team_text": (
        "{how} sammen. +{n} point og {xp} XP til hver",
        "{how} together. +{n} points and {xp} XP each",
    ),
    "pill": ("💊 Husk {name}", "💊 Remember {name}"),
    "pill_who": ("💊 {who}: husk {name}", "💊 {who}: remember {name}"),
    "pill_quiet": ("💊 Husk medicin, {who}", "💊 Time for your medicine, {who}"),
    "pill_at": ("Kl. {time}", "At {time}"),
    "pill_taken": ("Taget", "Taken"),
    "pill_lasts": ("Der er til {n} dage endnu.", "There is enough for {n} more days."),
    "pill_last": ("Der er til 1 dag endnu.", "There is enough for 1 more day."),
    "pill_out": ("Der er ikke nok til i dag.", "There isn't enough for today."),
    "case_title": ("🧳 {name} {day}: {n} ting mangler", "🧳 {name} {day}: {n} things to pack"),
    "list_ask": ("🗒️ Har du husket {name}?", "🗒️ Have you remembered {name}?"),
    "list_due": ("Skal være klar {day}", "Due {day}"),
    "list_late": ("Skulle have været klar {day}", "Was due {day}"),
    "list_new": ("🗒️ Du har fået en huskeliste: {name}", "🗒️ You've been given a list: {name}"),
    "solved": ("Løst", "Done"),
    "case_one": ("🧳 {name} {day}: 1 ting mangler", "🧳 {name} {day}: 1 thing to pack"),
    "bag_title": ("Tasken til {who} {day}", "The bag for {who} {day}"),
    "bag_done": ("Pakket", "Packed"),
    "bag_with": ("{who} skal have {what} med", "{who} needs to bring {what}"),
    "v_bag": ("{who} skal have {what} med {day}.", "{who} needs to bring {what} {day}."),
    "v_no_bag": (
        "{who} skal ikke have noget særligt med {day}.",
        "{who} doesn't need to bring anything special {day}.",
    ),
    "v_no_who": ("Den person kender jeg ikke.", "I don't know that person."),
    "goal_text": ("{xp} XP sammen", "{xp} XP together"),
    "bought": ("{who} har købt: {what}", "{who} bought: {what}"),
    "pot_full": ("I nåede det! {what}", "You made it! {what}"),
    "pot_text": ("I har sparet {n} point op sammen", "You have saved up {n} points together"),
    "pot_all": (
        "Alles point talte med: {n} i alt",
        "Everyone's points counted: {n} in total",
    ),
    "bring": ("Bring {name}", "Drop off {name}"),
    "fetch": ("Hent {name}", "Pick up {name}"),
    "bring_who": ("Hvem bringer {name}?", "Who can drop off {name}?"),
    "fetch_who": ("Hvem henter {name}?", "Who can pick up {name}?"),
    "ride_title": ("🚗 {what} {time}", "🚗 {what} {time}"),
    "ride_mine": ("Jeg tager den", "I'll do it"),
    "ride_cant": ("Jeg kan ikke", "I can't"),
    "ride_none": ("Ingen har den endnu", "No one has it yet"),
    "ride_sorry": ("{who} kan ikke", "{who} can't make it"),
    "ride_yours": ("🚗 Den er din: {what} {time}", "🚗 It's yours: {what} {time}"),
    "ride_over": ("🚗 {who} tager den: {what} {time}", "🚗 {who} will do it: {what} {time}"),
    "ride_off": ("🚗 Aflyst: {what} {time}", "🚗 Cancelled: {what} {time}"),
    "v_ride": ("{who}: {what} klokken {time}", "{who}: {what} at {time}"),
    "v_no_ride": (
        "Der er ingen tur for {name} {day}.",
        "There is no drop-off or pick-up for {name} {day}.",
    ),
    "wished": ("{who} ønsker sig {what}", "{who} wishes for {what}"),
    "wished_text": ("Åbn butikken for at sætte en pris", "Open the shop to set a price"),
    "wish_on": ("Dit ønske er i butikken: {what}", "Your wish is in the shop: {what}"),
    "bought_text": ("For {n} point", "For {n} points"),
    "served": ("Givet", "Given"),
    "give": ("Du skal give: {what}", "Please give: {what}"),
    "give_for": ("{who} skal give: {what}", "{who} is to give: {what}"),
    "give_text": ("{who} har købt det for {n} point", "{who} bought it for {n} points"),
    "give_line": ("{what} til {who}", "{what} to {who}"),
    "give_wait": ("Mangler at blive givet: {n}", "Still to be given: {n}"),
    "got": ("Du har fået: {what}", "You got: {what}"),
    "secret": ("🔥 noget fra 18+", "🔥 something from 18+"),
    "refund": ("Du fik {n} point tilbage", "You got {n} points back"),
    "bonus": ("Bonus til dig: {what}", "A bonus for you: {what}"),
    "bonus_points": ("{n} point", "{n} points"),
    "return_soon": (
        "Skal {name} sendes retur? Fristen er {day}",
        "Sending {name} back? The deadline is {day}",
    ),
    "return_today": (
        "Sidste dag at fortryde {name}",
        "Last day to cancel {name}",
    ),
    "return_text": (
        "Giv butikken besked inden fristen. Tryk Beholder den, hvis den bliver.",
        "Tell the shop before the deadline. Tap Keeping it if it stays.",
    ),
    "keeping": ("Beholder den", "Keeping it"),
    "birthday": ("{name} har fødselsdag {day}", "{name}'s birthday is {day}"),
    "birthday_age": ("{name} fylder {age} {day}", "{name} turns {age} {day}"),
    "birthday_week": ("{name} har fødselsdag", "{name}'s birthday"),
    "birthday_age_week": ("{name} fylder {age}", "{name} turns {age}"),
    "birthday_text": ("Er gaven klar?", "Is the present ready?"),
    "gift_one": ("Der er skrevet 1 idé ned.", "There is 1 idea written down."),
    "gift_many": ("Der er skrevet {n} idéer ned.", "There are {n} ideas written down."),
    "pet_hungry": ("🐾 Har {name} fået mad?", "🐾 Has {name} been fed?"),
    "pet_fed": ("Har fået mad", "Has been fed"),
    "cared": ("Det er gjort", "It's done"),
    "call_vet": ("Ring til dyrlægen", "Call the vet"),
    "care_vaccine": ("vaccination", "vaccination"),
    "care_worm": ("ormekur", "worming"),
    "care_flea": ("loppe- og flåtmiddel", "flea and tick treatment"),
    "care_vet": ("dyrlæge", "vet"),
    "care_claws": ("klip kløer", "trim claws"),
    "care_other": ("pleje", "care"),
    "gift": ("Køb gave til {name}", "Buy a present for {name}"),
    "gift_task": ("Mind os om gaven", "Remind us about the present"),
    "worth": (", det er {cost}", ", worth {cost}"),
    "tomorrow": ("i morgen", "tomorrow"),
    "nothing": ("Der er ikke noget i kalenderen.", "There is nothing in the calendar."),
}

SENTENCES = {
    "waste": [
        "hvilken (spand|skraldespand) skal ud [i aften|i dag|i morgen]",
        "hvilke (spande|skraldespande) skal ud [i aften|i dag|i morgen]",
        "hvornår bliver (skraldet|affaldet|skraldespanden) (hentet|tømt)",
        "(which|what) (bin|bins) (goes|go) out [tonight|today|tomorrow]",
        "when is the (trash|garbage|rubbish|bin) collected",
    ],
    "out": [
        "(spanden|skraldespanden|spandene|skraldespandene) er (ude|stillet ud|sat ud)",
        "the (bin is|bins are|trash is) out",
    ],
    "parcels": [
        "er der [nogen|nogle] pakker [i dag|på vej]",
        "hvor er (min pakke|mine pakker|pakken)",
        "are there any parcels [today]",
        "where (is|are) my (parcel|parcels|package|packages)",
    ],
    "tasks": [
        "hvilke opgaver (er der|har vi|har jeg) [i dag]",
        "(what are|what're) the (tasks|chores) [today|for today]",
    ],
    "done": ["opgaven {task} er (lavet|færdig|klaret)", "the (task|chore) {task} is done"],
    "note": [
        "(skriv|sæt) {text} på (opslagstavlen|tavlen)",
        "(put|write) {text} on the (notice board|board)",
    ],
    "list": [
        "(skriv|sæt|tilføj) {text} på huskelisten [(til|om|for)] {name}",
        "(skriv|sæt|tilføj) {text} på huskelisten",
        "(put|add|write) {text} (on|to) the checklist (for|about) {name}",
        "(put|add|write) {text} (on|to) the checklist",
    ],
    "bag": [
        "hvad skal {who} have med [i skole] [i dag]",
        "what does {who} need to bring [to school] [today]",
    ],
    "bag_next": [
        "hvad skal {who} have med [i skole] i morgen",
        "what does {who} need to bring [to school] tomorrow",
    ],
    "ride": [
        "hvem (henter|bringer|afleverer) {name} [i dag]",
        "who (picks up|collects|drops off) {name} [today]",
        "who is (picking up|collecting|dropping off) {name} [today]",
    ],
    "ride_next": [
        "hvem (henter|bringer|afleverer) {name} i morgen",
        "who (picks up|collects|drops off) {name} tomorrow",
        "who is (picking up|collecting|dropping off) {name} tomorrow",
    ],
    "stars": [
        "hvor mange (stjerner|point|xp) har {who}",
        "how many (stars|points|xp) does {who} have",
    ],
}

# En leveret pakke kan være noget til en af de andre apps
UNPACK = {"printmate": "filament", "barmate": "bottle", "fixmate": "new"}
COLORS = ("#4a7fb5", "#c0563f", "#5d8a4e", "#a06cb0", "#c8963e", "#3f8f8a")
LEVELS = {"now": 0, "today": 1, "running": 2, "info": 3}

type PostMateEntry = ConfigEntry[PostMate]


def _short(value: Any) -> str:
    return " ".join(str(value or "").split())[:200]


class PostMate:
    def __init__(self, hass: HomeAssistant, entry: PostMateEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.book = Book()
        self.invitations = Invitations(self)
        self.regrets = Undo(
            lambda: self.book,
            (
                "tasks",
                "notes",
                "parcels",
                "birthdays",
                "returns",
                "shop",
                "stars",
                "tally",
                "won",
                "pots",
                "wishes",
                "packs",
                "machines",
                "dared",
                "teamed",
                "lessons",
                "pills",
                "cases",
                "lists",
                "gifts",
                "sick",
                "pets",
                "rides",
                "swaps",
            ),
        )
        self.folder = Path(hass.config.path(FILES))
        self._states: dict[str, str] = {}  # maskine -> det, den sidst svarede
        self._ran: dict[str, datetime] = {}  # maskine -> da den sidst blev færdig
        self.did: dict[str, datetime] = {}  # hvornår opgaverne blev lavet
        self.seen: Book | None = None  # en backup, der er set, men ikke valgt endnu
        self.store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._events: dict[str, list[dict[str, Any]]] = {}  # kalender -> aftaler
        self._late: set[str] = set()  # kalendere, der ikke svarede sidst
        self._track17: list[dict[str, Any]] = []
        self._rain: str | None = None
        self._pilled: dict[tuple[str, str], list[datetime]] = {}  # doser, der er mindet om
        self._fed: dict[tuple[str, str], datetime] = {}  # måltider, der er mindet om
        self._followed: dict[str, dict[str, Any]] = {}  # stregkode -> svar fra fragtfirmaet
        self._due: dict[str, datetime] = {}  # hvornår en pakke skal slås op igen
        self._pause: dict[str, tuple[datetime, int]] = {}  # firma -> (til, timer)
        self._following = asyncio.Lock()
        self._mailing = asyncio.Lock()
        self._bins_due: dict[str, datetime] = {}  # adressens id -> hvornår den skal hentes igen
        self._shift = timedelta(seconds=random.randrange(600))  # ikke alle hjem på én gang
        self._bins_late: set[str] = set()  # adresser, der ikke svarer
        self._http: Any = None
        self._clock = dt_util.utcnow()  # hertil er der set efter klokkeslæt
        self._soon: CALLBACK_TYPE | None = None
        self._near: set[tuple[str, str]] = set()  # (person, zone), når de er ved pakkeshoppen
        self._told: dict[str, str] = {}  # person -> den dag, de sidst fik besked ved shoppen
        self.speak = Speak(
            hass, "PostMate", SENTENCES, self.spoken, lambda: self.book.settings["voice"]
        )
        self._cooking: dict[str, str] = {}  # dag -> "busy" eller "failed", når retten skiftes

    async def load(self) -> None:
        self.book = Book(await self.store.async_load())
        self._ready_game()
        self.entry.async_on_unload(
            self.hass.bus.async_listen("state_changed", self._moved, event_filter=self._ours)
        )
        self.entry.async_on_unload(async_track_time_change(self.hass, self._minute, second=0))
        self.entry.async_on_unload(
            self.hass.bus.async_listen("mobile_app_notification_action", self._pressed)
        )
        self.entry.async_on_unload(self.hass.bus.async_listen("imap_content", self._mail))
        self.entry.async_on_unload(self.hass.bus.async_listen("wattmate_run_done", self._ran_out))
        for signal in (mates.APPS, mates.NEWS):
            self.entry.async_on_unload(async_dispatcher_connect(self.hass, signal, self._mates))
        self.entry.async_on_unload(self._forget_mates)
        await self.hass.async_add_executor_job(self._sweep)
        self.speak.listen()
        self.entry.async_on_unload(self.speak.stop)
        problems.Problems(self.hass, self.entry, self.problems)
        # Kalendere kan være langsomme og må ikke forsinke starten
        self.entry.async_create_background_task(self.hass, self._start(), "postmate fetch")

    def _ready_game(self) -> None:
        """Fyld butikken op, og giv trofæer for det, der er lavet før, der var trofæer."""
        self.book.stock(0 if self.danish else 1)
        for who in self.book.settings["players"]:
            self.book.check_won(who, self.today)

    def problems(self) -> problems.Found:
        """Det, der er galt lige nu, til Reparationer."""
        settings = self.book.settings
        chosen = [*settings["phones"], *(p["phone"] for p in settings["people"])]
        out = problems.phones(self.hass, chosen)
        if self._bins_late:
            out["bins"] = (problems.DAY, {})
        for calendar in self._late:
            state = self.hass.states.get(calendar)
            name = state.name if state else calendar
            out[f"calendar:{calendar}"] = (problems.DAY, {"name": name})
        for key, (_, hours) in self._pause.items():
            if hours >= 6:  # et enkelt nej er ikke et problem
                out[f"carrier:{key}"] = (problems.DAY, {"name": carriers.NAMES[key]})
        return out

    async def _start(self) -> None:
        await self.fetch()
        await self.follow()

    @property
    def http(self) -> Any:
        """Egen forbindelse, for nogle tjenester husker adressen i en cookie."""
        if self._http is None:
            self._http = async_create_clientsession(self.hass)
        return self._http

    @property
    def now(self) -> datetime:
        return dt_util.utcnow()

    @property
    def zone(self):
        return dt_util.get_default_time_zone()

    @property
    def local(self) -> datetime:
        return self.now.astimezone(self.zone)

    @property
    def today(self) -> date:
        return self.local.date()

    def say(self, key: str, **values: Any) -> str:
        danish = (self.hass.config.language or "en").startswith("da")
        return SAY[key][0 if danish else 1].format(**values)

    async def changed(self) -> None:
        """Gem, og fortæl det til skærme og enheder."""
        self.regrets.seal()
        self.speak.listen()
        await self.store.async_save(self.book.dump())
        self.tell()

    @callback
    def tell(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL)
        mates.news(self.hass, DOMAIN)

    # --- de andre Mate-apps ----------------------------------------------------------------

    def brief(self, user_id: str) -> list[str] | None:
        person = self.person(user_id)
        if not person:
            return None
        return [t["text"] for t in self.due() if person in self.turn(t)][:20]

    @callback
    def join(self) -> None:
        self.entry.async_on_unload(
            mates.join(
                self.hass,
                DOMAIN,
                "PostMate",
                f"/{PANEL_URL}",
                today=self.for_today,
                brief=self.brief,
                night=self.for_night,
                setup=self.setup,
                use_setup=self.use_setup,
                trip=self.trip,
                party=self.party,
                backup=self.save_backup,
                look_backup=self.look_backup,
                use_backup=self.use_backup,
                find=self.find,
                week=self.week,
                birthdays=self.birthdays,
                birth_dates=lambda: [
                    {"name": r["name"], "born": r["day"]}
                    for r in self.book.birthdays.values()
                    if r["year"]
                ],
                undo=self.undo,
                boss=self.boss,
            )
        )

    @callback
    def _mates(self, domain: str = "") -> None:
        """Noget er nyt i en anden app. Flere nyheder lige efter hinanden bliver til én."""
        if domain == DOMAIN or self._soon:
            return

        @callback
        def send(_now: datetime) -> None:
            self._soon = None
            async_dispatcher_send(self.hass, SIGNAL)

        self._soon = async_call_later(self.hass, 1, send)

    @callback
    def _forget_mates(self) -> None:
        if self._soon:
            self._soon()
            self._soon = None

    def for_today(self) -> list[dict[str, Any]]:
        """Affald og pakker til de andre apps. Koder kommer aldrig med."""
        rows = []
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        for row in self.waste():
            if row["day"] == tomorrow and tomorrow not in self.book.out:
                what = ", ".join(row["what"])
                rows.append({"id": "waste", "icon": "🗑️", "text": self.say("waste", what=what)})
        icons = {"at_pickup_point": "📦", "out_for_delivery": "🚚"}
        for row in self.parcels():
            if icon := icons.get(row["status"]):
                name = row["name"] or row["carrier"] or self.say("parcel")
                text = self.say(row["status"], name=name)
                left = row["until"] or "9999"
                note = self.say("last_today") if left <= self.today.isoformat() else ""
                if not note and left <= tomorrow:
                    note = self.say("last_by", day=self.day_name(left))
                note = note if row["status"] == "at_pickup_point" else ""
                rows.append({"id": row["id"], "icon": icon, "text": text, "note": note})
        rows += [
            {"id": task["id"], "icon": "⚡" if task["time"] == NOW else "☑️", "text": task["text"],
             "note": self.names(task), "when": at.isoformat() if (at := self.at(task)) else ""}
            for task in self.due()[:10]
        ]  # fmt: skip
        rows += [
            {"id": f"bag-{who}", "icon": "🎒", "text": self._bag_text(who, bags),
             "note": self.day_name(self.bag_day.isoformat())}
            for who, bags in self.book.bags(self.bag_day).items()
        ]  # fmt: skip
        rows += [
            {"id": f"case-{key}", "icon": "🧳", "text": self._case_text(key, len(left))[2:]}
            for key, left in self.book.unpacked(self.today, self.today + timedelta(days=1)).items()
        ]
        rows += [
            {"id": f"list-{key}", "icon": "🗒️", "text": self.book.lists[key]["name"],
             "note": self._list_due(key)}
            for key in self.book.missing(None, self.today + timedelta(days=1))
        ]  # fmt: skip
        rows += [
            {"id": f"ride-{ride['id']}", "icon": "🚗", "text": self._ride_text(ride),
             "note": self.name(ride["who"]) or self.say("ride_none"),
             "when": self._ride_at(ride).isoformat()}
            for ride in self.trips(self.today)
            if self._ride_at(ride) > self.now
        ]  # fmt: skip
        rows += [
            {"id": f"care-{care}", "icon": "🐾", "text": self._care_text(key, care)}
            for key, care in self.book.care_soon(self.today, 1)
        ]
        return [{**row, "level": "today", "url": f"/{PANEL_URL}"} for row in rows]

    def for_night(self) -> list[dict[str, Any]]:
        """Det, der skal ordnes, før man går i seng: skraldespand, tasker, kufferter og opgaver."""
        tasks = {t["id"] for t in self.due()}
        rows = [
            {k: row.get(k) or "" for k in ("icon", "text", "note")}
            for row in self.for_today()
            if row["id"] in tasks or row["id"].split("-")[0] in ("waste", "bag", "case")
        ]
        tomorrow = self.today + timedelta(days=1)
        rows += [
            {"icon": "🚗", "text": f"{self._ride_text(ride)} {self._ride_when(ride)}",
             "note": self.name(ride["who"]) or self.say("ride_none")}
            for ride in self.trips(tomorrow)
        ]  # fmt: skip
        return rows[:12]

    # --- hente og bringe -------------------------------------------------------------------

    def trips(self, day: date) -> list[dict[str, Any]]:
        """Dagens ture, der ikke er aflyst. Er I på rejse, er der ingen."""
        if self.book.away:
            return []
        return [r for r in self.book.rides_on(day) if not r["off"]]

    def _ride_at(self, ride: Mapping[str, Any]) -> datetime:
        return datetime.fromisoformat(f"{ride['day']}T{ride['at']}").replace(tzinfo=self.zone)

    def _ride_text(self, ride: Mapping[str, Any]) -> str:
        place = f" ({ride['place']})" if ride["place"] else ""
        return self.say(ride["what"], name=ride["name"]) + place

    def _ride_when(self, ride: Mapping[str, Any]) -> str:
        return self.when(f"{ride['day']}T{ride['at']}")

    def _drivers(self, but: str = "") -> list[str]:
        """De voksnes egne telefoner, eller de fælles, når ingen har en."""
        kids = self.book.settings["kids"]
        own = self._own_phones(w for w in self.own_phones() if w not in kids and w != but)
        mine = self._own_phones([but, *kids])
        return own or [p for p in self.book.settings["phones"] if p not in mine]

    async def _remind_rides(self, since: datetime, now: datetime) -> None:
        """Sig til i god tid til den, der har turen. Har ingen den, bliver alle voksne spurgt."""
        early = timedelta(minutes=self.book.settings["ride_early"])
        for ride in self.trips(self.today) if early else ():
            if not since < self._ride_at(ride) - early <= now:
                continue
            if ride["who"]:
                await self._push_ride(ride, self._phones_to(ride["who"], "")[1])
            else:
                await self._ask_ride(ride)

    async def remind_open_rides(self) -> None:
        """Aftenen før: de ture, ingen har."""
        for ride in self.trips(self.today + timedelta(days=1)):
            if not ride["who"]:
                await self._ask_ride(ride)

    async def _push_ride(self, ride: Mapping[str, Any], phones: list[str]) -> None:
        what = self.say(ride["what"], name=ride["name"])
        title = self.say("ride_title", what=what, time=self._ride_when(ride))
        actions = [{"action": f"{CANT}{ride['id']}:{ride['day']}", "title": self.say("ride_cant")}]
        await self._push(title, ride["place"] or self.name(ride["who"]) or "PostMate",
                         f"postmate-ride-{ride['id']}", actions, phones,
                         f"/{PANEL_URL}?rides=1", "now")  # fmt: skip

    async def _ask_ride(self, ride: Mapping[str, Any], but: str = "") -> None:
        """Spørg de andre voksne, om de kan tage turen."""
        title = self.say("ride_title", what=self.say(ride["what"] + "_who", name=ride["name"]),
                         time=self._ride_when(ride))  # fmt: skip
        name = self.name(but)
        text = self.say("ride_sorry", who=name) if name else self.say("ride_none")
        actions = [{"action": f"{RIDE}{ride['id']}:{ride['day']}", "title": self.say("ride_mine")}]
        await self._push(title, " · ".join(x for x in (text, ride["place"]) if x),
                         f"postmate-ride-{ride['id']}", actions, self._drivers(but),
                         f"/{PANEL_URL}?rides=1", "now")  # fmt: skip

    async def swap_ride(self, key: Any, day: Any, who: Any, by: str) -> None:
        """En anden tager turen den dag. Dem, det angår, får besked."""
        old = self.book.ride_on(key, day, self.today)
        new = self.book.swap_ride(key, day, who, self.today)
        await self.changed()
        if (new["who"], new["off"]) == (old["who"], old["off"]) or self.book.away:
            return
        if not new["who"] and not new["off"]:
            await self._ask_ride(new, by or old["who"])
            return
        what, time = self.say(new["what"], name=new["name"]), self._ride_when(new)
        told = {new["who"]: "ride_yours", old["who"]: "ride_over"} if new["who"] else {
            old["who"]: "ride_off"
        }  # fmt: skip
        for person, line in told.items():
            if person and person != by:
                title = self.say(line, who=self.name(new["who"]) or "?", what=what, time=time)
                await self._push(title, new["place"] or "PostMate", f"postmate-ride-{key}",
                                 phones=self._own_phones([person]),
                                 url=f"/{PANEL_URL}?rides=1")  # fmt: skip

    async def _ride_pressed(self, action: str, by: str) -> None:
        """Knapperne på beskeden. Det første svar gælder."""
        take = action.startswith(RIDE)
        key, _, day = action.removeprefix(RIDE if take else CANT).partition(":")
        ride = self.book.ride_on(key, day, self.today)
        if take and by and not ride["who"] and not ride["off"]:
            await self.swap_ride(key, day, by, by)
        elif take and by and ride["who"] not in ("", by):
            what = self.say(ride["what"], name=ride["name"])
            title = self.say("ride_over", who=self.name(ride["who"]) or "?", what=what,
                             time=self._ride_when(ride))  # fmt: skip
            await self._push(title, ride["place"] or "PostMate", f"postmate-ride-{key}",
                             phones=self._own_phones([by]),
                             url=f"/{PANEL_URL}?rides=1")  # fmt: skip
        elif not take and ride["who"] and by in ("", ride["who"]):
            await self.swap_ride(key, day, "", by)

    @property
    def bag_day(self) -> date:
        """Om formiddagen gælder det dagens taske. Efter middag er det den til i morgen."""
        late = self.now.astimezone(self.zone).hour >= 12
        return self.today + timedelta(days=1) if late else self.today

    def _bag_text(self, who: str, rows: list[dict[str, Any]]) -> str:
        what = listed(list(dict.fromkeys(r["bag"] for r in rows)), self.danish)
        return self.say("bag_with", who=self.name(who) or who, what=what)

    def find(self) -> list[dict[str, Any]]:
        """Alt, man kan søge i fra ✨-menuen. Et pakkenummer kan findes, men vises ikke."""
        url = f"/{PANEL_URL}"
        rows = [
            {"icon": "📦", "text": self._name(p), "note": p["carrier"], "words": p["number"],
             "url": f"{url}?parcel={quote(p['id'])}"}
            for p in self.parcels()
        ]  # fmt: skip
        rows += [
            {"icon": "☑️", "text": t["text"], "note": self.names(t), "words": t["note"],
             "url": f"{url}?task={t['id']}"}
            for t in self.book.all_tasks()
        ]  # fmt: skip
        rows += [
            {"icon": "📌", "text": n["text"], "note": self.name(n["by"]), "url": f"{url}?note={k}"}
            for k, n in self.book.notes.items()
        ]
        rows += [
            {"icon": "🎂", "text": b["name"], "note": self.day_name(b["day"]), "url": url}
            for b in self.book.next_birthdays(self.today)
        ]
        rows += [
            {"icon": "🎒", "text": r["name"], "note": self.name(r["who"]), "words": r["bag"],
             "url": f"{url}?school=1"}
            for r in self.book.lessons.values()
        ]  # fmt: skip
        rows += [
            {"icon": "🚗", "text": self._ride_text(r), "note": self.name(r["who"]),
             "url": f"{url}?rides=1"}
            for r in self.book.rides.values()
        ]  # fmt: skip
        rows += [  # medicin er privat og kan ikke søges frem
            {"icon": "🧳", "text": c["name"], "words": " ".join(t["text"] for t in c["things"]),
             "url": f"{url}?case={k}"}
            for k, c in self.book.cases.items()
        ]  # fmt: skip
        rows += [
            {"icon": "🗒️", "text": r["name"], "words": " ".join(t["text"] for t in r["things"]),
             "note": self.say("solved") if r["done"] else self._list_due(k),
             "url": f"{url}?list={k}"}
            for k, r in self.book.lists.items()
        ]  # fmt: skip
        # Gaveidéer og sygedage er private som medicinen
        rows += [
            {"icon": "🐾", "text": p["name"], "words": f"{p['food']} {p['vet']} {p['note']}",
             "url": f"{url}?pets=1"}
            for p in self.book.pets.values()
        ]  # fmt: skip
        return rows

    def birthdays(self) -> list[dict[str, Any]]:
        """Den næste uges fødselsdage, så de andre apps kan foreslå kage og drinks."""
        rows = []
        for row in self.book.next_birthdays(self.today):
            if (days := (date.fromisoformat(row["day"]) - self.today).days) > 7:
                continue
            key = "birthday_age" if row["age"] else "birthday"
            text = self.say(key, name=row["name"], age=row["age"], day=self.day_name(row["day"]))
            keep = {k: row[k] for k in ("id", "name", "age", "day")}
            rows.append({**keep, "days": days, "text": text})
        return rows

    def week(self) -> list[dict[str, Any]]:
        """Det, der kommer de næste syv dage, til ugens overblik."""
        last = (self.today + timedelta(days=7)).isoformat()
        rows = [{"icon": "🗑️", "text": ", ".join(w["what"]), "day": w["day"]} for w in self.waste()]
        before: set[tuple[str, str]] = set()
        for event in self.events(8):
            key, day = event["title"].casefold(), date.fromisoformat(event["day"])
            going = event["all_day"] and (key, (day - timedelta(days=1)).isoformat()) in before
            before.add((key, event["day"]))
            if key and not going:  # en ferie står kun på den første dag
                rows.append({"icon": "📅", "text": event["title"], "day": event["day"],
                             "time": event["from"]})  # fmt: skip
        rows += [
            {"icon": "☑️", "text": t["text"], "day": t["day"]}
            for t in self.book.all_tasks()
            if t["day"] and not t["done"]
        ]
        rows += [
            {"icon": "🗒️", "text": r["name"], "day": r["day"]}
            for r in self.book.lists.values()
            if r["day"] and not r["done"]
        ]
        rows += [
            {"icon": "🧳", "text": c["name"], "day": c["day"]}
            for c in self.book.cases.values()
            if c["day"] >= self.today.isoformat()
        ]
        for row in self.book.next_birthdays(self.today):
            key = "birthday_age" if row["age"] else "birthday"
            text = self.say(key + "_week", name=row["name"], age=row["age"])
            rows.append({"icon": "🎂", "text": text, "day": row["day"]})
        for row in self.book.open_returns(self.today):
            name = row["name"] or row["shop"] or self.say("parcel")
            text = self.say("return_today", name=name)
            rows.append({"icon": "↩️", "text": text, "day": row["last"]})
        for key, care in self.book.care_soon(self.today):
            row = self.book.care(key, care)
            rows.append({"icon": "🐾", "text": self._care_text(key, care), "day": row["day"]})
        for day in (self.today + timedelta(days=n) for n in range(8)):
            rows += [
                {"icon": "🎒", "text": self._bag_text(who, bags), "day": day.isoformat()}
                for who, bags in self.book.bags(day).items()
            ]
            for ride in self.trips(day):
                who = self.name(ride["who"]) or self.say("ride_none")
                rows.append({"icon": "🚗", "text": f"{self._ride_text(ride)}: {who}",
                             "day": ride["day"], "time": ride["at"]})  # fmt: skip
        return [r for r in rows if r["day"] <= last]

    def day_name(self, day: str) -> str:
        """ "i dag", "i morgen" eller "den 3/1" """
        if day == self.today.isoformat():
            return self.say("tonight")
        if day == (self.today + timedelta(days=1)).isoformat():
            return self.say("tomorrow")
        return self.say("on_day", day=f"{int(day[8:])}/{int(day[5:7])}")

    @property
    def danish(self) -> bool:
        return (self.hass.config.language or "en").startswith("da")

    # --- rejse og gæster -------------------------------------------------------------------

    def _name(self, parcel: Mapping[str, Any]) -> str:
        return parcel["name"] or parcel["carrier"] or self.say("parcel")

    async def trip(self, on: bool, back: date | None = None) -> list[str]:
        """Sig, hvad en nabo skal hjælpe med, og lad opgaverne vente."""
        tasks = self.book.settings["tasks"]
        if not on:
            self.book.away = None
            await self.changed()
            return [self.say("home_tasks")] if tasks and self.book.tasks else []
        self.book.away = {"back": back.isoformat() if back else None}
        await self.changed()
        lines = []
        end = back.isoformat() if back else (self.today + timedelta(days=14)).isoformat()
        for row in self.waste():
            if self.today.isoformat() < row["day"] <= end:
                what = listed(row["what"], self.danish)
                line = self.say("away_waste_day", day=self.day_name(row["day"]), what=what)
                lines.append(line[:1].upper() + line[1:])
        names = [self._name(p) for p in self.parcels() if p["status"] != "delivered"]
        if names:
            text = listed(names[:8], self.danish)
            lines.append(self.say("away_parcels", n=len(names), names=text))
        for key, left in self.book.unpacked(self.today, self.today + timedelta(days=7)).items():
            lines.append(self._case_text(key, len(left))[2:])
        return lines + ([self.say("away_tasks")] if tasks and self.book.tasks else [])

    async def party(self, data: Mapping[str, Any]) -> list[str]:
        """Læg det, der skal gøres, før gæsterne kommer, på tavlen."""
        if not data.get("tidy") or not self.book.settings["tasks"]:
            return []
        count = int(data.get("adults") or 0) + int(data.get("children") or 0)
        have = {t["text"] for t in self.book.tasks.values() if not t["done"]}
        texts = [self.say(f"tidy{i}", n=count) for i in (1, 2, 3)]
        if count:
            texts.append(self.say("tidy4", n=count))
        new = [t for t in texts if t not in have]
        if not new:
            return []
        day = self.today.isoformat()
        try:
            self.book.save_task({"text": "\n".join(new), "day": day}, "", self.today)
        except BookError:
            return [self.say("board_full")]
        await self.changed()
        return [self.say("tidied", n=len(new))]

    # --- kom i gang ------------------------------------------------------------------------

    def setup(self) -> list[dict[str, Any]]:
        """Det, PostMate selv har fundet i Home Assistant."""
        settings, found, rows = self.book.settings, self.suggest(), []

        def name(entity: str) -> str:
            state = self.hass.states.get(entity)
            return str(state.name) if state else entity

        def add(key: str, icon: str, text: str, ids: Any, done: bool) -> None:
            if ids or done:
                rows.append({"id": key, "icon": icon, "text": text, "done": done, "value": ids})

        bins = found["auto"]["ids"]
        text = self.say("use_waste", names=listed([name(i) for i in bins], self.danish))
        have = bool(settings["waste"] or settings["addresses"] or settings["plans"])
        add("waste", "🗑️", text, bins, have)
        cals = [c["id"] for c in found["calendars"] if not c["waste"]][:8]
        text = self.say("use_calendars", names=listed([name(i) for i in cals], self.danish))
        add("calendars", "📅", text, cals, bool(settings["calendars"]))
        sky = sorted(s.entity_id for s in self.hass.states.async_all("weather"))
        text = self.say("use_weather", name=name(sky[0])) if sky else ""
        add("weather", "🌤️", text, sky[:1], bool(settings["weather"]))
        return [*rows, *hub.setup_rows(self.hass, self.danish, {"phones": settings["phones"]})]

    async def use_setup(self, ids: list[str]) -> None:
        new: dict[str, Any] = {}
        for row in self.setup():
            if row["done"] or row["id"] not in ids:
                continue
            if row["id"] == "calendars":
                new["calendars"] = [
                    {"id": c, "color": COLORS[i % len(COLORS)]} for i, c in enumerate(row["value"])
                ]
            elif row["id"] == "weather":
                new["weather"] = row["value"][0]
            else:
                new[row["id"]] = row["value"]
        self.book.set_settings(new)
        await self.changed()
        await self.refresh()

    # --- stemme ----------------------------------------------------------------------------

    async def spoken(self, what: str, slots: dict[str, str]) -> str:
        if what == "waste":
            rows = [r for r in self.waste() if r["day"] > self.today.isoformat()]
            if not rows:
                return self.say("v_no_waste")
            names = listed(rows[0]["what"], self.danish)
            return self.say("v_waste", day=self.day_name(rows[0]["day"]), what=names)
        if what == "out":
            self.book.put_out((self.today + timedelta(days=1)).isoformat())
            await self.changed()
            return self.say("v_out")
        if what == "parcels":
            lines, way = [], []
            for row in self.parcels():
                if row["status"] in ("registered", "in_transit"):
                    way.append(self._name(row))
                elif row["status"] in SAY:
                    lines.append(self.say(row["status"], name=self._name(row)))
            if way:
                lines.append(self.say("v_way", names=listed(way[:8], self.danish)))
            return f"{'. '.join(lines[:8])}." if lines else self.say("v_parcels")
        if what == "tasks":
            names = [t["text"] for t in self.due()][:10]
            if not names:
                return self.say("v_no_tasks")
            return self.say("v_tasks", names=listed(names, self.danish))
        if what == "done":
            wanted = slots.get("task", "").casefold()
            rows = [t for t in self.book.all_tasks() if not t["done"]]
            hits = [t for t in rows if wanted and wanted in t["text"].casefold()]
            if not hits:
                return self.say("v_no_task")
            await self.move_task(hits[0]["id"], "done", "")
            return self.say("v_did", text=hits[0]["text"])
        if what == "note":
            try:
                text = slots.get("text", "")
                await self.add_note({"text": text[:1].upper() + text[1:]}, "")
            except BookError:
                return self.say("v_no_note")
            return self.say("v_note")
        if what == "list":
            return await self._say_list(slots.get("text", ""), slots.get("name", ""))
        if what in ("bag", "bag_next"):
            day = self.bag_day if what == "bag" else self.today + timedelta(days=1)
            pupils = dict.fromkeys(row["who"] for row in self.book.lessons.values())
            asked = slots.get("who", "")
            who = next((w for w in pupils if same_person(asked, self.name(w))), None)
            if who is None:
                return self.say("v_no_who")
            bags = [r["bag"] for r in self.book.school_day(day) if r["who"] == who and r["bag"]]
            when = self.day_name(day.isoformat())
            if not bags:
                return self.say("v_no_bag", who=self.name(who), day=when)
            things = listed(list(dict.fromkeys(bags)), self.danish)
            return self.say("v_bag", who=self.name(who), what=things, day=when)
        if what in ("ride", "ride_next"):
            return self._say_ride(slots.get("name", ""), what == "ride_next")
        wanted = slots.get("who", "").casefold()
        for kid in self.book.settings["players"]:
            if wanted and same_person(wanted, self.name(kid)):
                stars, value = self.book.balance(kid), self.book.settings["star_value"]
                cost = f"{stars * value:.2f} {self.hass.config.currency}"
                if self.danish:
                    cost = cost.replace(".", ",")
                money = self.say("worth", cost=cost) if value else ""
                key = "v_star" if stars == 1 else "v_stars"
                at = level(self.book.measure(kid, self.today)["xp"])
                return self.say(key, who=self.name(kid), n=stars, money=money, level=at)
        return self.say("v_no_kid")

    def _say_ride(self, name: str, tomorrow: bool) -> str:
        day, wanted = self.today + timedelta(days=int(tomorrow)), name.casefold().strip()
        rows = [r for r in self.trips(day) if wanted and wanted in r["name"].casefold()]
        if not rows:
            return self.say("v_no_ride", name=name, day=self.day_name(day.isoformat()))
        lines = [
            self.say("v_ride", who=self.name(r["who"]) or self.say("ride_none"),
                     what=self._ride_text(r), time=r["at"])
            for r in rows
        ]  # fmt: skip
        return f"{'. '.join(lines)}."

    async def _say_list(self, text: str, wanted: str) -> str:
        """Et punkt på en huskeliste med stemmen. Er der flere, skal man sige, hvilken."""
        rows = {k: r["name"] for k, r in self.book.lists.items() if not r["done"]}
        want = wanted.casefold()
        hits = [k for k, name in rows.items() if want == name.casefold()]
        hits = hits or [k for k, name in rows.items() if want in name.casefold()]
        if wanted and not hits:
            return self.say("v_no_list")
        if len(hits) > 1:
            names = listed([rows[k] for k in hits[:8]], self.danish)
            return self.say("v_which", names=names)
        said = text[:1].upper() + text[1:]
        try:
            if hits:
                self.book.add_points(key := hits[0], said)
            else:
                key = self.book.save_list({"name": self.say("list_own"), "text": said}, "")
        except BookError:
            return self.say("v_full")
        await self.changed()
        return self.say("v_list", text=said, name=self.book.lists[key]["name"])

    def overview(self) -> list[dict[str, Any]]:
        """Det, de andre apps har til i dag, med det vigtigste først."""
        if not self.book.settings["overview"]:
            return []
        rows = []
        dinner = self.dinner()
        tonight = dinner[0]["cook"] if dinner else ""
        for app, found in mates.ask(self.hass, "today", DOMAIN).items():
            for row in found:
                if row.get("text"):
                    if (app, row.get("id")) == ("menumate", "dinner") and tonight:
                        who = self.say("dinner_by", who=tonight)
                        row["note"] = " · ".join(filter(None, (who, row.get("note"))))
                    keep = ("icon", "text", "note", "when", "url", "entity")
                    level = row.get("level") if row.get("level") in LEVELS else "info"
                    data = {k: row.get(k) or "" for k in keep}
                    rows.append(
                        {**data, "id": f"{app}:{row.get('id')}", "app": app, "level": level}
                    )
        return sorted(rows, key=lambda r: (LEVELS[r["level"]], r["when"] or "9999"))[:30]

    def unpack(self, parcel: Mapping[str, Any]) -> list[dict[str, str]]:
        """Hvor en leveret pakke kan høre til: kun de apps, der er her."""
        here = mates.apps(self.hass, DOMAIN)
        found = []
        for app, kind in UNPACK.items():
            if app in here:
                new = {"new": parcel["name"] or ""}
                if app == "fixmate" and parcel.get("from"):
                    new["shop"] = parcel["from"]
                url = f"{here[app]['url']}?{urlencode(new, quote_via=quote)}"
                found.append({"app": app, "kind": kind, "url": url})
        return found

    def dinner(self) -> list[dict[str, Any]]:
        """MenuMates aftensmad. Tom, hvis den er slået fra, eller MenuMate ikke er her."""
        if not self.book.settings["dinner"]:
            return []
        rows = mates.ask(self.hass, "dinner", DOMAIN).get("menumate", [])
        here = {s.entity_id: str(s.name) for s in self.hass.states.async_all("person")}
        return [
            {
                **row,
                "who": next((k for k, name in here.items() if same_person(name, row["cook"])), ""),
                "state": self._cooking.get(row["day"], ""),
            }
            for row in rows
        ]

    async def set_dinner(self, raw: Mapping[str, Any], by: str) -> None:
        """Vælg kokken eller en anden ret. En ny ret kan tage et minut, så skærmen venter ikke."""
        row = next((r for r in self.dinner() if r["day"] == raw["day"]), None)
        if row is None:
            raise BookError("dinner")
        want: dict[str, Any] = {"day": row["day"]}
        if "cook" in raw:
            want["cook"] = _short(raw["cook"])
            if await mates.call(self.hass, "menumate", "set_dinner", want) is None:
                raise BookError("dinner")
            new = next((r for r in self.dinner() if r["day"] == row["day"]), row)
            if new["who"] and new["who"] not in (by, row["who"]):
                self._tell_cook(new)
            self.tell()
            return
        if self.book.settings["dinner_own"] and row["who"] and row["who"] != by:
            raise BookError("not_cook")
        if self._cooking.get(row["day"]) == "busy" or not row["can_change"]:
            raise BookError("dinner")
        want["dish" if raw.get("dish") else "wish"] = _short(raw.get("dish") or raw.get("wish"))
        self._cooking[row["day"]] = "busy"
        self.tell()
        self.entry.async_create_background_task(self.hass, self._cook(want), "postmate dinner")

    async def _cook(self, want: dict[str, Any]) -> None:
        done = None
        try:
            done = await mates.call(self.hass, "menumate", "set_dinner", want)
        finally:
            self._cooking.pop(want["day"], None)
            if done is None:
                self._cooking[want["day"]] = "failed"
            self.tell()

    @callback
    def _tell_cook(self, row: Mapping[str, Any]) -> None:
        """Den, der har fået rollen af en anden, får det at vide på sin egen telefon."""
        day = date.fromisoformat(row["day"])
        when = (
            self.say("tonight")
            if day == self.today
            else self.say("on_day", day=f"{day.day}/{day.month}")
        )
        lines = [row["dish"], self.say("dinner_pick") if row["can_change"] else ""]
        phones = self._own_phones([row["who"]])
        title, text = self.say("dinner_you", day=when), "\n".join(filter(None, lines))
        self._later(title, text, "postmate-dinner", None, phones, row["day"], "dinner")

    async def guests(self) -> bool:
        """Gæsteknappen: MenuMate laver resten. Det tager lidt tid, så der bliver ikke ventet."""
        if not mates.has(self.hass, "menumate", "guests"):
            return False
        job = self.entry.async_create_background_task(
            self.hass, mates.call(self.hass, "menumate", "guests", {}), "postmate guests"
        )
        done, _ = await asyncio.wait({job}, timeout=2)
        return not done or job.result() is not None

    # --- hent ------------------------------------------------------------------------------

    async def fetch(self) -> None:
        """Hent aftaler, tømmedage, 17TRACK og vejr. En, der fejler, stopper ikke de andre."""
        settings = self.book.settings
        wanted = [c["id"] for c in settings["calendars"]]
        wanted += [w for w in settings["waste"] if w.startswith("calendar.")]
        self._events = {k: v for k, v in self._events.items() if k in wanted}
        self._late &= set(wanted)
        for calendar in dict.fromkeys(wanted):
            await self._fetch_calendar(calendar)
        await self._fetch_track17()
        await self._fetch_weather()
        await self._fetch_bins()
        self.tell()

    async def refresh(self) -> None:
        """Efter nye indstillinger skal alt hentes nu, også når det lige har fejlet."""
        self._bins_due, self._bins_late = {}, set()
        await self.fetch()
        await self.check_parcels()

    async def _ask(self, domain: str, service: str, data: dict[str, Any]) -> Any:
        try:
            return await self.hass.services.async_call(
                domain, service, data, blocking=True, return_response=True
            )
        except (HomeAssistantError, ValueError, KeyError) as err:
            _LOGGER.debug("%s.%s svarede ikke: %s", domain, service, type(err).__name__)
        except Exception as err:  # noqa: BLE001 - en andens integration må ikke stoppe skærmen
            _LOGGER.debug("%s.%s fejlede: %s", domain, service, type(err).__name__)
        return None

    async def _fetch_calendar(self, calendar: str) -> None:
        first = dt_util.start_of_local_day()
        answer = await self._ask(
            "calendar",
            "get_events",
            {
                "entity_id": calendar,
                "start_date_time": first.isoformat(),
                "end_date_time": (first + timedelta(days=AHEAD)).isoformat(),
            },
        )
        rows = ((answer or {}).get(calendar) or {}).get("events")
        if isinstance(rows, list):
            self._events[calendar] = rows
            self._late.discard(calendar)
        else:  # behold det, vi havde
            self._late.add(calendar)

    async def _fetch_track17(self) -> None:
        rows: list[dict[str, Any]] = []
        for entry in self.hass.config_entries.async_loaded_entries("seventeentrack"):
            ask = {"config_entry_id": entry.entry_id}
            answer = await self._ask("seventeentrack", "get_packages", ask)
            rows += sources.track17((answer or {}).get("packages"))
        self._track17 = rows

    async def _fetch_weather(self) -> None:
        self._rain = None
        if weather := self.book.settings["weather"]:
            ask = {"entity_id": weather, "type": "hourly"}
            answer = await self._ask("weather", "get_forecasts", ask)
            forecast = ((answer or {}).get(weather) or {}).get("forecast")
            self._rain = sources.rain(forecast, self.now)

    async def _fetch_bins(self) -> None:
        """Kommunens tømmedage to gange i døgnet. Går det galt, bliver de gamle stående."""
        places = {p["id"]: p["town"] for p in self.book.settings["addresses"]}
        self.book.bins = {k: days for k, days in self.book.bins.items() if k in places}
        self._bins_due = {k: due for k, due in self._bins_due.items() if k in places}
        self._bins_late &= places.keys()
        got = False
        for place, town in places.items():
            fresh = place not in self.book.bins
            if self.now < self._bins_due.get(place, self.now) and not (
                fresh and place not in self._bins_late
            ):
                continue
            try:
                rows = await waste.collections(self.http, town, place, self.today, first=fresh)
            except waste.WasteError as err:
                _LOGGER.warning("Tømmedagene kunne ikke hentes: %s", err)
                self._bins_due[place] = self.now + timedelta(hours=1)
                self._bins_late.add(place)
                continue
            self._bins_late.discard(place)
            self._bins_due[place] = self.now + timedelta(hours=12) + self._shift
            self.book.bins[place] = [[d.isoformat(), n] for d, n in rows]
            got = True
        if got:
            await self.store.async_save(self.book.dump())

    async def find_address(self, raw: dict[str, Any]) -> list[dict[str, str]]:
        words = [str(raw[k]).strip()[:80] for k in ("town", "post", "street", "number")]
        try:
            return await waste.search(self.http, *words)
        except (waste.WasteError, AttributeError, KeyError, TypeError) as err:
            _LOGGER.warning("Adressen kunne ikke slås op: %s", type(err).__name__)
            raise BookError("lookup") from err

    # --- følg pakkerne ---------------------------------------------------------------------

    async def follow(self) -> None:
        """Slå de pakker op, det er tid til. En ad gangen og med luft imellem."""
        if not self.book.settings["track"] or self._following.locked():
            return
        asked = False
        async with self._following:
            for mine in list(self.book.parcels.values()):
                code, key = barcode(mine["number"]), carriers.key_of(mine["carrier"])
                if not code or key is None or mine["status"] == "delivered":
                    continue
                if self.now < self._due.get(code, self.now):
                    continue
                if key in self._pause and self.now < self._pause[key][0]:
                    continue
                if asked:
                    await asyncio.sleep(GAP)
                asked = True
                await self._look_up(code, key)
        if asked:
            await self.check_parcels()
            self.tell()

    async def _look_up(self, code: str, key: str) -> None:
        try:
            row = await carriers.FOLLOW[key](self.http, code, self.zone)
        except carriers.CarrierError as err:
            hours = min(6, self._pause.get(key, (self.now, 0))[1] * 2 or 1)
            self._pause[key] = (self.now + timedelta(hours=hours), hours)
            _LOGGER.debug("%s svarede ikke: %s", key, err)
            return
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            self._pause[key] = (self.now + timedelta(hours=6), 6)
            _LOGGER.warning("%s svarer anderledes end før: %s", key, type(err).__name__)
            return
        self._pause.pop(key, None)
        wait = 120  # minutter, når firmaet ikke kender nummeret endnu
        if row:
            self._followed[code] = row
            wait = 15 if row["status"] == "out_for_delivery" else 40
        self._due[code] = self.now + timedelta(minutes=wait)

    # --- det samlede billede ---------------------------------------------------------------

    def found_parcels(self) -> list[dict[str, Any]]:
        """Pakker på vej til huset fra alle sensorer med det fælles format, og fra 17TRACK."""
        rows: list[dict[str, Any]] = []
        for state in self.hass.states.async_all("sensor"):
            if "parcels" in state.attributes and "outgoing" not in state.entity_id:
                rows += sources.parcels(state.attributes, self.zone)
        mine = {barcode(p["number"]) for p in self.book.parcels.values()}
        self._followed = {k: v for k, v in self._followed.items() if k in mine}
        return sources.merge([*rows, *self._track17, *self._followed.values()])

    def parcels(self) -> list[dict[str, Any]]:
        return self.book.all_parcels(self.found_parcels(), self.today)

    def waste(self) -> list[dict[str, Any]]:
        """[{day, what: [...]}] med den næste tømning først."""
        today, days = self.today, {}
        last = today + timedelta(days=AHEAD)
        for entity in self.book.settings["waste"]:
            if entity.startswith("calendar."):
                for event in self._events.get(entity, []):
                    for row in sources.spread(event, today, last, self.zone):
                        days.setdefault(row["day"], []).append(row["title"])
            elif state := self.hass.states.get(entity):
                for day, name in sources.waste_day(state.state, state.attributes, today):
                    if today <= day <= last:
                        days.setdefault(day.isoformat(), []).append(name)
        places = self.book.settings["addresses"]
        for place in places:
            # Med flere adresser står der også, hvor spanden er
            where = f" ({place['name'].split(',')[0]})" if len(places) > 1 and place["name"] else ""
            for day, name in self.book.bins.get(place["id"], []):
                if today.isoformat() <= day <= last.isoformat():
                    days.setdefault(day, []).append(name + where)
        for day, name in waste.planned(self.book.settings["plans"], today, last):
            days.setdefault(day.isoformat(), []).append(name)
        return [
            {"day": day, "what": list(dict.fromkeys(w for w in what if w))}
            for day, what in sorted(days.items())
            if any(what)  # en aftale uden navn siger ikke noget
        ]

    def events(self, days: int = 0) -> list[dict[str, Any]]:
        """Aftaler de næste dage. Affald fra ens egen kalender vises ikke to gange."""
        settings, today = self.book.settings, self.today
        last = today + timedelta(days=(days or settings["days"]) - 1)
        emptied = {row["day"] for row in self.waste()}
        rows = []
        for calendar in settings["calendars"]:
            state = self.hass.states.get(calendar["id"])
            for event in self._events.get(calendar["id"], []):
                for row in sources.spread(event, today, last, self.zone):
                    if row["day"] in emptied and sources.is_waste_event(row["title"]):
                        continue
                    name = str(state.name) if state else calendar["id"]
                    rows.append({**row, "calendar": name, "color": calendar["color"]})
        # Den samme aftale kan ligge i flere kalendere
        unique = {(r["day"], r["from"], r["title"].casefold()): r for r in reversed(rows)}
        return sorted(unique.values(), key=lambda r: (r["day"], r["from"], r["title"].casefold()))

    def public(self) -> dict[str, Any]:
        settings = self.book.settings
        weather = self.hass.states.get(settings["weather"] or "weather.-")
        parcels = [
            {**p, "unpack": self.unpack(p)}
            if p["status"] == "delivered" and p["id"] not in self.book.placed
            else p
            for p in self.parcels()
        ]
        return {
            "today": self.today.isoformat(),
            "zone": str(self.zone),
            "mates": mates.apps(self.hass, DOMAIN),
            "overview": self.overview(),
            "can_guests": mates.has(self.hass, "menumate", "guests"),
            "can_dinner": mates.has(self.hass, "menumate", "set_dinner"),
            "dinner": self.dinner(),
            "parcels": parcels,
            "waste": [{**row, "out": row["day"] in self.book.out} for row in self.waste()[:12]],
            "events": self.events(),
            "notes": [{"id": k, **n} for k, n in self.book.notes.items()],
            "tasks": self.book.all_tasks(),
            "own_phones": self.own_phones(),
            "stars": {k: self.book.balance(k) for k in settings["players"]},
            "game": self.book.standing(self.today),
            "dare": self.book.dare(self.today),
            "team": self.book.team(self.today),
            "lessons": [{"id": k, **x} for k, x in self.book.lessons.items()],
            "school": self.school(),
            "packed": self.book.packed,
            "rides": [{"id": k, **r} for k, r in self.book.rides.items()],
            "trips": [
                {"day": day.isoformat(), "rows": rows}
                for day in (self.today + timedelta(days=n) for n in range(7))
                if (rows := self.book.rides_on(day))
            ],
            "cases": [{"id": k, **c} for k, c in self.book.cases.items()],
            "lists": [{"id": k, **r} for k, r in self.book.lists.items()],
            "shop": [
                {"id": k, **{n: v for n, v in x.items() if n != "std"}}
                for k, x in (self.book.shop or {}).items()
            ],
            "pots": [{"id": k, **x} for k, x in self.book.pots.items()],
            "wishes": [{"id": k, **x} for k, x in self.book.wishes.items()],
            "packs": [{"id": k, **x} for k, x in (self.book.packs or {}).items()],
            "bought": [r for r in self.book.stars if r["open"]],
            "waiting": [r for r in self.book.stars if r["wait"]],
            "machines": [{"id": k, **m} for k, m in self.book.machines.items()],
            "pets": self.book.show_pets(self.today),
            "returns": self.book.open_returns(self.today),
            "birthdays": self.book.next_birthdays(self.today),
            "star_rows": self.book.stars[-60:],
            "away": self.book.away,
            "currency": self.hass.config.currency,
            "weather": weather
            and {
                "state": weather.state,
                "temperature": weather.attributes.get("temperature"),
                "unit": weather.attributes.get("temperature_unit"),
                "rain": self._rain,
            },
            "late": sorted(self._late) + (["bins"] if self._bins_late else []),
            "settings": {k: v for k, v in self.book.settings.items() if k != "ready"},
        }

    def school(self) -> list[dict[str, Any]]:
        """De to næste skoledage inden for en uge."""
        days = (self.today + timedelta(days=n) for n in range(7))
        rows = [{"day": d.isoformat(), "rows": found} for d in days
                if (found := self.book.school_day(d))]  # fmt: skip
        return rows[:2]

    def suggest(self) -> dict[str, Any]:
        """Kalendere og sensorer, der ligner affald, og alle andre kalendere."""
        registry = er.async_get(self.hass)
        bins, calendars, sure = [], [], []
        days: dict[str, list[tuple[date, str]]] = {}
        for state in self.hass.states.async_all(("calendar", "sensor")):
            entry = registry.async_get(state.entity_id)
            platform = entry.platform if entry else ""
            if platform == DOMAIN:
                continue  # vores egne sensorer er lavet af tømmedagene
            row = {"id": state.entity_id, "name": str(state.name)}
            alike = sources.looks_like_waste(row["id"], row["name"], platform)
            if state.domain == "calendar":
                calendars.append({**row, "waste": alike})
            elif (
                alike
                and state.attributes.get("unit_of_measurement") in (None, "d", "days", "dage")
                and (found := sources.waste_day(state.state, state.attributes, self.today))
            ):
                bins.append(row)
                if platform in sources.WASTE_PLATFORMS:
                    sure.append(state.entity_id)
                days[state.entity_id] = found
        # Det bedste bud, så man kan nøjes med ét tryk. Kun ét slags sted, ellers står alt to gange
        ids = sure or [c["id"] for c in calendars if c["waste"]] or [b["id"] for b in bins]
        first: dict[str, str] = {}
        for day, name in sorted(d for i in ids for d in days.get(i, []) if d[0] >= self.today):
            first.setdefault(name, day.isoformat())
        return {
            "auto": {"ids": ids[:20], "days": [[day, name] for name, day in first.items()][:12]},
            "calendars": sorted(calendars, key=lambda r: r["name"].casefold()),
            "waste": sorted(bins, key=lambda r: r["name"].casefold()),
            "towns": sorted(waste.TOWNS),
            "mails": [
                {"id": e.entry_id, "name": e.title}
                for e in self.hass.config_entries.async_entries("imap")
            ],
        }

    def trackers(self) -> list[str]:
        """Fragtfirmaer, hvis integration selv kan følge et nummer."""
        services = self.hass.services.async_services()
        return sorted(d for d, rows in services.items() if "track_parcel" in rows)

    # --- når noget sker --------------------------------------------------------------------

    @callback
    def _ours(self, data: EventStateChangedData) -> bool:
        """Kun pakker, affald og valgte kalendere. Alt andet i huset bliver sprunget over."""
        entity, new, settings = data["entity_id"], data["new_state"], self.book.settings
        if entity.startswith("person."):
            return bool(settings["shops"])
        if entity.startswith("sensor.") and new and "parcels" in new.attributes:
            return True
        if entity in self.book.machines:
            return True
        return entity in settings["waste"] or any(entity == c["id"] for c in settings["calendars"])

    async def _moved(self, event: Event[EventStateChangedData]) -> None:
        if event.data["entity_id"].startswith("person."):
            await self._passing(event.data["entity_id"])
            return
        if event.data["entity_id"] in self.book.machines:
            await self._machine(event)
            return
        if event.data["entity_id"].startswith("calendar."):
            await self._fetch_calendar(event.data["entity_id"])
        else:
            await self.check_parcels()
        self.tell()

    async def _minute(self, moment: datetime) -> None:
        local = self.now.astimezone(self.zone)
        await self.remind_clock()
        await self.remind_pills()
        await self.remind_pets()
        if local.minute % 15 == 0:
            await self.fetch()
            await self.check_parcels()
        if local.minute % 5 == 0 and local.hour not in NIGHT:
            # Uden for minuttets gang, så beskeder ikke venter på et fragtfirma
            self.entry.async_create_background_task(self.hass, self.follow(), "postmate follow")
        if local.hour == 0 and local.minute == 0:
            self.book.end_votes(self.today)  # før det, der er forbi, bliver ryddet væk
            self.book.tidy(self.today)
            await self.changed()
            await self.hass.async_add_executor_job(self._sweep)
        if local.minute == 0:
            settings = self.book.settings
            if local.hour == VOTE_HOUR and self.book.untold():
                await self.tell_votes()
            if local.hour == URGE_HOUR:
                await self.urge()
                await self.remind_returns()
                await self.remind_birthdays()
                await self.remind_cares()
            if local.hour == settings["waste_hour"]:
                await self.remind_waste()
            if local.hour == settings["school_hour"]:
                await self.remind_bags()
                await self.remind_open_rides()
            if local.hour == CASE_HOUR:
                await self.remind_cases()
                await self.remind_lists_early()
            if local.hour == settings["morning"]:
                await self.good_morning()
            if local.hour == settings["task_hour"]:
                # Opgaverne står i morgenbeskeden, men den går kun til de fælles telefoner
                morning = local.hour == settings["morning"]
                await self.remind_tasks(settings["phones"] if morning else ())
                await self.remind_lists_today(settings["phones"] if morning else ())
                await self.remind_waiting()

    async def _passing(self, who: str) -> None:
        """Er man lige kommet tæt på pakkeshoppen, og ligger der noget, så sig det nu."""
        person, here = self.hass.states.get(who), set()
        for shop in self.book.settings["shops"]:
            zone = self.hass.states.get(shop)
            if person is None or zone is None:
                continue
            place = [s.attributes.get(k) for s in (person, zone) for k in ("latitude", "longitude")]
            if person.state == zone.name:
                here.add((who, shop))
            elif None not in place:
                away = distance(*place)
                if away is not None and away <= max(NEAR, zone.attributes.get("radius") or 0):
                    here.add((who, shop))
        fresh = here - self._near
        self._near = {x for x in self._near if x[0] != who} | here
        today = self.today.isoformat()
        if not fresh or self._told.get(who) == today or not self.book.settings["parcels"]:
            return
        names = [
            self._name(p) for p in self.parcels()
            if p["status"] == "at_pickup_point" and p["who"] in ("", who)
        ]  # fmt: skip
        if names and (phones := self._own_phones([who])):
            self._told[who] = today
            text = self.say("near_text", names=listed(names, self.danish))
            await self._push(self.say("near"), text, "postmate-near", phones=phones, level="now")

    async def urge(self) -> None:
        """Sig til, før en pakke bliver sendt retur."""
        if not self.book.settings["parcels"]:
            return
        for row in self.book.hurry(self.parcels(), self.today):
            name, left = self._name(row), row["left"]
            if left is None:
                title = self.say("lying", name=name)
            elif left == 0:
                title = self.say("last_day", name=name)
            else:
                title = self.say("two_days", name=name, day=self.day_name(row["until"]))
            text = " · ".join(x for x in (row["carrier"], row["place"]) if x) or "PostMate"
            level = "now" if left == 0 else "normal"
            phones = self.phones_of(row["who"])
            await self._push(title, text, f"postmate-{row['id']}", phones=phones, level=level)

    async def remind_returns(self) -> None:
        """Tre dage før og på den sidste dag, medmindre man har sagt, at den bliver."""
        for row in self.book.open_returns(self.today):
            left = (date.fromisoformat(row["last"]) - self.today).days
            if left not in (0, 3):
                continue
            name = row["name"] or row["shop"] or self.say("parcel")
            key = "return_soon" if left else "return_today"
            title = self.say(key, name=name, day=self.day_name(row["last"]))
            actions = [{"action": KEEP + row["id"], "title": self.say("keeping")}]
            await self._push(title, self.say("return_text"), f"postmate-r-{row['id']}", actions)

    async def remind_birthdays(self) -> None:
        early = self.book.settings["birthday_days"]
        for row in self.book.next_birthdays(self.today):
            if row["left"] not in (0, early):
                continue
            key = "birthday_age" if row["age"] else "birthday"
            title = "🎂 " + self.say(
                key, name=row["name"], age=row["age"], day=self.day_name(row["day"])
            )
            actions, text, phones = None, "PostMate", None
            if row["left"]:
                text, phones = self._gift_text(row["name"])
                actions = [{"action": GIFT + row["id"], "title": self.say("gift_task")}]
            await self._push(title, text, f"postmate-b-{row['id']}", actions, phones)

    @property
    def people(self) -> dict[str, str]:
        return {s.entity_id: str(s.name) for s in self.hass.states.async_all("person")}

    def _gift_text(self, name: str) -> tuple[str, list[str] | None]:
        """Er der idéer, står de med. Er det en i huset, kun hvor mange, og ikke til dem selv."""
        text, ideas = self.say("birthday_text"), self.book.ideas(name)
        own = [who for who, title in self.people.items() if same_person(title, name)]
        own += [r["who"] for r in ideas if r["who"]]
        if not own:
            return "\n".join([text, *(f"• {r['text']}" for r in ideas[:8])]), None
        theirs = self._own_phones(own)
        phones = [p for p in self.book.settings["phones"] if p not in theirs]
        if ideas:
            text += " " + self.say("gift_one" if len(ideas) == 1 else "gift_many", n=len(ideas))
        return text, phones

    async def buy_gift(self, key: str, by: str) -> list[str]:
        """Læg gaven på tavlen, så den er klar tre dage før."""
        row = next((r for r in self.book.next_birthdays(self.today) if r["id"] == key), None)
        if row is None:
            raise BookError("gone")
        text = self.say("gift", name=row["name"])
        if any(t["text"] == text and not t["done"] for t in self.book.tasks.values()):
            return []  # den er der allerede
        day = max(self.today, date.fromisoformat(row["day"]) - timedelta(days=3))
        return await self.save_task({"text": text, "day": day.isoformat()}, by)

    async def check_parcels(self) -> None:
        rows = self.parcels()
        before = dict(self.book.known), self.book.settings["ready"], len(self.book.returns)
        learned = self.book.learn(self.found_parcels(), self.today)
        for row in self.book.news(rows, self.today):
            if row["status"] == "delivered":
                self.book.can_return(row, self.today)
            if not self.book.settings["parcels"]:
                continue
            name = row["name"] or self.say("parcel")
            text = " · ".join(x for x in (row["carrier"], row["place"]) if x)
            title = self.say(row["status"], name=name)
            phones = self.phones_of(row["who"])
            actions = [
                {"action": "URI", "title": self.say(x["kind"]), "uri": x["url"]}
                for x in (self.unpack(row) if row["status"] == "delivered" else [])
            ]
            tag = f"postmate-{row['id']}"
            await self._push(title, text or "PostMate", tag, actions, phones)
        after = self.book.known, self.book.settings["ready"], len(self.book.returns)
        if learned or after != before:
            await self.store.async_save(self.book.dump())

    def phones_of(self, who: str) -> list[str]:
        """Telefonen hos den, pakken er til. Har ingen fået den, går beskeden til alle."""
        return (self._own_phones([who]) if who else []) or self.book.settings["phones"]

    def own_phones(self) -> dict[str, str]:
        """Hver persons telefon: den valgte, ellers den, Home Assistant selv kender som deres."""
        found: dict[str, str] = {}
        registry = er.async_get(self.hass)
        for state in self.hass.states.async_all("person"):
            for tracker in state.attributes.get("device_trackers") or ():
                row = registry.async_get(tracker)
                if row is None or row.platform != "mobile_app" or not row.config_entry_id:
                    continue
                entry = self.hass.config_entries.async_get_entry(row.config_entry_id)
                phone = (
                    f"mobile_app_{slugify(entry.data.get('device_name') or '')}" if entry else ""
                )
                if self.hass.services.has_service("notify", phone):
                    found.setdefault(state.entity_id, phone)
        # Er den valgte telefon skiftet ud, må beskeden om medicin ikke forsvinde
        chosen = {
            p["id"]: p["phone"]
            for p in self.book.settings["people"]
            if p["id"] not in found or self.hass.services.has_service("notify", p["phone"])
        }
        return {**found, **chosen}

    async def _mail(self, event: Event) -> None:
        """En ny mail på en konto, man selv har valgt. Kun mails om pakker bliver læst helt."""
        entry, uid = event.data.get("entry_id"), str(event.data.get("uid") or "")
        account = next((m for m in self.book.settings["mails"] if m["id"] == entry), None)
        if account is None or not uid:
            return
        sender, subject = event.data.get("sender"), event.data.get("subject")
        text = str(event.data.get("text") or "")
        async with self._mailing:
            if self.book.mails.get(entry) == uid:
                return  # den kommer igen, når Home Assistant starter
            self.book.mails[entry] = uid
            if carrier_of(f"{sender} {subject} {text}".replace(".", " ")):
                full = await self._ask("imap", "fetch", {"entry": entry, "uid": uid})
                found = read_mail(sender, subject, (full or {}).get("text") or text)
                if found:
                    try:
                        self.book.from_mail(found, account["who"], self.today)
                    except BookError as err:
                        _LOGGER.warning("En pakke fra en mail kunne ikke gemmes: %s", err)
            await self.changed()
        await self.check_parcels()
        await self.follow()

    async def remind_waste(self) -> None:
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        for row in self.waste():
            if row["day"] == tomorrow and tomorrow not in self.book.out:
                key = "away_waste" if self.book.away else "waste"
                title = self.say(key, what=", ".join(row["what"]))
                actions = [{"action": OUT + tomorrow, "title": self.say("out")}]
                await self._push(title, self.say("waste_text"), "postmate-waste", actions)

    async def remind_bags(self) -> None:
        """Hvad der skal i tasken. Er den pakket, eller er I på rejse, er der stille."""
        if self.book.away:
            return
        day = self.bag_day
        for who, bags in self.book.bags(day).items():
            title = self.say("bag_title", who=self.name(who) or who, day=self.day_name(str(day)))
            text = "\n".join(f"{r['at']} {r['name']}: {r['bag']}".strip() for r in bags)
            actions = [{"action": f"{BAG}{day}:{who}", "title": self.say("bag_done")}]
            await self._push(title, text, f"postmate-bag-{who}", actions, self._bag_phones(who))

    # --- kæledyr ---------------------------------------------------------------------------

    def _care_text(self, key: str, care: str) -> str:
        row = self.book.care(key, care)
        what = row["name"] or self.say(f"care_{row['kind']}")
        return f"{self.book.pets[key]['name']}: {what}"

    async def remind_pets(self) -> None:
        """En halv time efter, hvis ingen har sagt, at dyret har fået mad."""
        now, days = self.now, (self.today - timedelta(days=1), self.today)
        old = days[0].isoformat()
        self._fed = {k: v for k, v in self._fed.items() if k[1] >= old}
        for key, row in list(self.book.pets.items()):
            for meal in (m for day in days for m in self.book.feeds(row, day)):
                at = datetime.fromisoformat(meal).replace(tzinfo=self.zone).astimezone(UTC)
                if not row["remind"] or meal in row["fed"] or meal < row["since"]:
                    continue
                if (key, meal) in self._fed or not at + PET_WAIT <= now < at + PILL_LATE:
                    continue
                self._fed[(key, meal)] = now
                title = self.say("pet_hungry", name=row["name"])
                text = "\n".join(x for x in (self.say("pill_at", time=meal[11:]), row["food"]) if x)
                actions = [{"action": f"{FED}{key}:{meal}", "title": self.say("pet_fed")}]
                url = f"/{PANEL_URL}?pets=1"
                await self._push(title, text, f"postmate-pet-{key}", actions, None, url, "now")

    async def feed(self, key: str, meal: str, on: bool, by: str) -> None:
        self.book.feed(key, meal, on, by, self.local)
        await self.changed()
        if on:
            work = self._clear(f"pet-{key}", self.book.settings["phones"])
            self.entry.async_create_background_task(self.hass, work, "postmate clear")

    async def remind_cares(self) -> None:
        if not (rows := self.book.care_news(self.today)):
            return
        await self.changed()
        for key, care in rows:
            pet, row = self.book.pets[key], self.book.care(key, care)
            title = f"🐾 {self._care_text(key, care)}"
            text = " · ".join(x for x in (self.day_name(row["day"]), pet["vet"]) if x)
            actions = [{"action": f"{CARED}{key}:{care}", "title": self.say("cared")}]
            if pet["phone"] and row["kind"] in ("vaccine", "vet"):
                number = "".join(c for c in pet["phone"] if c.isdigit() or c == "+")
                call = {"action": "URI", "uri": f"tel:{number}", "title": self.say("call_vet")}
                actions.append(call)
            url = f"/{PANEL_URL}?pets=1"
            await self._push(title, text, f"postmate-care-{care}", actions, None, url)

    # --- medicin og kufferter ---------------------------------------------------------------

    async def remind_pills(self) -> None:
        """Når det er tid, og igen efter en halv time. Også når I er på rejse."""
        now, days = self.now, (self.today - timedelta(days=1), self.today)
        old = days[0].isoformat()
        self._pilled = {k: v for k, v in self._pilled.items() if k[1] >= old}
        for key, row in list(self.book.pills.items()):
            for dose in (d for day in days for d in self.book.doses(row, day)):
                at = datetime.fromisoformat(dose).replace(tzinfo=self.zone).astimezone(UTC)
                if dose in row["taken"] or dose < row["since"] or not at <= now < at + PILL_LATE:
                    continue
                told = self._pilled.setdefault((key, dose), [])
                if len(told) < 2 and (not told or now - told[0] >= PILL_AGAIN):
                    told.append(now)
                    await self._push_pill(key, row, dose)

    async def _push_pill(self, key: str, row: Mapping[str, Any], dose: str) -> None:
        own = self._own_phones([row["who"]])
        kid, who = row["who"] in self.book.settings["kids"], self.name(row["who"]) or "?"
        actions = [{"action": f"{PILL}{key}:{dose}", "title": self.say("pill_taken")}]
        lines = [x for x in (self.say("pill_at", time=dose[11:]), row["dose"]) if x]
        lasts = self.book.lasts(row, self.local)
        if lasts is not None and lasts <= LOW:
            word = "pill_out" if lasts == 0 else "pill_last" if lasts == 1 else "pill_lasts"
            lines.append(self.say(word, n=lasts))
        text, url, tag = "\n".join(lines), f"/{PANEL_URL}?pills=1", f"postmate-pill-{key}"
        title = self.say("pill", name=row["name"])
        if own:
            await self._push(title, text, tag, actions, own, url, "now")
        shared = [p for p in self.book.settings["phones"] if p not in own]
        if not shared or (own and not kid):
            return
        title = self.say("pill_who", who=who, name=row["name"])
        if row["private"]:  # de fælles telefoner får ikke at vide, hvad det er
            title, text = self.say("pill_quiet", who=who), self.say("pill_at", time=dose[11:])
        await self._push(title, text, tag, actions, shared, url, "now")

    async def take_pill(self, key: str, dose: str, on: bool, by: str) -> None:
        self.book.take_pill(key, dose, on, by, self.local)
        phones = [*self.book.settings["phones"], *self._own_phones([self.book.pills[key]["who"]])]
        await self.changed()
        if on:
            work = self._clear(f"pill-{key}", phones)
            self.entry.async_create_background_task(self.hass, work, "postmate clear")

    def _case_text(self, key: str, n: int) -> str:
        case = self.book.cases[key]
        word = "case_one" if n == 1 else "case_title"
        return self.say(word, name=case["name"], day=self.day_name(case["day"]), n=n)

    async def remind_cases(self) -> None:
        """Aftenen før: det, der mangler. Hver får sit eget og det, der er til alle."""
        tomorrow = self.today + timedelta(days=1)
        for key, left in self.book.unpacked(tomorrow, tomorrow).items():
            people = {t["who"] for t in left if t["who"]}
            phones = dict.fromkeys([*self.book.settings["phones"], *self._own_phones(people)])
            names = [
                f"{t['text']} ({who})" if (who := self.name(t["who"])) else t["text"] for t in left
            ]
            text = ", ".join(names[:12]) + ("…" if len(names) > 12 else "")
            url = f"/{PANEL_URL}?case={key}"
            await self._push(
                self._case_text(key, len(left)), text, f"postmate-case-{key}", None, list(phones),
                url,
            )  # fmt: skip

    # --- huskelister -----------------------------------------------------------------------

    def _list_due(self, key: str) -> str:
        row = self.book.lists[key]
        if not row["day"]:
            return ""
        at = f"{row['day']}T{row['time']}" if row["time"] else row["day"]
        now = f"{self.local:%Y-%m-%dT%H:%M}"
        return self.say("list_late" if at < now[: len(at)] else "list_due", day=self.when(at))

    def _list_phones(self, key: str) -> list[str]:
        """Dem, listen er til. Er den for alle, de fælles telefoner, ellers den, der lavede den."""
        row = self.book.lists[key]
        phones = self._own_phones(row["who"]) or self.book.settings["phones"]
        return list(dict.fromkeys(phones or self._own_phones([row["by"]])))

    async def _push_list(self, key: str, left: list[str], but: Iterable[str] = ()) -> None:
        """Har du husket …? Med det, der mangler, og en knap til at sige, at den er løst."""
        phones = [p for p in self._list_phones(key) if p not in but]
        if not phones:
            return
        lines = [self._list_due(key), *(f"• {x}" for x in left[:12])]
        text = "\n".join(x for x in lines if x) + ("\n…" if len(left) > 12 else "")
        title = self.say("list_ask", name=self.book.lists[key]["name"])
        actions = [{"action": SOLVED + key, "title": self.say("solved")}]
        url = f"/{PANEL_URL}?list={key}"
        await self._push(title, text, f"postmate-list-{key}", actions, phones, url)

    async def remind_lists_early(self) -> None:
        """Om aftenen: det, der snart skal være klar, og det til i dag uden et klokkeslæt."""
        rows = self.book.early_lists(self.today)
        if self.book.settings["task_hour"] != CASE_HOUR:
            due = self.book.missing(self.today, self.today)
            rows |= {k: left for k, left in due.items() if not self.book.lists[k]["time"]}
        for key, left in rows.items():
            await self._push_list(key, left)

    async def remind_lists_today(self, but: Iterable[str] = ()) -> None:
        """Om morgenen: det, der skal være klar i dag eller skulle have været det."""
        for key, left in self.book.missing(None, self.today).items():
            await self._push_list(key, left, but)

    async def _remind_lists_clock(self, since: datetime, now: datetime) -> None:
        for key, left in self.book.missing(self.today, self.today + timedelta(days=1)).items():
            row = self.book.lists[key]
            if not row["time"]:
                continue
            at = datetime.fromisoformat(f"{row['day']}T{row['time']}").replace(tzinfo=self.zone)
            if any(since < at.astimezone(UTC) - early <= now for early in LIST_SOON):
                await self._push_list(key, left)

    async def save_list(self, raw: Mapping[str, Any], by: str) -> str:
        """Gem, og sig det til dem, der lige har fået listen."""
        key = str(raw.get("id") or "")
        before = set(self.book.one_list(key)["who"]) if key else set()
        key = self.book.save_list(raw, by)
        row = self.book.lists[key]
        new = [w for w in row["who"] if w not in before and w != by]
        due = self._list_due(key)
        await self.changed()
        if new and not row["done"]:
            title = self.say("list_new", name=row["name"])
            lines = [self.say("task_from", who=who)] if (who := self.name(by)) else []
            text = "\n".join([*lines, *([due] if due else [])]) or "PostMate"
            phones = self._own_phones(new)
            self._later(title, text, f"postmate-list-{key}", None, phones, key, "list")
        return key

    async def solve_list(self, key: str, on: bool) -> str:
        """Svarer med dagen, den kommer igen, hvis den gentager sig."""
        day = self.book.solve_list(key, on, self.today)
        phones = self._list_phones(key)
        await self.changed()
        if on:
            work = self._clear(f"list-{key}", phones)
            self.entry.async_create_background_task(self.hass, work, "postmate clear")
        return day

    def _bag_phones(self, who: str) -> list[str]:
        """Et barns taske er også for de voksne."""
        phones = self.phones_of(who)
        if who in self.book.settings["kids"]:
            phones = [*phones, *self.book.settings["phones"]]
        return list(dict.fromkeys(phones))

    async def good_morning(self) -> None:
        for phone in dict.fromkeys(self.book.settings["phones"]):
            await self._good_morning(phone)

    async def _good_morning(self, phone: str) -> None:
        """Dagens overblik med ens egne pakker. Koder til pakker kommer aldrig med."""
        today, rows = self.today.isoformat(), []
        for row in self.waste():
            if row["day"] == today:
                rows.append("🗑️ " + self.say("collected", what=", ".join(row["what"])))
        for row in self.events():
            if row["day"] == today:
                rows.append(f"📅 {row['from']} {row['title']}".replace("  ", " "))
        parcels = [p for p in self.parcels() if phone in self.phones_of(p["who"])]
        for status, icon in (("out_for_delivery", "🚚"), ("at_pickup_point", "📦")):
            for row in parcels:
                if row["status"] == status:
                    name = row["name"] or row["carrier"] or self.say("parcel")
                    rows.append(f"{icon} {self.say(status, name=name)}")
        if not self.book.away:
            rows += [
                "🎒 " + self._bag_text(who, bags)
                for who, bags in self.book.bags(self.today).items()
                if phone in self._bag_phones(who)
            ]
            rows += [
                f"🚗 {ride['at']} {self._ride_text(ride)}"
                for ride in self.trips(self.today)
                if phone in (self._phones_to(ride["who"], "")[1] if ride["who"] else [phone])
            ]
        if self.book.settings["tasks"]:
            rows += [self._task_line(t) for t in self.due() if phone in self._phones_for(t)]
        rows += [
            f"🗒️ {self.book.lists[key]['name']} ({self._list_due(key)})"
            for key in self.book.missing(None, self.today)
            if phone in self._list_phones(key)
        ]
        for row in self.overview():
            if row["level"] != "running":
                note = f" ({row['note']})" if row["note"] else ""
                rows.append(f"{row['icon']} {row['text']}{note}".strip())
        text = "\n".join(rows[:15]) or self.say("nothing")
        await self._push(self.say("morning"), text, "postmate-morning", phones=[phone])

    # --- opgaver ---------------------------------------------------------------------------

    def person(self, user: str | None) -> str:
        """Personen bag den, der er logget ind."""
        for state in self.hass.states.async_all("person") if user else ():
            if state.attributes.get("user_id") == user:
                return state.entity_id
        return ""

    def name(self, who: str) -> str:
        state = self.hass.states.get(who) if who else None
        return str(state.name) if state else ""

    def turn(self, task: Mapping[str, Any]) -> list[str]:
        """Dem, der skal gøre det nu. Går den på skift, er det kun den første."""
        return task["who"][:1] if task["turn"] else task["who"]

    def names(self, task: Mapping[str, Any]) -> str:
        return ", ".join(name for who in self.turn(task) if (name := self.name(who)))

    def due(self) -> list[dict[str, Any]]:
        """Opgaver, der skal laves i dag eller skulle have været det."""
        today = self.today.isoformat()
        return [
            t for t in self.book.all_tasks() if not t["done"] and t["day"] and t["day"] <= today
        ]

    def at(self, task: Mapping[str, Any]) -> datetime | None:
        """Klokkeslættet, opgaven skal være lavet, eller None, når den bare har en dag."""
        if not task["day"] or task["time"] in ("", NOW):
            return None
        return datetime.fromisoformat(f"{task['day']}T{task['time']}").replace(tzinfo=self.zone)

    def overdue(self, task: Mapping[str, Any]) -> bool:
        at = self.at(task)
        return at < self.now if at else task["day"] < self.today.isoformat()

    def _own_phones(self, people: Iterable[str]) -> list[str]:
        phones = self.own_phones()
        return [
            phones[who]
            for who in dict.fromkeys(people)
            if who in phones and self.hass.services.has_service("notify", phones[who])
        ]

    def _phones_to(self, person: str, by: str) -> tuple[bool, list[str]]:
        """Personens egen telefon. Findes den ikke, de fælles, men ikke afsenderens."""
        if own := self._own_phones([person]):
            return True, own
        mine = set(self._own_phones([by]))
        return False, [p for p in self.book.settings["phones"] if p not in mine]

    async def save_task(self, raw: dict[str, Any], by: str) -> list[str]:
        """Gem, og sig det til dem, der lige har fået opgaven."""
        key = str(raw.get("id") or "")
        before = set(self.turn(self.book.task(key))) if key else set()
        keys = self.book.save_task(raw, by, self.today)
        await self.changed()
        self._assigned(keys, before, by)
        return keys

    @callback
    def _assigned(self, keys: list[str], before: set[str], by: str) -> None:
        # En anden kan have slettet den, mens der blev gemt
        rows = [t for key in keys if (t := self.book.tasks.get(key)) and not t["done"]]
        people = [w for w in (self.turn(rows[0]) if rows else []) if w not in before and w != by]
        if not rows or not self.book.settings["tasks"]:
            return
        now = rows[0]["time"] == NOW
        if now and not rows[0]["who"] and not before:  # den haster, og den er for alle
            people = [w for w in self.book.settings["players"] if w != by]
        if not people:
            return
        level = "now" if now else "normal"
        text = " · ".join(t["text"] for t in rows)[:300]
        first, actions = rows[0], None
        lines = [self.say("task_from", who=who)] if (who := self.name(by)) else []
        if now:
            lines.insert(0, self.say("now_line"))
        elif first["day"]:
            day = date.fromisoformat(first["day"])
            key = "task_time" if first["time"] else "task_day"
            lines.append(self.say(key, day=f"{day.day}/{day.month}", time=first["time"]))
        if first["note"]:
            lines.append(first["note"][:200])
        if len(keys) == 1:
            actions = [{"action": TASK_DONE + keys[0], "title": self.say("did")}]
        for person in people:
            own, phones = self._phones_to(person, by)
            title = (
                self.say("task_new", text=text)
                if own
                else self.say("task_for", who=self.name(person), text=text)
            )
            body, tag = "\n".join(lines), f"postmate-{keys[0]}"
            self._later(title, body, tag, actions, phones, keys[0], level=level)

    def late(self, key: str, by: str) -> None:
        """Et barn kan ikke fjerne krydset igen, når pointene måske er brugt. Det kan en voksen."""
        last = (self.book.tasks.get(key) or {}).get("last") or {}
        did = self.did.get(key)
        if (
            by in self.book.settings["kids"]
            and last.get("star")
            and (did is None or self.now - did > REGRET)
        ):
            raise BookError("late")

    async def undo(self, key: Any) -> bool:
        """Fortryd det, der lige blev slettet, købt eller givet."""
        before = {r["id"]: r["to"] for r in self.book.stars}
        if not self.regrets.use(key):
            return False
        await self.changed()
        kids = self.book.settings["kids"]
        adults = [p for p in self.book.settings["players"] if p not in kids]
        phones = {*self._own_phones(adults), *self.book.settings["phones"]}
        # Beskeden om et køb, der ikke blev til noget, skal væk igen
        for row in before.keys() - {r["id"] for r in self.book.stars}:
            await self._clear(row, {*phones, *self._own_phones(before[row])})
        return True

    async def _clear(self, row: str, phones: Iterable[str]) -> None:
        data = {"message": post.CLEAR, "data": {"tag": f"postmate-{row}"}}
        for phone in sorted(set(phones)):
            if self.hass.services.has_service("notify", phone):
                with suppress(HomeAssistantError):
                    await post.send(self.hass, phone, data)

    async def move_task(self, key: str, status: str, by: str, photo: Any = "") -> None:
        photo = await self._known(photo)
        if status != "done" and self.book.task(key)["done"]:
            self.late(key, by)
        had, levels = {r["id"] for r in self.book.stars}, self._levels()
        hour = self.now.astimezone(self.zone).hour
        minute = self.now.astimezone(self.zone).minute
        if not self.book.move_task(key, status, by, self.today, hour, photo, minute):
            return
        task = self.book.tasks[key]
        if status == "done":
            self.did[key] = self.now
        self._cheer(levels)
        await self.changed()
        asked: list[str] = []
        for row in self.book.stars:
            if row["wait"] and row["id"] not in had:
                asked += self._ask_star(row)
        if status == "done" and self.book.settings["tasks"] and task["by"] != by:
            title = self.say("task_done", text=task["text"])
            who = self.name(by)
            text = self.say("task_did", who=who) if who else self.say("task_closed")
            phones = [p for p in self._own_phones([task["by"]]) if p not in asked]
            self._later(title, text, f"postmate-{key}", None, phones, key)
        if status == "done" and task["turn"]:
            self._assigned([key], set(), by)

    # --- XP, trofæer og butikken -----------------------------------------------------------

    def _levels(self) -> dict[str, int]:
        have = self.book.standing(self.today)
        return {who: row["level"] for who, row in have.items()}

    @callback
    def _cheer(self, before: Mapping[str, int]) -> None:
        """Sig tillykke med et nyt niveau, nye trofæer og ugens mål."""
        lang = 0 if self.danish else 1
        for who, points in self.book.dare_won(self.today).items():
            how = (self.book.dare(self.today) or {})["text"][lang]
            text = self.say("dare_text", how=how, n=points, xp=min(points, MAX_XP))
            self.hass.bus.async_fire("postmate_challenge", {"who": who, "text": how})
            title, phones = self.say("dare_met"), self._own_phones([who])
            self._later(title, text, f"postmate-dare-{who}", None, phones, who, "game")
        if won := self.book.team_won(self.today):
            how = (self.book.team(self.today) or {})["text"][lang]
            points = next(iter(won.values()))
            text = self.say("team_text", how=how, n=points, xp=min(points, MAX_XP))
            self.hass.bus.async_fire("postmate_family_challenge", {"who": list(won), "text": how})
            phones = self._own_phones(won) or self.book.settings["phones"]
            self._later(self.say("team_met"), text, "postmate-team", None, phones, "", "game")
        for pot in self.book.reached(self.today):
            self._pot_full(pot["id"], pot)
        together = self.book.goal(self.today)
        for who, row in self.book.standing(self.today).items():
            new = [TROPHIES[key] for key in self.book.check_won(who, self.today)]
            lines = []
            if row["level"] > before.get(who, row["level"]):
                words = self.say("level_up", n=row["level"], title=row["title"][lang])
                lines.append("⬆️ " + words)
            if new:
                names = ", ".join(f"{t['icon']} {t['name'][lang]}" for t in new[:4])
                names += f" +{len(new) - 4}" if len(new) > 4 else ""
                lines.append(self.say("trophy", names=names))
            if not lines:
                continue
            data = {"who": who, "level": row["level"], "trophies": [t["name"][lang] for t in new]}
            self.hass.bus.async_fire("postmate_level", data)
            text = "\n".join([*lines[1:], self.say("keep_going", xp=row["xp"])])
            phones = self._own_phones([who])
            self._later(lines[0], text, f"postmate-game-{who}", None, phones, who, "game")
        if together:
            settings = self.book.settings
            text = settings["goal_text"] or self.say("goal_text", xp=settings["goal_xp"])
            phones = self._own_phones(settings["players"]) or settings["phones"]
            self.hass.bus.async_fire("postmate_goal", {"text": settings["goal_text"]})
            self._later(self.say("goal_met"), text, "postmate-goal", None, phones, "", "game")

    async def approve(self, key: str, ok: bool, by: str) -> None:
        levels, row = self._levels(), dict(self.book.pending(key))
        self.book.approve(key, ok, by)
        self._cheer(levels)
        await self.changed()
        phones = self._judges(row)
        self.entry.async_create_background_task(
            self.hass, self._clear(row["id"], phones), "postmate clear"
        )
        if row["who"] == by:
            return
        title = self.say("star_yes" if ok else "star_again", text=row["text"])
        text = self.say("star_got", n=row["stars"], xp=row["xp"]) if ok else self.say("star_try")
        mine, tag = self._own_phones([row["who"]]), f"postmate-said-{row['id']}"
        if ok:
            self._later(title, text, tag, None, mine, row["who"], "game")
        else:
            self._later(title, text, tag, None, mine, row["task"])

    async def show(self, key: str, photo: Any, by: str) -> None:
        """Læg et billede ved noget, der allerede venter på et ja."""
        if not (known := await self._known(photo)):
            raise BookError("photo")
        row = self.book.show(key, known, by)
        await self.changed()
        self._ask_star(row)

    # --- billeder af det, der er lavet -----------------------------------------------------

    async def _known(self, photo: Any) -> str:
        """Kun et billede, der er sendt hertil. Ellers kunne det være hvad som helst."""
        if not photo:
            return ""
        name = str(photo)
        if not PHOTO.fullmatch(name) or any(r["photo"] == name for r in self.book.stars):
            raise BookError("photo")
        if not await self.hass.async_add_executor_job((self.folder / name).is_file):
            raise BookError("photo")
        return name

    async def save_photo(self, data: bytes) -> str:
        name = secrets.token_hex(16)

        def write() -> None:
            self.folder.mkdir(exist_ok=True)
            if sum(1 for _ in self.folder.iterdir()) >= MAX_PHOTOS:
                raise BookError("full")
            (self.folder / name).write_bytes(data)

        await self.hass.async_add_executor_job(write)
        return name

    def _sweep(self) -> None:
        """Slet de billeder, der er taget stilling til, eller som aldrig blev brugt."""
        used, old = {r["photo"] for r in [*self.book.stars]}, time.time() - LOOSE
        with suppress(OSError):
            for path in self.folder.iterdir():
                if PHOTO.fullmatch(path.name) and path.name not in used:
                    with suppress(OSError):
                        if path.stat().st_mtime < old:
                            path.unlink()

    # --- maskiner --------------------------------------------------------------------------

    def find_machines(self) -> list[dict[str, Any]]:
        """Maskiner med deres egen sensor, og dem, WattMate kender på strømmen."""
        registry, devices, rows = er.async_get(self.hass), dr.async_get(self.hass), []
        lang = 0 if self.danish else 1

        def add(key: str, name: str, what: str) -> None:
            text = machines.SAY[what][lang] if what else ""
            rows.append({"id": key, "name": name, "kind": what, "text": text})

        for state in self.hass.states.async_all("sensor"):
            options = state.attributes.get("options")
            words = options if isinstance(options, list | tuple) else ()
            if not any(machines.is_done(x) for x in (state.state, *words)):
                continue
            row = registry.async_get(state.entity_id)
            device = devices.async_get(row.device_id) if row and row.device_id else None
            if row and row.platform == DOMAIN:
                continue
            title = (device and (device.name_by_user or device.name)) or str(state.name)
            ids = [
                e.unique_id
                for e in (er.async_entries_for_device(registry, device.id) if device else ())
            ]
            what = machines.kind(title, state.name, state.entity_id, " ".join(map(str, ids)))
            if what:
                add(state.entity_id, title, what)
        for row in mates.ask(self.hass, "counts", DOMAIN).get("wattmate", []):
            if row["unit"] == "runs":
                add(
                    f"wattmate:{row['id']}", f"{row['name']} (WattMate)", machines.kind(row["name"])
                )
        return sorted(rows, key=lambda r: r["name"].casefold())

    async def _machine(self, event: Event[EventStateChangedData]) -> None:
        """Den er færdig, når den går fra noget andet til færdig. Var den væk imens, tæller det,
        den sagde før. Lige efter en genstart ved vi det ikke, og så er det ikke nyt."""
        key, new, old = (event.data[k] for k in ("entity_id", "new_state", "old_state"))
        if new is None or new.state in machines.GONE:
            if old and old.state not in machines.GONE:
                self._states[key] = old.state
            return
        known = old is not None and old.state not in machines.GONE
        before = old.state if old and known else self._states.get(key)
        self._states[key] = new.state
        if before and machines.is_done(new.state) and not machines.is_done(before):
            await self.machine_done(key)

    async def _ran_out(self, event: Event) -> None:
        await self.machine_done(f"wattmate:{event.data.get('machine')}")

    async def machine_done(self, key: str) -> None:
        if key not in self.book.machines or not self.book.settings["tasks"]:
            return
        if (last := self._ran.get(key)) and self.now - last < PAUSE:
            return
        self._ran[key] = self.now
        home = {s.entity_id for s in self.hass.states.async_all("person") if s.state == "home"}
        try:
            task = self.book.machine_done(key, home, self.today)
        except BookError as err:  # tavlen er fuld
            _LOGGER.warning("Opgaven til %s kom ikke på tavlen: %s", key, err)
            return
        if not task:
            return
        await self.changed()
        row = self.book.tasks[task]
        if row["who"]:
            self._assigned([task], set(), "")
            return
        text = self.say("machine", n=row["stars"]) if row["stars"] else self.say("machine_free")
        actions = [{"action": TASK_DONE + task, "title": self.say("did")}]
        phones = self._own_phones(self.book.settings["players"]) or self.book.settings["phones"]
        self._later(row["text"], text, f"postmate-{task}", actions, phones, task)

    async def give(self, raw: Mapping[str, Any], by: str) -> None:
        levels = self._levels()
        words = raw.get("text")
        who = self.book.give(raw.get("who"), raw.get("stars"), raw.get("xp"), words, by, self.today)
        row = self.book.stars[-1]  # før der gemmes, for så kan der være kommet en til
        self._cheer(levels)
        await self.changed()
        parts = [self.say("bonus_points", n=row["stars"])] if row["stars"] else []
        parts += [f"{row['xp']} XP"] if row["xp"] else []
        title = self.say("bonus", what=" + ".join(parts))
        text, phones = row["text"] or "PostMate", self._own_phones([who])
        self._later(title, text, f"postmate-{row['id']}", None, phones, who, "game")

    # --- administratorer -------------------------------------------------------------------

    def boss(self, user: User) -> bool:
        """Må ændre indstillingerne. Er der valgt nogen i PostMate, er det kun dem og husets ejer,
        som altid kan, så man ikke kan låse sig ude."""
        if chosen := self.book.settings["admins"]:
            return user.is_owner or self.person(user.id) in chosen
        return user.is_admin

    def pays(self, user: User) -> bool:
        """Må bestemme point, priser og bonus. Uden en liste er det alle voksne."""
        settings = self.book.settings
        return not (settings["admins"] and settings["admin_points"]) or self.boss(user)

    async def user_pays(self, user: str | None) -> bool:
        """Det samme for en handling. En automation har ingen bruger og må altid."""
        found = await self.hass.auth.async_get_user(user) if user else None
        return found is None or self.pays(found)

    async def save_settings(self, raw: Mapping[str, Any], by: str, owner: bool) -> None:
        """Man kan ikke fjerne sig selv som administrator ved et uheld."""
        before = self.book.settings
        self.book.set_settings(raw)
        admins = self.book.settings["admins"]
        if admins and admins != before["admins"] and not owner and by not in admins:
            self.book.settings = before
            raise BookError("admins")
        await self.changed()
        await self.refresh()

    # --- butikken --------------------------------------------------------------------------

    def what(self, row: Mapping[str, Any]) -> str:
        """Det købte, som det må stå på en telefon, der ligger fremme."""
        return self.say("secret") if row["shelf"] == "adult" else row["text"]

    def seen_by(self, data: dict[str, Any], who: str) -> dict[str, Any]:
        """Kæreste vises ikke for børn, og 18+ kun for voksne, vi ved, hvem er. En fælles skærm
        kan se, at der er købt noget, men ikke hvad."""
        adult, kid = self.book.adult(who), who in self.book.settings["kids"]
        hide = () if adult else PRIVATE if kid else ("adult",)

        def quiet(row: dict[str, Any]) -> dict[str, Any]:
            return {**row, "text": self.say("secret")} if row["shelf"] in hide else row

        return {
            **data,
            "adult": adult,
            "pills": self.book.show_pills(who, self.local),
            "gifts": self.book.show_gifts(who, self.people),
            "sick": self.book.show_sick(who),
            "sitter": {} if kid else self.book.sitter,
            "sitter_link": {} if kid else self._sitter_link(),
            "shop": [x for x in data["shop"] if x["shelf"] not in hide],
            "bought": [quiet(r) for r in data["bought"] if not (kid and r["shelf"] in hide)],
            "star_rows": [quiet(r) for r in data["star_rows"]],
        }

    def _sitter_link(self) -> dict[str, Any]:
        """Adresserne på barnepigesiden, så længe den er åben."""
        if not self.book.sitter_open(self.now):
            return {}
        link = self.book.sitter_link
        return {
            "until": link["until"],
            "links": sitter.links(self.hass, link["token"]),
            "path": f"{sitter.URL}/{link['token']}",
            "done": [
                {"text": text, "at": link.get("done", {}).get(key, "")}
                for key, text in sitter.job_rows(self.book.sitter["jobs"]).items()
            ],
        }

    def dish(self) -> str:
        """Aftensmaden i dag, til barnepigesiden."""
        today = self.today.isoformat()
        return next((str(r["dish"] or "") for r in self.dinner() if r["day"] == today), "")

    async def tick_job(self, job: str, on: bool) -> None:
        self.book.tick_job(job, on, self.local)
        await self.changed()

    @callback
    def _ask_givers(self, row: Mapping[str, Any], people: Iterable[str], by: str) -> None:
        """Sig det til hver af dem, der skal give det købte."""
        level = "now" if row["at"] == NOW else "normal"
        buyer = self.name(row["who"]) or "?"
        actions = [{"action": SERVED + row["id"], "title": self.say("served")}]
        text = self.say("give_text", who=buyer, n=-row["stars"]) + self._give_when(row)
        tag = f"postmate-{row['id']}"
        for person in people:
            if person == by:
                continue
            own, phones = self._phones_to(person, row["who"])
            title = self.say("give", what=self.what(row))
            if not own:
                title = self.say("give_for", who=self.name(person) or "?", what=self.what(row))
            self._later(title, text, tag, actions, phones, row["who"], "game", level=level)

    def _give_when(self, row: Mapping[str, Any]) -> str:
        if row["at"] == NOW:
            return "\n" + self.say("give_now")
        return "\n" + self.say("give_at", when=self.when(row["at"])) if row["at"] else ""

    async def set_givers(self, key: str, to: Any, by: str, at: Any = None) -> None:
        old = self.book.bought(key)
        before, was = list(old["to"]), old["at"]
        row = self.book.set_givers(key, to, by, at)
        await self.changed()
        gone = self._own_phones(w for w in before if w not in row["to"])
        self.entry.async_create_background_task(self.hass, self._clear(key, gone), "postmate clear")
        # Er tiden flyttet, skal de, der allerede har den, også vide det
        self._ask_givers(row, [w for w in row["to"] if w not in before or row["at"] != was], by)

    async def buy(
        self, key: str, who: str, by: str, to: Any = None, at: Any = ""
    ) -> dict[str, Any]:
        """Køb, og sig det til dem, der skal give det."""
        row = self.book.buy(key, who, by, self.today, to, at)
        if self.book.shop[key]["effect"]:  # en superkraft virker med det samme
            self.regrets.forget()
        await self.changed()
        data = {"who": who, "item": self.what(row), "points": -row["stars"], "to": row["to"]}
        data["at"] = row["at"]
        self.hass.bus.async_fire("postmate_bought", data)
        if row["to"]:
            self._ask_givers(row, row["to"], by)
            return {"id": row["id"]}
        title = self.say("bought", who=self.name(who) or "?", what=self.what(row))
        actions = [{"action": SERVED + row["id"], "title": self.say("served")}]
        text = self.say("bought_text", n=-row["stars"]) + self._give_when(row)
        tag, level = f"postmate-{row['id']}", "now" if row["at"] == NOW else "normal"
        self._later(title, text, tag, actions, self._grown_phones(who), who, "game", level=level)
        return {"id": row["id"]}

    def _grown_phones(self, but: str = "") -> list[str]:
        """De voksnes egne telefoner og de fælles, men aldrig et barns."""
        kids, players = self.book.settings["kids"], self.book.settings["players"]
        others = [p for p in players if p != but and p not in kids]
        theirs = {*self._own_phones([but, *kids])}
        phones = [*self._own_phones(others), *self.book.settings["phones"]]
        return [p for p in dict.fromkeys(phones) if p not in theirs]

    async def put(self, key: str, who: str, points: Any, by: str) -> bool:
        """Læg point i den fælles opsparing, og sig tillykke, når den er fuld."""
        pot, full = self.book.pot(key), self.book.put(key, who, points, by, self.today)
        await self.changed()
        if full:
            self._pot_full(key, pot)
        return full

    def _pot_full(self, key: str, pot: Mapping[str, Any]) -> None:
        what, settings = f"{pot['icon']} {pot['name']}", self.book.settings
        self.hass.bus.async_fire("postmate_pot_full", {"name": what, "points": pot["price"]})
        phones = self._own_phones(settings["players"]) or settings["phones"]
        text = self.say("pot_all" if pot["auto"] else "pot_text", n=pot["price"])
        tag = f"postmate-pot-{key}"
        self._later(self.say("pot_full", what=what), text, tag, None, phones, "", "game")

    async def wish(self, raw: Mapping[str, Any], by: str) -> None:
        row = self.book.wish(raw, by, self.today)
        await self.changed()
        title = self.say("wished", who=self.name(by) or "?", what=f"{row['icon']} {row['name']}")
        phones, text = self._grown_phones(by), self.say("wished_text")
        self._later(title, text, "postmate-wish", None, phones, "", "game")

    async def save_item(self, raw: Mapping[str, Any], by: str) -> str:
        """Var det et ønske, får den, der ønskede det, det at vide."""
        wish = self.book.wishes.get(str(raw.get("wish") or ""))
        key = self.book.save_item(raw, by)
        item = self.book.shop[key]
        await self.changed()
        if wish and wish["who"] and wish["who"] != by:
            what = self.what({"shelf": item["shelf"], "text": f"{item['icon']} {item['name']}"})
            title = self.say("wish_on", what=what)
            text, phones = self.say("bought_text", n=item["price"]), self._own_phones([wish["who"]])
            self._later(title, text, f"postmate-wish-{key}", None, phones, wish["who"], "game")
        return key

    def gone_goods(self, by: str) -> list[dict[str, Any]]:
        """De slettede standardvarer til skærmen."""
        lang, adult = 0 if self.danish else 1, self.book.adult(by)
        rows = [(std, STANDARD[std]) for std in self.book.gone_goods()]
        return [
            {"id": std, "shelf": row[0], "icon": row[1], "name": row[2 + lang], "price": row[4]}
            for std, row in rows
            if adult or row[0] != "adult"
        ]

    async def use_pack(self, key: str, raw: Mapping[str, Any], by: str) -> list[str]:
        """Læg alle opgaverne på tavlen på én gang. Går én galt, kommer ingen af dem på."""
        self.book.grown(by)
        rows = self.book.pack(key)["rows"]
        if len(self.book.tasks) + len(rows) > MAX_TASKS:
            raise BookError("full")
        same = {k: raw.get(k) for k in ("who", "day", "every")}
        keys = [k for r in rows for k in self.book.save_task({**same, **r}, by, self.today)]
        await self.changed()
        self._assigned(keys, set(), by)
        return keys

    async def serve(self, key: str, ok: bool, by: str) -> None:
        row = self.book.serve(key, ok, by)
        await self.changed()
        # Beskeden om at give det skal væk hos de andre
        mine = self._own_phones([row["who"]])
        asked = [*self._own_phones(row["to"]), *self._grown_phones(row["who"])]
        gone = self._clear(key, [p for p in asked if p not in mine])
        self.entry.async_create_background_task(self.hass, gone, "postmate clear")
        if row["who"] == by:
            return
        title = self.say("got", what=self.what(row))
        if not ok:
            title = self.say("refund", n=-row["stars"])
        phones = self._own_phones([row["who"]])
        self._later(title, self.what(row), f"postmate-{key}", None, phones, row["who"], "game")

    @callback
    def _judges(self, row: Mapping[str, Any]) -> list[str]:
        """Telefonen hos den, der lavede opgaven, ellers de voksnes."""
        settings, own = self.book.settings, self._own_phones([row["owner"]])
        if own and not (settings["star_check"] and row["who"] in settings["kids"]):
            return own
        return list(dict.fromkeys([*own, *self._grown_phones(row["who"])]))

    @callback
    def _ask_star(self, row: Mapping[str, Any]) -> list[str]:
        """Bed om et ja til pointene, med billedet på beskeden. Svarer med telefonerne."""
        title = self.say("star_wait", who=self.name(row["who"]) or "?", text=row["text"])
        actions = [
            {"action": STAR_OK + row["id"], "title": self.say("star_ok")},
            {"action": STAR_NO + row["id"], "title": self.say("star_no")},
        ]
        image, phones = "", self._judges(row)
        if row["photo"]:  # telefonen henter det selv, og linket virker kun et par dage
            path = f"/api/{DOMAIN}/photo/{row['photo']}"
            image = async_sign_path(self.hass, path, timedelta(days=2), use_content_user=True)
        text = self.say("star_text", n=row["stars"], xp=row["xp"])
        tag = f"postmate-{row['id']}"
        self._later(title, text, tag, actions, phones, row["id"], "points", image)
        return phones

    async def add_word(self, key: str, text: str, by: str) -> None:
        self.book.add_word(key, text, by, self.today)
        task = self.book.tasks[key]
        said = task["words"][-1]["text"]
        await self.changed()
        if self.book.settings["tasks"]:
            phones = self._own_phones({*task["who"], task["by"]} - {by})
            who = self.name(by)
            self._later(
                task["text"],
                f"{who}: {said}" if who else said,
                f"postmate-{key}",
                None,
                phones,
                key,
            )

    async def add_note(self, raw: Mapping[str, Any], by: str) -> str:
        """Sæt et opslag op, og send det til dem, der skal se det eller svare."""
        key = self.book.add_note(raw, by)
        await self.changed()
        self.ask(key)
        return key

    @callback
    def ask(self, key: str) -> None:
        """Send opslaget til dem, der ikke har svaret, med svarknapper på beskeden."""
        if key not in self.book.notes:
            raise BookError("gone")
        note = self.book.notes[key]
        if note["closed"]:
            raise BookError("closed")
        by = note.get("by") or ""
        text = note["text"]
        if note["vote"]:
            text += "\n" + self.say("vote_text", what=", ".join(note["choices"]))
        who = self.name(by)
        title = self.say("ask", who=who) if who and note.get("ask") else who or self.say("ask_all")
        for n, person in enumerate(note.get("to") or []):
            if person in note["replies"]:
                continue
            own, phones = self._phones_to(person, by)
            head = title if own else self.say("ask_for", who=self.name(person), title=title)
            actions = []
            if note["ask"]:
                actions = [
                    {"action": f"{ANSWER}{key}:{n}:{i}", "title": choice}
                    for i, choice in enumerate(note["choices"][:3])
                ]
            if note["vote"] and len(note["choices"]) > 3:
                actions = []  # der er ikke plads til dem alle, så beskeden åbner PostMate
            elif note["ask"] and not note["vote"]:
                actions.append(
                    {
                        "action": f"{ANSWER}{key}:{n}:-",
                        "title": self.say("reply"),
                        "behavior": "textInput",
                        "textInputButtonTitle": self.say("send"),
                        "textInputPlaceholder": self.say("reply"),
                    }
                )
            self._later(head, text, f"postmate-{key}-{n}", actions, phones, key, "note")

    async def answer(self, key: str, person: str, text: str) -> None:
        note = self.book.answer(key, person, text)
        if note["vote"]:
            if all(who in note["replies"] for who in note["to"]):
                await self.end_vote(key)
            else:
                await self.changed()
            return
        await self.changed()
        by = note["by"]
        if by and by != person:
            said = note["replies"][person]
            title = self.say("replied", who=self.name(person) or "?", said=said)
            self._later(
                title, note["text"], f"postmate-{key}", None, self._own_phones([by]), key, "note"
            )

    async def end_vote(self, key: str) -> None:
        """Alle har stemt, eller den, der spurgte, vil have svaret nu."""
        self.book.end_vote(key, self.today)
        await self.tell_votes()

    async def tell_votes(self) -> None:
        """Sig, hvad det blev til, til alle, der kunne stemme."""
        for key in self.book.untold():
            note = self.book.notes[key]
            note["told"] = True
            won, most = leaders(note)
            word = "vote_none" if not won else "vote_tie" if len(won) > 1 else "vote_won"
            text = self.say(
                word + "1" * (word == "vote_won" and most == 1), what=", ".join(won), n=most
            )
            title = self.say("vote_title", text=note["text"])
            phones = [
                p for who in {*note["to"], note["by"]} - {""} for p in self._phones_to(who, "")[1]
            ]
            for n in range(len(note["to"])):  # spørgsmålet skal ikke blive liggende
                self.entry.async_create_background_task(
                    self.hass, self._clear(f"{key}-{n}", phones), "postmate clear"
                )
            self._later(title, text, f"postmate-{key}", None, phones, key, "note")
        await self.changed()

    async def _answered(self, action: str, text: Any) -> None:
        """Et tryk på en svarknap på telefonen: opslag, person og svar står i navnet."""
        key, _, rest = action.removeprefix(ANSWER).partition(":")
        person, _, choice = rest.partition(":")
        try:
            note = self.book.notes[key]
            said = text if choice == "-" else note["choices"][int(choice)]
            await self.answer(key, note["to"][int(person)], said)
        except (BookError, IndexError, KeyError, ValueError):
            return  # opslaget er taget ned, eller svaret var tomt

    @callback
    def _later(
        self,
        title: str,
        text: str,
        tag: str,
        actions: Any,
        phones: list[str],
        key: str,
        what: str = "task",
        image: str = "",
        level: str = "normal",
    ) -> None:
        """Send uden at skærmen venter på telefonerne."""
        if phones:
            url = f"/{PANEL_URL}?{what}={key}"
            self.entry.async_create_background_task(
                self.hass,
                self._push(title, text, tag, actions, phones, url, level, image),
                "postmate task",
            )

    async def remind_tasks(self, but: Iterable[str] = ()) -> None:
        if self.book.away or not self.book.settings["tasks"]:
            return
        rows: dict[str, list[str]] = {}
        for task in self.due():
            for phone in self._phones_for(task):
                rows.setdefault(phone, []).append(self._task_line(task))
        for phone, lines in rows.items():
            if phone in but:
                continue
            text = "\n".join(lines[:15])
            await self._push(self.say("tasks_today"), text, "postmate-tasks", phones=[phone])

    async def remind_waiting(self) -> None:
        """Mind om de opgaver, der er lavet, men stadig venter på et ja fra i går eller før."""
        if self.book.away or not self.book.settings["tasks"]:
            return
        rows: dict[str, list[str]] = {}
        for row in self.book.stars:
            if row["wait"] and row["day"] < self.today.isoformat():
                line = self.say("star_wait", who=self.name(row["who"]) or "?", text=row["text"])
                for phone in self._judges(row):
                    rows.setdefault(phone, []).append(line)
        for phone, lines in rows.items():
            title, url = self.say("star_waits", n=len(lines)), f"/{PANEL_URL}?points="
            text = "\n".join(lines[:15])
            await self._push(title, text, "postmate-waits", phones=[phone], url=url)
        await self.remind_givers()

    async def remind_givers(self) -> None:
        """Mind om det, der er købt og ikke givet endnu. Er det valgt til senere, venter det."""
        today = self.today.isoformat()
        rows: dict[str, list[str]] = {}
        for row in self.book.stars:
            planned = row["at"][:10] if row["at"] not in ("", NOW) else ""
            if row["open"] and (planned <= today if planned else row["to"] and row["day"] < today):
                line = self.say("give_line", what=self.what(row), who=self.name(row["who"]) or "?")
                for phone in self._giving(row) if planned else self._own_phones(row["to"]):
                    rows.setdefault(phone, []).append(line)
        for phone, lines in rows.items():
            title, text = self.say("give_wait", n=len(lines)), "\n".join(lines[:15])
            url = f"/{PANEL_URL}?points="
            await self._push(title, text, "postmate-gives", phones=[phone], url=url)

    def _phones_for(self, task: Mapping[str, Any]) -> list[str]:
        """Kun dem, der har opgaven. Er den alles, eller har ingen telefon, går den til alle."""
        return list(
            dict.fromkeys(self._own_phones(self.turn(task)) or self.book.settings["phones"])
        )

    def _task_line(self, task: Mapping[str, Any]) -> str:
        text, time = task["text"], task["time"]
        if self.overdue(task):
            return "☑️ " + self.say("task_late", text=text)
        if time == NOW:
            return self.say("now_all", text=text)
        return f"☑️ {text}" + (f" ({self.say('at_time', time=time)})" if time else "")

    async def remind_clock(self) -> None:
        """Mind om det, der har et klokkeslæt: en halv time før, og når det er nu."""
        since, now = self._clock, self.now
        self._clock = now
        await self._remind_lists_clock(since, now)
        await self._remind_rides(since, now)
        if self.book.away or not self.book.settings["tasks"]:
            return

        def hit(at: datetime | None) -> str:
            return next(
                (("soon", "its_time")[i] for i, early in reversed([*enumerate(SOON)])
                 if at and since < at - early <= now), "",
            )  # fmt: skip

        for task in [t for t in self.book.all_tasks() if not t["done"]]:
            if key := hit(self.at(task)):
                title = self.say(key, time=task["time"], text=task["text"])
                actions = [{"action": TASK_DONE + task["id"], "title": self.say("did")}]
                await self._push(
                    title, self.say("soon_text"), f"postmate-{task['id']}", actions,
                    self._phones_for(task), f"/{PANEL_URL}?task={task['id']}", "now",
                )  # fmt: skip
        for row in [r for r in self.book.stars if r["open"] and "T" in r["at"]]:
            at = datetime.fromisoformat(row["at"]).replace(tzinfo=self.zone)
            if key := hit(at):
                line = self.say("give_line", what=self.what(row), who=self.name(row["who"]) or "?")
                title = self.say(key, time=row["at"][11:], text=line)
                actions = [{"action": SERVED + row["id"], "title": self.say("served")}]
                await self._push(
                    title, self.say("give", what=self.what(row)), f"postmate-{row['id']}", actions,
                    self._giving(row), f"/{PANEL_URL}?points=", "now",
                )  # fmt: skip

    def _giving(self, row: Mapping[str, Any]) -> list[str]:
        """Telefonerne hos dem, der skal give det købte."""
        return self._own_phones(row["to"]) or self._grown_phones(row["who"])

    def when(self, at: str) -> str:
        """ "nu", "i dag kl. 17:30" eller "den 3/1" """
        if at in ("", NOW):
            return self.say("now").lower() if at else ""
        day = self.day_name(at[:10])
        return self.say("at_day", day=day, time=at[11:]) if at[11:] else day

    async def _pressed(self, event: Event) -> None:
        action = str(event.data.get("action") or "")
        if action.startswith(ANSWER):
            await self._answered(action, event.data.get("reply_text"))
            return
        if action.startswith(TASK_DONE):
            key = action.removeprefix(TASK_DONE)
            task = self.book.tasks.get(key)
            # To tryk på samme besked må ikke springe en gang over
            if task and (task["last"] or {}).get("day") != self.today.isoformat():
                await self.move_task(key, "done", self.person(event.context.user_id))
            return
        if action.startswith((STAR_OK, STAR_NO)):
            try:
                key, ok = action.split(":", 1)[1], action.startswith(STAR_OK)
                await self.approve(key, ok, self.person(event.context.user_id))
            except BookError:
                return  # nogen har allerede svaret, eller det var barnet selv
            return
        by = self.person(event.context.user_id)
        try:
            if action.startswith(SERVED):
                await self.serve(action.removeprefix(SERVED), True, by)
            elif action.startswith(GIFT):
                await self.buy_gift(action.removeprefix(GIFT), by)
            elif action.startswith(BAG):
                day, _, who = action.removeprefix(BAG).partition(":")
                self.book.pack_bag(who, day, self.today)
                await self.changed()
            elif action.startswith((RIDE, CANT)):
                await self._ride_pressed(action, by)
            elif action.startswith(FED):
                key, _, meal = action.removeprefix(FED).partition(":")
                await self.feed(key, meal, True, by)
            elif action.startswith(CARED):
                key, _, care = action.removeprefix(CARED).partition(":")
                # Et tryk på en gammel besked må ikke flytte den næste gang
                if (key, care) in self.book.care_soon(self.today):
                    self.book.cared(key, care, self.today)
                    await self.changed()
            elif action.startswith(PILL):
                key, _, dose = action.removeprefix(PILL).partition(":")
                row = self.book.pills.get(key) or {}
                # Knappen er kun sendt til telefoner, der må trykke på den, også når de ikke
                # må se, hvad det er
                await self.take_pill(key, dose, True, row.get("who", ""))
            elif action.startswith(SOLVED):
                key = action.removeprefix(SOLVED)
                # To tryk på samme besked må ikke springe en gang over
                if self.book.one_list(key)["last"] != self.today.isoformat():
                    await self.solve_list(key, True)
            elif action.startswith(KEEP):
                self.book.keep(action.removeprefix(KEEP))
                await self.changed()
        except BookError:
            return  # det er allerede gjort
        day = action.removeprefix(OUT)
        if day == action:
            return
        try:
            self.book.put_out(day)
        except BookError:
            return
        await self.changed()

    async def add_parcel(self, raw: dict[str, Any], follow: str) -> dict[str, Any]:
        """Gem pakken, og bed fragtfirmaets integration følge den, hvis den kan."""
        if follow and (follow not in self.trackers() or not raw.get("number")):
            raise BookError("follow")
        key, refused = self.book.save_parcel(raw, self.today), False
        if follow:
            try:
                await self.hass.services.async_call(
                    follow, "track_parcel", {"tracking_code": raw["number"]}, blocking=True
                )
            except Exception as err:  # noqa: BLE001 - pakken er gemt, også når firmaet siger nej
                _LOGGER.debug("%s ville ikke følge pakken: %s", follow, type(err).__name__)
                refused = True
        self._due.pop(barcode(raw.get("number")), None)
        await self.changed()
        self.entry.async_create_background_task(self.hass, self.follow(), "postmate follow")
        return {"id": key, "refused": refused}

    async def save_backup(self) -> Path:
        """Til den samlede backup af alle Mate-apps."""
        return await copies.save(self.hass, DOMAIN, BACKUP, self.book.backup())

    async def _open_backup(self, path: Path) -> Book:
        data = await copies.load(self.hass, path, DOMAIN, BACKUP)
        try:
            return Book.restore(data, self.today)
        except BookError as err:
            raise copies.CopyError(str(err)) from err

    async def look_backup(self, path: Path) -> str:
        book = await self._open_backup(path)
        return self.say(
            "backup", parcels=len(book.parcels), tasks=len(book.tasks), notes=len(book.notes)
        )

    async def use_backup(self, path: Path) -> bool:
        self.seen = await self._open_backup(path)
        await self.use_import(True)
        return True

    async def use_import(self, replace: bool) -> None:
        """Hent den backup, der lige er set."""
        if self.seen is None:
            raise BookError("gone")
        if replace:
            self.seen.away = self.book.away  # rejsen er nu og ikke dengang
            if self.book.settings["admins"]:  # en gammel fil må ikke give rettighederne tilbage
                keep = {k: self.book.settings[k] for k in ("admins", "admin_points")}
                self.seen.set_settings(keep)
            self.book = self.seen
        else:
            self.book.add_missing(self.seen)
        self.seen = None
        self._ready_game()
        await self.changed()
        await self.refresh()

    # --- beskeder --------------------------------------------------------------------------

    async def test(self) -> int:
        """Til de fælles telefoner og til hver persons egen."""
        phones = [*self.book.settings["phones"], *self.own_phones().values()]
        return await self._push("PostMate", "📬 ✓", "postmate-test", phones=phones, level="now")

    async def _push(
        self,
        title: str,
        message: str,
        tag: str,
        actions: list[dict[str, str]] | None = None,
        phones: list[str] | None = None,
        url: str = f"/{PANEL_URL}",
        level: str = "normal",
        image: str = "",
    ) -> int:
        """Send til de valgte telefoner. Svarer med, hvor mange der fik den."""
        data: dict[str, Any] = {"tag": tag, "url": url, "clickAction": url}
        if image:
            data["image"] = image
        if actions:
            data["actions"] = actions
        sent = 0
        for phone in dict.fromkeys(self.book.settings["phones"] if phones is None else phones):
            if not self.hass.services.has_service("notify", phone):
                continue
            try:
                await post.send(
                    self.hass, phone, {"title": title, "message": message, "data": data}, level
                )
                sent += 1
            except HomeAssistantError as err:
                _LOGGER.warning("Beskeden til %s kunne ikke sendes: %s", phone, err)
        return sent
