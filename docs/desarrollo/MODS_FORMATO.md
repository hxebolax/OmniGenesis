# Formato de los mods

Referencia técnica. El manual para quien juega y para quien crea mods con el editor está en `data/docs`.

## Qué es un mod

Una carpeta dentro de `data/mods`:

```
data/mods/mi_mod/
	mod.json                 Manifiesto.
	contenido/*.json         Secciones de contenido.
	idiomas/en/*.json        Traducciones, una carpeta por idioma.
	sonidos/                 Audio propio (opcional).
	voces/                   Voces propias (opcional).
	LEEME.txt                Notas (opcional).
```

## Modelo de confianza

- **Un mod es solo datos.** El juego no importa ni ejecuta nada de un mod: lee JSON, lo valida contra los esquemas de `omnigenesis/nucleo/datos.py` (`ESQUEMAS`) y lo fusiona por identificador. No hay *scripting*.
- Al instalar desde un ZIP solo se admiten estas extensiones: `.json`, `.omd`, `.ogg`, `.wav`, `.flac`, `.mp3`, `.txt`, `.md`, `.safetensors`, y solo estas carpetas: `contenido`, `idiomas`, `sonidos`, `voces`, `musica`, `docs`. Cualquier otra cosa hace que se rechace el ZIP entero.
- Las rutas del ZIP se comprueban todas antes de extraer nada: rutas absolutas, `..`, unidades, enlaces simbólicos y bombas ZIP se rechazan.
- Un mod puede desequilibrar una partida (para eso está), pero no puede ejecutar código ni escribir fuera de su carpeta.
- Un mod descargado como componente llega además dentro de un catálogo firmado con Ed25519.

## Protección de los datos (`.omd`)

- En el juego compilado los JSON del juego y de los mods van protegidos, con extensión `.omd`, y **no se editan a mano**: los mods se crean y se guardan con el editor. Las opciones y el registro de componentes también se guardan protegidos.
- Un ZIP con `.json` escritos a mano se rechaza en el juego compilado con el mensaje de que hay que abrirlo y guardarlo con el editor. La excepción son los componentes firmados, que se convierten a `.omd` al instalarlos.
- Desde el código fuente se trabaja con `.json` normales. Todo el código lee con `cifrado.leer_json` y escribe con `cifrado.escribir_json`, que entienden los dos formatos; si existen el `.json` y el `.omd` de un mismo archivo, manda el `.omd`.
- `herramientas/cifrar_datos.py` convierte una compilación entera, y con `--descifrar` la devuelve a JSON legible para depurar.
- **Aviso honesto:** esta protección es contra la edición casual y contra archivos dañados (lleva una firma HMAC que detecta cualquier cambio). No es criptografía fuerte: la clave va dentro del programa y quien analice el ejecutable puede obtenerla. La autenticidad de lo que se descarga la garantiza otra cosa, la firma Ed25519 de versiones y componentes.

## `mod.json`

```json
{
	"id": "mi_mod",
	"nombre": "Mi mod",
	"version": "1.0",
	"autor": "Ana",
	"descripcion": "Qué añade.",
	"requiere_juego": "0.1.0",
	"dependencias": ["otro_mod"],
	"conflictos": ["mod_incompatible"],
	"cargar_despues_de": ["mod_opcional"]
}
```

| Campo | Obligatorio | Qué es |
|---|---|---|
| `id` | Sí | Minúsculas, números y guion bajo. Coincide con el nombre de la carpeta. |
| `nombre` | Sí | Nombre visible, en español. |
| `version` | No (`1.0`) | Texto libre; se guarda en las partidas como `id@versión`. |
| `autor`, `descripcion` | No | Se dicen en la ficha del mod. |
| `requiere_juego` | No | Versión mínima del juego. Si el juego es más antiguo, el mod no se carga. |
| `dependencias` | No | Mods que deben estar instalados y activos. Se cargan antes. |
| `conflictos` | No | Mods con los que no puede cargarse a la vez. El que declara el conflicto es el que se queda fuera. |
| `cargar_despues_de` | No | Orden preferido, sin exigir que el otro esté. |

## Contenido

Cada archivo de `contenido/` declara una sección:

```json
{"formato": 1, "seccion": "leyes", "elementos": [{"id": "mi_mod.ley_nueva", "nombre": "Ley nueva", "ambito": "trabajo", "era_minima": "antigua"}]}
```

- Secciones posibles: las claves de `datos.ESQUEMAS` (eras, recursos, rasgos, habitats, edificios, tecnologias, gobiernos, leyes, grupos, componentes, unidades, megaestructuras, crisis, eventos, anomalias, escenarios, especies, perfiles_ia, nombres, ajustes, tutorial, narracion, victorias).
- Un elemento con un `id` que ya existe **sustituye** al del juego o al de un mod anterior; uno con un `id` nuevo **se añade**.
- Los identificadores propios llevan el prefijo del mod separado por un punto: `mi_mod.ley_nueva`. Así no chocan con el juego ni con otros mods.
- Los campos de tipo referencia (`era_minima`, `requiere_tec`, `coste`...) deben nombrar elementos que existan en el juego, en un mod del que se dependa o en el propio mod.
- Los textos (`nombre`, `descripcion`) se escriben en español.

## Traducciones

`idiomas/<código>/*.json`, con la traducción por texto de origen:

```json
{"textos": {"Ley nueva": "New law", "Qué añade.": "What it adds."}}
```

Las traducciones de un mod nunca pisan las del juego.

## Parches

Además de `elementos`, un archivo de sección puede llevar `parches`: cambios parciales sobre un elemento que ya existe, del juego o de un mod cargado antes. Evitan copiar el elemento entero y quedarse con datos viejos cuando el juego lo reequilibra.

```json
{"formato": 1, "seccion": "ajustes", "parches": [
	{"id": "eventos", "fusionar": {"valores": {"frecuencia": 0.23}}}
]}
```

| Operación | Campo | Efecto |
|---|---|---|
| `poner` | cualquiera del esquema | Sustituye el valor |
| `anadir` | `lista`, `refs`, `textos` | Agrega al final (en `refs` y `textos`, sin repetir) |
| `fusionar` | `mapa`, `mapa_ref`, `objeto` | Añade o cambia claves |
| `quitar` | lista o mapa | Retira valores o claves |

- Los parches de una carpeta se aplican después de sus elementos nuevos, sobre copias; varios parches del mismo `id` se encadenan.
- Se rechaza el mod entero si el `id` no existe, el campo no es del esquema, la operación no encaja con el tipo o el resultado no valida.
- `Contenido.parches` guarda, por `seccion/id`, qué orígenes lo han retocado. `Contenido.origen` sigue diciendo quién aportó el elemento.
- Implementación: `datos.aplicar_parche` y `datos._cargar_carpeta`. El editor los conserva, los valida (`modelo.problemas_de_parches`) y los guarda en el archivo del que salieron o en `parches_<seccion>`.

## Claves de efectos y vocabulario

Los campos de tipo `mapa` (`efectos`, `atributos`, `recompensas`, `pesos`, `intereses`, `tensiones`) llevan claves libres. `omnigenesis/nucleo/vocabulario.py` reúne las que el juego conoce: las del contrato y las que usa el contenido de serie. Es un archivo generado por `herramientas/generar_vocabulario.py`; una prueba falla si el contenido de serie usa una clave que no está, y entonces hay que volver a generarlo.

Una clave desconocida en un mod no impide cargarlo: queda en `Contenido.avisos`, que el juego enseña en «Mods», «Avisos de contenido», y el editor en «Comprobar».

## Secciones con comportamiento propio

- `nombres`: familias de sílabas, patrones (`S` es una sílaba, como en `SS-S`; o la forma larga `{s}{s} del Delta`, donde cada `{s}` es una sílaba y lo demás es texto fijo) y listas de nombres. Afectan a pueblos, lugares, culturas y personas; nunca al universo, para que una semilla dé siempre los mismos mundos.
- `habitats`: las plantillas aportadas por mods se añaden a los mundos donde encajan por medio, temperatura y agua. Sin mods, los mundos de una semilla no cambian.
- `tutorial`: cada elemento es una guía con `pasos`; un paso lleva `texto` y, opcionalmente, `condicion` (un bloque de condiciones) que debe cumplirse para avanzar. Se abren en «Cómo se juega», «Tutoriales».
- `escenarios`: el campo `narracion` nombra la frase de la sección `narracion` que presenta el escenario; si falta, se busca `intro_escenario_<id>`. El campo `objetivos` admite identificadores de victorias y también condiciones sueltas (las mismas de las victorias y las eras, que es lo que escribe el editor): con las condiciones el juego crea al cargar una victoria propia del escenario, `<mod>.meta_<escenario>`, que lleva su nombre y solo se ofrece en ese escenario.
- `victorias`: el campo opcional `escenario` (identificador de un escenario) marca una victoria como meta de ese escenario: no se ofrece al crear una partida libre.
- `megaestructuras`: la pantalla de megaproyectos se ofrece desde la era mínima más temprana que haya en el contenido.
- `edificios`: el campo `obsoleto_por` nombra el edificio más moderno que hace el mismo trabajo. Tiene tres efectos: cuando la facción sabe construir el sucesor, el antiguo rinde menos (ajuste `penalizacion_obsoleto`); el gobierno automático deja de proponerlo; y la orden `modernizar_edificio` (acción «Modernizar» de la lista de edificios) lo convierte en el sucesor más moderno que se sepa construir siguiendo la cadena (`campo_cultivo` → `granja` → `granja_mecanizada`…). Durante la obra los antiguos siguen funcionando; al terminar se retiran y vuelve al almacén la fracción `recuperacion_modernizar` (0,6 de serie) de su coste, y la obra dura la fracción `tiempo_modernizar` (0,6) de lo que duraría construir el sucesor de cero. Las cadenas no pueden formar ciclos. Un edificio sin `obsoleto_por` no se puede modernizar.
- `edificios` y yacimientos: un edificio con `requiere_yacimiento` solo funciona donde lo hay y lo agota. El juego base ofrece para cada recurso de yacimiento al menos un edificio que lo produce sin yacimiento (con menos rendimiento y más gasto), y una prueba lo exige (`pruebas/test_pendientes.py`). Si un mod añade un recurso que sale de un yacimiento y es imprescindible para avanzar, conviene que añada también su alternativa, para que una partida larga no se quede sin salida.

## Orden de carga y fusión

1. Se carga el contenido de serie.
2. Se ordenan los mods activos: dependencias y `cargar_despues_de` primero; entre iguales, orden alfabético por `id`. El resultado es siempre el mismo.
3. Cada mod se fusiona sobre una copia. Si tiene cualquier error (JSON ilegible, campo obligatorio ausente, tipo incorrecto, referencia rota, dependencia ausente, conflicto, ciclo), **se descarta entero** y el juego sigue sin él. El motivo se lee en Opciones, Mods.

## Gestor de mods (`omnigenesis/servicios/gestor_mods.py`)

- `listar()`: todos los mods con su estado, orden de carga, qué aportan, idiomas y errores.
- `activar(id, activo)`: activa o desactiva sin borrar nada (la lista de desactivados está en la opción `mods.desactivados`). Devuelve avisos sobre dependencias y conflictos.
- `instalar_zip(ruta)`: valida el ZIP entero en una carpeta temporal, junto al contenido de serie y a los mods activos. Si algo falla lanza `ErrorMod` con el diagnóstico y la instalación queda exactamente como estaba. Al actualizar un mod, el anterior solo se sustituye si el nuevo es válido.
- `desinstalar(id)`, `exportar(id, carpeta)`.
- `compatibilidad(mods_de_la_partida, mods_actuales)`: diferencias entre los mods con que se guardó una partida (`Partida.mods_activos`) y los activos, para avisar antes de cargarla.

## Mods de ejemplo

`herramientas/crear_mod_ejemplo.py` escribe en `data/mods` dos mods con traducción al inglés: `ejemplo_leyes` (cuatro leyes) y `ejemplo_escenario` (un escenario y una lista de nombres, que depende del primero).
