"""Pruebas de crisis: aviso, preparación, respuesta, daño real y recuperación."""

from __future__ import annotations

import copy

import pytest

from omnigenesis.nucleo import comun, condiciones, datos, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import crisis, eventos, modificadores

from .conftest import crear_faccion_con_asentamiento, crear_mundo

TIPOS_OP = {"recurso", "tesoro", "atributo", "asentamiento", "poblacion", "edificios", "habitat", "bandera", "tec_progreso", "opinion_grupo", "relacion", "temporal", "ruta", "crisis", "hecho"}


def _mundo(contenido, semilla=1234, jugador=True):
	mundo = crear_mundo(contenido, semilla=semilla)
	faccion, lugar = crear_faccion_con_asentamiento(mundo, jugador=jugador, inventario={"agua": 200.0, "alimento": 200.0, "herramientas": 50.0})
	faccion.tesoro = 200.0
	mundo.partida.config.crisis = "ninguna"
	return mundo, faccion, lugar


def _pasar(mundo, turnos=1):
	for _ in range(turnos):
		mundo.partida.turno += 1
		modificadores.turno(mundo)
		crisis.turno(mundo)


def test_ciclo_completo_aviso_preparacion_respuesta_y_recuperacion(contenido):
	mundo, faccion, lugar = _mundo(contenido)
	p = mundo.partida
	activa = crisis.desencadenar(mundo, "sequia", faccion, gravedad=1.0)
	assert activa is not None and not activa.activa and activa.turnos_aviso == 2
	assert crisis.desencadenar(mundo, "sequia", faccion) is None
	assert [a.categoria for a in p.avisos] == ["crisis"] and p.avisos[0].prioridad == E.IMPORTANTE
	# Durante el aviso no hay daño y se puede preparar.
	_pasar(mundo)
	assert not activa.activa and lugar.inventario["agua"] == 200.0 and mundo.mod(faccion, "produccion_agricultura") == 0.0
	# El último aviso suena como crítico pero no cuenta como tal: lo crítico (y lo que detiene el avance) es el estallido.
	assert p.avisos[-1].prioridad == E.IMPORTANTE and p.avisos[-1].sonido == "aviso_critico"
	orden = crisis.ORDENES["preparar_crisis"](mundo, {"crisis": activa.id})
	assert orden.ok and activa.preparacion == pytest.approx(0.34)
	assert lugar.inventario["agua"] == pytest.approx(190.0) and faccion.tesoro == pytest.approx(198.0)
	# Estalla: aviso crítico y decisión pendiente con todas las respuestas.
	_pasar(mundo)
	assert activa.activa and activa.turnos_restantes == 4
	(decision, datos_decision), = p.decisiones_pendientes.items()
	assert datos_decision["tipo"] == "crisis" and "aguantar" in datos_decision["opciones"]
	ficha = crisis.crisis_activas(mundo, faccion)[0]
	assert ficha["estado"] == "activa" and {r["id"] for r in ficha["respuestas"]} == {"racionar", "pozos", "rogativas", "aguantar"}
	assert eventos.decisiones(mundo, faccion)[0]["nombre"] == "Sequía"
	sin_responder = crisis.escala_de(mundo, activa)
	assert not eventos.ORDENES["decidir"](mundo, {"decision": decision, "opcion": "no_existe"}).ok
	assert eventos.ORDENES["decidir"](mundo, {"decision": decision, "opcion": "pozos"}).ok
	assert p.decisiones_pendientes == {} and activa.respuesta == "pozos"
	assert lugar.inventario["herramientas"] == pytest.approx(45.0)
	assert crisis.escala_de(mundo, activa) == pytest.approx(sin_responder * 0.4)
	assert not crisis.ORDENES["responder_crisis"](mundo, {"crisis": activa.id, "respuesta": "racionar"}).ok
	# Daño real cada turno, modificador negativo mientras dura, y final con recuperación.
	agua = lugar.inventario["agua"]
	_pasar(mundo)
	assert lugar.inventario["agua"] == pytest.approx(agua - 8 * crisis.escala_de(mundo, activa))
	assert mundo.mod(faccion, "produccion_agricultura") < 0
	bienestar = lugar.bienestar
	_pasar(mundo, 3)
	assert activa.resuelta and not activa.activa
	assert lugar.bienestar > bienestar - 0.03
	_pasar(mundo)
	assert mundo.mod(faccion, "produccion_agricultura") == 0.0
	assert {"crisis_aviso", "crisis", "crisis_respuesta", "crisis_fin"} <= {h.tipo for h in p.historia}
	assert faccion.banderas["crisis_pasadas"]["sequia"] > 0


def test_prepararse_y_responder_reduce_el_dano(contenido):
	resultados = {}
	for caso in ("nada", "todo"):
		mundo, faccion, lugar = _mundo(contenido)
		activa = crisis.desencadenar(mundo, "hambruna", faccion, gravedad=1.0)
		if caso == "todo":
			for _ in range(3):
				assert crisis.preparar(mundo, faccion, activa.id).ok
			assert not crisis.preparar(mundo, faccion, activa.id).ok
			assert crisis.responder(mundo, faccion, activa.id, "comprar_grano").ok
		poblacion = lugar.cohortes.total()
		_pasar(mundo, 8)
		assert activa.resuelta
		resultados[caso] = 1.0 - lugar.cohortes.total() / poblacion
	assert resultados["nada"] > 0.08
	assert resultados["todo"] < resultados["nada"] * 0.2


def test_respuesta_exige_tecnologia_y_recursos(contenido):
	mundo, faccion, lugar = _mundo(contenido)
	activa = crisis.desencadenar(mundo, "epidemia", faccion)
	sin_tec = crisis.responder(mundo, faccion, activa.id, "vacunar")
	assert not sin_tec.ok and sin_tec.huecos["tec"] == "Teoría de los gérmenes"
	sin_material = crisis.responder(mundo, faccion, activa.id, "cuidados")
	assert not sin_material.ok and "Medicinas" in sin_material.huecos["faltas"] or "medicinas" in sin_material.huecos["faltas"]
	faccion.tesoro = 0.0
	assert not crisis.responder(mundo, faccion, activa.id, "cuarentena").ok
	assert crisis.responder(mundo, faccion, activa.id, "aguantar").ok
	assert not crisis.responder(mundo, faccion, "no_existe", "aguantar").ok


def test_sin_crisis_aleatorias_cuando_la_partida_las_desactiva(contenido):
	mundo, faccion, _ = _mundo(contenido)
	_pasar(mundo, 150)
	assert mundo.partida.crisis == {}


def test_gestacion_siempre_avisa_antes_y_respeta_condiciones(contenido):
	secciones = copy.deepcopy(contenido.secciones)
	secciones["crisis"] = {"segura": {"id": "segura", "nombre": "Crisis segura", "era_minima": "primitiva", "ambito": "asentamiento", "probabilidad": 1.0, "avisos": 3, "duracion": 2,
		"condiciones": [{"tipo": "poblacion_min", "valor": 500}], "impacto": [{"op": "poblacion", "factor": 0.9}], "respuestas": []}}
	mundo, faccion, lugar = _mundo(datos.Contenido(secciones=secciones))
	pequena, aldea = crear_faccion_con_asentamiento(mundo, poblacion=100.0, jugador=False)
	mundo.partida.config.crisis = "normal"
	_pasar(mundo)
	(activa,) = mundo.partida.crisis.values()
	assert activa.faccion == faccion.id and not activa.activa and activa.turnos_aviso == 3
	poblacion = lugar.cohortes.total()
	_pasar(mundo, 2)
	assert not activa.activa and lugar.cohortes.total() == poblacion
	_pasar(mundo)
	assert activa.activa
	_pasar(mundo, 2)
	assert activa.resuelta and lugar.cohortes.total() < poblacion
	assert aldea.cohortes.total() == pytest.approx(100.0)
	# Tras resolverse hay un periodo sin repetición.
	_pasar(mundo, 5)
	assert sum(1 for c in mundo.partida.crisis.values() if not c.resuelta) == 0


def test_la_ia_se_prepara_y_responde_con_las_mismas_reglas(contenido):
	mundo, faccion, lugar = _mundo(contenido, jugador=False)
	activa = crisis.desencadenar(mundo, "sequia", faccion, gravedad=1.0)
	_pasar(mundo, 3)
	assert activa.preparacion > 0 and activa.respuesta == "pozos"
	assert faccion.tesoro < 200.0 and lugar.inventario["herramientas"] < 50.0
	assert mundo.partida.decisiones_pendientes == {}


def test_crisis_del_mundo_alcanza_a_todos_a_la_vez(contenido):
	secciones = copy.deepcopy(contenido.secciones)
	secciones["crisis"] = {"global": {"id": "global", "nombre": "Crisis global", "era_minima": "primitiva", "ambito": "mundo", "probabilidad": 1.0, "avisos": 1, "duracion": 1, "respuestas": []}}
	mundo, _, _ = _mundo(datos.Contenido(secciones=secciones))
	crear_faccion_con_asentamiento(mundo, jugador=False)
	mundo.partida.config.crisis = "normal"
	_pasar(mundo)
	activas = list(mundo.partida.crisis.values())
	assert len(activas) == 2 and len({c.faccion for c in activas}) == 2 and activas[0].gravedad == activas[1].gravedad


def test_riesgos_explica_sin_gastar_azar(contenido):
	mundo, faccion, _ = _mundo(contenido)
	mundo.partida.config.crisis = "normal"
	faccion.era = "industrial"
	antes = mundo.azar.estado()
	riesgos = {r["id"]: r for r in crisis.riesgos(mundo, faccion)}
	assert mundo.azar.estado() == antes
	assert riesgos["sequia"]["se_dan_las_condiciones"] and riesgos["sequia"]["probabilidad"] > 0
	assert not riesgos["crisis_financiera"]["se_dan_las_condiciones"] and riesgos["crisis_financiera"]["probabilidad"] == 0
	assert riesgos["crisis_financiera"]["condiciones"][0]["cumple"] is False
	assert "tormenta_solar" not in riesgos


def test_entidades_que_desaparecen_no_rompen(contenido):
	mundo, faccion, lugar = _mundo(contenido)
	otro = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", "cue:0:0:2", 500.0)
	activa = crisis.desencadenar(mundo, "sequia", faccion, lugar=otro.id)
	otro.abandonado = True
	_pasar(mundo, 3)
	assert activa.lugar == lugar.id and activa.activa
	lugar.abandonado = True
	_pasar(mundo)
	assert activa.resuelta
	assert crisis.desencadenar(mundo, "sequia", faccion) is None
	assert crisis.desencadenar(mundo, "no_existe", faccion) is None
	assert crisis.crisis_activas(mundo, faccion) == []


def test_determinista_con_la_misma_semilla(contenido):
	huellas = []
	for _ in range(2):
		mundo, faccion, _ = _mundo(contenido, semilla=5, jugador=False)
		crear_faccion_con_asentamiento(mundo, jugador=False, inventario={"agua": 100.0})
		mundo.partida.config.crisis = "muchas"
		_pasar(mundo, 120)
		huellas.append(persistencia.huella(mundo.partida))
	assert huellas[0] == huellas[1]
	assert any(h.tipo == "crisis" for h in mundo.partida.historia)


def test_el_contenido_de_crisis_es_coherente(contenido):
	recursos = set(contenido.de("recursos")) or None
	for definicion in contenido.de("crisis").values():
		assert definicion.get("avisos", 0) >= 1, f"{definicion['id']} no avisa"
		assert definicion.get("duracion", 0) >= 1
		assert len(definicion["respuestas"]) >= 3, f"{definicion['id']} necesita alternativas"
		assert len({r["id"] for r in definicion["respuestas"]}) == len(definicion["respuestas"])
		assert any(r["mitigacion"] >= 0.4 for r in definicion["respuestas"]), f"{definicion['id']} no tiene una respuesta eficaz"
		for condicion in definicion.get("condiciones", []):
			assert condicion["tipo"] in condiciones.EVALUADORES
		operaciones = definicion.get("inicio", []) + definicion.get("impacto", []) + definicion.get("recuperacion", [])
		for respuesta in definicion["respuestas"]:
			assert 0.0 <= respuesta["mitigacion"] <= 1.0
			operaciones += respuesta.get("efectos", [])
			for recurso in respuesta.get("coste", {}):
				assert recursos is None or recurso in recursos, f"{definicion['id']}: recurso {recurso}"
			for tec in respuesta.get("requiere_tec", []):
				assert tec in contenido.de("tecnologias"), f"{definicion['id']}: tecnología {tec}"
		for op in operaciones:
			assert op["op"] in TIPOS_OP
			if op["op"] == "recurso":
				assert recursos is None or op["recurso"] in recursos, f"{definicion['id']}: recurso {op['recurso']}"
