# Audio de OmniGénesis

Documento técnico del paquete `omnigenesis/audio`. El audio no depende del núcleo (solo de `nucleo.rutas`, `nucleo.i18n` y `nucleo.version`) ni de ningún kit de interfaz.

## Módulos

- `voz.py`: `Voz`, el único camino por el que el juego dice las cosas (lector de pantalla, SAPI de respaldo, braille, historial).
- `mezclador.py`: `Mezclador`, mezcla en numpy y salida con `sounddevice` (44100 Hz, estéreo, float32).
- `catalogo_sonidos.py`: catálogo único de sonidos (`SONIDOS`, `GRUPOS`, `ORIENTACION`).
- `sintesis.py`: receta sintetizada de cada sonido, cada una con su semilla.
- `packs.py`: packs de sonidos, respaldo, igualado, comprobación y relleno.
- `sintesis_musica.py`: compositor procedural de las pistas de serie.
- `musica.py`: música por momentos, ampliable soltando archivos.
- `narrador.py`: voz neuronal Phonon (`ptts`), frases grabadas y personalizadas.
- `__init__.py`: `Audio`, la fachada que usa el juego.

## Fachada `Audio`

```python
audio = Audio(pruebas=False, config=cfg)   # pruebas=True: sin dispositivo y voz muda
audio.iniciar()                            # abre la salida y carga los sonidos cortos; False si no hay tarjeta
audio.comprobar_narrador()                 # prueba el motor de voz en otro proceso (lento la primera vez: en un hilo)
audio.sonar("menu_ok")                     # cualquier sonido del catálogo, por su bus
audio.guia("guia_cerca", pan=-0.7)         # señal de orientación, con paneo opcional
audio.aviso(aviso)                         # elige y toca el sonido de un estado.Aviso (o dict)
audio.ambiente_de(era, lugar)              # ambiente en bucle: amb_<lugar> si existe, si no amb_<era>
audio.musica_de("crisis")                  # música de un momento; musica_de_era("antigua")
audio.narrar(clave, texto_es, papel, huecos)  # devuelve "grabada", "cache" o "lector"
audio.decir(texto, interrumpir)            # atajo de voz.decir
audio.callar()
audio.aplicar_config(cfg)                  # aplica opciones al momento
audio.actualizar()                         # cada pocos segundos: rota música y vigila el dispositivo
audio.cerrar()
```

`main.py` debe llamar a `narrador.atender_prueba(sys.argv)` lo primero: en el juego compilado, la prueba del motor de voz es el propio ejecutable relanzado con `--probar-motor-voz`.

### Claves de configuración

Valores de serie en `audio.CONFIG_DE_SERIE`.

- `vol_maestro`, `vol_interfaz`, `vol_avisos`, `vol_ambiente`, `vol_musica`, `vol_narracion`, `vol_guia`: de 0 a 1,5.
- `vol_sonidos`: diccionario `{sonido: factor}` para ajustar cada sonido por separado.
- `pack_sonidos`: carpeta del pack (`sintetico` de serie).
- `sonido_mono`: mezcla en mono.
- `guia_paneo`: las guías pueden sonar a un lado. Es opcional y siempre hay equivalente dicho con palabras.
- `voz_sapi`, `voz_velocidad`, `voz_tono`, `voz_volumen`: voz de Windows en vez del lector, y sus ajustes.
- `voz_detalle`: `poco`, `normal` o `mucho`. `voz_braille`. `callar_sin_foco`.
- `ambiente`, `musica`: encendidos o apagados.
- `musica_modo`: `mezclar`, `solo_mia` o `solo_generada`.
- `narracion`: usar voz grabada o generada. `narracion_personalizada`: generar frases con nombres de la partida.
- `pronunciacion`: `{nombre: cómo se dice}`, por ejemplo para el nombre del jugador.

## Voz

- `decir(texto, interrumpir=False, guardar=True, hablar=True, detalle="poco")`. Los menús interrumpen; los avisos no. `detalle` es el nivel mínimo con el que se dice: lo marcado `mucho` solo se oye si el jugador pide mucho detalle.
- `mostrar(texto)`: solo braille e historial, para cuando el texto ya suena grabado.
- `callar()`, `repetir()`, `repasar(paso)` (−1, +1, −999 primero, 999 último). Tras repasar, durante 20 segundos los mensajes nuevos no mueven la posición.
- `configurar(sapi, velocidad, tono, volumen)`, `motor()` (nombre de la salida en uso).
- `al_hablar(segundos)`: lo llama antes de cada mensaje con su duración estimada; la fachada lo engancha a `Mezclador.hablar` para el ducking.
- Un hilo trabajador vacía una cola; de varios mensajes interrumpibles seguidos solo se dice el último.
- `Voz(muda=True)`: no carga bibliotecas y deja lo dicho en `voz.dicho` (pruebas).

## Mezclador

- Buses: `maestro`, `interfaz`, `avisos`, `ambiente`, `musica`, `narracion`, `guia`.
- `sonar(sonido, bus, vol, pan, bucle, fundido, etiqueta)` devuelve un `Canal` con `parar(fundido)` y `fundir(objetivo, segundos)`.
- Ducking: mientras hay algo en el bus `narracion` o tras `hablar(segundos)`, `ambiente` y `musica` bajan a 0,35 con transición suave.
- El bus `guia` está protegido: sin ducking, sin robo de canal y fuera del límite de 32 canales.
- Limitador suave por encima de 0,8, opción mono, `vigilar()` reabre el dispositivo si se desconecta.
- `Mezclador(sin_dispositivo=True)` y `mezclar(n)` permiten probarlo sin tarjeta.

## Sonidos y packs

Grupos del catálogo: `guia` (orientación), `aviso`, `interfaz`, `ambiente_era` y `ambiente_lugar`.

Un pack es `data/sonidos/<pack>/` con un archivo por sonido del catálogo y un `pack.json`:

```json
{"nombre": "Grabado", "descripcion": "...", "autor": "...", "licencia": "CC0 1.0", "igualar": true, "volumenes": {"aviso_critico": 0.8}}
```

Reglas:

- **Todos los packs tienen exactamente los mismos archivos que el catálogo.** `herramientas/comprobar_packs.py` falla si falta o sobra alguno, o si un sonido está en dos formatos. Con `--completar <pack>` rellena lo que falte copiando el sintetizado y lo apunta en su `CREDITOS.txt`.
- Formatos admitidos: ogg, flac, wav, mp3. Se remuestrea a 44100 Hz al cargar. Mono para efectos; los ambientes pueden ser estéreo.
- Las ocho señales de orientación (`guia_*`, `nivel_subir`, `nivel_bajar`) suenan siempre con el sintetizado, aunque el pack traiga otras.
- Con `igualar`, cada grabación se lleva al nivel que tiene ese sonido en el sintético (`sintetico/_niveles.json`).
- Si falta un archivo al cargar, se usa el del sintético; si tampoco está en disco, se sintetiza en memoria.
- Licencias: solo CC0, dominio público o licencias que permitan redistribuir y modificar, apuntadas archivo a archivo en `CREDITOS.txt` (autor, fuente y licencia).

### Cómo montar un pack grabado

1. Crear `data/sonidos/grabado/` con su `pack.json`.
2. Guardar cada grabación con el nombre del sonido del catálogo (`exito.ogg`, `amb_oceano.ogg`...).
3. Duraciones orientativas: las de `catalogo_sonidos.SONIDOS[...].segundos`. Earcons de interfaz, menos de 0,3 s; avisos, de 0,3 a 2,5 s; ambientes, de 10 a 30 s.
4. **Deben ser bucles sin corte** todos los `amb_*` (12 de era y 7 de lugar). El resto son sonidos de una vez.
5. Ejecutar `python herramientas/comprobar_packs.py --completar grabado` para rellenar lo que no tenga grabación y comprobar el resultado.
6. Apuntar cada archivo descargado en `CREDITOS.txt`.

Para añadir un sonido nuevo al juego: ficha en `catalogo_sonidos._LISTA`, receta en `sintesis` con `@receta("nombre")`, subir `sintesis.VERSION_CACHE`, ejecutar `herramientas/generar_sonidos.py` y completar los demás packs.

## Música

- Momentos: `menu`, `era_cosmogenesis`, `era_evolucion`, `era_primitiva`, `era_antigua`, `era_industrial`, `era_contemporanea`, `era_orbital`, `era_interplanetaria`, `era_interestelar`, `era_galactica`, `era_intergalactica`, `era_trascendencia`, `crisis`, `guerra`, `paz`, `descubrimiento`, `victoria`, `derrota`, `transicion_era`, `tutorial`, `creditos`, `exploracion_espacial`, `diplomacia`, `calma`, `tension`.
- Carpeta por momento: `data/musica/<momento>/`. Cualquier ogg, flac, wav o mp3 que haya entra en la rotación.
- Las generadas se llaman `gen_<momento>_NN.ogg`; todo lo demás es música propia. El modo decide cuáles suenan.
- Cambio de momento con fundido cruzado de 2,5 s; dentro de un momento se cambia de pista cada dos vueltas, sin repetir la última.
- Carpeta vacía: se usa `calma`; si tampoco hay, se compone una pista en memoria.
- `herramientas/generar_musica.py [--forzar] [--pistas N]` escribe las generadas y `data/musica/LEEME.txt` (bilingüe).
- `adjuntos/prompts_musica.md` tiene tres prompts por momento para pedir música real a una IA.

Para añadir un momento nuevo: una entrada en `sintesis_musica.ESTILOS` y su apartado en los prompts.

## Narrador

- Motor: `ptts` (Phonon 40m multilingüe de Gradium, modelo `model.q8.gguf`, licencia CC BY-NC 4.0, ver `data/phonon/LICENCIA.txt`). Pide un procesador con AVX2, FMA y F16C.
- `data/phonon/`: `config.json`, `tokenizer.json`, `model.q8.gguf` (95 MB: fuera de git, se reparte como componente de voces), `voces/<idioma>/<voz>.safetensors`, `reparto_<idioma>.json`.
- Papeles: `narrador`, `cronista`, `cientifico`, `militar`, `diplomatico`, `tutorial`. El reparto asigna a cada papel un archivo de voz del idioma.
- Frases grabadas: `data/voces/<idioma>/<clave>.ogg`, generadas con `herramientas/generar_voces.py [idiomas] [--forzar] [--limpiar] [--solo ID]` a partir de la sección de contenido `narracion` (`id`, `texto`, `voz`). Es reanudable (`_marcas.json`). En idiomas distintos del español usa la traducción de `data/idiomas/<idioma>/textos`; si falta, avisa y no genera esa frase.
- Frases personalizadas (con huecos): se generan en un hilo con pila de 64 MB y cola con prioridad, se escriben de forma atómica en `data/cache/voces/<huella>.ogg` y, mientras no estén, las dice el lector.
- `disponible(idioma)`: comprueba archivos, reparto, procesador y lanza una prueba en otro proceso; recuerda el resultado en `data/cache/voces/motor_probado.json` hasta que cambie el motor o la versión.
- `Narrador.pronunciacion`, `probar_voz(papel, texto, al_terminar)`, `precalentar(frases)`, `detener()`, `limpiar_cache()`.

Para añadir un idioma con voz: `data/phonon/voces/<idioma>/` con las voces, `data/phonon/reparto_<idioma>.json` y ejecutar `generar_voces.py <idioma>`.

## Pruebas

`pruebas/test_audio.py`, `test_packs.py` y `test_narrador.py` se ejecutan sin tarjeta de sonido, sin lector y sin el motor de voz (motor simulado).

## Pendiente de comprobar con personas

- Si los earcons y los avisos se distinguen bien entre sí y no cansan.
- Si la mezcla de ambiente, música y voz resulta cómoda con NVDA y con JAWS.
- La calidad musical de las pistas generadas, que nadie ha escuchado todavía con oído crítico.
- La pronunciación de las voces generadas en cada frase.

## Hitos narrados

Las voces no solo presentan las eras: explican lo que pasa durante la partida. Las frases están en `data/contenido/base/narracion_hitos.json` (se genera con `herramientas/generar_narracion.py`; la fuente es el script) y cada una declara en su campo `hito` cuándo suena: al abrir una sección por primera vez, tras una orden, al aparecer un hecho en la cronología, al cumplirse unas condiciones, ante una crisis, una guerra, un tratado roto, una victoria... La lista completa de clases de hito está en el docstring de `omnigenesis/presentacion/hitos.py`, que es quien decide qué toca narrar.

- Voces: `narrador`, `cronista`, `cientifico`, `militar`, `diplomatico` y `tutorial` (reparto en `data/phonon/reparto_<idioma>.json`).
- Grupos: `tutorial` y `seccion` (opción `juego.tutorial`), `consejero` (opción `narracion.consejeros`), y `historia`, `crisis`, `victoria`, `escenario` y `saludo` (opción `narracion.hitos`). La opción `narracion.frecuencia` filtra por prioridad.
- Nunca suena más de una frase por turno o por orden; las demás esperan en una cola guardada en `partida.tutorial`. Lo ya narrado no se repite, ni tras cargar.
- Las frases que llegan junto al resumen del turno o al resultado de una orden van «en espera»: el juego dice quién quiere hablar y la voz suena al pulsar Intro, para no pisarse con el lector de pantalla.
- Las frases con huecos (`{jugador}`, `{pueblo}`, `{mundo}`) o marcas de género son personalizadas: `generar_voces.py` no las pregenera; el juego las genera en el equipo del jugador y las guarda en caché.
- Tras cambiar frases: `python herramientas/generar_narracion.py` y `python herramientas/generar_voces.py es --limpiar` (y lo mismo con `en` cuando estén traducidas).
- Un mod puede añadir sus propios hitos: basta con que sus entradas de `narracion` lleven el campo `hito`.
