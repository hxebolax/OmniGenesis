"""Piezas neutras con las que se describe cada pantalla del juego.

Una pantalla se declara una vez con estas clases y la presentan igual las dos interfaces:

- ``Vista``: una tabla de cosas (asentamientos, tecnologías, tratados...), la explicación de
  cada una y lo que se puede hacer con ellas.
- ``Accion``: algo que se puede hacer. Puede dar una **orden** al motor (con un formulario de
  ``Campo`` si necesita datos) o **abrir** otra cosa: una vista más concreta, un documento para
  leer o un menú de opciones.
- ``Documento``: texto largo para leer con calma (informes, explicaciones).
- ``Eleccion``: una lista de opciones sueltas (un menú).

Ninguna de estas clases sabe nada de pygame ni de wxPython.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Sequence, Union

Opciones = Sequence[tuple[Any, str]]
Fila = tuple[str, Sequence[Any]]


@dataclass
class Campo:
	"""Un dato que hay que pedir antes de dar una orden.

	``tipo``: ``opcion`` (una de una lista), ``multiple`` (varias), ``entero``, ``decimal``,
	``texto`` o ``si_no``. ``opciones`` es ``[(valor, texto)]`` o una función que recibe los
	valores ya elegidos (para campos que dependen de otros). ``detalle`` explica una opción.
	"""

	clave: str
	etiqueta: str
	tipo: str = "texto"
	opciones: Opciones | Callable[[dict[str, Any]], Opciones] = ()
	defecto: Any = None
	minimo: float | None = None
	maximo: float | None = None
	paso: float = 1
	ayuda: str = ""
	obligatorio: bool = True
	detalle: Callable[[Any, dict[str, Any]], str] | None = None
	propuestas: Sequence[str] | Callable[[], Sequence[str]] | None = None


@dataclass
class Documento:
	"""Texto para leer párrafo a párrafo."""

	titulo: str
	texto: str


@dataclass
class OpcionSimple:
	"""Una opción de una ``Eleccion``: al elegirla se ejecuta ``accion`` (que puede devolver algo que abrir)."""

	texto: str
	accion: Callable[[], Any] | None = None
	ayuda: str = ""
	# Con ``vivo`` el texto se vuelve a pedir cada vez (opciones que enseñan un valor que cambia).
	vivo: Callable[[], str] | None = None
	# No suena el toque de «aceptar» al elegirla (opciones que hacen sonar algo ellas mismas).
	callado: bool = False


@dataclass
class Eleccion:
	"""Un menú de opciones sueltas."""

	titulo: str | Callable[[], str]
	opciones: Sequence[OpcionSimple] | Callable[[], Sequence[OpcionSimple]]
	introduccion: str = ""
	ayuda: str = ""
	# Teclas rápidas propias: nombre de tecla («f5», «espacio», «a»...) -> función como las de las opciones.
	atajos: dict[str, Callable[[], Any]] = field(default_factory=dict)
	# Si es falso no se puede salir con Escape (menú principal, decisiones obligadas).
	escapable: bool = True


@dataclass
class Accion:
	"""Algo que se puede hacer desde una vista.

	- Con ``orden``: se piden los ``campos`` (si hay), se enseña la ``previa`` (si hay), se
	  confirma (si ``confirmar`` trae una pregunta) y se da la orden al motor.
	- Con ``abrir``: devuelve una ``Vista``, un ``Documento`` o una ``Eleccion`` que la interfaz muestra.
	"""

	clave: str
	etiqueta: str
	ayuda: str = ""
	necesita_fila: bool = True
	# Por qué no se puede usar ahora (texto para decir) o cadena vacía si se puede.
	disponible: Callable[[str | None], str] | None = None
	campos: Callable[[str | None], Sequence[Campo]] | None = None
	orden: Callable[[str | None, dict[str, Any]], dict[str, Any]] | None = None
	previa: Callable[[str | None, dict[str, Any]], str] | None = None
	confirmar: Callable[[str | None, dict[str, Any]], str] | None = None
	abrir: Callable[[str | None], "Abrible | None"] | None = None
	titulo: str = ""


@dataclass
class Vista:
	"""Una pantalla de tabla."""

	clave: str
	titulo: str
	columnas: Sequence[str]
	filas: Callable[[], list[Fila]]
	detalle: Callable[[str], str] | None = None
	acciones: Sequence[Accion] = ()
	ayuda: str = ""
	vacia: str = ""
	# Texto de cabecera con el estado general (se dice al abrir y encabeza el detalle si no hay filas).
	resumen: Callable[[], str] | None = None
	anchos: Sequence[int] = field(default_factory=list)


@dataclass
class Formulario:
	"""Unos campos que rellenar y aceptar (opciones del juego, partida nueva...).

	``al_aceptar(valores)`` devuelve un texto de error (el formulario sigue abierto), ``None`` o
	algo que abrir a continuación. ``al_cambiar(clave, valor)`` se llama cada vez que cambia un
	campo, para las opciones que se aplican al momento (un volumen, la voz).
	"""

	titulo: str
	campos: Sequence[Campo]
	al_aceptar: Callable[[dict[str, Any]], Any] | None = None
	previa: Callable[[dict[str, Any]], str] | None = None
	introduccion: str = ""
	al_cambiar: Callable[[str, Any], None] | None = None
	etiqueta_aceptar: str = ""


@dataclass
class Mensaje:
	"""Algo que decir sin abrir nada: el resultado de una acción. ``sonido`` es un nombre del catálogo."""

	texto: str
	sonido: str = ""
	# Si es verdadero no corta lo que se esté diciendo (avisos encadenados).
	sin_interrumpir: bool = False


@dataclass
class Narracion:
	"""Escena narrada: líneas ``(quien, texto, clave_de_voz)`` que se oyen de una en una."""

	lineas: Sequence[Sequence[str]]
	al_terminar: Callable[[], Any] | None = None
	# Con ``espera`` la narración no empieza sola: se anuncia que alguien quiere decir algo y suena
	# al pulsar Intro. Es para las que llegan junto a otro mensaje (el resumen del turno, el
	# resultado de una orden): así la voz no se pisa con lo que está leyendo el lector.
	espera: bool = False


@dataclass
class Tarea:
	"""Trabajo largo en segundo plano (buscar actualizaciones, descargar un componente).

	``trabajo(progreso, cancelado)`` se ejecuta en un hilo: llama a ``progreso(fraccion, texto)``
	y consulta ``cancelado()``. Al acabar, ``al_terminar(resultado, error)`` se llama en el hilo
	de la interfaz y devuelve lo que haya que abrir o decir.
	"""

	titulo: str
	trabajo: Callable[[Callable[[float, str], None], Callable[[], bool]], Any]
	al_terminar: Callable[[Any, Exception | None], Any]
	cancelable: bool = True


@dataclass
class Control:
	"""Orden para la propia interfaz: ``volver`` (cierra ``niveles`` pantallas), ``base`` (cierra
	todas menos la primera), ``inicio`` (deja la partida y vuelve al menú principal),
	``refrescar``, ``salir`` o ``abrir_url`` (con ``dato``)."""

	accion: str
	niveles: int = 1
	dato: str = ""


@dataclass
class Pregunta:
	"""Confirmación de sí o no antes de algo que no tiene vuelta atrás."""

	texto: str
	al_si: Callable[[], Any]
	etiqueta_si: str = ""
	etiqueta_no: str = ""


@dataclass
class Automatico:
	"""Avance automático: la interfaz llama a ``paso`` cada ``intervalo()`` segundos.

	``paso()`` devuelve ``(seguir, cosas)``: lo que hay que decir o abrir y si el avance continúa.
	Cualquier tecla lo detiene. Al pararse (por una tecla o porque ``paso`` lo pide) se dice ``al_parar()``.
	"""

	titulo: str
	intervalo: Callable[[], float]
	paso: Callable[[], tuple[bool, Any]]
	al_parar: Callable[[], Any] | None = None


Abrible = Union[Vista, Documento, Eleccion, Formulario, Mensaje, Narracion, Tarea, Control, Pregunta, Automatico]


@dataclass
class Seccion:
	"""Una entrada del centro de mando: da paso a una vista, un documento o un menú."""

	clave: str
	titulo: str
	abrir: Callable[[], Abrible]
	ayuda: str = ""
	# Fases en las que existe y era mínima a partir de la que tiene sentido enseñarla.
	fases: Sequence[str] = ("social",)
	era_minima: str = ""
	# Texto corto que acompaña al título en el menú («3 sin leer»).
	estado: Callable[[], str] | None = None
	atajo: str = ""
