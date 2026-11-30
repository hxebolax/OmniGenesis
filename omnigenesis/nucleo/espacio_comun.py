"""Ayudas compartidas por los sistemas del bloque «Espacio».

Reúne lo que ingeniería, misiones, exploración, colonización, megaestructuras y dominios
hacen igual: resolver dónde está una cosa, medir distancias, leer capacidades de los
edificios y acceder al universo generado. El universo se importa de forma perezosa por un
único punto (``uni``), de modo que las pruebas pueden sustituirlo por un doble.
"""

from __future__ import annotations

import importlib
import math
from typing import Any

from . import estado as E
from .simulacion import Mundo

TIPOS_ORBITALES = ("estacion", "habitat_orbital")
TIPOS_ARTIFICIALES = ("estacion", "habitat_orbital", "habitat_asteroide")


def uni() -> Any:
	"""Módulo ``universo``. Punto único de acceso, sustituible en las pruebas."""
	return importlib.import_module("omnigenesis.nucleo.universo")


def ajeno(modulo: str, funcion: str) -> Any:
	"""Función de otro sistema, o ``None`` si ese sistema todavía no existe."""
	try:
		return getattr(importlib.import_module(f"omnigenesis.nucleo.sistemas.{modulo}"), funcion, None)
	except ModuleNotFoundError:
		return None


def nota(texto: str, **huecos: Any) -> dict[str, Any]:
	"""Una explicación para el jugador: plantilla en español más sus huecos."""
	return {"texto": texto, "huecos": huecos}


# --- Identificadores -------------------------------------------------------------

def id_sistema(identificador: str) -> str:
	"""Sistema al que pertenece un cuerpo, una región o el propio sistema."""
	partes = identificador.split(":")
	if partes[0] == "gal" or len(partes) < 3:
		return ""
	return f"sis:{partes[1]}:{partes[2]}"


def id_galaxia(identificador: str) -> str:
	"""Galaxia a la que pertenece cualquier identificador del universo."""
	partes = identificador.split(":")
	return f"gal:{partes[1]}" if len(partes) >= 2 else ""


def id_cuerpo(identificador: str) -> str:
	"""Cuerpo de una región o de un cuerpo; vacío si es un sistema o una galaxia."""
	partes = identificador.split(":")
	if partes[0] in ("cue", "reg") and len(partes) >= 4:
		return f"cue:{partes[1]}:{partes[2]}:{partes[3]}"
	return ""


def lugar_universal(mundo: Mundo, lugar: str) -> str:
	"""Convierte un lugar del juego (asentamiento, región, cuerpo, sistema) en un id del universo."""
	asentamiento = mundo.partida.asentamientos.get(lugar)
	if asentamiento is not None:
		return asentamiento.cuerpo
	if lugar.startswith("reg:"):
		return id_cuerpo(lugar)
	return lugar


def ambito(a: str, b: str) -> str:
	"""Escala del trayecto entre dos ids del universo: orbita, sistema, galaxia o universo."""
	if id_galaxia(a) != id_galaxia(b):
		return "universo"
	if id_sistema(a) != id_sistema(b) or not id_sistema(a):
		return "galaxia"
	if id_cuerpo(a) and id_cuerpo(a) == id_cuerpo(b):
		return "orbita"
	return "sistema"


def distancia(mundo: Mundo, a: str, b: str) -> float:
	"""Distancia en la unidad del ámbito: UA, años luz o millones de años luz."""
	escala = ambito(a, b)
	if escala == "orbita":
		return 0.0
	u = uni()
	if escala == "sistema":
		try:
			return float(u.distancia(mundo.partida, a, b))
		except Exception:
			# Respaldo: diferencia de órbitas, suficiente para planificar.
			return abs(float(cuerpo(mundo, a).get("orbita_ua", 1.0)) - float(cuerpo(mundo, b).get("orbita_ua", 1.0)))
	if escala == "galaxia":
		return float(u.distancia(mundo.partida, id_sistema(a) or a, id_sistema(b) or b))
	return float(u.distancia(mundo.partida, id_galaxia(a), id_galaxia(b)))


def unidad(escala: str) -> str:
	"""Nombre de la unidad de distancia de un ámbito."""
	return {"sistema": "unidades astronómicas", "galaxia": "años luz", "universo": "millones de años luz"}.get(escala, "")


def cuerpo(mundo: Mundo, identificador: str) -> dict[str, Any]:
	"""Ficha real de un cuerpo (vacía si el id no es de un cuerpo)."""
	propio = id_cuerpo(identificador)
	if not propio:
		return {}
	return dict(uni().cuerpo(mundo.partida, propio))


def sistema(mundo: Mundo, identificador: str) -> dict[str, Any]:
	"""Ficha real de un sistema."""
	propio = id_sistema(identificador)
	return dict(uni().sistema(mundo.partida.semilla, propio)) if propio else {}


# --- Tiempo ------------------------------------------------------------------------

def anios_turno(mundo: Mundo) -> int:
	"""Años que dura un turno ahora mismo (lo marca la era del jugador)."""
	era = mundo.contenido.de("eras").get(mundo.era_de(mundo.partida.jugador), {})
	return max(1, int(era.get("anios_por_turno", 1)))


def turnos_de(mundo: Mundo, anios: float) -> int:
	"""Turnos que ocupa un número de años, como mínimo uno."""
	return max(1, math.ceil(anios / anios_turno(mundo)))


# --- Capacidades de edificios ---------------------------------------------------------

def capacidad_edificios(mundo: Mundo, asentamiento: E.Asentamiento, clave: str) -> float:
	"""Suma de un efecto propio de los edificios, ponderada por cantidad, condición y rendimiento."""
	edificios = mundo.contenido.de("edificios")
	total = 0.0
	for identificador, hecho in asentamiento.edificios.items():
		valor = edificios.get(identificador, {}).get("efectos", {}).get(clave, 0.0)
		if valor and hecho.activo:
			total += float(valor) * hecho.cantidad * hecho.condicion * hecho.rendimiento
	return total


def edificios_categoria(mundo: Mundo, asentamiento: E.Asentamiento, categoria: str) -> float:
	"""Número efectivo de edificios de una categoría (cantidad por condición)."""
	edificios = mundo.contenido.de("edificios")
	return sum(h.cantidad * h.condicion for i, h in asentamiento.edificios.items() if edificios.get(i, {}).get("categoria") == categoria and h.activo)


def tecs_que_faltan(mundo: Mundo, faccion: E.Faccion, tecnologias: list[str], minimo: str = E.TEC_PRODUCCION) -> list[str]:
	"""Nombres de las tecnologías pedidas que la facción no tiene al nivel indicado."""
	catalogo = mundo.contenido.de("tecnologias")
	return [catalogo.get(t, {}).get("nombre", t) for t in tecnologias if not mundo.tiene_tec(faccion, t, minimo)]


def nombre_recurso(mundo: Mundo, recurso: str) -> str:
	"""Nombre de un recurso para los mensajes."""
	return mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)


def valor_de(mundo: Mundo, coste: dict[str, float]) -> float:
	"""Valor orientativo de un lote de recursos según su valor base."""
	recursos = mundo.contenido.de("recursos")
	return sum(cantidad * float(recursos.get(recurso, {}).get("valor_base", 1.0)) for recurso, cantidad in coste.items())


def texto_faltas(mundo: Mundo, faltas: dict[str, float]) -> str:
	"""Lista «recurso cantidad» de lo que falta, para un hueco de mensaje."""
	return ", ".join(f"{nombre_recurso(mundo, r)} {c:.0f}" for r, c in sorted(faltas.items()))


def linaje_de(mundo: Mundo, faccion: E.Faccion) -> E.Linaje | None:
	"""Linaje (especie) de una facción, esté en la biosfera que esté."""
	for identificador in sorted(mundo.partida.biosferas):
		linaje = mundo.partida.biosferas[identificador].linajes.get(faccion.linaje)
		if linaje is not None:
			return linaje
	return None


def aviso_espaciado(mundo: Mundo, clave: str, cada: int = 5) -> bool:
	"""Verdadero si toca repetir un aviso recurrente (no más de una vez cada ``cada`` turnos)."""
	avisos = mundo.partida.banderas.setdefault("avisos_espacio", {})
	if clave in avisos and mundo.partida.turno - int(avisos[clave]) < cada:
		return False
	avisos[clave] = mundo.partida.turno
	return True


def crear_restos(mundo: Mundo, lugar: str, materiales: dict[str, float], origen: str, tecnologias: list[str] | None = None, nombre: str = "") -> str:
	"""Deja restos recuperables (de una nave o una colonia perdida) en un lugar del universo."""
	p = mundo.partida
	identificador = p.nuevo_id("res")
	p.restos[identificador] = {"id": identificador, "lugar": lugar, "materiales": {r: c for r, c in materiales.items() if c > 0},
		"origen": origen, "tecnologias": sorted(tecnologias or []), "turno": p.turno, "nombre": nombre}
	return identificador


def sacar_poblacion(asentamiento: E.Asentamiento, cantidad: float) -> float:
	"""Saca personas de un asentamiento repartidas por edades y devuelve las que de verdad salen."""
	total = asentamiento.cohortes.total()
	sale = max(0.0, min(cantidad, total))
	if total <= 0 or sale <= 0:
		return 0.0
	resto = 1.0 - sale / total
	asentamiento.cohortes.jovenes *= resto
	asentamiento.cohortes.adultos *= resto
	asentamiento.cohortes.mayores *= resto
	return sale


def meter_poblacion(asentamiento: E.Asentamiento, cantidad: float) -> None:
	"""Añade personas llegadas de fuera (quien llama las ha sacado antes de otro sitio)."""
	if cantidad > 0:
		asentamiento.cohortes.jovenes += cantidad * 0.25
		asentamiento.cohortes.adultos += cantidad * 0.70
		asentamiento.cohortes.mayores += cantidad * 0.05
