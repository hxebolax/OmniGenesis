# Registro de decisiones de arquitectura (ADR)

Cada decisión dice el contexto, lo decidido y sus consecuencias. Las decisiones son reversibles salvo que se indique.

## ADR-001. Python 3.15

- **Contexto.** El usuario pide Python 3.15 si todas las bibliotecas lo soportan.
- **Decisión.** Python 3.15. Se comprobó instalando e importando en un entorno virtual limpio: wxPython 4.3.2, numpy 2.5.5, sounddevice 0.5.6, soundfile 0.14.0, accessible-output2 0.17, ptts 0.8.0, cx_Freeze 8.7.4, pytest 9.2.0 y ruff.
- **Consecuencias.** `requires-python >= 3.13` en `pyproject.toml` para no cerrar la puerta a quien compile con una versión algo anterior; el desarrollo y la compilación oficial son con 3.15.

## ADR-002. Dos interfaces sobre una capa de presentación común

- **Contexto.** La especificación (apartado 8) exige accesibilidad nativa; el género es estrategia y gestión por turnos. La primera decisión fue una única interfaz wxPython. El autor pidió después la estética de audiojuego de Puerto Bravo (pygame, todo hablado) y, por último, las dos a elegir.
- **Decisión.** Las pantallas se describen una sola vez en `omnigenesis/presentacion` (modelo neutro: vistas, secciones, acciones, formularios, mensajes, narraciones). Dos intérpretes las muestran: `omnigenesis/juego` (pygame, interfaz hablada: menús por voz, sonidos y música) y `omnigenesis/wx` (controles nativos que el lector de pantalla lee por sí mismo). El jugador elige en Opciones o con `--hablada` / `--nativa`. El editor de mods es siempre wxPython.
- **Consecuencias.** Ninguna función existe en una interfaz y no en la otra, y las pruebas de la capa común valen para las dos. La nativa da braille y funciona con NVDA, JAWS y Narrador sin voz propia; la hablada no depende de un lector. A cambio, toda pantalla nueva debe expresarse en el modelo neutro: no se admite código de pantalla propio de un intérprete.

## ADR-003. Juego por turnos con avance automático opcional

- **Contexto.** La especificación permite turnos o tiempo continuo. Con lector de pantalla, el tiempo real obliga a leer deprisa.
- **Decisión.** Turnos. Cada turno dura un número de años que depende de la era (de veinte millones de años a un año). Se puede avanzar un turno, varios, o dejar el avance automático a una velocidad configurable; se detiene solo ante avisos de la prioridad elegida o ante una decisión.
- **Consecuencias.** Sin límites de tiempo. El calendario usa enteros de Python: no hay desbordamiento posible.

## ADR-004. Un solo motor para todas las eras

- **Contexto.** La especificación prohíbe doce minijuegos inconexos.
- **Decisión.** Hay dos fases: biológica (eras 1 y 2: linajes en hábitats) y social (eras 3 a 12: facciones, asentamientos, economía). La transición convierte los hábitats en regiones, el linaje en la especie de la facción y la población en clanes, sin duplicar nada. Dentro de la fase social, todas las eras usan los mismos sistemas; lo que cambia es el contenido (edificios, tecnologías, leyes) y la escala (agregación en dominios).
- **Consecuencias.** La historia, las especies y los recursos sobreviven a cada transición. Las transiciones se declaran en datos como condiciones materiales, sociales y tecnológicas, con rutas alternativas y condiciones de retroceso.

## ADR-005. Estado en clases de datos y guardado en SQLite

- **Decisión.** Todo el estado es un árbol de `dataclass` (`nucleo/estado.py`) que se serializa a JSON canónico, se protege y se guarda en un archivo SQLite por ranura, con metadatos consultables sin abrir el estado, suma de comprobación, escritura atómica y copias de seguridad rotatorias.
- **Consecuencias.** Guardar y cargar es exacto y comparable (huella del estado). Las migraciones se hacen sobre el diccionario antes de reconstruir las clases. Para universos enormes no hace falta más: el universo no se guarda, se regenera de la semilla; solo se guardan los cambios.

## ADR-006. Azar reproducible, partidas siempre distintas

- **Decisión.** Cada partida nueva recibe una semilla aleatoria (se puede escribir una a mano). Toda la simulación saca el azar de una corriente guardada con la partida, y el universo se genera sin estado a partir de la semilla y del identificador de cada objeto.
- **Consecuencias.** Ninguna partida es igual a otra; la misma semilla con las mismas órdenes da el mismo resultado, lo que permite pruebas de determinismo y reproducir fallos.

## ADR-007. Mods declarativos, sin código

- **Decisión.** Un mod es una carpeta con datos JSON validados por esquema. No se ejecuta código de terceros. Dependencias, conflictos y orden de carga se declaran en `mod.json`. Un mod con errores se rechaza entero con su diagnóstico.
- **Consecuencias.** No hace falta aislamiento porque no hay nada que aislar. Si algún día se permite scripting, requerirá un ADR propio con modelo de confianza real.

## ADR-008. Datos protegidos en el juego compilado

- **Contexto.** El usuario quiere que contenido, opciones y partidas no se editen a mano, como en su juego anterior.
- **Decisión.** En el juego compilado los JSON van en formato `.omd` (comprimidos, combinados con un flujo de clave y firmados con HMAC). El editor los lee y escribe. Las partidas guardan su estado con la misma protección.
- **Consecuencias.** Protege de la edición casual y detecta corrupción. No es un secreto criptográfico (la clave va en el programa); la autenticidad de las descargas se garantiza aparte con firmas Ed25519.

## ADR-009. Audio propio con numpy y sounddevice; voces con Phonon (ptts)

- **Decisión.** Mezclador propio sobre `sounddevice`, sonidos y música de serie sintetizados con semilla, packs intercambiables con exactamente los mismos archivos, narración con voces neuronales locales (ptts) en español e inglés y respaldo al lector de pantalla.
- **Consecuencias.** El juego funciona sin conexión y nunca se queda sin un sonido. El modelo de voz tiene licencia CC BY-NC 4.0 y se distribuye como componente.

## ADR-010. Actualizaciones y componentes firmados desde GitHub

- **Decisión.** El juego consulta la última versión publicada en GitHub, verifica la firma Ed25519 del manifiesto antes de leerlo, comprueba tamaño y SHA-256 de lo descargado y conserva todo lo del jugador. Idiomas, voces, documentación, packs de sonido, música y mods se publican como componentes independientes.
- **Consecuencias.** Nada se descarga ni instala sin que el jugador lo pida o lo haya autorizado en las opciones. El juego es totalmente jugable sin conexión.
