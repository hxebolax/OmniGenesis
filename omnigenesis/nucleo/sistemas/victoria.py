"""Objetivos, victorias opcionales, derrota y continuación.

Ninguna victoria termina la partida a la fuerza: son metas que el jugador elige al crear la
partida (o ninguna) y, cuando una se cumple, se anota en la cronología y se puede seguir
jugando. Las victorias se declaran en ``victorias.json`` con las mismas condiciones que las eras.

La derrota tampoco es un final automático: si el pueblo del jugador se queda sin
asentamientos, naves ni dominios, puede seguir como alguno de los pueblos herederos (los que
se escindieron de él o comparten su especie). Solo cuando no queda nadie termina la historia.
"""

from __future__ import annotations

from typing import Any

from .. import comun, condiciones
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)


def _viable(mundo: Mundo, faccion: E.Faccion) -> bool:
	"""¿Le queda a la facción algo con lo que seguir? Asentamientos, naves con gente o dominios."""
	p = mundo.partida
	if p.asentamientos_de(faccion.id):
		return True
	if any(d.faccion == faccion.id and not d.independiente for d in p.dominios.values()):
		return True
	return any(n.faccion == faccion.id and n.cantidad > 0 and n.pasajeros > 0 for n in p.naves.values())


def herederos(mundo: Mundo, faccion: E.Faccion) -> list[E.Faccion]:
	"""Pueblos con los que el jugador puede continuar: escindidos del suyo o de su misma especie."""
	candidatos = []
	for otra in comun.facciones_vivas(mundo):
		if otra.id == faccion.id or not _viable(mundo, otra):
			continue
		if otra.origen_faccion == faccion.id or faccion.origen_faccion == otra.id or (otra.linaje and otra.linaje == faccion.linaje):
			candidatos.append(otra)
	# Primero quienes no están en guerra con el pueblo caído: seguir con el vencedor es posible, pero no lo primero que se ofrece.
	candidatos.sort(key=lambda otra: bool(faccion.relaciones.get(otra.id) and faccion.relaciones[otra.id].en_guerra))
	return candidatos


def ofrecidas(contenido: Any, escenario: str = "", elegidas: Any = ()) -> list[dict[str, Any]]:
	"""Victorias que tiene sentido ofrecer: las generales, la meta del escenario en curso y las ya elegidas.

	La meta de un escenario (campo ``escenario``) no se ofrece en las demás partidas.
	"""
	return [v for v in contenido.ordenados("victorias", "id") if not v.get("escenario") or v.get("escenario") == escenario or v["id"] in elegidas]


def puntuacion(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Cifras comparables para los informes: nunca deciden nada por sí solas."""
	p = mundo.partida
	lugares = p.asentamientos_de(faccion.id)
	poblacion = comun.poblacion_de(mundo, faccion.id)
	return {
		"poblacion": round(poblacion, 1),
		"ciencia": float(sum(1 for t in faccion.tecnologias.values() if t.estado != E.TEC_INVESTIGANDO)),
		"economia": round(faccion.tesoro + sum(sum(a.inventario.values()) for a in lugares) * 0.1, 1),
		"cultura": round(sum(a.educacion * a.bienestar * a.cohortes.total() for a in lugares) / 100.0, 1),
		"territorio": float(len(lugares) + sum(d.sistemas for d in p.dominios.values() if d.faccion == faccion.id)),
		"influencia": round(faccion.puntuacion.get("influencia", 0.0), 3),
	}


def estado_objetivos(mundo: Mundo, faccion: E.Faccion | None = None) -> list[dict[str, Any]]:
	"""Situación de cada victoria elegida, condición a condición, para explicarla."""
	p = mundo.partida
	faccion = faccion or p.faccion_jugador()
	logradas = p.banderas.get("victorias_logradas", {})
	resultado = []
	for identificador in p.config.victorias:
		datos = mundo.contenido.de("victorias").get(identificador)
		if not datos:
			continue
		_cumple, detalle = condiciones.evaluar(mundo, faccion, [c for c in datos.get("condiciones", []) if c.get("tipo") != "azar"])
		estados = [e for _ruta, lista in detalle for e in lista]
		resultado.append({"id": identificador, "nombre": datos["nombre"], "lograda_turno": logradas.get(identificador, -1),
			"condiciones": [{"texto": e.texto, "huecos": e.huecos or {}, "cumple": e.cumple, "actual": e.actual, "objetivo": e.objetivo} for e in estados]})
	return resultado


def turno(mundo: Mundo) -> None:
	"""Actualiza puntuaciones, comprueba objetivos y trata la derrota del jugador."""
	p = mundo.partida
	for faccion in comun.facciones_vivas(mundo):
		anterior = faccion.puntuacion.get("influencia", 0.0)
		faccion.puntuacion = puntuacion(mundo, faccion)
		faccion.puntuacion["influencia"] = anterior if not faccion.puntuacion.get("influencia") else faccion.puntuacion["influencia"]
		if not faccion.es_jugador and not _viable(mundo, faccion) and not faccion.exiliada:
			faccion.viva = False
			mundo.contar("caida", "{faccion} desaparece de la historia.", faccion.id, "", E.IMPORTANTE, "historia", "extincion", faccion=faccion.nombre)
	jugador = p.faccion_jugador()
	if jugador is None:
		return
	logradas: dict[str, int] = p.banderas.setdefault("victorias_logradas", {})
	for identificador in p.config.victorias:
		datos = mundo.contenido.de("victorias").get(identificador)
		if not datos or identificador in logradas:
			continue
		if condiciones.cumple(mundo, jugador, datos.get("condiciones", [])):
			logradas[identificador] = p.turno
			mundo.contar("victoria", "Has alcanzado tu objetivo: {victoria}. La historia no se detiene: puedes seguir jugando cuanto quieras.",
				jugador.id, "", E.CRITICO, "victoria", "victoria", victoria=datos["nombre"])
	if _viable(mundo, jugador) or "derrota" in p.decisiones_pendientes:
		return
	opciones = [h.id for h in herederos(mundo, jugador)]
	if opciones:
		p.decisiones_pendientes["derrota"] = {"tipo": "derrota", "opciones": opciones, "faccion": jugador.id, "lugar": "", "turno": p.turno}
		mundo.avisar("derrota", "{faccion} ha perdido todo lo que tenía. Pero su gente no ha desaparecido: puedes continuar la historia con uno de los pueblos herederos.",
			E.CRITICO, "", "crisis", "derrota", faccion=jugador.nombre)
	else:
		jugador.viva = False
		p.terminada = True
		mundo.contar("final", "{faccion} se extingue y nadie recoge su legado. Aquí termina esta crónica.", jugador.id, "", E.CRITICO, "historia", "extincion", faccion=jugador.nombre)


def _orden_continuar_como(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Tras una derrota, el jugador pasa a dirigir un pueblo heredero: ``faccion_nueva``."""
	p = mundo.partida
	decision = p.decisiones_pendientes.get("derrota")
	nueva = p.facciones.get(str(orden.get("faccion_nueva", "")))
	if decision is None:
		return mal("No hay ninguna derrota pendiente de resolver.")
	if nueva is None or nueva.id not in decision["opciones"] or not nueva.viva:
		return mal("Ese pueblo no puede recoger tu legado.")
	anterior = p.facciones.get(p.jugador)
	if anterior is not None:
		anterior.es_jugador = False
		anterior.viva = _viable(mundo, anterior)
	nueva.es_jugador = True
	nueva.perfil_ia = ""
	p.jugador = nueva.id
	p.era_mundo = nueva.era
	del p.decisiones_pendientes["derrota"]
	mundo.hecho("legado", "La historia continúa con {faccion}.", nueva.id, nueva.capital, E.IMPORTANTE, faccion=nueva.nombre)
	return bien("Ahora diriges a {faccion}. Empiezas en la era {era}.", faccion=nueva.nombre, era=mundo.contenido.de("eras").get(nueva.era, {}).get("nombre", nueva.era))


def _orden_fijar_objetivos(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Cambia las victorias que persigue el jugador: ``victorias`` (lista de ids; vacía = ninguna)."""
	validas = [v for v in orden.get("victorias", []) if v in mundo.contenido.de("victorias")]
	mundo.partida.config.victorias = validas
	if not validas:
		return bien("Juegas sin objetivo de victoria: la partida es abierta.")
	return bien("Objetivos fijados: {n}.", n=len(validas))


ORDENES = {"continuar_como": _orden_continuar_como, "fijar_objetivos": _orden_fijar_objetivos}
