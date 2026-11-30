"""Prepara un idioma nuevo: su carpeta en el juego y sus lotes pendientes de traducir.

Uso: ``python herramientas/i18n/nuevo_idioma.py <cod> <nombre>``
Ejemplo: ``python herramientas/i18n/nuevo_idioma.py fr Français``

Crea ``data/idiomas/<cod>/idioma.json`` (con eso el idioma ya sale en las opciones del juego,
aunque todo se diga en español hasta que se traduzca), las carpetas de voces y de documentos
de ese idioma, y parte todos los textos en lotes en ``traduccion/<cod>/pendientes``.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extraer  # noqa: E402
import lotes  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent.parent


def crear(codigo: str, nombre: str) -> int:
	"""Crea la estructura del idioma y devuelve el número de lotes pendientes."""
	if not re.fullmatch(r"[a-z]{2,3}(_[a-z]{2})?", codigo) or codigo == "es":
		raise SystemExit("El código debe ser de dos o tres letras minúsculas (por ejemplo fr, pt, pt_br) y distinto de es.")
	carpeta = RAIZ / "data" / "idiomas" / codigo
	(carpeta / "textos").mkdir(parents=True, exist_ok=True)
	(carpeta / "idioma.json").write_text(json.dumps({"nombre": nombre, "codigo": codigo}, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")
	for otra in (RAIZ / "data" / "voces" / codigo, RAIZ / "data" / "docs" / codigo, RAIZ / "traduccion" / codigo / "hechos"):
		otra.mkdir(parents=True, exist_ok=True)
	if not (RAIZ / "traduccion" / "origen.json").is_file():
		extraer.escribir()
	return lotes.partir(codigo)


if __name__ == "__main__":
	if len(sys.argv) < 3:
		raise SystemExit("Uso: nuevo_idioma.py <código> <nombre del idioma en ese idioma>")
	cuantos = crear(sys.argv[1], " ".join(sys.argv[2:]))
	print(f"Idioma {sys.argv[1]} preparado: {cuantos} lotes en traduccion/{sys.argv[1]}/pendientes. Lee docs/desarrollo/TRADUCCION.md.")
