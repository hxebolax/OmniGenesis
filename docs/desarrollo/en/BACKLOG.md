# Backlog

What is left to do, by priority. Only what is really still open is listed: what has been solved is in `CHANGELOG.md`, and what has been measured, in `VERIFICACION.md`, `EQUILIBRIO.md` and `RENDIMIENTO.md` (in Spanish, one folder up).

## Priority 1

### Manual accessibility and listening test

- **What is missing:** nobody has yet listened to the sounds, the music or the voices, or used the game with NVDA, JAWS or Narrator. Every check so far is automatic.
- **How:** follow `PROTOCOLO_ACCESIBILIDAD.md` in both interfaces and in the editor, and note what sounds wrong (relative volume, voice pronunciation, sounds that overlap).
- **Done when:** the whole protocol has been walked through with at least one screen reader and its findings are fixed or noted here.

### Uneven pace between eras

- **What happens:** depending on the seed, the same era lasts very differently. The interplanetary era ranges from 25 to more than 700 turns and the interstellar one from 84 to 839. It does not block the game (there is no time limit), but it lengthens some campaigns.
- **Known cause:** the space eras depend on a colonizable destination being within reach of the ships of the moment; when the home system has none, the game goes through the orbital habitats route, which is slower.
- **Done when:** in the ten control seeds no social era lasts more than 400 turns under automatic government.

### Performance of late turns

- **What happens:** a turn costs 8 ms in the ancient era and between 200 and 260 ms in transcendence with three rivals. "Advance 50" then takes more than ten seconds.
- **Where to look:** the automatic government of each rival walks all its settlements every turn; it can be split into batches and what does not change can be cached. Profiles in `RENDIMIENTO.md`.
- **Done when:** the average late turn drops below 100 ms with three rivals.

## Priority 2

### Modernizing buildings

- **What is missing:** there is no order to replace an old building with its successor. Today you dismantle and build again, and the automatic government does not dismantle: mature capitals drag idle buildings along.
- **Proposal:** a `modernizar` order (building, successor) that returns part of the materials and keeps the workers, with its action on the settlement screen and its use by the automatic government.

### Renewable alternatives to gas, oil and rare earths

- **What happens:** when exhausted, their deposits keep a poor vein that yields little forever, so the game never closes, but no building produces them without a deposit (there is one for metals, water, wood and uranium; fuel and plastics have a biological route).
- **Done when:** every essential resource has a building that obtains it without a deposit, even if expensive.

### "Advance 50" in the eras with the most events

- **What happens:** at the default level, the multi-turn advance completes all 50 in one of every four attempts; the rest is cut short by the player's own crises and by events that ask for a decision.
- **Proposal:** let the player choose a default answer for each kind of event ("my advisor decides") so that only those without one stop the advance.

### The intergalactic expedition route in a campaign

- **What happens:** the automatic government always enters the intergalactic era through megastructures. The expedition route works from an advanced start and in a directed scenario, but it has not been seen complete in a whole campaign.

### Ascension paths in a campaign

- **What happens:** the automatic government now leans toward the path of its profile, but in the measured campaigns only "Biological continuity" has been seen chosen. The other five are tested through their screen with the state prepared by hand.

### AI wars: fine tuning

- **What there is:** warlike civilizations declare wars with a reason, warn first, take a part of the neighbor and sign peace. Measured in three complete campaigns (14, 21 and 35 wars, all of them ended).
- **What is missing:** coalition wars (allies joining), long sieges, and difficulty modulating aggressiveness.

### Mods missing at load time

- **What happens:** a game saved with a mod that is no longer active loads and warns with readable names, but not every screen has been walked through in that situation with a real Horizontes game.

## Priority 3

- **Mod editor:** it does not yet use the load order chosen in the mod manager.
- **Intergalactic and transcendence starts:** they begin without megastructures or domains.
- **Configurable shortcuts in the spoken interface:** today they can only be changed in the native one.
- **Strict fog in espionage:** espionage reports give exact figures; they should give ranges depending on the quality of the network.
- **Retries of the automatic government:** it repeats every turn orders that the engine rejects (thousands of rejections in a campaign); it does not change the result, but it costs time.

## Blocked

### Declared compatibility with screen readers

It cannot be declared until the manual test of priority 1 is done.

### Real update test

It depends on the public repository existing with a published version. The procedure is in `PUBLICAR.md`.
