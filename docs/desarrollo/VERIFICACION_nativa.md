# Verificación por la interfaz nativa con Horizontes

Partida larga de verificación, frente B: interfaz nativa (wxPython) con la expansión Horizontes y los dos mods de ejemplo activos. El frente A (interfaz hablada, contenido de serie) está en su propio documento.

Fecha: 29 de noviembre de 2026. Versión 0.1.0.

## Resumen

- Se jugaron 21 partidas por la ventana nativa: la campaña completa de 2.000 turnos, 14 escenarios de los mods, 5 inicios avanzados y una de cobertura de la fase biológica. Ninguna terminó con una excepción ni con un aviso de error del motor.
- La campaña llegó de la cosmogénesis a la era intergaláctica en el turno 1.508 y siguió hasta el 2.000. Otra partida, desde la era interestelar, llegó a la trascendencia en el turno 390 con 8 objetivos de victoria logrados y 6 megaestructuras terminadas.
- De las 106 órdenes del motor, 97 se dieron por las pantallas y 89 fueron aceptadas al menos una vez.
- Se usaron en partida 623 de los 828 elementos medibles de Horizontes (75 %).
- Se encontraron y corrigieron 17 fallos. Los más graves: el escenario de ejemplo no arrancaba, sus pueblos se llamaban «{s}{s} del Delta», y el prototipo no se podía pagar con el tesoro desde ninguna pantalla aunque el juego decía que sí.
- Quedan sin corregir tres cosas de equilibrio de Horizontes y varias menores de la interfaz (ver «Pendiente»).

## Cómo se ha jugado

Herramienta: `herramientas/partida_verificacion_wx.py`.

- Construye la ventana real del juego (`VentanaJuego`) con sus controles, sin bucle de eventos, igual que `pruebas/test_interfaz_nativa.py`. Los diálogos modales no se muestran: un conductor rellena los formularios, pasa las narraciones frase a frase, contesta las preguntas, ejecuta las tareas y da pasos del avance automático.
- Las decisiones las toma el piloto del núcleo (`nucleo/piloto.py`). Cada orden que quiere dar se busca en las pantallas y se da por ellas: se abre la sección por el menú «Ir», se elige la fila, se pulsa el botón de la acción y se rellena su formulario. Si la interfaz no ofrece esa orden con esos datos, se da directamente al motor y se cuenta aparte.
- El turno se pasa por la opción del centro de mando, por F5, por el menú «Partida», por «Avanzar varios turnos» y por el avance automático, alternando.
- Cada cierto número de turnos: recorrido de todas las secciones leyendo sus textos; guardar, salir al menú principal y cargar comprobando que la partida es la misma; cambio a inglés con reinicio, 40 turnos y vuelta; uso de todos los elementos de la barra de menús; y un «barrido caótico» (guardar, pulsar cada acción de cada pantalla con datos al azar, jugar unos turnos con el resultado y volver a cargar).
- Todo lo del jugador (opciones, partidas y una copia de los mods) va a una carpeta temporal. Los mods del proyecto no se tocan.

Límite importante: dar una orden por la interfaz cuesta entre 1 y 2 segundos en este equipo, así que no todas las órdenes del piloto pasaron por las pantallas. Pasadas las primeras de cada tipo, solo las de uno de cada N turnos (N entre 5 y 40 según la partida) se dieron por la interfaz; las demás fueron directas al motor. La partida «inicio interplanetaria» se jugó entera por la interfaz (70 turnos, 1.560 órdenes).

| Órdenes | Dadas | Aceptadas |
|---|---|---|
| Por las pantallas | 8.137 | 6.588 |
| Directas al motor | 30.065 | 28.121 |

## Qué se jugó

| Partida | Semilla | Empieza en | Turnos | Era final | Asentamientos | Megaestructuras terminadas | Objetivos logrados |
|---|---|---|---|---|---|---|---|
| Principal | 1833843163 (al azar) | cosmogénesis | 2.000 | intergaláctica | 15 | 11 | 7 |
| Escenario de ejemplo: los pueblos del delta | 7000 | antigua | 50 | antigua | 3 | 0 | 0 |
| hz_bajo_la_roca | 7001 | antigua | 50 | antigua | 1 | 0 | 0 |
| hz_el_arrecife_que_piensa | 7002 | antigua | 50 | antigua | 3 | 0 | 0 |
| hz_el_ultimo_invierno | 7003 | galáctica | 50 | galáctica | 6 | 1 | 0 |
| hz_fuera_del_oceano | 7004 | primitiva | 50 | primitiva | 4 | 0 | 0 |
| hz_herederos_de_metal | 7005 | industrial | 50 | industrial | 2 | 0 | 0 |
| hz_hijos_de_las_nubes | 7006 | primitiva | 50 | primitiva | 3 | 0 | 0 |
| hz_imperio_en_decadencia | 7007 | galáctica | 50 | galáctica | 6 | 2 | 1 |
| hz_jardineros_de_mundos | 7008 | contemporánea | 50 | contemporánea | 4 | 0 | 0 |
| hz_la_colonia_olvidada_de_horizontes | 7009 | interplanetaria | 50 | interplanetaria | 6 | 2 | 0 |
| hz_la_federacion_pacifica | 7010 | interestelar | 50 | interestelar | 10 | 2 | 0 |
| hz_la_ruta_de_la_sal | 7011 | antigua | 50 | antigua | 3 | 0 | 0 |
| hz_mundo_moribundo | 7012 | contemporánea | 50 | contemporánea | 4 | 0 | 0 |
| hz_sin_atajos | 7013 | orbital | 50 | orbital | 8 | 0 | 0 |
| Inicio interestelar | 31 | interestelar | 300 | intergaláctica | 23 | 7 | 6 |
| Inicio galáctico | 7 | galáctica | 300 | galáctica | 11 | 2 | 4 |
| Inicio contemporáneo | 23 | contemporánea | 150 | interplanetaria | 10 | 1 | 0 |
| Inicio interestelar, hasta la trascendencia | 31 | interestelar | 400 | trascendencia | 22 | 6 | 8 |
| Inicio interplanetario, todo por la interfaz | 44 | interplanetaria | 70 | interplanetaria | 4 | 2 | 0 |
| Cobertura de la fase biológica | 31 | cosmogénesis | 135 | evolución | — | — | — |

Los 13 escenarios jugables de Horizontes y el del mod de ejemplo arrancan. El decimocuarto de Horizontes es un escenario mínimo de prueba, oculto, y no se jugó.

Entre los inicios que ofrece el juego no hay uno intergaláctico: el más avanzado es el galáctico. La era intergaláctica y la trascendencia se alcanzaron jugando.

### Eras de la partida principal

| Era | Turno de entrada |
|---|---|
| Evolución | 24 |
| Primitiva | 230 |
| Antigua | 321 |
| Industrial | 434 |
| Contemporánea | 641 |
| Orbital | 705 |
| Interplanetaria | 776 |
| Interestelar | 842 |
| Galáctica | 1.207 |
| Intergaláctica | 1.508 |

La partida principal se jugó en dos tramos. El primero se detuvo en el turno 1.291 porque iba a tardar varias horas; el segundo cargó su último autoguardado (turno 1.300) en otro proceso y siguió hasta el 2.000 con menos órdenes por la interfaz. Los 9 turnos entre el 1.291 y el 1.300 se jugaron dos veces.

Otras dos ejecuciones de la partida principal se descartaron antes: el piloto de la fase biológica se quedaba atascado (ver «Pendiente»).

## Cobertura

| Qué | Cifra |
|---|---|
| Órdenes del motor | 106 |
| Tipos de orden dados por las pantallas | 97 |
| Tipos aceptados al menos una vez por las pantallas | 89 |
| Secciones del centro de mando abiertas | 43 |
| Pantallas distintas | 565 |
| Diálogos distintos | 100 |
| Acciones de las vistas: vistas | 203 |
| Acciones de las vistas: pulsadas | 189 |
| Textos revisados | 482.673 |
| Revisiones de teclado (`revisar_teclado`) | 3.017 |
| Narraciones distintas que pasaron por el narrador | 229 |
| Sonidos distintos pedidos | 95 |
| Momentos musicales distintos | 23 |

Órdenes que nunca se dieron por las pantallas (9): `conceder_independencia`, `continuar_con_descendiente`, `decidir_ronda`, `dejar_de_investigar`, `desagregar_dominio`, `elegir_ascension`, `explorar_region`, `ordenar_dominio` y `proponer_paz`. Todas tienen pantalla; no se dio la situación que las permite (no hubo guerras, ni batallas dirigidas, ni dominios agregados) o el barrido no acertó con la fila.

Órdenes dadas por las pantallas pero nunca aceptadas por el motor (8): `enviar_expedicion_intergalactica`, `evacuar_colonia`, `lanzar_mision`, `limpiar_orbita`, `pausar_megaproyecto`, `planificar_mision`, `reconvertir_nave` y `reforzar_colonia`. Se pulsaron con datos al azar y el motor las rechazó con su explicación. No se ha visto ninguna aceptada, así que su camino completo por la interfaz queda sin demostrar.

Acciones sin pulsar (14): las seis de la búsqueda de tecnologías, las tres de dominios, cambiar un atajo, decidir una ronda de batalla, borrar una partida y las dos que abren otro programa (editor y carpeta de mods), que se excluyeron a propósito.

No hubo ninguna guerra en ninguna partida: todas se jugaron en modo pacífico. Atacar, mover ejércitos y fijar postura solo se pulsaron en los barridos.

### Uso de Horizontes

Elementos del mod que aparecieron de verdad en alguna partida (edificios construidos, tecnologías conocidas, leyes promulgadas, crisis y sucesos ocurridos, hallazgos, megaproyectos empezados, componentes en diseños, unidades en ejércitos, escenarios jugados...).

| Sección | Elementos | Usados | % |
|---|---|---|---|
| Hallazgos y anomalías | 61 | 42 | 69 |
| Componentes de naves | 60 | 45 | 75 |
| Crisis | 31 | 28 | 90 |
| Edificios | 102 | 77 | 75 |
| Escenarios | 14 | 13 | 93 |
| Especies | 8 | 7 | 88 |
| Sucesos | 155 | 79 | 51 |
| Gobiernos | 10 | 5 | 50 |
| Grupos de interés | 6 | 6 | 100 |
| Hábitats | 8 | 7 | 88 |
| Leyes | 43 | 42 | 98 |
| Megaestructuras | 22 | 15 | 68 |
| Narración | 82 | 58 | 71 |
| Perfiles de la IA | 6 | 6 | 100 |
| Rasgos | 32 | 24 | 75 |
| Recursos | 12 | 11 | 92 |
| Tecnologías | 126 | 125 | 99 |
| Unidades militares | 30 | 14 | 47 |
| Victorias | 20 | 19 | 95 |
| **Total medible** | **828** | **623** | **75** |

No medibles con este método: las 4 familias de nombres y el tutorial del mod. Las especies se cuentan por los escenarios que las declaran, porque la partida no guarda qué especie eligió.

Del mod de ejemplo de leyes se usaron las 4 leyes; del de escenario, su escenario y su meta.

Lo que no se usó: 76 sucesos (sobre todo los últimos pasos de las cadenas), 16 unidades militares (no hubo guerras), 25 edificios, 19 hallazgos, 15 componentes, 7 megaestructuras de las eras finales, 5 gobiernos, 8 rasgos, 3 crisis, la tecnología `hz_comunion_de_mentes`, la ley `hz_derecho_a_la_finitud`, el recurso `hz_materia_degenerada`, el hábitat `hz_mar_de_nubes` y la especie `hz_planeadores_de_altiplano`.

### Audio de los mods

- Dado de alta al activar los mods: 32 sonidos (todos con archivo), 7 momentos musicales (todos con pistas) y voces grabadas de las 82 frases del mod, en español y en inglés. Sin avisos de audio.
- Pedidos durante las partidas: 19 de los 32 sonidos, los 7 momentos musicales y 58 de las 82 frases narradas.
- Las partidas se jugaron sin dispositivo de sonido. Esto demuestra que el juego pide el audio del mod, no que suene bien.

## Comprobaciones aparte de jugar

| Comprobación | Resultado |
|---|---|
| Horizontes viene desactivado de serie y se activa desde el gestor | Correcto |
| Desactivar y reactivar un mod cambia el contenido al momento | Correcto |
| Exportar un mod a ZIP, desinstalarlo e instalarlo desde el ZIP | Correcto |
| Instalar un archivo que no es un mod | Rechazado con «El archivo no es un ZIP válido o está dañado.» |
| Los tres mods siguen activos tras reiniciar el juego | Correcto |
| Buscar actualización sin red | «No se ha podido completar: No se ha podido conectar. Comprueba tu conexión...» |
| Buscar componentes sin red | El mismo mensaje; el juego sigue en el menú |
| Cambiar de idioma en Opciones, reiniciar y cargar la partida | Correcto en los dos sentidos |
| Guardar, salir al menú, cargar y comparar la partida | Idéntica todas las veces |
| Cargar tras cada barrido caótico lo guardado antes | Idéntica todas las veces |
| Partida guardada con Horizontes, cargada con Horizontes | Carga y es la misma |
| La misma partida, cargada con Horizontes desactivado | Carga y avisa: «La partida usaba el mod «horizontes» versión 1.0, que ahora no está activo. Lo que ese mod añadía puede faltar.» |
| Jugar 10 turnos sin el mod | Sin excepciones |
| Reactivar el mod y cargar la partida original | Carga y es la misma |
| Editor: abrir Horizontes (833 elementos) | 0,7 segundos, sin avisos de lectura |
| Editor: editar un elemento, guardar y cargar en el juego | Correcto en Horizontes y en el mod de leyes; sin errores graves ni diagnóstico |
| Objetos de ventana del proceso durante horas de juego | Estables, entre 40 y 120 |

El gestor de mods no tiene una acción para cambiar el orden de carga: lo fijan las dependencias y el identificador. El orden con los tres activos es `ejemplo_escenario`, `ejemplo_leyes`, `horizontes`.

Sin el mod, la partida enseña los identificadores internos de lo que falta (`hz_cooperativa`, `hz_vidrio`...) en trabajo, mercado, balance, panorama político y restos, y el gobierno aparece como «ninguno». No rompe, pero no es agradable de oír.

## Fallos encontrados y corregidos

### Graves

1. **El escenario del mod de ejemplo no arrancaba.** Sus `objetivos` eran condiciones (lo que escribe el editor) y el motor esperaba identificadores de victorias: `crear_partida` fallaba con un `TypeError`. Ahora `objetivos` admite las dos formas; con condiciones, al cargar el contenido se crea una victoria propia del escenario (`datos._metas_de_escenarios`, `creacion.py`).
2. **Los pueblos del mod de ejemplo se llamaban «{s}{s} del Delta».** El mod usaba `{s}` en los patrones de nombres y el motor solo entendía `S`. `nombres.py` acepta ya las dos formas y el mod de ejemplo se ha regenerado.
3. **El prototipo no se podía pagar con el tesoro.** El motor lo permite y su mensaje de rechazo lo anuncia, pero el formulario no tenía la opción. Añadida la casilla «Comprar con el tesoro los materiales que falten».
4. **Las metas de los escenarios se ofrecían en cualquier partida.** Las 14 de Horizontes, incluida «Meta: Prueba de Horizontes», salían entre los objetivos de una partida libre, y tres se lograban antes del turno 40. Ahora llevan el campo `escenario` y solo se ofrecen en su escenario (`victoria.ofrecidas`).

### Interfaz nativa

5. **Menú «Ir» sin letras de acceso.** En las eras espaciales tenía más secciones que letras y las últimas quedaban sin `&`. Ahora agrupa las secciones en submenús por área, como el centro de mando.
6. **Letras de menú repetidas en inglés.** «Game» y «Go» compartían Alt+G, y el botón «Choose» chocaba con el menú «Help». La traducción de «Ir» pasa a «G&o» y las letras reservadas de los paneles se calculan con los títulos traducidos (`vista.letras_menus`).
7. **El menú «Acciones» se rehacía con cada orden.** Solo se rehace ya si cambia la pantalla o lo que ofrece.

### Textos

8. La ficha de un mod enseñaba claves de sección (`perfiles_ia`, `anomalias`) y los identificadores de los mods de los que depende. Ahora dice los nombres.
9. La lista de partidas enseñaba los mods como `horizontes@1.0`. Ahora dice sus nombres.
10. Los nombres de los mods no se traducían en el gestor ni en las reglas de la partida.
11. En inglés, lo que movió una ruta salía con los recursos en español («Last turn it moved: Arcilla (8.8)»).
12. En inglés, los megaproyectos en marcha salían con el nombre en español, y también los materiales que los tenían parados y los que frenaban un pedido de astillero.
13. En inglés, el estado de cuatro secciones no se traducía («Ship designs: 6 diseños»).
14. El camino de ascensión «Integración» y el factor de habitabilidad «Atmósfera» no se traducían.
15. Claves sin nombre legible: el balance de energía de un linaje (`productores`, `presas`, `ingreso`, `balance`), las rutas `maritima` y `aerea`, y `industrializar` y `responder_propuesta` en el diario de los gobernadores.
16. Opciones de menú sin ayuda: las cinco de «Avanzar varios turnos» y «Cómo avisar de un fallo».

### Al fundar una colonia

17. El formulario no dejaba enviar carga con la expedición, aunque el motor la admite. Añadidos el recurso y la cantidad, como en «Enviar refuerzos».

Textos nuevos, ya traducidos al inglés: 17.

## Pendiente

### Equilibrio de Horizontes

- **Fase biológica con el jugador automático.** Con Horizontes, un linaje que adopta todos los rasgos que se le ofrecen no llega a tener mente: gasta la variación en rasgos de relleno. Sin interfaz, la semilla 7 seguía en la fase biológica en el turno 900 (sin el mod sale en el 227). No es el coste de energía: con los rasgos del mod gratis pasa igual. En esta verificación el piloto adopta como mucho cuatro rasgos del mod y sale en el turno 230. Un jugador que elige con criterio no debería atascarse, pero no se ha comprobado con una persona.
- **Semilla 44.** Con Horizontes cargado no sale de la fase biológica en 600 turnos ni siquiera sin adoptar rasgos del mod (sin el mod sale en el 373). Sin diagnosticar.
- **Inicio galáctico, semilla 7.** Con Horizontes el jugador automático no pasa de la era galáctica en 300 turnos; sin el mod llega a la intergaláctica en el 129. Le faltan sistemas habitados (5 de 8): encarga naves, pero coloniza a un tercio del ritmo. Sin diagnosticar. Con la semilla 31, desde la era interestelar, sí pasa.

### Interfaz

- **«Lanzar misión».** Al enviar un transporte de vuelta, el formulario no ofrece como destino los asentamientos propios que pedía el piloto. No se ha investigado si es un hueco de la pantalla o una orden que el piloto da de otra manera.
- **«Diseño a medida».** El formulario tiene más campos que letras y cifras libres: la etiqueta «Resultado previsto» queda sin letra de acceso.
- **Teclas en inglés.** La pantalla «Teclas de esta ventana» enseña los atajos con los nombres de tecla en español.
- **Explorador del universo.** El conductor no sabe bajar por el explorador hasta un sistema concreto, así que `observar` se dio 97 veces directamente al motor. Es un límite de la herramienta, no del juego.
- **Tiempos.** Abrir el formulario «Construir» con los 280 edificios tarda entre 0,3 y 0,8 segundos en este equipo sin mostrar la ventana, casi todo en rellenar la lista. No se ha medido con la ventana visible.

### Editor

- En 21 elementos de Horizontes (tecnologías, componentes y megaestructuras) el formulario devuelve las listas de requisitos en otro orden (`['alfareria', 'albanileria']` pasa a `['albanileria', 'alfareria']`). El significado no cambia, pero guardar ese elemento reordena el archivo.

### Sin verificar

- Nada de esto demuestra lo que dice un lector de pantalla ni cómo suena nada.
- No hubo guerras: el combate, las batallas dirigidas y la paz no se han ejercitado en este frente.
- La compilación con cx_Freeze y el juego compilado no se han tocado aquí.

## Pruebas

- `pytest pruebas -q -m "not lenta"`: todas pasan (tres ejecuciones a lo largo de la sesión, la última con todos los cambios).
- `ruff check` sobre los archivos tocados: limpio.
- Las pruebas lentas no se han ejecutado en este frente.

## Repetir la verificación

```
python herramientas/partida_verificacion_wx.py gestion editor escenarios --muestreo 5 --siempre 10 --salida escenarios.json
python herramientas/partida_verificacion_wx.py principal sin_mod --turnos 2000 --muestreo 10 --siempre 15 --salida principal.json
python herramientas/partida_verificacion_wx.py avanzados --turnos-avanzados 300 --muestreo 20 --siempre 8 --salida avanzados.json
```

`--muestreo 1` da todas las órdenes por la interfaz; cuenta con unos 15 segundos por turno en las eras espaciales. `--semilla` repite una partida principal; sin ella se elige una al azar y se escribe al empezar.

## Seguimiento: flecos de la interfaz

Cerrados después de la verificación (pruebas en `pruebas/test_flecos.py`, `test_editor.py` y `test_interfaz_nativa.py`):

- **Orden de carga de los mods.** La pantalla «Mods» tiene «Cargar antes» y «Cargar después» en las dos interfaces. El orden elegido se guarda en la opción `mods.orden` y las dependencias mandan siempre: si un movimiento no se puede hacer, se dice por qué. Sin orden elegido, la carga es la de antes.
- **Inicios avanzados.** Se puede empezar también en la era intergaláctica y en la de trascendencia: todas las eras son elegibles. Arrancan con cuatro y cinco colonias y se han jugado 30 turnos sin derrumbe. No empiezan con megaestructuras ni dominios.
- **Editor.** Pasar un elemento por el formulario ya no cambia nada: se conserva el orden de las listas de referencias, el orden de las claves y el tipo de los números («4.0» no pasa a «4»). Comprobado con todos los elementos de Horizontes y de los dos mods de ejemplo.
- **«Diseño a medida».** Cuando un formulario agota las letras de sus etiquetas y las cifras, se añade una letra libre entre paréntesis. Revisado con `revisar_teclado` en español y en inglés.
- **Teclas en inglés.** Los atajos configurables se enseñan con los nombres de tecla del idioma («Ctrl+Shift+R», «Ctrl+Enter») y al cambiarlos se pueden escribir en cualquiera de los dos.
- **Mods que faltan.** Al guardar se apunta con la partida el nombre de cada mod y de cada elemento que aporta. Si después se carga sin el mod, se dice «Nombre (de un mod que no está activo)» en lugar del identificador, y el aviso de carga nombra el mod por su nombre. En partidas guardadas antes de este cambio se dice «algo de un mod que no está activo». Solo cubre los nombres que pasan por `textos.nombre` y `nombres_claves.legible`; no se han vuelto a recorrer todas las pantallas con una partida real de Horizontes sin el mod.
