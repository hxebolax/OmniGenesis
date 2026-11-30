"""Pruebas de la quinta ronda de equilibrio: la partida entera y sin límite de tiempo.

Cubren las reglas que hacen posible ir de la cosmogénesis a la trascendencia en una sola
partida y que nadie pierda por ir despacio: cadenas de materiales sin círculos cerrados,
alternativas a todo lo que se agota, mundo natal de cada facción, sistemas estelares que
cuentan cuando han arraigado, crisis que dependen de la gestión e inicio en la era de evolución.
"""

from __future__ import annotations

from omnigenesis.nucleo import comun, condiciones, creacion
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import crisis

from .conftest import crear_faccion_con_asentamiento, crear_mundo

ERAS = ["primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar", "galactica", "intergalactica", "trascendencia"]


def test_ningun_material_necesita_de_si_mismo_para_empezar_a_fabricarse(contenido):
	"""Partiendo de lo que da la tierra, se puede llegar a fabricar todo lo que cuesta algún edificio.

	El fallo que paraba las campañas: todo costaba nanomateriales, la nanofábrica pedía silicatos y
	las fuentes de silicatos costaban nanomateriales.
	"""
	edificios = contenido.de("edificios")
	primarios = {"madera", "piedra", "fibras", "arcilla", "alimento", "agua"}
	tengo = set(primarios)
	# Lo que sale de un yacimiento se tiene si el extractor se puede levantar con lo que ya se tiene.
	cambio = True
	while cambio:
		cambio = False
		for ficha in edificios.values():
			salidas = set(ficha.get("salidas", {})) - tengo - {"energia"}
			if not salidas:
				continue
			if set(ficha.get("coste", {})) <= tengo and set(ficha.get("entradas", {})) - {"herramientas"} <= tengo:
				tengo |= salidas
				cambio = True
	necesarios = set()
	for ficha in edificios.values():
		necesarios |= set(ficha.get("coste", {})) | set(ficha.get("entradas", {}))
	assert not sorted(necesarios - tengo - {"energia"}), f"materiales que nunca se pueden empezar a fabricar: {sorted(necesarios - tengo)}"


def test_todo_lo_que_se_agota_tiene_una_fuente_que_no_se_agota(contenido):
	"""Agua, madera, mineral, metales y aleaciones tienen un edificio que no depende de un yacimiento ni del carbón."""
	edificios = contenido.de("edificios")
	for recurso in ("agua", "madera", "mineral"):
		libres = [i for i, f in edificios.items() if recurso in f.get("salidas", {}) and not f.get("requiere_yacimiento") and ERAS.index(f["era_minima"]) <= ERAS.index("contemporanea")]
		assert libres, f"{recurso} solo sale de yacimientos"
	sin_carbon = [i for i, f in edificios.items() if "aleaciones" in f.get("salidas", {}) and "carbon" not in f.get("entradas", {}) and ERAS.index(f["era_minima"]) <= ERAS.index("contemporanea")]
	assert sin_carbon, "las aleaciones dependen siempre del carbón"


def test_el_mundo_natal_es_el_de_cada_faccion(contenido):
	mundo = crear_mundo(contenido)
	jugador, capital = crear_faccion_con_asentamiento(mundo, poblacion=1000.0)
	otra, lejana = crear_faccion_con_asentamiento(mundo, poblacion=1000.0, jugador=False)
	mundo.partida.cuerpo_natal = capital.cuerpo
	lejana.cuerpo = "cue:0:77:3"
	assert comun.cuerpo_natal_de(mundo, jugador) == capital.cuerpo
	assert comun.cuerpo_natal_de(mundo, otra) == "cue:0:77:3"
	# Una civilización nacida en otra estrella no tiene «colonias fuera» por el mero hecho de vivir en su casa.
	fuera = condiciones.evaluar_una(mundo, otra, {"tipo": "asentamientos_fuera_min", "ambito": "cuerpo", "valor": 1})
	assert not fuera.cumple and fuera.actual == 0


def test_un_sistema_cuenta_cuando_su_colonia_ha_arraigado(contenido):
	mundo = crear_mundo(contenido)
	jugador, capital = crear_faccion_con_asentamiento(mundo, poblacion=5000.0)
	_misma, colonia = crear_faccion_con_asentamiento(mundo, poblacion=120.0, jugador=False)
	colonia.faccion = jugador.id
	colonia.cuerpo = "cue:0:42:1"
	con_gente = {"tipo": "sistemas_min", "valor": 2, "poblacion": 500}
	assert condiciones.evaluar_una(mundo, jugador, {"tipo": "sistemas_min", "valor": 2}).cumple
	assert not condiciones.evaluar_una(mundo, jugador, con_gente).cumple
	colonia.cohortes.adultos += 600.0
	assert condiciones.evaluar_una(mundo, jugador, con_gente).cumple


def test_las_crisis_propias_dependen_de_como_va_la_civilizacion(contenido):
	mundo = crear_mundo(contenido)
	faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=2000.0)
	faccion.estabilidad, faccion.deuda = 1.0, 0.0
	lugar.bienestar, lugar.salud = 1.0, 1.0
	lugar.carencias = {}
	en_orden = crisis.factor_fragilidad(mundo, faccion)
	faccion.estabilidad = 0.2
	lugar.bienestar, lugar.salud = 0.3, 0.5
	lugar.carencias = {"alimento": 50.0}
	al_borde = crisis.factor_fragilidad(mundo, faccion)
	assert crisis.fragilidad(mundo, faccion) > 0.6
	assert en_orden < 0.5 < 1.0 < al_borde


def test_el_inicio_en_la_era_de_evolucion_no_trae_la_mente_hecha(contenido):
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=1), 5, "evolución", era_inicio="evolucion")
	p = motor.partida
	linaje = p.biosfera_natal().linajes[p.linaje_jugador]
	assert p.fase == "biologica" and p.era_mundo == "evolucion"
	assert not linaje.rasgos.get("cognicion") and not linaje.rasgos.get("manipulacion")
	for _ in range(20):
		motor.avanzar_turno()
	assert p.fase == "biologica", "sin evolucionar una mente no se pasa a la fase social"
