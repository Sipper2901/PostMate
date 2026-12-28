# PostMate

🇩🇰 [Læs på dansk](README.md)

[![Release](https://img.shields.io/github/v/release/Sipper2901/PostMate)](https://github.com/Sipper2901/PostMate/releases)

**What goes out, what comes in, and what happens today?** PostMate gathers parcels, waste days and events on one screen, ready for your hallway.

<img src="docs/gangskaerm.png" width="620" alt="Hallway screen with clock, waste, events and parcels"> <img src="docs/telefon.png" width="200" alt="PostMate on the phone">

## Features

- 🗑️ **Put out tonight.** The day before collection, the top of the screen says which bins go out. Tap *It's out*, and everyone at home knows.
- 📅 **Events** from the calendars you choose, each with its own colour. If waste is also in your own calendar, it is only shown once.
- 📦 **Parcels** from the carriers' integrations and from you. The same parcel from two places becomes one.
- 📋 **Paste the message from the carrier**, and PostMate finds the carrier, number, place and code.
- 🔑 **Codes are hidden** until tapped, so visitors don't see them.
- 📌 **Notes** to the others at home.
- 🖥️ **Hallway screen:** a large clock, full screen, dark at night. The screen remembers it after a restart.
- ☔ **The weather**, and when it starts to rain.
- 🔔 **Messages on your phone:** bins the evening before, parcels that move, and an overview of the day in the morning.
- 💾 **Export and import** of everything as one file.

## Where does it come from?

| | Source |
|---|---|
| Waste | A waste calendar or sensors with dates. Found in, for example, [Waste Collection Schedule](https://github.com/mampfes/hacs_waste_collection_schedule) |
| Events | Every calendar in Home Assistant: Google, iCloud, CalDAV, Outlook, local and so on |
| Parcels | The integrations from [ha-parcel-integrations](https://ha-parcel-integrations.github.io/), such as GLS, PostNord, DAO and Posten/Bring. Also Home Assistant's own 17TRACK. PostMate finds them by itself |
| Parcels without an integration | You enter or paste them, and update their status yourself |
| Weather | A weather entity in Home Assistant |

## Installation

1. Open Marketplace (formerly HACS) in Home Assistant, tap the three dots and choose **Custom repositories**.
2. Add `https://github.com/Sipper2901/PostMate` as an **Integration**, download PostMate and restart. Requires Home Assistant 2026.2 or later.
3. Go to **Settings → Devices & services → Add integration** and choose **PostMate**.
4. Open **PostMate** in the menu, tap the cog, and choose waste, calendars, weather and phones.
5. Open PostMate on the screen in your hallway and tap 🖥️ for the hallway screen. The cross closes it again.

There is also a card for your dashboards. It is called **PostMate**.

## Actions

| Action | What it does |
|---|---|
| `postmate.add_parcel` | Puts a parcel on the screen. `name`, and optional `number`, `carrier`, `place`, `code` and `day` |
| `postmate.add_note` | Writes a note. `text`, and optional `until`, which is the last day |
| `postmate.get_overview` | Answers with parcels, waste, events and notes. Codes are not included |

There are also sensors for parcels coming, parcels ready to collect and the next waste collection.

## Good to know

- **Everyone signed in to Home Assistant sees the same.** Only choose calendars the whole house may see. Codes are hidden on the screen, but not locked.
- **A pasted message** is read on your screen and not sent anywhere. Check the fields before saving, as messages vary.
- **Track parcel** opens the carrier's page or 17TRACK. The number is only sent there when you tap.
- **Events and weather** are fetched every quarter of an hour. Parcels update when their integration does.
- **The screen is kept on** where the browser allows it. That normally requires https. Otherwise turn it on in the tablet's own settings.
- The hallway screen is dark from 22:00 to 06:00.
- Only administrators can change settings. Everyone can add parcels and notes.
