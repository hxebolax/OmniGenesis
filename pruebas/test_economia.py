"""Pruebas de economía: producción, conservación, precios, hacienda y sectores."""

from __future__ import annotations

import math

import pytest

from omnigenesis.nucleo import comun, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import economia as ECO
from omnigenesis.nucleo.sistemas import infraestructura as INF
from omnigenesis.nucleo.sistemas import logistica as LOG
from omnigenesis.nucleo.sistemas import poblacion as POB

from .conftest import CUERPO, crear_faccion_con_asentamiento, crear_habitat, crear_mundo

NO_ALMACENABLES = ("energia",)


def paso(mundo, turnos=1):
	"""Un turno completo de los cuatro sistemas del bloque, en su orden."""
	for _ in range(turnos):
		mundo.partida.turno += 1
		POB.turno(mundo)
		ECO.turno(mundo)
		INF.turno(mundo)
		LOG.turno(mundo)


def _existencias(mundo):
	"""Todo lo que hay: almacenes, mercancía en tránsito y riqueza de los yacimientos, en unidades de recurso."""
	total: dict[str, float] = {}
	for recurso, fila in ECO.balance_global(mundo).items():
		total[recurso] = fila["existencias"] + fila["en_transito"]
	return total


def _yacimientos(mundo):
	total: dict[str, float] = {}
	for biosfera in mundo.partida.biosferas.values():
		for habitat in biosfera.habitats.values():
			for recurso, cantidad in habitat.yacimientos.items():
				total[recurso] = total.get(recurso, 0.0) + cantidad * ECO.escala_yacimiento(mundo, recurso)
	return total


def _dar_tec(faccion, *tecnologias):
	for tecnologia in tecnologias:
		faccion.tecnologias[tecnologia] = E.EstadoTec(E.TEC_PRODUCCION)


def test_una_banda_primitiva_vive_de_su_entorno_sin_edificios(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=120, era="primitiva")
	crear_habitat(mundo, lugar.region, yacimientos={"alimento": 600.0, "agua": 800.0, "madera": 300.0, "piedra": 5.0, "fibras": 200.0})
	habitat = POB.habitat_de(mundo, lugar)
	for _ in range(30):
		paso(mundo)
		# Regeneración de la ecología, que no pertenece a este bloque: se imita aquí.
		for recurso, tope in {"alimento": 600.0, "agua": 800.0, "madera": 300.0, "fibras": 200.0}.items():
			habitat.yacimientos[recurso] += (tope - habitat.yacimientos[recurso]) * 0.15
	assert lugar.cobertura["alimento"] > 0.95 and lugar.cobertura["agua"] > 0.95
	assert lugar.cohortes.total() > 120
	assert lugar.flujos["alimento"]["producido"] > 0
	assert habitat.yacimientos["piedra"] < 5.0
	assert lugar.desempleo < 0.9


def test_la_recogida_no_saca_mas_de_lo_que_da_el_entorno(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=2000, era="primitiva")
	habitat = crear_habitat(mundo, lugar.region, yacimientos={"alimento": 10.0, "agua": 5000.0})
	tope = ECO.disponible_en_yacimiento(mundo, habitat, "alimento") * 0.5
	assert 0 < tope < 500
	paso(mundo)
	assert lugar.flujos["alimento"]["producido"] == pytest.approx(tope)
	assert habitat.yacimientos["alimento"] == pytest.approx(5.0)
	assert lugar.carencias.get("alimento", 0) > 0


def test_receta_consume_entradas_y_explica_el_cuello_de_botella(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="primitiva", inventario={"alimento": 9000.0, "agua": 9000.0, "piedra": 3.0, "madera": 100.0})
	crear_habitat(mundo, lugar.region)
	lugar.edificios["taller_silex"] = E.Edificado(cantidad=2)
	paso(mundo)
	taller = lugar.edificios["taller_silex"]
	# Dos talleres piden 6 de piedra y solo hay 3: rinden a la mitad y lo dicen.
	assert taller.rendimiento == pytest.approx(0.5)
	assert taller.causa == "entradas:piedra"
	assert lugar.flujos["herramientas"]["producido"] == pytest.approx(4.0)
	assert lugar.flujos["piedra"]["consumido"] == pytest.approx(3.0)
	assert "piedra" not in lugar.inventario
	plantilla, huecos = ECO.explicar_causa(mundo, taller.causa)
	assert "Falta" in plantilla and huecos["recurso"] == "Piedra"
	paso(mundo)
	assert taller.rendimiento == 0.0
	explicacion = ECO.explicar_deficit(mundo, lugar.id, "herramientas")
	assert any("rinde al 0" in p.format(**h) for p, h in explicacion["origen"])


def test_faltan_trabajadores_y_la_prioridad_decide(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=20, era="primitiva", inventario={"alimento": 9000.0, "agua": 9000.0, "piedra": 900.0, "madera": 900.0, "fibras": 900.0})
	crear_habitat(mundo, lugar.region)
	lugar.edificios["taller_silex"] = E.Edificado(cantidad=1)
	lugar.edificios["curtiduria"] = E.Edificado(cantidad=2)
	paso(mundo)
	# 20 habitantes dan unos 9 trabajadores: no llegan para 6 + 8 puestos.
	assert lugar.edificios["taller_silex"].trabajadores + lugar.edificios["curtiduria"].trabajadores < 14
	assert ECO.ORDENES["fijar_prioridad"](mundo, {"asentamiento": lugar.id, "clave": "taller_silex", "valor": 10}).ok
	assert ECO.ORDENES["fijar_prioridad"](mundo, {"asentamiento": lugar.id, "clave": "curtiduria", "valor": 1}).ok
	paso(mundo)
	assert lugar.edificios["taller_silex"].rendimiento == pytest.approx(1.0)
	assert lugar.edificios["curtiduria"].causa == "trabajadores"
	assert not ECO.ORDENES["fijar_prioridad"](mundo, {"asentamiento": lugar.id, "clave": "inventado", "valor": 3}).ok
	assert not ECO.ORDENES["fijar_prioridad"](mundo, {"asentamiento": lugar.id, "clave": "taller_silex", "valor": 99}).ok
	filas = {f["clave"]: f for f in ECO.reparto_trabajo(mundo, lugar.id)}
	assert filas["taller_silex"]["prioridad"] == 10


def test_el_yacimiento_se_agota(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=300, era="antigua", inventario={"alimento": 90000.0, "agua": 90000.0, "herramientas": 500.0})
	habitat = crear_habitat(mundo, lugar.region, yacimientos={"mineral": 0.5})
	lugar.edificios["mina"] = E.Edificado(cantidad=1)
	extraido = 0.0
	for _ in range(8):
		paso(mundo)
		extraido += lugar.flujos.get("mineral", {}).get("producido", 0.0)
	# El filón se acaba, pero queda la veta pobre: poco mineral por turno, para siempre. Nadie se queda sin salida por tardar.
	veta = ECO.veta_pobre(mundo, habitat, "mineral")
	assert 0.0 < veta < 0.5
	assert habitat.yacimientos["mineral"] == pytest.approx(veta)
	assert lugar.edificios["mina"].causa == "yacimiento:mineral"
	por_turno = lugar.flujos.get("mineral", {}).get("producido", 0.0)
	assert por_turno == pytest.approx(veta * ECO.escala_yacimiento(mundo, "mineral"))
	assert por_turno < 32.0 and extraido > 0.4 * ECO.escala_yacimiento(mundo, "mineral")
	for _ in range(20):
		paso(mundo)
	assert lugar.flujos.get("mineral", {}).get("producido", 0.0) == pytest.approx(por_turno)


def _mundo_con_dos_ciudades(contenido, semilla=1234):
	mundo = crear_mundo(contenido, semilla=semilla)
	faccion, capital = crear_faccion_con_asentamiento(mundo, poblacion=3000, era="antigua",
		inventario={"alimento": 6000.0, "agua": 4000.0, "herramientas": 400.0, "madera": 800.0, "piedra": 800.0, "arcilla": 300.0, "fibras": 300.0, "metales": 50.0})
	crear_habitat(mundo, capital.region, vecinos=["reg:0:0:2:1"], yacimientos={"alimento": 900.0, "agua": 3000.0, "madera": 800.0, "fibras": 400.0, "piedra": 40.0, "mineral": 20.0, "arcilla": 30.0})
	crear_habitat(mundo, "reg:0:0:2:1", vecinos=[capital.region], yacimientos={"alimento": 500.0, "agua": 2000.0, "madera": 500.0, "fibras": 300.0, "piedra": 30.0, "mineral": 30.0})
	_dar_tec(faccion, "arado", "mineria", "metalurgia", "albanileria", "tejido", "rueda", "moneda", "caminos", "agricultura", "talla_piedra", "alfareria", "registros_escritos")
	capital.edificios.update({"granja": E.Edificado(cantidad=12), "casa_piedra": E.Edificado(cantidad=20), "mina": E.Edificado(cantidad=1),
		"fundicion": E.Edificado(cantidad=1), "herreria": E.Edificado(cantidad=1), "ladrillar": E.Edificado(cantidad=1), "telar": E.Edificado(cantidad=2),
		"taller_artesano": E.Edificado(cantidad=1), "mercado": E.Edificado(cantidad=2), "calzada": E.Edificado(cantidad=1), "escuela_escribas": E.Edificado(cantidad=1),
		"barrero": E.Edificado(cantidad=1), "aserradero": E.Edificado(cantidad=1), "cantera": E.Edificado(cantidad=1)})
	resultado = POB.ORDENES["fundar_asentamiento"](mundo, {"origen": capital.id, "region": "reg:0:0:2:1", "poblacion": 400, "inventario": {"alimento": 600, "agua": 300, "herramientas": 60}})
	assert resultado.ok, resultado.mensaje
	pueblo = mundo.partida.asentamientos[resultado.datos["asentamiento"]]
	pueblo.edificios.update({"granja": E.Edificado(cantidad=2), "calzada": E.Edificado(cantidad=1), "casa_piedra": E.Edificado(cantidad=3)})
	assert LOG.ORDENES["crear_ruta"](mundo, {"origen": capital.id, "destino": pueblo.id}).ok
	assert INF.ORDENES["construir"](mundo, {"asentamiento": capital.id, "edificio": "templo"}).ok
	assert INF.ORDENES["construir"](mundo, {"asentamiento": pueblo.id, "edificio": "mina"}).ok
	faccion.gasto.update({"educacion": 30.0, "salud": 20.0})
	return mundo, faccion, capital, pueblo


def _regenerar(mundo):
	"""Imita la regeneración de lo renovable (la hace la ecología). Devuelve lo regenerado por recurso."""
	topes = {"alimento": 900.0, "agua": 3000.0, "madera": 800.0, "fibras": 400.0}
	ganado: dict[str, float] = {}
	for biosfera in mundo.partida.biosferas.values():
		for habitat in biosfera.habitats.values():
			for recurso, tope in topes.items():
				if recurso in habitat.yacimientos and habitat.yacimientos[recurso] < tope:
					suma = (tope - habitat.yacimientos[recurso]) * 0.15
					habitat.yacimientos[recurso] += suma
					ganado[recurso] = ganado.get(recurso, 0.0) + suma
	return ganado


def test_conservacion_durante_cien_turnos(contenido):
	"""Las existencias cuadran recurso a recurso: final = inicial + producido - consumido - perdido."""
	mundo, _faccion, _capital, _pueblo = _mundo_con_dos_ciudades(contenido)
	for _ in range(100):
		antes = _existencias(mundo)
		transito_antes = {r: f["en_transito"] for r, f in ECO.balance_global(mundo).items()}
		paso(mundo)
		balance = ECO.balance_global(mundo)
		despues = _existencias(mundo)
		for recurso, fila in balance.items():
			if recurso in NO_ALMACENABLES:
				continue
			esperado = antes.get(recurso, 0.0) + fila["producido"] - fila["consumido"] - fila["perdido"]
			assert despues.get(recurso, 0.0) == pytest.approx(esperado, rel=1e-9, abs=1e-6), recurso
			variacion_transito = fila["en_transito"] - transito_antes.get(recurso, 0.0)
			assert fila["exportado"] - fila["importado"] == pytest.approx(variacion_transito, rel=1e-9, abs=1e-6), recurso
			assert fila["existencias"] >= 0
		_regenerar(mundo)


def test_lo_extraido_sale_de_los_yacimientos(contenido):
	"""Lo que entra en los almacenes desde el entorno es exactamente lo que pierden los yacimientos."""
	mundo, _faccion, capital, pueblo = _mundo_con_dos_ciudades(contenido)
	for lugar in (capital, pueblo):
		# Sin recetas ni cultivos: solo queda la extracción y la recogida.
		lugar.edificios = {i: e for i, e in lugar.edificios.items() if i in ("mina", "cantera", "aserradero", "barrero", "calzada", "casa_piedra")}
		lugar.obras.clear()
	for _ in range(20):
		antes = _yacimientos(mundo)
		paso(mundo)
		despues = _yacimientos(mundo)
		balance = ECO.balance_global(mundo)
		for recurso in antes:
			producido = balance.get(recurso, {}).get("producido", 0.0)
			if recurso in ECO.REBUSCA:
				# La rebusca (cantos, matorral, barro) es una fuente explícita y acotada que no sale del yacimiento:
				# como mucho «rebusca_minima» por asentamiento y turno.
				rebusca = producido - (antes[recurso] - despues[recurso])
				assert -1e-6 <= rebusca <= 2 * 4.0 + 1e-6, recurso
			else:
				assert antes[recurso] - despues[recurso] == pytest.approx(producido, rel=1e-9, abs=1e-6), recurso
		_regenerar(mundo)


def test_simulacion_larga_sin_colapso_ni_valores_imposibles(contenido):
	mundo, faccion, capital, pueblo = _mundo_con_dos_ciudades(contenido)
	for _ in range(300):
		paso(mundo)
		_regenerar(mundo)
		for lugar in mundo.partida.asentamientos.values():
			valores = [lugar.cohortes.jovenes, lugar.cohortes.adultos, lugar.cohortes.mayores, lugar.salud, lugar.educacion, lugar.bienestar,
				lugar.desigualdad, lugar.desempleo, lugar.energia_generada, lugar.autonomia, *lugar.inventario.values(), *lugar.precios.values()]
			assert all(v >= 0 and math.isfinite(v) for v in valores)
			assert all(0 <= e.condicion <= 1 and 0 <= e.rendimiento <= 1 and e.cantidad >= 0 for e in lugar.edificios.values())
			for indicador in (lugar.salud, lugar.educacion, lugar.bienestar, lugar.desigualdad, lugar.desempleo):
				assert indicador <= 1
		assert math.isfinite(faccion.tesoro) and faccion.tesoro >= 0 and math.isfinite(faccion.inflacion) and faccion.deuda >= 0
	# Sin colapso artificial: la civilización sigue viva y no ha explotado.
	total = capital.cohortes.total() + pueblo.cohortes.total()
	assert 1500 < total < 500000
	assert not capital.abandonado
	assert capital.edificios["templo"].cantidad >= 1


def test_mismo_inicio_mismo_resultado(contenido):
	huellas = []
	for _ in range(2):
		mundo, _f, _c, _p = _mundo_con_dos_ciudades(contenido, semilla=77)
		for _turno in range(40):
			paso(mundo)
			_regenerar(mundo)
		mundo.partida.azar_estado = mundo.azar.estado()
		huellas.append(persistencia.huella(mundo.partida))
	assert huellas[0] == huellas[1]


def test_perecederos_y_almacen_lleno(contenido):
	mundo = crear_mundo(contenido)
	_faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=100, era="primitiva", inventario={"alimento": 1000.0, "agua": 9000.0, "piedra": 1e6})
	crear_habitat(mundo, lugar.region)
	paso(mundo)
	assert lugar.flujos["alimento"]["perdido"] == pytest.approx((1000.0 - 50.0) * 0.04)
	capacidad = ECO.capacidad_almacen(mundo, lugar)
	assert lugar.inventario["piedra"] == pytest.approx(capacidad)
	assert lugar.causas["piedra"] == "almacen_lleno"


def test_precios_suben_con_la_escasez(contenido):
	mundo = crear_mundo(contenido)
	faccion, escaso = crear_faccion_con_asentamiento(mundo, poblacion=500, era="primitiva", inventario={"agua": 9000.0})
	abundante = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:1", CUERPO, 500, inventario={"agua": 9000.0, "alimento": 9000.0})
	for lugar in (escaso, abundante):
		crear_habitat(mundo, lugar.region)
	paso(mundo, 5)
	assert escaso.precios["alimento"] > abundante.precios["alimento"]
	regional = {f["recurso"]: f for f in ECO.mercado_regional(mundo, faccion.id, CUERPO)}
	assert regional["alimento"]["donde_maximo"] == escaso.nombre
	assert any(f["recurso"] == "alimento" and f["carencia"] > 0 for f in ECO.mercado(mundo, escaso.id))
	assert ECO.mercado(mundo, "nada") == []


def test_hacienda_impuestos_deficit_inflacion_y_credito(contenido):
	mundo, faccion, _capital, _pueblo = _mundo_con_dos_ciudades(contenido)
	faccion.gasto.clear()
	paso(mundo, 3)
	assert faccion.ingresos_ultimo["impuestos"] > 0 and faccion.tesoro > 0
	recaudado = faccion.ingresos_ultimo["impuestos"]
	assert ECO.ORDENES["fijar_impuestos"](mundo, {"valor": 0.3}).ok
	assert not ECO.ORDENES["fijar_impuestos"](mundo, {"valor": 0.9}).ok
	assert not ECO.ORDENES["fijar_impuestos"](mundo, {"valor": "mucho"}).ok
	paso(mundo)
	assert faccion.ingresos_ultimo["impuestos"] > recaudado * 1.5
	# Gastar muy por encima de lo que entra: se emite y sube la inflación.
	assert ECO.ORDENES["fijar_gasto"](mundo, {"partida": "militar", "valor": 1e6}).ok
	assert not ECO.ORDENES["fijar_gasto"](mundo, {"partida": "fiestas", "valor": 10}).ok
	assert not ECO.ORDENES["fijar_gasto"](mundo, {"partida": "militar", "valor": -5}).ok
	paso(mundo, 2)
	assert faccion.inflacion > 0.2 and faccion.tesoro == 0
	assert any("sin respaldo" in a.texto for a in mundo.partida.avisos)
	assert ECO.nivel_gasto(mundo, faccion, "militar") == pytest.approx(1.5)
	assert ECO.ORDENES["fijar_gasto"](mundo, {"partida": "militar", "valor": 0}).ok
	inflacion = faccion.inflacion
	paso(mundo, 10)
	assert faccion.inflacion < inflacion
	limite = ECO.limite_credito(mundo, faccion)
	assert not ECO.ORDENES["pedir_credito"](mundo, {"cantidad": limite * 2}).ok
	tesoro = faccion.tesoro
	deuda = faccion.deuda
	assert ECO.ORDENES["pedir_credito"](mundo, {"cantidad": limite / 2}).ok
	assert faccion.tesoro == pytest.approx(tesoro + limite / 2) and faccion.deuda == pytest.approx(deuda + limite / 2)
	paso(mundo)
	assert faccion.gastos_ultimo["intereses"] > 0
	assert ECO.ORDENES["devolver_deuda"](mundo, {"cantidad": 1e9}).ok is (faccion.deuda == 0)
	assert not ECO.ORDENES["devolver_deuda"](mundo, {"cantidad": -1}).ok
	datos = ECO.finanzas(mundo, faccion.id)
	assert datos["produccion"] > 0 and "impuestos" in datos["ingresos"]
	assert ECO.finanzas(mundo, "nadie") == {}


def test_el_sector_privado_invierte_solo_y_lo_deja_apuntado(contenido):
	mundo, faccion, capital, _pueblo = _mundo_con_dos_ciudades(contenido)
	capital.edificios.pop("telar")
	capital.obras.clear()
	capital.inventario["fibras"] = 3000.0
	faccion.banderas["sectores"] = {"privado": 5000.0, "cooperativo": 0.0, "historial": []}
	for _ in range(25):
		paso(mundo)
		_regenerar(mundo)
	historial = faccion.banderas["sectores"]["historial"]
	assert historial, "el sector privado no ha invertido pese a la escasez de ropa"
	assert all(h["sector"] in ("privado", "cooperativo") and h["edificio"] in contenido.de("edificios") for h in historial)
	assert any(h.tipo == "inversion" for h in mundo.partida.historia)
	assert ECO.finanzas(mundo, faccion.id)["inversiones"] == historial


def test_tabla_economica_y_comercio_interno(contenido):
	mundo, faccion, capital, pueblo = _mundo_con_dos_ciudades(contenido)
	paso(mundo, 2)
	tabla = {f["recurso"]: f for f in ECO.tabla_economica(mundo, faccion.id)}
	assert tabla["alimento"]["producido"] > 0 and tabla["alimento"]["consumido"] > 0
	assert tabla["alimento"]["saldo"] == pytest.approx(tabla["alimento"]["producido"] + tabla["alimento"]["importado"] - tabla["alimento"]["consumido"]
		- tabla["alimento"]["exportado"] - tabla["alimento"]["perdido"])
	assert ECO.conocimiento_producido(mundo, faccion.id) > 0
	antes = pueblo.inventario.get("madera", 0.0)
	hay = capital.inventario["madera"]
	orden = {"origen": capital.id, "destino": pueblo.id, "recurso": "madera", "cantidad": 20}
	assert ECO.ORDENES["comerciar_interno"](mundo, orden).ok
	assert pueblo.inventario["madera"] == pytest.approx(antes + 20) and capital.inventario["madera"] == pytest.approx(hay - 20)
	assert not ECO.ORDENES["comerciar_interno"](mundo, {**orden, "cantidad": 1e9}).ok
	assert not ECO.ORDENES["comerciar_interno"](mundo, {**orden, "recurso": "energia"}).ok
	assert not ECO.ORDENES["comerciar_interno"](mundo, {**orden, "destino": "nada"}).ok
	for ruta in mundo.partida.rutas.values():
		LOG.cerrar(mundo, ruta)
	assert not ECO.ORDENES["comerciar_interno"](mundo, orden).ok
