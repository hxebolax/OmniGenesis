"""Estadísticas comparables turno a turno.

Guarda una fotografía pequeña de cada facción conocida para los informes históricos y las
gráficas en texto («tu población se ha doblado en 40 turnos»). Para que una partida de miles
de turnos no crezca sin límite, lo antiguo se va espaciando: se conserva una de cada diez.
"""

from __future__ import annotations

from typing import Any

from .. import comun
from ..simulacion import Mundo

FASES = ("biologica", "social")
MAX_FOTOS = 400


def turno(mundo: Mundo) -> None:
	"""Añade la fotografía del turno."""
	p = mundo.partida
	foto: dict[str, Any] = {"turno": p.turno, "anio": p.anio, "era": p.era_mundo, "facciones": {}}
	if p.fase == "biologica":
		bio = p.biosfera_natal()
		linaje = bio.linajes.get(p.linaje_jugador) if bio else None
		foto["poblacion_linaje"] = round(sum(linaje.poblacion.values()), 2) if linaje else 0.0
		foto["linajes"] = sum(1 for linaje in bio.linajes.values() if linaje.extinto_turno < 0) if bio else 0
	for faccion in comun.facciones_vivas(mundo):
		lugares = p.asentamientos_de(faccion.id)
		foto["facciones"][faccion.id] = {
			"poblacion": round(comun.poblacion_de(mundo, faccion.id), 1),
			"asentamientos": len(lugares),
			"tesoro": round(faccion.tesoro, 1),
			"tecnologias": sum(1 for t in faccion.tecnologias.values() if t.estado != "investigando"),
			"estabilidad": round(faccion.estabilidad, 3),
			"energia": round(sum(a.energia_generada for a in lugares), 1),
			"era": faccion.era,
		}
	p.estadisticas.append(foto)
	if len(p.estadisticas) > MAX_FOTOS:
		mitad = len(p.estadisticas) // 2
		antiguas = [f for indice, f in enumerate(p.estadisticas[:mitad]) if indice % 10 == 0]
		p.estadisticas = antiguas + p.estadisticas[mitad:]


def serie(mundo: Mundo, faccion: str, clave: str) -> list[tuple[int, float]]:
	"""Evolución de una cifra de una facción: lista de (turno, valor)."""
	puntos: list[tuple[int, float]] = []
	for foto in mundo.partida.estadisticas:
		datos = foto.get("facciones", {}).get(faccion)
		if datos and clave in datos:
			puntos.append((foto["turno"], float(datos[clave])))
	return puntos


def comparar(mundo: Mundo, faccion: str, clave: str, turnos_atras: int) -> tuple[float, float]:
	"""Valor actual y valor de hace ``turnos_atras`` turnos (o el más antiguo que haya)."""
	puntos = serie(mundo, faccion, clave)
	if not puntos:
		return 0.0, 0.0
	actual = puntos[-1][1]
	objetivo = mundo.partida.turno - turnos_atras
	anterior = puntos[0][1]
	for turno_foto, valor in puntos:
		if turno_foto <= objetivo:
			anterior = valor
	return actual, anterior


ORDENES: dict = {}
