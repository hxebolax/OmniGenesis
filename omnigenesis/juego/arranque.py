"""Arranque de la interfaz hablada."""

from __future__ import annotations

import threading
from typing import Any

from ..presentacion import aplicacion
from . import interprete
from .app import App


def preparar(sesion: Any, pruebas: bool = False) -> App:
	"""Crea la aplicación y abre lo que toca al arrancar (menú principal, primera vez, avisos)."""
	app = App(sesion, pruebas)
	interprete.mostrar(app, aplicacion.al_arrancar(sesion))
	return app


def ejecutar(sesion: Any) -> int:
	"""Abre la ventana y juega hasta que se cierre."""
	app = preparar(sesion)
	# El motor de voz neuronal se comprueba aparte: la primera vez tarda y no debe retrasar el menú.
	threading.Thread(target=sesion.audio.comprobar_narrador, name="narrador", daemon=True).start()
	for tarea in aplicacion.tareas_al_arrancar(sesion):
		def buscar(tarea: Any = tarea) -> None:
			resultado: Any = None
			error: Exception | None = None
			try:
				resultado = tarea.trabajo(lambda *_a: None, lambda: False)
			except Exception as fallo:
				error = fallo
			siguiente = tarea.al_terminar(resultado, error)
			if siguiente is not None:
				# Se entrega en el hilo del juego, en el próximo fotograma.
				sesion.tareas.append(lambda _dt: (interprete.mostrar(app, siguiente), True)[1])

		threading.Thread(target=buscar, name="actualizaciones", daemon=True).start()
	app.bucle()
	return 0
