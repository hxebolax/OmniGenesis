# Crear mods para OmniGénesis

Un mod añade o cambia contenido del juego: leyes, eventos, tecnologías, edificios, especies, escenarios, nombres, traducciones. Un mod es solo datos: el juego nunca ejecuta código de un mod.

## Dos formas de hacer un mod

- Con el editor de mods, que es accesible con lector de pantalla, comprueba el mod y lo guarda en el formato que admite el juego. Es la forma recomendada y la única que vale para el juego compilado. Tiene su propio manual: «Editor de mods».
- A mano, con un editor de texto, si usas el juego desde el código fuente. Sirve para aprender el formato y para depurar.

## Dónde está un mod

Cada mod es una carpeta dentro de `data/mods`, con el identificador del mod como nombre. Dentro tiene:

- `mod.json`: el manifiesto.
- `contenido`: lo que añade, en archivos con el mismo formato que los del juego.
- `idiomas`: sus traducciones, una carpeta por idioma.
- `sonidos` y `voces`: opcionales.

El juego trae dos mods de ejemplo: `ejemplo_leyes`, el más sencillo, y `ejemplo_escenario`, que depende del anterior.

## El manifiesto

`mod.json` dice quién es el mod:

```
{
	"id": "ejemplo_leyes",
	"nombre": "Leyes de ejemplo",
	"version": "1.0",
	"autor": "Tu nombre",
	"descripcion": "Cuatro leyes nuevas.",
	"requiere_juego": "0.1.0",
	"dependencias": [],
	"conflictos": [],
	"cargar_despues_de": []
}
```

| Campo | Para qué sirve |
|---|---|
| `id` | Identificador: minúsculas, cifras y guion bajo. Igual que el nombre de la carpeta |
| `nombre`, `autor`, `descripcion` | Lo que se lee en la pantalla de mods |
| `version` | Versión del mod |
| `requiere_juego` | Versión mínima del juego |
| `dependencias` | Mods que deben estar activos para que este se cargue |
| `conflictos` | Mods con los que no puede convivir |
| `cargar_despues_de` | Mods que, si están, deben cargarse antes |

## El contenido

Cada archivo de la carpeta `contenido` declara una sección y una lista de elementos:

```
{
	"formato": 1,
	"seccion": "leyes",
	"elementos": [
		{
			"id": "ejemplo_leyes.descanso_semanal",
			"nombre": "Descanso semanal",
			"descripcion": "Un día de cada siete no se trabaja.",
			"ambito": "trabajo",
			"era_minima": "antigua",
			"efectos": {"bienestar": 0.06, "produccion_industria": -0.04},
			"apoyos": {"trabajadores": 0.3, "industriales": -0.3},
			"coste_legitimidad": 0.02
		}
	]
}
```

### Sustituir o añadir

- Un elemento con el mismo `id` que uno del juego lo sustituye.
- Un elemento con un `id` nuevo se añade.

Pon a tus identificadores el prefijo de tu mod seguido de un punto, como `ejemplo_leyes.descanso_semanal`. Así no chocan con el juego ni con otros mods.

### Parches: cambiar solo una parte

Sustituir copia el elemento entero: si el juego lo cambia en una versión nueva, tu copia se queda con lo viejo. Para tocar solo un detalle, usa un **parche**. Un archivo de sección puede llevar, además de `elementos` o en su lugar, una lista `parches`:

```json
{"formato": 1, "seccion": "eras", "parches": [
	{"id": "antigua",
	 "poner": {"anios_por_turno": 25},
	 "anadir": {"condiciones": [{"ruta": "Mi ruta", "todas": [{"tipo": "gobierno_formado"}]}]},
	 "fusionar": {"efectos": {"produccion_agricultura": 0.05}},
	 "quitar": {"requiere": ["algo"]}}
]}
```

- `poner` sustituye un campo.
- `anadir` agrega al final de un campo que es una lista.
- `fusionar` añade o cambia claves de un campo que es un mapa.
- `quitar` retira valores de una lista o claves de un mapa.

El elemento debe existir, en el juego o en un mod cargado antes, y el resultado debe seguir cumpliendo el esquema; si no, el mod se rechaza con la explicación. El mod Horizontes usa parches para añadir una ruta a la era antigua y para subir la frecuencia de los sucesos.

### Nombres y descripciones

Se escriben en español. La traducción se busca por el texto original.

### Claves de efectos

Los campos `efectos` de gobiernos, leyes, tecnologías, rasgos y megaestructuras suman modificadores a la civilización. Las claves más usadas son:

- Producción: `produccion_agricultura`, `produccion_extraccion`, `produccion_industria`, `produccion_energia`, `produccion_ciencia`, `produccion_servicios`, `produccion_comercio`.
- Gente: `crecimiento`, `mortalidad`, `salud`, `educacion`, `bienestar`, `desigualdad`, `natalidad`, `longevidad`.
- Ciencia: `investigacion`, `investigacion_basica`, `investigacion_aplicada`, `adopcion`.
- Gobierno: `impuestos_eficiencia`, `corrupcion`, `legitimidad`, `estabilidad`, `capacidad_administrativa`, `autonomia`.
- Economía y obras: `comercio_capacidad`, `logistica`, `construccion`, `mantenimiento`, `contaminacion`, `almacenamiento`.
- Defensa y relaciones: `militar_fuerza`, `militar_moral`, `militar_suministro`, `diplomacia`, `influencia`, `espionaje`.
- Espacio: `exploracion`, `soporte_vital`, `habitabilidad`, `terraformacion`, `velocidad_naves`, `alcance_naves`, `capacidad_lanzamiento`.

Un valor de `0.06` significa un seis por ciento más; uno negativo, menos.

Si escribes una clave que ningún sistema del juego conoce, el mod carga igual, pero esa clave no hace nada. El juego lo avisa en el menú «Mods», «Avisos de contenido», y el editor lo señala al comprobar (F5). En el editor, F4 sobre un campo de efectos ofrece las claves válidas.

## Secciones y campos

Estas son todas las secciones que un mod puede rellenar. En cada tabla, el tipo `ref` es el identificador de un elemento de otra sección, `refs` es una lista de identificadores y `mapa_ref` es una tabla de identificador y número.

{{ESQUEMAS}}

## Orden de carga

1. Primero se carga el contenido del juego.
2. Después, los mods activos: antes los que otros necesitan y, entre iguales, por orden alfabético.
3. Si dos mods cambian el mismo elemento, gana el que se carga después.
4. Ese orden lo puedes cambiar en la pantalla «Mods» con «Cargar antes» y «Cargar después». Un mod nunca queda por delante de otro del que depende; si lo intentas, el juego te dice por qué no se puede.

## Traducciones del mod

En `idiomas/en/textos.json` van las traducciones al inglés de los textos de tu mod:

```
{
	"textos": {
		"Descanso semanal": "Weekly rest"
	}
}
```

Para otro idioma, crea otra carpeta con su código. Las traducciones de un mod nunca pisan las del juego.

## Validación

El juego comprueba cada mod al cargarlo:

- Que cada elemento tenga sus campos obligatorios y que los tipos sean correctos.
- Que los identificadores sean válidos y no se repitan.
- Que todas las referencias existan.
- Que estén sus dependencias y no haya conflictos.

Un mod con cualquier error se rechaza entero y el juego sigue sin él. En el menú «Mods», la explicación de cada mod dice qué ha fallado. En el editor, F5 hace la misma comprobación y lleva al elemento que falla.

## Instalar y compartir

1. En el juego, abre «Mods».
2. Abre las acciones generales y elige «Instalar un mod desde un archivo ZIP».
3. Escribe o pega la ruta del archivo.

Para compartir el tuyo, usa la acción «Exportar a un ZIP».

## El juego compilado y los mods escritos a mano

En el juego compilado solo se cargan mods en formato protegido, que es el que escribe el editor. Si un mod está escrito a mano, ábrelo con el editor y guárdalo.

La protección evita la edición casual y detecta archivos dañados. No es un cifrado fuerte.

## Publicar un mod como componente

Los mods que el autor del juego publica como componentes aparecen en «Componentes y actualizaciones» y se instalan desde ahí. Si quieres que el tuyo se publique, envíalo por la página del proyecto. El procedimiento técnico está en la documentación de desarrollo, en `docs/desarrollo/PUBLICAR.md`.
