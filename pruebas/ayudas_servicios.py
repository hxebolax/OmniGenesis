"""Ayudas para probar los servicios sin red: claves de prueba, respuestas falsas y ZIP de ejemplo."""

from __future__ import annotations

import hashlib
import io
import json
import stat
import zipfile
from typing import Any

from omnigenesis.servicios import firma

SEMILLA = bytes(range(32))
CLAVES = (firma.publica_de(SEMILLA),)


class RespuestaFalsa:
	"""Respuesta HTTP mínima sobre unos bytes en memoria."""

	def __init__(self, datos: bytes, status: int = 200, cortar_en: int | None = None) -> None:
		self._flujo = io.BytesIO(datos if cortar_en is None else datos[:cortar_en])
		self.status = status

	def read(self, cantidad: int = -1) -> bytes:
		return self._flujo.read(cantidad)

	def close(self) -> None:
		self._flujo.close()


class ServidorFalso:
	"""Abridor inyectable: sirve un diccionario url -> bytes, con ``Range`` y cortes simulados."""

	def __init__(self, recursos: dict[str, bytes]) -> None:
		self.recursos = dict(recursos)
		self.pedidos: list[tuple[str, int]] = []
		self.cortes: dict[str, list[int]] = {}
		self.sin_range = False

	def __call__(self, url: str, desde: int = 0) -> RespuestaFalsa:
		self.pedidos.append((url, desde))
		if url not in self.recursos:
			raise OSError("no existe")
		datos = self.recursos[url]
		cortes = self.cortes.get(url, [])
		corte = cortes.pop(0) if cortes else None
		if desde and not self.sin_range:
			resto = datos[desde:]
			return RespuestaFalsa(resto, 206, None if corte is None else max(0, corte - desde))
		return RespuestaFalsa(datos, 200, corte)


def crear_zip(archivos: dict[str, bytes], enlaces: tuple[str, ...] = ()) -> bytes:
	"""ZIP en memoria. ``enlaces`` son nombres que se marcan como enlaces simbólicos."""
	memoria = io.BytesIO()
	with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as paquete:
		for nombre, contenido in archivos.items():
			info = zipfile.ZipInfo(nombre)
			info.compress_type = zipfile.ZIP_DEFLATED
			if nombre in enlaces:
				info.external_attr = (stat.S_IFLNK | 0o777) << 16
			paquete.writestr(info, contenido)
	return memoria.getvalue()


def manifiesto_firmado(datos: dict[str, Any], semilla: bytes = SEMILLA) -> bytes:
	"""Manifiesto firmado con la clave de prueba, como bytes JSON."""
	return json.dumps(firma.firmar(datos, semilla), ensure_ascii=False).encode("utf-8")


def sha(datos: bytes) -> str:
	"""SHA-256 en hexadecimal."""
	return hashlib.sha256(datos).hexdigest()
