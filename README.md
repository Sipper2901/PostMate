# PostMate

🇬🇧 [Read this in English](README.en.md)

[![Release](https://img.shields.io/github/v/release/Sipper2901/PostMate)](https://github.com/Sipper2901/PostMate/releases)

**Hvad skal ud, hvad kommer ind, og hvad sker der i dag?** PostMate samler pakker, affaldsdage og aftaler på én skærm, lige til at hænge i entréen.

<img src="docs/gangskaerm.png" width="620" alt="Gangskærm med ur, affald, aftaler og pakker"> <img src="docs/telefon.png" width="200" alt="PostMate på telefonen">

## Hvad den kan

- 🗑️ **Stil ud i aften.** Dagen før tømning står det øverst, hvilke spande der skal ud. Tryk *Sat ud*, så ved alle i huset det.
- 📅 **Aftaler** fra de kalendere, du vælger, med hver sin farve. Ligger affald også i din egen kalender, vises det kun én gang.
- 📦 **Pakker** fra fragtfirmaernes integrationer og fra dig selv. Den samme pakke fra to steder bliver til én.
- 📋 **Indsæt beskeden fra fragtfirmaet**, så finder PostMate firma, nummer, sted og kode.
- 🔑 **Koder er skjult**, til man trykker, så gæster ikke ser dem.
- 📌 **Opslag** til dem derhjemme.
- 🖥️ **Gangskærm:** stort ur, fuld skærm, mørk om natten. Skærmen husker det selv efter en genstart.
- ☔ **Vejret**, og hvornår det begynder at regne.
- 🔔 **Beskeder på telefonen:** spande aftenen før, pakker der flytter sig, og dagens overblik om morgenen.
- 💾 **Eksport og import** af det hele som én fil.

## Hvor kommer det fra?

| | Kilde |
|---|---|
| Affald | En affaldskalender eller sensorer med datoer. Findes fx i [Waste Collection Schedule](https://github.com/mampfes/hacs_waste_collection_schedule) |
| Aftaler | Alle kalendere i Home Assistant: Google, iCloud, CalDAV, Outlook, lokale osv. |
| Pakker | Integrationerne fra [ha-parcel-integrations](https://ha-parcel-integrations.github.io/), fx GLS, PostNord, DAO og Posten/Bring. Også Home Assistants egen 17TRACK. PostMate finder dem selv |
| Pakker uden integration | Dem skriver eller indsætter du selv, og du retter selv status |
| Vejr | En vejr-enhed i Home Assistant |

## Installation

1. Åbn Marketplace (tidligere HACS) i Home Assistant, tryk på de tre prikker, og vælg **Brugerdefinerede repositories**.
2. Tilføj `https://github.com/Sipper2901/PostMate` som **Integration**, hent PostMate, og genstart. Kræver Home Assistant 2026.2 eller nyere.
3. Gå til **Indstillinger → Enheder og tjenester → Tilføj integration**, og vælg **PostMate**.
4. Åbn **PostMate** i menuen, tryk på tandhjulet, og vælg affald, kalendere, vejr og telefoner.
5. Åbn PostMate på skærmen i entréen, og tryk på 🖥️ for gangskærmen. Krydset lukker den igen.

Der er også et kort til dine dashboards. Det hedder **PostMate**.

## Handlinger

| Handling | Hvad den gør |
|---|---|
| `postmate.add_parcel` | Sætter en pakke på skærmen. `name`, og valgfrit `number`, `carrier`, `place`, `code` og `day` |
| `postmate.add_note` | Skriver et opslag. `text`, og valgfrit `until`, som er den sidste dag |
| `postmate.get_overview` | Svarer med pakker, affald, aftaler og opslag. Koder er ikke med |

Der er også sensorer for pakker på vej, pakker klar til afhentning og næste tømning.

## Godt at vide

- **Alle, der er logget ind i Home Assistant, ser det samme.** Vælg kun kalendere, som hele huset må se. Koder er skjult på skærmen, men ikke låst.
- **En indsat besked** bliver læst på din skærm og ikke sendt nogen steder. Tjek felterne, før du gemmer, for beskeder ser forskellige ud.
- **Følg pakken** åbner fragtfirmaets side eller 17TRACK. Først når du trykker, bliver nummeret sendt derhen.
- **Aftaler og vejr** hentes hvert kvarter. Pakker opdateres, når deres integration gør det.
- **Skærmen holdes tændt**, hvor browseren tillader det. Det kræver normalt https. Ellers skal det slås til på tabletten.
- Gangskærmen er mørk fra kl. 22 til 6.
- Kun administratorer kan ændre indstillinger. Alle kan tilføje pakker og opslag.
