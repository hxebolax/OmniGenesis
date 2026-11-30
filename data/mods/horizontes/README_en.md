# Horizons: the great expansion

Horizons is two things at once: a large expansion to play for many hours and the **reference mod** for learning to make OmniGénesis mods. It uses every content section the game accepts. Like all mods, it is data only: it contains and runs no code.

It is enabled and disabled in the game's **Mods** menu. It is compatible with the two example mods.

## What it adds

| Section | Elements |
|---|---|
| anomalias | 61 |
| componentes | 60 |
| crisis | 31 |
| edificios | 102 |
| escenarios | 14 |
| especies | 8 |
| eventos | 155 |
| gobiernos | 10 |
| grupos | 6 |
| habitats | 8 |
| leyes | 43 |
| megaestructuras | 22 |
| narracion | 82 |
| nombres | 4 |
| perfiles_ia | 6 |
| rasgos | 32 |
| recursos | 12 |
| tecnologias | 126 |
| tutorial | 1 |
| unidades | 30 |
| victorias | 20 |

- **New production chains** with twelve resources: salt, spices, glass, paper, dyes, spirits, rubber, fertilizers, biomaterials, superconductors, data crystals and degenerate matter.
- **Twelve long stories** (event chains) that cross several eras: what you decide in one event decides which comes next.
- **New crises**, three of them end-of-era, with early signs, preparation and several responses.
- **Playable species** for advanced starts and **scenarios** with different challenges.
- **New governments, laws and interest groups**, each with its advantages and its tensions.

## How it is made

The mod is not written by hand: `herramientas/generar_supermod.py` generates it from the tables in `herramientas/supermod/`. To extend it, add rows to a table and run the generator again. If you would rather learn by reading the result, open the JSON files in `contenido/`: they are exactly what the game reads.

| File | What it shows |
|---|---|
| `mod.json` | The manifest: identifier, version, minimum game version and load order (`cargar_despues_de`). |
| `contenido/recursos.json` | New resources, with their category and which resource they stand in for. |
| `contenido/tecnologias.json` | Technologies chained to the game's own, mutually exclusive paths and speculative technologies. |
| `contenido/edificios.json` | Buildings with recipes (inputs and outputs), effects, upkeep and obsolescence. |
| `contenido/rasgos.json`, `habitats.json`, `especies.json` | Life: traits with costs and trade-offs, habitats and species. |
| `contenido/gobiernos.json`, `leyes.json`, `grupos.json` | Society: effects, tensions, support and mutually exclusive laws. |
| `contenido/eventos_sueltos.json` | Events with conditions and options that have consequences. |
| `contenido/eventos_cadenas.json` | Events chained with flags. |
| `contenido/crisis.json` | Crises with sign, preparation, per-turn impact, recovery and responses. |
| `contenido/componentes.json`, `megaestructuras.json`, `anomalias.json`, `unidades.json` | Space and defense. |
| `contenido/escenarios.json`, `victorias.json`, `narracion.json` | Scenarios, optional goals and narrated texts. |
| `contenido/sustituye_*.json` | How to replace a whole base game item (same `id`). |
| `contenido/parche_*.json` | How to change only a part with a patch: one more route for the ancient era and one settings key. |
| `contenido/nombres.json`, `tutorial.json`, `perfiles_ia.json` | Name families, data-driven tutorial and AI personalities. |
| `idiomas/en/textos.json` | The English translation: each Spanish text with its translation. |

## How to add a technology

A new element carries an `id` that does not exist in the game. By convention, this mod's ids start with `hz_`, so as not to clash with other mods:

```json
{"id": "hz_vidrio_soplado", "nombre": "Vidrio soplado", "descripcion": "...", "era": "antigua", "rama": "industria",
 "tipo": "aplicada", "coste": 130, "requiere": ["alfareria", "albanileria"], "efectos": {"produccion_industria": 0.03}}
```

`requiere` names technologies from the game or from the mod itself. If you name something that does not exist, the game rejects the whole mod and tells you where the error is. Content text is written in Spanish; the English goes in `idiomas/en/textos.json`.

## How to replace a game element

An element with **the same `id`** as one in the game replaces it entirely. See `contenido/sustituye_ley.json`: it is the game's hospitality law with one more effect. You must copy the whole element and change what you want; single fields cannot be changed. That is why the generator always starts from a copy of the game's element at that moment.

## How to chain an event

One event leaves a flag with an operation and the next demands it in its conditions:

```json
"efectos": [{"op": "bandera", "clave": "hz_c7_1", "valor": true}]
"condiciones": [{"tipo": "bandera", "clave": "hz_c7_1"}]
```

With `"no": true` in the condition you ask for the opposite: that the flag does **not** exist.

## More information

- Full mod format: `docs/desarrollo/MODS_FORMATO.md`.
- Guide to making mods, with the editor and by hand: `data/docs/en/mods.html`.


## Sounds, music and voices inside the mod

Horizons carries all the audio it uses in its own folder; the game loads it only while the mod is enabled.

| Folder or file | What it is |
|---|---|
| `sonidos/sonidos.json` | Card for each sound: `id`, `nombre`, `descripcion`, `bus` (`avisos`, `interfaz` or `ambiente`) and `bucle`. They show up in "Learn the sounds", in the "Mod sounds" group. |
| `sonidos/recetas.json` | Synthesis recipe for each sound (layers of notes, chords, sweeps, noise...). Nothing needs recording. |
| `sonidos/hz_*.ogg` | The synthesised sounds. Your own recorded `.wav` and `.flac` files work too. |
| `musica/estilos.json` | Style of each of the mod's musical moments (tempo, scale, layers...) and how many tracks. |
| `musica/<moment>/*.ogg` | The tracks. Any audio file you drop there joins that moment's rotation. |
| `voces/<language>/<id>.ogg` | The voice for each line in `contenido/narracion.json`, per language. |
| `voces/reparto_<language>.json` | New voice roles (`papeles`) mapped to a voice the game already has, and their display name (`nombres`). |

How content uses them:

- An event, crisis, anomaly, megastructure or scenario carries a `sonido` field with the `id` of the sound to play with its notices.
- A crisis or a scenario carries a `musica` field naming a musical moment (a folder under `musica/`).
- A habitat carries an `ambiente` field naming a looping sound.
- A narration line carries `voz` (the role) and `hito` (when it plays): for instance the flag a chain step leaves behind, a given crisis or a finished megastructure.

A mod only **adds** sounds: it cannot replace the game's (packs are for that) or the orientation cues.

How to regenerate everything:

```
python herramientas/generar_supermod.py            (content, cards, recipes, sounds and music)
python herramientas/audio_de_mod.py horizontes voces   (Spanish and English voices; takes a few minutes)
```
