"""Pantallas habladas: menú, tabla, lector de textos, diálogo narrado, entrada de texto y formulario.

Todas se manejan igual: flechas, Intro, Escape, F1 para la ayuda y punto para repetir. Una
pantalla es cualquier objeto con ``al_entrar()``, ``tecla(ev)``, ``actualizar(dt)`` y,
opcionalmente, ``cerrado()``. La aplicación las apila: la de arriba recibe las teclas.

Reglas de lo que se dice:

- Lo que responde a una tecla **interrumpe** lo anterior; los avisos del juego no.
- Al abrir un menú se dice su título, la opción y su posición («3 de 7»).
- Moverse suena distinto que llegar al borde, y aceptar distinto que volver.
- Lo que se lee al moverse por un menú no entra en el historial (se puede volver a oír volviendo).
"""

from __future__ import annotations

import unicodedata
from typing import Any, Callable, Sequence

import pygame

from ..nucleo.i18n import codigo, tr
from ..presentacion.modelo import Campo

Texto = str | Callable[[], str]


def separador() -> str:
	"""Signo que separa las partes de una pantalla, según el idioma."""
	return "。" if codigo() == "zh" else ". "


def unir(partes: Sequence[str]) -> str:
	"""Une títulos, opciones y celdas sin duplicar el punto final."""
	limpias = [parte.strip().rstrip("。.") for parte in partes if parte and parte.strip()]
	return separador().join(limpias)


def enumerar(partes: Sequence[str]) -> str:
	"""Separa elementos de una lista con la puntuación del idioma."""
	limpias = [parte.strip() for parte in partes if parte and parte.strip()]
	return "、".join(limpias) if codigo() == "zh" else ", ".join(limpias)


def llana(letra: str) -> str:
	"""Letra en minúscula y sin tilde, para saltar por inicial; la eñe sigue siendo eñe."""
	letra = letra.lower()
	return letra if letra == "ñ" else unicodedata.normalize("NFD", letra)[:1]


def _historial(app: Any, ev: Any) -> bool:
	"""Teclas del historial de mensajes, comunes a todas las pantallas. Devuelve si la tecla era suya."""
	if ev.key not in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
		return False
	modificadores = getattr(ev, "mod", 0) or 0
	if modificadores & pygame.KMOD_CTRL:
		app.voz.repasar(999 if ev.key == pygame.K_PAGEDOWN else -999)
	else:
		app.voz.repasar(-1 if ev.key == pygame.K_PAGEUP else 1)
	return True


class Opcion:
	"""Una línea de un menú.

	``accion`` se ejecuta con Intro; ``ajuste(delta)`` cambia un valor con izquierda y derecha;
	``ayuda`` se dice con F1. El texto puede ser una función, para que refleje el valor actual.
	"""

	def __init__(self, texto: Texto, accion: Callable[[], None] | None = None, ajuste: Callable[[int], None] | None = None,
			ayuda: Texto | None = None, callado: bool = False) -> None:
		self._texto = texto
		self.accion = accion
		self.ajuste = ajuste
		self._ayuda = ayuda
		# Al elegirla no suena el toque de menú: para opciones que hacen sonar algo ellas mismas.
		self.callado = callado

	@property
	def texto(self) -> str:
		"""Texto actual de la opción."""
		return self._texto() if callable(self._texto) else self._texto

	@property
	def ayuda(self) -> str:
		"""Ayuda actual de la opción."""
		if self._ayuda is None:
			return ""
		return self._ayuda() if callable(self._ayuda) else self._ayuda


class Pantalla:
	"""Base de las pantallas: lo mínimo que la aplicación espera."""

	pausa = True

	def __init__(self, app: Any) -> None:
		self.app = app

	def al_entrar(self) -> None:
		"""Se llama al abrirse y cada vez que vuelve a quedar arriba."""

	def tecla(self, ev: Any) -> None:
		"""Recibe una pulsación."""

	def texto_tecleado(self, texto: str) -> None:
		"""Recibe texto ya compuesto (acentos con teclas muertas)."""

	def actualizar(self, dt: float) -> None:
		"""Avanza el tiempo de la pantalla."""

	def cerrado(self) -> None:
		"""Se llama una vez al cerrarse."""


class Menu(Pantalla):
	"""Menú hablado. ``opciones`` puede ser una lista o una función que la devuelve (menús vivos)."""

	def __init__(self, app: Any, titulo: Texto, opciones: Sequence[Opcion] | Callable[[], Sequence[Opcion]],
			al_cerrar: Callable[[], None] | None = None, escapable: bool = True, intro: str | None = None,
			teclas: dict[int, Callable[[], None]] | None = None, ayuda: str = "") -> None:
		super().__init__(app)
		self._titulo = titulo
		self._fuente = opciones
		self.opciones: list[Opcion] = []
		self.i = 0
		self.al_cerrar = al_cerrar
		self.escapable = escapable
		self.intro = intro
		# Frase que se dice una sola vez, delante del título, al volver a este menú.
		self.antes: str | None = None
		# Atajos propios de este menú: tecla -> función.
		self.teclas = teclas or {}
		self.ayuda_general = ayuda
		self.refrescar(False)

	@property
	def titulo(self) -> str:
		"""Título actual."""
		return self._titulo() if callable(self._titulo) else self._titulo

	def refrescar(self, hablar: bool = True) -> None:
		"""Vuelve a pedir las opciones. Todo menú del que se puede salir tiene al final «Volver»."""
		self.opciones = list(self._fuente() if callable(self._fuente) else self._fuente)
		if self.escapable:
			self.opciones.append(Opcion(tr("Volver"), self._volver, ayuda=tr("Vuelve atrás. También sirve Escape.")))
		self.i = max(0, min(self.i, len(self.opciones) - 1))
		if hablar:
			self.leer()

	def _volver(self) -> None:
		self.app.cerrar(self)

	def al_entrar(self) -> None:
		self.refrescar(False)
		partes = [self.titulo]
		if self.antes:
			partes.insert(0, self.antes)
			self.antes = None
		if self.intro:
			partes.append(self.intro)
			self.intro = None
		if self.opciones:
			partes.append(tr("{texto}. {n} de {total}", texto=self.opciones[self.i].texto, n=self.i + 1, total=len(self.opciones)))
		self.app.decir_menu(unir(partes))

	def leer(self) -> None:
		"""Dice la opción actual, con su posición y, con mucho detalle, su ayuda."""
		if not self.opciones:
			return
		opcion = self.opciones[self.i]
		posicion = tr(". {n} de {total}", n=self.i + 1, total=len(self.opciones)) if self.app.opcion("voz.posicion_menus", True) else ""
		extra = separador() + opcion.ayuda if self.app.opcion("voz.detalle", "normal") == "mucho" and opcion.ayuda else ""
		texto = opcion.texto
		self.app.decir_menu((texto.rstrip("。.") if posicion or extra else texto) + posicion + extra)

	def _mover(self, nuevo: int) -> None:
		total = len(self.opciones)
		if total == 0:
			return
		if nuevo < 0 or nuevo >= total:
			self.app.son("menu_borde")
			nuevo %= total
		else:
			self.app.son("menu_mover")
		self.i = nuevo
		self.leer()

	def tecla(self, ev: Any) -> None:
		tecla = ev.key
		if tecla in self.teclas:
			self.teclas[tecla]()
		elif tecla == pygame.K_DOWN:
			self._mover(self.i + 1)
		elif tecla == pygame.K_UP:
			self._mover(self.i - 1)
		elif tecla == pygame.K_HOME:
			self.app.son("menu_mover")
			self.i = 0
			self.leer()
		elif tecla == pygame.K_END:
			self.app.son("menu_mover")
			self.i = max(0, len(self.opciones) - 1)
			self.leer()
		elif tecla in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
			if not self.opciones:
				return
			opcion = self.opciones[self.i]
			if opcion.accion:
				if not opcion.callado:
					self.app.son("menu_ok")
				opcion.accion()
			elif opcion.ajuste:
				self.app.son("menu_ajuste")
				opcion.ajuste(1)
				self.leer()
			else:
				self.leer()
		elif tecla in (pygame.K_LEFT, pygame.K_RIGHT):
			if self.opciones and self.opciones[self.i].ajuste:
				self.app.son("menu_ajuste")
				paso = 10 if (getattr(ev, "mod", 0) or 0) & pygame.KMOD_CTRL else 1
				self.opciones[self.i].ajuste(paso if tecla == pygame.K_RIGHT else -paso)
				self.leer()
		elif tecla in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
			if self.escapable:
				self.app.son("menu_atras")
				self.app.cerrar(self)
		elif tecla == pygame.K_F1:
			self._ayuda()
		elif _historial(self.app, ev):
			pass
		elif tecla == pygame.K_PERIOD:
			self.leer()
		else:
			self._saltar_a_letra(ev)

	def _ayuda(self) -> None:
		"""F1: la ayuda de la opción; con Mayúsculas o si no tiene, la del menú."""
		opcion = self.opciones[self.i] if self.opciones else None
		if opcion is not None and opcion.ayuda:
			self.app.decir_menu(opcion.ayuda)
		elif self.ayuda_general:
			self.app.decir_menu(self.ayuda_general)
		else:
			self.app.decir_menu(tr("Flechas arriba y abajo para moverte, Intro para elegir, izquierda y derecha para cambiar un valor, Escape para volver."))

	def _saltar_a_letra(self, ev: Any) -> None:
		"""Una letra lleva a la siguiente opción que empieza por ella."""
		letra = llana((getattr(ev, "unicode", "") or "")[:1])
		if not letra or not letra.isalnum():
			return
		total = len(self.opciones)
		for distancia in range(1, total + 1):
			candidata = (self.i + distancia) % total
			if llana(self.opciones[candidata].texto[:1]) == letra:
				self.app.son("menu_mover")
				self.i = candidata
				self.leer()
				return

	def cerrado(self) -> None:
		if self.al_cerrar:
			self.al_cerrar()


class Lector(Pantalla):
	"""Texto largo que se recorre párrafo a párrafo: informes, explicaciones, manual resumido."""

	def __init__(self, app: Any, titulo: str, texto: str | Sequence[str], al_cerrar: Callable[[], None] | None = None) -> None:
		super().__init__(app)
		self.titulo = titulo
		lineas = texto.split("\n") if isinstance(texto, str) else list(texto)
		self.lineas = [linea.strip() for linea in lineas if linea.strip()] or [tr("No hay nada que leer.")]
		self.i = 0
		self.al_cerrar = al_cerrar

	def al_entrar(self) -> None:
		self.app.decir_menu(tr("{titulo}. {total} párrafos. Flechas arriba y abajo para leer, Escape para volver. {linea}", titulo=self.titulo, total=len(self.lineas), linea=self.lineas[self.i]))

	def _decir(self) -> None:
		self.app.decir_menu(self.lineas[self.i])

	def tecla(self, ev: Any) -> None:
		tecla = ev.key
		if tecla in (pygame.K_DOWN, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
			if self.i >= len(self.lineas) - 1:
				self.app.son("menu_borde")
				self.app.decir_menu(tr("Fin del texto. {linea}", linea=self.lineas[self.i]))
				return
			self.i += 1
			self.app.son("menu_mover")
			self._decir()
		elif tecla == pygame.K_UP:
			if self.i == 0:
				self.app.son("menu_borde")
			else:
				self.i -= 1
				self.app.son("menu_mover")
			self._decir()
		elif tecla == pygame.K_HOME:
			self.i = 0
			self._decir()
		elif tecla == pygame.K_END:
			self.i = len(self.lineas) - 1
			self._decir()
		elif tecla == pygame.K_a and (getattr(ev, "mod", 0) or 0) & pygame.KMOD_CTRL:
			self.app.decir(" ".join(self.lineas), True, False)
		elif tecla in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
			self.app.son("menu_atras")
			self.app.cerrar(self)
		elif tecla == pygame.K_F1:
			self.app.decir_menu(tr("Flecha abajo o Intro leen el párrafo siguiente, flecha arriba el anterior, Inicio y Fin van a los extremos, Control A lo lee todo seguido y Escape vuelve. Párrafo {n} de {total}.", n=self.i + 1, total=len(self.lineas)))
		elif _historial(self.app, ev):
			pass
		elif tecla == pygame.K_PERIOD:
			self._decir()

	def cerrado(self) -> None:
		if self.al_cerrar:
			self.al_cerrar()


class Tabla(Pantalla):
	"""Tabla hablada: filas con arriba y abajo, columnas con izquierda y derecha.

	Es la forma de consultar asentamientos, tecnologías, tratados, naves... Cada fila tiene un
	identificador; ``al_elegir(id)`` se llama con Intro (normalmente abre el menú de acciones) y
	``detalle(id)`` da la explicación completa, que se oye con Tabulador.
	"""

	def __init__(self, app: Any, titulo: Texto, columnas: Sequence[str], filas: Callable[[], list[tuple[str, Sequence[Any]]]],
			al_elegir: Callable[[str], None] | None = None, detalle: Callable[[str], str] | None = None, ayuda: str = "", vacia: str = "",
			teclas: dict[int, Callable[[str | None], None]] | None = None, generales: Sequence[Opcion] = ()) -> None:
		super().__init__(app)
		self._titulo = titulo
		self.columnas = list(columnas)
		self._fuente = filas
		self.al_elegir = al_elegir
		self.detalle = detalle
		self.ayuda = ayuda
		self.vacia = vacia or tr("No hay nada en esta lista.")
		self.teclas = teclas or {}
		# Acciones que no dependen de una fila (crear, fundar...): se abren con la tecla Aplicaciones o con N.
		self.generales = list(generales)
		self.todas: list[tuple[str, Sequence[Any]]] = []
		self.filas: list[tuple[str, Sequence[Any]]] = []
		self.i = 0
		self.c = 0
		self.filtro = ""

	@property
	def titulo(self) -> str:
		"""Título actual."""
		return self._titulo() if callable(self._titulo) else self._titulo

	def identificador(self) -> str | None:
		"""Identificador de la fila actual."""
		return self.filas[self.i][0] if 0 <= self.i < len(self.filas) else None

	def refrescar(self) -> None:
		"""Vuelve a pedir las filas sin perder el sitio: se queda en el mismo elemento si sigue existiendo."""
		anterior = self.identificador()
		self.todas = list(self._fuente())
		buscado = self.filtro.lower()
		self.filas = [f for f in self.todas if not buscado or any(buscado in str(celda).lower() for celda in f[1])]
		ids = [identificador for identificador, _celdas in self.filas]
		if anterior in ids:
			self.i = ids.index(anterior)
		self.i = max(0, min(self.i, len(self.filas) - 1))

	def _celda(self, columna: int) -> str:
		celdas = self.filas[self.i][1]
		valor = str(celdas[columna]) if columna < len(celdas) else ""
		return valor or tr("sin datos")

	def _fila(self, completa: bool = False) -> str:
		"""Texto de la fila: la primera columna, o todas con su nombre."""
		if not self.filas:
			return self.vacia
		if completa:
			trozos = [f"{self.columnas[c]}: {self._celda(c)}" if c else self._celda(0) for c in range(len(self.columnas))]
			return unir(trozos)
		posicion = tr(". {n} de {total}", n=self.i + 1, total=len(self.filas)) if self.app.opcion("voz.posicion_menus", True) else ""
		# La posición empieza por un punto: si la celda ya acaba en uno, no se dice dos veces.
		if self.c == 0:
			return (self._celda(0).rstrip("。.") if posicion else self._celda(0)) + posicion
		valor = self._celda(self.c)
		return f"{self._celda(0).rstrip('。.')}{separador()}{self.columnas[self.c]}: {valor.rstrip('。.') if posicion else valor}{posicion}"

	def al_entrar(self) -> None:
		self.refrescar()
		partes = [self.titulo]
		if self.filtro:
			partes.append(tr("Filtrado por {texto}", texto=self.filtro))
		partes.append(tr("{total} elementos", total=len(self.filas)) if self.filas else self.vacia)
		if self.filas:
			partes.append(self._fila())
		self.app.decir_menu(unir(partes))

	def tecla(self, ev: Any) -> None:
		tecla = ev.key
		modificadores = getattr(ev, "mod", 0) or 0
		total = len(self.filas)
		if tecla in self.teclas:
			self.teclas[tecla](self.identificador())
		elif tecla in (pygame.K_DOWN, pygame.K_UP) and total:
			nuevo = self.i + (1 if tecla == pygame.K_DOWN else -1)
			if nuevo < 0 or nuevo >= total:
				self.app.son("menu_borde")
				nuevo %= total
			else:
				self.app.son("menu_mover")
			self.i = nuevo
			self.app.decir_menu(self._fila())
		elif tecla in (pygame.K_LEFT, pygame.K_RIGHT) and total:
			nueva = self.c + (1 if tecla == pygame.K_RIGHT else -1)
			if nueva < 0 or nueva >= len(self.columnas):
				self.app.son("menu_borde")
			else:
				self.c = nueva
				self.app.son("lista_columna")
			self.app.decir_menu(f"{self.columnas[self.c]}: {self._celda(self.c)}")
		elif pygame.K_1 <= tecla <= pygame.K_9 and modificadores & pygame.KMOD_CTRL and total:
			columna = tecla - pygame.K_1
			if columna < len(self.columnas):
				self.app.decir_menu(f"{self.columnas[columna]}: {self._celda(columna)}")
		elif tecla == pygame.K_HOME and total:
			self.i = 0
			self.app.son("menu_mover")
			self.app.decir_menu(self._fila())
		elif tecla == pygame.K_END and total:
			self.i = total - 1
			self.app.son("menu_mover")
			self.app.decir_menu(self._fila())
		elif tecla in (pygame.K_RETURN, pygame.K_KP_ENTER):
			if total and self.al_elegir:
				self.app.son("menu_ok")
				self.al_elegir(self.filas[self.i][0])
			elif not total and self.generales:
				self._menu_general()
		elif tecla == pygame.K_SPACE and total:
			self.app.decir_menu(self._fila(True))
		elif tecla == pygame.K_TAB and total:
			if self.detalle:
				self.app.abrir(Lector(self.app, self._celda(0), self.detalle(self.filas[self.i][0])))
			else:
				self.app.decir_menu(self._fila(True))
		elif tecla in (pygame.K_MENU, pygame.K_n) and self.generales and not (modificadores & pygame.KMOD_CTRL):
			self._menu_general()
		elif tecla == pygame.K_F3 or (tecla == pygame.K_f and modificadores & pygame.KMOD_CTRL):
			self.app.abrir(EntradaTexto(self.app, tr("Filtrar la lista. Escribe parte de un nombre, o déjalo vacío para verla entera"), self._filtrar, self.filtro))
		elif tecla in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
			self.app.son("menu_atras")
			self.app.cerrar(self)
		elif tecla == pygame.K_F1:
			general = tr("Arriba y abajo cambian de fila; izquierda y derecha recorren las columnas; Control más un número lee esa columna; Espacio lee la fila entera; Tabulador abre la explicación completa; Intro abre las acciones; F3 filtra; Escape vuelve.")
			extra = tr(" N abre las acciones generales de esta lista.") if self.generales else ""
			self.app.decir_menu((self.ayuda + " " if self.ayuda else "") + general + extra)
		elif _historial(self.app, ev):
			pass
		elif tecla == pygame.K_PERIOD:
			self.app.decir_menu(self._fila())
		else:
			letra = llana((getattr(ev, "unicode", "") or "")[:1])
			if letra and letra.isalnum() and total and not modificadores & (pygame.KMOD_CTRL | pygame.KMOD_ALT):
				for distancia in range(1, total + 1):
					candidata = (self.i + distancia) % total
					if llana(str(self.filas[candidata][1][0])[:1]) == letra:
						self.i = candidata
						self.app.son("menu_mover")
						self.app.decir_menu(self._fila())
						return

	def _menu_general(self) -> None:
		self.app.son("menu_ok")
		self.app.abrir(Menu(self.app, tr("Acciones de {titulo}", titulo=self.titulo), self.generales))

	def _filtrar(self, texto: str) -> None:
		self.filtro = texto.strip()
		self.i = 0


class Dialogo(Pantalla):
	"""Escena narrada: Intro avanza, flecha arriba repite, Escape la salta entera.

	Cada línea es ``(quien, texto)`` o ``(quien, texto, clave_de_voz)``. Si hay narración grabada
	o generada para la clave, suena ella y el texto va al braille y al historial; si no, lo dice
	el lector de pantalla.
	"""

	def __init__(self, app: Any, lineas: Sequence[Sequence[str]], al_terminar: Callable[[], None] | None = None) -> None:
		super().__init__(app)
		self.lineas = [tuple(linea) for linea in lineas]
		self.i = 0
		self.al_terminar = al_terminar
		self.primera = True
		# En espera, la escena no empieza sola: avisa de que alguien quiere hablar y suena con Intro.
		self.en_espera = False

	def _anunciar(self) -> None:
		"""Dice, sin cortar lo que se esté leyendo, quién quiere hablar."""
		quien = self.lineas[self.i][0] or "Narrador"
		self.app.decir(tr("{quien} tiene algo que contarte. Pulsa Intro para oírlo o Escape para dejarlo.", quien=tr(quien)), False, False)

	def _decir(self) -> None:
		linea = self.lineas[self.i]
		quien, texto = linea[0], linea[1]
		clave = linea[2] if len(linea) > 2 else ""
		extra = ""
		if self.primera:
			extra = tr(" Pulsa Intro para continuar.")
			self.primera = False
		self.app.narrar(quien, texto, clave, extra)

	def al_entrar(self) -> None:
		if self.i >= len(self.lineas):
			self.app.cerrar(self)
		elif self.en_espera:
			self._anunciar()
		else:
			self._decir()

	def cerrado(self) -> None:
		self.app.callar_narracion()
		if self.al_terminar:
			funcion = self.al_terminar
			self.al_terminar = None
			funcion()

	def tecla(self, ev: Any) -> None:
		tecla = ev.key
		if self.en_espera and tecla in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_DOWN, pygame.K_RIGHT, pygame.K_UP, pygame.K_PERIOD):
			self.en_espera = False
			self._decir()
		elif tecla in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_DOWN, pygame.K_RIGHT):
			self.i += 1
			if self.i >= len(self.lineas):
				self.app.cerrar(self)
			else:
				self._decir()
		elif tecla in (pygame.K_UP, pygame.K_PERIOD):
			self._decir()
		elif tecla == pygame.K_LEFT:
			self.i = max(0, self.i - 1)
			self._decir()
		elif tecla == pygame.K_ESCAPE:
			self.app.voz.callar()
			self.app.cerrar(self)
		elif tecla == pygame.K_F1:
			self.app.decir_menu(tr("Intro o flecha abajo siguen, flecha arriba repite, flecha izquierda vuelve atrás y Escape salta la escena."))
		else:
			_historial(self.app, ev)


class EntradaTexto(Pantalla):
	"""Pide un texto por teclado, diciendo cada letra que se escribe.

	Intro acepta, Escape cancela, Retroceso borra, flecha arriba o F1 leen lo escrito y Control V
	pega. Con ``propuestas`` (lista o función), Tabulador pasa de una a otra y la deja escrita:
	nombres al azar, valores frecuentes. Con ``numerico`` solo se aceptan cifras, coma, punto y signo.
	"""

	# La respuesta se dice después de que el menú de debajo vuelva a hablar, no tapada por él.
	cerrado_al_final = True

	def __init__(self, app: Any, titulo: str, al_aceptar: Callable[[str], None], inicial: str = "", maximo: int = 120,
			ayuda: str = "", propuestas: Sequence[str] | Callable[[], Sequence[str]] | None = None, numerico: bool = False) -> None:
		super().__init__(app)
		self.titulo = titulo
		self.al_aceptar = al_aceptar
		self.texto = inicial or ""
		self.maximo = maximo
		self.ayuda = ayuda
		self.aceptado = False
		self._propuestas = propuestas
		self.i_propuesta = -1
		self.numerico = numerico

	def propuestas(self) -> list[str]:
		"""Propuestas disponibles ahora."""
		origen = self._propuestas() if callable(self._propuestas) else self._propuestas
		return [str(t)[: self.maximo] for t in (origen or []) if str(t).strip()]

	def _leer(self) -> str:
		return self.texto if self.texto else tr("Vacío")

	def al_entrar(self) -> None:
		partes = [self.titulo]
		if self.texto:
			partes.append(tr("Ya escrito: {texto}", texto=self.texto))
		if self.propuestas():
			partes.append(tr("Tabulador propone valores"))
		partes.append(tr("Escribe y pulsa Intro; Escape cancela"))
		self.app.decir_menu(unir(partes))

	def _anadir(self, trozo: str) -> None:
		for letra in trozo:
			if len(self.texto) >= self.maximo:
				self.app.son("menu_borde")
				return
			if self.numerico and letra not in "0123456789,.-":
				self.app.son("menu_borde")
				continue
			if letra.isprintable():
				self.texto += letra
		self.app.son("texto_tecla")
		if len(trozo) == 1:
			self.app.decir(tr("espacio") if trozo == " " else trozo, True, False)
		else:
			self.app.decir(self._leer(), True, False)

	def texto_tecleado(self, texto: str) -> None:
		self._anadir(texto)

	def tecla(self, ev: Any) -> None:
		tecla = ev.key
		modificadores = getattr(ev, "mod", 0) or 0
		if tecla in (pygame.K_RETURN, pygame.K_KP_ENTER):
			self.aceptado = True
			self.app.son("menu_ok")
			self.app.cerrar(self)
		elif tecla == pygame.K_ESCAPE:
			self.app.son("menu_atras")
			self.app.cerrar(self)
		elif tecla == pygame.K_BACKSPACE:
			if self.texto:
				borrada = self.texto[-1]
				self.texto = self.texto[:-1]
				self.app.son("texto_borrar")
				self.app.decir(tr("borrado {letra}", letra=tr("espacio") if borrada == " " else borrada), True, False)
			else:
				self.app.son("menu_borde")
		elif tecla in (pygame.K_UP, pygame.K_F1):
			self.app.decir((self.ayuda.rstrip("。.") + separador() if self.ayuda and tecla == pygame.K_F1 else "") + self._leer(), True, False)
		elif tecla == pygame.K_TAB:
			lista = self.propuestas()
			if lista:
				self.i_propuesta = (self.i_propuesta + (-1 if modificadores & pygame.KMOD_SHIFT else 1)) % len(lista)
				self.texto = lista[self.i_propuesta]
				self.app.son("menu_ajuste")
				self.app.decir(self.texto, True, False)
		elif tecla == pygame.K_v and modificadores & pygame.KMOD_CTRL:
			self._anadir(self.app.portapapeles())
		elif tecla == pygame.K_DELETE:
			self.texto = ""
			self.app.son("texto_borrar")
			self.app.decir(tr("Vacío"), True, False)

	def cerrado(self) -> None:
		if self.aceptado:
			self.al_aceptar(self.texto.strip())


class Formulario(Menu):
	"""Formulario hablado: un menú con un campo por línea y, al final, Aceptar.

	Izquierda y derecha cambian el valor de un campo; Intro abre la lista de opciones o deja
	escribir. ``previa(valores)`` devuelve el texto de lo que pasará, que se puede oír antes de
	aceptar. ``al_aceptar(valores)`` recibe los valores; si devuelve un texto, es un error y el
	formulario sigue abierto.
	"""

	def __init__(self, app: Any, titulo: str, campos: Sequence[Campo], al_aceptar: Callable[[dict[str, Any]], str | None],
			previa: Callable[[dict[str, Any]], str] | None = None, intro: str | None = None, etiqueta_aceptar: str = "",
			al_cambiar: Callable[[str, Any], None] | None = None) -> None:
		self.campos = list(campos)
		self._al_cambiar = al_cambiar
		self.valores: dict[str, Any] = {}
		self._al_aceptar = al_aceptar
		self._previa = previa
		self._etiqueta_aceptar = etiqueta_aceptar or tr("Aceptar")
		for campo in self.campos:
			self.valores[campo.clave] = self._inicial(campo)
		super().__init__(app, titulo, self._opciones, intro=intro)

	# --- Valores ----------------------------------------------------------------

	def _lista(self, campo: Campo) -> list[tuple[Any, str]]:
		"""Opciones de un campo, calculadas si dependen de otros."""
		return list(campo.opciones(self.valores) if callable(campo.opciones) else campo.opciones)

	def _inicial(self, campo: Campo) -> Any:
		if campo.tipo == "opcion":
			lista = self._lista(campo)
			valores = [valor for valor, _texto in lista]
			if campo.defecto in valores:
				return campo.defecto
			return valores[0] if valores else None
		if campo.tipo == "multiple":
			return list(campo.defecto or [])
		if campo.tipo == "si_no":
			return bool(campo.defecto)
		if campo.tipo in ("entero", "decimal"):
			base = campo.defecto if campo.defecto is not None else (campo.minimo if campo.minimo is not None else 0)
			return int(base) if campo.tipo == "entero" else float(base)
		return str(campo.defecto or "")

	def _cambiado(self, campo: Campo) -> None:
		"""Avisa del cambio de un campo (opciones que se aplican al momento) y revisa los que dependen de él."""
		self._revisar_dependientes()
		if self._al_cambiar is not None:
			self._al_cambiar(campo.clave, self.valores[campo.clave])

	def _revisar_dependientes(self) -> None:
		"""Si la elección de un campo ya no existe porque cambió otro, vuelve a la primera opción válida."""
		for campo in self.campos:
			if campo.tipo == "opcion" and callable(campo.opciones):
				valores = [valor for valor, _texto in self._lista(campo)]
				if self.valores[campo.clave] not in valores:
					self.valores[campo.clave] = valores[0] if valores else None
			elif campo.tipo == "multiple" and callable(campo.opciones):
				valores = [valor for valor, _texto in self._lista(campo)]
				self.valores[campo.clave] = [v for v in self.valores[campo.clave] if v in valores]

	def _texto_valor(self, campo: Campo) -> str:
		valor = self.valores[campo.clave]
		if campo.tipo == "opcion":
			for candidato, texto in self._lista(campo):
				if candidato == valor:
					return texto
			return tr("sin opciones disponibles")
		if campo.tipo == "multiple":
			elegidos = [texto for candidato, texto in self._lista(campo) if candidato in valor]
			return enumerar(elegidos) if elegidos else tr("ninguno")
		if campo.tipo == "si_no":
			return tr("sí") if valor else tr("no")
		if campo.tipo == "decimal":
			return f"{valor:g}".replace(".", ",")
		if campo.tipo == "entero":
			return str(valor)
		return valor or tr("vacío")

	# --- Opciones del menú ------------------------------------------------------

	def _opciones(self) -> list[Opcion]:
		opciones: list[Opcion] = []
		for campo in self.campos:
			opciones.append(Opcion(lambda c=campo: f"{c.etiqueta}: {self._texto_valor(c)}", lambda c=campo: self._editar(c),
				(lambda delta, c=campo: self._ajustar(c, delta)) if campo.tipo in ("opcion", "si_no", "entero", "decimal") else None, campo.ayuda or None))
		if self._previa is not None:
			opciones.append(Opcion(tr("Oír qué pasará"), lambda: self.app.decir(self._previa(self.valores), True, False),
				ayuda=tr("Dice el resultado previsto con los valores actuales, sin hacer nada todavía."), callado=True))
		opciones.append(Opcion(self._etiqueta_aceptar, self._aceptar, ayuda=tr("Confirma con los valores que has puesto.")))
		return opciones

	def _ajustar(self, campo: Campo, delta: int) -> None:
		if campo.tipo == "si_no":
			self.valores[campo.clave] = not self.valores[campo.clave]
		elif campo.tipo == "opcion":
			valores = [valor for valor, _texto in self._lista(campo)]
			if valores:
				actual = valores.index(self.valores[campo.clave]) if self.valores[campo.clave] in valores else 0
				self.valores[campo.clave] = valores[(actual + (1 if delta > 0 else -1)) % len(valores)]
		else:
			nuevo = self.valores[campo.clave] + delta * campo.paso
			if campo.minimo is not None:
				nuevo = max(campo.minimo, nuevo)
			if campo.maximo is not None:
				nuevo = min(campo.maximo, nuevo)
			self.valores[campo.clave] = int(round(nuevo)) if campo.tipo == "entero" else round(float(nuevo), 4)
		self._cambiado(campo)

	def _editar(self, campo: Campo) -> None:
		"""Intro sobre un campo: lista de opciones, casillas o escritura."""
		if campo.tipo == "si_no":
			self._ajustar(campo, 1)
			self.leer()
		elif campo.tipo == "opcion":
			lista = self._lista(campo)
			if not lista:
				self.app.son("error")
				self.app.decir(tr("No hay opciones disponibles para {campo}.", campo=campo.etiqueta), True)
				return

			def elegir(valor: Any) -> None:
				self.valores[campo.clave] = valor
				self._cambiado(campo)
				self.app.cerrar()

			opciones = [Opcion(texto, lambda v=valor: elegir(v), ayuda=(lambda v=valor: campo.detalle(v, self.valores)) if campo.detalle else None) for valor, texto in lista]
			menu = Menu(self.app, campo.etiqueta, opciones, intro=tr("F1 explica cada opción") if campo.detalle else None)
			valores = [valor for valor, _texto in lista]
			if self.valores[campo.clave] in valores:
				menu.i = valores.index(self.valores[campo.clave])
			self.app.abrir(menu)
		elif campo.tipo == "multiple":
			def alternar(valor: Any) -> None:
				marcados = self.valores[campo.clave]
				if valor in marcados:
					marcados.remove(valor)
					self.app.son("casilla_no")
				else:
					marcados.append(valor)
					self.app.son("casilla_si")
				self._cambiado(campo)

			def opciones_casillas() -> list[Opcion]:
				return [Opcion(lambda v=valor, t=texto: f"{t}: {tr('marcado') if v in self.valores[campo.clave] else tr('sin marcar')}",
					lambda v=valor: (alternar(v), self.app.cima().leer()), ayuda=(lambda v=valor: campo.detalle(v, self.valores)) if campo.detalle else None, callado=True)
					for valor, texto in self._lista(campo)]

			self.app.abrir(Menu(self.app, campo.etiqueta, opciones_casillas, intro=tr("Intro marca o desmarca")))
		else:
			numerico = campo.tipo in ("entero", "decimal")

			def aceptar(texto: str) -> None:
				if not numerico:
					self.valores[campo.clave] = texto
					self._cambiado(campo)
					return
				try:
					numero = float(texto.replace(",", "."))
				except ValueError:
					self.app.son("error")
					self.app.decir(tr("Eso no es un número."), True)
					return
				if campo.minimo is not None:
					numero = max(campo.minimo, numero)
				if campo.maximo is not None:
					numero = min(campo.maximo, numero)
				self.valores[campo.clave] = int(round(numero)) if campo.tipo == "entero" else numero
				self._cambiado(campo)

			inicial = "" if numerico else self.valores[campo.clave]
			self.app.abrir(EntradaTexto(self.app, campo.etiqueta, aceptar, inicial, ayuda=campo.ayuda, propuestas=campo.propuestas, numerico=numerico))

	def _aceptar(self) -> None:
		for campo in self.campos:
			valor = self.valores[campo.clave]
			# En una lista, la cadena vacía es un valor legítimo («al azar», «el de serie»): solo falta si no hay opción.
			vacio = valor is None or (valor == "" and campo.tipo != "opcion") or (campo.tipo == "multiple" and not valor)
			if campo.obligatorio and vacio and campo.tipo != "si_no":
				self.app.son("error")
				self.app.decir(tr("Falta rellenar {campo}.", campo=campo.etiqueta), True)
				return
		error = self._al_aceptar(dict(self.valores))
		if error:
			self.app.son("error")
			self.app.decir(error, True)
			return
		if self in self.app.pila:
			self.app.cerrar(self)


def confirmar(app: Any, pregunta: str, al_si: Callable[[], None], etiqueta_si: str = "", etiqueta_no: str = "") -> None:
	"""Pregunta de sí o no antes de algo irreversible. La opción segura va primero."""
	def si() -> None:
		app.cerrar()
		al_si()

	app.abrir(Menu(app, pregunta, [
		Opcion(etiqueta_no or tr("No, dejarlo como está"), lambda: app.cerrar(), ayuda=tr("No hace nada y vuelve.")),
		Opcion(etiqueta_si or tr("Sí, hacerlo"), si, ayuda=tr("Confirma la acción.")),
	], escapable=False, teclas={pygame.K_ESCAPE: lambda: app.cerrar()}))
