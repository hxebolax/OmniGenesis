# How to contribute to OmniGénesis

[Español](CONTRIBUTING.md) | **English**

Thank you for wanting to help. Most welcome: reporting problems, testing with a screen reader, improving sounds, translating and creating mods.

## Reporting a problem

1. While playing, press F12 when you notice the problem.
2. Under "Options", "Log for reporting problems", compress the session log.
3. Open an issue with the bug template and attach the ZIP.

Say which screen reader and version you use, and which interface: spoken or native.

## Testing accessibility

The manual test protocol with NVDA and JAWS is in `docs/desarrollo/en/PROTOCOLO_ACCESIBILIDAD.md`. Filling in its results sheet is one of the most valuable contributions.

## Translating

- The game's texts are in `data/idiomas/<code>/textos`. The key is the Spanish text.
- Keep the placeholders in braces, such as `{nombre}`, and the gender marks, such as `[o|a]`.
- The manuals are in `docs/usuario/<code>`. They must have the same headings, in the same order, as the Spanish ones.

## Sounds and music

- Only sounds under CC0 or in the public domain, recorded in the pack's `CREDITOS.txt`.
- All packs have the same files: check with `python herramientas/comprobar_packs.py`.
- Orientation cues are not replaced.

## Code

1. Read `docs/desarrollo/CONTRATOS.md` (Spanish) and `docs/desarrollo/en/ARQUITECTURA.md`.
2. Set up the environment with `entorno.bat`.
3. Write the change with its tests.
4. Run `probar.bat` and `python -m ruff check`.
5. Update the documentation involved: manual, keys, what is new.

Rules:

- Identifiers, comments and docstrings in Spanish; tab indentation.
- The core does not import interface, audio or network code.
- All randomness comes from `mundo.azar` or `azar.derivar`.
- No resource appears out of nowhere.
- Every visible text goes through `tr()`.
- Every new feature must be usable without seeing the screen and with the keyboard alone.
- Tests are not changed to hide a failure.

## Mods

Mods do not need to go through here: they are shared as a ZIP. If you want one published as a game component, open a suggestion issue.
