"""Packs de sonidos.

Un pack es una carpeta ``data/sonidos/<pack>/`` con un archivo por sonido del catálogo
(mismo nombre, extensión ogg, flac, wav o mp3) y un ``pack.json``::

	{"nombre": "...", "descripcion": "...", "autor": "...", "licencia": "...",
	 "igualar": true, "volumenes": {"aviso_critico": 0.8}}

Reglas:

- El pack de serie es ``sintetico`` y lo genera ``herramientas/generar_sonidos.py``.
- **Todos los packs tienen todos los sonidos** (lo comprueba ``comprobar``). Aun así, al cargar,
  si falta un archivo se usa el del sintético, y si tampoco está en disco se sintetiza en memoria.
- Las señales de orientación (``catalogo_sonidos.ORIENTACION``) suenan siempre con el sintético,
  aunque el pack traiga las suyas: quien juega las ha aprendido así.
- Con ``igualar`` cada sonido se lleva al nivel que tiene en el sintético (``_niveles.json``),
  para que una grabación no suene más fuerte que otra.
"""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any

import numpy as np

from ..nucleo import rutas
from . import catalogo_sonidos as C
from . import mods_audio, sintesis

log = logging.getLogger(__name__)

DE_SERIE = "sintetico"
ARCHIVO_NIVELES = "_niveles.json"
ARCHIVO_VERSION = "_version.txt"
AUXILIARES = {"pack.json", "CREDITOS.txt", ARCHIVO_NIVELES, ARCHIVO_VERSION, "LEEME.txt", "README.txt"}


def carpeta(pack: str, base: Path | None = None) -> Path:
	"""Carpeta de un pack."""
	return (base or rutas.sonidos()) / pack


def ficha(pack: str, base: Path | None = None) -> dict[str, Any]:
	"""Datos de ``pack.json`` con valores de serie."""
	datos: dict[str, Any] = {"id": pack, "nombre": pack, "descripcion": "", "autor": "", "licencia": "", "igualar": True, "volumenes": {}}
	archivo = carpeta(pack, base) / "pack.json"
	if archivo.is_file():
		try:
			leido = json.loads(archivo.read_text(encoding="utf-8"))
			if isinstance(leido, dict):
				datos.update(leido)
		except (OSError, ValueError):
			log.warning("pack.json ilegible en el pack %s", pack, exc_info=True)
	datos["id"] = pack
	return datos


def listar(base: Path | None = None) -> list[dict[str, Any]]:
	"""Packs instalados; el de serie va primero."""
	raiz = base or rutas.sonidos()
	encontrados = []
	if raiz.is_dir():
		for sub in sorted(raiz.iterdir()):
			if sub.is_dir() and (sub.name == DE_SERIE or (sub / "pack.json").is_file()):
				encontrados.append(ficha(sub.name, base))
	encontrados.sort(key=lambda f: (f["id"] != DE_SERIE, f["id"]))
	return encontrados


def archivos_de(pack: str, base: Path | None = None) -> dict[str, list[Path]]:
	"""Archivos de sonido de un pack: nombre -> rutas (más de una si está en dos formatos)."""
	encontrados: dict[str, list[Path]] = {}
	raiz = carpeta(pack, base)
	if raiz.is_dir():
		for archivo in sorted(raiz.iterdir()):
			if archivo.is_file() and archivo.suffix.lower() in C.EXTENSIONES_ADMITIDAS:
				encontrados.setdefault(archivo.stem, []).append(archivo)
	return encontrados


def comprobar(pack: str, base: Path | None = None) -> list[str]:
	"""Problemas de un pack: sonidos que faltan, que sobran o que están en dos formatos."""
	problemas: list[str] = []
	raiz = carpeta(pack, base)
	if not raiz.is_dir():
		return [f"{pack}: la carpeta no existe"]
	presentes = archivos_de(pack, base)
	for nombre in C.nombres():
		if nombre not in presentes:
			problemas.append(f"{pack}: falta «{nombre}»")
	for nombre, lista in presentes.items():
		if nombre not in C.SONIDOS:
			problemas.append(f"{pack}: sobra «{lista[0].name}», que no está en el catálogo")
		if len(lista) > 1:
			problemas.append(f"{pack}: «{nombre}» está en dos formatos ({', '.join(a.name for a in lista)})")
	if pack != DE_SERIE and not (raiz / "pack.json").is_file():
		problemas.append(f"{pack}: falta pack.json")
	return problemas


def completar(pack: str, base: Path | None = None) -> list[str]:
	"""Rellena lo que le falte a un pack copiando el sintetizado y lo apunta en su CREDITOS.txt."""
	raiz = carpeta(pack, base)
	raiz.mkdir(parents=True, exist_ok=True)
	presentes = archivos_de(pack, base)
	origen = carpeta(DE_SERIE, base)
	puestos: list[str] = []
	for nombre in C.nombres():
		if nombre in presentes:
			continue
		destino = raiz / f"{nombre}{C.EXTENSION}"
		fuente = origen / f"{nombre}{C.EXTENSION}"
		if fuente.is_file():
			shutil.copyfile(fuente, destino)
		else:
			sintesis.escribir_ogg(destino, sintesis.generar(nombre))
		puestos.append(nombre)
	if puestos:
		creditos = raiz / "CREDITOS.txt"
		anterior = creditos.read_text(encoding="utf-8") if creditos.is_file() else ""
		lineas = [f"{nombre}{C.EXTENSION}: sintetizado por OmniGénesis (pack «sintetico»), CC0." for nombre in puestos]
		creditos.write_text(anterior.rstrip("\n") + ("\n" if anterior else "") + "\n".join(lineas) + "\n", encoding="utf-8")
	return puestos


def generar_sintetico(base: Path | None = None, forzar: bool = False) -> int:
	"""Escribe en disco el pack de serie. Devuelve cuántos archivos ha escrito."""
	raiz = carpeta(DE_SERIE, base)
	raiz.mkdir(parents=True, exist_ok=True)
	version = raiz / ARCHIVO_VERSION
	al_dia = version.is_file() and version.read_text(encoding="utf-8").strip() == str(sintesis.VERSION_CACHE)
	niveles: dict[str, float] = {}
	escritos = 0
	for nombre in C.nombres():
		senal = sintesis.generar(nombre)
		niveles[nombre] = round(sintesis.nivel(senal), 5)
		destino = raiz / f"{nombre}{C.EXTENSION}"
		if forzar or not al_dia or not destino.is_file():
			sintesis.escribir_ogg(destino, senal)
			escritos += 1
	(raiz / ARCHIVO_NIVELES).write_text(json.dumps(niveles, indent="\t", sort_keys=True), encoding="utf-8")
	version.write_text(str(sintesis.VERSION_CACHE), encoding="utf-8")
	(raiz / "pack.json").write_text(json.dumps({
		"nombre": "Sintético", "descripcion": "Sonidos de serie, generados por síntesis. Siempre está completo.",
		"autor": "OmniGénesis", "licencia": "CC0 1.0", "igualar": False, "volumenes": {},
	}, ensure_ascii=False, indent="\t"), encoding="utf-8")
	(raiz / "CREDITOS.txt").write_text(
		"Pack «sintetico» de OmniGénesis.\n"
		"Todos los sonidos se generan por síntesis con omnigenesis/audio/sintesis.py.\n"
		"Licencia: CC0 1.0 (dominio público). Puedes usarlos, cambiarlos y repartirlos.\n", encoding="utf-8")
	return escritos


def niveles_de_serie(base: Path | None = None) -> dict[str, float]:
	"""Nivel de cada sonido en el pack de serie."""
	archivo = carpeta(DE_SERIE, base) / ARCHIVO_NIVELES
	if archivo.is_file():
		try:
			return {str(k): float(v) for k, v in json.loads(archivo.read_text(encoding="utf-8")).items()}
		except (OSError, ValueError):
			log.warning("Niveles de serie ilegibles", exc_info=True)
	return {}


class Sonidos:
	"""Cargador del pack activo, con respaldo y carga perezosa de los ambientes."""

	def __init__(self, pack: str = DE_SERIE, base: Path | None = None) -> None:
		self.base = base
		self.pack = DE_SERIE
		self._ficha: dict[str, Any] = {}
		self._niveles: dict[str, float] = {}
		self._cache: dict[str, np.ndarray] = {}
		# De dónde ha salido cada sonido cargado: nombre del pack, «sintetico» o «memoria».
		self.origen: dict[str, str] = {}
		self.elegir(pack)

	def elegir(self, pack: str) -> None:
		"""Cambia de pack en caliente. Un pack que no existe deja el de serie."""
		if not carpeta(pack, self.base).is_dir():
			if pack != DE_SERIE:
				log.warning("El pack %s no existe; se usa el de serie", pack)
			pack = DE_SERIE
		self.pack = pack
		self._ficha = ficha(pack, self.base)
		self._niveles = niveles_de_serie(self.base)
		self._cache.clear()
		self.origen.clear()

	def _leer(self, pack: str, nombre: str) -> np.ndarray | None:
		"""Lee un sonido de un pack; si hay dos formatos manda el que no es ogg (el que alguien ha puesto a mano)."""
		lista = archivos_de(pack, self.base).get(nombre)
		if not lista:
			return None
		elegido = next((a for a in lista if a.suffix.lower() != C.EXTENSION), lista[0])
		try:
			return sintesis.leer_audio(elegido)
		except Exception:
			log.warning("No se puede leer %s", elegido.name, exc_info=True)
			return None

	def obtener(self, nombre: str) -> np.ndarray | None:
		"""Datos de un sonido del catálogo, del pack activo o de su respaldo."""
		if nombre in self._cache:
			return self._cache[nombre]
		if nombre not in C.SONIDOS:
			return None
		if nombre not in C.SONIDOS_BASE:
			return self._de_mod(nombre)
		datos: np.ndarray | None = None
		origen = ""
		if self.pack != DE_SERIE and nombre not in C.ORIENTACION:
			datos = self._leer(self.pack, nombre)
			origen = self.pack
			if datos is not None and self._ficha.get("igualar", True):
				datos = self._igualar(nombre, datos)
		if datos is None:
			datos = self._leer(DE_SERIE, nombre)
			origen = DE_SERIE
		if datos is None:
			datos = sintesis.generar(nombre)
			origen = "memoria"
		factor = float(self._ficha.get("volumenes", {}).get(nombre, 1.0)) if origen == self.pack else 1.0
		if factor != 1.0:
			datos = datos * factor
		self._cache[nombre] = datos.astype(np.float32)
		self.origen[nombre] = origen
		return self._cache[nombre]

	def _de_mod(self, nombre: str) -> np.ndarray | None:
		"""Sonido que aporta un mod: se lee de su carpeta y se lleva al nivel de los del juego."""
		archivo = mods_audio.ruta_sonido(nombre)
		if archivo is None:
			return None
		try:
			datos = sintesis.leer_audio(archivo)
		except Exception:
			log.warning("No se puede leer el sonido %s de un mod", archivo.name, exc_info=True)
			return None
		# Referencia: un aviso corriente, o un ambiente si es un bucle. Así ningún mod suena más fuerte que el juego.
		referencia = self._niveles.get("amb_oceano" if C.es_bucle(nombre) else "aviso_importante")
		actual = sintesis.nivel(datos)
		if referencia and actual > 1e-6:
			factor = referencia / actual
			pico = float(np.max(np.abs(datos)))
			if pico * factor > 0.95:
				factor = 0.95 / pico
			datos = datos * factor
		self._cache[nombre] = datos.astype(np.float32)
		self.origen[nombre] = f"mod:{mods_audio.origen_sonido(nombre)}"
		return self._cache[nombre]

	def olvidar_mods(self) -> None:
		"""Suelta los sonidos de mods ya cargados (al activar o desactivar un mod)."""
		for nombre in [n for n, origen in self.origen.items() if origen.startswith("mod:")]:
			self._cache.pop(nombre, None)
			self.origen.pop(nombre, None)

	def _igualar(self, nombre: str, datos: np.ndarray) -> np.ndarray:
		"""Lleva una grabación al nivel del sonido de serie, sin saturar."""
		referencia = self._niveles.get(nombre)
		actual = sintesis.nivel(datos)
		if not referencia or actual <= 1e-6:
			return datos
		factor = referencia / actual
		pico = float(np.max(np.abs(datos)))
		if pico * factor > 0.95:
			factor = 0.95 / pico
		return datos * factor

	def precargar(self, mezclador: Any, con_ambientes: bool = False) -> None:
		"""Registra en el mezclador los sonidos cortos; los ambientes largos esperan a que hagan falta."""
		for nombre in C.nombres():
			if C.es_bucle(nombre) and not con_ambientes:
				continue
			datos = self.obtener(nombre)
			if datos is not None:
				mezclador.registrar(nombre, datos)

	def asegurar(self, mezclador: Any, nombre: str) -> bool:
		"""Garantiza que un sonido está registrado en el mezclador (carga perezosa)."""
		if nombre in mezclador.sonidos:
			return True
		datos = self.obtener(nombre)
		if datos is None:
			return False
		mezclador.registrar(nombre, datos)
		return True
