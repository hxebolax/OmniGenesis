"""Ayudas de las pruebas del bloque Vida (universo, biología y ecología)."""

from __future__ import annotations

import functools
import shutil
import tempfile
from pathlib import Path

from omnigenesis.nucleo import datos, rutas
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import Mundo
from omnigenesis.nucleo.sistemas import biologia, ecologia

ARCHIVOS_VIDA = ("eras.json", "rasgos.json", "habitats.json", "especies.json", "ajustes_vida.json")
NATAL = "cue:0:0:2"


@functools.lru_cache(maxsize=1)
def contenido_vida() -> datos.Contenido:
	"""Contenido de serie; si otro bloque lo tiene roto a medio escribir, solo los archivos de Vida."""
	try:
		return datos.cargar(con_mods=False)
	except datos.ErrorContenido:
		carpeta = Path(tempfile.mkdtemp(prefix="omnigenesis_vida_"))
		for nombre in ARCHIVOS_VIDA:
			shutil.copy(rutas.contenido_base() / nombre, carpeta / nombre)
		return datos.cargar(con_mods=False, carpeta_base=carpeta)


def mundo_biologico(semilla: int = 5, cuerpo: str = NATAL, crisis: str = "ninguna") -> Mundo:
	"""Mundo en fase biológica con la biosfera natal creada y sin vida todavía."""
	partida = E.Partida(nombre="vida", semilla=semilla, fase="biologica")
	partida.config.crisis = crisis
	mundo = Mundo(partida, contenido_vida())
	biologia.iniciar_biosfera(mundo, cuerpo)
	return mundo


def pasar_turnos(mundo: Mundo, turnos: int) -> None:
	"""Avanza la vida y la ecología como lo hace el motor, sin depender de los demás sistemas."""
	for _ in range(turnos):
		mundo.partida.turno += 1
		mundo.cache.clear()
		biologia.turno(mundo)
		ecologia.turno(mundo)


def con_vida(semilla: int = 5, crisis: str = "ninguna", fuente: str = "quimica") -> Mundo:
	"""Mundo biológico en el que ya ha nacido la vida en la mejor cuna para la fuente dada."""
	mundo = mundo_biologico(semilla, crisis=crisis)
	biosfera = mundo.partida.biosfera_natal()
	clave = {"quimica": lambda h: h.quimica, "luz": lambda h: h.luz}[fuente]
	cuna = max((h for h in biosfera.habitats.values() if h.medio == "acuatico"), key=lambda h: (clave(h), h.id))
	assert biologia.ORDENES["elegir_cuna"](mundo, {"habitat": cuna.id, "energia": fuente}).ok
	for _ in range(60):
		if mundo.partida.linaje_jugador:
			break
		pasar_turnos(mundo, 1)
	assert mundo.partida.linaje_jugador
	return mundo
