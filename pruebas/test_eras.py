"""Transiciones de era: conservación (criterio G), rutas alternativas, retroceso y recuperación."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import creacion
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import eras

SEMILLA = 31


def _social(contenido, era="primitiva", semilla=SEMILLA):
	"""Partida que empieza ya en la fase social."""
	return creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2, crisis="ninguna"), semilla, "prueba", era_inicio=era)


def _dominar(mundo, faccion, era):
	"""Da por adoptadas todas las tecnologías de una era."""
	for identificador, tec in mundo.contenido.de("tecnologias").items():
		if tec["era"] == era and not tec.get("especulativa"):
			faccion.tecnologias[identificador] = E.EstadoTec(E.TEC_ADOPTADA, tec["coste"], 1.0)


def test_criterio_g_de_la_biologia_a_la_sociedad_sin_duplicar_ni_perder(contenido):
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), SEMILLA, "prueba", era_inicio="evolucion")
	p = motor.partida
	mundo = motor.mundo
	bio = p.biosfera_natal()
	assert p.fase == "biologica" and p.linaje_jugador in bio.linajes
	por_unidad = float(mundo.ajuste("eras", "personas_por_unidad", 1.0))
	antes_unidades = sum(sum(linaje.poblacion.values()) for linaje in bio.linajes.values())
	habitats_antes = {i: id(h) for i, h in bio.habitats.items()}
	linajes_antes = set(bio.linajes)
	historia_antes = [(h.turno, h.tipo, h.texto) for h in p.historia]
	jugador = eras.a_fase_social(mundo)
	assert jugador is not None and p.fase == "social" and p.jugador == jugador.id and p.era_mundo == "primitiva"
	# La especie de la facción es el mismo linaje, y los hábitats son las mismas regiones (mismos objetos).
	assert jugador.linaje == p.linaje_jugador and set(bio.linajes) == linajes_antes
	assert {i: id(h) for i, h in bio.habitats.items()} == habitats_antes
	# Población: lo que sale de los linajes es exactamente lo que entra en los clanes.
	en_clanes = sum(a.cohortes.total() for a in p.asentamientos.values())
	despues_unidades = sum(sum(linaje.poblacion.values()) for linaje in bio.linajes.values())
	assert en_clanes > 0
	assert antes_unidades == pytest.approx(despues_unidades + en_clanes / por_unidad, rel=1e-9)
	# Nada duplicado: una región, un asentamiento; un asentamiento, una facción que existe.
	regiones = [a.region for a in p.asentamientos.values()]
	assert len(regiones) == len(set(regiones)) and all(r in bio.habitats for r in regiones)
	assert all(a.faccion in p.facciones for a in p.asentamientos.values())
	assert 1 <= len(p.facciones) <= 1 + p.config.num_rivales
	assert sum(1 for f in p.facciones.values() if f.es_jugador) == 1
	# La cronología anterior sigue ahí, intacta y en el mismo orden, y se le añade la transición.
	assert [(h.turno, h.tipo, h.texto) for h in p.historia][: len(historia_antes)] == historia_antes
	assert any(h.tipo == "era" for h in p.historia[len(historia_antes):])


def test_cambiar_de_era_dentro_de_la_fase_social_conserva_todo(contenido):
	motor = _social(contenido)
	p = motor.partida
	mundo = motor.mundo
	jugador = p.faccion_jugador()
	capital = p.asentamientos[jugador.capital]
	_dominar(mundo, jugador, "primitiva")
	capital.cohortes = E.Cohortes(200.0, 350.0, 60.0)
	capital.edificios["granero"] = E.Edificado(cantidad=1)
	capital.edificios["casa_consejo"] = E.Edificado(cantidad=1)
	jugador.relaciones["fac_inventada"] = E.Relacion(contacto=True, opinion=0.3)
	ids = (sorted(p.asentamientos), sorted(p.facciones), sorted(p.rutas))
	inventarios = {a.id: dict(a.inventario) for a in p.asentamientos.values()}
	poblacion = {a.id: a.cohortes.total() for a in p.asentamientos.values()}
	historia = len(p.historia)
	tesoro = jugador.tesoro
	eras.turno(mundo)
	assert jugador.era == "antigua" and jugador.era_maxima == "antigua" and p.era_mundo == "antigua"
	assert (sorted(p.asentamientos), sorted(p.facciones), sorted(p.rutas)) == ids
	assert {a.id: dict(a.inventario) for a in p.asentamientos.values()} == inventarios
	assert {a.id: a.cohortes.total() for a in p.asentamientos.values()} == poblacion
	assert jugador.tesoro == tesoro and jugador.relaciones["fac_inventada"].opinion == 0.3
	assert len(p.historia) >= historia + 1 and p.historia[-1].tipo == "era"


def test_hay_rutas_alternativas_y_se_explica_lo_que_falta(contenido):
	motor = _social(contenido)
	mundo = motor.mundo
	jugador = motor.partida.faccion_jugador()
	informe = eras.progreso(mundo)
	assert informe["era"] == "primitiva" and informe["siguiente"] == "antigua" and not informe["cumple"]
	nombres = [ruta["ruta"] for ruta in informe["rutas"]]
	assert len(nombres) >= 2 and len(set(nombres)) == len(nombres)
	for ruta in informe["rutas"]:
		assert ruta["condiciones"] and all("texto" in c and "actual" in c and "objetivo" in c for c in ruta["condiciones"])
	# Cumplir una sola ruta (la de ciudad única) basta, aunque las otras no se cumplan.
	_dominar(mundo, jugador, "primitiva")
	capital = motor.partida.asentamientos[jugador.capital]
	capital.cohortes = E.Cohortes(200.0, 350.0, 60.0)
	capital.edificios["granero"] = E.Edificado(cantidad=1)
	capital.edificios["casa_consejo"] = E.Edificado(cantidad=1)
	despues = eras.progreso(mundo)
	cumplidas = [ruta["ruta"] for ruta in despues["rutas"] if ruta["cumple"]]
	assert despues["cumple"] and cumplidas and len(cumplidas) < len(despues["rutas"])


def test_consultar_el_progreso_no_gasta_azar(contenido):
	motor = _social(contenido)
	estado = motor.mundo.azar.estado()
	eras.progreso(motor.mundo)
	assert motor.mundo.azar.estado() == estado


def test_retroceso_avisado_y_recuperacion(contenido):
	motor = _social(contenido, "antigua")
	p = motor.partida
	mundo = motor.mundo
	jugador = p.faccion_jugador()
	assert jugador.era == "antigua"
	gente = {a.id: (a.cohortes.jovenes, a.cohortes.adultos, a.cohortes.mayores) for a in p.asentamientos_de(jugador.id)}
	# Una catástrofe deja al pueblo en casi nada: la condición de retroceso de la era antigua.
	for a in p.asentamientos_de(jugador.id):
		a.cohortes = E.Cohortes(5.0, 10.0, 2.0)
	limite = int(mundo.ajuste("eras", "turnos_para_retroceder", 8))
	tecnologias = len(jugador.tecnologias)
	for _ in range(limite - 1):
		eras.turno(mundo)
	assert jugador.era == "antigua", "el retroceso no es inmediato: da turnos para reaccionar"
	assert any("retrocederá" in a.texto for a in p.avisos)
	eras.turno(mundo)
	assert jugador.era == "primitiva" and jugador.era_maxima == "antigua"
	assert len(jugador.tecnologias) == tecnologias, "retroceder de era no borra lo aprendido"
	# Recuperación: vuelve la gente y la civilización regresa a su era.
	for a in p.asentamientos_de(jugador.id):
		a.cohortes = E.Cohortes(*gente[a.id])
	capital = p.asentamientos[jugador.capital]
	capital.cohortes = E.Cohortes(300.0, 500.0, 100.0)
	capital.edificios.setdefault("granero", E.Edificado(cantidad=1))
	capital.edificios.setdefault("casa_consejo", E.Edificado(cantidad=1))
	eras.turno(mundo)
	assert jugador.era == "antigua"
	assert any("recupera" in h.texto for h in p.historia if h.tipo == "era")


def test_cada_faccion_lleva_su_propia_era(contenido):
	motor = _social(contenido)
	p = motor.partida
	jugador = p.faccion_jugador()
	rivales = [f for f in p.facciones.values() if not f.es_jugador]
	if not rivales:
		pytest.skip("este mundo no ha dado rivales")
	_dominar(motor.mundo, jugador, "primitiva")
	capital = p.asentamientos[jugador.capital]
	capital.cohortes = E.Cohortes(200.0, 350.0, 60.0)
	capital.edificios["granero"] = E.Edificado(cantidad=1)
	capital.edificios["casa_consejo"] = E.Edificado(cantidad=1)
	eras.turno(motor.mundo)
	assert jugador.era == "antigua" and all(r.era == "primitiva" for r in rivales)


def test_todas_las_eras_declaran_condiciones_que_el_evaluador_conoce(contenido):
	from omnigenesis.nucleo import condiciones

	for era in contenido.ordenados("eras"):
		bloques = list(era.get("condiciones", [])) + [{"todas": era.get("retroceso", [])}]
		for bloque in bloques:
			for c in bloque.get("todas", [bloque]):
				if c:
					assert c.get("tipo") in condiciones.EVALUADORES, (era["id"], c)
		if era["orden"] > 0:
			assert era.get("condiciones"), f"la era {era['id']} no declara cómo se llega a ella"
