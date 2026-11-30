"""Pruebas de la tercera ronda de equilibrio: cabos sueltos y reglas nuevas.

Cubren lo que quedó sin prueba en las rondas anteriores (ataque espacial lanzado como misión,
facción nacida de un dominio independiente) y las reglas añadidas en esta: naves que esperan en
órbita, profundidad minera por era, observación de mundos lejanos, planificación de obras y
plantilla de arca intergaláctica.
"""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import creacion, planificacion
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import conflictos, dominios, economia, exploracion, ingenieria, misiones

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo


def _partida(contenido, era: str, semilla: int = 7, rivales: int = 1):
	"""Partida de inicio avanzado con su motor."""
	return creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=rivales), semilla, "prueba", era_inicio=era)


def _nave_militar(motor, faccion, lugar: str) -> E.Nave:
	"""Construye de golpe una nave de guerra con la mejor plantilla (solo para montar la prueba)."""
	plantillas = ingenieria.plantillas(motor.mundo, faccion, "militar")
	assert plantillas, "la facción debería saber diseñar una nave militar en la era interestelar"
	resultado = motor.ordenar({"tipo": "crear_diseno", "faccion": faccion.id, "nombre": f"guerra {faccion.id}", "componentes": plantillas[0]["componentes"], "proposito": "militar"})
	assert resultado.ok, resultado.mensaje
	diseno = max((d for d in motor.partida.disenos.values() if d.faccion == faccion.id and d.proposito == "militar"), key=lambda d: d.id)
	return ingenieria.crear_nave(motor.mundo, faccion, diseno, lugar)


def test_ataque_espacial_lanzado_como_mision_pasa_por_el_combate_de_conflictos(contenido):
	motor = _partida(contenido, "interestelar")
	p = motor.partida
	jugador = p.faccion_jugador()
	rival = next(f for f in p.facciones.values() if f.id != jugador.id)
	conflictos.iniciar_guerra(motor.mundo, jugador.id, rival.id, "humillacion")
	capital = p.asentamientos[jugador.capital]
	capital.inventario.update({"combustible": 1e7, "alimento": 1e7, "agua": 1e7})
	propia = _nave_militar(motor, jugador, capital.id)
	propia.cantidad = 6
	objetivo = "cue:0:0:6"
	enemiga = _nave_militar(motor, rival, objetivo)
	enemiga.lugar = objetivo
	plan = misiones.planificar(motor.mundo, jugador, "ataque", [propia.id], capital.id, objetivo, {})
	assert plan["viable"], plan["motivos"]
	assert motor.ordenar({"tipo": "lanzar_mision", "mision": "ataque", "naves": [propia.id], "origen": capital.id, "destino": objetivo, "datos": {}}).ok
	mision = max(p.misiones.values(), key=lambda m: m.id)
	for _ in range(plan["turnos"] + 3):
		motor.avanzar_turno()
		if "combate" in mision.datos or mision.estado in ("completada", "fracasada"):
			break
	assert "combate" in mision.datos, mision.informe
	assert mision.datos["combate"]["resultado"]
	# Ninguna nave queda a medias: las destruidas desaparecen y dejan restos recuperables.
	assert all(n.cantidad > 0 for n in p.naves.values())
	if enemiga.id not in p.naves:
		assert any(r for r in p.restos.values())


def test_una_faccion_nacida_de_un_dominio_independiente_no_rompe_nada(contenido):
	motor = _partida(contenido, "galactica")
	p = motor.partida
	jugador = p.faccion_jugador()
	identificador = p.nuevo_id("dom")
	dominio = E.Dominio(id=identificador, nombre="Brazo lejano", faccion=jugador.id, galaxia="gal:0", poblacion=5e6, industria=4000.0, ciencia=900.0, energia=50000.0, sistemas=6,
		fundado_turno=p.turno, cultura=jugador.cultura)
	p.dominios[identificador] = dominio
	nueva = dominios.independizar(motor.mundo, dominio, True)
	assert not p.asentamientos_de(nueva.id) and dominio.faccion == nueva.id and nueva.origen_faccion == jugador.id
	errores_antes = sum(1 for a in p.avisos if a.categoria == "error")
	for _ in range(25):
		motor.avanzar_turno()
	assert sum(1 for a in p.avisos if a.categoria == "error") == errores_antes
	assert nueva.viva, "una facción con un dominio sigue existiendo aunque no tenga asentamientos"
	assert dominio.poblacion > 0


def test_una_nave_que_llega_de_un_viaje_espera_en_orbita(contenido):
	motor = _partida(contenido, "interestelar")
	p = motor.partida
	jugador = p.faccion_jugador()
	capital = p.asentamientos[jugador.capital]
	capital.inventario.update({"combustible": 1e7, "alimento": 1e7, "agua": 1e7})
	plantillas = ingenieria.plantillas(motor.mundo, jugador, "transporte")
	assert motor.ordenar({"tipo": "crear_diseno", "nombre": "carguero", "componentes": plantillas[0]["componentes"], "proposito": "transporte"}).ok
	diseno = max((d for d in p.disenos.values() if d.faccion == jugador.id and d.proposito == "transporte"), key=lambda d: d.id)
	nave = ingenieria.crear_nave(motor.mundo, jugador, diseno, capital.id)
	assert not nave.en_orbita
	colonia = next(a for a in p.asentamientos_de(jugador.id) if a.cuerpo != capital.cuerpo)
	assert motor.ordenar({"tipo": "lanzar_mision", "mision": "transporte", "naves": [nave.id], "origen": capital.id, "destino": colonia.id, "datos": {}}).ok
	for _ in range(40):
		motor.avanzar_turno()
		if not nave.mision:
			break
	assert nave.lugar == colonia.id and nave.en_orbita
	# Para volver no hay que subirla otra vez desde la superficie: la colonia no tiene plataformas y aun así puede salir.
	vuelta = misiones.planificar(motor.mundo, jugador, "transporte", [nave.id], colonia.id, capital.id, {})
	assert not any("poner en órbita" in str(motivo.get("texto", "")) for motivo in vuelta["motivos"])


def test_la_tecnica_de_cada_era_alcanza_mas_hondo_en_los_yacimientos(contenido):
	mundo = crear_mundo(contenido)
	antigua, _a = crear_faccion_con_asentamiento(mundo, era="antigua")
	assert economia.profundidad_minera(mundo, antigua, "mineral") == pytest.approx(1.0)
	industrial = E.Faccion(id="x", era="industrial", era_maxima="industrial")
	estelar = E.Faccion(id="y", era="interestelar", era_maxima="interestelar")
	assert economia.profundidad_minera(mundo, industrial, "mineral") > 1.0
	assert economia.profundidad_minera(mundo, estelar, "mineral") > economia.profundidad_minera(mundo, industrial, "mineral")
	# Lo renovable no cambia con la técnica.
	assert economia.profundidad_minera(mundo, estelar, "alimento") == 1.0 and economia.profundidad_minera(mundo, estelar, "agua") == 1.0


def test_el_planeta_natal_no_se_agota_en_unos_turnos_con_industria_estelar(contenido):
	motor = _partida(contenido, "interestelar")
	p = motor.partida
	bio = p.biosferas[p.cuerpo_natal]
	antes = sum(h.yacimientos.get("mineral", 0.0) for h in bio.habitats.values())
	for _ in range(40):
		motor.avanzar_turno()
	despues = sum(h.yacimientos.get("mineral", 0.0) for h in bio.habitats.values())
	assert antes > 0 and despues > antes * 0.7


def test_observar_un_sistema_acaba_cartografiando_sus_mundos(contenido):
	motor = _partida(contenido, "interestelar")
	p = motor.partida
	jugador = p.faccion_jugador()
	from omnigenesis.nucleo import universo
	cercano = universo.sistemas_cercanos(p, p.sistema_natal, 30.0, 3)[0][0]
	for _ in range(60):
		# Primero el barrido general tiene que detectarlo; solo entonces se le puede apuntar.
		if exploracion.nivel(jugador, cercano) >= 1:
			break
		motor.avanzar_turno()
	assert motor.ordenar({"tipo": "observar", "objetivo": cercano}).ok
	for _ in range(60):
		motor.avanzar_turno()
		if all(exploracion.nivel(jugador, c) >= 2 for c in universo.sistema(p.semilla, cercano)["cuerpos"]):
			break
	assert exploracion.nivel(jugador, cercano) >= 2
	assert all(exploracion.nivel(jugador, c) >= 2 for c in universo.sistema(p.semilla, cercano)["cuerpos"])
	assert "observar" not in jugador.banderas


def test_el_planificador_encarga_lo_que_falta_y_no_fabricas_sin_materia(contenido):
	motor = _partida(contenido, "contemporanea")
	p = motor.partida
	jugador = p.faccion_jugador()
	capital = p.asentamientos[jugador.capital]
	motor.avanzar_turno()
	# Se quitan los servicios: debe proponer edificios de servicios en cantidad, con un motivo.
	definiciones = contenido.de("edificios")
	for identificador in [i for i in capital.edificios if "servicios" in definiciones[i].get("salidas", {})]:
		del capital.edificios[identificador]
	motor.avanzar_turno()
	ordenes = planificacion.obras_para_necesidades(motor.mundo, jugador, capital)
	de_servicios = [o for o in ordenes if "servicios" in definiciones[o["edificio"]].get("salidas", {})]
	assert de_servicios and de_servicios[0]["cantidad"] >= 1 and de_servicios[0]["motivo"]
	assert all(o["tipo"] == "construir" and o["asentamiento"] == capital.id for o in ordenes)
	# Y lo que propone se puede encargar de verdad con la orden normal.
	assert motor.ordenar({k: v for k, v in de_servicios[0].items() if k != "motivo"}).ok


def test_hay_plantilla_de_arca_intergalactica_cuando_se_sabe_hacer(contenido):
	motor = _partida(contenido, "galactica")
	jugador = motor.partida.faccion_jugador()
	assert not any(pl["cifras"].get("intergalactico", 0) > 0 for pl in ingenieria.plantillas(motor.mundo, jugador, "generacional"))
	for tec in ("propulsion_intergalactica", "arcas_intergalacticas"):
		jugador.tecnologias[tec] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	arcas = [pl for pl in ingenieria.plantillas(motor.mundo, jugador, "generacional") if pl["cifras"].get("intergalactico", 0) > 0]
	assert arcas and arcas[0]["cifras"]["colonos"] > 0


def test_una_fabrica_que_da_servicios_no_para_por_tener_el_almacen_lleno(contenido):
	mundo = crear_mundo(contenido)
	faccion, asentamiento = crear_faccion_con_asentamiento(mundo, 4000.0, "antigua")
	crear_habitat(mundo, yacimientos={"agua": 100.0, "alimento": 200.0})
	asentamiento.edificios["casa_curacion"] = E.Edificado(cantidad=2)
	asentamiento.inventario.update({"fibras": 5000.0, "medicinas": 1e6, "alimento": 1e6, "agua": 1e6})
	economia.turno(mundo)
	assert asentamiento.edificios["casa_curacion"].causa != "sin_demanda"
