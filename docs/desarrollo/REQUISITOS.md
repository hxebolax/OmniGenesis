# Matriz de cumplimiento de la especificación

Estado real de cada apartado de la especificación maestra a fecha de la versión 0.1.0. El alcance original no cambia: lo que no está hecho sigue siendo un objetivo.

## Cómo leer el estado

- **Implementado**: tiene lógica real, está integrado y tiene pruebas automáticas que pasan.
- **Parcial**: funciona en parte; se dice qué falta.
- **Pendiente**: no está hecho.
- **Bloqueado**: no se puede completar sin algo externo, como una prueba manual.

«Prueba» nombra el archivo de `pruebas` que lo respalda. Que una prueba automática pase no equivale a haberlo comprobado con un lector de pantalla real.

## Criterios de aceptación A a L

| Criterio | Estado | Respaldo |
|---|---|---|
| A. Colonia, suministros, ruta interrumpida y recuperación | Implementado | `test_logistica.py`, criterio A |
| B. Una tecnología exige investigación e industria y no crea instalaciones | Implementado | `test_tecnologia.py` y `test_infraestructura.py`, criterio B |
| C. Adaptación con compensaciones y cambio ambiental | Implementado | `test_biologia.py`, criterio C |
| D. Nave insuficiente no completa la misión y se explica | Implementado | `test_misiones.py`, criterio D |
| E. Un tratado altera relaciones y comercio; romperlo deja huella | Implementado | `test_diplomacia.py`, criterio E |
| F. El gobernador respeta presupuesto, permisos y prioridades | Implementado | `test_automatizacion.py`, criterio F |
| G. Cambiar de era conserva entidades sin duplicar | Parcial | Agregación en dominios probada en `test_dominios.py`; la transición biológica a social está implementada en `sistemas/eras.py`, pero su prueba propia (`test_eras.py`) está pendiente |
| H. Guardar y cargar conserva el estado; determinismo | Parcial | Ida y vuelta y huella en `test_cimientos.py`; determinismo probado por sistema; falta la prueba de repetición de una campaña completa |
| I. Un jugador sin visión puede hacerlo todo con teclado | Parcial y bloqueado | Las dos interfaces se prueban con teclas simuladas (`test_interfaz_hablada.py`, `test_interfaz_nativa.py`) y toda orden tiene pantalla (`test_vistas_a.py`, `test_vistas_b.py`, `test_vistas_c.py`); falta la prueba manual con NVDA y JAWS |
| J. Un mod inválido se rechaza con diagnóstico | Implementado | `test_cimientos.py`, `test_gestor_mods.py` |
| K. Partida pacífica hasta lo interestelar; derrota local recuperable | Parcial | Recuperación probada en `test_conflictos.py` y `test_colonizacion.py`; la campaña pacífica completa no está demostrada todavía |
| L. Interfaz receptiva y avisos revisables | Parcial | Avisos con historial y filtros implementados; tareas largas en hilos; falta medir la latencia con universos grandes |

## Apartados 1 a 3: misión, referentes y visión

| Requisito | Estado | Respaldo |
|---|---|---|
| Juego implementado, no solo propuesto | Parcial | El juego arranca y se juega; equilibrio en ajuste |
| Matriz de trazabilidad de referentes | Implementado | `TRAZABILIDAD.md`, con el aviso de que no se han consultado las fuentes |
| Partida persistente sin reinicios | Implementado | `sistemas/eras.py` |
| Varios puntos de inicio | Implementado | `creacion.py`; los inicios avanzados necesitan pulido en eras espaciales |
| Derrota local no es el final | Implementado | `sistemas/victoria.py`, `test_vistas_b.py` |
| Sin camino único ni especie humanoide obligatoria | Implementado | Rutas de era alternativas; especies acuáticas, aéreas, sintéticas y exóticas en los datos |

## Apartado 4: eras

| Era | Estado | Nota |
|---|---|---|
| Cosmogénesis y abiogénesis | Implementado | `test_biologia.py` |
| Evolución biológica | Implementado | `test_biologia.py` |
| Sociedades primitivas | Parcial | Sistemas implementados; ritmo en ajuste |
| Antiguas y medievales | Parcial | Sistemas implementados; equilibrio probado solo en un escenario |
| Industrialización | Parcial | Contenido y sistemas presentes; campaña no demostrada de punta a punta |
| Contemporánea | Parcial | Igual |
| Orbital | Parcial | Misiones, satélites y basura orbital probados por sistema |
| Interplanetaria | Parcial | Colonias, hábitats y terraformación probados por sistema |
| Interestelar | Parcial | Sondas, naves generacionales y contacto probados por sistema |
| Galáctica | Parcial | Sectores, megaestructuras y federaciones probados por sistema |
| Intergaláctica | Parcial | Dominios, retardo y divergencia probados por sistema |
| Trascendencia | Parcial | Caminos de ascensión probados por sistema |

Lo común a todas: las condiciones de transición están declaradas en datos con rutas alternativas y retroceso. Falta demostrar con una campaña automática que todas las eras son alcanzables y un escenario de prueba verificable por era.

## Apartado 5: sistemas transversales

| Sistema | Estado | Respaldo |
|---|---|---|
| 5.1 Universo y cartografía | Implementado | `test_universo.py`, `test_exploracion.py` |
| 5.2 Biología y población | Implementado | `test_biologia.py`, `test_poblacion.py` |
| 5.3 Ecología | Implementado | `test_ecologia.py` |
| 5.4 Economía | Implementado | `test_economia.py`, con conservación durante cien turnos |
| 5.5 Infraestructura | Implementado | `test_infraestructura.py` |
| 5.6 Ciencia y tecnología | Implementado | `test_tecnologia.py`; costes entre ramas por alinear |
| 5.7 Sociedad y política | Implementado | `test_politica.py` |
| 5.8 Diplomacia | Implementado | `test_diplomacia.py` |
| 5.9 Exploración | Implementado | `test_exploracion.py` |
| 5.10 Ingeniería y transporte espacial | Implementado | `test_ingenieria.py`, `test_misiones.py` |
| 5.11 Conflictos | Parcial | `test_conflictos.py`; falta la pantalla para dirigir batallas por rondas |
| 5.12 Colonización | Implementado | `test_colonizacion.py` |
| 5.13 Megaestructuras | Implementado | `test_megaestructuras.py` |
| 5.14 Crisis y resiliencia | Implementado | `test_crisis.py` |
| 5.15 Historia y narrativa | Implementado | Cronología, nombres procedurales y exportación; `test_vistas_c.py` |

## Apartado 6: inteligencia artificial y automatización

| Requisito | Estado | Respaldo |
|---|---|---|
| Agentes con objetivos e información parcial | Implementado | `test_ia.py`, con prueba de que no usa lo no conocido |
| Bonificaciones declaradas | Implementado | `creacion.descripcion_dificultad` |
| IA en todos los sistemas | Parcial | Colonización, megaproyectos y legislación de la IA en integración |
| Delegación con límites, vista previa e historial | Implementado | `test_automatizacion.py` |
| Sin servicios de IA generativa externos | Implementado | No se usa ninguno |

## Apartado 7: tiempo y escala

| Requisito | Estado | Respaldo |
|---|---|---|
| Motor desacoplado de la interfaz | Implementado | `simulacion.py` |
| Turnos, pausa y avance de varios turnos | Implementado | `aplicacion.pasar_turno` |
| Avance automático con velocidad | Pendiente | Opción declarada sin efecto |
| Calendario sin desbordamientos | Implementado | Enteros de Python |
| Interrupciones configurables | Implementado | `Motor.avanzar` |
| Victorias opcionales | Implementado | `sistemas/victoria.py`, `victorias.json` |

## Apartado 8: accesibilidad

| Requisito | Estado | Respaldo |
|---|---|---|
| Todo con teclado y sin gráficos | Implementado | Pruebas de las dos interfaces |
| Controles nativos | Implementado | Interfaz nativa en `omnigenesis/wx` |
| Compatibilidad con NVDA y JAWS | Bloqueado | Requiere la prueba manual de `PROTOCOLO_ACCESIBILIDAD.md`; no se afirma |
| Explorador jerárquico textual | Implementado | `vistas_universo.py` |
| Árbol tecnológico textual con búsqueda | Implementado | `vistas_ciencia.py` |
| Avisos con prioridad, agrupación e historial | Implementado | `vistas_general.py` |
| Voz, síntesis y audio separados | Implementado | Buses de volumen en `audio` |
| Atajos configurables | Parcial | Configurables en la interfaz nativa; fijos en la hablada |
| Tutorial y ayuda contextual | Parcial | Ayuda en cada opción, guía «Qué hacer ahora», hitos narrados y tutoriales paso a paso (`aplicacion.tutoriales`, `test_pulido.py`); falta una guía por era |
| Localización español e inglés | Parcial | Mecanismo y manuales listos; la traducción de los textos del juego al inglés está en curso |
| Pruebas automáticas de foco, nombres y comandos | Parcial | Revisión de teclado y pruebas de interfaz; cobertura por completar |
| Protocolo manual con lectores reales | Implementado como documento | `PROTOCOLO_ACCESIBILIDAD.md`; sin ejecutar |

## Apartado 9: arquitectura

| Requisito | Estado | Respaldo |
|---|---|---|
| Python 3 con versión documentada | Implementado | Python 3.15, `ADR.md` |
| Decisiones en ADR | Implementado | `ADR.md` |
| Capas separadas y núcleo sin interfaz | Implementado | `ARQUITECTURA.md` |
| Tipado, docstrings en español y tabulaciones | Implementado | `ruff` y revisión |

## Apartado 10: datos, mods y editores

| Requisito | Estado | Respaldo |
|---|---|---|
| Contenido separado y validado | Implementado | `datos.py`, `ESQUEMAS.md` |
| Mods declarativos con dependencias y conflictos | Implementado | `test_cimientos.py`, `test_gestor_mods.py` |
| Gestor accesible de mods | Implementado | `aplicacion.mods` |
| Sin ejecución de código de terceros | Implementado | Los mods son solo datos |
| Editores accesibles | Parcial | Editor en `omnigenesis/editor`, en finalización |
| Guardados con versión y mods | Implementado | `persistencia.py` |
| Descargas con autorización y verificación | Implementado | `test_actualizador.py`, `test_componentes.py` |

## Apartado 11: persistencia

| Requisito | Estado | Respaldo |
|---|---|---|
| Guardado manual, automático y ranuras | Implementado | `sesion.py`, `persistencia.py` |
| Copias de seguridad y recuperación | Implementado | `test_cimientos.py` |
| Escritura atómica y comprobación de corrupción | Implementado | `test_cimientos.py` |
| Migraciones versionadas | Parcial | Mecanismo listo; aún no hay ninguna migración que probar |
| Reproducción determinista | Parcial | `Motor.reproducir`; falta su prueba de campaña |

## Apartado 12: rendimiento

| Requisito | Estado | Respaldo |
|---|---|---|
| Agregación y generación bajo demanda | Implementado | `universo.py`, `sistemas/dominios.py` |
| Presupuestos y perfiles de referencia medidos | Pendiente | `RENDIMIENTO.md` aún no existe; solo hay una medida suelta de unos 2 ms por turno en una civilización inicial |
| Tareas pesadas cancelables | Implementado | `modelo.Tarea` |

## Apartados 14 a 16: plan, pruebas y entregables

| Requisito | Estado | Respaldo |
|---|---|---|
| Backlog con prioridades | Implementado | `BACKLOG.md` |
| Pruebas unitarias y de integración | Implementado | Carpeta `pruebas` |
| Simulaciones prolongadas | Parcial | Por sistema; la campaña larga está pendiente |
| Análisis estático | Implementado | `ruff` |
| Documentación, manual, atajos y registro de cambios | Implementado | `data/docs`, `README.md`, `CHANGELOG.md` |
| Distribución para Windows | Pendiente | Las herramientas de compilación existen; aún no se ha compilado ni ejecutado el resultado |
| Tabla de sistemas | Implementado | `SISTEMAS.md` |
