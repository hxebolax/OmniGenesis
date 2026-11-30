"""Cierre de la partida y últimos flecos: caminos de ascensión por su pantalla, epílogo, carga de las
colonias, guerras de las demás civilizaciones y mundo en paz."""

from __future__ import annotations

import pytest

from omnigenesis.nucleo import comun, piloto
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import colonizacion, dominios, ia
from omnigenesis.presentacion import aplicacion, vistas_espacio
from omnigenesis.presentacion.modelo import Control, Documento, Eleccion

from .test_verificacion_ordenes import accion_de, crear_sesion, dar


def _preparar_camino(s, camino: str) -> None:
	"""Deja a la facción del jugador con todo lo que ese camino pide, como lo tendría tras jugarlo."""
	jugador = s.jugador
	p = s.partida
	capital = comun.capital_de(s.mundo, jugador)
	jugador.era = "trascendencia"
	p.era_mundo = "trascendencia"
	datos = dominios.CAMINOS[camino]
	if datos["especulativa"]:
		p.config.modo_fisica = "ficcion"
	for tec in datos.get("tecs", []):
		if tec in s.mundo.contenido.de("tecnologias"):
			jugador.tecnologias[tec] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
	for mega in datos.get("megaestructuras", []):
		if mega in s.mundo.contenido.de("megaestructuras"):
			p.megaproyectos[f"prueba_{mega}"] = E.Megaproyecto(id=f"prueba_{mega}", tipo=mega, nombre=mega, faccion=jugador.id, lugar=capital.id, terminado=True)
	for numero in range(int(datos.get("dominios", 0))):
		p.dominios[f"prueba_dom{numero}"] = E.Dominio(id=f"prueba_dom{numero}", nombre=f"Dominio {numero}", faccion=jugador.id, galaxia=f"gal:prueba{numero}", poblacion=1e6)
	for recurso, cantidad in datos["coste"].items():
		capital.inventario[recurso] = capital.inventario.get(recurso, 0.0) + cantidad


@pytest.mark.parametrize("camino", sorted(dominios.CAMINOS))
def test_cada_camino_de_ascension_se_elige_por_su_pantalla_y_tiene_epilogo(tmp_path, camino):
	s = crear_sesion(tmp_path, "galactica")
	try:
		jugador = s.jugador
		_preparar_camino(s, camino)
		vista = vistas_espacio.vista_ascension(s)
		elegir = accion_de(vista, "elegir_ascension")
		assert elegir.disponible(camino) == "", elegir.disponible(camino)
		dar(s, vista, "elegir_ascension", camino)
		assert jugador.ascension == camino
		assert dominios.efectos_de(s.mundo, jugador) == dominios.CAMINOS[camino]["efectos"]
		cierre = aplicacion.epilogo_pendiente(s)
		eleccion = next(c for c in cierre if isinstance(c, Eleccion))
		assert len(eleccion.opciones) == 3 and eleccion.introduccion
		cronica = eleccion.opciones[0].accion()
		assert isinstance(cronica, Documento) and jugador.nombre in cronica.texto and "{" not in cronica.texto
		seguir = eleccion.opciones[1].accion()
		assert isinstance(seguir, Control) and seguir.accion == "volver"
		salir = eleccion.opciones[2].accion()
		assert any(isinstance(c, Control) and c.accion == "inicio" for c in salir)
		assert aplicacion.epilogo_pendiente(s) == [], "el epílogo de un mismo logro solo sale una vez"
	finally:
		s.cerrar()


def test_cada_victoria_tiene_su_cierre_y_la_cronica_cuenta_las_eras(tmp_path):
	s = crear_sesion(tmp_path, "industrial")
	try:
		p = s.partida
		assert aplicacion.epilogo_pendiente(s) == []
		p.banderas.setdefault("victorias_logradas", {})["cientifica"] = p.turno
		s.mundo.contar("era", "Comienza una nueva era: {era}.", "", "", E.CRITICO, "era", "era_nueva", era="Era industrial")
		cierre = aplicacion.epilogo_pendiente(s)
		eleccion = next(c for c in cierre if isinstance(c, Eleccion))
		assert "{" not in str(eleccion.titulo) and "{" not in eleccion.introduccion
		texto = aplicacion.cronica_resumida(s)
		assert "Era industrial" in texto and "Turno" in texto
		assert aplicacion.epilogo_pendiente(s) == []
		p.banderas["victorias_logradas"]["cultural"] = p.turno
		assert aplicacion.epilogo_pendiente(s), "una victoria nueva trae su propio cierre"
	finally:
		s.cerrar()


def test_los_dos_epilogos_tienen_frase_narrada(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		narracion = s.contenido.de("narracion")
		assert narracion["epilogo_victoria"]["texto"] and narracion["epilogo_ascension"]["texto"]
	finally:
		s.cerrar()


def test_la_carga_recomendada_lleva_varios_recursos_y_es_la_del_gobierno_automatico(tmp_path):
	s = crear_sesion(tmp_path, "interplanetaria")
	try:
		jugador = s.jugador
		p = s.partida
		capital = comun.capital_de(s.mundo, jugador)
		for recurso in ("alimento", "agua", "componentes", "materiales", "medicinas"):
			capital.inventario[recurso] = 5000.0
		vista = vistas_espacio.vista_colonias(s)
		fundar = accion_de(vista, "fundar_colonia")
		campos = {c.clave: c for c in fundar.campos(None)}
		assert campos["carga_recomendada"].defecto is True
		assert {"recurso", "cantidad", "recurso2", "cantidad2", "recurso3", "cantidad3"} <= set(campos)
		p.disenos["prueba_carguero"] = E.Diseno(id="prueba_carguero", nombre="Carguero de prueba", faccion=jugador.id, proposito="colonizacion", cifras={"carga": 200.0, "colonos": 50.0}, valido=True)
		p.naves["prueba_nave"] = E.Nave(id="prueba_nave", nombre="Nave de prueba", faccion=jugador.id, diseno="prueba_carguero", lugar=capital.id)
		nave = "prueba_nave"
		recomendada = colonizacion.carga_recomendada(s.mundo, [nave], capital.id)
		assert len(recomendada) >= 3
		orden = fundar.orden(None, {"naves": [nave], "destino": "cue:x", "colonos": 10, "carga_recomendada": True, "recurso": "", "cantidad": 0, "recurso2": "", "cantidad2": 0, "recurso3": "", "cantidad3": 0})
		assert orden["carga"] == recomendada
		a_mano = fundar.orden(None, {"naves": [nave], "destino": "cue:x", "colonos": 10, "carga_recomendada": False, "recurso": "alimento", "cantidad": 7, "recurso2": "agua", "cantidad2": 5, "recurso3": "", "cantidad3": 0})
		assert a_mano["carga"] == {"alimento": 7.0, "agua": 5.0}
		assert isinstance(campos["carga_recomendada"].detalle(True, {"naves": [nave]}), str)
	finally:
		s.cerrar()


def test_el_camino_preferido_depende_del_perfil(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		rivales = [f for f in s.partida.facciones.values() if not f.es_jugador]
		rivales[0].perfil_ia = "cientifico"
		assert piloto.camino_preferido(s.mundo, rivales[0]) == "mentes_digitales"
		rivales[0].perfil_ia = "expansionista"
		assert piloto.camino_preferido(s.mundo, rivales[0]) == "expansion"
		assert piloto.camino_preferido(s.mundo, s.jugador) in dominios.CAMINOS
		assert set(piloto.CAMINO_POR_PERFIL) == set(s.contenido.de("perfiles_ia")), "cada perfil del juego base tiene su camino"
		assert set(piloto.CAMINO_POR_PERFIL.values()) <= set(dominios.CAMINOS)
	finally:
		s.cerrar()


def _candidatas_de_guerra(s, agresor, victima) -> list:
	per = ia.percibir(s.mundo, agresor)
	return [c for c in ia._candidatas_diplomacia(s.mundo, agresor, per, ia.pesos_de(s.mundo, agresor)) if c[1]["tipo"] == "declarar_guerra" and c[1]["contra"] == victima.id]


def test_la_ia_avisa_antes_de_atacar_y_en_un_mundo_en_paz_no_ataca(tmp_path):
	s = crear_sesion(tmp_path, "antigua", rivales=2)
	try:
		p = s.partida
		jugador = s.jugador
		agresor = next(f for f in p.facciones.values() if not f.es_jugador)
		agresor.perfil_ia = "militarista"
		rel = comun.relacion(s.mundo, agresor.id, jugador.id)
		rel.contacto = True
		rel.opinion = -0.4
		for asentamiento in p.asentamientos_de(jugador.id):
			agresor.conocido[asentamiento.id] = 2
		agresor.banderas["ia_contacto_desde"] = {jugador.id: p.turno - 100}
		for tratado in p.tratados.values():
			tratado.vigente = False
		per = ia.percibir(s.mundo, agresor)
		if jugador.id not in per["conocidas"] or per["fuerza_propia"] <= 0 or per["conocidas"][jugador.id]["certeza"] < 0.35:
			pytest.skip("este inicio no deja al agresor en condiciones de atacar")
		ventaja = 1.0 / per["conocidas"][jugador.id]["razon_fuerzas"] if per["conocidas"][jugador.id]["razon_fuerzas"] > 0 else 99.0
		if ventaja < 1.6:
			pytest.skip("el jugador está bien defendido en este inicio")
		avisos_antes = len(p.avisos)
		assert _candidatas_de_guerra(s, agresor, jugador) == [], "la primera vez solo concentra tropas"
		assert jugador.id in agresor.banderas["ia_preparativos"]
		assert any("concentra tropas" in a.texto for a in p.avisos[avisos_antes:]), "el jugador recibe el aviso"
		assert comun.relacion(s.mundo, jugador.id, agresor.id).amenaza >= 0.7
		agresor.banderas["ia_preparativos"][jugador.id] = p.turno - 50
		declaraciones = _candidatas_de_guerra(s, agresor, jugador)
		assert declaraciones and "{otra}" in declaraciones[0][2]
		# En un mundo en paz, con todo igual, no hay declaración ni preparativos.
		p.config.guerras = "ninguna"
		agresor.banderas["ia_preparativos"] = {jugador.id: p.turno - 50}
		assert _candidatas_de_guerra(s, agresor, jugador) == []
	finally:
		s.cerrar()


def test_quien_ya_tomo_lo_que_buscaba_ofrece_la_paz_y_deja_de_avanzar(tmp_path):
	s = crear_sesion(tmp_path, "antigua", rivales=2)
	try:
		from omnigenesis.nucleo.sistemas import conflictos, diplomacia
		p = s.partida
		jugador = s.jugador
		agresor = next(f for f in p.facciones.values() if not f.es_jugador)
		comun.relacion(s.mundo, agresor.id, jugador.id).contacto = True
		comun.relacion(s.mundo, jugador.id, agresor.id).contacto = True
		guerra = diplomacia.declarar_guerra(s.mundo, agresor, jugador, "conquista")
		assert ia.conquistas_bastantes(s.mundo, agresor, jugador.id) == []
		tomado = p.asentamientos_de(jugador.id)[-1]
		guerra.ocupados[tomado.id] = jugador.id
		conflictos._cambiar_dueno(s.mundo, tomado, agresor, "{lugar} cae en manos de {faccion}.")
		if len(p.asentamientos_de(jugador.id)) > 2:
			pytest.skip("el jugador tiene demasiados asentamientos para que uno baste")
		assert ia.conquistas_bastantes(s.mundo, agresor, jugador.id) == [tomado.id]
		per = ia.percibir(s.mundo, agresor)
		paces = [c for c in ia._candidatas_diplomacia(s.mundo, agresor, per, ia.pesos_de(s.mundo, agresor)) if c[1]["tipo"] == "proponer_paz"]
		assert paces and paces[0][1]["pide"] == {"asentamientos": [tomado.id]}
	finally:
		s.cerrar()
