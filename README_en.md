# OmniGénesis

[Español](README.md) | **English**

OmniGénesis is a turn-based strategy and simulation game for Windows that goes from the origin of life to intergalactic civilizations, in one continuous game. It was designed from the start to be played without seeing the screen: with a screen reader or the Windows voice, and with the keyboard alone or a gamepad.

It is free software, free of charge, and works offline.

## For players

### What the game has

- **Twelve eras in a single game**: cosmogenesis, evolution, primitive societies, ancient and medieval civilizations, industrialization, contemporary era, orbital, interplanetary, interstellar, galactic, intergalactic and transcendence. Your species, settlements, history and treaties carry over from one era to the next.
- **No two games are alike**: the universe, the names, the events and your rivals come from a random seed.
- **You start as chemistry**: you choose a world and the cradle of life, evolve a lineage with traits that have costs, and when it has a mind its first clans are born.
- **Then, a whole civilization**: population, an economy where resources never appear out of nowhere, works, routes, science in four steps, governments, laws, diplomacy, crises with advance warning and conflicts that are always optional.
- **And space**: ship design by components, missions that must be planned, colonies that depend on their supplies, megastructures and domains in other galaxies.
- **No mandatory ending**: victories are goals you choose, and a defeat does not end the game if an heir people remains.
- **Other civilizations under the same rules**: they do not see what they have not discovered and their only advantage, if you choose a high difficulty, is declared.
- **Automation with limits**: governors with budget, permissions, preview and history.
- **Data-only mods**, with an accessible editor, and **downloadable components**: languages, voices, sounds, music and mods.
- **Spanish and English**, with a neural-voice narrator, and ready for more languages.

### Accessibility

- The whole game is handled with the keyboard. You do not need to see anything or interpret any graphic.
- Two interfaces with the same content:
  - **Spoken**: menus the game speaks through your reader, with a sound for each thing, like an audio game.
  - **Native**: Windows controls with lists, tables and forms read by your screen reader.
- A text universe explorer, by levels, with distances and directions in words.
- Every table is read by rows and by columns, and every figure has its explanation.
- Message history, grouped and prioritized notices, and help on every option.
- Two sound packs with the same files, and a screen to learn them.
- Automated tests cover both interfaces. The full manual test with NVDA and JAWS follows the protocol in [docs/desarrollo/en/PROTOCOLO_ACCESIBILIDAD.md](docs/desarrollo/en/PROTOCOLO_ACCESIBILIDAD.md); if you find a problem with your reader, let us know.

### Download and start

1. Download the latest version from the [releases page](https://github.com/hxebolax/OmniGenesis/releases).
2. Unzip the ZIP into a folder you can write to.
3. Run `OmniGenesis.exe`. There is nothing to install.
4. Keep your screen reader running. Without a reader, the game uses the Windows voice.

Requirements: 64-bit Windows 10 or 11.

The full manual is inside the game, under "How to play", and in the `data/docs/en` folder: manual, keys, sounds and music, creating mods, editor and what is new.

### Languages

The game uses the Windows language if available and English otherwise. It is changed under "Options", "General". Each language is a folder inside `data/idiomas`, so more can be added without touching the program.

### Mods

- Mods live in `data/mods` and are managed from the "Mods" menu.
- The game never runs code from a mod: they are data only.
- `EditorOmniGenesis.exe` is the accessible editor for creating them.
- The guide is in `data/docs/en/mods.html`.

### Updates

The game can look for new versions and components on the internet, always with your permission. Everything it downloads is signed and checked. Your saved games, options, mods and music are not touched.

### Reporting a problem

1. While playing, press F12 when you notice something odd.
2. Under "Options", "Log for reporting problems", compress the session log.
3. Open an [issue](https://github.com/hxebolax/OmniGenesis/issues) and attach the ZIP.

The log contains no personal data and no paths from your computer.

### Supporting the author

The game is free and will stay free. If it gave you a good time: [Buy me a coffee](https://www.paypal.com/paypalme/hjbcdonaciones).

You can also follow the project on [Mastodon](https://comunidad.nvda.es/@HXeBoLaX).

### Licenses

- The game: MIT license. Copyright 2026, Héctor J. Benítez Corredera.
- Neural voices (Phonon engine and model): CC BY-NC 4.0, non-commercial. Distributed as a separate component.
- "Grabado" (recorded) sound pack: CC0 and public domain, with credits in `data/sonidos/grabado/CREDITOS.txt`.
- Default sounds and music: generated by the game itself.

## For developers

The source code, its comments and its identifiers are written in Spanish. The technical documentation is translated in `docs/desarrollo/en`.

### Requirements

- 64-bit Windows 10 or 11.
- Python 3.15.
- Git.

### Building from scratch

```
git clone https://github.com/hxebolax/OmniGenesis.git
cd OmniGenesis
entorno.bat
```

`entorno.bat` creates the `.venv` virtual environment with Python 3.15 and installs `requirements.txt` and `requirements-dev.txt`. Then:

| Command | What it does |
|---|---|
| `jugar.bat` | Opens the game from source. Accepts `--hablada`, `--nativa` and `--consola` |
| `editor.bat` | Opens the mod editor |
| `probar.bat` | Runs the quick tests; `probar.bat todo` includes the slow ones |
| `compilar.bat` | Builds into `dist/OmniGenesis` |

`compilar.bat` calls `herramientas/compilar.py`, which runs the tests, builds with cx_Freeze (with the Visual C++ runtimes), copies the data, protects it and checks that nothing personal and no path from the computer is left in the folder.

What is not in the repository and gets generated:

| What | How |
|---|---|
| Synthesized sound pack | `python herramientas/generar_sonidos.py` |
| Default music | `python herramientas/generar_musica.py` |
| Narrator voices | `python herramientas/generar_voces.py es` (needs the voice model in `data/phonon`) |
| HTML manuals | `python herramientas/generar_docs.py --comprobar` |
| Eras and their conditions | `python herramientas/generar_eras.py` |

The voice model is not uploaded to the repository because of its size and license. Without it the game works and the screen reader speaks those lines.

### Repository layout

| Folder | Contents |
|---|---|
| `omnigenesis/nucleo` | Domain and simulation. Runs with no interface and no sound |
| `omnigenesis/nucleo/sistemas` | One module per system: biology, economy, politics, missions... |
| `omnigenesis/presentacion` | Screens described once, for both interfaces |
| `omnigenesis/juego` | Spoken interface (pygame) |
| `omnigenesis/wx` | Native interface (wxPython) and shared accessibility parts |
| `omnigenesis/editor` | Mod editor (wxPython) |
| `omnigenesis/audio` | Speech, mixer, synthesis, packs, music and narrator |
| `omnigenesis/servicios` | Updater, components, mod manager and signing |
| `data/contenido/base` | Game content in JSON |
| `data/idiomas`, `data/docs`, `data/voces` | One folder per language |
| `data/sonidos`, `data/musica` | Sound packs and music by moments |
| `herramientas` | Generators, build and publishing tools |
| `pruebas` | Tests with pytest |
| `docs/desarrollo` | Technical documentation, translated in `docs/desarrollo/en` |
| `docs/usuario` | Sources of the manuals, per language |

### Architecture in two paragraphs

The core is deterministic and knows nothing about the interface. The whole state of a game is a tree of data classes (`nucleo/estado.py`). The interface, the tests and the AI give **orders** (dictionaries) to the engine (`nucleo/simulacion.py`), which validates and runs them and leaves **facts** in the chronicle and **notices** for the player. Every turn, the engine calls the systems in a fixed order. Randomness comes from a stream saved with the game, and the universe is generated on demand from the seed.

Screens are described once in `presentacion` with neutral pieces (view, action, field, document, form...). The spoken and native interfaces are two interpreters of those pieces; that is why they offer exactly the same.

More detail in [docs/desarrollo/en/ARQUITECTURA.md](docs/desarrollo/en/ARQUITECTURA.md) and [docs/desarrollo/en/MANUAL_DESARROLLADOR.md](docs/desarrollo/en/MANUAL_DESARROLLADOR.md).

### How to add things

- **Content** (a law, a building, a technology): one more item in its section's JSON, in `data/contenido/base`. Fields are listed in [docs/desarrollo/en/ESQUEMAS.md](docs/desarrollo/en/ESQUEMAS.md).
- **A system**: a module in `omnigenesis/nucleo/sistemas` with `FASES`, `turno(mundo)` and `ORDENES`, and its name in `simulacion.SISTEMAS`. The contract is in [docs/desarrollo/CONTRATOS.md](docs/desarrollo/CONTRATOS.md) (Spanish).
- **A screen**: a function returning a `Vista` and a `Seccion` in a `vistas_*.py` module. It shows up by itself in both interfaces.
- **A language**: a `data/idiomas/<code>` folder with `idioma.json` and `textos/*.json`, and the manuals in `docs/usuario/<code>`.
- **A sound**: an entry in `omnigenesis/audio/catalogo_sonidos.py`, its synthesis in `sintesis.py` and `python herramientas/comprobar_packs.py --completar <pack>` so every pack has it.

### Code style

- Identifiers, comments and docstrings in Spanish.
- Tab indentation and one statement per line.
- `ruff check` with no warnings and tests with `pytest`.
- Texts the player sees always go through `tr()`.

### Publishing a version

The full procedure, with the Ed25519 signature of the manifest and the publishing of components, is in [docs/desarrollo/PUBLICAR.md](docs/desarrollo/PUBLICAR.md) (Spanish). The private signing key is not in the repository.

### Contributing

Read [CONTRIBUTING_en.md](CONTRIBUTING_en.md). The real status of each requirement is in [docs/desarrollo/en/REQUISITOS.md](docs/desarrollo/en/REQUISITOS.md) and pending work in [docs/desarrollo/en/BACKLOG.md](docs/desarrollo/en/BACKLOG.md).
