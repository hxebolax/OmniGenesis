"""Conversión genérica entre clases de datos y diccionarios JSON.

Todo el estado de la partida son ``dataclass`` anidadas. En lugar de escribir a mano un
``a_dict`` y un ``desde_dict`` por clase (y olvidarse de un campo), se recorren las
anotaciones de tipo. Admite: tipos básicos, ``list[X]``, ``dict[str, X]``, ``set[str]``,
``X | None`` y otras ``dataclass``. Los campos que falten al leer toman su valor de serie,
de modo que añadir un campo no rompe las partidas antiguas.
"""

from __future__ import annotations

import dataclasses
import types
import typing
from typing import Any

_CACHE_TIPOS: dict[type, dict[str, Any]] = {}


def _tipos_de(clase: type) -> dict[str, Any]:
	"""Anotaciones resueltas de una clase, con caché porque resolverlas es lento."""
	if clase not in _CACHE_TIPOS:
		_CACHE_TIPOS[clase] = typing.get_type_hints(clase)
	return _CACHE_TIPOS[clase]


def a_dict(objeto: Any) -> Any:
	"""Convierte un objeto del estado en algo que ``json`` sabe escribir."""
	if dataclasses.is_dataclass(objeto) and not isinstance(objeto, type):
		resultado: dict[str, Any] = {}
		for campo in dataclasses.fields(objeto):
			resultado[campo.name] = a_dict(getattr(objeto, campo.name))
		return resultado
	if isinstance(objeto, dict):
		return {str(clave): a_dict(valor) for clave, valor in objeto.items()}
	if isinstance(objeto, (set, frozenset)):
		# Ordenado: el mismo estado debe dar siempre el mismo texto (pruebas de equivalencia).
		return sorted(a_dict(valor) for valor in objeto)
	if isinstance(objeto, (list, tuple)):
		return [a_dict(valor) for valor in objeto]
	return objeto


def desde_dict(tipo: Any, dato: Any) -> Any:
	"""Reconstruye un valor del tipo indicado a partir de lo leído de JSON."""
	if dato is None:
		return None
	origen = typing.get_origin(tipo)
	if origen is typing.Union or origen is types.UnionType:
		for opcion in typing.get_args(tipo):
			if opcion is not type(None):
				return desde_dict(opcion, dato)
		return dato
	if dataclasses.is_dataclass(tipo):
		tipos = _tipos_de(tipo)
		argumentos: dict[str, Any] = {}
		for campo in dataclasses.fields(tipo):
			if campo.name in dato:
				argumentos[campo.name] = desde_dict(tipos[campo.name], dato[campo.name])
		return tipo(**argumentos)
	if origen is list:
		(interno,) = typing.get_args(tipo) or (Any,)
		return [desde_dict(interno, valor) for valor in dato]
	if origen is set:
		(interno,) = typing.get_args(tipo) or (Any,)
		return {desde_dict(interno, valor) for valor in dato}
	if origen is dict:
		argumentos_tipo = typing.get_args(tipo)
		interno = argumentos_tipo[1] if len(argumentos_tipo) == 2 else Any
		return {clave: desde_dict(interno, valor) for clave, valor in dato.items()}
	if tipo is float and isinstance(dato, int):
		return float(dato)
	return dato
