"""Pruebas del narrador con un motor simulado: grabadas, caché personalizada y respaldo al lector."""

from __future__ import annotations

import json

import numpy as np
import pytest

from omnigenesis.audio import narrador, sintesis
from omnigenesis.audio.mezclador import Mezclador
from omnigenesis.audio.voz import Voz
from omnigenesis.nucleo import rutas


class MotorSimulado:
	"""Hace de ``narrador.Motor`` sin cargar nada: devuelve un tono y apunta lo pedido."""

	def __init__(self):
		self.pedidos = []

	def sintetizar(self, voz, texto):
		self.pedidos.append((voz, texto))
		return (np.sin(np.arange(24000) / 15) * 0.4).astype(np.float32), 24000


@pytest.fixture
def entorno(tmp_path, monkeypatch):
	"""Carpetas de voces y de motor temporales, con reparto en español."""
	monkeypatch.setattr(rutas, "voces", lambda: tmp_path / "voces")
	monkeypatch.setattr(rutas, "cache", lambda: tmp_path / "cache")
	motor = tmp_path / "phonon"
	(motor / "voces" / "es").mkdir(parents=True)
	(motor / "voces" / "es" / "narrador.safetensors").write_bytes(b"x")
	(motor / "reparto_es.json").write_text(json.dumps({"papeles": {"narrador": "narrador", "cronista": "voz_cronista"}}), encoding="utf-8")
	monkeypatch.setattr(narrador, "carpeta_motor", lambda: motor)
	monkeypatch.setitem(narrador._estado, "ok", None)
	monkeypatch.setitem(narrador._estado, "motivo", "")
	return tmp_path


def _narrador(motor=None):
	voz = Voz(muda=True)
	mez = Mezclador(sin_dispositivo=True)
	return narrador.Narrador(voz, mez, idioma="es", motor=motor, en_hilo=False, exigir_salida=False), voz, mez


def test_frase_grabada_suena_y_va_al_historial(entorno):
	n, voz, mez = _narrador()
	archivo = n.ruta_grabada("intro_x")
	sintesis.escribir_ogg(archivo, (np.sin(np.arange(24000) / 15) * 0.4).astype(np.float32), 24000)
	assert n.decir("intro_x", "Texto de la era.") == "grabada"
	assert len(mez.sonando("narracion")) == 1 and n.narrando()
	# Suena grabada: el lector no la repite, pero queda en el historial (y en el braille).
	assert voz.dicho == [] and list(voz.historial) == ["Texto de la era."]
	# Se remuestrea de 24 kHz a la frecuencia del mezclador.
	assert len(mez.sonando("narracion")[0].datos) == pytest.approx(44100, abs=5)


def test_sin_grabacion_ni_motor_lo_dice_el_lector(entorno):
	n, voz, mez = _narrador()
	assert not n.motor_listo()
	assert n.decir("no_hay", "Frase sin archivo.") == "lector"
	assert n.decir("saludo", "Hola, {nombre}.", huecos={"nombre": "Ana"}) == "lector"
	assert voz.dicho == ["Frase sin archivo.", "Hola, Ana."]
	assert mez.sonando("narracion") == [] and n.quedan() == 0


def test_frase_personalizada_se_genera_y_luego_sale_de_la_cache(entorno):
	motor = MotorSimulado()
	n, voz, mez = _narrador(motor)
	n.pronunciacion = {"Xoán": "Shoán"}
	primera = n.decir("saludo", "Salve, {nombre}, guía de los «{pueblo}».", papel="cronista", huecos={"nombre": "Xoán", "pueblo": "naruni"})
	assert primera == "lector" and voz.dicho == ["Salve, Xoán, guía de los «naruni»."]
	assert motor.pedidos == [("voz_cronista", "Salve, Shoán, guía de los naruni.")]
	archivos = list((entorno / "cache" / "voces").glob("*.ogg"))
	assert len(archivos) == 1
	segunda = n.decir("saludo", "Salve, {nombre}, guía de los «{pueblo}».", papel="cronista", huecos={"nombre": "Xoán", "pueblo": "naruni"})
	assert segunda == "cache" and len(motor.pedidos) == 1 and len(voz.dicho) == 1
	# Otro nombre es otra frase; otro papel, otra voz.
	assert n.decir("saludo", "Salve, {nombre}, guía de los «{pueblo}».", papel="cronista", huecos={"nombre": "Iria", "pueblo": "naruni"}) == "lector"
	assert n.ruta_cache("narrador", "Hola") != n.ruta_cache("cronista", "Hola")
	assert n.limpiar_cache() == 2


def test_narracion_desactivada_y_personalizadas_desactivadas(entorno):
	motor = MotorSimulado()
	n, voz, _mez = _narrador(motor)
	n.generar_personalizadas = False
	n.decir("saludo", "Hola, {nombre}.", huecos={"nombre": "Ana"})
	assert motor.pedidos == []
	n.activa = False
	sintesis.escribir_ogg(n.ruta_grabada("intro_x"), np.zeros(2400, dtype=np.float32) + 0.1, 24000)
	assert n.decir("intro_x", "Texto.") == "lector"
	assert voz.dicho == ["Hola, Ana.", "Texto."]


def test_precalentar_probar_voz_y_fallo_del_motor(entorno):
	motor = MotorSimulado()
	n, voz, mez = _narrador(motor)
	assert n.precalentar([("narrador", "Bienvenida, {nombre}.", {"nombre": "Ana"}), ("narrador", "Bienvenida, {nombre}.", {"nombre": "Ana"})]) == 1
	resultados = []
	assert n.probar_voz("narrador", "Me llamo Ana.", resultados.append)
	assert resultados == [True] and len(mez.sonando("narracion")) == 1

	class MotorRoto:
		def sintetizar(self, voz, texto):
			raise RuntimeError("se ha roto")

	roto, voz2, _ = _narrador(MotorRoto())
	assert roto.decir("x", "Hola, {nombre}.", huecos={"nombre": "Ana"}) == "lector"
	assert voz2.dicho == ["Hola, Ana."] and roto.quedan() == 0
	assert list((entorno / "cache" / "voces").glob("*.tmp")) == []


def test_disponible_comprueba_archivos_y_recuerda_la_prueba(entorno):
	assert not narrador.disponible("es", ejecutar=lambda orden: 0)
	assert "Faltan archivos" in narrador.motivo()
	for nombre in ("config.json", "tokenizer.json", "model.q8.gguf"):
		(entorno / "phonon" / nombre).write_bytes(b"x")
	assert not narrador.disponible("en", ejecutar=lambda orden: 0)
	assert "idioma" in narrador.motivo()
	llamadas = []

	def ejecutar(orden):
		llamadas.append(orden)
		return 3221225477

	assert not narrador.disponible("es", ejecutar=ejecutar)
	assert "cerrado de golpe" in narrador.motivo()
	# El resultado se recuerda: no se vuelve a lanzar el proceso de prueba.
	assert not narrador.disponible("es", ejecutar=ejecutar)
	assert len(llamadas) == 1 and narrador.ARG_PRUEBA in llamadas[0]
	# Si cambia el motor, la prueba se repite.
	(entorno / "phonon" / "model.q8.gguf").write_bytes(b"otro modelo")
	assert narrador.disponible("es", ejecutar=lambda orden: 0)
	assert narrador.motivo() == ""
	assert narrador.idiomas_con_voz() == ["es"]


def test_para_decir_y_limpiar():
	assert narrador.para_decir("«Hola»; mundo… fin — ya") == "Hola, mundo. fin , ya"
	assert narrador.para_decir("Ana y Anabel", {"Ana": "Aná"}) == "Aná y Anabel"
	pcm = np.concatenate([np.zeros(5000), np.full(1000, 0.2), np.zeros(9000)]).astype(np.float32)
	limpio = narrador.limpiar(pcm, 24000)
	assert len(limpio) < len(pcm) and float(np.abs(limpio).max()) == pytest.approx(0.89)
	assert narrador.huella("es", "a", "x") != narrador.huella("en", "a", "x")
