"""Mezclador propio: mezcla en numpy y sale por ``sounddevice``.

Buses: ``maestro``, ``interfaz``, ``avisos``, ``ambiente``, ``musica``, ``narracion`` y ``guia``.
El bus de guía está protegido: no baja con el ducking, no se le roba el canal y no cuenta
para el límite de canales. Mientras suena la narración (o habla el lector, si se avisa con
``hablando``) bajan el ambiente y la música.

Sin tarjeta de sonido, o en las pruebas (``sin_dispositivo=True``), todo funciona igual pero
nadie pide bloques: se pueden pedir a mano con ``mezclar(n)``.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np

log = logging.getLogger(__name__)

SR = 44100
BLOQUE = 1024
MAX_CANALES = 32
BUSES = ("maestro", "interfaz", "avisos", "ambiente", "musica", "narracion", "guia")
BUSES_CON_DUCKING = ("ambiente", "musica")
NIVEL_DUCKING = 0.35


@dataclass
class Canal:
	"""Un sonido sonando."""

	datos: np.ndarray
	bus: str = "interfaz"
	nombre: str = ""
	vol: float = 1.0
	pan: float = 0.0
	bucle: bool = False
	posicion: int = 0
	ganancia: float = 1.0
	objetivo: float = 1.0
	paso_fundido: float = 0.0
	terminar_al_apagar: bool = False
	vivo: bool = True
	orden: int = 0
	etiqueta: str = ""
	extra: dict[str, Any] = field(default_factory=dict)

	def fundir(self, objetivo: float, segundos: float, terminar: bool = False) -> None:
		"""Lleva la ganancia al objetivo en el tiempo dado; con ``terminar`` el canal muere al llegar a cero."""
		self.objetivo = max(0.0, objetivo)
		self.paso_fundido = abs(self.objetivo - self.ganancia) / max(1, int(SR * segundos)) if segundos > 0 else 0.0
		if segundos <= 0:
			self.ganancia = self.objetivo
		self.terminar_al_apagar = terminar
		# Si ya está en silencio (por ejemplo, aún no había empezado su fundido de entrada) muere ya.
		if terminar and (segundos <= 0 or self.ganancia <= 0.0):
			self.vivo = False

	def parar(self, fundido: float = 0.0) -> None:
		"""Detiene el canal, con fundido opcional."""
		self.fundir(0.0, fundido, True)


class Mezclador:
	"""Mezcla canales en estéreo y los manda al dispositivo de salida."""

	def __init__(self, sin_dispositivo: bool = False) -> None:
		self.sin_dispositivo = sin_dispositivo
		self.sonidos: dict[str, np.ndarray] = {}
		self.vols: dict[str, float] = {bus: 1.0 for bus in BUSES}
		self.vol_sonido: dict[str, float] = {}
		self.mono = False
		self.canales: list[Canal] = []
		self.hablando = False
		self._hablando_hasta = 0.0
		self._duck = 1.0
		self._cerrojo = threading.RLock()
		self._flujo: Any = None
		self._orden = 0
		self._fallos_apertura = 0
		self.error_dispositivo = ""

	# --- Dispositivo ---------------------------------------------------------------

	def abrir(self) -> bool:
		"""Abre la salida de sonido. Devuelve si hay dispositivo; sin él, el juego sigue en silencio."""
		if self.sin_dispositivo:
			return False
		self.cerrar()
		try:
			import sounddevice as sd

			self._flujo = sd.OutputStream(samplerate=SR, channels=2, dtype="float32", blocksize=BLOQUE, callback=self._retrollamada)
			self._flujo.start()
			self.error_dispositivo = ""
			self._fallos_apertura = 0
			return True
		except Exception as error:
			self._flujo = None
			self._fallos_apertura += 1
			self.error_dispositivo = str(error)
			log.warning("No se puede abrir la salida de sonido: %s", error)
			return False

	def cerrar(self) -> None:
		"""Cierra la salida de sonido."""
		flujo, self._flujo = self._flujo, None
		if flujo is not None:
			try:
				flujo.stop()
				flujo.close()
			except Exception:
				log.debug("Fallo al cerrar la salida de sonido", exc_info=True)

	def hablar(self, segundos: float) -> None:
		"""El lector va a hablar durante ese tiempo aproximado: se bajan ambiente y música. Con 0 se cancela.

		Es lo que se engancha a ``Voz.al_hablar``.
		"""
		self._hablando_hasta = time.monotonic() + max(0.0, segundos) if segundos > 0 else 0.0

	def hay_salida(self) -> bool:
		"""¿Hay un dispositivo abierto por el que se oiga algo?"""
		return self._flujo is not None

	def vigilar(self) -> None:
		"""Se llama cada pocos segundos: si el dispositivo se ha desconectado, intenta reabrirlo."""
		if self.sin_dispositivo:
			return
		activo = False
		if self._flujo is not None:
			try:
				activo = bool(self._flujo.active)
			except Exception:
				activo = False
		if not activo and self._fallos_apertura < 20:
			self.abrir()

	def _retrollamada(self, salida: np.ndarray, cuadros: int, _tiempo: Any, estado: Any) -> None:
		"""La llama sounddevice desde su hilo. Nunca debe lanzar."""
		try:
			salida[:] = self.mezclar(cuadros)
		except Exception:
			salida.fill(0.0)
			log.exception("Fallo al mezclar")

	# --- Sonidos -------------------------------------------------------------------

	def registrar(self, nombre: str, datos: np.ndarray) -> None:
		"""Guarda un sonido ya cargado para tocarlo por su nombre."""
		with self._cerrojo:
			self.sonidos[nombre] = np.asarray(datos, dtype=np.float32)

	def sonar(self, sonido: str | np.ndarray, bus: str = "interfaz", vol: float = 1.0, pan: float = 0.0, bucle: bool = False,
			fundido: float = 0.0, etiqueta: str = "") -> Canal | None:
		"""Empieza a tocar un sonido registrado (por nombre) o un array. Devuelve su canal, o ``None`` si no existe."""
		if isinstance(sonido, str):
			datos = self.sonidos.get(sonido)
			nombre = sonido
			vol *= self.vol_sonido.get(sonido, 1.0)
		else:
			datos = np.asarray(sonido, dtype=np.float32)
			nombre = etiqueta
		if datos is None or len(datos) == 0:
			return None
		canal = Canal(datos=datos, bus=bus if bus in self.vols else "interfaz", nombre=nombre, vol=vol, pan=max(-1.0, min(1.0, pan)), bucle=bucle, etiqueta=etiqueta)
		if fundido > 0:
			canal.ganancia = 0.0
			canal.fundir(1.0, fundido)
		with self._cerrojo:
			self._orden += 1
			canal.orden = self._orden
			self._hacer_sitio(canal)
			self.canales.append(canal)
		return canal

	def _hacer_sitio(self, nuevo: Canal) -> None:
		"""Si no caben más canales, quita el más antiguo que no sea bucle ni guía."""
		normales = [c for c in self.canales if c.vivo and c.bus != "guia"]
		if nuevo.bus == "guia" or len(normales) < MAX_CANALES:
			return
		candidatos = [c for c in normales if not c.bucle] or normales
		min(candidatos, key=lambda c: c.orden).vivo = False

	def parar_bus(self, bus: str, fundido: float = 0.0) -> None:
		"""Detiene todo lo que suena por un bus."""
		with self._cerrojo:
			for canal in self.canales:
				if canal.bus == bus:
					canal.parar(fundido)

	def parar_todo(self) -> None:
		"""Silencio inmediato."""
		with self._cerrojo:
			self.canales.clear()

	def sonando(self, bus: str | None = None) -> list[Canal]:
		"""Canales vivos, opcionalmente de un bus."""
		with self._cerrojo:
			return [c for c in self.canales if c.vivo and (bus is None or c.bus == bus)]

	def fijar_volumen(self, bus: str, valor: float) -> None:
		"""Volumen de un bus, de 0 a 1,5."""
		if bus in self.vols:
			self.vols[bus] = max(0.0, min(1.5, float(valor)))

	# --- Mezcla --------------------------------------------------------------------

	def _trozo(self, canal: Canal, cuadros: int) -> np.ndarray:
		"""Siguientes muestras de un canal, dando la vuelta si es bucle."""
		datos = canal.datos
		total = len(datos)
		if canal.bucle:
			indices = (canal.posicion + np.arange(cuadros)) % total
			canal.posicion = int((canal.posicion + cuadros) % total)
			return datos[indices]
		fin = min(total, canal.posicion + cuadros)
		trozo = datos[canal.posicion:fin]
		canal.posicion = fin
		if fin >= total:
			canal.vivo = False
		if len(trozo) < cuadros:
			relleno = np.zeros((cuadros - len(trozo),) + trozo.shape[1:], dtype=np.float32)
			trozo = np.concatenate([trozo, relleno])
		return trozo

	def _rampa(self, canal: Canal, cuadros: int) -> np.ndarray | float:
		"""Ganancia del canal a lo largo del bloque (fundidos)."""
		if canal.paso_fundido <= 0 or canal.ganancia == canal.objetivo:
			return canal.ganancia
		sentido = 1.0 if canal.objetivo > canal.ganancia else -1.0
		rampa = canal.ganancia + sentido * canal.paso_fundido * np.arange(1, cuadros + 1)
		rampa = np.minimum(rampa, canal.objetivo) if sentido > 0 else np.maximum(rampa, canal.objetivo)
		canal.ganancia = float(rampa[-1])
		if canal.ganancia <= 0.0 and canal.terminar_al_apagar:
			canal.vivo = False
		return rampa.astype(np.float32)

	def mezclar(self, cuadros: int) -> np.ndarray:
		"""Devuelve el siguiente bloque estéreo (``cuadros`` x 2, float32)."""
		salida = np.zeros((cuadros, 2), dtype=np.float32)
		with self._cerrojo:
			narrando = self.hablando or time.monotonic() < self._hablando_hasta or any(c.vivo and c.bus == "narracion" for c in self.canales)
			objetivo = NIVEL_DUCKING if narrando else 1.0
			# El ducking se acerca poco a poco para que no se note un escalón.
			self._duck += (objetivo - self._duck) * min(1.0, cuadros / (SR * 0.25))
			for canal in self.canales:
				if not canal.vivo:
					continue
				trozo = self._trozo(canal, cuadros)
				ganancia = self._rampa(canal, cuadros)
				nivel = canal.vol * self.vols.get(canal.bus, 1.0) * self.vols["maestro"]
				if canal.bus in BUSES_CON_DUCKING:
					nivel *= self._duck
				if trozo.ndim == 1:
					angulo = (canal.pan + 1.0) * np.pi / 4.0
					mono = trozo * ganancia * nivel
					salida[:, 0] += mono * np.cos(angulo) * 1.4142
					salida[:, 1] += mono * np.sin(angulo) * 1.4142
				else:
					if isinstance(ganancia, np.ndarray):
						ganancia = ganancia[:, None]
					salida += trozo[:, :2] * ganancia * nivel
			self.canales = [c for c in self.canales if c.vivo]
		if self.mono:
			media = salida.mean(axis=1)
			salida[:, 0] = media
			salida[:, 1] = media
		# Limitador suave: por encima de 0,8 se comprime en vez de recortar.
		fuerte = np.abs(salida) > 0.8
		if fuerte.any():
			salida = np.where(fuerte, np.sign(salida) * (0.8 + 0.2 * np.tanh((np.abs(salida) - 0.8) / 0.2)), salida)
		return salida
