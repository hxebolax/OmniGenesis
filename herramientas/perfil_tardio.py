"""Perfila los turnos tardíos de una partida larga.

Dos pasos, para no repetir la partida entera cada vez que se mide:

1. ``python herramientas/perfil_tardio.py preparar [semilla] [carpeta]``: juega con el jugador
   automático desde la cosmogénesis hasta entrar en la trascendencia (tres rivales) y guarda
   la partida en ``carpeta`` (ranura ``tardia``).
2. ``python herramientas/perfil_tardio.py medir [carpeta] [turnos] [--perfil]``: carga esa
   partida, juega ``turnos`` turnos más y dice los milisegundos por turno y la huella final
   del estado (para comprobar si una optimización cambia el resultado). Con ``--perfil``
   enseña además las funciones que más tiempo acumulan.

Las cifras van a ``docs/desarrollo/RENDIMIENTO.md``.
"""

from __future__ import annotations

import cProfile
import logging
import pstats
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import partida_automatica as bot  # noqa: E402

from omnigenesis.nucleo import creacion, datos, persistencia  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402
from omnigenesis.nucleo.simulacion import Motor  # noqa: E402


def preparar(semilla: int, carpeta: Path, tope: int = 3000) -> None:
	"""Juega hasta la trascendencia y guarda."""
	contenido = datos.cargar(con_mods=False)
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), semilla, "Tardía")
	inicio = time.perf_counter()
	while motor.partida.turno < tope:
		bot.jugar(motor, 50)
		jugador = motor.partida.faccion_jugador()
		if jugador is not None and jugador.era == "trascendencia":
			break
	carpeta.mkdir(parents=True, exist_ok=True)
	persistencia.guardar(motor.partida, "tardia", carpeta)
	print(f"Guardada en el turno {motor.partida.turno}, era {motor.partida.faccion_jugador().era}, en {time.perf_counter() - inicio:.0f} s.")


def medir(carpeta: Path, turnos: int, con_perfil: bool) -> None:
	"""Carga la partida tardía y mide los turnos siguientes."""
	contenido = datos.cargar(con_mods=False)
	partida = persistencia.cargar("tardia", carpeta)
	motor = Motor(partida, contenido)
	p = motor.partida
	print(f"Turno {p.turno}: {len(p.asentamientos)} asentamientos, {len(p.facciones)} facciones, {len(p.dominios)} dominios, {len(p.naves)} naves.")
	perfil = cProfile.Profile() if con_perfil else None
	# Se mide aparte lo que tarda el motor en pasar el turno (lo que espera quien juega) y lo que tarda el
	# jugador automático en decidir sus órdenes (que en una partida de una persona no existe).
	en_motor = [0.0]
	avanzar = motor.avanzar_turno

	def avanzar_medido(*args, **kwargs):
		antes = time.perf_counter()
		try:
			return avanzar(*args, **kwargs)
		finally:
			en_motor[0] += time.perf_counter() - antes

	motor.avanzar_turno = avanzar_medido  # type: ignore[method-assign]
	inicio = time.perf_counter()
	if perfil:
		perfil.enable()
	bot.jugar(motor, turnos)
	if perfil:
		perfil.disable()
	duracion = time.perf_counter() - inicio
	print(f"{turnos} turnos en {duracion:.1f} s: {duracion / turnos * 1000:.0f} ms por turno (motor {en_motor[0] / turnos * 1000:.0f} ms, jugador automático {(duracion - en_motor[0]) / turnos * 1000:.0f} ms). Huella: {persistencia.huella(p)[:16]}")
	if perfil:
		pstats.Stats(perfil).sort_stats("cumulative").print_stats(45)
		pstats.Stats(perfil).sort_stats("tottime").print_stats(30)


def principal() -> None:
	logging.basicConfig(level=logging.ERROR)
	argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
	modo = argumentos[0] if argumentos else "medir"
	if modo == "preparar":
		preparar(int(argumentos[1]) if len(argumentos) > 1 else 7, Path(argumentos[2]) if len(argumentos) > 2 else Path("build/perfil"))
	else:
		medir(Path(argumentos[1]) if len(argumentos) > 1 else Path("build/perfil"), int(argumentos[2]) if len(argumentos) > 2 else 50, "--perfil" in sys.argv)


if __name__ == "__main__":
	principal()
