"""Azar reproducible.

Hay dos necesidades distintas:

- ``Azar``: la corriente de la partida. Su estado se guarda, así que cargar y repetir las
  mismas órdenes da el mismo resultado.
- ``derivar``: azar sin estado para la generación perezosa del universo. El sistema 4.812 de
  una galaxia sale igual se visite el primero o el último, porque su generador nace de la
  semilla de la partida y de su propia clave, no de lo que se haya tirado antes.
"""

from __future__ import annotations

import hashlib
import random
from typing import Any, Sequence, TypeVar

T = TypeVar("T")


def semilla_de(*claves: Any) -> int:
	"""Entero de 64 bits estable a partir de cualquier combinación de claves."""
	texto = "\x1f".join(str(clave) for clave in claves)
	return int.from_bytes(hashlib.sha256(texto.encode("utf-8")).digest()[:8], "big")


def derivar(*claves: Any) -> "Azar":
	"""Generador independiente y reproducible para las claves dadas."""
	return Azar(semilla_de(*claves))


class Azar:
	"""Generador con estado guardable y los pocos métodos que usa la simulación."""

	def __init__(self, semilla: int = 0) -> None:
		self._rng = random.Random(semilla)

	def uniforme(self, minimo: float = 0.0, maximo: float = 1.0) -> float:
		"""Decimal entre ``minimo`` y ``maximo``."""
		return self._rng.uniform(minimo, maximo)

	def entero(self, minimo: int, maximo: int) -> int:
		"""Entero entre ``minimo`` y ``maximo``, ambos incluidos."""
		return self._rng.randint(minimo, maximo)

	def normal(self, media: float, desviacion: float) -> float:
		"""Valor de una distribución normal."""
		return self._rng.gauss(media, desviacion)

	def probabilidad(self, p: float) -> bool:
		"""Verdadero con probabilidad ``p`` (se recorta a 0..1)."""
		if p <= 0.0:
			return False
		if p >= 1.0:
			return True
		return self._rng.random() < p

	def elegir(self, opciones: Sequence[T]) -> T:
		"""Un elemento al azar. Falla si la lista está vacía, que siempre es un error de quien llama."""
		if not opciones:
			raise ValueError("No se puede elegir de una lista vacía")
		return opciones[self._rng.randrange(len(opciones))]

	def elegir_ponderado(self, opciones: Sequence[T], pesos: Sequence[float]) -> T:
		"""Un elemento al azar según sus pesos. Pesos nulos o negativos nunca salen."""
		limpios = [max(0.0, peso) for peso in pesos]
		total = sum(limpios)
		if not opciones or total <= 0.0:
			raise ValueError("No hay opciones con peso positivo")
		tirada = self._rng.random() * total
		acumulado = 0.0
		for opcion, peso in zip(opciones, limpios, strict=False):
			acumulado += peso
			if tirada < acumulado:
				return opcion
		return opciones[-1]

	def mezclar(self, elementos: Sequence[T]) -> list[T]:
		"""Copia desordenada de la lista."""
		copia = list(elementos)
		self._rng.shuffle(copia)
		return copia

	def estado(self) -> list[Any]:
		"""Estado interno en una forma que JSON admite."""
		version, interno, gauss = self._rng.getstate()
		return [version, list(interno), gauss]

	def restaurar(self, estado: list[Any]) -> None:
		"""Vuelve al estado devuelto por ``estado``."""
		version, interno, gauss = estado
		self._rng.setstate((version, tuple(interno), gauss))
