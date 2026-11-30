"""Pruebas de logística: rutas, tránsito, interrupciones, tratados y el criterio A (colonia y suministros)."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import economia as ECO
from omnigenesis.nucleo.sistemas import infraestructura as INF
from omnigenesis.nucleo.sistemas import logistica as LOG
from omnigenesis.nucleo.sistemas import poblacion as POB

from .conftest import CUERPO, crear_faccion_con_asentamiento, crear_habitat, crear_mundo


def paso(mundo, turnos=1):
	"""Un turno completo de los cuatro sistemas del bloque."""
	for _ in range(turnos):
		mundo.partida.turno += 1
		POB.turno(mundo)
		ECO.turno(mundo)
		INF.turno(mundo)
		LOG.turno(mundo)


def _colonia(contenido):
	"""Una capital con excedentes y una colonia en un lugar inhóspito que depende de ella."""
	mundo = crear_mundo(contenido)
	faccion, capital = crear_faccion_con_asentamiento(mundo, poblacion=3000, era="antigua", inventario={"alimento": 40000.0, "agua": 40000.0, "ropa": 3000.0, "herramientas": 2000.0})
	capital.edificios.update({"calzada": E.Edificado(cantidad=1), "casa_piedra": E.Edificado(cantidad=20), "granja": E.Edificado(cantidad=70)})  # granjas de sobra: con la natalidad actual la capital crece deprisa
	colonia = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:7", CUERPO, 200, "colonia", inventario={"alimento": 300.0, "agua": 200.0, "arcilla": 4000.0, "madera": 2000.0})
	# Región yerma y ambiente hostil: allí no se puede recoger nada y hace falta soporte vital.
	crear_habitat(mundo, colonia.region)
	colonia.soporte_vital = 0.0
	colonia.edificios.update({"calzada": E.Edificado(cantidad=1), "domo_habitat": E.Edificado(cantidad=1), "parque_solar": E.Edificado(cantidad=1), "alfar": E.Edificado(cantidad=8)})
	resultado = LOG.ORDENES["crear_ruta"](mundo, {"origen": capital.id, "destino": colonia.id})
	assert resultado.ok, resultado.mensaje
	return mundo, faccion, capital, colonia, mundo.partida.rutas[resultado.datos["ruta"]]


def test_criterio_a_colonia_ruta_interrumpida_y_recuperacion(contenido):
	mundo, _faccion, capital, colonia, ruta = _colonia(contenido)
	# 1. Con la ruta abierta la colonia consume suministros, produce bienes y comercia.
	llevado: dict[str, float] = {}
	traido = 0.0
	for _ in range(12):
		paso(mundo)
		for recurso in ("alimento", "agua"):
			llevado[recurso] = llevado.get(recurso, 0.0) + colonia.flujos.get(recurso, {}).get("importado", 0.0)
		traido += capital.flujos.get("bienes", {}).get("importado", 0.0)
	assert llevado["alimento"] > 500 and llevado["agua"] > 100
	assert colonia.flujos["alimento"]["consumido"] > 0 and colonia.flujos["bienes"]["producido"] > 0
	assert traido > 0, "la colonia no ha vendido sus bienes a la capital"
	assert colonia.cobertura["alimento"] == pytest.approx(1.0) and not colonia.carencias.get("alimento")
	assert colonia.turnos_sin_suministro == 0 and colonia.autonomia < 0.2
	poblacion_antes = colonia.cohortes.total()
	# 2. Se interrumpe la ruta: se agotan las reservas y llegan las consecuencias, con su explicación.
	LOG.interrumpir(mundo, ruta, "bloqueo")
	paso(mundo, 14)
	assert colonia.carencias["alimento"] > 0 and colonia.carencias["agua"] > 0
	assert colonia.causas["alimento"] == f"ruta_interrumpida:{ruta.id}"
	assert colonia.turnos_sin_suministro >= 5
	assert colonia.cohortes.total() < poblacion_antes * 0.9
	assert not ruta.movido_ultimo
	avisos = [a for a in mundo.partida.avisos if a.categoria == "logistica"]
	assert any("interrumpida" in a.texto and "bloqueo" in a.texto and a.lugar == colonia.id for a in avisos)
	assert any("Restablecerla" in a.texto for a in avisos)
	explicacion = ECO.explicar_deficit(mundo, colonia.id, "alimento")
	assert explicacion["deficit"] > 0
	assert any("Restablece las rutas" in plantilla for plantilla, _h in explicacion["herramientas"])
	assert any("interrumpida" in plantilla for plantilla, _h in LOG.explicar_ruta(mundo, ruta.id))
	assert not colonia.abandonado
	hundida = colonia.cohortes.total()
	# 3. Se restablece: vuelven los suministros y la colonia se recupera.
	assert LOG.ORDENES["restablecer_ruta"](mundo, {"ruta": ruta.id}).ok
	paso(mundo, 12)
	assert colonia.cobertura["alimento"] == pytest.approx(1.0) and colonia.cobertura["agua"] == pytest.approx(1.0)
	assert not colonia.carencias.get("alimento") and colonia.turnos_sin_suministro == 0
	paso(mundo, 40)
	assert colonia.cohortes.total() > hundida
	assert colonia.salud > 0.5


def test_mercancia_en_transito_ni_se_duplica_ni_se_pierde(contenido):
	mundo = crear_mundo(contenido)
	faccion, origen = crear_faccion_con_asentamiento(mundo, poblacion=1000, era="interplanetaria", inventario={"combustible": 500.0, "metales": 300.0})
	destino = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:4:0", "cue:0:0:4", 500, "colonia")
	for lugar in (origen, destino):
		lugar.edificios["puerto_espacial"] = E.Edificado(cantidad=1)
	resultado = LOG.ORDENES["crear_ruta"](mundo, {"origen": origen.id, "destino": destino.id, "carga": {"metales": 100}})
	assert resultado.ok, resultado.mensaje
	ruta = mundo.partida.rutas[resultado.datos["ruta"]]
	assert ruta.tipo == "interplanetaria" and ruta.turnos_viaje >= 1 and not ruta.automatica
	ruta.capacidad = 1000.0
	enviado = LOG.enviar(mundo, ruta, origen, destino, "metales", 100.0)
	assert enviado == pytest.approx(100.0)
	assert origen.inventario["metales"] == pytest.approx(200.0)
	assert destino.inventario.get("metales", 0.0) == 0.0
	assert ECO.balance_global(mundo)["metales"]["en_transito"] == pytest.approx(100.0)
	llega = int(ruta.en_transito[0]["llega"])
	mundo.partida.turno = llega - 1
	LOG._entregar(mundo, ruta)
	assert destino.inventario.get("metales", 0.0) == 0.0
	mundo.partida.turno = llega
	LOG._entregar(mundo, ruta)
	assert destino.inventario["metales"] == pytest.approx(100.0) and not ruta.en_transito
	# Una ruta interrumpida retiene lo que lleva; al cerrarla se entrega.
	LOG.enviar(mundo, ruta, origen, destino, "metales", 50.0)
	LOG.interrumpir(mundo, ruta, "crisis")
	mundo.partida.turno += 30
	LOG.turno(mundo)
	assert destino.inventario["metales"] == pytest.approx(100.0)
	assert sum(float(e["cantidad"]) for e in ruta.en_transito) == pytest.approx(50.0)
	assert LOG.ORDENES["cerrar_ruta"](mundo, {"ruta": ruta.id}).ok
	assert destino.inventario["metales"] == pytest.approx(150.0)
	assert origen.inventario["metales"] + destino.inventario["metales"] == pytest.approx(300.0)


def test_sin_combustible_no_hay_transporte_espacial(contenido):
	mundo = crear_mundo(contenido)
	faccion, origen = crear_faccion_con_asentamiento(mundo, poblacion=1000, era="interplanetaria", inventario={"metales": 300.0})
	destino = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:4:0", "cue:0:0:4", 500, "colonia")
	for lugar in (origen, destino):
		lugar.edificios["puerto_espacial"] = E.Edificado(cantidad=1, rendimiento=1.0)
	ruta = mundo.partida.rutas[LOG.ORDENES["crear_ruta"](mundo, {"origen": origen.id, "destino": destino.id, "carga": {"metales": 100}}).datos["ruta"]]
	mundo.partida.turno += 1
	LOG.turno(mundo)
	assert ruta.interrumpida_por == "combustible" and origen.inventario["metales"] == pytest.approx(300.0)
	assert not LOG.ORDENES["restablecer_ruta"](mundo, {"ruta": ruta.id}).ok
	origen.inventario["combustible"] = 100.0
	mundo.partida.turno += 1
	LOG.turno(mundo)
	assert not ruta.interrumpida_por
	assert origen.inventario["metales"] == pytest.approx(200.0)
	assert origen.inventario["combustible"] == pytest.approx(100.0 - 100 * LOG.COMBUSTIBLE["interplanetaria"])


def _dos_facciones(contenido):
	mundo = crear_mundo(contenido)
	a, ciudad_a = crear_faccion_con_asentamiento(mundo, poblacion=2000, era="antigua", inventario={"alimento": 30000.0, "agua": 30000.0})
	b, ciudad_b = crear_faccion_con_asentamiento(mundo, poblacion=2000, era="antigua", jugador=False, region="reg:0:0:2:3", inventario={"agua": 30000.0})
	for ciudad in (ciudad_a, ciudad_b):
		ciudad.edificios["calzada"] = E.Edificado(cantidad=1)
		crear_habitat(mundo, ciudad.region)
	a.tesoro = 0.0
	b.tesoro = 5000.0
	tratado = E.Tratado(id="tra1", tipo="comercio", partes=[a.id, b.id])
	mundo.partida.tratados[tratado.id] = tratado
	return mundo, a, b, ciudad_a, ciudad_b, tratado


def test_comercio_entre_facciones_con_tratado_y_ruptura(contenido):
	"""Lado logístico del criterio E: el tratado permite el comercio y romperlo lo corta."""
	mundo, a, b, ciudad_a, ciudad_b, tratado = _dos_facciones(contenido)
	sin_tratado = LOG.ORDENES["crear_ruta"](mundo, {"origen": ciudad_a.id, "destino": ciudad_b.id})
	assert not sin_tratado.ok and "tratado" in sin_tratado.mensaje
	resultado = LOG.ORDENES["crear_ruta"](mundo, {"origen": ciudad_a.id, "destino": ciudad_b.id, "tratado": tratado.id})
	assert resultado.ok, resultado.mensaje
	ruta = mundo.partida.rutas[resultado.datos["ruta"]]
	paso(mundo, 4)
	# B pasa hambre, A tiene de sobra: A vende y B paga.
	assert ciudad_b.flujos["alimento"]["importado"] > 0
	assert a.ingresos_ultimo["exportaciones"] > 0 and b.gastos_ultimo["importaciones"] == pytest.approx(a.ingresos_ultimo["exportaciones"])
	assert b.tesoro < 5000.0
	# Guerra: la ruta se interrumpe sola y vuelve con la paz.
	comun.relacion(mundo, a.id, b.id).en_guerra = True
	comun.relacion(mundo, b.id, a.id).en_guerra = True
	paso(mundo)
	assert ruta.interrumpida_por == "guerra" and not ruta.movido_ultimo
	assert not LOG.ORDENES["restablecer_ruta"](mundo, {"ruta": ruta.id}).ok
	comun.relacion(mundo, a.id, b.id).en_guerra = False
	comun.relacion(mundo, b.id, a.id).en_guerra = False
	paso(mundo)
	assert not ruta.interrumpida_por and ruta.movido_ultimo
	# Se rompe el tratado: la ruta se cierra y queda dicho.
	tratado.vigente = False
	tratado.roto_por = b.id
	paso(mundo)
	assert not ruta.activa and ruta.interrumpida_por == "tratado"
	assert any("tratado" in a_.texto for a_ in mundo.partida.avisos)
	importado = ciudad_b.flujos.get("alimento", {}).get("importado", 0.0)
	paso(mundo)
	assert ciudad_b.flujos.get("alimento", {}).get("importado", 0.0) == 0.0 or importado == 0.0
	assert LOG.rutas_de(mundo, a.id) == [] and len(LOG.rutas_de(mundo, a.id, cerradas=True)) == 1


def test_quien_no_puede_pagar_no_compra(contenido):
	mundo, a, b, ciudad_a, ciudad_b, tratado = _dos_facciones(contenido)
	b.tesoro = 0.0
	assert LOG.ORDENES["crear_ruta"](mundo, {"origen": ciudad_a.id, "destino": ciudad_b.id, "tratado": tratado.id}).ok
	b.impuestos = 0.0
	LOG.turno(mundo)
	assert ciudad_b.inventario.get("alimento", 0.0) == 0.0
	assert a.tesoro == 0.0


def test_crear_ruta_rechazos_y_ordenes(contenido):
	mundo = crear_mundo(contenido)
	faccion, a = crear_faccion_con_asentamiento(mundo, poblacion=500, era="antigua")
	b = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", CUERPO, 500)
	lejos = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:5:0", "cue:0:0:5", 500, "colonia")
	otra_estrella = comun.fundar_asentamiento(mundo, faccion, "reg:0:9:1:0", "cue:0:9:1", 500, "colonia")
	assert LOG.tipo_natural(mundo, a, lejos) == "interplanetaria" and LOG.tipo_natural(mundo, a, otra_estrella) == "interestelar"
	assert not LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": a.id}).ok
	assert not LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": "nada"}).ok
	assert not LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": lejos.id}).ok  # sin puerto espacial
	assert not LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": b.id, "tipo": "maritima"}).ok  # sin puerto
	assert not LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": b.id, "tipo": "interestelar"}).ok
	assert not LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": b.id, "carga": {"energia": 5}}).ok
	creada = LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": b.id})
	assert creada.ok and creada.huecos["n"] > 0  # a pie, con porteadores
	assert not LOG.ORDENES["crear_ruta"](mundo, {"origen": a.id, "destino": b.id}).ok  # repetida
	ruta = creada.datos["ruta"]
	assert LOG.ORDENES["fijar_carga_ruta"](mundo, {"ruta": ruta, "carga": {"madera": 3}}).ok
	assert not mundo.partida.rutas[ruta].automatica
	assert not LOG.ORDENES["fijar_carga_ruta"](mundo, {"ruta": ruta, "carga": {"conocimiento": 3}}).ok
	assert LOG.ORDENES["fijar_carga_ruta"](mundo, {"ruta": ruta, "carga": {}}).ok and mundo.partida.rutas[ruta].automatica
	assert LOG.ORDENES["interrumpir_ruta"](mundo, {"ruta": ruta}).ok
	assert not LOG.ORDENES["interrumpir_ruta"](mundo, {"ruta": ruta}).ok
	assert LOG.ORDENES["restablecer_ruta"](mundo, {"ruta": ruta}).ok
	assert not LOG.ORDENES["restablecer_ruta"](mundo, {"ruta": ruta}).ok
	otra, _ajeno = crear_faccion_con_asentamiento(mundo, poblacion=100, jugador=False, region="reg:0:0:2:8")
	assert not LOG.ORDENES["cerrar_ruta"](mundo, {"ruta": ruta, "faccion": otra.id}).ok
	# Si un extremo se abandona, la ruta se cierra sola sin romper el turno.
	b.abandonado = True
	LOG.turno(mundo)
	assert not mundo.partida.rutas[ruta].activa
	assert not LOG.ORDENES["cerrar_ruta"](mundo, {"ruta": ruta}).ok
	assert LOG.explicar_ruta(mundo, "nada") == []
	assert any("cerrada" in plantilla for plantilla, _h in LOG.explicar_ruta(mundo, ruta))
