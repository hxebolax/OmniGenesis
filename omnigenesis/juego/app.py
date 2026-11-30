"""Aplicación hablada: ventana pygame, bucle principal y pila de pantallas.

La ventana enseña en letras grandes lo último que se ha dicho (útil con resto visual y para
quien acompaña). Todo lo demás es oído: el juego habla por el lector de pantalla o por la voz
de Windows y cada cosa tiene su sonido.

Las pruebas crean ``App(sesion, pruebas=True)``: sin ventana, sin tarjeta de sonido y con la
voz muda, y «pulsan» teclas con ``inyectar``.
"""

from __future__ import annotations

import logging
from typing import Any

import pygame

from ..nucleo import registro
from ..nucleo.i18n import tr
from ..nucleo.version import NOMBRE_JUEGO
from .menus import EntradaTexto

log = logging.getLogger(__name__)

# Botones del mando traducidos a las teclas que hacen lo mismo (mando tipo Xbox o PlayStation).
BOTONES_MANDO = {0: pygame.K_RETURN, 1: pygame.K_ESCAPE, 2: pygame.K_SPACE, 3: pygame.K_F1, 4: pygame.K_PAGEUP, 5: pygame.K_PAGEDOWN, 6: pygame.K_TAB, 7: pygame.K_F5}
CRUCETA = {(0, 1): pygame.K_UP, (0, -1): pygame.K_DOWN, (-1, 0): pygame.K_LEFT, (1, 0): pygame.K_RIGHT}


def al_frente() -> None:
	"""Pone la ventana del juego en primer plano.

	Tras una actualización la abre el instalador, que va escondido, y Windows no deja que una
	ventana se ponga delante sola: quien juega con lector se quedaría en otra sin saberlo.
	"""
	import os

	if os.name != "nt":
		return
	try:
		import ctypes

		usuario, nucleo = ctypes.windll.user32, ctypes.windll.kernel32
		ventana = pygame.display.get_wm_info().get("window")
		if not ventana or usuario.SetForegroundWindow(ventana):
			return
		delante = usuario.GetForegroundWindow()
		suyo = usuario.GetWindowThreadProcessId(delante, None) if delante else 0
		mio = nucleo.GetCurrentThreadId()
		unido = bool(suyo and suyo != mio and usuario.AttachThreadInput(mio, suyo, True))
		try:
			usuario.ShowWindow(ventana, 9)
			usuario.BringWindowToTop(ventana)
			usuario.SetForegroundWindow(ventana)
		finally:
			if unido:
				usuario.AttachThreadInput(mio, suyo, False)
	except Exception:
		log.debug("No se pudo poner la ventana al frente", exc_info=True)


class EventoFalso:
	"""Pulsación simulada: la usan las pruebas y el mando."""

	def __init__(self, key: int, mod: int = 0, unicode: str = "") -> None:
		self.key = key
		self.mod = mod
		self.unicode = unicode


class App:
	"""Ventana, bucle y pila de pantallas de la interfaz hablada."""

	def __init__(self, sesion: Any, pruebas: bool = False) -> None:
		self.sesion = sesion
		self.pruebas = pruebas
		self.cfg = sesion.cfg
		self.audio = sesion.audio
		self.voz = sesion.audio.voz
		self.pila: list[Any] = []
		self.activo = True
		self.con_foco = True
		self.pantalla: Any = None
		self.fuente: Any = None
		self.fuente_grande: Any = None
		self.reloj: Any = None
		self.mandos: list[Any] = []
		self._tiempo_audio = 0.0
		pygame.init()
		if not pruebas:
			self.pantalla = pygame.display.set_mode((900, 420))
			pygame.display.set_caption(NOMBRE_JUEGO)
			import sys
			if "--tras-actualizar" in sys.argv or "--actualizacion-fallida" in sys.argv:
				al_frente()
			pygame.key.set_repeat(0)
			self.fuente = pygame.font.SysFont("segoeui,arial", 26)
			self.fuente_grande = pygame.font.SysFont("segoeui,arial", 38, bold=True)
			self.reloj = pygame.time.Clock()
			self._dibujar(tr("Cargando..."))
			try:
				pygame.joystick.init()
				self.mandos = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]
			except pygame.error:
				log.debug("Sin mandos", exc_info=True)

	# --- Voz y sonido: un solo camino -------------------------------------------

	def opcion(self, clave: str, de_serie: Any = None) -> Any:
		"""Valor de una opción del jugador, con respaldo si la clave no existe."""
		try:
			return self.cfg.get(clave)
		except Exception:
			return de_serie

	def decir(self, texto: str, interrumpir: bool = False, guardar: bool = True) -> None:
		"""Dice algo. En segundo plano, con la opción de serie, calla pero lo deja en el historial."""
		if not texto:
			return
		self.voz.con_foco = self.con_foco
		self.audio.decir(texto, interrumpir, guardar)

	# Mientras es verdadero, lo que digan los menús no corta lo anterior (resultado de un turno seguido de un menú).
	sin_interrumpir = False

	def decir_menu(self, texto: str) -> None:
		"""Lo que se lee al moverse por un menú: interrumpe y no llena el historial."""
		self.decir(texto, not self.sin_interrumpir, bool(self.opcion("voz.historial_menus", False)))

	def son(self, nombre: str, **argumentos: Any) -> Any:
		"""Hace sonar un sonido del catálogo. Un sonido que falta nunca rompe el juego."""
		if nombre == "menu_borde" and not self.opcion("accesibilidad.sonido_bordes", True):
			# Sin el aviso de borde, dar la vuelta a un menú suena como cualquier otro movimiento.
			nombre = "menu_mover"
		try:
			return self.audio.sonar(nombre, **argumentos)
		except Exception:
			log.debug("No se pudo sonar %s", nombre, exc_info=True)
			return None

	def narrar(self, quien: str, texto: str, clave: str = "", extra: str = "") -> None:
		"""Narración: voz grabada o generada si existe para la clave; si no, el lector."""
		hablante = "" if quien in ("", "Narrador") else tr(quien) + ": "
		if clave and self.opcion("narracion.activada", True):
			try:
				como = self.audio.narrar(clave, texto, self.sesion.papel_de(quien), self.sesion.huecos_de(texto))
			except Exception:
				log.exception("Fallo al narrar %s", clave)
				como = "lector"
			if como != "lector":
				# Suena la grabación: el texto va al braille y al historial, y la coletilla la dice el lector.
				self.voz.mostrar(hablante + self.sesion.texto_narracion(texto))
			if extra:
				self.decir(extra, False, False)
			return
		self.decir(hablante + self.sesion.texto_narracion(texto) + extra, True)

	def callar_narracion(self) -> None:
		"""Corta la narración en curso."""
		try:
			self.audio.callar()
		except Exception:
			log.debug("No se pudo callar la narración", exc_info=True)

	def portapapeles(self) -> str:
		"""Texto del portapapeles, o vacío."""
		try:
			if not pygame.scrap.get_init():
				pygame.scrap.init()
			datos = pygame.scrap.get_text()
			return (datos or "").replace("\x00", "").strip()
		except Exception:
			return ""

	# --- Pila de pantallas ---------------------------------------------------------

	def cima(self) -> Any:
		"""Pantalla que recibe las teclas."""
		return self.pila[-1] if self.pila else None

	def abrir(self, pantalla: Any) -> None:
		"""Pone una pantalla encima y la deja presentarse."""
		log.debug("Abre %s", type(pantalla).__name__)
		self.pila.append(pantalla)
		pantalla.al_entrar()

	def cerrar(self, pantalla: Any = None) -> None:
		"""Quita una pantalla (la de arriba si no se dice cuál) y devuelve la voz a la de debajo."""
		if not self.pila:
			return
		if pantalla is None:
			pantalla = self.pila[-1]
		if pantalla not in self.pila:
			return
		era_cima = self.pila[-1] is pantalla
		self.pila.remove(pantalla)
		cima = self.cima()
		despues = getattr(pantalla, "cerrado_al_final", False)
		if not despues:
			pantalla.cerrado()
		if era_cima and self.pila and self.pila[-1] is cima:
			cima.al_entrar()
		if despues:
			# Lo que diga la respuesta se oye después del menú, no tapado por él.
			pantalla.cerrado()

	def vaciar(self) -> None:
		"""Cierra todas las pantallas sin avisarlas (al cambiar de partida)."""
		self.pila.clear()

	def salir(self) -> None:
		"""Termina el bucle."""
		self.activo = False

	# --- Teclas ---------------------------------------------------------------------

	def evento_tecla(self, ev: Any) -> None:
		"""Reparte una pulsación. F12 marca el registro; Control calla; el resto va a la pantalla de arriba."""
		escribiendo = isinstance(self.cima(), EntradaTexto)
		if ev.key == pygame.K_F12 and not escribiendo:
			registro.marcar(type(self.cima()).__name__)
			self.son("marca")
			self.decir(tr("Marca añadida al registro de la sesión."), True)
			return
		if ev.key in (pygame.K_LCTRL, pygame.K_RCTRL):
			self.voz.callar()
			return
		cima = self.cima()
		if cima is None:
			return
		try:
			cima.tecla(ev)
		except Exception:
			# Un error no cierra el juego: se registra, suena y se sigue.
			log.exception("Error al atender una tecla en %s", type(cima).__name__)
			self.son("error")
			self.decir(tr("Ha ocurrido un error; ha quedado registrado. Puedes seguir jugando."), True)

	def inyectar(self, key: int, mod: int = 0, unicode: str = "") -> None:
		"""Simula una pulsación (pruebas automáticas)."""
		self.evento_tecla(EventoFalso(key, mod, unicode))

	def escribir(self, texto: str) -> None:
		"""Simula texto tecleado (pruebas automáticas)."""
		cima = self.cima()
		if cima is not None:
			cima.texto_tecleado(texto)

	# --- Bucle ----------------------------------------------------------------------

	def paso(self, dt: float) -> None:
		"""Avanza un fotograma: la pantalla de arriba, las tareas de la sesión y el audio."""
		cima = self.cima()
		if cima is not None:
			try:
				cima.actualizar(dt)
			except Exception:
				log.exception("Error al actualizar %s", type(cima).__name__)
		self.sesion.paso(dt)
		self._tiempo_audio += dt
		if self._tiempo_audio >= 2.0:
			self._tiempo_audio = 0.0
			try:
				self.audio.actualizar()
			except Exception:
				log.debug("Fallo al actualizar el audio", exc_info=True)

	def _dibujar(self, forzar: str | None = None) -> None:
		"""Pinta el nombre del juego y lo último dicho, partido en líneas."""
		if not self.pantalla:
			return
		self.pantalla.fill((0, 0, 0))
		self.pantalla.blit(self.fuente_grande.render(NOMBRE_JUEGO, True, (255, 220, 0)), (20, 14))
		texto = forzar or (self.voz.historial[-1] if self.voz.historial else "")
		if not forzar:
			texto = self._ultimo or texto
		y = 80
		linea = ""
		for palabra in str(texto).split(" "):
			if self.fuente.size(linea + " " + palabra)[0] > 860:
				self.pantalla.blit(self.fuente.render(linea, True, (255, 255, 255)), (20, y))
				y += 32
				linea = palabra
				if y > 380:
					break
			else:
				linea = (linea + " " + palabra).strip()
		if linea and y <= 380:
			self.pantalla.blit(self.fuente.render(linea, True, (255, 255, 255)), (20, y))
		pygame.display.flip()

	_ultimo = ""

	def bucle(self) -> None:
		"""Bucle principal. Si algo imprevisto lo rompe, guarda la partida y lo cuenta."""
		anterior = None
		decir_original = self.audio.decir

		def decir_y_recordar(texto: str, interrumpir: bool = False, guardar: bool = True) -> None:
			# Se recuerda lo último dicho para pintarlo, entre o no en el historial.
			self._ultimo = texto
			decir_original(texto, interrumpir, guardar)

		self.audio.decir = decir_y_recordar
		try:
			while self.activo:
				dt = self.reloj.tick(60) / 1000.0
				for ev in pygame.event.get():
					if ev.type == pygame.QUIT:
						self.sesion.al_cerrar_ventana()
						self.activo = False
					elif ev.type == pygame.KEYDOWN:
						self.evento_tecla(ev)
					elif ev.type == pygame.TEXTINPUT:
						cima = self.cima()
						if cima is not None:
							cima.texto_tecleado(ev.text)
					elif ev.type == pygame.JOYBUTTONDOWN and ev.button in BOTONES_MANDO:
						self.evento_tecla(EventoFalso(BOTONES_MANDO[ev.button]))
					elif ev.type == pygame.JOYHATMOTION and tuple(ev.value) in CRUCETA:
						self.evento_tecla(EventoFalso(CRUCETA[tuple(ev.value)]))
					elif ev.type == pygame.JOYDEVICEADDED:
						self.mandos = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]
					elif ev.type == pygame.WINDOWFOCUSLOST:
						self.con_foco = False
					elif ev.type == pygame.WINDOWFOCUSGAINED:
						self.con_foco = True
				self.paso(dt)
				if self._ultimo != anterior:
					anterior = self._ultimo
					self._dibujar()
		except Exception:
			log.exception("El juego se ha cerrado por un error inesperado")
			guardada = self.sesion.guardar_por_si_acaso()
			aviso = tr("Ha ocurrido un error inesperado y el juego debe cerrarse.")
			if guardada:
				aviso += " " + tr("Tu partida se ha guardado automáticamente.")
			aviso += " " + tr("Para ayudar a arreglarlo, envía la carpeta de esta sesión, que está dentro de data, logs. No contiene datos personales.")
			decir_original(aviso, True, True)
			pygame.time.wait(8000)
		finally:
			self.audio.decir = decir_original
			self.sesion.cerrar()
			pygame.quit()
