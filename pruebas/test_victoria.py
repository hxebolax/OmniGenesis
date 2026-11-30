"""Victorias opcionales, derrota recuperable y final de la partida."""

from __future__ import annotations

from omnigenesis.nucleo import comun, creacion
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import victoria


def _partida(contenido, victorias=()):
	config = E.ConfigPartida(num_rivales=2, crisis="ninguna", victorias=list(victorias))
	return creacion.crear_partida(contenido, config, 31, "prueba", era_inicio="antigua")


def test_una_victoria_se_anota_y_la_partida_sigue(contenido):
	motor = _partida(contenido, ["supervivencia"])
	p = motor.partida
	jugador = p.faccion_jugador()
	victoria.turno(motor.mundo)
	assert not p.banderas.get("victorias_logradas"), "aún no se cumple"
	pendiente = victoria.estado_objetivos(motor.mundo)
	assert pendiente[0]["id"] == "supervivencia" and pendiente[0]["lograda_turno"] == -1
	assert any(not c["cumple"] for c in pendiente[0]["condiciones"])
	jugador.era = "trascendencia"
	p.asentamientos[jugador.capital].cohortes = E.Cohortes(500.0, 900.0, 200.0)
	victoria.turno(motor.mundo)
	assert p.banderas["victorias_logradas"]["supervivencia"] == p.turno
	assert not p.terminada, "ninguna victoria termina la partida"
	assert any(a.categoria == "victoria" for a in p.avisos)
	avisos = sum(1 for a in p.avisos if a.categoria == "victoria")
	victoria.turno(motor.mundo)
	assert sum(1 for a in p.avisos if a.categoria == "victoria") == avisos, "se anuncia una sola vez"
	assert motor.ordenar({"tipo": "fijar_impuestos", "valor": 0.1}).ok, "se puede seguir jugando"


def test_sin_objetivos_no_hay_victoria_y_se_pueden_cambiar(contenido):
	motor = _partida(contenido)
	p = motor.partida
	p.faccion_jugador().era = "trascendencia"
	victoria.turno(motor.mundo)
	assert not p.banderas.get("victorias_logradas")
	assert motor.ordenar({"tipo": "fijar_objetivos", "victorias": ["supervivencia", "no_existe"]}).ok
	assert p.config.victorias == ["supervivencia"]
	assert motor.ordenar({"tipo": "fijar_objetivos", "victorias": []}).ok and p.config.victorias == []


def test_derrota_local_y_continuar_con_un_heredero(contenido):
	motor = _partida(contenido)
	p = motor.partida
	mundo = motor.mundo
	jugador = p.faccion_jugador()
	# Un pueblo heredero: se escindió del jugador y sigue en pie.
	heredero = comun.crear_faccion(mundo, linaje=jugador.linaje, era=jugador.era, perfil_ia="comerciante", origen=jugador.id)
	propios = p.asentamientos_de(jugador.id)
	propios[-1].faccion = heredero.id
	heredero.capital = propios[-1].id
	for a in p.asentamientos_de(jugador.id):
		a.abandonado = True
	victoria.turno(mundo)
	assert not p.terminada, "una derrota no es el final si queda quien recoja el legado"
	decision = p.decisiones_pendientes["derrota"]
	assert heredero.id in decision["opciones"]
	assert not motor.ordenar({"tipo": "continuar_como", "faccion_nueva": "no_existe"}).ok
	resultado = motor.ordenar({"tipo": "continuar_como", "faccion_nueva": heredero.id})
	assert resultado.ok and p.jugador == heredero.id and heredero.es_jugador and not jugador.es_jugador
	assert "derrota" not in p.decisiones_pendientes
	assert sum(1 for f in p.facciones.values() if f.es_jugador) == 1
	assert any(h.tipo == "legado" for h in p.historia)
	motor.avanzar(3, parar_en=99)
	assert not p.terminada


def test_sin_herederos_la_cronica_termina(contenido):
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=0, crisis="ninguna"), 31, "sola", era_inicio="antigua")
	p = motor.partida
	jugador = p.faccion_jugador()
	for otra in p.facciones.values():
		if not otra.es_jugador:
			otra.viva = False
	for a in p.asentamientos_de(jugador.id):
		a.abandonado = True
	victoria.turno(motor.mundo)
	assert p.terminada and not jugador.viva
	assert any(h.tipo == "final" for h in p.historia)
	assert not motor.ordenar({"tipo": "fijar_impuestos", "valor": 0.1}).ok


def test_la_puntuacion_no_decide_nada_pero_se_puede_comparar(contenido):
	motor = _partida(contenido)
	jugador = motor.partida.faccion_jugador()
	cifras = victoria.puntuacion(motor.mundo, jugador)
	assert set(cifras) >= {"poblacion", "ciencia", "economia", "cultura", "territorio", "influencia"}
	assert cifras["poblacion"] > 0 and cifras["territorio"] >= 1
