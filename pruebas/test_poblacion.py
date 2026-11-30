"""Pruebas de población: demografía, carencias, migración y órdenes."""

from __future__ import annotations

import math

import pytest

from omnigenesis.nucleo import comun
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import poblacion as POB

from .conftest import CUERPO, crear_faccion_con_asentamiento, crear_habitat, crear_mundo


def _abastecer(asentamiento, turnos=1):
	"""Deja en el almacén lo que la población va a pedir, para aislar la demografía."""
	total = asentamiento.cohortes.total()
	asentamiento.inventario["alimento"] = total * 0.5 * turnos + 1
	asentamiento.inventario["agua"] = total * 0.3 * turnos + 1
	asentamiento.inventario["ropa"] = total * 0.05 * turnos + 1


def test_con_alimento_y_vivienda_la_poblacion_crece(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=100, era="primitiva")
	lugar.edificios["choza"] = E.Edificado(cantidad=20)
	for _ in range(40):
		_abastecer(lugar)
		POB.turno(mundo)
	assert lugar.cohortes.total() > 115
	assert not lugar.carencias
	assert lugar.cobertura["alimento"] == pytest.approx(1.0)


def test_el_hambre_reduce_la_poblacion_y_se_explica(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=500, era="primitiva")
	lugar.inventario["agua"] = 1e6
	inicial = lugar.cohortes.total()
	for _ in range(10):
		POB.turno(mundo)
	assert lugar.cohortes.total() < inicial * 0.9
	assert lugar.carencias["alimento"] > 0
	assert lugar.causas["alimento"] == "sin_existencias"
	assert any("escasez" in a.texto for a in mundo.partida.avisos)
	frases = POB.explicar_crecimiento(mundo, lugar.id)
	assert any("alimento" in plantilla for plantilla, _huecos in frases)


def test_sin_gente_el_asentamiento_se_abandona_y_nada_es_negativo(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=3, era="primitiva")
	for _ in range(60):
		POB.turno(mundo)
	assert lugar.abandonado
	assert lugar.cohortes.total() == 0
	for cohorte in (lugar.cohortes.jovenes, lugar.cohortes.adultos, lugar.cohortes.mayores):
		assert cohorte >= 0 and not math.isnan(cohorte)
	# Un asentamiento abandonado no rompe los turnos siguientes ni las consultas.
	POB.turno(mundo)
	assert POB.resumen_asentamiento(mundo, lugar.id)["abandonado"]
	assert POB.explicar_crecimiento(mundo, lugar.id) == []


def test_poblacion_cero_no_divide_por_cero(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=0, era="antigua")
	assert POB.necesidades(mundo, lugar)["alimento"] == 0
	assert POB.tasas(mundo, lugar)["natalidad"] >= 0
	POB.turno(mundo)
	assert lugar.abandonado


def test_mover_poblacion_conserva_y_mezcla_especies(contenido):
	mundo = crear_mundo(contenido)
	faccion, origen = crear_faccion_con_asentamiento(mundo, poblacion=1000)
	destino = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", CUERPO, 1000)
	origen.especies = {"lin1": 1.0}
	destino.especies = {"lin2": 1.0}
	movidos = POB.mover_poblacion(origen, destino, 500)
	assert movidos == pytest.approx(500)
	assert origen.cohortes.total() + destino.cohortes.total() == pytest.approx(2000)
	assert destino.especies["lin1"] == pytest.approx(1 / 3)
	assert POB.mover_poblacion(origen, destino, 1e9) == pytest.approx(500)
	assert origen.cohortes.total() == pytest.approx(0)


def test_la_gente_migra_hacia_donde_se_vive_mejor(contenido):
	mundo = crear_mundo(contenido)
	faccion, bueno = crear_faccion_con_asentamiento(mundo, poblacion=1000, era="primitiva")
	malo = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", CUERPO, 1000)
	for lugar in (bueno, malo):
		lugar.edificios["choza"] = E.Edificado(cantidad=100)
	antes = bueno.cohortes.total() + malo.cohortes.total()
	_abastecer(bueno)
	malo.inventario["agua"] = 1e5
	malo.bienestar = 0.1
	bueno.bienestar = 0.9
	POB._migracion(mundo)
	assert bueno.cohortes.total() > 1000 > malo.cohortes.total()
	assert bueno.cohortes.total() + malo.cohortes.total() == pytest.approx(antes)


def test_un_asentamiento_crece_de_categoria(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=1200, era="antigua")
	lugar.tipo = "campamento"
	_abastecer(lugar)
	POB.turno(mundo)
	assert lugar.tipo == "pueblo"
	estacion = lugar
	estacion.tipo = "estacion"
	_abastecer(estacion)
	POB.turno(mundo)
	assert estacion.tipo == "estacion"


def test_sin_soporte_vital_fuera_de_un_mundo_habitable_se_muere(contenido):
	mundo = crear_mundo(contenido)
	faccion, protegida = crear_faccion_con_asentamiento(mundo, poblacion=300, era="orbital")
	expuesta = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", CUERPO, 300, "estacion")
	protegida.tipo = "estacion"
	for lugar in (protegida, expuesta):
		lugar.soporte_vital = 0.0
		lugar.edificios["bloque_viviendas"] = E.Edificado(cantidad=1)
	protegida.edificios["soporte_vital"] = E.Edificado(cantidad=1)
	for _ in range(8):
		for lugar in (protegida, expuesta):
			_abastecer(lugar)
		POB.turno(mundo)
	assert POB.cobertura_soporte_vital(mundo, protegida) == pytest.approx(1.0)
	assert expuesta.cohortes.total() < protegida.cohortes.total() * 0.8


def test_fundar_asentamiento_saca_colonos_e_inventario_del_origen(contenido):
	mundo = crear_mundo(contenido)
	faccion, origen = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", inventario={"alimento": 100.0})
	crear_habitat(mundo, origen.region, vecinos=["reg:0:0:2:1"])
	crear_habitat(mundo, "reg:0:0:2:1", vecinos=[origen.region])
	crear_habitat(mundo, "reg:0:0:2:9")
	orden = {"tipo": "fundar_asentamiento", "origen": origen.id, "region": "reg:0:0:2:1", "poblacion": 60, "inventario": {"alimento": 40}}
	resultado = POB.ORDENES["fundar_asentamiento"](mundo, orden)
	assert resultado.ok
	nuevo = mundo.partida.asentamientos[resultado.datos["asentamiento"]]
	assert nuevo.cohortes.total() == pytest.approx(60)
	assert origen.cohortes.total() == pytest.approx(240)
	assert nuevo.inventario["alimento"] == pytest.approx(40) and origen.inventario["alimento"] == pytest.approx(60)
	assert nuevo.faccion == faccion.id
	# Rechazos: región ocupada, región no vecina, pocos colonos, sin existencias, origen ajeno.
	assert not POB.ORDENES["fundar_asentamiento"](mundo, orden).ok
	assert not POB.ORDENES["fundar_asentamiento"](mundo, {**orden, "region": "reg:0:0:2:9"}).ok
	assert not POB.ORDENES["fundar_asentamiento"](mundo, {**orden, "region": "reg:0:0:2:9", "poblacion": 5}).ok
	assert not POB.ORDENES["fundar_asentamiento"](mundo, {**orden, "origen": "no_existe"}).ok
	assert origen.cohortes.total() == pytest.approx(240)
	assert origen.inventario["alimento"] == pytest.approx(60)


def test_trasladar_renombrar_y_abandonar(contenido):
	mundo = crear_mundo(contenido)
	faccion, a = crear_faccion_con_asentamiento(mundo, poblacion=400)
	b = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", CUERPO, 100)
	assert POB.ORDENES["trasladar_poblacion"](mundo, {"origen": a.id, "destino": b.id, "cantidad": 150}).ok
	assert a.cohortes.total() == pytest.approx(250) and b.cohortes.total() == pytest.approx(250)
	assert not POB.ORDENES["trasladar_poblacion"](mundo, {"origen": a.id, "destino": b.id, "cantidad": 250}).ok
	assert not POB.ORDENES["trasladar_poblacion"](mundo, {"origen": a.id, "destino": a.id, "cantidad": 10}).ok
	assert POB.ORDENES["renombrar_asentamiento"](mundo, {"asentamiento": a.id, "nombre": "Villa Prueba"}).ok
	assert a.nombre == "Villa Prueba"
	assert not POB.ORDENES["renombrar_asentamiento"](mundo, {"asentamiento": a.id, "nombre": ""}).ok
	assert faccion.capital == a.id
	assert POB.ORDENES["abandonar_asentamiento"](mundo, {"asentamiento": a.id}).ok
	assert a.abandonado and b.cohortes.total() == pytest.approx(500)
	assert faccion.capital == b.id
	# Órdenes sobre lo que ya no existe.
	assert not POB.ORDENES["renombrar_asentamiento"](mundo, {"asentamiento": a.id, "nombre": "X"}).ok
	assert not POB.ORDENES["abandonar_asentamiento"](mundo, {"asentamiento": b.id}).ok
