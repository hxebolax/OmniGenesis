"""Megaestructuras: proyectos colosales por fases.

Cada megaestructura (``megaestructuras.json``) se construye en varias fases. Cada fase tiene
su coste, su plazo, el personal que ocupa y su riesgo. Los materiales salen, turno a turno,
del inventario de un asentamiento concreto (``Megaproyecto.origen_recursos``), que a su vez
los recibe por sus rutas: si faltan, la obra se para y se dice qué falta.

Una vez terminada exige **mantenimiento**. Sin él se deteriora, rinde menos y acaba fuera de
servicio. Sus efectos (campo ``efectos``, con las claves de modificador comunes) los suma el
sistema de modificadores llamando a ``efectos_de``. Con ``efectos_parciales`` cada fase
terminada ya rinde su parte (un enjambre de Dyson a medio hacer da energía).

El campo ``especulativa`` distingue lo físicamente plausible de lo que depende de física
desconocida; se enseña siempre, y lo especulativo solo se puede construir en el modo de
física de ciencia ficción.

Ámbito (``ambito``): ``cuerpo`` (hace falta un asentamiento propio en ese cuerpo),
``sistema`` (un asentamiento propio en el sistema), ``galaxia`` y ``universo`` (cualquier
asentamiento propio aporta; el lugar es la galaxia o el propio universo).
"""

from __future__ import annotations

from typing import Any

from .. import comun
from .. import espacio_comun as EC
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	return float(mundo.ajuste("megaestructuras", clave, de_serie))


def _lugar_para(mundo: Mundo, ficha: dict[str, Any], asentamiento: E.Asentamiento) -> str:
	"""Lugar del universo donde se levanta una megaestructura aportada por un asentamiento."""
	ambito = ficha.get("ambito", "sistema")
	if ambito == "cuerpo":
		return asentamiento.cuerpo
	if ambito == "sistema":
		return EC.id_sistema(asentamiento.cuerpo)
	if ambito == "galaxia":
		return EC.id_galaxia(asentamiento.cuerpo)
	return "universo"


def requisitos(mundo: Mundo, faccion: E.Faccion, tipo: str) -> list[dict[str, Any]]:
	"""Lo que le falta a una facción para poder empezar una megaestructura (vacío si puede)."""
	ficha = mundo.contenido.de("megaestructuras").get(tipo)
	if ficha is None:
		return [EC.nota("No existe esa megaestructura.")]
	faltas: list[dict[str, Any]] = []
	if not mundo.era_alcanzada(faccion, ficha["era_minima"]):
		faltas.append(EC.nota("Hay que alcanzar la era {era}.", era=mundo.contenido.de("eras").get(ficha["era_minima"], {}).get("nombre", ficha["era_minima"])))
	tecs = EC.tecs_que_faltan(mundo, faccion, ficha.get("requiere_tec", []))
	if tecs:
		faltas.append(EC.nota("Falta la tecnología en producción: {tecs}.", tecs=", ".join(tecs)))
	if ficha.get("especulativa") and mundo.partida.config.modo_fisica != "ficcion":
		faltas.append(EC.nota("Es una obra especulativa: solo se puede construir en el modo de física de ciencia ficción."))
	return faltas


def megaproyectos_disponibles(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Catálogo de megaestructuras con lo que falta para cada una."""
	lista = []
	for ficha in mundo.contenido.ordenados("megaestructuras", "id"):
		faltas = requisitos(mundo, faccion, ficha["id"])
		coste: dict[str, float] = {}
		for fase in ficha["fases"]:
			for recurso, cantidad in fase.get("coste", {}).items():
				coste[recurso] = coste.get(recurso, 0.0) + cantidad
		lista.append({"id": ficha["id"], "nombre": ficha["nombre"], "descripcion": ficha.get("descripcion", ""), "disponible": not faltas, "faltas": faltas,
			"especulativa": bool(ficha.get("especulativa")), "ambito": ficha.get("ambito", "sistema"), "fases": len(ficha["fases"]),
			"turnos": sum(int(f.get("turnos", 1)) for f in ficha["fases"]), "coste_total": coste, "mantenimiento": ficha.get("mantenimiento", {}),
			"efectos": {k: v for k, v in ficha.get("efectos", {}).items() if k != "efectos_parciales"}, "riesgo": ficha.get("riesgo", 0.0),
			"era_minima": ficha["era_minima"]})
	lista.sort(key=lambda m: (mundo.orden_era(m["era_minima"]), m["id"]))
	return lista


def estado_megaproyecto(mundo: Mundo, proyecto_id: str) -> dict[str, Any]:
	"""Situación de una obra: fase, avance, qué la para y qué pide la fase actual."""
	proyecto = mundo.partida.megaproyectos[proyecto_id]
	ficha = mundo.contenido.de("megaestructuras").get(proyecto.tipo, {})
	fases = ficha.get("fases", [])
	actual = fases[proyecto.fase] if proyecto.fase < len(fases) else {}
	origen = mundo.partida.asentamientos.get(proyecto.origen_recursos)
	return {"id": proyecto.id, "nombre": proyecto.nombre, "tipo": proyecto.tipo, "lugar": proyecto.lugar, "terminado": proyecto.terminado, "fase": proyecto.fase,
		"fases": len(fases), "nombre_fase": actual.get("nombre", ""), "progreso": proyecto.progreso, "parado_por": proyecto.parado_por, "condicion": proyecto.condicion,
		"incidentes": proyecto.incidentes, "coste_fase": actual.get("coste", {}), "personal": actual.get("personal", 0), "pagado": dict(proyecto.pagado),
		"origen": origen.nombre if origen else "", "especulativa": bool(ficha.get("especulativa")), "rendimiento": rendimiento(mundo, proyecto),
		"mantenimiento": ficha.get("mantenimiento", {})}


def rendimiento(mundo: Mundo, proyecto: E.Megaproyecto) -> float:
	"""Parte de sus efectos (0..1) que una megaestructura da ahora mismo."""
	ficha = mundo.contenido.de("megaestructuras").get(proyecto.tipo)
	if ficha is None:
		return 0.0
	if proyecto.condicion < _aj(mundo, "condicion_minima_servicio", 0.2):
		return 0.0
	if proyecto.terminado:
		return proyecto.condicion
	if ficha.get("efectos", {}).get("efectos_parciales"):
		return proyecto.fase / max(1, len(ficha["fases"])) * proyecto.condicion
	return 0.0


def efectos_de(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Modificadores que dan las megaestructuras de una facción. Lo suma el sistema de modificadores."""
	suma: dict[str, float] = {}
	for proyecto in mundo.partida.megaproyectos.values():
		if proyecto.faccion != faccion.id:
			continue
		parte = rendimiento(mundo, proyecto)
		if parte <= 0:
			continue
		for clave, valor in mundo.contenido.de("megaestructuras")[proyecto.tipo].get("efectos", {}).items():
			if clave != "efectos_parciales":
				suma[clave] = suma.get(clave, 0.0) + float(valor) * parte
	return suma


def efectos_parciales_de(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Solo la parte que dan las obras **sin terminar** con efectos parciales.

	El sistema de modificadores ya suma las megaestructuras terminadas; esta función le da lo
	que falta (las fases ya hechas de un enjambre de Dyson, por ejemplo) sin contar nada dos veces.
	"""
	suma: dict[str, float] = {}
	for proyecto in mundo.partida.megaproyectos.values():
		if proyecto.faccion != faccion.id or proyecto.terminado:
			continue
		parte = rendimiento(mundo, proyecto)
		if parte <= 0:
			continue
		for clave, valor in mundo.contenido.de("megaestructuras")[proyecto.tipo].get("efectos", {}).items():
			if clave != "efectos_parciales":
				suma[clave] = suma.get(clave, 0.0) + float(valor) * parte
	return suma


# --- Órdenes ------------------------------------------------------------------------------

def _orden_iniciar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``iniciar_megaproyecto``: megaestructura (id), asentamiento (el que aporta materiales y personal), nombre."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	tipo = str(orden.get("megaestructura", ""))
	asentamiento = p.asentamientos.get(str(orden.get("asentamiento")))
	if faccion is None or asentamiento is None or asentamiento.faccion != faccion.id or asentamiento.abandonado:
		return mal("Ese asentamiento no es tuyo.")
	faltas = requisitos(mundo, faccion, tipo)
	if faltas:
		resultado = mal(faltas[0]["texto"], **faltas[0]["huecos"])
		resultado.datos = {"faltas": faltas}
		return resultado
	ficha = mundo.contenido.de("megaestructuras")[tipo]
	lugar = _lugar_para(mundo, ficha, asentamiento)
	if any(m.tipo == tipo and m.lugar == lugar and m.faccion == faccion.id for m in p.megaproyectos.values()):
		return mal("Ya tienes una obra de {nombre} en ese lugar.", nombre=ficha["nombre"])
	if ficha.get("ambito") == "galaxia" and len({EC.id_sistema(a.cuerpo) for a in p.asentamientos_de(faccion.id)}) < 3 and not any(d.faccion == faccion.id for d in p.dominios.values()):
		return mal("Una obra de escala galáctica necesita presencia en al menos tres sistemas.")
	proyecto = E.Megaproyecto(id=p.nuevo_id("meg"), tipo=tipo, nombre=str(orden.get("nombre") or ficha["nombre"]), faccion=faccion.id, lugar=lugar, origen_recursos=asentamiento.id)
	p.megaproyectos[proyecto.id] = proyecto
	mundo.contar("megaestructura", "{faccion} comienza las obras de {nombre}.", faccion.id, asentamiento.id, E.IMPORTANTE, "megaestructura", "megaestructura", faccion=faccion.nombre, nombre=proyecto.nombre)
	resultado = bien("Comienzan las obras de {nombre}: {fases} fases y unos {turnos} turnos si no faltan materiales.", nombre=proyecto.nombre, fases=len(ficha["fases"]), turnos=sum(int(f.get("turnos", 1)) for f in ficha["fases"]))
	resultado.datos = {"megaproyecto": proyecto.id}
	return resultado


def _propio(mundo: Mundo, orden: dict[str, Any]) -> tuple[E.Faccion | None, E.Megaproyecto | None]:
	faccion = comun.dueno(orden, mundo)
	proyecto = mundo.partida.megaproyectos.get(str(orden.get("megaproyecto")))
	if faccion is None or proyecto is None or proyecto.faccion != faccion.id:
		return faccion, None
	return faccion, proyecto


def _orden_pausar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``pausar_megaproyecto``: megaproyecto. Deja de gastar; lo construido se conserva."""
	_faccion, proyecto = _propio(mundo, orden)
	if proyecto is None or proyecto.terminado:
		return mal("Esa obra no está en construcción.")
	proyecto.parado_por = "pausa"
	return bien("Obras de {nombre} en pausa.", nombre=proyecto.nombre)


def _orden_reanudar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``reanudar_megaproyecto``: megaproyecto, asentamiento (opcional, para cambiar quién aporta)."""
	faccion, proyecto = _propio(mundo, orden)
	if proyecto is None or faccion is None:
		return mal("Esa obra no es tuya.")
	nuevo = mundo.partida.asentamientos.get(str(orden.get("asentamiento", "")))
	if nuevo is not None:
		if nuevo.faccion != faccion.id or nuevo.abandonado:
			return mal("Ese asentamiento no es tuyo.")
		proyecto.origen_recursos = nuevo.id
	proyecto.parado_por = ""
	return bien("Se reanudan las obras de {nombre}.", nombre=proyecto.nombre)


def _orden_desmantelar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``desmantelar_megaestructura``: megaproyecto. Recupera parte de los materiales en el asentamiento de origen."""
	faccion, proyecto = _propio(mundo, orden)
	if proyecto is None or faccion is None:
		return mal("Esa obra no es tuya.")
	origen = mundo.partida.asentamientos.get(proyecto.origen_recursos)
	if origen is None or origen.abandonado or origen.faccion != faccion.id:
		origen = comun.capital_de(mundo, faccion)
	fraccion = _aj(mundo, "recuperacion_desmantelar", 0.3) * proyecto.condicion
	recuperado = 0.0
	if origen is not None:
		for recurso in sorted(proyecto.pagado):
			comun.meter(origen.inventario, recurso, proyecto.pagado[recurso] * fraccion)
			recuperado += proyecto.pagado[recurso] * fraccion
	del mundo.partida.megaproyectos[proyecto.id]
	mundo.contar("megaestructura", "{faccion} desmantela {nombre}.", faccion.id, proyecto.lugar, E.IMPORTANTE, "megaestructura", "aviso_normal", faccion=faccion.nombre, nombre=proyecto.nombre)
	return bien("{nombre} desmantelada. Se recuperan {cantidad} unidades de materiales.", nombre=proyecto.nombre, cantidad=round(recuperado))


# --- Turno ----------------------------------------------------------------------------------

def turno(mundo: Mundo) -> None:
	"""Avanza las obras y mantiene lo terminado."""
	p = mundo.partida
	for proyecto_id in sorted(p.megaproyectos, key=lambda i: int(i[3:])):
		proyecto = p.megaproyectos[proyecto_id]
		faccion = p.facciones.get(proyecto.faccion)
		ficha = mundo.contenido.de("megaestructuras").get(proyecto.tipo)
		if faccion is None or ficha is None or not faccion.viva:
			continue
		origen = p.asentamientos.get(proyecto.origen_recursos)
		if origen is None or origen.abandonado or origen.faccion != faccion.id:
			origen = comun.capital_de(mundo, faccion)
			proyecto.origen_recursos = origen.id if origen else ""
		if proyecto.terminado:
			_mantener(mundo, faccion, proyecto, ficha, origen)
		elif proyecto.parado_por != "pausa":
			_construir(mundo, faccion, proyecto, ficha, origen)


def _construir(mundo: Mundo, faccion: E.Faccion, proyecto: E.Megaproyecto, ficha: dict[str, Any], origen: E.Asentamiento | None) -> None:
	"""Un turno de obra: paga la parte del coste que toca y avanza lo que se haya podido pagar."""
	fase = ficha["fases"][proyecto.fase]
	if origen is None:
		proyecto.parado_por = "sin asentamiento"
		return
	personal = float(fase.get("personal", 0.0))
	mano = 1.0 if personal <= 0 else min(1.0, origen.cohortes.adultos * 0.2 / personal)
	ritmo = mundo.factor(faccion, "construccion") / max(1, int(fase.get("turnos", 1)))
	avance = min(1.0 - proyecto.progreso, ritmo * mano)
	coste = fase.get("coste", {})
	pagable = comun.fraccion_pagable(origen.inventario, {r: c * avance for r, c in coste.items()}) if coste and avance > 0 else 1.0
	hecho = avance * pagable
	if hecho <= 1e-9:
		if mano <= 0:
			proyecto.parado_por = "personal"
		else:
			proyecto.parado_por = EC.texto_faltas(mundo, comun.falta_para(origen.inventario, {r: c * max(avance, 0.01) for r, c in coste.items()}))
		if faccion.es_jugador and EC.aviso_espaciado(mundo, f"mega_parada:{proyecto.id}", 6):
			mundo.avisar("megaestructura", "Las obras de {nombre} están paradas en {lugar}: falta {faltas}.", E.IMPORTANTE, origen.id, "aviso_importante", nombre=proyecto.nombre, lugar=origen.nombre, faltas=proyecto.parado_por)
		return
	proyecto.parado_por = ""
	for recurso, cantidad in coste.items():
		pagado = comun.sacar(origen.inventario, recurso, cantidad * hecho)
		comun.apuntar_flujo(origen, recurso, "consumido", pagado)
		proyecto.pagado[recurso] = proyecto.pagado.get(recurso, 0.0) + pagado
	proyecto.progreso += hecho
	# Incidentes: el riesgo de la fase se reparte entre sus turnos.
	riesgo = float(fase.get("riesgo", ficha.get("riesgo", 0.0))) * _aj(mundo, "factor_riesgo", 1.0) / max(1, int(fase.get("turnos", 1)))
	if mundo.azar.probabilidad(riesgo):
		perdido = min(proyecto.progreso, mundo.azar.uniforme(0.1, 0.3))
		proyecto.progreso -= perdido
		proyecto.incidentes += 1
		for recurso in coste:
			proyecto.pagado[recurso] = max(0.0, proyecto.pagado.get(recurso, 0.0) - coste[recurso] * perdido)
		mundo.contar("megaestructura", "Incidente en las obras de {nombre}: se pierde parte del trabajo de la fase {fase}.", faccion.id, origen.id, E.IMPORTANTE, "megaestructura", "aviso_importante", nombre=proyecto.nombre, fase=fase.get("nombre", proyecto.fase + 1))
		return
	if proyecto.progreso >= 1.0 - 1e-9:
		proyecto.progreso = 0.0
		proyecto.fase += 1
		if proyecto.fase >= len(ficha["fases"]):
			proyecto.terminado = True
			faccion.banderas[f"megaestructura:{proyecto.tipo}"] = True
			mundo.contar("megaestructura", "{faccion} termina {nombre}. A partir de ahora exige mantenimiento.", faccion.id, origen.id, E.CRITICO, "megaestructura", "megaestructura", faccion=faccion.nombre, nombre=proyecto.nombre)
		else:
			mundo.contar("megaestructura", "{nombre}: terminada la fase {fase}. Quedan {quedan}.", faccion.id, origen.id, E.IMPORTANTE, "megaestructura", "construccion_terminada", nombre=proyecto.nombre, fase=fase.get("nombre", proyecto.fase), quedan=len(ficha["fases"]) - proyecto.fase)


def _mantener(mundo: Mundo, faccion: E.Faccion, proyecto: E.Megaproyecto, ficha: dict[str, Any], origen: E.Asentamiento | None) -> None:
	"""Mantenimiento de una megaestructura terminada: sin él, se deteriora."""
	coste = {r: c * mundo.factor(faccion, "mantenimiento") for r, c in ficha.get("mantenimiento", {}).items()}
	minimo = _aj(mundo, "condicion_minima_servicio", 0.2)
	antes = proyecto.condicion
	if origen is not None and comun.pagar(origen.inventario, coste):
		for recurso, cantidad in coste.items():
			comun.apuntar_flujo(origen, recurso, "consumido", cantidad)
		proyecto.condicion = min(1.0, proyecto.condicion + _aj(mundo, "recuperacion_condicion", 0.01))
		proyecto.parado_por = ""
		return
	proyecto.condicion = max(0.0, proyecto.condicion - _aj(mundo, "deterioro_sin_mantenimiento", 0.02))
	proyecto.parado_por = EC.texto_faltas(mundo, comun.falta_para(origen.inventario, coste)) if origen is not None else "sin asentamiento"
	if antes >= minimo > proyecto.condicion:
		mundo.contar("megaestructura", "{nombre} queda fuera de servicio por falta de mantenimiento.", faccion.id, proyecto.origen_recursos, E.CRITICO, "megaestructura", "aviso_critico", nombre=proyecto.nombre)
	elif faccion.es_jugador and EC.aviso_espaciado(mundo, f"mega_mant:{proyecto.id}", 8):
		mundo.avisar("megaestructura", "{nombre} no recibe mantenimiento y se deteriora: está al {condicion} por ciento. Falta {faltas}.", E.IMPORTANTE, proyecto.origen_recursos, "aviso_importante",
			nombre=proyecto.nombre, condicion=round(proyecto.condicion * 100), faltas=proyecto.parado_por)


def sugerencias_ia(mundo: Mundo, faccion: E.Faccion) -> list[tuple[float, dict[str, Any], str]]:
	"""Propuestas para la IA: empezar una megaestructura si puede pagar su primera fase y no tiene otra en obras."""
	p = mundo.partida
	if any(m.faccion == faccion.id and not m.terminado for m in p.megaproyectos.values()):
		return []
	capital = comun.capital_de(mundo, faccion)
	if capital is None:
		return []
	for ficha in megaproyectos_disponibles(mundo, faccion):
		if not ficha["disponible"]:
			continue
		definicion = mundo.contenido.de("megaestructuras")[ficha["id"]]
		lugar = _lugar_para(mundo, definicion, capital)
		if any(m.tipo == ficha["id"] and m.lugar == lugar and m.faccion == faccion.id for m in p.megaproyectos.values()):
			continue
		if comun.puede_pagar(capital.inventario, definicion["fases"][0].get("coste", {}), 1.5):
			return [(0.3, {"tipo": "iniciar_megaproyecto", "faccion": faccion.id, "megaestructura": ficha["id"], "asentamiento": capital.id}, "Hay recursos para un gran proyecto.")]
	return []


ORDENES = {
	"iniciar_megaproyecto": _orden_iniciar,
	"pausar_megaproyecto": _orden_pausar,
	"reanudar_megaproyecto": _orden_reanudar,
	"desmantelar_megaestructura": _orden_desmantelar,
}
