"""Pruebas de exploración: niebla de guerra, incertidumbre, hallazgos, falsos positivos y civilizaciones."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import exploracion

from . import ayudas_espacio as A


def test_lo_desconocido_no_se_ve_y_lo_cartografiado_tiene_margen(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido)
	assert exploracion.conocido(mundo, faccion, "cue:0:0:3") == {"id": "cue:0:0:3", "nivel": 0, "conocido": False}
	exploracion.revelar(mundo, faccion, "cue:0:0:3", 1)
	detectado = exploracion.conocido(mundo, faccion, "cue:0:0:3")
	assert detectado["tipo"] == "rocoso" and "gravedad" not in detectado and detectado["orbita_ua"]["margen"] > 0
	exploracion.revelar(mundo, faccion, "cue:0:0:3", 2)
	estimado = exploracion.conocido(mundo, faccion, "cue:0:0:3")
	assert estimado["gravedad"]["margen"] > 0
	assert abs(estimado["gravedad"]["valor"] - 0.38) <= estimado["gravedad"]["margen"] + 1e-9
	# La estimación es estable: no baila de una consulta a otra.
	assert exploracion.conocido(mundo, faccion, "cue:0:0:3")["gravedad"] == estimado["gravedad"]
	assert 0.0 <= estimado["habitabilidad"]["valor"] <= 1.0
	exploracion.revelar(mundo, faccion, "cue:0:0:3", 3)
	exacto = exploracion.conocido(mundo, faccion, "cue:0:0:3")
	assert exacto["gravedad"] == {"valor": 0.38, "margen": 0.0} and exacto["factores_habitabilidad"]
	assert set(exacto["recursos"]) == {"mineral", "hielo"}


def test_el_conocimiento_nunca_baja_y_es_de_cada_faccion(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido)
	otra = comun.crear_faccion(mundo, nombre="Velari", era="interplanetaria")
	exploracion.revelar(mundo, faccion, "sis:0:3", 3)
	exploracion.revelar(mundo, faccion, "sis:0:3", 1)
	assert faccion.conocido["sis:0:3"] == 3 and faccion.conocido["cue:0:3:2"] == 2
	assert exploracion.conocido(mundo, otra, "sis:0:3")["conocido"] is False
	assert exploracion.cercanos(mundo, otra, "sis:0:0") == []
	vecinos = exploracion.cercanos(mundo, faccion, "sis:0:0")
	assert [v["id"] for v in vecinos] == ["sis:0:3"] and vecinos[0]["distancia"] == pytest.approx(12.0) and vecinos[0]["direccion"]


def test_explorar_region_cuesta_tarda_y_devuelve_a_la_gente(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="primitiva", poblacion=400.0, ajustes={"exploracion": {"riesgo_expedicion": 0.0, "probabilidad_anomalia_region": 0.0}})
	mundo.partida.config.falsos_positivos = 0.0
	exploracion.turno(mundo)
	assert faccion.conocido["reg:0:0:2:0"] == 3 and faccion.conocido["reg:0:0:2:1"] == 1 and "reg:0:0:2:2" not in faccion.conocido
	lejos = exploracion.ORDENES["explorar_region"](mundo, {"asentamiento": capital.id, "region": "reg:0:0:2:2"})
	assert not lejos.ok and "vecina" in lejos.mensaje
	alimento = capital.inventario["alimento"]
	adultos = capital.cohortes.adultos
	orden = exploracion.ORDENES["explorar_region"](mundo, {"asentamiento": capital.id, "region": "reg:0:0:2:1"})
	assert orden.ok
	assert capital.inventario["alimento"] == pytest.approx(alimento - 20) and capital.cohortes.adultos == pytest.approx(adultos - 10)
	assert not exploracion.ORDENES["explorar_region"](mundo, {"asentamiento": capital.id, "region": "reg:0:0:2:1"}).ok
	for _ in range(3):
		exploracion.turno(mundo)
	assert capital.cohortes.adultos == pytest.approx(adultos)
	assert faccion.conocido["reg:0:0:2:1"] == 3 and faccion.conocido["reg:0:0:2:2"] == 1
	ficha = exploracion.conocido(mundo, faccion, "reg:0:0:2:1")
	assert ficha["medio"] == "acuatico" and ficha["capacidad"]["margen"] == 0.0


def test_expedicion_perdida_no_devuelve_a_nadie(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="primitiva", poblacion=400.0, ajustes={"exploracion": {"riesgo_expedicion": 5.0}})
	exploracion.turno(mundo)
	adultos = capital.cohortes.adultos
	assert exploracion.ORDENES["explorar_region"](mundo, {"asentamiento": capital.id, "region": "reg:0:0:2:1"}).ok
	for _ in range(3):
		exploracion.turno(mundo)
	assert capital.cohortes.adultos == pytest.approx(adultos - 10)
	assert any("no ha regresado" in t for t in A.textos(mundo.partida.avisos))


def test_anomalias_reales_no_dependen_del_orden(monkeypatch, contenido):
	ajustes = {"exploracion": {"probabilidad_anomalia_sistema": 1.0}}
	mundo, _, _ = A.montar(monkeypatch, contenido, ajustes=ajustes)
	ida = [exploracion.anomalias_reales(mundo, f"sis:0:{n}") for n in range(1, 6)]
	mundo2, _, _ = A.montar(monkeypatch, contenido, ajustes=ajustes)
	vuelta = [exploracion.anomalias_reales(mundo2, f"sis:0:{n}") for n in range(5, 0, -1)]
	assert ida == vuelta[::-1] and all(len(a) == 1 for a in ida)
	assert all(mundo.contenido.de("anomalias")[a[0]]["donde"] in ("sistema", "galaxia") for a in ida)


def test_falsos_positivos_configurables(monkeypatch, contenido):
	ajustes = {"exploracion": {"probabilidad_anomalia_sistema": 0.0, "densidad_civilizaciones": 0.0}}
	mundo, faccion, _ = A.montar(monkeypatch, contenido, era="interestelar", ajustes=ajustes)
	mundo.partida.config.falsos_positivos = 0.0
	for n in range(1, 10):
		exploracion.revelar(mundo, faccion, f"sis:0:{n}", 2)
	assert mundo.partida.hallazgos == {}
	mundo, faccion, _ = A.montar(monkeypatch, contenido, era="interestelar", ajustes=ajustes)
	mundo.partida.config.falsos_positivos = 2.0
	for n in range(1, 10):
		exploracion.revelar(mundo, faccion, f"sis:0:{n}", 2)
	hallazgos = list(mundo.partida.hallazgos.values())
	assert len(hallazgos) == 9 and not any(h.real for h in hallazgos)
	# El jugador nunca ve si es real: solo una certeza estimada.
	publicos = exploracion.hallazgos_de(mundo, faccion)
	assert len(publicos) == 9 and all("real" not in h and 0 < h["certeza"] < 1 for h in publicos)


def _hallazgo(mundo, faccion, tipo, lugar, real):
	hallazgo = E.Hallazgo(id=mundo.partida.nuevo_id("hal"), tipo=tipo, lugar=lugar, descubridor=faccion.id, certeza=0.5, real=real)
	mundo.partida.hallazgos[hallazgo.id] = hallazgo
	return hallazgo


def test_estudiar_un_falso_positivo_no_da_nada(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	falso = _hallazgo(mundo, faccion, "veta_superficial", "reg:0:0:2:0", False)
	conocimiento = faccion.conocimiento_basico
	yacimientos = dict(mundo.partida.biosferas["cue:0:0:2"].habitats["reg:0:0:2:0"].yacimientos)
	assert exploracion.ORDENES["estudiar_hallazgo"](mundo, {"hallazgo": falso.id}).ok
	for _ in range(40):
		exploracion.turno(mundo)
		if falso.resuelto:
			break
	assert falso.resuelto and falso.certeza == 0.0
	assert faccion.conocimiento_basico == conocimiento
	assert mundo.partida.biosferas["cue:0:0:2"].habitats["reg:0:0:2:0"].yacimientos == yacimientos
	assert any("falso positivo" in t for t in A.textos(mundo.partida.avisos))


def test_estudiar_un_hallazgo_real_tiene_consecuencias(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido, ajustes={"exploracion": {"probabilidad_anomalia_region": 0.0}})
	real = _hallazgo(mundo, faccion, "veta_superficial", "reg:0:0:2:0", True)
	capital.edificios["prueba_observatorio"] = E.Edificado(cantidad=3)
	assert exploracion.ORDENES["estudiar_hallazgo"](mundo, {"hallazgo": real.id}).ok
	certezas = []
	for _ in range(40):
		exploracion.turno(mundo)
		certezas.append(real.certeza)
		if real.resuelto:
			break
	assert real.resuelto and real.certeza == 1.0 and certezas[0] > 0.5
	assert mundo.partida.biosferas["cue:0:0:2"].habitats["reg:0:0:2:0"].yacimientos["mineral"] == pytest.approx(300.0)
	assert not exploracion.ORDENES["estudiar_hallazgo"](mundo, {"hallazgo": real.id}).ok


def test_no_se_estudia_sin_medios_en_el_lugar_y_se_puede_descartar(monkeypatch, contenido):
	mundo, faccion, _ = A.montar(monkeypatch, contenido)
	lejano = _hallazgo(mundo, faccion, "tubos_de_lava", "cue:0:0:3", True)
	rechazo = exploracion.ORDENES["estudiar_hallazgo"](mundo, {"hallazgo": lejano.id})
	assert not rechazo.ok and "nave con módulos científicos" in rechazo.mensaje
	assert exploracion.ORDENES["descartar_hallazgo"](mundo, {"hallazgo": lejano.id}).ok
	assert lejano.resuelto and exploracion.hallazgos_de(mundo, faccion) == []


def test_civilizaciones_reproducibles_acotadas_y_con_su_mundo(monkeypatch, contenido):
	ajustes = {"exploracion": {"densidad_civilizaciones": 1.0, "rivales_extra": 0, "probabilidad_anomalia_sistema": 0.0}}
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="interestelar", ajustes=ajustes)
	mundo.partida.config.num_rivales = 2
	mundo.partida.config.falsos_positivos = 0.0
	assert exploracion.civilizacion_en(mundo, "sis:0:0", faccion) is None
	for n in range(1, 6):
		exploracion.revelar(mundo, faccion, f"sis:0:{n}", 2)
	alienigenas = [f for f in mundo.partida.facciones.values() if f.banderas.get("alienigena")]
	assert len(alienigenas) == 2
	for civilizacion in alienigenas:
		asentamientos = mundo.partida.asentamientos_de(civilizacion.id)
		assert asentamientos and all(a.cuerpo != capital.cuerpo for a in asentamientos)
		biosfera = mundo.partida.biosferas[asentamientos[0].cuerpo]
		assert civilizacion.linaje in biosfera.linajes
		assert sum(biosfera.linajes[civilizacion.linaje].poblacion.values()) == pytest.approx(sum(a.cohortes.total() for a in asentamientos))
		# Cartografiar a distancia no es contacto: solo indicios.
		assert not comun.relacion(mundo, faccion.id, civilizacion.id).contacto
	assert any("indicios de actividad artificial" in t for t in A.textos(mundo.partida.avisos))
	# Preguntar otra vez no crea otra civilización.
	assert exploracion.civilizacion_en(mundo, "sis:0:1", faccion).id == alienigenas[0].id
	assert len(mundo.partida.facciones) == 3
	# La visita sí produce el primer contacto.
	exploracion.revelar(mundo, faccion, "sis:0:1", 3, visita=True)
	assert comun.relacion(mundo, faccion.id, alienigenas[0].id).contacto


def test_observatorios_descubren_el_vecindario_poco_a_poco(monkeypatch, contenido):
	ajustes = {"exploracion": {"densidad_civilizaciones": 0.0, "probabilidad_anomalia_sistema": 0.0, "probabilidad_anomalia_cuerpo": 0.0}}
	mundo, faccion, capital = A.montar(monkeypatch, contenido, era="orbital", ajustes=ajustes)
	mundo.partida.config.falsos_positivos = 0.0
	exploracion.turno(mundo)
	assert not [i for i in faccion.conocido if i.startswith("sis:") and i != "sis:0:0"]
	sin = exploracion.ORDENES["observar"](mundo, {"objetivo": "cue:0:0:3"})
	assert not sin.ok
	capital.edificios["prueba_observatorio"] = E.Edificado(cantidad=1)
	conocidos = []
	for _ in range(6):
		exploracion.turno(mundo)
		conocidos.append(len([i for i in faccion.conocido if i.startswith("sis:")]))
	assert conocidos[0] < conocidos[-1] and conocidos == sorted(conocidos)
	assert all(faccion.conocido[f"cue:0:0:{c}"] >= 2 for c in range(6))
	objetivo = next(i for i in sorted(faccion.conocido) if i.startswith("sis:") and i != "sis:0:0" and faccion.conocido[i] == 1)
	assert exploracion.ORDENES["observar"](mundo, {"objetivo": objetivo}).ok
	for _ in range(4):
		exploracion.turno(mundo)
	assert faccion.conocido[objetivo] == 2
	resumen = exploracion.resumen_region_espacial(mundo, faccion, "sis:0:0", 100.0)
	assert resumen["cartografiados"] >= 1 and resumen["mas_cercano"]["id"] == "sis:0:1"
	ruta = exploracion.ruta(mundo, capital.id, objetivo)
	assert ruta["ambito"] == "galaxia" and len(ruta["tramos"]) == 3 and ruta["unidad"] == "años luz"
