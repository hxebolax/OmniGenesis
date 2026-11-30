# Verificación: la partida larga

Informe único de la verificación por partidas largas jugadas **por las pantallas** (no llamando al motor), a tiempo acelerado. Reúne tres rondas:

1. Frente hablado (pygame, contenido base): anexo [VERIFICACION_hablada.md](VERIFICACION_hablada.md).
2. Frente nativo (wxPython, con Horizontes y los mods de ejemplo): anexo [VERIFICACION_nativa.md](VERIFICACION_nativa.md).
3. **Partidas finales**, descritas aquí: tres campañas completas, de la cosmogénesis a la trascendencia y al camino de ascensión, cada una en una sola partida.

Quién decide en las tres: el piloto del núcleo (`omnigenesis/nucleo/piloto.py`). Cada orden se intenta dar por su pantalla; cuando ya se ha dado muchas veces por pantalla se muestrea (el resto va directa al motor y se cuenta aparte).

## Qué no demuestra

- **Nada se ha oído ni visto.** Todo corre sin tarjeta de sonido, sin ventana visible y sin lector de pantalla. No hay comprobación de cómo suenan los sonidos, la música ni las voces, ni de lo que anuncia NVDA, JAWS o Narrador. Queda para la prueba manual (`PROTOCOLO_ACCESIBILIDAD.md`).
- **El jugador es un robot.** Que el piloto llegue al final demuestra que el camino existe con las órdenes que tiene un jugador; no mide si es divertido ni si está bien explicado.
- **El juego compilado** solo ha pasado una prueba de humo (arranca en las dos interfaces y el editor). Estas partidas se jugaron desde el código fuente.

## Partidas finales

### Resultado

| Partida | Interfaz y contenido | Semilla | Cómo terminó |
|---|---|---|---|
| Pacífica | Hablada, base | 939883720 | Las 12 eras; victorias científica, cultural, económica y de supervivencia; ascensión «Continuidad biológica» **elegida por su pantalla** en el turno 2.600. Jugada en tres tramos (ver más abajo). |
| Con guerras | Hablada, base | 1721452066 (al azar) | Las 12 eras con cinco guerras libradas en la propia campaña; mismas cuatro victorias; ascensión en el turno 2.011 (orden dada directa al motor, no por pantalla). De un tirón, 2.051 turnos. |
| Horizontes | Nativa, Horizontes + mods de ejemplo | 7 | Las 12 eras; 8 victorias (3 del juego base, 4 de Horizontes y supervivencia); ascensión elegida por la interfaz; 0 problemas. De un tirón, 2.300 turnos. |

Ninguna victoria cierra la partida: el juego lo anuncia y se sigue jugando. Tras elegir ascensión se jugaron 40 turnos más en las dos habladas sin incidencias; la nativa siguió hasta el turno 2.300.

### Turno de entrada en cada era

| Era | Pacífica | Con guerras | Horizontes |
|---|---|---|---|
| Evolución | 24 | 24 | 27 |
| Primitiva | 226 | 246 | 235 |
| Antigua | 306 | 316 | 328 |
| Industrial | 402 | 413 | 410 |
| Contemporánea | 593 | 610 | 564 |
| Orbital | 657 | 681 | 701 |
| Interplanetaria | 718 | 792 | 775 |
| Interestelar | 871 | 987 | 926 |
| Galáctica | 1.840 | 1.127 | 1.234 |
| Intergaláctica | 1.925 | 1.249 | 1.444 |
| Trascendencia | 2.031 | 1.828 | 1.968 |
| Ascensión elegida | 2.600 | 2.011 | entre 1.968 y 2.300 |

### La partida pacífica, con franqueza

No salió de un tirón. Se atascó dos veces y cada atasco era un fallo real, que se corrigió; después se siguió **la misma partida** cargando su autoguardado por la pantalla de partidas:

- **Turnos 871 a 1.750, parada en la era interestelar.** El mundo natal no tiene uranio. El astillero tenía un pedido parado por «Uranio 2», no existía forma de cancelarlo y no había otra fuente de uranio. Además faltaba combustible para la expedición colonizadora y el piloto no levantaba quien lo fabricara. Corregido (ver «Fallos corregidos») y continuada desde el turno 1.750: galáctica en el 1.840.
- **Turnos 2.031 a 2.550, en trascendencia sin poder elegir camino.** Las técnicas de ascensión estaban en prototipo y pedían una capacidad industrial de 2.000; la capital tenía cientos de fábricas, pero las paradas «por falta de demanda» (almacenes llenos) contaban como cero. Corregido y continuada desde el 2.550: ascensión en el 2.600.

Con las correcciones, tres campañas de control solo con el piloto (sin pantallas) para esa misma semilla y otras dos:

| Semilla | Interestelar | Galáctica | Intergaláctica | Trascendencia |
|---|---|---|---|---|
| 7 | 750 | 981 | 1.155 | 1.358 |
| 31 | 816 | 978 | 1.055 | 1.686 |
| 939883720 | 1.396 | 1.563 | 1.645 | 1.758 |
| 23 | 765 | 1.048 | 1.191 | 1.598 |
| 7 con Horizontes | 896 | 1.098 | 1.157 | 1.350 |

(Medidas antes del último retoque del piloto, el reparto de la industria entre tres ciudades; las repetidas después están al final, en «Pruebas».) La semilla 939883720 sigue siendo lenta en la era interplanetaria (del turno 667 al 1.396): es la del mundo sin uranio.

### La partida con guerras

Cinco guerras declaradas por el jugador, una por era desde la antigua, libradas en la campaña (no en una rama): declarar, reclutar, fortificar, atacar dirigiendo la batalla ronda a ronda (cargar, seguir, resistir, retirarse), proponer paz y, si no la aceptan, rendirse.

- Declaraciones de guerra por pantalla: 16. Rondas de batalla decididas por pantalla: 9. Propuestas de paz: 7 aceptadas y 4 rechazadas. Rendiciones: 2.
- **Se perdieron y se ganaron asentamientos de verdad.** En la guerra de la era industrial el jugador perdió sus cinco asentamientos (ocupados), llegó la derrota y eligió por pantalla continuar con un pueblo heredero (`continuar_como`, 3 veces en la partida). En la de la era contemporánea pasó de 1 a 6 asentamientos; en la interplanetaria, la última, quedó con 7.
- **La IA no declaró ninguna guerra.** Todas las inició el jugador. Sigue pendiente (ya constaba en `EQUILIBRIO.md`).
- El robot hace mal la guerra (ataca con lo puesto y a menudo no puede reclutar por falta de materiales): por eso pierde tanto. Sirve para comprobar que perder es coherente, no como medida del equilibrio militar.
- Hallazgo: tras la derrota, el primer heredero ofrecido podía ser el propio enemigo que acababa de conquistarte (comparte especie). Ahora se ofrecen primero los pueblos que no están en guerra contigo.

### «Avanzar 50», con el nivel de serie

Tres peticiones seguidas de «avanzar 50» por su pantalla (F9, otra cantidad) al entrar en cada era de la partida pacífica; turnos que recorrió cada una antes de detenerse:

| Era | 1.ª | 2.ª | 3.ª |
|---|---|---|---|
| Cosmogénesis | 50 | 50 | 50 |
| Evolución | 37 | 25 | 50 |
| Primitiva | 50 | 19 | 50 |
| Antigua | 12 | 23 | 34 |
| Industrial | 37 | 23 | 27 |
| Contemporánea | 38 | 8 | 43 |
| Orbital | 48 | 50 | 3 |
| Interplanetaria | 24 | 1 | 50 |
| Interestelar | 22 y 15 | 16 y 1 | 19 y 35 |
| Galáctica | 7 | 42 | 43 |
| Intergaláctica | 50 | 17 | 33 |
| Trascendencia | 50 | 20 | 20 |

Completa los 50 en 10 de 39 intentos; la media es de unos 30 turnos por petición. Ya no se queda en uno o dos como antes, pero sigue deteniéndose a menudo: lo que lo corta son crisis y decisiones nuevas. Además, el avance de varios turnos se usó 23 veces y el automático (F10) 13 durante las campañas habladas.

### Cobertura de las partidas finales

| Qué | Habladas (dos partidas) | Nativa |
|---|---|---|
| Turnos jugados | 2.641 + 2.051 | 2.300 |
| Órdenes del motor (106) dadas por pantalla | 102 | 91 |
| Aceptadas al menos una vez por pantalla | 98 | 82 |
| Secciones abiertas | 43 | 43 |
| Acciones de vista ejecutadas | 193 de 198 | 176 de 204 |
| Órdenes dadas por pantalla / directas | 5.566 de 33.278 del piloto | 5.026 / 16.479 |
| Frases o textos revisados | 1.391.220 | 221.684 |
| Barridos de todas las pantallas | 39 (12 cambios a inglés) | cada era |
| Cargas comparadas con lo guardado | 39 idénticas de 39 comparadas (58 cargas en total; las de episodios y medidas no se comparan) | idénticas |
| Revisiones de teclado (`revisar_teclado`) | no aplica | 831 |
| Frases de narración por hitos oídas | 178 distintas | 43 de 82 del mod |
| Problemas de texto o excepciones al final | 0 | 0 |

Juntando las tres partidas, **102 de las 106 órdenes** fueron aceptadas por su pantalla en partida real. Las cuatro restantes (`continuar_con_descendiente`, `enviar_expedicion_intergalactica`, `limpiar_orbita`, `ordenar_dominio`) y las que aquí solo aceptó una de las interfaces están cubiertas por escenarios dirigidos en `pruebas/test_verificacion_ordenes.py`, que dan la orden por la acción de su vista y comprueban el efecto:

- `planificar_mision`, `lanzar_mision` y `reforzar_colonia` (carguero propio hacia un asentamiento propio).
- `fundar_colonia` (colonizadora, destino de la lista del formulario).
- `limpiar_orbita` y `recuperar_restos`.
- `enviar_expedicion_intergalactica`.
- Las seis de la ronda anterior: dominios, independencia, ascensión, crisis y descendiente.

Esos escenarios preparan el estado a mano (naves creadas, técnicas dadas): prueban la pantalla y el motor, no que una partida normal llegue hasta ahí. `fundar_colonia` en la interfaz hablada nunca se aceptó en campaña porque el piloto reparte la carga en varios recursos y el formulario admite uno; en la nativa sí (4 veces).

Horizontes en la partida nativa: 523 de 828 elementos usados en partida (63 %): tecnologías 124 de 126, leyes 43 de 43, crisis 31 de 31, eventos 84 de 155, edificios 66 de 102, megaestructuras 16 de 22, unidades 12 de 30. Los escenarios y especies del mod no cuentan aquí (se ejercitaron en la ronda anterior, anexo nativo).

## Fallos corregidos en las partidas finales

De lógica (afectan a cualquier jugador):

1. **Capacidad industrial.** Una fábrica parada por tener los almacenes llenos contaba como cero, así que una civilización con cientos de fábricas no podía industrializar las últimas técnicas ni elegir ascensión. Ahora cuenta como capacidad (`tecnologia.capacidad_industrial`).
2. **Astillero bloqueado para siempre.** Un pedido parado por un material que ya no se consigue no se podía cancelar. Ahora retirar un diseño cancela sus pedidos sin empezar, y el mensaje lo dice.
3. **Mundos sin uranio.** No había forma de conseguirlo sin yacimiento. Edificio nuevo «Extractor de uranio del agua» (contemporánea, rinde poco, gasta agua y energía).
4. **Expedición intergaláctica.** El formulario ofrecía las seis galaxias más cercanas aunque ninguna estuviera catalogada, y el motor las rechazaba siempre. Ahora solo ofrece las catalogadas y, si no hay, lo explica.
5. **Herederos tras la derrota.** Se ofrecen primero los pueblos que no están en guerra con el caído.

Del piloto (lo usan el jugador automático y la IA rival):

6. Si falta combustible o víveres para una expedición colonizadora, encarga quien los fabrique con lo que hay.
7. Si el astillero lleva parado mucho tiempo por un material, busca quien lo produzca y, si no, retira ese diseño.
8. Aprovecha una nave libre de un diseño anterior antes de construir otra, y prefiere diseños cuyos materiales se pueden producir en la base.
9. Amplía la industria en las tres ciudades mayores, no solo en la capital.

De textos:

10. «Electrónica 15.0» o «Materia exótica 50000» dentro de una frase quedaban en español con el juego en inglés; ahora se traducen y se formatean («Electronics 15», «Exotic matter 50,000»).
11. La clave `construir_prototipo` no tenía nombre legible.

Regresiones nuevas: `pruebas/test_verificacion_final.py` (5) y cuatro escenarios en `pruebas/test_verificacion_ordenes.py`. Traducción al inglés: 8.024 de 8.024.

## Herramientas

- `herramientas/partida_verificacion.py` (hablada). Opciones nuevas: `--hasta-ascension`, `--medir-avance`, `--guerras-reales`, `--dificultad`, `--continuar`.
- `herramientas/partida_verificacion_wx.py` (nativa).

Para repetir las tres:

```
python herramientas/partida_verificacion.py campana --turnos 2600 --semilla 939883720 --barrido-cada 250 --segundos-barrido 60 --episodios --hasta-ascension --medir-avance --victorias cientifica,cultural,diplomatica,economica,ecologica,militar,supervivencia
python herramientas/partida_verificacion.py campana --turnos 2800 --semilla 1721452066 --barrido-cada 400 --segundos-barrido 45 --episodios --guerras-reales --guerra --hasta-ascension --sin-menu --victorias cientifica,cultural,diplomatica,economica,ecologica,militar,supervivencia
python herramientas/partida_verificacion_wx.py principal --turnos 2300 --semilla 7 --muestreo 10 --siempre 25
```

Cada una tarda entre 45 y 75 minutos. Las campañas son sensibles a cualquier cambio del núcleo: con el código actual los turnos de cada era no saldrán idénticos a los de la tabla.

## Cierre de pendientes

Después de las partidas finales se cerraron los pendientes que dejaban. Todo lo de este apartado está ejecutado.

### La partida pacífica, de un tirón

`python herramientas/partida_verificacion.py campana --turnos 3000 --semilla 939883720 --barrido-cada 200 --segundos-barrido 60 --episodios --hasta-ascension --victorias cientifica,cultural,diplomatica,economica,ecologica,militar,supervivencia`

Una sola ejecución, sin cargar ni continuar: 2.141 turnos en 134 minutos, 868.945 teclas, 0 problemas.

| Era | Turno de entrada |
|---|---|
| Evolución | 24 |
| Primitiva | 228 |
| Antigua | 299 |
| Industrial | 396 |
| Contemporánea | 551 |
| Orbital | 741 |
| Interplanetaria | 806 |
| Interestelar | 847 |
| Galáctica | 1.114 |
| Intergaláctica | 1.218 |
| Trascendencia | 1.445 |

- Ascensión elegida por su pantalla («Continuidad biológica»). Victorias: económica (967), cultural (1.081), científica (1.120) y supervivencia (1.445).
- Al final: 22 asentamientos, 12,9 millones de habitantes, 6 megaproyectos; los tres rivales, también en la trascendencia.
- La era interplanetaria, que en la pasada anterior duró 703 turnos en esta semilla, dura ahora 41. No era un bloqueo propio de esa era: lo destrabaron las correcciones de las partidas finales (capacidad industrial, astillero y carga de las colonizaciones).
- `fundar_colonia` se aceptó por su pantalla 6 veces y `reforzar_colonia` 10, con la carga recomendada de varios recursos.
- Órdenes del motor sin dar por pantalla en esta partida: 4 de 106, las cuatro cubiertas por escenario dirigido.

### Guerras de las demás civilizaciones

Las civilizaciones belicosas declaran guerras con motivo (vecino débil, tierra disputada, promesa rota, rivalidad). Antes concentran tropas durante doce turnos y el jugador recibe un aviso; si el vecino se arma, desisten. Quien empieza la guerra toma como mucho un tercio del vecino, deja de avanzar y ofrece la paz quedándose lo tomado. La opción de partida «Mundo en paz» lo desactiva.

Medido con `partida_automatica.py 2600 <semilla> --guerra --rivales` desde la cosmogénesis:

| Semilla | Guerras | Terminadas | Trascendencia del jugador |
|---|---|---|---|
| 7 | 21 | 21 | turno 1.348 |
| 11 | 35 | 35 | turno 1.241 |
| 31 | 14 | 14 | turno 1.870 |

- Control en mundo en paz (semilla 7, 2.200 turnos): 0 guerras, trascendencia en el turno 1.718.
- Hay guerras entre civilizaciones de la IA y contra el jugador; las vistas en detalle acaban en paz negociada, con cesión de lo ocupado.
- Primera versión, descartada: sin aviso ni límite, un vecino conquistaba al jugador entero en el turno 6.
- Sin medir: cuántas de esas guerras fueron contra el jugador en las campañas completas, y el efecto de la dificultad.

### Cierre de victoria y de ascensión

Cada victoria y la elección de camino abren un menú con la crónica resumida (eras con su turno, logros, momentos mayores), «Seguir jugando» y «Guardar y volver al menú principal», con una frase narrada propia en español y en inglés. Probado por la capa común para los seis caminos de ascensión (`pruebas/test_cierre.py`); no se ha recorrido en una partida real por ninguna de las dos interfaces.

### Otros

- Los seis caminos de ascensión se eligen por su pantalla en escenario dirigido, y cada perfil de civilización tiende a uno distinto.
- Ruff queda limpio en todo el proyecto.

## Pendiente

- **Ritmo irregular entre eras** según la semilla; en la partida de un tirón la interestelar dura 267 turnos y la contemporánea 190.
- **«Avanzar 50»** se completa en uno de cada cuatro intentos.
- **Sin alternativa al yacimiento:** gas, petróleo crudo y tierras raras siguen teniendo solo la veta pobre.
- **Ascensión en campaña:** solo se ha visto elegir «Continuidad biológica»; los demás caminos, por escenario dirigido.
- **Epílogo:** probado por la capa común, no en partida real.
- **Guerras de la IA:** sin coaliciones ni asedios largos, y sin recorrer por las pantallas una guerra empezada por la IA.
- **Rendimiento:** de 190 a 240 ms por turno de media en las campañas completas con guerras.
- Lo que solo puede comprobar una persona: sonido, música, voces y lector de pantalla.

## Pruebas

Última pasada, con todas las correcciones puestas:

- `pytest pruebas -q -m "not lenta"`: pasa entera, sin fallos.
- `pytest pruebas -q -m lenta` (16 pruebas, entre ellas la campaña entera con victoria, los 1.500 turnos parado y la guerra de la IA que acaba en paz): pasan las 16.
- Ruff: limpio en todo el proyecto.

Campañas de control solo con el piloto, repetidas tras el último retoque (reparto de la industria):

| Semilla | Interestelar | Galáctica | Intergaláctica | Trascendencia |
|---|---|---|---|---|
| 7 | 873 | 990 | 1.114 | 1.309 |
| 31 | 816 | 978 | 1.055 | 1.700 |
| 939883720 | 1.370 | 1.456 | 1.537 | 1.772 |
| 44 con Horizontes | 897 | 1.106 | 1.157 | 1.403 |

No se midió si en estas campañas de control el piloto llega a elegir ascensión; en las tres partidas por pantallas sí se eligió.
