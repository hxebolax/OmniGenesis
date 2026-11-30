"""Regresiones de los fallos que destapó la partida larga de verificación por la interfaz hablada."""

from __future__ import annotations

import pygame

from omnigenesis.juego import arranque, menus
from omnigenesis.nucleo import i18n
from omnigenesis.nucleo.sistemas import logistica
from omnigenesis.presentacion import textos, vistas_economia
from omnigenesis.presentacion.sesion import Sesion


def test_el_formulario_de_la_primera_vez_se_acepta_y_no_vuelve_a_salir(tmp_path):
	"""El género se guardaba como número y la opción pide un texto: el formulario fallaba y reaparecía en cada arranque."""
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	try:
		app = arranque.preparar(sesion, pruebas=True)
		formulario = app.cima()
		assert isinstance(formulario, menus.Formulario)
		formulario.i = len(formulario.opciones) - 2
		app.inyectar(pygame.K_RETURN)
		assert formulario not in app.pila, "el formulario debe cerrarse al aceptarlo"
		assert sesion.cfg.get("general.version_vista"), "debe quedar apuntado que ya se ha preguntado"
		assert sesion.cfg.get("general.genero_jugador") in ("0", "1", "2")
		assert not any("error" in dicho.lower() for dicho in app.voz.dicho)
	finally:
		sesion.cerrar()


def test_los_conceptos_de_la_hacienda_se_dicen_con_su_nombre():
	assert "_" not in vistas_economia._concepto("gasto_administracion")
	assert vistas_economia._concepto("gasto_ciencia") == "ciencia"
	assert vistas_economia._concepto("logistica") == "transporte"
	# Un concepto que no se conoce (lo puede traer un mod) tampoco se enseña como clave.
	assert "_" not in vistas_economia._concepto("gasto_cosa_rara")


def test_un_motivo_de_ruta_desconocido_no_ensena_su_clave():
	for motivo in ("colapso_logistico", "cuarentena", "ocupacion", "asentamiento abandonado", "motivo_de_un_mod"):
		plantilla, huecos = logistica._frase_motivo(motivo)
		assert "{motivo}" not in plantilla and "_" not in plantilla and not huecos


def test_las_frases_unidas_del_nucleo_se_traducen_enteras():
	"""Una plantilla con dos frases y dos puntos en medio está en el catálogo entera: no hay que partirla."""
	plantilla = ("{lugar} lleva sin recibir suministros estos turnos: {n}. Le falta {lista}. Su ruta con {otro} está interrumpida. "
		+ "Hay una cuarentena en vigor." + " Restablecerla permitirá que se recupere.")
	anterior = i18n.codigo()
	try:
		i18n.cargar("en", [])
		texto = textos.rellenar(plantilla, {"lugar": "Kal", "n": 3, "lista": "Agua, Alimento", "otro": "Vaga"})
		assert "lleva" not in texto and "interrumpida" not in texto and "cuarentena" not in texto and "Restablecerla" not in texto
		assert "Water, Food" in texto, "una lista de nombres se traduce nombre a nombre"
		assert "Kal" in texto and "Vaga" in texto and "3" in texto
	finally:
		i18n.cargar(anterior, [])


def test_una_clave_del_nucleo_dentro_de_una_frase_se_dice_con_su_nombre():
	assert textos.rellenar("{lugar} crece y ya es {tipo}.", {"lugar": "Kal", "tipo": "metropolis"}) == "Kal crece y ya es metrópolis."
	assert "enana_blanca" not in textos.rellenar("Sistema {nombre}: estrella de clase {clase}, {cuerpos} cuerpos.", {"nombre": "Sol", "clase": "enana_blanca", "cuerpos": 3})


def test_los_nombres_de_una_sola_palabra_de_las_pantallas_estan_traducidos():
	"""Tipos de asentamiento, partidas de gasto, medios...: el extractor los dejaba fuera por tener una sola palabra."""
	from omnigenesis.presentacion import vistas_asentamientos, vistas_vida

	anterior = i18n.codigo()
	try:
		i18n.cargar("en", [])
		for tabla in (vistas_asentamientos.TIPOS, vistas_economia.PARTIDAS, vistas_economia.CONCEPTOS, vistas_economia.TIPOS_RUTA, vistas_vida.MEDIOS, textos.PRIORIDADES):
			for nombre in tabla.values():
				assert i18n.traducido(nombre), f"«{nombre}» no está en el catálogo inglés"
	finally:
		i18n.cargar(anterior, [])


def test_abortar_una_mision_sin_plan_no_rompe(contenido):
	from omnigenesis.nucleo import estado as E
	from omnigenesis.nucleo.sistemas import misiones
	from pruebas.conftest import crear_faccion_con_asentamiento, crear_mundo

	mundo = crear_mundo(contenido)
	faccion, _asentamiento = crear_faccion_con_asentamiento(mundo, era="orbital")
	mision = E.Mision(id="mis1", faccion=faccion.id, tipo="sonda", estado="en_camino")
	mision.datos = {}
	mundo.partida.misiones[mision.id] = mision
	resultado = misiones.ORDENES["abortar_mision"](mundo, {"tipo": "abortar_mision", "mision": "mis1", "faccion": faccion.id})
	assert resultado is not None, "la orden debe responder, no lanzar una excepción"


def _sesion_con_partida(tmp_path, turnos: int = 0):
	"""Sesión hablada de pruebas ya dentro de una partida de inicio antiguo."""
	from omnigenesis.nucleo import estado as E

	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	sesion.cfg.poner("general.version_vista", "probada")
	sesion.cfg.poner("general.nombre_jugador", "Lucía")
	sesion.nueva_partida("Regresión", E.ConfigPartida(num_rivales=1), 4321, era_inicio="antigua")
	for _ in range(turnos):
		sesion.motor.avanzar_turno()
	return sesion


def test_restablecer_las_opciones_no_olvida_quien_eres_ni_repite_el_primer_arranque(tmp_path):
	from omnigenesis.presentacion import aplicacion

	sesion = _sesion_con_partida(tmp_path)
	try:
		sesion.guardar()
		sesion.cfg.poner("voz.detalle", "mucho")
		menu = aplicacion.opciones_juego(sesion)
		pregunta = next(o for o in menu.opciones if "Restablecer" in o.texto).accion()
		pregunta.al_si()
		assert sesion.cfg.get("voz.detalle") == "normal", "las preferencias sí vuelven a su valor de serie"
		assert sesion.cfg.get("general.nombre_jugador") == "Lucía"
		assert sesion.cfg.get("general.ultima_partida"), "no se pierde «Continuar»"
		assert aplicacion.primera_vez(sesion) is None, "no vuelve a salir el formulario del primer arranque"
	finally:
		sesion.cerrar()


def test_continuar_sigue_desde_el_autoguardado_si_va_mas_adelantado(tmp_path):
	"""Al volver al menú el juego se guarda en el autoguardado: «Continuar» no debe devolver al último guardado a mano."""
	from omnigenesis.presentacion import aplicacion

	sesion = _sesion_con_partida(tmp_path, 2)
	try:
		sesion.guardar()
		for _ in range(3):
			sesion.motor.avanzar_turno()
		sesion.autoguardar()
		sesion.cerrar_partida()
		continuar = aplicacion.menu_principal(sesion).opciones()[0]
		assert continuar.texto.startswith("Continuar")
		continuar.accion()
		assert sesion.partida.turno == 5
		assert not sesion.ranura.startswith("autoguardado"), "se sigue guardando en la ranura de la partida"
	finally:
		sesion.cerrar()


def test_el_avance_de_varios_turnos_obedece_a_la_opcion_de_ahora(tmp_path):
	"""La opción «qué avisos detienen el avance» quedaba congelada al crear la partida."""
	from omnigenesis.nucleo import estado as E

	sesion = _sesion_con_partida(tmp_path)
	try:
		recibido = []
		original = sesion.motor.avanzar
		sesion.motor.avanzar = lambda turnos, parar_en=None: (recibido.append(parar_en), original(1, parar_en))[1]  # type: ignore[method-assign]
		sesion.cfg.poner("juego.interrumpir_desde", str(E.CRITICO))
		sesion.pasar_turnos(5)
		assert recibido == [E.CRITICO]
	finally:
		sesion.cerrar()
