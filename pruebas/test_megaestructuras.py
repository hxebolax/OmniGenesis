"""Pruebas de megaestructuras: requisitos, fases con materiales reales, incidentes, mantenimiento y efectos."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import megaestructuras

from . import ayudas_espacio as A

SIN_RIESGO = {"megaestructuras": {"factor_riesgo": 0.0}}


def _iniciar(mundo, capital, tipo="ascensor_espacial"):
	return megaestructuras.ORDENES["iniciar_megaproyecto"](mundo, {"megaestructura": tipo, "asentamiento": capital.id})


def _turnos(mundo, cantidad):
	for _ in range(cantidad):
		mundo.partida.turno += 1
		megaestructuras.turno(mundo)


def test_requisitos_se_explican(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="orbital", tecs=False)
	rechazo = _iniciar(mundo, capital)
	assert not rechazo.ok and len(rechazo.datos["faltas"]) == 2
	catalogo = {m["id"]: m for m in megaestructuras.megaproyectos_disponibles(mundo, faccion)}
	assert not catalogo["ascensor_espacial"]["disponible"] and catalogo["ascensor_espacial"]["fases"] == 3
	assert catalogo["ascensor_espacial"]["coste_total"]["aleaciones"] == 1400
	assert mundo.partida.megaproyectos == {}


def test_lo_especulativo_se_distingue_y_solo_se_construye_en_ficcion(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica", modo="simplificada")
	catalogo = {m["id"]: m for m in megaestructuras.megaproyectos_disponibles(mundo, faccion)}
	assert catalogo["esfera_dyson"]["especulativa"] and not catalogo["enjambre_dyson"]["especulativa"]
	assert not catalogo["esfera_dyson"]["disponible"] and catalogo["enjambre_dyson"]["disponible"]
	rechazo = _iniciar(mundo, capital, "esfera_dyson")
	assert not rechazo.ok and "especulativa" in rechazo.mensaje
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica", modo="ficcion")
	assert _iniciar(mundo, capital, "esfera_dyson").ok


def test_las_fases_gastan_materiales_reales_y_al_terminar_dan_efectos(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_RIESGO)
	antes = dict(capital.inventario)
	orden = _iniciar(mundo, capital)
	assert orden.ok and not _iniciar(mundo, capital).ok
	proyecto = mundo.partida.megaproyectos[orden.datos["megaproyecto"]]
	assert proyecto.lugar == capital.cuerpo
	_turnos(mundo, 8)
	assert proyecto.fase == 1 and not proyecto.terminado
	assert antes["aleaciones"] - capital.inventario["aleaciones"] == pytest.approx(800.0)
	assert antes["componentes"] - capital.inventario["componentes"] == pytest.approx(200.0)
	assert megaestructuras.efectos_de(mundo, faccion) == {}
	_turnos(mundo, 18)
	assert proyecto.terminado and faccion.banderas["megaestructura:ascensor_espacial"]
	assert antes["aleaciones"] - capital.inventario["aleaciones"] == pytest.approx(1400.0)
	assert proyecto.pagado["nanomateriales"] == pytest.approx(400.0)
	assert megaestructuras.efectos_de(mundo, faccion)["capacidad_lanzamiento"] == pytest.approx(3.0)
	assert megaestructuras.efectos_parciales_de(mundo, faccion) == {}
	assert any("exige mantenimiento" in t for t in A.textos(mundo.partida.avisos))


def test_la_obra_se_para_si_falta_material_y_dice_cual(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_RIESGO)
	capital.inventario["componentes"] = 50.0
	orden = _iniciar(mundo, capital)
	proyecto = mundo.partida.megaproyectos[orden.datos["megaproyecto"]]
	_turnos(mundo, 6)
	estado = megaestructuras.estado_megaproyecto(mundo, proyecto.id)
	assert estado["fase"] == 0 and estado["progreso"] == pytest.approx(0.25)
	assert "omponentes" in estado["parado_por"]
	assert capital.inventario.get("componentes", 0.0) == pytest.approx(0.0, abs=1e-6)
	assert any("están paradas" in t for t in A.textos(mundo.partida.avisos))
	capital.inventario["componentes"] = 10000.0
	_turnos(mundo, 6)
	assert proyecto.fase == 1


def test_efectos_parciales_por_fase(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica", ajustes=SIN_RIESGO)
	orden = _iniciar(mundo, capital, "enjambre_dyson")
	proyecto = mundo.partida.megaproyectos[orden.datos["megaproyecto"]]
	assert proyecto.lugar == "sis:0:0"
	_turnos(mundo, 15)
	assert proyecto.fase == 1
	assert megaestructuras.efectos_de(mundo, faccion)["produccion_energia"] == pytest.approx(1.0)
	assert megaestructuras.efectos_parciales_de(mundo, faccion)["produccion_energia"] == pytest.approx(1.0)
	assert "efectos_parciales" not in megaestructuras.efectos_de(mundo, faccion)


def test_incidentes_pierden_trabajo_y_quedan_registrados(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes={"megaestructuras": {"factor_riesgo": 1000.0}})
	orden = _iniciar(mundo, capital)
	proyecto = mundo.partida.megaproyectos[orden.datos["megaproyecto"]]
	_turnos(mundo, 5)
	assert proyecto.incidentes == 5 and proyecto.fase == 0 and proyecto.progreso < 0.2
	assert all(valor >= 0 for valor in proyecto.pagado.values())
	assert sum(1 for h in mundo.partida.historia if h.tipo == "megaestructura" and "Incidente" in h.texto) == 5


def test_sin_mantenimiento_se_deteriora_y_deja_de_rendir(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_RIESGO)
	orden = _iniciar(mundo, capital)
	proyecto = mundo.partida.megaproyectos[orden.datos["megaproyecto"]]
	_turnos(mundo, 26)
	assert proyecto.terminado and proyecto.condicion == 1.0
	nanomateriales = capital.inventario["nanomateriales"]
	_turnos(mundo, 1)
	assert nanomateriales - capital.inventario["nanomateriales"] == pytest.approx(2.0)
	capital.inventario["nanomateriales"] = 0.0
	_turnos(mundo, 10)
	assert proyecto.condicion == pytest.approx(0.8)
	assert megaestructuras.efectos_de(mundo, faccion)["capacidad_lanzamiento"] == pytest.approx(2.4)
	_turnos(mundo, 31)
	assert megaestructuras.rendimiento(mundo, proyecto) == 0.0 and megaestructuras.efectos_de(mundo, faccion) == {}
	assert any("fuera de servicio" in t for t in A.textos(mundo.partida.avisos))
	capital.inventario["nanomateriales"] = 1000.0
	_turnos(mundo, 5)
	assert proyecto.condicion > 0.2 and megaestructuras.rendimiento(mundo, proyecto) > 0


def test_pausar_reanudar_y_desmantelar(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_RIESGO)
	orden = _iniciar(mundo, capital)
	proyecto = mundo.partida.megaproyectos[orden.datos["megaproyecto"]]
	_turnos(mundo, 4)
	assert megaestructuras.ORDENES["pausar_megaproyecto"](mundo, {"megaproyecto": proyecto.id}).ok
	aleaciones = capital.inventario["aleaciones"]
	_turnos(mundo, 3)
	assert capital.inventario["aleaciones"] == aleaciones and proyecto.progreso == pytest.approx(0.5)
	assert megaestructuras.ORDENES["reanudar_megaproyecto"](mundo, {"megaproyecto": proyecto.id}).ok
	_turnos(mundo, 1)
	assert proyecto.progreso == pytest.approx(0.625)
	pagado = proyecto.pagado["aleaciones"]
	assert megaestructuras.ORDENES["desmantelar_megaestructura"](mundo, {"megaproyecto": proyecto.id}).ok
	assert capital.inventario["aleaciones"] == pytest.approx(aleaciones - 100.0 + pagado * 0.3)
	assert mundo.partida.megaproyectos == {}


def test_sin_personal_la_obra_va_mas_lenta(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_RIESGO, poblacion=2000.0)
	orden = _iniciar(mundo, capital)
	proyecto = mundo.partida.megaproyectos[orden.datos["megaproyecto"]]
	_turnos(mundo, 8)
	# Con 1.100 adultos solo se cubren 220 de los 500 puestos que pide la fase.
	assert proyecto.fase == 0 and proyecto.progreso == pytest.approx(8 * 0.125 * 220 / 500)


def test_megaproyecto_ajeno_no_se_toca(monkeypatch, contenido):
	from omnigenesis.nucleo import comun
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_RIESGO)
	orden = _iniciar(mundo, capital)
	otra = comun.crear_faccion(mundo, nombre="Velari", era="interplanetaria")
	rechazo = megaestructuras.ORDENES["desmantelar_megaestructura"](mundo, {"megaproyecto": orden.datos["megaproyecto"], "faccion": otra.id})
	assert not rechazo.ok and len(mundo.partida.megaproyectos) == 1
	assert isinstance(mundo.partida.megaproyectos[orden.datos["megaproyecto"]], E.Megaproyecto)
