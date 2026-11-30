"""Pruebas del actualizador, sin red: firma, descarga, extracción segura e instalador."""

from __future__ import annotations

import json

import pytest

from omnigenesis.servicios import actualizador as A
from omnigenesis.servicios import ed25519, firma, red

from .ayudas_servicios import CLAVES, SEMILLA, ServidorFalso, crear_zip, manifiesto_firmado, sha

URL = "https://ejemplo.test/descargas/version.json"
URL_ZIP = "https://ejemplo.test/descargas/OmniGenesis_v9.0.0.zip"


def _version(zip_bytes: bytes, **cambios) -> dict:
	base = {"version": "9.0.0", "file": "OmniGenesis_v9.0.0.zip", "sha256": sha(zip_bytes), "size": len(zip_bytes), "url": URL_ZIP,
		"fecha": "2026-12-01", "novedades": "Novedades en español.", "novedades_por_idioma": {"en": "News in English."}}
	base.update(cambios)
	return base


def _juego_zip(extra: dict[str, bytes] | None = None) -> bytes:
	archivos = {"OmniGenesis.exe": b"MZ nuevo", "lib/modulo.pyc": b"x" * 100, "data/contenido/base/eras.json": b"{}",
		"data/musica/menu/gen_menu_01.ogg": b"de serie"}
	archivos.update(extra or {})
	return crear_zip(archivos)


# --- Firma ---------------------------------------------------------------------

def test_ed25519_vectores_del_rfc_8032():
	privada = bytes.fromhex("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7")
	publica = bytes.fromhex("fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025")
	mensaje = bytes.fromhex("af82")
	esperada = bytes.fromhex("6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")
	assert ed25519.publica(privada) == publica
	assert ed25519.firmar(privada, mensaje) == esperada
	assert ed25519.verificar(publica, mensaje, esperada)
	assert not ed25519.verificar(publica, mensaje + b"x", esperada)
	assert not ed25519.verificar(publica, mensaje, esperada[:-1] + bytes([esperada[-1] ^ 1]))
	assert not ed25519.verificar(b"corta", mensaje, esperada)


def test_firma_canonica_no_depende_del_orden_de_las_claves():
	uno = firma.firmar({"b": 2, "a": "ñ"}, SEMILLA)
	otro = {"a": "ñ", "firma_ed25519": uno["firma_ed25519"], "b": 2}
	assert firma.verificar(otro, CLAVES)
	assert not firma.verificar(otro)  # con las claves reales del juego no vale una firma de prueba
	otro["b"] = 3
	assert not firma.verificar(otro, CLAVES)
	assert not firma.verificar({"a": 1}, CLAVES)
	assert not firma.verificar({"a": 1, "firma_ed25519": "no es base64!"}, CLAVES)
	assert not firma.verificar("texto", CLAVES)


def test_la_clave_publica_del_juego_es_valida():
	assert len(firma.CLAVES_PUBLICAS) >= 1
	import base64
	assert all(len(base64.b64decode(c)) == 32 for c in firma.CLAVES_PUBLICAS)


# --- Comprobación --------------------------------------------------------------

def test_comprobar_encuentra_version_nueva_y_traduce_novedades():
	paquete = _juego_zip()
	servidor = ServidorFalso({URL: manifiesto_firmado(_version(paquete))})
	info = A.comprobar("personalizada", URL, abrir=servidor, claves=CLAVES, version_actual="1.0.0")
	assert info is not None and info.version == "9.0.0"
	assert info.urls[0] == URL_ZIP
	assert info.novedades_en("en") == "News in English."
	assert info.novedades_en("es") == "Novedades en español."
	assert info.novedades_en("fr") == "News in English."
	assert A.comprobar("personalizada", URL, abrir=servidor, claves=CLAVES, version_actual="9.0.0") is None
	assert A.comprobar("personalizada", URL, abrir=servidor, claves=CLAVES, version_actual="10.0") is None


def test_manifiesto_sin_firma_o_manipulado_se_rechaza():
	paquete = _juego_zip()
	sin_firma = json.dumps(_version(paquete)).encode()
	with pytest.raises(A.ErrorActualizacion, match="firmada"):
		A.comprobar("personalizada", URL, abrir=ServidorFalso({URL: sin_firma}), claves=CLAVES, version_actual="1.0")
	manipulado = json.loads(manifiesto_firmado(_version(paquete)))
	manipulado["url"] = "https://malo.test/troyano.zip"
	with pytest.raises(A.ErrorActualizacion, match="firmada"):
		A.comprobar("personalizada", URL, abrir=ServidorFalso({URL: json.dumps(manipulado).encode()}), claves=CLAVES, version_actual="1.0")
	otra_clave = manifiesto_firmado(_version(paquete), bytes([7] * 32))
	with pytest.raises(A.ErrorActualizacion, match="firmada"):
		A.comprobar("personalizada", URL, abrir=ServidorFalso({URL: otra_clave}), claves=CLAVES, version_actual="1.0")


@pytest.mark.parametrize("cambios", [
	{"file": "../fuera.zip"}, {"file": "juego.exe"}, {"sha256": "abc"}, {"size": 0}, {"size": -5}, {"size": True},
	{"url": "http://sin-cifrar.test/a.zip", "file": "a b.zip"}, {"version": ""},
])
def test_manifiesto_firmado_pero_con_campos_invalidos(cambios):
	paquete = _juego_zip()
	with pytest.raises(A.ErrorActualizacion):
		A.interpretar(json.loads(manifiesto_firmado(_version(paquete, **cambios))), "", claves=CLAVES)


def test_solo_https_y_sin_credenciales():
	for mala in ("http://ejemplo.test/v.json", "ftp://ejemplo.test/v.json", "https://usuario:clave@ejemplo.test/v.json", "ejemplo.test/v.json", ""):
		with pytest.raises(red.ErrorRed):
			red.comprobar_url(mala)
	with pytest.raises(A.ErrorActualizacion):
		A.url_manifiesto("personalizada", "http://ejemplo.test/version.json")
	with pytest.raises(A.ErrorActualizacion):
		A.url_manifiesto("personalizada", "")
	assert A.url_manifiesto("github").startswith("https://github.com/")
	assert "pruebas" in A.url_manifiesto("github", canal="pruebas")
	# Los espejos que no son https se descartan sin más.
	assert A.urls_de({"url": "http://x.test/a.zip", "espejos": {"b": "https://y.test/a.zip"}}, "") == ["https://y.test/a.zip"]


def test_respuesta_demasiado_grande_o_ilegible():
	with pytest.raises(red.ErrorRed, match="grande"):
		red.leer_json(URL, ServidorFalso({URL: b" " * (red.MAX_MANIFIESTO + 10)}))
	with pytest.raises(red.ErrorRed):
		red.leer_json(URL, ServidorFalso({URL: b"<html>"}))
	with pytest.raises(red.ErrorRed):
		red.leer_json(URL, ServidorFalso({}))


# --- Descarga ------------------------------------------------------------------

def test_descarga_correcta_con_progreso(tmp_path):
	paquete = _juego_zip()
	info = A.interpretar(json.loads(manifiesto_firmado(_version(paquete))), URL, claves=CLAVES)
	avances: list[tuple[int, int]] = []
	ruta = A.descargar(info, tmp_path, lambda hecho, total: avances.append((hecho, total)), abrir=ServidorFalso({URL_ZIP: paquete}))
	assert ruta.read_bytes() == paquete
	assert avances[-1] == (len(paquete), len(paquete))
	assert not list(tmp_path.glob("*.parcial"))


def test_descarga_con_hash_erroneo_se_descarta(tmp_path):
	paquete = _juego_zip()
	info = A.interpretar(json.loads(manifiesto_firmado(_version(paquete))), URL, claves=CLAVES)
	falso = bytes(len(paquete))
	with pytest.raises(A.ErrorActualizacion, match="no coincide"):
		A.descargar(info, tmp_path, abrir=ServidorFalso({URL_ZIP: falso}))
	assert not list(tmp_path.iterdir())


def test_descarga_mas_grande_de_lo_declarado_se_corta(tmp_path):
	paquete = _juego_zip()
	info = A.interpretar(json.loads(manifiesto_firmado(_version(paquete))), URL, claves=CLAVES)
	with pytest.raises(A.ErrorActualizacion, match="grande"):
		A.descargar(info, tmp_path, abrir=ServidorFalso({URL_ZIP: paquete + b"x" * 500000}))
	assert not list(tmp_path.glob("*.zip"))


def test_descarga_cortada_se_retoma_con_range(tmp_path):
	paquete = _juego_zip({"relleno.bin": bytes(range(256)) * 400})
	info = A.interpretar(json.loads(manifiesto_firmado(_version(paquete))), URL, claves=CLAVES)
	servidor = ServidorFalso({URL_ZIP: paquete})
	servidor.cortes[URL_ZIP] = [len(paquete) // 3]
	ruta = A.descargar(info, tmp_path, abrir=servidor)
	assert ruta.read_bytes() == paquete
	assert servidor.pedidos[0] == (URL_ZIP, 0)
	assert servidor.pedidos[1] == (URL_ZIP, len(paquete) // 3)


def test_descarga_prueba_el_espejo_si_falla_la_primera(tmp_path):
	paquete = _juego_zip()
	espejo = "https://espejo.test/juego.zip"
	info = A.interpretar(json.loads(manifiesto_firmado(_version(paquete, espejos={"otro": espejo}))), URL, claves=CLAVES)
	ruta = A.descargar(info, tmp_path, abrir=ServidorFalso({espejo: paquete}))
	assert ruta.read_bytes() == paquete


def test_descarga_cancelada(tmp_path):
	paquete = _juego_zip()
	info = A.interpretar(json.loads(manifiesto_firmado(_version(paquete))), URL, claves=CLAVES)
	with pytest.raises(red.Cancelado):
		A.descargar(info, tmp_path, cancelado=lambda: True, abrir=ServidorFalso({URL_ZIP: paquete}))


# --- Extracción ----------------------------------------------------------------

def test_extraer_quita_lo_del_jugador_y_la_musica_que_no_es_de_serie(tmp_path):
	paquete = _juego_zip({"data/partidas/trampa.omni": b"x", "data/config/opciones.json": b"{}", "data/mods/intruso/mod.json": b"{}",
		"data/logs/a.log": b"x", "data/componentes.json": b"{}", "data/musica/menu/mi_cancion.ogg": b"no de serie"})
	ruta = tmp_path / "v.zip"
	ruta.write_bytes(paquete)
	nueva = A.extraer(ruta, tmp_path)
	assert (nueva / "OmniGenesis.exe").read_bytes() == b"MZ nuevo"
	assert (nueva / "data" / "musica" / "menu" / "gen_menu_01.ogg").exists()
	assert not (nueva / "data" / "musica" / "menu" / "mi_cancion.ogg").exists()
	for intocable in A.INTOCABLES:
		assert not (nueva / "data" / intocable).exists()
	assert not (nueva / "data" / "componentes.json").exists()


def test_extraer_admite_una_carpeta_raiz_unica(tmp_path):
	ruta = tmp_path / "v.zip"
	ruta.write_bytes(crear_zip({"OmniGenesis/OmniGenesis.exe": b"MZ", "OmniGenesis/lib/a.pyc": b"1"}))
	nueva = A.extraer(ruta, tmp_path)
	assert (nueva / "OmniGenesis.exe").exists() and (nueva / "lib" / "a.pyc").exists()


@pytest.mark.parametrize("archivos, enlaces", [
	({"OmniGenesis.exe": b"MZ", "../fuera.txt": b"x"}, ()),
	({"OmniGenesis.exe": b"MZ", "/absoluta.txt": b"x"}, ()),
	({"OmniGenesis.exe": b"MZ", "C:/Windows/x.dll": b"x"}, ()),
	({"OmniGenesis.exe": b"MZ", "lib\\..\\..\\fuera.txt": b"x"}, ()),
	({"OmniGenesis.exe": b"MZ", "enlace": b"C:/Windows"}, ("enlace",)),
	({"otra_cosa.txt": b"no es el juego"}, ()),
])
def test_zip_malicioso_o_ajeno_se_rechaza_entero(tmp_path, archivos, enlaces):
	ruta = tmp_path / "v.zip"
	ruta.write_bytes(crear_zip(archivos, enlaces))
	with pytest.raises(A.ErrorActualizacion):
		A.extraer(ruta, tmp_path / "trabajo")
	assert not (tmp_path / "trabajo" / "nueva").exists()
	assert not (tmp_path / "fuera.txt").exists()


def test_bomba_zip_se_rechaza(tmp_path):
	ruta = tmp_path / "v.zip"
	ruta.write_bytes(crear_zip({"OmniGenesis.exe": b"MZ", "bomba.bin": bytes(30 * 1024 * 1024)}))
	with pytest.raises(A.ErrorActualizacion):
		A.extraer(ruta, tmp_path / "trabajo")
	ruta.write_bytes(b"esto no es un zip")
	with pytest.raises(A.ErrorActualizacion, match="dañado"):
		A.extraer(ruta, tmp_path / "trabajo")


# --- Instalador ----------------------------------------------------------------

def test_instalador_respeta_lo_del_jugador_y_restaura_si_falla(tmp_path):
	programa = tmp_path / "Juego"
	nueva = tmp_path / "Juego" / "data" / "actualizacion" / "nueva"
	nueva.mkdir(parents=True)
	bat = A.escribir_instalador(nueva, programa, pid=4321, version="9.0.0")
	texto = bat.read_bytes().decode("utf-8")
	assert "\r\n" in texto
	assert 'PID eq 4321' in texto
	for intocable in A.INTOCABLES:
		assert f'"%NUEVA%\\data\\{intocable}"' in texto
	assert A.ARG_TRAS_ACTUALIZAR in texto and A.ARG_FALLIDA in texto
	assert "copia_seguridad" in texto and "restaurar" in texto
	assert texto.index("copia_seguridad") < texto.index("copiar_nueva") < texto.index(":fallo")
	# /mir solo sobre bibliotecas y contenido de serie, nunca sobre data entera.
	lineas_mir = [linea for linea in texto.splitlines() if "/mir" in linea]
	assert len(lineas_mir) == 2 and all("\\lib" in linea or "\\data\\contenido" in linea for linea in lineas_mir)


def test_instalador_rechaza_rutas_con_simbolos_y_solo_instala_compilado(tmp_path):
	with pytest.raises(A.ErrorActualizacion):
		A.escribir_instalador(tmp_path / "100%" / "nueva", tmp_path / "100%")
	assert not A.puede_instalar()
	with pytest.raises(A.ErrorActualizacion, match="código fuente"):
		A.lanzar_instalador(tmp_path / "no.bat")
	assert any("código fuente" in p for p in A.problemas_para_instalar(tmp_path, tmp_path))


def test_motivo_del_fallo_se_explica(tmp_path):
	registro = tmp_path / "actualizacion.log"
	registro.write_text("EMPIEZA\nPASO copiar_nueva\nRESULTADO copiar_nueva codigo=16\nFALLO paso=copiar_nueva codigo=16 motivo=copia\nTERMINADA mal\n", encoding="utf-8")
	assert "copiar la versión nueva" in A.motivo_del_fallo(registro)
	registro.write_text("FALLO paso=esperar_cierre codigo=0 motivo=sigue_abierto\n", encoding="utf-8")
	assert "seguía abierto" in A.motivo_del_fallo(registro)
	assert A.motivo_del_fallo(tmp_path / "no_existe.log")


def test_limpiar_no_toca_los_componentes(tmp_path):
	(tmp_path / "componentes").mkdir()
	(tmp_path / "resto.zip.parcial").write_bytes(b"x")
	(tmp_path / "nueva").mkdir()
	A.limpiar(tmp_path)
	assert [p.name for p in tmp_path.iterdir()] == ["componentes"]


def test_los_mods_de_serie_viajan_aparte_y_solo_se_ponen_al_dia_si_siguen_instalados(tmp_path):
	"""La carpeta de mods es del jugador, pero los mods que vienen con el juego deben poder actualizarse con él."""
	nueva = tmp_path / "Juego" / "data" / "actualizacion" / "nueva"
	for mod in ("horizontes", "ejemplo_leyes"):
		(nueva / "data" / "mods" / mod).mkdir(parents=True)
		(nueva / "data" / "mods" / mod / "mod.omd").write_bytes(b"x")
	(nueva / "data" / "mods" / "LEEME_mods.txt").write_text("hola", encoding="utf-8")
	A.quitar_lo_del_jugador(nueva)
	assert not (nueva / "data" / "mods").exists()
	assert sorted(p.name for p in (nueva / "data" / A.MODS_DE_SERIE).iterdir()) == ["ejemplo_leyes", "horizontes"]
	texto = A.escribir_instalador(nueva, tmp_path / "Juego", pid=1, version="9.0.0").read_bytes().decode("utf-8")
	# No se copian a ciegas con el resto: cada uno, solo si el jugador lo conserva.
	copiar = next(linea for linea in texto.splitlines() if '"%NUEVA%" "%APP%"' in linea)
	assert f'"%NUEVA%\\data\\{A.MODS_DE_SERIE}"' in copiar
	for mod in ("horizontes", "ejemplo_leyes"):
		assert f'if not exist "%APP%\\data\\mods\\{mod}" goto sin_mod_{mod}' in texto
		assert f'"%NUEVA%\\data\\{A.MODS_DE_SERIE}\\{mod}" "%APP%\\data\\mods\\{mod}" /mir' in texto
	assert not A.nombre_de_mod_seguro("mal & nombre") and not A.nombre_de_mod_seguro("..")
