"""Pruebas del gestor de mods y de las herramientas de publicación y protección de datos."""

from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

from omnigenesis import config as C
from omnigenesis.nucleo import cifrado, datos, i18n, persistencia, rutas
from omnigenesis.nucleo import estado as E
from omnigenesis.servicios import componentes as K
from omnigenesis.servicios import firma
from omnigenesis.servicios import gestor_mods as G

from .ayudas_servicios import SEMILLA, crear_zip

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))

import cifrar_datos  # noqa: E402
import comprobar_limpio  # noqa: E402
import crear_mod_ejemplo  # noqa: E402
import publicar  # noqa: E402
import publicar_componentes  # noqa: E402

ERA = {"id": "primitiva", "nombre": "Sociedades primitivas", "orden": 2, "fase": "social", "anios_por_turno": 200}
LEY = {"id": "prueba.ley_nueva", "nombre": "Ley nueva", "ambito": "trabajo", "era_minima": "primitiva"}


def _seccion(seccion: str, elementos: list[dict]) -> bytes:
	return json.dumps({"formato": 1, "seccion": seccion, "elementos": elementos}).encode("utf-8")


def _mod_zip(identificador: str = "prueba", elementos: list[dict] | None = None, extra: dict[str, bytes] | None = None, raiz: str = "", **manifiesto) -> bytes:
	archivos = {
		f"{raiz}mod.json": json.dumps({"id": identificador, "nombre": f"Mod {identificador}", "version": "1.0", **manifiesto}).encode("utf-8"),
		f"{raiz}contenido/leyes.json": _seccion("leyes", [LEY] if elementos is None else elementos),
	}
	for nombre, contenido in (extra or {}).items():
		archivos[f"{raiz}{nombre}"] = contenido
	return crear_zip(archivos)


@pytest.fixture
def entorno(tmp_path):
	"""Contenido de serie mínimo, carpeta de mods vacía y opciones propias."""
	base = tmp_path / "base"
	base.mkdir()
	(base / "eras.json").write_bytes(_seccion("eras", [ERA]))
	mods = tmp_path / "mods"
	mods.mkdir()
	return {"base": base, "mods": mods, "cfg": C.Config(tmp_path / "config"), "tmp": tmp_path}


def _instalar(entorno, paquete: bytes, **opciones):
	ruta = entorno["tmp"] / "mod.zip"
	ruta.write_bytes(paquete)
	return G.instalar_zip(ruta, entorno["cfg"], entorno["mods"], carpeta_base=entorno["base"], **{"compilado": False, **opciones})


def _contenido(entorno) -> datos.Contenido:
	return datos.cargar(True, entorno["base"], entorno["mods"], G.desactivados(entorno["cfg"]))


def test_instalar_listar_activar_y_desinstalar(entorno):
	ficha = _instalar(entorno, _mod_zip(raiz="prueba/", extra={"idiomas/en/textos.json": b'{"textos": {"Ley nueva": "New law"}}', "LEEME.txt": b"hola"}))
	assert ficha.id == "prueba" and (entorno["mods"] / "prueba" / "contenido" / "leyes.json").exists()
	assert "prueba.ley_nueva" in _contenido(entorno).de("leyes")
	info = G.listar(entorno["cfg"], entorno["mods"], entorno["base"])[0]
	assert info.cargado and info.orden == 0 and info.secciones == {"leyes": 1} and info.idiomas == ["en"]
	assert "Mod prueba" in G.explicar(info)

	assert G.activar("prueba", False, entorno["cfg"], entorno["mods"]) == []
	# «horizontes» viene desactivado de serie; el mod de la prueba se suma a la lista.
	assert sorted(entorno["cfg"].get("mods.desactivados")) == ["horizontes", "prueba"]
	assert "prueba.ley_nueva" not in _contenido(entorno).de("leyes")
	# Desactivar no borra nada.
	assert (entorno["mods"] / "prueba" / "mod.json").exists()
	info = G.listar(entorno["cfg"], entorno["mods"], entorno["base"])[0]
	assert not info.activo and not info.cargado and info.estado() == "desactivado"
	G.activar("prueba", True, entorno["cfg"], entorno["mods"])
	assert "prueba.ley_nueva" in _contenido(entorno).de("leyes")

	G.desinstalar("prueba", entorno["cfg"], entorno["mods"])
	assert not (entorno["mods"] / "prueba").exists()
	with pytest.raises(G.ErrorMod):
		G.desinstalar("prueba", entorno["cfg"], entorno["mods"])
	with pytest.raises(G.ErrorMod):
		G.activar("prueba", True, entorno["cfg"], entorno["mods"])


@pytest.mark.parametrize("paquete, pista", [
	(_mod_zip(elementos=[{"id": "Mal Id", "nombre": 5}]), "id"),
	(_mod_zip(elementos=[{"id": "prueba.ley", "nombre": "Sin era", "ambito": "trabajo", "era_minima": "era_que_no_existe"}]), "era_que_no_existe"),
	(_mod_zip(elementos=[{"id": "prueba.ley", "nombre": "Le falta el ámbito", "era_minima": "primitiva"}]), "ambito"),
	(_mod_zip(dependencias=["no_instalado"]), "no_instalado"),
	(_mod_zip(requiere_juego="99.0"), "99.0"),
	(_mod_zip(extra={"contenido/roto.json": b"{esto no es json"}), "roto.json"),
	(_mod_zip(extra={"contenido/raro.json": _seccion("seccion_inventada", [])}), "seccion_inventada"),
	(_mod_zip(extra={"instalar.exe": b"MZ"}), ".exe"),
	(_mod_zip(extra={"contenido/guion.py": b"import os"}), ".py"),
	(_mod_zip(extra={"codigo/x.json": b"{}"}), "codigo"),
	(crear_zip({"contenido/leyes.json": _seccion("leyes", [LEY])}), "mod.json"),
	(crear_zip({"mod.json": b"[1, 2]", "contenido/leyes.json": _seccion("leyes", [LEY])}), "objeto"),
	(b"esto no es un zip", ""),
])
def test_mod_invalido_se_rechaza_con_diagnostico_y_no_cambia_nada(entorno, paquete, pista):
	"""Criterio J: un mod inválido se rechaza con diagnóstico y no corrompe la instalación ni una partida."""
	_instalar(entorno, _mod_zip("bueno", [{**LEY, "id": "bueno.ley"}]))
	partida = E.Partida(nombre="antes", semilla=5, mods_activos=_contenido(entorno).mods_activos())
	persistencia.guardar(partida, "segura", entorno["tmp"] / "partidas")
	antes = sorted(p.relative_to(entorno["mods"]).as_posix() for p in entorno["mods"].rglob("*"))
	huella_contenido = json.dumps(_contenido(entorno).secciones, sort_keys=True)

	with pytest.raises(G.ErrorMod) as error:
		_instalar(entorno, paquete)
	diagnostico = " ".join([str(error.value)] + error.value.diagnostico)
	assert pista in diagnostico

	assert sorted(p.relative_to(entorno["mods"]).as_posix() for p in entorno["mods"].rglob("*")) == antes
	assert json.dumps(_contenido(entorno).secciones, sort_keys=True) == huella_contenido
	cargada = persistencia.cargar("segura", entorno["tmp"] / "partidas")
	assert persistencia.huella(cargada) == persistencia.huella(partida)
	assert not list(rutas.cache().glob("zip_*")) and not list(rutas.cache().glob("mod_*"))


def test_zip_con_rutas_peligrosas_se_rechaza(entorno):
	paquete = crear_zip({"mod.json": b'{"id": "malo", "nombre": "Malo"}', "../../fuera.json": b"{}"})
	with pytest.raises(G.ErrorMod, match="seguro"):
		_instalar(entorno, paquete)
	assert not (entorno["tmp"] / "fuera.json").exists()
	assert not list(entorno["mods"].iterdir())


def test_actualizar_un_mod_y_fallo_al_actualizar_conserva_el_anterior(entorno):
	_instalar(entorno, _mod_zip(version="1.0"))
	_instalar(entorno, _mod_zip(elementos=[LEY, {**LEY, "id": "prueba.otra"}], version="2.0"))
	assert set(_contenido(entorno).de("leyes")) == {"prueba.ley_nueva", "prueba.otra"}
	assert _contenido(entorno).mods_activos() == ["prueba@2.0"]
	with pytest.raises(G.ErrorMod):
		_instalar(entorno, _mod_zip(elementos=[{"id": "prueba.rota"}], version="3.0"))
	assert _contenido(entorno).mods_activos() == ["prueba@2.0"]


def test_dependencias_conflictos_y_orden_se_explican(entorno):
	_instalar(entorno, _mod_zip("z_base", [{**LEY, "id": "z_base.ley"}]))
	_instalar(entorno, _mod_zip("a_extra", [{**LEY, "id": "a_extra.ley", "excluye": ["z_base.ley"]}], dependencias=["z_base"]))
	# Un mod que choca con uno activo no se instala: se dice con cuál y hay que desactivarlo antes.
	rival = _mod_zip("rival", [{**LEY, "id": "rival.ley"}], conflictos=["z_base"])
	with pytest.raises(G.ErrorMod) as error:
		_instalar(entorno, rival)
	assert any("z_base" in linea for linea in error.value.diagnostico)
	infos = {m.id: m for m in G.listar(entorno["cfg"], entorno["mods"], entorno["base"])}
	assert infos["z_base"].orden < infos["a_extra"].orden
	avisos = G.activar("z_base", False, entorno["cfg"], entorno["mods"])
	assert any("a_extra" in aviso for aviso in avisos)
	infos = {m.id: m for m in G.listar(entorno["cfg"], entorno["mods"], entorno["base"])}
	assert not infos["a_extra"].cargado and any("z_base" in e for e in infos["a_extra"].errores)
	_instalar(entorno, rival)
	assert {m.id: m for m in G.listar(entorno["cfg"], entorno["mods"], entorno["base"])}["rival"].cargado
	avisos = G.activar("z_base", True, entorno["cfg"], entorno["mods"])
	assert any("rival" in aviso for aviso in avisos)
	infos = {m.id: m for m in G.listar(entorno["cfg"], entorno["mods"], entorno["base"])}
	# Con los dos activos, el que declara el conflicto es el que no se carga, y se explica.
	assert infos["z_base"].cargado and infos["a_extra"].cargado
	assert not infos["rival"].cargado and any("z_base" in e for e in infos["rival"].errores)


def _audio_de_prueba() -> bytes:
	"""Un sonido breve y válido: el audio de un mod se comprueba al instalarlo, no vale cualquier byte."""
	import io

	import numpy as np
	import soundfile

	memoria = io.BytesIO()
	soundfile.write(memoria, (0.3 * np.sin(np.arange(4410) / 10.0)).astype(np.float32), 44100, format="OGG", subtype="VORBIS")
	return memoria.getvalue()


def test_exportar_e_importar_de_vuelta(entorno):
	audio = _audio_de_prueba()
	_instalar(entorno, _mod_zip(extra={"sonidos/exito.ogg": audio, "idiomas/en/textos.json": b'{"textos": {}}'}))
	(entorno["mods"] / "prueba" / "basura.exe").write_bytes(b"MZ")
	salida = G.exportar("prueba", entorno["tmp"] / "exportados", entorno["mods"])
	with zipfile.ZipFile(salida) as paquete:
		nombres = sorted(paquete.namelist())
	assert nombres == ["prueba/contenido/leyes.json", "prueba/idiomas/en/textos.json", "prueba/mod.json", "prueba/sonidos/exito.ogg"]
	G.desinstalar("prueba", entorno["cfg"], entorno["mods"])
	shutil.copy(salida, entorno["tmp"] / "mod.zip")
	assert G.instalar_zip(entorno["tmp"] / "mod.zip", entorno["cfg"], entorno["mods"], compilado=False, carpeta_base=entorno["base"]).id == "prueba"
	assert (entorno["mods"] / "prueba" / "sonidos" / "exito.ogg").read_bytes() == audio


def test_en_el_juego_compilado_no_valen_los_mods_escritos_a_mano(entorno):
	a_mano = _mod_zip()
	with pytest.raises(G.ErrorMod, match="editor") as error:
		_instalar(entorno, a_mano, compilado=True)
	assert any("mod.json" in linea for linea in error.value.diagnostico)
	assert not list(entorno["mods"].iterdir())
	# Guardado por el editor (protegido) sí entra.
	protegido = crear_zip({
		"mod.omd": cifrado.proteger(json.dumps({"id": "prueba", "nombre": "Protegido"}).encode("utf-8")),
		"contenido/leyes.omd": cifrado.proteger(_seccion("leyes", [LEY])),
	})
	assert _instalar(entorno, protegido, compilado=True).nombre == "Protegido"
	G.desinstalar("prueba", entorno["cfg"], entorno["mods"])
	# Y uno que llega firmado como componente se convierte al instalar.
	ficha = _instalar(entorno, a_mano, compilado=True, firmado=True)
	carpeta = entorno["mods"] / ficha.id
	assert (carpeta / "mod.omd").exists() and not (carpeta / "mod.json").exists()
	assert cifrado.leer_json(carpeta / "contenido" / "leyes.json", exigir_protegido=True)["seccion"] == "leyes"


def test_compatibilidad_de_una_partida_con_los_mods_activos():
	assert G.compatibilidad(["a@1.0", "b@2.0"], ["a@1.0", "b@2.0"]) == []
	diferencias = G.compatibilidad(["a@1.0", "b@2.0"], ["a@1.1", "c@1.0"])
	assert len(diferencias) == 3
	assert any("«b»" in d and "no está activo" in d for d in diferencias)
	assert any("«a»" in d and "1.1" in d for d in diferencias)
	assert any("«c»" in d for d in diferencias)


def test_los_mods_de_ejemplo_son_validos_y_traen_ingles(entorno):
	creados = crear_mod_ejemplo.crear(entorno["mods"])
	assert [c.name for c in creados] == ["ejemplo_leyes", "ejemplo_escenario"]
	assert (entorno["mods"] / "LEEME_mods.txt").exists() and (entorno["mods"] / "README_mods_en.txt").exists()
	infos = {m.id: m for m in G.listar(entorno["cfg"], entorno["mods"], entorno["base"])}
	# El escenario nombra la era «antigua», que este contenido mínimo no tiene: con el de verdad sí carga.
	assert infos["ejemplo_leyes"].errores == [] or all("antigua" in e for e in infos["ejemplo_leyes"].errores)
	for identificador in ("ejemplo_leyes", "ejemplo_escenario"):
		textos = cifrado.leer_json(entorno["mods"] / identificador / "idiomas" / "en" / "textos.json")["textos"]
		manifiesto = cifrado.leer_json(entorno["mods"] / identificador / "mod.json")
		assert manifiesto["nombre"] in textos and manifiesto["descripcion"] in textos
		for archivo in cifrado.archivos_de_datos(entorno["mods"] / identificador / "contenido"):
			for elemento in cifrado.leer_json(archivo)["elementos"]:
				for campo in ("nombre", "descripcion"):
					if campo in elemento:
						assert elemento[campo] in textos, f"sin traducir: {elemento[campo]}"


def test_los_mods_de_ejemplo_cargan_con_el_contenido_real():
	"""Con el contenido de serie de verdad, los dos mods de ejemplo instalados cargan sin errores propios."""
	try:
		contenido = datos.cargar(True, None, RAIZ / "data" / "mods", set())
	except datos.ErrorContenido as error:
		pytest.skip(f"El contenido de serie aún tiene errores ajenos a este bloque: {str(error)[:120]}")
	fichas = {m.id: m for m in contenido.mods}
	assert fichas["ejemplo_leyes"].errores == []
	assert fichas["ejemplo_escenario"].errores == []
	assert "ejemplo_leyes.descanso_semanal" in contenido.de("leyes")
	assert "ejemplo_escenario.pueblos_del_delta" in contenido.de("escenarios")


def test_traduccion_de_un_mod_se_carga(entorno, monkeypatch):
	crear_mod_ejemplo.crear(entorno["mods"])
	try:
		i18n.cargar("en", [entorno["mods"] / "ejemplo_leyes"])
		assert i18n.tr("Descanso semanal") == "Weekly rest"
	finally:
		i18n.cargar("es")


# --- Herramientas --------------------------------------------------------------

def _clave_de_prueba(tmp_path: Path) -> Path:
	import base64
	ruta = tmp_path / "claves" / "prueba.key"
	ruta.parent.mkdir()
	ruta.write_text(base64.b64encode(SEMILLA).decode(), encoding="ascii")
	return ruta


def test_publicar_componentes_sube_version_solo_si_cambia(entorno, tmp_path):
	crear_mod_ejemplo.crear(entorno["mods"])
	definiciones = tmp_path / "definiciones"
	(definiciones / "leyes").mkdir(parents=True)
	(definiciones / "leyes" / "componente.json").write_text(json.dumps({"id": "mod-ejemplo_leyes", "tipo": "mod", "nombre": "Leyes", "nombres": {"en": "Laws"},
		"archivos": [{"origen": str(entorno["mods"] / "ejemplo_leyes"), "destino": "data/mods/ejemplo_leyes"}]}), encoding="utf-8")
	(definiciones / "leyes" / "novedades.json").write_text(json.dumps({"texto": "Estreno.", "textos": {"en": "First release."}}), encoding="utf-8")
	salida = tmp_path / "salida"
	estado = tmp_path / "estado.json"
	clave = _clave_de_prueba(tmp_path)
	claves = (firma.publica_de(SEMILLA),)

	assert publicar_componentes.situacion(definiciones, estado) == [("mod-ejemplo_leyes", "mod", 0, True)]
	catalogo = publicar_componentes.construir(definiciones, salida, estado, clave, comprobar_clave=False)
	lista = K.interpretar(json.loads(catalogo.read_text(encoding="utf-8")), "", claves)
	assert lista[0].version == 1 and lista[0].novedades_desde(0, "en") == ["First release."]
	primero = (salida / "mod-ejemplo_leyes_1.zip").read_bytes()
	assert lista[0].tamano == len(primero)

	# Sin cambios: misma versión y no se crea otro ZIP.
	publicar_componentes.construir(definiciones, salida, estado, clave, comprobar_clave=False)
	assert publicar_componentes.situacion(definiciones, estado) == [("mod-ejemplo_leyes", "mod", 1, False)]
	assert not (salida / "mod-ejemplo_leyes_2.zip").exists()

	(entorno["mods"] / "ejemplo_leyes" / "LEEME.txt").write_text("nuevo", encoding="utf-8")
	catalogo = publicar_componentes.construir(definiciones, salida, estado, clave, comprobar_clave=False)
	lista = K.interpretar(json.loads(catalogo.read_text(encoding="utf-8")), "", claves)
	assert lista[0].version == 2 and (salida / "mod-ejemplo_leyes_2.zip").exists()
	assert "gh release upload componentes" in (salida / "comando_componentes.txt").read_text(encoding="utf-8")

	# El ZIP publicado se instala con el gestor de componentes del juego.
	gestor = K.Gestor(tmp_path / "juego" / "data", tmp_path / "juego" / "usuario", compilado=False)
	resultado = gestor.instalar_zip(lista[0], salida / "mod-ejemplo_leyes_2.zip")
	assert "data/mods/ejemplo_leyes/mod.json" in resultado.archivos

	# Una definición que escribe fuera de su carpeta no se publica.
	(definiciones / "leyes" / "componente.json").write_text(json.dumps({"id": "mod-malo", "tipo": "mod", "nombre": "Malo",
		"archivos": [{"origen": str(entorno["mods"] / "ejemplo_leyes"), "destino": "data/config"}]}), encoding="utf-8")
	with pytest.raises(publicar.ErrorPublicacion, match="fuera"):
		publicar_componentes.construir(definiciones, salida, estado, clave, comprobar_clave=False)


def test_publicar_version_firma_y_el_juego_la_acepta(tmp_path, monkeypatch):
	dist = tmp_path / "dist"
	(dist / "data" / "contenido").mkdir(parents=True)
	(dist / "OmniGenesis.exe").write_bytes(b"MZ")
	(dist / "data" / "contenido" / "eras.json").write_bytes(_seccion("eras", [ERA]))
	clave = _clave_de_prueba(tmp_path)
	monkeypatch.setattr(firma, "CLAVES_PUBLICAS", (firma.publica_de(SEMILLA),))
	ruta = publicar.publicar_version(dist, tmp_path / "salida", "9.9.9", clave)
	manifiesto = json.loads(ruta.read_text(encoding="utf-8"))
	assert firma.verificar(manifiesto) and manifiesto["version"] == "9.9.9"
	assert (tmp_path / "salida" / manifiesto["file"]).stat().st_size == manifiesto["size"]
	assert "gh release create v9.9.9" in (tmp_path / "salida" / "comando_release.txt").read_text(encoding="utf-8")
	assert publicar.main(["verificar", str(ruta)]) == 0
	manifiesto["version"] = "10.0.0"
	ruta.write_text(json.dumps(manifiesto), encoding="utf-8")
	assert publicar.main(["verificar", str(ruta)]) == 1
	# Con una clave que el juego no conoce no se publica.
	monkeypatch.setattr(firma, "CLAVES_PUBLICAS", ("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",))
	with pytest.raises(publicar.ErrorPublicacion, match="CLAVES_PUBLICAS"):
		publicar.publicar_version(dist, tmp_path / "salida", "9.9.9", clave)
	with pytest.raises(publicar.ErrorPublicacion, match="ya existe"):
		publicar.crear_clave(clave)


def test_comprobar_limpio_detecta_lo_personal_y_las_rutas(tmp_path):
	dist = tmp_path / "dist"
	(dist / "data" / "contenido").mkdir(parents=True)
	(dist / "OmniGenesis.exe").write_bytes(b"MZ binario sin rutas")
	(dist / "data" / "contenido" / "eras.json").write_bytes(b"{}")
	(dist / "data" / "partidas").mkdir()
	assert comprobar_limpio.comprobar(dist) == []
	(dist / "data" / "partidas" / "mia.omni").write_bytes(b"x")
	(dist / "data" / "config").mkdir()
	(dist / "data" / "config" / "opciones.json").write_bytes(b"{}")
	(dist / "firma_ed25519.key").write_bytes(b"secreto")
	(dist / "lib").mkdir()
	(dist / "lib" / "modulo.pyc").write_bytes(b"\x00codigo " + str(RAIZ).encode("utf-8") + b"\\omnigenesis\\x.py")
	(dist / "lib" / "otro.pyc").write_bytes(str(RAIZ).lower().replace("\\", "/").encode("utf-16-le"))
	problemas = " ".join(comprobar_limpio.comprobar(dist))
	for pista in ("data/partidas", "data/config", "firma_ed25519.key", "lib/modulo.pyc", "lib/otro.pyc"):
		assert pista in problemas
	assert comprobar_limpio.main([str(dist)]) == 1
	assert comprobar_limpio.comprobar(tmp_path / "no_existe")


def test_cifrar_datos_ida_y_vuelta(tmp_path, entorno):
	dist = tmp_path / "dist"
	(dist / "data" / "contenido" / "base").mkdir(parents=True)
	(dist / "data" / "idiomas" / "en" / "textos").mkdir(parents=True)
	(dist / "data" / "phonon").mkdir(parents=True)
	(dist / "lib" / "paquete").mkdir(parents=True)
	(dist / "data" / "sonidos" / "sintetico").mkdir(parents=True)
	(dist / "data" / "contenido" / "base" / "eras.json").write_bytes(_seccion("eras", [ERA]))
	(dist / "data" / "idiomas" / "en" / "idioma.json").write_text('{"nombre": "English", "codigo": "en"}', encoding="utf-8")
	(dist / "data" / "idiomas" / "en" / "textos" / "juego.json").write_text('{"textos": {"Hola": "Hello"}}', encoding="utf-8")
	(dist / "data" / "phonon" / "reparto_en.json").write_text('{"narrador": "voz_01"}', encoding="utf-8")
	(dist / "data" / "phonon" / "config.json").write_text('{"modelo": 1}', encoding="utf-8")
	(dist / "data" / "contenido" / "base" / "roto.json").write_text("{roto", encoding="utf-8")
	(dist / "lib" / "paquete" / "datos.json").write_text('{"de": "una biblioteca"}', encoding="utf-8")
	(dist / "data" / "sonidos" / "sintetico" / "pack.json").write_text('{"nombre": "Sintético"}', encoding="utf-8")
	crear_mod_ejemplo.crear(dist / "data" / "mods")

	hechos, problemas = cifrar_datos.proteger(dist)
	assert hechos >= 8 and len(problemas) == 1 and "roto.json" in problemas[0]
	assert (dist / "data" / "contenido" / "base" / "eras.omd").exists() and not (dist / "data" / "contenido" / "base" / "eras.json").exists()
	assert (dist / "data" / "mods" / "ejemplo_leyes" / "mod.omd").exists()
	# El reparto de voces lo lee el audio como JSON claro: no se protege.
	assert (dist / "data" / "phonon" / "reparto_en.json").exists() and not (dist / "data" / "phonon" / "reparto_en.omd").exists()
	# Lo que no es del juego no se toca.
	assert (dist / "data" / "phonon" / "config.json").exists() and (dist / "lib" / "paquete" / "datos.json").exists()
	assert (dist / "data" / "sonidos" / "sintetico" / "pack.json").exists()
	assert (dist / "data" / "mods" / "LEEME_mods.txt").exists()
	# El juego lee lo protegido igual, también exigiéndolo.
	assert cifrado.leer_json(dist / "data" / "contenido" / "base" / "eras.json", exigir_protegido=True)["seccion"] == "eras"
	(dist / "data" / "contenido" / "base" / "roto.json").unlink()
	contenido = datos.cargar(True, dist / "data" / "contenido" / "base", dist / "data" / "mods", set())
	assert "primitiva" in contenido.de("eras") and len(contenido.mods) == 2
	assert cifrar_datos.proteger(dist) == (0, [])

	hechos, problemas = cifrar_datos.descifrar(dist)
	assert hechos >= 8 and not problemas
	assert json.loads((dist / "data" / "idiomas" / "en" / "textos" / "juego.json").read_text(encoding="utf-8")) == {"textos": {"Hola": "Hello"}}
	assert not list(dist.rglob("*.omd"))
	assert cifrar_datos.main([str(tmp_path / "no_existe")]) == 1


def test_de_serie_anuncia_la_version_que_publicara_construir(entorno, tmp_path):
	"""La compilación apunta lo de serie antes de publicar los componentes: si el contenido ha cambiado
	desde la última publicación, lo que viaja dentro es ya la versión siguiente. Si no, el juego ofrecería
	descargar lo que ya trae (pasó con Horizontes en la 0.1.1)."""
	crear_mod_ejemplo.crear(entorno["mods"])
	definiciones = tmp_path / "definiciones"
	(definiciones / "leyes").mkdir(parents=True)
	(definiciones / "leyes" / "componente.json").write_text(json.dumps({"id": "mod-ejemplo_leyes", "tipo": "mod", "nombre": "Leyes",
		"archivos": [{"origen": str(entorno["mods"] / "ejemplo_leyes"), "destino": "data/mods/ejemplo_leyes"}]}), encoding="utf-8")
	salida = tmp_path / "salida"
	estado = tmp_path / "estado.json"
	clave = _clave_de_prueba(tmp_path)
	dist = tmp_path / "dist"
	(dist / "data" / "mods").mkdir(parents=True)

	def compilar() -> int:
		shutil.copytree(entorno["mods"] / "ejemplo_leyes", dist / "data" / "mods" / "ejemplo_leyes", dirs_exist_ok=True)
		ruta = publicar_componentes.de_serie(dist, definiciones, estado)
		return json.loads(ruta.read_text(encoding="utf-8"))["componentes"]["mod-ejemplo_leyes"]

	# Nunca publicado: la 1, igual que la primera publicación.
	assert compilar() == 1
	publicar_componentes.construir(definiciones, salida, estado, clave, comprobar_clave=False)
	# Sin cambios: la misma.
	assert compilar() == 1
	# Con cambios: la siguiente, y es la que construir publica después.
	(entorno["mods"] / "ejemplo_leyes" / "LEEME.txt").write_text("nuevo", encoding="utf-8")
	assert compilar() == 2
	catalogo = publicar_componentes.construir(definiciones, salida, estado, clave, comprobar_clave=False)
	lista = K.interpretar(json.loads(catalogo.read_text(encoding="utf-8")), "", (firma.publica_de(SEMILLA),))
	assert lista[0].version == 2
	assert compilar() == 2
