"""Punto de entrada de OmniGénesis.

Orden de arranque: primero la prueba del motor de voz (el juego se relanza a sí mismo con
``--probar-motor-voz`` y entonces no debe abrir nada más), después el registro, la sesión y la
interfaz elegida: hablada (pygame) o nativa (wxPython).

Opciones de la línea de órdenes: ``--hablada`` o ``--nativa`` fuerzan la interfaz y
``--consola`` enseña el registro también en la consola.
"""

from __future__ import annotations

import logging
import sys


def principal() -> int:
	"""Arranca el juego. Devuelve el código de salida."""
	from omnigenesis.audio import narrador

	if narrador.atender_prueba(sys.argv):
		return 0
	from omnigenesis.nucleo import registro

	registro.iniciar(a_consola="--consola" in sys.argv)
	log = logging.getLogger("omnigenesis")
	try:
		from omnigenesis.presentacion.sesion import Sesion

		from omnigenesis.servicios import instancia

		if "--otra-copia" not in sys.argv and not instancia.tomar():
			from omnigenesis.nucleo import i18n
			from omnigenesis.nucleo.i18n import tr

			log.info("Ya hay otra copia del juego abierta con estos datos; esta no arranca")
			try:
				from omnigenesis import config as configuracion

				i18n.cargar(str(configuracion.cfg().get("general.idioma") or "es"))
			except Exception:
				log.debug("No se pudo cargar el idioma para el aviso", exc_info=True)
			traida = instancia.traer_al_frente()
			instancia.avisar(tr("El juego ya está abierto. Te llevo a esa ventana.") if traida else tr("El juego ya está abierto en este equipo con las mismas partidas. Cierra la otra copia antes de abrir esta."))
			return 0
		sesion = Sesion()
		interfaz = str(sesion.opcion("general.interfaz", "preguntar") or "preguntar")
		if "--hablada" in sys.argv:
			interfaz = "hablada"
		elif "--nativa" in sys.argv:
			interfaz = "nativa"
		log.info("Interfaz: %s. Mods cargados: %s", interfaz, len(sesion.contenido.mods_activos()))
		if interfaz == "nativa":
			from omnigenesis.wx import ventana

			return ventana.ejecutar(sesion)
		from omnigenesis.juego import arranque

		return arranque.ejecutar(sesion)
	except Exception:
		log.critical("El juego no ha podido arrancar", exc_info=True)
		return 1


if __name__ == "__main__":
	sys.exit(principal())
