"""Pruebas de ciencia y tecnología, incluido el criterio de aceptación B."""

from __future__ import annotations

import copy

import pytest

from omnigenesis.nucleo import comun, datos, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import modificadores, tecnologia

from .conftest import crear_faccion_con_asentamiento, crear_mundo


def _contenido_de_prueba(contenido):
	"""Contenido real más una tecnología aplicada con todos sus pasos y los edificios que pide."""
	secciones = copy.deepcopy(contenido.secciones)
	secciones.setdefault("edificios", {})
	secciones["edificios"]["taller_prueba"] = {"id": "taller_prueba", "nombre": "Taller de prueba", "categoria": "ciencia", "era_minima": "antigua", "turnos": 1}
	secciones["edificios"]["fabrica_prueba"] = {"id": "fabrica_prueba", "nombre": "Fábrica de prueba", "categoria": "industria", "era_minima": "antigua", "turnos": 1}
	secciones["tecnologias"]["tec_prueba"] = {"id": "tec_prueba", "nombre": "Telar mecánico de prueba", "era": "antigua", "rama": "industria", "tipo": "aplicada", "coste": 10,
		"requiere": [], "requiere_edificio": "taller_prueba", "prototipo": {"metales": 5}, "industria": 2, "efectos": {"produccion_industria": 0.2}}
	secciones.setdefault("unidades", {})["unidad_prueba"] = {"id": "unidad_prueba", "nombre": "Unidad de prueba", "dominio": "tierra", "era_minima": "antigua", "fuerza": 1, "requiere_tec": ["tec_prueba"]}
	return datos.Contenido(secciones=secciones)


def _orden(mundo, tipo, **campos):
	return tecnologia.ORDENES[tipo](mundo, {"tipo": tipo, **campos})


def _mundo_con_ciencia(contenido, puntos=5.0, semilla=1234):
	mundo = crear_mundo(contenido, semilla=semilla)
	faccion, asentamiento = crear_faccion_con_asentamiento(mundo)
	asentamiento.flujos["conocimiento"] = {"producido": puntos}
	asentamiento.educacion = 0.5
	return mundo, faccion, asentamiento


def test_criterio_b_investigar_no_crea_nada_y_exige_prototipo_e_industria(contenido):
	mundo, faccion, lugar = _mundo_con_ciencia(_contenido_de_prueba(contenido))
	faccion.reparto_basica = 0.0
	assert _orden(mundo, "investigar", tec="tec_prueba").ok
	assert not mundo.tiene_tec(faccion, "tec_prueba", E.TEC_CONOCIDA)
	# Sin investigar no hay prototipo posible.
	assert not _orden(mundo, "construir_prototipo", tec="tec_prueba").ok
	for _ in range(10):
		tecnologia.turno(mundo)
		if mundo.tiene_tec(faccion, "tec_prueba", E.TEC_CONOCIDA):
			break
	assert faccion.tecnologias["tec_prueba"].estado == E.TEC_CONOCIDA
	# Conocerla no la pone en uso ni crea instalaciones, naves o unidades.
	assert not mundo.tiene_tec(faccion, "tec_prueba")
	assert lugar.edificios == {} and mundo.partida.naves == {} and mundo.partida.ejercitos == {} and mundo.partida.disenos == {}
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "produccion_industria") == 0.0
	# Prototipo: hace falta el edificio y los materiales, y se consumen.
	sin_edificio = _orden(mundo, "construir_prototipo", tec="tec_prueba")
	assert not sin_edificio.ok and "Taller de prueba" in sin_edificio.huecos.values()
	lugar.edificios["taller_prueba"] = E.Edificado(cantidad=1)
	sin_material = _orden(mundo, "construir_prototipo", tec="tec_prueba")
	assert not sin_material.ok and "faltas" in sin_material.huecos
	comun.meter(lugar.inventario, "metales", 8.0)
	assert _orden(mundo, "construir_prototipo", tec="tec_prueba").ok
	assert lugar.inventario["metales"] == pytest.approx(3.0)
	assert faccion.tecnologias["tec_prueba"].estado == E.TEC_PROTOTIPO
	# Producción: hace falta capacidad industrial real.
	sin_industria = _orden(mundo, "industrializar", tec="tec_prueba")
	assert not sin_industria.ok and sin_industria.huecos["objetivo"] == 2
	lugar.edificios["fabrica_prueba"] = E.Edificado(cantidad=2)
	assert _orden(mundo, "industrializar", tec="tec_prueba").ok
	assert mundo.tiene_tec(faccion, "tec_prueba")
	assert lugar.edificios["fabrica_prueba"].cantidad == 2 and len(lugar.edificios) == 2
	# Adopción social: gradual, y los efectos crecen con ella.
	tecnologia.turno(mundo)
	parcial = faccion.tecnologias["tec_prueba"].adopcion
	assert 0.0 < parcial < 1.0
	modificadores.recalcular(mundo, faccion)
	assert mundo.mod(faccion, "produccion_industria") == pytest.approx(0.2 * parcial)
	for _ in range(40):
		tecnologia.turno(mundo)
	assert faccion.tecnologias["tec_prueba"].estado == E.TEC_ADOPTADA
	assert tecnologia.desbloquea(mundo, "tec_prueba") == {"unidades": ["Unidad de prueba"]}


def test_la_ciencia_basica_no_necesita_prototipo_y_alimenta_el_fondo(contenido):
	mundo, faccion, _ = _mundo_con_ciencia(contenido, puntos=40.0)
	faccion.reparto_basica = 1.0
	assert _orden(mundo, "investigar", tec="lenguaje").ok
	tecnologia.turno(mundo)
	assert mundo.tiene_tec(faccion, "lenguaje")
	assert faccion.conocimiento_basico > 0
	assert "lenguaje" not in faccion.investigando


def test_requisitos_cola_y_reparto(contenido):
	mundo, faccion, _ = _mundo_con_ciencia(contenido)
	rechazo = _orden(mundo, "investigar", tec="escritura")
	assert not rechazo.ok and rechazo.huecos["tec"] in ("Conteo", "Tradición oral")
	assert not _orden(mundo, "investigar", tec="no_existe").ok
	assert not _orden(mundo, "investigar", tec="fisica_unificada").ok
	assert _orden(mundo, "investigar", tec="lenguaje").ok
	assert not _orden(mundo, "fijar_reparto_ciencia", basica=1.5).ok
	assert not _orden(mundo, "fijar_reparto_ciencia", basica="mucho").ok
	assert _orden(mundo, "fijar_reparto_ciencia", basica=0.25).ok and faccion.reparto_basica == 0.25
	assert _orden(mundo, "dejar_de_investigar", tec="lenguaje").ok
	assert not _orden(mundo, "dejar_de_investigar", tec="lenguaje").ok
	assert "lenguaje" in tecnologia.disponibles(mundo, faccion)


def test_las_aplicadas_avanzadas_exigen_ciencia_basica_acumulada(contenido):
	mundo, faccion, _ = _mundo_con_ciencia(contenido)
	faccion.era = "contemporanea"
	for previa in ("teoria_germenes", "quimica"):
		faccion.tecnologias[previa] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	definicion = contenido.uno("tecnologias", "antibioticos")
	exigido = tecnologia.requisito_basico(mundo, definicion)
	assert exigido > 0
	assert not _orden(mundo, "investigar", tec="antibioticos").ok
	caro = tecnologia.coste_efectivo(mundo, faccion, definicion)
	faccion.conocimiento_basico = exigido * 3
	assert _orden(mundo, "investigar", tec="antibioticos").ok
	assert tecnologia.coste_efectivo(mundo, faccion, definicion) < caro


def test_tecnologias_alternativas_se_excluyen(contenido):
	mundo, faccion, _ = _mundo_con_ciencia(contenido)
	faccion.era = "interplanetaria"
	faccion.conocimiento_basico = 1e9
	for previa in ("ingenieria_genetica", "medicina_espacial", "medicina_avanzada", "inteligencia_artificial"):
		faccion.tecnologias[previa] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	assert _orden(mundo, "investigar", tec="ciborgizacion").ok
	faccion.tecnologias["adaptacion_genetica"] = E.EstadoTec(E.TEC_CONOCIDA, 1.0)
	faccion.investigando.clear()
	rechazo = _orden(mundo, "investigar", tec="ciborgizacion")
	assert not rechazo.ok and "incompatible" in rechazo.mensaje


def test_transferencia_ingenieria_inversa_y_difusion(contenido):
	mundo, faccion, _ = _mundo_con_ciencia(contenido, puntos=0.0)
	otra, _ = crear_faccion_con_asentamiento(mundo, jugador=False)
	otra.tecnologias["lenguaje"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	assert not tecnologia.transferir(mundo, faccion.id, otra.id, "lenguaje")
	assert tecnologia.transferir(mundo, otra.id, faccion.id, "lenguaje")
	assert faccion.tecnologias["lenguaje"].origen == "tratado"
	assert not tecnologia.transferir(mundo, otra.id, faccion.id, "lenguaje")
	assert tecnologia.ingenieria_inversa(mundo, faccion, "conteo", 0.5)
	assert 0 < faccion.tecnologias["conteo"].progreso < contenido.uno("tecnologias", "conteo")["coste"]
	assert not tecnologia.ingenieria_inversa(mundo, faccion, "no_existe", 1.0)
	# Difusión: solo con contacto, y lo aprendido queda marcado.
	otra.tecnologias["parentesco"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	faccion.investigando.clear()
	for _ in range(30):
		tecnologia._difusion(mundo, faccion)
	assert "parentesco" not in faccion.tecnologias
	relacion = comun.relacion(mundo, faccion.id, otra.id)
	relacion.contacto = True
	relacion.traduccion = 1.0
	for _ in range(60):
		tecnologia._difusion(mundo, faccion)
	assert tecnologia._conocida(faccion, "parentesco")
	assert faccion.tecnologias["parentesco"].origen == "difusion"


def test_espionaje_cuesta_puede_descubrirse_y_deja_memoria(contenido):
	mundo, faccion, _ = _mundo_con_ciencia(contenido, puntos=0.0)
	otra, _ = crear_faccion_con_asentamiento(mundo, jugador=False)
	otra.tecnologias["lenguaje"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	assert not _orden(mundo, "espiar", objetivo=otra.id).ok
	comun.relacion(mundo, faccion.id, otra.id).contacto = True
	assert not _orden(mundo, "espiar", objetivo=otra.id).ok
	faccion.tesoro = 1000.0
	descubierto = False
	for _ in range(40):
		if tecnologia._conocida(faccion, "lenguaje"):
			break
		assert _orden(mundo, "espiar", objetivo=otra.id).ok
		descubierto = descubierto or bool(comun.relacion(mundo, otra.id, faccion.id).memoria)
	assert tecnologia._conocida(faccion, "lenguaje")
	assert faccion.tecnologias["lenguaje"].origen == "espionaje"
	assert faccion.tesoro < 1000.0
	assert descubierto and comun.relacion(mundo, otra.id, faccion.id).opinion < 0


def test_olvido_tras_un_colapso(contenido):
	mundo, faccion, lugar = _mundo_con_ciencia(contenido, puntos=0.0)
	faccion.tecnologias["lenguaje"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	faccion.tecnologias["escritura"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	lugar.educacion = 0.01
	faccion.estabilidad = 0.05
	for _ in range(40):
		tecnologia._olvido(mundo, faccion)
	assert faccion.tecnologias["escritura"].estado == E.TEC_CONOCIDA
	# Lo más básico no se pierde, y lo que se pierde se puede rehacer.
	assert faccion.tecnologias["lenguaje"].estado == E.TEC_ADOPTADA
	lugar.educacion = 0.6
	faccion.estabilidad = 0.7
	for _ in range(40):
		tecnologia.turno(mundo)
	assert faccion.tecnologias["escritura"].estado == E.TEC_ADOPTADA


def test_consultas_del_arbol(contenido):
	mundo, faccion, _ = _mundo_con_ciencia(contenido)
	faccion.tecnologias["lenguaje"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	arbol = tecnologia.arbol(mundo, faccion)
	assert [era["era"] for era in arbol][:2] == ["primitiva", "antigua"]
	assert sum(len(rama["tecnologias"]) for era in arbol for rama in era["ramas"]) == len(contenido.de("tecnologias"))
	ruta = [t["id"] for t in tecnologia.ruta_hasta(mundo, faccion, "codigo_legal")]
	assert ruta[-1] == "codigo_legal" and "lenguaje" not in ruta
	for tec in ruta:
		for previo in contenido.uno("tecnologias", tec).get("requiere", []):
			assert previo == "lenguaje" or ruta.index(previo) < ruta.index(tec)
	ficha = tecnologia.ficha_tec(mundo, faccion, "codigo_legal")
	assert {r["id"] for r in ficha["requiere"]} == {"escritura", "consejo_tribal"}
	assert "conteo" in {r["id"] for r in ficha["indirectos"]}
	assert "leyes" in ficha["desbloquea"] and "tecnologias" in ficha["desbloquea"]
	assert ficha["faltan"]
	assert tecnologia.ficha_tec(mundo, faccion, "no_existe") == {}
	assert [t["id"] for t in tecnologia.buscar(mundo, faccion, "ESCRITURA")] == ["escritura"]
	assert tecnologia.buscar(mundo, faccion, "  ") == []
	assert tecnologia.panorama(mundo, faccion)["puntos"] > 0


def test_todo_el_grafo_es_alcanzable_y_sin_ciclos(contenido):
	definiciones = contenido.de("tecnologias")
	mundo = crear_mundo(contenido)
	for identificador, definicion in definiciones.items():
		previos = tecnologia.prerrequisitos(mundo, identificador)
		assert identificador not in previos, f"{identificador} depende de sí misma"
		for previo in definicion.get("requiere", []):
			assert mundo.orden_era(definiciones[previo]["era"]) <= mundo.orden_era(definicion["era"]), f"{identificador} requiere {previo}, de una era posterior"


def test_determinista_con_la_misma_semilla(contenido):
	huellas = []
	for _ in range(2):
		mundo, faccion, _ = _mundo_con_ciencia(contenido, puntos=3.0, semilla=99)
		otra, _ = crear_faccion_con_asentamiento(mundo, jugador=False)
		otra.tecnologias["conteo"] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
		comun.relacion(mundo, faccion.id, otra.id).contacto = True
		for tec in ("lenguaje", "tradicion_oral", "parentesco"):
			_orden(mundo, "investigar", tec=tec)
		for _ in range(40):
			mundo.partida.turno += 1
			tecnologia.turno(mundo)
		huellas.append(persistencia.huella(mundo.partida))
	assert huellas[0] == huellas[1]


def test_faccion_sin_asentamientos_o_con_datos_rotos_no_rompe(contenido):
	mundo = crear_mundo(contenido)
	faccion = comun.crear_faccion(mundo, es_jugador=True)
	faccion.investigando = ["no_existe", "lenguaje"]
	faccion.tecnologias["borrada"] = E.EstadoTec(E.TEC_PRODUCCION, 1.0, 0.2)
	tecnologia.turno(mundo)
	assert tecnologia.puntos_investigacion(mundo, faccion) == 0.0
	assert tecnologia.educacion_media(mundo, faccion) == 0.0
	assert tecnologia.capacidad_industrial(mundo, faccion) == 0.0
	assert faccion.investigando == ["lenguaje"]
	assert not _orden(mundo, "construir_prototipo", tec="lenguaje").ok
	assert not _orden(mundo, "fomentar_adopcion", tec="lenguaje").ok
