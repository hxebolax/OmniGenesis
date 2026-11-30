"""Transiciones entre eras, sin perder ni duplicar nada.

Una era no llega por una fecha ni por un contador: cada era declara en ``eras.json`` las
condiciones materiales, sociales y tecnológicas para **entrar** en ella, a menudo con varias
rutas alternativas, y las condiciones de **retroceso** que, si se mantienen unos turnos,
devuelven a la era anterior. Cada facción lleva su propia era: conviven niveles distintos.

Hay dos clases de transición:

- **Dentro de una fase** (cosmogénesis a evolución; primitiva a antigua...): cambia la era y
  nada más. Todo el estado sigue siendo el mismo.
- **De la fase biológica a la social** (evolución a primitiva): es la única conversión de
  entidades. Regla de agregación, documentada y probada:

  1. Los hábitats del mundo **son** las regiones de la fase social (mismos objetos).
  2. El linaje del jugador **es** la especie de su facción (mismo identificador).
  3. En las regiones más pobladas, la población del linaje se convierte en habitantes de un
     clan: cada unidad de población pasa a ser ``personas_por_unidad`` habitantes y se
     descuenta del linaje. Lo que no entra en un clan sigue en el linaje como población
     silvestre: no se pierde ni se cuenta dos veces.
  4. Los demás linajes con mente suficiente fundan sus propios pueblos, y otras regiones
     pobladas por la especie del jugador dan pueblos de la misma especie y otra cultura.
  5. La cronología, los identificadores y el clima no se tocan.
"""

from __future__ import annotations

import logging
from typing import Any

from .. import comun, condiciones
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

log = logging.getLogger(__name__)

FASES = ("biologica", "social")


def era_siguiente(mundo: Mundo, era: str) -> dict[str, Any] | None:
	"""Datos de la era que sigue a la indicada, o ``None`` si es la última."""
	orden = mundo.orden_era(era)
	for candidata in mundo.contenido.ordenados("eras"):
		if candidata["orden"] == orden + 1:
			return candidata
	return None


def era_anterior(mundo: Mundo, era: str) -> dict[str, Any] | None:
	"""Datos de la era anterior."""
	orden = mundo.orden_era(era)
	for candidata in mundo.contenido.ordenados("eras"):
		if candidata["orden"] == orden - 1:
			return candidata
	return None


def progreso(mundo: Mundo, faccion: E.Faccion | None = None) -> dict[str, Any]:
	"""Qué falta para la siguiente era, ruta a ruta y condición a condición (para explicarlo al jugador)."""
	p = mundo.partida
	if faccion is None:
		faccion = p.faccion_jugador()
	actual = faccion.era if faccion else p.era_mundo
	siguiente = era_siguiente(mundo, actual)
	if siguiente is None:
		return {"era": actual, "siguiente": "", "cumple": False, "rutas": []}
	cumple, detalle = condiciones.evaluar(mundo, faccion, [c for c in _sin_azar(siguiente.get("condiciones", []))])
	rutas = []
	for nombre, estados in detalle:
		rutas.append({"ruta": nombre, "cumple": all(e.cumple for e in estados),
			"condiciones": [{"texto": e.texto, "huecos": e.huecos or {}, "cumple": e.cumple, "actual": e.actual, "objetivo": e.objetivo} for e in estados]})
	return {"era": actual, "siguiente": siguiente["id"], "cumple": cumple, "rutas": rutas}


def _sin_azar(bloque: list[dict[str, Any]]) -> list[dict[str, Any]]:
	"""Copia de un bloque sin condiciones de azar, para consultarlo sin gastar tiradas."""
	limpio: list[dict[str, Any]] = []
	for elemento in bloque:
		if "todas" in elemento:
			limpio.append({**elemento, "todas": [c for c in elemento["todas"] if c.get("tipo") != "azar"]})
		elif elemento.get("tipo") != "azar":
			limpio.append(elemento)
	return limpio


# --- De la biología a la sociedad -----------------------------------------------------

def _inventario_inicial(mundo: Mundo, habitantes: float) -> dict[str, float]:
	"""Reservas con las que nace un clan: lo recolectado antes de asentarse, proporcional a su gente."""
	por_habitante = mundo.ajuste("eras", "reservas_iniciales", {"alimento": 3.0, "agua": 3.0, "madera": 0.6, "piedra": 0.3, "fibras": 0.3})
	return {recurso: cantidad * habitantes for recurso, cantidad in por_habitante.items() if recurso in mundo.contenido.de("recursos")}


def aptitud_social(mundo: Mundo, region: str) -> float:
	"""Lo buena que es una región para un primer asentamiento: comida, agua, madera y piedra a mano."""
	bio = mundo.partida.biosfera_natal()
	habitat = bio.habitats.get(region) if bio else None
	if habitat is None:
		return 0.0
	y = habitat.yacimientos
	if y.get("agua", 0.0) <= 0.0 or y.get("alimento", 0.0) <= 0.0:
		return 0.0
	return min(y.get("alimento", 0.0), 600.0) + 2.0 * min(y.get("madera", 0.0), 200.0) + min(y.get("piedra", 0.0), 200.0) + 0.5 * min(y.get("fibras", 0.0), 200.0) + 0.1 * habitat.capacidad


def _mejor_destino(mundo: Mundo, region: str, ocupadas: set[str]) -> str:
	"""Dónde se asienta la gente de una región: en ella si sirve, o en la mejor región vecina libre.

	Una especie puede prosperar donde un poblado no (hielo, mar abierto, desierto): al volverse
	sedentaria se instala en el mejor sitio que tiene cerca. La gente sale de su región de origen.
	"""
	bio = mundo.partida.biosfera_natal()
	habitat = bio.habitats.get(region) if bio else None
	candidatas = [region] + (sorted(habitat.vecinos) if habitat else [])
	candidatas = [r for r in candidatas if r not in ocupadas]
	if not candidatas:
		return region
	mejor = max(candidatas, key=lambda r: (aptitud_social(mundo, r) * (1.25 if r == region else 1.0), r))
	return mejor if aptitud_social(mundo, mejor) > 0.0 else region


def _fundar_pueblo(mundo: Mundo, linaje: E.Linaje, region_origen: str, es_jugador: bool, perfil: str, nombre: str = "", ocupadas: set[str] | None = None) -> E.Faccion | None:
	"""Convierte la población de un linaje en una región en el primer clan de una facción nueva."""
	p = mundo.partida
	unidades = linaje.poblacion.get(region_origen, 0.0)
	region = _mejor_destino(mundo, region_origen, ocupadas or set())
	if region in (ocupadas or set()):
		return None
	por_unidad = float(mundo.ajuste("eras", "personas_por_unidad", 1.0))
	maximo = float(mundo.ajuste("eras", "clan_inicial_max", 400.0))
	minimo = float(mundo.ajuste("eras", "clan_inicial_min", 60.0))
	habitantes = min(maximo, unidades * por_unidad)
	if habitantes < minimo:
		return None
	# Se descuenta del linaje exactamente lo que pasa al clan.
	linaje.poblacion[region_origen] = max(0.0, unidades - habitantes / por_unidad)
	faccion = comun.crear_faccion(mundo, nombre, linaje.id, "primitiva", es_jugador, perfil)
	if "jefatura_tribal" in mundo.contenido.de("gobiernos"):
		faccion.gobierno = "jefatura_tribal"
	comun.fundar_asentamiento(mundo, faccion, region, p.cuerpo_natal, habitantes, "campamento", inventario=_inventario_inicial(mundo, habitantes))
	faccion.conocido[p.cuerpo_natal] = 2
	faccion.conocido[region] = 3
	faccion.conocido[region_origen] = 3
	if ocupadas is not None:
		ocupadas.add(region)
	return faccion


def a_fase_social(mundo: Mundo, nombre_faccion: str = "") -> E.Faccion | None:
	"""Convierte el mundo biológico en un mundo de pueblos. Devuelve la facción del jugador."""
	from . import biologia

	p = mundo.partida
	bio = p.biosfera_natal()
	datos = biologia.datos_para_fase_social(mundo)
	if bio is None or not datos.get("linaje"):
		return None
	propio = bio.linajes[datos["linaje"]]
	regiones = sorted(datos["poblacion_por_region"].items(), key=lambda par: (-par[1], par[0]))
	if not regiones:
		return None
	ocupadas: set[str] = set()
	jugador = None
	# Se prueba primero la región de origen que da el mejor sitio para vivir, no solo la más poblada.
	regiones.sort(key=lambda par: (-aptitud_social(mundo, _mejor_destino(mundo, par[0], set())) * min(par[1], 400.0), par[0]))
	for region, _unidades in regiones:
		jugador = _fundar_pueblo(mundo, propio, region, True, "", nombre_faccion, ocupadas)
		if jugador is not None:
			break
	if jugador is None:
		return None
	perfiles = sorted(mundo.contenido.de("perfiles_ia"))
	rivales = 0
	candidatos: list[tuple[E.Linaje, str]] = []
	for rival in datos.get("rivales", []):
		linaje = bio.linajes.get(rival["linaje"])
		if linaje is not None:
			for region, _u in sorted(linaje.poblacion.items(), key=lambda par: (-par[1], par[0])):
				candidatos.append((linaje, region))
				break
	for region, _unidades in regiones:
		candidatos.append((propio, region))
	for linaje, region in candidatos:
		if rivales >= p.config.num_rivales:
			break
		perfil = mundo.azar.elegir(perfiles) if perfiles else ""
		nueva = _fundar_pueblo(mundo, linaje, region, False, perfil, "", ocupadas)
		if nueva is not None:
			rivales += 1
	p.fase = "social"
	p.era_mundo = "primitiva"
	p.banderas["transicion_social_turno"] = p.turno
	mundo.contar("era", "{pueblo} deja de ser solo una especie: nacen los primeros clanes, con fuego, palabra y memoria. Comienza la era de las sociedades primitivas.",
		jugador.id, jugador.capital, E.CRITICO, "era", "era_nueva", pueblo=jugador.nombre)
	return jugador


# --- Avance y retroceso ------------------------------------------------------------------

def _avanzar_biologica(mundo: Mundo) -> None:
	"""Cosmogénesis a evolución, y evolución a sociedades primitivas."""
	p = mundo.partida
	siguiente = era_siguiente(mundo, p.era_mundo)
	if siguiente is None or not condiciones.cumple(mundo, None, siguiente.get("condiciones", [])):
		p.banderas["era_estable"] = 0
		return
	# La condición debe sostenerse: un pico de un turno no es un ecosistema estable.
	estable = int(p.banderas.get("era_estable", 0)) + 1
	p.banderas["era_estable"] = estable
	if estable < int(mundo.ajuste("eras", "turnos_estables", 3)):
		return
	p.banderas["era_estable"] = 0
	if siguiente["fase"] == "social":
		a_fase_social(mundo)
		return
	p.era_mundo = siguiente["id"]
	mundo.contar("era", "Comienza una nueva era: {era}.", "", "", E.CRITICO, "era", "era_nueva", era=siguiente["nombre"])


def _avanzar_faccion(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Mira si una facción entra en la era siguiente o retrocede a la anterior."""
	siguiente = era_siguiente(mundo, faccion.era)
	if siguiente is not None and condiciones.cumple(mundo, faccion, siguiente.get("condiciones", [])):
		anterior_maxima = faccion.era_maxima
		faccion.era = siguiente["id"]
		if mundo.orden_era(faccion.era) > mundo.orden_era(faccion.era_maxima):
			faccion.era_maxima = faccion.era
		faccion.banderas["retroceso_turnos"] = 0
		if mundo.orden_era(faccion.era) > mundo.orden_era(anterior_maxima):
			texto = "{faccion} entra en una nueva era: {era}."
		else:
			texto = "{faccion} recupera lo perdido y vuelve a la era {era}."
		mundo.contar("era", texto, faccion.id, faccion.capital, E.CRITICO if faccion.es_jugador else E.NORMAL, "era", "era_nueva", faccion=faccion.nombre, era=siguiente["nombre"])
		return
	actual = mundo.contenido.de("eras").get(faccion.era, {})
	retroceso = actual.get("retroceso", [])
	anterior = era_anterior(mundo, faccion.era)
	if not retroceso or anterior is None or anterior["fase"] != "social":
		return
	if condiciones.cumple(mundo, faccion, retroceso):
		turnos = int(faccion.banderas.get("retroceso_turnos", 0)) + 1
		faccion.banderas["retroceso_turnos"] = turnos
		limite = int(mundo.ajuste("eras", "turnos_para_retroceder", 8))
		if turnos == max(1, limite // 2) and faccion.es_jugador:
			mundo.avisar("era", "Tu civilización está perdiendo lo que la sostiene en la era {era}. Si no se corrige, retrocederá.", E.IMPORTANTE, faccion.capital, "aviso_importante", era=actual.get("nombre", faccion.era))
		if turnos >= limite:
			faccion.era = anterior["id"]
			faccion.banderas["retroceso_turnos"] = 0
			mundo.contar("era", "{faccion} no puede sostener su nivel y retrocede a la era {era}. Lo construido y lo aprendido siguen ahí: se puede volver.",
				faccion.id, faccion.capital, E.CRITICO if faccion.es_jugador else E.NORMAL, "era", "crisis", faccion=faccion.nombre, era=anterior["nombre"])
	else:
		faccion.banderas["retroceso_turnos"] = 0


def turno(mundo: Mundo) -> None:
	"""Evalúa las transiciones de este turno."""
	p = mundo.partida
	if p.fase == "biologica":
		_avanzar_biologica(mundo)
		return
	for faccion in comun.facciones_vivas(mundo):
		_avanzar_faccion(mundo, faccion)
	jugador = p.faccion_jugador()
	if jugador is not None:
		p.era_mundo = jugador.era


def _orden_nombrar_pueblo(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Pone nombre a la civilización del jugador: ``nombre``."""
	faccion = comun.dueno(orden, mundo)
	nombre = str(orden.get("nombre", "")).strip()[:40]
	if faccion is None:
		return mal("Todavía no tienes una civilización a la que poner nombre.")
	if not nombre:
		return mal("Escribe un nombre.")
	anterior = faccion.nombre
	faccion.nombre = nombre
	from .. import nombres
	faccion.gentilicio = nombres.gentilicio(nombre)
	mundo.hecho("nombre", "{anterior} pasa a llamarse {nuevo}.", faccion.id, "", E.NORMAL, anterior=anterior, nuevo=nombre)
	return bien("Tu civilización se llama ahora {nombre}.", nombre=nombre)


ORDENES = {"nombrar_pueblo": _orden_nombrar_pueblo}
