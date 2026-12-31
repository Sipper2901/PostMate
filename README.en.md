# PostMate

🇩🇰 [Læs på dansk](README.md)

[![Release](https://img.shields.io/github/v/release/Sipper2901/PostMate)](https://github.com/Sipper2901/PostMate/releases)

**What goes out, what comes in, and what happens today?** PostMate gathers parcels, waste days and events on one screen, ready for your hallway.

<img src="docs/gangskaerm.png" width="620" alt="Hallway screen with clock, waste, events and parcels"> <img src="docs/telefon.png" width="200" alt="PostMate on the phone">

## Features

- 🗑️ **Put out tonight.** The day before collection, the top of the screen says which bins go out. Tap *It's out*, and everyone at home knows.
- 📅 **Events** from the calendars you choose, each with its own colour. If waste is also in your own calendar, it is only shown once.
- 🏆 **Points and trophies.** Give a task points, and whoever does it earns both XP and points to spend. XP gives new levels and more than 900 trophies, each with its own picture.
- 🛍️ **The shop.** Spend the points on something nice: almost 600 things on 12 shelves, such as food, free time, trips, family, children, couples and small boosts in the game. The 18+ shelf can only be seen by adults who are logged in as themselves, and phone messages don't say what was bought from it. Change the prices and add your own. What you delete doesn't come back with an update, but can be restored one by one or all at once under *Standard items*. A purchase must be confirmed and can be undone for two minutes.
- 🎯 **This week's challenge.** There is a new one every Monday, such as *Do something on 4 different days*. Whoever beats it gets a bonus and a message on their phone. You choose how much it gives, and you can swap it for another.
- 🤝 **Family challenge.** A weekly goal you can only reach together, such as *Do 16 tasks together*. Everyone has to help with at least one, and when you make it, everyone gets the bonus.
- 🎒 **School timetable.** Enter who has what on which days, and what goes in the bag. A message comes the evening before, such as *PE: gym clothes*, and one tap on *Packed* tells everyone it's ready. Lessons can have odd and even weeks, and the timetable pauses during holidays. You can also ask Assist: *What does Anna need to bring tomorrow?*
- 💊 **Medicine reminders.** Enter who takes what and when. You get a message with a *Taken* button, and again after half an hour. It also tells you when there is a week or less left. You choose whether everyone at home can see it. It's only a memory aid, so don't rely on it alone.
- 🤒 **Sick days.** Write down temperature, medicine and notes hour by hour. The other adult can see it, and *Copy for the doctor* has the whole course ready. Children only see their own.
- 🐾 **Pets.** Everyone can see whether the dog has been fed, and by whom. If it hasn't, a message can be sent after half an hour. Vaccination, worming and vet visits are remembered a week before and on the day.
- 🧳 **Packing lists.** Choose weekend, sun, skiing or camping and who is coming, and most of it is filled in. Everyone ticks off the same list, and the evening before you're told what's missing.
- 🗒️ **Checklists.** Write what you need to remember as a list and choose when it must be ready. PostMate asks *Have you remembered …?* beforehand with whatever is missing: the day before or up to a week before, and again on the day. Items you tick off are crossed out but stay on the list. Press *Done* and the list moves down under *Done*, where it stays until you delete it. A list can also come back every day, week or month.
- 🐷 **Saving together.** Save points for something big, such as a day at a theme park. Everyone can add points, and you're told when you reach it.
- 👨‍👩‍👧 **Family goals.** Set a goal, such as *1,000 points and a trip to the cinema*, and let everyone's points count by themselves. Everything you earn from now on moves the goal, and you still keep your points.
- 🚗 **Drop-off and pick-up.** Enter who takes and collects the children on which days. Whoever has the trip is reminded in good time. If they tap *I can't*, the other adults are asked, and the first to tap *I'll do it* has it. The evening before, you're told about trips no one has. You can also ask Assist: *Who picks up Emma tomorrow?*
- 🌠 **Wishes.** Is something missing in the shop? The children can wish for it. An adult sets the price and puts it on the shelf.
- 📋 **Task packs.** Tasks that belong together, such as *Friday cleaning*, with points and XP. Put them all on the board with one tap, and make your own.
- 📷 **Approve with a photo.** When someone else does your task, they take a photo of it. You get it on your phone and say yes or no, and only a yes gives them the points. A no opens the task again. Another adult can also answer, and you can turn off the photo or the approval under the gear.
- 🎁 **Who gives what was bought?** When someone buys something in the shop, you choose who should give it and when: now, a day or a time. They get a message, are reminded and tap *Given*. An item can also have regular people who are always suggested.
- 🔐 **Its own administrators.** Choose who may change points, prices and settings, even if others are administrators in Home Assistant.
- ⚖️ **Different points.** The same task can give more points to the youngest than to the oldest.
- 🧺 **Appliances speak up.** When the dishwasher, washing machine or dryer is done, the task of emptying it appears on the board by itself. It takes turns between those at home, and anyone who was out comes first next time. Works with appliances that have a sensor for what they're doing, e.g. from Home Connect, Miele, LG and Samsung, and with ordinary appliances that [WattMate](https://github.com/Sipper2901/WattMate) follows with a meter.
- 📱 **A phone for each person.** New tasks, and tasks waiting for an answer, go to the right person's phone. If the answer is still missing the next day, there's a reminder. PostMate finds the phone itself, or you choose it under the gear.
- ↩️ **Return deadlines.** Enter the last day to send something back, and you are told in time.
- 🎂 **Birthdays.** Get told well ahead. MenuMate can suggest a cake, and BarMate drinks.
- 💡 **Gift ideas.** Write an idea down when you get it, with price and link. Before the birthday, the message says there are ideas. The person getting the gift can't see them, and a shared screen only shows those for people outside the home.
- 📦 **Parcels without other integrations.** Enter the number, and PostMate follows the parcel itself at PostNord, GLS, Danske Fragtmænd and Budbee.
- ⏰ **No parcels sent back.** Get a message two days before and on the last day a parcel can be collected. If nobody knows the deadline, the message comes after five days.
- 📍 **Near the parcel shop.** Choose a zone, and you are told about the parcel when you pass by.
- ⭐ **Stars and pocket money.** Give a task stars. Children collect them, and an adult can approve first and pay them out. You decide what a star is worth.
- 🎙️ **Talk to Assist:** *Which bin goes out?*, *Are there any parcels today?*, *Put buy milk on the notice board* or *Add present to the checklist*.
- 📧 **Find parcels in e-mails.** One e-mail account per person, and parcels appear by themselves, whatever the carrier.
- 👥 **Several people.** Each parcel has a name, and only the person it is for is told.
- 📋 **Paste the message from the carrier**, and PostMate finds the carrier, number, place and code.
- 🔑 **Codes are hidden** until tapped, so visitors don't see them.
- 📌 **Notes** to the others at home.
- 🗳️ **Votes.** *What shall we do on Saturday?* Write two to eight options and choose who can vote. Everyone gets it on their phone, and when all have voted or the last day has passed, you are told the result. The score is hidden until you have voted yourself.
- 🧸 **Babysitter page.** Important numbers, the address, bedtimes, allergies and tonight's jobs on one page. Share it as a link or a QR code. The link works for 6 hours to 7 days and then expires by itself, and you can close it sooner. Whoever has the link can only see that page. Dinner from MenuMate is on it too, and the babysitter can tick off the jobs, so you can follow along while you're out.
- 💬 **Ask someone on their phone.** Write a note, choose the person, and get the answer back on the board. They can answer with one tap or write their own.
- ☑️ **Tasks for each other.** Give a task to one or more people, set a day and a time, or choose *Now* if it's urgent. Let it repeat or take turns. A message comes half an hour before the time and when the time is up. The note and the latest comments are right there on the slip. The board shows what is left, in progress and done. It is also a to-do list in Home Assistant and a card of its own.
- 🎨 **Your own notice board.** Cork with pins, a whiteboard with magnets, a chalkboard, felt, wood, slate or a line with clips. Choose paper, colours and handwriting too.
- 🖥️ **Hallway screen:** a large clock, full screen, dark at night. The screen remembers it after a restart.
- ☔ **The weather**, and when it starts to rain.
- 🔔 **Messages on your phone:** bins the evening before, parcels that move, and an overview of the day in the morning.
- 💾 **Export and import** of everything as one file.

## Where does it come from?

| | Source |
|---|---|
| Waste | PostMate fetches collection days itself in 43 Danish councils, listed below. The address is the bin's own and need not be yours, and there can be up to 5, for example when the bin stands at another number |
| Waste anywhere else | Your own plan, such as general waste every other Thursday. It works all over the world. Or a calendar in Home Assistant, including a calendar link (ics) with Home Assistant's own Remote calendar |
| Events | Every calendar in Home Assistant: Google, iCloud, CalDAV, Outlook, local and so on |
| PostNord, GLS, Danske Fragtmænd, Budbee | PostMate follows them itself with the tracking number. No account. GLS is looked up through GLS Denmark |
| DAO, Bring, UPS, DHL and others | From the carrier's e-mails or texts. If you have an integration from [ha-parcel-integrations](https://ha-parcel-integrations.github.io/) or 17TRACK, PostMate finds it by itself |
| Weather | A weather entity in Home Assistant |

### Councils PostMate fetches from

Aarhus, Albertslund, Allerød, Ballerup, Faxe, Frederiksberg, Frederikssund, Furesø, Gladsaxe, Greve, Gribskov, Guldborgsund, Halsnæs, Helsingør, Herlev, Hillerød, Holstebro, Horsens, Hvidovre, Høje-Taastrup, Hørsholm, Ishøj, Kalundborg, København, Køge, Lejre, Lemvig, Lolland, Lyngby-Taarbæk, Nordfyns, Næstved, Odsherred, Ringkøbing-Skjern, Roskilde, Rudersdal, Skive, Slagelse, Solrød, Stevns, Struer, Tårnby, Vallensbæk, Vejen.

### Parcels from e-mails

1. Go to **Settings → Devices & services → Add integration → IMAP**. It comes with Home Assistant.
2. Add an account for each person. Gmail and iCloud need an app password, which you create with them.
3. Tick the account under the cog in PostMate, and choose who it belongs to.

Only e-mails that mention a carrier are read. Links in e-mails are never used, as they can be fake.

The calendar marks timed events that overlap. All-day events are excluded. The family may have simultaneous plans, so no event is changed.

## ✨ All Mate apps in one

Open **✨ → Customize home** to choose favorites, large text, simple view, today’s schedule and monthly savings. These settings apply across updated Mate apps for your account in this browser. Simple view puts remaining shortcuts under **All tools**. Use **Reset layout** to return to defaults.

Tap ✨ at the top. The menu is the same in all seven apps and only shows what your apps can use.

- ☀️ **Today.** The most important things from every app in one place. In the evening it also shows what is open or on before you go to bed.
- 📷 **Scan anything.** Take a photo of a receipt, a bottle, a filament spool, a parcel message or a rating plate, and the right app opens with the fields filled in. It needs an AI that can read photos. The photo is only sent to the one you have chosen in Home Assistant.
- 🎉 **Guests** and 🧳 **We're going away.** One tap gets every app ready for your guests, or puts the home on pause until you are back.
- 💰 **Saved.** What the apps have saved you this month and this year. Estimates are marked.
- 🔔 **Notifications.** Quiet at night, wait until I'm home, and several messages gathered into one. Smoke, water, timers and other urgent things always get through.
- 🔎 **Search everything.** Type *drill*, for example, and it looks through all your Mate apps at once.
- 📅 **The week ahead.** Bins, appointments, tasks, dinners, birthdays and warranties for the next seven days. Choose a phone to get it as one weekly message too.
- ↩️ **Undo.** When you delete something, a button right afterwards puts it back.
- 🚀 **Get started.** See what the app has found in your Home Assistant and set it up with one tap.
- 🌙 **Good night.** The last things before bed: what is open or switched on, what happens tomorrow, and what needs to come out of the freezer.
- 🩺 **Health check.** One tap shows whether all your apps are well and what you can do if something isn't. If an app can't save or fetch data for a day, you're told on the phone you choose.
- 💾 **Backup of all apps.** One tap gives you one file with everything from all your Mate apps, including photos, receipts and 3D models. When you import it again, you first see what is in it and choose which apps to use it for. Passwords and keys are not included. Keep the file where only you can get to it.
- 🗓️ **Automatic backup.** Switch it on, and a backup is saved every week in the folder `mates_backup` next to your configuration. The four newest are kept. Tap *Try* to see whether one works without changing anything. Download a copy to your computer now and then, because the folder is on the same disk.

### Ask Mate and privacy

Open ✨ → Ask Mate. Try *What is happening tomorrow?* or *What is urgent?* You can also pick one of six buttons. Answers use the summary already loaded. Your question stays in the browser. Overlaps mean identical start times in the weekly summary. The assistant does not change settings.

Check the selected image provider under ✨ → Privacy before scanning. Images may leave your home. Mate keeps up to four temporary scans in memory. Each scan is available only to its user for up to five minutes. Receipts forwarded to an app follow that app’s retention rules.

On a shared screen you can hide details in the card. This is a display preference. Use an account with appropriate permissions on shared devices.

```yaml
type: custom:mates-card
private: true
```

Update all installed Mate apps together, restart Home Assistant and reload the browser. Restoring requires confirmation. Select the file again if another preview has replaced it or an hour has passed. Keep backups private. Use only fictional information in bug reports.

### Plan across apps

Open **✨ → Shared plans**, choose Guests, Before a trip or Maintenance, and pick a date in the next seven days. The checklist adapts to connected apps and shows that day's weekly entries. Arrows open apps with dedicated panels.

Checking a step only updates the list. Checks are local to your account in this browser by default. Without local storage, local checks last only while the window is open.

**For multiple devices**, choose **Sync on this device → Enable sync** in Shared plans on each device using the same Home Assistant account. Local checks are added to existing account checks. Home Assistant stores checked steps by date and list for your account, without appointment text. The window covers today and the next six days.

With sync enabled, open lists on the same account automatically show checks added or removed on other devices. Select **Show remaining steps only** to hide completed items. Turn the filter off to change a check.

You can also select **Refresh checks**. After a connection failure, refresh and verify your change. **Use this browser only** starts a blank local list and keeps account checks. If the option is missing, update all installed Mate apps and restart Home Assistant.

In **✨ → The week**, filter by app or show simultaneous starts. The marker requires the same date and time in at least two apps. It does not compare durations.

### Shared menu access

As a Home Assistant administrator, open ✨ → Privacy → Shared menu access. Select an account and save one of these options.

- **Standard access** is the default for existing and new accounts.
- **Count only** shows the number of important items today. The server omits details and blocks shared menu actions, searches and scans.
- **Count only for 1, 8 or 24 hours** blocks access automatically when time runs out.
- **No access** also hides the count.

These controls apply to ✨ and mates-card across updated apps. Administrators retain access. They do not restrict individual apps, notifications or other Home Assistant features. Close existing views after changing access because previously loaded data may remain visible until the next refresh. Update all installed Mate apps together before use.

Open ✨ → Try examples to find overlapping events in a fictional calendar without changing anything in your home.

In **Health check**, copy a report containing fixed categories and counts. It excludes names, entity IDs and log text. Review it before sharing.

## Together with the other Mate apps

- 🏠 **Home today.** Tasks from [FixMate](https://github.com/Sipper2901/FixMate), dinner from [MenuMate](https://github.com/Sipper2901/MenuMate), cheap power and machines from [WattMate](https://github.com/Sipper2901/WattMate), prints from [PrintMate](https://github.com/Sipper2901/PrintMate) and orders from [BarMate](https://github.com/Sipper2901/BarMate) on one card and in the morning message.
- 👩‍🍳 **Who is cooking?** With [MenuMate](https://github.com/Sipper2901/MenuMate) you can choose who has dinner. Whoever has it can pick another dish or write a wish, and MenuMate follows. It is off until you choose it under the cog.
- 📦 **What was in the parcel?** Once it is delivered, pass it on as filament, a bottle or a new thing.
- 🎉 **Guests tonight.** One tap and [MenuMate](https://github.com/Sipper2901/MenuMate) plans the food.
- 🧊 **[RoomMate](https://github.com/Sipper2901/RoomMate)** shows the bin that needs to go out.

You don't need the other apps. If one isn't installed, anything that belongs to it isn't shown at all.

## Installation

1. Open Marketplace (formerly HACS) in Home Assistant, tap the three dots and choose **Custom repositories**.
2. Add `https://github.com/Sipper2901/PostMate` as an **Integration**, download PostMate and restart. Requires Home Assistant 2026.2 or later.
3. Go to **Settings → Devices & services → Add integration** and choose **PostMate**.
4. Open **PostMate** in the menu, tap the cog, and choose waste, calendars, e-mails, weather and phones.
5. Open PostMate on the screen in your hallway and tap 🖥️ for the hallway screen. The cross closes it again.

There is also a card for your dashboards. It is called **PostMate**.

## Actions

| Action | What it does |
|---|---|
| `postmate.add_parcel` | Puts a parcel on the screen. `name`, and optional `number`, `carrier`, `place`, `code`, `day` and `who` (a person) |
| `postmate.add_note` | Writes a note. `text`, and optional `until`, which is the last day. With `who` it goes to their phone, and with `ask` they are asked to answer. `choices` are the buttons, and `vote` makes it a vote |
| `postmate.add_task` | Creates a task. `text`, and optional `who`, `day`, `time`, `now`, `every`, `turn`, `high` and `note` |
| `postmate.get_overview` | Answers with parcels, waste, events and notes. Codes are not included |

There are also sensors for parcels coming, parcels ready to collect and the next waste collection.

## Good to know

- **Diagnostics:** if something is wrong, open *Settings → Devices & services → PostMate → ⋮ → Download diagnostics*. The file shows how the app is set up, but no names, addresses, notes or codes.
- **Everyone signed in to Home Assistant sees the same.** Only choose calendars the whole house may see. Codes are hidden on the screen, but not locked.
- **A pasted message** is read by your own Home Assistant and not sent anywhere else. Check the fields before saving, as messages vary.
- **Track parcel** opens the carrier's page or 17TRACK. The number is only sent there when you tap.
- **When PostMate follows a parcel itself**, only the number is sent, and only to the carrier. You can turn it off. It asks about every 40 minutes, and not at night.
- **Carriers and councils can change their sites.** PostMate then shows what it last knew, and tells you if waste isn't answering.
- **Events and weather** are fetched every quarter of an hour, collection days twice a day.
- **The screen is kept on** where the browser allows it. That normally requires https. Otherwise turn it on in the tablet's own settings.
- The hallway screen is dark from 22:00 to 06:00.
- Only administrators can change settings. Everyone can add parcels and notes. Under the cog you can choose who is an administrator in PostMate, so it isn't every Home Assistant administrator at home. Also choose whether only they decide points, prices and bonuses. The owner of the home can always get in.

Thanks to [ha-parcel-integrations and affalddk](THIRD_PARTY.md) for knowledge of how the services answer.

## Get started with ✨

Select **Get started** to try a fictional day and choose beginner or expert view in the shared menu. Use **Personalize** to adjust it later.

**Together** combines today's agenda, urgent updates and your due PostMate tasks. Link your account to a person to see your tasks. See drinks for planned meals or choose a guest menu. Enter runtime, kWh and a deadline for a WattMate price estimate for cooking or printing. Nothing starts automatically. Check spare part and model name matches manually. FixMate tasks appear in RoomMate rooms linked to the relevant area. Update connected apps for all suggestions.

**My data** can copy your layout, portion samples, models, work list, stock and projects between devices. Compare copies, save a selected list to your account and download it on another device in the same installation. Reopen the list. Transfers are manual and replace the entire selected copy.

## Safer changes

Enable automatic sync separately on each device and for each of the five lists. This shares the entire list through your account while open. Checks run on changes, reconnection and every 30 seconds in a visible tab. Conflicts preserve both copies. Choose one in **✨ → My data** and reopen the list. Layout transfers remain manual.

**Undo** restores the last local copy. Repair keeps the damaged copy locally and restores the previous list or an empty list. Repair disables sync.

Before a shared restore, a separate verified copy of current app data is saved in the installation. It is replaced at the next restore and does not rotate weekly copies. Local browser lists are outside the app backup.

## Suggestions for you

My morning prioritizes urgent and due tasks, suggests assignments by open workload and calculates preparation time. No tasks are changed.

Choose **Show first** or **Hide category** in the planner. Preferences are stored locally per user and can be reset. Suggestions use no external AI and send no notifications.

## Customize the planner

Open **Get started → Try demo** to practice with fictional data. Close the demo to return. **Beginner** collapses most sections and **Expert** opens all of them. Use ☆ next to a section to add a shortcut. Large text, high contrast and shortcuts are remembered for your account in this browser.

### Transfer your view

Under **Get started → Transfer or reset view**, download shortcuts, mode, text size and contrast as JSON. Load the file in the same app on another device. No lists or user IDs are included. Undo a transfer or reset while the planner is open.

## Wish lists for guests

Open a birthday and add up to 30 wishes, one per line, up to 160 characters each. Suggestions use the upcoming age when known. Wishes are visible in PostMate. Keep surprises in **Gift ideas**.

Save, reopen the birthday and as a PostMate administrator select **Share saved list**. Review the text. Anyone with the link can see wishes and reservation status without signing in. The page omits names, birth dates and private gift ideas. Avoid personal details in wishes. Send the link privately. Guests can cancel in the same browser with its data intact. The link expires after 30 days. Revocation, a new link, clearing the list or editing the name or birth date clear previous reservations.

Remote guests need an existing reachable HTTPS address for Home Assistant. The app prefers a configured external HTTPS address and falls back to the current address. Check it before sharing. PostMate opens no ports.

## Planner and personal data

Optionally sync your view and family profiles across devices on your account. Nicknames, interests and tastes are shared across Mate apps for the same user. List drafts stay in the browser. Under **Local backup**, export or restore an individual list. The file contains private text. Restoring turns off sync for that list.

Choose **Update existing link** after editing to keep reservations on unchanged wishes. Renaming a wish makes it a new item. Share the QR code privately. Guests can see the occasion, priority, price, product and image links and number of shares. Budget and interests stay in PostMate. Guests can reserve one share each and mark it purchased. No payments are processed.
