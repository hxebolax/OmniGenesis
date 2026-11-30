"""Escenarios dirigidos de la verificación: el avance de varios turnos y las órdenes que la partida larga no llegó a dar.

Cada orden se da por su pantalla (la capa de presentación: la acción de su vista, con su
disponibilidad y sus campos), no llamando al núcleo, y se comprueba su efecto.
"""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any

from omnigenesis.nucleo import comun, simulacion, universo
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import crisis, dominios
from omnigenesis.presentacion import aplicacion, vistas_espacio, vistas_politica, vistas_vida
from omnigenesis.presentacion.modelo import Mensaje
from omnigenesis.presentacion.sesion import Sesion


def crear_sesion(tmp_path: Path, era: str, turnos: int = 1, semilla: int = 4242, rivales: int = 2) -> Sesion:
	s = Sesion(pruebas=True, carpeta_config=tmp_path / "config")
	s.nueva_partida("Prueba", E.ConfigPartida(num_rivales=rivales), semilla, era_inicio=era)
	if turnos:
		s.pasar_turnos(turnos)
	return s


def accion_de(vista: Any, clave: str) -> Any:
	return {a.clave: a for a in vista.acciones}[clave]


def dar(s: Sesion, vista: Any, clave: str, fila: str | None, valores: dict[str, Any] | None = None) -> str:
	"""Da una orden por la acción de una vista, exigiendo antes que la pantalla la ofrezca. Devuelve el texto de respuesta."""
	accion = accion_de(vista, clave)
	if accion.disponible is not None:
		assert accion.disponible(fila) == "", f"{clave} no está disponible: {accion.disponible(fila)}"
	valores = dict(valores or {})
	if accion.confirmar is not None:
		assert isinstance(accion.confirmar(fila, valores), str)
	ok, texto, _resultado = s.ordenar(accion.orden(fila, valores))
	assert ok, texto
	return texto


# --- Avance de varios turnos ---------------------------------------------------------------------

def _aviso(motor: simulacion.Motor, texto: str, prioridad: int, lugar: str = "", decision: str = "", /, **huecos: Any) -> list[E.Aviso]:
	"""Simula un turno en el que solo llega ese aviso y devuelve lo que detendría el avance con cada criterio."""
	motor.partida.turno += 1
	aviso = motor.mundo.avisar("prueba", texto, prioridad, lugar, "", decision, **huecos)
	motor._anotar_episodios([aviso])
	return [aviso]


def test_un_problema_que_dura_solo_detiene_el_avance_cuando_empieza(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		motor = s.motor
		capital = comun.capital_de(s.mundo, s.jugador)
		paradas = []
		for turno in range(8):
			nuevos = _aviso(motor, "{lugar} sufre escasez grave de {recurso}: solo se cubre el {cubierto}.", E.IMPORTANTE, capital.id, lugar=capital.nombre, recurso="Agua", cubierto=f"{40 + turno}")
			paradas.append(bool(motor.detienen(nuevos, E.IMPORTANTE)))
		assert paradas == [True] + [False] * 7, "la escasez que continúa no vuelve a detener, aunque cambie la cifra"
		# Con «cualquier aviso» sí detiene siempre, y con «solo lo crítico» nunca.
		nuevos = _aviso(motor, "{lugar} sufre escasez grave de {recurso}: solo se cubre el {cubierto}.", E.IMPORTANTE, capital.id, lugar=capital.nombre, recurso="Agua", cubierto="50")
		assert motor.detienen(nuevos, E.NORMAL) and not motor.detienen(nuevos, E.CRITICO)
		# Otro recurso es otro episodio.
		nuevos = _aviso(motor, "{lugar} sufre escasez grave de {recurso}: solo se cubre el {cubierto}.", E.IMPORTANTE, capital.id, lugar=capital.nombre, recurso="Alimento", cubierto="50")
		assert motor.detienen(nuevos, E.IMPORTANTE)
		# Tras una pausa larga sin el problema, si vuelve es un episodio nuevo.
		motor.partida.turno += simulacion.PAUSA_EPISODIO + 1
		nuevos = _aviso(motor, "{lugar} sufre escasez grave de {recurso}: solo se cubre el {cubierto}.", E.IMPORTANTE, capital.id, lugar=capital.nombre, recurso="Agua", cubierto="50")
		assert motor.detienen(nuevos, E.IMPORTANTE)
	finally:
		s.cerrar()


def test_lo_critico_que_no_cede_vuelve_a_avisar_pasado_un_tiempo(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		motor = s.motor
		paradas = [bool(motor.detienen(_aviso(motor, "El soporte vital no da abasto.", E.CRITICO), E.CRITICO)) for _ in range(simulacion.RECUERDO_CRITICO + 1)]
		assert paradas[0] and not any(paradas[1:simulacion.RECUERDO_CRITICO]) and paradas[simulacion.RECUERDO_CRITICO]
	finally:
		s.cerrar()


def test_las_noticias_y_las_desgracias_ajenas_no_detienen_el_avance(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		motor = s.motor
		p = s.partida
		for texto in sorted(simulacion.INFORMATIVOS):
			assert not motor.detienen(_aviso(motor, texto, E.IMPORTANTE), E.IMPORTANTE), texto
		ajeno = next(a for a in p.asentamientos.values() if a.faccion != p.jugador)
		propio = comun.capital_de(s.mundo, s.jugador)
		assert not motor.detienen(_aviso(motor, "Estalla la crisis en {lugar}: {crisis}.", E.CRITICO, ajeno.id, lugar=ajeno.nombre, crisis="Sequía"), E.IMPORTANTE)
		assert motor.detienen(_aviso(motor, "Estalla la crisis en {lugar}: {crisis}.", E.CRITICO, propio.id, lugar=propio.nombre, crisis="Sequía"), E.CRITICO)
	finally:
		s.cerrar()


def test_los_textos_informativos_siguen_existiendo_en_el_nucleo():
	"""La lista va por texto de origen: si alguien cambia la frase en el núcleo, esta prueba lo dice."""
	fuente = "".join(ruta.read_text(encoding="utf-8") for ruta in sorted((Path(inspect.getfile(simulacion)).parent / "sistemas").glob("*.py")))
	for texto in simulacion.INFORMATIVOS:
		assert f'"{texto}"' in fuente, f"«{texto}» ya no está en el núcleo"


def test_la_opcion_manda_sobre_las_decisiones(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		motor = s.motor
		p = s.partida
		p.decisiones_pendientes["dec_prueba"] = {"tipo": "evento", "evento": "x", "opciones": [], "faccion": p.jugador, "lugar": "", "turno": p.turno}
		nuevos = _aviso(motor, "Un rayo prende el bosque.", E.IMPORTANTE, "", "dec_prueba")
		assert motor.detienen(nuevos, E.IMPORTANTE) and motor.detienen(nuevos, simulacion.SOLO_DECISIONES)
		assert not motor.detienen(nuevos, E.CRITICO), "un suceso menor no detiene con «solo lo crítico»: se resuelve según la costumbre"
		assert not motor.detienen(nuevos, simulacion.NADA)
		assert not motor._decision_ineludible()
		# Una decisión que no se resuelve sola (extinción, derrota) detiene siempre, diga lo que diga la opción.
		p.decisiones_pendientes["derrota"] = {"tipo": "derrota", "opciones": [], "faccion": p.jugador, "lugar": "", "turno": p.turno}
		assert motor._decision_ineludible()
		turno = p.turno
		motor.avanzar(10, simulacion.NADA)
		assert p.turno == turno + 1
	finally:
		s.cerrar()


def test_una_decision_ya_avisada_no_detiene_cada_turno(tmp_path):
	"""Antes, cualquier decisión pendiente cortaba el avance turno tras turno hasta resolverla."""
	s = crear_sesion(tmp_path, "antigua")
	try:
		p = s.partida
		p.decisiones_pendientes["dec_vieja"] = {"tipo": "evento", "evento": "no_existe", "opciones": [], "faccion": p.jugador, "lugar": "", "turno": p.turno}
		turno = p.turno
		s.motor.avanzar(3, simulacion.NADA)
		assert p.turno == turno + 3
	finally:
		s.cerrar()


def test_avanzar_varios_turnos_dice_por_que_se_detiene_y_en_que_turno(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		p = s.partida
		original = s.motor.avanzar_turno
		capital = comun.capital_de(s.mundo, s.jugador)

		def con_susto() -> list[E.Aviso]:
			nuevos = original()
			if p.turno == inicio + 3:
				aviso = s.mundo.avisar("prueba", "Se ha roto la presa de {lugar}.", E.CRITICO, capital.id, "", "", lugar=capital.nombre)
				s.motor._anotar_episodios([*nuevos, aviso])
				nuevos = [*nuevos, aviso]
			return nuevos

		# Sin sobresaltos de la simulación: solo cuenta el aviso de la prueba.
		for nombre in ("crisis", "eventos", "diplomacia"):
			s.motor.sistemas = [m for m in s.motor.sistemas if not m.__name__.endswith("." + nombre)]
		s.cfg.poner("juego.interrumpir_desde", "3")
		inicio = p.turno
		s.motor.avanzar_turno = con_susto  # type: ignore[method-assign]
		cosas = aplicacion.pasar_turno(s, 10)
		texto = next(c.texto for c in cosas if isinstance(c, Mensaje))
		if p.turno == inicio + 3:
			assert f"en el turno {p.turno}" in texto and "tras 3 de 10 turnos" in texto
			assert texto.count("Se ha roto la presa") == 1, "la causa se dice una vez, no también en el resumen"
		else:
			# Algo propio de la simulación lo detuvo antes: también debe decir el motivo.
			assert p.turno < inicio + 3 and "El avance se ha detenido en el turno" in texto
		s.motor.avanzar_turno = original  # type: ignore[method-assign]
		s.cfg.poner("juego.interrumpir_desde", "5")
		antes = p.turno
		cosas = aplicacion.pasar_turno(s, 10)
		texto = next(c.texto for c in cosas if isinstance(c, Mensaje))
		assert p.turno == antes + 10 and "Han pasado los 10 turnos" in texto
	finally:
		s.cerrar()


def test_cincuenta_turnos_en_paz_se_completan_casi_siempre(tmp_path):
	"""Medida de regresión: con la opción de serie, un avance largo no se queda en uno o dos turnos."""
	s = crear_sesion(tmp_path, "antigua", semilla=4321, rivales=1)
	try:
		assert s.cfg.get("juego.interrumpir_desde") == "3"
		p = s.partida
		inicio = p.turno
		tramos = []
		while p.turno < inicio + 100 and not p.terminada:
			antes = p.turno
			s.pasar_turnos(50)
			tramos.append(p.turno - antes)
			for decision in list(p.decisiones_pendientes):
				if p.decisiones_pendientes[decision].get("tipo") not in ("evento", "crisis"):
					p.decisiones_pendientes.pop(decision)
		assert sum(tramos) / len(tramos) >= 10, f"tramos demasiado cortos: {tramos}"
	finally:
		s.cerrar()


# --- Órdenes que la partida larga no dio ----------------------------------------------------------

def _colonia_lejana(s: Sesion, sistema: str = "sis:0:1") -> E.Asentamiento:
	cuerpo = universo.sistema(s.partida.semilla, sistema)["cuerpos"][0]
	region = sorted(universo.asegurar_biosfera(s.mundo, cuerpo).habitats)[0]
	return comun.fundar_asentamiento(s.mundo, s.jugador, region, cuerpo, 800.0, "colonia")


def test_ordenar_desagregar_y_conceder_independencia_desde_la_pantalla_de_dominios(tmp_path):
	s = crear_sesion(tmp_path, "interestelar")
	try:
		p = s.partida
		colonia = _colonia_lejana(s)
		vista = vistas_espacio.vista_dominios(s)
		dar(s, vista, "agregar_dominio", None, {"asentamientos": [colonia.id], "nombre": "Marca Exterior"})
		dominio = vista.filas()[0][0]
		assert colonia.id not in p.asentamientos
		# Cambiar la política: la orden viaja y queda apuntada en el dominio.
		campos = list(accion_de(vista, "ordenar_dominio").campos(dominio))
		politicas = [valor for valor, _texto in campos[0].opciones]
		nueva = next(valor for valor in politicas if valor != p.dominios[dominio].politica)
		dar(s, vista, "ordenar_dominio", dominio, {"politica": nueva})
		d = p.dominios[dominio]
		assert d.politica == nueva or nueva in str(d.ordenes_en_camino) or nueva in str(vars(d)), "la política nueva debe quedar aplicada o en camino"
		# Deshacer la agrupación: reaparecen los asentamientos y el dominio desaparece.
		poblacion = comun.poblacion_de(s.mundo, s.jugador.id)
		dar(s, vista, "desagregar_dominio", dominio)
		assert dominio not in p.dominios or not vista.filas()
		assert any(a.faccion == s.jugador.id and a.cuerpo == colonia.cuerpo for a in p.asentamientos.values())
		assert abs(comun.poblacion_de(s.mundo, s.jugador.id) - poblacion) <= max(1.0, poblacion * 1e-6)
		# Independencia: se vuelve a agrupar y se concede; nace una facción amiga.
		otra = next(a for a in p.asentamientos.values() if a.faccion == s.jugador.id and a.cuerpo == colonia.cuerpo)
		dar(s, vista, "agregar_dominio", None, {"asentamientos": [otra.id], "nombre": "Marca Libre"})
		dominio = vista.filas()[0][0]
		facciones = set(p.facciones)
		dar(s, vista, "conceder_independencia", dominio)
		nuevas = set(p.facciones) - facciones
		assert len(nuevas) == 1
		assert not any(d.faccion == s.jugador.id and not d.independiente for d in p.dominios.values())
		assert not s.jugador.relaciones[next(iter(nuevas))].en_guerra
	finally:
		s.cerrar()


def test_elegir_ascension_desde_su_pantalla(tmp_path):
	s = crear_sesion(tmp_path, "galactica")
	try:
		jugador = s.jugador
		capital = comun.capital_de(s.mundo, jugador)
		vista = vistas_espacio.vista_ascension(s)
		elegir = accion_de(vista, "elegir_ascension")
		assert all(elegir.disponible(camino) for camino, _c in vista.filas()), "antes de la trascendencia la pantalla debe decir qué falta"
		# Se prepara lo que el juego pide para el camino menos exigente: era, técnicas adoptadas y coste en la capital.
		jugador.era = "trascendencia"
		s.partida.era_mundo = "trascendencia"
		candidatos = [c for c, d in sorted(dominios.CAMINOS.items()) if not d["especulativa"] and not d.get("megaestructuras") and not d.get("dominios")]
		assert candidatos, "debe existir al menos un camino plausible sin megaestructura ni dominios"
		camino = candidatos[0]
		for tec in dominios.CAMINOS[camino].get("tecs", []):
			if tec in s.mundo.contenido.de("tecnologias"):
				jugador.tecnologias[tec] = E.EstadoTec(E.TEC_ADOPTADA, 1.0, 1.0)
		for recurso, cantidad in dominios.CAMINOS[camino]["coste"].items():
			capital.inventario[recurso] = capital.inventario.get(recurso, 0.0) + cantidad
		assert elegir.disponible(camino) == "", elegir.disponible(camino)
		assert "trascendencia" in vista.detalle(camino).lower() or vista.detalle(camino)
		dar(s, vista, "elegir_ascension", camino)
		assert jugador.ascension == camino
		assert elegir.disponible(camino), "el camino ya elegido no se vuelve a ofrecer"
		assert dominios.efectos_de(s.mundo, jugador) == dominios.CAMINOS[camino]["efectos"]
	finally:
		s.cerrar()


def test_responder_a_una_crisis_desde_su_pantalla(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	try:
		jugador = s.jugador
		capital = comun.capital_de(s.mundo, jugador)
		capital.inventario["alimento"] = capital.inventario.get("alimento", 0.0) + 5000.0
		jugador.tesoro += 5000.0
		activa = crisis.desencadenar(s.mundo, "sequia", jugador, capital.id, avisos=0)
		assert activa is not None
		vista = vistas_politica._vista_crisis(s)
		assert activa.id in [fila for fila, _c in vista.filas()]
		assert vista.detalle(activa.id)
		responder = accion_de(vista, "responder")
		campo = list(responder.campos(activa.id))[0]
		posibles = [r for r in vistas_politica._crisis(s, activa.id)["respuestas"] if r.get("puede", True)]
		assert posibles, "con comida y tesoro de sobra alguna respuesta debe poder pagarse"
		assert posibles[0]["id"] in [valor for valor, _t in campo.opciones]
		assert isinstance(campo.detalle(posibles[0]["id"], {}), str)
		dar(s, vista, "responder", activa.id, {"respuesta": posibles[0]["id"]})
		assert activa.respuesta == posibles[0]["id"]
		assert responder.disponible(activa.id), "solo se responde una vez"
		assert not any(d.get("crisis") == activa.id for d in s.partida.decisiones_pendientes.values())
	finally:
		s.cerrar()


def test_continuar_con_un_descendiente_desde_el_arbol_de_la_vida(tmp_path):
	s = crear_sesion(tmp_path, "evolucion", turnos=0)
	try:
		p = s.partida
		bio = p.biosfera_natal()
		mio = bio.linajes[p.linaje_jugador]
		vista = vistas_vida.vista_ecosistema(s)
		continuar = accion_de(vista, "continuar")
		assert continuar.disponible(mio.id), "sin extinción la pantalla dice que no hace falta"
		# Un pariente vivo: si la evolución aún no ha dado ninguno, se crea una rama hija como haría la especiación.
		otros = [x for x in bio.linajes.values() if x.id != mio.id and x.extinto_turno < 0 and sum(x.poblacion.values()) >= 1.0]
		if not otros:
			import copy

			hijo = copy.deepcopy(mio)
			hijo.id, hijo.nombre, hijo.ancestro, hijo.del_jugador = "lin_prueba", "Rama nueva", mio.id, False
			bio.linajes[hijo.id] = hijo
		# El linaje propio se extingue: el turno siguiente lo detecta y pide elegir relevo.
		mio.poblacion = {habitat: 0.0 for habitat in mio.poblacion}
		avisos = s.pasar_turnos(5)
		assert "extincion" in p.decisiones_pendientes, [a.texto for a in avisos]
		assert p.turno == 1, "la extinción detiene el avance en el acto"
		opciones = p.decisiones_pendientes["extincion"]["opciones"]
		assert continuar.disponible(mio.id), "no se puede continuar con el linaje extinguido"
		elegido = opciones[0]
		assert elegido in [fila for fila, _c in vista.filas()]
		dar(s, vista, "continuar", elegido)
		assert p.linaje_jugador == elegido and bio.linajes[elegido].del_jugador and "extincion" not in p.decisiones_pendientes
	finally:
		s.cerrar()


# --- Órdenes del espacio que la partida larga daba y el motor rechazaba siempre --------------------

LIMPIADORA = {"casco_sonda": 1, "impulsor_maniobra": 1, "tanque_xenon": 1, "paneles_solares": 1, "antena_baja": 1, "remolque_orbital": 1}
ARCA_IG = {"casco_arca_intergalactica": 1, "motor_intergalactico": 1, "tanque_colosal": 1, "reactor_antimateria": 1, "radiadores_avanzados": 2, "antena_alta_ganancia": 1,
	"cilindro_habitat": 1, "ecosistema_perpetuo": 1, "modulo_colonial_avanzado": 1}


def _preparar_espacio(s: Sesion) -> E.Asentamiento:
	"""Capital surtida y con toda la técnica espacial: lo que una civilización madura tiene tras muchos turnos."""
	from . import ayudas_espacio as A
	capital = comun.capital_de(s.mundo, s.jugador)
	A.dar_tecs(s.mundo, s.jugador)
	A.dar_tecs(s.mundo, s.jugador, solo=["limpieza_orbital"])
	A.surtir(capital)
	return capital


def _primera_que_acepte(s: Sesion, vista: Any, clave: str, fila: str | None, candidatos: list[dict[str, Any]]) -> tuple[dict[str, Any], str]:
	"""Da la orden por la acción con cada juego de valores hasta que el motor la acepte; falla enseñando los motivos."""
	accion = accion_de(vista, clave)
	if accion.disponible is not None:
		assert accion.disponible(fila) == "", f"{clave} no está disponible: {accion.disponible(fila)}"
	motivos = []
	for valores in candidatos:
		ok, texto, _resultado = s.ordenar(accion.orden(fila, dict(valores)))
		if ok:
			return valores, texto
		motivos.append(texto)
	raise AssertionError(f"{clave}: el motor no aceptó ninguna de {len(candidatos)} combinaciones: {motivos[:5]}")


def test_planificar_y_lanzar_una_mision_y_reforzar_una_colonia_desde_sus_pantallas(tmp_path):
	from . import ayudas_espacio as A
	s = crear_sesion(tmp_path, "interestelar")
	try:
		p = s.partida
		capital = _preparar_espacio(s)
		carguero = A.nave_con(s.mundo, s.jugador, capital.id, A.CARGUERO, "", "Carguero")
		vista = vistas_espacio.vista_naves(s)
		assert carguero.id in [fila[0] for fila in vista.filas()]
		# El formulario ofrece como destino los asentamientos propios (antes solo mundos, y el motor rechazaba siempre).
		destinos = [d for d in vistas_espacio._destinos(s, carguero.id, "transporte") if d["viable"]]
		assert destinos and all(d["id"] in p.asentamientos for d in destinos)
		campo_destino = {c.clave: c for c in accion_de(vista, "lanzar_mision").campos(carguero.id)}["destino"]
		assert destinos[0]["id"] in [valor for valor, _texto in campo_destino.opciones({"mision": "transporte"})]
		valores = {"mision": "transporte", "destino": destinos[0]["id"], "recurso": "metales", "cantidad": 20.0, "esperar_ventana": True}
		antes = len(p.misiones)
		texto = dar(s, vista, "planificar_mision", carguero.id, valores)
		assert texto and len(p.misiones) == antes and not carguero.mision, "planificar no debe lanzar nada"
		dar(s, vista, "lanzar_mision", carguero.id, valores)
		assert len(p.misiones) == antes + 1 and p.naves[carguero.id].mision
		# Refuerzos a una colonia, con otra nave.
		otro = A.nave_con(s.mundo, s.jugador, capital.id, A.CARGUERO, "", "Carguero dos")
		colonias = vistas_espacio.vista_colonias(s)
		filas = [fila[0] for fila in colonias.filas()]
		assert filas, "un inicio interestelar tiene colonias"
		candidatos = [{"naves": [otro.id], "colonos": 0, "recurso": "alimento", "cantidad": 30.0}]
		for colonia in filas:
			try:
				_primera_que_acepte(s, colonias, "reforzar_colonia", colonia, candidatos)
				break
			except AssertionError as error:
				ultimo = error
		else:
			raise ultimo
		assert p.naves[otro.id].mision
	finally:
		s.cerrar()


def test_fundar_una_colonia_desde_su_pantalla(tmp_path):
	from . import ayudas_espacio as A
	s = crear_sesion(tmp_path, "interestelar")
	try:
		p = s.partida
		capital = _preparar_espacio(s)
		nave = A.nave_con(s.mundo, s.jugador, capital.id, A.COLONIZADORA, "colonizacion", "Colonizadora")
		vista = vistas_espacio.vista_colonias(s)
		accion = accion_de(vista, "fundar_colonia")
		campos = {c.clave: c for c in accion.campos(None)}
		naves = campos["naves"].opciones({}) if callable(campos["naves"].opciones) else campos["naves"].opciones
		assert nave.id in [valor for valor, _texto in naves]
		destinos = campos["destino"].opciones({"naves": [nave.id]}) if callable(campos["destino"].opciones) else campos["destino"].opciones
		assert destinos, "debe ofrecer mundos donde fundar"
		candidatos = [{"naves": [nave.id], "destino": valor, "colonos": 100, "tipo_colonia": "", "nombre": "Nueva Esperanza"} for valor, _texto in destinos]
		antes = len(p.misiones)
		_primera_que_acepte(s, vista, "fundar_colonia", None, candidatos)
		assert len(p.misiones) == antes + 1 and p.naves[nave.id].mision
	finally:
		s.cerrar()


def test_limpiar_la_orbita_y_recuperar_restos_desde_sus_pantallas(tmp_path):
	from . import ayudas_espacio as A
	s = crear_sesion(tmp_path, "interestelar")
	try:
		p = s.partida
		capital = _preparar_espacio(s)
		limpiadora = A.nave_con(s.mundo, s.jugador, capital.id, LIMPIADORA, "", "Limpiadora")
		clave = f"basura_orbital:{capital.cuerpo}"
		p.banderas[clave] = 0.5
		vista = vistas_espacio.vista_misiones(s)
		dar(s, vista, "limpiar_orbita", None, {"asentamiento": capital.id, "naves": [limpiadora.id]})
		assert p.banderas[clave] < 0.5
		# Restos de una nave ajena en el mismo mundo: aparecen en su pantalla y se recuperan a la capital.
		rival = next(f for f in p.facciones.values() if not f.es_jugador)
		p.restos["res_prueba"] = {"id": "res_prueba", "lugar": capital.cuerpo, "materiales": {"metales": 100.0}, "origen": rival.id, "tecnologias": [], "nombre": "Pecio", "turno": p.turno}
		restos = vistas_espacio.vista_restos(s)
		assert "res_prueba" in [fila[0] for fila in restos.filas()]
		metales = capital.inventario.get("metales", 0.0)
		dar(s, restos, "recuperar_restos", "res_prueba", {"asentamiento": capital.id})
		assert "res_prueba" not in p.restos and capital.inventario["metales"] > metales
	finally:
		s.cerrar()


def test_enviar_una_expedicion_a_otra_galaxia_desde_la_pantalla_de_dominios(tmp_path):
	from . import ayudas_espacio as A
	s = crear_sesion(tmp_path, "intergalactica")
	try:
		p = s.partida
		capital = _preparar_espacio(s)
		for identificador, ficha in s.contenido.de("tecnologias").items():
			if ficha.get("era") in ("galactica", "intergalactica", "interestelar"):
				s.jugador.tecnologias.setdefault(identificador, E.EstadoTec(E.TEC_ADOPTADA, 0.0, 1.0))
		arca = A.nave_con(s.mundo, s.jugador, capital.id, ARCA_IG, "generacional", "Arca")
		vista = vistas_espacio.vista_dominios(s)
		accion = accion_de(vista, "enviar_expedicion_intergalactica")
		# Sin galaxias catalogadas la pantalla lo dice en vez de ofrecer destinos que el motor rechazaría.
		if not any(nivel > 0 for lugar, nivel in s.jugador.conocido.items() if lugar.startswith("gal:")):
			assert "catalogado" in accion.disponible(None)
		vecina = sorted(g["id"] for g in universo.galaxias(p.semilla) if g["id"] != universo.id_galaxia_de(p.sistema_natal))[0]
		s.jugador.conocido[vecina] = 1
		campos = {c.clave: c for c in accion.campos(None)}
		galaxias = campos["galaxia"].opciones({}) if callable(campos["galaxia"].opciones) else campos["galaxia"].opciones
		assert galaxias, "debe ofrecer galaxias detectadas"
		candidatos = [{"naves": [arca.id], "galaxia": valor, "colonos": 30000, "nombre": "Ultramar"} for valor, _texto in galaxias]
		_primera_que_acepte(s, vista, "enviar_expedicion_intergalactica", None, candidatos)
		assert p.naves[arca.id].mision and any(m.tipo == "expedicion_intergalactica" for m in p.misiones.values())
	finally:
		s.cerrar()
