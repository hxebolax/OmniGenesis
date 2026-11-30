OMNIGÉNESIS LANGUAGES

Each folder here is a language. Adding a language means creating its folder: the
game code does not need to change.

What a language folder contains
  idioma.json     The name of the language in that language, and its code. Example:
                  {"nombre": "English", "codigo": "en"}
  textos/         One or more JSON files shaped like this:
                  {"textos": {"text in Spanish": "translation"}}
  mods/           Optional. Translations supplied by each mod, in the same shape.

How it works
  Spanish is the source language: the Spanish text is the key. If a translation is
  missing, the game says the Spanish text.
  Placeholders in braces, such as {nombre} or {n}, are copied unchanged into the
  translation.
  Gender marks, such as Bienvenid[o|a|e], can be dropped if the language does not
  need them.

How to add a language (from the source code)
  1. python herramientas/i18n/nuevo_idioma.py fr Français
  2. Translate the lots in traduccion/fr/pendientes and leave the result in
     traduccion/fr/hechos.
  3. python herramientas/i18n/lotes.py fr juntar
  4. python herramientas/i18n/fusionar.py fr --instalar
  The language then appears in Options, General, Language.

Recorded voices for each language live in data/voces/<code> and the manuals in
data/docs/<code>. If a language has neither, the game uses the screen reader voice
and the Spanish manuals.

The full guide is docs/desarrollo/en/TRADUCCION.md.
