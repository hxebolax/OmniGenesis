"""Operaciones compartidas por varios sistemas.

Aquí vive lo que más de un sistema necesita hacer igual: mover recursos sin crearlos ni
perderlos, fundar asentamientos y facciones, y consultar relaciones. Tenerlo en un solo sitio
es lo que permite probar la conservación de recursos y evitar entidades duplicadas.
"""

from __future__ import annotations

from typing import Any

from . import estado as E
from . import nombres
from .simulacion import Mundo

EPSILON = 1e-9


# --- Inventarios ---------------------------------------------------------------

def hay(inventario: dict[str, float], recurso: str) -> float:
	"""Existencias de un recurso (cero si no hay)."""
	return inventario.get(recurso, 0.0)


def meter(inventario: dict[str, float], recurso: str, cantidad: float) -> None:
	"""Añade existencias. Las cantidades negativas se rechazan: para sacar está ``sacar``."""
	if cantidad < 0:
		raise ValueError("No se puede meter una cantidad negativa")
	if cantidad > 0:
		inventario[recurso] = inventario.get(recurso, 0.0) + cantidad


def sacar(inventario: dict[str, float], recurso: str, cantidad: float) -> float:
	"""Saca hasta ``cantidad`` y devuelve lo que de verdad se ha sacado."""
	if cantidad <= 0:
		return 0.0
	disponible = inventario.get(recurso, 0.0)
	sacado = min(disponible, cantidad)
	resto = disponible - sacado
	if resto <= EPSILON:
		inventario.pop(recurso, None)
	else:
		inventario[recurso] = resto
	return sacado


def puede_pagar(inventario: dict[str, float], coste: dict[str, float], veces: float = 1.0) -> bool:
	"""¿Hay existencias para pagar el coste completo?"""
	return all(inventario.get(recurso, 0.0) + EPSILON >= cantidad * veces for recurso, cantidad in coste.items())


def falta_para(inventario: dict[str, float], coste: dict[str, float], veces: float = 1.0) -> dict[str, float]:
	"""Lo que falta de cada recurso para pagar el coste."""
	faltas: dict[str, float] = {}
	for recurso, cantidad in coste.items():
		falta = cantidad * veces - inventario.get(recurso, 0.0)
		if falta > EPSILON:
			faltas[recurso] = falta
	return faltas


def pagar(inventario: dict[str, float], coste: dict[str, float], veces: float = 1.0) -> bool:
	"""Paga el coste entero o no paga nada."""
	if not puede_pagar(inventario, coste, veces):
		return False
	for recurso, cantidad in coste.items():
		sacar(inventario, recurso, cantidad * veces)
	return True


def fraccion_pagable(inventario: dict[str, float], coste: dict[str, float]) -> float:
	"""Qué parte (0..1) del coste se puede cubrir con lo que hay: el recurso más escaso manda."""
	fraccion = 1.0
	for recurso, cantidad in coste.items():
		if cantidad > 0:
			fraccion = min(fraccion, inventario.get(recurso, 0.0) / cantidad)
	return max(0.0, min(1.0, fraccion))


def apuntar_flujo(asentamiento: E.Asentamiento, recurso: str, concepto: str, cantidad: float) -> None:
	"""Apunta un flujo del turno: producido, consumido, importado, exportado o perdido."""
	if cantidad:
		flujo = asentamiento.flujos.setdefault(recurso, {})
		flujo[concepto] = flujo.get(concepto, 0.0) + cantidad


# --- Entidades -----------------------------------------------------------------

def crear_faccion(mundo: Mundo, nombre: str = "", linaje: str = "", era: str = "primitiva", es_jugador: bool = False, perfil_ia: str = "", origen: str = "") -> E.Faccion:
	"""Crea una facción con su nombre procedural y sus grupos de interés iniciales."""
	p = mundo.partida
	identificador = p.nuevo_id("fac")
	if not nombre:
		nombre = nombres.generar(p.semilla, "faccion", identificador)
	faccion = E.Faccion(id=identificador, nombre=nombre, gentilicio=nombres.gentilicio(nombre), es_jugador=es_jugador,
		linaje=linaje, cultura=nombres.generar(p.semilla, "cultura", identificador), era=era, era_maxima=era,
		perfil_ia=perfil_ia, origen_faccion=origen)
	p.facciones[identificador] = faccion
	if es_jugador:
		p.jugador = identificador
	return faccion


def fundar_asentamiento(mundo: Mundo, faccion: E.Faccion, region: str, cuerpo: str, poblacion: float, tipo: str = "campamento",
		nombre: str = "", inventario: dict[str, float] | None = None) -> E.Asentamiento:
	"""Crea un asentamiento. La población y el inventario deben venir de algún sitio: quien llama los descuenta."""
	p = mundo.partida
	identificador = p.nuevo_id("ase")
	if not nombre:
		nombre = nombres.generar(p.semilla, "lugar", identificador, faccion.cultura)
	asentamiento = E.Asentamiento(id=identificador, nombre=nombre, faccion=faccion.id, region=region, cuerpo=cuerpo, tipo=tipo,
		fundado_turno=p.turno, cultura=faccion.cultura)
	asentamiento.cohortes = E.Cohortes(poblacion * 0.35, poblacion * 0.55, poblacion * 0.10)
	if faccion.linaje:
		asentamiento.especies[faccion.linaje] = 1.0
	for recurso, cantidad in (inventario or {}).items():
		meter(asentamiento.inventario, recurso, cantidad)
	p.asentamientos[identificador] = asentamiento
	if not faccion.capital:
		faccion.capital = identificador
	mundo.hecho("fundacion", "{faccion} funda {lugar}.", faccion.id, identificador, E.NORMAL, faccion=faccion.nombre, lugar=nombre)
	return asentamiento


def relacion(mundo: Mundo, de: str, hacia: str) -> E.Relacion:
	"""Relación de una facción hacia otra; se crea vacía si aún no se conocen."""
	faccion = mundo.partida.facciones[de]
	if hacia not in faccion.relaciones:
		faccion.relaciones[hacia] = E.Relacion()
	return faccion.relaciones[hacia]


def recordar(mundo: Mundo, de: str, hacia: str, tipo: str, peso: float) -> None:
	"""Apunta en la memoria de ``de`` algo que hizo ``hacia`` (peso negativo = agravio)."""
	rel = relacion(mundo, de, hacia)
	rel.memoria.append({"turno": mundo.partida.turno, "tipo": tipo, "peso": peso})
	rel.memoria = rel.memoria[-30:]


def en_guerra(mundo: Mundo, a: str, b: str) -> bool:
	"""¿Están en guerra estas dos facciones?"""
	if a == b or a not in mundo.partida.facciones:
		return False
	rel = mundo.partida.facciones[a].relaciones.get(b)
	return bool(rel and rel.en_guerra)


def tratado_vigente(mundo: Mundo, a: str, b: str, tipo: str) -> E.Tratado | None:
	"""Tratado en vigor de ese tipo entre dos facciones, si existe."""
	for tratado in mundo.partida.tratados.values():
		if tratado.vigente and tratado.tipo == tipo and a in tratado.partes and b in tratado.partes:
			return tratado
	return None


def facciones_vivas(mundo: Mundo) -> list[E.Faccion]:
	"""Facciones que siguen existiendo, en orden estable."""
	return [f for f in mundo.partida.facciones.values() if f.viva]


def poblacion_de(mundo: Mundo, faccion: str) -> float:
	"""Población total de una facción (asentamientos más dominios agregados)."""
	total = sum(a.cohortes.total() for a in mundo.partida.asentamientos_de(faccion))
	total += sum(d.poblacion for d in mundo.partida.dominios.values() if d.faccion == faccion and not d.independiente)
	return total


def cuerpo_natal_de(mundo: Mundo, faccion: E.Faccion | None) -> str:
	"""Mundo donde nació una facción: el de la partida para quien surgió en él, y el suyo propio para las demás.

	Se fija la primera vez que se pregunta (el mundo de su capital) y ya no cambia. Las condiciones
	del tipo «colonias fuera del mundo natal» deben medirse con esto: con el mundo natal del jugador,
	una civilización nacida en otra estrella las cumpliría sin haber salido de casa.
	"""
	p = mundo.partida
	if faccion is None or faccion.es_jugador:
		return p.cuerpo_natal
	guardado = faccion.banderas.get("cuerpo_natal")
	if guardado:
		return str(guardado)
	propios = p.asentamientos_de(faccion.id)
	if any(a.cuerpo == p.cuerpo_natal for a in propios) or not propios:
		natal = p.cuerpo_natal
	else:
		capital = p.asentamientos.get(faccion.capital)
		natal = capital.cuerpo if capital is not None else min(propios, key=lambda a: (a.fundado_turno, a.id)).cuerpo
	if propios:
		faccion.banderas["cuerpo_natal"] = natal
	return natal


def capital_de(mundo: Mundo, faccion: E.Faccion) -> E.Asentamiento | None:
	"""Capital de la facción; si la perdió, su asentamiento más poblado pasa a serlo."""
	capital = mundo.partida.asentamientos.get(faccion.capital)
	if capital and capital.faccion == faccion.id and not capital.abandonado:
		return capital
	propios = mundo.partida.asentamientos_de(faccion.id)
	if not propios:
		return None
	nueva = max(propios, key=lambda a: (a.cohortes.total(), a.id))
	faccion.capital = nueva.id
	return nueva


def dueno(orden: dict[str, Any], mundo: Mundo) -> E.Faccion | None:
	"""Facción que da una orden: la indicada o, por defecto, la del jugador."""
	return mundo.partida.facciones.get(str(orden.get("faccion") or mundo.partida.jugador))


def limitar(valor: float, minimo: float = 0.0, maximo: float = 1.0) -> float:
	"""Recorta un valor a un intervalo."""
	return max(minimo, min(maximo, valor))
