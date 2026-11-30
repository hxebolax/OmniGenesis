"""Parte lo que falta por traducir en lotes y junta los lotes ya traducidos.

Flujo de trabajo de una traducción (``<cod>`` es el código del idioma, por ejemplo ``en``):

1. ``python herramientas/i18n/extraer.py`` actualiza ``traduccion/origen.json``.
2. ``python herramientas/i18n/lotes.py <cod> partir`` escribe en ``traduccion/<cod>/pendientes/``
   un archivo por lote con la lista numerada de textos en español que faltan.
3. Quien traduce escribe, por cada ``lote_NNN.json`` pendiente, un ``traduccion/<cod>/hechos/lote_NNN.json``
   con una lista de traducciones **en el mismo orden**.
4. ``python herramientas/i18n/lotes.py <cod> juntar`` empareja cada lote hecho con su pendiente,
   lo añade a ``traduccion/<cod>/traducciones.json`` y borra los dos archivos del lote.
5. ``python herramientas/i18n/fusionar.py <cod> --instalar`` comprueba e instala el catálogo.

Las correcciones a mano van en ``traduccion/<cod>/correcciones.json`` (mandan sobre todo lo demás).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
TRADUCCION = RAIZ / "traduccion"
TAMANO_LOTE = 9000  # caracteres de español por lote, aproximadamente


def leer(ruta: Path, de_serie: object) -> object:
	"""Lee un JSON o devuelve el valor de serie si no existe."""
	return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else de_serie


def escribir(ruta: Path, dato: object) -> None:
	"""Escribe un JSON legible y estable."""
	ruta.parent.mkdir(parents=True, exist_ok=True)
	ruta.write_text(json.dumps(dato, ensure_ascii=False, indent="\t", sort_keys=True) + "\n", encoding="utf-8")


def traducidos(codigo: str) -> dict[str, str]:
	"""Todo lo traducido hasta ahora: lo de los lotes y, por encima, las correcciones."""
	carpeta = TRADUCCION / codigo
	hechos: dict[str, str] = dict(leer(carpeta / "traducciones.json", {}))
	hechos.update(leer(carpeta / "correcciones.json", {}))
	return hechos


def pendientes(codigo: str) -> list[str]:
	"""Textos del origen sin traducción, en el orden del catálogo."""
	origen = leer(TRADUCCION / "origen.json", {})
	hechos = traducidos(codigo)
	faltan: list[str] = []
	for grupo in sorted(origen):
		for texto in sorted(origen[grupo]):
			if texto not in hechos and texto not in faltan:
				faltan.append(texto)
	return faltan


def leer_lineas(ruta: Path, cuantos: int) -> list[str]:
	"""Lee un lote traducido en formato de texto: una línea ``N|traducción`` por texto.

	``N`` es el número de línea que tiene el texto en el archivo pendiente (el primero es el 2,
	porque la línea 1 es el corchete). Así un despiste al contar no descoloca todo el lote.
	Un salto de línea dentro de una traducción se escribe ``\\n``.
	"""
	resultado = [""] * cuantos
	for linea in ruta.read_text(encoding="utf-8").splitlines():
		if "|" not in linea:
			continue
		numero, texto = linea.split("|", 1)
		if numero.strip().isdigit() and 0 <= int(numero) - 2 < cuantos:
			resultado[int(numero) - 2] = texto.replace("\\n", "\n")
	return resultado


def partir(codigo: str) -> int:
	"""Escribe los lotes pendientes. Devuelve cuántos."""
	carpeta = TRADUCCION / codigo / "pendientes"
	if carpeta.is_dir():
		for viejo in carpeta.glob("lote_*.json"):
			viejo.unlink()
	lote: list[str] = []
	tamano = 0
	numero = 0
	for texto in pendientes(codigo):
		lote.append(texto)
		tamano += len(texto) + 8
		if tamano >= TAMANO_LOTE:
			numero += 1
			escribir(carpeta / f"lote_{numero:03d}.json", lote)
			lote, tamano = [], 0
	if lote:
		numero += 1
		escribir(carpeta / f"lote_{numero:03d}.json", lote)
	return numero


def juntar(codigo: str) -> tuple[int, list[str]]:
	"""Añade los lotes traducidos a ``traducciones.json``. Devuelve (textos añadidos, problemas)."""
	carpeta = TRADUCCION / codigo
	acumulado: dict[str, str] = dict(leer(carpeta / "traducciones.json", {}))
	problemas: list[str] = []
	anadidos = 0
	for hecho in sorted((carpeta / "hechos").glob("lote_*.*")) if (carpeta / "hechos").is_dir() else []:
		pendiente = carpeta / "pendientes" / (hecho.stem + ".json")
		if not pendiente.is_file():
			problemas.append(f"{hecho.name}: no existe su lote pendiente")
			continue
		origen = leer(pendiente, [])
		destino = leer_lineas(hecho, len(origen)) if hecho.suffix == ".txt" else leer(hecho, [])
		if not isinstance(destino, list) or len(origen) != len(destino):
			problemas.append(f"{hecho.name}: tiene {len(destino) if isinstance(destino, list) else '?'} traducciones y el lote {len(origen)} textos")
			continue
		completo = True
		for texto, traduccion in zip(origen, destino, strict=True):
			if isinstance(traduccion, str) and traduccion.strip():
				acumulado[texto] = traduccion
				anadidos += 1
			else:
				completo = False
		hecho.unlink()
		if completo:
			pendiente.unlink()
		else:
			problemas.append(f"{hecho.name}: quedan textos sin traducir en este lote; vuelve a partir")
	escribir(carpeta / "traducciones.json", acumulado)
	return anadidos, problemas


if __name__ == "__main__":
	if len(sys.argv) < 3 or sys.argv[2] not in ("partir", "juntar"):
		raise SystemExit("Uso: lotes.py <código de idioma> partir|juntar")
	if sys.argv[2] == "partir":
		print(f"Lotes pendientes: {partir(sys.argv[1])} ({len(pendientes(sys.argv[1]))} textos)")
	else:
		cuantos, fallos = juntar(sys.argv[1])
		for fallo in fallos:
			print("PROBLEMA:", fallo)
		print(f"Añadidos {cuantos} textos. Quedan {len(pendientes(sys.argv[1]))} pendientes.")
