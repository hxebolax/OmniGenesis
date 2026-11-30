# Backlog

What is left to do, by priority. Only what is really still open is listed: what has been solved is in `CHANGELOG.md`, and what has been measured, in `VERIFICACION.md`, `EQUILIBRIO.md` and `RENDIMIENTO.md` (in Spanish, one folder up).

## Priority 1

### Manual accessibility and listening test

- **What is missing:** nobody has yet listened to the sounds, the music or the voices, or used the game with NVDA, JAWS or Narrator. Every check so far is automatic.
- **How:** follow `PROTOCOLO_ACCESIBILIDAD.md` in both interfaces and in the editor, and note what sounds wrong (relative volume, voice pronunciation, sounds that overlap).
- **Done when:** the whole protocol has been walked through with at least one screen reader and its findings are fixed or noted here.

## Priority 2

### Colony ships of the automatic government in poor systems

- **What happens:** where the other worlds of the system are far away (a moon of a gas giant, for example), the automatic government keeps trying a colony ship whose supplies do not cover the trip: thousands of `fundar_colonia` rejections for insufficient endurance. The game no longer gets stuck (route "A world turned toward the stars"), but that civilization reaches the stars with a single colony.
- **Proposal:** have the automatic government redesign the colony ship with more life support when the rejection is about endurance, as it already does for delta-v.

### Late turn under 100 ms

- **What there is:** the measured late turn dropped by half (see `RENDIMIENTO.md`), but with more than a hundred settlements in the world it is still above 100 ms.
- **Where to look:** the economy and logistics of every settlement are recomputed in full each turn; the next step is to aggregate mature settlements into domains.

### Campaigns with Horizons after version 0.1.1

- **What is missing:** measuring a whole campaign with Horizons after adding the modernize order, the deposit-free routes and the new era routes, and the base-game seeds 101, 202, 303 and 238394757.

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
