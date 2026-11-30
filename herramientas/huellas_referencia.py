"""Huellas de estado de unas partidas fijas, para comprobar que una optimización no cambia ningún resultado.

Uso: ``python herramientas/huellas_referencia.py [archivo]``. Juega cuatro partidas cortas con el
jugador automático (tres inicios y, si existe, la partida tardía de ``build/perfil``) y escribe
la huella final de cada una. Sin ``archivo`` las imprime; con ``archivo``, si existe las compara
con lo guardado y termina con error si alguna cambia, y si no existe lo crea.

Una optimización del motor que conserva los resultados deja las cuatro huellas idénticas. Un
cambio de equilibrio o de contenido las cambia todas: entonces hay que borrar el archivo y
volver a crearlo antes de optimizar.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import partida_automatica as bot  # noqa: E402

from omnigenesis.nucleo import creacion, datos, persistencia  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402
from omnigenesis.nucleo.simulacion import Motor  # noqa: E402

CASOS = (("antigua", 5, 150, True), ("contemporanea", 6, 120, True), ("interestelar", 7, 80, False))


def calcular() -> dict[str, str]:
	"""Juega los casos y devuelve la huella de cada uno."""
	contenido = datos.cargar(con_mods=False)
	huellas: dict[str, str] = {}
	for era, semilla, turnos, pacifica in CASOS:
		inicio = time.perf_counter()
		motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), semilla, "Huella", era_inicio=era)
		bot.jugar(motor, turnos, pacifica)
		huellas[f"{era}-{semilla}-{turnos}"] = persistencia.huella(motor.partida)
		print(f"{era}: {(time.perf_counter() - inicio) / turnos * 1000:.0f} ms por turno")
	tardia = Path("build/perfil")
	if (tardia / "tardia.omni").is_file():
		inicio = time.perf_counter()
		motor = Motor(persistencia.cargar("tardia", tardia), contenido)
		bot.jugar(motor, 30)
		huellas["tardia-30"] = persistencia.huella(motor.partida)
		print(f"tardía: {(time.perf_counter() - inicio) / 30 * 1000:.0f} ms por turno")
	return huellas


def principal() -> None:
	logging.basicConfig(level=logging.CRITICAL)
	huellas = calcular()
	if len(sys.argv) < 2:
		print(json.dumps(huellas, indent="\t"))
		return
	archivo = Path(sys.argv[1])
	if not archivo.is_file():
		archivo.write_text(json.dumps(huellas, indent="\t"), encoding="utf-8")
		print("Huellas de referencia guardadas.")
		return
	guardadas = json.loads(archivo.read_text(encoding="utf-8"))
	distintas = sorted(clave for clave in huellas if guardadas.get(clave) != huellas[clave])
	if distintas:
		raise SystemExit("CAMBIAN los resultados de: " + ", ".join(distintas))
	print("Las huellas coinciden: los resultados no han cambiado.")


if __name__ == "__main__":
	principal()
