"""Planificación de obras para cubrir lo que la gente necesita.

Es la cuenta que hace un jugador ordenado antes de encargar obras: cuánto falta de cada cosa
por turno, qué edificio disponible la produce mejor con lo que hay y cuántos hacen falta. La
usan la IA de las facciones rivales, los gobernadores y el jugador automático de las pruebas,
siempre dando la misma orden ``construir`` que daría el jugador: no hay atajos ni información
que el jugador no tenga (todo sale de las consultas públicas de población e infraestructura).
"""

from __future__ import annotations

import math
from typing import Any, Callable

from . import estado as E
from .simulacion import Mundo

# Orden en que se atienden las necesidades: primero lo que mata, después lo que da bienestar.
ORDEN_NECESIDADES = ("alimento", "agua", "medicinas", "ropa", "bienes", "servicios")


def _tiene_fuente(asentamiento: E.Asentamiento, recurso: str) -> bool:
	"""¿Llega ese recurso al asentamiento? Hay existencias o se produjo o importó el turno pasado."""
	flujo = asentamiento.flujos.get(recurso, {})
	return asentamiento.inventario.get(recurso, 0.0) > 1.0 or flujo.get("producido", 0.0) > 0.0 or flujo.get("importado", 0.0) > 0.0


def _mejor_edificio(asentamiento: E.Asentamiento, fichas: list[dict[str, Any]], recurso: str, profundidad: int = 0) -> dict[str, Any] | None:
	"""Edificio encargable que más produce de un recurso por trabajador y que tiene de qué alimentarse.

	Si a todos los candidatos les falta alguna materia prima, devuelve el edificio que produciría
	esa materia (un nivel hacia atrás en la cadena): no sirve de nada levantar fábricas paradas.
	"""
	con_materia = []
	sin_materia: list[tuple[float, str, str]] = []
	for ficha in fichas:
		salida = float(ficha.get("salidas", {}).get(recurso, 0.0))
		if not ficha.get("puede") or salida <= 0 or ficha.get("obsoleto"):
			continue
		parado = asentamiento.edificios.get(ficha["id"])
		if parado is not None and parado.cantidad > 0 and parado.rendimiento < 0.3 and parado.causa.split(":")[0] in ("entradas", "yacimiento", "energia"):
			# Ya hay de estos y no rinden por falta de algo: construir más no arregla nada.
			if parado.causa.startswith("entradas:"):
				sin_materia.append((-salida, ficha["id"], parado.causa.split(":", 1)[1]))
			continue
		faltan = [entrada for entrada in ficha.get("entradas", {}) if not _tiene_fuente(asentamiento, entrada)]
		por_trabajador = salida / max(1.0, float(ficha.get("trabajadores", 1.0)))
		if faltan:
			sin_materia.append((-por_trabajador, ficha["id"], faltan[0]))
		else:
			con_materia.append((-por_trabajador, ficha["id"], ficha))
	if con_materia:
		if recurso == "energia":
			# Para la energía, antes la central que se puede pagar: sin luz no funciona la fábrica que haría el
			# material que pide la central mejor, y la obra se quedaría parada para siempre.
			pagables = [c for c in con_materia if all(_tiene_fuente(asentamiento, r) for r in c[2].get("coste", {}))]
			return min(pagables or con_materia)[2]
		return min(con_materia)[2]
	if sin_materia and profundidad < 2:
		return _mejor_edificio(asentamiento, fichas, min(sin_materia)[2], profundidad + 1)
	return None


def obras_para_necesidades(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, tope: int = 12,
		fichas: list[dict[str, Any]] | Callable[[], list[dict[str, Any]]] | None = None) -> list[dict[str, Any]]:
	"""Órdenes ``construir`` (con su cantidad y un campo ``motivo``) que cubrirían las carencias del asentamiento.

	No encarga nada de un recurso que ya tiene una obra en la cola, para no duplicar pedidos, y
	nunca más edificios de los que la gente sin empleo puede atender.
	"""
	from .sistemas import infraestructura, poblacion

	definiciones = mundo.contenido.de("edificios")
	necesidades = poblacion.necesidades(mundo, asentamiento)
	# Lo que ya está encargado cuenta como si existiera: no se pide dos veces lo mismo.
	en_cola: dict[str, float] = {}
	for obra in asentamiento.obras:
		for recurso, cantidad in definiciones.get(obra.edificio, {}).get("salidas", {}).items():
			en_cola[recurso] = en_cola.get(recurso, 0.0) + float(cantidad) * max(1, obra.cantidad)
		if definiciones.get(obra.edificio, {}).get("efectos", {}).get("vivienda"):
			en_cola["vivienda"] = 1.0
	habitantes = asentamiento.cohortes.total()
	libres = asentamiento.cohortes.adultos * max(0.0, asentamiento.desempleo)
	# La lista de edificios es lo más caro de calcular: se pide solo cuando de verdad falta algo. Quien llama
	# puede dar la lista hecha o una función que la dé.
	origen_fichas = fichas
	lista_fichas: list[list[dict[str, Any]]] = []

	def las_fichas() -> list[dict[str, Any]]:
		if not lista_fichas:
			if origen_fichas is None:
				lista_fichas.append(infraestructura.edificios_disponibles(mundo, asentamiento.id))
			elif callable(origen_fichas):
				lista_fichas.append(origen_fichas())
			else:
				lista_fichas.append(origen_fichas)
		return lista_fichas[0]

	ordenes: list[dict[str, Any]] = []

	def encargar(ficha: dict[str, Any], cantidad: int, motivo: str) -> None:
		nonlocal libres
		trabajadores = max(1.0, float(ficha.get("trabajadores", 1.0)))
		cantidad = max(1, min(cantidad, tope, int(libres // trabajadores) if libres >= trabajadores else 1))
		libres -= cantidad * trabajadores
		ordenes.append({"tipo": "construir", "faccion": faccion.id, "asentamiento": asentamiento.id, "edificio": ficha["id"], "cantidad": cantidad, "motivo": motivo})

	# Energía: sin ella nada de lo demás funciona.
	if asentamiento.energia_pedida > (asentamiento.energia_generada + en_cola.get("energia", 0.0)) * 0.95:
		ficha = _mejor_edificio(asentamiento, las_fichas(), "energia")
		if ficha is not None:
			falta = asentamiento.energia_pedida * 1.15 - asentamiento.energia_generada - en_cola.get("energia", 0.0)
			encargar(ficha, math.ceil(falta / max(1.0, float(ficha["salidas"].get("energia", 0.0)))) if ficha["salidas"].get("energia") else 2, "Falta energía.")
	for recurso in ORDEN_NECESIDADES:
		pedido = float(necesidades.get(recurso, 0.0))
		if pedido <= 0:
			continue
		flujo = asentamiento.flujos.get(recurso, {})
		llega = flujo.get("producido", 0.0) + flujo.get("importado", 0.0) - flujo.get("exportado", 0.0) + en_cola.get(recurso, 0.0)
		reserva = asentamiento.inventario.get(recurso, 0.0)
		falta = pedido * 1.1 - llega
		# Con almacén para muchos turnos no corre prisa; sin él, cualquier déficit es urgente.
		if falta <= pedido * 0.05 or (reserva > pedido * 30 and recurso not in asentamiento.carencias):
			continue
		ficha = _mejor_edificio(asentamiento, las_fichas(), recurso)
		if ficha is None:
			continue
		# Si lo elegido es un paso previo de la cadena (la materia prima que falta), se empieza con unos pocos.
		cuantos = math.ceil(falta / float(ficha["salidas"][recurso])) if ficha["salidas"].get(recurso) else 2
		encargar(ficha, cuantos, "La gente necesita más de lo que llega.")
	# Vivienda: el hacinamiento frena el crecimiento y dispara la mortalidad.
	if "vivienda" not in en_cola and habitantes > poblacion.capacidad_vivienda(mundo, asentamiento) * 0.95:
		casas = [(float(definiciones.get(f["id"], {}).get("efectos", {}).get("vivienda", 0.0)), f["id"], f) for f in las_fichas() if f.get("puede") and not f.get("obsoleto")]
		casas = [c for c in casas if c[0] > 0]
		if casas:
			falta = habitantes * 1.15 - poblacion.capacidad_vivienda(mundo, asentamiento)
			# La casa a la medida: la más pequeña que con unas pocas unidades cubre lo que falta. Una aldea no
			# encarga una ecumenópolis; una metrópoli no se llena de chozas.
			bastan = [c for c in casas if c[0] * tope >= falta]
			if asentamiento.soporte_vital < 1.0:
				con_soporte = [c for c in (bastan or casas) if definiciones.get(c[1], {}).get("efectos", {}).get("capacidad_soporte")]
				bastan = con_soporte or bastan
			capacidad, _id, ficha = min(bastan) if bastan else max(casas)
			ordenes.append({"tipo": "construir", "faccion": faccion.id, "asentamiento": asentamiento.id, "edificio": ficha["id"],
				"cantidad": max(1, min(tope, math.ceil(falta / capacidad))), "motivo": "Falta vivienda."})
	return ordenes
