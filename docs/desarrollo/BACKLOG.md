# Pendientes

Lo que queda por hacer, ordenado por prioridad. Solo figura lo que sigue abierto de verdad: lo ya resuelto está en `CHANGELOG.md`, y lo medido, en `VERIFICACION.md`, `EQUILIBRIO.md` y `RENDIMIENTO.md`.

## Prioridad 1

### Prueba manual de accesibilidad y de oído

- **Qué falta:** nadie ha oído todavía los sonidos, la música ni las voces, ni ha usado el juego con NVDA, JAWS o Narrador. Todas las comprobaciones son automáticas.
- **Cómo hacerlo:** seguir `PROTOCOLO_ACCESIBILIDAD.md` en las dos interfaces y en el editor, y apuntar lo que se oiga mal (volumen relativo, pronunciación de las voces, sonidos que se pisan).
- **Hecho cuando:** el protocolo esté recorrido entero con al menos un lector de pantalla y sus hallazgos estén corregidos o apuntados aquí.

### Ritmo irregular entre eras

- **Qué pasa:** según la semilla, una misma era dura muy distinto. La interplanetaria va de 25 a más de 700 turnos y la interestelar de 84 a 839. No bloquea la partida (no hay límite de tiempo), pero alarga algunas campañas.
- **Causa conocida:** las eras espaciales dependen de que exista un destino colonizable al alcance de las naves del momento; cuando el sistema natal no lo tiene, se entra por la ruta de hábitats orbitales, que es más lenta.
- **Hecho cuando:** en las diez semillas de control ninguna era social dure más de 400 turnos con el gobierno automático.

### Rendimiento de los turnos tardíos

- **Qué pasa:** un turno cuesta 8 ms en la era antigua y entre 200 y 260 ms en la trascendencia con tres rivales. «Avanzar 50» tarda entonces más de diez segundos.
- **Por dónde:** el gobierno automático de cada rival recorre todos sus asentamientos cada turno; se puede repartir en tandas y cachear lo que no cambia. Perfiles en `RENDIMIENTO.md`.
- **Hecho cuando:** el turno tardío medio baje de 100 ms con tres rivales.

## Prioridad 2

### Modernizar edificios

- **Qué falta:** no hay una orden para sustituir un edificio antiguo por su sucesor. Hoy se desmantela y se construye de nuevo, y el gobierno automático no desmantela: las capitales maduras arrastran edificios parados.
- **Propuesta:** orden `modernizar` (edificio, sucesor) que devuelva parte de los materiales y conserve los trabajadores, con su acción en la pantalla del asentamiento y su uso por el gobierno automático.

### Alternativas renovables a gas, petróleo y tierras raras

- **Qué pasa:** al agotarse, sus yacimientos conservan una veta pobre que rinde poco para siempre, así que la partida nunca se cierra, pero no hay un edificio que los produzca sin yacimiento (sí lo hay para metales, agua, madera y uranio; el combustible y los plásticos tienen ruta biológica).
- **Hecho cuando:** cada recurso imprescindible tenga un edificio que lo obtenga sin yacimiento, aunque sea caro.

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
