"""Genera por lotes las voces de la narración con el motor Phonon.

Lee todas las entradas de la sección de contenido «narracion» (``data/contenido/base/narracion*.json``
y, con --mods, las de los mods instalados), y escribe ``data/voces/<idioma>/<id>.ogg``.

- En español usa el texto tal cual. En los demás idiomas busca su traducción en
  ``data/idiomas/<idioma>/textos/*.json``; si falta, lo avisa y **no** genera esa frase.
- Es reanudable: junto a los audios guarda ``_marcas.json`` con la huella de cada frase
  (voz y texto); solo se rehace lo que ha cambiado o falta.
- Borra los audios de frases que ya no existen (--limpiar).

Con ``--mod <id o carpeta>`` genera las voces de la narración **de un mod** dentro de su propia
carpeta (``data/mods/<id>/voces/<idioma>/``), usando para los demás idiomas la traducción que el
mod trae en ``idiomas/<idioma>/``. Así el mod lleva consigo todo lo que necesita.

Uso: python herramientas/generar_voces.py [es en ...] [--forzar] [--limpiar] [--solo ID] [--mod ID]
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

from omnigenesis.audio import narrador, sintesis  # noqa: E402
from omnigenesis.nucleo import rutas  # noqa: E402


def leer_narracion() -> list[dict[str, str]]:
	"""Entradas de narración del contenido de serie, sin pasar por el cargador general."""
	entradas: dict[str, dict[str, str]] = {}
	for archivo in sorted(rutas.contenido_base().glob("*.json")):
		try:
			documento = json.loads(archivo.read_text(encoding="utf-8"))
		except (OSError, ValueError) as error:
			print(f"AVISO: {archivo.name} no se puede leer: {error}")
			continue
		if isinstance(documento, dict) and documento.get("seccion") == "narracion":
			for elemento in documento.get("elementos", []):
				entradas[elemento["id"]] = elemento
	return list(entradas.values())


def traducciones(idioma: str) -> dict[str, str]:
	"""Catálogo de traducción de un idioma."""
	textos: dict[str, str] = {}
	for archivo in sorted((rutas.idiomas() / idioma / "textos").glob("*.json")):
		try:
			textos.update(json.loads(archivo.read_text(encoding="utf-8")).get("textos", {}))
		except (OSError, ValueError) as error:
			print(f"AVISO: {archivo.name} no se puede leer: {error}")
	return textos


def marca(voz: str, texto: str) -> str:
	"""Huella de una frase: si cambia la voz o el texto, se regenera."""
	return hashlib.sha1(f"{narrador.VERSION_VOCES}|{voz}|{texto}".encode("utf-8")).hexdigest()


def leer_narracion_de_mod(carpeta: Path) -> list[dict[str, str]]:
	"""Entradas de narración que trae un mod en su carpeta ``contenido``."""
	from omnigenesis.nucleo import cifrado

	entradas: dict[str, dict[str, str]] = {}
	for archivo in cifrado.archivos_de_datos(carpeta / "contenido"):
		try:
			documento = cifrado.leer_json(archivo)
		except (OSError, ValueError, cifrado.ErrorProteccion) as error:
			print(f"AVISO: {archivo.name} no se puede leer: {error}")
			continue
		if isinstance(documento, dict) and documento.get("seccion") == "narracion":
			for elemento in documento.get("elementos", []):
				entradas[elemento["id"]] = elemento
	return list(entradas.values())


def traducciones_de_mod(carpeta: Path, idioma: str) -> dict[str, str]:
	"""Traducción que un mod trae para un idioma, completada con la del juego."""
	from omnigenesis.nucleo import cifrado

	textos = traducciones(idioma)
	for archivo in cifrado.archivos_de_datos(carpeta / "idiomas" / idioma):
		try:
			textos.update(cifrado.leer_json(archivo).get("textos", {}))
		except (OSError, ValueError, cifrado.ErrorProteccion) as error:
			print(f"AVISO: {archivo.name} no se puede leer: {error}")
	return textos


def papeles_de_mod(carpeta: Path, idioma: str, papeles: dict[str, str]) -> dict[str, str]:
	"""Reparto del juego ampliado con los papeles nuevos que declare el mod en ``voces/reparto_<idioma>.json``."""
	archivo = carpeta / "voces" / f"reparto_{idioma}.json"
	if archivo.is_file():
		try:
			for papel, destino_papel in json.loads(archivo.read_text(encoding="utf-8")).get("papeles", {}).items():
				papeles = {**papeles, papel: papeles.get(destino_papel, destino_papel)}
		except (OSError, ValueError) as error:
			print(f"AVISO: {archivo.name} no se puede leer: {error}")
	return papeles


def generar_idioma(idioma: str, entradas: list[dict[str, str]], forzar: bool, limpiar: bool, solo: str, mod: Path | None = None) -> tuple[int, int]:
	"""Genera lo que falte en un idioma. Devuelve (generadas, omitidas por falta de traducción)."""
	papeles = narrador.reparto(idioma)
	if not papeles:
		print(f"{idioma}: no hay reparto (data/phonon/reparto_{idioma}.json). Se salta.")
		return 0, 0
	destino = narrador.carpeta_grabadas(idioma)
	if mod is not None:
		papeles = papeles_de_mod(mod, idioma, papeles)
		destino = mod / "voces" / idioma
	destino.mkdir(parents=True, exist_ok=True)
	archivo_marcas = destino / "_marcas.json"
	try:
		marcas = json.loads(archivo_marcas.read_text(encoding="utf-8"))
	except (OSError, ValueError):
		marcas = {}
	catalogo = (traducciones_de_mod(mod, idioma) if mod is not None else traducciones(idioma)) if idioma != "es" else {}
	motor = narrador.Motor(idioma)
	motor.hilos = max(2, (os.cpu_count() or 4) // 2)
	generadas = 0
	omitidas = 0
	personalizadas = 0
	vivos = set()
	for entrada in entradas:
		clave = entrada["id"]
		vivos.add(clave)
		if solo and clave != solo:
			continue
		texto = entrada["texto"]
		if "{" in texto or "[" in texto:
			# Frase personalizada (lleva el nombre del jugador, de su pueblo o marcas de género):
			# no se puede grabar de antemano; el juego la genera en el equipo de quien juega.
			personalizadas += 1
			continue
		if idioma != "es":
			if texto not in catalogo:
				print(f"  {idioma}: falta la traducción de «{clave}»; no se genera.")
				omitidas += 1
				continue
			texto = catalogo[texto]
		voz = papeles.get(entrada.get("voz", "narrador")) or papeles.get("narrador", "narrador")
		texto = narrador.para_decir(texto)
		huella = marca(voz, texto)
		archivo = destino / f"{clave}.ogg"
		if archivo.is_file() and marcas.get(clave) == huella and not forzar:
			continue
		inicio = time.time()
		pcm, frecuencia = motor.sintetizar(voz, texto)
		sintesis.escribir_ogg(archivo, np.asarray(pcm, dtype=np.float32), frecuencia)
		marcas[clave] = huella
		# Se apunta tras cada frase: si se corta, se sigue donde iba.
		archivo_marcas.write_text(json.dumps(marcas, indent="\t", sort_keys=True), encoding="utf-8")
		generadas += 1
		print(f"  {idioma}/{clave}.ogg  {len(pcm) / frecuencia:.1f} s de voz en {time.time() - inicio:.1f} s", flush=True)
	if limpiar:
		for archivo in destino.glob("*.ogg"):
			if archivo.stem not in vivos:
				archivo.unlink()
				marcas.pop(archivo.stem, None)
				print(f"  borrado {idioma}/{archivo.name}")
		archivo_marcas.write_text(json.dumps(marcas, indent="\t", sort_keys=True), encoding="utf-8")
	if personalizadas:
		print(f"  {idioma}: {personalizadas} frases personalizadas no se pregeneran (se generan al jugar).")
	return generadas, omitidas


def main() -> int:
	"""Punto de entrada."""
	argumentos = sys.argv[1:]
	solo = argumentos[argumentos.index("--solo") + 1] if "--solo" in argumentos else ""
	texto_mod = argumentos[argumentos.index("--mod") + 1] if "--mod" in argumentos else ""
	mod: Path | None = None
	if texto_mod:
		mod = Path(texto_mod) if Path(texto_mod).is_dir() else rutas.mods() / texto_mod
		if not mod.is_dir():
			print(f"No existe el mod: {texto_mod}")
			return 1
	idiomas = [a for a in argumentos if not a.startswith("--") and a not in (solo, texto_mod)] or narrador.idiomas_con_voz()
	if not narrador.disponible(idiomas[0] if idiomas else "es"):
		print("El motor de voz no está disponible:", narrador.motivo())
		return 1
	entradas = leer_narracion_de_mod(mod) if mod is not None else leer_narracion()
	print(f"{len(entradas)} frases de narración{' del mod ' + mod.name if mod is not None else ''}. Idiomas: {', '.join(idiomas)}")
	total = 0
	for idioma in idiomas:
		generadas, omitidas = generar_idioma(idioma, entradas, "--forzar" in argumentos, "--limpiar" in argumentos, solo, mod)
		total += generadas
		print(f"{idioma}: {generadas} generadas, {omitidas} sin traducción.")
	print(f"Total: {total} frases generadas.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
