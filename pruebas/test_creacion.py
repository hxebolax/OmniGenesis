"""Creación de partidas: azar, determinismo, inicios avanzados, escenarios y guardado (criterio H)."""

from __future__ import annotations

import math

import pytest

from omnigenesis.nucleo import creacion, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import Motor


def _sin_errores(motor):
	return not [a for a in motor.partida.avisos if a.categoria == "error"]


def test_cada_partida_nueva_tiene_una_semilla_distinta(contenido):
	semillas = {creacion.crear_partida(contenido).partida.semilla for _ in range(4)}
	assert len(semillas) == 4


def test_la_misma_semilla_da_la_misma_partida(contenido):
	huellas = []
	for _ in range(2):
		motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 777, "igual", era_inicio="primitiva")
		motor.ordenar({"tipo": "fijar_impuestos", "valor": 0.2})
		motor.avanzar(12, parar_en=99)
		huellas.append(persistencia.huella(motor.partida))
	assert huellas[0] == huellas[1]
	otra = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 778, "igual", era_inicio="primitiva")
	otra.avanzar(12, parar_en=99)
	assert persistencia.huella(otra.partida) != huellas[0]


def test_la_campana_empieza_en_la_cosmogenesis_con_un_mundo_natal(contenido):
	motor = creacion.crear_partida(contenido, semilla=5)
	p = motor.partida
	assert p.fase == "biologica" and p.era_mundo == "cosmogenesis" and not p.jugador
	assert p.cuerpo_natal and p.biosfera_natal().habitats
	assert any(h.tipo == "origen" for h in p.historia)
	motor.avanzar(5, parar_en=99)
	assert _sin_errores(motor)


@pytest.mark.parametrize("era", [e for e in creacion.ERAS_INICIO if e not in ("cosmogenesis",)])
def test_inicio_avanzado_en_cada_era_es_coherente_y_jugable(contenido, era):
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 5, "avanzada", era_inicio=era)
	p = motor.partida
	assert p.era_mundo == era
	antes = None
	if era == "evolucion":
		assert p.fase == "biologica" and p.linaje_jugador
	else:
		jugador = p.faccion_jugador()
		assert p.fase == "social" and jugador is not None and jugador.era == era and jugador.gobierno
		lugares = p.asentamientos_de(jugador.id)
		assert lugares and jugador.capital in p.asentamientos
		antes = sum(a.cohortes.total() for a in lugares)
		assert antes > 0
		orden = motor.mundo.orden_era(era)
		anteriores = [i for i, t in contenido.de("tecnologias").items() if motor.mundo.orden_era(t["era"]) < orden and not t.get("especulativa")]
		assert sum(1 for i in anteriores if motor.mundo.tiene_tec(jugador, i)) >= 0.9 * len(anteriores)
		if orden >= motor.mundo.orden_era("interplanetaria"):
			assert any(a.cuerpo != p.cuerpo_natal for a in lugares), "una civilización interplanetaria empieza con alguna colonia"
	motor.avanzar(10, parar_en=99)
	assert _sin_errores(motor)
	if p.fase == "social" and antes is not None:
		despues = sum(a.cohortes.total() for a in p.asentamientos_de(p.jugador))
		# Un inicio avanzado no se derrumba nada más empezar.
		assert despues > 0.6 * antes
		for a in p.asentamientos.values():
			assert all(math.isfinite(v) and v >= 0 for v in a.inventario.values())
			assert math.isfinite(a.cohortes.total()) and a.cohortes.total() >= 0


def test_todos_los_escenarios_de_serie_arrancan(contenido):
	escenarios = contenido.de("escenarios")
	assert len(escenarios) >= 10
	for identificador, datos in sorted(escenarios.items()):
		motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=1), 9, "escenario", escenario=identificador)
		assert motor.partida.escenario == identificador and motor.partida.era_mundo == datos["era"], identificador
		motor.avanzar(3, parar_en=99)
		assert _sin_errores(motor), identificador


def test_los_escenarios_de_prueba_verifican_su_transicion(contenido):
	"""Cada escenario marcado como de prueba deja a la civilización a un paso de la era siguiente."""
	from omnigenesis.nucleo.sistemas import eras

	de_prueba = [e for e in contenido.de("escenarios").values() if e.get("prueba")]
	assert len(de_prueba) >= 3
	for datos in sorted(de_prueba, key=lambda e: e["id"]):
		motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=0, crisis="ninguna"), 9, "prueba", escenario=datos["id"])
		informe = eras.progreso(motor.mundo)
		assert informe["siguiente"], datos["id"]
		assert informe["rutas"], datos["id"]


def test_criterio_h_guardar_y_cargar_conserva_el_estado_y_el_futuro(contenido, tmp_path):
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 4242, "guardada", era_inicio="antigua")
	motor.avanzar(8, parar_en=99)
	persistencia.guardar(motor.partida, "ranura", tmp_path)
	cargada = persistencia.cargar("ranura", tmp_path)
	assert persistencia.huella(cargada) == persistencia.huella(motor.partida)
	# Y el futuro es el mismo: las mismas órdenes sobre la partida cargada dan el mismo resultado.
	otro = Motor(cargada, contenido)
	for m in (motor, otro):
		m.ordenar({"tipo": "fijar_impuestos", "valor": 0.25})
		m.avanzar(8, parar_en=99)
	assert persistencia.huella(otro.partida) == persistencia.huella(motor.partida)


def test_la_dificultad_declara_su_bonificacion(contenido):
	normal = creacion.crear_partida(contenido, E.ConfigPartida(dificultad="normal"), 1)
	dificil = creacion.crear_partida(contenido, E.ConfigPartida(dificultad="dificil"), 1)
	assert normal.partida.config.bonificacion_ia == 1.0 and dificil.partida.config.bonificacion_ia > 1.0
	texto, huecos = creacion.descripcion_dificultad("dificil")
	assert "{n}" in texto and huecos["n"] > 0
	assert creacion.descripcion_dificultad("normal")[1] == {}
