"""Partidas enteras jugadas por el jugador automático: humo por era, campaña larga y resistencia.

Las pruebas marcadas ``lenta`` tardan decenas de segundos; se pueden saltar con ``-m "not lenta"``.
Lo que aquí se exige es lo que de verdad se ha medido (ver ``docs/desarrollo/RENDIMIENTO.md``):
no se afirma que la campaña automática llegue a eras que no ha alcanzado.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "herramientas"))

import partida_automatica as bot  # noqa: E402

from omnigenesis.nucleo import creacion  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402


def _apuntar(entradas: dict[str, int], tramo: dict[str, int]) -> None:
	"""Añade las eras alcanzadas en un tramo sin pisar el turno en que se entró en las ya apuntadas."""
	for era, turno in tramo.items():
		entradas.setdefault(era, turno)


def _sano(motor) -> None:
	"""Ningún sistema ha fallado y no hay cifras imposibles en el estado."""
	p = motor.partida
	assert not [a.texto for a in p.avisos if a.categoria == "error"]
	for a in p.asentamientos.values():
		assert math.isfinite(a.cohortes.total()) and a.cohortes.total() >= 0.0, a.id
		for recurso, cantidad in a.inventario.items():
			assert math.isfinite(cantidad) and cantidad >= 0.0, (a.id, recurso)
	for f in p.facciones.values():
		assert math.isfinite(f.tesoro) and math.isfinite(f.deuda) and 0.0 <= f.estabilidad <= 1.0 and 0.0 <= f.legitimidad <= 1.0, f.id
	for bio in p.biosferas.values():
		for linaje in bio.linajes.values():
			assert all(math.isfinite(v) and v >= 0.0 for v in linaje.poblacion.values()), linaje.id


@pytest.mark.parametrize("era", creacion.ERAS_INICIO)
def test_humo_treinta_turnos_con_el_jugador_automatico(contenido, era):
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 5, "humo", era_inicio=era)
	bot.jugar(motor, 30)
	assert motor.partida.turno == 30 and not motor.partida.terminada
	_sano(motor)


def test_la_partida_automatica_es_reproducible(contenido):
	from omnigenesis.nucleo import persistencia

	huellas = []
	for _ in range(2):
		motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 31, "repetida", era_inicio="primitiva")
		bot.jugar(motor, 40)
		huellas.append(persistencia.huella(motor.partida))
	assert huellas[0] == huellas[1]


@pytest.mark.lenta
def test_campana_desde_la_cosmogenesis_hasta_la_industria(contenido):
	"""Semilla fija: de un mundo sin vida a una civilización industrial, sin reinicios ni errores."""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 31, "campaña")
	entradas = bot.jugar(motor, 720)
	_sano(motor)
	for era in ("cosmogenesis", "evolucion", "primitiva", "antigua", "industrial"):
		assert era in entradas, f"la campaña no ha llegado a la era {era}: {entradas}"
	orden = [entradas[e] for e in ("cosmogenesis", "evolucion", "primitiva", "antigua", "industrial")]
	assert orden == sorted(orden)
	p = motor.partida
	jugador = p.faccion_jugador()
	# La historia es una sola: el linaje de la fase biológica es la especie de la civilización.
	assert jugador.linaje == p.linaje_jugador and jugador.linaje in p.biosfera_natal().linajes
	assert any(h.tipo == "origen" for h in p.historia) and sum(1 for h in p.historia if h.tipo == "era") >= 4
	assert sum(a.cohortes.total() for a in p.asentamientos_de(jugador.id)) > 1000


@pytest.mark.lenta
def test_dos_mil_turnos_seguidos_sin_fallos_ni_cifras_imposibles(contenido):
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 7, "larga", era_inicio="primitiva")
	bot.jugar(motor, 2000)
	_sano(motor)
	p = motor.partida
	assert p.turno == 2000
	# El estado no crece sin control: la cronología y los avisos están acotados.
	assert len(p.historia) <= 20000 and len(p.avisos) <= 700 and len(p.estadisticas) <= 420
	assert any(f.viva for f in p.facciones.values())


@pytest.mark.lenta
def test_una_civilizacion_interestelar_puede_vivir_en_paz(contenido):
	"""Lado «pacífico» del criterio K a escala interestelar: 150 turnos sin declarar ni sufrir una guerra propia."""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 5, "paz", era_inicio="interestelar")
	bot.jugar(motor, 150, pacifica=True)
	_sano(motor)
	p = motor.partida
	jugador = p.faccion_jugador()
	assert jugador.viva and p.asentamientos_de(jugador.id)
	assert not any(o.get("tipo") == "declarar_guerra" for o in p.registro_ordenes)
	assert motor.mundo.orden_era(jugador.era) >= motor.mundo.orden_era("interestelar")


@pytest.mark.lenta
@pytest.mark.parametrize("semilla", [7, 31])
def test_partida_pacifica_llega_a_la_era_interestelar_desde_la_contemporanea(contenido, semilla):
	"""Criterio K: sin declarar ninguna guerra, una civilización pasa por la era orbital y la interplanetaria y alcanza la interestelar.

	Medido en la quinta ronda con dos rivales: semilla 7 en el turno 643 y semilla 31 en el 374 (la 31 ya no se
	queda en la era interplanetaria: hay una ruta de hábitats orbitales para los sistemas sin más mundos al alcance).
	"""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), semilla, "pacifica", era_inicio="contemporanea")
	entradas: dict[str, int] = {}
	completadas: set[str] = set()
	while "interestelar" not in entradas and motor.partida.turno < 800:
		_apuntar(entradas, bot.jugar(motor, 50, pacifica=True))
		# El registro de misiones antiguas se va aligerando: se apunta lo completado según se juega.
		completadas |= {m.tipo for m in motor.partida.misiones.values() if m.faccion == motor.partida.jugador and m.estado == "completada"}
	_sano(motor)
	p = motor.partida
	assert "orbital" in entradas and "interplanetaria" in entradas and "interestelar" in entradas, entradas
	assert not [c for c in p.conflictos.values() if c.agresor == p.jugador], "El jugador automático pacífico no debe declarar guerras"
	assert not [o for o in p.registro_ordenes if o.get("tipo") in ("declarar_guerra", "atacar")]
	# Las transiciones espaciales se han cumplido con hechos, no por el paso del tiempo.
	assert {"lanzamiento_satelite", "estacion"} <= completadas, completadas
	# Se vive fuera del mundo natal: en colonias de otros mundos o, donde no hay mundos al alcance (semilla 31), en hábitats en órbita.
	assert any(a.faccion == p.jugador and (a.cuerpo != p.cuerpo_natal or a.tipo in ("estacion", "habitat_orbital")) for a in p.asentamientos.values())
	assert "colonizacion" in completadas or sum(1 for a in p.asentamientos_de(p.jugador) if a.tipo in ("estacion", "habitat_orbital")) >= 4


@pytest.mark.lenta
def test_campana_completa_desde_la_cosmogenesis_hasta_las_estrellas(contenido):
	"""Una campaña entera, desde la química de la vida, llega a la era interestelar sin guerras (semilla medida: 7)."""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 7, "campaña")
	entradas = bot.jugar(motor, 1400, pacifica=True)
	_sano(motor)
	orden = ["cosmogenesis", "evolucion", "primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar"]
	assert all(era in entradas for era in orden), entradas
	assert [entradas[e] for e in orden] == sorted(entradas[e] for e in orden)


def test_una_ruta_trae_materia_prima_a_un_taller_parado(contenido):
	"""Un taller sin materia no consume nada; la ruta debe traérsela igualmente (antes no lo hacía)."""
	from omnigenesis.nucleo import comun
	from omnigenesis.nucleo.sistemas import logistica

	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=0), 5, "ruta", era_inicio="antigua")
	p = motor.partida
	lugares = sorted(p.asentamientos_de(p.jugador), key=lambda a: -a.cohortes.total())
	assert len(lugares) >= 2
	taller, almacen = lugares[0], lugares[1]
	edificios = contenido.de("edificios")
	transformador = next(i for i, d in sorted(edificios.items()) if d.get("entradas", {}).get("mineral") and d.get("era_minima") in ("primitiva", "antigua"))
	taller.edificios[transformador] = E.Edificado(cantidad=1)
	taller.inventario.pop("mineral", None)
	comun.meter(almacen.inventario, "mineral", 500.0)
	ruta = next((r for r in p.rutas.values() if {r.origen, r.destino} == {taller.id, almacen.id}), None)
	if ruta is None:
		assert motor.ordenar({"tipo": "crear_ruta", "origen": almacen.id, "destino": taller.id}).ok
	for _ in range(6):
		motor.avanzar_turno()
	movido = taller.flujos.get("mineral", {}).get("importado", 0.0) + taller.inventario.get("mineral", 0.0) + taller.flujos.get("mineral", {}).get("consumido", 0.0)
	assert movido > 0.0, logistica.rutas_de(motor.mundo, p.jugador)


@pytest.mark.lenta
@pytest.mark.parametrize("semilla", [7, 31])
def test_de_la_era_interestelar_a_la_intergalactica_sin_guerras(contenido, semilla):
	"""Las dos transiciones galácticas se cumplen jugando: colonias en otras estrellas con rutas, y una megaestructura de escala estelar."""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), semilla, "galaxia", era_inicio="interestelar")
	entradas: dict[str, int] = {}
	while "intergalactica" not in entradas and motor.partida.turno < 600:
		_apuntar(entradas, bot.jugar(motor, 50, pacifica=True))
	_sano(motor)
	p = motor.partida
	# Medido en la quinta ronda (los sistemas cuentan con 500 habitantes): galáctica en el turno 300 e intergaláctica en el 308.
	assert "galactica" in entradas and "intergalactica" in entradas, entradas
	assert entradas["galactica"] >= 40, entradas
	propios = p.asentamientos_de(p.jugador)
	assert len({":".join(a.cuerpo.split(":")[:3]) for a in propios}) >= 4, "debe haber colonias en otros sistemas"
	assert any(r.faccion == p.jugador and r.tipo == "interestelar" for r in p.rutas.values())
	assert any(m.faccion == p.jugador and m.terminado for m in p.megaproyectos.values())
	assert not [o for o in p.registro_ordenes if o.get("tipo") in ("declarar_guerra", "atacar")]


@pytest.mark.lenta
@pytest.mark.parametrize("semilla", [7, 31, 44])
def test_de_la_era_intergalactica_a_la_trascendencia_con_una_expedicion(contenido, semilla):
	"""Una expedición intergaláctica real funda un dominio en otra galaxia y abre la era de trascendencia, que sigue siendo jugable."""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), semilla, "cosmos", era_inicio="intergalactica")
	entradas: dict[str, int] = {}
	llego_la_expedicion = False
	p = motor.partida
	for _ in range(7):
		_apuntar(entradas, bot.jugar(motor, 50, pacifica=True))
		# El registro de misiones antiguas se aligera con el tiempo: se mira según se juega.
		llego_la_expedicion = llego_la_expedicion or any(m.faccion == p.jugador and m.tipo == "expedicion_intergalactica" and m.estado == "completada" for m in p.misiones.values())
	_sano(motor)
	assert "trascendencia" in entradas and 40 <= entradas["trascendencia"] <= 200, entradas
	assert llego_la_expedicion
	assert any(d.faccion == p.jugador and d.galaxia != "gal:0" for d in p.dominios.values())
	# La trascendencia no termina la partida: se han jugado más de doscientos turnos en ella.
	assert not p.terminada and p.turno - entradas["trascendencia"] >= 200


ERAS_EN_ORDEN = ["cosmogenesis", "evolucion", "primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar",
	"galactica", "intergalactica", "trascendencia"]


@pytest.mark.lenta
def test_una_sola_partida_va_de_la_cosmogenesis_a_la_trascendencia_y_gana(contenido):
	"""Las doce eras en una misma partida, sin empezar en ninguna avanzada, y con una victoria anotada (semilla medida: 202)."""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 202, "entera")
	p = motor.partida
	p.config.victorias = sorted(contenido.de("victorias"))
	entradas: dict[str, int] = {p.era_mundo: 0}
	while "trascendencia" not in entradas and p.turno < 2200:
		_apuntar(entradas, bot.jugar(motor, 100, pacifica=True))
	_sano(motor)
	assert all(era in entradas for era in ERAS_EN_ORDEN), entradas
	assert [entradas[e] for e in ERAS_EN_ORDEN] == sorted(entradas[e] for e in ERAS_EN_ORDEN)
	bot.jugar(motor, 20, pacifica=True)
	logradas = p.banderas.get("victorias_logradas", {})
	assert "supervivencia" in logradas and len(logradas) >= 2, logradas
	assert not p.terminada, "una victoria nunca cierra la partida"
	assert not [o for o in p.registro_ordenes if o.get("tipo") in ("declarar_guerra", "atacar") and o.get("faccion") == p.jugador]


@pytest.mark.lenta
def test_quedarse_parado_muchos_turnos_no_cierra_el_camino(contenido, monkeypatch):
	"""No hay límite de tiempo: tras 1.500 turnos sin investigar nada en la era antigua, la partida sigue pudiendo avanzar."""
	from omnigenesis.nucleo import piloto

	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 7, "despacio", era_inicio="antigua")
	p = motor.partida
	with monkeypatch.context() as parada:
		parada.setattr(piloto, "_investigar", lambda *_a, **_k: None)
		bot.jugar(motor, 1500, pacifica=True)
	_sano(motor)
	jugador = p.faccion_jugador()
	assert not p.terminada and jugador is not None and jugador.viva
	assert sum(a.cohortes.total() for a in p.asentamientos_de(jugador.id)) > 500, "el pueblo sigue vivo tras la larga espera"
	entradas = bot.jugar(motor, 900, pacifica=True)
	_sano(motor)
	assert "industrial" in entradas and "contemporanea" in entradas, f"tras la espera ya no se puede avanzar: {entradas}"
