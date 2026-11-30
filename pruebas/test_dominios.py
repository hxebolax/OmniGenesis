"""Pruebas de dominios: agregación sin duplicar (criterio G), retardo, divergencia, independencia y ascensión."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun, condiciones, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import dominios, misiones

from . import ayudas_espacio as A

ARCA_IG = {"casco_arca_intergalactica": 1, "motor_intergalactico": 1, "tanque_colosal": 1, "reactor_antimateria": 1, "radiadores_avanzados": 2, "antena_alta_ganancia": 1,
	"cilindro_habitat": 1, "ecosistema_perpetuo": 1, "modulo_colonial_avanzado": 1}


def _colonias(mundo, faccion, sistemas=(1, 2)):
	creadas = []
	for s in sistemas:
		cuerpo = f"cue:0:{s}:2"
		A.UniversoDoble().asegurar_biosfera(mundo, cuerpo)
		colonia = comun.fundar_asentamiento(mundo, faccion, f"reg:0:{s}:2:0", cuerpo, 1000.0 * s, "colonia", f"Colonia {s}", {"alimento": 100.0 * s, "metales": 7.0})
		colonia.edificios["prueba_fabrica"] = E.Edificado(cantidad=s)
		colonia.edificios["prueba_observatorio"] = E.Edificado(cantidad=1)
		creadas.append(colonia)
	return creadas


def test_criterio_g_agregar_no_duplica_ni_pierde(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar")
	colonias = _colonias(mundo, faccion)
	mundo.partida.rutas["rut1"] = E.Ruta(id="rut1", origen=capital.id, destino=colonias[0].id, faccion=faccion.id)
	nave = A.nave_con(mundo, faccion, colonias[1].id, A.SONDA, "sonda")
	gente = A.personas(mundo)
	alimento = A.total(mundo, "alimento")
	metales = A.total(mundo, "metales")
	poblacion_faccion = comun.poblacion_de(mundo, faccion.id)
	orden = dominios.ORDENES["agregar_dominio"](mundo, {"asentamientos": [c.id for c in colonias], "nombre": "Sector Alba"})
	assert orden.ok, orden.mensaje
	dominio = mundo.partida.dominios[orden.datos["dominio"]]
	assert dominio.poblacion == pytest.approx(3000.0) and dominio.existencias["alimento"] == pytest.approx(300.0)
	assert A.personas(mundo) == pytest.approx(gente) and A.total(mundo, "alimento") == pytest.approx(alimento) and A.total(mundo, "metales") == pytest.approx(metales)
	assert comun.poblacion_de(mundo, faccion.id) == pytest.approx(poblacion_faccion)
	# Las entidades absorbidas dejan de existir y nada las nombra ya.
	assert all(c.id not in mundo.partida.asentamientos for c in colonias)
	assert mundo.partida.rutas == {} and nave.lugar == "cue:0:2:2"
	assert dominio.sistemas == 2 and dominio.industria == pytest.approx(3.0) and dominio.ciencia == pytest.approx(2.0)
	assert len(dominio.resumen["asentamientos"]) == 2 and dominio.nombre == "Sector Alba"
	assert condiciones.evaluar_una(mundo, faccion, {"tipo": "dominios_min", "valor": 1}).cumple


def test_agregar_rechaza_capital_sistema_natal_y_ajenos(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar")
	colonias = _colonias(mundo, faccion)
	assert "capital" in dominios.ORDENES["agregar_dominio"](mundo, {"asentamientos": [capital.id]}).mensaje
	A.UniversoDoble().asegurar_biosfera(mundo, "cue:0:0:3")
	cercana = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:3:0", "cue:0:0:3", 100.0, "colonia")
	assert "sistema de la capital" in dominios.ORDENES["agregar_dominio"](mundo, {"asentamientos": [cercana.id]}).mensaje
	otra = comun.crear_faccion(mundo, nombre="Velari", era="interestelar")
	assert not dominios.ORDENES["agregar_dominio"](mundo, {"asentamientos": [colonias[0].id], "faccion": otra.id}).ok
	assert not dominios.ORDENES["agregar_dominio"](mundo, {"asentamientos": [colonias[0].id, colonias[0].id]}).ok
	faccion.era = "orbital"
	assert not dominios.ORDENES["agregar_dominio"](mundo, {"asentamientos": [colonias[0].id]}).ok
	assert mundo.partida.dominios == {} and len(mundo.partida.asentamientos) == 4


def test_desagregar_reparte_lo_que_hay_y_recupera_los_edificios(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar")
	colonias = _colonias(mundo, faccion)
	orden = dominios.ORDENES["agregar_dominio"](mundo, {"asentamientos": [c.id for c in colonias]})
	dominio = mundo.partida.dominios[orden.datos["dominio"]]
	dominio.poblacion = 6000.0
	gente = A.personas(mundo)
	alimento = A.total(mundo, "alimento")
	assert dominios.ORDENES["desagregar_dominio"](mundo, {"dominio": dominio.id}).ok
	assert mundo.partida.dominios == {}
	recreadas = sorted((a for a in mundo.partida.asentamientos.values() if a.id != capital.id), key=lambda a: a.nombre)
	assert [a.nombre for a in recreadas] == ["Colonia 1", "Colonia 2"]
	assert [a.cohortes.total() for a in recreadas] == [pytest.approx(2000.0), pytest.approx(4000.0)]
	assert recreadas[1].edificios["prueba_fabrica"].cantidad == 2 and recreadas[1].cuerpo == "cue:0:2:2"
	assert A.personas(mundo) == pytest.approx(gente) and A.total(mundo, "alimento") == pytest.approx(alimento)


def test_las_ordenes_tardan_en_llegar(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar")
	colonias = _colonias(mundo, faccion)
	dominio = dominios.agregar(mundo, faccion, [c.id for c in colonias])
	dominio.retardo = 3
	assert not dominios.ORDENES["ordenar_dominio"](mundo, {"dominio": dominio.id, "politica": "inventada"}).ok
	orden = dominios.ORDENES["ordenar_dominio"](mundo, {"dominio": dominio.id, "politica": "ciencia"})
	assert orden.ok and orden.huecos["retardo"] == 3
	for _ in range(2):
		mundo.partida.turno += 1
		dominios.turno(mundo)
		assert dominio.politica == "equilibrio" and dominios.estado_dominio(mundo, dominio.id)["ordenes_en_camino"]
	mundo.partida.turno += 1
	dominios.turno(mundo)
	assert dominio.politica == "ciencia" and dominio.ordenes_en_camino == []
	assert any("Tu orden ha llegado" in t for t in A.textos(mundo.partida.avisos))


def test_retardo_segun_la_distancia_y_comunicacion_instantanea(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar", tecs=False)
	assert dominios.retardo_hasta(mundo, faccion, "cue:0:9:2") == 1
	assert dominios.retardo_hasta(mundo, faccion, "gal:2") == 15
	assert dominios.retardo_hasta(mundo, faccion, "gal:40") == 40
	A.dar_tecs(mundo, faccion, solo=["comunicacion_ansible"])
	assert dominios.retardo_hasta(mundo, faccion, "gal:2") == 1


def test_un_dominio_aporta_y_diverge_con_el_tiempo(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica")
	colonias = _colonias(mundo, faccion)
	dominio = dominios.agregar(mundo, faccion, [c.id for c in colonias])
	dominio.retardo = 9
	tesoro = faccion.tesoro
	conocimiento = faccion.conocimiento_basico
	poblacion = dominio.poblacion
	for _ in range(20):
		mundo.partida.turno += 1
		dominios.turno(mundo)
	assert faccion.tesoro > tesoro and faccion.conocimiento_basico > conocimiento
	assert dominio.poblacion > poblacion and dominio.divergencia == pytest.approx(0.24) and dominio.autonomia > 0
	assert faccion.ingresos_ultimo["dominios"] > 0


def test_lealtad_hundida_avisa_y_acaba_en_independencia(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica")
	colonias = _colonias(mundo, faccion)
	dominio = dominios.agregar(mundo, faccion, [c.id for c in colonias])
	dominio.lealtad = 0.1
	dominio.divergencia = 0.9
	for _ in range(5):
		mundo.partida.turno += 1
		dominios.turno(mundo)
	assert dominio.faccion == faccion.id
	assert any("independencia" in t for t in A.textos(mundo.partida.avisos))
	mundo.partida.turno += 1
	dominios.turno(mundo)
	nueva = mundo.partida.facciones[dominio.faccion]
	assert nueva.id != faccion.id and nueva.origen_faccion == faccion.id and nueva.viva
	assert nueva.tecnologias.keys() == faccion.tecnologias.keys()
	assert comun.relacion(mundo, faccion.id, nueva.id).contacto and comun.relacion(mundo, nueva.id, faccion.id).opinion < 0
	assert dominios.dominios_de(mundo, faccion.id) == [] and len(dominios.dominios_de(mundo, nueva.id)) == 1
	assert comun.poblacion_de(mundo, nueva.id) == pytest.approx(dominio.poblacion)
	assert not condiciones.evaluar_una(mundo, faccion, {"tipo": "dominios_min", "valor": 1}).cumple
	# La nueva facción sigue su camino sin romper la simulación.
	for _ in range(3):
		mundo.partida.turno += 1
		dominios.turno(mundo)
	assert dominio.lealtad == 1.0


def test_una_politica_de_cohesion_evita_la_ruptura(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica")
	dominio = dominios.agregar(mundo, faccion, [c.id for c in _colonias(mundo, faccion)])
	dominio.lealtad = 0.3
	dominio.politica = "lealtad"
	for _ in range(20):
		mundo.partida.turno += 1
		dominios.turno(mundo)
	assert dominio.faccion == faccion.id and dominio.lealtad > 0.3


def test_conceder_independencia_deja_una_faccion_amiga(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica")
	dominio = dominios.agregar(mundo, faccion, [c.id for c in _colonias(mundo, faccion)])
	reputacion = faccion.reputacion
	assert dominios.ORDENES["conceder_independencia"](mundo, {"dominio": dominio.id}).ok
	nueva = mundo.partida.facciones[dominio.faccion]
	assert nueva.origen_faccion == faccion.id and comun.relacion(mundo, nueva.id, faccion.id).opinion > 0
	assert faccion.reputacion > reputacion
	assert comun.relacion(mundo, nueva.id, faccion.id).memoria[-1]["tipo"] == "independencia_concedida"


def test_expedicion_intergalactica_funda_un_dominio_con_su_gente(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="intergalactica", ajustes={"misiones": {"riesgo_base_averia": 0.0}})
	# Sin comunicación instantánea (especulativa), para comprobar el retardo entre galaxias.
	del faccion.tecnologias["comunicacion_ansible"]
	arca = A.nave_con(mundo, faccion, capital.id, ARCA_IG, "generacional")
	sin_detectar = dominios.ORDENES["enviar_expedicion_intergalactica"](mundo, {"naves": [arca.id], "origen": capital.id, "galaxia": "gal:1", "colonos": 30000})
	assert not sin_detectar.ok and "detectado" in sin_detectar.mensaje
	faccion.conocido["gal:1"] = 1
	sonda = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	sin_motor = dominios.ORDENES["enviar_expedicion_intergalactica"](mundo, {"naves": [sonda.id], "origen": capital.id, "galaxia": "gal:1"})
	assert not sin_motor.ok
	gente = A.personas(mundo)
	orden = dominios.ORDENES["enviar_expedicion_intergalactica"](mundo, {"naves": [arca.id], "origen": capital.id, "galaxia": "gal:1", "colonos": 30000, "nombre": "Ultramar"})
	assert orden.ok, orden.mensaje
	# Compresión temporal declarada: 2,5 millones de años luz a 0,9 c son 112 turnos.
	assert orden.datos["turnos"] == 112 and orden.datos["ambito"] == "universo"
	for _ in range(112):
		mundo.partida.turno += 1
		misiones.turno(mundo)
	dominio = next(iter(mundo.partida.dominios.values()))
	assert dominio.nombre == "Ultramar" and dominio.galaxia == "gal:1" and dominio.poblacion == pytest.approx(30000.0)
	assert A.personas(mundo) == pytest.approx(gente)
	assert dominio.retardo == 8 and faccion.conocido["gal:1"] == 3 and faccion.banderas["viaje_intergalactico"]
	assert arca.id not in mundo.partida.naves and dominio.existencias["aleaciones"] > 0
	assert not dominios.ORDENES["desagregar_dominio"](mundo, {"dominio": dominio.id}).ok


def test_caminos_de_ascension_sin_victoria_obligatoria(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica")
	caminos = {c["id"]: c for c in dominios.caminos_ascension(mundo, faccion)}
	assert len(caminos) >= 5 and not any(c["disponible"] for c in caminos.values())
	assert not dominios.ORDENES["elegir_ascension"](mundo, {"camino": "continuidad_biologica"}).ok
	faccion.era = "trascendencia"
	caminos = {c["id"]: c for c in dominios.caminos_ascension(mundo, faccion)}
	assert caminos["continuidad_biologica"]["disponible"] and not caminos["mentes_digitales"]["disponible"]
	assert caminos["arquitectos_del_cosmos"]["especulativa"] and not caminos["arquitectos_del_cosmos"]["disponible"]
	assert any("megaestructura" in f["texto"] for f in caminos["mentes_digitales"]["faltas"])
	medicinas = capital.inventario["medicinas"]
	assert dominios.ORDENES["elegir_ascension"](mundo, {"camino": "continuidad_biologica"}).ok
	assert faccion.ascension == "continuidad_biologica" and medicinas - capital.inventario["medicinas"] == pytest.approx(5000.0)
	assert dominios.efectos_de(mundo, faccion)["longevidad"] == 0.5
	assert not mundo.partida.terminada
	# De un camino reversible se puede pasar a otro; de uno irreversible, no.
	assert dominios.ORDENES["elegir_ascension"](mundo, {"camino": "civilizacion_maquinas"}).ok
	rechazo = dominios.ORDENES["elegir_ascension"](mundo, {"camino": "continuidad_biologica"})
	assert not rechazo.ok and "irreversible" in rechazo.mensaje


def test_dominios_deterministas_y_guardables(monkeypatch, contenido, tmp_path):
	huellas = []
	for _ in range(2):
		mundo, faccion, capital = A.montar(monkeypatch, contenido, era="galactica", semilla=9)
		dominio = dominios.agregar(mundo, faccion, [c.id for c in _colonias(mundo, faccion)])
		dominios.ORDENES["ordenar_dominio"](mundo, {"dominio": dominio.id, "politica": "expansion"})
		for _turno in range(15):
			mundo.partida.turno += 1
			dominios.turno(mundo)
		mundo.partida.azar_estado = mundo.azar.estado()
		persistencia.guardar(mundo.partida, "dominios", tmp_path)
		cargada = persistencia.cargar("dominios", tmp_path)
		assert isinstance(next(iter(cargada.dominios.values())), E.Dominio)
		huellas.append(persistencia.huella(cargada))
	assert huellas[0] == huellas[1]
