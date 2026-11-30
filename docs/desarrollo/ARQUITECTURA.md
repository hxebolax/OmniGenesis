# Arquitectura de OmniGénesis

Cómo está hecho el juego por dentro. Las decisiones y sus motivos están en `ADR.md`; las reglas que debe cumplir cada sistema, en `CONTRATOS.md`.

## Capas

Cada capa solo depende de las que tiene debajo.

| Capa | Paquete | Qué hace |
|---|---|---|
| Núcleo | `omnigenesis/nucleo` | Dominio y simulación. Sin interfaz, sin sonido y sin red |
| Audio | `omnigenesis/audio` | Voz por el lector, mezclador, síntesis, packs, música y narrador |
| Servicios | `omnigenesis/servicios` | Actualizador, componentes, gestor de mods y firma |
| Presentación | `omnigenesis/presentacion` | Describe las pantallas una sola vez, sin saber de pygame ni de wx |
| Interfaz hablada | `omnigenesis/juego` | Intérprete pygame de la presentación |
| Interfaz nativa | `omnigenesis/wx` | Intérprete wxPython de la presentación y piezas de accesibilidad |
| Editor | `omnigenesis/editor` | Editor de mods, sobre las piezas de `omnigenesis/wx` |

`omnigenesis/config.py` guarda las opciones del jugador y lo usan presentación, audio y servicios.

## El núcleo

### Módulos de base

| Módulo | Para qué |
|---|---|
| `rutas.py` | Todas las rutas, calculadas; `OMNIGENESIS_DATA` redirige la parte del usuario en las pruebas |
| `version.py` | Versión del juego, del esquema de partida y del formato de contenido |
| `azar.py` | `Azar` (corriente guardable) y `derivar` (azar sin estado por clave) |
| `serial.py` | Conversión genérica entre clases de datos y diccionarios |
| `estado.py` | Todo el estado de una partida: es el contrato entre sistemas |
| `datos.py` | Carga de contenido, mods, esquemas y validación de referencias |
| `cifrado.py` | Formato protegido `.omd` |
| `i18n.py` | Traducción por texto de origen, género gramatical y números |
| `simulacion.py` | `Motor`, `Mundo`, `Resultado`, órdenes y turnos |
| `condiciones.py` | Evaluador de condiciones declaradas en datos, con explicación |
| `comun.py` | Inventarios, fundar asentamientos y facciones, relaciones |
| `universo.py` | Generación procedural bajo demanda |
| `creacion.py` | Partidas nuevas e inicios avanzados |
| `persistencia.py` | Guardado en SQLite |
| `registro.py` | Registro de sesión sin rutas del equipo |

### El estado

Todo lo que hay que guardar está en `estado.Partida`, un árbol de clases de datos. Reglas:

- Las entidades viven en diccionarios por identificador y se refieren entre sí por identificador, nunca por objeto.
- Los identificadores los da `Partida.nuevo_id` y no se reutilizan.
- Nada depende del idioma: los hechos y los avisos guardan una plantilla en español y sus huecos, y se traducen al enseñarlos.
- Añadir un campo con valor de serie no rompe las partidas antiguas.

### Flujo de una orden

1. La interfaz, una prueba o la IA construye un diccionario: `{"tipo": "construir", "asentamiento": "ase3", "edificio": "granero"}`.
2. `Motor.ordenar` busca la función registrada para ese tipo.
3. La función valida todo. Si algo falla, devuelve `mal("motivo {hueco}", ...)` sin cambiar nada.
4. Si es válida, cambia el estado, apunta hechos y devuelve `bien(...)`.
5. El motor añade la orden a `registro_ordenes` con su turno y guarda el estado del azar.
6. Un error inesperado no se propaga: se registra y se devuelve como rechazo.

La IA y los gobernadores dan órdenes por este mismo camino. No hay atajos para ellos.

### Flujo de un turno

1. `Motor.avanzar_turno` suma uno al turno y los años que corresponden a la era del jugador.
2. Llama a `turno(mundo)` de cada sistema, en el orden fijo de `simulacion.SISTEMAS`, si el sistema actúa en la fase actual.
3. Si un sistema falla, se registra, se avisa y siguen los demás.
4. Devuelve los avisos nuevos.

`Motor.avanzar` repite turnos y se detiene ante un aviso de prioridad suficiente o una decisión pendiente.

El orden de los sistemas forma parte de las reglas: cambiarlo cambia los resultados.

### Las dos fases

- **Biológica** (cosmogénesis y evolución): hay linajes en hábitats.
- **Social** (de las sociedades primitivas a la trascendencia): hay facciones, asentamientos y todo lo demás.

La conversión de una a otra está en `sistemas/eras.py` y sigue una regla de agregación documentada allí: los hábitats son las regiones, el linaje es la especie de la facción, y la población que pasa a un clan se descuenta del linaje.

### Determinismo

- Cada partida nueva recibe una semilla al azar, salvo que se escriba una.
- `mundo.azar` es la única fuente de azar de la simulación y su estado se guarda con la partida.
- El universo se genera con `azar.derivar(semilla, clave)`, sin estado: un sistema estelar sale igual se visite antes o después.
- Los diccionarios se recorren en orden estable.
- Con la misma semilla y las mismas órdenes, el resultado es el mismo. `Motor.reproducir` repite un registro de órdenes.

### Persistencia y migraciones

- Una ranura es un archivo SQLite con una tabla de metadatos, consultable sin abrir la partida, y el estado.
- El estado se serializa a JSON canónico, se protege con `cifrado` y se guarda con su SHA-256.
- Se escribe en un archivo temporal y se sustituye de forma atómica. Antes, la partida anterior rota a copia de seguridad.
- Al cargar, si el archivo principal falla, se prueban las copias.
- `MIGRACIONES` convierte, paso a paso, el diccionario de una versión antigua al esquema actual antes de reconstruir las clases.

### Contenido y mods

- El contenido está en `data/contenido/base`, en archivos que declaran su sección.
- `datos.ESQUEMAS` es la única fuente para validar, documentar y generar los formularios del editor.
- Un mod se carga encima: sustituye por identificador o añade. Un mod con errores se rechaza entero.
- En el juego compilado solo se aceptan datos protegidos.

## La presentación común

`presentacion/modelo.py` define las piezas neutras:

| Pieza | Qué es |
|---|---|
| `Vista` | Una tabla, la explicación de cada fila y sus acciones |
| `Accion` | Algo que se puede hacer: una orden, con campos, o abrir otra cosa |
| `Campo` | Un dato que pedir |
| `Documento` | Texto para leer |
| `Eleccion` | Un menú |
| `Formulario` | Campos y aceptar |
| `Mensaje` | Algo que decir, con su sonido |
| `Narracion` | Una escena narrada |
| `Tarea` | Trabajo largo en un hilo, con progreso |
| `Pregunta` | Confirmación |
| `Control` | Orden para la interfaz: volver, salir, refrescar |
| `Seccion` | Una entrada del centro de mando |

- `sesion.py` reúne opciones, audio, contenido y partida, y ofrece crear, guardar, cargar, ordenar y pasar turnos.
- `aplicacion.py` describe los menús generales y el centro de mando.
- `vistas_*.py` describen las pantallas de cada área. Cada módulo ofrece `secciones(sesion)` y declara `ORDENES_CUBIERTAS`; una prueba comprueba que toda orden del núcleo tiene pantalla.
- `textos.py` convierte plantillas y cifras del núcleo en frases.

## Las dos interfaces

Las dos interpretan las mismas piezas.

| Pieza | Interfaz hablada | Interfaz nativa |
|---|---|---|
| `Vista` | Tabla hablada y menú de acciones | Panel con lista, detalles y botones |
| `Eleccion` | Menú hablado | Panel con lista y ayuda |
| `Documento` | Lector por párrafos | Cuadro de texto de solo lectura |
| `Formulario` | Menú de campos | Diálogo modal |
| `Mensaje` | Voz y sonido | Voz, barra de estado e historial |
| `Tarea` | Pantalla de espera | Diálogo de progreso |

En la interfaz hablada, la voz del juego es el único camino por el que se dice todo. En la nativa, el lector de pantalla lee los controles y la voz del juego solo dice lo que el lector no puede saber.

## Audio

- `Audio` es la fachada: sonar, avisos, ambiente, música, decir y narrar.
- `Voz` habla por el lector de pantalla o por la voz de Windows, con historial.
- El mezclador mezcla en numpy y sale por sounddevice, con buses de volumen y uno protegido para las guías.
- `catalogo_sonidos.py` es la lista única de sonidos; de ella salen los packs, «Aprender los sonidos», la guía y las pruebas.
- El narrador usa voces grabadas por idioma y genera en segundo plano las frases personalizadas.

Detalle en `AUDIO.md`.

## Servicios

- `actualizador.py`: manifiesto firmado, descarga reanudable, comprobación de huella, extracción segura e instalador con vuelta atrás.
- `componentes.py`: catálogo firmado por tipos; cada tipo solo puede escribir en sus carpetas.
- `gestor_mods.py`: listar, activar, instalar con validación previa, exportar y comprobar la compatibilidad de una partida.
- `firma.py` y `ed25519.py`: firma y verificación.

Detalle en `PUBLICAR.md` y `MODS_FORMATO.md`.

## Pruebas

- Cada sistema tiene su archivo en `pruebas`, que llama a sus funciones directamente.
- Las interfaces se prueban sin ventana: la hablada con teclas simuladas y la voz muda; la nativa construyendo los paneles con wx real.
- `herramientas/partida_automatica.py` juega una partida entera sin interfaz para detectar colapsos y medir el ritmo.
- Las pruebas nunca tocan partidas ni opciones reales.
