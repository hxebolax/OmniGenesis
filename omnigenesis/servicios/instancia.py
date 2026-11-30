"""Una sola copia del juego por carpeta de datos.

Dos copias abiertas sobre las mismas partidas y opciones se pisan al guardar. Al arrancar se
toma un cerrojo con nombre (un *mutex* de Windows) derivado de la carpeta de datos; si ya lo
tiene otra copia, se trae su ventana al frente, se avisa y esta no arranca. En otros sistemas,
o si algo falla, se deja arrancar: es una protección, no un requisito.
"""

from __future__ import annotations

import hashlib
import logging
import os
import sys
from typing import Any

from ..nucleo import rutas
from ..nucleo.version import NOMBRE_JUEGO

log = logging.getLogger(__name__)
_YA_EXISTE = 183
_cerrojo: Any = None


def nombre_cerrojo(sufijo: str = "juego") -> str:
	"""Nombre del cerrojo para la carpeta de datos actual (no revela la ruta)."""
	huella = hashlib.sha256(str(rutas.usuario().resolve()).lower().encode("utf-8")).hexdigest()[:24]
	return f"OmniGenesis-{sufijo}-{huella}"


def tomar(sufijo: str = "juego") -> bool:
	"""Toma el cerrojo. Falso si otra copia ya lo tiene. Fuera de Windows siempre cierto."""
	global _cerrojo
	if sys.platform != "win32":
		return True
	try:
		import ctypes

		nucleo = ctypes.WinDLL("kernel32", use_last_error=True)
		nucleo.CreateMutexW.restype = ctypes.c_void_p
		asa = nucleo.CreateMutexW(None, False, nombre_cerrojo(sufijo))
		if not asa:
			return True
		if ctypes.get_last_error() == _YA_EXISTE:
			nucleo.CloseHandle(ctypes.c_void_p(asa))
			return False
		_cerrojo = asa
		return True
	except Exception:
		log.debug("No se pudo tomar el cerrojo de instancia única", exc_info=True)
		return True


def soltar() -> None:
	"""Suelta el cerrojo (al salir lo hace solo el sistema; sirve a las pruebas)."""
	global _cerrojo
	if _cerrojo is not None and sys.platform == "win32":
		try:
			import ctypes

			ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(_cerrojo))
		except Exception:
			log.debug("No se pudo soltar el cerrojo", exc_info=True)
	_cerrojo = None


def traer_al_frente(titulo: str = NOMBRE_JUEGO) -> bool:
	"""Pone delante la ventana de la copia que ya está abierta (la busca por su título)."""
	if sys.platform != "win32":
		return False
	try:
		import ctypes
		from ctypes import wintypes

		usuario = ctypes.WinDLL("user32", use_last_error=True)
		encontradas: list[int] = []
		tipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

		def mirar(ventana: int, _dato: int) -> bool:
			if usuario.IsWindowVisible(ventana):
				texto = ctypes.create_unicode_buffer(256)
				usuario.GetWindowTextW(ventana, texto, 256)
				# La interfaz hablada titula con el nombre del juego; la nativa, con «pantalla - nombre del juego».
				if texto.value == titulo or texto.value.startswith(titulo) or texto.value.endswith(" - " + titulo):
					encontradas.append(ventana)
			return True

		usuario.EnumWindows(tipo(mirar), 0)
		if not encontradas:
			return False
		ventana = encontradas[0]
		if usuario.IsIconic(ventana):
			usuario.ShowWindow(ventana, 9)
		usuario.SetForegroundWindow(ventana)
		return True
	except Exception:
		log.debug("No se pudo traer al frente la otra copia", exc_info=True)
		return False


def avisar(texto: str, titulo: str = NOMBRE_JUEGO) -> None:
	"""Cuadro de aviso del sistema (lo lee cualquier lector de pantalla), sin depender de wx ni pygame."""
	if sys.platform != "win32":
		return
	try:
		import ctypes

		usuario = ctypes.WinDLL("user32")
		# El aviso se cierra solo al cabo de medio minuto para no dejar un proceso colgado si nadie lo atiende.
		espera = int(os.environ.get("OMNIGENESIS_AVISO_MS", "30000") or 30000)
		try:
			usuario.MessageBoxTimeoutW(None, texto, titulo, 0x40 | 0x10000, 0, espera)
		except AttributeError:
			usuario.MessageBoxW(None, texto, titulo, 0x40 | 0x10000)
	except Exception:
		log.debug("No se pudo mostrar el aviso de instancia única", exc_info=True)
