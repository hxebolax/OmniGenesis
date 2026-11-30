"""El bloque «Espacio» con el universo real, el contenido completo y el motor entero.

Las demás pruebas del bloque usan un universo doble para aislar las reglas. Esta comprueba
que todo encaja de verdad: edificios reales de lanzamiento y astillero, generador real del
universo, órdenes dadas a través del ``Motor`` y varios turnos completos sin que ningún
sistema del espacio falle.
"""

from __future__ import annotations

import logging

import pytest

from omnigenesis.nucleo import comun, universo
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import Motor
from omnigenesis.nucleo.sistemas import colonizacion, exploracion, ingenieria, misiones, poblacion

from . import ayudas_espacio as A

MODULOS = ("ingenieria", "misiones", "exploracion", "colonizacion", "megaestructuras", "dominios")


def _partida_real(contenido, semilla=42):
	partida = E.Partida(nombre="integracion", semilla=semilla, fase="social")
	natal = universo.candidatos_natales(semilla)[0]
	partida.cuerpo_natal = natal["id"]
	partida.sistema_natal = universo.id_sistema_de(natal["id"])
	motor = Motor(partida, contenido)
	mundo = motor.mundo
	faccion = comun.crear_faccion(mundo, nombre="Narun", era="interplanetaria", es_jugador=True)
	A.dar_tecs(mundo, faccion)
	biosfera = universo.asegurar_biosfera(mundo, partida.cuerpo_natal)
	capital = comun.fundar_asentamiento(mundo, faccion, sorted(biosfera.habitats)[0], partida.cuerpo_natal, 200000.0, "ciudad", "Capital")
	A.surtir(capital)
	for edificio in ("plataforma_lanzamiento", "astillero_orbital"):
		assert edificio in contenido.de("edificios")
		capital.edificios[edificio] = E.Edificado(cantidad=2)
	return motor, mundo, faccion, capital


def _construir(motor, mundo, capital, proposito, nombre):
	sugeridas = ingenieria.plantillas(mundo, mundo.partida.faccion_jugador(), proposito)
	assert sugeridas, proposito
	creado = motor.ordenar({"tipo": "crear_diseno", "nombre": nombre, "componentes": sugeridas[-1]["componentes"], "proposito": proposito})
	assert creado.ok and creado.datos["valido"]
	assert motor.ordenar({"tipo": "construir_nave", "diseno": creado.datos["diseno"], "asentamiento": capital.id}).ok
	for _ in range(60):
		ingenieria.turno(mundo)
		naves = [n for n in mundo.partida.naves.values() if n.diseno == creado.datos["diseno"]]
		if naves:
			return naves[0]
	raise AssertionError(f"El astillero no ha terminado la nave: {ingenieria.cola_astillero(mundo, capital.id)}")


def test_el_motor_carga_el_bloque_sin_ordenes_duplicadas(contenido):
	motor, _mundo, _faccion, _capital = _partida_real(contenido)
	cargados = [s.__name__.rsplit(".", 1)[-1] for s in motor.sistemas]
	assert all(m in cargados for m in MODULOS)
	for orden in ("crear_diseno", "construir_nave", "lanzar_mision", "explorar_region", "fundar_colonia", "iniciar_megaproyecto", "agregar_dominio", "elegir_ascension"):
		assert orden in motor.ordenes
	assert motor.ordenes["terraformar"].__module__.endswith("ecologia")


def test_el_contenido_espacial_no_tiene_referencias_rotas(contenido):
	assert not [linea for linea in contenido.diagnostico if any(c in linea for c in ("componentes/", "megaestructuras/", "anomalias/"))]
	espaciales = [t for t in contenido.de("tecnologias").values() if t.get("rama") == "espacio"]
	assert len(espaciales) >= 70 and len(contenido.de("componentes")) >= 80
	assert len(contenido.de("megaestructuras")) >= 25 and len(contenido.de("anomalias")) >= 40
	for tecnologia in espaciales:
		assert all(r in contenido.de("tecnologias") for r in tecnologia.get("requiere", []))
		assert all(r in contenido.de("recursos") for r in tecnologia.get("prototipo", {}))
	for componente in contenido.de("componentes").values():
		assert all(r in contenido.de("recursos") for r in componente.get("coste", {})), componente["id"]
	for mega in contenido.de("megaestructuras").values():
		for fase in mega["fases"]:
			assert all(r in contenido.de("recursos") for r in fase["coste"]), mega["id"]


def test_de_la_sonda_a_la_colonia_en_el_universo_real(contenido):
	motor, mundo, faccion, capital = _partida_real(contenido)
	exploracion.turno(mundo)
	assert faccion.conocido[capital.cuerpo] == 3
	sonda = _construir(motor, mundo, capital, "sonda", "Vigía")
	exploracion.revelar(mundo, faccion, mundo.partida.sistema_natal, 1)
	destinos = misiones.destinos_alcanzables(mundo, faccion, sonda.id, "sonda")
	viables = [d for d in destinos if d["viable"]]
	assert viables and all(d["motivos"] for d in destinos if not d["viable"])
	destino = viables[0]["id"]
	lanzada = motor.ordenar({"tipo": "lanzar_mision", "mision": "sonda", "naves": [sonda.id], "origen": capital.id, "destino": destino})
	assert lanzada.ok, lanzada.mensaje
	mision = mundo.partida.misiones[lanzada.datos["mision"]]
	for _ in range(200):
		if mision.estado in ("completada", "fracasada"):
			break
		misiones.turno(mundo)
	assert mision.estado == "completada"
	assert faccion.conocido[destino] >= 2
	ficha = exploracion.conocido(mundo, faccion, destino)
	assert ficha["nombre"] and "gravedad" in ficha and 0.0 <= ficha["habitabilidad"]["valor"] <= 1.0
	assert exploracion.cercanos(mundo, faccion, capital.id)

	# Colonización: se cartografía el sistema, se elige el mejor candidato al alcance y se funda.
	for cuerpo in universo.sistema(mundo.partida.semilla, mundo.partida.sistema_natal)["cuerpos"]:
		exploracion.revelar(mundo, faccion, cuerpo, 2)
	colonizadora = _construir(motor, mundo, capital, "colonizadora", "Arca")
	candidatos = colonizacion.candidatos_colonizacion(mundo, faccion)
	assert candidatos and candidatos == sorted(candidatos, key=lambda c: (-c["puntuacion"], c["id"]))
	gente = A.personas(mundo)
	fundada = None
	for candidato in candidatos:
		orden = motor.ordenar({"tipo": "fundar_colonia", "naves": [colonizadora.id], "origen": capital.id, "destino": candidato["id"], "colonos": 150})
		if orden.ok:
			fundada = orden
			break
		assert orden.mensaje
	assert fundada is not None, "Ningún candidato está al alcance de la nave colonizadora sugerida"
	mision = mundo.partida.misiones[fundada.datos["mision"]]
	for _ in range(300):
		if mision.estado in ("completada", "fracasada"):
			break
		mundo.partida.turno += 1
		misiones.turno(mundo)
	assert mision.estado == "completada"
	colonia = mundo.partida.asentamientos[mision.datos["colonia"]]
	assert colonia.cohortes.total() == pytest.approx(150.0) and A.personas(mundo) == pytest.approx(gente)
	assert colonia.tipo in colonizacion.TIPOS_COLONIA
	# La infraestructura inicial son edificios reales y cubre a los colonos.
	assert poblacion.cobertura_soporte_vital(mundo, colonia) == 1.0
	assert colonizacion.estado_colonia(mundo, colonia.id)["soporte_cubierto"] == 1.0


def test_varios_turnos_completos_sin_fallos_del_bloque(contenido, caplog):
	motor, mundo, faccion, capital = _partida_real(contenido)
	_construir(motor, mundo, capital, "satelite", "Eco")
	with caplog.at_level(logging.ERROR):
		for _ in range(5):
			motor.avanzar_turno()
	fallos = [r.getMessage() for r in caplog.records if any(m in r.getMessage() for m in MODULOS)]
	assert not fallos, fallos
	assert faccion.conocido.get(capital.cuerpo) == 3
	# La IA recibe propuestas del bloque con la forma acordada.
	for modulo in (ingenieria, misiones, exploracion, colonizacion):
		for utilidad, orden, motivo in modulo.sugerencias_ia(mundo, faccion):
			assert 0.0 <= utilidad <= 1.0 and orden["tipo"] in motor.ordenes and motivo
