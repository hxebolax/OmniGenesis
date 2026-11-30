# Translating OmniGénesis

This guide explains how the game's translation is built, how to keep it up to date and how to add a language.

## How it works

Spanish is the source language. The Spanish text is the key: there are no text identifiers.

- `omnigenesis/nucleo/i18n.py` provides `tr("Texto con {hueco}", hueco=valor)`. If there is no translation, it returns the Spanish.
- The simulation core does not translate. It emits Spanish templates with placeholders, and the presentation layer translates them with `textos.rellenar`.
- Readable names for internal keys (effects, resources, conditions) live in `omnigenesis/presentacion/nombres_claves.py`. `textos.clave_legible("produccion_industria")` returns the name already translated.
- Each language is a folder in `data/idiomas/<code>` with `idioma.json` and `textos/*.json`. Each mod carries its translations in its own `idiomas/<code>/` folder. The game's translations win over those of mods.
- Gender marks, such as `Bienvenid[o|a|e]`, are resolved in Spanish according to the option "How you want the game to address you". English drops them.

## Folders

| Folder | Contents |
|---|---|
| `herramientas/i18n/` | The tools in this guide. |
| `traduccion/origen.json` | Every translatable text, by group. Written by `extraer.py`. |
| `traduccion/no_literales.json` | Calls to `tr()` whose text is not a literal. They are fine if the text is extracted some other way. |
| `traduccion/<code>/traducciones.json` | The accumulated translation for that language. |
| `traduccion/<code>/correcciones.json` | Manual corrections. They override `traducciones.json`. |
| `traduccion/<code>/glosario.json` | What each concept is called in that language. |
| `traduccion/<code>/pendientes/` | Untranslated lots. |
| `traduccion/<code>/hechos/` | Translated lots, waiting to be merged. |
| `data/idiomas/<code>/textos/` | What the game reads. Written by `fusionar.py --instalar`. |

## Which texts are extracted

`extraer.py` walks the code and the content and collects:

- The literals of `tr()`, `es()` and `_()`.
- The templates the core passes to `contar`, `hecho`, `avisar`, `bien`, `mal`, `Estado`, `Resultado` and `_umbral`.
- Sentences that appear as literals in `nucleo`, `servicios`, `presentacion`, `audio` and `editor`: those starting with a capital letter, an opening mark, a placeholder or a digit, and lowercase phrases of several words.
- Every value in `nombres_claves.py`.
- Labels and help for configuration options, shortcuts and sound descriptions.
- From the content in `data/contenido/base`, the fields `nombre`, `descripcion`, `texto`, `senal`, `titulo`, `ruta`, `narracion_texto`, `ayuda` and `resumen`. This includes every `narracion_*.json` file.

Docstrings, exception messages and log messages are not extracted.

## Keeping a translation up to date

Whenever game or content texts change:

```
python herramientas/i18n/extraer.py
python herramientas/i18n/lotes.py en partir
```

If lots remain in `traduccion/en/pendientes`, translate them. Each lot is a JSON list of texts. The result goes in `traduccion/en/hechos` under the same name, in one of two forms:

- `lote_001.json`: a list with the translations in the same order.
- `lote_001.txt`: one line per text, `N|translation`, where N is the line number of the text in the pending lot. The first text is on line 2. A line break inside a translation is written `\n`.

Then:

```
python herramientas/i18n/lotes.py en juntar
python herramientas/i18n/fusionar.py en --instalar --estricto
python herramientas/i18n/comprobar.py
python -m pytest pruebas/test_i18n.py
```

`fusionar.py` rejects a translation if it changes the placeholders, keeps gender marks, loses a menu `&` or changes the number of line breaks. With `--estricto` it exits with an error if anything is missing or wrong. Leading and trailing spaces are copied from the original automatically.

If the narration changed, regenerate the voices and the documents:

```
python herramientas/generar_voces.py es en
python herramientas/generar_docs.py --comprobar
```

`generar_voces.py` only generates what is missing. Phrases with `{jugador}`, `{pueblo}` or `{mundo}` are not pregenerated: they are generated while playing.

## Translation rules

- Check the glossary before translating a game concept.
- Copy placeholders unchanged. You may move them, never rename them.
- The texts are spoken by a voice: no symbols or abbreviations. Write "percent", not "%".
- Sentences must stand alone. The screen reader says them with no visual context.
- Do not translate identifiers, file names or the updater's markers (`PASO`, `FALLO`, `TERMINADA`, `goto` labels).
- Do not send the project's texts to external translation services.

## Adding a language

```
python herramientas/i18n/nuevo_idioma.py fr Français
```

It creates `data/idiomas/fr/idioma.json`, the voice and document folders and the pending lots. With that the language already appears in Options; everything is said in Spanish until it is translated. Then follow the steps in "Keeping a translation up to date", replacing `en` with `fr`.

For the language to have recorded voices it needs `data/phonon/reparto_fr.json`, with the voice for each character. Without it, the game uses the screen reader.

For the manuals, copy `docs/usuario/es` to `docs/usuario/fr`, translate them and run `generar_docs.py`. Screen and option names that come from the code are taken from the language catalog; `docs/usuario/fr/_terminos.json` is only needed for terms missing from it.

## Translating a mod

A mod writes its texts in Spanish. Its translations go inside the mod itself, in `idiomas/<code>/*.json`, shaped as `{"textos": {"Spanish": "translation"}}`. The mod editor saves them from the translations section.

## Tests

`pruebas/test_i18n.py` checks that:

- Extraction is deterministic and `origen.json` is up to date.
- English covers every text and the installed catalog matches the translation.
- Translations keep the placeholders.
- Every effect key in the content has a readable name.
- Walking the interface in English for thirty turns, in three eras, leaves no Spanish.

## Final sweep before publishing

Once no text is going to change any more (code, content, narration or the big mod), run these in order. Each command can be copied as is; if one fails, fix it and start again from that one.

```
python herramientas/generar_narracion.py
python herramientas/generar_vocabulario.py
python herramientas/i18n/extraer.py
python herramientas/i18n/lotes.py en partir
```

If `lotes.py` reports pending batches, translate them into `traduccion/en/hechos` following `traduccion/en/glosario.json` (American English) and carry on:

```
python herramientas/i18n/lotes.py en juntar
python herramientas/i18n/fusionar.py en --instalar --estricto
python -m pytest pruebas/test_i18n.py -q
```

If the test asks for a readable name for a new key, add it to `omnigenesis/presentacion/nombres_claves.py` and repeat from `extraer.py`. Then the voices, the big mod and the documents:

```
python herramientas/generar_voces.py es en
python herramientas/generar_supermod.py
python herramientas/audio_de_mod.py horizontes voces
python herramientas/generar_docs.py --comprobar
python -m pytest pruebas/test_i18n.py pruebas/test_hitos.py pruebas/test_supermod.py pruebas/test_mods_audio.py -q
```

The English translation of the big mod is not in `traduccion/`: it comes from the tables in `herramientas/supermod/*.py`. To correct it, edit the table and regenerate the mod; never edit `data/mods/horizontes/idiomas/en/textos.json` by hand.
