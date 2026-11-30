# Developer manual

A practical guide to working on OmniGénesis. The big picture is in `ARQUITECTURA.md`.

## Setting up the environment

1. Install Python 3.15 for 64-bit Windows.
2. Clone the repository.
3. Run `entorno.bat`: it creates `.venv` and installs `requirements.txt` and `requirements-dev.txt`.
4. Run `probar.bat`. Every test must pass.
5. Run `jugar.bat`.

A freshly cloned repository lacks the generated files. Create them like this:

```
.venv\Scripts\python.exe herramientas\generar_sonidos.py
.venv\Scripts\python.exe herramientas\generar_musica.py
.venv\Scripts\python.exe herramientas\generar_docs.py --comprobar
```

## Everyday commands

| What | Command |
|---|---|
| Play with the spoken interface | `jugar.bat --hablada` |
| Play with the native interface | `jugar.bat --nativa` |
| See the log in the console | `jugar.bat --consola` |
| Mod editor | `editor.bat` |
| Quick tests | `probar.bat` |
| All tests | `probar.bat todo` |
| One specific test | `.venv\Scripts\python.exe -m pytest pruebas\test_economia.py -q` |
| Style | `.venv\Scripts\python.exe -m ruff check` |
| Automatic game | `.venv\Scripts\python.exe herramientas\partida_automatica.py 500` |
| Build | `compilar.bat` |

Useful environment variables:

| Variable | Effect |
|---|---|
| `OMNIGENESIS_DATA` | Folder where user data is written; tests point it at a temporary one |
| `OMNIGENESIS_IDIOMA` | Forces the language |
| `OMNIGENESIS_SIN_RED` | Skips the update check at startup |

## Non-negotiable rules

- Spanish in identifiers, comments and docstrings. Tabs. One statement per line.
- The core does not import interface, audio or network code.
- There is no mutable global state: everything is in `Partida`.
- Randomness only from `mundo.azar` or `azar.derivar`.
- No resource appears out of nowhere: use `comun.meter`, `comun.sacar` and `comun.pagar`.
- Player-facing texts are Spanish templates with placeholders and go through `tr()`.
- Nobody opens a game JSON with `open`: use `cifrado.leer_json`.
- An error is logged with its traceback; it is not silenced.
- Every new feature comes with its test and its documentation.

## Adding content

1. Find the section in `ESQUEMAS.md`.
2. Add the item to that section's file in `data/contenido/base`. The same identifier cannot be in two files.
3. Write `nombre` and `descripcion` in Spanish.
4. Check that it loads: `datos.cargar(con_mods=False, estricto=True)` must give no errors. The tests do this.
5. Add the translations to `data/idiomas/en/textos`.

Eras are edited in `herramientas/generar_eras.py`, not in the JSON.

## Adding an order

1. Write the function in the system's module: `def _orden_algo(mundo, orden) -> Resultado`.
2. Validate everything before changing anything. The rejection reason tells what is missing and how much.
3. Register it in the module's `ORDENES`. An order type cannot be in two systems.
4. Add an `Accion` that issues it in its area's views module, and its type to `ORDENES_CUBIERTAS`.
5. Write the system's test and let the screen-coverage test confirm it has a screen.

## Adding a system

1. Create `omnigenesis/nucleo/sistemas/<name>.py` with:
   - `FASES`: a tuple with `"biologica"`, `"social"` or both.
   - `turno(mundo)`.
   - `ORDENES`.
   - Pure queries for the interface and the AI.
2. Add its name to `simulacion.SISTEMAS` at the right point of the turn, and to `setup_cx.py`.
3. If it needs state, add fields with default values to `estado.py`.
4. If the AI must use it, define `sugerencias_ia(mundo, faccion)`.
5. Create `pruebas/test_<name>.py`.

## Adding a screen

1. In the area's `vistas_*.py` module, write a function returning a `Vista`:
   - `filas()` returns `[(identifier, [cells])]`, with the name in the first column.
   - `detalle(identifier)` returns a text in paragraphs explaining the why.
   - `acciones` with their `ayuda`, `campos`, `previa` and `confirmar`.
2. Add a `Seccion` to `secciones(s)` with its `fases` and `era_minima`.
3. The interfaces need no change: the screen appears in both.

## Adding a language

1. Create `data/idiomas/<code>/idioma.json` with `{"nombre": "...", "codigo": "..."}`.
2. Create `data/idiomas/<code>/textos/*.json` with `{"textos": {"Spanish text": "translation"}}`.
3. Translate the manuals in `docs/usuario/<code>` and add the code to `IDIOMAS` in `herramientas/generar_docs.py`.
4. For voices, add `data/phonon/reparto_<code>.json` and run `herramientas/generar_voces.py <code>`.

Translation rules: same `{nombre}` placeholders, same `[o|a]` gender marks, and nothing the program compares or executes is translated.

## Adding a sound

1. Add its entry to `omnigenesis/audio/catalogo_sonidos.py`.
2. Write its synthesis in `omnigenesis/audio/sintesis.py`, with its own seed.
3. Run `herramientas/generar_sonidos.py`.
4. Run `herramientas/comprobar_packs.py --completar grabado` so the other pack does not lack it.
5. Run `herramientas/generar_docs.py`: the manual's list of sounds comes from the catalog.

## Saving and migrations

If you change the shape of the state in a way a default value cannot solve:

1. Raise `VERSION_ESQUEMA_PARTIDA` in `version.py`.
2. Add to `persistencia.MIGRACIONES` the function converting the previous version's dictionary.
3. Write a test with a save from the previous version.

## Debugging

- Each session's log is in `data/logs/<date>/sesion.log`.
- `F12` in the game puts a mark.
- `herramientas/partida_automatica.py <turns> <seed> <era>` replays a game with no interface.
- A game is reproduced with its seed and its `registro_ordenes`.

## Building and publishing

- `compilar.bat` leaves the game in `dist/OmniGenesis`. What each step does is in the docstring of `herramientas/compilar.py`.
- The voice model does not ship with the game unless `--con-modelo-voz` is given.
- Publishing a version and its components, with the signature, is in `PUBLICAR.md` (Spanish).
- The private key lives in `herramientas/claves`, outside the repository. Keep a copy somewhere else.

## Documentation

- User manuals are written in `docs/usuario/<language>/*.md` and converted with `herramientas/generar_docs.py`.
- The lists of options, shortcuts, sounds and schemas come from the code through `{{...}}` markers.
- `generar_docs.py --comprobar` validates the HTML and that Spanish and English have the same headings.
- Every visible change gets its line in `docs/usuario/<language>/novedades.md` and in `CHANGELOG.md`.
