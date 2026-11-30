"""Comprueba las traducciones de un idioma y, con ``--instalar``, escribe su catálogo.

Lee ``traduccion/origen.json`` (lo que hay que traducir) y lo traducido en
``traduccion/<cod>/traducciones.json`` más ``correcciones.json`` (que manda). Por cada texto
comprueba que la traducción:

- conserva exactamente los mismos huecos ``{nombre}``;
- no deja marcas de género ``[o|a]`` mal formadas;
- empieza y termina con los mismos espacios y saltos de línea que el original;
- conserva el ``&`` de las letras de acceso cuando el original lo lleva.

Con ``--instalar`` escribe ``data/idiomas/<cod>/textos/<grupo>.json``, un archivo por grupo del
catálogo de origen, y quita los archivos de grupos que ya no existen. Lo que no está traducido
o no pasa la comprobación no se instala: el juego lo dirá en español.

Uso: ``python herramientas/i18n/fusionar.py <cod> [--instalar] [--estricto]``.
Con ``--estricto`` termina con error si falta alguna traducción o alguna tiene problemas.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
TRADUCCION = RAIZ / "traduccion"
IDIOMAS = RAIZ / "data" / "idiomas"

HUECO = re.compile(r"\{[^{}]*\}")
MARCA_GENERO = re.compile(r"\[[^\[\]|]*\|[^\[\]]*\]")
BORDE_INICIAL = re.compile(r"^\s*")
BORDE_FINAL = re.compile(r"\s*$")


def leer(ruta: Path, de_serie: object) -> object:
	"""Lee un JSON o devuelve el valor de serie si no existe."""
	return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else de_serie


def problemas_de(origen: str, traduccion: str) -> list[str]:
	"""Motivos por los que una traducción no es válida (lista vacía si lo es)."""
	problemas: list[str] = []
	if sorted(HUECO.findall(origen)) != sorted(HUECO.findall(traduccion)):
		problemas.append("los huecos entre llaves no coinciden")
	sin_marcas = MARCA_GENERO.sub("", traduccion)
	if "[" in sin_marcas and "|" in sin_marcas and "[" not in MARCA_GENERO.sub("", origen):
		problemas.append("hay una marca de género mal formada")
	if BORDE_INICIAL.match(origen).group(0) != BORDE_INICIAL.match(traduccion).group(0):
		problemas.append("no empieza con los mismos espacios")
	if BORDE_FINAL.search(origen).group(0) != BORDE_FINAL.search(traduccion).group(0):
		problemas.append("no termina con los mismos espacios")
	if ("&" in origen) != ("&" in traduccion) and len(origen) < 60:
		problemas.append("falta o sobra la letra de acceso «&»")
	if origen.count("\n") != traduccion.count("\n"):
		problemas.append("no tiene los mismos saltos de línea")
	return problemas


def revisar(codigo: str) -> tuple[dict[str, dict[str, str]], list[str], list[tuple[str, str]], list[str]]:
	"""Devuelve (catálogo válido por grupo, textos que faltan, traducciones con problemas, traducciones obsoletas)."""
	origen: dict[str, dict[str, list[str]]] = leer(TRADUCCION / "origen.json", {})  # type: ignore[assignment]
	carpeta = TRADUCCION / codigo
	hechos: dict[str, str] = dict(leer(carpeta / "traducciones.json", {}))  # type: ignore[arg-type]
	hechos.update(leer(carpeta / "correcciones.json", {}))  # type: ignore[arg-type]
	catalogo: dict[str, dict[str, str]] = {}
	faltan: list[str] = []
	malas: list[tuple[str, str]] = []
	usados: set[str] = set()
	for grupo in sorted(origen):
		for texto in sorted(origen[grupo]):
			usados.add(texto)
			if texto not in hechos:
				faltan.append(texto)
				continue
			# Los espacios de los bordes forman parte del texto (se concatena con otros) y es fácil
			# perderlos al traducir: se copian siempre del original.
			traduccion = BORDE_INICIAL.match(texto).group(0) + hechos[texto].strip() + BORDE_FINAL.search(texto).group(0)
			fallos = problemas_de(texto, traduccion)
			if fallos:
				malas.append((texto, "; ".join(fallos)))
				continue
			catalogo.setdefault(grupo, {})[texto] = traduccion
	obsoletas = sorted(texto for texto in hechos if texto not in usados)
	return catalogo, faltan, malas, obsoletas


def instalar(codigo: str, catalogo: dict[str, dict[str, str]]) -> int:
	"""Escribe el catálogo en ``data/idiomas/<cod>/textos``. Devuelve cuántos textos instala."""
	destino = IDIOMAS / codigo / "textos"
	destino.mkdir(parents=True, exist_ok=True)
	vigentes = set()
	total = 0
	for grupo, textos in catalogo.items():
		archivo = destino / f"{grupo}.json"
		archivo.write_text(json.dumps({"textos": textos}, ensure_ascii=False, indent="\t", sort_keys=True) + "\n", encoding="utf-8")
		vigentes.add(archivo.name)
		total += len(textos)
	for viejo in destino.glob("*.json"):
		if viejo.name not in vigentes:
			viejo.unlink()
	return total


def principal(argumentos: list[str]) -> int:
	"""Punto de entrada. Devuelve el código de salida."""
	if not argumentos or argumentos[0].startswith("-"):
		print("Uso: fusionar.py <código de idioma> [--instalar] [--estricto]")
		return 2
	codigo = argumentos[0]
	catalogo, faltan, malas, obsoletas = revisar(codigo)
	validas = sum(len(textos) for textos in catalogo.values())
	print(f"Idioma {codigo}: {validas} traducciones válidas, {len(faltan)} sin traducir, {len(malas)} con problemas, {len(obsoletas)} obsoletas.")
	for texto, motivo in malas[:40]:
		print(f"  PROBLEMA: {motivo}: {texto[:90]!r}")
	for texto in faltan[:15]:
		print(f"  FALTA: {texto[:90]!r}")
	if "--instalar" in argumentos:
		print(f"Instaladas {instalar(codigo, catalogo)} traducciones en data/idiomas/{codigo}/textos.")
	if "--estricto" in argumentos and (faltan or malas):
		return 1
	return 0


if __name__ == "__main__":
	sys.exit(principal(sys.argv[1:]))
