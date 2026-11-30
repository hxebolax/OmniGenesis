# Status of the systems

What is implemented, what is half done, what is missing and what is blocked, as of version 0.1.0. A system is implemented when it has real logic, integration, persistence, an accessible screen, documentation and tests.

## Core systems

| System | Status | What is missing |
|---|---|---|
| Procedural universe | Implemented | The `universo` settings group is not read: the code uses constants |
| Biology | Implemented | Tuning the pace by playing |
| Ecology | Implemented | Nothing known |
| Population | Implemented | Balance tested in the ancient era only |
| Economy | Implemented | Route cargo with a single resource from the form |
| Infrastructure | Implemented | Nothing known |
| Logistics | Implemented | Route blocking by patrols, being integrated |
| Technology | Implemented | Aligning costs across the four technology files |
| Modifiers | Partial | Adding effects of megastructures in progress, satellites and domains, being integrated |
| Politics | Implemented | A single trigger for secession and civil war, being integrated |
| Crises | Implemented | Adjusting amounts to the real scale |
| Events | Implemented | Adjusting amounts; aligning one event with the mission types |
| Diplomacy | Implemented | The form's basket does not offer ceding settlements or tribute |
| Artificial intelligence | Partial | It does not colonize, legislate or build megaprojects yet; being integrated |
| Automation | Implemented | Nothing known |
| Conflicts | Partial | No order and no screen to direct battles round by round |
| Engineering | Implemented | Nothing known |
| Missions | Implemented | Space attack from a mission has no test of its own |
| Exploration | Implemented | No building declares observation capacity yet |
| Colonization | Implemented | Nothing known |
| Megastructures | Implemented | Nothing known |
| Domains and transcendence | Implemented | A faction born from an independent domain: to be checked with AI and politics |
| Eras | Partial | Its test file is missing, and showing that all are reachable |
| Game creation | Partial | Advanced starts in space eras are born without enough people or energy |
| Victory and defeat | Partial | Its own test file is missing |
| Statistics | Implemented | Nothing known |
| Saving | Implemented | No migration to test yet |
| Content and mods | Implemented | Nothing known |
| Protected data | Implemented | Deciding whether audio JSON files are protected too |

## Presentation and interfaces

| Part | Status | What is missing |
|---|---|---|
| Common presentation layer | Implemented | Polished names for internal effect keys |
| Screens of the systems | Implemented | Every order has a screen; a notice's "see the place" does not jump to the settlement screen |
| General menus | Implemented | Nothing known |
| Spoken interface | Implemented | Fixed shortcuts; automatic advance with F10 |
| Native interface | Partial | Being finished; see its report |
| Mod editor | Partial | Being finished; see its report |
| Guided tutorial inside the game | Partial | Step-by-step tutorials with conditions (two built in) and narrated milestones; a guide per era is missing |

## Audio and services

| Part | Status | What is missing |
|---|---|---|
| Speech through the reader | Implemented | Manual test with each reader |
| Mixer and packs | Implemented | Someone listening to the packs |
| Recorded pack | Implemented | Three ambiences are synthesized fillers; review by ear |
| Music by moments | Implemented | Someone listening to it |
| Narrator in Spanish | Implemented | Reviewing pronunciation |
| Narrator in English | Pending | Depends on translating the narration |
| Options | Implemented | Every visible option has an effect (a test checks it); four that could not be honoured were removed |
| Updater | Implemented | Not tested against GitHub or with the compiled game |
| Components | Implemented | Not tested with a published catalog |
| Mod manager | Implemented | Nothing known |

## Distribution and quality

| Part | Status | What is missing |
|---|---|---|
| Windows build | Pending | Tools written; nothing built yet |
| English translation of the game's texts | Pending | Only the manuals and the example mods exist |
| Measured performance | Pending | `RENDIMIENTO.md` with real measurements is missing |
| Accessibility with a real reader | Blocked | Needs a person to run the manual protocol |
