"""Ayudas de formato compartidas por las pantallas de ciencia, política y relaciones."""

from __future__ import annotations

from typing import Any, Iterable

from ..nucleo.i18n import numero, tr
from . import textos


def puntos(valor: float) -> str:
	"""Un valor entre -1 y 1 dicho como puntos con signo: «más 15», «menos 8»."""
	entero = round(valor * 100)
	if entero > 0:
		return tr("más {n}", n=numero(entero))
	if entero < 0:
		return tr("menos {n}", n=numero(-entero))
	return tr("cero")


def sumandos(pares: Iterable[Any]) -> str:
	"""Lista de causas ``(nombre, valor)`` en líneas: «Legitimidad: más 23»."""
	lineas = [f"{tr(str(nombre))}: {puntos(float(valor))}" for nombre, valor in pares]
	return "\n".join(lineas) if lineas else tr("No hay nada que destacar.")


def faltan(lista: Iterable[Any]) -> str:
	"""Motivos del núcleo, vengan como ``(plantilla, huecos)`` o como ``{"texto", "huecos"}``, en líneas."""
	lineas = []
	for motivo in lista:
		if isinstance(motivo, dict):
			lineas.append(textos.rellenar(motivo.get("texto", ""), motivo.get("huecos")))
		else:
			lineas.append(textos.rellenar(motivo[0], motivo[1]))
	return "\n".join(linea for linea in lineas if linea)


def era(s: Any, identificador: str) -> str:
	"""Nombre traducido de una era."""
	return textos.nombre(s.contenido, "eras", identificador)


def recursos(s: Any, mapa: dict[str, float]) -> str:
	"""Coste en recursos como frase."""
	return textos.lista_recursos(mapa, s.contenido)


def asentamientos_propios(s: Any) -> list[tuple[str, str]]:
	"""Opciones ``(id, nombre)`` con los asentamientos del jugador, la capital primero."""
	jugador = s.jugador
	if jugador is None:
		return []
	lugares = s.partida.asentamientos_de(jugador.id)
	lugares.sort(key=lambda a: (a.id != jugador.capital, a.nombre))
	return [(a.id, a.nombre) for a in lugares]


def conocidas(s: Any, vivas: bool = True) -> list[Any]:
	"""Facciones con las que el jugador tiene contacto (lo único que se le enseña)."""
	jugador = s.jugador
	if jugador is None:
		return []
	resultado = []
	for identificador, relacion in sorted(jugador.relaciones.items()):
		otra = s.partida.facciones.get(identificador)
		if otra is not None and relacion.contacto and (otra.viva or not vivas):
			resultado.append(otra)
	return resultado


def nombre_faccion(s: Any, identificador: str) -> str:
	"""Nombre de una facción por su id."""
	faccion = s.partida.facciones.get(identificador) if s.partida else None
	return faccion.nombre if faccion else identificador


def nombre_lugar(s: Any, identificador: str) -> str:
	"""Nombre de un asentamiento por su id, o el propio id si no existe."""
	lugar = s.partida.asentamientos.get(identificador) if s.partida else None
	return lugar.nombre if lugar else identificador
