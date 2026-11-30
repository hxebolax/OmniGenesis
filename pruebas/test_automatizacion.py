"""Pruebas de la automatización: permisos, presupuesto, prioridades, excepciones, historial y vista previa."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import bien, mal
from omnigenesis.nucleo.sistemas import automatizacion, diplomacia, ia

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo

GRANJA = {"id": "granja_prueba", "nombre": "Granja de prueba", "categoria": "agricultura", "coste": {"madera": 10.0}, "salidas": {"alimento": 5.0}, "trabajadores": 1.0}
TALLER = {"id": "taller_prueba", "nombre": "Taller de prueba", "categoria": "industria", "coste": {"madera": 20.0}, "salidas": {"herramientas": 1.0}, "trabajadores": 1.0}
FICHAS = {f["id"]: f for f in (GRANJA, TALLER)}


def _construir_de_prueba(mundo, orden):
	"""Orden «construir» mínima y aislada del bloque de economía: paga el coste y encola la obra."""
	asentamiento = mundo.partida.asentamientos.get(orden.get("asentamiento", ""))
	ficha = FICHAS.get(orden.get("edificio", ""))
	if asentamiento is None or ficha is None:
		return mal("No se puede construir eso.")
	if not comun.pagar(asentamiento.inventario, ficha["coste"]):
		return mal("Faltan materiales.")
	asentamiento.obras.append(E.Obra(id=mundo.partida.nuevo_id("obr"), edificio=ficha["id"], ordenada_por=str(orden.get("ordenada_por", "jugador"))))
	return bien("Obra encargada.")


@pytest.fixture
def escena(contenido, monkeypatch):
	"""Jugador con un asentamiento y un gobernador sin permisos, con las órdenes ajenas sustituidas."""
	mundo = crear_mundo(contenido)
	crear_habitat(mundo)
	faccion, asentamiento = crear_faccion_con_asentamiento(mundo, 1000.0, "antigua", True, {"madera": 200.0, "alimento": 400.0})
	valor_madera = float(contenido.de("recursos").get("madera", {}).get("valor_base", 1.0))
	registro = ia.registro_ordenes()
	monkeypatch.setitem(registro, "construir", _construir_de_prueba)
	monkeypatch.setattr(ia, "edificios_disponibles", lambda m, f, a: [GRANJA, TALLER])
	creada = automatizacion.ORDENES["crear_politica"](mundo, {"nombre": "Gobernadora Ilse", "ambito": "asentamiento", "objetivos": ["crecimiento"], "presupuesto": 0})
	assert creada.ok
	politica = faccion.politicas[creada.datos["politica"]]
	assert automatizacion.ORDENES["asignar_gobernador"](mundo, {"politica": politica.id, "asentamiento": asentamiento.id}).ok
	return mundo, faccion, asentamiento, politica, valor_madera


def test_criterio_f_el_gobernador_respeta_permisos_presupuesto_y_deja_historial(escena):
	mundo, faccion, asentamiento, politica, valor = escena
	# Sin permiso no hace nada, y la vista previa dice por qué.
	previsto = automatizacion.prever(mundo, politica)
	assert previsto and previsto[0]["bloqueo"] == "permiso"
	automatizacion.turno(mundo)
	assert asentamiento.obras == [] and politica.historial == []
	# Con permiso pero sin presupuesto, tampoco.
	assert automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "permisos": {"construir": True}, "presupuesto": 5 * valor}).ok
	assert automatizacion.prever(mundo, politica)[0]["bloqueo"] == "presupuesto"
	automatizacion.turno(mundo)
	assert asentamiento.obras == []
	# Con presupuesto suficiente construye lo que su objetivo prioriza y lo apunta con su motivo.
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "presupuesto": 15 * valor})
	automatizacion.turno(mundo)
	assert [o.edificio for o in asentamiento.obras] == ["granja_prueba"]
	assert asentamiento.obras[0].ordenada_por == f"gobernador:{politica.id}"
	assert asentamiento.inventario["madera"] == pytest.approx(190.0)
	assert politica.gastado == pytest.approx(10 * valor)
	apunte = politica.historial[-1]
	assert apunte["ok"] and apunte["orden"]["edificio"] == "granja_prueba" and apunte["motivo"] and apunte["coste"] == pytest.approx(10 * valor)
	assert automatizacion.historial_politica(mundo, faccion.id, politica.id)[0] is apunte
	assert any(a.categoria == "automatizacion" for a in mundo.partida.avisos)


def test_el_presupuesto_es_por_turno_y_nunca_se_supera(escena):
	mundo, _faccion, asentamiento, politica, valor = escena
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "permisos": {"construir": True}, "presupuesto": 12 * valor})
	for _ in range(2):
		mundo.partida.turno += 1
		asentamiento.obras.clear()
		automatizacion.turno(mundo)
		assert politica.gastado <= politica.presupuesto + 1e-9
	assert asentamiento.inventario["madera"] == pytest.approx(180.0)


def test_las_prioridades_cambian_la_decision(escena):
	mundo, _faccion, asentamiento, politica, valor = escena
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "permisos": {"construir": True}, "presupuesto": 100 * valor, "prioridades": {"taller_prueba": 8}})
	automatizacion.turno(mundo)
	assert [o.edificio for o in asentamiento.obras] == ["taller_prueba"]


def test_excepciones_y_permisos_revocables(escena):
	mundo, _faccion, asentamiento, politica, valor = escena
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "permisos": {"construir": True}, "presupuesto": 100 * valor, "excepciones": [asentamiento.id]})
	assert automatizacion.prever(mundo, politica)[0]["bloqueo"] == "excepcion"
	automatizacion.turno(mundo)
	assert asentamiento.obras == []
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "excepciones": ["granja_prueba"]})
	assert automatizacion.prever(mundo, politica)[0]["bloqueo"] == "excepcion"
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "excepciones": [], "permisos": {"construir": False}})
	assert automatizacion.prever(mundo, politica)[0]["bloqueo"] == "permiso"


def test_la_intervencion_manual_prevalece(escena):
	mundo, _faccion, asentamiento, politica, valor = escena
	p = mundo.partida
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "permisos": {"construir": True, "desmantelar": True}, "presupuesto": 100 * valor})
	# El jugador acaba de dar una orden a mano en este asentamiento: su gobernador no actúa este turno.
	asentamiento.obras.append(E.Obra(id="obr_manual", edificio="taller_prueba", ordenada_por="jugador"))
	p.registro_ordenes.append({"turno": p.turno, "tipo": "construir", "asentamiento": asentamiento.id, "edificio": "taller_prueba"})
	p.turno += 1
	assert automatizacion.prever(mundo, politica)[0]["bloqueo"] == "manual"
	automatizacion.turno(mundo)
	assert [o.id for o in asentamiento.obras] == ["obr_manual"]
	# Al turno siguiente vuelve a trabajar, sin tocar lo que el jugador encargó.
	p.turno += 1
	automatizacion.turno(mundo)
	assert asentamiento.obras[0].id == "obr_manual" and asentamiento.obras[0].ordenada_por == "jugador"
	assert len(asentamiento.obras) == 2


def test_prever_no_cambia_nada_y_revocar_detiene(escena):
	mundo, faccion, asentamiento, politica, valor = escena
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": politica.id, "permisos": {"construir": True}, "presupuesto": 100 * valor})
	antes = persistencia.huella(mundo.partida)
	previsto = automatizacion.prever(mundo, politica)
	assert previsto[0]["bloqueo"] == "" and previsto[0]["orden"]["tipo"] == "construir"
	assert persistencia.huella(mundo.partida) == antes
	assert automatizacion.ORDENES["revocar_politica"](mundo, {"politica": politica.id}).ok
	assert asentamiento.gobernador == "" and not politica.activa
	automatizacion.turno(mundo)
	assert asentamiento.obras == []
	assert automatizacion.politicas_de(mundo, faccion.id)[0]["activa"] is False
	assert automatizacion.ORDENES["revocar_politica"](mundo, {"politica": politica.id, "borrar": True}).ok
	assert faccion.politicas == {}


def test_ordenes_invalidas_no_cambian_nada(escena):
	mundo, faccion, asentamiento, politica, _valor = escena
	antes = persistencia.huella(mundo.partida)
	ordenes = automatizacion.ORDENES
	assert not ordenes["crear_politica"](mundo, {"nombre": "", "ambito": "asentamiento"}).ok
	assert not ordenes["crear_politica"](mundo, {"nombre": "X", "ambito": "magia"}).ok
	assert not ordenes["crear_politica"](mundo, {"nombre": "X", "objetivos": ["dominar"]}).ok
	assert not ordenes["editar_politica"](mundo, {"politica": politica.id, "presupuesto": -1}).ok
	assert not ordenes["editar_politica"](mundo, {"politica": politica.id, "presupuesto": "mucho"}).ok
	assert not ordenes["editar_politica"](mundo, {"politica": politica.id, "permisos": {"hackear": True}}).ok
	assert not ordenes["editar_politica"](mundo, {"politica": politica.id, "ambito": "comercio"}).ok  # tiene asentamientos asignados
	assert not ordenes["editar_politica"](mundo, {"politica": "nada"}).ok
	assert not ordenes["asignar_gobernador"](mundo, {"politica": politica.id, "asentamiento": "nada"}).ok
	assert not ordenes["asignar_gobernador"](mundo, {"politica": politica.id, "sector": "vacío"}).ok
	assert not ordenes["fijar_sector"](mundo, {"sector": "Norte", "asentamientos": ["nada"]}).ok
	assert persistencia.huella(mundo.partida) == antes


def test_sectores_y_gobernador_de_sector(escena):
	mundo, faccion, asentamiento, politica, _valor = escena
	otro = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", asentamiento.cuerpo, 300.0, "aldea")
	assert automatizacion.ORDENES["fijar_sector"](mundo, {"sector": "Norte", "asentamientos": [asentamiento.id, otro.id]}).ok
	assert automatizacion.sectores_de(mundo, faccion.id) == {"Norte": [asentamiento.nombre, otro.nombre]}
	assert automatizacion.ORDENES["asignar_gobernador"](mundo, {"politica": "", "sector": "Norte"}).ok
	assert asentamiento.gobernador == "" and otro.gobernador == ""
	assert automatizacion.ORDENES["asignar_gobernador"](mundo, {"politica": politica.id, "sector": "Norte"}).ok
	assert otro.gobernador == politica.id


def test_encargado_de_investigacion_independiente(escena, monkeypatch):
	mundo, faccion, _asentamiento, _gobernador, _valor = escena
	pedidas = []

	def investigar(m, orden):
		pedidas.append(orden["tec"])
		faccion.investigando.append(orden["tec"])
		return bien("En marcha.")

	monkeypatch.setitem(ia.registro_ordenes(), "investigar", investigar)
	monkeypatch.setattr(ia, "tecnologias_disponibles", lambda m, f: [{"id": "tec_a", "nombre": "A", "rama": "ciencia", "coste": 10, "era": "antigua"}, {"id": "tec_b", "nombre": "B", "rama": "militar", "coste": 10, "era": "antigua"}])
	creada = automatizacion.ORDENES["crear_politica"](mundo, {"nombre": "Academia", "ambito": "investigacion", "permisos": {"investigar": True}, "prioridades": {"militar": 5}})
	ciencia = faccion.politicas[creada.datos["politica"]]
	assert not automatizacion.ORDENES["asignar_gobernador"](mundo, {"politica": ciencia.id, "asentamiento": _asentamiento.id}).ok
	automatizacion.turno(mundo)
	assert pedidas == ["tec_b"]  # la prioridad manda
	automatizacion.turno(mundo)
	assert pedidas == ["tec_b"]  # con algo en marcha no encarga más
	assert ciencia.historial[-1]["orden"]["tec"] == "tec_b"


def test_encargado_de_diplomacia_contesta_lo_claro(escena):
	mundo, faccion, _asentamiento, _gobernador, _valor = escena
	otra, _capital = crear_faccion_con_asentamiento(mundo, 1500.0, "antigua", False, {"alimento": 500.0}, "reg:0:0:2:1")
	otra.perfil_ia = "comerciante"
	otra.tesoro = 500.0
	for a, b in ((faccion.id, otra.id), (otra.id, faccion.id)):
		rel = comun.relacion(mundo, a, b)
		rel.contacto, rel.traduccion = True, 1.0
	buena = diplomacia._nueva_propuesta(mundo, otra.id, faccion.id, "intercambio", {"tesoro": 300.0}, {})
	abusiva = diplomacia._nueva_propuesta(mundo, otra.id, faccion.id, "intercambio", {}, {"tesoro": 400.0})
	creada = automatizacion.ORDENES["crear_politica"](mundo, {"nombre": "Cancillería", "ambito": "diplomacia", "permisos": {"aceptar_tratados": True}, "presupuesto": 0})
	cancilleria = faccion.politicas[creada.datos["politica"]]
	tesoro = faccion.tesoro
	automatizacion.turno(mundo)
	assert buena.estado == "aceptada" and faccion.tesoro == pytest.approx(tesoro + 300.0)
	assert abusiva.estado == "pendiente"  # no tiene permiso para rechazar: se la deja al jugador
	automatizacion.ORDENES["editar_politica"](mundo, {"politica": cancilleria.id, "permisos": {"aceptar_tratados": True, "rechazar_tratados": True}})
	automatizacion.turno(mundo)
	assert abusiva.estado == "rechazada"
	assert [a["orden"]["respuesta"] for a in cancilleria.historial] == ["aceptar", "rechazar"]
