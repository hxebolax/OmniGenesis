"""Pruebas de los componentes descargables, sin red."""

from __future__ import annotations

import json

import pytest

from omnigenesis.nucleo import cifrado
from omnigenesis.servicios import componentes as K
from omnigenesis.servicios.actualizador import ErrorActualizacion

from .ayudas_servicios import CLAVES, ServidorFalso, crear_zip, manifiesto_firmado, sha

BASE = "https://ejemplo.test/componentes/"
URL = BASE + "componentes.json"


def _entrada(identificador: str, tipo: str, paquete: bytes, version: int = 1, **extra) -> dict:
	archivo = f"{identificador}_{version}.zip"
	entrada = {"id": identificador, "tipo": tipo, "nombre": f"Nombre de {identificador}", "nombres": {"en": f"Name of {identificador}"},
		"descripcion": "Descripción.", "descripciones": {"en": "Description."}, "version": version, "file": archivo,
		"sha256": sha(paquete), "size": len(paquete), "url": BASE + archivo,
		"novedades": [{"version": v, "texto": f"Cambios de la {v}.", "textos": {"en": f"Changes in {v}."}} for v in range(1, version + 1)]}
	entrada.update(extra)
	return entrada


def _catalogo(*entradas: dict) -> bytes:
	return manifiesto_firmado({"formato": 1, "componentes": list(entradas)})


@pytest.fixture
def gestor(tmp_path) -> K.Gestor:
	(tmp_path / "data").mkdir()
	return K.Gestor(tmp_path / "data", tmp_path / "usuario", compilado=False)


def test_catalogo_firmado_se_lee_y_el_manipulado_no():
	pack = crear_zip({"data/sonidos/retro/pack.json": b"{}"})
	bueno = _catalogo(_entrada("sonidos-retro", "sonidos", pack), {"id": "roto"}, _entrada("mal tipo", "sonidos", pack),
		_entrada("x-raro", "ejecutable", pack))
	lista = K.interpretar(json.loads(bueno), URL, CLAVES)
	assert [c.id for c in lista] == ["sonidos-retro"]
	assert lista[0].nombre_en("en") == "Name of sonidos-retro" and lista[0].nombre_en("es") == "Nombre de sonidos-retro"
	assert lista[0].descripcion_en("pt") == "Description."
	manipulado = json.loads(bueno)
	manipulado["componentes"][0]["sha256"] = "0" * 64
	with pytest.raises(ErrorActualizacion, match="firmado"):
		K.interpretar(manipulado, URL, CLAVES)
	with pytest.raises(ErrorActualizacion, match="firmado"):
		K.catalogo("personalizada", "https://ejemplo.test/version.json", ServidorFalso({URL: json.dumps({"componentes": []}).encode()}), CLAVES)


def test_url_del_catalogo():
	assert K.url_catalogo("github").endswith("/releases/download/componentes/componentes.json")
	assert K.url_catalogo("personalizada", "https://ejemplo.test/version.json") == URL
	with pytest.raises(ErrorActualizacion):
		K.url_catalogo("personalizada", "http://ejemplo.test/version.json")


def test_instalar_actualizar_y_desinstalar(gestor):
	v1 = crear_zip({"data/sonidos/retro/pack.json": b'{"nombre": "Retro"}', "data/sonidos/retro/exito.ogg": b"uno", "data/sonidos/retro/viejo.ogg": b"sobra"})
	v2 = crear_zip({"data/sonidos/retro/pack.json": b'{"nombre": "Retro 2"}', "data/sonidos/retro/exito.ogg": b"dos"})
	(gestor.carpeta_datos / "sonidos" / "sintetico").mkdir(parents=True)
	(gestor.carpeta_datos / "sonidos" / "sintetico" / "exito.ogg").write_bytes(b"de serie")
	servidor = ServidorFalso({URL: _catalogo(_entrada("sonidos-retro", "sonidos", v1)), BASE + "sonidos-retro_1.zip": v1, BASE + "sonidos-retro_2.zip": v2})
	catalogo = K.catalogo("personalizada", "https://ejemplo.test/version.json", servidor, CLAVES)
	assert gestor.estados(catalogo)[0].estado == K.NO_INSTALADO
	resultado = gestor.instalar(catalogo[0], abrir=servidor)
	assert resultado.reinicio is False and len(resultado.archivos) == 3
	assert (gestor.carpeta_datos / "sonidos" / "retro" / "exito.ogg").read_bytes() == b"uno"
	assert gestor.estados(catalogo)[0].estado == K.INSTALADO
	assert gestor.version_instalada("sonidos-retro") == 1
	assert not list(gestor.carpeta_descargas().iterdir())

	servidor.recursos[URL] = _catalogo(_entrada("sonidos-retro", "sonidos", v2, 2))
	catalogo = K.catalogo("personalizada", "https://ejemplo.test/version.json", servidor, CLAVES)
	estado = gestor.estados(catalogo)[0]
	assert estado.estado == K.ACTUALIZABLE and estado.instalada == 1
	assert catalogo[0].novedades_desde(1, "es") == ["Cambios de la 2."]
	assert catalogo[0].novedades_desde(0, "en") == ["Changes in 2.", "Changes in 1."]
	nuevos, actualizables = gestor.pendientes(catalogo, ["sonidos"])
	assert not nuevos and len(actualizables) == 1
	assert gestor.pendientes(catalogo, ["mod"]) == ([], [])
	assert "versión nueva" in K.resumen_pendientes(nuevos, actualizables)
	hechos, fallos = gestor.actualizar_instalados(catalogo, servidor)
	assert [h.version for h in hechos] == [2] and not fallos
	assert (gestor.carpeta_datos / "sonidos" / "retro" / "exito.ogg").read_bytes() == b"dos"
	# Lo que la versión nueva ya no trae se quita.
	assert not (gestor.carpeta_datos / "sonidos" / "retro" / "viejo.ogg").exists()

	borrados = gestor.desinstalar("sonidos-retro")
	assert len(borrados) == 2
	assert not (gestor.carpeta_datos / "sonidos" / "retro").exists()
	# Lo que no era del componente sigue ahí.
	assert (gestor.carpeta_datos / "sonidos" / "sintetico" / "exito.ogg").read_bytes() == b"de serie"
	assert gestor.instalados() == {}
	with pytest.raises(ErrorActualizacion):
		gestor.desinstalar("sonidos-retro")


@pytest.mark.parametrize("archivos, enlaces", [
	({"data/sonidos/pack/a.ogg": b"1", "data/partidas/trampa.omni": b"x"}, ()),
	({"data/sonidos/pack/a.ogg": b"1", "data/config/opciones.json": b"{}"}, ()),
	({"data/sonidos/pack/a.ogg": b"1", "OmniGenesis.exe": b"MZ"}, ()),
	({"data/sonidos/pack/a.ogg": b"1", "data/sonidos/../../fuera.txt": b"x"}, ()),
	({"data/sonidos/pack/a.ogg": b"1", "data/mods/otro/mod.json": b"{}"}, ()),
	({"data/sonidos/pack/a.ogg": b"1", "data/sonidos/pack/enlace": b"C:/"}, ("data/sonidos/pack/enlace",)),
	({"data/sonidos": b"un archivo que suplanta la carpeta"}, ()),
])
def test_componente_que_escribe_fuera_de_su_carpeta_se_rechaza_entero(gestor, tmp_path, archivos, enlaces):
	paquete = crear_zip(archivos, enlaces)
	entrada = _entrada("sonidos-malo", "sonidos", paquete)
	servidor = ServidorFalso({BASE + "sonidos-malo_1.zip": paquete})
	componente = K.interpretar(json.loads(_catalogo(entrada)), URL, CLAVES)[0]
	with pytest.raises(ErrorActualizacion):
		gestor.instalar(componente, abrir=servidor)
	assert not (gestor.carpeta_datos / "sonidos" / "pack").exists()
	assert not (tmp_path / "fuera.txt").exists()
	assert gestor.instalados() == {}


def test_componente_con_hash_erroneo_no_se_instala(gestor):
	paquete = crear_zip({"data/musica/menu/gen_extra.ogg": b"musica"})
	entrada = _entrada("musica-extra", "musica", paquete)
	componente = K.interpretar(json.loads(_catalogo(entrada)), URL, CLAVES)[0]
	with pytest.raises(ErrorActualizacion, match="no coincide"):
		gestor.instalar(componente, abrir=ServidorFalso({BASE + "musica-extra_1.zip": bytes(len(paquete))}))
	assert not (gestor.carpeta_datos / "musica").exists()


def test_borra_solo_dentro_de_su_carpeta(gestor):
	(gestor.carpeta_datos / "docs" / "es").mkdir(parents=True)
	(gestor.carpeta_datos / "docs" / "es" / "viejo.html").write_text("viejo", encoding="utf-8")
	(gestor.carpeta_usuario / "config").mkdir(parents=True)
	(gestor.carpeta_usuario / "config" / "opciones.json").write_text("{}", encoding="utf-8")
	paquete = crear_zip({"data/docs/es/manual.html": b"<h1>Manual</h1>"})
	entrada = _entrada("docs-es", "documentacion", paquete, borra=["data/docs/es/viejo.html", "data/config/opciones.json", "../fuera"])
	componente = K.interpretar(json.loads(_catalogo(entrada)), URL, CLAVES)[0]
	gestor.instalar(componente, abrir=ServidorFalso({BASE + "docs-es_1.zip": paquete}))
	assert not (gestor.carpeta_datos / "docs" / "es" / "viejo.html").exists()
	assert (gestor.carpeta_usuario / "config" / "opciones.json").exists()


def test_incompatible_y_de_serie(gestor):
	paquete = crear_zip({"data/idiomas/pt/idioma.json": b'{"nombre": "Portugu\\u00eas"}'})
	futuro = K.interpretar(json.loads(_catalogo(_entrada("idioma-pt", "idioma", paquete, requiere_juego="99.0"))), URL, CLAVES)[0]
	assert gestor.estados([futuro])[0].estado == K.INCOMPATIBLE
	with pytest.raises(ErrorActualizacion, match="más nueva"):
		gestor.instalar(futuro, abrir=ServidorFalso({}))
	cifrado.escribir_json(gestor.carpeta_datos / K.ARCHIVO_DE_SERIE, {"componentes": {"idioma-en": 2}}, protegido=False)
	ingles = K.interpretar(json.loads(_catalogo(_entrada("idioma-en", "idioma", paquete, 2))), URL, CLAVES)[0]
	estado = gestor.estados([ingles])[0]
	assert estado.estado == K.INSTALADO and estado.de_serie
	with pytest.raises(ErrorActualizacion, match="viene con el juego"):
		gestor.desinstalar("idioma-en")
	assert K.reinicio_necesario("idioma") and not K.reinicio_necesario("sonidos")


def test_mod_como_componente_va_a_la_carpeta_de_mods_y_se_protege_en_compilado(tmp_path):
	(tmp_path / "data").mkdir()
	gestor = K.Gestor(tmp_path / "data", tmp_path / "usuario", compilado=True)
	manifiesto = json.dumps({"id": "cmp_mod", "nombre": "Mod de componente"}).encode()
	paquete = crear_zip({"data/mods/cmp_mod/mod.json": manifiesto, "data/mods/cmp_mod/contenido/nombres.json": b'{"formato": 1, "seccion": "nombres", "elementos": []}',
		"data/mods/cmp_mod/LEEME.txt": b"hola"})
	componente = K.interpretar(json.loads(_catalogo(_entrada("mod-cmp_mod", "mod", paquete))), URL, CLAVES)[0]
	resultado = gestor.instalar(componente, abrir=ServidorFalso({BASE + "mod-cmp_mod_1.zip": paquete}))
	assert resultado.reinicio
	carpeta = tmp_path / "usuario" / "mods" / "cmp_mod"
	assert (carpeta / "mod.omd").exists() and not (carpeta / "mod.json").exists()
	assert cifrado.leer_json(carpeta / "mod.json", exigir_protegido=True)["nombre"] == "Mod de componente"
	assert cifrado.leer_json(carpeta / "contenido" / "nombres.json", exigir_protegido=True)["seccion"] == "nombres"
	assert (carpeta / "LEEME.txt").read_bytes() == b"hola"
	# El registro de instalados también va protegido en el juego compilado.
	assert (tmp_path / "usuario" / "componentes.omd").exists()
	gestor.desinstalar("mod-cmp_mod")
	assert not carpeta.exists()
	assert (tmp_path / "usuario" / "mods").exists()


def test_de_serie_actualizado_y_desinstalado_queda_como_no_instalado(gestor):
	"""Visto en la prueba real: tras actualizar y quitar un componente de serie, volvía a salir «hay una versión nueva»."""
	cifrado.escribir_json(gestor.carpeta_datos / K.ARCHIVO_DE_SERIE, {"componentes": {"sonidos-retro": 1}}, protegido=False)
	paquete = crear_zip({"data/sonidos/retro/exito.ogg": b"nuevo"})
	dos = K.interpretar(json.loads(_catalogo(_entrada("sonidos-retro", "sonidos", paquete, 2))), URL, CLAVES)[0]
	assert gestor.estados([dos])[0].estado == K.ACTUALIZABLE
	gestor.instalar(dos, abrir=ServidorFalso({BASE + "sonidos-retro_2.zip": paquete}))
	assert gestor.estados([dos])[0].estado == K.INSTALADO
	gestor.desinstalar("sonidos-retro")
	assert not (gestor.carpeta_datos / "sonidos" / "retro" / "exito.ogg").exists()
	assert gestor.estados([dos])[0].estado == K.NO_INSTALADO and gestor.version_instalada("sonidos-retro") == 0
	gestor.instalar(dos, abrir=ServidorFalso({BASE + "sonidos-retro_2.zip": paquete}))
	assert gestor.estados([dos])[0].estado == K.INSTALADO and "sonidos-retro" not in gestor.quitados()
