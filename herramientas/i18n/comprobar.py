"""Informe de cobertura de las traducciones, idioma por idioma y archivo por archivo.

Uso: ``python herramientas/i18n/comprobar.py [cod ...]`` (sin códigos, todos los idiomas que
tengan carpeta en ``traduccion/``). No cambia nada: solo cuenta.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fusionar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent.parent
TRADUCCION = RAIZ / "traduccion"


def informe(codigo: str) -> dict[str, object]:
	"""Cobertura de un idioma: por grupo, total, lo que falta y lo obsoleto."""
	origen = json.loads((TRADUCCION / "origen.json").read_text(encoding="utf-8"))
	catalogo, faltan, malas, obsoletas = fusionar.revisar(codigo)
	por_grupo = {grupo: (len(catalogo.get(grupo, {})), len(textos)) for grupo, textos in sorted(origen.items())}
	total = sum(len(textos) for textos in origen.values())
	validas = sum(hechas for hechas, _total in por_grupo.values())
	return {"codigo": codigo, "por_grupo": por_grupo, "total": total, "validas": validas, "faltan": faltan, "malas": malas, "obsoletas": obsoletas,
		"cobertura": validas / total if total else 1.0}


def principal(argumentos: list[str]) -> int:
	"""Escribe el informe. Devuelve 1 si algún idioma no está completo."""
	codigos = argumentos or sorted(c.name for c in TRADUCCION.iterdir() if c.is_dir())
	incompleto = False
	for codigo in codigos:
		dato = informe(codigo)
		print(f"Idioma {codigo}: {dato['validas']} de {dato['total']} textos ({dato['cobertura']:.1%}).")
		for grupo, (hechas, total) in dato["por_grupo"].items():  # type: ignore[union-attr]
			if hechas < total:
				print(f"  {grupo}: {hechas} de {total}")
		print(f"  Con problemas: {len(dato['malas'])}. Obsoletas (ya no se usan): {len(dato['obsoletas'])}.")  # type: ignore[arg-type]
		incompleto = incompleto or dato["validas"] < dato["total"]  # type: ignore[operator]
	return 1 if incompleto else 0


if __name__ == "__main__":
	sys.exit(principal(sys.argv[1:]))
