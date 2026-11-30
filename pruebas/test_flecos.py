"""Flecos de la verificación nativa: orden de carga de los mods, inicios en las últimas eras y mods que faltan."""

from __future__ import annotations

import json
import shutil

import pytest

from omnigenesis import config as configuracion
from omnigenesis.nucleo import creacion, datos, rutas
from omnigenesis.nucleo import estado as E
from omnigenesis.presentacion import aplicacion, textos
from omnigenesis.presentacion.sesion import Sesion
from omnigenesis.servicios import gestor_mods


def _mod(carpeta, identificador, dependencias=()):
	destino = carpeta / identificador
	(destino / "contenido").mkdir(parents=True)
	(destino / "mod.json").write_text(json.dumps({"id": identificador, "nombre": f"Mod {identificador}", "version": "1.0.0", "dependencias": list(dependencias)}), encoding="utf-8")
	(destino / "contenido" / "leyes.json").write_text(json.dumps({"seccion": "leyes", "elementos": [
		{"id": f"{identificador}_ley", "nombre": f"Ley de {identificador}", "descripcion": "Prueba.", "ambito": "economia", "era_minima": "antigua", "efectos": {}}]}), encoding="utf-8")


@pytest.fixture
def tres_mods(tmp_path):
	mods = tmp_path / "mods"
	_mod(mods, "alfa")
	_mod(mods, "beta")
	_mod(mods, "gamma", ["beta"])
	return mods, configuracion.Config(tmp_path / "config")


def _orden(cfg, mods):
	return [m.id for m in sorted(gestor_mods.listar(cfg, mods), key=lambda m: m.orden) if m.orden >= 0]


def test_el_orden_de_carga_se_puede_cambiar_y_se_guarda(tres_mods):
	mods, cfg = tres_mods
	assert _orden(cfg, mods) == ["alfa", "beta", "gamma"]
	movido, texto = gestor_mods.mover("beta", -1, cfg, mods)
	assert movido and "1" in texto
	assert _orden(cfg, mods) == ["beta", "alfa", "gamma"]
	assert cfg.get("mods.orden")[:2] == ["beta", "alfa"]
	movido, _texto = gestor_mods.mover("alfa", 1, cfg, mods)
	assert movido and _orden(cfg, mods) == ["beta", "gamma", "alfa"]
	# El contenido se carga en ese mismo orden.
	fichas = datos.listar_mods(mods, set())
	assert [f.id for f in datos.ordenar_mods(fichas, gestor_mods.orden_elegido(cfg))] == ["beta", "gamma", "alfa"]


def test_el_orden_respeta_las_dependencias_y_lo_explica(tres_mods):
	mods, cfg = tres_mods
	movido, texto = gestor_mods.mover("gamma", -1, cfg, mods)
	assert not movido and "depende" in texto
	movido, texto = gestor_mods.mover("alfa", -1, cfg, mods)
	assert not movido and "primero" in texto
	movido, texto = gestor_mods.mover("gamma", 1, cfg, mods)
	assert not movido and "último" in texto
	movido, texto = gestor_mods.mover("no_existe", 1, cfg, mods)
	assert not movido and texto
	# Una preferencia imposible nunca pone un mod antes que aquel del que depende.
	fichas = datos.listar_mods(mods, set())
	assert [f.id for f in datos.ordenar_mods(fichas, ["gamma", "beta", "alfa"])] == ["beta", "gamma", "alfa"]


def test_sin_orden_elegido_la_carga_es_la_de_siempre(tres_mods):
	mods, _cfg = tres_mods
	sin = [f.id for f in datos.ordenar_mods(datos.listar_mods(mods, set()))]
	assert sin == [f.id for f in datos.ordenar_mods(datos.listar_mods(mods, set()), [])] == ["alfa", "beta", "gamma"]


def test_la_pantalla_de_mods_ofrece_cargar_antes_y_despues(tmp_path):
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	try:
		vista = aplicacion.mods(sesion)
		claves = [a.clave for a in vista.acciones]
		assert "subir" in claves and "bajar" in claves
		filas = vista.filas()
		if filas:
			accion = next(a for a in vista.acciones if a.clave == "subir")
			assert accion.abrir(filas[0][0]) is not None
	finally:
		sesion.cerrar()


@pytest.mark.parametrize("era", ["intergalactica", "trascendencia"])
def test_se_puede_empezar_en_las_dos_ultimas_eras_y_jugar(era):
	contenido = datos.cargar(con_mods=False)
	assert set(creacion.ERAS_INICIO) == set(contenido.de("eras")), "todas las eras se pueden elegir como inicio"
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), 5, "tardía", era_inicio=era)
	p = motor.partida
	jugador = p.faccion_jugador()
	assert jugador.era == era and len({a.cuerpo for a in p.asentamientos_de(jugador.id)}) >= 3
	antes = sum(a.cohortes.total() for a in p.asentamientos_de(jugador.id))
	motor.avanzar(30, parar_en=99)
	assert p.turno == 30
	jugador = p.faccion_jugador()
	assert jugador is not None and motor.mundo.orden_era(jugador.era) >= motor.mundo.orden_era(era) - 1
	assert sum(a.cohortes.total() for a in p.asentamientos_de(jugador.id)) > 0.6 * antes


def test_una_partida_con_un_mod_que_ya_no_esta_dice_nombres_y_no_identificadores(tmp_path, monkeypatch):
	if not (rutas.datos() / "mods" / "ejemplo_leyes").is_dir():
		pytest.skip("No está el mod de ejemplo")
	origen = rutas.datos() / "mods" / "ejemplo_leyes"
	monkeypatch.setenv("OMNIGENESIS_DATA", str(tmp_path / "usuario"))
	shutil.copytree(origen, tmp_path / "usuario" / "mods" / "ejemplo_leyes")
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path / "cfg")
	try:
		sesion.cfg.poner("mods.desactivados", [])
		sesion.recargar_contenido()
		propias = [i for i in sesion.contenido.de("leyes") if sesion.contenido.origen.get(f"leyes/{i}") == "ejemplo_leyes"]
		assert propias
		nombre_real = sesion.contenido.de("leyes")[propias[0]]["nombre"]
		sesion.nueva_partida("con mod", E.ConfigPartida(num_rivales=1), 7, era_inicio="antigua")
		sesion.guardar("con_mod")
		assert sesion.partida.banderas["nombres_de_mods"]["elementos"][f"leyes/{propias[0]}"] == nombre_real
		sesion.cerrar_partida()
		sesion.cfg.poner("mods.desactivados", ["ejemplo_leyes"])
		sesion.recargar_contenido()
		assert propias[0] not in sesion.contenido.de("leyes")
		avisos = sesion.cargar("con_mod")
		assert avisos and "«ejemplo_leyes»" not in " ".join(avisos), avisos
		dicho = textos.nombre(sesion.contenido, "leyes", propias[0])
		assert nombre_real in dicho and "mod" in dicho and propias[0] not in dicho
		assert propias[0] not in textos.clave_legible(propias[0])
		# Lo que no se apuntó (partidas antiguas) se dice con una frase clara, sin el identificador.
		raro = textos.nombre(sesion.contenido, "leyes", "otra_cosa_rara")
		assert "mod" in raro and "otra_cosa_rara" not in raro
		sesion.cerrar_partida()
		assert textos.nombre_ausente(propias[0]) == ""
	finally:
		sesion.cerrar()
