"""Pruebas de diplomacia: contacto, traducción, tratados, negociación, guerra, secesión y unión."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun, persistencia
from omnigenesis.nucleo.sistemas import conflictos, diplomacia

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo

REGIONES = ["reg:0:0:2:0", "reg:0:0:2:1", "reg:0:0:2:2", "reg:0:0:2:3"]


def _mundo_con(contenido, perfiles, semilla=5, contacto=True):
	"""Un jugador y varias facciones de la IA, cada una en su región, ya en contacto y entendiéndose."""
	mundo = crear_mundo(contenido, semilla=semilla)
	for indice, region in enumerate(REGIONES):
		crear_habitat(mundo, region, vecinos=[r for j, r in enumerate(REGIONES) if abs(j - indice) == 1])
	facciones = []
	jugador, capital = crear_faccion_con_asentamiento(mundo, 3000.0, "antigua", True, {"alimento": 900.0, "madera": 300.0, "metales": 80.0}, REGIONES[0])
	jugador.tesoro = 1000.0
	jugador.linaje = "lin1"
	facciones.append((jugador, capital))
	for indice, perfil in enumerate(perfiles, start=1):
		faccion, asentamiento = crear_faccion_con_asentamiento(mundo, 2500.0, "antigua", False, {"alimento": 800.0, "madera": 300.0}, REGIONES[indice])
		faccion.perfil_ia = perfil
		faccion.tesoro = 800.0
		faccion.linaje = "lin1"
		facciones.append((faccion, asentamiento))
	if contacto:
		for a, _ in facciones:
			for b, _ in facciones:
				if a.id != b.id:
					rel = comun.relacion(mundo, a.id, b.id)
					rel.contacto = True
					rel.traduccion = 1.0
	return mundo, facciones


def _ordenar(mundo, tipo, **campos):
	return diplomacia.ORDENES[tipo](mundo, {"tipo": tipo, **campos})


def test_contacto_y_traduccion_segun_lo_que_comparten(contenido):
	mundo, ((a, _), (b, _), (c, _)) = _mundo_con(contenido, ["comerciante", "cientifico"], contacto=False)
	c.linaje = "lin_ajeno"
	assert diplomacia.establecer_contacto(mundo, a.id, b.id, "prueba")
	assert not diplomacia.establecer_contacto(mundo, a.id, b.id, "prueba")
	assert comun.relacion(mundo, a.id, b.id).traduccion == pytest.approx(0.6)
	diplomacia.establecer_contacto(mundo, a.id, c.id)
	assert comun.relacion(mundo, a.id, c.id).traduccion == pytest.approx(0.2)  # otra especie del mismo mundo
	assert any(h.tipo == "contacto" for h in mundo.partida.historia)
	assert not diplomacia.establecer_contacto(mundo, a.id, a.id)
	assert not diplomacia.establecer_contacto(mundo, a.id, "no_existe")


def test_contacto_por_vecindad_en_el_turno(contenido):
	mundo, ((a, _), (b, _), (c, _)) = _mundo_con(contenido, ["comerciante", "cientifico"], contacto=False)
	for f in (a, b, c):
		f.era = "primitiva"
	diplomacia.turno(mundo)
	assert a.relaciones[b.id].contacto  # regiones contiguas
	assert c.id not in a.relaciones or not a.relaciones[c.id].contacto  # demasiado lejos para una sociedad primitiva
	a.era = "industrial"
	diplomacia.turno(mundo)
	assert a.relaciones[c.id].contacto


def test_sin_traduccion_no_caben_tratados(contenido):
	mundo, ((a, _), (b, _)) = _mundo_con(contenido, ["comerciante"])
	comun.relacion(mundo, a.id, b.id).traduccion = 0.05
	antes = persistencia.huella(mundo.partida)
	resultado = _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="comercio")
	assert not resultado.ok and resultado.huecos["pide"] == 25
	assert not _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="alianza").ok
	assert persistencia.huella(mundo.partida) == antes


def test_criterio_e_un_tratado_cambia_relaciones_y_comercio_y_romperlo_deja_huella(contenido):
	mundo, ((a, ca), (b, cb), (c, _cc)) = _mundo_con(contenido, ["comerciante", "diplomatico"])
	p = mundo.partida
	diplomacia.turno(mundo)
	opinion_antes = b.relaciones[a.id].opinion
	resultado = _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="comercio")
	assert resultado.ok, resultado.mensaje
	tratado = comun.tratado_vigente(mundo, a.id, b.id, "comercio")
	assert tratado is not None
	rutas = [p.rutas[i] for i in tratado.terminos["rutas"]]
	assert len(rutas) == 2 and all(r.activa and r.tratado == tratado.id for r in rutas)
	assert {(r.origen, r.destino) for r in rutas} == {(ca.id, cb.id), (cb.id, ca.id)}
	diplomacia.turno(mundo)
	assert b.relaciones[a.id].opinion > opinion_antes
	reputacion = a.reputacion
	confianza = b.relaciones[a.id].confianza
	roto = _ordenar(mundo, "romper_tratado", faccion=a.id, tratado=tratado.id)
	assert roto.ok
	assert not tratado.vigente and tratado.roto_por == a.id
	assert all(not r.activa and r.interrumpida_por == "tratado_roto" for r in rutas)
	assert any(h.tipo == "tratado_roto" for h in p.historia)
	assert any(m["tipo"] == "promesa_rota" and m["peso"] < 0 for m in b.relaciones[a.id].memoria)
	assert any(m["tipo"] == "rompio_un_tratado" for m in c.relaciones[a.id].memoria)  # los testigos también lo recuerdan
	assert a.reputacion < reputacion
	assert b.relaciones[a.id].confianza < confianza
	diplomacia.turno(mundo)
	assert b.relaciones[a.id].opinion < opinion_antes
	# Quien rompió su palabra lo tiene más difícil para volver a firmar.
	_utilidad, razones = diplomacia.valora(mundo, b.id, diplomacia.E.Propuesta(de=a.id, para=b.id, tipo="alianza"))
	assert any("promesas rotas" in texto for texto, _v in razones)
	assert not _ordenar(mundo, "romper_tratado", faccion=a.id, tratado=tratado.id).ok


def test_valoracion_explicada_y_contraoferta(contenido):
	mundo, ((a, _ca), (b, _cb)) = _mundo_con(contenido, ["aislacionista"])
	diplomacia.turno(mundo)
	propuesta = diplomacia.E.Propuesta(de=a.id, para=b.id, tipo="comercio")
	utilidad, razones = diplomacia.valora(mundo, b.id, propuesta)
	assert utilidad == pytest.approx(sum(v for _t, v in razones))
	assert -0.35 <= utilidad < 0  # a un aislacionista el comercio no le compensa... del todo
	tesoro_total = a.tesoro + b.tesoro
	resultado = _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="comercio")
	assert resultado.ok and resultado.datos["estado"] == "contraoferta"
	contra = mundo.partida.propuestas[resultado.datos["contraoferta"]]
	assert contra.de == b.id and contra.para == a.id and contra.pide["tesoro"] > 0
	assert diplomacia.propuestas_pendientes(mundo, a.id) == [contra]
	aceptada = _ordenar(mundo, "responder_propuesta", faccion=a.id, propuesta=contra.id, respuesta="aceptar")
	assert aceptada.ok
	assert comun.tratado_vigente(mundo, a.id, b.id, "comercio") is not None
	assert a.tesoro + b.tesoro == pytest.approx(tesoro_total)
	assert b.tesoro > 800.0


def test_intercambio_no_crea_ni_pierde_nada(contenido):
	mundo, ((a, ca), (b, cb)) = _mundo_con(contenido, ["comerciante"])
	diplomacia.turno(mundo)
	cb.carencias["metales"] = 20.0
	total_metales = ca.inventario.get("metales", 0.0) + cb.inventario.get("metales", 0.0)
	total_dinero = a.tesoro + b.tesoro
	resultado = _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="intercambio", ofrece={"recursos": {"metales": 50.0}}, pide={"tesoro": 30.0})
	assert resultado.ok, resultado.mensaje
	assert cb.inventario["metales"] == pytest.approx(50.0)
	assert ca.inventario.get("metales", 0.0) + cb.inventario["metales"] == pytest.approx(total_metales)
	assert a.tesoro + b.tesoro == pytest.approx(total_dinero)
	assert ca.flujos["metales"]["exportado"] == pytest.approx(50.0)
	# No se puede ofrecer lo que no se tiene, ni cantidades negativas.
	assert not _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="intercambio", ofrece={"recursos": {"metales": 500.0}}).ok
	assert not _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="intercambio", ofrece={"tesoro": -5.0}).ok
	assert not _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="intercambio", ofrece={"tesoro": 1e9}).ok


def test_guerra_rompe_lo_firmado_y_la_paz_la_cierra(contenido):
	mundo, ((a, ca), (b, _cb), (c, _cc)) = _mundo_con(contenido, ["diplomatico", "diplomatico"])
	p = mundo.partida
	diplomacia.turno(mundo)
	pacto = diplomacia.crear_tratado(mundo, "no_agresion", [a.id, b.id], 30, {})
	defensa = diplomacia.crear_tratado(mundo, "pacto_defensivo", [b.id, c.id], 0, {})
	assert defensa.vigente
	reputacion = a.reputacion
	declarada = _ordenar(mundo, "declarar_guerra", faccion=a.id, contra=b.id, objetivo="tributo")
	assert declarada.ok and declarada.datos["casus_belli"] == []
	guerra = p.conflictos[declarada.datos["conflicto"]]
	assert not pacto.vigente and pacto.roto_por == a.id
	assert a.reputacion < reputacion - 0.3
	assert c.id in guerra.aliados_defensor  # el aliado leal acude
	assert comun.en_guerra(mundo, a.id, c.id)
	assert not _ordenar(mundo, "declarar_guerra", faccion=a.id, contra=b.id).ok
	assert not _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="comercio").ok
	# Recién atacado y sin cansancio, el defensor no regala la paz; agotado, sí la acepta.
	guerra.cansancio[b.id] = 0.9
	paz = _ordenar(mundo, "proponer_paz", faccion=a.id, a=b.id)
	assert paz.ok, paz.mensaje
	assert guerra.fin_turno >= 0 and guerra.resultado == "paz_negociada"
	assert not comun.en_guerra(mundo, a.id, b.id)
	assert comun.tratado_vigente(mundo, a.id, b.id, "paz") is not None
	assert any(h.tipo == "paz" for h in p.historia)
	assert ca.faccion == a.id


def test_casus_belli_y_aliado_desleal(contenido):
	mundo, ((a, _ca), (b, _cb), (c, _cc)) = _mundo_con(contenido, ["diplomatico", "oportunista"])
	diplomacia.turno(mundo)
	comun.recordar(mundo, a.id, b.id, "promesa_rota", -0.5)
	assert "promesa_rota" in diplomacia.casus_belli(mundo, a.id, b.id)
	alianza = diplomacia.crear_tratado(mundo, "alianza", [b.id, c.id], 0, {})
	reputacion = a.reputacion
	guerra = diplomacia.declarar_guerra(mundo, a, b, "humillacion")
	assert a.reputacion == pytest.approx(reputacion - 0.05)  # con motivo, el coste es pequeño
	assert c.id not in guerra.aliados_defensor
	assert not alianza.vigente and alianza.roto_por == c.id  # el oportunista falta a su palabra y lo paga
	assert any(m["tipo"] == "promesa_rota" for m in b.relaciones[c.id].memoria)


def test_sanciones_cortan_y_levantarlas_reabre(contenido):
	mundo, ((a, _ca), (b, _cb)) = _mundo_con(contenido, ["comerciante"])
	diplomacia.turno(mundo)
	p = mundo.partida
	comercio = diplomacia.crear_tratado(mundo, "comercio", [a.id, b.id], 0, {})
	assert _ordenar(mundo, "imponer_sanciones", faccion=a.id, contra=b.id).ok
	assert not comercio.vigente
	assert diplomacia.sancionado(mundo, a.id, b.id)
	assert all(not p.rutas[i].activa for i in comercio.terminos["rutas"])
	assert not _ordenar(mundo, "imponer_sanciones", faccion=a.id, contra=b.id).ok
	sanciones = next(t for t in p.tratados.values() if t.tipo == "sanciones" and t.vigente)
	reputacion = a.reputacion
	assert _ordenar(mundo, "romper_tratado", faccion=a.id, tratado=sanciones.id).ok
	assert a.reputacion == pytest.approx(reputacion)  # levantar sanciones propias no es romper una promesa
	assert not diplomacia.sancionado(mundo, a.id, b.id)


def test_gestos_ayuda_y_mapas(contenido):
	mundo, ((a, ca), (b, cb)) = _mundo_con(contenido, ["espiritual"])
	diplomacia.turno(mundo)
	total = a.tesoro + b.tesoro
	assert not _ordenar(mundo, "mejorar_relaciones", faccion=a.id, con=b.id, gasto=-10).ok
	assert not _ordenar(mundo, "mejorar_relaciones", faccion=a.id, con=b.id, gasto=1e9).ok
	assert not _ordenar(mundo, "mejorar_relaciones", faccion=a.id, con=b.id, gasto="mucho").ok
	assert _ordenar(mundo, "mejorar_relaciones", faccion=a.id, con=b.id, gasto=100).ok
	assert a.tesoro + b.tesoro == pytest.approx(total)
	assert not _ordenar(mundo, "mejorar_relaciones", faccion=a.id, con=b.id, gasto=100).ok  # demasiado seguido
	cb.carencias["alimento"] = 50.0
	alimento = ca.inventario["alimento"] + cb.inventario["alimento"]
	assert _ordenar(mundo, "enviar_ayuda", faccion=a.id, a=b.id, recursos={"alimento": 100.0}).ok
	assert ca.inventario["alimento"] + cb.inventario["alimento"] == pytest.approx(alimento)
	assert not _ordenar(mundo, "enviar_ayuda", faccion=a.id, a=b.id, recursos={"alimento": -1.0}).ok
	assert any(m["tipo"] == "ayuda" for m in b.relaciones[a.id].memoria)
	a.conocido["sis:0:9"] = 3
	assert _ordenar(mundo, "compartir_mapas", faccion=a.id, con=b.id).ok
	assert b.conocido["sis:0:9"] == 2
	assert not _ordenar(mundo, "compartir_mapas", faccion=a.id, con=b.id).ok
	opinion = diplomacia.explicar_opinion(mundo, b.id, a.id)
	assert any(valor > 0 for _t, valor in opinion)
	assert diplomacia.relaciones_de(mundo, a.id)[0]["nombre"] == b.nombre


def test_la_memoria_decae_y_las_traiciones_duran_mas(contenido):
	mundo, ((a, _ca), (b, _cb)) = _mundo_con(contenido, ["diplomatico"])
	comun.recordar(mundo, b.id, a.id, "rechazo", -0.3)
	comun.recordar(mundo, b.id, a.id, "promesa_rota", -0.3)
	mundo.partida.turno += 60
	recuerdos = {m["tipo"]: diplomacia._valor_recuerdo(mundo, m) for m in b.relaciones[a.id].memoria}
	assert -0.06 < recuerdos["rechazo"] < 0
	assert recuerdos["promesa_rota"] < recuerdos["rechazo"] * 3
	mundo.partida.turno += 400
	diplomacia.turno(mundo)
	assert all(m["tipo"] != "rechazo" for m in b.relaciones[a.id].memoria)


def test_secesion_y_reunificacion_sin_duplicar_nada(contenido):
	mundo, ((a, ca), (b, _cb)) = _mundo_con(contenido, ["diplomatico"])
	p = mundo.partida
	extra1 = comun.fundar_asentamiento(mundo, a, REGIONES[2], ca.cuerpo, 600.0, "aldea")
	extra2 = comun.fundar_asentamiento(mundo, a, REGIONES[3], ca.cuerpo, 400.0, "aldea")
	poblacion = sum(x.cohortes.total() for x in p.asentamientos.values())
	tesoro = sum(f.tesoro for f in p.facciones.values())
	assert diplomacia.secesion(mundo, a, [ca.id, extra1.id, extra2.id]) is None  # no puede irse todo
	assert diplomacia.secesion(mundo, a, ["no_existe"]) is None
	nueva = diplomacia.secesion(mundo, a, [extra1.id, extra2.id], pacifica=True)
	assert nueva is not None and nueva.origen_faccion == a.id
	assert extra1.faccion == nueva.id and nueva.capital == extra1.id
	assert len(p.asentamientos) == 4
	assert sum(x.cohortes.total() for x in p.asentamientos.values()) == pytest.approx(poblacion)
	assert sum(f.tesoro for f in p.facciones.values()) == pytest.approx(tesoro)
	assert comun.tratado_vigente(mundo, a.id, nueva.id, "no_agresion") is not None
	assert any(h.tipo == "secesion" for h in p.historia)
	# Reunificación pacífica: solo cabe con quien se separó, y funde las dos sin perder nada.
	assert not _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="reunificacion").ok
	rel = comun.relacion(mundo, nueva.id, a.id)
	rel.opinion, rel.confianza = 0.9, 0.9
	unida = _ordenar(mundo, "proponer", faccion=a.id, para=nueva.id, tratado="reunificacion")
	assert unida.ok, unida.mensaje
	assert not nueva.viva and extra1.faccion == a.id and extra2.faccion == a.id
	assert len(p.asentamientos) == 4
	assert sum(f.tesoro for f in p.facciones.values()) == pytest.approx(tesoro)
	assert comun.tratado_vigente(mundo, a.id, nueva.id, "no_agresion") is None


def test_federacion_se_integra_y_tributo_se_paga(contenido):
	mundo, ((a, _ca), (b, _cb)) = _mundo_con(contenido, ["diplomatico"])
	federacion = diplomacia.crear_tratado(mundo, "federacion", [a.id, b.id], 0, {})
	tributo = diplomacia.crear_tratado(mundo, "tributo", [a.id, b.id], 3, {"tributo": {"de": b.id, "a": a.id, "cantidad": 50.0}})
	assert not _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="unificacion").ok  # aún no están integrados
	total = a.tesoro + b.tesoro
	for _ in range(3):
		mundo.partida.turno += 1
		diplomacia.turno(mundo)
	assert federacion.terminos["integracion"] == pytest.approx(0.03)
	assert a.tesoro + b.tesoro == pytest.approx(total)
	assert a.tesoro == pytest.approx(1000.0 + 100.0)  # dos pagos y el tratado vence al tercero
	assert not tributo.vigente
	assert diplomacia.influencia_global(mundo, a.id) > 0.0
	assert diplomacia.influencia_global(mundo, "no_existe") == 0.0


def test_que_aceptaria_da_pistas_honestas(contenido):
	mundo, ((a, _ca), (b, _cb)) = _mundo_con(contenido, ["comerciante"])
	diplomacia.turno(mundo)
	antes = persistencia.huella(mundo.partida)
	pistas = {pista["tipo"]: pista for pista in diplomacia.que_aceptaria(mundo, a.id, b.id)}
	assert persistencia.huella(mundo.partida) == antes
	assert pistas["comercio"]["aceptaria"] and not pistas["federacion"]["aceptaria"]
	assert "paz" not in pistas
	real = _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="federacion")
	assert not real.ok  # la pista decía la verdad
	assert _ordenar(mundo, "proponer", faccion=a.id, para=b.id, tratado="comercio").ok
	assert diplomacia.que_aceptaria(mundo, a.id, "no_existe") == []
	assert conflictos.conflicto_entre(mundo, a.id, b.id) is None
