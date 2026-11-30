"""Pruebas de eventos narrativos y del intérprete de operaciones."""

from __future__ import annotations

import copy

import pytest

from omnigenesis.nucleo import comun, condiciones, datos, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import eventos, modificadores

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo
from .test_crisis import TIPOS_OP


def _mundo(contenido, semilla=1234, jugador=True):
	mundo = crear_mundo(contenido, semilla=semilla)
	faccion, lugar = crear_faccion_con_asentamiento(mundo, jugador=jugador, inventario={"alimento": 100.0, "madera": 5.0})
	faccion.tesoro = 100.0
	return mundo, faccion, lugar


EVENTO = {
	"id": "ev_prueba", "nombre": "Prueba", "descripcion": "Algo pasa en {lugar}, tierra de {pueblo}.", "era_minima": "antigua", "ambito": "asentamiento", "peso": 1.0, "unico": True,
	"condiciones": [{"tipo": "poblacion_min", "valor": 500}],
	"opciones": [
		{"id": "a", "texto": "Opción A", "efectos": [{"op": "recurso", "recurso": "alimento", "cantidad": -30}], "ia_peso": 0.0},
		{"id": "b", "texto": "Opción B", "defecto": True, "efectos": [{"op": "tesoro", "cantidad": 25}]},
		{"id": "c", "texto": "Opción C", "efectos": [], "requiere": [{"tipo": "tesoro_min", "valor": 100000}], "ia_peso": 0.0},
	],
}


def _con_evento(contenido, **cambios):
	secciones = copy.deepcopy(contenido.secciones)
	secciones["eventos"] = {"ev_prueba": {**copy.deepcopy(EVENTO), **cambios}}
	return datos.Contenido(secciones=secciones)


def test_interprete_de_operaciones(contenido):
	mundo, faccion, lugar = _mundo(contenido)
	otro = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", "cue:0:0:2", 400.0, inventario={"alimento": 10.0})
	habitat = crear_habitat(mundo, contaminacion=0.2, nutrientes=50.0, nutrientes_max=60.0)
	lugar.edificios["granja_x"] = E.Edificado(cantidad=2, condicion=1.0)
	faccion.grupos["campesinos"] = E.GrupoInteres(0.5, 0.5, 0.0)
	rival, _ = crear_faccion_con_asentamiento(mundo, jugador=False)
	comun.relacion(mundo, rival.id, faccion.id).contacto = True
	mundo.partida.rutas["r1"] = E.Ruta(id="r1", origen=lugar.id, destino=otro.id, faccion=faccion.id)
	poblacion = lugar.cohortes.total()
	eventos.aplicar_efectos(mundo, faccion, lugar, [
		{"op": "recurso", "recurso": "madera", "cantidad": -50},
		{"op": "recurso", "recurso": "alimento", "cantidad": 20, "todos": True},
		{"op": "tesoro", "factor": 0.5}, {"op": "tesoro", "cantidad": 7},
		{"op": "atributo", "atributo": "legitimidad", "delta": 5.0}, {"op": "atributo", "atributo": "deuda", "delta": -99},
		{"op": "atributo", "atributo": "atributo_inventado", "delta": 1},
		{"op": "asentamiento", "atributo": "bienestar", "delta": -0.2}, {"op": "asentamiento", "atributo": "poblacion_secreta", "delta": 1},
		{"op": "poblacion", "factor": 0.9},
		{"op": "edificios", "dano": 0.25}, {"op": "edificios", "dano": 0.5, "edificio": "otro"},
		{"op": "habitat", "atributo": "contaminacion", "delta": 0.1}, {"op": "habitat", "atributo": "nutrientes", "delta": 999},
		{"op": "bandera", "clave": "hito"}, {"op": "bandera", "clave": "global", "valor": 3, "de": "partida"},
		{"op": "opinion_grupo", "grupo": "campesinos", "delta": -0.2, "radicalizacion": 0.1}, {"op": "opinion_grupo", "grupo": "inexistente", "delta": 1},
		{"op": "relacion", "con": "vecinos", "opinion": 0.3},
		{"op": "temporal", "clave": "logistica", "valor": 0.1, "turnos": 2, "origen": "Prueba"},
		{"op": "ruta", "interrumpir": True, "motivo": "prueba"},
		{"op": "tec_progreso", "cantidad": 0.5, "tec": "lenguaje"},
		{"op": "hecho", "texto": "Se recordará lo de {lugar}."},
		{"op": "operacion_rara"}, "esto no es una operación",
	])
	# Nunca se saca más de lo que hay ni se deja nada en negativo.
	assert "madera" not in lugar.inventario and lugar.flujos["madera"]["perdido"] == pytest.approx(5.0)
	assert lugar.inventario["alimento"] == pytest.approx(120.0) and otro.inventario["alimento"] == pytest.approx(30.0)
	assert faccion.tesoro == pytest.approx(57.0)
	assert faccion.legitimidad == 1.0 and faccion.deuda == 0.0
	assert lugar.bienestar == pytest.approx(0.3) and otro.bienestar == pytest.approx(0.5)
	assert lugar.cohortes.total() == pytest.approx(poblacion * 0.9)
	assert lugar.edificios["granja_x"].condicion == pytest.approx(0.75)
	assert habitat.contaminacion == pytest.approx(0.3) and habitat.nutrientes == 60.0
	assert faccion.banderas["hito"] is True and mundo.partida.banderas["global"] == 3
	assert faccion.grupos["campesinos"].satisfaccion == pytest.approx(0.3) and faccion.grupos["campesinos"].radicalizacion == pytest.approx(0.1)
	assert comun.relacion(mundo, rival.id, faccion.id).opinion == pytest.approx(0.3)
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "logistica") == pytest.approx(0.1)
	assert mundo.partida.rutas["r1"].interrumpida_por == "prueba"
	eventos.aplicar_efectos(mundo, faccion, lugar, [{"op": "ruta", "restablecer": True, "motivo": "otro"}])
	assert mundo.partida.rutas["r1"].interrumpida_por == "prueba"
	eventos.aplicar_efectos(mundo, faccion, lugar, [{"op": "ruta", "restablecer": True, "motivo": "prueba"}])
	assert mundo.partida.rutas["r1"].interrumpida_por == ""
	assert faccion.tecnologias["lenguaje"].progreso > 0
	(recuerdo,) = [h for h in mundo.partida.historia if h.tipo == "evento"]
	assert recuerdo.huecos["lugar"] == lugar.nombre


def test_la_escala_gradua_el_efecto(contenido):
	mundo, faccion, lugar = _mundo(contenido)
	poblacion = lugar.cohortes.total()
	eventos.aplicar_efectos(mundo, faccion, lugar, [{"op": "poblacion", "factor": 0.9}, {"op": "recurso", "recurso": "alimento", "cantidad": -10}, {"op": "asentamiento", "atributo": "salud", "delta": -0.1}], 0.5)
	assert lugar.cohortes.total() == pytest.approx(poblacion * 0.95)
	assert lugar.inventario["alimento"] == pytest.approx(95.0) and lugar.salud == pytest.approx(0.45)
	eventos.aplicar_efectos(mundo, faccion, lugar, [{"op": "poblacion", "factor": 0.5}], 5.0)
	assert lugar.cohortes.total() == 0.0
	eventos.aplicar_efectos(mundo, faccion, None, [{"op": "poblacion", "factor": 0.5}, {"op": "recurso", "recurso": "alimento", "cantidad": 5}])


def test_decision_del_jugador(contenido):
	mundo, faccion, lugar = _mundo(_con_evento(contenido))
	evento = mundo.contenido.uno("eventos", "ev_prueba")
	decision = eventos.lanzar(mundo, faccion, evento)
	datos_decision = mundo.partida.decisiones_pendientes[decision]
	# La opción C no cumple su requisito y no se ofrece.
	assert datos_decision["opciones"] == ["a", "b"] and datos_decision["lugar"] == lugar.id
	aviso = mundo.partida.avisos[-1]
	assert aviso.decision == decision and aviso.prioridad == E.IMPORTANTE and aviso.huecos["lugar"] == lugar.nombre
	ficha = eventos.decisiones(mundo, faccion)[0]
	assert [o["texto"] for o in ficha["opciones"]] == ["Opción A", "Opción B"]
	assert lugar.inventario["alimento"] == 100.0
	assert not eventos.ORDENES["decidir"](mundo, {"decision": decision, "opcion": "c"}).ok
	assert not eventos.ORDENES["decidir"](mundo, {"decision": "dec999", "opcion": "a"}).ok
	resultado = eventos.ORDENES["decidir"](mundo, {"decision": decision, "opcion": "a"})
	assert resultado.ok and resultado.huecos["opcion"] == "Opción A"
	assert lugar.inventario["alimento"] == pytest.approx(70.0) and mundo.partida.decisiones_pendientes == {}
	assert not eventos.ORDENES["decidir"](mundo, {"decision": decision, "opcion": "a"}).ok
	assert [h.tipo for h in mundo.partida.historia[-2:]] == ["evento", "decision"]


def test_unico_no_se_repite_y_respeta_era_y_condiciones(contenido):
	mundo, faccion, lugar = _mundo(_con_evento(contenido))
	evento = mundo.contenido.uno("eventos", "ev_prueba")
	assert eventos._elegible(mundo, faccion, evento)
	faccion.era = "primitiva"
	assert not eventos._elegible(mundo, faccion, evento)
	faccion.era = "antigua"
	lugar.cohortes = E.Cohortes(10, 10, 10)
	assert not eventos._elegible(mundo, faccion, evento)
	lugar.cohortes = E.Cohortes(300, 500, 100)
	eventos.lanzar(mundo, faccion, evento)
	assert not eventos._elegible(mundo, faccion, evento)
	mundo.partida.turno += 500
	assert not eventos._elegible(mundo, faccion, evento)


def test_la_ia_decide_sola_y_el_plazo_aplica_la_opcion_de_serie(contenido):
	mundo, faccion, lugar = _mundo(_con_evento(contenido), jugador=False)
	assert eventos.lanzar(mundo, faccion, mundo.contenido.uno("eventos", "ev_prueba")) == ""
	assert faccion.tesoro == pytest.approx(125.0) and mundo.partida.decisiones_pendientes == {}

	mundo, faccion, lugar = _mundo(_con_evento(contenido, peso=0.0))
	decision = eventos.lanzar(mundo, faccion, mundo.contenido.uno("eventos", "ev_prueba"))
	for _ in range(5):
		mundo.partida.turno += 1
		eventos.turno(mundo)
	assert decision in mundo.partida.decisiones_pendientes
	mundo.partida.turno += 1
	eventos.turno(mundo)
	assert mundo.partida.decisiones_pendientes == {} and faccion.tesoro == pytest.approx(125.0)
	assert "No decidiste" in mundo.partida.avisos[-1].texto


def test_turno_lanza_eventos_reales_y_es_determinista(contenido):
	huellas = []
	for _ in range(2):
		mundo, faccion, lugar = _mundo(contenido, semilla=11)
		faccion.gobierno = "monarquia"
		crear_faccion_con_asentamiento(mundo, jugador=False)
		for _ in range(120):
			mundo.partida.turno += 1
			eventos.turno(mundo)
			for decision in list(mundo.partida.decisiones_pendientes):
				opcion = mundo.partida.decisiones_pendientes[decision]["opciones"][0]
				assert eventos.ORDENES["decidir"](mundo, {"decision": decision, "opcion": opcion}).ok
		huellas.append(persistencia.huella(mundo.partida))
	assert huellas[0] == huellas[1]
	ocurridos = {h.texto for h in mundo.partida.historia if h.tipo == "evento"}
	assert len(ocurridos) >= 5
	# Como mucho uno por facción y turno.
	por_turno: dict[tuple[int, str], int] = {}
	for hecho in mundo.partida.historia:
		if hecho.tipo == "evento" and hecho.texto in {e.get("descripcion") for e in contenido.de("eventos").values()}:
			por_turno[(hecho.turno, hecho.faccion)] = por_turno.get((hecho.turno, hecho.faccion), 0) + 1
	assert max(por_turno.values()) == 1


def test_facciones_sin_asentamientos_y_decisiones_huerfanas(contenido):
	mundo, faccion, lugar = _mundo(_con_evento(contenido))
	decision = eventos.lanzar(mundo, faccion, mundo.contenido.uno("eventos", "ev_prueba"))
	lugar.abandonado = True
	eventos.turno(mundo)
	assert eventos.ORDENES["decidir"](mundo, {"decision": decision, "opcion": "b"}).ok
	otra = eventos.lanzar(mundo, faccion, {**EVENTO, "unico": False})
	del mundo.partida.facciones[faccion.id]
	assert not eventos.ORDENES["decidir"](mundo, {"decision": otra, "opcion": "b"}).ok
	assert mundo.partida.decisiones_pendientes == {}


def test_el_contenido_de_eventos_es_coherente(contenido):
	recursos = set(contenido.de("recursos")) or None
	definiciones = contenido.de("eventos")
	assert len(definiciones) >= 80
	eras = {e["era_minima"] for e in definiciones.values()}
	assert eras >= {"primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar", "galactica", "intergalactica", "trascendencia"}
	for evento in definiciones.values():
		assert evento.get("descripcion"), evento["id"]
		assert evento["opciones"], evento["id"]
		assert evento.get("condiciones"), f"{evento['id']} no depende del estado del mundo"
		assert sum(1 for o in evento["opciones"] if o.get("defecto")) == 1, f"{evento['id']} necesita una opción de serie"
		assert len({o["id"] for o in evento["opciones"]}) == len(evento["opciones"])
		for condicion in evento["condiciones"] + [c for o in evento["opciones"] for c in o.get("requiere", [])]:
			assert condicion["tipo"] in condiciones.EVALUADORES, f"{evento['id']}: condición {condicion['tipo']}"
			if condicion["tipo"] == "tec":
				assert condicion["tec"] in contenido.de("tecnologias"), f"{evento['id']}: tecnología {condicion['tec']}"
		for opcion in evento["opciones"]:
			for op in opcion["efectos"]:
				assert op["op"] in TIPOS_OP, f"{evento['id']}: operación {op['op']}"
				if op["op"] == "recurso":
					assert recursos is None or op["recurso"] in recursos, f"{evento['id']}: recurso {op['recurso']}"
				if op["op"] == "atributo":
					assert op["atributo"] in eventos.ATRIBUTOS_FACCION
				if op["op"] == "asentamiento":
					assert op["atributo"] in eventos.ATRIBUTOS_ASENTAMIENTO
				if op["op"] == "opinion_grupo":
					assert op["grupo"] in contenido.de("grupos")
				if op["op"] == "tec_progreso" and op.get("tec"):
					assert op["tec"] in contenido.de("tecnologias")
