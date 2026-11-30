"""Pruebas de la ecología: clima, contaminación, regeneración, biodiversidad, pandemias y terraformación."""

from __future__ import annotations

import json
import math

import pytest

from omnigenesis.nucleo import comun, serial, universo
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import Mundo
from omnigenesis.nucleo.sistemas import ecologia

from .ayuda_vida import NATAL, con_vida, contenido_vida, pasar_turnos


def _mundo_social(semilla: int = 3, crisis: str = "ninguna") -> tuple[Mundo, E.Biosfera, E.Faccion, E.Asentamiento]:
	"""Mundo en fase social con la biosfera natal, una facción y un asentamiento en una llanura."""
	partida = E.Partida(nombre="eco", semilla=semilla, fase="social", cuerpo_natal=NATAL, sistema_natal="sis:0:0")
	partida.config.crisis = crisis
	mundo = Mundo(partida, contenido_vida())
	biosfera = universo.asegurar_biosfera(mundo, NATAL)
	region = next(h.id for h in biosfera.habitats.values() if h.medio == "terrestre")
	faccion = comun.crear_faccion(mundo, era="industrial", es_jugador=True)
	asentamiento = comun.fundar_asentamiento(mundo, faccion, region, NATAL, 5000.0, "ciudad")
	for habitat in biosfera.habitats.values():
		habitat.biodiversidad = 0.6
	return mundo, biosfera, faccion, asentamiento


def _turnos(mundo: Mundo, cuantos: int) -> None:
	for _ in range(cuantos):
		mundo.partida.turno += 1
		ecologia.turno(mundo)


def _orden(mundo, tipo, **campos):
	return ecologia.ORDENES[tipo](mundo, {"tipo": tipo, **campos})


def test_contaminacion_se_dispersa_degrada_y_se_recupera():
	mundo, biosfera, _faccion, asentamiento = _mundo_social()
	sucio = biosfera.habitats[asentamiento.region]
	vecino = biosfera.habitats[sucio.vecinos[0]]
	capacidad = ecologia.capacidad_efectiva(sucio)
	sucio.contaminacion = 1.0
	total_antes = sum(h.contaminacion for h in biosfera.habitats.values())
	_turnos(mundo, 1)
	assert vecino.contaminacion > 0.0
	assert sum(h.contaminacion for h in biosfera.habitats.values()) < total_antes
	for _ in range(25):
		sucio.contaminacion = 1.0
		_turnos(mundo, 1)
	assert sucio.degradacion > 0.5
	assert ecologia.capacidad_efectiva(sucio) < capacidad * 0.7
	assert ecologia.salud_habitat(sucio) < 0.3
	assert ecologia.efecto_salud(mundo, sucio.id) < -0.2
	assert biosfera.forzamiento > 0.1
	assert sucio.temperatura > biosfera.temperatura_media + float(contenido_vida().uno("habitats", sucio.tipo)["temperatura"]) - 2.0
	peor = sucio.degradacion
	_turnos(mundo, 150)
	assert sucio.contaminacion < 0.05 and sucio.degradacion < peor
	assert ecologia.efecto_salud(mundo, "reg:0:9:9:9") == 0.0 and ecologia.efecto_salud(mundo, "no_es_region") == 0.0


def test_renovables_se_regeneran_segun_la_salud_y_lo_no_renovable_no():
	mundo, biosfera, _faccion, asentamiento = _mundo_social()
	habitat = biosfera.habitats[asentamiento.region]
	finito = next(r for r in sorted(habitat.yacimientos) if r not in universo.RENOVABLES)
	assert "alimento" in habitat.yacimientos_max
	tope = habitat.yacimientos_max["alimento"]
	habitat.yacimientos["alimento"] = tope * 0.5
	queda = habitat.yacimientos[finito] = habitat.yacimientos[finito] * 0.5
	_turnos(mundo, 40)
	assert habitat.yacimientos["alimento"] == pytest.approx(tope, rel=0.02)
	assert habitat.yacimientos[finito] == queda
	for _ in range(60):
		# Mientras el hábitat siga degradado, lo que puede dar es menos.
		habitat.degradacion = 0.6
		_turnos(mundo, 1)
	assert habitat.yacimientos["alimento"] < tope * 0.6
	# Sobreexplotar hasta casi agotar daña el hábitat.
	sano = next(h for h in biosfera.habitats.values() if h.id != habitat.id and "alimento" in h.yacimientos_max)
	for _ in range(10):
		sano.yacimientos["alimento"] = 0.0
		_turnos(mundo, 1)
	# La sobreexplotación degrada despacio (0,004 por turno desde el ajuste de equilibrio; antes 0,02).
	assert sano.degradacion > 0.003


def test_proteger_y_restaurar():
	mundo, biosfera, faccion, asentamiento = _mundo_social()
	habitat = biosfera.habitats[asentamiento.region]
	habitat.degradacion = 0.5
	habitat.contaminacion = 0.4
	sin_materiales = _orden(mundo, "restaurar_habitat", region=habitat.id)
	assert not sin_materiales.ok and sin_materiales.huecos["cantidad"] == 8.0 and habitat.degradacion == 0.5
	comun.meter(asentamiento.inventario, "herramientas", 20.0)
	assert _orden(mundo, "restaurar_habitat", region=habitat.id).ok
	assert habitat.degradacion == pytest.approx(0.42) and habitat.contaminacion == pytest.approx(0.3)
	assert asentamiento.inventario["herramientas"] == pytest.approx(12.0)
	assert asentamiento.flujos["herramientas"]["consumido"] == pytest.approx(8.0)
	assert not _orden(mundo, "restaurar_habitat", region="reg:0:0:2:99").ok
	limpio = next(h for h in biosfera.habitats.values() if h.id != habitat.id)
	assert not _orden(mundo, "restaurar_habitat", region=limpio.id).ok
	assert _orden(mundo, "proteger_habitat", region=habitat.id).ok
	assert ecologia.esta_protegido(mundo.partida, habitat.id)
	assert not _orden(mundo, "proteger_habitat", region=habitat.id).ok
	otra = comun.crear_faccion(mundo, era="industrial")
	assert not _orden(mundo, "proteger_habitat", region=limpio.id, faccion=otra.id).ok
	habitat.contaminacion = 0.0
	gemelo = E.Habitat(id="reg:0:0:2:50", tipo=habitat.tipo, degradacion=habitat.degradacion, capacidad=100.0)
	biosfera.habitats[gemelo.id] = gemelo
	_turnos(mundo, 5)
	assert habitat.degradacion < gemelo.degradacion
	assert _orden(mundo, "proteger_habitat", region=habitat.id, proteger=False).ok
	assert not ecologia.esta_protegido(mundo.partida, habitat.id)
	assert faccion.id in {h.faccion for h in mundo.partida.historia}


def test_colapso_ecologico_en_fase_social():
	mundo, biosfera, _faccion, asentamiento = _mundo_social()
	habitat = biosfera.habitats[asentamiento.region]
	for _ in range(60):
		habitat.contaminacion = 1.2
		_turnos(mundo, 1)
	assert habitat.biodiversidad < 0.3
	assert biosfera.extinciones >= 1
	assert any("Colapso ecológico" in a.texto for a in mundo.partida.avisos)
	estado = ecologia.estado_ecologico(mundo, NATAL)
	ficha = next(h for h in estado["habitats"] if h["id"] == habitat.id)
	assert len(ficha["causas"]) >= 2 and ficha["salud"] < 0.3
	for texto, huecos in ficha["causas"] + estado["causas"]:
		assert texto.format(**huecos)
	assert ecologia.estado_ecologico(mundo, "cue:0:5:1")["habitats"] == []


def test_pandemias_dependen_del_deterioro_y_de_la_configuracion():
	def brotes(degradacion: float, crisis: str) -> int:
		mundo, biosfera, _faccion, asentamiento = _mundo_social(semilla=12, crisis=crisis)
		for _ in range(400):
			biosfera.habitats[asentamiento.region].degradacion = degradacion
			_turnos(mundo, 1)
		assert asentamiento.cohortes.total() > 0 and 0.0 <= asentamiento.salud <= 1.0
		return sum(1 for h in mundo.partida.historia if h.tipo == "epidemia")

	assert brotes(0.9, "ninguna") == 0
	sano = brotes(0.0, "muchas")
	enfermo = brotes(0.9, "muchas")
	assert enfermo > sano
	assert enfermo >= 3


def test_terraformacion_gradual_con_coste_e_incertidumbre():
	mundo, _biosfera, faccion, asentamiento = _mundo_social()
	destino = "cue:0:0:0"
	sin_tecnologia = _orden(mundo, "terraformar", cuerpo=destino, objetivo={"temperatura": 15.0})
	assert not sin_tecnologia.ok and "terraformacion" not in {k for k, v in mundo.partida.banderas.items() if v}
	faccion.modificadores["terraformacion"] = 0.5
	assert not _orden(mundo, "terraformar", cuerpo="cue:0:0:3", objetivo={"temperatura": 15.0}).ok
	assert not _orden(mundo, "terraformar", cuerpo=destino, objetivo={}).ok
	assert not _orden(mundo, "terraformar", cuerpo=destino, objetivo={"agua": 3.0}).ok
	assert not _orden(mundo, "terraformar", cuerpo="cue:0:0:99", objetivo={"agua": 0.3}).ok
	inicial = universo.cuerpo(mundo.partida, destino)
	objetivo = {"temperatura": inicial["temperatura"] - 40.0, "agua": min(1.0, inicial["agua"] + 0.2), "oxigeno": 0.2, "presion": 1.0}
	assert _orden(mundo, "terraformar", cuerpo=destino, objetivo=objetivo).ok
	# Sin materiales el programa se para y avisa una sola vez.
	_turnos(mundo, 3)
	assert universo.cuerpo(mundo.partida, destino)["temperatura"] == inicial["temperatura"]
	assert sum(1 for a in mundo.partida.avisos if "se ha detenido" in a.texto) == 1
	comun.meter(asentamiento.inventario, "maquinaria", 40.0)
	comun.meter(asentamiento.inventario, "quimicos", 60.0)
	_turnos(mundo, 5)
	a_medias = universo.cuerpo(mundo.partida, destino)
	assert inicial["temperatura"] - 6.0 < a_medias["temperatura"] < inicial["temperatura"]
	assert asentamiento.inventario["maquinaria"] == pytest.approx(20.0)
	assert asentamiento.flujos["quimicos"]["consumido"] == pytest.approx(30.0)
	comun.meter(asentamiento.inventario, "maquinaria", 1e5)
	comun.meter(asentamiento.inventario, "quimicos", 1e5)
	contenido = contenido_vida()
	antes = universo.habitabilidad(mundo.partida, contenido, destino, None)[0]
	_turnos(mundo, 400)
	final = universo.cuerpo(mundo.partida, destino)
	assert final["temperatura"] == pytest.approx(objetivo["temperatura"], abs=1.0)
	assert final["atmosfera"] == "nitrogeno_oxigeno" and final["presion"] == pytest.approx(1.0, abs=0.05)
	assert universo.habitabilidad(mundo.partida, contenido, destino, None)[0] > antes
	assert destino not in mundo.partida.banderas["terraformacion"]
	assert any("alcanzado sus objetivos" in a.texto for a in mundo.partida.avisos)
	assert any("Contratiempo" in h.texto for h in mundo.partida.historia)
	assert mundo.partida.biosferas[destino].terraformacion["esfuerzo_total"] > 0
	# Cancelar un programa propio.
	assert _orden(mundo, "terraformar", cuerpo=destino, objetivo={"temperatura": 0.0}).ok
	assert _orden(mundo, "terraformar", cuerpo=destino, cancelar=True).ok
	assert not _orden(mundo, "terraformar", cuerpo=destino, cancelar=True).ok


def test_aplicar_terraformacion_sin_esfuerzo_no_cambia_nada():
	mundo, _biosfera, _faccion, _asentamiento = _mundo_social()
	antes = universo.cuerpo(mundo.partida, "cue:0:0:0")
	resultado = ecologia.aplicar_terraformacion(mundo, "cue:0:0:0", 0.0, {"temperatura": 20.0})
	assert not resultado["completado"] and not resultado["contratiempo"]
	assert universo.cuerpo(mundo.partida, "cue:0:0:0")["temperatura"] == antes["temperatura"]
	assert ecologia.aplicar_terraformacion(mundo, "cue:0:0:0", -5.0, {})["completado"]


def test_clima_ciclico_y_perturbaciones_temporales():
	mundo, biosfera, _faccion, asentamiento = _mundo_social()
	habitat = biosfera.habitats[asentamiento.region]
	temperaturas = []
	for _ in range(16):
		_turnos(mundo, 1)
		temperaturas.append(habitat.temperatura)
	assert max(temperaturas) - min(temperaturas) == pytest.approx(3.0, abs=0.2)
	assert temperaturas[:8] == pytest.approx(temperaturas[8:], abs=1e-6)
	ecologia.perturbar(mundo, NATAL, "glaciación", 3, -14.0, -0.4)
	assert ecologia.factor_luz(mundo.partida, NATAL) == pytest.approx(0.6)
	_turnos(mundo, 1)
	assert habitat.temperatura < min(temperaturas) - 8.0
	_turnos(mundo, 3)
	assert ecologia.perturbaciones(mundo.partida, NATAL) == []
	assert ecologia.factor_luz(mundo.partida, NATAL) == 1.0
	assert habitat.temperatura > min(temperaturas) - 1.0


def test_biodiversidad_en_fase_biologica_mide_variedad():
	mundo = con_vida()
	biosfera = mundo.partida.biosfera_natal()
	pasar_turnos(mundo, 60)
	poblados = [h for h in biosfera.habitats.values() if h.biodiversidad > 0.0]
	assert poblados
	vacios = [h for h in biosfera.habitats.values() if not any(lin.poblacion.get(h.id, 0.0) > 0 for lin in biosfera.linajes.values())]
	assert all(h.biodiversidad == 0.0 for h in vacios)
	assert all(0.0 <= h.biodiversidad <= 1.0 for h in biosfera.habitats.values())


def test_ecologia_larga_estable_y_reproducible():
	def correr(semilla: int) -> str:
		mundo, biosfera, _faccion, asentamiento = _mundo_social(semilla=semilla, crisis="muchas")
		for turno in range(600):
			biosfera.habitats[asentamiento.region].contaminacion += 0.05 if turno < 300 else 0.0
			_turnos(mundo, 1)
			for habitat in biosfera.habitats.values():
				assert 0.0 <= habitat.degradacion <= 1.0 and habitat.contaminacion >= 0.0 and math.isfinite(habitat.temperatura)
				assert all(c >= 0.0 and math.isfinite(c) for c in habitat.yacimientos.values())
			assert math.isfinite(biosfera.forzamiento) and abs(biosfera.forzamiento) < 60.0 and biosfera.co2 >= 0.0
		return json.dumps(serial.a_dict(mundo.partida), sort_keys=True)

	assert correr(4) == correr(4)
	assert "NaN" not in correr(5)
