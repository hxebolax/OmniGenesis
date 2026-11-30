"""Comprueba que todos los packs de sonidos tienen exactamente los archivos del catálogo.

Uso:
  python herramientas/comprobar_packs.py                 comprueba todos; sale con 1 si hay problemas
  python herramientas/comprobar_packs.py --completar X   rellena lo que falte en el pack X con el sintetizado
                                                         (y lo apunta en su CREDITOS.txt)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from omnigenesis.audio import packs  # noqa: E402


def main() -> int:
	"""Punto de entrada."""
	if "--completar" in sys.argv:
		pack = sys.argv[sys.argv.index("--completar") + 1]
		puestos = packs.completar(pack)
		print(f"Pack «{pack}»: {len(puestos)} sonidos rellenados con el sintetizado.")
		for nombre in puestos:
			print("  ", nombre)
	fichas = packs.listar()
	if not fichas:
		print("No hay ningún pack. Ejecuta herramientas/generar_sonidos.py.")
		return 1
	problemas: list[str] = []
	for ficha in fichas:
		propios = packs.comprobar(ficha["id"])
		problemas.extend(propios)
		print(f"Pack «{ficha['id']}»: {'correcto' if not propios else str(len(propios)) + ' problemas'}")
	for problema in problemas:
		print("PROBLEMA:", problema)
	return 1 if problemas else 0


if __name__ == "__main__":
	sys.exit(main())
