# Manual del desarrollador

Guía práctica para trabajar en OmniGénesis. La visión de conjunto está en `ARQUITECTURA.md`.

## Preparar el entorno

1. Instala Python 3.15 para Windows de 64 bits.
2. Clona el repositorio.
3. Ejecuta `entorno.bat`: crea `.venv` e instala `requirements.txt` y `requirements-dev.txt`.
4. Ejecuta `probar.bat`. Deben pasar todas las pruebas.
5. Ejecuta `jugar.bat`.

Si el repositorio está recién clonado faltan los archivos generados. Créalos así:

```
.venv\Scripts\python.exe herramientas\generar_sonidos.py
.venv\Scripts\python.exe herramientas\generar_musica.py
.venv\Scripts\python.exe herramientas\generar_docs.py --comprobar
```

## Órdenes del día a día

| Qué | Orden |
|---|---|
| Jugar con la interfaz hablada | `jugar.bat --hablada` |
| Jugar con la interfaz nativa | `jugar.bat --nativa` |
| Ver el registro en la consola | `jugar.bat --consola` |
| Editor de mods | `editor.bat` |
| Pruebas rápidas | `probar.bat` |
| Todas las pruebas | `probar.bat todo` |
| Una prueba concreta | `.venv\Scripts\python.exe -m pytest pruebas\test_economia.py -q` |
| Estilo | `.venv\Scripts\python.exe -m ruff check` |
| Partida automática | `.venv\Scripts\python.exe herramientas\partida_automatica.py 500` |
| Compilar | `compilar.bat` |

Variables de entorno útiles:

| Variable | Efecto |
|---|---|
| `OMNIGENESIS_DATA` | Carpeta donde se escribe lo del usuario; las pruebas la ponen en una temporal |
| `OMNIGENESIS_IDIOMA` | Fuerza el idioma |
| `OMNIGENESIS_SIN_RED` | Evita la búsqueda de actualizaciones al arrancar |

## Reglas que no se negocian

- Español en identificadores, comentarios y docstrings. Tabulaciones. Una instrucción por línea.
- El núcleo no importa interfaz, audio ni red.
- No hay estado global mutable: todo está en `Partida`.
- Azar solo de `mundo.azar` o de `azar.derivar`.
- Ningún recurso aparece de la nada: se usan `comun.meter`, `comun.sacar` y `comun.pagar`.
- Los textos para el jugador son plantillas en español con huecos y pasan por `tr()`.
- Nadie abre un JSON del juego con `open`: se usa `cifrado.leer_json`.
- Un error se registra con su traza; no se silencia.
- Cada función nueva lleva su prueba y su documentación.

## Añadir contenido

1. Busca la sección en `ESQUEMAS.md`.
2. Añade el elemento al archivo de esa sección en `data/contenido/base`. Un mismo identificador no puede estar en dos archivos.
3. Escribe `nombre` y `descripcion` en español.
4. Comprueba que carga: `datos.cargar(con_mods=False, estricto=True)` no debe dar errores. Las pruebas lo hacen.
5. Añade las traducciones a `data/idiomas/en/textos`.

Las eras se editan en `herramientas/generar_eras.py`, no en el JSON.

## Añadir una orden

1. Escribe la función en el módulo del sistema: `def _orden_algo(mundo, orden) -> Resultado`.
2. Valida todo antes de cambiar nada. El motivo del rechazo dice qué falta y cuánto.
3. Regístrala en `ORDENES` del módulo. Un tipo de orden no puede estar en dos sistemas.
4. Añade una `Accion` que la emita en el módulo de vistas de su área, y su tipo a `ORDENES_CUBIERTAS`.
5. Escribe la prueba del sistema y deja que la prueba de cobertura de pantallas confirme que tiene pantalla.

## Añadir un sistema

1. Crea `omnigenesis/nucleo/sistemas/<nombre>.py` con:
   - `FASES`: tupla con `"biologica"`, `"social"` o las dos.
   - `turno(mundo)`.
   - `ORDENES`.
   - Consultas puras para la interfaz y la IA.
2. Añade su nombre a `simulacion.SISTEMAS` en el punto del turno que le corresponde, y a `setup_cx.py`.
3. Si necesita estado, añade campos con valor de serie a `estado.py`.
4. Si la IA debe usarlo, define `sugerencias_ia(mundo, faccion)`.
5. Crea `pruebas/test_<nombre>.py`.

## Añadir una pantalla

1. En el módulo `vistas_*.py` del área, escribe una función que devuelva una `Vista`:
   - `filas()` devuelve `[(identificador, [celdas])]`, con el nombre en la primera columna.
   - `detalle(identificador)` devuelve un texto en párrafos que explica el porqué.
   - `acciones` con su `ayuda`, sus `campos`, su `previa` y su `confirmar`.
2. Añade una `Seccion` a `secciones(s)` con sus `fases` y su `era_minima`.
3. No hay que tocar las interfaces: la pantalla aparece en las dos.

## Añadir un idioma

1. Crea `data/idiomas/<código>/idioma.json` con `{"nombre": "...", "codigo": "..."}`.
2. Crea `data/idiomas/<código>/textos/*.json` con `{"textos": {"texto en español": "traducción"}}`.
3. Traduce los manuales en `docs/usuario/<código>` y añade el código a `IDIOMAS` en `herramientas/generar_docs.py`.
4. Para las voces, añade `data/phonon/reparto_<código>.json` y ejecuta `herramientas/generar_voces.py <código>`.

Reglas de traducción: mismos huecos `{nombre}`, mismas marcas de género `[o|a]`, y no se traduce nada que el programa compare o ejecute.

## Añadir un sonido

1. Añade su ficha a `omnigenesis/audio/catalogo_sonidos.py`.
2. Escribe su síntesis en `omnigenesis/audio/sintesis.py`, con su propia semilla.
3. Ejecuta `herramientas/generar_sonidos.py`.
4. Ejecuta `herramientas/comprobar_packs.py --completar grabado` para que el otro pack no se quede sin él.
5. Ejecuta `herramientas/generar_docs.py`: la lista de sonidos del manual sale del catálogo.

## Guardado y migraciones

Si cambias la forma del estado de un modo que no se resuelve con un valor de serie:

1. Sube `VERSION_ESQUEMA_PARTIDA` en `version.py`.
2. Añade a `persistencia.MIGRACIONES` la función que convierte el diccionario de la versión anterior.
3. Escribe una prueba con una partida de la versión anterior.

## Depurar

- El registro de cada sesión está en `data/logs/<fecha>/sesion.log`.
- `F12` en el juego pone una marca.
- `herramientas/partida_automatica.py <turnos> <semilla> <era>` reproduce una partida sin interfaz.
- Una partida se reproduce con su semilla y su `registro_ordenes`.

## Compilar y publicar

- `compilar.bat` deja el juego en `dist/OmniGenesis`. Lo que hace cada paso está en el docstring de `herramientas/compilar.py`.
- El modelo de voz no viaja con el juego salvo con `--con-modelo-voz`.
- Publicar una versión y sus componentes, con la firma, está en `PUBLICAR.md`.
- La prueba real de actualización y de componentes con el juego compilado, y cómo repetirla, está en `PRUEBA_ACTUALIZACION.md`.
- La clave privada vive en `herramientas/claves`, fuera del repositorio. Guarda una copia en otro sitio.

## Documentación

- Los manuales de usuario se escriben en `docs/usuario/<idioma>/*.md` y se convierten con `herramientas/generar_docs.py`.
- Las listas de opciones, atajos, sonidos y esquemas salen del código con marcadores `{{...}}`.
- `generar_docs.py --comprobar` valida el HTML y que español e inglés tengan los mismos encabezados.
- Cada cambio visible lleva su línea en `docs/usuario/<idioma>/novedades.md` y en `CHANGELOG.md`.

## Una sola copia por carpeta de datos

`omnigenesis/servicios/instancia.py` toma al arrancar un cerrojo con nombre (un *mutex* de Windows) derivado de la carpeta de datos, sin revelar su ruta. Si otra copia del juego ya lo tiene, `main.py` trae su ventana al frente, enseña un aviso del sistema y termina: dos copias sobre las mismas partidas y opciones se pisarían al guardar. Con `OMNIGENESIS_DATA` distinto el cerrojo es otro, así que las pruebas y las copias con datos separados no se estorban. El argumento `--otra-copia` lo salta (solo para depurar). El editor de mods no lo usa.

## Medir el rendimiento sin cambiar resultados

- `python herramientas/perfil_tardio.py preparar [semilla] [carpeta]` juega hasta la trascendencia y guarda la partida; `python herramientas/perfil_tardio.py medir [carpeta] [turnos] [--perfil]` la carga, juega los turnos pedidos y da los milisegundos por turno, la huella del estado y, con `--perfil`, las funciones más caras.
- `python herramientas/huellas_referencia.py archivo.json` juega cuatro partidas fijas y guarda la huella final de cada una; al repetirlo, compara y falla si alguna cambia. Una optimización que conserva los resultados deja las huellas iguales. Un cambio de equilibrio o de contenido las cambia todas: entonces se borra el archivo y se vuelve a crear antes de optimizar.
- Las cachés que el motor usa durante un turno viven en `Mundo.cache` (se vacía al empezar cada turno) y las que solo valen dentro de un sistema se crean y se quitan en su propio `turno` (`logistica_obras`, `logistica_transporte`, `economia_sucesores`). El orden de las eras y los grupos de ajustes se guardan en el propio `Mundo` porque el contenido no cambia durante una partida.
- El gobierno automático de un rival con más de `ia.piloto_umbral_ronda` asentamientos (12) atiende en cada pasada de obras la capital, la ciudad mayor y uno de cada `ia.piloto_ronda` (3) de los demás, rotando. Con `piloto_ronda` a 1 vuelve a repasarlos todos.
