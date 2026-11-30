"""Lanzador del editor de mods de OmniGénesis.

Uso: ``python editor_mods.py [carpeta_del_mod]``. El juego lo abre desde el menú Mods.
"""

from __future__ import annotations

import sys


def principal() -> int:
	"""Abre el editor y devuelve el código de salida."""
	from omnigenesis.editor import ventana

	return ventana.ejecutar(sys.argv[1:])


if __name__ == "__main__":
	sys.exit(principal())
