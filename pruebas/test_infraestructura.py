"""Pruebas de infraestructura: obras, materiales, desgaste, redes y órdenes."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import economia as ECO
from omnigenesis.nucleo.sistemas import infraestructura as INF
from omnigenesis.nucleo.sistemas import poblacion as POB

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo


def paso(mundo, turnos=1):
	"""Un turno de los sistemas de este bloque que intervienen en las obras."""
	for _ in range(turnos):
		mundo.partida.turno += 1
		POB.turno(mundo)
		ECO.turno(mundo)
		INF.turno(mundo)


def _dar_tec(faccion, *tecnologias, estado=E.TEC_PRODUCCION):
	for tecnologia in tecnologias:
		faccion.tecnologias[tecnologia] = E.EstadoTec(estado)


def test_desbloquear_una_tecnologia_no_crea_edificios(contenido):
	"""Criterio B: la tecnología permite encargar; no construye nada sola."""
	mundo = crear_mundo(contenido)
	faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", inventario={"alimento": 5000.0, "agua": 5000.0})
	orden = {"tipo": "construir", "asentamiento": lugar.id, "edificio": "taller_silex"}
	rechazo = INF.ORDENES["construir"](mundo, orden)
	assert not rechazo.ok and "Talla de piedra" in rechazo.huecos["lista"]
	# Conocerla o tener un prototipo no basta: hay que llevarla a producción.
	_dar_tec(faccion, "talla_piedra", estado=E.TEC_PROTOTIPO)
	assert not INF.ORDENES["construir"](mundo, orden).ok
	_dar_tec(faccion, "talla_piedra")
	paso(mundo, 3)
	assert "taller_silex" not in lugar.edificios
	assert not lugar.obras
	aceptada = INF.ORDENES["construir"](mundo, orden)
	assert aceptada.ok and len(lugar.obras) == 1
	assert "taller_silex" not in lugar.edificios


def test_la_obra_avanza_solo_con_materiales_y_manos_reales(contenido):
	mundo = crear_mundo(contenido)
	faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", inventario={"alimento": 9000.0, "agua": 9000.0})
	crear_habitat(mundo, lugar.region)  # Región sin yacimientos: los materiales solo vienen del almacén.
	assert INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	paso(mundo, 4)
	obra = lugar.obras[0]
	assert obra.progreso == 0 and obra.parada_por.startswith("materiales:")
	cola = INF.cola_de_obras(mundo, lugar.id)
	assert "faltan materiales" in cola[0]["motivo"]
	lugar.inventario["madera"] = 15.0
	lugar.inventario["fibras"] = 8.0
	paso(mundo, 6)
	assert lugar.edificios["choza"].cantidad == 1 and not lugar.obras
	assert lugar.inventario.get("madera", 0.0) == pytest.approx(0.0, abs=1e-6)
	assert any("se termina" in a.texto for a in mundo.partida.avisos)
	assert faccion.id == lugar.faccion


def test_obras_simultaneas_compiten_por_los_mismos_materiales(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", inventario={"alimento": 9000.0, "agua": 9000.0})
	crear_habitat(mundo, lugar.region)
	lugar.inventario.update({"madera": 15.0, "fibras": 8.0})
	for _ in range(3):
		assert INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	paso(mundo, 12)
	# Solo había materiales para una: las otras dos siguen esperando.
	assert lugar.edificios["choza"].cantidad == 1
	assert len(lugar.obras) == 2
	assert all(o.parada_por.startswith("materiales:") for o in lugar.obras)


def test_sin_trabajadores_la_obra_se_para(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=100, era="primitiva", inventario={"alimento": 9000.0, "agua": 9000.0, "madera": 50.0, "fibras": 50.0})
	assert INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	assert ECO.ORDENES["fijar_prioridad"](mundo, {"asentamiento": lugar.id, "clave": "construccion", "valor": 0}).ok
	paso(mundo, 5)
	assert lugar.obras[0].progreso == 0 and lugar.obras[0].parada_por == "mano_de_obra"
	assert ECO.ORDENES["fijar_prioridad"](mundo, {"asentamiento": lugar.id, "clave": "construccion", "valor": None}).ok
	paso(mundo, 5)
	assert lugar.edificios["choza"].cantidad == 1


def test_cancelar_priorizar_y_desmantelar(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", inventario={"alimento": 9000.0, "agua": 9000.0, "madera": 200.0, "fibras": 100.0, "piedra": 100.0})
	a = INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).datos["obra"]
	b = INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "casa_consejo"}).datos["obra"]
	assert INF.ORDENES["priorizar_obra"](mundo, {"asentamiento": lugar.id, "obra": b, "posicion": 0}).ok
	assert [o.id for o in lugar.obras] == [b, a]
	paso(mundo, 1)
	obra = next(o for o in lugar.obras if o.id == a)
	pagado = dict(obra.pagado)
	assert pagado["madera"] > 0
	madera = lugar.inventario["madera"]
	assert INF.ORDENES["cancelar_obra"](mundo, {"asentamiento": lugar.id, "obra": a}).ok
	assert lugar.inventario["madera"] == pytest.approx(madera + pagado["madera"] * 0.8)
	assert not INF.ORDENES["cancelar_obra"](mundo, {"asentamiento": lugar.id, "obra": a}).ok
	paso(mundo, 6)
	assert lugar.edificios["casa_consejo"].cantidad == 1
	# Único: no se puede encargar otro.
	assert not INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "casa_consejo"}).ok
	piedra = lugar.inventario.get("piedra", 0.0)
	assert INF.ORDENES["desmantelar"](mundo, {"asentamiento": lugar.id, "edificio": "casa_consejo"}).ok
	assert not INF.ORDENES["desmantelar"](mundo, {"asentamiento": lugar.id, "edificio": "casa_consejo"}).ok
	paso(mundo, 4)
	assert "casa_consejo" not in lugar.edificios
	assert lugar.inventario.get("piedra", 0.0) > piedra


def test_desgaste_reparacion_y_ruina(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="antigua", inventario={"alimento": 90000.0, "agua": 90000.0})
	lugar.edificios["calzada"] = E.Edificado(cantidad=1)
	paso(mundo, 10)
	# La calzada pide piedra para mantenerse; si la hay se conserva.
	assert lugar.edificios["calzada"].condicion > 0.99
	lugar.edificios["choza"] = E.Edificado(cantidad=3, condicion=0.5)
	lugar.inventario.pop("madera", None)
	lugar.inventario.pop("fibras", None)
	sin_material = INF.ORDENES["reparar"](mundo, {"asentamiento": lugar.id, "edificio": "choza"})
	assert not sin_material.ok and "Faltan materiales" in sin_material.mensaje
	lugar.inventario.update({"madera": 100.0, "fibras": 100.0})
	assert INF.ORDENES["reparar"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	assert lugar.edificios["choza"].condicion == 1.0
	assert lugar.inventario["madera"] == pytest.approx(100.0 - 15 * 3 * 0.3 * 0.5)
	assert not INF.ORDENES["reparar"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	lugar.edificios["choza"].condicion = 0.05
	paso(mundo, 1)
	assert lugar.edificios["choza"].cantidad == 2
	assert any("se viene abajo" in a.texto for a in mundo.partida.avisos)


def test_apagar_un_edificio_libera_trabajadores_y_para_la_produccion(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", inventario={"alimento": 9000.0, "agua": 9000.0, "piedra": 500.0, "madera": 500.0})
	lugar.edificios["taller_silex"] = E.Edificado(cantidad=1)
	paso(mundo, 1)
	assert lugar.flujos["herramientas"]["producido"] > 0
	assert INF.ORDENES["activar_edificio"](mundo, {"asentamiento": lugar.id, "edificio": "taller_silex", "activo": False}).ok
	paso(mundo, 1)
	assert "herramientas" not in lugar.flujos or lugar.flujos["herramientas"].get("producido", 0) == 0
	assert lugar.edificios["taller_silex"].causa == "apagado"


def test_red_electrica_reparte_la_escasez_y_explica(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=2000, era="industrial",
		inventario={"alimento": 90000.0, "agua": 90000.0, "carbon": 1e5, "metales": 1e5, "madera": 1e5})
	lugar.edificios["fabrica_bienes"] = E.Edificado(cantidad=5)  # Piden 100 de energía más los hogares.
	paso(mundo, 1)
	assert lugar.edificios["fabrica_bienes"].rendimiento == 0 and lugar.edificios["fabrica_bienes"].causa == "energia"
	lugar.edificios["central_carbon"] = E.Edificado(cantidad=1)
	paso(mundo, 1)
	redes = INF.estado_redes(mundo, lugar.id)
	assert redes["energia"]["cobertura"] == pytest.approx(1.0)
	assert redes["energia"]["redundancia"] == 1
	assert lugar.edificios["fabrica_bienes"].rendimiento > 0.9
	assert redes["transporte"]["terrestre"] > 0


def test_ordenes_sobre_cosas_que_no_existen(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva")
	otra, ajeno = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", jugador=False, region="reg:0:0:2:5")
	assert not INF.ORDENES["construir"](mundo, {"asentamiento": "nada", "edificio": "choza"}).ok
	assert not INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "no_existe"}).ok
	assert not INF.ORDENES["construir"](mundo, {"asentamiento": ajeno.id, "edificio": "choza"}).ok
	assert INF.ORDENES["construir"](mundo, {"asentamiento": ajeno.id, "edificio": "choza", "faccion": otra.id}).ok
	assert not INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "choza", "cantidad": 0}).ok
	assert not INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "granja"}).ok  # era posterior
	assert not INF.ORDENES["reparar"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	assert not INF.ORDENES["desmantelar"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	lugar.abandonado = True
	assert not INF.ORDENES["construir"](mundo, {"asentamiento": lugar.id, "edificio": "choza"}).ok
	assert INF.edificios_disponibles(mundo, "nada") == [] and INF.cola_de_obras(mundo, "nada") == []


def test_edificios_disponibles_dice_que_falta(contenido):
	mundo = crear_mundo(contenido)
	faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="antigua")
	crear_habitat(mundo, lugar.region, yacimientos={"piedra": 10.0})
	_dar_tec(faccion, "mineria")
	filas = {f["id"]: f for f in INF.edificios_disponibles(mundo, lugar.id)}
	assert filas["choza"]["puede"] and filas["choza"]["faltan_materiales"]
	assert not filas["granja"]["puede"] and "producción industrial" in filas["granja"]["motivo"]
	assert filas["cantera"]["puede"]
	assert not filas["mina"]["puede"] and "yacimiento" in filas["mina"]["motivo"]
	assert "central_carbon" not in filas
