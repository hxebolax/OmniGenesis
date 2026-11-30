"""Pruebas de las opciones del jugador."""

from __future__ import annotations

import threading

import pytest

from omnigenesis import config as C
from omnigenesis.nucleo import cifrado


def test_valores_de_serie_y_persistencia(tmp_path):
	cfg = C.Config(tmp_path)
	assert cfg.get("sonido.vol_maestro") == pytest.approx(0.8)
	assert cfg.poner("sonido.vol_maestro", 0.5)
	assert not cfg.poner("sonido.vol_maestro", 0.5)
	otra = C.Config(tmp_path)
	assert otra["sonido.vol_maestro"] == pytest.approx(0.5)
	# Solo se guarda lo que difiere de serie.
	guardado = cifrado.leer_json(cfg.ruta)
	assert guardado["opciones"] == {"sonido.vol_maestro": 0.5}


def test_todas_las_opciones_declaradas_son_validas():
	claves = [o.clave for o in C.OPCIONES]
	assert len(claves) == len(set(claves))
	for opcion in C.OPCIONES:
		assert opcion.seccion in C.SECCIONES, opcion.clave
		assert opcion.etiqueta
		assert C._validar(opcion, opcion.de_serie) == opcion.de_serie, opcion.clave


def test_validacion_rechaza_tipos_y_rangos(tmp_path):
	cfg = C.Config(tmp_path)
	with pytest.raises(C.ErrorConfig):
		cfg.poner("sonido.vol_maestro", 3.0)
	with pytest.raises(C.ErrorConfig):
		cfg.poner("sonido.mono", "si")
	with pytest.raises(C.ErrorConfig):
		cfg.poner("voz.detalle", "muchisimo")
	with pytest.raises(C.ErrorConfig):
		cfg.poner("no.existe", 1)
	with pytest.raises(C.ErrorConfig):
		cfg.poner_varios({"sonido.mono": True, "voz.velocidad": 99})
	# El lote fallido no ha cambiado nada.
	assert cfg.get("sonido.mono") is False


def test_archivo_corrupto_se_aparta_y_se_recupera_la_copia(tmp_path):
	cfg = C.Config(tmp_path)
	cfg.poner("voz.detalle", "mucho")
	cfg.poner("sonido.mono", True)  # este guardado deja en la copia el estado anterior (detalle = mucho)
	cfg.ruta.write_text("{esto no es json", encoding="utf-8")
	recuperada = C.Config(tmp_path)
	assert recuperada.get("voz.detalle") == "mucho"
	assert recuperada.avisos
	assert list(tmp_path.glob("*.roto"))


def test_valor_invalido_en_el_archivo_vuelve_al_de_serie(tmp_path):
	cifrado.escribir_json(tmp_path / C.ARCHIVO, {"version": 1, "opciones": {"sonido.vol_maestro": "alto", "voz.detalle": "poco", "clave.vieja": 1}}, protegido=False)
	cfg = C.Config(tmp_path)
	assert cfg.get("sonido.vol_maestro") == pytest.approx(0.8)
	assert cfg.get("voz.detalle") == "poco"
	assert any("sonido.vol_maestro" in aviso for aviso in cfg.avisos)


def test_opciones_protegidas_se_leen_igual(tmp_path):
	cifrado.escribir_json(tmp_path / C.ARCHIVO, {"version": 1, "opciones": {"voz.detalle": "poco"}}, protegido=True)
	assert (tmp_path / "opciones.omd").exists()
	assert C.Config(tmp_path).get("voz.detalle") == "poco"


def test_migracion_de_claves(tmp_path, monkeypatch):
	monkeypatch.setitem(C.MIGRACIONES, "sonido.volumen", "sonido.vol_maestro")
	cifrado.escribir_json(tmp_path / C.ARCHIVO, {"version": 1, "opciones": {"sonido.volumen": 0.25}}, protegido=False)
	assert C.Config(tmp_path).get("sonido.vol_maestro") == pytest.approx(0.25)


def test_oyentes_y_restablecer(tmp_path):
	cfg = C.Config(tmp_path)
	oidos: list[tuple[str, object]] = []
	cfg.escuchar(lambda clave, valor: oidos.append((clave, valor)), "sonido.")
	cfg.poner("voz.detalle", "poco")
	cfg.poner("sonido.mono", True)
	assert oidos == [("sonido.mono", True)]
	cambiadas = cfg.restablecer("sonido")
	assert cambiadas == ["sonido.mono"]
	assert cfg.get("voz.detalle") == "poco"
	cfg.restablecer()
	assert cfg.get("voz.detalle") == "normal"


def test_listas_devueltas_son_copias(tmp_path):
	cfg = C.Config(tmp_path)
	lista = cfg.get("mods.desactivados")
	lista.append("x")
	assert cfg.get("mods.desactivados") == ["horizontes"]


def test_atajos_sin_duplicados(tmp_path):
	cfg = C.Config(tmp_path)
	serie = [atajo.lower() for _a, _e, atajo in cfg.atajos()]
	assert len(serie) == len(set(serie))
	assert cfg.poner_atajo("guardar", "Ctrl+G") == ""
	assert cfg.atajo("guardar") == "Ctrl+G"
	# Un atajo que ya usa otra acción no se asigna y se dice cuál lo tiene.
	assert cfg.poner_atajo("cargar", "ctrl+g") == "guardar"
	assert cfg.atajo("cargar") == "Ctrl+O"
	cfg.poner_atajo("guardar", "Ctrl+S")
	assert cfg.get("teclado.atajos") == {}


def test_acceso_desde_varios_hilos(tmp_path):
	cfg = C.Config(tmp_path, guardar_sola=False)
	errores: list[Exception] = []

	def trabajar(numero: int) -> None:
		try:
			for vuelta in range(200):
				cfg.poner("voz.velocidad", (numero + vuelta) % 10)
				cfg.get("voz.velocidad")
		except Exception as error:  # noqa: BLE001
			errores.append(error)

	hilos = [threading.Thread(target=trabajar, args=(n,)) for n in range(6)]
	for hilo in hilos:
		hilo.start()
	for hilo in hilos:
		hilo.join()
	assert not errores
	assert cfg.guardar()
