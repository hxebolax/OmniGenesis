# Equilibrio: ritmo de las eras medido con el jugador automático

Este documento recoge lo que **se ha visto ocurrir** en partidas ejecutadas con `herramientas/partida_automatica.py`. Lo que no se ha visto se dice expresamente. Las cifras son turnos de entrada en cada era.

## Cómo reproducirlo

```
.venv\Scripts\python.exe herramientas\partida_automatica.py <turnos> <semilla> [era_inicio] [--callada] [--diag] [--cada=N] [--guerra]
```

- `--callada`: solo una línea al cambiar de era y el resumen final.
- `--diag`: añade el diagnóstico de por qué no se pasa de era (condiciones que faltan con su cifra actual y objetivo, tecnologías que esperan prototipo o industria, edificios parados con su causa, obras paradas, carencias, misiones, diseños y megaproyectos).
- `--guerra`: el jugador automático no pide la paz cada cinco turnos.

Ejemplos usados para las tablas:

```
.venv\Scripts\python.exe herramientas\partida_automatica.py 1300 7 --callada
.venv\Scripts\python.exe herramientas\partida_automatica.py 500 31 contemporanea --callada --diag
```

## Campaña completa desde la cosmogénesis

Partidas pacíficas, tres rivales, 1.300 turnos (con las condiciones de era actuales).

| Semilla | Evolución | Primitiva | Antigua | Industrial | Contemporánea | Orbital | Interplanetaria | Interestelar |
|---|---|---|---|---|---|---|---|---|
| 7 | 27 | 227 | 293 | 447 | 672 | 745 | 866 | 946 |
| 31 | 27 | 232 | 298 | 420 | 547 | 729 | 763 | no llega en 1.300 |
| 11 | 15 | 239 | 351 | 451 | 793 | no llega | no llega | no llega |

Antes del último ajuste de condiciones (colonias de 200 habitantes y autonomía 0,5) y con 1.500 turnos, la semilla 31 sí llegó a la era interestelar en el turno 1.047 y la 7 en el 1.178; la semilla 44 se quedó en la contemporánea (turno 771).

Duración por era en la semilla 7: biológica 227, primitiva 66, antigua 154, industrial 225, contemporánea 73, orbital 121, interplanetaria 80.

Lo que **no** se ha visto en ninguna campaña desde el principio: las eras galáctica, intergaláctica y de trascendencia.

## Inicios avanzados

| Inicio | Semilla | Transiciones vistas (turno) |
|---|---|---|
| Industrial | 7 | contemporánea 49 |
| Industrial | 31 | contemporánea 65 |
| Industrial | 44 | contemporánea 169 |
| Contemporánea | 7 | orbital 61, interplanetaria 78, interestelar 138 (con las condiciones anteriores); tras el ajuste: orbital 61, interplanetaria 78 en 300 turnos |
| Contemporánea | 31 | orbital 69, interplanetaria 86, interestelar 155 |
| Interestelar | 7 | ninguna en 300 turnos: se queda con un solo sistema habitado |

Transiciones que **no** se han visto cumplirse jugando: interestelar a galáctica, galáctica a intergaláctica e intergaláctica a trascendencia. El motivo en la única que se ha diagnosticado (interestelar a galáctica): el jugador automático no explora ni coloniza otros sistemas estelares, así que nunca pasa de un sistema habitado ni abre rutas interestelares.

## Cambios de reglas de esta ronda

Errores de lógica corregidos:

- **Las rutas no traían materia prima a un taller parado.** Un taller sin materia no consume, y la ruta solo miraba el consumo. Ahora cuenta lo que sus talleres gastarían (`logistica._demanda_talleres`). Prueba: `test_una_ruta_trae_materia_prima_a_un_taller_parado`.
- **Una red con un nudo central no repartía.** La falta de un pueblo no llegaba al que tenía de sobra si solo estaban unidos a través de la capital. Ahora cada ruta tiene en cuenta lo que piden los vecinos del destino (`logistica._falta_de_paso`), a un salto.
- **El astillero no era una demanda logística.** Lo que pide la nave en grada no se traía de otros asentamientos. Ahora cuenta como una obra más.
- **La plataforma de lanzamiento era de la era orbital y la era orbital exigía tenerla.** Bloqueo circular. La plataforma y el centro de control de misiones pasan a la era contemporánea.
- **Las estaciones no podían llevar habitantes.** Las plazas solo contaban módulos de pasajeros y de colonos; ahora cuentan los módulos de hábitat, y una misión de estación sin gente se rechaza al planificarla en vez de fracasar al llegar.
- **Una estación o colonia recién fundada no tenía energía**, así que su soporte vital no funcionaba ni un turno. Los módulos despliegan ahora una central autónoma.
- **Una estación no podía recibir rutas**: se le exigía un edificio de transporte orbital. Estaciones y colonias tienen un muelle propio pequeño.
- **Una nave más pesada que la capacidad de lanzamiento por turno era imposible de lanzar.** Ahora se monta en órbita en varios turnos (hasta `max_turnos_de_subida`).
- **La vivienda desaparecía sin electricidad** (un bloque sin luz alojaba a cero personas y el pueblo se vaciaba). Ahora conserva el 70 %.
- **Hambre que se retroalimenta**: los campos sin herramientas rendían la mitad, todos iban a los campos y nadie hacía herramientas. Quien fabrica lo que falta a los campos va ahora por delante.
- **Energía y soporte vital sin plantilla**: los paneles se quedaban sin sus dos trabajadores. Las centrales sin combustible y el soporte vital tienen prioridad de mano de obra.

Reglas nuevas:

- **Sin demanda**: una fábrica que transforma materias deja de gastarlas cuando el almacén guarda más de `turnos_de_sobrante` (25) turnos de todo lo que produce (causa `sin_demanda`).
- **Yacimientos vecinos**: minas y pozos pueden explotar una región vecina sin dueño ajeno, al 60 % (`rendimiento_region_vecina`). Lo renovable sigue siendo solo de la región propia.
- **Uranio como subproducto** de la mina de tierras raras, para que ningún mundo natal se quede sin vía a la energía nuclear.
- **Inicios avanzados**: los pueblos secundarios se sitúan sobre mineral, carbón y (desde la era contemporánea) petróleo, tierras raras y uranio; las centrales que queman algo arrancan con combustible para sesenta turnos.
- **Condiciones de era**: la estación orbital debe tener 25 habitantes y hacen falta cinco misiones de logística orbital; las colonias para la era interestelar deben tener 120 habitantes y autonomía 0,4.

## Observaciones pendientes de ajuste

- La investigación va muy por delante de la economía: el jugador automático domina todas las tecnologías de una era mucho antes de cumplir sus condiciones materiales. Nunca es el cuello de botella.
- La era industrial es la más irregular (de 127 a 342 turnos según la semilla).
- Las colonias fundadas por el jugador automático acaban perdiéndose a largo plazo en algunas semillas: no monta rutas interplanetarias de abastecimiento ni granjas suficientes.
- Las ciudades del jugador automático arrastran carencias crónicas de bienes y servicios.

## Tercera ronda: de la era interestelar a la trascendencia

Todo lo que sigue **se ha visto ocurrir** en partidas ejecutadas con el jugador automático; lo que no, se dice.

### Transiciones tardías desde inicios avanzados (turno de entrada)

Órdenes: `partida_automatica.py 400 <semilla> interestelar --callada`, `... 300 <semilla> galactica ...`, `... 350 <semilla> intergalactica ...`. Partidas pacíficas.

| Inicio | Semilla | Galáctica | Intergaláctica | Trascendencia |
|---|---|---|---|---|
| Interestelar | 7 | 59 | 101 | no en 600 turnos con las condiciones anteriores; sin repetir con las actuales |
| Interestelar | 31 | 67 | 122 | sin medir |
| Interestelar | 44 | 68 | no en 250 turnos (7 de 8 sistemas) | sin medir |
| Galáctica | 7 | — | 106 | sin medir |
| Galáctica | 31 | — | 114 | sin medir |
| Galáctica | 44 | — | 117 | sin medir |
| Intergaláctica | 44 | — | — | 101 |
| Intergaláctica | 31 | — | — | 117 |
| Intergaláctica | 7 | — | — | 104 |

- La entrada en la trascendencia de esas tres partidas fue por la ruta «Civilización de muchas galaxias»: una expedición intergaláctica real (arca diseñada con la plantilla nueva, construida en el astillero y enviada con `enviar_expedicion_intergalactica`) que fundó un dominio en otra galaxia. Después las partidas siguieron entre 230 y 250 turnos en la era de trascendencia sin avisos de error.
- La ruta de megaestructuras hacia la trascendencia (dos de escala galáctica) **no** se ha visto completar: en 300 turnos el jugador automático termina una.
- Física clásica sin viajes más rápidos que la luz, inicio interestelar: galáctica en el turno 59 e intergaláctica en el 97 (semilla 7) y 59 y 110 (semilla 31). Ciencia ficción con FTL, semilla 7: 90 y 179.

### Campaña completa desde la cosmogénesis

`partida_automatica.py 2200 <semilla> --callada` (2.400 en la segunda tanda), tres rivales, pacífica.

| Semilla | Primitiva | Antigua | Industrial | Contemporánea | Orbital | Interplanetaria | Interestelar | Galáctica |
|---|---|---|---|---|---|---|---|---|
| 7 | 227 | 293 | 447 | 672 | 745 | 863 | 914 | 1.825 |
| 31 | 232 | 298 | 420 | 547 | 709 | 739 | 980 | no en 2.400 |
| 11 | 239 | 338 | 436 | 662 | no en 2.400 | — | — | — |
| 44 (1.000 turnos) | 373 | 464 | 577 | no en 1.000 | — | — | — | — |

- Hasta dónde llega una campaña entera: la **era galáctica** (semilla 7, turno 1.825). Las eras intergaláctica y de trascendencia **no se han alcanzado** partiendo de la cosmogénesis.
- Por qué se frena: la civilización que llega por sus medios a la era interestelar es mucho más pequeña que la de un inicio avanzado (unos 140.000 habitantes y dos asentamientos frente a 450.000 y ocho), su astillero sube unas cien toneladas por turno y una colonizadora interestelar pesa más de cuatro mil. El jugador automático tarda cientos de turnos en ampliar esa industria. En la semilla 11 se queda en la era contemporánea con una sola ciudad: no llega a montar el programa espacial.
- La era industrial sigue irregular (de 127 a 226 turnos en estas semillas) y la orbital muy corta en la semilla 31 (30 turnos). No se han tocado sus condiciones en esta ronda.
- La investigación sigue yendo por delante de lo material; tampoco se ha ajustado.

### IA rival

- En campaña, los rivales avanzan pero despacio: en la semilla 44 el único que sobrevive entra en la era antigua hacia el turno 577 y sigue en ella en el 1.000; en las semillas 31 y 11 siguen en la antigua en el turno 2.400. **No** se cumple que alguno alcance la era industrial antes del turno 1.000.
- En inicios intergalácticos los rivales sí cruzan a la trascendencia por sus medios (visto en las semillas 31 y 44).
- Cambios: la IA trabaja ahora hacia las condiciones de la era siguiente (`ia._candidatas_progreso`) y usa la misma planificación de obras que el jugador automático (`nucleo/planificacion.py`).

### Errores de lógica corregidos en esta ronda

- **El planeta entero se agotaba en una veintena de turnos** con industria de era espacial: los yacimientos eran cientos de puntos y una mina robotizada saca miles de unidades por turno. Ahora cada era a partir de la industrial multiplica por tres lo que rinde cada punto de un yacimiento no renovable (`economia.profundidad_minera`, ajuste `profundidad_por_era`).
- **Los inicios avanzados nacían con carencias**: no tenían fábricas de aleaciones, químicos, plásticos, silicatos ni nanomateriales, ni servicios y bienes suficientes, ni fondo de obra moderno. `creacion.dotacion_automatica` los incluye.
- **Una fábrica que además da servicios se paraba «sin demanda»** cuando el almacén tenía de sobra lo otro que produce (las casas de curación dejaban de atender por tener medicinas).
- **Las naves quedaban varadas en las colonias**: para volver a salir se les exigía subir otra vez desde la superficie, y una colonia no tiene plataformas. Una nave que llega de un viaje espera en órbita (`Nave.en_orbita`).
- **Cartografiar un sistema no dejaba evaluar sus mundos**: había que apuntar el telescopio a cada cuerpo. La orden `observar` sobre un sistema sigue ahora con sus mundos hasta terminarlos.
- **No se podía detectar otra galaxia**, así que la expedición intergaláctica era imposible de ordenar. Desde la era galáctica los observatorios catalogan las galaxias vecinas.
- **No había forma de diseñar un arca intergaláctica con las plantillas** (excluían esos motores a propósito). Hay una cuarta plantilla de nave generacional con motores intergalácticos cuando se saben hacer.
- **En física clásica las plantillas interestelares rápidas no llevaban escudo deflector** y sus misiones se rechazaban siempre.
- **La capacidad industrial contaba igual un taller de sílex que una nanofábrica**, y las tecnologías tardías piden cientos: ahora cada edificio pesa según su era.
- Mundos sin silicatos no podían fabricar nanomateriales: edificio nuevo `planta_silicatos` (de piedra a silicatos).

### Condiciones de era cambiadas

- Intergaláctica: la megaestructura debe ser de escala estelar (baterías láser, ciudad anillo o una galáctica), no una estación orbital.
- Trascendencia, ruta de megaestructuras: dos de escala galáctica (antes, tres cualesquiera).

## Cuarta ronda: rivales competentes, mundos sin petróleo y atascos de la economía

Medido con `python herramientas/partida_automatica.py 2500 <semilla> --callada --rivales` (campaña desde la cosmogénesis, pacífica, tres rivales). La opción `--rivales` añade al final una línea por civilización de la IA con su era, sus tratados y sus órdenes rechazadas más frecuentes, y el recuento de tratados y guerras.

### Un solo piloto para la IA y para el jugador automático

La lógica de «jugador competente» (qué falta para la era siguiente, cadenas productivas, investigación, fundaciones, leyes, naves, misiones, colonias) vivía en `herramientas/partida_automatica.py` y solo la usaba el jugador de pruebas. Ahora está en `omnigenesis/nucleo/piloto.py` y la usan los dos:

- `sistemas/ia.py` llama a `piloto.gobernar` para cada civilización rival (ajuste `ia.piloto`, 1 de serie; con 0 vuelve a decidir economía y ciencia por utilidades sueltas). Diplomacia, gobierno y guerra siguen decidiéndose por el perfil de cada facción.
- El piloto da todas sus órdenes por el camino normal (`Mando.ordenar`), en nombre de su facción y con lo que ella sabe. No hay atajos ni información oculta.
- Las órdenes que se le rechazan quedan contadas con su motivo en `Faccion.banderas["ia_rechazos"]`, para poder ver por qué una civilización no avanza.

Antes de este cambio los rivales seguían en la era antigua en el turno 2.400. Después van a la par del jugador automático (tabla más abajo).

### Errores de lógica corregidos

- **Los pozos se quedaban sin gente un turno sí y otro no.** Al existir un pozo, el acarreo de agua a mano dejaba de pedirse (se contaba con lo que daría el pozo), pero el pozo competía por brazos como cualquier edificio de extracción y a menudo no recibía ninguno: el pueblo pasaba sed cada dos turnos y moría poco a poco (semilla 23, de 1.447 habitantes a 3). Los edificios que dan agua sin materia prima van ahora inmediatamente detrás del acarreo (`economia._repartir_trabajo`).
- **La crisis «fallo del soporte vital» podía caer en la capital del mundo natal**, que pasaba a «necesitar» soporte vital sin tener instalaciones y perdía casi toda su población (semilla 44, de 141.000 a 1.100 habitantes en 140 turnos). Solo puede declararse ya en asentamientos que dependen de soporte vital (`crisis.desencadenar`).
- **El piloto apagaba campos, minas y pozos** para reservar herramientas para un prototipo, y el pueblo moría de hambre. Solo para talleres (categoría industria).
- **Obras atascadas para siempre por un material que nadie fabrica.** Todo lo industrial pide maquinaria (y después electrónica y componentes); si no se había levantado su fábrica, la cola se llenaba de obras paradas. El piloto busca ahora qué material tiene paradas las obras o las fábricas, encarga quien lo produce (o el paso anterior de la cadena) y lo pone el primero de la cola (`piloto._desbloquear`).
- **Mundos sin petróleo no podían llegar al espacio.** Antes de la era orbital, plásticos y combustible salían solo del petróleo, y sin plásticos no hay electrónica ni plataforma de lanzamiento (semillas 11 y 44, mundo helado y luna). Edificios nuevos: `destileria_biocombustible` (industrial, alimento a combustible) y `planta_bioplasticos` (contemporánea, alimento y agua a plásticos). Rinden menos que la refinería y la petroquímica.
- **Un pueblo nacido sobre una región sin piedra ni mineral se quedaba atrás para siempre** si los vecinos ocupaban las regiones de alrededor. El piloto propone tratados de comercio a los pueblos que conoce y abre una ruta hacia cada socio (`piloto._comerciar`).

### Carácter y guerra en la IA

- El umbral de enemistad para declarar una guerra depende ahora de la agresividad del perfil (ajuste `ia.opinion_para_atacar`, -0,15, más 0,4 por cada punto de agresividad por encima de 0,45), y tras una guerra hay una tregua de 80 turnos con ese mismo vecino (`ia.tregua_minima`).
- En las campañas medidas **no se ha visto ninguna guerra entre civilizaciones de la IA**: firman tratados de comercio pronto y su opinión mutua sube por encima del umbral. Las guerras quedan para cuando las relaciones se tuercen (tratados rotos, sucesos, sanciones).

### Probado y descartado

- Planificar todas las necesidades de la gente desde la era industrial (no solo las vitales): las ciudades crecen más, pero el camino al espacio se alarga cientos de turnos. Se deja solo lo vital (comida, agua, energía y vivienda) antes de la era orbital.
- Que el piloto desmantele los talleres antiguos parados: empeoró el ritmo en dos de cinco semillas. No se aplica.
- Que el piloto sustituya la colonizadora por otra variante con más delta-v y desguace la anterior: arreglaba el inicio contemporáneo de la semilla 31 con dos rivales, pero tres de las cinco campañas completas dejaron de llegar a la era interestelar. No se aplica.

### Limitación conocida que queda con prueba marcada

`pruebas/test_campana.py::test_partida_pacifica_llega_a_la_era_interestelar_desde_la_contemporanea[31]` queda marcada como fallo esperado (`xfail`): con dos rivales, el mundo natal de esa semilla es el más interior del sistema, la colonizadora que diseña el piloto (12 km/s de delta-v) no alcanza ningún otro mundo (piden de 13 a 19) y no la sustituye por la variante mejor que tiene disponible; se queda en la era interplanetaria. Con tres rivales la misma semilla llega a la interestelar en el turno 123, y la semilla 7 de la misma prueba pasa.

### Campaña completa desde la cosmogénesis (turno de entrada en cada era, 2.500 turnos)

| Semilla | Primitiva | Antigua | Industrial | Contemporánea | Orbital | Interplanetaria | Interestelar |
|---|---|---|---|---|---|---|---|
| 7 | 227 | 295 | 402 | 566 | 669 | 709 | 927 |
| 31 | 232 | 316 | 411 | 568 | 813 | 850 | 1.155 |
| 11 | 239 | 338 | 437 | 581 | 805 | 848 | 1.107 |
| 23 | 237 | 312 | 407 | 551 | 761 | 794 | 823 |
| 44 | 373 | 462 | 602 | 734 | 861 | 917 | 1.000 |

- Las cinco semillas llegan a la era interestelar (antes, dos). La 11 y la 44 ya no se quedan en la contemporánea y la 23 ya no se extingue.
- **Ninguna llega a la era galáctica en 2.500 turnos con la configuración final.** En configuraciones intermedias de esta misma ronda sí se vio (semilla 7 en el turno 1.155 y semilla 23 en el 1.214), pero no se sostuvo al corregir lo demás: el resultado es muy sensible a pequeños cambios. Intergaláctica y trascendencia siguen sin alcanzarse desde el principio.
- Por qué se frenan en la interestelar: la capital madura arrastra cientos de edificios antiguos parados (sin madera, sin demanda o sin reparar), le faltan aleaciones y agua para seguir creciendo y solo mantiene de uno a siete asentamientos. Hacen falta cuatro sistemas habitados y rutas interestelares.
- Duración de cada era con estas semillas: industrial de 132 a 164 turnos; contemporánea de 103 a 245; orbital de 33 a 56; interplanetaria de 29 a 305. La orbital sigue corta y la contemporánea y la interplanetaria, irregulares.
- Inicio en la era contemporánea, pacífico (turno de entrada en orbital, interplanetaria e interestelar): semilla 7, 61, 98 y 147; semilla 31, 65, 93 y 123; semilla 44, 57, 166 y 248.
- Otros arreglos del piloto en esta ronda: elige colonizadoras con delta-v suficiente para los mundos lejanos del sistema y, si aun así no llega a ningún mundo nuevo, funda en otra región libre de un mundo donde ya tiene colonia.

### Rivales de la IA frente al jugador automático (era de cada rival del mundo natal cuando el jugador cambia de era)

| Semilla | Jugador entra en industrial | En contemporánea | En orbital | En interestelar | Turno 2.500 |
|---|---|---|---|---|---|
| 7 | industrial, industrial | industrial, industrial | orbital, contemporánea | interestelar, orbital | interestelar, interplanetaria |
| 31 | industrial ×3 | industrial, industrial, contemporánea | orbital, contemporánea, orbital | interplanetaria, orbital, interestelar | interplanetaria ×2, interestelar |
| 11 | antigua, primitiva, antigua | industrial, antigua, industrial | contemporánea, industrial, orbital | contemporánea ×2, interestelar | contemporánea, orbital, galáctica |
| 23 | antigua ×3 | industrial ×3 | contemporánea ×2, orbital | contemporánea ×2, orbital | interplanetaria, orbital, interestelar |
| 44 | antigua | industrial | contemporánea | contemporánea | interestelar |

- En cuatro de las cinco semillas al menos dos rivales van como mucho una era por detrás del jugador en todos los cortes; en la 11 uno de los rivales se queda dos eras atrás y otro adelanta al jugador (llega a la era galáctica).
- Tratados firmados en cada campaña: de 445 a 708 (con entre 23 y 30 en vigor al final), casi todos entre civilizaciones de la IA. En la semilla 44 solo sobrevive un rival y hay un tratado.
- Guerras: ninguna en las cinco campañas.
- Coste: con los rivales pilotados, el tiempo por turno sube (ver `RENDIMIENTO.md`).
- Prueba lenta: `pruebas/test_rivales.py::test_los_rivales_siguen_el_ritmo_del_jugador` (semillas 7 y 23, cortes en los turnos 500 y 1.000).

## Quinta ronda: una sola partida de la cosmogénesis a la trascendencia

Objetivo: que una partida empezada en la cosmogénesis pueda completarse entera (las doce eras) y acabar con una victoria, sin empezar en ninguna era avanzada, y que no exista ningún límite de tiempo: quien avanza despacio no pierde por ello.

Medido con el jugador automático (`omnigenesis/nucleo/piloto.py`), tres rivales, partida pacífica, todas las victorias activadas. Cada cifra de la tabla sale de una partida jugada desde el turno 0 con el código final de la ronda.

### Resultado

Turno de entrada en cada era (la fase biológica acaba al entrar en la primitiva), victorias con su turno y coste medio por turno de la partida entera, medido con diez partidas a la vez en la misma máquina.

| Semilla | Primitiva | Antigua | Industria | Contempor | Orbital | Interplan | Intereste | Galactica | Intergala | Trascende | Victorias (turno) | ms/turno |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7 | 207 | 283 | 377 | 593 | 673 | 749 | 787 | 994 | 1115 | 1372 | economica 865, cientifica 1006, cultural 1024, supervivencia 1372 | 354 |
| 11 | 214 | 305 | 402 | 502 | 645 | 714 | 800 | 1034 | 1202 | 1440 | economica 925, cientifica 1050, cultural 1070, supervivencia 1440 | 306 |
| 23 | 196 | 270 | 356 | 511 | 625 | 676 | 770 | 1104 | 1189 | 1437 | economica 1075, cientifica 1112, cultural 1113, supervivencia 1437 | 323 |
| 31 | 206 | 288 | 363 | 503 | 685 | 748 | 773 | 1612 | 1686 | 2141 | cientifica 1620, cultural 1621, economica 1627, supervivencia 2141 | 318 |
| 44 | 240 | 325 | 433 | 533 | 685 | 738 | 877 | 1033 | 1118 | 1348 | cientifica 1048, cultural 1049, economica 1063, supervivencia 1348 | 256 |
| 101 | 210 | 282 | 377 | 543 | 641 | 701 | 769 | 1018 | 1093 | 1718 | economica 997, cientifica 1024, cultural 1025, supervivencia 1718 | 410 |
| 202 | 199 | 280 | 395 | 498 | 621 | 677 | 726 | 962 | 1096 | 1194 | economica 877, cientifica 969, cultural 993, supervivencia 1194 | 326 |
| 303 | 203 | 293 | 376 | 505 | 685 | 736 | 990 | 1074 | 1148 | 1746 | economica 1045, cientifica 1082, cultural 1085, supervivencia 1746 | 335 |
| 939883720 | 189 | 267 | 345 | 461 | 621 | 680 | 878 | 1119 | 1272 | 1662 | economica 985, cientifica 1124, cultural 1147, supervivencia 1662 | 409 |
| 238394757 | 203 | 290 | 386 | 485 | 609 | 697 | 764 | 949 | 1130 | 1314 | economica 811, cientifica 984, cultural 1050, supervivencia 1314 | 412 |

Duración de cada era en estas diez partidas:

- primitiva: de 72 a 91 turnos
- antigua: de 75 a 115 turnos
- industrial: de 99 a 216 turnos
- contemporanea: de 80 a 182 turnos
- orbital: de 51 a 88 turnos
- interplanetaria: de 25 a 254 turnos
- interestelar: de 84 a 839 turnos
- galactica: de 74 a 181 turnos
- intergalactica: de 98 a 625 turnos

- Las diez semillas completan las doce eras y ganan: las cinco de siempre (7, 11, 23, 31 y 44), tres nuevas (101, 202 y 303), la luna de gigante gaseoso 939883720 y el mundo helado 238394757, que antes no salía de la fase biológica.
- Los milisegundos por turno de esta tabla están inflados: las diez partidas, dos más con Horizontes y una batería de pruebas lentas corrían a la vez. La medida limpia está en `RENDIMIENTO.md`.
- Casos extremos: la semilla 31 pasa 839 turnos en la era interestelar (sus colonias de otras estrellas tardan en llegar a 500 habitantes) y la interplanetaria dura entre 25 y 254 turnos.
- Los tramos por era y el total de turnos son **medidas de calibración**, no reglas: el juego no impone ningún ritmo.
- Victorias: en todas las partidas se anotan la económica, la cultural, la científica y la de supervivencia (esta, al entrar en la era de trascendencia). Ninguna victoria cierra la partida.
- La entrada en la trascendencia fue en todos los casos por la ruta de megaestructuras («Dominio de lo posbiológico»). La ruta de la expedición intergaláctica **no** se ha visto completar en una campaña entera con el piloto (no llega a diseñar el arca); sí se cumple desde un inicio intergaláctico (prueba `test_de_la_era_intergalactica_a_la_trascendencia_con_una_expedicion`).

### Con la expansión Horizontes activada

`partida_automatica.py --horizontes` (mismo piloto, tres rivales, sin los mods de ejemplo). Las tres semillas medidas completan también las doce eras:

| Semilla | Primitiva | Antigua | Industrial | Contemporánea | Orbital | Interplanetaria | Interestelar | Galáctica | Intergaláctica | Trascendencia |
|---|---|---|---|---|---|---|---|---|---|---|
| 7 | 270 | 352 | 436 | 626 | 737 | 799 | 967 | 1.063 | 1.143 | 1.430 |
| 44 | 306 | 417 | 501 | 629 | 777 | 846 | 1.029 | 1.446 | 1.736 | 2.201 |
| 202 (medida con el código de una pasada anterior) | 253 | 352 | 426 | 552 | 749 | 811 | 853 | 1.158 | 1.205 | 1.439 |

- Lo que fallaba con el mod y se ha corregido: la fase biológica (la misma exclusión de los linajes grandes que en el juego base); un componente de soporte vital del mod sin víveres («criptas de sueño») que dejaba la mejor plantilla de colonizadora con autonomía cero, y el piloto la elegía y reintentaba para siempre; y la central preferida del mod («rectena»), que pide electrónica y dejaba las ciudades sin luz esperándola.
- Inicio galáctico de la semilla 7 con el mod: entra en la intergaláctica en el turno 395 (antes no pasaba de era en 300; sin el mod, turno 129). Sigue siendo más lento con el mod.

### La causa de fondo: un bloqueo circular de materiales

La campaña se paraba en la era interestelar por un círculo cerrado en los datos, no por falta de industria: casi todo lo de la era interplanetaria en adelante cuesta **nanomateriales**; la nanofábrica necesita **silicatos**; y las dos fuentes de silicatos (mina y planta) costaban nanomateriales. Sin unas existencias de partida, nadie podía fabricar el primero. Los inicios avanzados funcionaban porque su dotación incluye nanomateriales. Ya no cuestan nanomateriales la mina y la planta de silicatos, el fundidor de hielo, la fundición orbital ni la mina de asteroides.

### Nada imprescindible se agota sin alternativa

Auditoría de límites temporales (pedida expresamente): no hay victorias ni derrotas con fecha, el retroceso de era depende de haber perdido saber o población y no del tiempo, el olvido de tecnologías solo ocurre con la civilización hundida, y la frecuencia de crisis no crece con el turno. Lo que sí podía cerrar una partida lenta era el agotamiento de materias primas. Cambios:

- **Vetas pobres** (`economia.veta_pobre`, ajuste `veta_pobre`, 0,05 puntos por turno): un yacimiento no renovable que existió en una región nunca baja de esa riqueza. Agotado el filón, se sigue sacando poco (10 unidades por turno, multiplicadas por la técnica de la era) para siempre.
- **Mina de baja ley** (contemporánea): mineral en cualquier región de superficie, sin yacimiento, a cambio de mucha energía.
- **Horno de arco eléctrico** (contemporánea): metales y aleaciones a partir de mineral y electricidad, sin carbón.
- **Planta de reciclaje de agua** (contemporánea): agua sin depender del acuífero de la región, que limitaba el tamaño de cualquier ciudad.
- **Plantación forestal** (industrial): madera sostenida aunque el bosque natural esté agotado.
- Prueba lenta `test_quedarse_parado_muchos_turnos_no_cierra_el_camino`: 1.500 turnos en la era antigua sin investigar nada y, después, la partida sigue avanzando.

### Condiciones de era cambiadas

- **Interplanetaria**: la estación debe tener 40 habitantes (antes 25) y hacen falta 7 misiones de logística (antes 5); por la otra ruta, la colonia debe tener 60 habitantes y 4 viajes con carga (antes 2).
- **Interestelar**: dos colonias de 200 habitantes en otros mundos (antes de 120), autonomía 0,5 y una gran obra espacial terminada. **Ruta nueva**, «Civilización de hábitats orbitales», para los sistemas sin más mundos habitables: cuatro hábitats en órbita de 150 habitantes, una gran obra espacial y una misión de sonda.
- **Galáctica e intergaláctica**: los sistemas estelares cuentan cuando tienen al menos 500 habitantes (condición `sistemas_min` con `poblacion`), no con el primer desembarco.

### Errores de lógica corregidos

- **Los linajes complejos estaban condenados** en la fase biológica: la carga del hábitat multiplicaba por el peso del linaje la biomasa de todo su gremio, así que cualquier organismo grande perdía siempre frente a los microbios en cuanto el hábitat se llenaba. Ahora cada linaje paga solo por su propio tamaño. Con esto y con un piloto que no adopta rasgos de tamaño sin necesidad, las doce semillas probadas (incluidos mundos helados y lunas) salen de la fase biológica entre los turnos 179 y 240; antes, tres de cada cuatro mundos helados no salían.
- **«Fuera del mundo natal» se medía con el mundo natal del jugador** para todas las facciones: una civilización nacida en otra estrella cumplía sin moverse las condiciones de colonias y de autonomía. Ahora cada facción tiene su mundo natal (`comun.cuerpo_natal_de`). Era una ventaja real de algunos rivales.
- **El inicio en la era de evolución duraba tres turnos**: se sembraba la especie ya hecha, con la mente completa. Ahora se siembra su antepasado (sin cognición, manipulación ni comunicación) y la fase dura entre 134 y 217 turnos con el piloto.
- **Colonias que no crecían**: el planificador elegía siempre la vivienda de más capacidad (una ecumenópolis para una colonia de quinientas personas). Ahora elige la más pequeña que cubre lo que falta, y en mundos sin aire, una con soporte vital.

### Crisis propias

Estallaba una cada 10 a 25 turnos por un dado casi constante. Ahora dependen de cómo esté la civilización (`crisis.fragilidad`: inestabilidad, gente sin lo básico, malestar, mala salud y deudas):

- la probabilidad de cada crisis propia se multiplica por un factor entre 0,35 (bien llevada) y 1,6 (al borde);
- tras una crisis propia hay un respiro de entre 12 y 56 turnos, más largo cuanto mejor va;
- las catástrofes del mundo entero (asteroide, estallido gamma, pandemia) no cambian.

Medido: unas 3 crisis cada 100 turnos con la civilización mal llevada (fragilidad 0,7) y entre 0 y 2 con la civilización en orden.

### El piloto

- Antes de encargar una obra comprueba que haya energía (si no, encarga la central) y que no esté repitiendo un edificio que ya tiene parado.
- En colonias y estaciones no encarga más puestos de trabajo que brazos hay, apaga lo que no es vital cuando falta gente y lo enciende al crecer.
- En la era interplanetaria lleva a la vez las dos rutas (colonias y hábitats en órbita).
- Coloniza otros sistemas antes de reforzar, y refuerza por sistema; una colonizadora que no puede repostar en la colonia se desguaza allí y sus materiales levantan la colonia.
- Puede recurrir a un edificio anticuado para romper un atasco (una fundición vieja para el metal del primer alto horno).
- No repite órdenes que sabe imposibles (reparar sin materiales, industrializar sin capacidad).
- En la fase biológica no adopta rasgos que aumentan el tamaño si no llevan a una mente.

### Rivales

Con el mismo piloto, los rivales van a la par. En un inicio galáctico (semilla 7, 400 turnos) el jugador pilotado entra en la trascendencia en el turno 386; un rival lo hace antes y otro sigue en la intergaláctica. La diferencia que queda no es de reglas: además del piloto, la IA propone por su cuenta megaproyectos y expediciones.

### Lo que no se ha conseguido

- La ruta de la expedición intergaláctica en campaña completa (ver arriba).
- No se ha añadido una orden para modernizar edificios anticuados de una vez: se sigue haciendo con `desmantelar` (que devuelve materiales) y `construir`. El piloto no desmantela.
- El supermod Horizontes no se ha revisado en busca de círculos de materiales como el de los nanomateriales.
- Los tramos por era siguen siendo irregulares entre semillas (tabla).

### Otros hallazgos atendidos en la ronda

- **«Lanzar misión» por pantalla**: para transporte, abastecimiento, rescate y evacuación el formulario solo ofrecía mundos como destino y el motor pide un asentamiento; ahora ofrece los asentamientos propios (`presentacion/vistas_espacio.py`).
- **Órdenes rechazadas por pantalla** `limpiar_orbita`, `recuperar_restos` y `enviar_expedicion_intergalactica`: sus rechazos son condiciones de situación (la tecnología, una nave con remolque y basura que limpiar; que existan restos; una nave intergaláctica y una galaxia detectada), no bloqueos de campaña.
- **Plantillas de nave**: no se propone ninguna con gente a bordo y sin víveres.
- **Planificación de energía**: entre las centrales posibles se prefiere la que se puede pagar con lo que hay.

### Hipótesis para lo que queda

- Los ocho sistemas con 500 habitantes de la era intergaláctica son el cuello de botella más irregular: el piloto envía una colonizadora cada vez y las colonias crecen despacio.
- La expedición intergaláctica no se intenta en campaña porque el piloto completa antes la ruta de megaestructuras y no llega a diseñar el arca.

## Tras la partida final de verificación

La campaña completa por las pantallas (`VERIFICACION.md`) destapó tres bloqueos que las medidas anteriores no veían y que quedan corregidos:

- La capacidad industrial contaba como cero las fábricas paradas por falta de demanda: con ello ninguna civilización madura podía industrializar las técnicas de la trascendencia (piden 2.000) ni elegir camino de ascensión.
- Un mundo natal sin uranio dejaba el astillero parado para siempre: no se podía cancelar el pedido ni había otra fuente. Ahora retirar el diseño cancela los pedidos sin empezar y existe el «Extractor de uranio del agua».
- El piloto no fabricaba el combustible que pide una expedición colonizadora, ni aprovechaba naves de diseños retirados, ni ampliaba la industria fuera de la capital.

Medidas con el código final (turno de entrada en la trascendencia, solo piloto): semilla 7, 1.309; semilla 31, 1.700; semilla 939883720, 1.772; semilla 44 con Horizontes, 1.403. Sigue sin alternativa al yacimiento para gas, petróleo crudo y tierras raras, y la semilla 939883720 tarda 703 turnos en salir de la era interplanetaria.

## Sexta ronda: modernizar, rutas sin yacimiento y ritmo entre eras

Fecha: 30 de noviembre de 2026. Todo medido con `python herramientas/partida_automatica.py 2400 <semilla> cosmogenesis --callada --rivales` (y `--guerra` en las dos últimas filas), tres rivales, contenido base.

### Qué cambia

- **Modernizar:** orden `modernizar_edificio`. El sucesor es el edificio más moderno de la cadena `obsoleto_por` que la facción sabe construir. Los antiguos trabajan hasta que la obra termina; entonces se retiran y devuelven el 60 % de su coste (`recuperacion_modernizar`), y la obra dura el 60 % de una nueva (`tiempo_modernizar`). El jugador automático moderniza en lotes de hasta cuatro, cada ocho turnos, cuando el asentamiento tiene los materiales y le llegan las materias primas del edificio nuevo; el gobernador hace lo mismo en lotes de tres.
- **Rutas sin yacimiento** para todo lo que sale de un yacimiento: piedra y arcilla (era antigua), petróleo (industrial), gas y tierras raras (contemporánea), volátiles y hielo (interplanetaria) y materia exótica (interestelar). Rinden entre un 7 % y un 32 % de lo que da la mina o el pozo y piden más entradas o energía. Una prueba lo exige para cualquier recurso de yacimiento.
- **Ritmo entre eras.** Diagnóstico de las semillas lentas, con `--diag`:
  - *Interplanetaria a interestelar* (semilla 939883720, luna de un gigante gaseoso: 876 turnos en una de las medidas). La ruta pedía dos colonias de 200 habitantes y autonomía 0,5. La segunda colonia no llegaba: 4.479 rechazos de `fundar_colonia` por «Autonomía insuficiente» (los víveres de la nave no cubren el viaje a los otros mundos del sistema) y la única colonia se quedaba en 390 habitantes y autonomía 0,17. Ruta nueva **«Un mundo volcado en las estrellas»**: 70 % de las técnicas de la era, una colonia de 200 habitantes, dos grandes obras espaciales y dos misiones de sonda o interestelares.
  - *Intergaláctica a trascendencia* (semilla 31: 718 turnos). El jugador automático no funda dominios en otras galaxias y la segunda megaestructura galáctica tardaba cientos de turnos. Ruta nueva **«Una galaxia madura»**: 60 % de las técnicas, una megaestructura galáctica, ocho sistemas con 2.000 habitantes, tres millones de habitantes y estabilidad 0,6.
  - Ninguna ruta pone plazos: son condiciones del mundo, no del calendario. Una prueba comprueba que ninguna era usa `turno_min`.
- **Rivales grandes por turnos** (rendimiento, ver `RENDIMIENTO.md`): un rival con más de doce asentamientos reparte las obras de sus ciudades menores en tres tandas. Medido abajo: siguen llegando a la trascendencia.

### Turno de entrada en cada era

| Semilla | Primitiva | Antigua | Industrial | Contemp. | Orbital | Interplan. | Interest. | Galáctica | Intergal. | Trascend. |
|---|---|---|---|---|---|---|---|---|---|---|
| 7 | 207 | 290 | 373 | 506 | 633 | 693 | 841 | 929 | 1.013 | 1.214 |
| 11 | 214 | 309 | 396 | 516 | 689 | 749 | 812 | 999 | 1.076 | 1.355 |
| 23 | 196 | 272 | 354 | 559 | 677 | 733 | 758 | 1.023 | 1.105 | 1.300 |
| 31 | 206 | 288 | 383 | 530 | 673 | 724 | 787 | 1.118 | 1.296 | 1.460 |
| 44 | 240 | 320 | 440 | 577 | 745 | 811 | 865 | 1.243 | 1.317 | 1.527 |
| 939883720 (luna) | 189 | 271 | 355 | 524 | 625 | 688 | 719 | 1.031 | 1.118 | 1.346 |
| 7, con guerras | 207 | 288 | 374 | 530 | 693 | 750 | 777 | 1.029 | 1.115 | 1.244 |
| 11, con guerras | 214 | 310 | 412 | 538 | 761 | 830 | 870 | 1.020 | 1.102 | 1.299 |

Las ocho llegan a la trascendencia en una sola partida, con 0 avisos de error. En las de guerra hubo 7 y 27 guerras, todas terminadas.

### Duración de cada era (turnos), en las seis semillas pacíficas

| Era | Quinta ronda | Ahora |
|---|---|---|
| Industrial | 100 a 216 | 120 a 205 |
| Contemporánea | 80 a 182 | 101 a 173 |
| Orbital | 51 a 76 | 51 a 66 |
| Interplanetaria | 25 a 198 | 25 a 148 |
| Interestelar | 156 a 839 | 88 a 378 |
| Galáctica | 74 a 168 | 74 a 178 |
| Intergaláctica | 230 a 455 | 164 a 279 |

- La columna «Quinta ronda» sale de la tabla de esa ronda para las mismas seis semillas; la columna «Ahora», de la tabla de arriba.
- Otras medidas largas vistas antes de las rutas nuevas, que no están en esa tabla: 703 turnos de era interplanetaria en la partida de verificación por pantallas (semilla 939883720), 876 en una medida con diagnóstico de esta misma ronda (misma semilla) y 718 de era intergaláctica en la semilla 31 al empezar esta ronda.
- La era más larga de las ocho partidas de ahora dura 378 turnos (interestelar, semilla 44). La trascendencia llega entre los turnos 1.214 y 1.527; en la quinta ronda, con las mismas seis semillas, entre el 1.348 y el 2.141.

### Rivales

Al final de las ocho partidas (turno 2.400), todos los rivales del mundo natal están en la trascendencia. Las civilizaciones encontradas en otras estrellas siguen en la era en que se las encontró cuando ya no viven o no han tenido con quién comerciar (cuatro en la semilla 7; una, en la antigua, en la 23).

### Sin conseguir o sin medir

- No se midieron en esta ronda las semillas 101, 202 y 303, la helada 238394757 ni las campañas con Horizontes. Horizontes hereda las rutas nuevas y la orden de modernizar (sus cadenas `obsoleto_por` ya existían), pero no se ha jugado una campaña entera con él después de estos cambios.
- La era orbital es corta en todas las semillas (51 a 69 turnos). No se tocó.
- El jugador automático sigue sin fundar dominios en otras galaxias: entra en la trascendencia por megaestructuras o por «Una galaxia madura».
- La causa de fondo de la colonización lenta en sistemas pobres (naves colonizadoras sin víveres para el viaje) no se arregló en el piloto: se rodeó con la ruta nueva. Una persona puede diseñar una colonizadora con más soporte vital; el piloto no lo hace.
