"""Síntesis de sonidos a partir de una receta declarativa.

Sirve para que un mod traiga sus propios sonidos sin grabar nada y sin código: describe cada
sonido en ``sonidos/recetas.json`` y ``herramientas/audio_de_mod.py`` escribe los ``.ogg``.
El resultado es reproducible: cada receta lleva su ``semilla``.

Formato de una receta::

	{"id": "hz_sal", "semilla": 101, "segundos": 0.9, "bucle": false, "pico": 0.6,
	 "capas": [
		{"tipo": "notas", "frecuencias": [523, 659, 784], "paso": 0.12, "duracion": 0.3, "timbre": "campana"},
		{"tipo": "ruido", "segundos": 0.4, "bajo": 2000, "alto": 8000, "ritmo": 9, "vol": 0.3, "inicio": 0.1}
	 ]}

Capas (todas admiten ``inicio`` en segundos y ``vol``):

- ``notas``: notas seguidas. ``frecuencias``, ``paso`` (segundos entre notas), ``duracion``, ``timbre``, ``ritmo`` (lo rápido que se apagan).
- ``acorde``: notas a la vez. ``frecuencias``, ``segundos``, ``timbre``, ``ataque``, ``caida``.
- ``barrido``: tono que sube o baja. ``desde``, ``hasta``, ``segundos``, ``timbre``, ``ritmo``.
- ``ruido``: ruido filtrado. ``segundos``, ``bajo``, ``alto``, ``ritmo`` (0 = sostenido), ``periodo`` (vaivén lento, para viento y olas).
- ``colchon``: acorde largo y suave para ambientes. ``frecuencias``, ``segundos``, ``timbre``.
- ``salpicado``: sonidos breves repartidos al azar (gotas, chasquidos, pájaros). ``cantidad``,
  ``desde`` y ``hasta`` (frecuencias), ``duracion``, ``timbre``, ``ritmo``.

Timbres: ``seno``, ``suave``, ``campana``, ``metal``, ``sierra``, ``cuadrada``.
En un bucle (``"bucle": true``) lo que se sale por el final da la vuelta y el empalme no se oye.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from . import sintesis as S

TIMBRES = ("seno", "suave", "campana", "metal", "sierra", "cuadrada")
TIPOS = ("notas", "acorde", "barrido", "ruido", "colchon", "salpicado")
MAX_SEGUNDOS = 40.0


def validar(receta: Any) -> list[str]:
	"""Problemas de una receta (lista vacía si se puede sintetizar)."""
	if not isinstance(receta, dict):
		return ["la receta debe ser un objeto"]
	problemas: list[str] = []
	identificador = receta.get("id", "?")
	if not isinstance(receta.get("id"), str):
		problemas.append("falta el «id»")
	segundos = receta.get("segundos", 1.0)
	if not isinstance(segundos, (int, float)) or not 0.05 <= segundos <= MAX_SEGUNDOS:
		problemas.append(f"{identificador}: «segundos» debe estar entre 0,05 y {MAX_SEGUNDOS:g}")
	capas = receta.get("capas")
	if not isinstance(capas, list) or not capas:
		problemas.append(f"{identificador}: necesita al menos una capa")
		return problemas
	for numero, capa in enumerate(capas, 1):
		if not isinstance(capa, dict) or capa.get("tipo") not in TIPOS:
			problemas.append(f"{identificador}, capa {numero}: «tipo» debe ser uno de {', '.join(TIPOS)}")
			continue
		if capa.get("timbre", "suave") not in TIMBRES:
			problemas.append(f"{identificador}, capa {numero}: timbre desconocido «{capa.get('timbre')}»")
		if capa["tipo"] in ("notas", "acorde", "colchon"):
			frecuencias = capa.get("frecuencias")
			if not isinstance(frecuencias, list) or not frecuencias or not all(isinstance(f, (int, float)) and 20 <= f <= 12000 for f in frecuencias):
				problemas.append(f"{identificador}, capa {numero}: «frecuencias» debe ser una lista de valores entre 20 y 12000")
		if capa["tipo"] in ("barrido", "salpicado"):
			for clave in ("desde", "hasta"):
				if not isinstance(capa.get(clave), (int, float)) or not 20 <= capa[clave] <= 12000:
					problemas.append(f"{identificador}, capa {numero}: «{clave}» debe estar entre 20 y 12000")
	return problemas


def _capa(rng: np.random.Generator, capa: dict[str, Any], total: float, bucle: bool) -> np.ndarray:
	"""Señal de una capa, ya colocada en un búfer de la duración total."""
	tipo = capa["tipo"]
	timbre = str(capa.get("timbre", "suave"))
	destino = np.zeros(int(S.SR * total))
	if tipo == "notas":
		trozo = S._sec([float(f) for f in capa["frecuencias"]], float(capa.get("paso", 0.12)), float(capa.get("duracion", 0.3)), timbre, float(capa.get("ritmo", 6.0)))
	elif tipo == "acorde":
		trozo = S._acorde([float(f) for f in capa["frecuencias"]], float(capa.get("segundos", total)), timbre, float(capa.get("ataque", 0.05)), float(capa.get("caida", 0.4)))
	elif tipo == "barrido":
		segundos = float(capa.get("segundos", total))
		trozo = S._onda(S._curva(float(capa["desde"]), float(capa["hasta"]), segundos), segundos, timbre)
		trozo = trozo * S._decae(len(trozo), float(capa.get("ritmo", 4.0)))
	elif tipo == "ruido":
		segundos = float(capa.get("segundos", total))
		trozo = S._filtro(S._ruido(rng, segundos), float(capa.get("bajo", 0.0)), float(capa.get("alto", S.SR / 2)))
		ritmo = float(capa.get("ritmo", 0.0))
		if ritmo > 0:
			trozo = trozo * S._decae(len(trozo), ritmo)
		elif not bucle:
			trozo = trozo * S._env(len(trozo), 0.05, 0.2)
		if capa.get("periodo"):
			trozo = trozo * S._lfo(segundos, float(capa["periodo"]), 0.35, 1.0, float(rng.uniform(0, 6.28)))[:len(trozo)]
		maximo = float(np.max(np.abs(trozo))) or 1.0
		trozo = trozo / maximo
	elif tipo == "colchon":
		trozo = S._pad([float(f) for f in capa["frecuencias"]], float(capa.get("segundos", total)), timbre)
	else:
		cantidad = int(capa.get("cantidad", 8))
		for _ in range(max(1, min(400, cantidad))):
			frecuencia = float(rng.uniform(min(capa["desde"], capa["hasta"]), max(capa["desde"], capa["hasta"])))
			nota = S._nota(frecuencia, float(capa.get("duracion", 0.15)), timbre, float(capa.get("ritmo", 10.0)))
			instante = float(rng.uniform(0, max(0.01, total - (0 if bucle else float(capa.get("duracion", 0.15))))))
			S._poner(destino, nota[: len(destino)], instante, float(rng.uniform(0.4, 1.0)))
		return destino * float(capa.get("vol", 1.0))
	trozo = np.asarray(trozo, dtype=np.float64)
	inicio = float(capa.get("inicio", 0.0))
	if bucle:
		S._poner(destino, trozo[: len(destino)], inicio, float(capa.get("vol", 1.0)))
	else:
		desde = int(S.SR * inicio)
		cabe = max(0, min(len(trozo), len(destino) - desde))
		destino[desde:desde + cabe] += trozo[:cabe] * float(capa.get("vol", 1.0))
	return destino


def sintetizar(receta: dict[str, Any]) -> np.ndarray:
	"""Sintetiza una receta. Devuelve mono float32 a la frecuencia del juego."""
	problemas = validar(receta)
	if problemas:
		raise ValueError("; ".join(problemas))
	total = float(receta.get("segundos", 1.0))
	bucle = bool(receta.get("bucle", False))
	semilla = int(receta.get("semilla", S.semilla_de(str(receta["id"]))))
	mezcla = np.zeros(int(S.SR * total))
	for numero, capa in enumerate(receta["capas"]):
		# Cada capa tiene su propio azar: cambiar una no altera las demás.
		mezcla += _capa(np.random.default_rng([semilla, numero]), capa, total, bucle)
	if not bucle:
		# Final sin chasquido.
		cola = min(len(mezcla), int(S.SR * 0.02))
		mezcla[-cola:] *= np.linspace(1.0, 0.0, cola)
	return S._norm(mezcla, float(receta.get("pico", 0.6)))
