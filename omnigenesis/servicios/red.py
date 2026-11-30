"""Acceso a la red para el actualizador y los componentes.

Reglas que no se negocian:

- **Solo https**, también en cada redirección. Nunca usuario ni contraseña en la dirección.
- Todo tiene **límite de tamaño**: un manifiesto no pasa de ``MAX_MANIFIESTO`` y una descarga
  se corta si supera el tamaño que el manifiesto firmado declaró.
- Una descarga solo vale si su **SHA-256** coincide con el del manifiesto firmado.
- Las descargas se **retoman** con ``Range`` y se pueden cancelar.

Las funciones reciben un ``abrir`` opcional (``abrir(url, desde) -> respuesta``) para que las
pruebas funcionen sin red.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Protocol

from ..nucleo.version import NOMBRE_JUEGO, VERSION

log = logging.getLogger(__name__)

MAX_MANIFIESTO = 512 * 1024
MAX_DESCARGA = 4 * 1024**3
TIEMPO = 20
REINTENTOS = 4
BLOQUE = 64 * 1024


class ErrorRed(Exception):
	"""Fallo de red o de comprobación; el mensaje es para el jugador."""


class Cancelado(ErrorRed):
	"""El jugador ha cancelado la operación."""


class Respuesta(Protocol):
	"""Lo mínimo que se usa de una respuesta HTTP."""

	status: int

	def read(self, cantidad: int = -1) -> bytes: ...

	def close(self) -> None: ...


Abridor = Callable[[str, int], Any]
Progreso = Callable[[int, int], None]


def comprobar_url(url: str) -> str:
	"""Devuelve la dirección si es https sin credenciales; si no, lanza ``ErrorRed``."""
	partes = urllib.parse.urlsplit(url.strip())
	if partes.scheme != "https" or not partes.hostname:
		raise ErrorRed("La dirección tiene que empezar por https.")
	if partes.username or partes.password:
		raise ErrorRed("La dirección no puede llevar usuario ni contraseña.")
	return partes.geturl()


def redactar_url(url: str) -> str:
	"""Dirección sin consulta ni fragmento, para el registro."""
	partes = urllib.parse.urlsplit(url)
	return f"{partes.scheme}://{partes.hostname or ''}{partes.path}"


class _SoloHttps(urllib.request.HTTPRedirectHandler):
	"""Rechaza cualquier redirección que salga de https."""

	def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102 (firma de la biblioteca)
		comprobar_url(newurl)
		return super().redirect_request(req, fp, code, msg, headers, newurl)


def abrir_red(url: str, desde: int = 0) -> Any:
	"""Abre una dirección https. ``desde`` pide el archivo a partir de ese byte."""
	comprobar_url(url)
	cabeceras = {"User-Agent": f"{NOMBRE_JUEGO.encode('ascii', 'ignore').decode()}/{VERSION}", "Accept": "*/*"}
	if desde > 0:
		cabeceras["Range"] = f"bytes={desde}-"
	peticion = urllib.request.Request(url, headers=cabeceras)
	abridor = urllib.request.build_opener(_SoloHttps())
	return abridor.open(peticion, timeout=TIEMPO)


def _explicar(error: Exception) -> str:
	"""Mensaje comprensible para un fallo de red."""
	if isinstance(error, urllib.error.HTTPError):
		if error.code == 404:
			return "No se ha encontrado en el servidor."
		return f"El servidor ha respondido con el error {error.code}."
	if isinstance(error, (urllib.error.URLError, TimeoutError, OSError)):
		return "No se ha podido conectar. Comprueba tu conexión; si funciona para lo demás, puede que un antivirus o un cortafuegos esté bloqueando al juego."
	return str(error)


def leer_json(url: str, abrir: Abridor | None = None, maximo: int = MAX_MANIFIESTO) -> Any:
	"""Descarga un JSON pequeño. Lanza ``ErrorRed`` si falla, es demasiado grande o no es JSON."""
	abrir = abrir or abrir_red
	try:
		respuesta = abrir(comprobar_url(url), 0)
		try:
			datos = respuesta.read(maximo + 1)
		finally:
			respuesta.close()
	except ErrorRed:
		raise
	except Exception as error:
		log.info("No se pudo leer %s: %s", redactar_url(url), error)
		raise ErrorRed(_explicar(error)) from error
	if len(datos) > maximo:
		raise ErrorRed("La respuesta del servidor es demasiado grande.")
	try:
		return json.loads(datos.decode("utf-8-sig"))
	except (ValueError, UnicodeDecodeError) as error:
		raise ErrorRed("La respuesta del servidor no se entiende.") from error


def sha256_de(ruta: Path) -> str:
	"""Huella SHA-256 de un archivo, leído a trozos."""
	resumen = hashlib.sha256()
	with open(ruta, "rb") as archivo:
		while True:
			bloque = archivo.read(1024 * 1024)
			if not bloque:
				break
			resumen.update(bloque)
	return resumen.hexdigest()


def descargar(urls: list[str], destino: Path, sha256: str, tamano: int, progreso: Progreso | None = None,
		cancelado: Callable[[], bool] | None = None, abrir: Abridor | None = None) -> Path:
	"""Descarga un archivo comprobando tamaño y huella. Retoma lo ya bajado y prueba cada dirección.

	Escribe en ``<destino>.parcial`` y solo al final, con la huella comprobada, lo deja en ``destino``.
	"""
	abrir = abrir or abrir_red
	if not (0 < tamano <= MAX_DESCARGA):
		raise ErrorRed("El tamaño declarado de la descarga no es válido.")
	destino.parent.mkdir(parents=True, exist_ok=True)
	if destino.exists() and destino.stat().st_size == tamano and hmac.compare_digest(sha256_de(destino), sha256.lower()):
		return destino
	parcial = destino.with_name(destino.name + ".parcial")
	ultimo_error: Exception | None = None
	for url in urls:
		try:
			comprobar_url(url)
		except ErrorRed as error:
			ultimo_error = error
			continue
		for _intento in range(REINTENTOS):
			if cancelado and cancelado():
				raise Cancelado("Descarga cancelada.")
			hecho = parcial.stat().st_size if parcial.exists() else 0
			if hecho > tamano:
				parcial.unlink()
				hecho = 0
			try:
				if hecho < tamano:
					respuesta = abrir(url, hecho)
					try:
						# Si el servidor no entiende Range devuelve 200 y el archivo entero: se empieza de cero.
						if hecho and getattr(respuesta, "status", 200) != 206:
							hecho = 0
						with open(parcial, "ab" if hecho else "wb") as salida:
							while True:
								if cancelado and cancelado():
									raise Cancelado("Descarga cancelada.")
								bloque = respuesta.read(BLOQUE)
								if not bloque:
									break
								hecho += len(bloque)
								if hecho > tamano:
									raise ErrorRed("La descarga es más grande de lo anunciado.")
								salida.write(bloque)
								if progreso:
									progreso(hecho, tamano)
					finally:
						respuesta.close()
				if hecho < tamano:
					# Corte a medias: se retoma en el siguiente intento.
					ultimo_error = ErrorRed("La descarga se ha cortado.")
					continue
				if not hmac.compare_digest(sha256_de(parcial), sha256.lower()):
					parcial.unlink()
					ultimo_error = ErrorRed("El archivo descargado no coincide con el publicado. Se ha descartado.")
					break
				os.replace(parcial, destino)
				return destino
			except Cancelado:
				raise
			except ErrorRed as error:
				if parcial.exists() and parcial.stat().st_size > tamano:
					parcial.unlink()
				ultimo_error = error
				if "más grande" in str(error):
					if parcial.exists():
						parcial.unlink()
					break
			except Exception as error:
				log.info("Fallo al descargar de %s: %s", redactar_url(url), error)
				ultimo_error = ErrorRed(_explicar(error))
	raise ErrorRed(str(ultimo_error) if ultimo_error else "No hay ninguna dirección de descarga válida.")
