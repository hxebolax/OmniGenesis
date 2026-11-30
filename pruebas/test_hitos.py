"""Pruebas de los hitos narrados: datos coherentes, sin saturar y sin repetir."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from omnigenesis.nucleo import condiciones, persistencia, rutas
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import Motor
from omnigenesis.presentacion import aplicacion, hitos
from omnigenesis.presentacion import modelo as M
from omnigenesis.presentacion.sesion import Sesion

RAIZ = Path(__file__).resolve().parent.parent
CLASES = ("momento", "seccion", "orden", "hecho", "aviso", "condicion", "crisis", "victoria", "victoria_cualquiera", "ascension", "decision", "guerra",
	"batalla", "cansancio", "plaza_perdida", "tratado_roto", "contacto", "propuesta", "tec_estado", "asentamiento_tipo", "cuenta", "amenaza",
	"traduccion", "escenario", "amenaza_natural", "basura", "sin_suministro", "propuesta_rechazada")


@pytest.fixture
def s(tmp_path):
	"""Sesión de pruebas con nombre de jugador (para las frases personalizadas)."""
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	sesion.cfg.poner("general.nombre_jugador", "Prueba")
	yield sesion
	sesion.cerrar()


def _codigo_del_nucleo() -> str:
	return "\n".join(p.read_text(encoding="utf-8") for p in (RAIZ / "omnigenesis" / "nucleo").rglob("*.py"))


def _claves_de_seccion() -> set[str]:
	texto = "\n".join(p.read_text(encoding="utf-8") for p in (RAIZ / "omnigenesis" / "presentacion").glob("vistas_*.py"))
	return set(re.findall(r'Seccion\("([a-z_]+)"', texto))


def _condiciones_de(bloque) -> list[dict]:
	planas = []
	for elemento in bloque:
		planas += elemento["todas"] if "todas" in elemento else [elemento]
	return planas


def test_cada_hito_referencia_cosas_que_existen(s):
	codigo = _codigo_del_nucleo()
	tipos_hecho = set(re.findall(r'mundo\.(?:contar|hecho)\(\s*"([a-z_]+)"', codigo))
	categorias_aviso = set(re.findall(r'mundo\.avisar\(\s*"([a-z_]+)"', codigo)) | set(re.findall(r'mundo\.contar\([^\n]*?E\.[A-Z]+,\s*"([a-z_]+)"', codigo))
	secciones = _claves_de_seccion()
	motor = s.nueva_partida("p", E.ConfigPartida(), 5)
	ordenes = set(motor.ordenes)
	crisis = set(s.contenido.de("crisis"))
	victorias = set(s.contenido.de("victorias"))
	from omnigenesis.nucleo.sistemas import dominios

	caminos = set(dominios.CAMINOS)
	problemas = []
	for entrada in hitos.frases(s):
		hito = entrada["hito"]
		clases = [c for c in CLASES if c in hito]
		if len(clases) != 1:
			problemas.append(f"{entrada['id']}: debe declarar exactamente una clase de hito, tiene {clases}")
			continue
		if entrada.get("voz") not in hitos.NOMBRES_VOZ:
			problemas.append(f"{entrada['id']}: voz desconocida {entrada.get('voz')}")
		if "hecho" in hito and hito["hecho"] not in tipos_hecho:
			problemas.append(f"{entrada['id']}: ningún sistema apunta hechos de tipo {hito['hecho']}")
		if "aviso" in hito and hito["aviso"] not in categorias_aviso:
			problemas.append(f"{entrada['id']}: ningún sistema avisa con la categoría {hito['aviso']}")
		if "seccion" in hito and hito["seccion"] not in secciones:
			problemas.append(f"{entrada['id']}: no existe la sección {hito['seccion']}")
		if "orden" in hito and hito["orden"] not in ordenes:
			problemas.append(f"{entrada['id']}: no existe la orden {hito['orden']}")
		if "crisis" in hito and not set(hito["crisis"]) <= crisis:
			problemas.append(f"{entrada['id']}: crisis desconocidas {set(hito['crisis']) - crisis}")
		if "victoria" in hito and hito["victoria"] not in victorias:
			problemas.append(f"{entrada['id']}: victoria desconocida")
		if "cuenta" in hito and hito["cuenta"] not in hitos.CUENTAS:
			problemas.append(f"{entrada['id']}: cuenta desconocida")
		if "tec_estado" in hito and hito["tec_estado"] not in E.ORDEN_TEC:
			problemas.append(f"{entrada['id']}: estado de tecnología desconocido")
		if "ascension" in hito and caminos and hito["ascension"] not in caminos:
			problemas.append(f"{entrada['id']}: camino de ascensión desconocido")
		if hito.get("contiene") and hito["contiene"] not in codigo:
			problemas.append(f"{entrada['id']}: ningún mensaje del núcleo contiene «{hito['contiene']}»")
		if "guerra" in hito and hito["guerra"] not in ("declarada", "sufrida", "civil", "ajena", "terminada"):
			problemas.append(f"{entrada['id']}: clase de guerra desconocida")
		for c in _condiciones_de(hito.get("condicion", [])):
			if c.get("tipo") not in condiciones.EVALUADORES:
				problemas.append(f"{entrada['id']}: condición desconocida {c.get('tipo')}")
			for seccion_contenido, clave in (("rasgos", "rasgo"), ("tecnologias", "tec"), ("eras", "era")):
				if clave in c and c[clave] not in s.contenido.de(seccion_contenido):
					problemas.append(f"{entrada['id']}: no existe {c[clave]} en {seccion_contenido}")
	assert not problemas, "\n".join(problemas)


def test_todas_las_secciones_tienen_explicacion(s):
	explicadas = {e["hito"]["seccion"] for e in hitos.frases(s) if "seccion" in e["hito"] and int(e["hito"].get("veces", 1)) == 1}
	assert _claves_de_seccion() <= explicadas, f"Secciones sin explicación: {sorted(_claves_de_seccion() - explicadas)}"


def test_todas_las_voces_del_reparto_tienen_frases(s):
	todas = list(s.contenido.de("narracion").values())
	for voz in hitos.NOMBRES_VOZ:
		assert sum(1 for e in todas if e.get("voz") == voz) >= 10, f"La voz {voz} tiene menos de diez frases"
	import json

	reparto = json.loads((rutas.datos() / "phonon" / "reparto_es.json").read_text(encoding="utf-8"))
	assert set(hitos.NOMBRES_VOZ) <= set(reparto["papeles"])


def test_las_frases_estan_hechas_para_oirse(s):
	for entrada in s.contenido.de("narracion").values():
		texto = entrada["texto"]
		assert 20 <= len(texto) <= 330, f"{entrada['id']}: longitud {len(texto)}"
		assert not re.search(r"[%&/#=<>]|\bF\d", texto), f"{entrada['id']}: lleva símbolos o siglas que una voz lee mal"
		for hueco in re.findall(r"\{(\w+)\}", texto):
			assert hueco in ("jugador", "pueblo", "mundo"), f"{entrada['id']}: hueco desconocido {hueco}"


def _narraciones(cosas) -> list[M.Narracion]:
	if isinstance(cosas, M.Narracion):
		return [cosas]
	if isinstance(cosas, (list, tuple)):
		return [n for cosa in cosas for n in _narraciones(cosa)]
	return []


def test_al_entrar_suena_la_primera_explicacion_y_solo_una_vez(s):
	s.nueva_partida("p", E.ConfigPartida(), 5)
	cosas = aplicacion.entrar_en_partida(s, nueva=True)
	claves = [linea[2] for n in _narraciones(cosas) for linea in n.lineas]
	assert "tutorial_inicio" in claves
	assert hitos.al_entrar(s, False) == []


def test_como_mucho_una_narracion_por_turno(s):
	s.nueva_partida("p", E.ConfigPartida(), 5)
	aplicacion.entrar_en_partida(s, nueva=True)
	oidas = []
	for _ in range(60):
		narraciones = _narraciones(aplicacion.pasar_turno(s, 1))
		assert len(narraciones) <= 1
		for n in narraciones:
			assert len(n.lineas) == 1
			oidas.append(n.lineas[0][2])
	assert oidas, "En sesenta turnos de la fase biológica debería sonar alguna frase"
	assert len(oidas) == len(set(oidas)), "Una frase de una sola vez se ha repetido"
	assert "tut_cuna" in oidas


def test_avanzar_varios_turnos_narra_solo_al_final(s):
	s.nueva_partida("p", E.ConfigPartida(), 5)
	assert len(_narraciones(aplicacion.pasar_turno(s, 10))) <= 1


def test_partida_social_narra_sin_fallos_y_explica_ordenes(s):
	motor = s.nueva_partida("p", E.ConfigPartida(), 5, era_inicio="antigua")
	aplicacion.entrar_en_partida(s, nueva=True)
	oidas = []
	for _ in range(60):
		for n in _narraciones(aplicacion.pasar_turno(s, 1)):
			oidas.append(n.lineas[0][2])
	assert oidas
	# Una orden aceptada puede traer su explicación (aquí se simula el resultado).
	s.partida.tutorial["cola"] = []
	explicacion = hitos.pendientes_tras_orden(s, {"tipo": "construir"}, None)
	assert explicacion is not None and explicacion.lineas[0][2] == "tut_primera_obra"
	assert hitos.pendientes_tras_orden(s, {"tipo": "construir"}, None) is None or hitos.pendientes_tras_orden(s, {"tipo": "construir"}, None).lineas[0][2] != "tut_primera_obra"
	assert isinstance(motor, Motor)


def test_no_se_repite_tras_guardar_y_cargar(s, tmp_path, monkeypatch):
	monkeypatch.setenv("OMNIGENESIS_DATA", str(tmp_path))
	s.nueva_partida("p", E.ConfigPartida(), 5)
	aplicacion.entrar_en_partida(s, nueva=True)
	primera = hitos.al_abrir_seccion(s, "habitats")
	assert primera is not None and primera.lineas[0][2] == "sec_habitats"
	for _ in range(8):
		aplicacion.pasar_turno(s, 1)
	narrados = list(s.partida.tutorial["narrados"])
	persistencia.guardar(s.partida, "hitos", tmp_path)
	s.motor = Motor(persistencia.cargar("hitos", tmp_path), s.contenido)
	assert s.partida.tutorial["narrados"] == narrados
	assert hitos.al_abrir_seccion(s, "habitats") is None
	assert hitos.al_entrar(s, False) == []
	nuevas = [n.lineas[0][2] for _ in range(5) for n in _narraciones(aplicacion.pasar_turno(s, 1))]
	assert not set(nuevas) & set(narrados)


def test_con_el_tutorial_desactivado_no_hay_explicaciones(s):
	s.cfg.poner("juego.tutorial", False)
	s.nueva_partida("p", E.ConfigPartida(), 5)
	cosas = aplicacion.entrar_en_partida(s, nueva=True)
	assert "tutorial_inicio" not in [linea[2] for n in _narraciones(cosas) for linea in n.lineas]
	assert hitos.al_abrir_seccion(s, "habitats") is None
	catalogo = s.contenido.de("narracion")
	for _ in range(40):
		for n in _narraciones(aplicacion.pasar_turno(s, 1)):
			assert catalogo[n.lineas[0][2]].get("grupo") not in hitos.GRUPOS_TUTORIAL


def test_con_los_hitos_desactivados_solo_queda_el_tutorial(s):
	s.cfg.poner("narracion.hitos", False)
	s.cfg.poner("narracion.consejeros", False)
	s.nueva_partida("p", E.ConfigPartida(), 5, era_inicio="antigua")
	catalogo = s.contenido.de("narracion")
	for _ in range(30):
		for n in _narraciones(aplicacion.pasar_turno(s, 1)):
			assert catalogo[n.lineas[0][2]].get("grupo") in hitos.GRUPOS_TUTORIAL
	assert hitos.saludo(s, "menu") is None


def test_saludo_personalizado_una_vez_por_sesion_y_despedida(s):
	saludo = hitos.saludo(s, "menu")
	assert saludo is not None and "{jugador}" in saludo.lineas[0][1]
	assert hitos.saludo(s, "menu") is None
	despedida = hitos.saludo(s, "salir")
	assert despedida is not None and isinstance(despedida.al_terminar(), M.Control)
	s.cfg.poner("general.nombre_jugador", "")
	assert hitos.saludo(s, "salir") is None


def test_reiniciar_el_tutorial_reactiva_las_explicaciones(s):
	s.nueva_partida("p", E.ConfigPartida(), 5)
	aplicacion.entrar_en_partida(s, nueva=True)
	assert hitos.al_abrir_seccion(s, "habitats") is not None
	assert hitos.reiniciar_tutorial(s) >= 2
	assert hitos.al_abrir_seccion(s, "habitats") is not None
	assert hitos.al_entrar(s, False)


def test_las_frases_con_huecos_son_personalizadas_y_las_demas_grabadas(s):
	assert s.huecos_de("Hola, {jugador}.") is not None
	assert s.huecos_de("Una frase sin huecos.") is None


def test_voces_del_juego_lista_todas_las_frases(s):
	menu = hitos.voces_del_juego(s)
	total = 0
	for opcion in menu.opciones:
		sub = opcion.accion()
		total += len(sub.opciones)
		sub.opciones[0].accion()
	assert total == len(s.contenido.de("narracion"))


def test_toda_frase_sin_huecos_tiene_su_voz_en_espanol(s):
	carpeta = rutas.voces() / "es"
	if not carpeta.is_dir():
		pytest.skip("Las voces en español no están generadas en este equipo")
	faltan = [e["id"] for e in s.contenido.de("narracion").values() if "{" not in e["texto"] and "[" not in e["texto"] and not (carpeta / f"{e['id']}.ogg").is_file()]
	assert not faltan, f"Faltan {len(faltan)} voces: ejecuta herramientas/generar_voces.py es. Primeras: {faltan[:8]}"


def test_en_la_interfaz_hablada_la_narracion_espera_a_que_se_pida(tmp_path):
	import pygame

	from omnigenesis.juego import arranque, interprete, menus

	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	sesion.cfg.poner("general.version_vista", "probada")
	app = arranque.preparar(sesion, pruebas=True)
	try:
		interprete.mostrar(app, [M.Mensaje("Turno 3."), M.Narracion([("Tutorial", "Una explicación de prueba.", "")], espera=True)])
		dialogo = app.cima()
		assert isinstance(dialogo, menus.Dialogo) and dialogo.en_espera
		assert "tiene algo que contarte" in app.voz.dicho[-1]
		assert "Turno 3." in " ".join(app.voz.dicho)
		app.inyectar(pygame.K_RETURN)
		assert not dialogo.en_espera and "Una explicación de prueba." in app.voz.dicho[-1]
		app.inyectar(pygame.K_RETURN)
		assert app.cima() is not dialogo
		interprete.mostrar(app, M.Narracion([("Tutorial", "Otra explicación.", "")]))
		assert "Otra explicación." in " ".join(app.voz.dicho[-2:])
	finally:
		sesion.cerrar()
