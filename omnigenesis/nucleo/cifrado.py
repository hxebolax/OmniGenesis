"""Datos protegidos: contenido, mods, opciones y partidas que no se editan a mano.

En el juego compilado los JSON viajan protegidos (extensión ``.omd``) para que no se
modifiquen con un editor de texto: se comprimen, se combinan con un flujo derivado de una
clave y se firman con HMAC-SHA256, de modo que cualquier cambio se detecta al leer. El editor
de mods es quien los lee y los escribe.

Formato: ``MARCA`` + sal (16 bytes) + firma HMAC (32 bytes) + cuerpo cifrado.

Aviso honesto: la clave va dentro del programa, así que esto es una protección contra la
edición casual y la corrupción, no un secreto criptográfico frente a quien analice el
ejecutable. La autenticidad de lo que se descarga la garantiza otra cosa: la firma Ed25519.

Regla para el resto del código: **nadie abre un JSON del juego con ``open``**. Todo pasa por
``leer_json`` y ``escribir_json``, que entienden los dos formatos; un ``open`` directo funciona
desde el código fuente y falla en el juego compilado.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import zlib
from pathlib import Path
from typing import Any

MARCA = b"OMNIGEN1\n"
EXT_PROTEGIDO = ".omd"
EXT_CLARO = ".json"
COMPILADO = bool(getattr(sys, "frozen", False))

# La clave se reconstruye a partir de trozos para que no aparezca como una cadena legible.
_TROZOS = (b"\x4f\x6d\x6e\x69", b"G\xc3\xa9nesis", b"\x91\x27\x5c\xe3\x08\xb4", b"cronica-del-universo", b"\x3d\xf0\x12\x77")


def _clave() -> bytes:
	"""Clave derivada de los trozos."""
	return hashlib.sha256(b"|".join(reversed(_TROZOS))).digest()


def _flujo(sal: bytes, largo: int) -> bytes:
	"""Flujo pseudoaleatorio: SHA-256 en modo contador sobre la clave y la sal."""
	clave = _clave()
	bloques: list[bytes] = []
	contador = 0
	while len(bloques) * 32 < largo:
		bloques.append(hashlib.sha256(clave + sal + contador.to_bytes(8, "big")).digest())
		contador += 1
	return b"".join(bloques)[:largo]


class ErrorProteccion(Exception):
	"""El archivo protegido está dañado o ha sido modificado."""


def proteger(crudo: bytes) -> bytes:
	"""Empaqueta unos bytes en el formato protegido."""
	sal = os.urandom(16)
	comprimido = zlib.compress(crudo, 9)
	cuerpo = bytes(a ^ b for a, b in zip(comprimido, _flujo(sal, len(comprimido)), strict=True))
	firma = hmac.new(_clave(), sal + cuerpo, hashlib.sha256).digest()
	return MARCA + sal + firma + cuerpo


def esta_protegido(datos: bytes) -> bool:
	"""¿Empiezan estos bytes por la marca del formato protegido?"""
	return datos.startswith(MARCA)


def abrir(datos: bytes) -> bytes:
	"""Devuelve el contenido original, comprobando antes que nadie lo ha tocado."""
	if not esta_protegido(datos) or len(datos) < len(MARCA) + 48:
		raise ErrorProteccion("El archivo no tiene el formato protegido del juego.")
	resto = datos[len(MARCA):]
	sal, firma, cuerpo = resto[:16], resto[16:48], resto[48:]
	esperada = hmac.new(_clave(), sal + cuerpo, hashlib.sha256).digest()
	if not hmac.compare_digest(firma, esperada):
		raise ErrorProteccion("El archivo ha sido modificado o está dañado.")
	comprimido = bytes(a ^ b for a, b in zip(cuerpo, _flujo(sal, len(cuerpo)), strict=True))
	try:
		return zlib.decompress(comprimido)
	except zlib.error as error:
		raise ErrorProteccion("El archivo protegido está dañado.") from error


def variante(ruta: Path) -> Path | None:
	"""Archivo que existe de verdad para una ruta lógica: el ``.json`` o su gemelo ``.omd``."""
	if ruta.exists():
		return ruta
	otra = ruta.with_suffix(EXT_PROTEGIDO if ruta.suffix == EXT_CLARO else EXT_CLARO)
	return otra if otra.exists() else None


def leer_bytes(ruta: Path) -> bytes:
	"""Lee un archivo en cualquiera de los dos formatos y devuelve su contenido en claro."""
	real = variante(ruta)
	if real is None:
		raise FileNotFoundError(str(ruta.name))
	datos = real.read_bytes()
	return abrir(datos) if esta_protegido(datos) else datos


def leer_json(ruta: Path, exigir_protegido: bool = False) -> Any:
	"""Lee un JSON claro o protegido. ``exigir_protegido`` rechaza los escritos a mano."""
	real = variante(ruta)
	if real is None:
		raise FileNotFoundError(str(ruta.name))
	datos = real.read_bytes()
	if esta_protegido(datos):
		datos = abrir(datos)
	elif exigir_protegido:
		raise ErrorProteccion("Está escrito a mano. Ábrelo con el editor del juego y guárdalo para poder usarlo.")
	return json.loads(datos.decode("utf-8-sig"))


def escribir_json(ruta: Path, dato: Any, protegido: bool | None = None, sangria: bool = True) -> Path:
	"""Escribe un JSON de forma atómica. Por defecto, protegido en el juego compilado y claro desde código.

	Devuelve la ruta real escrita (con la extensión que corresponde al formato).
	"""
	if protegido is None:
		protegido = COMPILADO
	texto = json.dumps(dato, ensure_ascii=False, indent="\t" if sangria and not protegido else None, sort_keys=False)
	crudo = texto.encode("utf-8")
	destino = ruta.with_suffix(EXT_PROTEGIDO) if protegido else ruta.with_suffix(EXT_CLARO)
	destino.parent.mkdir(parents=True, exist_ok=True)
	temporal = destino.with_name(destino.name + ".tmp")
	temporal.write_bytes(proteger(crudo) if protegido else crudo)
	os.replace(temporal, destino)
	gemelo = ruta.with_suffix(EXT_CLARO if protegido else EXT_PROTEGIDO)
	if gemelo.exists():
		# No pueden convivir las dos versiones: mandaría una al azar.
		gemelo.unlink()
	return destino


def archivos_de_datos(carpeta: Path) -> list[Path]:
	"""Archivos de datos de una carpeta en los dos formatos, en orden estable y sin gemelos repetidos."""
	if not carpeta.is_dir():
		return []
	por_nombre: dict[str, Path] = {}
	for archivo in sorted(carpeta.iterdir()):
		if archivo.suffix in (EXT_CLARO, EXT_PROTEGIDO) and archivo.is_file():
			# Si existen los dos, manda el protegido.
			if archivo.stem not in por_nombre or archivo.suffix == EXT_PROTEGIDO:
				por_nombre[archivo.stem] = archivo
	return [por_nombre[nombre] for nombre in sorted(por_nombre)]
