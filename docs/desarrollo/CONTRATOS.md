# Contratos entre sistemas

Documento de referencia para quien programe un sistema del núcleo. Lo que aquí se fija no se cambia sin actualizar todos los sistemas que lo usan.

## Reglas de código

- Python 3.15. Sangría con **tabulaciones**. Una instrucción por línea. Tipos en las firmas.
- Identificadores, comentarios y docstrings en **español**. Docstring en cada módulo, clase y función pública; los comentarios explican el porqué.
- El núcleo (`omnigenesis/nucleo`) no importa interfaz, audio ni red. No hay estado global mutable: todo el estado está en `Partida`.
- Todo el azar sale de `mundo.azar` (corriente de la partida) o de `azar.derivar(semilla, ...)` (generación sin estado). Nunca `random` ni `time` directos. Se recorre siempre en orden estable (`sorted` cuando el orden de un diccionario no esté garantizado por inserción determinista).
- Los textos que verá el jugador se escriben en español como **plantilla con huecos**: `mundo.contar("tipo", "{lugar} sufre una hambruna.", faccion.id, asentamiento.id, E.IMPORTANTE, "economia", "aviso_importante", lugar=asentamiento.nombre)`. Los parámetros con nombre de `hecho`, `avisar` y `contar` son **solo posicionales**; lo que va con nombre son los huecos. La interfaz traduce la plantilla con `tr()`. Los huecos llevan nombres propios o números, nunca frases en español montadas a trozos.
- Los nombres de contenido (`nombre`, `descripcion`) van en español en el JSON; la traducción es por texto de origen.
- Ningún recurso aparece de la nada: solo de un yacimiento, de una receta con sus entradas o de un intercambio. Se usa siempre `comun.meter`, `comun.sacar`, `comun.pagar` y se apunta el flujo con `comun.apuntar_flujo`.
- Las tasas son **por turno**. La duración en años de un turno depende de la era (`eras.json`) y solo afecta al calendario.
- Los números de equilibrio se leen con `mundo.ajuste("grupo", "clave", valor_de_serie)` para que se puedan cambiar desde los datos (sección `ajustes`, un elemento por grupo con `valores`).

## Contrato de un sistema

Archivo `omnigenesis/nucleo/sistemas/<nombre>.py` con:

- `FASES = ("social",)` o `("biologica",)` o ambas.
- `def turno(mundo: Mundo) -> None`.
- `ORDENES: dict[str, Callable[[Mundo, dict], Resultado]]`. Cada orden valida todo y devuelve `bien("texto {hueco}", hueco=...)` o `mal("motivo {hueco}", ...)`. La facción que ordena se obtiene con `comun.dueno(orden, mundo)`. Una orden rechazada no cambia nada. El motivo explica **qué falta y cuánto**.
- Funciones de **consulta** puras (no cambian el estado) para la interfaz y la IA, con nombres `consultar_*` o descriptivos, que devuelven diccionarios o listas sencillas.
- Si otro sistema necesita algo, se expone como función pública del módulo; no se toca el estado ajeno «a mano» salvo los campos que este documento reparte.

Orden de ejecución por turno (`simulacion.SISTEMAS`): modificadores, biologia, ecologia, poblacion, economia, infraestructura, logistica, tecnologia, politica, diplomacia, exploracion, ingenieria, misiones, colonizacion, conflictos, megaestructuras, dominios, crisis, eventos, ia, automatizacion, eras, victoria, estadisticas.

## Identificadores fijos

### Eras (`eras.json`)

cosmogenesis, evolucion, primitiva, antigua, industrial, contemporanea, orbital, interplanetaria, interestelar, galactica, intergalactica, trascendencia.

### Recursos (`recursos.json`)

- Primarios: alimento, agua, madera, piedra, fibras, arcilla, mineral, carbon, petroleo, gas, uranio, tierras_raras, hielo, volatiles, silicatos, materia_exotica.
- Intermedios: herramientas, metales, aleaciones, materiales, combustible, quimicos, electronica, maquinaria, plasticos, componentes, nanomateriales, antimateria, computronio.
- Consumo: ropa, bienes, medicinas, lujos.
- No almacenables (flujos del turno): energia, servicios, conocimiento.

El dinero no es un recurso de inventario: es `Faccion.tesoro`.

### Categorías de edificio

agricultura, extraccion, industria, energia, ciencia, servicios, comercio, vivienda, transporte, gobierno, militar, espacial, soporte.

### Claves de modificador (`efectos` en gobiernos, leyes, tecnologías, rasgos, megaestructuras)

Se suman en `Faccion.modificadores` y se consultan con `mundo.mod(faccion, clave)` o `mundo.factor(faccion, clave)` (1 + suma).

produccion_agricultura, produccion_extraccion, produccion_industria, produccion_energia, produccion_ciencia, produccion_servicios, produccion_comercio, crecimiento, mortalidad, salud, educacion, bienestar, desigualdad, investigacion, investigacion_basica, investigacion_aplicada, adopcion, impuestos_eficiencia, corrupcion, legitimidad, estabilidad, capacidad_administrativa, comercio_capacidad, logistica, construccion, mantenimiento, contaminacion, militar_fuerza, militar_moral, militar_suministro, diplomacia, influencia, espionaje, exploracion, autonomia, soporte_vital, habitabilidad, terraformacion, velocidad_naves, alcance_naves, capacidad_lanzamiento, consumo_alimento, consumo_bienes, almacenamiento, natalidad, longevidad, migracion, restauracion.

Un efecto puede llevar también claves propias de un sistema con prefijo (`desbloquea_...`, `capacidad_...`); se documentan en el módulo que las lee.

### Sonidos de aviso

aviso_normal, aviso_importante, aviso_critico, exito, error, construccion_terminada, tecnologia, descubrimiento, crisis, guerra, paz, tratado, fundacion, extincion, mutacion, era_nueva, lanzamiento, llegada, comercio, dinero, protesta, eleccion, megaestructura, contacto, hambre, epidemia, victoria.

## API del universo (`omnigenesis/nucleo/universo.py`)

Generación perezosa y sin estado: todo sale de `partida.semilla` y del identificador.

- `galaxia(semilla, g) -> dict`: `{id, nombre, tipo, num_sistemas, x, y, z}` (posición en millones de años luz). La galaxia natal es la 0.
- `sistema(semilla, id_sistema) -> dict`: `{id, nombre, x, y, z (años luz), estrella: {clase, masa, luminosidad, edad}, cuerpos: [ids], objetos: [...]}`.
- `cuerpo(partida, id_cuerpo) -> dict`: `{id, nombre, tipo (rocoso, gaseoso, helado, luna, asteroides, cometa...), sistema, orbita_ua, masa, gravedad, temperatura, presion, atmosfera, agua, radiacion, recursos: {recurso: abundancia 0..1}, lunas: [ids]}` con `partida.cuerpos_cambiados` ya aplicado.
- `habitabilidad(partida, contenido, id_cuerpo, linaje | None) -> tuple[float, list[tuple[str, float]]]`: valor 0..1 y la explicación factor a factor.
- `distancia(partida, id_a, id_b) -> float`: en UA dentro de un sistema, en años luz entre sistemas, en millones de años luz entre galaxias; `ambito_distancia(id_a, id_b) -> "sistema" | "galaxia" | "universo"`.
- `sistemas_cercanos(partida, id_sistema, radio_al, maximo) -> list[tuple[str, float]]` (índice espacial por celdas).
- `direccion(partida, id_a, id_b) -> str`: descripción textual de la dirección relativa.
- `asegurar_biosfera(mundo, id_cuerpo) -> Biosfera`: crea las regiones (`Habitat`) de un cuerpo la primera vez que hacen falta.
- `id_sistema_de(id) -> str`, `id_galaxia_de(id) -> str`, `partes(id)`.

## Reparto de módulos

| Bloque | Módulos | Contenido JSON |
|---|---|---|
| Vida | `universo.py`, `sistemas/biologia.py`, `sistemas/ecologia.py` | rasgos, habitats, especies |
| Economía | `sistemas/poblacion.py`, `economia.py`, `infraestructura.py`, `logistica.py` | recursos, edificios, tecnologías productivas |
| Sociedad | `sistemas/modificadores.py`, `tecnologia.py`, `politica.py`, `crisis.py`, `eventos.py` | gobiernos, leyes, grupos, crisis, eventos, tecnologías de ciencia y sociedad |
| Relaciones | `sistemas/diplomacia.py`, `ia.py`, `automatizacion.py`, `conflictos.py` | unidades, perfiles_ia, tecnologías militares |
| Espacio | `sistemas/ingenieria.py`, `misiones.py`, `exploracion.py`, `colonizacion.py`, `megaestructuras.py`, `dominios.py` | componentes, megaestructuras, anomalias, tecnologías espaciales |
| Integración | `condiciones.py`, `sistemas/eras.py`, `victoria.py`, `estadisticas.py`, `creacion.py` | eras, escenarios, victorias, ajustes |

Los archivos de contenido de `data/contenido/base` pueden partirse: `tecnologias_economia.json`, `tecnologias_espacio.json`... Todos declaran su `"seccion"`. Un mismo `id` no puede estar en dos archivos de serie.

## Pruebas

- `pruebas/test_<sistema>.py`, con `pytest`. Usan las ayudas de `pruebas/conftest.py` (`crear_mundo`, `crear_faccion_con_asentamiento`, `crear_habitat`) y llaman a las funciones del sistema directamente.
- Cada sistema prueba sus invariantes (conservación, límites, valores negativos, divisiones por cero, entidades borradas), el criterio de aceptación que le toca y que es determinista con la misma semilla.
- Las pruebas no se cambian para tapar un fallo.
