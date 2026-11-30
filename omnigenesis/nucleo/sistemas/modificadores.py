"""Modificadores de cada facción: el primer sistema del turno.

Gobierno, leyes, tecnologías, rasgos de la especie, megaestructuras, crisis y gobernantes
declaran ``efectos`` en los datos. Aquí se suman en ``Faccion.modificadores`` para que el resto
de sistemas solo tenga que preguntar ``mundo.mod(faccion, clave)``.

Nada es mágico: cada sumando conserva su origen y ``explicar_modificador`` lo enseña. La
bonificación de dificultad de la IA también aparece ahí, con su nombre, porque el jugador tiene
derecho a saber qué ventaja lleva cada rival.

Claves propias que este módulo entiende en los datos:

- En los rasgos: los efectos con prefijo ``soc_`` (``soc_educacion``) pasan a la fase social,
  multiplicados por el nivel del rasgo.
- En las facciones: ``banderas["temporales"]`` es una lista de ``{clave, valor, hasta, origen}``
  que caduca sola (la escriben los eventos y la política).
"""

from __future__ import annotations

from typing import Any

from .. import estado as E
from ..simulacion import Mundo

FASES = ("social",)

# Claves a las que se aplica la bonificación declarada de la IA.
CLAVES_DIFICULTAD = ("produccion_agricultura", "produccion_extraccion", "produccion_industria", "produccion_energia", "produccion_ciencia", "investigacion")

# Efecto de la personalidad de quien gobierna. Son pequeños: importan las instituciones.
EFECTOS_GOBERNANTE: dict[str, dict[str, float]] = {
	"administrador": {"capacidad_administrativa": 1.0, "corrupcion": -0.03},
	"carismatico": {"legitimidad": 0.06, "diplomacia": 0.05},
	"belicoso": {"militar_moral": 0.08, "diplomacia": -0.05},
	"erudito": {"investigacion": 0.06, "educacion": 0.03},
	"corrupto": {"corrupcion": 0.06, "impuestos_eficiencia": -0.05},
	"reformista": {"adopcion": 0.08, "estabilidad": -0.02},
	"piadoso": {"estabilidad": 0.04, "investigacion_basica": -0.04},
	"austero": {"mantenimiento": -0.05, "bienestar": -0.02},
}


def _numericos(efectos: Any, escala: float = 1.0) -> dict[str, float]:
	"""Se queda con los efectos que son números (los desbloqueos y textos no se suman)."""
	limpios: dict[str, float] = {}
	if not isinstance(efectos, dict):
		return limpios
	for clave, valor in efectos.items():
		# «efectos_parciales» es una marca de las megaestructuras por fases, no un modificador.
		if isinstance(valor, (int, float)) and not isinstance(valor, bool) and clave != "efectos_parciales":
			limpios[clave] = float(valor) * escala
	return limpios


def tecnologias_obsoletas(mundo: Mundo, faccion: E.Faccion) -> set[str]:
	"""Tecnologías cuyo efecto ya no cuenta porque otra adoptada las ha dejado atrás."""
	obsoletas: set[str] = set()
	tecnologias = mundo.contenido.de("tecnologias")
	for identificador, situacion in faccion.tecnologias.items():
		if situacion.estado == E.TEC_ADOPTADA:
			obsoletas.update(tecnologias.get(identificador, {}).get("obsoleta", []))
	return obsoletas


def _linaje_de(mundo: Mundo, faccion: E.Faccion) -> E.Linaje | None:
	"""Linaje fundador de la facción, esté en la biosfera que esté."""
	if not faccion.linaje:
		return None
	for cuerpo in sorted(mundo.partida.biosferas):
		linaje = mundo.partida.biosferas[cuerpo].linajes.get(faccion.linaje)
		if linaje is not None:
			return linaje
	return None


def _fuentes_de_otros_sistemas(mundo: Mundo, faccion: E.Faccion) -> list[tuple[str, str, dict[str, float]]]:
	"""Modificadores que calculan otros sistemas: megaestructuras a medio hacer, satélites, ascensión y socios de investigación."""
	import importlib
	import logging

	extra: list[tuple[str, str, dict[str, float]]] = []
	origenes = (("megaestructuras", "efectos_parciales_de", "megaestructura", "Megaestructuras en construcción"), ("misiones", "efectos_de", "satelites", "Satélites en órbita"),
		("dominios", "efectos_de", "ascension", "Camino de ascensión"))
	for modulo, funcion, clase, nombre in origenes:
		try:
			calcular = getattr(importlib.import_module(f"omnigenesis.nucleo.sistemas.{modulo}"), funcion)
		except (ImportError, AttributeError):
			logging.getLogger(__name__).debug("El sistema %s no ofrece %s", modulo, funcion, exc_info=True)
			continue
		efectos = {clave: float(valor) for clave, valor in sorted(calcular(mundo, faccion).items()) if isinstance(valor, (int, float)) and not isinstance(valor, bool) and valor}
		if efectos:
			extra.append((clase, nombre, efectos))
	socios = int(faccion.banderas.get("socios_investigacion", 0) or 0)
	if socios > 0:
		# Investigar con otros acelera el trabajo propio: un 5 % por socio, hasta un 20 %.
		extra.append(("tratado", "Investigación conjunta", {"investigacion": min(0.2, 0.05 * socios)}))
	return extra


def fuentes(mundo: Mundo, faccion: E.Faccion) -> list[tuple[str, str, dict[str, float]]]:
	"""Todo lo que modifica a una facción: ``(clase de origen, nombre, efectos ya escalados)``."""
	c = mundo.contenido
	p = mundo.partida
	lista: list[tuple[str, str, dict[str, float]]] = []
	gobierno = c.de("gobiernos").get(faccion.gobierno)
	if gobierno:
		lista.append(("gobierno", gobierno["nombre"], _numericos(gobierno.get("efectos"))))
	for identificador in faccion.leyes:
		ley = c.de("leyes").get(identificador)
		if ley:
			lista.append(("ley", ley["nombre"], _numericos(ley.get("efectos"))))
	obsoletas = tecnologias_obsoletas(mundo, faccion)
	for identificador in sorted(faccion.tecnologias):
		situacion = faccion.tecnologias[identificador]
		tecnologia = c.de("tecnologias").get(identificador)
		if not tecnologia or identificador in obsoletas:
			continue
		if E.ORDEN_TEC.index(situacion.estado) < E.ORDEN_TEC.index(E.TEC_PRODUCCION):
			continue
		# Una tecnología rinde según cuánta gente la usa de verdad, no desde el día en que se inventa.
		peso = 1.0 if situacion.estado == E.TEC_ADOPTADA else max(0.0, min(1.0, situacion.adopcion))
		efectos = _numericos(tecnologia.get("efectos"), peso)
		if efectos and peso > 0.0:
			lista.append(("tecnologia", tecnologia["nombre"], efectos))
	linaje = _linaje_de(mundo, faccion)
	if linaje:
		for rasgo, nivel in sorted(linaje.rasgos.items()):
			definicion = c.de("rasgos").get(rasgo)
			if not definicion or nivel <= 0:
				continue
			sociales = {clave[4:]: valor for clave, valor in _numericos(definicion.get("efectos"), float(nivel)).items() if clave.startswith("soc_")}
			if sociales:
				lista.append(("rasgo", definicion["nombre"], sociales))
	for identificador in sorted(p.megaproyectos):
		proyecto = p.megaproyectos[identificador]
		if proyecto.faccion != faccion.id or not proyecto.terminado:
			continue
		definicion = c.de("megaestructuras").get(proyecto.tipo)
		if definicion:
			lista.append(("megaestructura", proyecto.nombre or definicion["nombre"], _numericos(definicion.get("efectos"), max(0.0, proyecto.condicion))))
	for identificador in sorted(p.crisis):
		crisis = p.crisis[identificador]
		if crisis.faccion != faccion.id or not crisis.activa:
			continue
		definicion = c.de("crisis").get(crisis.tipo)
		if not definicion:
			continue
		mitigacion = 0.0
		for respuesta in definicion.get("respuestas", []):
			if respuesta.get("id") == crisis.respuesta:
				mitigacion = float(respuesta.get("mitigacion", 0.0))
		escala = crisis.gravedad * (1.0 - 0.6 * crisis.preparacion) * (1.0 - mitigacion)
		lista.append(("crisis", definicion["nombre"], _numericos(definicion.get("efectos"), max(0.0, escala))))
	rasgo_gobernante = faccion.banderas.get("rasgo_gobernante")
	if rasgo_gobernante in EFECTOS_GOBERNANTE and faccion.gobernante:
		lista.append(("gobernante", faccion.gobernante, dict(EFECTOS_GOBERNANTE[rasgo_gobernante])))
	for temporal in faccion.banderas.get("temporales", []):
		if temporal.get("hasta", 0) >= p.turno:
			lista.append(("temporal", str(temporal.get("origen", "")), {str(temporal["clave"]): float(temporal["valor"])}))
	lista.extend(_fuentes_de_otros_sistemas(mundo, faccion))
	bonificacion = p.config.bonificacion_ia
	if not faccion.es_jugador and abs(bonificacion - 1.0) > 1e-9:
		lista.append(("dificultad", "Bonificación de dificultad de la IA", {clave: bonificacion - 1.0 for clave in CLAVES_DIFICULTAD}))
	return lista


def recalcular(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Suma todas las fuentes en ``faccion.modificadores`` y retira los temporales caducados."""
	temporales = faccion.banderas.get("temporales")
	if temporales:
		vivos = [t for t in temporales if t.get("hasta", 0) >= mundo.partida.turno]
		if vivos:
			faccion.banderas["temporales"] = vivos
		else:
			faccion.banderas.pop("temporales", None)
	total: dict[str, float] = {}
	for _clase, _nombre, efectos in fuentes(mundo, faccion):
		for clave, valor in efectos.items():
			total[clave] = total.get(clave, 0.0) + valor
	faccion.modificadores = {clave: total[clave] for clave in sorted(total)}


def explicar_modificador(mundo: Mundo, faccion: E.Faccion, clave: str) -> list[tuple[str, float]]:
	"""De dónde sale un modificador: lista de ``(origen, valor)`` en el orden en que se suman."""
	return [(nombre, efectos[clave]) for _clase, nombre, efectos in fuentes(mundo, faccion) if clave in efectos and efectos[clave]]


def poner_temporal(mundo: Mundo, faccion: E.Faccion, clave: str, valor: float, turnos: int, origen: str) -> None:
	"""Añade un modificador que caduca solo al cabo de ``turnos``."""
	lista = faccion.banderas.setdefault("temporales", [])
	lista.append({"clave": clave, "valor": float(valor), "hasta": mundo.partida.turno + max(1, int(turnos)), "origen": origen})


def turno(mundo: Mundo) -> None:
	"""Recalcula los modificadores de todas las facciones vivas."""
	for identificador in sorted(mundo.partida.facciones):
		faccion = mundo.partida.facciones[identificador]
		if faccion.viva:
			recalcular(mundo, faccion)


ORDENES: dict[str, Any] = {}
