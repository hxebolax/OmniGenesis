"""Genera en disco el pack de sonidos de serie («sintetico»).

Uso: python herramientas/generar_sonidos.py [--forzar]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from omnigenesis.audio import catalogo_sonidos, packs  # noqa: E402


def main() -> int:
	"""Escribe el pack y comprueba que queda completo."""
	escritos = packs.generar_sintetico(forzar="--forzar" in sys.argv)
	problemas = packs.comprobar(packs.DE_SERIE)
	print(f"Pack «{packs.DE_SERIE}»: {escritos} archivos escritos de {len(catalogo_sonidos.nombres())}.")
	for problema in problemas:
		print("PROBLEMA:", problema)
	return 1 if problemas else 0


if __name__ == "__main__":
	sys.exit(main())
