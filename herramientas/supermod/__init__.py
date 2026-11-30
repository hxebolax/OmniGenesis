"""Fuente del mod «Horizontes: la gran expansión».

El mod entero se escribe con ``herramientas/generar_supermod.py`` a partir de las tablas de
este paquete. Cada tabla es una lista de tuplas compactas; todo texto visible va como un par
``("español", "English")``: el español acaba en los JSON del mod y el inglés en su catálogo
``idiomas/en/textos.json``. Así el contenido y su traducción nunca se separan.

Para ampliar el mod: añade filas a la tabla que toque y vuelve a ejecutar el generador, que
calibra costes y producciones con el contenido de serie del juego en ese momento.
"""

from __future__ import annotations

from typing import Any

PREFIJO = "hz_"
ERAS = ("primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar", "galactica", "intergalactica", "trascendencia")
# Abreviaturas de era para que las tablas quepan en una línea.
E = {"pr": "primitiva", "an": "antigua", "in": "industrial", "co": "contemporanea", "or": "orbital", "ip": "interplanetaria", "ie": "interestelar",
	"ga": "galactica", "ig": "intergalactica", "tr": "trascendencia"}

# Traducciones recogidas mientras se construye el mod: español -> inglés.
TRADUCCIONES: dict[str, str] = {}


def t(par: Any) -> str:
	"""Apunta un par (español, inglés) y devuelve el español. Un texto suelto se devuelve tal cual."""
	if isinstance(par, (tuple, list)) and len(par) == 2 and all(isinstance(x, str) for x in par):
		espanol, ingles = par
		anterior = TRADUCCIONES.get(espanol)
		if anterior is not None and anterior != ingles:
			raise ValueError(f"El texto «{espanol}» tiene dos traducciones distintas: «{anterior}» y «{ingles}»")
		TRADUCCIONES[espanol] = ingles
		return espanol
	if isinstance(par, str):
		return par
	raise TypeError(f"Se esperaba un par (español, inglés): {par!r}")


def hz(nombre: str) -> str:
	"""Identificador con el prefijo del mod. Los que ya lo llevan o son del juego (empiezan por «=») se respetan."""
	if nombre.startswith("="):
		return nombre[1:]
	return nombre if nombre.startswith(PREFIJO) else PREFIJO + nombre


def refs(nombres: Any) -> list[str]:
	"""Lista de referencias: «=id» es un elemento del juego base; lo demás es del mod."""
	return [hz(n) for n in (nombres or [])]


def mapa_refs(mapa: dict[str, float] | None) -> dict[str, float]:
	"""Mapa de referencias a números, con la misma regla de prefijos."""
	return {hz(k): v for k, v in (mapa or {}).items()}
