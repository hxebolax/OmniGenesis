"""Audio dentro de los mods: sonidos, música y voces que el mod lleva en su carpeta.

Sin tarjeta de sonido ni lector: se comprueba que los datos llegan al mezclador, al catálogo,
a la rotación de música y al narrador, y que desaparecen al desactivar el mod.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
import soundfile

from omnigenesis.audio import catalogo_sonidos, mods_audio, musica, narrador, recetas
from omnigenesis.nucleo import cifrado, datos, rutas
from omnigenesis.presentacion import aplicacion
from omnigenesis.presentacion.sesion import Sesion
from omnigenesis.servicios import gestor_mods

RAIZ = Path(__file__).resolve().parent.parent
HORIZONTES = RAIZ / "data" / "mods" / "horizontes"
ID = "modaudio"


def _tono(ruta: Path, hz: float = 440.0, segundos: float = 0.3, formato: str | None = None) -> None:
	"""Escribe un tono breve como archivo de audio."""
	ruta.parent.mkdir(parents=True, exist_ok=True)
	t = np.arange(int(44100 * segundos)) / 44100
	soundfile.write(str(ruta), (0.4 * np.sin(2 * np.pi * hz * t)).astype(np.float32), 44100, format=formato)


def _escribir(ruta: Path, dato: object) -> None:
	ruta.parent.mkdir(parents=True, exist_ok=True)
	ruta.write_text(json.dumps(dato, ensure_ascii=False), encoding="utf-8")


def crear_mod(carpeta: Path, identificador: str = ID, sonido: str = "ma_campana") -> Path:
	"""Mod mínimo con un suceso, una frase narrada, un sonido, dos pistas y una voz."""
	mod = carpeta / identificador
	_escribir(mod / "mod.json", {"id": identificador, "nombre": "Mod con audio", "version": "1.0"})
	_escribir(mod / "contenido" / "eventos.json", {"formato": 1, "seccion": "eventos", "elementos": [{
		"id": "ma_suceso", "nombre": "Suena la campana", "descripcion": "En {lugar} suena una campana nueva.", "peso": 1.0, "ambito": "asentamiento",
		"sonido": sonido, "opciones": [{"id": "o1", "texto": "Escucharla", "efectos": [], "defecto": True}, {"id": "o2", "texto": "Mandarla callar", "efectos": []}]}]})
	_escribir(mod / "contenido" / "narracion.json", {"formato": 1, "seccion": "narracion", "elementos": [
		{"id": "ma_frase", "voz": "narrador", "texto": "Esta frase la trae un mod."}]})
	_tono(mod / "sonidos" / f"{sonido}.wav")
	_escribir(mod / "sonidos" / "sonidos.json", {"sonidos": [{"id": sonido, "nombre": "Campana del mod", "descripcion": "Una campana de prueba.", "bus": "avisos"}]})
	_tono(mod / "musica" / "menu" / "pista_del_mod.wav", 220, 1.0)
	_tono(mod / "musica" / "ma_momento" / "tema.wav", 330, 1.0)
	_tono(mod / "voces" / "es" / "ma_frase.ogg", 300, 0.5)
	return mod


@pytest.fixture
def mods():
	"""Carpeta de mods de las pruebas, limpia antes y después, y sin audio de mods registrado al salir."""
	carpeta = rutas.asegurar(rutas.mods())
	for viejo in carpeta.iterdir():
		shutil.rmtree(viejo, ignore_errors=True)
	yield carpeta
	for viejo in carpeta.iterdir():
		shutil.rmtree(viejo, ignore_errors=True)
	mods_audio.registrar([])


def sesion(tmp_path) -> Sesion:
	s = Sesion(pruebas=True, carpeta_config=tmp_path)
	s.cfg.poner("mods.desactivados", [])
	s.recargar_contenido()
	return s


def test_el_sonido_de_un_mod_se_carga_y_suena_por_su_nombre(mods, tmp_path):
	crear_mod(mods)
	s = sesion(tmp_path)
	assert "ma_campana" in catalogo_sonidos.SONIDOS and "ma_campana" not in catalogo_sonidos.SONIDOS_BASE
	assert catalogo_sonidos.bus("ma_campana") == "avisos"
	s.audio.sonar("ma_campana")
	datos_sonido = s.audio.mezclador.sonidos["ma_campana"]
	assert len(datos_sonido) > 1000 and float(np.max(np.abs(datos_sonido))) > 0.01
	assert s.audio.sonidos.origen["ma_campana"] == f"mod:{ID}"
	# No forma parte de los packs: el catálogo de serie no cambia.
	assert "ma_campana" not in catalogo_sonidos.nombres()
	s.cerrar()


def test_aparece_en_aprender_los_sonidos(mods, tmp_path):
	crear_mod(mods)
	s = sesion(tmp_path)
	menu = aplicacion.aprender_sonidos(s)
	opciones = menu.opciones() if callable(menu.opciones) else menu.opciones
	grupo = next(o for o in opciones if "mods" in o.texto.lower())
	dentro = grupo.accion()
	lista = dentro.opciones() if callable(dentro.opciones) else dentro.opciones
	assert any(o.texto == "Campana del mod" and o.ayuda == "Una campana de prueba." for o in lista)
	s.cerrar()


def test_su_musica_entra_en_la_rotacion_y_define_momentos_nuevos(mods, tmp_path):
	crear_mod(mods)
	s = sesion(tmp_path)
	assert any(p.name == "pista_del_mod.wav" for p in musica.pistas("menu"))
	assert [p.name for p in musica.pistas("ma_momento")] == ["tema.wav"]
	assert "ma_momento" in mods_audio.momentos()
	s.audio.musica.poner("ma_momento")
	assert s.audio.musica.momento == "ma_momento"
	s.audio.musica.poner("momento_que_no_existe")
	assert s.audio.musica.momento == musica.RESPALDO
	s.cerrar()


def test_su_voz_se_usa_antes_que_el_lector(mods, tmp_path):
	crear_mod(mods)
	s = sesion(tmp_path)
	voz = narrador.Narrador(s.audio.voz, s.audio.mezclador, idioma="es", en_hilo=False, exigir_salida=False)
	assert voz.ruta_grabada("ma_frase").parent.parent.parent.name == ID
	antes = len(s.audio.voz.dicho)
	assert voz.decir("ma_frase", "Esta frase la trae un mod.") == "grabada"
	# El lector no la ha dicho: ha sonado la grabación del mod.
	assert len(s.audio.voz.dicho) == antes
	assert voz.decir("frase_sin_voz", "Esta otra no tiene grabación.") == "lector"
	s.cerrar()


def test_al_desactivar_el_mod_su_audio_desaparece(mods, tmp_path):
	crear_mod(mods)
	s = sesion(tmp_path)
	s.audio.sonar("ma_campana")
	s.cfg.poner("mods.desactivados", [ID])
	s.recargar_contenido()
	assert "ma_campana" not in catalogo_sonidos.SONIDOS
	assert "ma_campana" not in s.audio.mezclador.sonidos
	assert s.audio.sonar("ma_campana") is None
	assert not any(p.name == "pista_del_mod.wav" for p in musica.pistas("menu"))
	assert musica.pistas("ma_momento") == []
	assert mods_audio.ruta_voz("ma_frase", "es") is None
	assert "mods" not in catalogo_sonidos.GRUPOS
	# Y vuelve al activarlo, sin reiniciar.
	s.cfg.poner("mods.desactivados", [])
	s.recargar_contenido()
	assert "ma_campana" in catalogo_sonidos.SONIDOS
	s.cerrar()


def test_un_sonido_que_choca_con_uno_del_juego_se_ignora_con_aviso(mods, tmp_path):
	crear_mod(mods, sonido="exito")
	original = catalogo_sonidos.SONIDOS["exito"]
	s = sesion(tmp_path)
	assert catalogo_sonidos.SONIDOS["exito"] is original
	assert any("exito" in aviso and "no se sustituye" in aviso for aviso in s.contenido.avisos)
	s.audio.sonar("exito")
	assert not s.audio.sonidos.origen["exito"].startswith("mod:")
	s.cerrar()


def test_un_archivo_que_no_es_audio_hace_rechazar_el_mod(mods, tmp_path):
	mod = crear_mod(mods)
	(mod / "sonidos" / "falso.ogg").write_text("esto no es un sonido", encoding="utf-8")
	_ficha, errores = gestor_mods.validar_carpeta(mod, carpeta_mods=tmp_path / "ninguno")
	assert any("falso.ogg" in error and "audio" in error for error in errores)
	s = sesion(tmp_path)
	assert any("falso.ogg" in linea for linea in s.contenido.diagnostico)
	# Rechazado entero: ni su contenido ni su audio.
	assert "ma_suceso" not in s.contenido.de("eventos")
	assert "ma_campana" not in catalogo_sonidos.SONIDOS
	s.cerrar()


def test_el_suceso_de_un_mod_suena_con_su_sonido(mods, tmp_path):
	from omnigenesis.nucleo import estado as E
	from omnigenesis.nucleo.sistemas import eventos

	crear_mod(mods)
	s = sesion(tmp_path)
	s.nueva_partida("Prueba", E.ConfigPartida(num_rivales=1), semilla=77, era_inicio="antigua")
	jugador = s.jugador
	capital = s.partida.asentamientos[jugador.capital]
	decision = eventos.lanzar(s.mundo, jugador, s.contenido.uno("eventos", "ma_suceso"), capital)
	assert decision, "el suceso debe quedar pendiente de decisión"
	aviso = next(a for a in s.partida.avisos if a.decision == decision)
	assert s.sonido_de_aviso(aviso) == "ma_campana"
	# Sin sonido propio, el de serie de siempre.
	otro = E.Aviso(categoria="economia", prioridad=E.NORMAL)
	assert s.sonido_de_aviso(otro) == s.audio.sonido_de_aviso(otro)
	s.cerrar()


def test_la_ficha_protegida_tambien_se_lee(mods, tmp_path):
	mod = crear_mod(mods)
	ficha = json.loads((mod / "sonidos" / "sonidos.json").read_text(encoding="utf-8"))
	cifrado.escribir_json(mod / "sonidos" / "sonidos.json", ficha, protegido=True)
	assert not (mod / "sonidos" / "sonidos.json").exists()
	fichas, problemas = mods_audio.fichas_de(mod)
	assert problemas == [] and fichas[0]["nombre"] == "Campana del mod"
	assert mods_audio.validar(mod) == []


def test_exportar_e_instalar_un_mod_conserva_su_audio(mods, tmp_path):
	from omnigenesis.config import Config

	crear_mod(mods)
	config = Config(tmp_path / "cfg")
	paquete = gestor_mods.exportar(ID, tmp_path, carpeta_mods=mods) if "carpeta_mods" in gestor_mods.exportar.__code__.co_varnames else gestor_mods.exportar(ID, tmp_path)
	destino = tmp_path / "otros_mods"
	ficha = gestor_mods.instalar_zip(Path(paquete), config, destino, compilado=False)
	instalado = Path(ficha.carpeta)
	assert (instalado / "sonidos" / "ma_campana.wav").is_file()
	assert (instalado / "musica" / "ma_momento" / "tema.wav").is_file()
	assert (instalado / "voces" / "es" / "ma_frase.ogg").is_file()


def test_receta_de_sonido_reproducible_y_validada():
	receta = {"id": "p", "semilla": 5, "segundos": 0.5, "capas": [
		{"tipo": "notas", "frecuencias": [440, 660], "paso": 0.1, "duracion": 0.2, "timbre": "campana"},
		{"tipo": "ruido", "segundos": 0.3, "bajo": 500, "alto": 3000, "ritmo": 8, "vol": 0.3}]}
	uno, dos = recetas.sintetizar(receta), recetas.sintetizar(receta)
	assert np.array_equal(uno, dos) and len(uno) == 22050 and 0.3 < float(np.max(np.abs(uno))) <= 0.61
	otra = recetas.sintetizar({**receta, "semilla": 6})
	assert not np.array_equal(uno, otra)
	assert recetas.validar({"id": "x", "capas": [{"tipo": "trompeta"}]})
	assert recetas.validar({"id": "x", "segundos": 900, "capas": [{"tipo": "acorde", "frecuencias": [5]}]})
	bucle = recetas.sintetizar({"id": "b", "semilla": 1, "segundos": 2.0, "bucle": True, "capas": [{"tipo": "ruido", "segundos": 2.0, "bajo": 200, "alto": 900, "periodo": 1.0}]})
	assert len(bucle) == 88200


# --- Horizontes lleva todo su audio dentro ---------------------------------------------------

@pytest.fixture(scope="module")
def horizontes() -> datos.Contenido:
	"""Contenido del juego con Horizontes activo (y solo él)."""
	otros = {f.id for f in datos.listar_mods(HORIZONTES.parent)} - {"horizontes"}
	contenido = datos.cargar(con_mods=True, carpeta_mods=HORIZONTES.parent, desactivados=otros)
	assert not [linea for linea in contenido.diagnostico if "orizontes" in linea]
	return contenido


def _propios(contenido: datos.Contenido, seccion: str) -> list[dict]:
	return [e for i, e in sorted(contenido.de(seccion).items()) if contenido.origen.get(f"{seccion}/{i}") == "horizontes"]


def test_horizontes_su_audio_es_valido_y_esta_en_su_carpeta():
	assert mods_audio.validar(HORIZONTES) == []
	fichas, problemas = mods_audio.fichas_de(HORIZONTES)
	assert problemas == [] and 25 <= len(fichas) <= 40
	assert all(f["nombre"] != f["id"] and f["descripcion"] for f in fichas)
	recetario = json.loads((HORIZONTES / "sonidos" / "recetas.json").read_text(encoding="utf-8"))["recetas"]
	assert {r["id"] for r in recetario} == {f["id"] for f in fichas}
	assert len({r["semilla"] for r in recetario}) == len(recetario), "cada sonido debe tener su propia semilla"
	for receta in recetario:
		assert recetas.validar(receta) == []


def test_horizontes_cada_sonido_que_nombra_existe(horizontes):
	propios = {f["id"]: f for f in mods_audio.fichas_de(HORIZONTES)[0]}
	nombrados = 0
	for seccion in ("eventos", "crisis", "anomalias", "megaestructuras", "escenarios"):
		for elemento in _propios(horizontes, seccion):
			sonido = elemento.get("sonido")
			if sonido:
				nombrados += 1
				assert sonido in propios or sonido in catalogo_sonidos.SONIDOS_BASE, f"{seccion}/{elemento['id']} nombra «{sonido}»"
	assert nombrados >= 150
	# Todas las cadenas, todas las crisis y todas las megaestructuras del mod tienen sonido.
	assert all(e.get("sonido") for e in _propios(horizontes, "crisis") + _propios(horizontes, "megaestructuras"))
	for habitat in _propios(horizontes, "habitats"):
		assert propios[habitat["ambiente"]]["bucle"] and propios[habitat["ambiente"]]["bus"] == "ambiente"
	usados = {e.get("sonido") for s in ("eventos", "crisis", "anomalias", "megaestructuras", "escenarios") for e in _propios(horizontes, s)} | {h["ambiente"] for h in _propios(horizontes, "habitats")}
	assert set(propios) <= usados, f"sonidos del mod sin usar: {sorted(set(propios) - usados)}"


def test_horizontes_cada_escenario_y_crisis_con_musica_tiene_pista(horizontes):
	con_musica = [e for e in _propios(horizontes, "escenarios") + _propios(horizontes, "crisis") if e.get("musica")]
	assert len(con_musica) >= 14
	for elemento in con_musica:
		pistas = list((HORIZONTES / "musica" / elemento["musica"]).glob("*.ogg"))
		assert pistas, f"{elemento['id']} pide la música «{elemento['musica']}» y no hay pista"
	assert all(e.get("musica") for e in _propios(horizontes, "crisis") if e.get("fin_de_era"))


def test_horizontes_cada_frase_narrada_tiene_su_voz_en_los_dos_idiomas(horizontes):
	frases = _propios(horizontes, "narracion")
	assert 80 <= len(frases) <= 130
	ingles = json.loads((HORIZONTES / "idiomas" / "en" / "textos.json").read_text(encoding="utf-8"))["textos"]
	papeles = set(narrador.PAPELES) | set(json.loads((HORIZONTES / "voces" / "reparto_es.json").read_text(encoding="utf-8"))["papeles"])
	for frase in frases:
		assert frase["voz"] in papeles, f"{frase['id']}: voz desconocida «{frase['voz']}»"
		assert frase["texto"] in ingles and ingles[frase["texto"]] != frase["texto"]
		if "{" in frase["texto"] or "[" in frase["texto"]:
			continue
		for idioma in ("es", "en"):
			archivo = HORIZONTES / "voces" / idioma / f"{frase['id']}.ogg"
			assert archivo.is_file(), f"falta la voz {idioma} de {frase['id']}"
			assert archivo.stat().st_size > 3000


def test_horizontes_sus_hitos_son_validos_y_saltan(horizontes, tmp_path):
	from omnigenesis.nucleo import condiciones
	from omnigenesis.nucleo import estado as E
	from omnigenesis.nucleo.simulacion import Motor

	motor = Motor(E.Partida(semilla=3, fase="social"), horizontes)
	con_hito = [f for f in _propios(horizontes, "narracion") if "hito" in f]
	assert len(con_hito) >= 60
	for frase in con_hito:
		hito = frase["hito"]
		for condicion in hito.get("condicion", []):
			assert condicion["tipo"] in condiciones.EVALUADORES, f"{frase['id']}: condición desconocida"
			if condicion["tipo"] == "tec":
				assert condicion["tec"] in horizontes.de("tecnologias")
			if condicion["tipo"] == "megaestructura":
				assert all(t in horizontes.de("megaestructuras") for t in condicion["tipos"])
			if condicion["tipo"] == "flujo_min":
				assert condicion["recurso"] in horizontes.de("recursos")
		for crisis in hito.get("crisis", []):
			assert crisis in horizontes.de("crisis")
	# Las banderas de las cadenas que esperan los hitos son las que dejan sus sucesos.
	banderas = {op["clave"] for e in _propios(horizontes, "eventos") for o in e.get("opciones", []) for op in o.get("efectos", []) if op.get("op") == "bandera"}
	esperadas = {c["clave"] for f in con_hito for c in f["hito"].get("condicion", []) if c["tipo"] == "bandera"}
	assert len(esperadas) == 24 and esperadas <= banderas
	# Y un hito de cadena salta de verdad cuando la facción tiene la bandera.
	from omnigenesis.nucleo import comun
	faccion = comun.crear_faccion(motor.mundo, es_jugador=True)
	apertura = next(f for f in con_hito if f["id"] == "hz_c1_abre")
	assert not condiciones.cumple(motor.mundo, faccion, apertura["hito"]["condicion"])
	faccion.banderas["hz_c1_1"] = True
	assert condiciones.cumple(motor.mundo, faccion, apertura["hito"]["condicion"])


def test_horizontes_desactivado_no_carga_nada_de_su_audio(tmp_path):
	mods_audio.registrar([])
	assert not [n for n in catalogo_sonidos.SONIDOS if n.startswith("hz_")]
	assert musica.pistas("hz_fin_de_era") == []
	assert mods_audio.ruta_voz("hz_bienvenida", "es") is None
	try:
		avisos = mods_audio.registrar([("horizontes", HORIZONTES)])
		assert avisos == []
		assert len([n for n in catalogo_sonidos.SONIDOS if n.startswith("hz_")]) >= 25
		assert len(musica.pistas("hz_fin_de_era")) == 2
		assert mods_audio.reparto("es") == {"hz_caminante": "diplomatico"}
		assert mods_audio.nombres_de_papeles() == {"hz_caminante": "La caminante"}
	finally:
		mods_audio.registrar([])


def test_horizontes_pesa_menos_de_sesenta_megas():
	total = sum(a.stat().st_size for a in HORIZONTES.rglob("*") if a.is_file())
	assert total < 60 * 1024 * 1024


def test_proteger_los_datos_no_estropea_el_audio_del_mod(mods, tmp_path):
	import sys

	sys.path.insert(0, str(RAIZ / "herramientas"))
	import cifrar_datos

	dist = tmp_path / "dist"
	mod = crear_mod(dist / "data" / "mods")
	_escribir(mod / "voces" / "reparto_es.json", {"papeles": {"ma_voz": "cronista"}, "nombres": {"ma_voz": "La voz del mod"}})
	_escribir(mod / "sonidos" / "recetas.json", {"recetas": []})
	_escribir(mod / "musica" / "estilos.json", {"momentos": {}})
	_escribir(mod / "voces" / "es" / "_marcas.json", {})
	cifrar_datos.proteger(dist)
	assert (mod / "sonidos" / "sonidos.omd").is_file() and not (mod / "sonidos" / "sonidos.json").exists()
	assert (mod / "sonidos" / "ma_campana.wav").is_file()
	assert mods_audio.validar(mod) == []
	try:
		assert mods_audio.registrar([(ID, mod)]) == []
		assert catalogo_sonidos.SONIDOS["ma_campana"].nombre == "Campana del mod"
		assert mods_audio.reparto("es") == {"ma_voz": "cronista"}
		assert mods_audio.nombres_de_papeles() == {"ma_voz": "La voz del mod"}
	finally:
		mods_audio.registrar([])


def test_la_herramienta_de_voces_lee_la_narracion_y_la_traduccion_del_mod(mods):
	import sys

	sys.path.insert(0, str(RAIZ / "herramientas"))
	import generar_voces

	mod = crear_mod(mods)
	_escribir(mod / "idiomas" / "en" / "textos.json", {"textos": {"Esta frase la trae un mod.": "A mod brings this line."}})
	_escribir(mod / "voces" / "reparto_es.json", {"papeles": {"ma_voz": "cronista"}})
	entradas = generar_voces.leer_narracion_de_mod(mod)
	assert [e["id"] for e in entradas] == ["ma_frase"]
	assert generar_voces.traducciones_de_mod(mod, "en")["Esta frase la trae un mod."] == "A mod brings this line."
	assert generar_voces.papeles_de_mod(mod, "es", {"cronista": "voz_c", "narrador": "voz_n"})["ma_voz"] == "voz_c"


def test_la_herramienta_sintetiza_sonidos_y_musica_del_mod(mods):
	import sys

	sys.path.insert(0, str(RAIZ / "herramientas"))
	import audio_de_mod

	mod = crear_mod(mods)
	_escribir(mod / "sonidos" / "recetas.json", {"recetas": [{"id": "ma_sintetico", "semilla": 3, "segundos": 0.4, "capas": [{"tipo": "barrido", "desde": 300, "hasta": 900, "segundos": 0.4}]}]})
	_escribir(mod / "musica" / "estilos.json", {"momentos": {"ma_tema": {"bpm": 120, "escala": "mayor", "raiz": 60, "progresion": [0, 3], "capas": {"colchon": 0.8}, "segundos": 6, "pistas": 1}}})
	assert audio_de_mod.generar_sonidos(mod) == 1
	assert audio_de_mod.generar_sonidos(mod) == 0, "no rehace lo que ya existe"
	assert audio_de_mod.generar_musica(mod) == 1
	assert (mod / "sonidos" / "ma_sintetico.ogg").is_file() and (mod / "musica" / "ma_tema" / "gen_ma_tema_01.ogg").is_file()
	assert mods_audio.validar(mod) == []


def test_el_editor_da_de_alta_el_sonido_que_anade(mods, tmp_path):
	from omnigenesis.editor import modelo

	mod = crear_mod(mods)
	origen = tmp_path / "Mi Sonido Nuevo.wav"
	_tono(origen)
	abierto = modelo.Mod.abrir(mod) if hasattr(modelo.Mod, "abrir") else modelo.Mod(mod)
	destino = abierto.anadir_sonido(origen)
	assert destino.name == "mi_sonido_nuevo.wav"
	fichas, problemas = mods_audio.fichas_de(mod)
	assert problemas == [] and any(f["id"] == "mi_sonido_nuevo" for f in fichas)
	choque = tmp_path / "exito.wav"
	_tono(choque)
	with pytest.raises(modelo.ErrorEditor):
		abierto.anadir_sonido(choque)
