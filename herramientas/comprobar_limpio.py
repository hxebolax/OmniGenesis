"""Comprueba que una compilación se puede repartir: sin nada personal ni rutas del equipo.

Uso:

	python herramientas/comprobar_limpio.py [carpeta_dist]

Falla (código 1) si en la carpeta hay:

- partidas, opciones, registros, caché, exportaciones o descargas de quien compila;
- claves privadas;
- la ruta del proyecto o la carpeta personal de quien compila, dentro de cualquier archivo
  (binarios incluidos: por eso ``setup_cx.py`` compila con ``replace_paths``).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "dist" / "OmniGenesis"

CARPETAS_PERSONALES = ("partidas", "config", "logs", "cache", "exportaciones", "actualizacion")
ARCHIVOS_PERSONALES = ("componentes.json", "componentes.omd")
NOMBRES_PROHIBIDOS = ("firma_ed25519.key", ".env")
EXTENSIONES_PROHIBIDAS = (".key", ".pem", ".omni", ".log", ".bak", ".roto", ".parcial")
# No se buscan rutas dentro de audio ni de modelos: son enormes y no pueden contenerlas.
SIN_TEXTO = (".ogg", ".wav", ".flac", ".mp3", ".gguf", ".safetensors", ".png", ".ico", ".jpg")
MAX_LEER = 64 * 1024 * 1024


def _marcas(extra: list[str] | None = None) -> list[bytes]:
	"""Textos que delatan el equipo de quien compila, en las formas en que pueden aparecer."""
	textos: set[str] = set(extra or [])
	textos.add(str(RAIZ))
	for variable in ("USERPROFILE", "HOME"):
		valor = os.environ.get(variable)
		if valor:
			textos.add(valor)
	marcas: set[bytes] = set()
	for texto in textos:
		if len(texto) < 6:
			continue
		for forma in (texto, texto.replace("\\", "/"), texto.replace("\\", "\\\\")):
			for caja in (forma, forma.lower()):
				marcas.add(caja.encode("utf-8"))
				marcas.add(caja.encode("utf-16-le"))
	return sorted(marcas)


def comprobar(dist: Path = DIST, marcas_extra: list[str] | None = None) -> list[str]:
	"""Devuelve los problemas encontrados; lista vacía si la compilación está limpia."""
	if not dist.is_dir():
		return [f"No existe la carpeta {dist.name}."]
	problemas: list[str] = []
	datos = dist / "data"
	for nombre in CARPETAS_PERSONALES:
		carpeta = datos / nombre
		if carpeta.is_dir() and any(carpeta.rglob("*")):
			problemas.append(f"data/{nombre} no está vacía: es de quien compila y no se reparte.")
	for nombre in ARCHIVOS_PERSONALES:
		if (datos / nombre).exists():
			problemas.append(f"data/{nombre} es de quien compila y no se reparte.")
	marcas = _marcas(marcas_extra)
	for archivo in sorted(dist.rglob("*")):
		if not archivo.is_file():
			continue
		relativa = archivo.relative_to(dist).as_posix()
		if archivo.name in NOMBRES_PROHIBIDOS or archivo.suffix.lower() in EXTENSIONES_PROHIBIDAS:
			problemas.append(f"{relativa}: este tipo de archivo no se reparte.")
			continue
		if archivo.suffix.lower() in SIN_TEXTO or archivo.stat().st_size > MAX_LEER:
			continue
		contenido = archivo.read_bytes()
		minusculas = contenido.lower()
		for marca in marcas:
			if marca in contenido or marca in minusculas:
				problemas.append(f"{relativa}: contiene una ruta del equipo donde se compiló.")
				break
	return problemas


def main(argumentos: list[str] | None = None) -> int:
	"""Punto de entrada."""
	lista = sys.argv[1:] if argumentos is None else argumentos
	dist = Path(lista[0]) if lista else DIST
	problemas = comprobar(dist)
	if problemas:
		print(f"La compilación NO está limpia ({len(problemas)} problemas):")
		for problema in problemas:
			print(f"- {problema}")
		return 1
	print("Compilación limpia: no hay nada personal ni rutas del equipo.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
