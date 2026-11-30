# Traducción de OmniGénesis

Esta guía explica cómo está hecha la traducción del juego, cómo mantenerla al día y cómo añadir un idioma.

## Cómo funciona

El español es el idioma de origen. El texto en español es la clave: no hay identificadores de texto.

- `omnigenesis/nucleo/i18n.py` ofrece `tr("Texto con {hueco}", hueco=valor)`. Si no hay traducción, devuelve el español.
- El núcleo de simulación no traduce. Emite plantillas en español con huecos, y la presentación las traduce con `textos.rellenar`.
- Los nombres legibles de las claves internas (efectos, recursos, condiciones) están en `omnigenesis/presentacion/nombres_claves.py`. `textos.clave_legible("produccion_industria")` devuelve el nombre ya traducido.
- Cada idioma es una carpeta en `data/idiomas/<código>` con `idioma.json` y `textos/*.json`. Cada mod lleva sus traducciones en su carpeta `idiomas/<código>/`. Las del juego mandan sobre las de los mods.
- Las marcas de género, como `Bienvenid[o|a|e]`, se resuelven en español según la opción «Cómo quieres que el juego se dirija a ti». En inglés se quitan.

## Carpetas

| Carpeta | Contenido |
|---|---|
| `herramientas/i18n/` | Las herramientas de esta guía. |
| `traduccion/origen.json` | Todos los textos traducibles, por grupos. Lo escribe `extraer.py`. |
| `traduccion/no_literales.json` | Llamadas a `tr()` cuyo texto no es un literal. Son correctas si el texto llega ya extraído por otra vía. |
| `traduccion/<código>/traducciones.json` | La traducción acumulada de ese idioma. |
| `traduccion/<código>/correcciones.json` | Correcciones a mano. Mandan sobre `traducciones.json`. |
| `traduccion/<código>/glosario.json` | Cómo se llama cada concepto en ese idioma. |
| `traduccion/<código>/pendientes/` | Lotes sin traducir. |
| `traduccion/<código>/hechos/` | Lotes traducidos, a la espera de juntarse. |
| `data/idiomas/<código>/textos/` | Lo que lee el juego. Lo escribe `fusionar.py --instalar`. |

## Qué textos se extraen

`extraer.py` recorre el código y el contenido y recoge:

- Los literales de `tr()`, `es()` y `_()`.
- Las plantillas que el núcleo pasa a `contar`, `hecho`, `avisar`, `bien`, `mal`, `Estado`, `Resultado` y `_umbral`.
- Las frases que aparecen como literales en `nucleo`, `servicios`, `presentacion`, `audio` y `editor`: las que empiezan por mayúscula, signo de apertura, hueco o cifra, y las frases en minúscula con varias palabras.
- Todos los valores de `nombres_claves.py`.
- Las etiquetas y ayudas de las opciones de configuración, los atajos y las descripciones de sonidos.
- Del contenido de `data/contenido/base`, los campos `nombre`, `descripcion`, `texto`, `senal`, `titulo`, `ruta`, `narracion_texto`, `ayuda` y `resumen`. Esto incluye todos los archivos `narracion_*.json`.

No se extraen las cadenas de documentación, los mensajes de excepciones ni los del registro.

## Mantener una traducción al día

Cada vez que cambien textos del juego o del contenido:

```
python herramientas/i18n/extraer.py
python herramientas/i18n/lotes.py en partir
```

Si quedan lotes en `traduccion/en/pendientes`, tradúcelos. Cada lote es una lista JSON de textos. El resultado va en `traduccion/en/hechos` con el mismo nombre, de una de estas dos formas:

- `lote_001.json`: una lista con las traducciones en el mismo orden.
- `lote_001.txt`: una línea por texto, `N|traducción`, donde N es el número de línea del texto en el lote pendiente. El primer texto está en la línea 2. Un salto de línea dentro de una traducción se escribe `\n`.

Después:

```
python herramientas/i18n/lotes.py en juntar
python herramientas/i18n/fusionar.py en --instalar --estricto
python herramientas/i18n/comprobar.py
python -m pytest pruebas/test_i18n.py
```

`fusionar.py` rechaza una traducción si cambia los huecos, conserva marcas de género, pierde el `&` de un menú o cambia el número de saltos de línea. Con `--estricto` termina con error si falta algo o algo está mal. Los espacios del principio y del final se copian solos del original.

Si cambió la narración, regenera las voces y los documentos:

```
python herramientas/generar_voces.py es en
python herramientas/generar_docs.py --comprobar
```

`generar_voces.py` solo genera lo que falta. Las frases con `{jugador}`, `{pueblo}` o `{mundo}` no se pregeneran: se generan al jugar.

## Normas de traducción

- Consulta el glosario antes de traducir un concepto del juego.
- Copia los huecos tal cual. Puedes cambiarlos de sitio, nunca de nombre.
- Los textos los dice una voz: nada de símbolos ni abreviaturas. Se escribe «por ciento», no «%».
- Las frases deben valer sueltas. El lector de pantalla las dice sin contexto visual.
- No traduzcas identificadores, nombres de archivo ni las marcas del actualizador (`PASO`, `FALLO`, `TERMINADA`, etiquetas `goto`).
- No uses servicios de traducción externos con los textos del proyecto.

## Añadir un idioma

```
python herramientas/i18n/nuevo_idioma.py fr Français
```

Crea `data/idiomas/fr/idioma.json`, las carpetas de voces y documentos y los lotes pendientes. Con eso el idioma ya aparece en Opciones; todo se dice en español hasta que se traduzca. Sigue después los pasos de «Mantener una traducción al día» cambiando `en` por `fr`.

Para que el idioma tenga voces grabadas hace falta `data/phonon/reparto_fr.json`, con la voz de cada personaje. Sin él, el juego usa el lector de pantalla.

Para los manuales, copia `docs/usuario/es` a `docs/usuario/fr`, tradúcelos y ejecuta `generar_docs.py`. Los nombres de pantallas y opciones que salen del código se toman del catálogo del idioma; `docs/usuario/fr/_terminos.json` solo hace falta para términos que no estén en él.

## Traducir un mod

El mod escribe sus textos en español. Sus traducciones van dentro del propio mod, en `idiomas/<código>/*.json`, con la forma `{"textos": {"español": "traducción"}}`. El editor de mods las guarda desde la sección de traducciones.

## Pruebas

`pruebas/test_i18n.py` comprueba que:

- La extracción es determinista y `origen.json` está al día.
- El inglés cubre todos los textos y el catálogo instalado coincide con la traducción.
- Las traducciones conservan los huecos.
- Toda clave de efecto del contenido tiene nombre legible.
- Al recorrer la interfaz en inglés durante treinta turnos, en tres eras, no queda español.

## Barrido final antes de publicar

Cuando ya no vaya a cambiar ningún texto (código, contenido, narración o supermod), ejecuta en este orden. Cada orden se puede copiar tal cual; si alguna falla, corrige y vuelve a empezar desde ella.

```
python herramientas/generar_narracion.py
python herramientas/generar_vocabulario.py
python herramientas/i18n/extraer.py
python herramientas/i18n/lotes.py en partir
```

Si `lotes.py` dice que quedan lotes pendientes, tradúcelos en `traduccion/en/hechos` respetando `traduccion/en/glosario.json` (inglés estadounidense) y sigue:

```
python herramientas/i18n/lotes.py en juntar
python herramientas/i18n/fusionar.py en --instalar --estricto
python -m pytest pruebas/test_i18n.py -q
```

Si la prueba pide un nombre legible para una clave nueva, añádelo a `omnigenesis/presentacion/nombres_claves.py` y repite desde `extraer.py`. Después, las voces, el supermod y los documentos:

```
python herramientas/generar_voces.py es en
python herramientas/generar_supermod.py
python herramientas/audio_de_mod.py horizontes voces
python herramientas/generar_docs.py --comprobar
python -m pytest pruebas/test_i18n.py pruebas/test_hitos.py pruebas/test_supermod.py pruebas/test_mods_audio.py -q
```

La traducción inglesa del supermod no está en `traduccion/`: sale de las tablas de `herramientas/supermod/*.py`. Para corregirla se edita la tabla y se regenera el mod; nunca se toca a mano `data/mods/horizontes/idiomas/en/textos.json`.
