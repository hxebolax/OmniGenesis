"""Pruebas de colonización: destino, fundación, soporte vital, evacuación y recuperación (criterio K)."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import colonizacion, exploracion, ingenieria, misiones

from . import ayudas_espacio as A

EVACUADORA = {"casco_carguero": 1, "motor_nuclear_termico": 1, "tanque_grande": 1, "reactor_fision": 1, "radiadores": 8, "antena_alta_ganancia": 1, "modulo_pasajeros": 5, "biosfera_cerrada": 1}
ESTACION = {"casco_modular_orbital": 1, "paneles_solares": 3, "radiadores": 1, "antena_baja": 1, "modulo_habitable": 2}
SIN_AZAR = {"misiones": {"riesgo_base_averia": 0.0}, "exploracion": {"probabilidad_anomalia_cuerpo": 0.0, "probabilidad_anomalia_region": 0.0, "densidad_civilizaciones": 0.0}}


def _avanzar(mundo, turnos):
	for _ in range(turnos):
		mundo.partida.turno += 1
		misiones.turno(mundo)
		colonizacion.turno(mundo)


def _fundar(mundo, faccion, capital, colonos=150.0, destino="cue:0:0:3"):
	exploracion.revelar(mundo, faccion, destino, 2)
	nave = A.nave_con(mundo, faccion, capital.id, A.COLONIZADORA, "colonizadora")
	orden = colonizacion.ORDENES["fundar_colonia"](mundo, {"naves": [nave.id], "origen": capital.id, "destino": destino, "colonos": colonos, "nombre": "Avanzada"})
	assert orden.ok, orden.mensaje
	_avanzar(mundo, orden.datos["turnos"] + orden.datos["espera"])
	mision = mundo.partida.misiones[orden.datos["mision"]]
	return mundo.partida.asentamientos[mision.datos["colonia"]], mision


def test_un_mundo_apenas_detectado_no_se_puede_evaluar(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	assert not colonizacion.evaluar_destino(mundo, faccion, "cue:0:0:3")["evaluable"]
	exploracion.revelar(mundo, faccion, "cue:0:0:3", 1)
	rechazo = colonizacion.ORDENES["evaluar_destino"](mundo, {"destino": "cue:0:0:3"})
	assert not rechazo.ok and "cartografiarlo" in rechazo.mensaje
	nave = A.nave_con(mundo, faccion, capital.id, A.COLONIZADORA, "colonizadora")
	assert not colonizacion.ORDENES["fundar_colonia"](mundo, {"naves": [nave.id], "origen": capital.id, "destino": "cue:0:0:3", "colonos": 100}).ok
	exploracion.revelar(mundo, faccion, "cue:0:0:3", 2)
	informe = colonizacion.ORDENES["evaluar_destino"](mundo, {"destino": "cue:0:0:3"})
	assert informe.ok and informe.datos["tipo_sugerido"] == "colonia" and informe.datos["margen"] > 0
	assert any("hostil" in n["texto"] for n in informe.datos["notas"]) and any("estimaciones" in n["texto"] for n in informe.datos["notas"])


def test_colonizar_no_es_pulsar_un_boton(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	exploracion.revelar(mundo, faccion, "cue:0:0:3", 2)
	sin_naves = colonizacion.ORDENES["fundar_colonia"](mundo, {"naves": [], "origen": capital.id, "destino": "cue:0:0:3", "colonos": 100})
	assert not sin_naves.ok
	sonda = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	sin_modulos = colonizacion.ORDENES["fundar_colonia"](mundo, {"naves": [sonda.id], "origen": capital.id, "destino": "cue:0:0:3", "colonos": 100})
	assert not sin_modulos.ok and "módulos de colonización" in sin_modulos.huecos["capacidad"]
	colonizadora = A.nave_con(mundo, faccion, capital.id, A.COLONIZADORA, "colonizadora")
	sin_colonos = colonizacion.ORDENES["fundar_colonia"](mundo, {"naves": [colonizadora.id], "origen": capital.id, "destino": "cue:0:0:3", "colonos": 0})
	assert not sin_colonos.ok and "colonos" in sin_colonos.mensaje
	demasiados = colonizacion.ORDENES["fundar_colonia"](mundo, {"naves": [colonizadora.id], "origen": capital.id, "destino": "cue:0:0:3", "colonos": 5000})
	assert not demasiados.ok and "plazas" in demasiados.mensaje
	assert len(mundo.partida.asentamientos) == 1 and mundo.partida.misiones == {}


def test_fundar_una_colonia_conserva_personas_y_carga(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	gente = A.personas(mundo)
	alimento_capital = capital.inventario["alimento"]
	colonia, mision = _fundar(mundo, faccion, capital)
	assert colonia.tipo == "colonia" and colonia.cuerpo == "cue:0:0:3" and colonia.nombre == "Avanzada"
	assert colonia.cohortes.total() == pytest.approx(150.0)
	assert capital.cohortes.total() == pytest.approx(gente - 150.0)
	assert A.personas(mundo) == pytest.approx(gente)
	# Los víveres de la colonia son los que salieron de la capital (más los del viaje, ya gastados).
	assert colonia.inventario["alimento"] == pytest.approx(75.0)
	assert alimento_capital - capital.inventario["alimento"] >= 75.0
	assert colonia.soporte_vital == pytest.approx(0.1) and colonia.autonomia == 0.0
	assert mision.estado == "completada" and not [n for n in mision.naves if n in mundo.partida.naves]
	assert faccion.conocido["cue:0:0:3"] == 3 and faccion.banderas["colonias_fundadas"] == 1
	estado = colonizacion.estado_colonia(mundo, colonia.id)
	assert estado["soporte_cubierto"] == 1.0 and estado["necesitan_soporte"] == pytest.approx(135.0)
	assert colonia.id not in [c["id"] for c in colonizacion.candidatos_colonizacion(mundo, faccion)]


def test_sin_soporte_vital_avisa_con_cifras_y_se_recupera_al_reforzar(monkeypatch, contenido):
	from omnigenesis.nucleo.sistemas import poblacion
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	colonia, _ = _fundar(mundo, faccion, capital)
	# Los módulos de colonización se han desplegado como edificios de soporte: la colonia nace cubierta.
	assert poblacion.cobertura_soporte_vital(mundo, colonia) == 1.0
	colonia.edificios.clear()
	primer = len(mundo.partida.avisos)
	_avanzar(mundo, 1)
	criticos = [a for a in mundo.partida.avisos[primer:] if a.prioridad == E.CRITICO]
	assert criticos and "soporte vital" in criticos[0].texto and criticos[0].huecos["faltan"] == 135
	# El sistema de población lee esa misma cobertura para la mortalidad.
	assert poblacion.cobertura_soporte_vital(mundo, colonia) == 0.0
	assert colonizacion.estado_colonia(mundo, colonia.id)["soporte_cubierto"] == 0.0
	# Restablecer el soporte resuelve la situación: la colonia sobrevive.
	colonia.edificios["prueba_soporte"] = E.Edificado(cantidad=3)
	primer = len(mundo.partida.avisos)
	_avanzar(mundo, 5)
	assert poblacion.cobertura_soporte_vital(mundo, colonia) == 1.0 and not colonia.abandonado
	assert not [a for a in mundo.partida.avisos[primer:] if a.prioridad == E.CRITICO]


def test_soporte_justo_avisa_antes_de_que_falte(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	colonia, _ = _fundar(mundo, faccion, capital)
	colonia.edificios.clear()
	colonia.edificios["prueba_soporte"] = E.Edificado(cantidad=2, rendimiento=0.725)
	primer = len(mundo.partida.avisos)
	_avanzar(mundo, 1)
	nuevos = mundo.partida.avisos[primer:]
	assert any("va muy justo" in t for t in A.textos(nuevos)) and not [a for a in nuevos if a.prioridad == E.CRITICO]


def test_criterio_k_colonia_perdida_se_evacua_y_se_puede_volver(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	colonia, _ = _fundar(mundo, faccion, capital, colonos=80.0)
	metales = colonia.inventario.get("metales", 0.0) + 200.0
	colonia.inventario["metales"] = metales
	gente = A.personas(mundo)
	evacuadora = A.nave_con(mundo, faccion, capital.id, EVACUADORA, "transporte")
	orden = colonizacion.ORDENES["evacuar_colonia"](mundo, {"asentamiento": colonia.id, "naves": [evacuadora.id], "llevar_a": capital.id})
	assert orden.ok, orden.mensaje
	# Mientras llegan las naves, el soporte se mantiene; nadie muere.
	_avanzar(mundo, 8)
	assert colonia.abandonado and colonia.cohortes.total() == 0.0
	assert A.personas(mundo) == pytest.approx(gente)
	assert capital.cohortes.total() == pytest.approx(gente)
	assert evacuadora.lugar == capital.id and evacuadora.mision == ""
	# La derrota local no acaba la partida: quedan restos recuperables y se puede volver.
	restos = [r for r in mundo.partida.restos.values() if r["lugar"] == "cue:0:0:3"]
	# En los restos queda el inventario entero y una parte de lo edificado.
	assert restos and restos[0]["materiales"]["metales"] >= metales
	metales = restos[0]["materiales"]["metales"]
	assert faccion.viva and capital.faccion == faccion.id
	nueva, _ = _fundar(mundo, faccion, capital, colonos=120.0)
	assert nueva.id != colonia.id and nueva.cohortes.total() == pytest.approx(120.0)
	antes = nueva.inventario.get("metales", 0.0)
	assert ingenieria.ORDENES["recuperar_restos"](mundo, {"restos": restos[0]["id"], "asentamiento": nueva.id}).ok
	assert nueva.inventario["metales"] - antes == pytest.approx(metales * 0.6)


def test_colonia_despoblada_se_abandona_y_cierra_sus_rutas(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	colonia, _ = _fundar(mundo, faccion, capital, colonos=20.0)
	mundo.partida.rutas["rut1"] = E.Ruta(id="rut1", origen=capital.id, destino=colonia.id, faccion=faccion.id)
	colonia.edificios.clear()
	_avanzar(mundo, 1)
	# La mortalidad (del sistema de población) deja la colonia sin gente.
	colonia.cohortes = E.Cohortes(0.0, 3.0, 0.0)
	_avanzar(mundo, 1)
	assert colonia.abandonado and colonia.cohortes.total() == 0.0
	assert not mundo.partida.rutas["rut1"].activa or mundo.partida.rutas["rut1"].interrumpida_por
	assert any("se ha perdido" in t for t in A.textos(mundo.partida.avisos))
	assert colonia not in mundo.partida.asentamientos_de(faccion.id)
	assert [r for r in mundo.partida.restos.values() if r["lugar"] == colonia.cuerpo]


def test_reforzar_colonia_lleva_gente_y_suministros(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	colonia, _ = _fundar(mundo, faccion, capital)
	transporte = A.nave_con(mundo, faccion, capital.id, EVACUADORA, "transporte")
	vacio = colonizacion.ORDENES["reforzar_colonia"](mundo, {"asentamiento": colonia.id, "naves": [transporte.id], "origen": capital.id})
	assert not vacio.ok
	orden = colonizacion.ORDENES["reforzar_colonia"](mundo, {"asentamiento": colonia.id, "naves": [transporte.id], "origen": capital.id, "colonos": 60})
	assert orden.ok, orden.mensaje
	_avanzar(mundo, 6)
	assert colonia.cohortes.total() == pytest.approx(210.0)
	assert transporte.lugar == colonia.id


def test_autonomia_y_dependencias(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes=SIN_AZAR)
	colonia, _ = _fundar(mundo, faccion, capital)
	colonia.flujos = {"alimento": {"consumido": 10.0, "producido": 2.0}, "agua": {"consumido": 5.0, "producido": 5.0}}
	colonia.inventario["alimento"] = 40.0
	estado = colonizacion.estado_colonia(mundo, colonia.id)
	assert [d["recurso"] for d in estado["dependencias"]] == ["alimento"] and estado["turnos_sin_suministro"] == pytest.approx(5.0)
	colonia.flujos = {"alimento": {"consumido": 10.0, "producido": 10.0}, "agua": {"consumido": 5.0, "producido": 5.0}}
	colonia.edificios["prueba_fabrica"] = E.Edificado(cantidad=5)
	for _ in range(10):
		colonizacion.turno(mundo)
	assert colonia.autonomia == pytest.approx(0.3)
	colonia.flujos = {"alimento": {"consumido": 10.0, "producido": 0.0}}
	for _ in range(20):
		colonizacion.turno(mundo)
	assert colonia.autonomia == pytest.approx(0.0)


def test_estacion_orbital_es_un_asentamiento_artificial(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="orbital", ajustes=SIN_AZAR)
	faccion.conocido[capital.cuerpo] = 3
	estacion = A.nave_con(mundo, faccion, capital.id, ESTACION, "estacion")
	orden = colonizacion.ORDENES["fundar_colonia"](mundo, {"naves": [estacion.id], "origen": capital.id, "destino": capital.cuerpo, "colonos": 20, "tipo_colonia": "estacion"})
	assert orden.ok, orden.mensaje
	_avanzar(mundo, 1)
	orbital = next(a for a in mundo.partida.asentamientos.values() if a.tipo == "estacion")
	assert orbital.region == capital.cuerpo and orbital.soporte_vital == 0.0 and orbital.cohortes.total() == pytest.approx(20.0)
	assert colonizacion.estado_colonia(mundo, orbital.id)["soporte_cubierto"] == 1.0
	assert orbital.id in misiones.estado_orbita(mundo, capital.cuerpo)["estaciones"]
	assert colonizacion.tipo_sugerido({"tipo": "gaseoso", "gravedad": 2.5}, 0.0) == "ciudad_flotante"
	assert colonizacion.tipo_sugerido({"tipo": "asteroides"}, 0.0) == "habitat_asteroide"
