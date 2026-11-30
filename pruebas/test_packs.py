"""Pruebas de los packs de sonidos: completos, con respaldo, igualados y con la orientación protegida."""

from __future__ import annotations

import json

import numpy as np
import pytest

from omnigenesis.audio import catalogo_sonidos as C, packs, sintesis
from omnigenesis.nucleo import rutas


@pytest.fixture(scope="module")
def base(tmp_path_factory):
	"""Carpeta de sonidos temporal con el pack sintético generado."""
	raiz = tmp_path_factory.mktemp("sonidos")
	assert packs.generar_sintetico(raiz) == len(C.nombres())
	return raiz


def _pack(base, nombre, sonidos, **ficha):
	carpeta = base / nombre
	carpeta.mkdir()
	(carpeta / "pack.json").write_text(json.dumps({"nombre": nombre, **ficha}), encoding="utf-8")
	for sonido, datos in sonidos.items():
		sintesis.escribir_ogg(carpeta / f"{sonido}.ogg", datos)
	return carpeta


def test_pack_sintetico_tiene_exactamente_el_catalogo(base):
	assert packs.comprobar(packs.DE_SERIE, base) == []
	archivos = packs.archivos_de(packs.DE_SERIE, base)
	assert set(archivos) == set(C.nombres())
	assert set(packs.niveles_de_serie(base)) == set(C.nombres())
	# Regenerar sin cambios no reescribe nada.
	assert packs.generar_sintetico(base) == 0


def test_los_packs_del_juego_estan_completos():
	"""Todos los packs que hay en data/sonidos tienen los mismos archivos: ni falta ni sobra ninguno."""
	fichas = packs.listar()
	if not fichas:
		pytest.skip("Aún no se ha generado ningún pack en data/sonidos")
	problemas = [p for ficha in fichas for p in packs.comprobar(ficha["id"])]
	assert problemas == []
	assert (rutas.sonidos() / packs.DE_SERIE / "CREDITOS.txt").is_file()


def test_comprobar_detecta_faltas_sobras_y_dobles(base):
	tono = (np.sin(np.arange(4410) / 10) * 0.3).astype(np.float32)
	carpeta = _pack(base, "roto", {"menu_ok": tono, "inventado": tono})
	sintesis.escribir_ogg(carpeta / "menu_ok.tmp.ogg", tono)
	(carpeta / "menu_ok.tmp.ogg").rename(carpeta / "menu_ok.wav.ogg")
	(carpeta / "menu_ok.wav.ogg").rename(carpeta / "error.ogg")
	import soundfile as sf
	sf.write(str(carpeta / "error.wav"), tono, sintesis.SR)
	problemas = packs.comprobar("roto", base)
	assert any("falta «menu_mover»" in p for p in problemas)
	assert any("sobra «inventado.ogg»" in p for p in problemas)
	assert any("«error» está en dos formatos" in p for p in problemas)


def test_completar_rellena_y_apunta_creditos(base):
	tono = (np.sin(np.arange(4410) / 10) * 0.3).astype(np.float32)
	carpeta = _pack(base, "parcial", {"menu_ok": tono}, licencia="CC0")
	(carpeta / "CREDITOS.txt").write_text("menu_ok.ogg: Autora, CC0.\n", encoding="utf-8")
	puestos = packs.completar("parcial", base)
	assert len(puestos) == len(C.nombres()) - 1 and "menu_ok" not in puestos
	assert packs.comprobar("parcial", base) == []
	creditos = (carpeta / "CREDITOS.txt").read_text(encoding="utf-8")
	assert creditos.startswith("menu_ok.ogg: Autora") and "menu_mover.ogg: sintetizado" in creditos
	assert packs.completar("parcial", base) == []


def test_respaldo_orientacion_e_igualado(base):
	fuerte = (np.sin(np.arange(22050) / 8) * 0.9).astype(np.float32)
	_pack(base, "grabado_prueba", {"exito": fuerte, "guia_cerca": fuerte, "dinero": fuerte}, igualar=True, volumenes={"dinero": 0.5})
	sonidos = packs.Sonidos("grabado_prueba", base)
	# Lo que trae el pack sale del pack, igualado al nivel del de serie.
	exito = sonidos.obtener("exito")
	assert sonidos.origen["exito"] == "grabado_prueba"
	nivel_serie = packs.niveles_de_serie(base)["exito"]
	assert sintesis.nivel(exito) == pytest.approx(nivel_serie, rel=0.15)
	assert sintesis.nivel(sonidos.obtener("dinero")) == pytest.approx(packs.niveles_de_serie(base)["dinero"] * 0.5, rel=0.15)
	# Lo que falta cae al sintético.
	assert sonidos.obtener("menu_mover") is not None and sonidos.origen["menu_mover"] == packs.DE_SERIE
	# Las señales de orientación no se sustituyen aunque el pack las traiga.
	guia = sonidos.obtener("guia_cerca")
	assert sonidos.origen["guia_cerca"] == packs.DE_SERIE
	assert len(guia) != len(fuerte)
	assert sonidos.obtener("no_existe") is None


def test_sin_disco_se_sintetiza_en_memoria(tmp_path):
	sonidos = packs.Sonidos("no_hay", tmp_path)
	assert sonidos.pack == packs.DE_SERIE
	datos = sonidos.obtener("error")
	assert sonidos.origen["error"] == "memoria"
	assert np.array_equal(datos, sintesis.generar("error"))


def test_listar_y_cambio_en_caliente(base):
	ids = [f["id"] for f in packs.listar(base)]
	assert ids[0] == packs.DE_SERIE and "grabado_prueba" in ids
	sonidos = packs.Sonidos(packs.DE_SERIE, base)
	assert sonidos.origen == {}
	sonidos.obtener("exito")
	sonidos.elegir("grabado_prueba")
	assert sonidos.pack == "grabado_prueba" and sonidos.origen == {}
	sonidos.obtener("exito")
	assert sonidos.origen["exito"] == "grabado_prueba"
