# Pendientes

Lo que queda por hacer, ordenado por prioridad. Solo figura lo que sigue abierto de verdad: lo ya resuelto está en `CHANGELOG.md`, y lo medido, en `VERIFICACION.md`, `EQUILIBRIO.md` y `RENDIMIENTO.md`.

## Prioridad 1

### Prueba manual de accesibilidad y de oído

- **Qué falta:** nadie ha oído todavía los sonidos, la música ni las voces, ni ha usado el juego con NVDA, JAWS o Narrador. Todas las comprobaciones son automáticas.
- **Cómo hacerlo:** seguir `PROTOCOLO_ACCESIBILIDAD.md` en las dos interfaces y en el editor, y apuntar lo que se oiga mal (volumen relativo, pronunciación de las voces, sonidos que se pisan).
- **Hecho cuando:** el protocolo esté recorrido entero con al menos un lector de pantalla y sus hallazgos estén corregidos o apuntados aquí.

## Prioridad 2

### Colonizadoras del gobierno automático en sistemas pobres

- **Qué pasa:** donde los otros mundos del sistema quedan lejos (una luna de un gigante gaseoso, por ejemplo), el gobierno automático insiste con una nave colonizadora cuyos víveres no cubren el viaje: miles de rechazos de `fundar_colonia` por «Autonomía insuficiente». La partida ya no se atasca (ruta «Un mundo volcado en las estrellas»), pero esa civilización llega a las estrellas con una sola colonia.
- **Propuesta:** que el gobierno automático rediseñe la colonizadora con más soporte vital cuando el rechazo sea por autonomía, como ya hace con el delta-v.

### Turno tardío por debajo de 100 ms

- **Qué hay:** el turno tardío medido bajó a la mitad (ver `RENDIMIENTO.md`), pero con más de cien asentamientos en el mundo sigue por encima de 100 ms.
- **Por dónde:** la economía y la logística de cada asentamiento se recalculan enteras cada turno; el siguiente paso es agregar en dominios los asentamientos maduros.

### Campañas con Horizontes tras la versión 0.1.1

- **Qué falta:** medir una campaña entera con Horizontes después de añadir la orden de modernizar, las rutas sin yacimiento y las rutas de era nuevas, y las semillas 101, 202, 303 y 238394757 del juego base.

### «Avanzar 50» en las eras con más sucesos

- **Qué pasa:** con el nivel de serie, el avance de varios turnos completa los 50 en uno de cada cuatro intentos; lo demás lo cortan crisis propias y sucesos con decisión.
- **Propuesta:** dejar que el jugador elija una respuesta de serie para cada clase de suceso («decide mi consejero») y que solo detengan las que no la tengan.

### Ruta de la expedición intergaláctica en campaña

- **Qué pasa:** el gobierno automático entra siempre en la era intergaláctica por megaestructuras. La ruta de la expedición funciona desde un inicio avanzado y por escenario dirigido, pero no se ha visto completa en una campaña entera.

### Caminos de ascensión en campaña

- **Qué pasa:** el gobierno automático tiende ya al camino de su perfil, pero en las campañas medidas solo se ha visto elegir «Continuidad biológica». Los otros cinco están probados por su pantalla con el estado preparado a mano.

### Guerras de la IA: afinado

- **Qué hay:** las civilizaciones belicosas declaran guerras con motivo, avisan antes, toman una parte del vecino y firman la paz. Medido en tres campañas completas (14, 21 y 35 guerras, todas terminadas).
- **Qué falta:** guerras de coalición (aliados que entran), asedios largos y que la dificultad module la agresividad.

### Mods que faltan al cargar

- **Qué pasa:** una partida guardada con un mod que ya no está activo carga y avisa con nombres legibles, pero no se han recorrido todas las pantallas en esa situación con una partida real de Horizontes.

## Prioridad 3

- **Editor de mods:** no usa todavía el orden de carga elegido en el gestor de mods.
- **Inicios intergaláctico y de trascendencia:** empiezan sin megaestructuras ni dominios.
- **Atajos configurables en la interfaz hablada:** hoy solo se cambian en la nativa.
- **Niebla estricta en el espionaje:** los informes de espionaje dan cifras exactas; deberían dar intervalos según la calidad de la red.
- **Reintentos del gobierno automático:** repite cada turno órdenes que el motor rechaza (miles de rechazos en una campaña); no cambia el resultado, pero cuesta tiempo.

## Bloqueado

### Compatibilidad declarada con lectores de pantalla

No se puede declarar hasta hacer la prueba manual de la prioridad 1.

### Prueba real de actualizaciones

Depende de que exista el repositorio público con una versión publicada. El procedimiento está en `PUBLICAR.md`.
