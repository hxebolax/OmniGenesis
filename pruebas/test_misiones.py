"""Pruebas de las misiones espaciales: planificación, criterio D, órbita, viaje y fracaso."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import misiones

from . import ayudas_espacio as A

TRIPULADA = {"casco_transbordador": 1, "motor_criogenico": 1, "tanque_criogenico": 2, "paneles_solares": 3, "radiadores": 1, "antena_alta_ganancia": 1,
	"laboratorio_orbital": 1, "soporte_basico": 1}
RELATIVISTA = {"casco_interestelar": 1, "motor_antimateria": 1, "contenedor_antimateria": 1, "reactor_antimateria": 1, "radiadores_avanzados": 1, "antena_alta_ganancia": 1,
	"sensores_largo_alcance": 1, "soporte_regenerativo": 1, "bodega_viveres": 2}
ARCA = {"casco_arca_generacional": 1, "motor_fusion": 2, "tanque_deuterio": 2, "cilindro_habitat": 1, "ecosistema_perpetuo": 1, "modulo_colonial_avanzado": 1,
	"reactor_fusion": 6, "radiadores_gota": 10, "antena_alta_ganancia": 1}
LIMPIADORA = {"casco_sonda": 1, "impulsor_maniobra": 1, "tanque_xenon": 1, "paneles_solares": 1, "antena_baja": 1, "remolque_orbital": 1}


def _motivos(plan):
	return [m["texto"].format(**m["huecos"]) for m in plan["motivos"]]


def _colonia(mundo, faccion, cuerpo="cue:0:0:3", poblacion=500.0):
	A.UniversoDoble().asegurar_biosfera(mundo, cuerpo)
	colonia = comun.fundar_asentamiento(mundo, faccion, cuerpo.replace("cue", "reg") + ":0", cuerpo, poblacion, "colonia", "Avanzada")
	colonia.soporte_vital = 1.0
	return colonia


def test_criterio_d_delta_v_insuficiente_se_explica_y_no_se_lanza(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	sonda = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	plan = misiones.planificar(mundo, faccion, "sonda", [sonda.id], capital.id, "cue:0:0:5")
	assert not plan["viable"]
	falta = next(m for m in plan["motivos"] if m["texto"].startswith("Falta delta-v"))
	assert falta["huecos"]["pedido"] > falta["huecos"]["dado"] > 0
	inventario = dict(capital.inventario)
	rechazo = misiones.ORDENES["lanzar_mision"](mundo, {"mision": "sonda", "naves": [sonda.id], "origen": capital.id, "destino": "cue:0:0:5"})
	assert not rechazo.ok and "delta-v" in rechazo.mensaje
	assert capital.inventario == inventario and mundo.partida.misiones == {} and sonda.mision == ""
	# El mismo diseño sí llega a un mundo cercano.
	assert misiones.planificar(mundo, faccion, "sonda", [sonda.id], capital.id, "cue:0:0:3")["viable"]


def test_criterio_d_autonomia_y_soporte_vital_insuficientes(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	nave = A.nave_con(mundo, faccion, capital.id, TRIPULADA, "exploracion")
	plan = misiones.planificar(mundo, faccion, "exploracion", [nave.id], capital.id, "cue:0:0:5")
	textos = _motivos(plan)
	assert not plan["viable"]
	autonomia = next(m for m in plan["motivos"] if m["texto"].startswith("Autonomía insuficiente"))
	assert autonomia["huecos"]["dura"] > autonomia["huecos"]["aguanta"]
	assert any(t.startswith("Falta delta-v") for t in textos)
	# Con más gente de la que mantiene el soporte vital, tampoco.
	plan = misiones.planificar(mundo, faccion, "exploracion", [nave.id], capital.id, "cue:0:0:3", {"pasajeros": 50})
	assert any("plazas" in t for t in _motivos(plan))


def test_criterio_d_sin_capacidad_para_la_mision(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	sonda = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	plan = misiones.planificar(mundo, faccion, "colonizacion", [sonda.id], capital.id, "cue:0:0:3", {"colonos": 100})
	assert any("módulos de colonización" in t for t in _motivos(plan))
	plan = misiones.planificar(mundo, faccion, "sonda", [sonda.id], capital.id, "cue:0:1:2")
	assert any("viaje interestelar" in t for t in _motivos(plan))
	assert not misiones.planificar(mundo, faccion, "no_existe", [sonda.id], capital.id, "cue:0:0:3")["viable"]


def test_satelite_necesita_plataforma_y_deja_red_y_basura(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="orbital")
	satelite = A.nave_con(mundo, faccion, capital.id, A.SATELITE, "satelite")
	del capital.edificios["prueba_astillero"]
	plan = misiones.planificar(mundo, faccion, "lanzamiento_satelite", [satelite.id], capital.id, capital.cuerpo)
	assert any("plataformas de lanzamiento" in t for t in _motivos(plan))
	capital.edificios["prueba_plataforma"] = E.Edificado(cantidad=1)
	combustible = capital.inventario["combustible"]
	resultado = misiones.ORDENES["lanzar_mision"](mundo, {"mision": "lanzamiento_satelite", "naves": [satelite.id], "origen": capital.id, "destino": capital.cuerpo})
	assert resultado.ok
	assert capital.inventario["combustible"] < combustible
	assert misiones.basura(mundo, capital.cuerpo) == pytest.approx(0.01)
	misiones.turno(mundo)
	orbita = misiones.estado_orbita(mundo, capital.cuerpo)
	assert orbita["satelites"][faccion.id]["n"] == 1 and satelite.id in orbita["naves"]
	assert satelite.mision == "" and satelite.lugar == capital.cuerpo
	efectos = misiones.efectos_de(mundo, faccion)
	assert efectos["comercio_capacidad"] > 0 and efectos["exploracion"] > 0


def test_transporte_conserva_la_carga_y_abastece(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	colonia = _colonia(mundo, faccion)
	carguero = A.nave_con(mundo, faccion, capital.id, A.CARGUERO, "transporte")
	antes = A.total(mundo, "metales")
	gente = A.personas(mundo)
	resultado = misiones.ORDENES["lanzar_mision"](mundo, {"mision": "abastecimiento", "naves": [carguero.id], "origen": capital.id, "destino": colonia.id, "datos": {"carga": {"metales": 100.0}}})
	assert resultado.ok, resultado.mensaje
	assert A.total(mundo, "metales") == pytest.approx(antes)
	assert colonia.inventario.get("metales", 0.0) == 0.0
	for _ in range(resultado.datos["turnos"]):
		misiones.turno(mundo)
	assert colonia.inventario["metales"] == pytest.approx(100.0)
	assert colonia.flujos["metales"]["importado"] == pytest.approx(100.0)
	assert A.total(mundo, "metales") == pytest.approx(antes) and A.personas(mundo) == pytest.approx(gente)
	for _ in range(resultado.datos["turnos_vuelta"]):
		misiones.turno(mundo)
	assert carguero.lugar == capital.id and carguero.mision == ""
	assert carguero.combustible < 1.0
	assert mundo.partida.misiones[resultado.datos["mision"]].estado == "completada"


def test_carga_que_no_cabe_o_que_no_hay_se_rechaza(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	colonia = _colonia(mundo, faccion)
	carguero = A.nave_con(mundo, faccion, capital.id, A.CARGUERO, "transporte")
	plan = misiones.planificar(mundo, faccion, "transporte", [carguero.id], capital.id, colonia.id, {"carga": {"metales": 5000.0}})
	assert any("bodegas" in t for t in _motivos(plan))
	capital.inventario["metales"] = 10.0
	plan = misiones.planificar(mundo, faccion, "transporte", [carguero.id], capital.id, colonia.id, {"carga": {"metales": 100.0}})
	assert any("falta carga" in t for t in _motivos(plan))


def test_ventana_de_transferencia_solo_en_modo_clasico(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, modo="clasica")
	mundo.partida.anio = 1
	sonda = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	espera = misiones.planificar(mundo, faccion, "sonda", [sonda.id], capital.id, "cue:0:0:3")
	assert espera["viable"] and espera["espera"] > 0
	sin_esperar = misiones.planificar(mundo, faccion, "sonda", [sonda.id], capital.id, "cue:0:0:3", {"esperar_ventana": False})
	assert sin_esperar["espera"] == 0 and sin_esperar["dv_pedido"] > espera["dv_pedido"]
	lanzada = misiones.ORDENES["lanzar_mision"](mundo, {"mision": "sonda", "naves": [sonda.id], "origen": capital.id, "destino": "cue:0:0:3"})
	mision = mundo.partida.misiones[lanzada.datos["mision"]]
	assert mision.estado == "preparando"
	# Cancelar antes de salir libera la nave.
	assert misiones.ORDENES["abortar_mision"](mundo, {"mision": mision.id}).ok
	assert sonda.mision == "" and mision.estado == "completada"
	mundo2, faccion2, capital2 = A.montar(monkeypatch, contenido, modo="simplificada")
	mundo2.partida.anio = 1
	sonda2 = A.nave_con(mundo2, faccion2, capital2.id, A.SONDA, "sonda")
	assert misiones.planificar(mundo2, faccion2, "sonda", [sonda2.id], capital2.id, "cue:0:0:3")["espera"] == 0


def test_sin_suministros_la_mision_fracasa_y_deja_restos(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes={"misiones": {"riesgo_base_averia": 0.0, "dv_factor_sistema": 10.0}})
	nave = A.nave_con(mundo, faccion, capital.id, TRIPULADA, "exploracion")
	lanzada = misiones.ORDENES["lanzar_mision"](mundo, {"mision": "exploracion", "naves": [nave.id], "origen": capital.id, "destino": "cue:0:0:3"})
	assert lanzada.ok, lanzada.mensaje
	mision = mundo.partida.misiones[lanzada.datos["mision"]]
	mision.turnos_total = 20
	nave.suministros = 0.0
	primer_aviso = len(mundo.partida.avisos)
	for _ in range(3):
		misiones.turno(mundo)
	assert mision.estado == "fracasada" and nave.id not in mundo.partida.naves
	assert len(mundo.partida.restos) == 1
	assert any("sin suministros" in t for t in A.textos(mundo.partida.avisos[primer_aviso:]))
	assert any("fracasado" in t for t in A.textos(mundo.partida.avisos[primer_aviso:]))


def test_viaje_interestelar_segun_el_modo(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar", modo="simplificada")
	nave = A.nave_con(mundo, faccion, capital.id, RELATIVISTA, "exploracion")
	plan = misiones.planificar(mundo, faccion, "expedicion_interestelar", [nave.id], capital.id, "sis:0:1")
	assert plan["viable"], _motivos(plan)
	# 4 años luz al 40 por ciento de la luz son 10 años: 2 turnos de 5 años.
	assert plan["turnos"] == 2 and plan["ambito"] == "galaxia" and plan["distancia"] == pytest.approx(4.0)
	lanzada = misiones.ORDENES["lanzar_mision"](mundo, {"mision": "expedicion_interestelar", "naves": [nave.id], "origen": capital.id, "destino": "sis:0:1"})
	assert lanzada.ok
	for _ in range(2):
		misiones.turno(mundo)
	assert nave.lugar == "sis:0:1" and faccion.conocido["sis:0:1"] == 3 and faccion.banderas["viaje_interestelar"]
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar", modo="clasica")
	nave = A.nave_con(mundo, faccion, capital.id, RELATIVISTA, "exploracion")
	plan = misiones.planificar(mundo, faccion, "expedicion_interestelar", [nave.id], capital.id, "sis:0:1")
	assert any("escudo deflector" in t for t in _motivos(plan))
	assert plan["retardo"] >= 1


def test_nave_generacional_vive_durante_el_viaje_y_funda(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar", ajustes={"misiones": {"riesgo_base_averia": 0.0}})
	arca = A.nave_con(mundo, faccion, capital.id, ARCA, "generacional")
	lanzada = misiones.ORDENES["lanzar_mision"](mundo, {"mision": "nave_generacional", "naves": [arca.id], "origen": capital.id, "destino": "cue:0:1:2", "datos": {"colonos": 50000}})
	assert lanzada.ok, lanzada.mensaje
	mision = mundo.partida.misiones[lanzada.datos["mision"]]
	assert capital.cohortes.total() == pytest.approx(50000.0)
	assert mision.turnos_total == 40
	for _ in range(39):
		misiones.turno(mundo)
	a_bordo = mision.datos["poblacion"]
	assert a_bordo != pytest.approx(50000.0) and a_bordo > 10000 and mision.datos["generaciones"] > 5
	misiones.turno(mundo)
	colonia = mundo.partida.asentamientos[mision.datos["colonia"]]
	assert colonia.cuerpo == "cue:0:1:2" and colonia.cohortes.total() == pytest.approx(mision.datos["poblacion"])
	assert mision.estado == "completada" and arca.id not in mundo.partida.naves


def test_limpiar_orbita_y_destinos_alcanzables(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="orbital")
	mundo.partida.banderas[f"basura_orbital:{capital.cuerpo}"] = 0.5
	sin_nave = misiones.ORDENES["limpiar_orbita"](mundo, {"asentamiento": capital.id, "naves": []})
	assert not sin_nave.ok
	limpiadora = A.nave_con(mundo, faccion, capital.id, LIMPIADORA)
	assert misiones.ORDENES["limpiar_orbita"](mundo, {"asentamiento": capital.id, "naves": [limpiadora.id]}).ok
	assert misiones.basura(mundo, capital.cuerpo) == pytest.approx(0.3)
	sonda = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	faccion.conocido.update({"cue:0:0:3": 1, "cue:0:0:5": 1})
	destinos = {d["id"]: d for d in misiones.destinos_alcanzables(mundo, faccion, sonda.id, "sonda")}
	assert destinos["cue:0:0:3"]["viable"] and not destinos["cue:0:0:5"]["viable"] and destinos["cue:0:0:5"]["motivos"]


def test_planificar_no_cambia_nada_ni_gasta_azar(monkeypatch, contenido):
	from omnigenesis.nucleo import persistencia
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	sonda = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	mundo.partida.azar_estado = mundo.azar.estado()
	antes = persistencia.huella(mundo.partida)
	assert misiones.ORDENES["planificar_mision"](mundo, {"mision": "sonda", "naves": [sonda.id], "origen": capital.id, "destino": "cue:0:0:3"}).ok
	mundo.partida.azar_estado = mundo.azar.estado()
	assert persistencia.huella(mundo.partida) == antes


def test_misiones_deterministas(monkeypatch, contenido):
	from omnigenesis.nucleo import persistencia
	huellas = []
	for _ in range(2):
		mundo, faccion, capital = A.montar(monkeypatch, contenido, semilla=5)
		colonia = _colonia(mundo, faccion)
		carguero = A.nave_con(mundo, faccion, capital.id, A.CARGUERO, "transporte")
		misiones.ORDENES["lanzar_mision"](mundo, {"mision": "abastecimiento", "naves": [carguero.id], "origen": capital.id, "destino": colonia.id, "datos": {"carga": {"metales": 50.0}}})
		for _turno in range(6):
			misiones.turno(mundo)
		mundo.partida.azar_estado = mundo.azar.estado()
		huellas.append(persistencia.huella(mundo.partida))
	assert huellas[0] == huellas[1]
