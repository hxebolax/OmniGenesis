"""Eventos narrativos conectados con el estado del mundo.

Un evento no es un texto al azar: se declara en ``eventos.json`` con **condiciones** reales
(``condiciones.py``) y sus opciones tienen consecuencias sobre recursos, población, política,
ciencia o relaciones. Formato de un evento::

	{"id": "ev_riada", "nombre": "La riada", "descripcion": "El río se lleva los graneros de {lugar}.",
	 "era_minima": "antigua", "era_maxima": "industrial", "ambito": "asentamiento", "peso": 1.0,
	 "unico": false, "condiciones": [{"tipo": "poblacion_min", "valor": 500}],
	 "opciones": [{"id": "reconstruir", "texto": "Reconstruir entre todos", "defecto": true,
	               "efectos": [{"op": "recurso", "recurso": "madera", "cantidad": -20}],
	               "requiere": [], "ia_peso": 1.0}]}

Con una sola opción (o ninguna) el evento se aplica y se cuenta. Con varias, el jugador decide:
queda en ``partida.decisiones_pendientes`` y se avisa. La IA decide los suyos. Si el jugador no
decide en el plazo, se aplica la opción marcada con ``defecto``.

**Operaciones** (``efectos`` de opciones, y de crisis): las interpreta ``aplicar_efectos``.
``escala`` multiplica cantidades y deltas; en los factores acerca o aleja de 1.

- ``recurso``: ``recurso``, ``cantidad`` (negativa quita lo que haya; positiva es un hallazgo o ayuda explícita).
- ``tesoro``: ``cantidad`` o ``factor``.
- ``atributo``: ``atributo`` de la facción (legitimidad, corrupcion, estabilidad, inflacion, deuda, reputacion, conocimiento_basico) y ``delta``.
- ``asentamiento``: ``atributo`` (salud, educacion, bienestar, desigualdad, descontento, autonomia, fortificacion, soporte_vital), ``delta``, ``todos``.
- ``poblacion``: ``factor``, ``todos``.
- ``edificios``: ``dano`` (0..1) y, opcionales, ``categoria`` o ``edificio``; ``todos``.
- ``habitat``: ``atributo`` (contaminacion, nutrientes, degradacion, estabilidad) y ``delta`` sobre la región del asentamiento.
- ``bandera``: ``clave``, ``valor``, ``de`` («partida» o la facción).
- ``tec_progreso``: ``cantidad`` (fracción del coste) y ``tec`` o ``rama``; sin ninguno, la que se investiga.
- ``opinion_grupo``: ``grupo``, ``delta`` (satisfacción) y ``radicalizacion``.
- ``relacion``: ``con`` («todos», «vecinos» o un id), ``opinion``, ``confianza``.
- ``temporal``: ``clave``, ``valor``, ``turnos`` (modificador que caduca).
- ``ruta``: ``interrumpir`` o ``restablecer`` con ``motivo``; afecta a las rutas del asentamiento (o a todas con ``todos``).
- ``crisis``: ``tipo`` (desencadena una crisis con sus avisos).
- ``hecho``: ``texto`` y ``prioridad`` para la cronología.
"""

from __future__ import annotations

import logging
from typing import Any

from .. import comun, condiciones
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import modificadores

log = logging.getLogger(__name__)

FASES = ("social",)

ATRIBUTOS_FACCION = ("legitimidad", "corrupcion", "estabilidad", "inflacion", "deuda", "reputacion", "conocimiento_basico", "impuestos")
ATRIBUTOS_01 = ("legitimidad", "corrupcion", "estabilidad", "impuestos")
ATRIBUTOS_ASENTAMIENTO = ("salud", "educacion", "bienestar", "desigualdad", "descontento", "autonomia", "fortificacion", "soporte_vital")
ATRIBUTOS_HABITAT = ("contaminacion", "nutrientes", "degradacion", "estabilidad")


def _habitat_de(mundo: Mundo, asentamiento: E.Asentamiento | None) -> E.Habitat | None:
	"""Región donde está un asentamiento, si su biosfera existe."""
	if asentamiento is None:
		return None
	biosfera = mundo.partida.biosferas.get(asentamiento.cuerpo)
	return biosfera.habitats.get(asentamiento.region) if biosfera else None


def _escalar_factor(factor: float, escala: float) -> float:
	"""Un factor 0,9 con escala 2 pasa a 0,8; nunca baja de cero."""
	return max(0.0, 1.0 - (1.0 - factor) * escala)


def _rutas_de(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento | None, todos: bool) -> list[E.Ruta]:
	"""Rutas de la facción que tocan el asentamiento (o todas)."""
	rutas = [mundo.partida.rutas[i] for i in sorted(mundo.partida.rutas) if mundo.partida.rutas[i].faccion == faccion.id]
	if todos or asentamiento is None:
		return rutas
	return [r for r in rutas if asentamiento.id in (r.origen, r.destino)]


def interrumpir_ruta(mundo: Mundo, ruta: E.Ruta, motivo: str) -> None:
	"""Interrumpe una ruta por la puerta pública de logística; si ese sistema no está, marca el motivo."""
	try:
		from . import logistica
	except ImportError:
		logistica = None
	if logistica is not None and hasattr(logistica, "interrumpir"):
		logistica.interrumpir(mundo, ruta, motivo)
	elif not ruta.interrumpida_por:
		ruta.interrumpida_por = motivo


def restablecer_ruta(mundo: Mundo, ruta: E.Ruta) -> None:
	"""Vuelve a abrir una ruta interrumpida."""
	try:
		from . import logistica
	except ImportError:
		logistica = None
	if logistica is not None and hasattr(logistica, "restablecer"):
		logistica.restablecer(mundo, ruta)
	else:
		ruta.interrumpida_por = ""


def _op_ruta(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento | None, op: dict[str, Any]) -> None:
	"""Interrumpe o restablece rutas. Solo restablece las que se cortaron por el mismo motivo."""
	motivo = str(op.get("motivo", "crisis"))
	for ruta in _rutas_de(mundo, faccion, asentamiento, bool(op.get("todos"))):
		if op.get("restablecer"):
			if ruta.interrumpida_por == motivo:
				restablecer_ruta(mundo, ruta)
		elif not ruta.interrumpida_por:
			interrumpir_ruta(mundo, ruta, motivo)


def _aplicar_una(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento | None, op: dict[str, Any], escala: float) -> None:
	"""Aplica una operación. Las que no tienen sobre qué actuar se saltan sin romper nada."""
	p = mundo.partida
	tipo = op.get("op")
	propios = p.asentamientos_de(faccion.id)
	destinos = propios if op.get("todos") else ([asentamiento] if asentamiento is not None else [])
	if tipo == "recurso":
		cantidad = float(op.get("cantidad", 0.0)) * escala
		for lugar in destinos:
			if cantidad < 0:
				perdido = comun.sacar(lugar.inventario, op["recurso"], -cantidad)
				comun.apuntar_flujo(lugar, op["recurso"], "perdido", perdido)
			elif cantidad > 0:
				comun.meter(lugar.inventario, op["recurso"], cantidad)
				comun.apuntar_flujo(lugar, op["recurso"], "importado", cantidad)
	elif tipo == "tesoro":
		if "factor" in op:
			faccion.tesoro *= _escalar_factor(float(op["factor"]), escala)
		faccion.tesoro += float(op.get("cantidad", 0.0)) * escala
	elif tipo == "atributo":
		atributo = op.get("atributo")
		if atributo in ATRIBUTOS_FACCION:
			valor = float(getattr(faccion, atributo)) + float(op.get("delta", 0.0)) * escala
			if atributo in ATRIBUTOS_01:
				valor = comun.limitar(valor)
			elif atributo in ("deuda", "conocimiento_basico"):
				valor = max(0.0, valor)
			setattr(faccion, atributo, valor)
	elif tipo == "asentamiento":
		atributo = op.get("atributo")
		if atributo in ATRIBUTOS_ASENTAMIENTO:
			for lugar in destinos:
				setattr(lugar, atributo, comun.limitar(float(getattr(lugar, atributo)) + float(op.get("delta", 0.0)) * escala))
	elif tipo == "poblacion":
		factor = _escalar_factor(float(op.get("factor", 1.0)), escala) if float(op.get("factor", 1.0)) < 1.0 else 1.0 + (float(op["factor"]) - 1.0) * escala
		for lugar in destinos:
			lugar.cohortes.jovenes *= factor
			lugar.cohortes.adultos *= factor
			lugar.cohortes.mayores *= factor
	elif tipo == "edificios":
		dano = comun.limitar(float(op.get("dano", 0.0)) * escala)
		definiciones = mundo.contenido.de("edificios")
		for lugar in destinos:
			for identificador in sorted(lugar.edificios):
				if op.get("edificio") and identificador != op["edificio"]:
					continue
				if op.get("categoria") and definiciones.get(identificador, {}).get("categoria") != op["categoria"]:
					continue
				edificado = lugar.edificios[identificador]
				edificado.condicion = comun.limitar(edificado.condicion - dano)
	elif tipo == "habitat":
		atributo = op.get("atributo")
		if atributo in ATRIBUTOS_HABITAT:
			for lugar in destinos:
				habitat = _habitat_de(mundo, lugar)
				if habitat is None:
					continue
				valor = float(getattr(habitat, atributo)) + float(op.get("delta", 0.0)) * escala
				tope = habitat.nutrientes_max if atributo == "nutrientes" else 1.0
				setattr(habitat, atributo, comun.limitar(valor, 0.0, tope))
	elif tipo == "bandera":
		destino = p.banderas if op.get("de") == "partida" else faccion.banderas
		destino[str(op["clave"])] = op.get("valor", True)
	elif tipo == "tec_progreso":
		from . import tecnologia
		tecnologia.impulsar(mundo, faccion, float(op.get("cantidad", 0.0)) * escala, op.get("tec"), op.get("rama"))
	elif tipo == "opinion_grupo":
		grupo = faccion.grupos.get(str(op.get("grupo")))
		if grupo is not None:
			grupo.satisfaccion = comun.limitar(grupo.satisfaccion + float(op.get("delta", 0.0)) * escala)
			grupo.radicalizacion = comun.limitar(grupo.radicalizacion + float(op.get("radicalizacion", 0.0)) * escala)
	elif tipo == "relacion":
		con = op.get("con", "todos")
		for otra in sorted(p.facciones):
			if otra == faccion.id or not p.facciones[otra].viva:
				continue
			if con not in ("todos", "vecinos") and con != otra:
				continue
			# Lo que cambia es lo que la otra piensa de esta facción.
			relacion = comun.relacion(mundo, otra, faccion.id)
			if con == "vecinos" and not relacion.contacto:
				continue
			relacion.opinion = comun.limitar(relacion.opinion + float(op.get("opinion", 0.0)) * escala, -1.0, 1.0)
			relacion.confianza = comun.limitar(relacion.confianza + float(op.get("confianza", 0.0)) * escala, -1.0, 1.0)
	elif tipo == "temporal":
		modificadores.poner_temporal(mundo, faccion, str(op["clave"]), float(op.get("valor", 0.0)) * escala, int(op.get("turnos", 3)), str(op.get("origen", "Suceso reciente")))
	elif tipo == "ruta":
		_op_ruta(mundo, faccion, asentamiento, op)
	elif tipo == "crisis":
		from . import crisis
		crisis.desencadenar(mundo, str(op["tipo"]), faccion, asentamiento.id if asentamiento else "")
	elif tipo == "hecho":
		lugar = asentamiento
		mundo.contar("evento", str(op.get("texto", "")), faccion.id, lugar.id if lugar else "", int(op.get("prioridad", E.NORMAL)), "evento", "",
			lugar=lugar.nombre if lugar else "", pueblo=faccion.nombre)
	else:
		log.warning("Operación de efecto desconocida: %s", tipo)


def aplicar_efectos(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento | None, operaciones: list[dict[str, Any]], escala: float = 1.0) -> None:
	"""Intérprete compartido de operaciones declarativas (eventos y crisis)."""
	for op in operaciones or []:
		if isinstance(op, dict):
			_aplicar_una(mundo, faccion, asentamiento, op, escala)


# --- Elección y resolución de eventos ---------------------------------------------

def _clave_visto(evento: str, faccion: str) -> str:
	return f"{evento}:{faccion}"


def _elegible(mundo: Mundo, faccion: E.Faccion, evento: dict[str, Any]) -> bool:
	"""¿Puede ocurrirle este evento a la facción ahora mismo?"""
	p = mundo.partida
	orden = mundo.orden_era(faccion.era)
	if "era_minima" in evento and orden < mundo.orden_era(evento["era_minima"]):
		return False
	if "era_maxima" in evento and orden > mundo.orden_era(evento["era_maxima"]):
		return False
	if evento.get("unico") and _clave_visto(evento["id"], faccion.id) in p.eventos_vistos:
		return False
	recientes = faccion.banderas.get("eventos_recientes", {})
	if p.turno - int(recientes.get(evento["id"], -999)) < int(mundo.ajuste("eventos", "enfriamiento", 12)):
		return False
	return condiciones.cumple(mundo, faccion, evento.get("condiciones", []))


def opciones_validas(mundo: Mundo, faccion: E.Faccion, evento: dict[str, Any]) -> list[dict[str, Any]]:
	"""Opciones cuyo ``requiere`` se cumple. Si ninguna, queda la de serie para no bloquear."""
	opciones = [o for o in evento.get("opciones", []) if condiciones.cumple(mundo, faccion, o.get("requiere", []))]
	if not opciones and evento.get("opciones"):
		opciones = [_opcion_defecto(evento)]
	return opciones


def _opcion_defecto(evento: dict[str, Any]) -> dict[str, Any]:
	"""Opción que se aplica si nadie decide."""
	for opcion in evento.get("opciones", []):
		if opcion.get("defecto"):
			return opcion
	return evento["opciones"][0]


def _huecos(faccion: E.Faccion, asentamiento: E.Asentamiento | None) -> dict[str, Any]:
	return {"lugar": asentamiento.nombre if asentamiento else faccion.nombre, "pueblo": faccion.nombre, "gobernante": faccion.gobernante or faccion.nombre}


def resolver(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento | None, evento: dict[str, Any], opcion: dict[str, Any] | None) -> None:
	"""Aplica la opción elegida y deja constancia en la cronología."""
	if opcion is not None:
		aplicar_efectos(mundo, faccion, asentamiento, opcion.get("efectos", []))
	lugar = asentamiento.id if asentamiento else ""
	mundo.hecho("evento", evento.get("descripcion") or evento["nombre"], faccion.id, lugar, E.NORMAL, **_huecos(faccion, asentamiento))
	if opcion is not None and opcion.get("texto") and len(evento.get("opciones", [])) > 1:
		mundo.hecho("decision", "{pueblo} decide: {opcion}", faccion.id, lugar, E.DETALLE, pueblo=faccion.nombre, opcion=opcion["texto"])


def lanzar(mundo: Mundo, faccion: E.Faccion, evento: dict[str, Any], asentamiento: E.Asentamiento | None = None) -> str:
	"""Hace que ocurra un evento. Devuelve el id de la decisión pendiente, o vacío si ya se resolvió."""
	p = mundo.partida
	if asentamiento is None:
		propios = p.asentamientos_de(faccion.id)
		if evento.get("ambito") == "asentamiento" and propios:
			asentamiento = mundo.azar.elegir(propios)
		else:
			asentamiento = comun.capital_de(mundo, faccion)
	if evento.get("unico"):
		p.eventos_vistos.append(_clave_visto(evento["id"], faccion.id))
	faccion.banderas.setdefault("eventos_recientes", {})[evento["id"]] = p.turno
	opciones = opciones_validas(mundo, faccion, evento)
	huecos = _huecos(faccion, asentamiento)
	lugar = asentamiento.id if asentamiento else ""
	if len(opciones) <= 1:
		resolver(mundo, faccion, asentamiento, evento, opciones[0] if opciones else None)
		if faccion.es_jugador:
			mundo.avisar("evento", evento.get("descripcion") or evento["nombre"], E.NORMAL, lugar, "aviso_normal", "", **huecos)
		return ""
	if not faccion.es_jugador:
		pesos = [max(0.01, float(o.get("ia_peso", 1.0))) for o in opciones]
		resolver(mundo, faccion, asentamiento, evento, mundo.azar.elegir_ponderado(opciones, pesos))
		return ""
	decision = p.nuevo_id("dec")
	p.decisiones_pendientes[decision] = {"tipo": "evento", "evento": evento["id"], "opciones": [o["id"] for o in opciones], "faccion": faccion.id, "lugar": lugar, "turno": p.turno}
	mundo.avisar("decision", evento.get("descripcion") or evento["nombre"], E.IMPORTANTE, lugar, "aviso_importante", decision, **huecos)
	return decision


def _caducar_decisiones(mundo: Mundo) -> None:
	"""Aplica la opción de serie a las decisiones de eventos que el jugador ha dejado pasar."""
	p = mundo.partida
	plazo = int(mundo.ajuste("eventos", "plazo_decision", 6))
	for decision in sorted(p.decisiones_pendientes):
		datos = p.decisiones_pendientes[decision]
		if datos.get("tipo") != "evento" or p.turno - int(datos.get("turno", p.turno)) < plazo:
			continue
		evento = mundo.contenido.de("eventos").get(datos["evento"])
		faccion = p.facciones.get(datos["faccion"])
		del p.decisiones_pendientes[decision]
		if evento and faccion and evento.get("opciones"):
			resolver(mundo, faccion, p.asentamientos.get(datos.get("lugar", "")), evento, _opcion_defecto(evento))
			mundo.avisar("decision", "No decidiste a tiempo sobre «{evento}»; se ha seguido la costumbre.", E.NORMAL, datos.get("lugar", ""), "aviso_normal", "", evento=evento["nombre"])


def turno(mundo: Mundo) -> None:
	"""Como mucho un evento por facción y turno, elegido entre los que de verdad pueden pasar."""
	p = mundo.partida
	_caducar_decisiones(mundo)
	frecuencia = float(mundo.ajuste("eventos", "frecuencia", 0.3))
	definiciones = mundo.contenido.ordenados("eventos", "peso")
	for identificador in sorted(p.facciones):
		faccion = p.facciones[identificador]
		if not faccion.viva or not p.asentamientos_de(faccion.id):
			continue
		if not mundo.azar.probabilidad(frecuencia):
			continue
		if faccion.es_jugador and sum(1 for d in p.decisiones_pendientes.values() if d.get("tipo") == "evento") >= int(mundo.ajuste("eventos", "maximo_pendientes", 2)):
			continue
		candidatos = [e for e in definiciones if float(e.get("peso", 1.0)) > 0 and _elegible(mundo, faccion, e)]
		if not candidatos:
			continue
		elegido = mundo.azar.elegir_ponderado(candidatos, [float(e.get("peso", 1.0)) for e in candidatos])
		lanzar(mundo, faccion, elegido)


# --- Órdenes y consultas ------------------------------------------------------------

def _decidir(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""El jugador elige una opción de una decisión pendiente (evento o crisis)."""
	p = mundo.partida
	decision = str(orden.get("decision", ""))
	datos = p.decisiones_pendientes.get(decision)
	if datos is None:
		return mal("Esa decisión ya no está pendiente.")
	if str(orden.get("opcion")) not in datos.get("opciones", []):
		return mal("Esa opción no está disponible.")
	faccion = p.facciones.get(datos.get("faccion", ""))
	if faccion is None:
		del p.decisiones_pendientes[decision]
		return mal("La facción a la que afectaba ya no existe.")
	if datos.get("tipo") == "crisis":
		from . import crisis
		resultado = crisis.responder(mundo, faccion, str(datos.get("crisis")), str(orden["opcion"]))
		if resultado.ok:
			p.decisiones_pendientes.pop(decision, None)
		return resultado
	evento = mundo.contenido.de("eventos").get(datos.get("evento", ""))
	if evento is None:
		del p.decisiones_pendientes[decision]
		return mal("El suceso ya no existe en el contenido cargado.")
	opcion = next(o for o in evento["opciones"] if o["id"] == orden["opcion"])
	del p.decisiones_pendientes[decision]
	resolver(mundo, faccion, p.asentamientos.get(datos.get("lugar", "")), evento, opcion)
	return bien("Decisión tomada: {opcion}", opcion=opcion.get("texto", opcion["id"]))


def decisiones(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Decisiones pendientes de la facción, con sus opciones explicadas, para la interfaz."""
	p = mundo.partida
	lista: list[dict[str, Any]] = []
	for decision in sorted(p.decisiones_pendientes):
		datos = p.decisiones_pendientes[decision]
		if datos.get("faccion") != faccion.id:
			continue
		seccion = "crisis" if datos.get("tipo") == "crisis" else "eventos"
		clave = datos.get("crisis_tipo") if seccion == "crisis" else datos.get("evento")
		definicion = mundo.contenido.de(seccion).get(str(clave), {})
		opciones = definicion.get("respuestas" if seccion == "crisis" else "opciones", [])
		lugar = p.asentamientos.get(datos.get("lugar", ""))
		lista.append({
			"id": decision, "tipo": datos.get("tipo"), "nombre": definicion.get("nombre", ""), "texto": definicion.get("descripcion", ""),
			"huecos": _huecos(faccion, lugar), "lugar": datos.get("lugar", ""), "turno": datos.get("turno", 0),
			"opciones": [{"id": o["id"], "texto": o.get("texto") or o.get("nombre", o["id"]), "descripcion": o.get("descripcion", ""), "efectos": o.get("efectos", [])}
				for o in opciones if o.get("id") in datos.get("opciones", [])],
		})
	return lista


ORDENES = {"decidir": _decidir}
