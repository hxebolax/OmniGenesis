"""Regresiones de los fallos que destapó la partida final de verificación (campaña completa por las pantallas)."""

from __future__ import annotations

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo import i18n
from omnigenesis.nucleo.sistemas import ingenieria, tecnologia, victoria
from omnigenesis.presentacion import textos

from . import ayudas_espacio as A


def test_una_fabrica_parada_por_falta_de_demanda_sigue_contando_como_capacidad_industrial(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	fabrica = next(i for i, d in sorted(mundo.contenido.de("edificios").items()) if d.get("categoria") == "industria")
	capital.edificios[fabrica] = E.Edificado(cantidad=10, rendimiento=1.0)
	trabajando = tecnologia.capacidad_industrial(mundo, faccion)
	assert trabajando > 0
	# Almacenes llenos: la fábrica se detiene, pero puede fabricar en cuanto se le pida.
	capital.edificios[fabrica].rendimiento = 0.0
	capital.edificios[fabrica].causa = "sin_demanda"
	assert tecnologia.capacidad_industrial(mundo, faccion) == trabajando
	# Parada de verdad (sin materias primas): no cuenta.
	capital.edificios[fabrica].causa = "entradas:metales"
	assert tecnologia.capacidad_industrial(mundo, faccion) < trabajando


def test_retirar_un_diseno_cancela_sus_pedidos_sin_empezar(monkeypatch, contenido):
	mundo, faccion, capital = A.montar(monkeypatch, contenido)
	nave = A.nave_con(mundo, faccion, capital.id, A.SONDA, "sonda")
	encargo = ingenieria.ORDENES["construir_nave"](mundo, {"diseno": nave.diseno, "asentamiento": capital.id, "cantidad": 1})
	assert encargo.ok, encargo.mensaje
	assert any(p["diseno"] == nave.diseno for p in mundo.partida.astilleros.get(capital.id, []))
	retirado = ingenieria.ORDENES["retirar_diseno"](mundo, {"diseno": nave.diseno})
	assert retirado.ok and retirado.huecos.get("n") == 1
	assert not any(p["diseno"] == nave.diseno for p in mundo.partida.astilleros.get(capital.id, []))
	# La nave ya construida sigue en servicio.
	assert nave.id in mundo.partida.naves


def test_el_uranio_tiene_una_fuente_que_no_necesita_yacimiento(contenido):
	edificios = contenido.de("edificios")
	sin_yacimiento = [e for e in edificios.values() if "uranio" in (e.get("salidas") or {}) and not e.get("requiere_yacimiento")]
	assert sin_yacimiento, "un mundo sin mineral de uranio debe poder conseguirlo de otra forma"
	recursos = contenido.de("recursos")
	assert all(r in recursos for e in sin_yacimiento for r in (e.get("entradas") or {}))


def test_los_herederos_que_no_son_enemigos_se_ofrecen_primero(monkeypatch, contenido):
	mundo, faccion, _capital = A.montar(monkeypatch, contenido)
	from omnigenesis.nucleo import comun
	enemigo = comun.crear_faccion(mundo, nombre="Enemigo", era=faccion.era)
	amigo = comun.crear_faccion(mundo, nombre="Amigo", era=faccion.era)
	for otra in (enemigo, amigo):
		otra.linaje = faccion.linaje = "lin_comun"
		A.UniversoDoble().asegurar_biosfera(mundo, "cue:0:0:2")
		comun.fundar_asentamiento(mundo, otra, "reg:0:0:2:1" if otra is enemigo else "reg:0:0:2:2", "cue:0:0:2", 500.0, "pueblo")
	comun.relacion(mundo, faccion.id, enemigo.id).en_guerra = True
	orden = [h.id for h in victoria.herederos(mundo, faccion)]
	assert orden == [amigo.id, enemigo.id]


def test_lo_que_falta_de_un_recurso_se_traduce_dentro_de_la_frase():
	i18n.cargar("en")
	try:
		texto = textos.rellenar("Faltan recursos en {lugar}: {faltas}.", {"lugar": "Kardunald", "faltas": "Materia exótica 50000, Electrónica 15.5"})
		assert "Materia" not in texto and "Electrónica" not in texto
		assert "50,000" in texto and "15.5" in texto
	finally:
		i18n.cargar("es")
