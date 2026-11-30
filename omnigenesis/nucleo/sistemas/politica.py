"""Sociedad y política: gobiernos, leyes, grupos de interés, legitimidad y conflicto interno.

No hay un sistema político «correcto». Cada gobierno (``gobiernos.json``) da ventajas, impone
costes y sufre **tensiones** que dependen del contexto: un imperio aguanta mal el tamaño, una
autocracia aguanta mal a una población educada, una democracia aguanta mal la desigualdad.

Piezas:

- **Grupos de interés** (``grupos.json``): aparecen con la era, tienen ``intereses`` (pesos sobre
  indicadores reales del país) y reaccionan a las leyes (``apoyos`` de cada ley) y al gobierno
  (``afinidad`` de cada gobierno). Su satisfacción y su radicalización mueven todo lo demás.
- **Legitimidad, corrupción y estabilidad**: se acercan cada turno a un objetivo calculado, y
  ``explicar_estabilidad`` enseña cada sumando.
- **Capacidad administrativa**: gobernar más asentamientos de los que el Estado abarca cuesta
  estabilidad y alimenta la corrupción.
- **Descontento** por asentamiento: protestas, huelgas, revueltas y, si nadie lo arregla,
  secesión (una facción nueva que se lleva asentamientos reales), golpe o guerra civil.
- **Sucesión**: herencia (con crisis sucesorias), elección, consejo, fuerza, consenso o algoritmo.

Claves propias en los datos:

- ``gobiernos``: ``afinidad`` ``{grupo: delta}``; ``tensiones`` con claves ``tamano``,
  ``desigualdad``, ``educacion``, ``guerra``, ``corrupcion``, ``autonomia``, ``descontento``.
- ``grupos``: ``intereses`` con claves de ``INDICADORES``; ``era_maxima`` opcional.
- En ``Faccion.banderas``: ``leyes_blindadas``, ``transicion_hasta``, ``gobernante_hasta``,
  ``rasgo_gobernante``, ``tendencia`` (grupo del gobernante), ``num_gobernantes``.
"""

from __future__ import annotations

import copy
from typing import Any

from .. import comun, nombres
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import eventos, modificadores

FASES = ("social",)

RASGOS_GOBERNANTE = sorted(modificadores.EFECTOS_GOBERNANTE)


# --- Medias e indicadores ---------------------------------------------------------

def _media(mundo: Mundo, faccion: E.Faccion, atributo: str, de_serie: float = 0.5) -> float:
	"""Media de un atributo de los asentamientos, ponderada por población."""
	lugares = mundo.partida.asentamientos_de(faccion.id)
	peso = sum(a.cohortes.total() for a in lugares)
	if peso <= 0:
		return de_serie
	return sum(float(getattr(a, atributo)) * a.cohortes.total() for a in lugares) / peso


def _en_guerra(faccion: E.Faccion) -> bool:
	return any(r.en_guerra for r in faccion.relaciones.values())


def _contaminacion(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Contaminación media de las regiones habitadas por la facción."""
	valores = []
	for asentamiento in mundo.partida.asentamientos_de(faccion.id):
		biosfera = mundo.partida.biosferas.get(asentamiento.cuerpo)
		habitat = biosfera.habitats.get(asentamiento.region) if biosfera else None
		if habitat is not None:
			valores.append(habitat.contaminacion)
	return sum(valores) / len(valores) if valores else 0.0


def indicadores(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Indicadores 0..1 del país que miran los grupos de interés."""
	p = mundo.partida
	lugares = p.asentamientos_de(faccion.id)
	rutas = sum(1 for r in p.rutas.values() if r.faccion == faccion.id and r.activa and not r.interrumpida_por)
	tropas = sum(sum(e.unidades.values()) for e in p.ejercitos.values() if e.faccion == faccion.id)
	religiosas = sum(1 for ley in faccion.leyes if mundo.contenido.de("leyes").get(ley, {}).get("ambito") == "religion")
	fuera = sum(1 for a in lugares if a.cuerpo != p.cuerpo_natal)
	return {
		"bienestar": _media(mundo, faccion, "bienestar"),
		"igualdad": 1.0 - _media(mundo, faccion, "desigualdad", 0.2),
		"orden": faccion.estabilidad,
		"libertad": comun.limitar(0.5 + mundo.mod(faccion, "libertad") - 0.3 * float(faccion.banderas.get("represion", 0.0))),
		"ciencia": _media(mundo, faccion, "educacion", 0.0),
		"comercio": comun.limitar(rutas / max(1.0, len(lugares))),
		"ecologia": 1.0 - comun.limitar(_contaminacion(mundo, faccion)),
		"militar": comun.limitar(tropas / max(1.0, comun.poblacion_de(mundo, faccion.id) * 0.02)),
		"fe": comun.limitar(0.3 + 0.25 * religiosas),
		"tradicion": comun.limitar(1.0 - 0.15 * float(faccion.banderas.get("cambios_recientes", 0.0))),
		"expansion": comun.limitar(0.3 + 0.1 * len(lugares) + 0.15 * fuera),
		"autonomia": _media(mundo, faccion, "autonomia", 0.0),
		"riqueza": comun.limitar(0.5 + faccion.tesoro / max(1.0, 50.0 * len(lugares) + abs(faccion.tesoro)) * 0.5 - 0.3 * comun.limitar(faccion.inflacion)),
		"honradez": 1.0 - faccion.corrupcion,
		"paz": 0.0 if _en_guerra(faccion) else 1.0,
	}


INDICADORES = ("bienestar", "igualdad", "orden", "libertad", "ciencia", "comercio", "ecologia", "militar", "fe", "tradicion", "expansion", "autonomia", "riqueza", "honradez", "paz")


# --- Grupos de interés ------------------------------------------------------------

def _grupos_de_la_era(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	orden = mundo.orden_era(faccion.era)
	lista = []
	for grupo in mundo.contenido.de("grupos").values():
		if mundo.orden_era(grupo["era_minima"]) > orden:
			continue
		if "era_maxima" in grupo and mundo.orden_era(grupo["era_maxima"]) < orden:
			continue
		lista.append(grupo)
	return sorted(lista, key=lambda g: g["id"])


def _satisfaccion_objetivo(mundo: Mundo, faccion: E.Faccion, grupo: dict[str, Any], valores: dict[str, float]) -> float:
	"""A dónde tiende la satisfacción de un grupo con el país tal como está."""
	objetivo = 0.5
	intereses = grupo.get("intereses", {})
	peso = sum(abs(float(v)) for v in intereses.values()) or 1.0
	for interes, valor in intereses.items():
		objetivo += float(valor) / peso * (valores.get(interes, 0.5) - 0.5) * 0.8
	for identificador in faccion.leyes:
		objetivo += float(mundo.contenido.de("leyes").get(identificador, {}).get("apoyos", {}).get(grupo["id"], 0.0))
	gobierno = mundo.contenido.de("gobiernos").get(faccion.gobierno, {})
	objetivo += float(gobierno.get("afinidad", {}).get(grupo["id"], 0.0))
	if faccion.banderas.get("tendencia") == grupo["id"]:
		objetivo += 0.1
	return comun.limitar(objetivo)


def _actualizar_grupos(mundo: Mundo, faccion: E.Faccion, valores: dict[str, float]) -> None:
	"""Crea los grupos que tocan por era, retira los que ya no existen y mueve apoyo y satisfacción."""
	vigentes = _grupos_de_la_era(mundo, faccion)
	ids = {g["id"] for g in vigentes}
	for sobrante in [i for i in faccion.grupos if i not in ids]:
		del faccion.grupos[sobrante]
	pesos: dict[str, float] = {}
	for grupo in vigentes:
		if grupo["id"] not in faccion.grupos:
			faccion.grupos[grupo["id"]] = E.GrupoInteres(0.0, 0.5, 0.0)
		# El peso de un grupo crece cuando el país se parece a lo que le importa.
		afinidad = sum(float(v) * valores.get(i, 0.5) for i, v in grupo.get("intereses", {}).items() if float(v) > 0)
		pesos[grupo["id"]] = max(0.02, float(grupo.get("peso_base", 1.0)) * (0.6 + afinidad))
	total = sum(pesos.values()) or 1.0
	for grupo in vigentes:
		estado = faccion.grupos[grupo["id"]]
		estado.apoyo += (pesos[grupo["id"]] / total - estado.apoyo) * 0.2
		objetivo = _satisfaccion_objetivo(mundo, faccion, grupo, valores)
		estado.satisfaccion = comun.limitar(estado.satisfaccion + (objetivo - estado.satisfaccion) * 0.2)
		if estado.satisfaccion < 0.3:
			estado.radicalizacion = comun.limitar(estado.radicalizacion + 0.04 + (0.3 - estado.satisfaccion) * 0.2)
		elif estado.satisfaccion > 0.45:
			estado.radicalizacion = comun.limitar(estado.radicalizacion - 0.05)
	suma = sum(g.apoyo for g in faccion.grupos.values())
	if suma > 0:
		for estado in faccion.grupos.values():
			estado.apoyo /= suma


# --- Capacidad, legitimidad, corrupción y estabilidad -------------------------------

def capacidad_administrativa(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Asentamientos que el Estado gobierna sin penalización."""
	base = float(mundo.ajuste("politica", "capacidad_base", 4.0))
	return max(1.0, base + mundo.mod(faccion, "capacidad_administrativa"))


def exceso_administrativo(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Cuánto se pasa la facción de su capacidad, como fracción (0 = no se pasa)."""
	capacidad = capacidad_administrativa(mundo, faccion)
	# Un asentamiento autónomo se gobierna a sí mismo: pesa menos sobre la administración central.
	carga = sum(1.0 - 0.7 * a.autonomia for a in mundo.partida.asentamientos_de(faccion.id))
	return max(0.0, carga - capacidad) / capacidad


def _tensiones(mundo: Mundo, faccion: E.Faccion) -> list[tuple[str, float]]:
	"""Tensiones contextuales del gobierno actual: (nombre, penalización de estabilidad)."""
	gobierno = mundo.contenido.de("gobiernos").get(faccion.gobierno, {})
	contexto = {
		"tamano": exceso_administrativo(mundo, faccion),
		"desigualdad": _media(mundo, faccion, "desigualdad", 0.2),
		"educacion": _media(mundo, faccion, "educacion", 0.0),
		"guerra": 1.0 if _en_guerra(faccion) else 0.0,
		"corrupcion": faccion.corrupcion,
		"autonomia": _media(mundo, faccion, "autonomia", 0.0),
		"descontento": _media(mundo, faccion, "descontento", 0.0),
	}
	nombres_tension = {
		"tamano": "Demasiado territorio para este gobierno", "desigualdad": "La desigualdad choca con este gobierno",
		"educacion": "Una población educada reclama más voz", "guerra": "Este gobierno lleva mal la guerra",
		"corrupcion": "La corrupción desacredita a este gobierno", "autonomia": "Las autonomías tiran del poder central",
		"descontento": "El descontento desborda las instituciones",
	}
	return [(nombres_tension[clave], float(valor) * contexto[clave]) for clave, valor in sorted(gobierno.get("tensiones", {}).items()) if clave in contexto and float(valor) * contexto[clave] > 0.001]


def explicar_estabilidad(mundo: Mundo, faccion: E.Faccion) -> list[tuple[str, float]]:
	"""Sumandos del objetivo de estabilidad, para que el jugador sepa qué tocar."""
	p = mundo.partida
	sumandos: list[tuple[str, float]] = [("Base", float(mundo.ajuste("politica", "estabilidad_base", 0.35)))]
	sumandos.append(("Legitimidad", 0.4 * faccion.legitimidad))
	sumandos.append(("Descontento en los asentamientos", -0.35 * _media(mundo, faccion, "descontento", 0.0)))
	exceso = exceso_administrativo(mundo, faccion)
	if exceso > 0:
		sumandos.append(("Más asentamientos de los que la administración abarca", -0.2 * min(2.0, exceso)))
	radicales = sum(g.apoyo * g.radicalizacion for g in faccion.grupos.values())
	if radicales > 0.001:
		sumandos.append(("Grupos radicalizados", -0.35 * radicales))
	if mundo.mod(faccion, "estabilidad"):
		sumandos.append(("Gobierno, leyes y tecnologías", mundo.mod(faccion, "estabilidad")))
	for nombre, valor in _tensiones(mundo, faccion):
		sumandos.append((nombre, -valor))
	if int(faccion.banderas.get("transicion_hasta", -1)) >= p.turno:
		sumandos.append(("Cambio de gobierno reciente", -float(mundo.ajuste("politica", "penalizacion_transicion", 0.15))))
	if not faccion.gobierno and mundo.orden_era(faccion.era) > mundo.orden_era("primitiva"):
		sumandos.append(("Sin gobierno constituido", -0.15))
	return sumandos


def _actualizar_indices(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Acerca legitimidad, corrupción y estabilidad a sus objetivos."""
	apoyo = sum(g.apoyo * (g.satisfaccion - 0.5) for g in faccion.grupos.values())
	objetivo_leg = 0.5 + mundo.mod(faccion, "legitimidad") + 0.6 * apoyo + 0.25 * (_media(mundo, faccion, "bienestar") - 0.5) - 0.3 * faccion.corrupcion
	objetivo_leg -= 0.1 * float(faccion.banderas.get("represion", 0.0))
	faccion.legitimidad = comun.limitar(faccion.legitimidad + (comun.limitar(objetivo_leg) - faccion.legitimidad) * 0.1)
	objetivo_cor = float(mundo.ajuste("politica", "corrupcion_base", 0.1)) + mundo.mod(faccion, "corrupcion") + 0.15 * min(2.0, exceso_administrativo(mundo, faccion))
	faccion.corrupcion = comun.limitar(faccion.corrupcion + (comun.limitar(objetivo_cor) - faccion.corrupcion) * 0.08)
	objetivo_est = comun.limitar(sum(valor for _nombre, valor in explicar_estabilidad(mundo, faccion)))
	faccion.estabilidad = comun.limitar(faccion.estabilidad + (objetivo_est - faccion.estabilidad) * 0.15)
	for clave in ("represion", "cambios_recientes"):
		if clave in faccion.banderas:
			faccion.banderas[clave] = max(0.0, float(faccion.banderas[clave]) - 0.1)
			if faccion.banderas[clave] <= 0.0:
				del faccion.banderas[clave]


def descontento_objetivo(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> float:
	"""Descontento al que tiende un asentamiento."""
	objetivo = 0.45 * (1.0 - asentamiento.bienestar) + 0.3 * asentamiento.desigualdad + 0.05 * min(4, len(asentamiento.carencias))
	objetivo += 0.2 * (1.0 - faccion.legitimidad) + 0.1 * asentamiento.desempleo - 0.25 * asentamiento.autonomia
	if asentamiento.cuerpo != mundo.partida.cuerpo_natal and asentamiento.id != faccion.capital:
		objetivo += 0.05
	if asentamiento.cultura and asentamiento.cultura != faccion.cultura:
		objetivo += 0.08
	return comun.limitar(objetivo)


# --- Gobernantes y sucesión ---------------------------------------------------------

def _nuevo_gobernante(mundo: Mundo, faccion: E.Faccion, tendencia: str = "") -> None:
	"""Nombra a quien gobierna, con su carácter y lo que le queda de mandato o de vida."""
	p = mundo.partida
	numero = int(faccion.banderas.get("num_gobernantes", 0)) + 1
	faccion.banderas["num_gobernantes"] = numero
	gobierno = mundo.contenido.de("gobiernos").get(faccion.gobierno, {})
	sucesion = gobierno.get("sucesion", "consejo")
	if sucesion in ("consenso", "algoritmo"):
		faccion.gobernante = ""
		faccion.banderas.pop("rasgo_gobernante", None)
		faccion.banderas["gobernante_hasta"] = p.turno + 10 ** 9
		return
	faccion.gobernante = nombres.persona(p.semilla, f"{faccion.id}:{numero}", faccion.cultura)
	faccion.banderas["rasgo_gobernante"] = mundo.azar.elegir(RASGOS_GOBERNANTE)
	if tendencia:
		faccion.banderas["tendencia"] = tendencia
	periodo = int(gobierno.get("periodo_electoral", 0))
	duracion = periodo if periodo > 0 else mundo.azar.entero(int(mundo.ajuste("politica", "reinado_min", 4)), int(mundo.ajuste("politica", "reinado_max", 14)))
	faccion.turno_sucesion = p.turno + duracion
	faccion.banderas["gobernante_hasta"] = faccion.turno_sucesion


def celebrar_elecciones(mundo: Mundo, faccion: E.Faccion) -> str:
	"""Elige gobernante según el apoyo y el ánimo de los grupos. Devuelve el grupo ganador."""
	grupos = sorted(faccion.grupos)
	if not grupos:
		_nuevo_gobernante(mundo, faccion)
		return ""
	anterior = faccion.banderas.get("tendencia", "")
	pesos = []
	for identificador in grupos:
		estado = faccion.grupos[identificador]
		# Quien gobierna rinde cuentas: si su grupo está contento repite, y si no, pierde.
		ventaja = 1.0 + (estado.satisfaccion - 0.5) if identificador == anterior else 1.0
		pesos.append(estado.apoyo * (0.4 + estado.radicalizacion + 0.6) * max(0.2, ventaja))
	ganador = mundo.azar.elegir_ponderado(grupos, pesos)
	_nuevo_gobernante(mundo, faccion, ganador)
	faccion.legitimidad = comun.limitar(faccion.legitimidad + float(mundo.ajuste("politica", "legitimidad_elecciones", 0.06)))
	faccion.grupos[ganador].satisfaccion = comun.limitar(faccion.grupos[ganador].satisfaccion + 0.1)
	faccion.grupos[ganador].radicalizacion = comun.limitar(faccion.grupos[ganador].radicalizacion - 0.15)
	nombre_grupo = mundo.contenido.de("grupos").get(ganador, {}).get("nombre", ganador)
	texto = "Elecciones en {pueblo}: gobierna {gobernante}, con el apoyo de {grupo}." if ganador == anterior or not anterior else "Vuelco electoral en {pueblo}: gobierna {gobernante}, con el apoyo de {grupo}."
	mundo.contar("eleccion", texto, faccion.id, "", E.NORMAL, "politica", "eleccion", pueblo=faccion.nombre, gobernante=faccion.gobernante, grupo=nombre_grupo)
	return ganador


def _sucesion(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Relevo de quien gobierna cuando acaba su mandato o su vida."""
	p = mundo.partida
	if not faccion.gobierno or p.turno < int(faccion.banderas.get("gobernante_hasta", faccion.turno_sucesion)):
		return
	gobierno = mundo.contenido.de("gobiernos").get(faccion.gobierno, {})
	sucesion = gobierno.get("sucesion", "consejo")
	anterior = faccion.gobernante
	if sucesion == "eleccion":
		celebrar_elecciones(mundo, faccion)
		return
	_nuevo_gobernante(mundo, faccion, faccion.banderas.get("tendencia", ""))
	if sucesion in ("consenso", "algoritmo"):
		return
	if sucesion == "herencia":
		riesgo = comun.limitar(float(mundo.ajuste("politica", "riesgo_sucesorio", 0.3)) - 0.25 * faccion.legitimidad)
		if mundo.azar.probabilidad(riesgo):
			faccion.estabilidad = comun.limitar(faccion.estabilidad - 0.15)
			faccion.legitimidad = comun.limitar(faccion.legitimidad - 0.1)
			mundo.contar("sucesion", "Muere {anterior} y la herencia se disputa en {pueblo}: {gobernante} se impone entre intrigas.", faccion.id, "", E.IMPORTANTE, "politica", "aviso_importante",
				anterior=anterior, pueblo=faccion.nombre, gobernante=faccion.gobernante)
			return
	elif sucesion == "fuerza":
		faccion.estabilidad = comun.limitar(faccion.estabilidad - 0.1)
	mundo.contar("sucesion", "{gobernante} sucede a {anterior} al frente de {pueblo}.", faccion.id, "", E.NORMAL, "politica", "", gobernante=faccion.gobernante, anterior=anterior or faccion.nombre, pueblo=faccion.nombre)


# --- Conflicto interno ---------------------------------------------------------------

def secesion(mundo: Mundo, faccion: E.Faccion, rebeldes: list[E.Asentamiento], guerra: bool = False) -> E.Faccion | None:
	"""Parte de la facción se independiza. Los asentamientos cambian de dueño: no se copian."""
	p = mundo.partida
	rebeldes = [a for a in rebeldes if a.faccion == faccion.id and not a.abandonado]
	if not rebeldes or len(rebeldes) >= len(p.asentamientos_de(faccion.id)):
		return None
	nueva = comun.crear_faccion(mundo, linaje=faccion.linaje, era=faccion.era, perfil_ia=faccion.perfil_ia or "equilibrado", origen=faccion.id)
	nueva.era_maxima = faccion.era_maxima
	nueva.cultura = rebeldes[0].cultura or faccion.cultura
	nueva.gobierno = faccion.gobierno
	nueva.leyes = list(faccion.leyes)
	nueva.tecnologias = copy.deepcopy(faccion.tecnologias)
	nueva.conocimiento_basico = faccion.conocimiento_basico
	nueva.conocido = dict(faccion.conocido)
	nueva.impuestos = faccion.impuestos
	nueva.legitimidad = 0.6
	nueva.estabilidad = 0.55
	poblacion_total = max(1.0, comun.poblacion_de(mundo, faccion.id))
	parte = sum(a.cohortes.total() for a in rebeldes) / poblacion_total
	# El tesoro y la deuda se reparten en proporción a la población que se va: nada se duplica.
	nueva.tesoro = max(0.0, faccion.tesoro) * parte
	faccion.tesoro -= nueva.tesoro
	nueva.deuda = faccion.deuda * parte
	faccion.deuda -= nueva.deuda
	ids = {a.id for a in rebeldes}
	for asentamiento in rebeldes:
		asentamiento.faccion = nueva.id
		asentamiento.descontento = max(0.0, asentamiento.descontento - 0.4)
		asentamiento.gobernador = ""
	nueva.capital = max(rebeldes, key=lambda a: (a.cohortes.total(), a.id)).id
	for ruta in p.rutas.values():
		if ruta.faccion == faccion.id and ruta.origen in ids and ruta.destino in ids:
			ruta.faccion = nueva.id
		elif ruta.faccion == faccion.id and (ruta.origen in ids or ruta.destino in ids):
			eventos.interrumpir_ruta(mundo, ruta, "secesion")
	for ejercito in p.ejercitos.values():
		if ejercito.faccion == faccion.id and ejercito.lugar in ids:
			ejercito.faccion = nueva.id
	for nave in p.naves.values():
		if nave.faccion == faccion.id and nave.lugar in ids and not nave.mision:
			nave.faccion = nueva.id
	if faccion.capital in ids:
		faccion.capital = ""
		comun.capital_de(mundo, faccion)
	for a, b in ((faccion.id, nueva.id), (nueva.id, faccion.id)):
		relacion = comun.relacion(mundo, a, b)
		relacion.contacto = True
		relacion.traduccion = 1.0
		relacion.opinion = -0.4
		relacion.confianza = -0.2
		relacion.en_guerra = guerra
	for otra, relacion in faccion.relaciones.items():
		if otra != nueva.id and relacion.contacto:
			copia = comun.relacion(mundo, nueva.id, otra)
			copia.contacto = True
			copia.traduccion = relacion.traduccion
			comun.relacion(mundo, otra, nueva.id).contacto = True
	_nuevo_gobernante(mundo, nueva)
	if guerra:
		conflicto = E.Conflicto(id=p.nuevo_id("con"), nombre="Guerra civil de {faccion}", nombre_huecos={"faccion": faccion.nombre}, agresor=nueva.id, defensor=faccion.id, objetivo="independencia", inicio_turno=p.turno, civil=True)
		p.conflictos[conflicto.id] = conflicto
	faccion.estabilidad = comun.limitar(faccion.estabilidad + 0.1)
	texto = "Estalla la guerra civil en {pueblo}: {lugares} se alzan y proclaman {nueva}." if guerra else "{lugares} rompen con {pueblo} y proclaman {nueva}."
	mundo.contar("secesion", texto, faccion.id, nueva.capital, E.CRITICO, "politica", "aviso_critico", pueblo=faccion.nombre, nueva=nueva.nombre, lugares=", ".join(a.nombre for a in rebeldes))
	return nueva


def _golpe(mundo: Mundo, faccion: E.Faccion, grupo: str) -> None:
	"""Un grupo radicalizado toma el poder por la fuerza."""
	gobiernos = [g for g in mundo.contenido.ordenados("gobiernos", "id") if g.get("sucesion") == "fuerza" and mundo.orden_era(g["era_minima"]) <= mundo.orden_era(faccion.era)]
	anterior = mundo.contenido.de("gobiernos").get(faccion.gobierno, {}).get("nombre", "")
	if gobiernos:
		faccion.gobierno = max(gobiernos, key=lambda g: (mundo.orden_era(g["era_minima"]), g["id"]))["id"]
	_nuevo_gobernante(mundo, faccion, grupo)
	faccion.legitimidad = 0.35
	faccion.estabilidad = comun.limitar(faccion.estabilidad + 0.15)
	faccion.banderas["transicion_hasta"] = mundo.partida.turno + int(mundo.ajuste("politica", "turnos_transicion", 4))
	faccion.grupos[grupo].radicalizacion = 0.0
	faccion.grupos[grupo].satisfaccion = 0.7
	nombre_grupo = mundo.contenido.de("grupos").get(grupo, {}).get("nombre", grupo)
	nuevo = mundo.contenido.de("gobiernos").get(faccion.gobierno, {}).get("nombre", "")
	mundo.contar("golpe", "Golpe en {pueblo}: {grupo} derriban el gobierno ({anterior}) e instauran {nuevo} bajo {gobernante}.", faccion.id, "", E.CRITICO, "politica", "aviso_critico",
		pueblo=faccion.nombre, grupo=nombre_grupo, anterior=anterior, nuevo=nuevo, gobernante=faccion.gobernante)


def _disturbios(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Protestas, huelgas y revueltas según el descontento; y lo que viene después si se ignoran."""
	p = mundo.partida
	lugares = p.asentamientos_de(faccion.id)
	umbral_protesta = float(mundo.ajuste("politica", "umbral_protesta", 0.55))
	umbral_revuelta = float(mundo.ajuste("politica", "umbral_revuelta", 0.8))
	rebeldes: list[E.Asentamiento] = []
	for asentamiento in lugares:
		objetivo = descontento_objetivo(mundo, faccion, asentamiento)
		asentamiento.descontento = comun.limitar(asentamiento.descontento + (objetivo - asentamiento.descontento) * 0.25)
		if asentamiento.descontento >= umbral_revuelta and mundo.azar.probabilidad(0.5):
			for edificado in asentamiento.edificios.values():
				edificado.condicion = comun.limitar(edificado.condicion - 0.08)
			asentamiento.bienestar = comun.limitar(asentamiento.bienestar - 0.05)
			mundo.contar("revuelta", "Revuelta en {lugar}: hay destrozos y el orden se tambalea.", faccion.id, asentamiento.id, E.IMPORTANTE, "politica", "protesta", lugar=asentamiento.nombre)
			if asentamiento.id != faccion.capital:
				rebeldes.append(asentamiento)
		elif asentamiento.descontento >= umbral_protesta and mundo.azar.probabilidad(0.35):
			if mundo.orden_era(faccion.era) >= mundo.orden_era("industrial") and mundo.azar.probabilidad(0.5):
				modificadores.poner_temporal(mundo, faccion, "produccion_industria", -0.08, 2, "Huelgas")
				mundo.contar("huelga", "Huelga en {lugar}: los talleres paran.", faccion.id, asentamiento.id, E.NORMAL, "politica", "protesta", lugar=asentamiento.nombre)
			else:
				mundo.contar("protesta", "Protestas en {lugar}.", faccion.id, asentamiento.id, E.NORMAL, "politica", "protesta", lugar=asentamiento.nombre)
	radical = max(sorted(faccion.grupos), key=lambda g: faccion.grupos[g].radicalizacion * faccion.grupos[g].apoyo, default="")
	muy_radical = bool(radical) and faccion.grupos[radical].radicalizacion >= float(mundo.ajuste("politica", "umbral_golpe", 0.75))
	if rebeldes and len(lugares) > 1 and faccion.estabilidad < float(mundo.ajuste("politica", "estabilidad_secesion", 0.3)):
		guerra = faccion.estabilidad < float(mundo.ajuste("politica", "estabilidad_guerra_civil", 0.15)) and muy_radical
		if mundo.azar.probabilidad(0.5):
			secesion(mundo, faccion, rebeldes, guerra)
			return
	if muy_radical and faccion.legitimidad < float(mundo.ajuste("politica", "legitimidad_golpe", 0.3)) and faccion.grupos[radical].apoyo >= 0.12 and mundo.azar.probabilidad(0.3):
		_golpe(mundo, faccion, radical)


def _existencia(mundo: Mundo, faccion: E.Faccion) -> bool:
	"""Exilio, reconstrucción o desaparición según lo que le quede a la facción. Devuelve si sigue activa en tierra."""
	p = mundo.partida
	if p.asentamientos_de(faccion.id):
		if faccion.exiliada:
			faccion.exiliada = False
			mundo.contar("reconstruccion", "{pueblo} vuelve a tener un hogar: empieza la reconstrucción.", faccion.id, "", E.IMPORTANTE, "politica", "exito", pueblo=faccion.nombre)
		return True
	supervivientes = sum(n.pasajeros for n in p.naves.values() if n.faccion == faccion.id) + float(faccion.banderas.get("refugiados", 0.0))
	dominios = any(d.faccion == faccion.id and not d.independiente for d in p.dominios.values())
	if supervivientes > 0 or dominios:
		if not faccion.exiliada and not dominios:
			faccion.exiliada = True
			mundo.contar("exilio", "{pueblo} ha perdido su último asentamiento, pero quedan supervivientes: comienza el exilio.", faccion.id, "", E.CRITICO, "politica", "aviso_critico", pueblo=faccion.nombre)
		return False
	faccion.viva = False
	faccion.exiliada = False
	mundo.contar("desaparicion", "{pueblo} desaparece de la historia.", faccion.id, "", E.CRITICO, "politica", "extincion", pueblo=faccion.nombre)
	return False


def turno(mundo: Mundo) -> None:
	"""Vida política de cada facción."""
	p = mundo.partida
	for identificador in sorted(p.facciones):
		faccion = p.facciones[identificador]
		if not faccion.viva or not _existencia(mundo, faccion):
			continue
		valores = indicadores(mundo, faccion)
		_actualizar_grupos(mundo, faccion, valores)
		if faccion.gobierno and not faccion.gobernante and "gobernante_hasta" not in faccion.banderas:
			_nuevo_gobernante(mundo, faccion)
		_sucesion(mundo, faccion)
		_actualizar_indices(mundo, faccion)
		_disturbios(mundo, faccion)


# --- Requisitos de gobiernos y leyes -------------------------------------------------

def _faltan_tecs(mundo: Mundo, faccion: E.Faccion, definicion: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
	motivos: list[tuple[str, dict[str, Any]]] = []
	if mundo.orden_era(definicion["era_minima"]) > mundo.orden_era(faccion.era):
		motivos.append(("Requiere la era {era}.", {"era": mundo.contenido.de("eras").get(definicion["era_minima"], {}).get("nombre", definicion["era_minima"])}))
	for tec in definicion.get("requiere_tec", []):
		if not mundo.tiene_tec(faccion, tec):
			motivos.append(("Requiere la tecnología {tec} en uso.", {"tec": mundo.contenido.de("tecnologias").get(tec, {}).get("nombre", tec)}))
	return motivos


def faltan_para_gobierno(mundo: Mundo, faccion: E.Faccion, gobierno: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
	"""Motivos por los que no se puede adoptar un gobierno."""
	motivos = _faltan_tecs(mundo, faccion, gobierno)
	if gobierno["id"] == faccion.gobierno:
		motivos.append(("Ya es el gobierno actual.", {}))
	if int(faccion.banderas.get("transicion_hasta", -1)) >= mundo.partida.turno:
		motivos.append(("El país aún está asimilando el último cambio de gobierno.", {}))
	return motivos


def faltan_para_ley(mundo: Mundo, faccion: E.Faccion, ley: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
	"""Motivos por los que no se puede promulgar una ley."""
	motivos = _faltan_tecs(mundo, faccion, ley)
	leyes = mundo.contenido.de("leyes")
	if ley["id"] in faccion.leyes:
		motivos.append(("Ya está en vigor.", {}))
	for vigente in faccion.leyes:
		if vigente in ley.get("excluye", []) or ley["id"] in leyes.get(vigente, {}).get("excluye", []):
			motivos.append(("Es incompatible con la ley {ley}; habría que derogarla antes.", {"ley": leyes.get(vigente, {}).get("nombre", vigente)}))
	coste = float(ley.get("coste_legitimidad", 0.03))
	if faccion.legitimidad < coste + float(mundo.ajuste("politica", "legitimidad_minima_legislar", 0.1)):
		motivos.append(("No hay legitimidad suficiente para imponerla: {actual} por ciento.", {"actual": round(faccion.legitimidad * 100)}))
	return motivos


def _reaccion_grupos(mundo: Mundo, faccion: E.Faccion, apoyos: dict[str, Any], signo: float) -> None:
	"""Los grupos reaccionan en el acto a una ley que les toca."""
	for grupo, valor in apoyos.items():
		if grupo in faccion.grupos:
			estado = faccion.grupos[grupo]
			estado.satisfaccion = comun.limitar(estado.satisfaccion + signo * float(valor) * 0.6)
			if signo * float(valor) < 0:
				estado.radicalizacion = comun.limitar(estado.radicalizacion + abs(float(valor)) * 0.3)


def _cambio(faccion: E.Faccion, peso: float) -> None:
	faccion.banderas["cambios_recientes"] = float(faccion.banderas.get("cambios_recientes", 0.0)) + peso


# --- Órdenes ---------------------------------------------------------------------------

def _adoptar_gobierno(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Cambia la forma de gobierno. Cuesta legitimidad y trae unos turnos de inestabilidad."""
	faccion = comun.dueno(orden, mundo)
	gobierno = mundo.contenido.de("gobiernos").get(str(orden.get("gobierno", "")))
	if faccion is None or gobierno is None:
		return mal("Ese gobierno no existe.")
	motivos = faltan_para_gobierno(mundo, faccion, gobierno)
	if motivos:
		return mal(motivos[0][0], **motivos[0][1])
	primero = not faccion.gobierno
	if not primero:
		coste = float(mundo.ajuste("politica", "coste_cambio_gobierno", 0.15))
		faccion.legitimidad = comun.limitar(faccion.legitimidad - coste)
		faccion.banderas["transicion_hasta"] = mundo.partida.turno + int(mundo.ajuste("politica", "turnos_transicion", 4))
		_cambio(faccion, 2.0)
	faccion.gobierno = gobierno["id"]
	faccion.banderas.pop("tendencia", None)
	_nuevo_gobernante(mundo, faccion)
	modificadores.recalcular(mundo, faccion)
	if primero:
		mundo.contar("gobierno", "{pueblo} se da su primer gobierno: {gobierno}.", faccion.id, "", E.IMPORTANTE, "politica", "exito", pueblo=faccion.nombre, gobierno=gobierno["nombre"])
		return bien("{pueblo} se constituye como {gobierno}.", pueblo=faccion.nombre, gobierno=gobierno["nombre"])
	mundo.contar("gobierno", "{pueblo} cambia de régimen: ahora es {gobierno}.", faccion.id, "", E.IMPORTANTE, "politica", "aviso_importante", pueblo=faccion.nombre, gobierno=gobierno["nombre"])
	return bien("Nuevo gobierno: {gobierno}. Habrá unos turnos de inestabilidad mientras se asienta.", gobierno=gobierno["nombre"])


def _promulgar_ley(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Pone en vigor una ley."""
	faccion = comun.dueno(orden, mundo)
	ley = mundo.contenido.de("leyes").get(str(orden.get("ley", "")))
	if faccion is None or ley is None:
		return mal("Esa ley no existe.")
	motivos = faltan_para_ley(mundo, faccion, ley)
	if motivos:
		return mal(motivos[0][0], **motivos[0][1])
	faccion.legitimidad = comun.limitar(faccion.legitimidad - float(ley.get("coste_legitimidad", 0.03)))
	faccion.leyes.append(ley["id"])
	_reaccion_grupos(mundo, faccion, ley.get("apoyos", {}), 1.0)
	_cambio(faccion, 1.0)
	modificadores.recalcular(mundo, faccion)
	mundo.hecho("ley", "{pueblo} promulga la ley {ley}.", faccion.id, "", E.NORMAL, pueblo=faccion.nombre, ley=ley["nombre"])
	return bien("Ley promulgada: {ley}.", ley=ley["nombre"])


def _derogar_ley(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Retira una ley. Si está blindada en la constitución hay que forzarlo, y sale caro."""
	faccion = comun.dueno(orden, mundo)
	ley = mundo.contenido.de("leyes").get(str(orden.get("ley", "")))
	if faccion is None or ley is None or ley["id"] not in faccion.leyes:
		return mal("Esa ley no está en vigor.")
	blindadas = faccion.banderas.get("leyes_blindadas", [])
	if ley["id"] in blindadas:
		if not orden.get("forzar"):
			return mal("La ley {ley} está blindada en la constitución. Derogarla exige forzar una reforma constitucional, que cuesta mucha legitimidad y estabilidad.", ley=ley["nombre"])
		faccion.legitimidad = comun.limitar(faccion.legitimidad - 0.2)
		faccion.estabilidad = comun.limitar(faccion.estabilidad - 0.15)
		blindadas.remove(ley["id"])
	else:
		faccion.legitimidad = comun.limitar(faccion.legitimidad - float(mundo.ajuste("politica", "coste_derogar", 0.03)))
	faccion.leyes.remove(ley["id"])
	_reaccion_grupos(mundo, faccion, ley.get("apoyos", {}), -1.0)
	_cambio(faccion, 1.0)
	modificadores.recalcular(mundo, faccion)
	mundo.hecho("ley", "{pueblo} deroga la ley {ley}.", faccion.id, "", E.NORMAL, pueblo=faccion.nombre, ley=ley["nombre"])
	return bien("Ley derogada: {ley}.", ley=ley["nombre"])


def _blindar_ley(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Mete una ley en la constitución: da seguridad a quien la apoya y ata las manos al futuro."""
	faccion = comun.dueno(orden, mundo)
	ley = mundo.contenido.de("leyes").get(str(orden.get("ley", "")))
	if faccion is None or ley is None or ley["id"] not in faccion.leyes:
		return mal("Solo se puede blindar una ley que esté en vigor.")
	blindadas = faccion.banderas.setdefault("leyes_blindadas", [])
	if ley["id"] in blindadas:
		return mal("La ley {ley} ya está blindada.", ley=ley["nombre"])
	minima = float(mundo.ajuste("politica", "legitimidad_blindar", 0.55))
	if faccion.legitimidad < minima:
		return mal("Blindar una ley exige una legitimidad de al menos {objetivo} por ciento; ahora es {actual}.", objetivo=round(minima * 100), actual=round(faccion.legitimidad * 100))
	faccion.legitimidad = comun.limitar(faccion.legitimidad - 0.08)
	blindadas.append(ley["id"])
	for grupo, valor in ley.get("apoyos", {}).items():
		if grupo in faccion.grupos and float(valor) > 0:
			faccion.grupos[grupo].satisfaccion = comun.limitar(faccion.grupos[grupo].satisfaccion + 0.05)
	mundo.hecho("constitucion", "{pueblo} blinda en su constitución la ley {ley}.", faccion.id, "", E.NORMAL, pueblo=faccion.nombre, ley=ley["nombre"])
	return bien("La ley {ley} queda blindada en la constitución.", ley=ley["nombre"])


def _asentamiento_propio(mundo: Mundo, faccion: E.Faccion | None, orden: dict[str, Any]) -> E.Asentamiento | None:
	asentamiento = mundo.partida.asentamientos.get(str(orden.get("asentamiento", "")))
	if faccion is None or asentamiento is None or asentamiento.faccion != faccion.id or asentamiento.abandonado:
		return None
	return asentamiento


def _conceder_autonomia(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Fija el grado de autogobierno de un asentamiento (0 a 1)."""
	faccion = comun.dueno(orden, mundo)
	asentamiento = _asentamiento_propio(mundo, faccion, orden)
	if asentamiento is None:
		return mal("Ese asentamiento no es tuyo.")
	try:
		nivel = float(orden.get("nivel"))
	except (TypeError, ValueError):
		return mal("El nivel de autonomía debe ser un número entre 0 y 1.")
	if not 0.0 <= nivel <= 1.0:
		return mal("El nivel de autonomía debe estar entre 0 y 1.")
	if nivel < asentamiento.autonomia:
		# Quitar autogobierno ya concedido siempre sienta mal.
		asentamiento.descontento = comun.limitar(asentamiento.descontento + (asentamiento.autonomia - nivel) * 0.5)
	asentamiento.autonomia = nivel
	mundo.hecho("autonomia", "{lugar} pasa a tener una autonomía del {nivel} por ciento.", faccion.id, asentamiento.id, E.DETALLE, lugar=asentamiento.nombre, nivel=round(nivel * 100))
	return bien("{lugar} tiene ahora una autonomía del {nivel} por ciento. Aporta menos al tesoro central y carga menos a la administración.", lugar=asentamiento.nombre, nivel=round(nivel * 100))


def _reprimir(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Sofoca el descontento por la fuerza: funciona ahora y se paga después."""
	faccion = comun.dueno(orden, mundo)
	asentamiento = _asentamiento_propio(mundo, faccion, orden)
	if asentamiento is None:
		return mal("Ese asentamiento no es tuyo.")
	if asentamiento.descontento < 0.2:
		return mal("En {lugar} no hay disturbios que reprimir.", lugar=asentamiento.nombre)
	asentamiento.descontento = comun.limitar(asentamiento.descontento - 0.3)
	asentamiento.bienestar = comun.limitar(asentamiento.bienestar - 0.08)
	asentamiento.cohortes.adultos *= 0.995
	faccion.legitimidad = comun.limitar(faccion.legitimidad - 0.05)
	faccion.banderas["represion"] = float(faccion.banderas.get("represion", 0.0)) + 1.0
	for estado in faccion.grupos.values():
		if estado.satisfaccion < 0.4:
			estado.radicalizacion = comun.limitar(estado.radicalizacion + 0.08)
	mundo.hecho("represion", "{pueblo} reprime los disturbios de {lugar}.", faccion.id, asentamiento.id, E.NORMAL, pueblo=faccion.nombre, lugar=asentamiento.nombre)
	return bien("Los disturbios de {lugar} se apagan por la fuerza. La legitimidad baja y los descontentos se radicalizan.", lugar=asentamiento.nombre)


def _grupo_de(mundo: Mundo, faccion: E.Faccion | None, orden: dict[str, Any]) -> tuple[E.GrupoInteres | None, str]:
	identificador = str(orden.get("grupo", ""))
	if faccion is None or identificador not in faccion.grupos:
		return None, ""
	return faccion.grupos[identificador], mundo.contenido.de("grupos").get(identificador, {}).get("nombre", identificador)


def _negociar_con_grupo(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Compra paz social con dinero del tesoro. Funciona, y engrasa la corrupción."""
	faccion = comun.dueno(orden, mundo)
	grupo, nombre = _grupo_de(mundo, faccion, orden)
	if grupo is None:
		return mal("Ese grupo no existe en tu sociedad.")
	poblacion = comun.poblacion_de(mundo, faccion.id)
	coste = max(1.0, poblacion * grupo.apoyo * float(mundo.ajuste("politica", "coste_negociar_por_habitante", 0.02)))
	if faccion.tesoro < coste:
		return mal("Contentar a {grupo} cuesta {coste} y el tesoro tiene {tesoro}.", grupo=nombre, coste=round(coste, 1), tesoro=round(faccion.tesoro, 1))
	faccion.tesoro -= coste
	grupo.satisfaccion = comun.limitar(grupo.satisfaccion + 0.15)
	grupo.radicalizacion = comun.limitar(grupo.radicalizacion - 0.2)
	faccion.corrupcion = comun.limitar(faccion.corrupcion + 0.01)
	return bien("Acuerdo con {grupo} por {coste}: su malestar se calma.", grupo=nombre, coste=round(coste, 1))


def _reformar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Reforma de fondo a favor de un grupo: lo integra, a costa de quienes quieren lo contrario."""
	faccion = comun.dueno(orden, mundo)
	grupo, nombre = _grupo_de(mundo, faccion, orden)
	if grupo is None:
		return mal("Ese grupo no existe en tu sociedad.")
	if faccion.legitimidad < 0.2:
		return mal("Con tan poca legitimidad nadie se cree una reforma.")
	faccion.legitimidad = comun.limitar(faccion.legitimidad - 0.05)
	grupo.satisfaccion = comun.limitar(grupo.satisfaccion + 0.25)
	grupo.radicalizacion = 0.0
	intereses = mundo.contenido.de("grupos").get(str(orden["grupo"]), {}).get("intereses", {})
	for otro, estado in faccion.grupos.items():
		if otro == orden["grupo"]:
			continue
		ajenos = mundo.contenido.de("grupos").get(otro, {}).get("intereses", {})
		# Pierden los grupos cuyos intereses van en sentido contrario.
		choque = sum(float(v) * float(ajenos.get(i, 0.0)) for i, v in intereses.items())
		if choque < 0:
			estado.satisfaccion = comun.limitar(estado.satisfaccion - 0.1)
	_cambio(faccion, 1.5)
	mundo.hecho("reforma", "{pueblo} emprende reformas en favor de {grupo}.", faccion.id, "", E.NORMAL, pueblo=faccion.nombre, grupo=nombre)
	return bien("Reforma en favor de {grupo}: dejan de ser un peligro, aunque sus adversarios lo llevan mal.", grupo=nombre)


def _convocar_elecciones(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Adelanta las elecciones, si el gobierno las admite."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay a quién dar la orden.")
	gobierno = mundo.contenido.de("gobiernos").get(faccion.gobierno, {})
	if gobierno.get("sucesion") != "eleccion":
		return mal("Este gobierno no elige a quien manda en las urnas.")
	ganador = celebrar_elecciones(mundo, faccion)
	return bien("Elecciones celebradas. Gobierna {gobernante}, con el apoyo de {grupo}.", gobernante=faccion.gobernante, grupo=mundo.contenido.de("grupos").get(ganador, {}).get("nombre", ganador))


ORDENES = {
	"adoptar_gobierno": _adoptar_gobierno, "promulgar_ley": _promulgar_ley, "derogar_ley": _derogar_ley, "blindar_ley": _blindar_ley,
	"conceder_autonomia": _conceder_autonomia, "reprimir": _reprimir, "negociar_con_grupo": _negociar_con_grupo, "reformar": _reformar,
	"convocar_elecciones": _convocar_elecciones,
}


# --- Consultas -------------------------------------------------------------------------

def _con_faltas(motivos: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
	return [{"texto": texto, "huecos": huecos} for texto, huecos in motivos]


def gobiernos_disponibles(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Todos los gobiernos, con si se pueden adoptar y qué falta."""
	lista = []
	for gobierno in mundo.contenido.de("gobiernos").values():
		motivos = faltan_para_gobierno(mundo, faccion, gobierno)
		lista.append({"id": gobierno["id"], "nombre": gobierno["nombre"], "descripcion": gobierno.get("descripcion", ""), "era_minima": gobierno["era_minima"],
			"sucesion": gobierno.get("sucesion", "consejo"), "efectos": dict(gobierno.get("efectos", {})), "tensiones": dict(gobierno.get("tensiones", {})),
			"afinidad": dict(gobierno.get("afinidad", {})), "actual": gobierno["id"] == faccion.gobierno, "puede": not motivos, "faltan": _con_faltas(motivos)})
	return sorted(lista, key=lambda g: (mundo.orden_era(g["era_minima"]), g["nombre"]))


def leyes_disponibles(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Todas las leyes, por ámbito, con si se pueden promulgar, qué falta y quién las apoya."""
	blindadas = faccion.banderas.get("leyes_blindadas", [])
	lista = []
	for ley in mundo.contenido.de("leyes").values():
		motivos = faltan_para_ley(mundo, faccion, ley)
		lista.append({"id": ley["id"], "nombre": ley["nombre"], "descripcion": ley.get("descripcion", ""), "ambito": ley["ambito"], "era_minima": ley["era_minima"],
			"efectos": dict(ley.get("efectos", {})), "apoyos": dict(ley.get("apoyos", {})), "coste_legitimidad": float(ley.get("coste_legitimidad", 0.03)),
			"vigente": ley["id"] in faccion.leyes, "blindada": ley["id"] in blindadas, "puede": not motivos, "faltan": _con_faltas(motivos)})
	return sorted(lista, key=lambda ley: (ley["ambito"], mundo.orden_era(ley["era_minima"]), ley["nombre"]))


def panorama_politico(mundo: Mundo, faccion: E.Faccion) -> dict[str, Any]:
	"""Resumen político para la interfaz y para la IA."""
	gobierno = mundo.contenido.de("gobiernos").get(faccion.gobierno, {})
	grupos = mundo.contenido.de("grupos")
	leyes = mundo.contenido.de("leyes")
	lugares = mundo.partida.asentamientos_de(faccion.id)
	return {
		"gobierno": faccion.gobierno, "nombre_gobierno": gobierno.get("nombre", ""), "sucesion": gobierno.get("sucesion", ""),
		"gobernante": faccion.gobernante, "rasgo_gobernante": faccion.banderas.get("rasgo_gobernante", ""), "tendencia": faccion.banderas.get("tendencia", ""),
		"turno_sucesion": faccion.turno_sucesion if faccion.gobernante else -1,
		"legitimidad": faccion.legitimidad, "corrupcion": faccion.corrupcion, "estabilidad": faccion.estabilidad,
		"capacidad_administrativa": capacidad_administrativa(mundo, faccion), "asentamientos": len(lugares), "exceso_administrativo": exceso_administrativo(mundo, faccion),
		"en_transicion": int(faccion.banderas.get("transicion_hasta", -1)) >= mundo.partida.turno,
		"leyes": [{"id": i, "nombre": leyes.get(i, {}).get("nombre", i), "blindada": i in faccion.banderas.get("leyes_blindadas", [])} for i in faccion.leyes],
		"grupos": [{"id": i, "nombre": grupos.get(i, {}).get("nombre", i), "apoyo": g.apoyo, "satisfaccion": g.satisfaccion, "radicalizacion": g.radicalizacion}
			for i, g in sorted(faccion.grupos.items(), key=lambda par: -par[1].apoyo)],
		"descontento": [{"id": a.id, "nombre": a.nombre, "descontento": a.descontento, "autonomia": a.autonomia} for a in sorted(lugares, key=lambda a: -a.descontento)],
		"estabilidad_detalle": explicar_estabilidad(mundo, faccion), "indicadores": indicadores(mundo, faccion),
		"exiliada": faccion.exiliada,
	}
