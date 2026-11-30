"""Pruebas del sistema de modificadores: de dónde sale cada número y que nada se suma a escondidas."""

from __future__ import annotations

import copy

import pytest

from omnigenesis.nucleo import datos
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import modificadores

from .conftest import CUERPO, crear_faccion_con_asentamiento, crear_mundo


def test_gobierno_y_leyes_se_suman_y_se_explican(contenido):
	mundo = crear_mundo(contenido)
	faccion, _ = crear_faccion_con_asentamiento(mundo)
	faccion.gobierno = "monarquia"
	faccion.leyes = ["religion_estatal"]
	modificadores.turno(mundo)
	esperado = contenido.uno("gobiernos", "monarquia")["efectos"]["legitimidad"] + contenido.uno("leyes", "religion_estatal")["efectos"]["legitimidad"]
	assert mundo.mod(faccion, "legitimidad") == pytest.approx(esperado)
	explicacion = modificadores.explicar_modificador(mundo, faccion, "legitimidad")
	assert [nombre for nombre, _ in explicacion] == ["Monarquía", "Religión de Estado"]
	assert sum(valor for _, valor in explicacion) == pytest.approx(esperado)


def test_tecnologia_pesa_segun_su_adopcion_y_no_cuenta_antes_de_producirse(contenido):
	mundo = crear_mundo(contenido)
	faccion, _ = crear_faccion_con_asentamiento(mundo)
	completo = contenido.uno("tecnologias", "escritura")["efectos"]["investigacion"]
	faccion.tecnologias["escritura"] = E.EstadoTec(E.TEC_CONOCIDA, 1.0, 0.0)
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "investigacion") == 0.0
	faccion.tecnologias["escritura"] = E.EstadoTec(E.TEC_PRODUCCION, 1.0, 0.5)
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "investigacion") == pytest.approx(completo * 0.5)
	faccion.tecnologias["escritura"].estado = E.TEC_ADOPTADA
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "investigacion") == pytest.approx(completo)


def test_tecnologia_obsoleta_deja_de_contar(contenido):
	secciones = copy.deepcopy(contenido.secciones)
	secciones["tecnologias"]["vieja"] = {"id": "vieja", "nombre": "Vieja", "era": "antigua", "rama": "ciencia", "tipo": "basica", "coste": 1, "efectos": {"salud": 0.1}}
	secciones["tecnologias"]["nueva"] = {"id": "nueva", "nombre": "Nueva", "era": "antigua", "rama": "ciencia", "tipo": "basica", "coste": 1, "efectos": {"salud": 0.3}, "obsoleta": ["vieja"]}
	mundo = crear_mundo(datos.Contenido(secciones=secciones))
	faccion, _ = crear_faccion_con_asentamiento(mundo)
	faccion.tecnologias["vieja"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	faccion.tecnologias["nueva"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "salud") == pytest.approx(0.3)


def test_rasgos_de_la_especie_con_prefijo_soc(contenido):
	secciones = copy.deepcopy(contenido.secciones)
	secciones.setdefault("rasgos", {})["curiosidad_prueba"] = {"id": "curiosidad_prueba", "nombre": "Curiosidad", "grupo": "mente", "coste_variacion": 1.0,
		"efectos": {"soc_investigacion": 0.05, "cognicion": 1.0}}
	mundo = crear_mundo(datos.Contenido(secciones=secciones))
	faccion, _ = crear_faccion_con_asentamiento(mundo)
	faccion.linaje = "lin1"
	mundo.partida.biosferas[CUERPO] = E.Biosfera(cuerpo=CUERPO, linajes={"lin1": E.Linaje(id="lin1", rasgos={"curiosidad_prueba": 3})})
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "investigacion") == pytest.approx(0.15)
	assert "cognicion" not in faccion.modificadores


def test_bonificacion_de_la_ia_es_visible_y_no_toca_al_jugador(contenido):
	mundo = crear_mundo(contenido)
	jugador, _ = crear_faccion_con_asentamiento(mundo)
	rival, _ = crear_faccion_con_asentamiento(mundo, jugador=False)
	mundo.partida.config.bonificacion_ia = 1.25
	modificadores.turno(mundo)
	assert mundo.mod(jugador, "produccion_industria") == 0.0
	assert mundo.mod(rival, "produccion_industria") == pytest.approx(0.25)
	assert modificadores.explicar_modificador(mundo, rival, "produccion_industria") == [("Bonificación de dificultad de la IA", pytest.approx(0.25))]


def test_megaestructura_crisis_y_temporales(contenido):
	mundo = crear_mundo(contenido)
	faccion, asentamiento = crear_faccion_con_asentamiento(mundo)
	mundo.partida.crisis["c1"] = E.CrisisActiva(id="c1", tipo="sequia", faccion=faccion.id, lugar=asentamiento.id, activa=True, gravedad=1.0, preparacion=0.5)
	modificadores.recalcular(mundo, faccion)
	base = contenido.uno("crisis", "sequia")["efectos"]["produccion_agricultura"]
	assert mundo.mod(faccion, "produccion_agricultura") == pytest.approx(base * (1 - 0.6 * 0.5))
	mundo.partida.crisis["c1"].activa = False
	modificadores.poner_temporal(mundo, faccion, "logistica", 0.2, 2, "Prueba")
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "produccion_agricultura") == 0.0
	assert mundo.mod(faccion, "logistica") == pytest.approx(0.2)
	mundo.partida.turno += 3
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "logistica") == 0.0
	assert "temporales" not in faccion.banderas


def test_faccion_muerta_o_sin_nada_no_rompe(contenido):
	mundo = crear_mundo(contenido)
	faccion, _ = crear_faccion_con_asentamiento(mundo)
	faccion.gobierno = "no_existe"
	faccion.leyes = ["tampoco"]
	faccion.tecnologias["fantasma"] = E.EstadoTec(E.TEC_ADOPTADA)
	modificadores.turno(mundo)
	assert faccion.modificadores == {}
