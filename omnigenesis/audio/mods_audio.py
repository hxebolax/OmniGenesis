"""Audio que traen los mods dentro de su propia carpeta.

Un mod puede llevar, además de su contenido, todo el audio que necesite::

	data/mods/<id>/
		sonidos/<nombre>.ogg          sonidos nuevos (también .wav, .flac y .mp3)
		sonidos/sonidos.json          su ficha: nombre, descripción, bus y si es bucle
		musica/<momento>/*.ogg        pistas que se suman a un momento, o momentos nuevos
		voces/<idioma>/<clave>.ogg    grabaciones de su narración
		voces/reparto_<idioma>.json   papeles nuevos asignados a voces del motor que ya existen

Reglas:

- Solo se usa el audio de los mods **activos y sin errores**; al activar o desactivar un mod
  se vuelve a llamar a ``registrar`` y el cambio vale al momento.
- Son datos: nunca se ejecuta nada del mod y nunca se sale de su carpeta.
- Los sonidos de un mod **se añaden**. Un mod no puede sustituir un sonido del juego (para eso
  están los packs) y jamás una guía de orientación: si el nombre choca, se ignora con aviso.
- Un mod no puede traer modelos de voz; solo grabaciones y un reparto de papeles.

Formato de ``sonidos.json``::

	{"sonidos": [{"id": "hz_sal", "nombre": "La sal", "descripcion": "Granos que caen...",
		"bus": "avisos", "bucle": false}]}

``bus`` es ``avisos`` (de serie), ``interfaz`` o ``ambiente``. Un archivo de ``sonidos/`` sin
ficha se da de alta con su nombre de archivo y el bus de avisos.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..nucleo import cifrado
from ..nucleo.i18n import es
from . import catalogo_sonidos as C

log = logging.getLogger(__name__)

GRUPO = "mods"
TITULO_GRUPO = es("Sonidos de mods")
BUSES = ("avisos", "interfaz", "ambiente")
EXTENSIONES_SONIDO = (".ogg", ".wav", ".flac", ".mp3")
NOMBRE_VALIDO = re.compile(r"^[a-z0-9_]+$")
# Límites para que un mod no pueda llenar la memoria: un sonido suelto y una pista de música.
MAX_BYTES_SONIDO = 12 * 1024 * 1024
MAX_BYTES_PISTA = 40 * 1024 * 1024
MAX_BYTES_VOZ = 6 * 1024 * 1024


@dataclass
class Registro:
	"""Audio de mods en uso ahora mismo."""

	fuentes: list[tuple[str, Path]] = field(default_factory=list)
	sonidos: dict[str, Path] = field(default_factory=dict)
	origen: dict[str, str] = field(default_factory=dict)
	avisos: list[str] = field(default_factory=list)


_registro = Registro()


def fichas_de(carpeta_mod: Path) -> tuple[list[dict[str, Any]], list[str]]:
	"""Fichas de los sonidos de un mod y los problemas de su ``sonidos.json``."""
	raiz = carpeta_mod / "sonidos"
	problemas: list[str] = []
	declaradas: dict[str, dict[str, Any]] = {}
	if cifrado.variante(raiz / "sonidos.json") is not None:
		try:
			documento = cifrado.leer_json(raiz / "sonidos.json")
		except (OSError, ValueError, cifrado.ErrorProteccion) as error:
			return [], [f"sonidos/sonidos.json no se puede leer: {error}"]
		lista = documento.get("sonidos") if isinstance(documento, dict) else None
		if not isinstance(lista, list):
			return [], ["sonidos/sonidos.json debe ser un objeto con una lista «sonidos»"]
		for entrada in lista:
			identificador = entrada.get("id") if isinstance(entrada, dict) else None
			if not isinstance(identificador, str) or not NOMBRE_VALIDO.match(identificador):
				problemas.append("sonidos/sonidos.json: cada sonido necesita un «id» con minúsculas, números y guion bajo")
				continue
			if entrada.get("bus", "avisos") not in BUSES:
				problemas.append(f"sonidos/sonidos.json, {identificador}: «bus» debe ser uno de {', '.join(BUSES)}")
				continue
			for clave in ("nombre", "descripcion"):
				if clave in entrada and not isinstance(entrada[clave], str):
					problemas.append(f"sonidos/sonidos.json, {identificador}: «{clave}» debe ser un texto")
			declaradas[identificador] = entrada
	archivos: dict[str, Path] = {}
	if raiz.is_dir():
		for archivo in sorted(raiz.iterdir()):
			if archivo.is_file() and archivo.suffix.lower() in EXTENSIONES_SONIDO:
				if not NOMBRE_VALIDO.match(archivo.stem):
					problemas.append(f"sonidos/{archivo.name}: el nombre solo puede llevar minúsculas, números y guion bajo")
					continue
				archivos.setdefault(archivo.stem, archivo)
	for identificador in declaradas:
		if identificador not in archivos:
			problemas.append(f"sonidos/sonidos.json nombra «{identificador}», pero no hay un archivo de sonido con ese nombre")
	fichas = []
	for identificador, archivo in archivos.items():
		entrada = declaradas.get(identificador, {})
		fichas.append({"id": identificador, "archivo": archivo, "nombre": str(entrada.get("nombre") or identificador),
			"descripcion": str(entrada.get("descripcion") or ""), "bus": str(entrada.get("bus", "avisos")), "bucle": bool(entrada.get("bucle", False))})
	return fichas, problemas


def _legible(archivo: Path, maximo: int) -> str:
	"""Problema de un archivo de audio (vacío si está bien): tamaño, ruta y que de verdad sea audio."""
	import soundfile

	if archivo.is_symlink():
		return "es un enlace, no un archivo"
	try:
		if archivo.stat().st_size > maximo:
			return f"pesa más de {maximo // (1024 * 1024)} MB"
		with soundfile.SoundFile(str(archivo)) as audio:
			if audio.frames <= 0 or audio.samplerate < 8000 or audio.channels > 2:
				return "no tiene sonido aprovechable (duración, frecuencia o canales)"
	except Exception as error:
		return f"no es un archivo de audio que se pueda leer ({type(error).__name__})"
	return ""


def validar(carpeta_mod: Path) -> list[str]:
	"""Problemas del audio de un mod. Con alguno, el mod entero se rechaza: nada a medias."""
	fichas, problemas = fichas_de(carpeta_mod)
	for ficha in fichas:
		problema = _legible(ficha["archivo"], MAX_BYTES_SONIDO)
		if problema:
			problemas.append(f"sonidos/{ficha['archivo'].name}: {problema}")
	sonidos = carpeta_mod / "sonidos"
	if sonidos.is_dir():
		for archivo in sorted(sonidos.iterdir()):
			if archivo.is_dir():
				problemas.append(f"sonidos/{archivo.name}: no se admiten subcarpetas")
			elif archivo.suffix.lower() not in EXTENSIONES_SONIDO and archivo.stem not in ("sonidos", "recetas") and archivo.suffix.lower() not in (".txt", ".md"):
				problemas.append(f"sonidos/{archivo.name}: no es un sonido (.ogg, .wav, .flac o .mp3)")
	musica = carpeta_mod / "musica"
	if musica.is_dir():
		for momento in sorted(musica.iterdir()):
			if momento.is_file():
				if momento.suffix.lower() not in (".txt", ".md") and momento.stem != "estilos":
					problemas.append(f"musica/{momento.name}: las pistas van dentro de una carpeta con el nombre del momento")
				continue
			if not NOMBRE_VALIDO.match(momento.name):
				problemas.append(f"musica/{momento.name}: el nombre del momento solo puede llevar minúsculas, números y guion bajo")
				continue
			for pista in sorted(momento.iterdir()):
				if pista.is_dir() or pista.suffix.lower() not in C.EXTENSIONES_ADMITIDAS:
					problemas.append(f"musica/{momento.name}/{pista.name}: no es una pista de audio")
				else:
					problema = _legible(pista, MAX_BYTES_PISTA)
					if problema:
						problemas.append(f"musica/{momento.name}/{pista.name}: {problema}")
	voces = carpeta_mod / "voces"
	if voces.is_dir():
		for elemento in sorted(voces.iterdir()):
			if elemento.is_file():
				if not re.match(r"^reparto_[a-z]{2,3}\.(json|omd)$", elemento.name) and elemento.suffix.lower() not in (".txt", ".md"):
					problemas.append(f"voces/{elemento.name}: aquí solo van carpetas de idioma y reparto_<idioma>.json")
				continue
			for voz in sorted(elemento.iterdir()):
				if voz.name.startswith("_"):
					# Apuntes de la herramienta que genera las voces (huellas para no rehacerlas).
					continue
				if voz.is_dir() or voz.suffix.lower() != ".ogg":
					problemas.append(f"voces/{elemento.name}/{voz.name}: las voces son archivos .ogg con el id de la frase")
				else:
					problema = _legible(voz, MAX_BYTES_VOZ)
					if problema:
						problemas.append(f"voces/{elemento.name}/{voz.name}: {problema}")
	return problemas


def registrar(fuentes: list[tuple[str, Path]]) -> list[str]:
	"""Fija los mods cuyo audio se usa (id y carpeta, en orden de carga). Devuelve los avisos.

	Da de alta sus sonidos en el catálogo y quita los de los mods que ya no están.
	"""
	_registro.fuentes = [(identificador, Path(carpeta)) for identificador, carpeta in fuentes]
	_registro.sonidos.clear()
	_registro.origen.clear()
	_registro.avisos.clear()
	nuevos: list[C.Sonido] = []
	for identificador, carpeta in _registro.fuentes:
		fichas, problemas = fichas_de(carpeta)
		_registro.avisos.extend(f"Mod «{identificador}»: {problema}" for problema in problemas)
		for ficha in fichas:
			nombre = ficha["id"]
			if nombre in C.SONIDOS_BASE:
				_registro.avisos.append(f"Mod «{identificador}»: el sonido «{nombre}» ya existe en el juego y no se sustituye; para cambiar sonidos del juego se hace un pack.")
				continue
			if nombre in _registro.sonidos:
				_registro.avisos.append(f"Mod «{identificador}»: el sonido «{nombre}» ya lo trae el mod «{_registro.origen[nombre]}»; se usa el de ese.")
				continue
			_registro.sonidos[nombre] = ficha["archivo"]
			_registro.origen[nombre] = identificador
			nuevos.append(C.Sonido(nombre, GRUPO, ficha["nombre"], ficha["descripcion"], ficha["bucle"], 0.0, ficha["bus"]))
	C.registrar_extra(nuevos, {GRUPO: TITULO_GRUPO} if nuevos else {})
	for aviso in _registro.avisos:
		log.warning("%s", aviso)
	return list(_registro.avisos)


def avisos() -> list[str]:
	"""Avisos del último registro (sonidos ignorados, fichas con problemas)."""
	return list(_registro.avisos)


def fuentes() -> list[tuple[str, Path]]:
	"""Mods cuyo audio se usa ahora."""
	return list(_registro.fuentes)


def ruta_sonido(nombre: str) -> Path | None:
	"""Archivo de un sonido aportado por un mod."""
	return _registro.sonidos.get(nombre)


def origen_sonido(nombre: str) -> str:
	"""Mod que aporta un sonido, o cadena vacía."""
	return _registro.origen.get(nombre, "")


def pistas(momento: str) -> list[Path]:
	"""Pistas de música que los mods aportan a un momento, en orden estable."""
	encontradas: list[Path] = []
	if not NOMBRE_VALIDO.match(momento or ""):
		return encontradas
	for _identificador, carpeta in _registro.fuentes:
		raiz = carpeta / "musica" / momento
		if raiz.is_dir():
			encontradas += sorted(a for a in raiz.iterdir() if a.is_file() and a.suffix.lower() in C.EXTENSIONES_ADMITIDAS)
	return encontradas


def momentos() -> list[str]:
	"""Momentos musicales para los que algún mod trae pistas."""
	nombres: set[str] = set()
	for _identificador, carpeta in _registro.fuentes:
		raiz = carpeta / "musica"
		if raiz.is_dir():
			nombres.update(sub.name for sub in raiz.iterdir() if sub.is_dir() and NOMBRE_VALIDO.match(sub.name))
	return sorted(nombres)


def ruta_voz(clave: str, idioma: str) -> Path | None:
	"""Grabación de una frase de narración dentro de un mod, si existe."""
	if not clave or not re.match(r"^[a-z0-9_.]+$", clave) or not re.match(r"^[a-z]{2,3}$", idioma or ""):
		return None
	for _identificador, carpeta in _registro.fuentes:
		archivo = carpeta / "voces" / idioma / f"{clave}.ogg"
		if archivo.is_file():
			return archivo
	return None


def nombres_de_papeles() -> dict[str, str]:
	"""Nombre visible (en español; se traduce al mostrarlo) de los papeles de voz que definen los mods."""
	nombres: dict[str, str] = {}
	for _identificador, carpeta in _registro.fuentes:
		raiz = carpeta / "voces"
		if not raiz.is_dir():
			continue
		for archivo in sorted(raiz.iterdir()):
			if not re.match(r"^reparto_[a-z]{2,3}$", archivo.stem):
				continue
			try:
				documento = cifrado.leer_json(archivo)
			except (OSError, ValueError, cifrado.ErrorProteccion):
				continue
			for papel, nombre in (documento.get("nombres", {}) if isinstance(documento, dict) else {}).items():
				if isinstance(papel, str) and isinstance(nombre, str) and NOMBRE_VALIDO.match(papel):
					nombres.setdefault(papel, nombre)
	return nombres


def reparto(idioma: str) -> dict[str, str]:
	"""Papeles nuevos que los mods asignan a voces del motor (papel -> voz o papel existente)."""
	papeles: dict[str, str] = {}
	for _identificador, carpeta in _registro.fuentes:
		archivo = carpeta / "voces" / f"reparto_{idioma}.json"
		if cifrado.variante(archivo) is None:
			continue
		try:
			documento = cifrado.leer_json(archivo)
		except (OSError, ValueError, cifrado.ErrorProteccion):
			log.warning("Reparto de voces ilegible en un mod", exc_info=True)
			continue
		for papel, voz in (documento.get("papeles", {}) if isinstance(documento, dict) else {}).items():
			if isinstance(papel, str) and isinstance(voz, str) and NOMBRE_VALIDO.match(papel) and NOMBRE_VALIDO.match(voz):
				papeles.setdefault(papel, voz)
	return papeles
