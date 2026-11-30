"""Pruebas de sociedad y política: gobiernos, leyes, grupos, sucesión, secesión y exilio."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import modificadores, politica

from .conftest import CUERPO, crear_faccion_con_asentamiento, crear_mundo


def _orden(mundo, tipo, **campos):
	return politica.ORDENES[tipo](mundo, {"tipo": tipo, **campos})


def _pais(contenido, asentamientos=3, era="antigua", semilla=1234):
	mundo = crear_mundo(contenido, semilla=semilla)
	faccion, primero = crear_faccion_con_asentamiento(mundo, era=era)
	lugares = [primero]
	for numero in range(1, asentamientos):
		lugares.append(comun.fundar_asentamiento(mundo, faccion, f"reg:0:0:2:{numero}", CUERPO, 800.0, "aldea"))
	faccion.tesoro = 500.0
	return mundo, faccion, lugares


def _con_tecs(faccion, *tecs):
	for tec in tecs:
		faccion.tecnologias[tec] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)


def test_adoptar_gobierno_requisitos_y_transicion(contenido):
	mundo, faccion, _ = _pais(contenido)
	rechazo = _orden(mundo, "adoptar_gobierno", gobierno="democracia_liberal")
	assert not rechazo.ok and "era" in rechazo.huecos
	assert not _orden(mundo, "adoptar_gobierno", gobierno="monarquia").ok
	_con_tecs(faccion, "codigo_legal", "burocracia")
	legitimidad = faccion.legitimidad
	assert _orden(mundo, "adoptar_gobierno", gobierno="monarquia").ok
	# El primer gobierno no cuesta legitimidad ni trae transición.
	assert faccion.legitimidad == legitimidad and "transicion_hasta" not in faccion.banderas
	assert faccion.gobernante and faccion.banderas["rasgo_gobernante"] in politica.RASGOS_GOBERNANTE
	assert mundo.mod(faccion, "legitimidad") != 0.0
	assert not _orden(mundo, "adoptar_gobierno", gobierno="monarquia").ok
	assert _orden(mundo, "adoptar_gobierno", gobierno="imperio").ok
	assert faccion.legitimidad < legitimidad
	assert any(nombre == "Cambio de gobierno reciente" for nombre, _ in politica.explicar_estabilidad(mundo, faccion))
	en_transicion = _orden(mundo, "adoptar_gobierno", gobierno="monarquia")
	assert not en_transicion.ok and "asimilando" in en_transicion.mensaje


def test_leyes_incompatibles_derogar_y_blindar(contenido):
	mundo, faccion, _ = _pais(contenido)
	_con_tecs(faccion, "codigo_legal", "filosofia", "escritura", "religion_organizada")
	faccion.gobierno = "monarquia"
	politica.turno(mundo)
	antes = faccion.grupos["intelectuales"].satisfaccion
	assert _orden(mundo, "promulgar_ley", ley="libertad_expresion").ok
	assert faccion.grupos["intelectuales"].satisfaccion > antes
	assert not _orden(mundo, "promulgar_ley", ley="libertad_expresion").ok
	choque = _orden(mundo, "promulgar_ley", ley="censura")
	assert not choque.ok and choque.huecos["ley"] == "Libertad de expresión"
	assert not _orden(mundo, "promulgar_ley", ley="sufragio_universal").ok
	faccion.legitimidad = 0.9
	assert _orden(mundo, "blindar_ley", ley="libertad_expresion").ok
	assert not _orden(mundo, "blindar_ley", ley="libertad_expresion").ok
	assert not _orden(mundo, "derogar_ley", ley="libertad_expresion").ok
	estabilidad = faccion.estabilidad
	assert _orden(mundo, "derogar_ley", ley="libertad_expresion", forzar=True).ok
	assert faccion.estabilidad < estabilidad and "libertad_expresion" not in faccion.leyes
	assert _orden(mundo, "promulgar_ley", ley="censura").ok
	faccion.legitimidad = 0.05
	sin_legitimidad = _orden(mundo, "promulgar_ley", ley="religion_estatal")
	assert not sin_legitimidad.ok and "legitimidad" in sin_legitimidad.mensaje
	disponibles = {ley["id"]: ley for ley in politica.leyes_disponibles(mundo, faccion)}
	assert disponibles["censura"]["vigente"] and not disponibles["sufragio_universal"]["puede"] and disponibles["sufragio_universal"]["faltan"]


def test_turno_mantiene_indices_en_rango_y_crea_los_grupos_de_la_era(contenido):
	mundo, faccion, lugares = _pais(contenido)
	faccion.gobierno = "monarquia"
	for _ in range(30):
		mundo.partida.turno += 1
		modificadores.turno(mundo)
		politica.turno(mundo)
	assert set(faccion.grupos) >= {"nobleza", "mercaderes", "campesinos", "sacerdotes"}
	assert "trabajadores" not in faccion.grupos
	assert sum(g.apoyo for g in faccion.grupos.values()) == pytest.approx(1.0)
	for valor in (faccion.legitimidad, faccion.corrupcion, faccion.estabilidad, *[a.descontento for a in lugares]):
		assert 0.0 <= valor <= 1.0
	faccion.era = "industrial"
	politica.turno(mundo)
	assert "trabajadores" in faccion.grupos and "ancianos" not in faccion.grupos
	panorama = politica.panorama_politico(mundo, faccion)
	assert panorama["nombre_gobierno"] == "Monarquía" and panorama["asentamientos"] == 3
	assert sum(v for _, v in panorama["estabilidad_detalle"]) == pytest.approx(sum(v for _, v in politica.explicar_estabilidad(mundo, faccion)))


def test_exceso_de_territorio_pesa_y_la_autonomia_lo_alivia(contenido):
	mundo, faccion, lugares = _pais(contenido, asentamientos=9)
	assert politica.exceso_administrativo(mundo, faccion) > 0
	con_exceso = sum(v for _, v in politica.explicar_estabilidad(mundo, faccion))
	for lugar in lugares[1:]:
		assert _orden(mundo, "conceder_autonomia", asentamiento=lugar.id, nivel=0.9).ok
	assert politica.exceso_administrativo(mundo, faccion) == 0
	assert sum(v for _, v in politica.explicar_estabilidad(mundo, faccion)) > con_exceso
	assert not _orden(mundo, "conceder_autonomia", asentamiento=lugares[1].id, nivel=3).ok
	assert not _orden(mundo, "conceder_autonomia", asentamiento="no_existe", nivel=0.5).ok
	descontento = lugares[1].descontento
	assert _orden(mundo, "conceder_autonomia", asentamiento=lugares[1].id, nivel=0.1).ok
	assert lugares[1].descontento > descontento


def test_secesion_se_lleva_asentamientos_reales_sin_duplicar(contenido):
	mundo, faccion, lugares = _pais(contenido, asentamientos=4)
	p = mundo.partida
	faccion.deuda = 100.0
	_con_tecs(faccion, "escritura")
	p.rutas["r1"] = E.Ruta(id="r1", origen=lugares[2].id, destino=lugares[3].id, faccion=faccion.id)
	p.rutas["r2"] = E.Ruta(id="r2", origen=lugares[0].id, destino=lugares[2].id, faccion=faccion.id)
	p.ejercitos["e1"] = E.Ejercito(id="e1", faccion=faccion.id, lugar=lugares[3].id, unidades={"lanceros": 10})
	poblacion = sum(a.cohortes.total() for a in p.asentamientos.values())
	tesoro, deuda = faccion.tesoro, faccion.deuda
	nueva = politica.secesion(mundo, faccion, [lugares[2], lugares[3]])
	assert nueva is not None and nueva.origen_faccion == faccion.id and nueva.id != faccion.id
	assert len(p.asentamientos) == 4 and len({a.id for a in p.asentamientos.values()}) == 4
	assert sorted(a.id for a in p.asentamientos_de(nueva.id)) == sorted([lugares[2].id, lugares[3].id])
	assert len(p.asentamientos_de(faccion.id)) == 2
	assert sum(a.cohortes.total() for a in p.asentamientos.values()) == pytest.approx(poblacion)
	assert faccion.tesoro + nueva.tesoro == pytest.approx(tesoro)
	assert faccion.deuda + nueva.deuda == pytest.approx(deuda)
	assert p.rutas["r1"].faccion == nueva.id and p.rutas["r2"].interrumpida_por == "secesion"
	assert p.ejercitos["e1"].faccion == nueva.id
	assert nueva.tecnologias["escritura"] is not faccion.tecnologias["escritura"]
	assert nueva.capital in (lugares[2].id, lugares[3].id) and faccion.capital == lugares[0].id
	assert comun.relacion(mundo, faccion.id, nueva.id).contacto and not comun.en_guerra(mundo, faccion.id, nueva.id)
	# No puede irse todo el país, ni asentamientos ajenos.
	assert politica.secesion(mundo, faccion, p.asentamientos_de(faccion.id)) is None
	assert politica.secesion(mundo, faccion, [lugares[2]]) is None


def test_el_descontento_ignorado_acaba_en_secesion_o_golpe(contenido):
	mundo, faccion, lugares = _pais(contenido, asentamientos=5, semilla=7)
	faccion.gobierno = "imperio"
	faccion.legitimidad = 0.1
	faccion.estabilidad = 0.2
	for lugar in lugares:
		lugar.bienestar = 0.05
		lugar.desigualdad = 0.9
	total = len(mundo.partida.asentamientos)
	gobierno = faccion.gobierno
	for _ in range(80):
		mundo.partida.turno += 1
		modificadores.turno(mundo)
		politica.turno(mundo)
		if len(mundo.partida.facciones) > 1 or faccion.gobierno != gobierno:
			break
	assert len(mundo.partida.facciones) > 1 or faccion.gobierno != gobierno
	assert len(mundo.partida.asentamientos) == total
	tipos = {h.tipo for h in mundo.partida.historia}
	assert tipos & {"revuelta", "protesta"} and tipos & {"secesion", "golpe"}


def test_reprimir_negociar_y_reformar(contenido):
	mundo, faccion, lugares = _pais(contenido)
	faccion.gobierno = "monarquia"
	politica.turno(mundo)
	assert not _orden(mundo, "reprimir", asentamiento=lugares[0].id).ok
	lugares[0].descontento = 0.9
	legitimidad = faccion.legitimidad
	assert _orden(mundo, "reprimir", asentamiento=lugares[0].id).ok
	assert lugares[0].descontento == pytest.approx(0.6) and faccion.legitimidad < legitimidad
	grupo = faccion.grupos["campesinos"]
	grupo.satisfaccion, grupo.radicalizacion = 0.2, 0.8
	tesoro = faccion.tesoro
	assert _orden(mundo, "negociar_con_grupo", grupo="campesinos").ok
	assert faccion.tesoro < tesoro and grupo.radicalizacion < 0.8
	faccion.tesoro = 0.0
	sin_dinero = _orden(mundo, "negociar_con_grupo", grupo="campesinos")
	assert not sin_dinero.ok and "coste" in sin_dinero.huecos
	nobleza = faccion.grupos["nobleza"].satisfaccion
	assert _orden(mundo, "reformar", grupo="campesinos").ok
	assert grupo.radicalizacion == 0.0 and faccion.grupos["nobleza"].satisfaccion < nobleza
	assert not _orden(mundo, "reformar", grupo="marcianos").ok


def test_elecciones_y_sucesion_hereditaria(contenido):
	mundo, faccion, _ = _pais(contenido, era="industrial")
	_con_tecs(faccion, "codigo_legal", "constitucionalismo", "prensa_masas")
	assert _orden(mundo, "adoptar_gobierno", gobierno="monarquia").ok
	assert not _orden(mundo, "convocar_elecciones").ok
	primero = faccion.gobernante
	mundo.partida.turno = faccion.turno_sucesion
	politica.turno(mundo)
	assert faccion.gobernante and faccion.gobernante != primero
	assert any(h.tipo == "sucesion" for h in mundo.partida.historia)
	faccion.banderas.pop("transicion_hasta", None)
	assert _orden(mundo, "adoptar_gobierno", gobierno="democracia_liberal").ok
	politica.turno(mundo)
	resultado = _orden(mundo, "convocar_elecciones")
	assert resultado.ok and faccion.banderas["tendencia"] in faccion.grupos
	periodo = contenido.uno("gobiernos", "democracia_liberal")["periodo_electoral"]
	assert faccion.turno_sucesion == mundo.partida.turno + periodo
	elecciones = sum(1 for h in mundo.partida.historia if h.tipo == "eleccion")
	mundo.partida.turno += periodo
	politica.turno(mundo)
	assert sum(1 for h in mundo.partida.historia if h.tipo == "eleccion") == elecciones + 1


def test_exilio_reconstruccion_y_desaparicion(contenido):
	mundo, faccion, lugares = _pais(contenido, asentamientos=1)
	otra, refugio = crear_faccion_con_asentamiento(mundo, jugador=False)
	mundo.partida.naves["n1"] = E.Nave(id="n1", faccion=faccion.id, pasajeros=200.0)
	lugares[0].abandonado = True
	politica.turno(mundo)
	assert faccion.viva and faccion.exiliada
	# Una derrota local no es el final: con un hogar nuevo, se reconstruye.
	comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:9", CUERPO, 200.0)
	politica.turno(mundo)
	assert faccion.viva and not faccion.exiliada
	assert {"exilio", "reconstruccion"} <= {h.tipo for h in mundo.partida.historia}
	refugio.abandonado = True
	politica.turno(mundo)
	assert not otra.viva
	historia = len(mundo.partida.historia)
	politica.turno(mundo)
	assert len(mundo.partida.historia) == historia


def test_gobiernos_disponibles_explica_lo_que_falta(contenido):
	mundo, faccion, _ = _pais(contenido)
	lista = {g["id"]: g for g in politica.gobiernos_disponibles(mundo, faccion)}
	assert len(lista) == len(contenido.de("gobiernos"))
	assert lista["feudalismo"]["puede"] and lista["jefatura_tribal"]["puede"]
	assert not lista["monarquia"]["puede"] and lista["monarquia"]["faltan"][0]["huecos"]["tec"] == "Código legal"
	assert not lista["consenso_posbiologico"]["puede"]


def test_determinista_con_la_misma_semilla(contenido):
	huellas = []
	for _ in range(2):
		mundo, faccion, lugares = _pais(contenido, asentamientos=4, semilla=42)
		faccion.gobierno = "republica_aristocratica"
		lugares[1].bienestar = 0.1
		for _ in range(50):
			mundo.partida.turno += 1
			modificadores.turno(mundo)
			politica.turno(mundo)
		huellas.append(persistencia.huella(mundo.partida))
	assert huellas[0] == huellas[1]
