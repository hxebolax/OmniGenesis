"""Pruebas del universo procedural: reproducibilidad, jerarquía, distancias y habitabilidad."""

from __future__ import annotations

import math

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo import universo
from omnigenesis.nucleo.simulacion import Mundo

from .ayuda_vida import NATAL, contenido_vida


def _partida(semilla: int = 99) -> E.Partida:
	return E.Partida(semilla=semilla, cuerpo_natal=NATAL, sistema_natal="sis:0:0")


def test_el_universo_no_depende_del_orden_de_consulta():
	a = universo.sistema(7, "sis:0:812")
	universo._generar_sistema.cache_clear()
	universo.sistema(7, "sis:0:3")
	universo.sistema(7, "sis:3:40")
	b = universo.sistema(7, "sis:0:812")
	assert a == b
	assert universo.sistema(8, "sis:0:812") != a
	assert universo.galaxia(7, 5) == universo.galaxia(7, 5)


def test_jerarquia_e_identificadores():
	assert universo.partes("reg:1:22:3:4") == ("reg", [1, 22, 3, 4])
	assert universo.id_galaxia_de("reg:1:22:3:4") == "gal:1"
	assert universo.id_sistema_de("cue:1:22:3") == "sis:1:22"
	assert universo.id_cuerpo_de("reg:1:22:3:4") == "cue:1:22:3"
	for malo in ("", "sis:1", "cue:a:b:c", "ase7", "sis:0:-1"):
		with pytest.raises(universo.ErrorUniverso):
			universo.partes(malo)
	with pytest.raises(universo.ErrorUniverso):
		universo.sistema(1, "sis:0:99999999")
	with pytest.raises(universo.ErrorUniverso):
		universo.galaxia(1, universo.NUM_GALAXIAS)


def test_galaxias_y_escala():
	todas = universo.galaxias(3)
	assert len(todas) == universo.NUM_GALAXIAS >= 24
	assert todas[0]["x"] == todas[0]["y"] == 0.0
	assert all(g["num_sistemas"] >= 600 for g in todas)
	assert sum(g["num_sistemas"] for g in todas) > 100000
	# Nada de eso se ha materializado: solo los sistemas consultados están en la caché.
	universo._generar_sistema.cache_clear()
	universo.sistema(3, "sis:5:10")
	assert universo._generar_sistema.cache_info().currsize == 1


@pytest.mark.parametrize("semilla", [1, 2, 3, 77, 123456])
def test_el_sistema_natal_siempre_ofrece_cunas_variadas(semilla):
	contenido = contenido_vida()
	partida = _partida(semilla)
	candidatos = universo.candidatos_natales(semilla)
	assert [c["clase_natal"] for c in candidatos] == ["desertico", "oceanico", "luna_de_gigante", "helado_con_oceano_interior"]
	assert candidatos[1]["id"] == NATAL
	for candidato in candidatos:
		valor, factores = universo.habitabilidad(partida, contenido, candidato["id"], None)
		assert valor > 0.3, (candidato["clase_natal"], factores)
		assert candidato["resumen"]
	assert universo.habitabilidad(partida, contenido, NATAL, None)[0] > 0.8
	assert universo.sistema(semilla, "sis:0:0")["estrella"]["clase"] in ("G", "K", "F")


def test_tipos_de_estrellas_cuerpos_y_objetos():
	clases: set[str] = set()
	tipos: set[str] = set()
	objetos: set[str] = set()
	for s in range(1, 700):
		sistema = universo.sistema(11, f"sis:0:{s}")
		clases.add(sistema["estrella"]["clase"])
		objetos.update(o["tipo"] for o in sistema["objetos"])
		for id_cuerpo in sistema["cuerpos"]:
			cuerpo = universo.cuerpo(_partida(11), id_cuerpo)
			tipos.add(cuerpo["tipo"])
			assert cuerpo["gravedad"] >= 0.0 and 0.0 <= cuerpo["radiacion"] <= 1.0 and 0.0 <= cuerpo["agua"] <= 1.0
			assert math.isfinite(cuerpo["temperatura"]) and cuerpo["temperatura"] >= -273.0
			assert all(0.0 < v <= 1.0 for v in cuerpo["recursos"].values())
	assert {"M", "K", "G", "F", "A", "gigante_roja", "enana_blanca"} <= clases
	assert {"rocoso", "gaseoso", "helado", "luna", "asteroides", "cometa"} <= tipos
	assert {"nebulosa", "enana_blanca"} <= objetos


def test_habitabilidad_se_explica_y_depende_del_linaje():
	contenido = contenido_vida()
	partida = _partida(4)
	helado = "cue:0:0:5"
	desertico = "cue:0:0:1"
	_valor, factores = universo.habitabilidad(partida, contenido, desertico, None)
	assert {"Temperatura", "Presión", "Gravedad", "Radiación", "Agua"} <= {nombre for nombre, _v in factores}
	assert all(0.0 <= v <= 1.0 for _n, v in factores)
	generico = universo.habitabilidad(partida, contenido, desertico, E.Linaje(id="a", rasgos={}))[0]
	adaptado = universo.habitabilidad(partida, contenido, desertico, E.Linaje(id="b", rasgos={"osmorregulacion": 3, "piel_impermeable": 2, "radiorresistencia": 2}))[0]
	assert adaptado > generico
	gaseoso = "cue:0:0:3"
	assert universo.habitabilidad(partida, contenido, gaseoso, None)[0] < 0.3
	sintetica = E.Linaje(id="c", rasgos={}, tipo="sintetica")
	assert universo.habitabilidad(partida, contenido, helado, sintetica)[0] > 0.0


def test_distancias_ambitos_y_direcciones():
	partida = _partida(21)
	assert universo.ambito_distancia("cue:0:0:1", "reg:0:0:2:3") == "sistema"
	assert universo.ambito_distancia("sis:0:0", "cue:0:5:1") == "galaxia"
	assert universo.ambito_distancia("sis:0:0", "sis:4:0") == "universo"
	assert universo.distancia(partida, NATAL, NATAL) == 0.0
	entre_planetas = universo.distancia(partida, "cue:0:0:1", "cue:0:0:7")
	assert entre_planetas > 0.5
	assert universo.distancia(partida, "cue:0:0:3", "cue:0:0:4") == pytest.approx(0.01)
	ida = universo.distancia(partida, "sis:0:0", "sis:0:40")
	assert ida == universo.distancia(partida, "sis:0:40", "sis:0:0") > 0.0
	assert universo.distancia(partida, "gal:0", "gal:7") > 0.0
	assert universo.direccion(partida, "cue:0:0:1", "cue:0:0:7") == "hacia el exterior del sistema"
	assert universo.direccion(partida, "cue:0:0:7", "cue:0:0:1") == "hacia el interior del sistema"
	assert universo.direccion(partida, "sis:0:0", "sis:0:40") in universo.RUMBOS
	assert universo.direccion(partida, "gal:0", "gal:7") in universo.RUMBOS


def test_sistemas_cercanos_coincide_con_la_busqueda_exhaustiva():
	partida = _partida(31)
	radio = 30.0
	cercanos = universo.sistemas_cercanos(partida, "sis:0:0", radio, maximo=1000)
	galaxia = universo.galaxia(31, 0)
	esperado = sorted(
		(f"sis:0:{s}", universo.distancia(partida, "sis:0:0", f"sis:0:{s}"))
		for s in range(1, galaxia["num_sistemas"])
		if universo.distancia(partida, "sis:0:0", f"sis:0:{s}") <= radio
	)
	assert sorted(cercanos) == esperado
	assert len(cercanos) >= 3
	assert [d for _i, d in cercanos] == sorted(d for _i, d in cercanos)
	assert len(universo.sistemas_cercanos(partida, "sis:0:0", radio, maximo=2)) == 2
	assert universo.sistemas_cercanos(partida, "sis:0:0", 0.0) == []


def test_asegurar_biosfera_crea_regiones_coherentes_una_sola_vez():
	partida = _partida(8)
	mundo = Mundo(partida, contenido_vida())
	biosfera = universo.asegurar_biosfera(mundo, NATAL)
	assert 6 <= len(biosfera.habitats) <= 12
	assert universo.asegurar_biosfera(mundo, NATAL) is biosfera
	plantillas = contenido_vida().de("habitats")
	for identificador, habitat in biosfera.habitats.items():
		assert identificador.startswith("reg:0:0:2:") and habitat.tipo in plantillas and habitat.nombre
		assert habitat.vecinos and identificador not in habitat.vecinos
		for vecino in habitat.vecinos:
			assert identificador in biosfera.habitats[vecino].vecinos
		assert all(c > 0 for c in habitat.yacimientos.values())
		assert set(habitat.yacimientos_max) <= set(universo.RENOVABLES)
	recursos = set().union(*(h.yacimientos for h in biosfera.habitats.values()))
	assert {"alimento", "agua", "mineral", "piedra"} <= recursos
	# Un mundo sin vida no tiene madera ni alimento silvestre; un gigante gaseoso solo tiene nubes.
	luna_muerta = universo.asegurar_biosfera(mundo, "cue:0:0:0")
	assert not any("madera" in h.yacimientos or "alimento" in h.yacimientos for h in luna_muerta.habitats.values())
	gigante = universo.asegurar_biosfera(mundo, "cue:0:0:3")
	assert {h.medio for h in gigante.habitats.values()} == {"aereo"}
	asteroides = universo.asegurar_biosfera(mundo, "cue:0:0:6")
	assert len(asteroides.habitats) == 6


def test_cambios_de_la_partida_se_aplican_al_cuerpo():
	partida = _partida(8)
	base = universo.cuerpo(partida, NATAL)
	partida.cuerpos_cambiados[NATAL] = {"temperatura": 40.0, "recursos": {"mineral": 0.01}}
	cambiado = universo.cuerpo(partida, NATAL)
	assert cambiado["temperatura"] == 40.0 and cambiado["recursos"]["mineral"] == 0.01
	assert cambiado["agua"] == base["agua"]
	assert universo.cuerpo(_partida(8), NATAL) == base


def test_consultas_para_el_explorador():
	partida = _partida(8)
	mundo = Mundo(partida, contenido_vida())
	universo.asegurar_biosfera(mundo, NATAL)
	raiz = universo.arbol(partida)
	assert len(raiz) == universo.NUM_GALAXIAS and raiz[0]["id"] == "gal:0"
	pagina = universo.arbol(partida, "gal:0", desde=10, cuantos=5)
	assert [n["id"] for n in pagina] == [f"sis:0:{s}" for s in range(10, 15)]
	assert pagina[0]["nombre"] == universo.sistema(8, "sis:0:10")["nombre"]
	planetas = universo.arbol(partida, "sis:0:0")
	assert "cue:0:0:4" not in [n["id"] for n in planetas]
	assert "cue:0:0:4" in [n["id"] for n in universo.arbol(partida, "cue:0:0:3")]
	regiones = [n for n in universo.arbol(partida, NATAL) if n["tipo"] == "region"]
	assert len(regiones) == len(partida.biosferas[NATAL].habitats)
	ficha = universo.describir_cuerpo(partida, NATAL)
	assert ficha["resumen"][0].format(**ficha["resumen"][1])
	sistema = universo.describir_sistema(partida, "sis:0:25")
	assert sistema["distancia_natal"] > 0 and sistema["direccion_natal"] in universo.RUMBOS
	assert sistema["resumen"][0].format(**sistema["resumen"][1])
	region = universo.resumen_region(partida, regiones[0]["id"])
	assert region["vecinos"] and region["yacimientos"]
	assert universo.resumen_region(partida, "reg:0:9:9:9") is None
