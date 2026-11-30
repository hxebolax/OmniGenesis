"""Universo procedural, reproducible y perezoso.

Nada del universo se guarda: una galaxia, un sistema o un cuerpo salen siempre iguales de la
semilla de la partida y de su identificador, se pidan en el orden que se pidan. Solo se
materializa lo que se consulta, y lo consultado queda en una caché de memoria.

Jerarquía e identificadores:

- ``gal:G``: galaxia (la natal es la 0).
- ``sis:G:S``: sistema estelar; ``S`` va de 0 a ``num_sistemas - 1`` de su galaxia.
- ``cue:G:S:C``: cuerpo celeste (planeta, luna, cinturón de asteroides, cometa).
- ``reg:G:S:C:R``: región de un cuerpo (``estado.Habitat``).

Unidades: órbitas en unidades astronómicas (UA), posiciones de sistemas en años luz dentro de
su galaxia, posiciones de galaxias en millones de años luz, masa en masas terrestres,
gravedad en g, temperatura en grados Celsius, presión en atmósferas.

Los sistemas se reparten en una rejilla de celdas: el índice de un sistema dice en qué celda
está, así que buscar vecinos solo mira las celdas cercanas y nunca recorre la galaxia entera.

Este módulo describe la **realidad**; lo que cada facción conoce de ella (niebla, incertidumbre)
lo lleva el sistema de exploración en ``Faccion.conocido``.
"""

from __future__ import annotations

import copy
import functools
import math
from typing import Any

from . import estado as E
from . import nombres
from .azar import Azar, derivar
from .datos import Contenido
from .simulacion import Mundo

NUM_GALAXIAS = 48
CELDA_AL = 14.0  # Lado de una celda de la rejilla de sistemas, en años luz.
SISTEMAS_POR_CELDA = 4
SISTEMA_NATAL = "sis:0:0"

# Clase de estrella: (peso, masa mínima, masa máxima, luminosidad mínima, luminosidad máxima, radiación base).
CLASES_ESTRELLA: dict[str, tuple[float, float, float, float, float, float]] = {
	"M": (40.0, 0.1, 0.45, 0.002, 0.07, 0.35),
	"K": (20.0, 0.45, 0.8, 0.08, 0.6, 0.15),
	"G": (12.0, 0.8, 1.05, 0.6, 1.5, 0.12),
	"F": (6.0, 1.05, 1.4, 1.5, 5.0, 0.2),
	"A": (2.5, 1.4, 2.1, 5.0, 25.0, 0.4),
	"B": (0.6, 2.1, 16.0, 25.0, 30000.0, 0.8),
	"O": (0.1, 16.0, 60.0, 30000.0, 800000.0, 1.0),
	"gigante_roja": (4.0, 0.8, 3.0, 80.0, 2500.0, 0.3),
	"enana_blanca": (5.0, 0.5, 1.3, 0.0005, 0.03, 0.5),
	"estrella_neutrones": (0.9, 1.2, 2.2, 0.0001, 0.01, 1.0),
	"agujero_negro": (0.5, 3.0, 40.0, 0.0, 0.0, 0.9),
}
TIPOS_GALAXIA = ["espiral", "espiral barrada", "elíptica", "irregular", "lenticular", "enana"]
RECURSOS_GEOLOGICOS = ["mineral", "piedra", "uranio", "tierras_raras", "silicatos", "arcilla"]
RENOVABLES = ("alimento", "agua", "madera", "fibras")
RUMBOS = [
	"hacia el este galáctico", "hacia el nordeste galáctico", "hacia el norte galáctico", "hacia el noroeste galáctico",
	"hacia el oeste galáctico", "hacia el suroeste galáctico", "hacia el sur galáctico", "hacia el sureste galáctico",
]


class ErrorUniverso(ValueError):
	"""Identificador del universo mal formado o fuera de rango."""


# --- Identificadores -----------------------------------------------------------------

def partes(identificador: str) -> tuple[str, list[int]]:
	"""Separa un identificador en su clase (``gal``, ``sis``, ``cue``, ``reg``) y sus índices."""
	trozos = identificador.split(":")
	largo = {"gal": 2, "sis": 3, "cue": 4, "reg": 5}.get(trozos[0])
	if largo is None or len(trozos) != largo:
		raise ErrorUniverso(f"Identificador del universo no válido: {identificador}")
	try:
		indices = [int(t) for t in trozos[1:]]
	except ValueError:
		raise ErrorUniverso(f"Identificador del universo no válido: {identificador}") from None
	if any(i < 0 for i in indices):
		raise ErrorUniverso(f"Identificador del universo no válido: {identificador}")
	return trozos[0], indices


def id_galaxia_de(identificador: str) -> str:
	"""Galaxia a la que pertenece cualquier identificador."""
	return f"gal:{partes(identificador)[1][0]}"


def id_sistema_de(identificador: str) -> str:
	"""Sistema al que pertenece un sistema, un cuerpo o una región."""
	clase, indices = partes(identificador)
	if clase == "gal":
		raise ErrorUniverso("Una galaxia no pertenece a un sistema")
	return f"sis:{indices[0]}:{indices[1]}"


def id_cuerpo_de(identificador: str) -> str:
	"""Cuerpo al que pertenece un cuerpo o una región."""
	clase, indices = partes(identificador)
	if clase not in ("cue", "reg"):
		raise ErrorUniverso("Solo los cuerpos y las regiones pertenecen a un cuerpo")
	return f"cue:{indices[0]}:{indices[1]}:{indices[2]}"


# --- Galaxias ------------------------------------------------------------------------

@functools.lru_cache(maxsize=256)
def _galaxia(semilla: int, g: int) -> dict[str, Any]:
	"""Genera una galaxia. La natal está en el origen y siempre es grande."""
	if not 0 <= g < NUM_GALAXIAS:
		raise ErrorUniverso(f"No existe la galaxia {g}")
	rng = derivar(semilla, "galaxia", g)
	identificador = f"gal:{g}"
	if g == 0:
		tipo = rng.elegir(TIPOS_GALAXIA[:2])
		num = rng.entero(6000, 12000)
		x = y = z = 0.0
	else:
		tipo = rng.elegir(TIPOS_GALAXIA)
		num = rng.entero(600, 2500) if tipo == "enana" else rng.entero(2500, 14000)
		# Las galaxias se alejan con el índice: las primeras son el grupo local.
		radio = 0.6 + g * rng.uniforme(0.5, 1.4)
		angulo = rng.uniforme(0.0, 2.0 * math.pi)
		x = radio * math.cos(angulo)
		y = radio * math.sin(angulo)
		z = rng.uniforme(-0.4, 0.4) * math.sqrt(g)
	lado = max(2, math.ceil(math.sqrt(num / SISTEMAS_POR_CELDA)))
	return {
		"id": identificador, "nombre": nombres.generar(semilla, "galaxia", identificador), "tipo": tipo,
		"num_sistemas": num, "x": round(x, 3), "y": round(y, 3), "z": round(z, 3),
		"lado_celdas": lado, "radio_al": round(lado * CELDA_AL / 2.0, 1),
	}


def galaxia(semilla: int, g: int) -> dict[str, Any]:
	"""Datos de una galaxia: ``{id, nombre, tipo, num_sistemas, x, y, z}`` (millones de años luz)."""
	return dict(_galaxia(semilla, int(g)))


def galaxias(semilla: int) -> list[dict[str, Any]]:
	"""Todas las galaxias del universo, de la natal a la más lejana."""
	return [galaxia(semilla, g) for g in range(NUM_GALAXIAS)]


def _celda_de(semilla: int, g: int, s: int) -> tuple[int, int, int]:
	"""Celda de la rejilla en la que cae el sistema ``s``. El sistema 0 queda en el centro."""
	gal = _galaxia(semilla, g)
	lado = gal["lado_celdas"]
	total = lado * lado
	desplazado = (s + (lado // 2) * lado + lado // 2) % total
	return desplazado % lado, desplazado // lado, lado


@functools.lru_cache(maxsize=262144)
def _posicion(semilla: int, g: int, s: int) -> tuple[float, float, float]:
	"""Posición de un sistema en años luz, sin generar el sistema (función pura de la semilla: se recuerda)."""
	cx, cy, lado = _celda_de(semilla, g, s)
	rng = derivar(semilla, "posicion", g, s)
	mitad = lado * CELDA_AL / 2.0
	x = (cx + rng.uniforme()) * CELDA_AL - mitad
	y = (cy + rng.uniforme()) * CELDA_AL - mitad
	z = rng.normal(0.0, CELDA_AL * 0.6)
	return x, y, z


# --- Sistemas y cuerpos --------------------------------------------------------------

def _temperatura_equilibrio(luminosidad: float, orbita: float) -> float:
	"""Temperatura de equilibrio en grados Celsius, sin atmósfera."""
	if luminosidad <= 0.0 or orbita <= 0.0:
		return -270.0
	return 278.0 * (luminosidad ** 0.25) / math.sqrt(orbita) * 0.92 - 273.0


def _atmosfera(rng: Azar, tipo: str, masa: float, temperatura: float, agua: float) -> tuple[str, float]:
	"""Atmósfera y presión plausibles para un cuerpo."""
	if tipo == "gaseoso":
		return "hidrogeno", 1000.0
	if tipo in ("asteroides", "cometa") or masa < 0.08:
		return "ninguna", 0.0
	if masa < 0.25:
		return "tenue", round(rng.uniforme(0.001, 0.05), 3)
	if temperatura > 180.0:
		return "toxica", round(rng.uniforme(5.0, 90.0), 1)
	if temperatura < -120.0:
		return rng.elegir(["metano", "tenue", "nitrogeno"]), round(rng.uniforme(0.05, 1.6), 2)
	if agua > 0.2 and -40.0 < temperatura < 70.0:
		return rng.elegir_ponderado(["nitrogeno", "co2", "nitrogeno_oxigeno"], [5.0, 4.0, 1.0]), round(rng.uniforme(0.4, 2.5), 2)
	return rng.elegir(["co2", "nitrogeno", "tenue"]), round(rng.uniforme(0.01, 3.0), 2)


def _recursos(rng: Azar, tipo: str, agua: float, temperatura: float, vida: bool) -> dict[str, float]:
	"""Abundancia (0..1) de cada recurso primario en un cuerpo."""
	r: dict[str, float] = {}
	if tipo == "gaseoso":
		r = {"volatiles": rng.uniforme(0.6, 1.0), "gas": rng.uniforme(0.5, 1.0), "materia_exotica": rng.uniforme(0.0, 0.1)}
	elif tipo == "asteroides":
		r = {"mineral": rng.uniforme(0.5, 1.0), "silicatos": rng.uniforme(0.5, 1.0), "tierras_raras": rng.uniforme(0.2, 0.9),
			"hielo": rng.uniforme(0.0, 0.6), "volatiles": rng.uniforme(0.0, 0.4), "uranio": rng.uniforme(0.0, 0.5)}
	elif tipo == "cometa":
		r = {"hielo": rng.uniforme(0.6, 1.0), "volatiles": rng.uniforme(0.4, 1.0), "silicatos": rng.uniforme(0.1, 0.4)}
	else:
		for recurso in RECURSOS_GEOLOGICOS:
			r[recurso] = rng.uniforme(0.15, 1.0)
		r["hielo"] = rng.uniforme(0.5, 1.0) if temperatura < -10.0 else rng.uniforme(0.0, 0.2)
		r["volatiles"] = rng.uniforme(0.1, 0.7)
		r["gas"] = rng.uniforme(0.1, 0.8)
		r["agua"] = agua
		if tipo == "helado":
			r["hielo"] = rng.uniforme(0.7, 1.0)
			r["arcilla"] = 0.0
		# Lo que procede de seres vivos solo existe donde hay o hubo vida.
		for recurso in ("alimento", "madera", "fibras", "carbon", "petroleo"):
			r[recurso] = rng.uniforme(0.5, 1.0) if vida else 0.0
		if rng.probabilidad(0.04):
			r["materia_exotica"] = rng.uniforme(0.05, 0.4)
	return {clave: round(valor, 3) for clave, valor in r.items() if round(valor, 3) > 0.0}


def _nuevo_cuerpo(semilla: int, id_sistema: str, indice: int, tipo: str, orbita: float, estrella: dict[str, Any], rng: Azar,
		padre: str = "", forzar: dict[str, Any] | None = None) -> dict[str, Any]:
	"""Genera un cuerpo. ``forzar`` fija campos para garantizar los mundos del sistema natal."""
	_clase, (g, s) = partes(id_sistema)
	identificador = f"cue:{g}:{s}:{indice}"
	forzar = forzar or {}
	if tipo == "gaseoso":
		masa = rng.uniforme(15.0, 600.0)
	elif tipo in ("asteroides", "cometa"):
		masa = rng.uniforme(0.00001, 0.001)
	elif tipo == "luna":
		masa = rng.uniforme(0.005, 0.6)
	elif tipo == "helado":
		masa = rng.uniforme(0.02, 4.0)
	else:
		masa = rng.uniforme(0.05, 6.0)
	masa = float(forzar.get("masa", masa))
	densidad = 0.25 if tipo == "gaseoso" else rng.uniforme(0.55, 1.15)
	gravedad = 0.0 if tipo in ("asteroides", "cometa") else (masa ** (1.0 / 3.0)) * (densidad ** (2.0 / 3.0))
	if tipo == "gaseoso":
		gravedad = min(gravedad, 3.5)
	equilibrio = _temperatura_equilibrio(estrella["luminosidad"], orbita)
	agua = rng.uniforme(0.0, 1.0) if tipo in ("rocoso", "luna", "helado") else 0.0
	if equilibrio > 110.0:
		agua *= 0.05
	agua = float(forzar.get("agua", agua))
	atmosfera, presion = _atmosfera(rng, tipo, masa, equilibrio, agua)
	atmosfera = str(forzar.get("atmosfera", atmosfera))
	presion = float(forzar.get("presion", presion))
	invernadero = {"co2": 12.0, "nitrogeno": 6.0, "nitrogeno_oxigeno": 8.0, "metano": 5.0, "toxica": 60.0, "hidrogeno": 0.0}.get(atmosfera, 0.0)
	temperatura = equilibrio + invernadero * min(3.0, presion) ** 0.6
	if "temperatura" in forzar:
		temperatura = float(forzar["temperatura"])
	escudo = min(0.85, presion * 0.35) + (0.1 if masa > 0.5 else 0.0)
	radiacion = max(0.0, min(1.0, estrella["radiacion"] * (1.2 / max(0.3, math.sqrt(orbita))) * (1.0 - min(0.95, escudo))))
	if padre and tipo == "luna":
		# Los cinturones de radiación de un gigante castigan a sus lunas.
		radiacion = min(1.0, radiacion + rng.uniforme(0.1, 0.4))
	radiacion = float(forzar.get("radiacion", radiacion))
	oceano_interior = bool(forzar.get("oceano_interior", tipo in ("helado", "luna") and temperatura < -40.0 and rng.probabilidad(0.35)))
	vida = bool(forzar.get("vida", tipo in ("rocoso", "luna") and agua > 0.3 and -20.0 < temperatura < 55.0 and presion > 0.2 and rng.probabilidad(0.3)))
	return {
		"id": identificador, "nombre": "", "tipo": tipo, "sistema": id_sistema, "orbita_ua": round(orbita, 3), "masa": round(masa, 5),
		"gravedad": round(gravedad, 3), "temperatura": round(temperatura, 1), "presion": presion, "atmosfera": atmosfera,
		"agua": round(agua, 3), "radiacion": round(radiacion, 3), "recursos": _recursos(rng, tipo, agua, temperatura, vida),
		"lunas": [], "padre": padre, "oceano_interior": oceano_interior, "vida_nativa": vida,
	}


def _estrella(rng: Azar, natal: bool) -> dict[str, Any]:
	"""Genera la estrella (o el objeto compacto) central de un sistema."""
	clases = list(CLASES_ESTRELLA)
	if natal:
		clase = rng.elegir(["G", "K", "G", "F"])
	else:
		clase = rng.elegir_ponderado(clases, [CLASES_ESTRELLA[c][0] for c in clases])
	_peso, masa_min, masa_max, lum_min, lum_max, radiacion = CLASES_ESTRELLA[clase]
	posicion = rng.uniforme(0.25, 0.75) if natal else rng.uniforme()
	masa = masa_min + (masa_max - masa_min) * posicion
	# La luminosidad crece de forma geométrica dentro de la clase.
	luminosidad = 0.0 if lum_max <= 0 else lum_min * (lum_max / lum_min) ** posicion
	if natal:
		luminosidad = max(0.45, min(2.2, luminosidad))
	centro = math.sqrt(luminosidad) if luminosidad > 0 else 0.0
	return {
		"clase": clase, "masa": round(masa, 3), "luminosidad": round(luminosidad, 5),
		"edad": round(rng.uniforme(3.5, 6.0) if natal else rng.uniforme(0.05, 12.0), 2), "radiacion": radiacion,
		"zona_habitable": [round(centro * 0.85, 3), round(centro * 1.5, 3)],
	}


@functools.lru_cache(maxsize=4096)
def _generar_sistema(semilla: int, g: int, s: int) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
	"""Genera un sistema completo con todos sus cuerpos. Función pura y cacheada."""
	gal = _galaxia(semilla, g)
	if not 0 <= s < gal["num_sistemas"]:
		raise ErrorUniverso(f"No existe el sistema {s} en la galaxia {g}")
	identificador = f"sis:{g}:{s}"
	rng = derivar(semilla, "sistema", g, s)
	natal = identificador == SISTEMA_NATAL
	estrella = _estrella(rng, natal)
	x, y, z = _posicion(semilla, g, s)
	cuerpos: dict[str, dict[str, Any]] = {}
	orden: list[str] = []

	def poner(tipo: str, orbita: float, padre: str = "", forzar: dict[str, Any] | None = None) -> dict[str, Any]:
		nuevo = _nuevo_cuerpo(semilla, identificador, len(cuerpos), tipo, orbita, estrella, rng, padre, forzar)
		cuerpos[nuevo["id"]] = nuevo
		if padre:
			cuerpos[padre]["lunas"].append(nuevo["id"])
		else:
			orden.append(nuevo["id"])
		return nuevo

	centro = max(0.05, math.sqrt(estrella["luminosidad"]))
	if natal:
		# Mundos garantizados y variados para elegir cuna: el índice 2 es siempre el mundo oceánico.
		poner("rocoso", centro * rng.uniforme(0.3, 0.45))
		poner("rocoso", centro * rng.uniforme(0.72, 0.82), forzar={"agua": rng.uniforme(0.12, 0.22), "atmosfera": "co2", "presion": round(rng.uniforme(0.5, 0.9), 2),
			"temperatura": round(rng.uniforme(24.0, 36.0), 1), "masa": rng.uniforme(0.5, 0.9), "radiacion": rng.uniforme(0.15, 0.3), "vida": True})
		poner("rocoso", centro * rng.uniforme(0.95, 1.08), forzar={"agua": rng.uniforme(0.62, 0.85), "atmosfera": "nitrogeno", "presion": round(rng.uniforme(0.8, 1.4), 2),
			"temperatura": round(rng.uniforme(10.0, 20.0), 1), "masa": rng.uniforme(0.8, 1.4), "radiacion": rng.uniforme(0.05, 0.15), "vida": True})
		gigante = poner("gaseoso", centro * rng.uniforme(1.25, 1.45))
		poner("luna", gigante["orbita_ua"], gigante["id"], forzar={"agua": rng.uniforme(0.4, 0.6), "atmosfera": "nitrogeno", "presion": round(rng.uniforme(0.5, 1.1), 2),
			"temperatura": round(rng.uniforme(-4.0, 8.0), 1), "masa": rng.uniforme(0.3, 0.6), "radiacion": rng.uniforme(0.3, 0.45), "vida": True})
		poner("helado", centro * rng.uniforme(3.5, 5.0), forzar={"agua": rng.uniforme(0.7, 0.95), "atmosfera": "tenue", "presion": 0.01,
			"temperatura": round(rng.uniforme(-150.0, -110.0), 1), "masa": rng.uniforme(0.1, 0.4), "radiacion": rng.uniforme(0.4, 0.6), "oceano_interior": True, "vida": True})
		poner("asteroides", centro * rng.uniforme(2.2, 2.9))
		poner("gaseoso", centro * rng.uniforme(7.0, 11.0))
		poner("cometa", centro * rng.uniforme(20.0, 40.0))
	elif estrella["clase"] != "agujero_negro" or rng.probabilidad(0.3):
		cantidad = rng.entero(1, 9)
		orbita = centro * rng.uniforme(0.15, 0.5)
		for _ in range(cantidad):
			if orbita < centro * 2.0:
				tipo = rng.elegir_ponderado(["rocoso", "gaseoso", "asteroides"], [7.0, 1.0, 1.0])
			else:
				tipo = rng.elegir_ponderado(["gaseoso", "helado", "asteroides", "rocoso", "cometa"], [4.0, 3.0, 1.5, 1.0, 1.0])
			cuerpo_nuevo = poner(tipo, orbita)
			if tipo == "gaseoso":
				for _luna in range(rng.entero(0, 3)):
					poner("luna", orbita, cuerpo_nuevo["id"])
			elif tipo in ("rocoso", "helado") and rng.probabilidad(0.25):
				poner("luna", orbita, cuerpo_nuevo["id"])
			orbita *= rng.uniforme(1.4, 2.1)
	nombre = nombres.generar(semilla, "estrella", identificador)
	numero_luna: dict[str, int] = {}
	for posicion, id_cuerpo in enumerate(orden, start=1):
		cuerpos[id_cuerpo]["nombre"] = f"{nombre} {posicion}"
	for dato in cuerpos.values():
		if dato["padre"]:
			numero_luna[dato["padre"]] = numero_luna.get(dato["padre"], 0) + 1
			dato["nombre"] = f"{cuerpos[dato['padre']]['nombre']}-{chr(96 + min(26, numero_luna[dato['padre']]))}"
	objetos: list[dict[str, str]] = []
	if estrella["clase"] in ("enana_blanca", "estrella_neutrones", "agujero_negro"):
		objetos.append({"tipo": estrella["clase"], "nombre": nombre})
	if rng.probabilidad(0.06):
		objetos.append({"tipo": "nebulosa", "nombre": f"{nombres.generar(semilla, 'nebulosa', identificador)}"})
	if rng.probabilidad(0.02):
		objetos.append({"tipo": "remanente_supernova", "nombre": nombre})
	sistema_generado = {
		"id": identificador, "nombre": nombre, "x": round(x, 2), "y": round(y, 2), "z": round(z, 2),
		"estrella": estrella, "cuerpos": list(cuerpos), "objetos": objetos, "galaxia": f"gal:{g}",
	}
	return sistema_generado, cuerpos


def sistema(semilla: int, id_sistema: str) -> dict[str, Any]:
	"""Datos de un sistema: ``{id, nombre, x, y, z, estrella, cuerpos, objetos}`` (posición en años luz)."""
	clase, indices = partes(id_sistema)
	if clase != "sis":
		raise ErrorUniverso(f"No es un sistema: {id_sistema}")
	return copy.deepcopy(_generar_sistema(semilla, indices[0], indices[1])[0])


def _cuerpo_base(semilla: int, id_cuerpo: str) -> dict[str, Any]:
	"""Cuerpo tal como se generó, sin cambios de la partida. No se debe modificar."""
	clase, indices = partes(id_cuerpo)
	if clase != "cue":
		raise ErrorUniverso(f"No es un cuerpo celeste: {id_cuerpo}")
	cuerpos = _generar_sistema(semilla, indices[0], indices[1])[1]
	if id_cuerpo not in cuerpos:
		raise ErrorUniverso(f"No existe el cuerpo {id_cuerpo}")
	return cuerpos[id_cuerpo]


def cuerpo(partida: E.Partida, id_cuerpo: str) -> dict[str, Any]:
	"""Datos de un cuerpo con los cambios de la partida (terraformación, agotamiento) ya aplicados."""
	dato = copy.deepcopy(_cuerpo_base(partida.semilla, id_cuerpo))
	cambios = partida.cuerpos_cambiados.get(id_cuerpo)
	if cambios:
		for clave, valor in cambios.items():
			if clave == "recursos" and isinstance(valor, dict):
				dato["recursos"].update(valor)
			else:
				dato[clave] = valor
	return dato


def candidatos_natales(semilla: int) -> list[dict[str, Any]]:
	"""Mundos del sistema natal donde puede empezar la vida, con un resumen de cada uno."""
	_sistema, cuerpos = _generar_sistema(semilla, 0, 0)
	clases = {1: "desertico", 2: "oceanico", 4: "luna_de_gigante", 5: "helado_con_oceano_interior"}
	resumenes = {
		"desertico": "Mundo seco y cálido, con mares pequeños. Mucha luz y poca agua: la vida tendrá que resistir la sequía.",
		"oceanico": "Mundo templado cubierto de océanos. El lugar más amable para empezar.",
		"luna_de_gigante": "Luna de un gigante gaseoso, fría y bañada en radiación, con mares bajo un cielo dominado por su planeta.",
		"helado_con_oceano_interior": "Mundo helado con un océano oscuro bajo la corteza. Sin luz: toda la energía sale de las fumarolas.",
	}
	candidatos: list[dict[str, Any]] = []
	for indice, clase in clases.items():
		dato = copy.deepcopy(cuerpos[f"cue:0:0:{indice}"])
		dato["clase_natal"] = clase
		dato["resumen"] = resumenes[clase]
		candidatos.append(dato)
	return candidatos


# --- Habitabilidad --------------------------------------------------------------------

def efectos_de_rasgos(contenido: Contenido, rasgos: dict[str, int]) -> dict[str, float]:
	"""Suma de los efectos de un genoma: cada efecto se multiplica por el nivel del rasgo."""
	total: dict[str, float] = {}
	catalogo = contenido.de("rasgos")
	for identificador in sorted(rasgos):
		nivel = rasgos[identificador]
		for clave, valor in catalogo.get(identificador, {}).get("efectos", {}).items():
			total[clave] = total.get(clave, 0.0) + float(valor) * nivel
	return total


def _campana(valor: float, minimo: float, maximo: float, margen: float) -> float:
	"""1 dentro del intervalo y caída suave fuera de él (0 a ``margen`` de distancia)."""
	if minimo <= valor <= maximo:
		return 1.0
	distancia = minimo - valor if valor < minimo else valor - maximo
	return max(0.0, 1.0 - distancia / max(1e-6, margen))


def habitabilidad(partida: E.Partida, contenido: Contenido, id_cuerpo: str, linaje: E.Linaje | None) -> tuple[float, list[tuple[str, float]]]:
	"""Habitabilidad (0..1) de un cuerpo para un linaje y su explicación factor a factor.

	Sin linaje se usa una vida genérica de agua líquida. Las tolerancias salen de los rasgos:
	``tol_frio`` y ``tol_calor`` (grados), ``tol_radiacion``, ``tol_presion``, ``tol_gravedad``,
	``tol_sequia`` y ``tol_toxinas`` (0..1 cada punto), y ``aerobio`` (necesita oxígeno).
	"""
	dato = cuerpo(partida, id_cuerpo)
	ef = efectos_de_rasgos(contenido, linaje.rasgos) if linaje else {}
	sintetica = bool(linaje and linaje.tipo == "sintetica")
	factores: list[tuple[str, float]] = []
	if dato["tipo"] in ("asteroides", "cometa"):
		factores.append(("Sin superficie estable ni gravedad", 0.05 if not sintetica else 0.4))
	temperatura = dato["temperatura"]
	if dato.get("oceano_interior"):
		# Bajo el hielo el agua es líquida aunque la superficie esté helada.
		temperatura = max(temperatura, -5.0)
	frio = -10.0 - ef.get("tol_frio", 0.0) - (120.0 if sintetica else 0.0)
	calor = 45.0 + ef.get("tol_calor", 0.0) + (120.0 if sintetica else 0.0)
	factores.append(("Temperatura", _campana(temperatura, frio, calor, 60.0)))
	presion = dato["presion"]
	tol_presion = ef.get("tol_presion", 0.0)
	if sintetica:
		factores.append(("Presión", 1.0 if presion < 200.0 else 0.4))
	elif dato["tipo"] == "gaseoso":
		factores.append(("Presión", min(1.0, 0.15 + 0.4 * tol_presion + 0.5 * ef.get("medio_aereo", 0.0))))
	elif dato.get("oceano_interior"):
		factores.append(("Presión", min(1.0, 0.6 + 0.2 * tol_presion)))
	else:
		factores.append(("Presión", _campana(presion, 0.3 / (1.0 + tol_presion), 3.0 * (1.0 + tol_presion), 0.3 + 6.0 * (1.0 + tol_presion))))
	tol_gravedad = ef.get("tol_gravedad", 0.0)
	if dato["tipo"] != "gaseoso":
		factores.append(("Gravedad", _campana(dato["gravedad"], 0.35 / (1.0 + tol_gravedad), 1.6 + 0.6 * tol_gravedad, 1.2)))
	radiacion = dato["radiacion"] * (0.2 if dato.get("oceano_interior") else 1.0)
	factores.append(("Radiación", max(0.0, min(1.0, 1.0 - max(0.0, radiacion - 0.25 - 0.2 * ef.get("tol_radiacion", 0.0)) * 1.6))))
	if not sintetica:
		necesidad = max(0.02, 0.25 - 0.08 * ef.get("tol_sequia", 0.0))
		factores.append(("Agua", min(1.0, dato["agua"] / necesidad)))
		atmosfera = dato["atmosfera"]
		if ef.get("aerobio", 0.0) > 0.0 and atmosfera != "nitrogeno_oxigeno" and not dato.get("oceano_interior"):
			factores.append(("Atmósfera sin oxígeno", 0.35))
		elif atmosfera == "toxica":
			factores.append(("Atmósfera tóxica", min(1.0, 0.1 + 0.3 * ef.get("tol_toxinas", 0.0))))
		elif atmosfera in ("ninguna", "tenue") and not dato.get("oceano_interior"):
			factores.append(("Atmósfera insuficiente", 0.3))
		else:
			factores.append(("Atmósfera", 1.0))
	valores = [max(0.0, min(1.0, v)) for _nombre, v in factores]
	# El peor factor manda, matizado por la media: un solo factor a cero hace el mundo inhabitable.
	valor = min(valores) * (0.5 + 0.5 * sum(valores) / len(valores)) if valores else 0.0
	return round(max(0.0, min(1.0, valor)), 4), [(nombre, round(max(0.0, min(1.0, v)), 4)) for nombre, v in factores]


# --- Distancias y direcciones ---------------------------------------------------------

def ambito_distancia(id_a: str, id_b: str) -> str:
	"""Escala de la distancia entre dos lugares: ``sistema`` (UA), ``galaxia`` (años luz) o ``universo``."""
	if id_galaxia_de(id_a) != id_galaxia_de(id_b):
		return "universo"
	if partes(id_a)[0] == "gal" or partes(id_b)[0] == "gal":
		return "galaxia"
	return "sistema" if id_sistema_de(id_a) == id_sistema_de(id_b) else "galaxia"


def _orbita(semilla: int, identificador: str) -> float:
	"""Órbita en UA de un cuerpo o región; un sistema cuenta como su estrella (0)."""
	if partes(identificador)[0] == "sis":
		return 0.0
	return float(_cuerpo_base(semilla, id_cuerpo_de(identificador))["orbita_ua"])


def distancia(partida: E.Partida, id_a: str, id_b: str) -> float:
	"""Distancia entre dos lugares, en la unidad de su ámbito (ver ``ambito_distancia``)."""
	semilla = partida.semilla
	ambito = ambito_distancia(id_a, id_b)
	if ambito == "universo":
		a = _galaxia(semilla, partes(id_a)[1][0])
		b = _galaxia(semilla, partes(id_b)[1][0])
		return round(math.dist((a["x"], a["y"], a["z"]), (b["x"], b["y"], b["z"])), 3)
	if ambito == "galaxia":
		if partes(id_a)[0] == "gal" or partes(id_b)[0] == "gal":
			return 0.0
		ia = partes(id_sistema_de(id_a))[1]
		ib = partes(id_sistema_de(id_b))[1]
		return round(math.dist(_posicion(semilla, ia[0], ia[1]), _posicion(semilla, ib[0], ib[1])), 2)
	if partes(id_a)[0] != "sis" and partes(id_b)[0] != "sis":
		cuerpo_a = _cuerpo_base(semilla, id_cuerpo_de(id_a))
		cuerpo_b = _cuerpo_base(semilla, id_cuerpo_de(id_b))
		if cuerpo_a["id"] == cuerpo_b["id"]:
			return 0.0
		if cuerpo_a["id"] in (cuerpo_b["padre"],) or cuerpo_b["id"] in (cuerpo_a["padre"],) or (cuerpo_a["padre"] and cuerpo_a["padre"] == cuerpo_b["padre"]):
			# Un planeta y su luna, o dos lunas del mismo planeta: muy cerca a escala del sistema.
			return 0.01
	return round(abs(_orbita(semilla, id_a) - _orbita(semilla, id_b)), 3)


def sistemas_cercanos(partida: E.Partida, id_sistema: str, radio_al: float, maximo: int = 50) -> list[tuple[str, float]]:
	"""Sistemas a menos de ``radio_al`` años luz, del más cercano al más lejano.

	Solo se miran las celdas de la rejilla que toca el radio.
	"""
	semilla = partida.semilla
	_clase, (g, s) = partes(id_sistema_de(id_sistema))
	gal = _galaxia(semilla, g)
	lado = gal["lado_celdas"]
	total = lado * lado
	cx, cy, _lado = _celda_de(semilla, g, s)
	origen = _posicion(semilla, g, s)
	alcance = int(math.ceil(max(0.0, radio_al) / CELDA_AL))
	desplazamiento = (lado // 2) * lado + lado // 2
	encontrados: list[tuple[str, float]] = []
	for y in range(max(0, cy - alcance), min(lado, cy + alcance + 1)):
		for x in range(max(0, cx - alcance), min(lado, cx + alcance + 1)):
			indice = (y * lado + x - desplazamiento) % total
			while indice < gal["num_sistemas"]:
				if indice != s:
					d = math.dist(origen, _posicion(semilla, g, indice))
					if d <= radio_al:
						encontrados.append((f"sis:{g}:{indice}", round(d, 2)))
				indice += total
	encontrados.sort(key=lambda par: (par[1], par[0]))
	return encontrados[: max(0, maximo)]


def direccion(partida: E.Partida, id_a: str, id_b: str) -> str:
	"""Dirección de ``id_b`` vista desde ``id_a``, como frase fija en español (traducible con ``tr``)."""
	semilla = partida.semilla
	ambito = ambito_distancia(id_a, id_b)
	if ambito == "sistema":
		diferencia = _orbita(semilla, id_b) - _orbita(semilla, id_a)
		if abs(diferencia) < 0.02:
			return "en la misma órbita"
		return "hacia el exterior del sistema" if diferencia > 0 else "hacia el interior del sistema"
	if ambito == "universo":
		a = _galaxia(semilla, partes(id_a)[1][0])
		b = _galaxia(semilla, partes(id_b)[1][0])
		dx, dy = b["x"] - a["x"], b["y"] - a["y"]
	else:
		if partes(id_a)[0] == "gal" or partes(id_b)[0] == "gal":
			return "en la misma galaxia"
		ia = partes(id_sistema_de(id_a))[1]
		ib = partes(id_sistema_de(id_b))[1]
		pa = _posicion(semilla, ia[0], ia[1])
		pb = _posicion(semilla, ib[0], ib[1])
		dx, dy = pb[0] - pa[0], pb[1] - pa[1]
	if abs(dx) < 1e-9 and abs(dy) < 1e-9:
		return "en el mismo lugar"
	sector = int(round(math.atan2(dy, dx) / (math.pi / 4.0))) % 8
	return RUMBOS[sector]


# --- Regiones y biosfera --------------------------------------------------------------

def _plantillas_para(dato: dict[str, Any], contenido: Contenido) -> list[str]:
	"""Tipos de hábitat que puede tener un cuerpo, del más característico al menos."""
	tipo = dato["tipo"]
	if tipo == "gaseoso":
		return ["capa_nubes", "atmosfera_profunda"]
	if tipo == "asteroides":
		return ["campo_asteroides"]
	if tipo == "cometa":
		return ["nucleo_cometario"]
	temperatura = dato["temperatura"]
	if dato.get("oceano_interior"):
		return ["oceano_subglacial", "fumarola_hidrotermal", "fondo_abisal", "casquete_polar", "cuevas", "crater_polar"]
	if dato["atmosfera"] in ("ninguna", "tenue") and dato["agua"] < 0.3:
		return ["regolito", "tubos_de_lava", "crater_polar", "cuevas"]
	if temperatura < -70.0 and dato["atmosfera"] in ("metano", "nitrogeno"):
		return ["lago_hidrocarburos", "casquete_polar", "tundra", "cuevas", "montana"]
	elegidos: list[str] = []
	if dato["agua"] > 0.1:
		elegidos += ["fumarola_hidrotermal", "charca_mareal", "plataforma_costera", "costa"]
	if dato["agua"] > 0.35:
		elegidos += ["oceano_abierto", "fondo_abisal", "humedal"]
	if dato["agua"] > 0.5 and temperatura > 8.0:
		elegidos.append("arrecife")
	if dato["agua"] < 0.9:
		elegidos += ["llanura", "montana", "cuevas"]
		if temperatura > -15.0 and dato["agua"] > 0.25:
			elegidos.append("bosque")
		if temperatura > 12.0 and dato["agua"] > 0.4:
			elegidos.append("selva")
		if dato["agua"] < 0.5 or temperatura > 22.0:
			elegidos.append("desierto")
		if temperatura < 22.0:
			elegidos += ["tundra", "casquete_polar"]
	return elegidos or ["regolito", "cuevas"]


def _plantillas_de_mods(dato: dict[str, Any], contenido: Contenido) -> list[str]:
	"""Hábitats aportados por mods que encajan en un cuerpo, por medio, temperatura y agua.

	Solo se miran las plantillas que no son del juego base: sin mods, los mundos de una semilla
	son exactamente los de siempre.
	"""
	tipo = dato["tipo"]
	if tipo in ("asteroides", "cometa"):
		return []
	sin_aire = dato["atmosfera"] in ("ninguna", "tenue")
	encajan: list[str] = []
	for identificador, plantilla in sorted(contenido.de("habitats").items()):
		if contenido.origen.get(f"habitats/{identificador}", "base") == "base":
			continue
		medio = plantilla.get("medio", "terrestre")
		if tipo == "gaseoso":
			if medio == "aereo":
				encajan.append(identificador)
			continue
		if abs(float(plantilla.get("temperatura", dato["temperatura"])) - float(dato["temperatura"])) > 45.0 and medio != "subterraneo":
			continue
		if medio == "acuatico" and not (dato["agua"] > 0.1 or dato.get("oceano_interior")):
			continue
		if medio == "terrestre" and (dato["agua"] >= 0.9 or dato.get("oceano_interior")):
			continue
		if medio == "aereo" and sin_aire:
			continue
		if float(plantilla.get("humedad", 0.0)) > 0.6 and dato["agua"] < 0.2 and medio != "subterraneo":
			continue
		encajan.append(identificador)
	return encajan


def asegurar_biosfera(mundo: Mundo, id_cuerpo: str) -> E.Biosfera:
	"""Devuelve la biosfera de un cuerpo; la primera vez crea sus regiones (de 6 a 12).

	Los yacimientos salen de la plantilla del hábitat multiplicada por la abundancia del
	recurso en el cuerpo. Lo no renovable es una cantidad finita; lo renovable guarda además su
	tope en ``yacimientos_max`` para que la ecología lo regenere.
	"""
	partida = mundo.partida
	if id_cuerpo in partida.biosferas and partida.biosferas[id_cuerpo].habitats:
		return partida.biosferas[id_cuerpo]
	dato = cuerpo(partida, id_cuerpo)
	plantillas = mundo.contenido.de("habitats")
	tipos = [t for t in _plantillas_para(dato, mundo.contenido) if t in plantillas]
	tipos += [t for t in _plantillas_de_mods(dato, mundo.contenido) if t not in tipos]
	rng = derivar(partida.semilla, "biosfera", id_cuerpo)
	if dato["tipo"] in ("asteroides", "cometa"):
		cantidad = 6
	else:
		cantidad = max(6, min(12, 6 + int(dato["masa"] * 2.5) + rng.entero(0, 2)))
	if not tipos:
		tipos = sorted(plantillas)[:1]
	# Primero un hábitat de cada tipo posible; después se repiten los más característicos.
	reparto = list(tipos[:cantidad])
	while len(reparto) < cantidad:
		reparto.append(rng.elegir(tipos))
	biosfera = partida.biosferas.get(id_cuerpo) or E.Biosfera(cuerpo=id_cuerpo)
	biosfera.temperatura_media = dato["temperatura"] if not dato.get("oceano_interior") else max(dato["temperatura"], -2.0)
	biosfera.agua = dato["agua"]
	biosfera.oxigeno = 0.21 if dato["atmosfera"] == "nitrogeno_oxigeno" else 0.0
	biosfera.co2 = 0.6 if dato["atmosfera"] in ("co2", "toxica") else 0.3
	_clase, (g, s, c) = partes(id_cuerpo)
	vida = bool(dato.get("vida_nativa")) or id_cuerpo == partida.cuerpo_natal
	contador: dict[str, int] = {}
	for indice, tipo in enumerate(reparto):
		plantilla = plantillas[tipo]
		contador[tipo] = contador.get(tipo, 0) + 1
		identificador = f"reg:{g}:{s}:{c}:{indice}"
		nombre_propio = nombres.generar(partida.semilla, "region", identificador)
		angulo = 2.0 * math.pi * indice / cantidad
		escala = rng.uniforme(0.7, 1.3)
		habitat = E.Habitat(
			id=identificador, nombre=nombre_propio, tipo=tipo, medio=plantilla.get("medio", "terrestre"),
			temperatura=biosfera.temperatura_media + float(plantilla.get("temperatura", 0.0)),
			luz=float(plantilla.get("luz", 0.5)), quimica=float(plantilla.get("quimica", 0.1)), humedad=float(plantilla.get("humedad", 0.5)),
			nutrientes=float(plantilla.get("nutrientes", 100.0)) * escala, nutrientes_max=float(plantilla.get("nutrientes", 100.0)) * escala,
			capacidad=float(plantilla.get("capacidad", 500.0)) * escala * max(0.3, min(2.5, dato["masa"] ** 0.5 if dato["masa"] > 0.01 else 0.3)),
			estabilidad=float(plantilla.get("estabilidad", 0.8)), x=round(math.cos(angulo) * 100.0, 1), y=round(math.sin(angulo) * 100.0, 1),
		)
		if dato["tipo"] != "gaseoso" and habitat.medio != "subterraneo" and tipo not in ("fumarola_hidrotermal", "fondo_abisal", "oceano_subglacial"):
			# La luz depende de la estrella: lejos de ella todo es penumbra.
			estrella = _generar_sistema(partida.semilla, g, s)[0]["estrella"]
			insolacion = estrella["luminosidad"] / max(0.01, dato["orbita_ua"] ** 2)
			habitat.luz = round(habitat.luz * max(0.05, min(1.3, insolacion ** 0.5)), 3)
		for recurso, base in sorted(plantilla.get("yacimientos", {}).items()):
			if recurso in RENOVABLES:
				abundancia = (dato["recursos"].get(recurso, 0.0) if recurso != "agua" else max(0.05, dato["agua"])) if (vida or recurso == "agua") else 0.0
			else:
				abundancia = dato["recursos"].get(recurso, 0.0)
			cantidad_yacimiento = round(float(base) * abundancia * rng.uniforme(0.6, 1.4), 1)
			if cantidad_yacimiento > 0.0:
				habitat.yacimientos[recurso] = cantidad_yacimiento
				if recurso in RENOVABLES:
					habitat.yacimientos_max[recurso] = cantidad_yacimiento
		biosfera.habitats[identificador] = habitat
	ids = list(biosfera.habitats)
	for indice, identificador in enumerate(ids):
		vecinos = {ids[(indice - 1) % len(ids)], ids[(indice + 1) % len(ids)]}
		if len(ids) > 4 and rng.probabilidad(0.5):
			vecinos.add(ids[(indice + len(ids) // 2) % len(ids)])
		vecinos.discard(identificador)
		for vecino in sorted(vecinos):
			if vecino not in biosfera.habitats[identificador].vecinos:
				biosfera.habitats[identificador].vecinos.append(vecino)
			if identificador not in biosfera.habitats[vecino].vecinos:
				biosfera.habitats[vecino].vecinos.append(identificador)
	partida.biosferas[id_cuerpo] = biosfera
	return biosfera


# --- Consultas para la interfaz accesible ---------------------------------------------

def describir_cuerpo(partida: E.Partida, id_cuerpo: str) -> dict[str, Any]:
	"""Ficha de un cuerpo con una frase de resumen (plantilla en español y sus huecos)."""
	dato = cuerpo(partida, id_cuerpo)
	dato["resumen"] = (
		"{nombre}: cuerpo {tipo} a {orbita} unidades astronómicas de su estrella. Gravedad {gravedad} g, temperatura media {temperatura} grados, presión {presion} atmósferas, atmósfera {atmosfera}, agua {agua} por ciento.",
		{"nombre": dato["nombre"], "tipo": dato["tipo"], "orbita": dato["orbita_ua"], "gravedad": dato["gravedad"], "temperatura": dato["temperatura"],
			"presion": dato["presion"], "atmosfera": dato["atmosfera"], "agua": round(dato["agua"] * 100)},
	)
	dato["num_lunas"] = len(dato["lunas"])
	dato["tiene_biosfera"] = id_cuerpo in partida.biosferas
	return dato


def describir_sistema(partida: E.Partida, id_sistema: str) -> dict[str, Any]:
	"""Ficha de un sistema: estrella, cuerpos resumidos, objetos y distancia al sistema natal."""
	dato = sistema(partida.semilla, id_sistema)
	dato["lista_cuerpos"] = [
		{"id": c, "nombre": _cuerpo_base(partida.semilla, c)["nombre"], "tipo": _cuerpo_base(partida.semilla, c)["tipo"],
			"orbita_ua": _cuerpo_base(partida.semilla, c)["orbita_ua"], "padre": _cuerpo_base(partida.semilla, c)["padre"]}
		for c in dato["cuerpos"]
	]
	natal = partida.sistema_natal or SISTEMA_NATAL
	if ambito_distancia(id_sistema, natal) == "galaxia":
		dato["distancia_natal"] = distancia(partida, id_sistema, natal)
		dato["direccion_natal"] = direccion(partida, natal, id_sistema)
	dato["resumen"] = (
		"Sistema {nombre}: estrella de clase {clase}, {cuerpos} cuerpos.",
		{"nombre": dato["nombre"], "clase": dato["estrella"]["clase"], "cuerpos": len(dato["cuerpos"])},
	)
	return dato


def arbol(partida: E.Partida, identificador: str = "universo", desde: int = 0, cuantos: int = 60) -> list[dict[str, Any]]:
	"""Hijos de un nodo para el explorador jerárquico: universo, galaxia, sistema o cuerpo.

	Una galaxia tiene miles de sistemas: se devuelven por páginas (``desde``, ``cuantos``) en
	orden de índice, sin generar los sistemas (solo su nombre y su posición).
	"""
	semilla = partida.semilla
	if identificador == "universo":
		return [{"id": gal["id"], "nombre": gal["nombre"], "tipo": "galaxia", "detalle": gal["tipo"], "hijos": gal["num_sistemas"]} for gal in galaxias(semilla)]
	clase, indices = partes(identificador)
	if clase == "gal":
		gal = _galaxia(semilla, indices[0])
		fin = min(gal["num_sistemas"], max(0, desde) + max(1, cuantos))
		return [{"id": f"sis:{indices[0]}:{s}", "nombre": nombres.generar(semilla, "estrella", f"sis:{indices[0]}:{s}"), "tipo": "sistema"}
			for s in range(max(0, desde), fin)]
	if clase == "sis":
		_sis, cuerpos = _generar_sistema(semilla, indices[0], indices[1])
		return [{"id": c["id"], "nombre": c["nombre"], "tipo": c["tipo"], "hijos": len(c["lunas"])} for c in cuerpos.values() if not c["padre"]]
	if clase == "cue":
		base = _cuerpo_base(semilla, identificador)
		hijos = [{"id": luna, "nombre": _cuerpo_base(semilla, luna)["nombre"], "tipo": "luna"} for luna in base["lunas"]]
		biosfera = partida.biosferas.get(identificador)
		if biosfera:
			hijos += [{"id": h.id, "nombre": h.nombre, "tipo": "region", "detalle": h.tipo} for h in biosfera.habitats.values()]
		return hijos
	return []


def resumen_region(partida: E.Partida, id_region: str) -> dict[str, Any] | None:
	"""Datos de una región para leerlos en una lista: clima, capacidad, yacimientos y vecinos."""
	biosfera = partida.biosferas.get(id_cuerpo_de(id_region))
	habitat = biosfera.habitats.get(id_region) if biosfera else None
	if habitat is None:
		return None
	return {
		"id": habitat.id, "nombre": habitat.nombre, "tipo": habitat.tipo, "medio": habitat.medio, "temperatura": round(habitat.temperatura, 1),
		"luz": habitat.luz, "humedad": habitat.humedad, "capacidad": round(habitat.capacidad, 1), "contaminacion": round(habitat.contaminacion, 3),
		"degradacion": round(habitat.degradacion, 3), "biodiversidad": round(habitat.biodiversidad, 3),
		"yacimientos": {r: round(c, 1) for r, c in sorted(habitat.yacimientos.items())},
		"vecinos": [{"id": v, "nombre": biosfera.habitats[v].nombre} for v in habitat.vecinos if v in biosfera.habitats],
		"asentamientos": [a.id for a in partida.asentamientos.values() if a.region == id_region and not a.abandonado],
		"linajes": [lin.id for lin in biosfera.linajes.values() if lin.poblacion.get(id_region, 0.0) > 0.0],
	}
