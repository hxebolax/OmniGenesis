"""Pruebas de conflictos: reclutamiento, suministro, batallas explicadas, ocupación y recuperación."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun, persistencia
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import conflictos

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo

R0 = "reg:0:0:2:0"
R1 = "reg:0:0:2:1"
R2 = "reg:0:0:2:2"


def _dos_bandos(contenido, semilla=7):
	"""Dos facciones vecinas con materiales, en contacto."""
	mundo = crear_mundo(contenido, semilla=semilla)
	crear_habitat(mundo, R0, vecinos=[R1])
	crear_habitat(mundo, R1, vecinos=[R0, R2])
	crear_habitat(mundo, R2, vecinos=[R1])
	a, ca = crear_faccion_con_asentamiento(mundo, 4000.0, "primitiva", True, {"madera": 500.0, "alimento": 2000.0, "fibras": 100.0}, R0)
	b, cb = crear_faccion_con_asentamiento(mundo, 2000.0, "primitiva", False, {"madera": 200.0, "alimento": 800.0}, R1)
	for x, y in ((a.id, b.id), (b.id, a.id)):
		comun.relacion(mundo, x, y).contacto = True
	a.tesoro = b.tesoro = 500.0
	return mundo, a, ca, b, cb


def _reclutar(mundo, faccion, asentamiento, cantidad, unidad="guerreros_lanza", ejercito=""):
	return conflictos.ORDENES["reclutar"](mundo, {"tipo": "reclutar", "faccion": faccion.id, "asentamiento": asentamiento.id, "unidad": unidad, "cantidad": cantidad, "ejercito": ejercito})


def test_reclutar_y_licenciar_conserva_la_poblacion(contenido):
	mundo, a, ca, _b, _cb = _dos_bandos(contenido)
	adultos = ca.cohortes.adultos
	madera = ca.inventario["madera"]
	resultado = _reclutar(mundo, a, ca, 10)
	assert resultado.ok
	ejercito = mundo.partida.ejercitos[resultado.datos["ejercito"]]
	assert ca.cohortes.adultos == pytest.approx(adultos - 100.0)
	assert ca.inventario["madera"] == pytest.approx(madera - 20.0)
	assert conflictos.personal_de(mundo, ejercito.unidades) == pytest.approx(100.0)
	assert conflictos.ORDENES["licenciar"](mundo, {"faccion": a.id, "ejercito": ejercito.id}).ok
	assert ca.cohortes.adultos == pytest.approx(adultos)
	assert ejercito.id not in mundo.partida.ejercitos


def test_reclutar_rechazado_no_cambia_nada(contenido):
	mundo, a, ca, _b, _cb = _dos_bandos(contenido)
	antes = persistencia.huella(mundo.partida)
	ca.inventario.pop("madera")
	antes = persistencia.huella(mundo.partida)
	sin_materiales = _reclutar(mundo, a, ca, 5)
	assert not sin_materiales.ok and "recurso" in sin_materiales.huecos
	assert not _reclutar(mundo, a, ca, -3).ok
	assert not _reclutar(mundo, a, ca, 0).ok
	assert not _reclutar(mundo, a, ca, 5, "carros_de_combate").ok  # era y tecnología posteriores
	assert not _reclutar(mundo, a, ca, 5, "no_existe").ok
	ca.inventario["madera"] = 1e9
	demasiados = _reclutar(mundo, a, ca, 10000)
	assert not demasiados.ok
	del ca.inventario["madera"]
	assert persistencia.huella(mundo.partida) == antes


def test_sin_suministro_hay_desgaste_y_los_desertores_vuelven(contenido):
	mundo, a, ca, _b, _cb = _dos_bandos(contenido)
	ejercito = mundo.partida.ejercitos[_reclutar(mundo, a, ca, 20).datos["ejercito"]]
	ca.inventario.pop("alimento")
	total = ca.cohortes.adultos + conflictos.personal_de(mundo, ejercito.unidades)
	moral = ejercito.moral
	conflictos.turno(mundo)
	assert ejercito.suministro == 0.0
	assert ejercito.moral < moral
	assert ejercito.unidades["guerreros_lanza"] < 20
	assert ca.cohortes.adultos + conflictos.personal_de(mundo, ejercito.unidades) == pytest.approx(total)


def test_el_ejercito_come_y_cobra(contenido):
	mundo, a, ca, _b, _cb = _dos_bandos(contenido)
	_reclutar(mundo, a, ca, 20)
	alimento = ca.inventario["alimento"]
	tesoro = a.tesoro
	conflictos.turno(mundo)
	assert ca.inventario["alimento"] == pytest.approx(alimento - 10.0)
	assert a.tesoro == pytest.approx(tesoro - 200 * 0.02)
	assert a.gastos_ultimo["ejercitos"] == pytest.approx(4.0)


def test_no_se_ataca_sin_guerra_ni_se_cruza_sin_acceso(contenido):
	mundo, a, ca, _b, cb = _dos_bandos(contenido)
	ejercito = _reclutar(mundo, a, ca, 10).datos["ejercito"]
	assert not conflictos.ORDENES["atacar"](mundo, {"faccion": a.id, "ejercito": ejercito, "objetivo": cb.id}).ok
	assert not conflictos.ORDENES["mover_ejercito"](mundo, {"faccion": a.id, "ejercito": ejercito, "destino": cb.id}).ok
	assert not conflictos.ORDENES["atacar"](mundo, {"faccion": a.id, "ejercito": "nada", "objetivo": cb.id}).ok


def _batalla(contenido, semilla):
	mundo, a, ca, b, cb = _dos_bandos(contenido, semilla)
	atacante = mundo.partida.ejercitos[_reclutar(mundo, a, ca, 60).datos["ejercito"]]
	defensor = mundo.partida.ejercitos[_reclutar(mundo, b, cb, 10).datos["ejercito"]]
	atacante.preparacion = 0.8
	guerra = conflictos.iniciar_guerra(mundo, a.id, b.id)
	return mundo, guerra, conflictos.batalla_por_rondas(mundo, [atacante], [defensor], cb, None, 4, guerra)


def test_batalla_explicada_y_determinista(contenido):
	mundo, guerra, informe = _batalla(contenido, 11)
	assert informe["gana"] == "atacante"
	assert informe["bajas_atacante"] > 0 and informe["bajas_defensor"] > 0
	nombres = [n for n, _v in informe["factores_atacante"]]
	assert "Moral" in nombres and "Suministros" in nombres and "Preparación" in nombres
	assert any(n == "Ventaja de defender" for n, _v in informe["factores_defensor"])
	assert informe["explicacion"] and all("texto" in frase for frase in informe["explicacion"])
	assert guerra.informes[-1] is informe
	assert guerra.victorias[guerra.agresor] == 1.0
	_m2, _g2, otro = _batalla(contenido, 11)
	assert otro["bajas_atacante"] == pytest.approx(informe["bajas_atacante"])
	assert otro["rondas"] == informe["rondas"]


def test_batalla_por_rondas_obedece_al_comandante(contenido):
	mundo, a, ca, b, cb = _dos_bandos(contenido)
	atacante = mundo.partida.ejercitos[_reclutar(mundo, a, ca, 30).datos["ejercito"]]
	defensor = mundo.partida.ejercitos[_reclutar(mundo, b, cb, 30).datos["ejercito"]]
	vistos = []

	def decidir(bando, estado):
		vistos.append((bando, estado["ronda"]))
		return "retirarse" if bando == "atacante" and estado["ronda"] == 2 else "seguir"

	informe = conflictos.batalla_por_rondas(mundo, [atacante], [defensor], cb, decidir, 6)
	assert informe["resultado"] == "atacante_se_retira"
	assert len(informe["rondas"]) == 2
	assert ("defensor", 1) in vistos


def test_guerra_ocupacion_y_derrota_local_recuperable(contenido):
	"""Criterio K: perder la capital no elimina a quien conserva algo, y la paz devuelve lo ocupado."""
	mundo, a, ca, b, cb = _dos_bandos(contenido)
	p = mundo.partida
	segundo = comun.fundar_asentamiento(mundo, b, R2, ca.cuerpo, 500.0, "aldea")
	ejercito = p.ejercitos[_reclutar(mundo, a, ca, 60).datos["ejercito"]]
	guerra = conflictos.iniciar_guerra(mundo, a.id, b.id, "conquista")
	assert conflictos.ORDENES["atacar"](mundo, {"faccion": a.id, "ejercito": ejercito.id, "objetivo": cb.id}).ok
	total_asentamientos = len(p.asentamientos)
	for _ in range(6):
		conflictos.turno(mundo)
		if cb.faccion == a.id:
			break
	assert cb.faccion == a.id
	assert len(p.asentamientos) == total_asentamientos
	assert guerra.ocupados[cb.id] == b.id
	assert b.viva and not b.exiliada
	assert b.capital == segundo.id
	assert any(h.tipo == "ocupacion" for h in p.historia)
	conflictos.terminar_guerra(mundo, guerra, "paz_negociada")
	assert cb.faccion == b.id
	assert not comun.en_guerra(mundo, a.id, b.id)
	assert ejercito.postura == "defender"


def test_exilio_y_desaparicion(contenido):
	mundo, a, ca, b, cb = _dos_bandos(contenido)
	p = mundo.partida
	ejercito = p.ejercitos[_reclutar(mundo, a, ca, 60).datos["ejercito"]]
	guerra = conflictos.iniciar_guerra(mundo, a.id, b.id, "conquista")
	conflictos.ORDENES["atacar"](mundo, {"faccion": a.id, "ejercito": ejercito.id, "objetivo": cb.id})
	for _ in range(6):
		conflictos.turno(mundo)
	# Sin asentamientos ni fuerzas, la guerra termina y la conquista se consolida.
	assert guerra.fin_turno >= 0
	assert cb.faccion == a.id
	assert not b.viva


def test_rendirse_aplica_el_objetivo(contenido):
	mundo, a, _ca, b, _cb = _dos_bandos(contenido)
	guerra = conflictos.iniciar_guerra(mundo, a.id, b.id, "humillacion")
	tesoro_a, tesoro_b = a.tesoro, b.tesoro
	assert conflictos.ORDENES["rendirse"](mundo, {"faccion": b.id, "conflicto": guerra.id}).ok
	assert guerra.fin_turno >= 0 and guerra.resultado == "victoria_agresor"
	assert a.tesoro + b.tesoro == pytest.approx(tesoro_a + tesoro_b)
	assert b.tesoro < tesoro_b
	assert not conflictos.ORDENES["rendirse"](mundo, {"faccion": b.id, "conflicto": guerra.id}).ok


def test_fortificar_paga_y_tiene_tope(contenido):
	mundo, a, ca, _b, _cb = _dos_bandos(contenido)
	madera = ca.inventario["madera"]
	assert conflictos.ORDENES["fortificar"](mundo, {"faccion": a.id, "asentamiento": ca.id}).ok
	assert ca.fortificacion == pytest.approx(0.1)
	assert ca.inventario["madera"] == pytest.approx(madera - 20.0)
	ca.fortificacion = 1.0
	assert not conflictos.ORDENES["fortificar"](mundo, {"faccion": a.id, "asentamiento": ca.id}).ok


def test_comparar_fuerzas_solo_con_lo_conocido(contenido):
	mundo, a, ca, b, cb = _dos_bandos(contenido)
	_reclutar(mundo, b, cb, 20)
	antes = persistencia.huella(mundo.partida)
	visto = conflictos.comparar_fuerzas(mundo, a.id, b.id)
	assert visto["conocido"] and 0.1 <= visto["certeza"] <= 1.0
	assert persistencia.huella(mundo.partida) == antes
	comun.relacion(mundo, a.id, b.id).contacto = False
	assert conflictos.comparar_fuerzas(mundo, a.id, b.id) == {"conocido": False}
	assert conflictos.comparar_fuerzas(mundo, a.id, "no_existe") == {"conocido": False}


def test_combate_espacial_lee_las_cifras_del_diseno(contenido):
	mundo, a, _ca, b, _cb = _dos_bandos(contenido)
	p = mundo.partida
	p.disenos["d1"] = E.Diseno(id="d1", faccion=a.id, cifras={"ataque": 50.0, "defensa": 40.0, "sensores": 5.0, "velocidad": 3.0})
	p.disenos["d2"] = E.Diseno(id="d2", faccion=b.id, cifras={"ataque": 5.0, "defensa": 5.0, "sensores": 1.0, "velocidad": 1.0})
	p.naves["n1"] = E.Nave(id="n1", faccion=a.id, diseno="d1", cantidad=4)
	p.naves["n2"] = E.Nave(id="n2", faccion=b.id, diseno="d2", cantidad=2)
	informe = conflictos.resolver_combate_espacial(mundo, ["n1"], ["n2", "fantasma"], {"lugar": "sis:0:0"})
	assert informe["resultado"] == "victoria_a"
	assert informe["puede_retirarse"] == "a"
	assert p.naves["n2"].estado < 1.0
	assert any("sensores" in nombre for nombre, _v in informe["factores_a"])
	vacio = conflictos.resolver_combate_espacial(mundo, [], [])
	assert vacio["resultado"] == "indeciso" and vacio["dano_a"] == 0.0


def test_consultas_no_fallan_con_datos_raros(contenido):
	mundo, a, ca, b, _cb = _dos_bandos(contenido)
	ejercito = mundo.partida.ejercitos[_reclutar(mundo, a, ca, 5).datos["ejercito"]]
	ejercito.unidades["unidad_de_un_mod_borrado"] = 3.0
	filas = conflictos.fuerzas_de(mundo, a.id)
	assert filas[0]["personal"] == pytest.approx(50.0)
	conflictos.turno(mundo)
	assert conflictos.informe_conflicto(mundo, "nada") == {}
	guerra = conflictos.iniciar_guerra(mundo, a.id, b.id)
	assert conflictos.iniciar_guerra(mundo, a.id, b.id) is guerra
	assert conflictos.informe_conflicto(mundo, guerra.id)["objetivo"] == "conquista"


def _batalla_dirigida(contenido, tactica=True):
	"""Un ataque del jugador contra un asentamiento defendido, con la batalla recién abierta."""
	mundo, a, ca, b, cb = _dos_bandos(contenido)
	p = mundo.partida
	p.jugador = a.id
	a.es_jugador = True
	ejercito = p.ejercitos[_reclutar(mundo, a, ca, 60).datos["ejercito"]]
	assert _reclutar(mundo, b, cb, 30).ok
	conflictos.iniciar_guerra(mundo, a.id, b.id, "conquista")
	assert conflictos.ORDENES["atacar"](mundo, {"faccion": a.id, "ejercito": ejercito.id, "objetivo": cb.id, "tactica": tactica}).ok
	for _ in range(8):
		p.turno += 1
		conflictos.turno(mundo)
		if conflictos.batalla_en_curso(mundo, a.id) or ejercito.id not in p.ejercitos or cb.faccion == a.id:
			break
	return mundo, a, b, cb, ejercito


def test_batalla_dirigida_se_abre_y_espera_la_decision_del_jugador(contenido):
	mundo, a, _b, cb, _ejercito = _batalla_dirigida(contenido)
	abiertas = conflictos.batalla_en_curso(mundo, a.id)
	assert len(abiertas) == 1
	estado = abiertas[0]
	assert estado["ronda"] == 0 and estado["rondas"] == [] and estado["opciones"] == list(conflictos.POSTURAS_RONDA)
	assert estado["fuerza_propia"] > 0 and estado["fuerza_enemiga_estimada"] > 0 and estado["nombre_lugar"] == cb.nombre
	assert any(aviso.prioridad == E.CRITICO and "batalla" in aviso.texto for aviso in mundo.partida.avisos)


def test_decidir_ronda_combate_una_ronda_y_queda_explicada(contenido):
	mundo, a, _b, _cb, _ejercito = _batalla_dirigida(contenido)
	batalla = conflictos.batalla_en_curso(mundo, a.id)[0]["id"]
	resultado = conflictos.ORDENES["decidir_ronda"](mundo, {"faccion": a.id, "batalla": batalla, "postura": "cargar"})
	assert resultado.ok
	estado = conflictos.estado_batalla(mundo, batalla)
	assert estado["ronda"] == 1 and estado["rondas"][0]["atacante"] == "cargar" and estado["rondas"][0]["decidida_por"] == "jugador"
	assert estado["rondas"][0]["bajas_atacante"] > 0 and estado["explicacion"]
	# Solo una ronda por turno.
	if estado["abierta"]:
		assert not conflictos.ORDENES["decidir_ronda"](mundo, {"faccion": a.id, "batalla": batalla, "postura": "seguir"}).ok
	assert not conflictos.ORDENES["decidir_ronda"](mundo, {"faccion": a.id, "batalla": batalla, "postura": "bailar"}).ok


def test_batalla_dirigida_se_resuelve_sola_si_el_jugador_no_decide(contenido):
	mundo, a, _b, _cb, _ejercito = _batalla_dirigida(contenido)
	p = mundo.partida
	batalla = conflictos.batalla_en_curso(mundo, a.id)[0]["id"]
	for _ in range(8):
		p.turno += 1
		conflictos.turno(mundo)
		if not conflictos.estado_batalla(mundo, batalla)["abierta"]:
			break
	estado = conflictos.estado_batalla(mundo, batalla)
	assert not estado["abierta"] and estado["resultado"]
	assert estado["rondas"] and all(ronda["decidida_por"] == "automatico" for ronda in estado["rondas"])
	assert len(estado["rondas"]) <= conflictos.MAX_RONDAS_DIRIGIDAS
	assert any(h.tipo == "batalla" for h in p.historia)


def test_retirarse_de_una_batalla_dirigida_la_cierra(contenido):
	mundo, a, _b, cb, _ejercito = _batalla_dirigida(contenido)
	batalla = conflictos.batalla_en_curso(mundo, a.id)[0]["id"]
	assert conflictos.ORDENES["decidir_ronda"](mundo, {"faccion": a.id, "batalla": batalla, "postura": "retirarse"}).ok
	estado = conflictos.estado_batalla(mundo, batalla)
	assert not estado["abierta"] and estado["resultado"] == "atacante_se_retira" and cb.faccion != a.id


def test_sin_tactica_la_batalla_se_resuelve_como_siempre(contenido):
	mundo, a, _b, _cb, _ejercito = _batalla_dirigida(contenido, tactica=False)
	assert conflictos.batalla_en_curso(mundo, a.id) == []
	assert not mundo.partida.banderas.get("batallas")


def test_el_estado_de_la_batalla_dirigida_se_guarda(contenido, tmp_path):
	mundo, a, _b, _cb, _ejercito = _batalla_dirigida(contenido)
	persistencia.guardar(mundo.partida, "batalla", tmp_path)
	cargada = persistencia.cargar("batalla", tmp_path)
	assert cargada.banderas["batallas"] == mundo.partida.banderas["batallas"]
