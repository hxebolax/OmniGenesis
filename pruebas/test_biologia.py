"""Pruebas de la fase biológica: abiogénesis, rasgos, aptitud, migración, simbiosis y extinción."""

from __future__ import annotations

import json
import math

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo import serial
from omnigenesis.nucleo.sistemas import biologia, ecologia

from .ayuda_vida import con_vida, contenido_vida, mundo_biologico, pasar_turnos


def _orden(mundo, tipo, **campos):
	return biologia.ORDENES[tipo](mundo, {"tipo": tipo, **campos})


def _jugador(mundo) -> E.Linaje:
	return mundo.partida.biosfera_natal().linajes[mundo.partida.linaje_jugador]


def test_rasgos_del_contenido_son_coherentes():
	rasgos = contenido_vida().de("rasgos")
	assert 60 <= len(rasgos) <= 90
	assert {r.get("etapa") for r in rasgos.values()} == {0, 1, 2, 3, 4, 5}
	for rasgo in rasgos.values():
		for referido in list(rasgo.get("requiere", {})) + list(rasgo.get("requiere_alguna", {})) + rasgo.get("incompatible", []):
			assert referido in rasgos, (rasgo["id"], referido)
		assert rasgo["coste_variacion"] > 0 and rasgo.get("coste_energia", 0) >= 0 and rasgo["efectos"]
	for clave in ("replicacion", "membrana", "quimiosintesis", "fotosintesis", "heterotrofia", "multicelularidad", "cognicion", "socialidad", "manipulacion", "comunicacion", "mente_colonial"):
		assert clave in rasgos
	for especie in contenido_vida().de("especies").values():
		assert set(especie["rasgos"]) <= set(rasgos)


def test_sin_cuna_no_hay_vida_y_se_avisa_una_vez():
	mundo = mundo_biologico()
	pasar_turnos(mundo, 5)
	biosfera = mundo.partida.biosfera_natal()
	assert biosfera.etapa_prebiotica == 0.0 and not biosfera.linajes
	assert len([a for a in mundo.partida.avisos if "cuna" in a.texto]) == 1


def test_la_cuna_condiciona_la_abiogenesis():
	def turnos_hasta_la_vida(habitat_por):
		mundo = mundo_biologico(semilla=9)
		biosfera = mundo.partida.biosfera_natal()
		cuna = habitat_por(biosfera)
		assert _orden(mundo, "elegir_cuna", habitat=cuna.id, energia="quimica").ok
		for turno in range(1, 200):
			pasar_turnos(mundo, 1)
			if mundo.partida.linaje_jugador:
				return turno
		return 999

	rica = turnos_hasta_la_vida(lambda b: max(b.habitats.values(), key=lambda h: (h.quimica, h.id)))
	pobre = turnos_hasta_la_vida(lambda b: min((h for h in b.habitats.values() if h.quimica >= 0.05), key=lambda h: (h.quimica, h.id)))
	assert rica < pobre < 999
	mundo = mundo_biologico()
	oscuro = next(h for h in mundo.partida.biosfera_natal().habitats.values() if h.luz == 0.0)
	rechazo = _orden(mundo, "elegir_cuna", habitat=oscuro.id, energia="luz")
	assert not rechazo.ok and "cuna" not in mundo.partida.banderas
	assert not _orden(mundo, "elegir_cuna", habitat="reg:0:0:2:99", energia="quimica").ok
	assert not _orden(mundo, "elegir_cuna", habitat=oscuro.id, energia="magia").ok


def test_nace_la_vida_con_un_ecosistema_minimo():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	assert propio.del_jugador and propio.rasgos["replicacion"] == 1 and "quimiosintesis" in propio.rasgos
	gremios = {biologia.gremio(biologia.efectos(mundo, lin)) for lin in biosfera.linajes.values()}
	assert {"productor", "descomponedor"} <= gremios
	assert any("nacido la vida" in h.texto for h in mundo.partida.historia)
	assert not _orden(mundo, "elegir_cuna", habitat=next(iter(biosfera.habitats)), energia="quimica").ok
	pasar_turnos(mundo, 25)
	assert sum(propio.poblacion.values()) > 100
	assert propio.variacion > 0


def test_adoptar_rasgo_cuesta_variacion_y_respeta_requisitos():
	mundo = con_vida()
	propio = _jugador(mundo)
	propio.variacion = 0.0
	sin_variacion = _orden(mundo, "adoptar_rasgo", rasgo="membrana")
	assert not sin_variacion.ok and sin_variacion.huecos["coste"] == 10.0
	propio.variacion = 100.0
	sin_requisito = _orden(mundo, "adoptar_rasgo", rasgo="nucleo")
	assert not sin_requisito.ok and "Requiere" in sin_requisito.mensaje
	assert propio.variacion == 100.0 and "nucleo" not in propio.rasgos
	assert _orden(mundo, "adoptar_rasgo", rasgo="membrana").ok
	assert propio.rasgos["membrana"] == 2 and propio.variacion == pytest.approx(90.0)
	assert _orden(mundo, "adoptar_rasgo", rasgo="termofilia").ok
	incompatible = _orden(mundo, "adoptar_rasgo", rasgo="psicrofilia")
	assert not incompatible.ok and "incompatible" in incompatible.mensaje
	assert not _orden(mundo, "adoptar_rasgo", rasgo="no_existe").ok
	propio.rasgos["nucleo"] = 1
	assert any("al menos uno" in texto for texto, _h in biologia.problemas_rasgo(mundo, propio, "multicelularidad"))
	propio.rasgos["biopelicula"] = 1
	assert not biologia.problemas_rasgo(mundo, propio, "multicelularidad")
	propio.rasgos["replicacion"] = 5
	assert not _orden(mundo, "adoptar_rasgo", rasgo="replicacion").ok


def test_perder_rasgo_devuelve_parte_y_protege_dependencias():
	mundo = con_vida()
	propio = _jugador(mundo)
	propio.rasgos.update({"membrana": 2, "fotosintesis": 1})
	propio.variacion = 0.0
	assert _orden(mundo, "perder_rasgo", rasgo="membrana").ok
	assert propio.rasgos["membrana"] == 1 and propio.variacion == pytest.approx(5 * 2 * 0.3)
	bloqueado = _orden(mundo, "perder_rasgo", rasgo="membrana")
	assert not bloqueado.ok and propio.rasgos["membrana"] == 1
	assert not _orden(mundo, "perder_rasgo", rasgo="replicacion").ok
	assert not _orden(mundo, "perder_rasgo", rasgo="alas").ok
	assert _orden(mundo, "perder_rasgo", rasgo="fotosintesis").ok and "fotosintesis" not in propio.rasgos


def test_criterio_c_adaptacion_con_compensaciones_y_cambio_ambiental():
	"""Una especie se adapta a un ambiente con compensaciones; si el ambiente cambia, cambian su supervivencia y su población."""
	mundo = con_vida(semilla=5)
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	cuna = biosfera.habitats[next(iter(propio.poblacion))]
	fria = min((h for h in biosfera.habitats.values() if h.medio == "acuatico"), key=lambda h: (h.temperatura, h.id))
	assert fria.temperatura < 10.0 < cuna.temperatura
	antes_fria = biologia.calcular_aptitud(mundo, biosfera, propio, fria)[0]
	antes_cuna = biologia.calcular_aptitud(mundo, biosfera, propio, cuna)[0]
	coste_antes = biologia.energia(mundo, biosfera, propio, cuna)["coste"]
	# Adaptarse al calor: mejora donde hace calor, empeora el frío y cuesta energía en todas partes.
	propio.rasgos["termofilia"] = propio.rasgos.get("termofilia", 0) + 2
	mundo.cache.clear()
	assert biologia.energia(mundo, biosfera, propio, cuna)["coste"] > coste_antes
	assert biologia.calcular_aptitud(mundo, biosfera, propio, cuna)[0] >= antes_cuna * 0.95
	fria.temperatura = -15.0
	del propio.rasgos["termofilia"]
	mundo.cache.clear()
	sin = dict(biologia.calcular_aptitud(mundo, biosfera, propio, fria)[1])["Temperatura"]
	propio.rasgos["termofilia"] = 2
	mundo.cache.clear()
	con = dict(biologia.calcular_aptitud(mundo, biosfera, propio, fria)[1])["Temperatura"]
	assert con < sin
	del antes_fria
	# Cambio ambiental: una glaciación larga hunde la población de un linaje de aguas calientes.
	pasar_turnos(mundo, 30)
	poblacion_estable = sum(propio.poblacion.values())
	aptitud_estable = biologia.calcular_aptitud(mundo, biosfera, propio, cuna)[0]
	ecologia.perturbar(mundo, biosfera.cuerpo, "glaciación", 20, -75.0, 0.0)
	pasar_turnos(mundo, 12)
	assert biologia.calcular_aptitud(mundo, biosfera, propio, cuna)[0] < aptitud_estable
	assert sum(propio.poblacion.values()) < poblacion_estable * 0.5
	explicacion = biologia.explicar_aptitud(mundo, None, cuna.id)
	assert dict(explicacion["factores"])["Temperatura"] < 1.0


def test_la_energia_depende_del_habitat():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	rica = max(biosfera.habitats.values(), key=lambda h: (h.quimica, h.id))
	pobre = min((h for h in biosfera.habitats.values() if h.medio == "acuatico"), key=lambda h: (h.quimica, h.id))
	assert biologia.energia(mundo, biosfera, propio, rica)["balance"] > 1.0 > biologia.energia(mundo, biosfera, propio, pobre)["balance"]
	luminoso = E.Linaje(id="x", rasgos={"replicacion": 1, "membrana": 1, "fotosintesis": 2})
	assert biologia.energia(mundo, biosfera, luminoso, pobre)["luz"] > 0.0 == biologia.energia(mundo, biosfera, luminoso, rica)["luz"]
	terrestre = next(h for h in biosfera.habitats.values() if h.medio == "terrestre")
	assert dict(biologia.calcular_aptitud(mundo, biosfera, propio, terrestre)[1])["Medio"] == 0.0


def test_migrar_conserva_o_pierde_pero_nunca_crea():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	origen = biosfera.habitats[next(iter(propio.poblacion))]
	propio.poblacion[origen.id] = 400.0
	propio.rasgos["psicrofilia"] = 0
	destino = next(biosfera.habitats[v] for v in origen.vecinos if biosfera.habitats[v].medio == "acuatico")
	lejano = next(h for h in biosfera.habitats.values() if h.id not in origen.vecinos and h.id != origen.id)
	assert not _orden(mundo, "migrar", origen=origen.id, destino=lejano.id).ok
	destino.quimica = 0.9
	mundo.cache.clear()
	resultado = _orden(mundo, "migrar", origen=origen.id, destino=destino.id, fraccion=0.5)
	assert resultado.ok
	assert propio.poblacion[origen.id] == pytest.approx(200.0)
	assert 0.0 < propio.poblacion[destino.id] <= 200.0
	seco = next(h for h in biosfera.habitats.values() if h.medio == "terrestre")
	origen.vecinos.append(seco.id)
	rechazo = _orden(mundo, "migrar", origen=origen.id, destino=seco.id)
	assert not rechazo.ok and rechazo.huecos["factor"] == "Medio"
	propio.poblacion[origen.id] = 3.0
	assert not _orden(mundo, "migrar", origen=origen.id, destino=destino.id, fraccion=0.1).ok


def test_simbiosis_e_integracion():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	cuna = next(iter(propio.poblacion))
	vecino = biologia.sembrar_linaje(mundo, biosfera.cuerpo, {"replicacion": 1, "membrana": 2, "fotosintesis": 2}, {cuna: 80.0})
	ajeno = next(lin for lin in biosfera.linajes.values() if cuna not in lin.poblacion)
	propio.variacion = 50.0
	assert not _orden(mundo, "simbiosis", con=ajeno.id).ok
	assert not _orden(mundo, "simbiosis", con=propio.id).ok
	assert _orden(mundo, "simbiosis", con=vecino.id).ok
	assert vecino.id in propio.simbiontes and propio.id in vecino.simbiontes and propio.variacion == pytest.approx(45.0)
	assert not _orden(mundo, "simbiosis", con=vecino.id).ok
	sin_rasgo = _orden(mundo, "simbiosis", con=vecino.id, integrar=True)
	assert not sin_rasgo.ok and "Endosimbiosis" in sin_rasgo.mensaje
	propio.rasgos["endosimbiosis"] = 1
	assert _orden(mundo, "simbiosis", con=vecino.id, integrar=True).ok
	assert propio.rasgos["fotosintesis"] == 1 and vecino.id not in propio.simbiontes


def test_especializar_mejora_dentro_y_empeora_fuera():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	cuna = biosfera.habitats[next(iter(propio.poblacion))]
	otro = next(h for h in biosfera.habitats.values() if h.tipo != cuna.tipo and h.medio == "acuatico")
	base_cuna = biologia.calcular_aptitud(mundo, biosfera, propio, cuna)[0]
	base_otro = biologia.calcular_aptitud(mundo, biosfera, propio, otro)[0]
	propio.variacion = 0.0
	assert not _orden(mundo, "especializar", habitat=cuna.id).ok
	propio.variacion = 20.0
	assert not _orden(mundo, "especializar", habitat="tipo_inventado").ok
	assert _orden(mundo, "especializar", habitat=cuna.id).ok
	assert propio.especializacion == cuna.tipo
	assert biologia.calcular_aptitud(mundo, biosfera, propio, cuna)[0] >= base_cuna
	assert biologia.calcular_aptitud(mundo, biosfera, propio, otro)[0] <= base_otro
	assert not _orden(mundo, "especializar", habitat=cuna.tipo).ok
	assert _orden(mundo, "especializar", habitat="").ok and propio.especializacion == ""


def test_extincion_del_jugador_permite_continuar_con_un_pariente():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	cuna = next(iter(propio.poblacion))
	hija = biologia._crear_linaje(mundo, biosfera, dict(propio.rasgos), cuna, 200.0, ancestro=propio.id)
	propio.poblacion = {}
	pasar_turnos(mundo, 1)
	assert propio.extinto_turno >= 0
	decision = mundo.partida.decisiones_pendientes["extincion"]
	assert decision["opciones"][0] == hija.id
	assert any(a.decision == "extincion" and a.prioridad == E.CRITICO for a in mundo.partida.avisos)
	assert not _orden(mundo, "adoptar_rasgo", rasgo="membrana").ok
	assert not _orden(mundo, "continuar_con_descendiente", linaje=propio.id).ok
	assert _orden(mundo, "continuar_con_descendiente", linaje=hija.id).ok
	assert mundo.partida.linaje_jugador == hija.id and hija.del_jugador and not propio.del_jugador
	assert "extincion" not in mundo.partida.decisiones_pendientes
	assert not _orden(mundo, "continuar_con_descendiente", linaje=hija.id).ok


def test_si_muere_toda_la_vida_se_puede_volver_a_empezar():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	for linaje in biosfera.linajes.values():
		linaje.poblacion = {}
	pasar_turnos(mundo, 1)
	assert mundo.partida.linaje_jugador == "" and "cuna" not in mundo.partida.banderas
	assert 0.0 < biosfera.etapa_prebiotica < 1.0
	cuna = max(biosfera.habitats.values(), key=lambda h: (h.quimica, h.id))
	assert _orden(mundo, "elegir_cuna", habitat=cuna.id, energia="quimica").ok
	pasar_turnos(mundo, 40)
	assert mundo.partida.linaje_jugador and _jugador(mundo).extinto_turno < 0


def test_catastrofe_se_anuncia_antes_y_los_refugios_protegen():
	mundo = con_vida(crisis="normal")
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	profundo = next(h for h in biosfera.habitats.values() if h.tipo == "fumarola_hidrotermal")
	expuesto = next(h for h in biosfera.habitats.values() if h.tipo in ("charca_mareal", "costa", "llanura"))
	propio.poblacion = {profundo.id: 300.0, expuesto.id: 300.0}
	biosfera.amenazas["impacto"] = 2
	antes = len(mundo.partida.avisos)
	biologia._catastrofes(mundo, biosfera)
	assert biosfera.amenazas["impacto"] == 1 and propio.poblacion[expuesto.id] == 300.0
	biologia._catastrofes(mundo, biosfera)
	assert "impacto" not in biosfera.amenazas
	assert propio.poblacion[expuesto.id] < propio.poblacion[profundo.id] < 300.0
	assert len(mundo.partida.avisos) > antes
	assert ecologia.factor_luz(mundo.partida, biosfera.cuerpo) < 1.0
	# Sin crisis configuradas no aparece ninguna amenaza nueva.
	tranquilo = con_vida(crisis="ninguna")
	pasar_turnos(tranquilo, 150)
	assert not any(a.categoria == "crisis" and "chocará" in a.texto for a in tranquilo.partida.avisos)
	movido = con_vida(crisis="muchas")
	pasar_turnos(movido, 150)
	assert any(h.tipo == "catastrofe" for h in movido.partida.historia)


def test_oxigenacion_envenena_a_quien_no_la_tolera():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	propio = _jugador(mundo)
	superficial = next(h for h in biosfera.habitats.values() if h.tipo in ("plataforma_costera", "oceano_abierto"))
	antes = dict(biologia.calcular_aptitud(mundo, biosfera, propio, superficial)[1])["Tóxicos"]
	biosfera.oxigeno = 0.12
	despues = dict(biologia.calcular_aptitud(mundo, biosfera, propio, superficial)[1])["Tóxicos"]
	assert despues < antes
	propio.rasgos["respiracion_aerobia"] = 1
	mundo.cache.clear()
	assert dict(biologia.calcular_aptitud(mundo, biosfera, propio, superficial)[1])["Tóxicos"] == pytest.approx(antes)
	oxigenador = biologia.sembrar_linaje(mundo, biosfera.cuerpo, {"replicacion": 2, "membrana": 2, "fotosintesis": 3, "fotosintesis_oxigenica": 2}, {superficial.id: 900.0})
	biosfera.oxigeno = 0.0
	pasar_turnos(mundo, 6)
	assert biosfera.oxigeno > 0.0 and oxigenador.extinto_turno < 0
	assert any("oxígeno" in a.texto.lower() for a in mundo.partida.avisos)


def test_consultas_no_cambian_el_estado():
	mundo = con_vida()
	pasar_turnos(mundo, 10)
	antes = json.dumps(serial.a_dict(mundo.partida), sort_keys=True)
	disponibles = biologia.rasgos_disponibles(mundo)
	assert len(disponibles) == len(contenido_vida().de("rasgos"))
	assert any(r["disponible"] for r in disponibles) and any(r["motivos"] for r in disponibles)
	for rasgo in disponibles:
		for texto, huecos in rasgo["motivos"]:
			assert texto.format(**huecos)
	ficha = biologia.resumen_linaje(mundo)
	assert ficha["del_jugador"] and ficha["poblacion_total"] > 0 and set(ficha["mente"]) == {"cognicion", "socialidad", "manipulacion", "comunicacion"}
	arbol = biologia.arbol_filogenetico(mundo)
	assert len(arbol) == len(mundo.partida.biosfera_natal().linajes) and arbol[0]["profundidad"] == 0
	assert biologia.resumen_biosfera(mundo)["linajes_vivos"] >= 2
	assert biologia.explicar_aptitud(mundo, None, "reg:0:0:2:99")["aptitud"] == 0.0
	datos_sociales = biologia.datos_para_fase_social(mundo)
	assert datos_sociales["linaje"] == mundo.partida.linaje_jugador and datos_sociales["rivales"] == []
	assert json.dumps(serial.a_dict(mundo.partida), sort_keys=True) == antes


def test_datos_para_fase_social_y_modificadores():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	especies = contenido_vida().de("especies")
	region = next(h.id for h in biosfera.habitats.values() if h.medio == "terrestre")
	propio = biologia.sembrar_linaje(mundo, biosfera.cuerpo, especies["anfibios_costeros"]["rasgos"], {region: 500.0}, del_jugador=True)
	rival = biologia.sembrar_linaje(mundo, biosfera.cuerpo, especies["enjambre_colonial"]["rasgos"], {region: 300.0})
	datos_sociales = biologia.datos_para_fase_social(mundo)
	assert datos_sociales["linaje"] == propio.id and datos_sociales["poblacion_por_region"] == {region: 500.0}
	assert datos_sociales["medio"] in ("terrestre", "acuatico")
	assert [r["linaje"] for r in datos_sociales["rivales"]] == [rival.id]
	assert all(not clave.startswith("soc_") for clave in datos_sociales["modificadores"])
	assert datos_sociales["modificadores"]["investigacion"] > 0
	assert biologia.modificadores_sociales(mundo, {"mente_colonial": 3})["estabilidad"] == pytest.approx(0.15)
	ficha = biologia.resumen_linaje(mundo)
	assert ficha["mente"]["cognicion"] >= 3 and ficha["mente"]["manipulacion"] >= 3
	with pytest.raises(ValueError):
		biologia.sembrar_linaje(mundo, biosfera.cuerpo, {"replicacion": 1}, {"reg:0:0:2:99": 10.0})


def _jugar(semilla: int, turnos: int, crisis: str = "muchas") -> str:
	"""Partida biológica con un jugador automático que adopta rasgos y migra."""
	mundo = con_vida(semilla=semilla, crisis=crisis)
	biosfera = mundo.partida.biosfera_natal()
	for turno in range(turnos):
		pasar_turnos(mundo, 1)
		decision = mundo.partida.decisiones_pendientes.get("extincion")
		if decision:
			assert _orden(mundo, "continuar_con_descendiente", linaje=decision["opciones"][0]).ok
		if not mundo.partida.linaje_jugador:
			if "cuna" not in mundo.partida.banderas:
				cuna = max(biosfera.habitats.values(), key=lambda h: (h.quimica, h.id))
				_orden(mundo, "elegir_cuna", habitat=cuna.id, energia="quimica")
			continue
		if turno % 2 == 0:
			libres = [r for r in biologia.rasgos_disponibles(mundo) if r["disponible"]]
			if libres:
				_orden(mundo, "adoptar_rasgo", rasgo=mundo.azar.elegir(libres)["id"])
		if turno % 7 == 0:
			propio = _jugador(mundo)
			for origen in sorted(propio.poblacion):
				for destino in biosfera.habitats[origen].vecinos:
					_orden(mundo, "migrar", origen=origen, destino=destino, fraccion=0.2)
		for linaje in biosfera.linajes.values():
			assert linaje.variacion >= 0.0 and math.isfinite(linaje.variacion)
			for poblacion in linaje.poblacion.values():
				assert math.isfinite(poblacion) and 0.0 <= poblacion < 1e7
		for habitat in biosfera.habitats.values():
			assert 0.0 <= habitat.nutrientes <= habitat.nutrientes_max + 1e-6
			assert math.isfinite(habitat.temperatura) and 0.0 <= habitat.biodiversidad <= 1.0
		assert 0.0 <= biosfera.oxigeno <= 0.35
	assert len(biosfera.linajes) <= 160
	return json.dumps(serial.a_dict(mundo.partida), sort_keys=True)


def test_quinientos_turnos_sin_desbordes_y_reproducibles():
	primera = _jugar(42, 500)
	assert "NaN" not in primera and "Infinity" not in primera
	assert _jugar(42, 500) == primera
	assert _jugar(43, 120) != _jugar(42, 120)


@pytest.mark.parametrize("cuerpo", ["cue:0:0:1", "cue:0:0:4", "cue:0:0:5"])
def test_la_vida_puede_empezar_en_cualquier_mundo_natal(cuerpo):
	mundo = mundo_biologico(semilla=17, cuerpo=cuerpo)
	biosfera = mundo.partida.biosfera_natal()
	cuna = max(biosfera.habitats.values(), key=lambda h: (h.quimica, h.id))
	assert _orden(mundo, "elegir_cuna", habitat=cuna.id, energia="quimica").ok
	pasar_turnos(mundo, 60)
	assert mundo.partida.linaje_jugador
	assert sum(_jugador(mundo).poblacion.values()) > 50


def test_una_mente_puede_evolucionar_sin_forma_humanoide():
	"""Con variación suficiente se llega a cognición, socialidad y manipulación por la ruta colonial."""
	mundo = con_vida()
	propio = _jugador(mundo)
	ruta = ["membrana", "membrana", "fidelidad_copia", "heterotrofia", "biopelicula", "nucleo", "multicelularidad", "tejidos", "tejidos",
		"sistema_nervioso", "musculatura", "exoesqueleto", "patas", "patas", "socialidad", "socialidad", "comunicacion", "comunicacion",
		"eusocialidad", "eusocialidad", "mente_colonial", "mente_colonial", "cognicion", "cognicion", "manipulacion", "manipulacion"]
	for rasgo in ruta:
		propio.variacion = 1000.0
		resultado = _orden(mundo, "adoptar_rasgo", rasgo=rasgo)
		assert resultado.ok, (rasgo, resultado.mensaje, resultado.huecos)
	assert "cerebro" not in propio.rasgos
	mente = biologia.resumen_linaje(mundo)["mente"]
	assert mente["cognicion"] >= 2 and mente["socialidad"] >= 2 and mente["manipulacion"] >= 2
