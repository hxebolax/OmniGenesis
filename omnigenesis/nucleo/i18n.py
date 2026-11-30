"""Traducción de todo lo que el juego dice.

El texto de origen es el español y va escrito en el código y en los datos. Cada idioma es
una carpeta ``data/idiomas/<código>/`` con:

- ``idioma.json``: ``{"nombre": "English", "codigo": "en"}``.
- ``textos/*.json``: uno o varios archivos ``{"textos": {"texto en español": "traducción"}}``.
- ``mods/<mod>.json``: traducciones que aporta cada mod, con la misma forma.

Añadir un idioma es crear su carpeta; no hay que tocar el código. Si falta una traducción
se devuelve el español, que siempre se entiende mejor que una clave.

Las marcas de género ``Bienvenid[o|a]`` se resuelven con ``genero``.
"""

from __future__ import annotations

import ctypes
import locale
import logging
import os
import re
from pathlib import Path
from typing import Any

from . import cifrado, rutas

log = logging.getLogger(__name__)

IDIOMA_ORIGEN = "es"
_estado: dict[str, Any] = {"codigo": IDIOMA_ORIGEN, "textos": {}, "genero": 0}
_MARCA_GENERO = re.compile(r"\[([^\[\]|]*)\|([^\[\]|]*)(?:\|([^\[\]|]*))?\]")


def disponibles() -> dict[str, str]:
	"""Idiomas instalados: código -> nombre en su propio idioma."""
	encontrados: dict[str, str] = {IDIOMA_ORIGEN: "Español"}
	carpeta = rutas.idiomas()
	if not carpeta.is_dir():
		return encontrados
	for sub in sorted(carpeta.iterdir()):
		ficha = sub / "idioma.json"
		if sub.is_dir() and cifrado.variante(ficha) is not None:
			try:
				datos = cifrado.leer_json(ficha)
				encontrados[sub.name] = str(datos.get("nombre", sub.name))
			except (OSError, ValueError):
				log.warning("Idioma ilegible: %s", sub.name, exc_info=True)
	return encontrados


def idioma_del_sistema() -> str:
	"""Código de dos letras del idioma de Windows, o español si no se puede saber."""
	try:
		identificador = ctypes.windll.kernel32.GetUserDefaultUILanguage()
		nombre = locale.windows_locale.get(identificador, "")
	except (AttributeError, OSError):
		nombre = (locale.getlocale()[0] or "")
	codigo = nombre.replace("-", "_").split("_")[0].lower()
	return codigo or IDIOMA_ORIGEN


def elegir(preferido: str = "auto") -> str:
	"""Decide el idioma: el pedido, el del sistema, inglés si existe, y si no español."""
	instalados = disponibles()
	forzado = os.environ.get("OMNIGENESIS_IDIOMA")
	for candidato in (forzado, preferido if preferido != "auto" else None, idioma_del_sistema(), "en"):
		if candidato and candidato in instalados:
			return candidato
	return IDIOMA_ORIGEN


def _leer_catalogos(carpeta: Path) -> dict[str, str]:
	"""Junta todos los ``*.json`` de una carpeta de textos."""
	textos: dict[str, str] = {}
	if not carpeta.is_dir():
		return textos
	for archivo in cifrado.archivos_de_datos(carpeta):
		try:
			datos = cifrado.leer_json(archivo)
			textos.update(datos.get("textos", {}))
		except (OSError, ValueError):
			log.warning("Catálogo de traducción ilegible: %s", archivo, exc_info=True)
	return textos


def cargar(codigo: str, carpetas_mods: list[Path] | None = None) -> None:
	"""Activa un idioma. Los textos de los mods nunca pisan los del juego."""
	textos: dict[str, str] = {}
	if codigo != IDIOMA_ORIGEN:
		base = rutas.idiomas() / codigo
		for carpeta_mod in carpetas_mods or []:
			textos.update(_leer_catalogos(carpeta_mod / "idiomas" / codigo))
		textos.update(_leer_catalogos(base / "mods"))
		textos.update(_leer_catalogos(base / "textos"))
	_estado["codigo"] = codigo
	_estado["textos"] = textos


def codigo() -> str:
	"""Idioma activo."""
	return str(_estado["codigo"])


def poner_genero(indice: int) -> None:
	"""Género gramatical con el que el juego se dirige al jugador: 0, 1 o 2 (neutro)."""
	_estado["genero"] = max(0, min(2, int(indice)))


def resolver_genero(texto: str, indice: int | None = None) -> str:
	"""Sustituye ``[o|a]`` o ``[o|a|e]`` por la forma del género indicado."""
	elegido = _estado["genero"] if indice is None else indice

	def cambiar(coincidencia: re.Match[str]) -> str:
		formas = [coincidencia.group(1), coincidencia.group(2), coincidencia.group(3)]
		if elegido == 2 and formas[2] is None:
			return formas[0]
		return formas[elegido] if formas[elegido] is not None else formas[0]

	return _MARCA_GENERO.sub(cambiar, texto)


def tr(texto: str, /, **huecos: Any) -> str:
	"""Traduce un texto escrito en español y rellena sus huecos ``{nombre}``."""
	traducido = _estado["textos"].get(texto, texto)
	if huecos:
		try:
			traducido = traducido.format(**huecos)
		except (KeyError, IndexError, ValueError):
			# Una traducción con un hueco mal escrito no debe romper la partida.
			log.warning("Huecos incorrectos en la traducción de: %s", texto)
			traducido = texto.format(**huecos)
	return resolver_genero(traducido)


def traducido(texto: str) -> bool:
	"""¿Hay traducción de este texto en el idioma activo? (En español, siempre.)"""
	return _estado["codigo"] == IDIOMA_ORIGEN or texto in _estado["textos"]


def es(texto: str) -> str:
	"""Marca un texto para el extractor sin traducirlo todavía (constantes de módulo)."""
	return texto


def poner_formato_numeros(modo: str) -> None:
	"""Cómo se dicen las cifras grandes: ``palabras`` («3 millones») o ``cifras`` (el número completo)."""
	_estado["numeros"] = "cifras" if modo == "cifras" else "palabras"


def numero(valor: float, decimales: int = 0) -> str:
	"""Número legible: separador de miles y, si así se ha elegido, palabras para las cifras enormes."""
	absoluto = abs(valor)
	escalas = [(1e18, es("trillones")), (1e12, es("billones")), (1e9, es("miles de millones")), (1e6, es("millones"))]
	for limite, nombre in escalas:
		if absoluto >= limite and _estado.get("numeros", "palabras") == "palabras":
			cifra = f"{valor / limite:.2f}".rstrip("0").rstrip(".")
			return f"{_coma(cifra)} {tr(nombre)}"
	if decimales <= 0 or float(valor).is_integer():
		entero = f"{int(round(valor)):,}"
		return entero.replace(",", "." if codigo() == "es" else ",")
	cifra = f"{valor:,.{decimales}f}"
	if codigo() == "es":
		cifra = cifra.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
	return cifra


def _coma(cifra: str) -> str:
	"""Coma decimal en español, punto en los demás."""
	return cifra.replace(".", ",") if codigo() == "es" else cifra


def porcentaje(fraccion: float) -> str:
	"""«42 por ciento» en vez de un símbolo que algunos lectores se saltan."""
	return tr("{n} por ciento", n=numero(round(fraccion * 100)))
