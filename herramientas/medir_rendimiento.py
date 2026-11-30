"""Mide tiempo por turno, memoria, tamaño de guardado y tiempo de carga en cuatro perfiles de referencia.

Uso: ``python herramientas/medir_rendimiento.py``. Escribe una tabla que se copia tal cual a
``docs/desarrollo/RENDIMIENTO.md``: ahí solo van cifras medidas, nunca estimadas.
"""

from __future__ import annotations

import logging
import platform
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import partida_automatica as bot  # noqa: E402

from omnigenesis.nucleo import creacion, datos, persistencia  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402


def _dominios(motor, cuantos: int, galaxias: int) -> None:
	"""Añade dominios agregados (sectores o galaxias lejanas) a la civilización del jugador."""
	p = motor.partida
	jugador = p.faccion_jugador()
	for indice in range(cuantos):
		identificador = p.nuevo_id("dom")
		galaxia = f"gal:{1 + indice % galaxias}" if galaxias else "gal:0"
		p.dominios[identificador] = E.Dominio(id=identificador, nombre=f"Sector {indice + 1}", faccion=jugador.id, galaxia=galaxia, poblacion=5e8, industria=4e5,
			ciencia=2e5, energia=9e6, sistemas=12, retardo=1 + indice % 5, fundado_turno=p.turno, existencias={"aleaciones": 1e6, "componentes": 4e5})


def medir(contenido, nombre: str, era: str, turnos: int, dominios: int = 0, galaxias: int = 0) -> dict[str, float | str]:
	"""Juega un perfil con el jugador automático y devuelve sus cifras.

	El perfil se juega dos veces: una sin instrumentar, para el tiempo por turno, y otra con
	``tracemalloc``, que frena mucho la ejecución, solo para el pico de memoria.
	"""
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 20261129, nombre, era_inicio=era)
	if dominios:
		_dominios(motor, dominios, galaxias)
	inicio = time.perf_counter()
	bot.jugar(motor, turnos)
	tiempo_limpio = (time.perf_counter() - inicio) / turnos * 1000.0
	tracemalloc.start()
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), 20261129, nombre, era_inicio=era)
	if dominios:
		_dominios(motor, dominios, galaxias)
	inicio = time.perf_counter()
	bot.jugar(motor, turnos)
	por_turno = tiempo_limpio
	inicio = time.perf_counter()
	resultado = motor.ordenar({"tipo": "fijar_impuestos", "valor": 0.15})
	latencia = (time.perf_counter() - inicio) * 1000.0
	memoria = tracemalloc.get_traced_memory()[1] / 1e6
	tracemalloc.stop()
	p = motor.partida
	with tempfile.TemporaryDirectory() as carpeta:
		inicio = time.perf_counter()
		ruta = persistencia.guardar(p, "medida", Path(carpeta))
		guardar = (time.perf_counter() - inicio) * 1000.0
		tamano = ruta.stat().st_size / 1024.0
		inicio = time.perf_counter()
		persistencia.cargar("medida", Path(carpeta))
		cargar = (time.perf_counter() - inicio) * 1000.0
	errores = sum(1 for a in p.avisos if a.categoria == "error")
	return {"perfil": nombre, "turnos": turnos, "asentamientos": sum(1 for a in p.asentamientos.values() if not a.abandonado), "facciones": sum(1 for f in p.facciones.values() if f.viva),
		"dominios": len(p.dominios), "ms_turno": round(por_turno, 1), "ms_orden": round(latencia, 2) if resultado is not None else 0.0, "memoria_mb": round(memoria, 1),
		"guardado_kb": round(tamano), "ms_guardar": round(guardar), "ms_cargar": round(cargar), "errores": errores}


def principal() -> None:
	"""Mide los cuatro perfiles y escribe la tabla en formato Markdown."""
	logging.basicConfig(level=logging.ERROR)
	inicio = time.perf_counter()
	contenido = datos.cargar(con_mods=False)
	carga_contenido = (time.perf_counter() - inicio) * 1000.0
	perfiles = [("Civilización inicial", "primitiva", 200, 0, 0), ("Sistema solar con colonias", "interplanetaria", 150, 0, 0),
		("Imperio de cientos de sistemas (200 dominios)", "galactica", 100, 200, 0), ("Múltiples galaxias agregadas (40 galaxias, 400 dominios)", "galactica", 100, 400, 40)]
	print(f"Equipo: {platform.processor() or platform.machine()}, Python {platform.python_version()}, {platform.system()} {platform.release()}.")
	print(f"Carga del contenido de serie: {carga_contenido:.0f} ms.")
	print()
	print("| Perfil | Turnos | Asentamientos | Facciones | Dominios | ms por turno | ms por orden | Memoria pico (MB) | Guardado (KB) | Guardar (ms) | Cargar (ms) | Errores |")
	print("|---|---|---|---|---|---|---|---|---|---|---|---|")
	for nombre, era, turnos, dominios, galaxias in perfiles:
		f = medir(contenido, nombre, era, turnos, dominios, galaxias)
		print(f"| {f['perfil']} | {f['turnos']} | {f['asentamientos']} | {f['facciones']} | {f['dominios']} | {f['ms_turno']} | {f['ms_orden']} | {f['memoria_mb']} | {f['guardado_kb']} | {f['ms_guardar']} | {f['ms_cargar']} | {f['errores']} |")


if __name__ == "__main__":
	principal()
