"""Pruebas de ingeniería espacial: evaluación de diseños, modos de física y astilleros."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo import persistencia
from omnigenesis.nucleo.sistemas import ingenieria

from . import ayudas_espacio as A


def _problemas(informe):
	return [p["texto"].format(**p["huecos"]) for p in informe["problemas"]]


def test_diseno_valido_y_cifras_coherentes(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido)
	informe = ingenieria.evaluar(mundo, faccion, A.SONDA, "sonda")
	cifras = informe["cifras"]
	assert informe["valido"], _problemas(informe)
	assert cifras["masa_total"] == pytest.approx(cifras["masa_seca"] + cifras["combustible"])
	assert cifras["delta_v"] > 5 and cifras["alcance_ambito"] == 2
	assert cifras["potencia_generada"] >= cifras["potencia_pedida"]
	assert cifras["volumen_usado"] <= cifras["volumen_casco"]


def test_explica_la_falta_de_potencia_con_cifras(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido)
	sin_energia = {c: n for c, n in A.SONDA.items() if c != "baterias"}
	informe = ingenieria.evaluar(mundo, faccion, sin_energia, "sonda")
	assert not informe["valido"]
	fallo = next(p for p in informe["problemas"] if p["texto"].startswith("Falta potencia"))
	assert fallo["huecos"]["pedida"] > fallo["huecos"]["generada"] == 0


def test_explica_volumen_calor_y_soporte_vital(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido)
	enorme = {"casco_sonda": 1, "motor_nuclear_termico": 1, "tanque_grande": 1, "antena_baja": 1, "reactor_fision": 1}
	textos = _problemas(ingenieria.evaluar(mundo, faccion, enorme))
	assert any(t.startswith("No cabe") for t in textos)
	assert any(t.startswith("Se sobrecalienta") for t in textos)
	capsula = {"casco_capsula": 1, "motor_quimico": 1, "tanque_quimico": 1, "baterias": 2, "antena_baja": 1, "modulo_pasajeros": 1}
	textos = _problemas(ingenieria.evaluar(mundo, faccion, capsula, "tripulada"))
	assert any(t.startswith("Soporte vital insuficiente") for t in textos)


def test_sin_casco_sin_motor_y_componente_inexistente(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido)
	textos = _problemas(ingenieria.evaluar(mundo, faccion, {"baterias": 1, "no_existe": 1}))
	assert any("Falta el casco" in t for t in textos)
	assert any("no existe" in t for t in textos)
	assert any("propulsión" in t for t in textos)
	# Una estación sí puede prescindir de motores.
	estacion = {"casco_modular_orbital": 1, "paneles_solares": 3, "radiadores": 1, "antena_baja": 1, "modulo_habitable": 2}
	assert ingenieria.evaluar(mundo, faccion, estacion, "estacion")["valido"]


def test_modos_de_fisica_bien_diferenciados(monkeypatch, contenido):
	curvatura = {"casco_interestelar": 1, "motor_curvatura_c": 1, "reactor_fusion": 1, "radiadores_gota": 4, "antena_baja": 1, "tanque_deuterio": 1, "soporte_regenerativo": 1}
	mundo, faccion, _ = A.montar(monkeypatch, contenido, modo="simplificada")
	textos = _problemas(ingenieria.evaluar(mundo, faccion, curvatura))
	assert any("especulativo" in t for t in textos)
	assert not next(c for c in ingenieria.componentes_disponibles(mundo, faccion, "propulsion") if c["id"] == "motor_curvatura_c")["disponible"]
	mundo, faccion, _ = A.montar(monkeypatch, contenido, modo="ficcion")
	informe = ingenieria.evaluar(mundo, faccion, curvatura)
	assert informe["valido"], _problemas(informe)
	assert informe["cifras"]["ftl"] == 2.0 and informe["cifras"]["alcance_ambito"] == 3
	mundo.partida.config.ftl = False
	textos = _problemas(ingenieria.evaluar(mundo, faccion, curvatura))
	assert any("más rápido que la luz" in t for t in textos)


def test_falta_de_tecnologia_se_explica(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido, tecs=False)
	informe = ingenieria.evaluar(mundo, faccion, A.SONDA, "sonda")
	assert any("Falta la tecnología" in t for t in _problemas(informe))
	assert all(not c["disponible"] and c["motivos"] for c in ingenieria.componentes_disponibles(mundo, faccion))


def test_desbloquear_tecnologia_no_crea_naves_ni_instalaciones(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	edificios = dict(capital.edificios)
	for _ in range(3):
		ingenieria.turno(mundo)
	assert mundo.partida.naves == {} and mundo.partida.disenos == {} and mundo.partida.astilleros == {}
	assert capital.edificios == edificios


def _encargar(mundo, capital, componentes=A.SONDA, cantidad=1, proposito="sonda"):
	creado = ingenieria.ORDENES["crear_diseno"](mundo, {"nombre": "Vigía", "componentes": componentes, "proposito": proposito})
	assert creado.ok
	return creado.datos["diseno"], ingenieria.ORDENES["construir_nave"](mundo, {"diseno": creado.datos["diseno"], "asentamiento": capital.id, "cantidad": cantidad})


def test_el_astillero_gasta_materiales_reales_y_el_primero_es_prototipo(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes={"ingenieria": {"probabilidad_defecto_prototipo": 0.0}})
	antes = dict(capital.inventario)
	diseno_id, encargo = _encargar(mundo, capital)
	assert encargo.ok and "prototipo" in encargo.mensaje
	ingenieria.turno(mundo)
	diseno = mundo.partida.disenos[diseno_id]
	assert len(mundo.partida.naves) == 1 and diseno.prototipo_hecho
	for recurso, cantidad in diseno.coste.items():
		assert antes[recurso] - capital.inventario[recurso] == pytest.approx(cantidad * 1.5)
		assert capital.flujos[recurso]["consumido"] == pytest.approx(cantidad * 1.5)
	# La serie ya cuesta lo justo.
	antes = dict(capital.inventario)
	assert ingenieria.ORDENES["construir_nave"](mundo, {"diseno": diseno_id, "asentamiento": capital.id, "cantidad": 3}).ok
	ingenieria.turno(mundo)
	assert sum(n.cantidad for n in mundo.partida.naves.values()) == 4
	for recurso, cantidad in diseno.coste.items():
		assert antes[recurso] - capital.inventario[recurso] == pytest.approx(cantidad * 3)


def test_el_astillero_se_para_si_falta_material_y_lo_explica(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	capital.inventario["aleaciones"] = 1.0
	_diseno, encargo = _encargar(mundo, capital)
	assert encargo.ok
	ingenieria.turno(mundo)
	assert mundo.partida.naves == {}
	cola = ingenieria.cola_astillero(mundo, capital.id)
	assert "Aleaciones" in cola[0]["parada_por"] or "aleaciones" in cola[0]["parada_por"]
	assert 0.0 < cola[0]["progreso"] < 1.0
	assert capital.inventario.get("aleaciones", 0.0) == pytest.approx(0.0, abs=1e-6)
	capital.inventario["aleaciones"] = 1000.0
	ingenieria.turno(mundo)
	assert len(mundo.partida.naves) == 1


def test_sin_astillero_o_con_diseno_invalido_no_se_construye(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	capital.edificios.clear()
	_diseno, encargo = _encargar(mundo, capital)
	assert not encargo.ok and "astillero" in encargo.mensaje
	capital.edificios["prueba_astillero"] = E.Edificado(cantidad=1)
	malo = ingenieria.ORDENES["crear_diseno"](mundo, {"nombre": "Roto", "componentes": {"casco_sonda": 1}})
	assert malo.ok and not malo.datos["valido"]
	rechazo = ingenieria.ORDENES["construir_nave"](mundo, {"diseno": malo.datos["diseno"], "asentamiento": capital.id})
	assert not rechazo.ok and rechazo.datos["detalle"]
	assert mundo.partida.astilleros == {}


def test_tecnologia_en_prototipo_solo_permite_un_prototipo(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, tecs=False)
	A.dar_tecs(mundo, faccion, E.TEC_PROTOTIPO)
	diseno_id, encargo = _encargar(mundo, capital, cantidad=2)
	assert not encargo.ok and "producción industrial" in encargo.mensaje
	assert ingenieria.ORDENES["construir_nave"](mundo, {"diseno": diseno_id, "asentamiento": capital.id}).ok


def test_desguace_reconversion_y_restos(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	nave = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda", "Vieja")
	otra = A.nave_con(mundo, faccion, capital.id, A.SATELITE, "satelite", "Nueva")
	nuevo = mundo.partida.disenos[otra.diseno]
	assert ingenieria.ORDENES["reconvertir_nave"](mundo, {"nave": nave.id, "diseno": nuevo.id}).ok
	assert nave.mision == "astillero"
	ingenieria.turno(mundo)
	assert nave.diseno == nuevo.id and nave.mision == ""
	antes = capital.inventario["electronica"]
	assert ingenieria.ORDENES["desguazar_nave"](mundo, {"nave": nave.id}).ok
	assert nave.id not in mundo.partida.naves
	assert capital.inventario["electronica"] - antes == pytest.approx(nuevo.coste["electronica"] * 0.5)
	from omnigenesis.nucleo import espacio_comun as EC
	restos = EC.crear_restos(mundo, capital.cuerpo, {"aleaciones": 100.0}, "otra", [])
	antes = capital.inventario["aleaciones"]
	assert ingenieria.ORDENES["recuperar_restos"](mundo, {"restos": restos, "asentamiento": capital.id}).ok
	assert capital.inventario["aleaciones"] - antes == pytest.approx(60.0)
	assert restos not in mundo.partida.restos


def test_modificar_un_diseno_con_naves_crea_una_variante(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	nave = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda", "Vigía")
	resultado = ingenieria.ORDENES["modificar_diseno"](mundo, {"diseno": nave.diseno, "componentes": {**A.SONDA, "tanque_quimico": 3}})
	assert resultado.ok and resultado.datos["diseno"] != nave.diseno
	assert mundo.partida.disenos[nave.diseno].componentes == A.SONDA
	assert ingenieria.ORDENES["retirar_diseno"](mundo, {"diseno": nave.diseno}).ok
	assert not ingenieria.ORDENES["construir_nave"](mundo, {"diseno": nave.diseno, "asentamiento": capital.id}).ok


def test_plantillas_y_comparacion(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	for proposito in ("satelite", "sonda", "transporte", "colonizadora", "estacion"):
		sugeridas = ingenieria.plantillas(mundo, faccion, proposito)
		assert sugeridas, proposito
		assert all(ingenieria.evaluar(mundo, faccion, s["componentes"], proposito)["valido"] for s in sugeridas)
	a = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda", "A")
	b = A.nave_con(mundo, faccion, capital.id, A.CARGUERO, "transporte", "B")
	tabla = ingenieria.comparar_disenos(mundo, [a.diseno, b.diseno])
	assert tabla["columnas"] == ["A", "B"] and all(len(f["valores"]) == 2 for f in tabla["filas"])
	assert ingenieria.ficha_diseno(mundo, a.diseno)["unidades"] == 1


def test_astillero_determinista_y_guardable(monkeypatch, contenido, tmp_path):
	huellas = []
	for _ in range(2):
		mundo, faccion, capital = A.montar(monkeypatch, contenido, semilla=77)
		_encargar(mundo, capital, cantidad=1)
		ingenieria.turno(mundo)
		mundo.partida.azar_estado = mundo.azar.estado()
		persistencia.guardar(mundo.partida, "astillero", tmp_path)
		huellas.append(persistencia.huella(persistencia.cargar("astillero", tmp_path)))
	assert huellas[0] == huellas[1]
