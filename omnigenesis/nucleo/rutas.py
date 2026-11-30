"""Rutas del juego, siempre calculadas.

El juego es portable: todo lo que necesita o genera vive en ``data/`` junto a ``main.py``
(desde código) o junto al ejecutable (compilado). Las pruebas redirigen la parte del
usuario con la variable de entorno ``OMNIGENESIS_DATA`` para no tocar partidas reales.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def raiz() -> Path:
	"""Carpeta de la aplicación: la del ejecutable o la que contiene ``main.py``."""
	if getattr(sys, "frozen", False):
		return Path(sys.executable).resolve().parent
	return Path(__file__).resolve().parent.parent.parent


def datos() -> Path:
	"""Carpeta ``data`` distribuida con el juego (contenido, idiomas, sonidos, documentos)."""
	return raiz() / "data"


def usuario() -> Path:
	"""Carpeta donde se escribe lo del jugador. Por defecto es la misma ``data``."""
	redirigida = os.environ.get("OMNIGENESIS_DATA")
	if redirigida:
		return Path(redirigida)
	return datos()


def contenido_base() -> Path:
	"""Contenido de serie del juego, en JSON."""
	return datos() / "contenido" / "base"


def idiomas() -> Path:
	"""Una carpeta por idioma: ``data/idiomas/es``, ``data/idiomas/en``..."""
	return datos() / "idiomas"


def sonidos() -> Path:
	"""Packs de sonidos: ``data/sonidos/<pack>``."""
	return datos() / "sonidos"


def voces() -> Path:
	"""Modelos de voz del narrador y frases ya generadas, por idioma."""
	return datos() / "voces"


def documentos() -> Path:
	"""Manuales por idioma: ``data/docs/es``, ``data/docs/en``..."""
	return datos() / "docs"


def mods() -> Path:
	"""Mods instalados, uno por carpeta."""
	return usuario() / "mods"


def partidas() -> Path:
	"""Partidas guardadas y sus copias de seguridad."""
	return usuario() / "partidas"


def config() -> Path:
	"""Opciones del jugador."""
	return usuario() / "config"


def registros() -> Path:
	"""Registros, una carpeta por sesión."""
	return usuario() / "logs"


def cache() -> Path:
	"""Datos que se pueden regenerar (frases de voz personalizadas, descargas a medias)."""
	return usuario() / "cache"


def exportaciones() -> Path:
	"""Informes y crónicas que el jugador exporta."""
	return usuario() / "exportaciones"


def asegurar(carpeta: Path) -> Path:
	"""Crea la carpeta si falta y la devuelve."""
	carpeta.mkdir(parents=True, exist_ok=True)
	return carpeta
