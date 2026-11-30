"""Pruebas de los cimientos: azar, serialización, guardado, contenido y mods."""

from __future__ import annotations

import json

import pytest

from omnigenesis.nucleo import comun, datos, persistencia, registro, serial
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.azar import Azar, derivar
from omnigenesis.nucleo.version import comparar_versiones

from .conftest import crear_faccion_con_asentamiento, crear_mundo


def test_azar_se_guarda_y_se_restaura():
	azar = Azar(7)
	azar.uniforme()
	guardado = json.loads(json.dumps(azar.estado()))
	esperado = [azar.entero(0, 1000) for _ in range(5)]
	otro = Azar(0)
	otro.restaurar(guardado)
	assert [otro.entero(0, 1000) for _ in range(5)] == esperado


def test_azar_derivado_no_depende_del_orden():
	assert derivar(1, "sis", 5).entero(0, 10**9) == derivar(1, "sis", 5).entero(0, 10**9)
	assert derivar(1, "sis", 5).entero(0, 10**9) != derivar(1, "sis", 6).entero(0, 10**9)


def test_serial_ida_y_vuelta(contenido):
	mundo = crear_mundo(contenido)
	faccion, asentamiento = crear_faccion_con_asentamiento(mundo, inventario={"alimento": 50.0})
	faccion.tecnologias["x"] = E.EstadoTec(E.TEC_CONOCIDA, 3.0)
	texto = json.dumps(serial.a_dict(mundo.partida), sort_keys=True)
	copia = serial.desde_dict(E.Partida, json.loads(texto))
	assert json.dumps(serial.a_dict(copia), sort_keys=True) == texto
	assert copia.asentamientos[asentamiento.id].cohortes.total() == pytest.approx(1000.0)
	assert isinstance(copia.facciones[faccion.id].tecnologias["x"], E.EstadoTec)


def test_guardar_cargar_y_recuperar_de_copia(contenido, tmp_path):
	mundo = crear_mundo(contenido)
	crear_faccion_con_asentamiento(mundo)
	persistencia.guardar(mundo.partida, "uno", tmp_path)
	mundo.partida.turno = 9
	ruta = persistencia.guardar(mundo.partida, "uno", tmp_path)
	assert persistencia.cargar("uno", tmp_path).turno == 9
	assert persistencia.huella(persistencia.cargar("uno", tmp_path)) == persistencia.huella(mundo.partida)
	ruta.write_bytes(b"basura")
	# La copia de seguridad es el guardado anterior: se pierde como mucho lo último.
	recuperada = persistencia.cargar("uno", tmp_path)
	assert recuperada.turno == 0
	assert recuperada.banderas.get("recuperada_de_copia")
	assert [f.ranura for f in persistencia.listar(tmp_path)] == ["uno"]


def test_inventario_no_crea_ni_pierde():
	inventario = {"madera": 10.0}
	assert not comun.pagar(inventario, {"madera": 4.0, "piedra": 1.0})
	assert inventario == {"madera": 10.0}
	assert comun.pagar(inventario, {"madera": 4.0})
	assert comun.sacar(inventario, "madera", 100.0) == pytest.approx(6.0)
	assert "madera" not in inventario
	with pytest.raises(ValueError):
		comun.meter(inventario, "madera", -1.0)


def _escribir_mod(carpeta, identificador, seccion, elementos, **manifiesto):
	mod = carpeta / identificador
	(mod / "contenido").mkdir(parents=True)
	(mod / "mod.json").write_text(json.dumps({"id": identificador, "nombre": identificador, **manifiesto}), encoding="utf-8")
	(mod / "contenido" / f"{seccion}.json").write_text(json.dumps({"formato": 1, "seccion": seccion, "elementos": elementos}), encoding="utf-8")


def test_mod_valido_sustituye_y_anade(tmp_path):
	_escribir_mod(tmp_path, "bueno", "eras", [{"id": "primitiva", "nombre": "Edad de las cuevas", "orden": 2, "fase": "social", "anios_por_turno": 100}])
	contenido = datos.cargar(carpeta_mods=tmp_path)
	assert contenido.uno("eras", "primitiva")["nombre"] == "Edad de las cuevas"
	assert contenido.origen["eras/primitiva"] == "bueno"
	assert contenido.mods_activos() == ["bueno@1.0"]


def test_mod_invalido_se_rechaza_entero_con_diagnostico(tmp_path):
	_escribir_mod(tmp_path, "malo", "eras", [
		{"id": "nueva_era", "nombre": "Vale", "orden": 20, "fase": "social", "anios_por_turno": 1},
		{"id": "Mal Id", "nombre": 5},
	])
	_escribir_mod(tmp_path, "huerfano", "eras", [], dependencias=["no_existe"])
	contenido = datos.cargar(carpeta_mods=tmp_path)
	assert "nueva_era" not in contenido.de("eras")
	assert any("malo" in linea for linea in contenido.diagnostico)
	assert any("no_existe" in linea for linea in contenido.diagnostico)
	assert contenido.mods_activos() == []


def test_orden_de_carga_respeta_dependencias(tmp_path):
	_escribir_mod(tmp_path, "a_tardio", "eras", [], dependencias=["z_base"])
	_escribir_mod(tmp_path, "z_base", "eras", [])
	orden = [f.id for f in datos.ordenar_mods(datos.listar_mods(tmp_path))]
	assert orden == ["z_base", "a_tardio"]


def test_registro_no_deja_rutas_absolutas():
	texto = registro.anonimizar('File "C:\\Users\\alguien\\proyectos\\juego\\omnigenesis\\nucleo\\datos.py", line 3 y D:\\Otra\\cosa.txt')
	assert "C:\\" not in texto and "Users" not in texto and "D:\\" not in texto
	assert "omnigenesis/nucleo/datos.py" in texto


def test_comparar_versiones():
	assert comparar_versiones("1.2.0", "1.10") == -1
	assert comparar_versiones("v2.0", "2.0.0") == 0


def test_datos_protegidos_ida_y_vuelta_y_deteccion_de_cambios(tmp_path):
	from omnigenesis.nucleo import cifrado
	ruta = cifrado.escribir_json(tmp_path / "cosa.json", {"a": [1, 2], "ñ": "sí"}, protegido=True)
	assert ruta.suffix == cifrado.EXT_PROTEGIDO
	assert b"a" * 0 == b"" and "ñ".encode() not in ruta.read_bytes()
	assert cifrado.leer_json(tmp_path / "cosa.json") == {"a": [1, 2], "ñ": "sí"}
	tocado = bytearray(ruta.read_bytes())
	tocado[-1] ^= 1
	ruta.write_bytes(bytes(tocado))
	with pytest.raises(cifrado.ErrorProteccion):
		cifrado.leer_json(ruta)
	claro = cifrado.escribir_json(tmp_path / "otra.json", {"b": 1}, protegido=False)
	with pytest.raises(cifrado.ErrorProteccion):
		cifrado.leer_json(claro, exigir_protegido=True)
