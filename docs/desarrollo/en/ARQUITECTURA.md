# OmniGénesis architecture

How the game is built inside. Decisions and their reasons are in `ADR.md` (Spanish); the rules each system must follow, in `CONTRATOS.md` (Spanish). Code identifiers are in Spanish and are quoted as they are.

## Layers

Each layer only depends on the ones below it.

| Layer | Package | What it does |
|---|---|---|
| Core | `omnigenesis/nucleo` | Domain and simulation. No interface, no sound and no network |
| Audio | `omnigenesis/audio` | Speech through the reader, mixer, synthesis, packs, music and narrator |
| Services | `omnigenesis/servicios` | Updater, components, mod manager and signing |
| Presentation | `omnigenesis/presentacion` | Describes the screens once, unaware of pygame or wx |
| Spoken interface | `omnigenesis/juego` | pygame interpreter of the presentation |
| Native interface | `omnigenesis/wx` | wxPython interpreter of the presentation and accessibility parts |
| Editor | `omnigenesis/editor` | Mod editor, built on the parts in `omnigenesis/wx` |

`omnigenesis/config.py` stores the player's options and is used by presentation, audio and services.

## The core

### Base modules

| Module | Purpose |
|---|---|
| `rutas.py` | Every path, computed; `OMNIGENESIS_DATA` redirects the user part in tests |
| `version.py` | Version of the game, of the save schema and of the content format |
| `azar.py` | `Azar` (savable stream) and `derivar` (stateless randomness per key) |
| `serial.py` | Generic conversion between data classes and dictionaries |
| `estado.py` | The whole state of a game: the contract between systems |
| `datos.py` | Content loading, mods, schemas and reference validation |
| `cifrado.py` | Protected `.omd` format |
| `i18n.py` | Translation by source text, grammatical gender and numbers |
| `simulacion.py` | `Motor`, `Mundo`, `Resultado`, orders and turns |
| `condiciones.py` | Evaluator of data-declared conditions, with explanation |
| `comun.py` | Inventories, founding settlements and factions, relations |
| `universo.py` | On-demand procedural generation |
| `creacion.py` | New games and advanced starts |
| `persistencia.py` | Saving in SQLite |
| `registro.py` | Session log with no machine paths |

### The state

Everything that must be saved is in `estado.Partida`, a tree of data classes. Rules:

- Entities live in dictionaries by identifier and refer to each other by identifier, never by object.
- Identifiers are given by `Partida.nuevo_id` and never reused.
- Nothing depends on the language: facts and notices store a Spanish template and its placeholders, and are translated when shown.
- Adding a field with a default value does not break old saves.

### Flow of an order

1. The interface, a test or the AI builds a dictionary: `{"tipo": "construir", "asentamiento": "ase3", "edificio": "granero"}`.
2. `Motor.ordenar` looks up the function registered for that type.
3. The function validates everything. If something fails, it returns `mal("reason {placeholder}", ...)` without changing anything.
4. If valid, it changes the state, records facts and returns `bien(...)`.
5. The engine appends the order to `registro_ordenes` with its turn and stores the random state.
6. An unexpected error does not propagate: it is logged and returned as a rejection.

The AI and the governors give orders through this same path. There are no shortcuts for them.

### Flow of a turn

1. `Motor.avanzar_turno` adds one to the turn and the years matching the player's era.
2. It calls `turno(mundo)` of each system, in the fixed order of `simulacion.SISTEMAS`, if the system acts in the current phase.
3. If a system fails, it is logged, a notice is raised and the others go on.
4. It returns the new notices.

`Motor.avanzar` repeats turns and stops at a notice of enough priority or a pending decision.

The order of the systems is part of the rules: changing it changes the results.

### The two phases

- **Biological** (cosmogenesis and evolution): there are lineages in habitats.
- **Social** (from primitive societies to transcendence): there are factions, settlements and everything else.

The conversion from one to the other is in `sistemas/eras.py` and follows an aggregation rule documented there: habitats are the regions, the lineage is the faction's species, and population moving into a clan is subtracted from the lineage.

### Determinism

- Every new game gets a random seed, unless one is typed.
- `mundo.azar` is the simulation's only source of randomness and its state is saved with the game.
- The universe is generated with `azar.derivar(seed, key)`, statelessly: a star system comes out the same whether visited sooner or later.
- Dictionaries are traversed in a stable order.
- With the same seed and the same orders, the result is the same. `Motor.reproducir` replays an order log.

### Persistence and migrations

- A slot is an SQLite file with a metadata table, readable without opening the game, and the state.
- The state is serialized to canonical JSON, protected with `cifrado` and stored with its SHA-256.
- It is written to a temporary file and replaced atomically. Before that, the previous save rotates to a backup copy.
- When loading, if the main file fails, the copies are tried.
- `MIGRACIONES` converts, step by step, the dictionary of an old version to the current schema before rebuilding the classes.

### Content and mods

- Content is in `data/contenido/base`, in files that declare their section.
- `datos.ESQUEMAS` is the single source for validating, documenting and generating the editor's forms.
- A mod loads on top: it replaces by identifier or adds. A mod with errors is rejected as a whole.
- The compiled game only accepts protected data.

## The common presentation

`presentacion/modelo.py` defines the neutral pieces:

| Piece | What it is |
|---|---|
| `Vista` | A table, the explanation of each row and its actions |
| `Accion` | Something that can be done: an order, with fields, or opening something else |
| `Campo` | A piece of data to ask for |
| `Documento` | Text to read |
| `Eleccion` | A menu |
| `Formulario` | Fields and accept |
| `Mensaje` | Something to say, with its sound |
| `Narracion` | A narrated scene |
| `Tarea` | Long work in a thread, with progress |
| `Pregunta` | Confirmation |
| `Control` | Order for the interface: back, exit, refresh |
| `Seccion` | An entry of the command center |

- `sesion.py` brings together options, audio, content and the game, and offers creating, saving, loading, ordering and ending turns.
- `aplicacion.py` describes the general menus and the command center.
- `vistas_*.py` describe the screens of each area. Each module offers `secciones(sesion)` and declares `ORDENES_CUBIERTAS`; a test checks that every core order has a screen.
- `textos.py` turns the core's templates and figures into sentences.

## The two interfaces

Both interpret the same pieces.

| Piece | Spoken interface | Native interface |
|---|---|---|
| `Vista` | Spoken table and actions menu | Panel with list, details and buttons |
| `Eleccion` | Spoken menu | Panel with list and help |
| `Documento` | Paragraph reader | Read-only text box |
| `Formulario` | Menu of fields | Modal dialog |
| `Mensaje` | Voice and sound | Voice, status bar and history |
| `Tarea` | Waiting screen | Progress dialog |

In the spoken interface, the game's voice is the single path through which everything is said. In the native one, the screen reader reads the controls and the game's voice only says what the reader cannot know.

## Audio

- `Audio` is the facade: play, notices, ambience, music, say and narrate.
- `Voz` speaks through the screen reader or the Windows voice, with a history.
- The mixer mixes in numpy and outputs through sounddevice, with volume buses and a protected one for the cues.
- `catalogo_sonidos.py` is the single list of sounds; packs, "Learn the sounds", the guide and the tests come from it.
- The narrator uses recorded voices per language and generates personalized lines in the background.

Details in `AUDIO.md` (Spanish).

## Services

- `actualizador.py`: signed manifest, resumable download, hash check, safe extraction and installer with rollback.
- `componentes.py`: signed catalog by types; each type can only write to its own folders.
- `gestor_mods.py`: list, enable, install with prior validation, export and check a save's compatibility.
- `firma.py` and `ed25519.py`: signing and verification.

Details in `PUBLICAR.md` and `MODS_FORMATO.md` (Spanish).

## Tests

- Each system has its file in `pruebas`, which calls its functions directly.
- Interfaces are tested with no window: the spoken one with simulated keys and a mute voice; the native one by building the panels with real wx.
- `herramientas/partida_automatica.py` plays a whole game with no interface to detect collapses and measure the pace.
- Tests never touch real saves or options.
