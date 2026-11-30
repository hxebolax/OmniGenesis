# Horizontes: la gran expansión

Horizontes es dos cosas a la vez: una expansión grande para jugar muchas horas y el **mod de referencia** para aprender a hacer mods de OmniGénesis. Usa todas las secciones de contenido que admite el juego. Como todos los mods, son solo datos: no contiene ni ejecuta código.

Se activa y se desactiva en el menú **Mods** del juego. Es compatible con los dos mods de ejemplo.

## Qué añade

| Sección | Elementos |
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

- **Cadenas productivas nuevas** con doce recursos: sal, especias, vidrio, papel, tintes, licores, caucho, fertilizantes, biomateriales, superconductores, cristales de datos y materia degenerada.
- **Doce historias largas** (cadenas de sucesos) que cruzan varias eras: lo que decides en un suceso decide cuál llega después.
- **Crisis nuevas**, tres de ellas de fin de era, con señales previas, preparación y varias respuestas.
- **Especies jugables** para los inicios avanzados y **escenarios** con retos distintos.
- **Gobiernos, leyes y grupos de interés** nuevos, cada uno con sus ventajas y sus tensiones.

## Cómo está hecho

El mod no se escribe a mano: lo genera `herramientas/generar_supermod.py` a partir de las tablas de `herramientas/supermod/`. Si quieres ampliarlo, añade filas a una tabla y vuelve a ejecutar el generador. Si prefieres aprender leyendo el resultado, abre los JSON de `contenido/`: son exactamente lo que lee el juego.

| Archivo | Qué enseña |
|---|---|
| `mod.json` | El manifiesto: identificador, versión, versión mínima del juego y orden de carga (`cargar_despues_de`). |
| `contenido/recursos.json` | Recursos nuevos, con su categoría y a qué recurso sustituyen. |
| `contenido/tecnologias.json` | Tecnologías encadenadas con las del juego, caminos que se excluyen y tecnologías especulativas. |
| `contenido/edificios.json` | Edificios con recetas (entradas y salidas), efectos, mantenimiento y obsolescencia. |
| `contenido/rasgos.json`, `habitats.json`, `especies.json` | Vida: rasgos con costes y compensaciones, hábitats y especies. |
| `contenido/gobiernos.json`, `leyes.json`, `grupos.json` | Sociedad: efectos, tensiones, apoyos y leyes que se excluyen. |
| `contenido/eventos_sueltos.json` | Sucesos con condiciones y opciones con consecuencias. |
| `contenido/eventos_cadenas.json` | Sucesos encadenados con banderas. |
| `contenido/crisis.json` | Crisis con señal, preparación, impacto por turno, recuperación y respuestas. |
| `contenido/componentes.json`, `megaestructuras.json`, `anomalias.json`, `unidades.json` | Espacio y defensa. |
| `contenido/escenarios.json`, `victorias.json`, `narracion.json` | Escenarios, objetivos opcionales y textos narrados. |
| `contenido/sustituye_*.json` | Cómo sustituir entero un elemento del juego (mismo `id`). |
| `contenido/parche_*.json` | Cómo retocar solo una parte con un parche: una ruta más para la era antigua y una clave de los ajustes. |
| `contenido/nombres.json`, `tutorial.json`, `perfiles_ia.json` | Familias de nombres, tutorial por datos y personalidades de la IA. |
| `idiomas/en/textos.json` | La traducción inglesa: cada texto en español con su traducción. |

## Así se añade una tecnología

Un elemento nuevo lleva un `id` que no exista en el juego. Por costumbre, los de este mod empiezan por `hz_`, para no chocar con otros mods:

```json
{"id": "hz_vidrio_soplado", "nombre": "Vidrio soplado", "descripcion": "...", "era": "antigua", "rama": "industria",
 "tipo": "aplicada", "coste": 130, "requiere": ["alfareria", "albanileria"], "efectos": {"produccion_industria": 0.03}}
```

`requiere` nombra tecnologías del juego o del propio mod. Si nombras algo que no existe, el juego rechaza el mod entero y te dice dónde está el error.

## Así se sustituye un elemento del juego

Un elemento con **el mismo `id`** que uno del juego lo sustituye entero. Mira `contenido/sustituye_ley.json`: es la ley de hospitalidad del juego con un efecto más. Hay que copiar el elemento completo y cambiar lo que se quiera; no se pueden cambiar campos sueltos. Por eso el generador parte siempre de una copia del elemento del juego en ese momento.

## Así se encadena un suceso

Un suceso deja una bandera con una operación y el siguiente la exige en sus condiciones:

```json
"efectos": [{"op": "bandera", "clave": "hz_c7_1", "valor": true}]
"condiciones": [{"tipo": "bandera", "clave": "hz_c7_1"}]
```

Con `"no": true` en la condición se pide lo contrario: que la bandera **no** exista.

## Más información

- Formato completo de los mods: `docs/desarrollo/MODS_FORMATO.md`.
- Guía para crear mods, con el editor y a mano: `data/docs/es/mods.html`.


## Sonidos, música y voces dentro del mod

Horizontes lleva en su propia carpeta todo el audio que usa; el juego lo carga solo mientras el mod está activo.

| Carpeta o archivo | Qué es |
|---|---|
| `sonidos/sonidos.json` | Ficha de cada sonido: `id`, `nombre`, `descripcion`, `bus` (`avisos`, `interfaz` o `ambiente`) y `bucle`. Aparecen en «Aprender los sonidos», en el grupo «Sonidos de mods». |
| `sonidos/recetas.json` | Receta de síntesis de cada sonido (capas de notas, acordes, barridos, ruido...). No hace falta grabar nada. |
| `sonidos/hz_*.ogg` | Los sonidos ya sintetizados. También valen `.wav` y `.flac` grabados por ti. |
| `musica/estilos.json` | Estilo de cada momento musical propio (tempo, escala, capas...) y cuántas pistas. |
| `musica/<momento>/*.ogg` | Las pistas. Cualquier archivo de audio que pongas ahí entra en la rotación de ese momento. |
| `voces/<idioma>/<id>.ogg` | La voz de cada frase de `contenido/narracion.json`, en cada idioma. |
| `voces/reparto_<idioma>.json` | Papeles de voz nuevos (`papeles`) asignados a una voz que el juego ya tiene, y su nombre visible (`nombres`). |

Cómo se usan desde el contenido:

- Un suceso, una crisis, una anomalía, una megaestructura o un escenario llevan el campo `sonido` con el `id` del sonido que debe sonar con sus avisos.
- Una crisis o un escenario llevan el campo `musica` con el nombre de un momento musical (una carpeta de `musica/`).
- Un hábitat lleva el campo `ambiente` con un sonido en bucle.
- Una frase de narración lleva `voz` (el papel) y `hito` (cuándo suena): por ejemplo, la bandera que deja un paso de una cadena, una crisis concreta o una megaestructura terminada.

Un mod solo **añade** sonidos: no puede sustituir los del juego (para eso están los packs) ni las guías de orientación.

Cómo regenerarlo todo:

```
python herramientas/generar_supermod.py            (contenido, fichas, recetas, sonidos y música)
python herramientas/audio_de_mod.py horizontes voces   (voces en español e inglés; tarda unos minutos)
```
