"""Crisis y resiliencia.

Ninguna crisis cae del cielo sin avisar. Cada una se declara en ``crisis.json`` y pasa por:

1. **Gestación**: se dan sus ``condiciones`` (``condiciones.py``) y sale su ``probabilidad``.
2. **Aviso**: durante ``avisos`` turnos llegan señales cada vez más serias (``senal``).
   En ese tiempo se puede **preparar** (orden ``preparar_crisis``), lo que reduce el daño.
3. **Crisis activa**: dura ``duracion`` turnos. Cada turno aplica su ``impacto`` (operaciones de
   ``eventos.aplicar_efectos``) y sus ``efectos`` cuentan como modificadores negativos.
   Se elige una **respuesta** (orden ``responder_crisis``): cada una tiene coste, requisitos y
   una ``mitigacion`` distinta, y puede acortar la crisis.
4. **Recuperación**: al terminar se aplica ``recuperacion`` y la crisis no puede repetirse
   durante un tiempo.

Formato de una crisis (las claves que no están en el esquema general son propias de este módulo)::

	{"id": "sequia", "nombre": "Sequía", "descripcion": "...", "era_minima": "primitiva", "era_maxima": "contemporanea",
	 "ambito": "asentamiento" | "faccion" | "mundo", "condiciones": [...], "probabilidad": 0.03,
	 "avisos": 2, "duracion": 4, "senal": "Las lluvias se retrasan en {lugar}.",
	 "efectos": {"produccion_agricultura": -0.3},
	 "inicio": [operaciones], "impacto": [operaciones por turno], "recuperacion": [operaciones],
	 "preparacion": {"recurso": cantidad}, "preparacion_tesoro": 10,
	 "respuestas": [{"id": "racionar", "nombre": "Racionar", "descripcion": "...", "coste": {"alimento": 20},
	                 "coste_tesoro": 0, "requiere_tec": [], "mitigacion": 0.4, "duracion_factor": 1.0,
	                 "efectos": [operaciones al elegirla], "ia_peso": 1.0}],
	 "fin_de_era": false}

El daño real de cada turno es ``gravedad * (1 - 0,6 * preparacion) * (1 - mitigacion)``.
Las crisis de ámbito ``mundo`` alcanzan a todas las facciones a la vez. Con la opción de partida
``crisis = "ninguna"`` no se gesta ninguna al azar; los escenarios pueden llamar a ``desencadenar``.
"""

from __future__ import annotations

from typing import Any

from .. import comun, condiciones
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import eventos

FASES = ("social",)

FRECUENCIAS = {"ninguna": 0.0, "pocas": 0.5, "normal": 1.0, "muchas": 1.8}


def _defs(mundo: Mundo) -> dict[str, dict[str, Any]]:
	return mundo.contenido.de("crisis")


def _lugar(mundo: Mundo, crisis: E.CrisisActiva) -> E.Asentamiento | None:
	"""Asentamiento afectado; si ya no existe o cambió de manos, la capital."""
	p = mundo.partida
	asentamiento = p.asentamientos.get(crisis.lugar)
	if asentamiento and asentamiento.faccion == crisis.faccion and not asentamiento.abandonado:
		return asentamiento
	faccion = p.facciones.get(crisis.faccion)
	return comun.capital_de(mundo, faccion) if faccion else None


def _huecos(mundo: Mundo, crisis: E.CrisisActiva) -> dict[str, Any]:
	faccion = mundo.partida.facciones.get(crisis.faccion)
	lugar = _lugar(mundo, crisis)
	nombre = faccion.nombre if faccion else ""
	return {"lugar": lugar.nombre if lugar else nombre, "pueblo": nombre, "crisis": _defs(mundo).get(crisis.tipo, {}).get("nombre", crisis.tipo), "turnos": crisis.turnos_aviso}


def _respuesta(definicion: dict[str, Any], identificador: str) -> dict[str, Any] | None:
	for respuesta in definicion.get("respuestas", []):
		if respuesta.get("id") == identificador:
			return respuesta
	return None


def escala_de(mundo: Mundo, crisis: E.CrisisActiva) -> float:
	"""Cuánto daño hace la crisis ahora, contando preparación y respuesta."""
	definicion = _defs(mundo).get(crisis.tipo, {})
	respuesta = _respuesta(definicion, crisis.respuesta)
	mitigacion = comun.limitar(float(respuesta.get("mitigacion", 0.0))) if respuesta else 0.0
	return max(0.0, crisis.gravedad * (1.0 - 0.6 * comun.limitar(crisis.preparacion)) * (1.0 - mitigacion))


def _en_curso(mundo: Mundo, faccion: str, tipo: str) -> bool:
	return any(c.tipo == tipo and c.faccion == faccion and not c.resuelta for c in mundo.partida.crisis.values())


def desencadenar(mundo: Mundo, tipo: str, faccion: E.Faccion, lugar: str = "", avisos: int | None = None, gravedad: float | None = None) -> E.CrisisActiva | None:
	"""Pone en marcha una crisis para una facción, con sus turnos de aviso. Devuelve ``None`` si no procede."""
	p = mundo.partida
	definicion = _defs(mundo).get(tipo)
	if definicion is None or not faccion.viva or _en_curso(mundo, faccion.id, tipo):
		return None
	propios = p.asentamientos_de(faccion.id)
	if not propios:
		return None
	if not lugar:
		if definicion.get("ambito") == "asentamiento":
			candidatos = propios
			toca_soporte = any(op.get("atributo") == "soporte_vital" for clave in ("inicio", "impacto") for op in definicion.get(clave, []))
			if toca_soporte:
				# Un fallo del soporte vital solo puede ocurrir donde lo hay: en un mundo habitable no hay nada que falle.
				# (Antes podía caer en la capital natal, que pasaba a «necesitar» soporte y perdía casi toda su población.)
				candidatos = [a for a in propios if a.soporte_vital < 1.0]
				if not candidatos:
					return None
			lugar = mundo.azar.elegir_ponderado(candidatos, [a.cohortes.total() + 1.0 for a in candidatos]).id
		else:
			capital = comun.capital_de(mundo, faccion)
			lugar = capital.id if capital else propios[0].id
	crisis = E.CrisisActiva(id=p.nuevo_id("cri"), tipo=tipo, faccion=faccion.id, lugar=lugar, inicio_turno=p.turno)
	crisis.turnos_aviso = max(1, int(definicion.get("avisos", 2)) if avisos is None else int(avisos))
	crisis.gravedad = float(gravedad) if gravedad is not None else round(mundo.azar.uniforme(0.6, 1.4), 3)
	p.crisis[crisis.id] = crisis
	huecos = _huecos(mundo, crisis)
	texto = definicion.get("senal") or "Hay señales de que se acerca una crisis en {lugar}: {crisis}."
	mundo.hecho("crisis_aviso", texto, faccion.id, lugar, E.NORMAL, **huecos)
	if faccion.es_jugador:
		mundo.avisar("crisis", texto, E.IMPORTANTE, lugar, "aviso_importante", "", **huecos)
	return crisis


def fragilidad(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Cuánto se expone una civilización a sus propias crisis, de 0 (bien llevada) a 1 (al borde).

	Sale de causas del mundo, no de un dado: inestabilidad, gente sin lo básico, malestar, mala
	salud y deudas. Multiplica la probabilidad de las crisis propias (``factor_fragilidad``): una
	civilización ordenada sufre pocas y una descuidada, muchas. Las catástrofes del mundo entero
	(un asteroide, un estallido gamma) no dependen de esto.
	"""
	propios = mundo.partida.asentamientos_de(faccion.id)
	if not propios:
		return 0.0
	gente = sum(a.cohortes.total() for a in propios) or 1.0
	sin_basico = sum(a.cohortes.total() for a in propios if any(r in a.carencias for r in ("alimento", "agua", "energia"))) / gente
	malestar = sum((1.0 - a.bienestar) * a.cohortes.total() for a in propios) / gente
	enfermedad = sum((1.0 - a.salud) * a.cohortes.total() for a in propios) / gente
	deuda = 1.0 if faccion.deuda > max(0.0, faccion.tesoro) else 0.0
	partes = (1.0 - faccion.estabilidad, sin_basico, malestar, enfermedad, deuda)
	return comun.limitar(0.6 * max(partes) + 0.4 * sum(partes) / len(partes))


def factor_fragilidad(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Multiplicador de la probabilidad de las crisis propias según lo bien llevada que esté la civilización."""
	minimo = float(mundo.ajuste("crisis", "factor_bien_llevada", 0.35))
	maximo = float(mundo.ajuste("crisis", "factor_mal_llevada", 1.6))
	return minimo + (maximo - minimo) * fragilidad(mundo, faccion)


def _gestar(mundo: Mundo) -> None:
	"""Mira qué crisis pueden empezar a anunciarse este turno."""
	p = mundo.partida
	frecuencia = FRECUENCIAS.get(p.config.crisis, 1.0) * float(mundo.ajuste("crisis", "frecuencia", 1.0))
	if frecuencia <= 0.0:
		return
	enfriamiento = int(mundo.ajuste("crisis", "enfriamiento", 15))
	maximo = int(mundo.ajuste("crisis", "maximo_simultaneas", 2))
	respiro_base = float(mundo.ajuste("crisis", "respiro_entre_crisis", 40))
	factores: dict[str, float] = {}
	respiros: dict[str, int] = {}

	def respiro_de(faccion: E.Faccion) -> int:
		"""Turnos de calma tras una crisis propia: muchos si la civilización va bien, pocos si va mal."""
		if faccion.id not in respiros:
			respiros[faccion.id] = int(respiro_base * (1.4 - 1.1 * fragilidad(mundo, faccion)))
		return respiros[faccion.id]

	vivas = [p.facciones[i] for i in sorted(p.facciones) if p.facciones[i].viva and p.asentamientos_de(i)]
	for definicion in mundo.contenido.ordenados("crisis", "id"):
		probabilidad = float(definicion.get("probabilidad", 0.0)) * frecuencia
		if probabilidad <= 0.0:
			continue
		if definicion.get("fin_de_era") and p.config.crisis == "pocas":
			continue
		candidatas = []
		for faccion in vivas:
			orden = mundo.orden_era(faccion.era)
			if orden < mundo.orden_era(definicion["era_minima"]) or ("era_maxima" in definicion and orden > mundo.orden_era(definicion["era_maxima"])):
				continue
			if _en_curso(mundo, faccion.id, definicion["id"]):
				continue
			if p.turno - int(faccion.banderas.get("crisis_pasadas", {}).get(definicion["id"], -999)) < enfriamiento:
				continue
			if sum(1 for c in p.crisis.values() if c.faccion == faccion.id and not c.resuelta) >= maximo:
				continue
			if definicion.get("ambito") != "mundo" and float(definicion.get("probabilidad", 0.0)) < 1.0 and p.turno - int(faccion.banderas.get("crisis_ultima", -999)) < respiro_de(faccion):
				# Tras una crisis propia hay un respiro: no se encadenan una detrás de otra por puro azar.
				continue
			if condiciones.cumple(mundo, faccion, definicion.get("condiciones", [])):
				candidatas.append(faccion)
		if not candidatas:
			continue
		if definicion.get("ambito") == "mundo":
			# Una sola tirada: una crisis del mundo entero empieza a la vez para todos.
			if mundo.azar.probabilidad(probabilidad):
				gravedad = round(mundo.azar.uniforme(0.7, 1.3), 3)
				for faccion in candidatas:
					desencadenar(mundo, definicion["id"], faccion, gravedad=gravedad)
		else:
			for faccion in candidatas:
				if faccion.id not in factores:
					factores[faccion.id] = factor_fragilidad(mundo, faccion)
				if probabilidad < 1.0 and p.turno - int(faccion.banderas.get("crisis_ultima", -999)) < respiro_de(faccion):
					continue
				if mundo.azar.probabilidad(probabilidad if probabilidad >= 1.0 else probabilidad * factores[faccion.id]) and desencadenar(mundo, definicion["id"], faccion) is not None:
					faccion.banderas["crisis_ultima"] = p.turno


def _respuestas_posibles(mundo: Mundo, faccion: E.Faccion, crisis: E.CrisisActiva) -> list[tuple[dict[str, Any], list[tuple[str, dict[str, Any]]]]]:
	"""Cada respuesta con lo que falta para poder elegirla."""
	definicion = _defs(mundo).get(crisis.tipo, {})
	lugar = _lugar(mundo, crisis)
	resultado = []
	for respuesta in definicion.get("respuestas", []):
		motivos: list[tuple[str, dict[str, Any]]] = []
		for tec in respuesta.get("requiere_tec", []):
			if not mundo.tiene_tec(faccion, tec):
				motivos.append(("Requiere la tecnología {tec} en uso.", {"tec": mundo.contenido.de("tecnologias").get(tec, {}).get("nombre", tec)}))
		faltas = comun.falta_para(lugar.inventario if lugar else {}, respuesta.get("coste", {}))
		if faltas:
			recursos = mundo.contenido.de("recursos")
			motivos.append(("Faltan en {lugar}: {faltas}.", {"lugar": lugar.nombre if lugar else "", "faltas": ", ".join(f"{recursos.get(r, {}).get('nombre', r)} {round(c, 1)}" for r, c in sorted(faltas.items()))}))
		coste_tesoro = float(respuesta.get("coste_tesoro", 0.0))
		if coste_tesoro > faccion.tesoro:
			motivos.append(("Cuesta {coste} y el tesoro tiene {tesoro}.", {"coste": round(coste_tesoro, 1), "tesoro": round(faccion.tesoro, 1)}))
		resultado.append((respuesta, motivos))
	return resultado


def responder(mundo: Mundo, faccion: E.Faccion, id_crisis: str, id_respuesta: str) -> Resultado:
	"""Elige la respuesta a una crisis, pagando su coste. Solo se puede responder una vez."""
	p = mundo.partida
	crisis = p.crisis.get(id_crisis)
	if crisis is None or crisis.faccion != faccion.id or crisis.resuelta:
		return mal("Esa crisis ya no está en curso.")
	if crisis.respuesta:
		return mal("Ya se eligió una respuesta para esta crisis.")
	definicion = _defs(mundo).get(crisis.tipo, {})
	for respuesta, motivos in _respuestas_posibles(mundo, faccion, crisis):
		if respuesta.get("id") != id_respuesta:
			continue
		if motivos:
			return mal(motivos[0][0], **motivos[0][1])
		lugar = _lugar(mundo, crisis)
		if lugar is not None:
			comun.pagar(lugar.inventario, respuesta.get("coste", {}))
			for recurso, cantidad in respuesta.get("coste", {}).items():
				comun.apuntar_flujo(lugar, recurso, "consumido", cantidad)
		faccion.tesoro -= float(respuesta.get("coste_tesoro", 0.0))
		crisis.respuesta = id_respuesta
		eventos.aplicar_efectos(mundo, faccion, lugar, respuesta.get("efectos", []))
		if crisis.activa:
			crisis.turnos_restantes = max(1, round(crisis.turnos_restantes * float(respuesta.get("duracion_factor", 1.0))))
		for decision in [d for d, datos in p.decisiones_pendientes.items() if datos.get("tipo") == "crisis" and datos.get("crisis") == id_crisis]:
			del p.decisiones_pendientes[decision]
		mundo.hecho("crisis_respuesta", "{pueblo} responde a la crisis ({crisis}): {respuesta}.", faccion.id, crisis.lugar, E.NORMAL, pueblo=faccion.nombre, crisis=definicion.get("nombre", ""), respuesta=respuesta.get("nombre", id_respuesta))
		return bien("Respuesta a {crisis}: {respuesta}.", crisis=definicion.get("nombre", ""), respuesta=respuesta.get("nombre", id_respuesta))
	return mal("Esa respuesta no existe para esta crisis.")


def _coste_preparar(mundo: Mundo, definicion: dict[str, Any]) -> tuple[dict[str, float], float]:
	"""Materiales y dinero de un paso de preparación."""
	return dict(definicion.get("preparacion", {})), float(definicion.get("preparacion_tesoro", mundo.ajuste("crisis", "preparacion_tesoro", 10.0)))


def preparar(mundo: Mundo, faccion: E.Faccion, id_crisis: str) -> Resultado:
	"""Un paso de preparación (hasta tres): acopio, refuerzos, planes. Reduce el daño que vendrá."""
	crisis = mundo.partida.crisis.get(id_crisis)
	if crisis is None or crisis.faccion != faccion.id or crisis.resuelta:
		return mal("Esa crisis ya no está en curso.")
	if crisis.preparacion >= 0.999:
		return mal("Ya no se puede preparar más.")
	definicion = _defs(mundo).get(crisis.tipo, {})
	materiales, dinero = _coste_preparar(mundo, definicion)
	if crisis.activa:
		# Prepararse con la crisis encima sigue sirviendo, pero cuesta el doble.
		materiales = {r: c * 2.0 for r, c in materiales.items()}
		dinero *= 2.0
	lugar = _lugar(mundo, crisis)
	faltas = comun.falta_para(lugar.inventario if lugar else {}, materiales)
	if faltas:
		recursos = mundo.contenido.de("recursos")
		return mal("Para prepararse faltan en {lugar}: {faltas}.", lugar=lugar.nombre if lugar else "", faltas=", ".join(f"{recursos.get(r, {}).get('nombre', r)} {round(c, 1)}" for r, c in sorted(faltas.items())))
	if faccion.tesoro < dinero:
		return mal("Prepararse cuesta {coste} y el tesoro tiene {tesoro}.", coste=round(dinero, 1), tesoro=round(faccion.tesoro, 1))
	if lugar is not None:
		comun.pagar(lugar.inventario, materiales)
		for recurso, cantidad in materiales.items():
			comun.apuntar_flujo(lugar, recurso, "consumido", cantidad)
	faccion.tesoro -= dinero
	crisis.preparacion = comun.limitar(crisis.preparacion + 0.34)
	return bien("Preparación frente a {crisis}: {nivel} por ciento.", crisis=definicion.get("nombre", ""), nivel=round(crisis.preparacion * 100))


def _ia_gestionar(mundo: Mundo, faccion: E.Faccion, crisis: E.CrisisActiva) -> None:
	"""La IA se prepara y responde con lo que puede pagar, igual que el jugador y con las mismas reglas."""
	if not crisis.activa:
		if crisis.preparacion < 0.6 and faccion.tesoro > 3.0 * _coste_preparar(mundo, _defs(mundo).get(crisis.tipo, {}))[1]:
			preparar(mundo, faccion, crisis.id)
		return
	if crisis.respuesta:
		return
	posibles = [(r, float(r.get("mitigacion", 0.0)) * float(r.get("ia_peso", 1.0))) for r, motivos in _respuestas_posibles(mundo, faccion, crisis) if not motivos]
	if posibles:
		mejor = max(posibles, key=lambda par: (par[1], par[0]["id"]))[0]
		responder(mundo, faccion, crisis.id, mejor["id"])


def _avanzar(mundo: Mundo, crisis: E.CrisisActiva) -> None:
	"""Avanza una crisis un turno: aviso, estallido, daño o final."""
	p = mundo.partida
	definicion = _defs(mundo).get(crisis.tipo)
	faccion = p.facciones.get(crisis.faccion)
	if definicion is None or faccion is None or not faccion.viva or not p.asentamientos_de(faccion.id):
		crisis.resuelta = True
		crisis.activa = False
		return
	lugar = _lugar(mundo, crisis)
	if lugar is not None:
		crisis.lugar = lugar.id
	if not faccion.es_jugador:
		_ia_gestionar(mundo, faccion, crisis)
	huecos = _huecos(mundo, crisis)
	if not crisis.activa:
		crisis.turnos_aviso -= 1
		if crisis.turnos_aviso > 0:
			if faccion.es_jugador:
				ultimo = crisis.turnos_aviso == 1
				huecos["turnos"] = crisis.turnos_aviso
				mundo.avisar("crisis", "Las señales empeoran en {lugar}: {crisis} puede estallar en {turnos} turnos. Aún se puede preparar.", E.IMPORTANTE, crisis.lugar,
					"aviso_critico" if ultimo else "aviso_importante", "", **huecos)
			return
		crisis.activa = True
		crisis.turnos_restantes = max(1, int(definicion.get("duracion", 3)))
		respuesta = _respuesta(definicion, crisis.respuesta)
		if respuesta:
			crisis.turnos_restantes = max(1, round(crisis.turnos_restantes * float(respuesta.get("duracion_factor", 1.0))))
		eventos.aplicar_efectos(mundo, faccion, lugar, definicion.get("inicio", []), escala_de(mundo, crisis))
		mundo.contar("crisis", "Estalla la crisis en {lugar}: {crisis}.", faccion.id, crisis.lugar, E.CRITICO, "crisis", "crisis", **huecos)
		if faccion.es_jugador and not crisis.respuesta and definicion.get("respuestas"):
			decision = p.nuevo_id("dec")
			p.decisiones_pendientes[decision] = {"tipo": "crisis", "crisis": crisis.id, "crisis_tipo": crisis.tipo, "opciones": [r["id"] for r in definicion["respuestas"]],
				"faccion": faccion.id, "lugar": crisis.lugar, "turno": p.turno}
			mundo.avisar("decision", "Hay que decidir cómo responder a la crisis de {lugar}: {crisis}.", E.CRITICO, crisis.lugar, "aviso_critico", decision, **huecos)
		return
	eventos.aplicar_efectos(mundo, faccion, lugar, definicion.get("impacto", []), escala_de(mundo, crisis))
	crisis.turnos_restantes -= 1
	if crisis.turnos_restantes <= 0:
		crisis.activa = False
		crisis.resuelta = True
		eventos.aplicar_efectos(mundo, faccion, lugar, definicion.get("recuperacion", []))
		faccion.banderas.setdefault("crisis_pasadas", {})[crisis.tipo] = p.turno
		for decision in [d for d, datos in p.decisiones_pendientes.items() if datos.get("tipo") == "crisis" and datos.get("crisis") == crisis.id]:
			del p.decisiones_pendientes[decision]
		mundo.contar("crisis_fin", "Termina la crisis en {lugar}: {crisis}. Empieza la recuperación.", faccion.id, crisis.lugar, E.IMPORTANTE, "crisis", "exito", **huecos)


def turno(mundo: Mundo) -> None:
	"""Avanza las crisis en curso y mira si se gesta alguna nueva."""
	p = mundo.partida
	for identificador in sorted(p.crisis):
		if not p.crisis[identificador].resuelta:
			_avanzar(mundo, p.crisis[identificador])
	_gestar(mundo)
	# Las resueltas hace mucho se retiran: la cronología ya guarda lo que pasó.
	conservar = int(mundo.ajuste("crisis", "turnos_memoria", 40))
	for identificador in [i for i, c in p.crisis.items() if c.resuelta and p.turno - c.inicio_turno > conservar]:
		del p.crisis[identificador]


# --- Órdenes y consultas ------------------------------------------------------------

def _orden_preparar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay a quién dar la orden.")
	return preparar(mundo, faccion, str(orden.get("crisis", "")))


def _orden_responder(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay a quién dar la orden.")
	return responder(mundo, faccion, str(orden.get("crisis", "")), str(orden.get("respuesta", "")))


def crisis_activas(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Crisis anunciadas o en curso de la facción, con todo lo necesario para decidir."""
	lista = []
	for identificador in sorted(mundo.partida.crisis):
		crisis = mundo.partida.crisis[identificador]
		if crisis.faccion != faccion.id or crisis.resuelta:
			continue
		definicion = _defs(mundo).get(crisis.tipo, {})
		materiales, dinero = _coste_preparar(mundo, definicion)
		lista.append({
			"id": crisis.id, "tipo": crisis.tipo, "nombre": definicion.get("nombre", crisis.tipo), "descripcion": definicion.get("descripcion", ""),
			"estado": "activa" if crisis.activa else "aviso", "turnos": crisis.turnos_restantes if crisis.activa else crisis.turnos_aviso,
			"lugar": crisis.lugar, "huecos": _huecos(mundo, crisis), "gravedad": crisis.gravedad, "preparacion": crisis.preparacion,
			"dano_actual": escala_de(mundo, crisis), "respuesta": crisis.respuesta, "efectos": dict(definicion.get("efectos", {})),
			"coste_preparar": materiales, "coste_preparar_tesoro": dinero, "fin_de_era": bool(definicion.get("fin_de_era")),
			"respuestas": [{"id": r["id"], "nombre": r.get("nombre", r["id"]), "descripcion": r.get("descripcion", ""), "coste": dict(r.get("coste", {})),
				"coste_tesoro": float(r.get("coste_tesoro", 0.0)), "mitigacion": float(r.get("mitigacion", 0.0)), "puede": not motivos,
				"faltan": [{"texto": t, "huecos": h} for t, h in motivos]} for r, motivos in _respuestas_posibles(mundo, faccion, crisis)],
		})
	return lista


def riesgos(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Crisis que podrían gestarse en esta era y por qué: qué condiciones se dan ya y cuáles no."""
	orden = mundo.orden_era(faccion.era)
	frecuencia = FRECUENCIAS.get(mundo.partida.config.crisis, 1.0) * float(mundo.ajuste("crisis", "frecuencia", 1.0))
	propio = factor_fragilidad(mundo, faccion)
	lista = []
	for definicion in mundo.contenido.ordenados("crisis", "id"):
		if orden < mundo.orden_era(definicion["era_minima"]) or ("era_maxima" in definicion and orden > mundo.orden_era(definicion["era_maxima"])):
			continue
		# Las condiciones de azar no se evalúan aquí: consultar no debe gastar tiradas.
		bloque = definicion.get("condiciones", [])
		planas = [c for c in bloque if "todas" not in c and c.get("tipo") != "azar"]
		estados = [condiciones.evaluar_una(mundo, faccion, c) for c in planas]
		se_dan = all(e.cumple for e in estados) if planas or not bloque else condiciones.cumple(mundo, faccion, [c for c in bloque if c.get("tipo") != "azar"])
		lista.append({
			"id": definicion["id"], "nombre": definicion["nombre"], "probabilidad": float(definicion.get("probabilidad", 0.0)) * frecuencia * (1.0 if definicion.get("ambito") == "mundo" else propio) if se_dan else 0.0,
			"se_dan_las_condiciones": se_dan, "en_curso": _en_curso(mundo, faccion.id, definicion["id"]),
			"condiciones": [{"texto": e.texto, "huecos": e.huecos or {}, "cumple": e.cumple, "actual": e.actual, "objetivo": e.objetivo} for e in estados],
		})
	return sorted(lista, key=lambda r: (-r["probabilidad"], r["nombre"]))


ORDENES = {"preparar_crisis": _orden_preparar, "responder_crisis": _orden_responder}
