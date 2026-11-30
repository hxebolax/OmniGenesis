# Matriz de trazabilidad de referentes

La especificación pide relacionar cada referente con una mecánica, su implementación y su prueba.

## Aviso sobre las fuentes

Para escribir esta matriz **no se ha consultado documentación de ninguno de estos juegos** ni se ha jugado a ellos durante el desarrollo. Lo que se atribuye a cada uno son principios de diseño de conocimiento general sobre el género, no un estudio de la obra. No se ha tomado de ninguno código, textos, nombres, interfaces, arte ni sonidos. Si se quiere una trazabilidad rigurosa, cada entrada debe contrastarse con la documentación pública del juego.

## Cómo leer cada entrada

- **Principio**: la idea general de diseño.
- **Implementación**: dónde está en OmniGénesis.
- **Prueba**: el archivo de pruebas que la cubre.

## Referentes

### Spore (2008)

- Principio: una sola partida que crece de escala, de la célula al espacio.
- Implementación: fases biológica y social con conversión sin duplicar, en `sistemas/eras.py` y `sistemas/biologia.py`.
- Prueba: `test_biologia.py`. La prueba de la transición completa está pendiente en `test_eras.py`.

### The Universim (2024)

- Principio: gestión de población y planeta con transición tecnológica.
- Implementación: `sistemas/poblacion.py`, `sistemas/ecologia.py`.
- Prueba: `test_poblacion.py`, `test_ecologia.py`.

### Empire Earth (2001) y Empire Earth II (2005)

- Principio: continuidad histórica a través de muchas eras.
- Implementación: doce eras declaradas en datos, con condiciones y retroceso, en `herramientas/generar_eras.py` y `condiciones.py`.
- Prueba: pendiente en `test_eras.py`.

### Rise of Nations (2003)

- Principio: logística, comercio y recursos como límites de la expansión.
- Implementación: `sistemas/logistica.py`, `sistemas/economia.py`.
- Prueba: `test_logistica.py`, `test_economia.py`.

### Civilization: Call to Power (1999)

- Principio: instituciones y asentamientos fuera de la superficie.
- Implementación: gobiernos y leyes en `sistemas/politica.py`; tipos de colonia orbital, submarina y flotante en `sistemas/colonizacion.py`.
- Prueba: `test_politica.py`, `test_colonizacion.py`.

### Sid Meier's Alpha Centauri (1999)

- Principio: ecología que responde a la industria, ideologías y trascendencia como destino abierto.
- Implementación: `sistemas/ecologia.py`, grupos de interés en `sistemas/politica.py`, caminos de ascensión en `sistemas/dominios.py`.
- Prueba: `test_ecologia.py`, `test_politica.py`, `test_dominios.py`.

### Civilization: Beyond Earth (2014)

- Principio: adaptación al planeta y caminos tecnológicos que se excluyen.
- Implementación: habitabilidad por rasgos en `universo.py`; campo `excluye` de las tecnologías en `sistemas/tecnologia.py`.
- Prueba: `test_universo.py`, `test_tecnologia.py`.

### Stellaris (2016)

- Principio: especies, gobiernos, diplomacia, federaciones, crisis y megaestructuras.
- Implementación: `sistemas/diplomacia.py`, `sistemas/crisis.py`, `sistemas/megaestructuras.py`.
- Prueba: `test_diplomacia.py`, `test_crisis.py`, `test_megaestructuras.py`.

### Distant Worlds: Universe (2014) y Distant Worlds 2 (2022)

- Principio: automatización delegable y economía con agentes autónomos.
- Implementación: políticas con presupuesto y permisos en `sistemas/automatizacion.py`; sectores privado y cooperativo en `sistemas/economia.py`.
- Prueba: `test_automatizacion.py`, `test_economia.py`.

### Galactic Civilizations III, IV y Supernova (2015 a 2023)

- Principio: diseño de naves y gestión imperial por sectores.
- Implementación: `sistemas/ingenieria.py`, sectores en `sistemas/automatizacion.py` y `sistemas/dominios.py`.
- Prueba: `test_ingenieria.py`, `test_dominios.py`.

### Endless Space (2012) y Endless Space 2 (2017)

- Principio: facciones asimétricas y política interna.
- Implementación: especies con rasgos que dan modificadores, en `sistemas/modificadores.py`; perfiles de IA en `sistemas/ia.py`.
- Prueba: `test_modificadores.py`, `test_ia.py`.

### Master of Orion II (1996) y Master of Orion (2016)

- Principio: colonización, investigación y combate espacial.
- Implementación: `sistemas/colonizacion.py`, `sistemas/tecnologia.py`, combate espacial en `sistemas/conflictos.py`.
- Prueba: `test_colonizacion.py`, `test_tecnologia.py`, `test_conflictos.py`.

### Sins of a Solar Empire II (2024)

- Principio: órbitas, flotas y control territorial.
- Implementación: estado de órbita y basura orbital en `sistemas/misiones.py`. El juego es por turnos, no en tiempo real: ver `ADR.md`.
- Prueba: `test_misiones.py`.

### Space Empires IV (2000) y V (2006)

- Principio: naves hechas de componentes con restricciones.
- Implementación: `ingenieria.evaluar`, con masa, volumen, potencia y calor.
- Prueba: `test_ingenieria.py`.

### Star Ruler 2 (2015)

- Principio: recursos interdependientes y construcción colosal.
- Implementación: recetas con entradas y salidas en `sistemas/economia.py`; megaproyectos por fases.
- Prueba: `test_economia.py`, `test_megaestructuras.py`.

### Aurora 4X (2004; edición de 2020)

- Principio: sensores, física, industria y logística detalladas.
- Implementación: modo de física clásica con delta-v y ventanas en `sistemas/misiones.py`; niebla y sensores en `sistemas/exploracion.py`.
- Prueba: `test_misiones.py`, `test_exploracion.py`.

### Terra Invicta (2022)

- Principio: paso de la civilización contemporánea al espacio.
- Implementación: eras contemporánea y orbital con condiciones propias; misiones de lanzamiento.
- Prueba: `test_misiones.py`. La campaña completa está pendiente en `test_campana.py`.

### Sword of the Stars (2006)

- Principio: especies con distintas formas de viajar.
- Implementación: modos de física y componentes de propulsión alternativos en `sistemas/ingenieria.py`. No hay propulsión exclusiva por especie.
- Prueba: `test_ingenieria.py`.

### Stars! (1995)

- Principio: diseño de la especie con ventajas y costes.
- Implementación: rasgos con coste de variación y de energía en `sistemas/biologia.py`.
- Prueba: `test_biologia.py`.
