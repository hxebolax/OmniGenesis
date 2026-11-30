"""Pruebas de la IA: información parcial, mismo camino de órdenes, carácter y partidas largas entre IA."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun, persistencia
from omnigenesis.nucleo.sistemas import automatizacion, conflictos, diplomacia, ia

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo

REGIONES = [f"reg:0:0:2:{n}" for n in range(6)]


def _mundo_ia(contenido, perfiles, semilla=21, con_jugador=False):
	"""Varias facciones de la IA en regiones en fila, con materiales para reclutar."""
	mundo = crear_mundo(contenido, semilla=semilla)
	for indice, region in enumerate(REGIONES):
		crear_habitat(mundo, region, vecinos=[r for j, r in enumerate(REGIONES) if abs(j - indice) == 1], capacidad=5000.0)
	facciones = []
	for indice, perfil in enumerate(perfiles):
		faccion, capital = crear_faccion_con_asentamiento(mundo, 3000.0, "primitiva", con_jugador and indice == 0,
			{"alimento": 4000.0, "madera": 600.0, "fibras": 200.0, "piedra": 200.0}, REGIONES[indice])
		faccion.perfil_ia = "" if faccion.es_jugador else perfil
		faccion.tesoro = 600.0
		faccion.linaje = "lin1"
		facciones.append((faccion, capital))
	return mundo, facciones


@pytest.fixture
def solo_este_bloque(monkeypatch):
	"""Deja a la IA solo las órdenes de este bloque: lo que hagan los demás se prueba en sus archivos."""
	propias = {t: f for t, f in ia.registro_ordenes().items() if f.__module__.rsplit(".", 1)[-1] in ("diplomacia", "conflictos", "automatizacion", "ia")}
	monkeypatch.setattr(ia, "_REGISTRO", propias)
	monkeypatch.setattr(ia, "_MODULOS", [])


def _conectar(mundo, a, b):
	for x, y in ((a.id, b.id), (b.id, a.id)):
		rel = comun.relacion(mundo, x, y)
		rel.contacto, rel.traduccion = True, 1.0


def test_la_ia_no_ve_lo_que_no_conoce(contenido, solo_este_bloque):
	"""Sin trampas: un asentamiento del jugador lejano y sin cartografiar no existe para la IA."""
	mundo, ((jugador, capital), (rival, base)) = _mundo_ia(contenido, ["", "militarista"], con_jugador=True)
	p = mundo.partida
	# El jugador vive en la otra punta: ni comparte región ni es vecino.
	capital.region = REGIONES[5]
	_conectar(mundo, jugador, rival)
	conflictos.iniciar_guerra(mundo, rival.id, jugador.id)
	conflictos.ORDENES["reclutar"](mundo, {"faccion": rival.id, "asentamiento": base.id, "unidad": "guerreros_lanza", "cantidad": 40})
	percepcion = ia.percibir(mundo, rival)
	assert percepcion["conocidas"][jugador.id]["asentamientos"] == []
	assert set(percepcion["conocidas"][jugador.id]) == {"nombre", "opinion", "confianza", "amenaza", "en_guerra", "traduccion", "fuerza_estimada", "certeza",
		"razon_fuerzas", "reputacion", "tratados", "asentamientos"}  # ni tesoro, ni inventarios, ni tecnologías ajenas
	for _ in range(5):
		p.turno += 1
		ia.turno(mundo)
		conflictos.turno(mundo)
	assert capital.faccion == jugador.id
	assert all(d["accion"] != "atacar" for d in ia.diario_de(mundo, rival.id))
	assert all(e.postura != "atacar" for e in p.ejercitos.values())
	# En cuanto lo cartografía, puede ir a por él: la diferencia es solo lo que sabe.
	rival.conocido[capital.id] = 2
	assert ia.percibir(mundo, rival)["conocidas"][jugador.id]["asentamientos"] == [capital.id]
	candidatas = ia.candidatas_de(mundo, rival)
	assert any(orden["tipo"] == "atacar" and orden["objetivo"] == capital.id for _u, orden, _m in candidatas)


def test_la_ia_sin_contacto_no_sabe_nada_del_otro(contenido):
	mundo, ((_a, _ca), (b, _cb)) = _mundo_ia(contenido, ["", "expansionista"], con_jugador=True)
	assert ia.percibir(mundo, b)["conocidas"] == {}
	assert all(orden["tipo"] not in ("proponer", "declarar_guerra", "atacar") for _u, orden, _m in ia.candidatas_de(mundo, b))


def test_la_ia_usa_las_mismas_ordenes_que_el_jugador(contenido):
	"""Lo que la IA hace pasa por el registro común: una orden que al jugador se le rechaza, a ella también."""
	mundo, ((a, ca), (b, _cb)) = _mundo_ia(contenido, ["militarista", "comerciante"])
	_conectar(mundo, a, b)
	ca.inventario.clear()
	orden = {"tipo": "reclutar", "faccion": a.id, "asentamiento": ca.id, "unidad": "guerreros_lanza", "cantidad": 5}
	assert not ia._ordenar(mundo, orden).ok
	assert not conflictos.ORDENES["reclutar"](mundo, orden).ok
	assert not ia._ordenar(mundo, {"tipo": "orden_que_no_existe"}).ok
	assert ia.registro_ordenes()["reclutar"] is conflictos.ORDENES["reclutar"]


def test_el_caracter_decide_la_guerra(contenido):
	"""La guerra es una opción del carácter, no una obligación: el pacífico con la misma ventaja no ataca."""
	for perfil, espera_guerra in (("militarista", True), ("diplomatico", False), ("ecologista", False)):
		mundo, ((a, ca), (b, _cb)) = _mundo_ia(contenido, [perfil, "comerciante"])
		_conectar(mundo, a, b)
		conflictos.ORDENES["reclutar"](mundo, {"faccion": a.id, "asentamiento": ca.id, "unidad": "guerreros_lanza", "cantidad": 40})
		a.relaciones[b.id].opinion = -0.6
		# Se conocen de antiguo. Nadie ataca por sorpresa: la primera vez solo concentra tropas.
		a.banderas["ia_contacto_desde"] = {b.id: mundo.partida.turno - 200}
		tipos = {orden["tipo"] for _u, orden, _m in ia.candidatas_de(mundo, a)}
		assert "declarar_guerra" not in tipos, perfil
		assert (b.id in a.banderas.get("ia_preparativos", {})) == espera_guerra, perfil
		if espera_guerra:
			a.banderas["ia_preparativos"][b.id] = mundo.partida.turno - 50
		tipos = {orden["tipo"] for _u, orden, _m in ia.candidatas_de(mundo, a)}
		assert ("declarar_guerra" in tipos) == espera_guerra, perfil


def test_no_ataca_a_quien_le_une_un_tratado(contenido):
	mundo, ((a, ca), (b, _cb)) = _mundo_ia(contenido, ["militarista", "comerciante"])
	_conectar(mundo, a, b)
	conflictos.ORDENES["reclutar"](mundo, {"faccion": a.id, "asentamiento": ca.id, "unidad": "guerreros_lanza", "cantidad": 40})
	a.relaciones[b.id].opinion = -0.6
	diplomacia.crear_tratado(mundo, "alianza", [a.id, b.id], 0, {})
	assert all(orden["tipo"] != "declarar_guerra" for _u, orden, _m in ia.candidatas_de(mundo, a))


def test_bonificacion_declarada_y_nada_mas(contenido):
	mundo, ((a, _ca), (_b, _cb)) = _mundo_ia(contenido, ["tecnocrata", "comerciante"])
	assert ia.bonificacion_declarada(mundo)["valor"] == 1.0
	a.ingresos_ultimo["impuestos"] = 100.0
	tesoro = a.tesoro
	ia.turno(mundo)
	assert a.tesoro <= tesoro  # sin bonificación no aparece dinero
	mundo.partida.config.bonificacion_ia = 1.25
	tesoro = a.tesoro
	ia._actuar(mundo, a)
	assert a.ingresos_ultimo["bonificacion_dificultad"] == pytest.approx(25.0)
	assert a.tesoro >= tesoro + 25.0 - 1e-6 or any(d["ok"] for d in ia.diario_de(mundo, a.id))
	assert ia.bonificacion_declarada(mundo)["huecos"]["puntos"] == 25


def test_presupuesto_de_computo_y_diario(contenido, monkeypatch):
	mundo, facciones = _mundo_ia(contenido, ["militarista", "comerciante", "cientifico", "diplomatico"])
	for a, _ in facciones:
		for b, _ in facciones:
			if a.id != b.id:
				_conectar(mundo, a, b)
	monkeypatch.setitem(contenido.secciones.setdefault("ajustes", {}), "ia", {"id": "ia", "valores": {"max_facciones_por_turno": 2, "max_acciones_por_faccion": 1}})
	actuaron = []
	original = ia._actuar
	monkeypatch.setattr(ia, "_actuar", lambda m, f: (actuaron.append(f.id), original(m, f))[1])
	ia.turno(mundo)
	assert len(actuaron) == 2  # con cuatro facciones y cupo de dos, se turnan
	mundo.partida.turno += 1
	ia.turno(mundo)
	assert sorted(actuaron) == sorted(f.id for f, _ in facciones)
	for faccion, _ in facciones:
		diario = ia.diario_de(mundo, faccion.id)
		# El piloto (economía y progreso) lleva su propia cuenta; el cupo limita las demás decisiones.
		assert sum(1 for d in diario if d["ok"] and d["accion"] != "pilotar") <= 1
		assert all(d["motivo"] and "utilidad" in d for d in diario)


def test_exilio_y_facciones_sin_nada_no_rompen(contenido):
	mundo, ((a, ca), (b, _cb)) = _mundo_ia(contenido, ["militarista", "comerciante"])
	_conectar(mundo, a, b)
	ca.abandonado = True
	a.exiliada = True
	for _ in range(3):
		mundo.partida.turno += 1
		diplomacia.turno(mundo)
		conflictos.turno(mundo)
		ia.turno(mundo)
		automatizacion.turno(mundo)
	assert ia.diario_de(mundo, "no_existe") == []


def _partida_larga(contenido, semilla):
	mundo, facciones = _mundo_ia(contenido, ["militarista", "comerciante", "diplomatico", "oportunista", "cientifico"], semilla)
	p = mundo.partida
	for _ in range(150):
		p.turno += 1
		# Sin el bloque de economía en la prueba, cada asentamiento recibe una cosecha fija para que haya de qué vivir.
		for asentamiento in p.asentamientos.values():
			comun.meter(asentamiento.inventario, "alimento", 40.0)
			comun.meter(asentamiento.inventario, "madera", 5.0)
		for faccion in p.facciones.values():
			faccion.tesoro += 10.0
		diplomacia.turno(mundo)
		conflictos.turno(mundo)
		ia.turno(mundo)
		automatizacion.turno(mundo)
	return mundo, facciones


def test_ia_contra_ia_150_turnos_coopera_compite_y_es_reproducible(contenido, solo_este_bloque):
	mundo, facciones = _partida_larga(contenido, 99)
	p = mundo.partida
	assert all(-1.0 <= rel.opinion <= 1.0 and 0.0 <= rel.confianza <= 1.0 and 0.0 <= rel.amenaza <= 1.0 for f in p.facciones.values() for rel in f.relaciones.values())
	assert all(a.cohortes.adultos >= 0.0 and all(c >= 0.0 for c in a.inventario.values()) for a in p.asentamientos.values())
	assert all(c > 0 for e in p.ejercitos.values() for c in e.unidades.values())
	assert all(-1.0 <= f.reputacion <= 1.0 for f in p.facciones.values())
	assert len(p.tratados) >= 3, "las IA deben llegar a acuerdos entre ellas sin el jugador"
	assert any(t.tipo == "comercio" for t in p.tratados.values())
	assert any(h.tipo == "contacto" for h in p.historia)
	assert p.ejercitos, "alguna facción debe haberse armado"
	assert sum(len(ia.diario_de(mundo, f.id)) for f, _ in facciones) > 20
	assert len({a.id for a in p.asentamientos.values()}) == len(p.asentamientos)
	otro, _ = _partida_larga(contenido, 99)
	assert persistencia.huella(otro.partida) == persistencia.huella(p)
	distinto, _ = _partida_larga(contenido, 100)
	assert persistencia.huella(distinto.partida) != persistencia.huella(p)


def test_ia_con_todos_los_sistemas_disponibles_no_falla(contenido):
	"""Con las órdenes de los demás bloques a su alcance, la IA las usa por el camino común sin romper nada."""
	mundo, facciones = _mundo_ia(contenido, ["expansionista", "tecnocrata", "ecologista"], 7)
	p = mundo.partida
	for _ in range(40):
		p.turno += 1
		for asentamiento in p.asentamientos.values():
			comun.meter(asentamiento.inventario, "alimento", 40.0)
		diplomacia.turno(mundo)
		conflictos.turno(mundo)
		ia.turno(mundo)
	assert all(a.cohortes.total() >= 0.0 for a in p.asentamientos.values())
	# Cada facción deja pasar tiempo entre una fundación y la siguiente.
	for faccion, _ in facciones:
		turnos = [d["turno"] for d in ia.diario_de(mundo, faccion.id) if d["accion"] == "fundar_asentamiento" and d["ok"]]
		assert all(posterior - anterior >= 8 for anterior, posterior in zip(turnos, turnos[1:], strict=False))
