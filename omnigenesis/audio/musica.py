"""Música por momentos, ampliable sin tocar el código.

Cada momento del juego tiene una carpeta ``data/musica/<momento>/``. **Cualquier archivo**
ogg, flac, wav o mp3 que haya dentro entra en la rotación: el jugador, un mod o un componente
solo tienen que soltar pistas ahí. Las que genera el juego se llaman ``gen_<momento>_NN.ogg``;
las demás se consideran «propias» y el modo decide cuáles suenan:

- ``mezclar``: todas.
- ``solo_mia``: solo las propias (si no hay ninguna, las generadas).
- ``solo_generada``: solo las generadas.

Al cambiar de momento hay un fundido cruzado; dentro de un momento se cambia de pista cada
cierto tiempo sin repetir la última. Si una carpeta está vacía se usa la del momento de
respaldo y, si tampoco hay, se compone una pista en memoria.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from ..nucleo import rutas
from . import mods_audio, sintesis, sintesis_musica
from .catalogo_sonidos import EXTENSIONES_ADMITIDAS

log = logging.getLogger(__name__)

MOMENTOS = sintesis_musica.MOMENTOS
MODOS = ("mezclar", "solo_mia", "solo_generada")
PREFIJO_GENERADA = "gen_"
RESPALDO = "calma"
FUNDIDO = 2.5
# Vueltas que da una pista antes de pasar a otra del mismo momento.
VUELTAS_POR_PISTA = 2


def carpeta(base: Path | None = None) -> Path:
	"""Carpeta de la música."""
	return base or (rutas.datos() / "musica")


def momento_de_era(era: str) -> str:
	"""Momento musical de una era."""
	nombre = f"era_{era}"
	return nombre if nombre in MOMENTOS else RESPALDO


def pistas(momento: str, modo: str = "mezclar", base: Path | None = None) -> list[Path]:
	"""Pistas disponibles para un momento según el modo."""
	raiz = carpeta(base) / momento
	todas = sorted(a for a in raiz.iterdir() if a.is_file() and a.suffix.lower() in EXTENSIONES_ADMITIDAS) if raiz.is_dir() else []
	propias = [a for a in todas if not a.name.startswith(PREFIJO_GENERADA)]
	generadas = [a for a in todas if a.name.startswith(PREFIJO_GENERADA)]
	# Las pistas de los mods activos entran siempre: quien activa un mod quiere su música.
	de_mods = mods_audio.pistas(momento) if base is None else []
	if modo == "solo_mia":
		return (propias or generadas) + de_mods
	if modo == "solo_generada":
		return (generadas or propias) + de_mods
	return todas + de_mods


class Musica:
	"""Gestor de la música de fondo sobre el bus ``musica`` del mezclador."""

	def __init__(self, mezclador: Any, base: Path | None = None, en_hilo: bool = True) -> None:
		self.mezclador = mezclador
		self.base = base
		self.modo = "mezclar"
		self.activa = True
		self.momento = ""
		self.pista: Path | None = None
		self._canal: Any = None
		self._en_hilo = en_hilo
		self._peticion = 0
		self._cerrojo = threading.Lock()
		self._cambio = 0.0
		self._duracion = 0.0
		self._azar = random.Random()

	def elegir(self, momento: str) -> Path | None:
		"""Elige una pista del momento sin repetir la última; ``None`` si hay que componerla."""
		candidatas = pistas(momento, self.modo, self.base) or pistas(RESPALDO, self.modo, self.base)
		if not candidatas:
			return None
		if len(candidatas) > 1 and self.pista in candidatas:
			candidatas = [c for c in candidatas if c != self.pista]
		return self._azar.choice(candidatas)

	def poner(self, momento: str, forzar: bool = False) -> None:
		"""Pasa a la música de un momento. Si ya suena ese momento no hace nada."""
		if momento not in MOMENTOS and not (self.base is None and mods_audio.pistas(momento)):
			momento = RESPALDO
		if not self.activa:
			self.momento = momento
			return
		if momento == self.momento and not forzar and self._canal is not None:
			return
		self.momento = momento
		with self._cerrojo:
			self._peticion += 1
			peticion = self._peticion
		if self._en_hilo:
			threading.Thread(target=self._cargar_y_tocar, args=(momento, peticion), name="musica", daemon=True).start()
		else:
			self._cargar_y_tocar(momento, peticion)

	def _cargar_y_tocar(self, momento: str, peticion: int) -> None:
		"""Carga la pista (lento: va en un hilo) y hace el fundido cruzado."""
		try:
			archivo = self.elegir(momento)
			if archivo is not None:
				datos = sintesis.leer_audio(archivo)
			else:
				datos = sintesis_musica.componer(momento, 1)
		except Exception:
			log.exception("No se puede cargar la música de %s", momento)
			return
		with self._cerrojo:
			if peticion != self._peticion:
				# Mientras se cargaba han pedido otra cosa: esta ya no interesa.
				return
			anterior = self._canal
			self._canal = self.mezclador.sonar(datos, bus="musica", bucle=True, fundido=FUNDIDO, etiqueta=f"musica:{momento}")
			self.pista = archivo
			self._duracion = len(datos) / sintesis.SR
			self._cambio = time.monotonic()
		if anterior is not None:
			anterior.parar(FUNDIDO)

	def actualizar(self) -> None:
		"""Se llama de vez en cuando: pasa a otra pista del mismo momento cuando la actual ha dado sus vueltas."""
		if not self.activa or self._canal is None or not self.momento:
			return
		if len(pistas(self.momento, self.modo, self.base)) < 2:
			return
		if time.monotonic() - self._cambio >= self._duracion * VUELTAS_POR_PISTA:
			self.poner(self.momento, forzar=True)

	def parar(self, fundido: float = FUNDIDO) -> None:
		"""Detiene la música."""
		with self._cerrojo:
			self._peticion += 1
			canal, self._canal = self._canal, None
		if canal is not None:
			canal.parar(fundido)

	def activar(self, activa: bool) -> None:
		"""Enciende o apaga la música; al encender vuelve la del momento actual."""
		self.activa = activa
		if not activa:
			self.parar()
		elif self.momento:
			self.poner(self.momento, forzar=True)

	def fijar_modo(self, modo: str) -> None:
		"""Cambia qué pistas suenan y lo aplica ya."""
		if modo in MODOS and modo != self.modo:
			self.modo = modo
			if self.activa and self.momento:
				self.poner(self.momento, forzar=True)


def generar(base: Path | None = None, por_momento: int = 2, forzar: bool = False, al_avanzar: Any = None) -> list[Path]:
	"""Escribe en disco las pistas generadas de todos los momentos. Devuelve las que ha escrito."""
	escritas: list[Path] = []
	for momento in MOMENTOS:
		for numero in range(1, por_momento + 1):
			destino = carpeta(base) / momento / f"{PREFIJO_GENERADA}{momento}_{numero:02d}.ogg"
			if destino.is_file() and not forzar:
				continue
			datos = sintesis_musica.componer(momento, numero)
			sintesis.escribir_ogg(destino, np.asarray(datos), calidad=0.35)
			escritas.append(destino)
			if al_avanzar:
				al_avanzar(destino)
	return escritas
