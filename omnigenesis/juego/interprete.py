"""Presenta en la interfaz hablada lo que la capa común describe.

La capa de presentación devuelve cosas neutras (una vista, un documento, un menú, un
formulario, un mensaje...). Este módulo las convierte en pantallas habladas: la vista en una
tabla con su menú de acciones, el documento en un lector, el formulario en un menú de campos.
Así las dos interfaces del juego ofrecen exactamente lo mismo.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

import pygame

from ..nucleo.i18n import tr
from ..presentacion import aplicacion, hitos
from ..presentacion import modelo as M
from . import menus

log = logging.getLogger(__name__)

TECLAS = {
	"f2": pygame.K_F2, "f3": pygame.K_F3, "f4": pygame.K_F4, "f5": pygame.K_F5, "f6": pygame.K_F6, "f7": pygame.K_F7, "f8": pygame.K_F8,
	"escape": pygame.K_ESCAPE, "f9": pygame.K_F9, "f10": pygame.K_F10, "f11": pygame.K_F11, "espacio": pygame.K_SPACE, "tab": pygame.K_TAB, "insert": pygame.K_INSERT,
	"suprimir": pygame.K_DELETE,
}


def tecla_de(nombre: str) -> int | None:
	"""Código de tecla de pygame para un nombre neutro («f5», «espacio», una letra o una cifra)."""
	nombre = nombre.lower()
	if nombre in TECLAS:
		return TECLAS[nombre]
	if len(nombre) == 1 and nombre.isalnum():
		return ord(nombre)
	return None


def mostrar(app: Any, cosa: Any) -> None:
	"""Presenta lo que devuelve una acción: una cosa, una lista de cosas o nada."""
	if cosa is None:
		return
	if isinstance(cosa, (list, tuple)):
		mensajes: list[M.Mensaje] = []
		pantallas: list[Any] = []
		hubo_control = False
		for elemento in cosa:
			if isinstance(elemento, (list, tuple)):
				mostrar(app, elemento)
			elif isinstance(elemento, M.Mensaje):
				mensajes.append(elemento)
			elif isinstance(elemento, M.Control):
				# Las órdenes a la interfaz se cumplen en su sitio, antes de abrir lo que venga detrás.
				_control(app, elemento, callado=True)
				hubo_control = True
			elif elemento is not None:
				pantallas.append(elemento)
		if mensajes:
			for sonido in dict.fromkeys(m.sonido for m in mensajes if m.sonido):
				app.son(sonido)
			app.decir(" ".join(m.texto for m in mensajes if m.texto), not all(m.sin_interrumpir for m in mensajes))
		# Se apilan al revés para que la primera quede arriba; las de debajo hablarán al quedar a la vista.
		for indice, elemento in enumerate(reversed(pantallas)):
			_abrir(app, elemento, callada=indice < len(pantallas) - 1, tras_mensaje=bool(mensajes))
		if not pantallas and hubo_control and app.cima() is not None:
			# Tras volver o refrescar, la pantalla que queda arriba se actualiza (sin cortar el mensaje, si lo hubo).
			app.sin_interrumpir = bool(mensajes)
			try:
				app.cima().al_entrar()
			finally:
				app.sin_interrumpir = False
		return
	_abrir(app, cosa)


def _abrir(app: Any, cosa: Any, callada: bool = False, tras_mensaje: bool = False) -> None:
	"""Abre una sola cosa. Con ``callada`` se apila sin presentarse (hablará cuando quede arriba).

	Con ``tras_mensaje`` la pantalla se presenta sin cortar el mensaje que se acaba de decir.
	"""
	if isinstance(cosa, M.Mensaje):
		if cosa.sonido:
			app.son(cosa.sonido)
		app.decir(cosa.texto, not cosa.sin_interrumpir)
		return
	if isinstance(cosa, M.Control):
		_control(app, cosa)
		return
	pantalla = _pantalla(app, cosa)
	if pantalla is None:
		return
	if callada:
		app.pila.append(pantalla)
	elif tras_mensaje:
		app.sin_interrumpir = True
		try:
			app.abrir(pantalla)
		finally:
			app.sin_interrumpir = False
	else:
		app.abrir(pantalla)


def _pantalla(app: Any, cosa: Any) -> Any:
	"""Construye la pantalla hablada que corresponde a una cosa neutra."""
	if isinstance(cosa, M.Vista):
		return PantallaVista(app, cosa)
	if isinstance(cosa, M.Documento):
		return menus.Lector(app, cosa.titulo, cosa.texto)
	if isinstance(cosa, M.Eleccion):
		return _menu(app, cosa)
	if isinstance(cosa, M.Formulario):
		return _formulario(app, cosa)
	if isinstance(cosa, M.Narracion):
		dialogo = menus.Dialogo(app, cosa.lineas, (lambda: mostrar(app, cosa.al_terminar())) if cosa.al_terminar else None)
		dialogo.en_espera = cosa.espera
		return dialogo
	if isinstance(cosa, M.Tarea):
		return Espera(app, cosa)
	if isinstance(cosa, M.Pregunta):
		return _pregunta(app, cosa)
	if isinstance(cosa, M.Automatico):
		return Automatica(app, cosa)
	log.error("No sé presentar %r", type(cosa).__name__)
	return None


def _control(app: Any, control: M.Control, callado: bool = False) -> None:
	"""Órdenes para la propia interfaz. Con ``callado`` las pantallas se quitan sin que hable la de debajo."""
	if control.accion == "volver":
		for _ in range(max(1, control.niveles)):
			if len(app.pila) > 1:
				if callado:
					app.pila.pop()
				else:
					app.cerrar()
	elif control.accion == "base":
		del app.pila[1:]
	elif control.accion == "inicio":
		from ..presentacion import aplicacion
		app.sesion.cerrar_partida()
		app.vaciar()
		mostrar(app, aplicacion.menu_principal(app.sesion))
	elif control.accion == "refrescar":
		cima = app.cima()
		if cima is not None and not callado:
			cima.al_entrar()
	elif control.accion == "salir":
		app.sesion.al_cerrar_ventana()
		app.salir()
	elif control.accion == "abrir_url":
		try:
			os.startfile(control.dato)  # type: ignore[attr-defined]
			app.decir(tr("Abriendo en tu navegador."), True)
		except (OSError, AttributeError):
			app.son("error")
			app.decir(tr("No se pudo abrir. La dirección es {url}", url=control.dato), True)


def _menu(app: Any, eleccion: M.Eleccion) -> menus.Menu:
	"""Menú hablado a partir de una elección neutra."""
	def opciones() -> list[menus.Opcion]:
		origen = eleccion.opciones() if callable(eleccion.opciones) else eleccion.opciones
		lista = []
		for opcion in origen:
			accion = (lambda o=opcion: mostrar(app, o.accion())) if opcion.accion else None
			lista.append(menus.Opcion(opcion.vivo or opcion.texto, accion, ayuda=opcion.ayuda or None, callado=opcion.callado))
		return lista

	teclas = {}
	for nombre, funcion in eleccion.atajos.items():
		codigo = tecla_de(nombre)
		if codigo is not None:
			teclas[codigo] = lambda f=funcion: mostrar(app, f())
	return menus.Menu(app, eleccion.titulo, opciones, escapable=eleccion.escapable, intro=eleccion.introduccion or None, teclas=teclas, ayuda=eleccion.ayuda)


def _formulario(app: Any, formulario: M.Formulario) -> menus.Formulario:
	"""Formulario hablado a partir de uno neutro."""
	pendiente: list[Any] = []

	def aceptar(valores: dict[str, Any]) -> str | None:
		if formulario.al_aceptar is None:
			return None
		resultado = formulario.al_aceptar(valores)
		if isinstance(resultado, str):
			return resultado
		pendiente.append(resultado)
		return None

	pantalla = menus.Formulario(app, formulario.titulo, formulario.campos, aceptar, formulario.previa, formulario.introduccion or None,
		formulario.etiqueta_aceptar, formulario.al_cambiar)
	# Lo que haya que abrir después se abre cuando el formulario ya se ha cerrado.
	pantalla.al_cerrar = lambda: mostrar(app, pendiente.pop()) if pendiente else None
	pantalla.cerrado_al_final = True
	return pantalla


def _pregunta(app: Any, pregunta: M.Pregunta) -> menus.Menu:
	"""Confirmación con la opción segura primero."""
	def si() -> None:
		app.cerrar()
		mostrar(app, pregunta.al_si())

	return menus.Menu(app, pregunta.texto, [
		menus.Opcion(pregunta.etiqueta_no or tr("No, dejarlo como está"), lambda: app.cerrar(), ayuda=tr("No hace nada y vuelve.")),
		menus.Opcion(pregunta.etiqueta_si or tr("Sí, hacerlo"), si, ayuda=tr("Confirma la acción.")),
	], escapable=False, teclas={pygame.K_ESCAPE: lambda: app.cerrar()})


class PantallaVista(menus.Tabla):
	"""Tabla hablada de una vista, con su menú de acciones."""

	def __init__(self, app: Any, vista: M.Vista) -> None:
		self.vista = vista
		generales = [menus.Opcion(a.etiqueta, lambda a=a: self.ejecutar(a, None), ayuda=a.ayuda or None) for a in vista.acciones if not a.necesita_fila]
		super().__init__(app, vista.titulo, list(vista.columnas), vista.filas, self._acciones_de, vista.detalle, vista.ayuda, vista.vacia, generales=generales)

	def al_entrar(self) -> None:
		super().al_entrar()
		if not self.filas and self.vista.resumen is not None:
			self.app.decir(self.vista.resumen(), False, False)

	def _acciones_de(self, identificador: str) -> None:
		"""Intro sobre una fila: menú con los detalles y todo lo que se puede hacer con ella."""
		nombre = str(self.filas[self.i][1][0]) if self.filas else ""

		def opciones() -> list[menus.Opcion]:
			lista: list[menus.Opcion] = []
			if self.vista.detalle is not None:
				lista.append(menus.Opcion(tr("Detalles"), lambda: self.app.abrir(menus.Lector(self.app, nombre, self.vista.detalle(identificador))),
					ayuda=tr("Explicación completa, párrafo a párrafo.")))
			for accion in self.vista.acciones:
				lista.append(menus.Opcion(accion.etiqueta, lambda a=accion: self.ejecutar(a, identificador if a.necesita_fila else None), ayuda=lambda a=accion: self._ayuda(a, identificador)))
			return lista

		directas = [a for a in self.vista.acciones if a.necesita_fila]
		if self.vista.detalle is None and len(directas) == 1 and len(self.vista.acciones) == 1:
			self.ejecutar(directas[0], identificador)
			return
		self.app.abrir(menus.Menu(self.app, nombre, opciones))

	def _ayuda(self, accion: M.Accion, identificador: str | None) -> str:
		"""F1 sobre una acción: su ayuda y, si ahora no se puede, el motivo."""
		motivo = accion.disponible(identificador) if accion.disponible else ""
		return (accion.ayuda + " " if accion.ayuda else "") + (tr("Ahora no se puede: {motivo}", motivo=motivo) if motivo else "")

	def ejecutar(self, accion: M.Accion, identificador: str | None) -> None:
		"""Lleva a cabo una acción: comprueba, pide datos, confirma y da la orden."""
		app = self.app
		motivo = accion.disponible(identificador) if accion.disponible else ""
		if motivo:
			app.son("error")
			app.decir(motivo, True)
			return
		if accion.abrir is not None:
			mostrar(app, accion.abrir(identificador))
			return
		if accion.orden is None:
			return
		origen = app.cima()
		campos = list(accion.campos(identificador)) if accion.campos else []

		def dar(valores: dict[str, Any]) -> None:
			orden = accion.orden(identificador, valores)
			ok, texto, resultado = app.sesion.ordenar(orden)
			app.son("exito" if ok else "error")
			# Tras una orden aceptada se vuelve a la tabla, ya refrescada; el resultado se oye después.
			if ok:
				while app.cima() is not None and app.cima() is not self and app.cima() is not origen and len(app.pila) > 1:
					app.pila.pop()
				if app.cima() is not self and app.cima() is origen and isinstance(origen, menus.Menu) and origen is not self:
					app.pila.pop()
				self.refrescar()
			app.decir(texto, True)
			app.sesion.avisar_cambio("orden")
			siguiente = resultado.datos.get("abrir") if resultado.datos else None
			if siguiente is not None:
				mostrar(app, siguiente)
			# Una voz puede explicar lo que se acaba de hacer (como mucho una frase por orden).
			explicacion = hitos.pendientes_tras_orden(app.sesion, orden, resultado) if ok else None
			if explicacion is not None:
				mostrar(app, explicacion)
			if ok:
				# Una victoria o la ascensión que esta orden acaba de traer tiene su cierre.
				mostrar(app, aplicacion.epilogo_pendiente(app.sesion))

		def confirmar_y_dar(valores: dict[str, Any]) -> str | None:
			pregunta = accion.confirmar(identificador, valores) if accion.confirmar else ""
			if pregunta and app.opcion("juego.confirmar_irreversibles", True):
				menus.confirmar(app, pregunta, lambda: dar(valores))
			else:
				dar(valores)
			return None

		if campos:
			previa = (lambda valores: accion.previa(identificador, valores)) if accion.previa else None
			formulario = menus.Formulario(app, accion.titulo or accion.etiqueta, campos, confirmar_y_dar, previa)
			origen = formulario
			app.abrir(formulario)
		else:
			if accion.previa is not None and not accion.confirmar:
				app.decir(accion.previa(identificador, {}), True, False)
			confirmar_y_dar({})


class Automatica(menus.Pantalla):
	"""Avance automático: el tiempo pasa solo y cualquier tecla lo detiene."""

	def __init__(self, app: Any, automatico: M.Automatico) -> None:
		super().__init__(app)
		self.automatico = automatico
		self.tiempo = 0.0
		self.presentada = False

	def al_entrar(self) -> None:
		if not self.presentada:
			self.presentada = True
			self.app.son("turno_inicio")
			self.app.decir_menu(tr("{titulo}. El tiempo pasa solo; cualquier tecla lo detiene.", titulo=self.automatico.titulo))

	def _parar(self, cosas: Any = None) -> None:
		"""Cierra la pantalla sin que hable la de debajo y presenta lo que haya quedado por decir."""
		if self in self.app.pila:
			self.app.pila.remove(self)
		final = self.automatico.al_parar() if self.automatico.al_parar and cosas is None else None
		mostrar(self.app, [c for c in (cosas if isinstance(cosas, (list, tuple)) else [cosas]) if c is not None] + ([final] if final is not None else []))

	def tecla(self, ev: Any) -> None:
		self._parar()

	def actualizar(self, dt: float) -> None:
		self.tiempo += dt
		if self.tiempo < self.automatico.intervalo():
			return
		self.tiempo = 0.0
		seguir, cosas = self.automatico.paso()
		if seguir:
			# Mientras sigue, solo se dicen los mensajes: nada se abre encima.
			mostrar(self.app, [c for c in (cosas or []) if isinstance(c, M.Mensaje)])
		else:
			self._parar(cosas or [])


class Espera(menus.Pantalla):
	"""Trabajo largo en un hilo: dice el avance por hitos y deja cancelar con Escape."""

	def __init__(self, app: Any, tarea: M.Tarea) -> None:
		super().__init__(app)
		self.tarea = tarea
		self.fraccion = 0.0
		self.texto = ""
		self.hito = 0
		self.cancelada = threading.Event()
		self.terminado = threading.Event()
		self.resultado: Any = None
		self.error: Exception | None = None
		self.hilo: threading.Thread | None = None

	def _trabajar(self) -> None:
		try:
			self.resultado = self.tarea.trabajo(self._progreso, self.cancelada.is_set)
		except Exception as error:
			log.exception("Ha fallado la tarea «%s»", self.tarea.titulo)
			self.error = error
		finally:
			self.terminado.set()

	def _progreso(self, fraccion: float, texto: str = "") -> None:
		self.fraccion = max(0.0, min(1.0, float(fraccion)))
		if texto:
			self.texto = texto

	def al_entrar(self) -> None:
		if self.hilo is None:
			self.hilo = threading.Thread(target=self._trabajar, name="tarea", daemon=True)
			self.hilo.start()
		self.app.decir_menu(tr("{titulo}. Espera un momento. Espacio dice cómo va{cancelar}.", titulo=self.tarea.titulo,
			cancelar=tr(" y Escape cancela") if self.tarea.cancelable else ""))

	def _estado(self) -> str:
		return (self.texto + ". " if self.texto else "") + tr("{n} por ciento", n=round(self.fraccion * 100))

	def tecla(self, ev: Any) -> None:
		if ev.key == pygame.K_ESCAPE and self.tarea.cancelable:
			self.cancelada.set()
			self.app.decir(tr("Cancelando..."), True, False)
		elif ev.key in (pygame.K_SPACE, pygame.K_F1, pygame.K_PERIOD, pygame.K_UP, pygame.K_DOWN):
			self.app.decir(self._estado(), True, False)

	def actualizar(self, dt: float) -> None:
		hito = int(self.fraccion * 4)
		if hito > self.hito and not self.terminado.is_set():
			self.hito = hito
			self.app.son("progreso")
			self.app.decir(self._estado(), False, False)
		if self.terminado.is_set() and self in self.app.pila:
			self.app.pila.remove(self)
			from ..servicios.red import Cancelado
			if isinstance(self.error, Cancelado) or (self.cancelada.is_set() and self.error is not None):
				self.app.decir(tr("Cancelado."), True)
				cima = self.app.cima()
				if cima is not None:
					cima.al_entrar()
				return
			siguiente = self.tarea.al_terminar(self.resultado, self.error)
			if siguiente is None or isinstance(siguiente, M.Mensaje):
				cima = self.app.cima()
				if cima is not None:
					cima.al_entrar()
			mostrar(self.app, siguiente)
