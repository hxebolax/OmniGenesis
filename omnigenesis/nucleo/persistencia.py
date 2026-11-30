"""Guardado de partidas en SQLite.

Cada ranura es un archivo ``data/partidas/<ranura>.omni`` (una base SQLite) con:

- ``meta``: clave y valor (nombre, versión, turno, año, era, mods, fecha).
- ``estado``: el estado completo comprimido, con su SHA-256 para detectar corrupción.

Se escribe en un archivo temporal y se sustituye con ``os.replace``: un corte de luz deja la
partida anterior entera. Antes de sustituir se guarda la anterior como copia de seguridad
(se conservan las últimas ``COPIAS``). Las migraciones convierten partidas de esquemas viejos.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from . import estado as E
from . import cifrado, rutas, serial
from .version import VERSION, VERSION_ESQUEMA_PARTIDA

log = logging.getLogger(__name__)

EXTENSION = ".omni"
COPIAS = 3
RANURA_AUTO = "autoguardado"

# Migraciones: versión de origen -> función que deja el diccionario en la versión siguiente.
MIGRACIONES: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class ErrorGuardado(Exception):
	"""La partida no se puede guardar o cargar; el mensaje es para el jugador."""


@dataclass
class FichaPartida:
	"""Resumen de una ranura para la lista de partidas."""

	ranura: str
	nombre: str
	turno: int
	anio: int
	era: str
	fecha: str
	version: str
	mods: list[str]
	ruta: str
	valida: bool = True
	problema: str = ""


def nombre_ranura(texto: str) -> str:
	"""Nombre de archivo seguro a partir de lo que escriba el jugador."""
	limpio = re.sub(r"[^\w\- ]", "", texto, flags=re.UNICODE).strip().replace(" ", "_")
	return limpio[:60] or "partida"


def ruta_de(ranura: str, carpeta: Path | None = None) -> Path:
	"""Archivo de una ranura."""
	return (carpeta or rutas.partidas()) / f"{nombre_ranura(ranura)}{EXTENSION}"


def empaquetar(partida: E.Partida) -> tuple[bytes, str]:
	"""Estado comprimido y su huella. El JSON va ordenado para que sea comparable."""
	texto = json.dumps(serial.a_dict(partida), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
	crudo = texto.encode("utf-8")
	# El estado va protegido: una partida no se retoca con un editor de bases de datos.
	return cifrado.proteger(crudo), hashlib.sha256(crudo).hexdigest()


def huella(partida: E.Partida) -> str:
	"""Huella del estado: dos partidas equivalentes dan la misma."""
	return empaquetar(partida)[1]


def guardar(partida: E.Partida, ranura: str, carpeta: Path | None = None) -> Path:
	"""Guarda la partida de forma atómica y rota las copias de seguridad."""
	destino = ruta_de(ranura, carpeta)
	rutas.asegurar(destino.parent)
	temporal = destino.with_suffix(".tmp")
	datos, suma = empaquetar(partida)
	meta = {
		"nombre": partida.nombre, "version_juego": VERSION, "version_esquema": str(partida.version_esquema),
		"turno": str(partida.turno), "anio": str(partida.anio), "era": partida.era_mundo,
		"mods": json.dumps(partida.mods_activos), "fecha": datetime.datetime.now().isoformat(timespec="seconds"),
		"semilla": str(partida.semilla),
	}
	try:
		if temporal.exists():
			temporal.unlink()
		conexion = sqlite3.connect(temporal)
		try:
			with conexion:
				conexion.execute("CREATE TABLE meta (clave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
				conexion.execute("CREATE TABLE estado (id INTEGER PRIMARY KEY CHECK (id = 1), datos BLOB NOT NULL, sha256 TEXT NOT NULL)")
				conexion.executemany("INSERT INTO meta VALUES (?, ?)", list(meta.items()))
				conexion.execute("INSERT INTO estado VALUES (1, ?, ?)", (datos, suma))
		finally:
			conexion.close()
		if destino.exists():
			_rotar_copias(destino)
		os.replace(temporal, destino)
	except (OSError, sqlite3.Error) as error:
		log.exception("No se ha podido guardar en %s", destino)
		raise ErrorGuardado(f"No se ha podido guardar la partida: {error}") from error
	return destino


def _rotar_copias(destino: Path) -> None:
	"""Mueve la partida actual a ``.copia1`` y desplaza las anteriores."""
	for numero in range(COPIAS, 0, -1):
		actual = destino.with_suffix(f".copia{numero}")
		if numero == COPIAS and actual.exists():
			actual.unlink()
		anterior = destino.with_suffix(f".copia{numero - 1}") if numero > 1 else destino
		if anterior.exists() and numero > 1:
			os.replace(anterior, actual)
	# La actual se copia (no se mueve) para que siempre exista una partida completa.
	destino.with_suffix(".copia1").write_bytes(destino.read_bytes())


def _leer_archivo(ruta: Path) -> tuple[dict[str, str], dict[str, Any]]:
	"""Lee y comprueba un archivo de partida."""
	try:
		conexion = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
		try:
			meta = dict(conexion.execute("SELECT clave, valor FROM meta").fetchall())
			fila = conexion.execute("SELECT datos, sha256 FROM estado WHERE id = 1").fetchone()
		finally:
			conexion.close()
	except sqlite3.Error as error:
		raise ErrorGuardado(f"El archivo de la partida está dañado: {error}") from error
	if fila is None:
		raise ErrorGuardado("El archivo de la partida está vacío.")
	try:
		crudo = cifrado.abrir(bytes(fila[0]))
	except cifrado.ErrorProteccion as error:
		raise ErrorGuardado("El contenido de la partida está dañado o ha sido modificado.") from error
	if hashlib.sha256(crudo).hexdigest() != fila[1]:
		raise ErrorGuardado("La partida no supera la comprobación de integridad.")
	return meta, json.loads(crudo.decode("utf-8"))


def migrar(dato: dict[str, Any]) -> dict[str, Any]:
	"""Lleva un estado antiguo, paso a paso, al esquema actual."""
	version = int(dato.get("version_esquema", 1))
	if version > VERSION_ESQUEMA_PARTIDA:
		raise ErrorGuardado("La partida se guardó con una versión más nueva del juego.")
	while version < VERSION_ESQUEMA_PARTIDA:
		if version not in MIGRACIONES:
			raise ErrorGuardado(f"No hay forma de actualizar una partida del esquema {version}.")
		dato = MIGRACIONES[version](dato)
		version += 1
		dato["version_esquema"] = version
	return dato


def cargar(ranura: str, carpeta: Path | None = None) -> E.Partida:
	"""Carga una ranura. Si está dañada, prueba con sus copias de seguridad."""
	principal = ruta_de(ranura, carpeta)
	candidatos = [principal] + [principal.with_suffix(f".copia{n}") for n in range(1, COPIAS + 1)]
	primer_error: ErrorGuardado | None = None
	for candidato in candidatos:
		if not candidato.exists():
			continue
		try:
			_meta, dato = _leer_archivo(candidato)
			partida = serial.desde_dict(E.Partida, migrar(dato))
			if candidato != principal:
				log.warning("Partida recuperada de la copia %s", candidato.name)
				partida.banderas["recuperada_de_copia"] = candidato.name
			return partida
		except ErrorGuardado as error:
			log.warning("No se puede leer %s: %s", candidato, error)
			primer_error = primer_error or error
	if primer_error:
		raise primer_error
	raise ErrorGuardado("No existe esa partida.")


def listar(carpeta: Path | None = None) -> list[FichaPartida]:
	"""Partidas guardadas, la más reciente primero."""
	base = carpeta or rutas.partidas()
	fichas: list[FichaPartida] = []
	if not base.is_dir():
		return fichas
	for archivo in base.glob(f"*{EXTENSION}"):
		try:
			conexion = sqlite3.connect(f"file:{archivo.as_posix()}?mode=ro", uri=True)
			try:
				meta = dict(conexion.execute("SELECT clave, valor FROM meta").fetchall())
			finally:
				conexion.close()
			fichas.append(FichaPartida(archivo.stem, meta.get("nombre", archivo.stem), int(meta.get("turno", 0)), int(meta.get("anio", 0)),
				meta.get("era", ""), meta.get("fecha", ""), meta.get("version_juego", ""), json.loads(meta.get("mods", "[]")), str(archivo)))
		except (sqlite3.Error, ValueError) as error:
			fichas.append(FichaPartida(archivo.stem, archivo.stem, 0, 0, "", "", "", [], str(archivo), False, str(error)))
	fichas.sort(key=lambda f: f.fecha, reverse=True)
	return fichas


def borrar(ranura: str, carpeta: Path | None = None) -> None:
	"""Borra una ranura y sus copias."""
	principal = ruta_de(ranura, carpeta)
	for candidato in [principal] + [principal.with_suffix(f".copia{n}") for n in range(1, COPIAS + 1)]:
		if candidato.exists():
			candidato.unlink()
