"""Lenguaje compacto para escribir sucesos y crisis.

Un suceso se escribe con ``ev(...)`` y sus efectos con tuplas cortas que el generador
convierte en las operaciones declarativas del juego:

- ``("tes", x)``: tesoro; ``x`` es relativo a la escala de la era (1.0 = un gasto serio).
- ``("rec", recurso, x)``: recurso del asentamiento, relativo a la escala de la era.
- ``("atr", atributo, delta)``: atributo de la facción (legitimidad, estabilidad, corrupcion, reputacion...).
- ``("ase", atributo, delta)``: atributo del asentamiento; ``("aset", ...)`` en todos.
- ``("pob", factor)``: población del asentamiento.
- ``("tmp", clave, valor, turnos, (origen))``: modificador temporal.
- ``("tec", fraccion)`` o ``("tec", fraccion, rama)``: impulso a la investigación.
- ``("grp", grupo, delta)``: satisfacción de un grupo de interés.
- ``("rel", con, opinion, confianza)``: relaciones con «vecinos» o «todos».
- ``("hab", atributo, delta)``: hábitat (contaminacion, degradacion, nutrientes).
- ``("ban", clave)``: deja una bandera: así se encadenan los sucesos.
- ``("edi", daño)``: daña edificios.

Las condiciones se escriben con los atajos de abajo. ``BAN`` y ``SIN`` son la base de las
cadenas: un suceso solo aparece si otro dejó (o no dejó) su bandera.
"""

from __future__ import annotations

from typing import Any


def P(n: float) -> dict[str, Any]:
	"""Población mínima."""
	return {"tipo": "poblacion_min", "valor": n}


def TEC(identificador: str, estado: str = "conocida") -> dict[str, Any]:
	"""Tener una tecnología (del mod si lleva su prefijo; si no, del juego)."""
	return {"tipo": "tec", "tec": identificador, "estado": estado}


def BAN(clave: str) -> dict[str, Any]:
	"""La facción tiene esa bandera (la dejó un suceso anterior)."""
	return {"tipo": "bandera", "clave": "hz_" + clave}


def SIN(clave: str) -> dict[str, Any]:
	"""La facción NO tiene esa bandera."""
	return {"tipo": "bandera", "clave": "hz_" + clave, "no": True}


def CAT(categoria: str, n: int) -> dict[str, Any]:
	"""Número mínimo de edificios de una categoría."""
	return {"tipo": "categoria_edificios_min", "categoria": categoria, "valor": n}


def FUERA(n: int, ambito: str = "cuerpo") -> dict[str, Any]:
	"""Asentamientos fuera del mundo natal (o en órbita, o en otro sistema)."""
	return {"tipo": "asentamientos_fuera_min", "ambito": ambito, "valor": n}


def SIS(n: int) -> dict[str, Any]:
	"""Sistemas estelares habitados."""
	return {"tipo": "sistemas_min", "valor": n}


def ASE(n: int) -> dict[str, Any]:
	"""Número de asentamientos."""
	return {"tipo": "asentamientos_min", "valor": n}


PAZ = {"tipo": "en_paz"}
GOB = {"tipo": "gobierno_formado"}


def ev(identificador: str, era_min: str, era_max: str, ambito: str, nombre: tuple[str, str], descripcion: tuple[str, str], condiciones: list[dict[str, Any]],
		*opciones: tuple[tuple[str, str], list[tuple[Any, ...]]], peso: float = 1.0, unico: bool = False) -> dict[str, Any]:
	"""Un suceso. La primera opción es la que se aplica si el jugador no decide."""
	return {"id": identificador, "era_min": era_min, "era_max": era_max, "ambito": ambito, "nombre": nombre, "descripcion": descripcion,
		"condiciones": condiciones, "opciones": list(opciones), "peso": peso, "unico": unico}


def cadena(prefijo: str, *pasos: tuple[Any, ...]) -> list[dict[str, Any]]:
	"""Una cadena narrativa: cada paso solo aparece cuando se ha vivido el anterior.

	Cada paso es ``(era_min, era_max, ámbito, (nombre), (descripción), condiciones extra, opciones...)``.
	El generador añade solo la condición «el paso anterior ya ocurrió» y la bandera que deja
	este paso, de modo que aquí solo se escribe la historia. Una opción puede dejar además una
	bandera propia (``("ban", "c3_cuarentena")``) para que pasos posteriores la tengan en cuenta.
	"""
	sucesos: list[dict[str, Any]] = []
	for indice, paso in enumerate(pasos, start=1):
		era_min, era_max, ambito, nombre, descripcion, condiciones, *opciones = paso
		previas = list(condiciones)
		if indice > 1:
			previas.append(BAN(f"{prefijo}_{indice - 1}"))
		con_bandera = [(texto, [*efectos, ("ban", f"{prefijo}_{indice}")]) for texto, efectos in opciones]
		sucesos.append(ev(f"{prefijo}_{indice}", era_min, era_max, ambito, nombre, descripcion, previas, *con_bandera, peso=3.0, unico=True))
	return sucesos
