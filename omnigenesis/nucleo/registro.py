"""Registro de cada sesión, sin datos personales ni rutas del equipo.

Cada sesión escribe en ``data/logs/<fecha_hora>/sesion.log`` y se guardan las cinco últimas.
Quien juega puede mandar esa carpeta sin miedo: **ninguna línea contiene rutas absolutas**.
Ni las del equipo del jugador (su nombre de usuario) ni las del equipo donde se compiló el
juego. Se consigue por dos caminos a la vez:

- ``setup_cx.py`` compila con ``replace_paths``, así que las trazas no llevan la ruta de origen.
- ``FormatoLimpio`` reescribe cada línea ya formada (mensaje y traza): las rutas que cuelgan de
  la carpeta del juego quedan relativas, las de bibliotecas quedan desde ``site-packages`` o
  ``lib``, y cualquier otra ruta absoluta se reduce al nombre del archivo.
"""

from __future__ import annotations

import datetime
import logging
import os
import platform
import re
import shutil
import sys
import threading
import zipfile
from pathlib import Path

from . import rutas
from .version import NOMBRE_JUEGO, VERSION

SESIONES_GUARDADAS = 5
_estado: dict[str, Path | None] = {"carpeta": None}

# Ruta absoluta de Windows (C:\..., \\servidor\...) o de Unix con al menos dos niveles.
_RUTA = re.compile(r"""(?:[A-Za-z]:[\\/]|\\\\)[^\s"'<>|*?:,;()]+|/(?:[\w.\-+@ ]+/)+[\w.\-+@]+""")
_MARCAS_BIBLIOTECA = ("/site-packages/", "/lib/", "/Lib/")


def _limpiar_ruta(ruta: str) -> str:
	"""Deja una ruta sin nada que identifique un equipo."""
	normal = ruta.replace("\\", "/")
	raiz = str(rutas.raiz()).replace("\\", "/")
	if normal.lower().startswith(raiz.lower()):
		relativa = normal[len(raiz):].lstrip("/")
		return relativa or "."
	indice = normal.find("/omnigenesis/")
	if indice >= 0:
		return normal[indice + 1:]
	for marca in _MARCAS_BIBLIOTECA:
		if marca in normal:
			return normal.split(marca, 1)[1]
	return normal.rstrip("/").rsplit("/", 1)[-1]


def anonimizar(texto: str) -> str:
	"""Quita de un texto todas las rutas absolutas y el nombre de usuario de Windows."""
	if not texto:
		return texto
	texto = _RUTA.sub(lambda c: _limpiar_ruta(c.group(0)), texto)
	usuario = os.environ.get("USERNAME") or os.environ.get("USER") or ""
	if len(usuario) >= 3:
		texto = re.sub(re.escape(usuario), "usuario", texto, flags=re.IGNORECASE)
	return texto


class FormatoLimpio(logging.Formatter):
	"""Formato que anonimiza la línea completa, traza incluida."""

	def format(self, record: logging.LogRecord) -> str:
		return anonimizar(super().format(record))


def carpeta_sesion() -> Path | None:
	"""Carpeta del registro de esta sesión, si ya se ha iniciado."""
	return _estado["carpeta"]


def iniciar(nivel: int = logging.INFO, a_consola: bool = False) -> Path:
	"""Abre el registro de la sesión, captura los errores no controlados y limpia sesiones viejas."""
	base = rutas.asegurar(rutas.registros())
	carpeta = base / datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
	carpeta.mkdir(parents=True, exist_ok=True)
	_estado["carpeta"] = carpeta
	formato = FormatoLimpio("%(asctime)s %(levelname)s [%(threadName)s] %(name)s.%(funcName)s:%(lineno)d: %(message)s")
	raiz = logging.getLogger()
	raiz.setLevel(nivel)
	for anterior in list(raiz.handlers):
		raiz.removeHandler(anterior)
	archivo = logging.FileHandler(carpeta / "sesion.log", encoding="utf-8")
	archivo.setFormatter(formato)
	raiz.addHandler(archivo)
	if a_consola:
		consola = logging.StreamHandler()
		consola.setFormatter(formato)
		raiz.addHandler(consola)

	def no_controlado(tipo, valor, traza) -> None:
		logging.getLogger("omnigenesis").critical("Error no controlado", exc_info=(tipo, valor, traza))

	def no_controlado_hilo(argumentos: threading.ExceptHookArgs) -> None:
		logging.getLogger("omnigenesis").critical("Error no controlado en un hilo", exc_info=(argumentos.exc_type, argumentos.exc_value, argumentos.exc_traceback))

	sys.excepthook = no_controlado
	threading.excepthook = no_controlado_hilo
	log = logging.getLogger("omnigenesis")
	log.info("%s %s. Python %s. %s %s. Compilado: %s", NOMBRE_JUEGO, VERSION, platform.python_version(), platform.system(), platform.release(), bool(getattr(sys, "frozen", False)))
	_borrar_viejas(base)
	return carpeta


def _borrar_viejas(base: Path) -> None:
	"""Conserva solo las últimas sesiones."""
	sesiones = sorted((c for c in base.iterdir() if c.is_dir()), key=lambda c: c.name)
	for vieja in sesiones[:-SESIONES_GUARDADAS]:
		shutil.rmtree(vieja, ignore_errors=True)


def marcar(nota: str = "") -> None:
	"""Marca del jugador: «aquí ha pasado algo raro». Se busca fácil en el registro."""
	logging.getLogger("omnigenesis").warning("=== MARCA DEL JUGADOR === %s", nota)


def comprimir_sesion() -> Path | None:
	"""Crea un ZIP con el registro de la sesión, listo para adjuntar a un aviso de fallo."""
	carpeta = carpeta_sesion()
	if carpeta is None:
		return None
	for manejador in logging.getLogger().handlers:
		manejador.flush()
	destino = rutas.asegurar(rutas.exportaciones()) / f"registro_{carpeta.name}.zip"
	with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as paquete:
		for archivo in carpeta.iterdir():
			if archivo.is_file():
				paquete.write(archivo, archivo.name)
	return destino
