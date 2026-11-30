# Verificación por partida larga: interfaz hablada, contenido base

Informe de la partida larga de verificación jugada por la interfaz hablada (pygame) con el contenido de serie, sin la expansión Horizontes. La otra mitad (interfaz nativa con Horizontes) tiene su propio informe.

## Resumen

- **Estado:** la campaña completa de 2.500 turnos **no se ha terminado**. Se interrumpió en el turno 297 (era antigua) para repetirla cuando acabe el reequilibrio del núcleo. Lo demás (inicios avanzados, hundimiento, mods y servicios) sí se jugó.
- **Jugado:** 11 partidas, 1.121.575 frases revisadas, 32 barridos (5 en inglés) y 45 cargas de partida por pantalla.
- **Guardado:** las 32 comparaciones entre estado guardado y estado cargado salieron idénticas.
- **Órdenes del motor:** 100 de 106 se han dado desde una pantalla y 96 las ha aceptado el motor. Las 10 restantes están explicadas abajo.
- **Fallos:** 19 encontrados y corregidos. Quedan 6 hallazgos sin arreglar, que son decisiones de diseño o de equilibrio.
- **Sin ver:** la trascendencia del jugador (los rivales sí llegaron), la era intergaláctica en estas ejecuciones finales y ninguna partida terminada.

## Partidas jugadas

| Partida | Semilla | Turnos | Era final | Eras (turno de entrada) | Minutos | Teclas | Frases revisadas |
|---|---|---|---|---|---|---|---|
| campana | 939883720 | 297 | antigua | cosmogenesis 0, evolucion 24, primitiva 217, antigua 296 | 7.2 | 115011 | 115763 |
| contemporanea | 618931081 | 221 | interplanetaria | contemporanea 0, orbital 57, interplanetaria 119 | 20.0 | 185933 | 187022 |
| galactica | 880143241 | 401 | galactica | galactica 0 | 19.8 | 174498 | 175662 |
| galactica2 | 43883121 | 61 | galactica | galactica 0 | 5.7 | 98873 | 99538 |
| hundimiento | 1069535064 | 63 | primitiva | antigua 0, primitiva 63 | 0.1 | 6620 | 6751 |
| industrial | 1769646554 | 250 | orbital | industrial 0, contemporanea 93, orbital 197 | 11.5 | 155990 | 156967 |
| interestelar | 1249760887 | 301 | galactica | interestelar 0, galactica 231 | 18.1 | 158262 | 159370 |
| mods | 1782838413 | 40 | antigua | antigua 0 | 2.0 | 58096 | 58477 |
| servicios |  |  |  |  | 1.5 | 50774 | 51049 |
| trascendencia_31 | 31 | 9 | galactica | galactica 0 | 2.0 | 59161 | 59526 |
| trascendencia_7 | 7 | 9 | galactica | galactica 0 | 2.0 | 59970 | 60352 |

- `campana` es la campaña desde la cosmogénesis (mundo natal: luna de un gigante gaseoso), con tres rivales y los siete objetivos de victoria marcados. Interrumpida.
- `galactica`, `galactica2`, `interestelar`, `contemporanea` e `industrial` son inicios avanzados con semilla al azar. `galactica`, `interestelar` y `contemporanea` se interrumpieron antes de sus turnos previstos (500, 450 y 350).
- `trascendencia_7` y `trascendencia_31` se lanzaron para llegar a la trascendencia y se interrumpieron en el turno 9: no cuentan.
- La semilla 238394757 (mundo helado) se descartó para la campaña: ver «Hallazgos sin arreglar».

Lo que se vio:

- **Victorias:** científica, cultural y económica en `galactica` (turnos 19, 102 y 43) y en `interestelar` (235, 238 y 145); científica y económica en `galactica2`. Ninguna termina la partida, como está previsto.
- **Megaestructuras:** hasta 4 megaproyectos del jugador (`interestelar`); se iniciaron, pausaron, reanudaron y desmantelaron por pantalla.
- **Dominios:** se crearon dominios y sectores por pantalla. Cambiar su política, deshacerlos y darles la independencia no se llegó a probar.
- **Trascendencia:** los tres rivales de `galactica` estaban en trascendencia en el turno 401; el jugador pilotado seguía en la era galáctica. No se ha visto ninguna pantalla de la trascendencia del jugador.
- **Retroceso de era:** conseguido por pantalla en `hundimiento` (antigua a primitiva en el turno 63, con 102 habitantes). Hace falta fundar un campamento de 20 colonos y abandonar todo lo demás; con otra semilla (599270850) el campamento creció demasiado deprisa y no hubo retroceso.
- **Derrota:** en una prueba del episodio de guerra el jugador perdió todos sus asentamientos en el turno 20, el juego ofreció continuar con un pueblo heredero y la orden `continuar_como` se dio por pantalla.
- **Guerra dirigida:** batallas dirigidas ronda a ronda en `campana` (3 rondas), `contemporanea` (4), `industrial` (2) y `galactica` (2). La batalla solo se abre si el objetivo tiene defensa; un asentamiento sin guarnición cae sin rondas.
- **Mods:** con `ejemplo_leyes` desactivado, `ejemplo_escenario` queda rechazado por dependencia; exportar, desinstalar e instalar desde ZIP funcionan; una ruta de ZIP que no existe se explica sin romper nada; el escenario del mod se jugó 40 turnos y su ley aparece en la pantalla de leyes.
- **Servicios:** autoguardado en el turno 10 y un segundo archivo; cargar el autoguardado sigue guardando en la ranura de la partida; con el archivo principal truncado la lista lo marca como dañado, se recupera la copia y se dice el aviso; guardar con otro nombre, borrar una ranura, restablecer opciones, «Continuar» y «Salir» funcionan.

## Cobertura

| Qué | Cifra |
|---|---|
| Órdenes del motor dadas por pantalla | 100 de 106 |
| Órdenes aceptadas por el motor desde la pantalla | 96 de 106 |
| Secciones del centro de mando abiertas | 42 |
| Acciones de vista distintas encontradas | 194 |
| Acciones ejecutadas al menos una vez | 186 |
| Opciones de menú distintas elegidas | 571 |
| Frases narradas distintas oídas en partida | 176 de 236 |
| Cambios de opciones del juego (cada uno devuelto a su valor) | 900 |
| Órdenes decididas por el piloto | 19.136 |
| De ellas, dadas por su pantalla | 2.273 |
| Decisiones (sucesos y crisis) atendidas por pantalla | 544 |
| Decisiones dadas directamente al motor | 25 |

El número de secciones que existen en total no se ha contado: 42 son las que llegaron a abrirse.

Órdenes del piloto por pantalla: 2.273 de 19.136 es un muestreo deliberado, no un límite del juego. Con el ajuste final, el robot da por pantalla las 40 primeras de cada tipo y todas las de uno de cada cinco turnos; la mayoría de estas ejecuciones usaron el ajuste anterior, más bajo. El resto van directas por `Sesion.ordenar`.

Órdenes del piloto que no se han podido dar tal cual por pantalla:

- `observar`: el piloto observa sistemas lejanos y la pantalla exige navegar el árbol del explorador hasta ese sistema; el robot no lo hace.
- `lanzar_mision`: la fila de la tabla no coincide con ningún valor de la orden del piloto.
- `fundar_colonia`: el piloto la repite cada turno aunque sea imposible (2.072 rechazos directos); por pantalla se dio 24 veces y el motor las rechazó todas.

### Órdenes sin cubrir

| Orden | Estado | Motivo |
|---|---|---|
| `ordenar_dominio`, `desagregar_dominio`, `conceder_independencia` | Nunca dadas | Necesitan un dominio ya creado. El robot aprendió a insistir tras crear uno en su última versión, y las partidas que la usaban se interrumpieron. |
| `elegir_ascension` | Nunca dada | La pantalla dice siempre «ahora no se puede»: el jugador no llegó a las condiciones. |
| `responder_crisis` | Nunca dada | Ningún barrido coincidió con una crisis que admitiera respuesta. Las crisis que piden decisión sí se atendieron con `decidir`. |
| `continuar_con_descendiente` | Nunca dada en estas ejecuciones | En la campaña final no hubo extinción. En una ejecución anterior se dio 4 veces por la pantalla del ecosistema. |
| `enviar_expedicion_intergalactica` | Dada 4 veces, rechazada | No se ha mirado el motivo. |
| `limpiar_orbita` | Dada 9 veces, rechazada | No se ha mirado el motivo. |
| `recuperar_restos` | Dada 11 veces, rechazada | No se ha mirado el motivo. |
| `fundar_colonia` | Dada 24 veces, rechazada | Ver arriba. |

No se ha escrito ningún escenario dirigido para estas diez. El camino previsto es montar el estado mínimo (un dominio, unos restos, una nave limpiadora) y usar `Robot.insistir`.

Acciones que en los barridos siempre respondieron «ahora no se puede»: `automatizacion/retirar`, `candidatos_colonizacion/explorar_region`, `cercanos/explorar_region`, `ciencia/prototipo`, `ciencia_de_una_era/prototipo`, `crisis/responder`, `ecosistema/continuar` y `rasgos/adoptar`. La última sí se ejecutó con órdenes dirigidas (`adoptar_rasgo` tiene aceptadas por pantalla en la tabla); el recuento de acciones solo mira los barridos.

### Tabla de órdenes

| Orden | Por pantalla, aceptada | Por pantalla, rechazada | Directa (piloto), aceptada | Directa, rechazada |
|---|---|---|---|---|
| abandonar_asentamiento | 45 | 0 | 0 | 0 |
| abortar_mision | 4 | 0 | 0 | 0 |
| activar_edificio | 172 | 0 | 0 | 0 |
| adoptar_gobierno | 29 | 0 | 2 | 0 |
| adoptar_rasgo | 65 | 0 | 103 | 0 |
| agregar_dominio | 2 | 0 | 0 | 0 |
| asignar_gobernador | 21 | 0 | 0 | 0 |
| atacar | 22 | 5 | 0 | 0 |
| blindar_ley | 5 | 32 | 0 | 0 |
| cancelar_obra | 447 | 0 | 2054 | 0 |
| cerrar_ruta | 38 | 9 | 0 | 0 |
| comerciar_interno | 45 | 58 | 0 | 0 |
| compartir_mapas | 12 | 44 | 0 | 0 |
| conceder_autonomia | 79 | 0 | 0 | 0 |
| conceder_independencia | 0 | 0 | 0 | 0 |
| construir | 903 | 109 | 5047 | 1304 |
| construir_nave | 69 | 0 | 53 | 0 |
| construir_prototipo | 34 | 5 | 209 | 34 |
| continuar_como | 5 | 0 | 0 | 0 |
| continuar_con_descendiente | 0 | 0 | 0 | 0 |
| convocar_elecciones | 3 | 371 | 0 | 0 |
| crear_diseno | 21 | 16 | 7 | 0 |
| crear_politica | 21 | 0 | 0 | 0 |
| crear_ruta | 21 | 25 | 26 | 11 |
| crear_sector | 3 | 0 | 0 | 0 |
| decidir | 544 | 33 | 1 | 24 |
| decidir_ronda | 12 | 1 | 0 | 0 |
| declarar_guerra | 24 | 0 | 0 | 0 |
| dejar_de_investigar | 31 | 0 | 0 | 0 |
| derogar_ley | 32 | 0 | 0 | 0 |
| desagregar_dominio | 0 | 0 | 0 | 0 |
| descartar_hallazgo | 8 | 0 | 0 | 0 |
| desguazar_nave | 5 | 4 | 0 | 0 |
| desmantelar | 47 | 0 | 0 | 0 |
| desmantelar_megaestructura | 14 | 0 | 0 | 0 |
| devolver_deuda | 24 | 0 | 0 | 0 |
| editar_politica | 21 | 0 | 0 | 0 |
| elegir_ascension | 0 | 0 | 0 | 0 |
| elegir_cuna | 3 | 0 | 0 | 0 |
| enviar_ayuda | 38 | 2 | 0 | 0 |
| enviar_expedicion_intergalactica | 0 | 4 | 0 | 0 |
| especializar | 3 | 4 | 0 | 0 |
| espiar | 8 | 161 | 0 | 0 |
| estudiar_hallazgo | 5 | 4 | 0 | 0 |
| evacuar_colonia | 2 | 4 | 0 | 0 |
| evaluar_destino | 71 | 0 | 0 | 0 |
| explorar_region | 1 | 11 | 0 | 0 |
| fijar_carga_ruta | 38 | 12 | 0 | 0 |
| fijar_gasto | 164 | 0 | 555 | 0 |
| fijar_impuestos | 24 | 0 | 0 | 0 |
| fijar_objetivos | 641 | 0 | 0 | 0 |
| fijar_postura | 35 | 0 | 0 | 0 |
| fijar_prioridad | 241 | 0 | 0 | 0 |
| fijar_reparto_ciencia | 86 | 0 | 0 | 0 |
| fijar_sector | 10 | 0 | 0 | 0 |
| fomentar_adopcion | 7 | 0 | 0 | 0 |
| fortificar | 35 | 17 | 0 | 0 |
| fundar_asentamiento | 19 | 0 | 1 | 0 |
| fundar_colonia | 0 | 24 | 22 | 2072 |
| imponer_sanciones | 21 | 17 | 0 | 0 |
| industrializar | 36 | 108 | 193 | 2048 |
| iniciar_megaproyecto | 26 | 5 | 0 | 0 |
| interrumpir_ruta | 36 | 12 | 0 | 0 |
| investigar | 215 | 0 | 279 | 0 |
| lanzar_mision | 3 | 23 | 28 | 739 |
| licenciar | 18 | 23 | 0 | 0 |
| limpiar_orbita | 0 | 9 | 0 | 0 |
| mejorar_relaciones | 11 | 41 | 0 | 0 |
| migrar | 3 | 2 | 0 | 0 |
| modificar_diseno | 15 | 0 | 0 | 0 |
| mover_ejercito | 31 | 4 | 0 | 0 |
| negociar_con_grupo | 25 | 0 | 0 | 0 |
| nombrar_pueblo | 18 | 0 | 0 | 0 |
| observar | 70 | 48 | 42 | 0 |
| ordenar_dominio | 0 | 0 | 0 | 0 |
| pausar_megaproyecto | 10 | 8 | 0 | 0 |
| pedir_credito | 24 | 0 | 0 | 0 |
| perder_rasgo | 4 | 0 | 0 | 0 |
| planificar_mision | 2 | 43 | 0 | 0 |
| preparar_crisis | 2 | 0 | 0 | 0 |
| priorizar_obra | 107 | 0 | 283 | 0 |
| promulgar_ley | 104 | 0 | 5 | 0 |
| proponer | 52 | 11 | 43 | 0 |
| proponer_paz | 18 | 8 | 0 | 0 |
| proteger_habitat | 104 | 0 | 0 | 0 |
| reanudar_megaproyecto | 15 | 0 | 0 | 0 |
| reclutar | 60 | 41 | 0 | 0 |
| reconvertir_nave | 3 | 4 | 0 | 0 |
| recuperar_restos | 0 | 11 | 0 | 0 |
| reformar | 25 | 0 | 0 | 0 |
| reforzar_colonia | 1 | 32 | 62 | 0 |
| rendirse | 4 | 0 | 0 | 0 |
| renombrar_asentamiento | 42 | 0 | 0 | 0 |
| reparar | 52 | 284 | 255 | 2076 |
| reprimir | 5 | 229 | 0 | 0 |
| responder_crisis | 0 | 0 | 0 | 0 |
| responder_propuesta | 38 | 0 | 0 | 0 |
| restablecer_ruta | 36 | 0 | 0 | 0 |
| restaurar_habitat | 17 | 22 | 0 | 0 |
| retirar_diseno | 19 | 0 | 0 | 0 |
| retirarse | 51 | 0 | 0 | 0 |
| revocar_politica | 20 | 0 | 0 | 0 |
| romper_tratado | 24 | 0 | 0 | 0 |
| simbiosis | 1 | 38 | 0 | 0 |
| terraformar | 30 | 0 | 0 | 0 |
| trasladar_poblacion | 31 | 11 | 0 | 0 |

### Secciones abiertas (veces)

asentamientos (2824), automatizacion (54), avisos (264), batallas (62), candidatos_colonizacion (167), ciencia (1587), ciencia_arbol (26), ciencia_panorama (23), clima (3), colonias (861), crisis (82), cronologia (24), decisiones (1), diplomacia (300), disenos (108), dominios (181), ecologia (574), economia (199), ecosistema (73), estadisticas (20), explorador (712), gobierno (409), grupos (70), guerras (47), guia (27), habitats (64), hallazgos (87), leyes (817), megaproyectos (22), militar (387), misiones (105), modificadores (22), naves (402), objetivos (20), progreso_era (21), propuestas (85), pueblos (18), rasgos (122), rutas (160), situacion (27), territorio (202), tratados (47)

## Fallos encontrados y corregidos

1. **Primer arranque.** El formulario de «Antes de empezar» fallaba al aceptarlo («Ha ocurrido un error») porque guardaba el género como número y la opción pide texto. No se guardaba que ya se había preguntado, así que volvía a salir en cada arranque. `presentacion/aplicacion.py`.
2. **Hacienda con claves internas.** «Gastos del último turno: gasto_administracion 25, importaciones 6, logistica 1». `vistas_economia.py`.
3. **Prioridades de trabajo con identificadores.** «Prioridades fijadas a mano: alfar 10, campamento_lenadores 10». `vistas_asentamientos.py`.
4. **Avisos de suministro.** En inglés salían en español, y con «Motivo: colapso_logistico». Ahora cada motivo de corte de ruta tiene su frase y uno desconocido no enseña su clave. `nucleo/sistemas/logistica.py`.
5. **Frases unidas del núcleo.** El traductor partía por cada punto y por cada dos puntos y no encontraba las plantillas que el catálogo trae enteras. Ahora busca el tramo más largo. `presentacion/textos.py`.
6. **Textos que el extractor no recogía.** «En {lugar} se termina {edificio}.» (el aviso más frecuente del juego), «{pueblo} descubre {tec}.», etiquetas de factores («Radiación», «Mapas», «Belicosidad»...) y textos de respaldo de las condiciones de era. Cuatro reglas nuevas en `herramientas/i18n/extraer.py`.
7. **Nombres de una sola palabra sin traducir.** Tipos de asentamiento, partidas de gasto, tipos de ruta, medios, prioridades de aviso y nombres de las voces: en inglés se veían en español.
8. **Claves pasadas tal cual a la traducción.** Categoría de edificio («Mina (extraccion)», también en español y sin tilde), ámbito de las leyes, tipo de decisión, tipo de galaxia, medio de una región, grupo de un rasgo, alcance de una megaestructura, tipos de transporte y motivos de guerra («promesa_rota, amenaza» en la confirmación de declarar la guerra). 16 sitios en 6 vistas, más nombres nuevos en `nombres_claves.py`.
9. **Clase de estrella.** «estrella de clase enana_blanca / gigante_roja» en el explorador.
10. **Tipo de asentamiento al crecer.** «ya es metropolis» en español y «is now a pueblo» en inglés.
11. **Listas de recursos dentro de una frase.** «Le falta Agua, Alimento» en inglés; ahora se traduce nombre a nombre.
12. **Región de asentamientos fuera del mundo natal.** La tabla de asentamientos enseñaba «cue:0:0:1».
13. **`abortar_mision` rompía.** Lanzaba una excepción con misiones sin plan de viaje y el jugador oía «error interno». `nucleo/sistemas/misiones.py`.
14. **Opciones sin ayuda.** 23 opciones no tenían texto para F1, aunque el formulario anuncia «F1 lo explica». También «Empezar a jugar en dos minutos». `config.py`.
15. **Punto doble.** Al leer filas y opciones que acaban en punto se decía «interrumpida.. 6 de 8». `juego/menus.py`.
16. **Reglas de la partida.** Los mods salían como `identificador@versión`; ahora con su nombre.
17. **Restablecer opciones.** Borraba el nombre del jugador y la última partida, y hacía reaparecer el formulario del primer arranque.
18. **«Continuar» perdía turnos.** Al volver al menú el juego guarda en el autoguardado, pero «Continuar» cargaba el último guardado a mano. Ahora sigue desde el autoguardado si es de la misma partida y va más adelantado.
19. **Avance de varios turnos.** La opción «qué avisos detienen el avance» quedaba congelada al crear la partida. `presentacion/sesion.py`.

Regresiones: `pruebas/test_verificacion.py` (10 pruebas). Traducción: 148 textos nuevos al inglés (algunos son de otros frentes que estaban pendientes); el catálogo queda completo (7.981 de 7.981 al cerrar este informe).

Los fallos 1 a 16 y el 19 se corrigieron antes de las ejecuciones finales, que ya no los muestran. El 17 y el 18 se comprobaron en la sesión de servicios.

## Hallazgos sin arreglar

1. **El avance de varios turnos y el automático casi no avanzan.** Con la opción de serie se detienen ante cualquier aviso importante, y los hay en el 77 % de los turnos en la era antigua (115 de 150), el 96 % en la contemporánea y el 95 % en la interestelar. «Avanzar cincuenta turnos» avanzó 1 o 2 en seis intentos seguidos. Lo que más interrumpe: propuestas diplomáticas (78 en 150 turnos, a menudo la misma repetida), «descubre tal tecnología» (84 en 100 turnos en la contemporánea) y escasez grave. Con «solo los críticos», en la era antigua quedan avisos críticos en el 22 % de los turnos y decisiones en el 37 %. Es una decisión de diseño: bajar a normal los descubrimientos propios y las propuestas repetidas, o cambiar el valor de serie.
2. **El mundo helado se atasca en la evolución.** De 10 semillas al azar, 4 cayeron en el mundo helado y 3 de ellas no salieron de la fase biológica en 700 turnos con el jugador automático (633581185, 922265819 y 546789833); la semilla 238394757 tampoco en 1.500. El linaje adopta rasgos mentales, su población cae a 2, se extingue y el descendiente vuelve atrás. Los otros seis mundos pasaron en 200 a 251 turnos.
3. **El jugador pilotado se queda atrás en la era galáctica.** En `galactica`, turno 401, los tres rivales estaban en trascendencia y el jugador seguía en galáctica. No se ha investigado si es el piloto, las decisiones que el robot toma al azar o la semilla.
4. **Atacar un asentamiento sin defensa no abre batalla dirigida** aunque se marque «dirigir yo la batalla». Es coherente, pero el jugador no recibe ninguna explicación.
5. **El retroceso de era es casi inalcanzable jugando.** Solo la era antigua lo tiene por población (menos de 120 habitantes); las demás piden perder tecnologías.
6. **El piloto repite órdenes imposibles.** `fundar_colonia` rechazada 2.072 veces en estas partidas.

## Avisos del registro que son esperados

- «Mod ejemplo_escenario rechazado: le falta el mod ejemplo_leyes» (se desactivó a propósito).
- «No se puede leer ... Servicios.omni» y «Partida recuperada de la copia» (el archivo se truncó a propósito). El robot ve el mensaje antes de que el registro le quite la ruta; se comprobó aparte que `registro.anonimizar` deja solo el nombre del archivo.
- «MARCA DEL JUGADOR» (F12).
- Dos tareas de red fallidas por estar sin conexión.

Fuera de estos, las ejecuciones finales no dejaron ningún problema: ni huecos sin rellenar, ni claves internas, ni español en inglés, ni excepciones.

## Cómo se ha jugado

El conductor es `herramientas/partida_verificacion.py`. No llama al motor para jugar: crea la aplicación hablada en modo de pruebas (sin ventana, sin tarjeta de sonido y con la voz muda) y la maneja pulsando teclas, como las pruebas de `pruebas/test_interfaz_hablada.py`. Los datos del jugador van a una carpeta temporal (`OMNIGENESIS_DATA`), así que no toca partidas ni opciones reales.

- **Menú principal.** Recorre todas sus opciones salvo jugar y salir: opciones (cada una se cambia y se devuelve a su valor), aprender los sonidos, mods, componentes y actualizaciones sin red, ayuda, tutoriales, voces y acerca de. Los programas externos (navegador, editor) y la red están sustituidos por contadores.
- **Partida.** La crea con el formulario de partida nueva. Cada turno pide las órdenes al piloto del núcleo (`omnigenesis/nucleo/piloto.py`; en la fase biológica, la misma regla que `partida_automatica.py`) y las da por su pantalla: abre la sección, elige la fila, rellena el formulario y acepta. Comprueba que la orden que sale de la pantalla es la que se quería.
- **Barridos.** Al entrar en cada era y cada cierto número de turnos guarda con F6, abre todas las secciones, lee tablas, columnas y detalles, ejecuta cada acción (primero con los valores de serie del formulario y después variándolos) y, para las órdenes que el motor aún no ha aceptado desde una pantalla, insiste fila a fila. Al terminar carga la partida guardada desde la pantalla de partidas y compara el estado cargado con el guardado, campo a campo. Los barridos son ramas: no alteran la campaña. Uno de cada tres se hace en inglés, cambiando el idioma en la pantalla de opciones.
- **Episodios.** Guerra (declarar, reclutar, fortificar, atacar dirigiendo la batalla ronda a ronda, posturas, retirada, paz o rendición), hundimiento (para ver el retroceso de era), gestor de mods con los dos mods de ejemplo y una sesión de servicios (guardado, autoguardado, copia de seguridad, borrar, continuar, opciones, restablecer y salir).
- **Vigilancia.** Todo lo que se dice pasa por un revisor: huecos `{x}` sin rellenar, marcas de género sin resolver, claves internas, identificadores, textos vacíos, opciones y acciones sin ayuda, español estando en inglés y cualquier aviso o error que llegue al registro. En inglés se apunta además cada texto que se pide al catálogo y no está.

Para repetirlo:

```
python herramientas/partida_verificacion.py campana --turnos 2500 --semilla 939883720 --barrido-cada 150 --segundos-barrido 75 --episodios --victorias cientifica,cultural,diplomatica,economica,ecologica,militar,supervivencia
python herramientas/partida_verificacion.py campana --inicio galactica --turnos 500 --barrido-cada 100 --episodios --sin-menu
python herramientas/partida_verificacion.py campana --inicio antigua --hundimiento --semilla 1069535064 --sin-menu
python herramientas/partida_verificacion.py mods
python herramientas/partida_verificacion.py servicios
```

Cada ejecución escribe `informe.json` en `build/verificacion/<nombre>` (carpeta que no se sube).

## Límites de esta verificación

- Nada se ha oído: la voz va muda y no hay tarjeta de sonido. Se comprueba qué se dice y qué sonido se pide, no cómo suena.
- No se ha usado ningún lector de pantalla real.
- La ventana de pygame no se abre: no se comprueba lo que pinta.
- La red está cortada a propósito: actualizaciones y componentes solo se prueban hasta el mensaje de «no se ha podido conectar».
- El editor de mods no se abre (es otro programa).

## Seguimiento: el avance de varios turnos y las órdenes que faltaban

### El avance de varios turnos y el automático

La verificación midió que «avanzar cincuenta» avanzaba uno o dos turnos. Causas encontradas:

- Cualquier decisión pendiente, también una ya avisada, cortaba el avance turno tras turno.
- Un problema que dura (una escasez grave) repetía su aviso importante cada turno.
- Las noticias de lo que el propio jugador encarga (una técnica descubierta, una colonia fundada) eran avisos importantes.
- Las crisis de los otros pueblos llegaban al jugador como avisos críticos.
- Cada crisis propia detenía dos veces seguidas: el último aviso previo era crítico y, al turno siguiente, el estallido.

Qué hace ahora el motor (`nucleo/simulacion.py`: `_anotar_episodios`, `detienen`, `avanzar`):

- **Episodios.** Un aviso solo es novedad el turno en que empieza. Se identifica por su texto, su lugar y los huecos que no son cifras; sigue siendo el mismo episodio mientras se repita con menos de 12 turnos de separación. Un problema crítico que no cede vuelve a detener cada 50 turnos. La memoria se guarda con la partida.
- **Noticias.** Los textos de `simulacion.INFORMATIVOS` (técnicas, fin de una crisis, colonia fundada, fase de megaestructura) se dicen y quedan en la crónica como importantes, pero no detienen. Una prueba comprueba que esos textos siguen existiendo en el núcleo.
- **Lo ajeno.** Un aviso sobre un asentamiento de otro pueblo no detiene.
- **Decisiones.** Una decisión detiene el turno en que aparece, según el nivel elegido. Después ya no: los sucesos se resuelven según la costumbre al vencer su plazo y las crisis al terminar. La extinción del linaje y la derrota detienen siempre.
- **Crisis.** El último aviso previo pasa a ser importante (conserva su sonido de crítico); lo crítico es el estallido.
- **Opción.** «Qué detiene el avance de varios turnos» tiene cinco niveles: cualquier aviso; lo importante que empieza, las decisiones y lo crítico; solo lo crítico que empieza y las crisis que piden decidir (de serie); solo las decisiones; nada. Se lee en cada avance, no al crear la partida.
- **Lo que se dice.** Al detenerse: turno, cuántos turnos de los pedidos y el aviso que lo causó, sin repetirlo en el resumen. Al completar: «Han pasado los N turnos sin nada que te detenga», los avisos más importantes y el recuento por categorías.
- El avance automático (F10) usa el mismo criterio.

Porcentaje de turnos que detendrían el avance, con el jugador automático, tres rivales y partida pacífica:

| Partida | Era | Turnos | Antes | Nivel 2 | Nivel 3 (de serie) | Solo decisiones |
|---|---|---|---|---|---|---|
| Semilla 7, desde cosmogénesis | primitiva | 75 | 68 % | 41 % | 4 % | 30 % |
| | antigua | 90 | 86 % | 57 % | 11 % | 40 % |
| | industrial | 116 | 87 % | 47 % | 5 % | 39 % |
| | contemporánea | 153 | 88 % | 44 % | 7 % | 32 % |
| Semilla 31, desde antigua | antigua | 104 | 75 % | 44 % | 4 % | 32 % |
| | industrial | 122 | 79 % | 48 % | 6 % | 33 % |
| | contemporánea | 74 | 83 % | 45 % | 9 % | 28 % |
| Semilla 939883720, desde contemporánea | contemporánea | 61 | 91 % | 50 % | 9 % | 39 % |
| | orbital | 62 | 96 % | 58 % | 8 % | 30 % |
| | interplanetaria | 38 | 92 % | 50 % | 15 % | 31 % |
| | interestelar | 89 | 94 % | 41 % | 2 % | 34 % |

Lectura: con el nivel de serie el avance recorre de media entre 7 y 50 turnos antes de detenerse, según la era. «Avanzar cincuenta» **no** se completa la gran mayoría de las veces en las eras con más crisis: lo que queda son crisis propias que estallan (una cada 10 a 25 turnos), y eso es frecuencia de crisis, que es equilibrio y no se ha tocado aquí. Con «nada» se completa siempre. Los sucesos con decisión llegan en uno de cada tres turnos: por eso los niveles que se detienen ante toda decisión avanzan poco.

### Órdenes que la partida larga no dio

Escenarios dirigidos en `pruebas/test_verificacion_ordenes.py`: cada orden se da por la acción de su vista (disponibilidad, campos, confirmación) y se comprueba el efecto.

| Orden | Pantalla | Resultado |
|---|---|---|
| `ordenar_dominio` | Dominios, «Cambiar su política» | Aceptada |
| `desagregar_dominio` | Dominios, «Volver a gobernarlo asentamiento a asentamiento» | Aceptada; reaparece el asentamiento y la población se conserva |
| `conceder_independencia` | Dominios, «Conceder la independencia» | Aceptada; nace una facción nueva en paz |
| `elegir_ascension` | Caminos de trascendencia, «Elegir este camino» | Aceptada con la era, las técnicas y el coste preparados a mano |
| `responder_crisis` | Crisis, «Elegir la respuesta» | Aceptada; solo se responde una vez |
| `continuar_con_descendiente` | Ecosistema, «Continuar la partida con este linaje» | Aceptada tras extinguirse el linaje propio |

Ninguna pantalla falló y no hubo que corregir ninguna. Los escenarios preparan el estado a mano (colonia en otro sistema, era de trascendencia, crisis desencadenada, linaje extinguido): demuestran que la pantalla funciona, no que una partida normal llegue hasta ahí.
