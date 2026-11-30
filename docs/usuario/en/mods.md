# Creating mods for OmniGénesis

A mod adds or changes game content: laws, events, technologies, buildings, species, scenarios, names, translations. A mod is data only: the game never runs code from a mod.

## Two ways to make a mod

- With the mod editor, which is accessible with a screen reader, checks the mod and saves it in the format the game accepts. It is the recommended way and the only one that works for the compiled game. It has its own manual: "Mod editor".
- By hand, with a text editor, if you run the game from source. Useful for learning the format and for debugging.

## Where a mod lives

Each mod is a folder inside `data/mods`, named after the mod's identifier. Inside it has:

- `mod.json`: the manifest.
- `contenido`: what it adds, in files with the same format as the game's.
- `idiomas`: its translations, one folder per language.
- `sonidos` and `voces`: optional.

The game ships with two example mods: `ejemplo_leyes`, the simplest, and `ejemplo_escenario`, which depends on the former.

## The manifest

`mod.json` says who the mod is:

```
{
	"id": "ejemplo_leyes",
	"nombre": "Leyes de ejemplo",
	"version": "1.0",
	"autor": "Your name",
	"descripcion": "Cuatro leyes nuevas.",
	"requiere_juego": "0.1.0",
	"dependencias": [],
	"conflictos": [],
	"cargar_despues_de": []
}
```

| Field | What it is for |
|---|---|
| `id` | Identifier: lowercase letters, digits and underscore. Same as the folder name |
| `nombre`, `autor`, `descripcion` | Name, author and description read on the mods screen |
| `version` | Mod version |
| `requiere_juego` | Minimum game version |
| `dependencias` | Mods that must be active for this one to load |
| `conflictos` | Mods it cannot coexist with |
| `cargar_despues_de` | Mods that, if present, must load before it |

## The content

Each file in the `contenido` folder declares a section and a list of items:

```
{
	"formato": 1,
	"seccion": "leyes",
	"elementos": [
		{
			"id": "ejemplo_leyes.descanso_semanal",
			"nombre": "Descanso semanal",
			"descripcion": "Un día de cada siete no se trabaja.",
			"ambito": "trabajo",
			"era_minima": "antigua",
			"efectos": {"bienestar": 0.06, "produccion_industria": -0.04},
			"apoyos": {"trabajadores": 0.3, "industriales": -0.3},
			"coste_legitimidad": 0.02
		}
	]
}
```

### Replacing or adding

- An item with the same `id` as one in the game replaces it.
- An item with a new `id` is added.

Give your identifiers your mod's prefix followed by a dot, as in `ejemplo_leyes.descanso_semanal`. That way they do not clash with the game or with other mods.

### Patches: changing only a part

Replacing copies the whole item: if the game changes it in a new version, your copy keeps the old data. To touch a single detail, use a **patch**. A section file can carry, besides `elementos` or instead of it, a `parches` list:

```json
{"formato": 1, "seccion": "eras", "parches": [
	{"id": "antigua",
	 "poner": {"anios_por_turno": 25},
	 "anadir": {"condiciones": [{"ruta": "My route", "todas": [{"tipo": "gobierno_formado"}]}]},
	 "fusionar": {"efectos": {"produccion_agricultura": 0.05}},
	 "quitar": {"requiere": ["something"]}}
]}
```

- `poner` replaces a field.
- `anadir` appends to a field that is a list.
- `fusionar` adds or changes keys of a field that is a map.
- `quitar` removes values from a list or keys from a map.

The item must exist, in the game or in a mod loaded earlier, and the result must still follow the schema; otherwise the mod is rejected with the explanation. The Horizontes mod uses patches to add a route to the ancient era and to raise the frequency of events.

### Names and descriptions

They are written in Spanish. The translation is looked up by the original text.

### Effect keys

The `efectos` fields of governments, laws, technologies, traits and megastructures add modifiers to the civilization. The most used keys are:

- Production: `produccion_agricultura`, `produccion_extraccion`, `produccion_industria`, `produccion_energia`, `produccion_ciencia`, `produccion_servicios`, `produccion_comercio`.
- People: `crecimiento`, `mortalidad`, `salud`, `educacion`, `bienestar`, `desigualdad`, `natalidad`, `longevidad`.
- Science: `investigacion`, `investigacion_basica`, `investigacion_aplicada`, `adopcion`.
- Government: `impuestos_eficiencia`, `corrupcion`, `legitimidad`, `estabilidad`, `capacidad_administrativa`, `autonomia`.
- Economy and works: `comercio_capacidad`, `logistica`, `construccion`, `mantenimiento`, `contaminacion`, `almacenamiento`.
- Defense and relations: `militar_fuerza`, `militar_moral`, `militar_suministro`, `diplomacia`, `influencia`, `espionaje`.
- Space: `exploracion`, `soporte_vital`, `habitabilidad`, `terraformacion`, `velocidad_naves`, `alcance_naves`, `capacidad_lanzamiento`.

A value of `0.06` means six percent more; a negative one, less.

If you write a key that no system in the game knows, the mod still loads, but that key does nothing. The game warns about it in the "Mods" menu, "Content warnings", and the editor flags it when checking (F5). In the editor, F4 on an effects field offers the valid keys.

## Sections and fields

These are all the sections a mod can fill in. In each table, the `ref` type is the identifier of an item in another section, `refs` is a list of identifiers and `mapa_ref` is a table of identifier and number. Section and field names are in Spanish because they are the identifiers the game reads.

{{ESQUEMAS}}

## Load order

1. The game's content is loaded first.
2. Then the active mods: those that others need first and, among equals, in alphabetical order.
3. If two mods change the same item, the one loaded later wins.
4. You can change that order on the "Mods" screen with "Load earlier" and "Load later". A mod never ends up ahead of one it depends on; if you try, the game tells you why it cannot be done.

## Mod translations

`idiomas/en/textos.json` holds the English translations of your mod's texts:

```
{
	"textos": {
		"Descanso semanal": "Weekly rest"
	}
}
```

For another language, create another folder with its code. A mod's translations never override the game's.

## Validation

The game checks every mod when loading it:

- That each item has its required fields and that types are right.
- That identifiers are valid and not repeated.
- That every reference exists.
- That its dependencies are present and there are no conflicts.

A mod with any error is rejected as a whole and the game goes on without it. In the "Mods" menu, each mod's explanation tells what failed. In the editor, F5 runs the same check and takes you to the failing item.

## Installing and sharing

1. In the game, open "Mods".
2. Open the general actions and choose "Install a mod from a ZIP file".
3. Type or paste the file's path.

To share yours, use the "Export to a ZIP" action.

## The compiled game and hand-written mods

The compiled game only loads mods in the protected format, which is the one the editor writes. If a mod is written by hand, open it with the editor and save it.

The protection prevents casual editing and detects damaged files. It is not strong encryption.

## Publishing a mod as a component

Mods the game's author publishes as components appear under "Components and updates" and are installed from there. If you want yours published, send it through the project page. The technical procedure is in the development documentation, in `docs/desarrollo/PUBLICAR.md`.
