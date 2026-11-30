"""Versión del juego y de los formatos que escribe.

Un único sitio para subirlas: el actualizador, los guardados y los mods las leen de aquí.
"""

from __future__ import annotations

NOMBRE_JUEGO = "OmniGénesis"
VERSION = "0.1.0"
# Se sube cuando cambia la forma del estado guardado; ``persistencia`` migra desde las anteriores.
VERSION_ESQUEMA_PARTIDA = 1
# Se sube cuando cambia el formato de los datos de contenido y de los mods.
VERSION_FORMATO_CONTENIDO = 1
# Repositorio de GitHub del que el juego se actualiza y descarga componentes.
REPOSITORIO = "hxebolax/OmniGenesis"
AUTOR = "Héctor J. Benítez Corredera"
ANIO = "2026"
WEB = f"https://github.com/{REPOSITORIO}"
FALLOS = f"https://github.com/{REPOSITORIO}/issues"
MASTODON = "https://comunidad.nvda.es/@HXeBoLaX"
CAFE = "https://www.paypal.com/paypalme/hjbcdonaciones"


def comparar_versiones(a: str, b: str) -> int:
	"""Devuelve -1, 0 o 1 según ``a`` sea menor, igual o mayor que ``b``.

	Solo compara los números separados por puntos; lo que no sea número cuenta como cero,
	para que una etiqueta rara nunca rompa el arranque.
	"""
	def partes(v: str) -> list[int]:
		resultado: list[int] = []
		for trozo in v.strip().lstrip("vV").split("."):
			digitos = "".join(c for c in trozo if c.isdigit())
			resultado.append(int(digitos) if digitos else 0)
		return resultado

	pa = partes(a)
	pb = partes(b)
	largo = max(len(pa), len(pb))
	pa += [0] * (largo - len(pa))
	pb += [0] * (largo - len(pb))
	if pa < pb:
		return -1
	if pa > pb:
		return 1
	return 0
