# Rendimiento y ritmo de juego medidos

Todo lo que hay en este documento se ha **medido**; nada es una estimación. Las cifras se repiten con:

```
python herramientas/medir_rendimiento.py
python herramientas/partida_automatica.py 1000 <semilla> cosmogenesis --callada
```

Fecha de la medida: 29 de noviembre de 2026. Equipo: Intel64 Family 6 Model 151 (GenuineIntel), Windows 11, Python 3.15.0. Sin mods.

## Presupuestos

Objetivos fijados antes de medir, para saber cuándo hay que optimizar:

- Un turno, menos de 250 ms en cualquier perfil (la interfaz no debe notarse parada).
- Una orden, menos de 20 ms.
- Guardar o cargar, menos de 1 segundo.
- Un guardado, menos de 5 MB.
- Memoria del estado, menos de 200 MB.

Todos los perfiles medidos quedan dentro de esos presupuestos.

## Perfiles de referencia

El tiempo por turno incluye las decisiones del jugador automático (consultar edificios disponibles, destinos de misión, etc.), que en las eras espaciales pesan más que la propia simulación. La memoria es el pico de asignaciones de Python medido con `tracemalloc` en una segunda pasada, porque instrumentar frena la ejecución.

| Perfil | Turnos | Asentamientos | Facciones | Dominios | ms por turno | ms por orden | Memoria pico (MB) | Guardado (KB) | Guardar (ms) | Cargar (ms) | Errores |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Civilización inicial | 200 | 7 | 4 | 0 | 6,4 | 0,29 | 1,9 | 84 | 66 | 58 | 0 |
| Sistema solar con colonias | 150 | 10 | 4 | 0 | 86,1 | 0,18 | 3,7 | 140 | 67 | 46 | 0 |
| Imperio de cientos de sistemas (200 dominios) | 100 | 18 | 4 | 200 | 42,4 | 0,17 | 4,0 | 148 | 65 | 55 | 0 |
| Múltiples galaxias agregadas (40 galaxias, 400 dominios) | 100 | 18 | 4 | 400 | 44,8 | 0,18 | 4,4 | 152 | 69 | 58 | 0 |

- Carga del contenido de serie (todas las secciones): 13 ms.
- Los perfiles con dominios se montan añadiendo dominios agregados a un inicio galáctico: miden el coste de la agregación multiescala, no una partida que haya llegado ahí jugando.
- Una partida de 2.000 turnos seguidos desde la era primitiva (semilla 7): 67,4 s, 33,7 ms por turno de media, 0 errores, 10.304 hechos en la cronología, 358 avisos en la bandeja y 233 KB de guardado. Terminó en la era contemporánea. La cronología y la bandeja de avisos están acotadas, así que el guardado no crece sin límite.

## Ritmo de la campaña con el jugador automático

Turno en que el jugador automático entra en cada era, desde la cosmogénesis, en 1.000 turnos. El jugador automático da las mismas órdenes que tiene un jugador, pero juega peor que una persona atenta: estas cifras son un techo de lentitud, no el ritmo esperado.

| Semilla | Evolución | Primitiva | Antigua | Industrial | Contemporánea | Era al terminar |
|---|---|---|---|---|---|---|
| 7 | 27 | 227 | 295 | 462 | no llega | industrial |
| 31 | 27 | 232 | 303 | 450 | 685 | contemporánea |
| 44 | 18 | 373 | 479 | 657 | no llega | industrial |
| 11 | 15 | 239 | 407 | 503 | no llega | industrial |
| 23 | 26 | 237 | 300 | no llega | no llega | antigua |

Duración de cada era (turnos), con esas mismas partidas:

- Cosmogénesis: de 15 a 27.
- Evolución biológica: de 200 a 355.
- Sociedades primitivas: de 63 a 168.
- Civilizaciones antiguas: de 96 a 178 (una semilla no sale de ella en 700 turnos: un solo asentamiento y vecinos que ocupan el resto del mundo).
- Industrialización: 235 en la única semilla que la completa en 1.000 turnos.

## Lo que la campaña automática no alcanza todavía

- **Era orbital y siguientes, jugando desde el principio.** Ninguna semilla llega a la era orbital en 1.000 turnos. El motivo medido: en la era industrial y la contemporánea el jugador automático tarda cientos de turnos en dominar la mitad de las tecnologías de la era y en montar las cadenas de metal, energía y electrónica; en la era orbital, la capacidad de astillero que dan las plataformas de lanzamiento hace que una estación tarde muchos turnos en montarse.
- **Transiciones de las eras espaciales.** Los inicios avanzados (orbital, interplanetaria, interestelar y galáctica) arrancan, se juegan sin errores y lanzan misiones de abastecimiento, pero en 200 turnos el jugador automático no completa las condiciones de la era siguiente (estación habitada en órbita, colonias autónomas, megaestructura). Esas condiciones no se han visto cumplirse en una partida jugada; solo están comprobadas por pruebas de cada sistema.
- **Poblaciones en inicios avanzados.** Tras unos 100 turnos, la población de los inicios contemporáneo y posteriores baja entre un tercio y la mitad antes de estabilizarse: la dotación automática de edificios no cubre todas las cadenas de consumo de esas eras.

Estas tres cosas son el siguiente trabajo de equilibrio; no son fallos de programa (no hay excepciones, cifras negativas ni estados incoherentes en ninguna de las partidas medidas).

## Medición tras la tercera ronda de equilibrio

La tabla de perfiles de arriba es la medida con `herramientas/medir_rendimiento.py` después de la tercera ronda (planificación de obras, IA dirigida a las condiciones de era, exploración y colonización interestelar del jugador automático). Otras cifras medidas en esa ronda con `herramientas/partida_automatica.py`:

- Campaña completa desde la cosmogénesis, 2.200 turnos, semilla 7 (llega a la era galáctica): 92,6 s, 42,1 ms por turno de media, 0 avisos de error.
- Campaña completa, 2.400 turnos, semilla 31 (llega a la era interestelar): 124,2 s, 51,7 ms por turno, 0 avisos de error.
- Inicio interestelar hasta la era intergaláctica, 400 turnos: entre 77 y 112 ms por turno según la semilla.
- Inicio intergaláctico, 350 turnos (hasta la trascendencia y más de 230 turnos en ella): entre 29 y 41 ms por turno.

El ritmo por eras de esa ronda está en `EQUILIBRIO.md`; la tabla de «Ritmo de la campaña» de este documento es de la primera ronda y queda como referencia histórica.

## Medición tras la cuarta ronda de equilibrio

Desde esta ronda las civilizaciones de la IA se gobiernan con el mismo piloto que el jugador automático (`nucleo/piloto.py`), así que cada rival cuesta por turno lo mismo que el jugador. `herramientas/medir_rendimiento.py`, medido mientras corría a la vez otra batería de pruebas (las cifras de tiempo están infladas por eso; memoria y guardados no):

| Perfil | Turnos | Asentamientos | Facciones | Dominios | ms por turno | ms por orden | Memoria pico (MB) | Guardado (KB) | Guardar (ms) | Cargar (ms) | Errores |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Civilización inicial | 200 | 6 | 4 | 0 | 8,9 | 0,48 | 2,3 | 92 | 76 | 70 | 0 |
| Sistema solar con colonias | 150 | 10 | 4 | 0 | 246,8 | 0,34 | 4,1 | 160 | 145 | 112 | 0 |
| Imperio de cientos de sistemas (200 dominios) | 100 | 54 | 4 | 200 | 186,6 | 0,35 | 5,9 | 252 | 262 | 166 | 0 |
| Múltiples galaxias agregadas (40 galaxias, 400 dominios) | 100 | 54 | 4 | 400 | 189,2 | 0,36 | 6,0 | 256 | 197 | 182 | 0 |

Partidas sueltas, sin nada más en marcha:

- Campaña completa desde la cosmogénesis, 2.500 turnos, semilla 44 (un rival; llega a la era interestelar): 79 s, 31,7 ms por turno, 0 avisos de error.
- Inicio contemporáneo, 500 turnos, tres rivales: 109 ms por turno (semilla 7), 206 ms (semilla 31) y 92 ms (semilla 44).
- Las cinco campañas de 2.500 turnos de `EQUILIBRIO.md`, lanzadas a la vez en el mismo equipo: de 96 a 158 ms por turno con tres rivales.

El piloto de los rivales es ahora la mayor parte del turno en las eras espaciales. Queda pendiente abaratarlo (repartir sus pasos entre turnos o guardar en caché los edificios disponibles de cada asentamiento).

La cronología ya no crece sin límite con las escaseces largas: se anota una vez por episodio (antes, una vez por turno y asentamiento, como hecho importante que nunca se recortaba; una partida de 2.000 turnos acumulaba 58.700 hechos).

## Medición tras la quinta ronda de equilibrio

La campaña automática completa ya las doce eras en una sola partida (ver `EQUILIBRIO.md`, «Quinta ronda»); lo que dice más arriba el apartado «Lo que la campaña automática no alcanza todavía» queda superado.

Coste por turno de una misma partida (semilla 202, tres rivales pilotados, jugador automático), medido en tramos de 50 turnos desde puntos de control y sin más carga en la máquina que una batería de pruebas:

| Era | ms por turno |
|---|---|
| Antigua | 8 |
| Contemporánea | 18 |
| Interestelar | 114 |
| Intergaláctica | 191 |
| Trascendencia (turno 1.450) | 258 |

- Media de las diez partidas completas de la ronda, lanzadas a la vez: de 265 a 391 ms por turno (de 1.300 a 2.500 turnos por partida, entre 7 y 13 minutos cada una).
- Abaratado en esta ronda: la posición de cada sistema estelar se recuerda (`universo._posicion`, antes se recalculaba 140.000 veces en 25 turnos); la IA busca destinos de colonización uno de cada cuatro turnos; y el piloto consulta una sola vez por pasada los edificios disponibles de cada asentamiento. En un perfil de 25 turnos de era de trascendencia, de 42,7 a 30,4 segundos (con el perfilador, que multiplica el tiempo real).
- Lo más caro que queda: `infraestructura.edificios_disponibles` (una consulta por asentamiento y facción pilotada en cada turno) y la economía de los asentamientos. No se ha reducido la frecuencia con que la IA pilota a los rivales.

## Sexta ronda (0.1.1): turnos tardíos

Medido el 30 de noviembre de 2026 con `python herramientas/perfil_tardio.py medir build/perfil 40`: la misma partida guardada al entrar en la trascendencia (tres rivales), 40 turnos más, en este equipo y sin otra carga.

| Código | ms por turno | Motor | Jugador automático |
|---|---|---|---|
| 0.1.0 (commit `ed8ee0a`) | 279 | 255 | 24 |
| 0.1.1 sin publicar | 144 y 139 (dos pasadas) | 130 y 126 | 14 y 13 |

- La mitad del tiempo por turno. Las dos pasadas del código nuevo dan la misma huella final, así que sigue siendo determinista.
- Las huellas de 0.1.0 y 0.1.1 difieren: además de las optimizaciones que conservan resultados, cambian el contenido (edificios y rutas de era nuevas) y la IA rival grande, que ahora atiende sus ciudades menores por tandas.
- Advertencia: la medida de 0.1.0 carga con su propio código y contenido una partida creada con el contenido nuevo; es orientativa, no una comparación exacta.
