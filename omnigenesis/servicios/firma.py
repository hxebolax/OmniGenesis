"""Firma de los manifiestos de versión y del catálogo de componentes.

Un manifiesto es un JSON con un campo ``firma_ed25519``. Lo firmado es su **serialización
canónica**: el mismo JSON sin ese campo, con las claves ordenadas y sin espacios. El juego no
lee ningún otro campo de un manifiesto hasta haber comprobado la firma con una de las claves
públicas de ``CLAVES_PUBLICAS``.

La clave privada no está en el repositorio: vive en ``herramientas/claves/`` (ignorada por git)
y solo la usa ``herramientas/publicar.py``.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any, Iterable

from . import ed25519

CAMPO_FIRMA = "firma_ed25519"

# Claves públicas (base64) de quien puede publicar. Añadir una nueva aquí ANTES de publicar con ella,
# y conservar la anterior durante una versión para que los juegos antiguos sigan actualizándose.
CLAVES_PUBLICAS: tuple[str, ...] = (
	"ddAaJHXuC8+GCQUg0LU0WDhKz/H1dyayTKLkXroOAK8=",
)


def serializar_canonico(manifiesto: dict[str, Any]) -> bytes:
	"""Bytes exactos que se firman: JSON ordenado, compacto y sin el campo de la firma."""
	sin_firma = {clave: valor for clave, valor in manifiesto.items() if clave != CAMPO_FIRMA}
	return json.dumps(sin_firma, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def firmar(manifiesto: dict[str, Any], semilla_privada: bytes) -> dict[str, Any]:
	"""Devuelve una copia del manifiesto con su firma."""
	firmado = {clave: valor for clave, valor in manifiesto.items() if clave != CAMPO_FIRMA}
	firma = ed25519.firmar(semilla_privada, serializar_canonico(firmado))
	firmado[CAMPO_FIRMA] = base64.b64encode(firma).decode("ascii")
	return firmado


def verificar(manifiesto: Any, claves: Iterable[str] | None = None) -> bool:
	"""¿Lleva el manifiesto una firma válida de alguna de las claves públicas?"""
	if not isinstance(manifiesto, dict):
		return False
	texto = manifiesto.get(CAMPO_FIRMA)
	if not isinstance(texto, str):
		return False
	try:
		firma = base64.b64decode(texto, validate=True)
	except (binascii.Error, ValueError):
		return False
	mensaje = serializar_canonico(manifiesto)
	for clave in (CLAVES_PUBLICAS if claves is None else claves):
		try:
			publica = base64.b64decode(clave, validate=True)
		except (binascii.Error, ValueError):
			continue
		if ed25519.verificar(publica, mensaje, firma):
			return True
	return False


def publica_de(semilla_privada: bytes) -> str:
	"""Clave pública en base64 de una semilla privada."""
	return base64.b64encode(ed25519.publica(semilla_privada)).decode("ascii")
