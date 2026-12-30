"""Alle trofæerne. Et nyt bliver bare skrevet på listen; tegningen laver skærmen selv.

ROWS har hver sit navn. Resten er rækker, hvor navnet er et forled og en rang: Opvaskelærling,
Opvaskesvend, Opvaskemester. De er lavet, så der også er noget at gå efter om mange år.
"""

# ruff: noqa: E501
from __future__ import annotations

import re
from datetime import date
from typing import Any

# Hvad der skal til. {n} er tallet
HOW = {
    "xp": ("Saml {n} XP", "Collect {n} XP"),
    "level": ("Nå niveau {n}", "Reach level {n}"),
    "done": ("Lav {n} opgaver", "Do {n} tasks"),
    "active": ("Lav noget på {n} forskellige dage", "Do something on {n} different days"),
    "streak": ("Lav en opgave {n} dage i træk", "Do a task {n} days in a row"),
    "most": ("Lav {n} opgaver på én dag", "Do {n} tasks in one day"),
    "high": ("Lav {n} vigtige opgaver", "Do {n} important tasks"),
    "big": ("Lav {n} opgaver til mindst 50 XP", "Do {n} tasks worth at least 50 XP"),
    "ontime": ("Lav {n} opgaver til tiden", "Do {n} tasks on time"),
    "early": ("Lav {n} opgaver før kl. 8", "Do {n} tasks before 8 am"),
    "late": ("Lav {n} opgaver efter kl. 21", "Do {n} tasks after 9 pm"),
    "weekend": ("Lav {n} opgaver i weekenden", "Do {n} tasks at weekends"),
    "help": ("Tag {n} opgaver, der ikke var dine", "Do {n} tasks that weren't yours"),
    "goals": ("Nå ugens fælles mål {n} gange", "Reach the shared weekly goal {n} times"),
    "bonus": ("Få {n} bonusser", "Get {n} bonuses"),
    "earned": ("Tjen {n} point i alt", "Earn {n} points in total"),
    "saved": ("Hav {n} point på én gang", "Have {n} points at once"),
    "bought": ("Køb {n} ting i butikken", "Buy {n} things in the shop"),
    "cups": ("Vind {n} trofæer", "Win {n} trophies"),
}
# (måltal, tal, ikon, dansk, engelsk). Tallene stiger inden for hvert måltal
ROWS: list[tuple[str, int, str, str, str]] = [
    ("xp", 10, "🌱", "Første skridt", "First steps"),
    ("xp", 50, "🌿", "Det spirer", "Sprouting"),
    ("xp", 100, "🍀", "De første hundrede", "First hundred"),
    ("xp", 250, "🌻", "I fuldt flor", "In full bloom"),
    ("xp", 500, "🌳", "Husets eg", "The house oak"),
    ("xp", 1000, "🏅", "Tusindkunstner", "Jack of all trades"),
    ("xp", 1500, "🎈", "Til tops", "Up, up and away"),
    ("xp", 2000, "🚀", "Raketten", "Rocket"),
    ("xp", 3500, "🦸", "Superhelt", "Superhero"),
    ("xp", 5000, "👑", "Husets majestæt", "Royalty"),
    ("xp", 7500, "💎", "Diamanten", "The diamond"),
    ("xp", 10000, "🐉", "Dragetæmmer", "Dragon tamer"),
    ("xp", 15000, "🌋", "Ustoppelig", "Unstoppable"),
    ("xp", 25000, "🪐", "Ude af denne verden", "Out of this world"),
    ("xp", 50000, "🌌", "Mælkevejen", "The Milky Way"),
    ("xp", 100000, "🔱", "Udødelig", "Immortal"),
    ("level", 2, "🪜", "Et trin op", "One step up"),
    ("level", 3, "🧒", "Rigtig hjælper", "Real helper"),
    ("level", 5, "🛵", "Fuld fart", "Full speed"),
    ("level", 8, "🎓", "Udlært", "Graduate"),
    ("level", 10, "🏎️", "Tocifret", "Double digits"),
    ("level", 12, "🥋", "Sort bælte", "Black belt"),
    ("level", 16, "♟️", "Stormester", "Grand master"),
    ("level", 20, "🦁", "Løvehjerte", "Lionheart"),
    ("level", 25, "🏰", "Borgherre", "Lord of the castle"),
    ("level", 30, "🗡️", "Legende", "Legend"),
    ("level", 45, "🦄", "En ægte myte", "A true myth"),
    ("level", 60, "🌠", "Over alle bjerge", "Beyond the stars"),
    ("done", 1, "☑️", "Den første", "The first one"),
    ("done", 5, "✋", "Høj fem", "High five"),
    ("done", 10, "🔟", "Tieren", "Perfect ten"),
    ("done", 25, "🧹", "Kostemester", "Broom master"),
    ("done", 50, "🧽", "Skuresvamp", "Super sponge"),
    ("done", 75, "🧺", "Vasketøjets skræk", "Laundry's nightmare"),
    ("done", 100, "💯", "Hundrede klaret", "One hundred done"),
    ("done", 150, "🔧", "Håndværker", "Craftsperson"),
    ("done", 250, "🛠️", "Altmuligmand", "Handy one"),
    ("done", 365, "🐝", "Flittig som en bi", "Busy as a bee"),
    ("done", 500, "🏋️", "Muskler af stål", "Muscles of steel"),
    ("done", 750, "🐜", "Myreflittig", "Tireless ant"),
    ("done", 1000, "🏛️", "Et monument værd", "Worth a monument"),
    ("done", 2500, "🗿", "Hugget i sten", "Carved in stone"),
    ("done", 5000, "🌇", "Byens skytshelgen", "Patron of the city"),
    ("active", 5, "👣", "Fodspor", "Footprints"),
    ("active", 10, "🥾", "På vandring", "On the trail"),
    ("active", 25, "🧭", "Fast kurs", "Steady course"),
    ("active", 50, "🗺️", "Eventyrer", "Adventurer"),
    ("active", 100, "⛺", "Godt inventar", "Part of the furniture"),
    ("active", 200, "🚂", "Damplokomotiv", "Steam engine"),
    ("active", 365, "🎡", "Et helt års dage", "A year of days"),
    ("active", 730, "🧙", "Den vise", "The wise one"),
    ("streak", 2, "🕯️", "Gnisten", "The spark"),
    ("streak", 3, "🔥", "Tre på stribe", "Three in a row"),
    ("streak", 5, "🎸", "Fem i takt", "Five in time"),
    ("streak", 7, "📅", "En hel uge", "A whole week"),
    ("streak", 14, "⚡", "To uger uden pause", "Two weeks straight"),
    ("streak", 21, "🧠", "Nu er det en vane", "Now it's a habit"),
    ("streak", 30, "🌙", "En måned i træk", "A month in a row"),
    ("streak", 45, "🏄", "På bølgen", "Riding the wave"),
    ("streak", 60, "🧊", "Iskold ro", "Ice cold"),
    ("streak", 100, "🏔️", "Hundrede dage", "Hundred days"),
    ("streak", 200, "☄️", "Kometen", "The comet"),
    ("streak", 365, "🌍", "Hele vejen rundt", "Once around the sun"),
    ("most", 3, "🎯", "Hattrick", "Hat trick"),
    ("most", 5, "🌪️", "Hvirvelvind", "Whirlwind"),
    ("most", 7, "🎢", "Rutsjebanen", "Roller coaster"),
    ("most", 10, "🤖", "Maskinen", "The machine"),
    ("most", 15, "🐙", "Otte arme", "Eight arms"),
    ("most", 20, "🦾", "Er du ægte?", "Are you real?"),
    ("high", 1, "❗", "Når det gælder", "When it counts"),
    ("high", 5, "📣", "Klar til kamp", "Ready for action"),
    ("high", 10, "🚒", "Brandslukker", "Firefighter"),
    ("high", 25, "🚁", "Redningsholdet", "Rescue team"),
    ("high", 50, "🧯", "Rolig under pres", "Calm under pressure"),
    ("high", 100, "🛡️", "Hjemmets skjold", "Shield of the home"),
    ("high", 250, "🦅", "Ørnen", "The eagle"),
    ("big", 1, "🥊", "Den tunge", "Heavyweight"),
    ("big", 5, "🐂", "Stærk som en okse", "Strong as an ox"),
    ("big", 10, "🚜", "Traktoren", "The tractor"),
    ("big", 25, "🐘", "Elefanten", "The elephant"),
    ("big", 50, "🏗️", "Bygmester", "Master builder"),
    ("big", 100, "🦖", "Dinosaur", "Dinosaur"),
    ("ontime", 1, "⏱️", "Lige til tiden", "Just in time"),
    ("ontime", 5, "⏰", "Vækkeuret", "Alarm clock"),
    ("ontime", 10, "🚌", "Nåede bussen", "Caught the bus"),
    ("ontime", 25, "⌚", "Schweizerur", "Swiss watch"),
    ("ontime", 50, "🕰️", "Bedstefars ur", "Grandfather clock"),
    ("ontime", 100, "🚆", "Aldrig forsinket", "Never late"),
    ("ontime", 300, "🛰️", "Atomur", "Atomic clock"),
    ("ontime", 600, "⌛", "Tidens herre", "Lord of time"),
    ("early", 1, "🐓", "Hanen galer", "Rooster"),
    ("early", 5, "🥐", "Før morgenbrødet", "Before breakfast"),
    ("early", 10, "🌅", "Morgenfrisk", "Early bird"),
    ("early", 25, "🐦", "Lærken", "The lark"),
    ("early", 50, "☕", "Før kaffen", "Before coffee"),
    ("early", 100, "☀️", "Solopgang", "Sunrise"),
    ("late", 1, "🌜", "Natteravn", "Night owl"),
    ("late", 5, "🌃", "Byen sover", "The city sleeps"),
    ("late", 10, "🦉", "Uglen", "The owl"),
    ("late", 25, "🔦", "Med lommelygte", "By torchlight"),
    ("late", 50, "🦇", "Flagermusen", "The bat"),
    ("late", 100, "🌕", "Fuldmåne", "Full moon"),
    ("weekend", 1, "🥞", "Søndagspandekager", "Sunday pancakes"),
    ("weekend", 5, "🛋️", "Sofahelten", "Sofa hero"),
    ("weekend", 10, "🪴", "Grønne fingre", "Green fingers"),
    ("weekend", 25, "🏖️", "Først arbejde, så fri", "Work first, then play"),
    ("weekend", 50, "🎷", "Lørdagsjazz", "Saturday jazz"),
    ("weekend", 100, "🎪", "Cirkusdirektør", "Ringmaster"),
    ("help", 1, "🤝", "Hjælpende hånd", "Helping hand"),
    ("help", 5, "🧸", "Bamsekram", "Bear hug"),
    ("help", 10, "💛", "Hjerte af guld", "Heart of gold"),
    ("help", 25, "🐕", "Husets bedste ven", "Everyone's best friend"),
    ("help", 50, "🧚", "Husalf", "House elf"),
    ("help", 150, "😇", "Skytsengel", "Guardian angel"),
    ("help", 300, "🕊️", "Fredsdue", "Dove of peace"),
    ("goals", 1, "🧩", "Holdspiller", "Team player"),
    ("goals", 5, "🚣", "Samme båd", "Same boat"),
    ("goals", 10, "🎻", "Orkestret", "The orchestra"),
    ("goals", 25, "⚽", "Drømmeholdet", "The dream team"),
    ("goals", 52, "🏟️", "Et år som hold", "A year as a team"),
    ("bonus", 1, "🎀", "En uventet gave", "A nice surprise"),
    ("bonus", 5, "🍬", "Forkælet", "Spoiled"),
    ("bonus", 10, "🌈", "For enden af regnbuen", "End of the rainbow"),
    ("bonus", 25, "🧁", "Glasur på toppen", "Icing on the cake"),
    ("earned", 50, "🪙", "Den første skilling", "First coin"),
    ("earned", 100, "🐷", "Sparegris", "Piggy bank"),
    ("earned", 250, "👛", "Fyldt pung", "Full purse"),
    ("earned", 500, "💵", "Lønningsdag", "Payday"),
    ("earned", 1000, "🏦", "Bankdirektør", "Bank manager"),
    ("earned", 2500, "💰", "Pengesæk", "Money bag"),
    ("earned", 5000, "🤑", "Rigmand", "Loaded"),
    ("earned", 10000, "🏴‍☠️", "Skattekisten", "Treasure chest"),
    ("earned", 25000, "🛥️", "Egen yacht", "Own yacht"),
    ("saved", 100, "🐿️", "Egern med forråd", "Squirrel's stash"),
    ("saved", 250, "🍯", "Honningkrukken", "Honey pot"),
    ("saved", 500, "🔐", "Pengeskabet", "The safe"),
    ("saved", 1000, "🏺", "Skatten i krukken", "Treasure in the jar"),
    ("saved", 2500, "🐲", "Vogter af skatten", "Keeper of the hoard"),
    ("bought", 1, "🛍️", "Første køb", "First buy"),
    ("bought", 5, "🍦", "Selvforkælelse", "Treat yourself"),
    ("bought", 10, "🛒", "Stamkunde", "Regular"),
    ("bought", 25, "🎠", "Livet er en fest", "Life is a party"),
    ("bought", 50, "🎁", "Butikkens bedste ven", "Best customer"),
    ("bought", 100, "🏬", "Eget stormagasin", "Own department store"),
    ("cups", 5, "🧲", "Samler", "Collector"),
    ("cups", 10, "🗄️", "Fyldt hylde", "Full shelf"),
    ("cups", 25, "🏆", "Trofæjæger", "Trophy hunter"),
    ("cups", 50, "🖼️", "Eget museum", "Own museum"),
    ("cups", 100, "🐺", "Lederen af flokken", "Leader of the pack"),
    ("cups", 150, "🎇", "Pokalregn", "Raining trophies"),
]
# Særlige dage: (måned, dag, ikon, dansk, engelsk, hvornår på dansk, hvornår på engelsk)
DAYS = [
    (1, 1, "🎆", "Nyt år, nye kræfter", "New year, new energy", "nytårsdag", "New Year's Day"),
    (2, 14, "💘", "Amor", "Cupid", "valentinsdag", "Valentine's Day"),
    (2, 29, "🐸", "Skudårsfrøen", "Leap frog", "den 29. februar", "29 February"),
    (3, 14, "🥧", "Cirklens areal", "Pi day", "den 14. marts, pi-dagen", "14 March, pi day"),
    (4, 1, "🤡", "Ikke en aprilsnar", "No April fool", "den 1. april", "1 April"),
    (5, 4, "🌟", "Kraften er med dig", "May the 4th", "den 4. maj", "4 May"),
    (6, 5, "🎏", "Fædrelandets helt", "Hero of the nation", "grundlovsdag", "5 June"),
    (6, 23, "🧹", "Heksens afløser", "The witch's stand-in", "sankthansaften", "Midsummer's Eve"),
    (7, 20, "🌑", "Et lille skridt", "One small step", "den 20. juli, månedagen",
     "20 July, moon day"),
    (8, 8, "😺", "Kattens hjælper", "The cat's helper", "den 8. august, kattens dag",
     "8 August, cat day"),
    (10, 31, "🎃", "Græskarhoved", "Pumpkin head", "halloween", "Halloween"),
    (11, 10, "🦢", "Mortens and", "St Martin's goose", "mortensaften", "St Martin's Eve"),
    (12, 13, "👸", "Luciabrud", "Lucia", "luciadag", "St Lucy's Day"),
    (12, 24, "🎄", "Nissehjælper", "Santa's helper", "juleaften", "Christmas Eve"),
    (12, 25, "⛄", "Snemand", "Snowman", "juledag", "Christmas Day"),
    (12, 31, "🥂", "Sidste opgave i år", "Last one of the year", "nytårsaften", "New Year's Eve"),
]  # fmt: skip
TIERS = 6  # bronze, sølv, guld, smaragd, safir og den sidste, regnbuen
RANKS = [
    ("spire", "sprout"), ("lærling", "apprentice"), ("hjælper", "helper"), ("svend", "hand"),
    ("ven", "friend"), ("kender", "buff"), ("ekspert", "expert"), ("haj", "shark"),
    ("mester", "master"), ("stormester", "grand master"), ("helt", "hero"),
    ("troldmand", "wizard"), ("kæmpe", "giant"), ("legende", "legend"), ("majestæt", "majesty"),
]  # fmt: skip
# Flere trin til dem ovenfor: måltal: (forled på dansk, engelsk, ikoner, tallene)
MORE: dict[str, tuple[str, str, str, list[int]]] = {
    "xp": ("Energi", "Energy", "🔋 💡 🌞 🎖️ 🧨", [
        25, 75, 150, 350, 750, 1250, 2750, 4250, 6000, 8500, 12500, 20000, 30000, 40000, 75000,
    ]),
    "level": ("Rang", "Rank", "🎗️ 🪖 ⚔️ 🏹 📯", [4, 6, 7, 14, 18, 22, 27, 35, 40, 50, 55, 70, 80, 90, 100]),
    "done": ("Arbejds", "Work", "🧤 🔨 ⚙️ 🪛 🏭", [
        15, 35, 60, 125, 200, 300, 400, 600, 850, 1250, 1500, 2000, 3000, 4000, 7500,
    ]),
    "active": ("Hverdags", "Everyday", "🏡 🚪 🚲 📆 🪑", [
        2, 15, 35, 75, 125, 150, 250, 300, 450, 550, 650, 900, 1000, 1500, 2000,
    ]),
    "streak": ("Flamme", "Flame", "🔥 🧨 🌶️ 🏕️ 🌋", [
        4, 6, 10, 18, 25, 35, 50, 75, 125, 150, 175, 250, 300, 330, 400,
    ]),
    "most": ("Turbo", "Turbo", "💨 🏁 🛼 🐇 🛹", [2, 4, 6, 8, 9, 12, 14, 17, 25, 30]),
    "high": ("Alarm", "Alarm", "🚨 🚑 📟 🔔 🥁", [2, 3, 15, 35, 75, 125, 150, 200, 300, 400, 500, 750]),
    "big": ("Kraft", "Power", "💪 🧱 ⛏️ 🪨 🦍", [2, 3, 15, 20, 35, 75, 150, 200, 250, 300, 400, 500]),
    "ontime": ("Ur", "Clock", "🕐 🕓 🕕 🕘 🕛", [
        3, 15, 35, 75, 125, 150, 200, 250, 400, 500, 750, 1000, 1500, 2000,
    ]),
    "early": ("Morgen", "Morning", "🌄 🥣 🧃 🚿 🍳", [2, 3, 15, 35, 75, 125, 150, 200, 250, 300, 400, 500]),
    "late": ("Nat", "Night", "🌛 🌌 🛌 🦝 ⭐", [2, 3, 15, 35, 75, 125, 150, 200, 250, 300, 400, 500]),
    "weekend": ("Weekend", "Weekend", "🍿 🎳 🎨 🎣 🪁", [
        3, 15, 35, 75, 125, 150, 200, 250, 300, 400, 500, 750, 1000,
    ]),
    "help": ("Venne", "Buddy", "💚 🫶 🤗 🦮 🌼", [2, 3, 15, 35, 75, 100, 200, 250, 400, 500, 750, 1000]),
    "goals": ("Hold", "Team", "🏉 🏐 🏒 🎽 🏀", [2, 3, 8, 15, 20, 30, 40, 75, 104, 156, 208, 260]),
    "bonus": ("Gave", "Gift", "🎁 🎉 💐 🍭 🍩", [2, 3, 8, 15, 20, 35, 50, 75, 100, 150, 200]),
    "earned": ("Mønt", "Coin", "🪙 💴 💶 🧾 💳", [
        10, 25, 150, 350, 750, 1500, 3500, 7500, 15000, 20000, 35000, 50000, 75000, 100000,
    ]),
    "saved": ("Spare", "Savings", "🏦 💼 🥚 🌰 🗝️", [
        50, 150, 350, 750, 1500, 2000, 3500, 5000, 7500, 10000,
    ]),
    "bought": ("Butiks", "Shop", "🧢 🎧 🧋 🪅 👟", [2, 3, 15, 35, 75, 150, 200, 250, 300, 400, 500]),
    "cups": ("Pokal", "Trophy", "🥇 🎖️ 🏵️ 🥈 🏆", [
        15, 20, 35, 75, 125, 175, 200, 250, 300, 350, 400, 500, 600, 700, 800,
    ]),
}  # fmt: skip
# Husarbejde, kendt på ordene i opgaven: (id, forled, engelsk, hvad det er, engelsk, ikoner, ordene)
CHORES = [
    ("dishes", "Opvaske", "Dish", "opvask", "the dishes", "🍽️ 🥄 🧽", r"opvask|\bdish"),
    ("laundry", "Vasketøjs", "Laundry", "vasketøj", "laundry", "🧺 👕 🧦",
     r"vasketøj|tøjvask|vaske? tøj|\bvaskemaskine|tørretumbler|læg(ge)? tøj|\bstryg|\blaundry|\biron"
     r"|\bwashing machine|\bdryer"),
    ("vacuum", "Støvsuger", "Vacuum", "støvsugning", "vacuuming", "🌀 🧹 🛞",
     r"støvsug|\bvacuum|\bhoover"),
    ("floors", "Gulv", "Floor", "gulve", "floors", "🪣 🧼 🦶", r"\bgulv|\bfeje?\b|\bfloor|\bmop|\bsweep"),
    ("trash", "Skralde", "Bin", "skrald og pant", "bins and recycling", "🗑️ ♻️ 🥫",
     r"skrald|affald|\bpant|genbrug|\btrash|\bbins?\b|garbage|rubbish|recycl"),
    ("cooking", "Køkken", "Chef", "madlavning", "cooking", "👨‍🍳 🍲 🥘",
     r"aftensmad|\blav(e)? mad|madlavning|madpakke|\bbage?\b|\bcook|\bbake|\bdinner|\blunch"),
    ("kitchen", "Køleskabs", "Fridge", "køkkenet", "the kitchen", "🧊 🍴 🥡",
     r"\bkøkken|køleskab|fryser|\bovn|komfur|\bkitchen|\bfridge|\boven"),
    ("shopping", "Indkøbs", "Shopping", "indkøb", "shopping", "🛒 🥕 🥖",
     r"indkøb|\bhandl|\bkøbe?\b|\bshopping|grocer|\bbuy"),
    ("garden", "Have", "Garden", "haven", "the garden", "🌷 🪓 🍂",
     r"\bhaven|havearbejde|\bgræs|plæne|\bhæk|ukrudt|\bgarden|\blawn|\bmow|\bweed"),
    ("plants", "Blomster", "Flower", "planter", "plants", "🪴 💧 🌺",
     r"blomst|\bplante|\bvand planter|\bplants?\b|flowers?\b"),
    ("pets", "Dyre", "Pet", "kæledyr", "pets", "🐾 🐈 🐶",
     r"\bhund|\bkat(ten|te|tebakke)?\b|kattebakke|kanin|\bfodr|\bluft|\bdogs?\b|\bcats?\b|\bpets?\b|\blitter"),
    ("bathroom", "Bade", "Bathroom", "badeværelset", "the bathroom", "🚿 🚽 🛁",
     r"badeværelse|toilet|\bwc\b|bruse|\bbathroom|\bshower"),
    ("beds", "Senge", "Bed", "senge", "beds", "🛏️ 🛌 💤", r"\bseng|sengetøj|\bbeds?\b|\bsheets"),
    ("tidying", "Oprydnings", "Tidy", "oprydning", "tidying up", "📦 🧸 🗃️",
     r"\bryd|oprydning|værelse\b|\btidy|clean up|\brooms?\b"),
    ("dusting", "Støv", "Dust", "at tørre støv af", "dusting", "🪶 🪞 🕸️",
     r"\bstøv\b|støvet|tør(re)? af|\bdust"),
    ("windows", "Vindues", "Window", "vinduer", "windows", "🪟 🧴 🌤️", r"vindue|\bpuds|\bwindow"),
    ("wheels", "Garage", "Garage", "biler og cykler", "cars and bikes", "🚗 🚲 🛞",
     r"\bbil(en)?\b|\bcyk(e)?l|\bcars?\b|\bbikes?\b"),
    ("repairs", "Værktøjs", "Tool", "reparationer", "repairs", "🧰 🪚 🎨",
     r"reparer|\bfiks|\bskift|\bmal(e)?\b|\bsaml|\bfix|\brepair|\bpaint|\breplace"),
    ("school", "Skole", "School", "skole og børn", "school and children", "🎒 📚 ✏️",
     r"lektie|\bbørn|\bhente?\b|\baflever|\bskole|homework|\bschool|\bkids?\b"),
    ("paperwork", "Kontor", "Office", "papirer og regninger", "paperwork and bills", "📎 📞 📬",
     r"regning|\bpapir|\bbetal|\bring(e)?\b|\bbestil|\bbills?\b|\bpay\b|\bcall|\bbook"),
]  # fmt: skip
_CHORES = [(row[0], re.compile(row[6], re.IGNORECASE)) for row in CHORES]
WEEKDAYS = [
    ("Mandags", "Monday", "mandag", "🌚 ☕ 📌"), ("Tirsdags", "Tuesday", "tirsdag", "🌮 🎺 🧱"),
    ("Onsdags", "Wednesday", "onsdag", "🐪 🎻 🍄"), ("Torsdags", "Thursday", "torsdag", "🔨 🌩️ 🥨"),
    ("Fredags", "Friday", "fredag", "🍕 🎉 🪩"), ("Lørdags", "Saturday", "lørdag", "🍬 📺 🎲"),
    ("Søndags", "Sunday", "søndag", "🥯 📰 🚶"),
]  # fmt: skip
MONTHS = [
    ("Januar", "January", "januar", "❄️ 🧣 🎿"), ("Februar", "February", "februar", "🎭 🧤 ⛸️"),
    ("Marts", "March", "marts", "🌷 🌬️ 🐣"), ("April", "April", "april", "☔ 🐰 🌸"),
    ("Maj", "May", "maj", "🌳 🐞 🎓"), ("Juni", "June", "juni", "🍓 🌞 🦋"),
    ("Juli", "July", "juli", "🏖️ 🍦 ⛱️"), ("August", "August", "august", "🌾 🦞 🌻"),
    ("September", "September", "september", "🍎 🍄 🎒"), ("Oktober", "October", "oktober", "🍂 🦊 🌰"),
    ("November", "November", "november", "🌫️ 🕯️ 🫖"), ("December", "December", "december", "🎅 🍪 🎁"),
]  # fmt: skip
CHORE_STEPS = [1, 5, 10, 20, 35, 50, 75, 100, 150, 200, 300, 400, 500, 750, 1000]
WEEKDAY_STEPS = [1, 5, 10, 25, 50, 75, 100, 150, 200, 300, 400, 500]
MONTH_STEPS = [1, 5, 10, 20, 35, 50, 75, 100, 150, 200]
# Hvad gruppen hedder i trofæskabet
NAMES = {
    "xp": ("XP", "XP"), "level": ("Niveau", "Level"), "done": ("Opgaver", "Tasks"),
    "active": ("Aktive dage", "Active days"), "streak": ("Dage i træk", "Days in a row"),
    "most": ("Mange på én dag", "Many in one day"), "high": ("Vigtige", "Important"),
    "big": ("Store opgaver", "Big tasks"), "ontime": ("Til tiden", "On time"),
    "early": ("Tidligt oppe", "Up early"), "late": ("Sent oppe", "Up late"),
    "weekend": ("Weekend", "Weekend"), "help": ("Hjælpsom", "Helpful"),
    "goals": ("Fælles mål", "Shared goals"), "bonus": ("Bonusser", "Bonuses"),
    "earned": ("Tjente point", "Points earned"), "saved": ("Opsparing", "Savings"),
    "bought": ("Butikken", "The shop"), "cups": ("Trofæer", "Trophies"),
    "days": ("Særlige dage", "Special days"),
}  # fmt: skip


def chores(words: str) -> list[str]:
    """Hvad slags husarbejde en opgave er, efter ordene i den."""
    return [key for key, pattern in _CHORES if pattern.search(words)]


def when(day: date) -> tuple[str, str]:
    """Tællerne for ugedagen og måneden."""
    return f"weekday{day.weekday()}", f"month{day.month:02}"


type Row = tuple[int, str, str, str]


def _ranked(da: str, en: str, icons: str, steps: list[int]) -> list[Row]:
    pics = icons.split()
    out = []
    for i, count in enumerate(steps):
        rank = RANKS[i * len(RANKS) // len(steps)]
        out.append((count, pics[i % len(pics)], da + rank[0], f"{en} {rank[1]}"))
    return out


def _build() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    rows: dict[str, list[Row]] = {}
    groups: dict[str, dict[str, Any]] = {}

    def group(key: str, part: str, name: tuple[str, str], how: tuple[str, str] | None) -> None:
        groups[key] = {"part": part, "name": name, "how": how}

    for metric, count, icon, da, en in ROWS:
        rows.setdefault(metric, []).append((count, icon, da, en))
    for metric, more in MORE.items():
        rows[metric] += _ranked(*more)
        group(metric, "main", NAMES[metric], HOW[metric])
    for key, da, en, what, what_en, icons, _ in CHORES:
        rows[key] = _ranked(da, en, icons, CHORE_STEPS)
        name = (what[0].upper() + what[1:], what_en[0].upper() + what_en[1:])
        how = (f"Lav {{n}} opgaver med {what}", f"Do {{n}} tasks with {what_en}")
        group(key, "chores", name, how)
    for i, (da, en, day, icons) in enumerate(WEEKDAYS):
        rows[f"weekday{i}"] = _ranked(da, en, icons, WEEKDAY_STEPS)
        how = (f"Lav {{n}} opgaver på en {day}", f"Do {{n}} tasks on a {en}")
        group(f"weekday{i}", "calendar", (day.capitalize(), en), how)
    for i, (da, en, month, icons) in enumerate(MONTHS, 1):
        rows[f"month{i:02}"] = _ranked(da, en, icons, MONTH_STEPS)
        how = (f"Lav {{n}} opgaver i {month}", f"Do {{n}} tasks in {en}")
        group(f"month{i:02}", "calendar", (da, en), how)
    group("days", "calendar", NAMES["days"], None)

    out: dict[str, dict[str, Any]] = {}
    for metric, found in rows.items():
        for rank, (count, icon, da, en) in enumerate(sorted(found)):
            out[f"{metric}{count}" if metric[-1].isalpha() else f"{metric}-{count}"] = {
                "metric": metric, "group": metric, "n": count, "icon": icon, "name": (da, en),
                "rank": rank, "tier": rank * TIERS // len(found),
            }  # fmt: skip
    for rank, (month, day, icon, da, en, at, at_en) in enumerate(DAYS):
        key = f"day{month:02}{day:02}"
        out[key] = {
            "metric": key, "group": "days", "n": 1, "icon": icon, "name": (da, en), "rank": rank,
            "tier": -1, "how": (f"Lav en opgave {at}", f"Do a task on {at_en}"),
        }  # fmt: skip
    return out, groups


TROPHIES, GROUPS = _build()
# Tællerne, der følger af ordene og datoen
KINDS = [c[0] for c in CHORES]
DATES = [*(f"weekday{i}" for i in range(7)), *(f"month{i:02}" for i in range(1, 13))]
# Ugens udfordring: tælleren, og hvor mange der skal til. Der kommer en ny hver mandag
DARES = [
    ("done", 5), ("active", 4), ("tidying", 2), ("ontime", 3), ("dishes", 3), ("help", 2),
    ("weekend", 2), ("done", 7), ("laundry", 2), ("early", 2), ("cooking", 2), ("active", 5),
    ("vacuum", 1), ("high", 2), ("kitchen", 2), ("most", 3), ("trash", 2), ("done", 10),
    ("bathroom", 1), ("ontime", 5), ("garden", 1), ("help", 3), ("beds", 2), ("active", 6),
]  # fmt: skip

# Familiens udfordring: tælleren, og hvor mange der skal til for hver, der er med. De skal klares
# sammen, og alle skal hjælpe med mindst én
TEAM = [
    ("done", 4), ("ontime", 3), ("tidying", 2), ("done", 6), ("weekend", 2), ("dishes", 2),
    ("help", 1), ("done", 8), ("ontime", 5), ("trash", 1), ("done", 5),
]  # fmt: skip


def dare_text(metric: str, count: int) -> tuple[str, str]:
    """Hvad der skal til, på dansk og engelsk."""
    da, en = GROUPS[metric]["how"]
    if count == 1:
        da, en = da.replace("{n} opgaver", "{n} opgave"), en.replace("{n} tasks", "{n} task")
    return da.format(n=count), en.format(n=count)
