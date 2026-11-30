"""Voz por el lector de pantalla: el ÚNICO camino por el que el juego dice las cosas.

El juego es una ventana pygame sin controles nativos, así que el lector de pantalla no puede
leer nada por su cuenta: todo lo que hay que saber pasa por ``Voz.decir``, que además lo
manda al braille y lo guarda en el historial.

- Lo que responde a una tecla (moverse por un menú) **interrumpe**; los avisos del juego no
  cortan lo anterior.
- Con lector (NVDA, JAWS...) se usa el lector; sin él, o si se elige, la voz SAPI de Windows.
- Un hilo trabajador saca los mensajes de una cola para no frenar el bucle del juego; de
  varios mensajes interrumpibles seguidos solo se dice el último.
- ``mostrar`` manda un texto solo al braille y al historial: para cuando ya suena grabado.
- Historial de 300 mensajes con repaso (Re Pág, Av Pág, principio y final). Mientras se
  repasa, los mensajes nuevos no mueven la posición durante ``REPASO_PAUSA`` segundos.
- ``al_hablar(segundos)`` avisa al mezclador para que baje ambiente y música (ducking).
- En modo mudo (pruebas) no se carga ninguna biblioteca y lo dicho queda en ``dicho``.

No depende de ningún kit de interfaz.
"""

from __future__ import annotations

import logging
import queue
import re
import threading
import time
from collections import deque
from typing import Any, Callable

log = logging.getLogger(__name__)

DETALLES = ("poco", "normal", "mucho")
MAX_HISTORIAL = 300
REPASO_PAUSA = 20.0
# Letras por segundo aproximadas de un lector, para estimar cuánto dura un mensaje.
LETRAS_POR_SEGUNDO = 16.0
_FIN = object()


class Voz:
	"""Salida hablada y en braille por un solo camino: ``decir``."""

	def __init__(self, muda: bool = False, sapi: bool = False, en_hilo: bool = True) -> None:
		self.muda = muda
		self.sapi = sapi
		self.detalle = "normal"
		self.activa = True
		self.callar_sin_foco = False
		self.con_foco = True
		self.braille = True
		self.velocidad: int | None = None
		self.tono: int | None = None
		self.volumen: int | None = None
		self.historial: deque[str] = deque(maxlen=MAX_HISTORIAL)
		self._posicion = -1
		self._repaso_hasta = 0.0
		# Lo dicho en modo mudo, para que las pruebas lo comprueben.
		self.dicho: list[str] = []
		# Se llama con los segundos que durará lo que se va a decir (0 al callar): ducking del mezclador.
		self.al_hablar: Callable[[float], None] | None = None
		self._salida: Any = None
		self._fallo_salida = False
		self._cola: queue.Queue[Any] = queue.Queue()
		self._hilo: threading.Thread | None = None
		self._en_hilo = en_hilo and not muda
		self._cerrojo = threading.Lock()

	# --- Salida real ---------------------------------------------------------------

	def _abrir(self) -> Any:
		"""Carga la biblioteca del lector la primera vez. Si falla, la voz queda en silencio sin romper nada."""
		if self._salida is not None or self._fallo_salida or self.muda:
			return self._salida
		try:
			if self.sapi:
				from accessible_output2.outputs.sapi5 import SAPI5
				self._salida = SAPI5()
				self._ajustar_sapi()
			else:
				# Auto prueba los lectores abiertos y, si no hay ninguno, usa SAPI.
				from accessible_output2.outputs.auto import Auto
				self._salida = Auto()
		except Exception:
			log.exception("No se ha podido abrir la salida de voz")
			self._fallo_salida = True
		return self._salida

	def _ajustar_sapi(self) -> None:
		"""Aplica velocidad, tono y volumen a la voz de Windows."""
		for valor, metodo in ((self.velocidad, "set_rate"), (self.tono, "set_pitch"), (self.volumen, "set_volume")):
			if valor is None or self._salida is None:
				continue
			try:
				getattr(self._salida, metodo)(valor)
			except Exception:
				log.debug("La voz no admite %s", metodo, exc_info=True)

	def configurar(self, sapi: bool | None = None, velocidad: int | None = None, tono: int | None = None, volumen: int | None = None) -> None:
		"""Cambia el motor (lector o voz de Windows) y sus ajustes. Se aplica al siguiente mensaje."""
		with self._cerrojo:
			if sapi is not None and sapi != self.sapi:
				self.sapi = sapi
				self._salida = None
				self._fallo_salida = False
			self.velocidad = velocidad if velocidad is not None else self.velocidad
			self.tono = tono if tono is not None else self.tono
			self.volumen = volumen if volumen is not None else self.volumen
			if self.sapi and self._salida is not None:
				self._ajustar_sapi()

	def motor(self) -> str:
		"""Nombre de la salida en uso («NVDA», «SAPI5», «muda»...), para el registro y las opciones."""
		if self.muda:
			return "muda"
		salida = self._abrir()
		if salida is None:
			return "ninguna"
		try:
			activa = salida.get_first_available_output() if hasattr(salida, "get_first_available_output") else salida
			return str(getattr(activa, "name", type(activa).__name__))
		except Exception:
			return type(salida).__name__

	def _emitir(self, texto: str, interrumpir: bool) -> None:
		"""Manda un texto al lector y al braille."""
		salida = self._abrir()
		if salida is None:
			return
		if self.al_hablar:
			try:
				self.al_hablar(len(texto) / LETRAS_POR_SEGUNDO + 0.4 if texto else 0.0)
			except Exception:
				log.debug("Fallo en al_hablar", exc_info=True)
		try:
			salida.speak(texto, interrupt=interrumpir)
			if self.braille and texto:
				try:
					salida.braille(texto)
				except Exception:
					log.debug("Sin braille", exc_info=True)
		except Exception:
			log.exception("La salida de voz ha fallado")

	def _trabajar(self) -> None:
		"""Hilo trabajador: de los interrumpibles seguidos solo se dice el último."""
		while True:
			elemento = self._cola.get()
			if elemento is _FIN:
				return
			texto, interrumpir = elemento
			while interrumpir:
				try:
					siguiente = self._cola.get_nowait()
				except queue.Empty:
					break
				if siguiente is _FIN:
					return
				if siguiente[1]:
					texto, interrumpir = siguiente
				else:
					self._emitir(texto, True)
					texto, interrumpir = siguiente
			self._emitir(texto, interrumpir)

	def _encolar(self, texto: str, interrumpir: bool) -> None:
		"""Pone un mensaje en la cola, o lo emite al momento si no hay hilo."""
		if self.muda:
			self.dicho.append(texto)
			return
		if not self._en_hilo:
			self._emitir(texto, interrumpir)
			return
		if self._hilo is None or not self._hilo.is_alive():
			self._hilo = threading.Thread(target=self._trabajar, name="voz", daemon=True)
			self._hilo.start()
		self._cola.put((texto, interrumpir))

	# --- API ------------------------------------------------------------------------

	def resumir(self, texto: str) -> str:
		"""Con detalle «poco» se quitan las instrucciones entre paréntesis y lo que sigue a «Ayuda:»."""
		if self.detalle != "poco":
			return texto
		texto = re.sub(r"\s*\([^)]*\)", "", texto)
		return re.split(r"\s+(?:Ayuda|Help):", texto)[0].strip()

	def _guardar(self, texto: str) -> None:
		"""Apunta en el historial sin sacar al jugador de lo que esté repasando."""
		self.historial.append(texto)
		if time.monotonic() >= self._repaso_hasta:
			self._posicion = -1
		elif self._posicion > 0 and len(self.historial) == self.historial.maxlen:
			# El historial está lleno y ha salido uno por delante: la posición repasada retrocede con él.
			self._posicion -= 1

	def decir(self, texto: str, interrumpir: bool = False, guardar: bool = True, hablar: bool = True, detalle: str = "poco") -> None:
		"""Dice un texto.

		``interrumpir`` corta lo anterior (respuestas a teclas). ``guardar`` lo apunta en el
		historial. ``hablar=False`` solo lo guarda. ``detalle`` es el nivel mínimo con el que se (de serie «poco»: siempre)
		dice: lo marcado «mucho» solo se oye si el jugador ha pedido mucho detalle.
		"""
		if not texto:
			return
		if DETALLES.index(detalle) > DETALLES.index(self.detalle):
			return
		texto = self.resumir(texto)
		if guardar:
			self._guardar(texto)
		if not hablar or not self.activa or (self.callar_sin_foco and not self.con_foco):
			return
		self._encolar(texto, interrumpir)

	def mostrar(self, texto: str) -> None:
		"""Solo historial y braille: para cuando el texto ya suena con una voz grabada."""
		if not texto:
			return
		self._guardar(texto)
		if self.muda or not self.braille:
			return
		salida = self._abrir()
		if salida is not None:
			try:
				salida.braille(texto)
			except Exception:
				log.debug("Sin braille", exc_info=True)

	def callar(self) -> None:
		"""Corta lo que se esté diciendo y vacía la cola."""
		while True:
			try:
				self._cola.get_nowait()
			except queue.Empty:
				break
		if self.muda:
			return
		self._encolar("", True)

	def repasar(self, paso: int) -> str:
		"""Se mueve por el historial (-1 anterior, +1 siguiente, -999 primero, 999 último) y dice ese mensaje.

		Entra en modo repaso: durante ``REPASO_PAUSA`` segundos los mensajes nuevos no mueven la posición.
		"""
		if not self.historial:
			return ""
		ultimo = len(self.historial) - 1
		actual = ultimo + 1 if self._posicion < 0 else self._posicion
		self._posicion = max(0, min(ultimo, actual + paso))
		self._repaso_hasta = time.monotonic() + REPASO_PAUSA
		texto = self.historial[self._posicion]
		if self.activa:
			self._encolar(texto, True)
		return texto

	def repasando(self) -> bool:
		"""¿Está el jugador repasando el historial?"""
		return self._posicion >= 0 and time.monotonic() < self._repaso_hasta

	def repetir(self) -> str:
		"""Repite el último mensaje."""
		if not self.historial:
			return ""
		texto = self.historial[-1]
		if self.activa:
			self._encolar(texto, True)
		return texto

	def cerrar(self) -> None:
		"""Detiene el hilo trabajador."""
		if self._hilo is not None and self._hilo.is_alive():
			self._cola.put(_FIN)
			self._hilo.join(timeout=2.0)
		self._hilo = None
