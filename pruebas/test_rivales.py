"""Las civilizaciones rivales progresan por sus medios, con la misma lógica que un jugador competente.

Son pruebas lentas (campañas enteras). Comprueban lo que se vio en partidas ejecutadas: los
rivales no se quedan atrás, comercian entre ellos y no reciben información ni ventajas ocultas.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "herramientas"))

import partida_automatica as PA  # noqa: E402

from omnigenesis.nucleo import comun, creacion, datos, piloto  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402
from omnigenesis.nucleo.sistemas import ia  # noqa: E402

from .conftest import crear_faccion_con_asentamiento, crear_mundo  # noqa: E402


def _eras(motor) -> tuple[int, list[int]]:
	"""Orden de era del jugador y de cada rival vivo nacido en el mundo natal."""
	p = motor.partida
	mundo = motor.mundo
	jugador = p.faccion_jugador()
	rivales = [mundo.orden_era(f.era) for f in p.facciones.values() if f.viva and not f.es_jugador and f.linaje and p.asentamientos_de(f.id)
		and any(a.cuerpo == p.cuerpo_natal for a in p.asentamientos_de(f.id))]
	return mundo.orden_era(jugador.era), rivales


@pytest.mark.lenta
@pytest.mark.parametrize("semilla", [7, 23])
def test_los_rivales_siguen_el_ritmo_del_jugador(semilla):
	contenido = datos.cargar(con_mods=False)
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), semilla, "rivales")
	# Lo medido en las campañas: en el turno 500 al menos dos rivales van como mucho una era por detrás del
	# jugador; en el 1.000 al menos uno sigue a su altura y ninguno se ha quedado en las eras preindustriales
	# (antes de compartir el piloto seguían todos en la era antigua).
	industrial = motor.mundo.orden_era("industrial")
	for hasta, minimo_cerca in ((500, 2), (1000, 1)):
		PA.jugar(motor, hasta - motor.partida.turno)
		jugador, rivales = _eras(motor)
		cerca = [r for r in rivales if r >= jugador - 1]
		assert len(cerca) >= minimo_cerca, f"Turno {hasta}: jugador en la era {jugador} y rivales en {rivales}"
	assert len([r for r in rivales if r >= industrial]) >= 2, f"Rivales en {rivales}"
	p = motor.partida
	entre_rivales = [t for t in p.tratados.values() if not any(p.facciones[parte].es_jugador for parte in t.partes if parte in p.facciones)]
	assert entre_rivales, "Las civilizaciones de la IA no han firmado ningún tratado entre ellas"
	assert not [a for a in p.avisos if a.categoria == "error"]


def test_el_piloto_de_la_ia_ordena_por_el_camino_normal_y_apunta_los_rechazos(contenido):
	mundo = crear_mundo(contenido)
	jugador, _ = crear_faccion_con_asentamiento(mundo, 800, "antigua")
	rival, lugar = crear_faccion_con_asentamiento(mundo, 800, "antigua", jugador=False, region="reg:0:0:2:1")
	dadas: list[dict] = []
	mando = piloto.Mando(mundo, rival, lambda orden: (dadas.append(orden), ia._ordenar(mundo, orden))[1])
	for _ in range(12):
		mundo.partida.turno += 1
		piloto.gobernar(mando)
	assert dadas, "El piloto no ha dado ninguna orden"
	assert all(orden.get("faccion") == rival.id for orden in dadas), "El piloto ha ordenado en nombre de otra facción"
	assert mando.hechas + sum(mando.rechazos.values()) == len(dadas)
	# Nada de lo ordenado toca al jugador ni sus asentamientos.
	propios = {a.id for a in mundo.partida.asentamientos_de(rival.id)}
	assert all(orden.get("asentamiento", lugar.id) in propios for orden in dadas if "asentamiento" in orden)


def test_la_ia_no_apaga_campos_ni_pozos_por_ahorrar(contenido):
	"""Regresión: por reservar herramientas para un prototipo se apagaban los campos y el pueblo moría de hambre."""
	mundo = crear_mundo(contenido)
	rival, lugar = crear_faccion_con_asentamiento(mundo, 900, "antigua", jugador=False, inventario={"alimento": 500.0, "herramientas": 5.0})
	lugar.edificios["campo_cultivo"] = E.Edificado(cantidad=5)
	lugar.edificios["pozo"] = E.Edificado(cantidad=1)
	mando = piloto.Mando(mundo, rival, lambda orden: ia._ordenar(mundo, orden))
	for _ in range(30):
		mundo.partida.turno += 1
		piloto.gobernar(mando)
	assert lugar.edificios["campo_cultivo"].activo
	assert lugar.edificios["pozo"].activo


def test_el_fallo_de_soporte_vital_no_cae_en_un_mundo_habitable(contenido):
	"""Regresión: la crisis caía en la capital natal, que pasaba a necesitar soporte vital y perdía casi toda su gente."""
	from omnigenesis.nucleo.sistemas import crisis

	mundo = crear_mundo(contenido)
	faccion, capital = crear_faccion_con_asentamiento(mundo, 5000, "interplanetaria")
	assert crisis.desencadenar(mundo, "fallo_soporte_vital", faccion) is None
	colonia = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:4:0", "cue:0:0:4", 50, "colonia")
	colonia.soporte_vital = 0.3
	activa = crisis.desencadenar(mundo, "fallo_soporte_vital", faccion)
	assert activa is not None and activa.lugar == colonia.id
	assert capital.soporte_vital == 1.0


@pytest.mark.lenta
def test_la_ia_declara_guerras_con_motivo_y_firma_la_paz():
	"""En una partida con guerras, alguna civilización de la IA empieza una y esa guerra acaba en paz; en un mundo en paz, ninguna."""
	contenido = datos.cargar(con_mods=False)
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 11, "guerras", era_inicio="antigua")
	PA.jugar(motor, 450, False)
	p = motor.partida
	jugador = p.faccion_jugador()
	de_la_ia = [c for c in p.conflictos.values() if not c.civil and c.agresor != jugador.id]
	assert de_la_ia, "ninguna civilización de la IA ha declarado una guerra en 450 turnos"
	assert any(c.fin_turno >= 0 and c.resultado == "paz_negociada" for c in de_la_ia), [(c.agresor, c.defensor, c.inicio_turno, c.fin_turno, c.resultado) for c in de_la_ia]
	assert jugador.viva and p.asentamientos_de(jugador.id), "el jugador que se defiende y negocia no desaparece"
	en_paz = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 11, "paz", era_inicio="antigua")
	PA.jugar(en_paz, 300, True)
	assert not [c for c in en_paz.partida.conflictos.values() if not c.civil], "en un mundo en paz nadie declara guerras"
