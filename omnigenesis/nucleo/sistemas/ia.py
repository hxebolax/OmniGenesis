"""Inteligencia artificial de las civilizaciones que no dirige el jugador.

Cada facción de la IA es un agente con un **perfil** (``perfiles_ia.json``: pesos de sus
intereses), que cada turno:

1. **Percibe** (``percibir``): reúne lo que sabe. De sí misma lo sabe todo; de las demás, solo
   lo que cabe saber: las que ha contactado, sus asentamientos cartografiados o vecinos y una
   estimación de su fuerza con error. Las decisiones sobre otras facciones usan únicamente
   esta percepción; nunca el estado oculto del jugador.
2. **Genera candidatas**: acciones posibles con su utilidad y su motivo.
3. **Actúa**: ejecuta las mejores dando **las mismas órdenes que el jugador**, por el mismo
   camino y con las mismas comprobaciones. No tiene atajos.

No hay ventajas secretas. La única bonificación es ``config.bonificacion_ia``, elegida con la
dificultad y explicada por ``bonificacion_declarada``. El trabajo por turno está acotado
(``ajustes`` «ia»): con muchas facciones, se turnan.

Otros sistemas pueden proponer acciones a la IA definiendo
``sugerencias_ia(mundo, faccion) -> list[tuple[float, dict, str]]`` (utilidad, orden, motivo).

Órdenes de otros bloques que la IA usa si existen: ``construir`` (asentamiento, edificio),
``investigar``, ``construir_prototipo`` e ``industrializar`` (tec), ``fijar_impuestos`` (valor),
``adoptar_gobierno`` (gobierno), ``promulgar_ley`` (ley) y ``fundar_asentamiento`` (origen,
region, poblacion, inventario).
"""

from __future__ import annotations

import importlib
import json
import logging
import math
from typing import Any, Callable

from .. import comun, piloto
from .. import estado as E
from ..azar import derivar
from ..simulacion import SISTEMAS, Mundo, Resultado, mal
from . import conflictos, diplomacia

log = logging.getLogger(__name__)

FASES = ("social",)

Candidata = tuple[float, dict[str, Any], str]
# Solo funciones: se construye una vez y no guarda nada de ninguna partida.
_REGISTRO: dict[str, Callable[[Mundo, dict[str, Any]], Resultado]] = {}
_MODULOS: list[Any] = []

_PESO_CATEGORIA = {
	"agricultura": ("bienestar", 0.9), "extraccion": ("economia", 0.8), "industria": ("economia", 0.9), "energia": ("economia", 0.7),
	"ciencia": ("ciencia", 1.0), "servicios": ("bienestar", 0.8), "comercio": ("comercio", 0.9), "vivienda": ("expansion", 0.7),
	"transporte": ("comercio", 0.6), "gobierno": ("diplomacia", 0.5), "militar": ("militar", 0.8), "espacial": ("expansion", 0.9), "soporte": ("bienestar", 0.7),
}
_PESO_RAMA = (("milit", "militar"), ("cien", "ciencia"), ("fisic", "ciencia"), ("biolog", "ciencia"), ("econ", "economia"), ("indus", "economia"), ("agri", "bienestar"),
	("soci", "diplomacia"), ("polit", "diplomacia"), ("ecolog", "ecologia"), ("espac", "expansion"), ("comerc", "comercio"), ("energ", "economia"))


def registro_ordenes() -> dict[str, Callable[[Mundo, dict[str, Any]], Resultado]]:
	"""Todas las órdenes del juego por tipo, reunidas de los sistemas que existan."""
	if not _REGISTRO:
		for nombre in SISTEMAS:
			try:
				modulo = importlib.import_module(f"omnigenesis.nucleo.sistemas.{nombre}")
			except Exception:
				# Un sistema ausente o roto no impide a la IA usar los demás.
				log.debug("Sistema no disponible para la IA: %s", nombre, exc_info=True)
				continue
			_MODULOS.append(modulo)
			for tipo, funcion in getattr(modulo, "ORDENES", {}).items():
				_REGISTRO.setdefault(tipo, funcion)
	return _REGISTRO


def _ordenar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Da una orden por el mismo camino que el jugador. Un fallo se registra y cuenta como rechazo."""
	funcion = registro_ordenes().get(str(orden.get("tipo", "")))
	if funcion is None:
		return mal("Orden desconocida: {tipo}", tipo=orden.get("tipo"))
	try:
		return funcion(mundo, orden)
	except Exception:
		log.debug("La orden automática %s ha fallado", orden, exc_info=True)
		return mal("La orden no se ha podido ejecutar.")


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	"""Número de equilibrio de este sistema."""
	return float(mundo.ajuste("ia", clave, de_serie))


def pesos_de(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Pesos del perfil de la facción (vacío si no tiene)."""
	return mundo.contenido.de("perfiles_ia").get(faccion.perfil_ia, {}).get("pesos", {})


def bonificacion_declarada(mundo: Mundo) -> dict[str, Any]:
	"""Lo que la dificultad concede a la IA, para enseñárselo al jugador sin letra pequeña."""
	valor = float(mundo.partida.config.bonificacion_ia)
	return {"valor": valor, "texto": "Las civilizaciones rivales reciben un {puntos} por ciento más de ingresos." if valor > 1.0 else "Las civilizaciones rivales no reciben ninguna ventaja.",
		"huecos": {"puntos": round((valor - 1.0) * 100)}}


# --- Percepción ----------------------------------------------------------------

def asentamientos_visibles(mundo: Mundo, faccion: E.Faccion, de: str) -> list[E.Asentamiento]:
	"""Asentamientos de otra facción que esta conoce: cartografiados, vecinos o que fueron suyos."""
	p = mundo.partida
	propias: dict[str, set[str]] = {}
	for asentamiento in p.asentamientos_de(faccion.id):
		regiones = propias.setdefault(asentamiento.cuerpo, set())
		regiones.add(asentamiento.region)
		biosfera = p.biosferas.get(asentamiento.cuerpo)
		if biosfera is not None and asentamiento.region in biosfera.habitats:
			regiones.update(biosfera.habitats[asentamiento.region].vecinos)
	fueron_mios = {lugar for c in p.conflictos.values() for lugar, original in c.ocupados.items() if original == faccion.id}
	visibles = []
	for asentamiento in p.asentamientos_de(de):
		if faccion.conocido.get(asentamiento.id, 0) >= 1 or asentamiento.id in fueron_mios or asentamiento.region in propias.get(asentamiento.cuerpo, ()):
			visibles.append(asentamiento)
	return visibles


def percibir(mundo: Mundo, faccion: E.Faccion) -> dict[str, Any]:
	"""Lo que la facción sabe del mundo. Es la única fuente de las decisiones sobre los demás."""
	p = mundo.partida
	conocidas: dict[str, dict[str, Any]] = {}
	for otra in sorted(faccion.relaciones):
		rel = faccion.relaciones[otra]
		otro = p.facciones.get(otra)
		if otro is None or not rel.contacto or (not otro.viva and not otro.exiliada):
			continue
		comparacion = conflictos.comparar_fuerzas(mundo, faccion.id, otra)
		conocidas[otra] = {
			"nombre": otro.nombre, "opinion": rel.opinion, "confianza": rel.confianza, "amenaza": rel.amenaza, "en_guerra": rel.en_guerra,
			"traduccion": rel.traduccion, "fuerza_estimada": comparacion.get("estimada", 0.0), "certeza": comparacion.get("certeza", 0.0),
			"razon_fuerzas": comparacion.get("razon", 1.0), "reputacion": otro.reputacion,
			"tratados": sorted(t.tipo for t in p.tratados.values() if t.vigente and faccion.id in t.partes and otra in t.partes),
			"asentamientos": [a.id for a in asentamientos_visibles(mundo, faccion, otra)],
		}
	propios = sorted(p.asentamientos_de(faccion.id), key=lambda a: (-a.cohortes.total(), a.id))
	return {"propios": propios, "conocidas": conocidas, "fuerza_propia": conflictos.fuerza_total(mundo, faccion.id),
		"amenaza_maxima": max((c["amenaza"] for c in conocidas.values()), default=0.0), "en_guerra": [i for i, c in conocidas.items() if c["en_guerra"]]}


# --- Economía y ciencia --------------------------------------------------------

def edificios_disponibles(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> list[dict[str, Any]]:
	"""Edificios que se pueden encargar en un asentamiento, según el sistema de infraestructura o las reglas básicas."""
	fichas = mundo.contenido.de("edificios")
	try:
		from . import infraestructura
		bruto = infraestructura.edificios_disponibles(mundo, asentamiento.id)
		resultado = []
		for elemento in bruto:
			identificador = elemento if isinstance(elemento, str) else elemento.get("id", "")
			if isinstance(elemento, dict) and not elemento.get("puede", True):
				continue
			if identificador in fichas:
				resultado.append(fichas[identificador])
		return resultado
	except (ImportError, AttributeError, TypeError):
		log.debug("Infraestructura no ofrece edificios_disponibles; se usan las reglas básicas", exc_info=True)
	habitat = None
	biosfera = mundo.partida.biosferas.get(asentamiento.cuerpo)
	if biosfera is not None:
		habitat = biosfera.habitats.get(asentamiento.region)
	disponibles = []
	for identificador in sorted(fichas):
		ficha = fichas[identificador]
		if not mundo.era_alcanzada(faccion, str(ficha.get("era_minima", "primitiva"))):
			continue
		if any(not mundo.tiene_tec(faccion, t) for t in ficha.get("requiere_tec", [])):
			continue
		if ficha.get("unico") and identificador in asentamiento.edificios:
			continue
		yacimiento = ficha.get("requiere_yacimiento")
		if yacimiento and (habitat is None or habitat.yacimientos.get(yacimiento, 0.0) <= 0.0):
			continue
		disponibles.append(ficha)
	return disponibles


def puntuar_edificio(mundo: Mundo, asentamiento: E.Asentamiento, ficha: dict[str, Any], pesos: dict[str, float], prioridades: dict[str, int] | None = None) -> tuple[float, str]:
	"""Utilidad de construir un edificio en un asentamiento y el motivo principal."""
	clave, base = _PESO_CATEGORIA.get(str(ficha.get("categoria", "")), ("economia", 0.5))
	utilidad = base * float(pesos.get(clave, 0.5))
	motivo = "Encaja con sus prioridades."
	cubre = [r for r in ficha.get("salidas", {}) if asentamiento.carencias.get(r, 0.0) > 0]
	if cubre:
		utilidad += 1.0
		motivo = "Produce algo que falta en {lugar}."
	elif "alimento" in ficha.get("salidas", {}) and asentamiento.inventario.get("alimento", 0.0) < asentamiento.cohortes.total() * 0.5:
		utilidad += 0.6
		motivo = "Las reservas de alimento de {lugar} son escasas."
	ya = asentamiento.edificios.get(ficha["id"])
	if ya is not None:
		utilidad -= 0.08 * ya.cantidad
	if any(o.edificio == ficha["id"] for o in asentamiento.obras):
		utilidad -= 0.6
	if comun.falta_para(asentamiento.inventario, {r: float(c) for r, c in ficha.get("coste", {}).items()}):
		utilidad -= 0.35
	if asentamiento.desempleo < 0.03 and float(ficha.get("trabajadores", 0.0)) > 0:
		utilidad -= 0.3
	utilidad -= float(ficha.get("contaminacion", 0.0)) * float(pesos.get("ecologia", 0.2)) * 0.5
	if prioridades:
		utilidad += 0.25 * (prioridades.get(ficha["id"], 0) + prioridades.get(str(ficha.get("categoria", "")), 0))
	return utilidad, motivo


def tecnologias_disponibles(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Tecnologías que la facción podría empezar a investigar ahora."""
	fichas = mundo.contenido.de("tecnologias")
	try:
		from . import tecnologia
		bruto = tecnologia.disponibles(mundo, faccion)
		resultado = []
		for elemento in bruto:
			identificador = elemento if isinstance(elemento, str) else elemento.get("id", "")
			if identificador in fichas:
				resultado.append(fichas[identificador])
		return resultado
	except (ImportError, AttributeError, TypeError):
		log.debug("Tecnología no ofrece «disponibles»; se usan las reglas básicas", exc_info=True)
	tope = mundo.orden_era(faccion.era) + 1
	disponibles = []
	for identificador in sorted(fichas):
		ficha = fichas[identificador]
		if mundo.tiene_tec(faccion, identificador, E.TEC_CONOCIDA) or identificador in faccion.investigando:
			continue
		if mundo.orden_era(str(ficha.get("era", "primitiva"))) > tope:
			continue
		if any(not mundo.tiene_tec(faccion, t, E.TEC_CONOCIDA) for t in ficha.get("requiere", [])):
			continue
		alguna = ficha.get("requiere_alguna", [])
		if alguna and not any(mundo.tiene_tec(faccion, t, E.TEC_CONOCIDA) for t in alguna):
			continue
		if any(mundo.tiene_tec(faccion, t, E.TEC_CONOCIDA) for t in ficha.get("excluye", [])):
			continue
		disponibles.append(ficha)
	return disponibles


def puntuar_tecnologia(mundo: Mundo, faccion: E.Faccion, ficha: dict[str, Any], pesos: dict[str, float], prioridades: dict[str, int] | None = None) -> float:
	"""Utilidad de investigar una tecnología."""
	rama = str(ficha.get("rama", "")).lower()
	clave = next((peso for trozo, peso in _PESO_RAMA if trozo in rama), "economia")
	utilidad = 0.4 + float(pesos.get(clave, 0.5))
	# Las baratas y las de la era actual primero: el saber se construye por pasos.
	utilidad -= 0.15 * max(0, mundo.orden_era(str(ficha.get("era", faccion.era))) - mundo.orden_era(faccion.era))
	utilidad -= min(0.4, float(ficha.get("coste", 0.0)) / 5000.0)
	if prioridades:
		utilidad += 0.3 * (prioridades.get(ficha["id"], 0) + prioridades.get(str(ficha.get("rama", "")), 0))
	return utilidad


def _candidatas_economia(mundo: Mundo, faccion: E.Faccion, per: dict[str, Any], pesos: dict[str, float]) -> list[Candidata]:
	"""Qué construir en cada asentamiento."""
	if "construir" not in registro_ordenes():
		return []
	candidatas: list[Candidata] = []
	from .. import planificacion
	for asentamiento in per["propios"][:8]:
		# Primero lo que la gente necesita, en la cantidad que hace falta (la misma cuenta que haría el jugador).
		if len(asentamiento.obras) < 6 and (mundo.partida.turno + len(asentamiento.id)) % 3 == 0:
			for orden in planificacion.obras_para_necesidades(mundo, faccion, asentamiento)[:2]:
				motivo = str(orden.pop("motivo", ""))
				candidatas.append((2.0, {**orden, "ordenada_por": "ia"}, motivo))
		if len(asentamiento.obras) >= 2:
			continue
		puntuados = []
		for ficha in edificios_disponibles(mundo, faccion, asentamiento):
			utilidad, motivo = puntuar_edificio(mundo, asentamiento, ficha, pesos)
			puntuados.append((utilidad, ficha["id"], motivo))
		for utilidad, edificio, motivo in sorted(puntuados, key=lambda c: (-c[0], c[1]))[:2]:
			candidatas.append((utilidad, {"tipo": "construir", "faccion": faccion.id, "asentamiento": asentamiento.id, "edificio": edificio, "ordenada_por": "ia"}, motivo))
	return candidatas


def _candidatas_ciencia(mundo: Mundo, faccion: E.Faccion, pesos: dict[str, float]) -> list[Candidata]:
	"""Qué investigar cuando no hay nada en marcha."""
	registro = registro_ordenes()
	candidatas: list[Candidata] = []
	# Saber no basta: lo conocido hay que llevarlo a prototipo y después a la industria.
	for identificador in sorted(faccion.tecnologias):
		situacion = faccion.tecnologias[identificador]
		if situacion.estado == E.TEC_CONOCIDA and "construir_prototipo" in registro:
			candidatas.append((0.85, {"tipo": "construir_prototipo", "faccion": faccion.id, "tec": identificador}, "Quiere llevar a la práctica lo que ya sabe."))
		elif situacion.estado == E.TEC_PROTOTIPO and "industrializar" in registro:
			candidatas.append((0.85, {"tipo": "industrializar", "faccion": faccion.id, "tec": identificador}, "Quiere producir en serie lo que ya ha probado."))
	candidatas = candidatas[:4]
	if "investigar" not in registro or faccion.investigando:
		return candidatas
	opciones = [(puntuar_tecnologia(mundo, faccion, ficha, pesos), ficha["id"]) for ficha in tecnologias_disponibles(mundo, faccion)]
	candidatas.extend((0.5 + utilidad, {"tipo": "investigar", "faccion": faccion.id, "tec": tec}, "Es el siguiente paso de su ciencia.") for utilidad, tec in sorted(opciones, key=lambda o: (-o[0], o[1]))[:2])
	return candidatas


def _candidatas_gobierno(mundo: Mundo, faccion: E.Faccion, per: dict[str, Any], pesos: dict[str, float]) -> list[Candidata]:
	"""Impuestos, forma de gobierno y leyes."""
	p = mundo.partida
	registro = registro_ordenes()
	candidatas: list[Candidata] = []
	if "fijar_impuestos" in registro:
		if faccion.tesoro < 0 and faccion.impuestos < 0.4:
			candidatas.append((0.9, {"tipo": "fijar_impuestos", "faccion": faccion.id, "valor": round(min(0.4, faccion.impuestos + 0.05), 2)}, "El tesoro está en números rojos."))
		elif faccion.estabilidad < 0.4 and faccion.impuestos > 0.1 and faccion.tesoro > _aj(mundo, "reserva_tesoro", 50.0) * 4:
			candidatas.append((0.7, {"tipo": "fijar_impuestos", "faccion": faccion.id, "valor": round(max(0.05, faccion.impuestos - 0.05), 2)}, "Hay descontento y el tesoro lo permite."))
	if "adoptar_gobierno" in registro and not faccion.gobierno and per["propios"]:
		opciones = []
		for identificador, ficha in sorted(mundo.contenido.de("gobiernos").items()):
			if mundo.era_alcanzada(faccion, str(ficha.get("era_minima", "primitiva"))) and all(mundo.tiene_tec(faccion, t) for t in ficha.get("requiere_tec", [])):
				opciones.append(identificador)
		if opciones:
			elegido = derivar(p.semilla, "gobierno", faccion.id, p.turno // 20).elegir(opciones)
			candidatas.append((0.8, {"tipo": "adoptar_gobierno", "faccion": faccion.id, "gobierno": elegido}, "Necesita una forma de gobierno."))
	if "adoptar_gobierno" in registro and faccion.gobierno and per["propios"] and p.turno % 25 == int(faccion.id[3:] or 0) % 25 and faccion.legitimidad > 0.55 and faccion.estabilidad > 0.55:
		# Reforma del estado: cuando la civilización ha cambiado de era, pasa a una forma de gobierno de su tiempo.
		try:
			from . import politica
			actual = mundo.contenido.de("gobiernos").get(faccion.gobierno, {})
			mejores = [g for g in politica.gobiernos_disponibles(mundo, faccion) if g["puede"] and not g["actual"]
				and mundo.orden_era(g["era_minima"]) > mundo.orden_era(str(actual.get("era_minima", "primitiva")))]
		except (ImportError, AttributeError):
			mejores = []
		if mejores:
			afinidad = lambda g: sum(float(v) * faccion.grupos[k].apoyo for k, v in g.get("afinidad", {}).items() if k in faccion.grupos)  # noqa: E731
			elegido = max(mejores, key=lambda g: (mundo.orden_era(g["era_minima"]), afinidad(g), g["id"]))
			candidatas.append((0.6, {"tipo": "adoptar_gobierno", "faccion": faccion.id, "gobierno": elegido["id"]}, "Su forma de gobierno se ha quedado anticuada para su era."))
	if "promulgar_ley" in registro and p.turno % 10 == int(faccion.id[3:] or 0) % 10 and faccion.legitimidad > 0.4:
		opciones = []
		for identificador, ficha in sorted(mundo.contenido.de("leyes").items()):
			if identificador in faccion.leyes or any(e in faccion.leyes for e in ficha.get("excluye", [])):
				continue
			if mundo.era_alcanzada(faccion, str(ficha.get("era_minima", "primitiva"))) and all(mundo.tiene_tec(faccion, t) for t in ficha.get("requiere_tec", [])):
				opciones.append(identificador)
		if opciones:
			elegida = mundo.azar.elegir(opciones)
			candidatas.append((0.45, {"tipo": "promulgar_ley", "faccion": faccion.id, "ley": elegida}, "Reforma acorde con su carácter."))
	return candidatas


def _candidatas_expansion(mundo: Mundo, faccion: E.Faccion, per: dict[str, Any], pesos: dict[str, float]) -> list[Candidata]:
	"""Fundar un asentamiento en una región vecina cuando sobra gente."""
	p = mundo.partida
	if "fundar_asentamiento" not in registro_ordenes() or not per["propios"]:
		return []
	origen = per["propios"][0]
	# Fundar es una empresa de una generación, no de cada turno: hay que dejar crecer lo fundado.
	reciente = p.turno - int(faccion.banderas.get("ia_ultima_fundacion", -999)) < int(_aj(mundo, "turnos_entre_fundaciones", 8))
	if reciente or origen.cohortes.total() < 600 or len(per["propios"]) >= 3 + int(8 * float(pesos.get("expansion", 0.5))):
		return []
	biosfera = p.biosferas.get(origen.cuerpo)
	if biosfera is None:
		return []
	ocupadas = {a.region for a in p.asentamientos.values() if not a.abandonado and a.cuerpo == origen.cuerpo}
	vecinas: set[str] = set()
	for asentamiento in per["propios"]:
		habitat = biosfera.habitats.get(asentamiento.region)
		if habitat is not None and asentamiento.cuerpo == origen.cuerpo:
			vecinas.update(v for v in habitat.vecinos if v in biosfera.habitats and v not in ocupadas)
	if not vecinas:
		return []
	mejor = max(sorted(vecinas), key=lambda r: biosfera.habitats[r].capacidad * biosfera.habitats[r].estabilidad)
	utilidad = 0.3 + 0.8 * float(pesos.get("expansion", 0.5))
	colonos = max(20, int(origen.cohortes.total() * 0.15))
	equipaje = {r: round(origen.inventario[r] * 0.15, 1) for r in ("alimento", "herramientas", "madera") if origen.inventario.get(r, 0.0) >= 10.0}
	return [(utilidad, {"tipo": "fundar_asentamiento", "faccion": faccion.id, "origen": origen.id, "region": mejor, "poblacion": colonos, "inventario": equipaje}, "Su población crece y hay tierra libre al lado.")]


# --- Diplomacia y guerra ----------------------------------------------------------

def conquistas_bastantes(mundo: Mundo, faccion: E.Faccion, otra: str) -> list[str]:
	"""Asentamientos tomados a ``otra`` si quien empezó la guerra ya tiene lo que buscaba; si no, lista vacía.

	Una guerra de la IA tiene un fin: tomar una parte del vecino, no borrarlo del mapa.
	"""
	p = mundo.partida
	guerra = conflictos.conflicto_entre(mundo, faccion.id, otra)
	if guerra is None or guerra.agresor != faccion.id:
		return []
	tomados = sorted(lugar for lugar, original in guerra.ocupados.items() if original == otra and lugar in p.asentamientos and p.asentamientos[lugar].faccion == faccion.id)
	total = len(p.asentamientos_de(otra)) + len(tomados)
	limite = max(1, math.ceil(total * float(_aj(mundo, "fraccion_de_conquista", 0.34))))
	return tomados if len(tomados) >= limite else []


def motivo_de_guerra(mundo: Mundo, faccion: E.Faccion, otra: str, dato: dict[str, Any], ventaja: float, pesos: dict[str, float]) -> tuple[float, str]:
	"""Cuánto empuja a la guerra lo que esta facción tiene contra otra, y la frase que lo explica.

	Los motivos se suman: una promesa rota, una frontera compartida que quiere para sí, un vecino
	al que ve indefenso y una rival que le disputa el primer puesto. Solo usa lo que la facción sabe.
	"""
	p = mundo.partida
	empuje = 0.0
	razon = ""
	expansion = float(pesos.get("expansion", 0.5))
	rival = p.facciones.get(otra)
	propias = {(a.cuerpo, a.region) for a in p.asentamientos_de(faccion.id)}
	if rival is not None and dato["asentamientos"] and len(p.asentamientos_de(faccion.id)) <= len(dato["asentamientos"]):
		empuje += float(_aj(mundo, "empuje_rivalidad", 0.12)) * float(pesos.get("agresividad", 0.3))
		razon = "Ve en {otra} a la rival que le disputa el primer puesto."
	if expansion >= 0.5 and any((p.asentamientos[i].cuerpo, p.asentamientos[i].region) in propias for i in dato["asentamientos"] if i in p.asentamientos):
		empuje += float(_aj(mundo, "empuje_frontera", 0.2))
		razon = "Le disputa a {otra} una tierra que las dos pueblan."
	if ventaja >= float(_aj(mundo, "ventaja_de_debilidad", 3.0)) and dato["asentamientos"]:
		empuje += float(_aj(mundo, "empuje_debilidad", 0.2))
		razon = "Ve a {otra} débil y casi sin defensas."
	if "promesa_rota" in diplomacia.casus_belli(mundo, faccion.id, otra):
		empuje += float(_aj(mundo, "empuje_promesa_rota", 0.3))
		razon = "No olvida las promesas que {otra} rompió."
	return empuje, razon


def _candidatas_diplomacia(mundo: Mundo, faccion: E.Faccion, per: dict[str, Any], pesos: dict[str, float]) -> list[Candidata]:
	"""Propuestas de tratado, de paz y declaraciones de guerra, siempre con lo que sabe."""
	p = mundo.partida
	candidatas: list[Candidata] = []
	ultimas = faccion.banderas.setdefault("ia_ultima_propuesta", {})
	espera = int(_aj(mundo, "turnos_entre_propuestas", 4))
	agresividad = float(pesos.get("agresividad", 0.3))
	for otra, dato in per["conocidas"].items():
		if dato["en_guerra"]:
			guerra = conflictos.conflicto_entre(mundo, faccion.id, otra)
			cansancio = guerra.cansancio.get(faccion.id, 0.0) if guerra else 0.0
			va_mal = dato["razon_fuerzas"] > 1.5 or not per["propios"]
			tomados = conquistas_bastantes(mundo, faccion, otra)
			if tomados and p.turno - int(ultimas.get(otra, -999)) >= espera:
				candidatas.append((1.5, {"tipo": "proponer_paz", "faccion": faccion.id, "a": otra, "ofrece": {}, "pide": {"asentamientos": tomados}}, "Ya ha tomado de {otra} lo que buscaba y ofrece la paz."))
				continue
			larga = guerra is None or p.turno - guerra.inicio_turno >= int(_aj(mundo, "guerra_minima", 10))
			if larga and (cansancio >= _aj(mundo, "cansancio_para_paz", 0.5) or va_mal) and p.turno - int(ultimas.get(otra, -999)) >= espera:
				candidatas.append((1.2, {"tipo": "proponer_paz", "faccion": faccion.id, "a": otra}, "La guerra con {otra} le cuesta demasiado."))
			continue
		if p.turno - int(ultimas.get(otra, -999)) >= espera:
			mejor: tuple[float, str] | None = None
			recelo = agresividad >= 0.45 and p.config.guerras != "ninguna" and motivo_de_guerra(mundo, faccion, otra, dato, 1.0 / dato["razon_fuerzas"] if dato["razon_fuerzas"] > 0 else 99.0, pesos)[0] > 0
			for tipo in ("comercio", "no_agresion", "fronteras", "investigacion_conjunta", "pacto_defensivo", "alianza", "federacion"):
				if tipo in dato["tratados"] or (recelo and tipo != "comercio"):
					continue
				utilidad, _razones = diplomacia.valora(mundo, faccion.id, E.Propuesta(de=faccion.id, para=otra, tipo=tipo))
				if utilidad > 0.05 and (mejor is None or utilidad > mejor[0]):
					mejor = (utilidad, tipo)
			if mejor is not None:
				candidatas.append((0.5 + min(0.6, mejor[0]), {"tipo": "proponer", "faccion": faccion.id, "para": otra, "tratado": mejor[1], "ofrece": {}, "pide": {}}, "Le conviene un acuerdo con {otra}."))
		# La guerra es una opción más, nunca una obligación: hace falta carácter, ventaja clara y ausencia de lazos.
		if p.config.guerras == "ninguna":
			continue
		lazos = any(t in dato["tratados"] for t in ("alianza", "federacion", "pacto_defensivo", "vasallaje"))
		atada = any(t in dato["tratados"] for t in ("no_agresion", "paz")) and float(pesos.get("lealtad", 0.5)) >= 0.3
		ventaja = 1.0 / dato["razon_fuerzas"] if dato["razon_fuerzas"] > 0 else 99.0
		# Cuanto más agresivo el carácter, menos enemistad necesita para atacar: un pueblo belicoso guerrea
		# también con vecinos que le son indiferentes; uno templado, solo con quien detesta.
		umbral_opinion = float(_aj(mundo, "opinion_para_atacar", -0.15)) + (agresividad - 0.45) * 0.4
		# Un motivo concreto (frontera disputada, promesa rota, vecino débil, rivalidad) pesa más que la simpatía.
		empuje, razon = motivo_de_guerra(mundo, faccion, otra, dato, ventaja, pesos)
		umbral_opinion += empuje
		# Tras una guerra hay una tregua larga con ese mismo vecino.
		ultima_guerra = max((c.fin_turno if c.fin_turno >= 0 else p.turno for c in p.conflictos.values() if {c.agresor, c.defensor} == {faccion.id, otra}), default=-999)
		en_tregua = p.turno - ultima_guerra < int(_aj(mundo, "tregua_minima", 80))
		desde = faccion.banderas.setdefault("ia_contacto_desde", {})
		desde.setdefault(otra, p.turno)
		preparativos = faccion.banderas.setdefault("ia_preparativos", {})
		quiere = (agresividad >= 0.45 and not lazos and not atada and not per["en_guerra"] and per["fuerza_propia"] > 0 and faccion.estabilidad > 0.4
				and dato["opinion"] < umbral_opinion and not en_tregua and dato["asentamientos"] and ventaja >= _aj(mundo, "ventaja_para_atacar", 1.6) and dato["certeza"] >= 0.35
				and p.turno - int(desde[otra]) >= int(_aj(mundo, "gracia_tras_contacto", 40)))
		if not quiere:
			# Si el vecino se arma o las cosas cambian, los preparativos se abandonan: la disuasión funciona.
			preparativos.pop(otra, None)
			continue
		if otra not in preparativos:
			# Nadie ataca por sorpresa: primero concentra tropas, y eso se ve desde el otro lado.
			preparativos[otra] = p.turno
			rival = p.facciones[otra]
			vista = comun.relacion(mundo, otra, faccion.id)
			vista.amenaza = max(vista.amenaza, 0.7)
			if rival.es_jugador:
				mundo.avisar("diplomacia", "{faccion} concentra tropas cerca de tus tierras. Si no refuerzas tus defensas o mejoras la relación, puede declararte la guerra.", E.IMPORTANTE, "", "aviso_importante", "", faccion=faccion.nombre)
			continue
		if p.turno - int(preparativos[otra]) >= int(_aj(mundo, "turnos_de_preparativos", 12)):
			preparativos.pop(otra, None)
			objetivo = "conquista" if float(pesos.get("expansion", 0.5)) >= 0.5 else "tributo"
			candidatas.append((agresividad * min(2.0, ventaja / 2.0), {"tipo": "declarar_guerra", "faccion": faccion.id, "contra": otra, "objetivo": objetivo}, razon or "Cree que puede vencer a {otra} y no le une nada a ella."))
	return candidatas


def _candidatas_militares(mundo: Mundo, faccion: E.Faccion, per: dict[str, Any], pesos: dict[str, float]) -> list[Candidata]:
	"""Reclutar en proporción a la amenaza, fortificar y, si hay guerra, atacar lo que conoce."""
	p = mundo.partida
	candidatas: list[Candidata] = []
	militar = float(pesos.get("militar", 0.5))
	en_guerra = bool(per["en_guerra"])
	ejercitos = conflictos.ejercitos_de(mundo, faccion.id)
	if per["propios"]:
		capital = comun.capital_de(mundo, faccion) or per["propios"][0]
		adultos = sum(a.cohortes.adultos for a in per["propios"])
		en_armas = sum(conflictos.personal_de(mundo, e.unidades) for e in ejercitos)
		objetivo = adultos * _aj(mundo, "fraccion_adultos_en_armas", 0.06) * (0.4 + militar) * (1.0 + 2.0 * per["amenaza_maxima"] + (1.0 if en_guerra else 0.0))
		if en_armas < objetivo and per["conocidas"]:
			for ficha in conflictos.unidades_disponibles(mundo, faccion)[:6]:
				personal = max(1.0, float(ficha.get("personal", 1.0)))
				cantidad = math.floor(min(10.0, (objetivo - en_armas) / personal))
				coste = {r: float(c) for r, c in ficha.get("coste", {}).items()}
				while cantidad >= 1 and comun.falta_para(capital.inventario, coste, cantidad):
					cantidad = math.floor(cantidad / 2)
				if cantidad >= 1:
					destino = next((e.id for e in ejercitos if e.lugar == capital.id and e.turnos_marcha == 0 and e.postura == "defender"), "")
					utilidad = 0.4 + militar * 0.4 + per["amenaza_maxima"] + (0.6 if en_guerra else 0.0)
					candidatas.append((utilidad, {"tipo": "reclutar", "faccion": faccion.id, "asentamiento": capital.id, "unidad": ficha["id"], "cantidad": cantidad, "ejercito": destino}, "Refuerza sus defensas ante lo que percibe."))
					break
		if per["amenaza_maxima"] > 0.4 and capital.fortificacion < 0.6 and not comun.falta_para(capital.inventario, conflictos.coste_fortificar(mundo, faccion)):
			candidatas.append((0.5 + per["amenaza_maxima"], {"tipo": "fortificar", "faccion": faccion.id, "asentamiento": capital.id}, "Se siente amenazada."))
	if not en_guerra:
		return candidatas
	objetivos: list[E.Asentamiento] = []
	for enemiga in per["en_guerra"]:
		if conquistas_bastantes(mundo, faccion, enemiga):
			# Ya tiene lo que buscaba: guarda lo tomado y no sigue avanzando.
			continue
		objetivos.extend(p.asentamientos[i] for i in per["conocidas"][enemiga]["asentamientos"] if i in p.asentamientos)
	for ejercito in sorted(ejercitos, key=lambda e: e.id):
		if ejercito.turnos_marcha > 0 or ejercito.postura == "atacar":
			continue
		origen = p.asentamientos.get(ejercito.lugar)
		ataque, _factores = conflictos.fuerza_ejercito(mundo, ejercito, False)
		alcanzables = [o for o in objetivos if origen is None or conflictos.turnos_de_marcha(mundo, origen, o) is not None]
		if not alcanzables or ataque <= 0:
			continue
		# Prefiere recuperar lo suyo y, después, el objetivo peor defendido que conoce.
		mios = {lugar for c in p.conflictos.values() for lugar, original in c.ocupados.items() if original == faccion.id}
		blanco = min(alcanzables, key=lambda o: (o.id not in mios, o.fortificacion + sum(o.guarnicion.values()) * 0.01, o.id))
		es_ultimo = origen is not None and origen.id == faccion.capital and len([e for e in ejercitos if e.lugar == origen.id]) == 1 and per["amenaza_maxima"] > 0.5
		if es_ultimo and blanco.id not in mios:
			continue
		candidatas.append((0.9 + militar * 0.3, {"tipo": "atacar", "faccion": faccion.id, "ejercito": ejercito.id, "objetivo": blanco.id}, "Está en guerra y conoce ese objetivo."))
	return candidatas


def _candidatas_progreso(mundo: Mundo, faccion: E.Faccion, per: dict[str, Any]) -> list[Candidata]:
	"""Lo que falta para la era siguiente, convertido en órdenes.

	La facción consulta las mismas condiciones que ve el jugador en «Progreso de era», elige la
	ruta a la que menos le falta y trabaja en lo que aún no cumple: investigar lo que se pide,
	levantar los edificios exigidos, legislar, unir sus pueblos con rutas. Sin esto las
	facciones crecían sin rumbo y se quedaban para siempre en su era.
	"""
	from .. import condiciones
	from . import eras

	registro = registro_ordenes()
	siguiente = eras.era_siguiente(mundo, faccion.era)
	if siguiente is None or (mundo.partida.turno + len(faccion.id)) % 2:
		return []
	bloque = siguiente.get("condiciones", [])
	rutas = [r["todas"] for r in bloque if "todas" in r] or ([bloque] if bloque else [])
	mejor: list[dict[str, Any]] | None = None
	for ruta in rutas:
		faltan = [c for c in ruta if c.get("tipo") != "azar" and not condiciones.evaluar_una(mundo, faccion, c).cumple]
		if mejor is None or len(faltan) < len(mejor):
			mejor = faltan
	if not mejor:
		return []
	propios: list[E.Asentamiento] = per["propios"]
	capital = next((a for a in propios if a.id == faccion.capital), propios[0] if propios else None)
	if capital is None:
		return []
	tecnologias = mundo.contenido.de("tecnologias")
	edificios = mundo.contenido.de("edificios")
	candidatas: list[Candidata] = []
	motivo = "Lo necesita para alcanzar la era siguiente."

	def investigar(tec: str) -> None:
		situacion = faccion.tecnologias.get(tec)
		if situacion is not None and situacion.estado == E.TEC_CONOCIDA and "construir_prototipo" in registro:
			candidatas.append((1.6, {"tipo": "construir_prototipo", "faccion": faccion.id, "tec": tec}, motivo))
		elif situacion is not None and situacion.estado == E.TEC_PROTOTIPO and "industrializar" in registro:
			candidatas.append((1.6, {"tipo": "industrializar", "faccion": faccion.id, "tec": tec}, motivo))
		elif (situacion is None or situacion.estado == E.TEC_INVESTIGANDO) and "investigar" in registro and len(faccion.investigando) < 2:
			from . import tecnologia
			pendientes = [paso["id"] if isinstance(paso, dict) else paso for paso in tecnologia.ruta_hasta(mundo, faccion, tec)]
			for previa in pendientes[:1]:
				if previa not in faccion.investigando:
					candidatas.append((1.6, {"tipo": "investigar", "faccion": faccion.id, "tec": previa}, motivo))

	for c in mejor:
		tipo = c.get("tipo")
		if tipo == "tec":
			investigar(c["tec"])
		elif tipo in ("tecs_era_fraccion_min", "tecs_era_min") and "investigar" in registro:
			de_la_era = sorted(i for i, t in tecnologias.items() if t.get("era") == c["era"] and not t.get("especulativa"))
			en_marcha = 0
			for identificador in de_la_era:
				situacion = faccion.tecnologias.get(identificador)
				if situacion is None or situacion.estado in (E.TEC_INVESTIGANDO, E.TEC_CONOCIDA, E.TEC_PROTOTIPO):
					investigar(identificador)
					en_marcha += 1
					if en_marcha >= 3:
						break
		elif tipo == "edificio_min" and "construir" in registro and c["edificio"] in edificios:
			if not any(o.edificio == c["edificio"] for o in capital.obras):
				for requerida in edificios[c["edificio"]].get("requiere_tec", []):
					if not mundo.tiene_tec(faccion, requerida):
						investigar(requerida)
				candidatas.append((1.5, {"tipo": "construir", "faccion": faccion.id, "asentamiento": capital.id, "edificio": c["edificio"], "ordenada_por": "ia"}, motivo))
		elif tipo == "categoria_edificios_min" and "construir" in registro:
			fichas = [f for f in edificios_disponibles(mundo, faccion, capital) if f.get("categoria") == c["categoria"]]
			if fichas and not any(edificios.get(o.edificio, {}).get("categoria") == c["categoria"] for o in capital.obras):
				ficha = max(fichas, key=lambda f: (mundo.orden_era(edificios[f["id"]].get("era_minima", "primitiva")), f["id"]))
				candidatas.append((1.5, {"tipo": "construir", "faccion": faccion.id, "asentamiento": capital.id, "edificio": ficha["id"], "ordenada_por": "ia"}, motivo))
		elif tipo == "leyes_min" and "promulgar_ley" in registro:
			from . import politica
			posibles = [ley for ley in politica.leyes_disponibles(mundo, faccion) if ley["puede"] and not ley["vigente"]]
			if posibles:
				ley = min(posibles, key=lambda ley: (ley["coste_legitimidad"], ley["id"]))
				candidatas.append((1.5, {"tipo": "promulgar_ley", "faccion": faccion.id, "ley": ley["id"]}, motivo))
		elif tipo == "rutas_min" and "crear_ruta" in registro and len(propios) >= 2:
			unidos = {(r.origen, r.destino) for r in mundo.partida.rutas.values() if r.faccion == faccion.id and r.activa}
			for otro in propios:
				if otro.id != capital.id and (capital.id, otro.id) not in unidos and (otro.id, capital.id) not in unidos:
					candidatas.append((1.5, {"tipo": "crear_ruta", "faccion": faccion.id, "origen": capital.id, "destino": otro.id}, motivo))
					break
	return candidatas[:6]


def _candidatas_ajenas(mundo: Mundo, faccion: E.Faccion) -> list[Candidata]:
	"""Sugerencias de otros sistemas (colonización, megaproyectos, exploración...)."""
	registro_ordenes()
	candidatas: list[Candidata] = []
	for modulo in _MODULOS:
		sugerir = getattr(modulo, "sugerencias_ia", None)
		if sugerir is None or modulo.__name__ == __name__:
			continue
		try:
			candidatas.extend((float(u), dict(o), str(m)) for u, o, m in sugerir(mundo, faccion))
		except Exception:
			log.debug("Las sugerencias de %s han fallado", modulo.__name__, exc_info=True)
	return candidatas


# --- Turno ----------------------------------------------------------------------

def candidatas_de(mundo: Mundo, faccion: E.Faccion) -> list[Candidata]:
	"""Todas las acciones que la facción se plantea este turno, de mayor a menor utilidad."""
	pesos = pesos_de(mundo, faccion)
	per = percibir(mundo, faccion)
	candidatas: list[Candidata] = []
	if not _aj(mundo, "piloto", 1.0):
		# Sin piloto (ajuste «piloto» a 0) la facción decide economía, ciencia y expansión por utilidades sueltas.
		candidatas.extend(_candidatas_progreso(mundo, faccion, per))
		candidatas.extend(_candidatas_economia(mundo, faccion, per, pesos))
		candidatas.extend(_candidatas_ciencia(mundo, faccion, pesos))
		candidatas.extend(_candidatas_expansion(mundo, faccion, per, pesos))
	candidatas.extend(_candidatas_gobierno(mundo, faccion, per, pesos))
	candidatas.extend(_candidatas_diplomacia(mundo, faccion, per, pesos))
	candidatas.extend(_candidatas_militares(mundo, faccion, per, pesos))
	candidatas.extend(_candidatas_ajenas(mundo, faccion))
	candidatas = candidatas[: int(_aj(mundo, "max_candidatas", 60))]
	riesgo = float(pesos.get("riesgo", 0.4))
	# Un poco de azar reproducible para que dos facciones con el mismo perfil no sean calcadas.
	con_ruido = [(u + mundo.azar.uniforme(0.0, 0.1 * riesgo), o, m) for u, o, m in candidatas]
	return sorted(con_ruido, key=lambda c: (-c[0], json.dumps(c[1], sort_keys=True, default=str)))


def _actuar(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Un turno de gobierno de una facción de la IA."""
	p = mundo.partida
	if not faccion.perfil_ia:
		perfiles = sorted(mundo.contenido.de("perfiles_ia"))
		if perfiles:
			faccion.perfil_ia = derivar(p.semilla, "perfil", faccion.id).elegir(perfiles)
	bonificacion = float(p.config.bonificacion_ia)
	if bonificacion > 1.0:
		extra = (bonificacion - 1.0) * sum(v for c, v in faccion.ingresos_ultimo.items() if v > 0 and c != "bonificacion_dificultad")
		faccion.tesoro += extra
		faccion.ingresos_ultimo["bonificacion_dificultad"] = extra
	diario: list[dict[str, Any]] = faccion.banderas.setdefault("ia_diario", [])
	if _aj(mundo, "piloto", 1.0) and p.asentamientos_de(faccion.id):
		_pilotar(mundo, faccion, diario)
	hechas = 0
	vistos: set[tuple[str, str]] = set()
	for utilidad, orden, motivo in candidatas_de(mundo, faccion):
		if hechas >= int(_aj(mundo, "max_acciones_por_faccion", 6)) or utilidad <= 0.0:
			break
		# Una sola acción de cada clase por asentamiento, ejército o interlocutor y turno.
		clave = (str(orden.get("tipo")), str(orden.get("asentamiento") or orden.get("ejercito") or orden.get("para") or orden.get("contra") or orden.get("a") or orden.get("tec") or ""))
		if clave in vistos:
			continue
		vistos.add(clave)
		resultado = _ordenar(mundo, orden)
		otra = str(orden.get("para") or orden.get("contra") or orden.get("a") or "")
		if orden["tipo"] == "fundar_asentamiento" and resultado.ok:
			faccion.banderas["ia_ultima_fundacion"] = p.turno
		if orden["tipo"] in ("proponer", "proponer_paz") and otra:
			faccion.banderas.setdefault("ia_ultima_propuesta", {})[otra] = p.turno
		lugar = p.asentamientos.get(str(orden.get("asentamiento", "")))
		diario.append({"turno": p.turno, "accion": orden["tipo"], "orden": {k: v for k, v in orden.items() if k != "faccion"}, "motivo": motivo,
			"huecos": {"otra": p.facciones[otra].nombre if otra in p.facciones else "", "lugar": lugar.nombre if lugar else ""}, "utilidad": round(utilidad, 3), "ok": resultado.ok})
		if resultado.ok:
			hechas += 1
	faccion.banderas["ia_diario"] = diario[-30:]


def _pilotar(mundo: Mundo, faccion: E.Faccion, diario: list[dict[str, Any]]) -> None:
	"""Economía, ciencia, expansión y espacio con la misma lógica competente que el jugador automático.

	La facción da sus órdenes por el camino de siempre y con lo que ella sabe. Las órdenes
	rechazadas se cuentan con su motivo en ``banderas["ia_rechazos"]`` (las más frecuentes), para
	poder ver por qué una civilización no avanza.
	"""
	pesos = pesos_de(mundo, faccion)
	mando = piloto.Mando(mundo, faccion, lambda orden: _ordenar(mundo, orden))
	# Un rival con muchos asentamientos no repasa todas sus ciudades cada vez: atiende siempre la capital y la
	# ciudad mayor y va rotando el resto. Es lo que hace soportable el turno de una partida larga.
	mando.ronda = int(_aj(mundo, "piloto_ronda", 3))
	mando.umbral_ronda = int(_aj(mundo, "piloto_umbral_ronda", 12))
	pacifica = float(pesos.get("militar", 0.3)) < 0.7
	piloto.gobernar(mando, pacifica)
	p = mundo.partida
	if mando.hechas:
		diario.append({"turno": p.turno, "accion": "pilotar", "orden": {}, "motivo": "Gobierna hacia lo que le falta para la era siguiente.",
			"huecos": {"otra": "", "lugar": ""}, "utilidad": float(mando.hechas), "ok": True})
	if mando.rechazos:
		acumulado: dict[str, int] = faccion.banderas.setdefault("ia_rechazos", {})
		for motivo, veces in mando.rechazos.items():
			acumulado[motivo] = acumulado.get(motivo, 0) + veces
		if len(acumulado) > 40:
			faccion.banderas["ia_rechazos"] = dict(sorted(acumulado.items(), key=lambda par: (-par[1], par[0]))[:40])


def turno(mundo: Mundo) -> None:
	"""Hace actuar a las facciones de la IA dentro del presupuesto de cómputo del turno."""
	p = mundo.partida
	agentes = [f for f in p.facciones.values() if not f.es_jugador and (f.viva or f.exiliada)]
	if not agentes:
		return
	maximo = max(1, int(_aj(mundo, "max_facciones_por_turno", 8)))
	tandas = math.ceil(len(agentes) / maximo)
	for indice, faccion in enumerate(agentes):
		if indice % tandas != p.turno % tandas:
			continue
		try:
			_actuar(mundo, faccion)
		except Exception:
			# Un fallo de una facción no debe dejar sin turno a las demás.
			log.exception("La IA de %s ha fallado en el turno %s", faccion.id, p.turno)


ORDENES: dict[str, Callable[[Mundo, dict[str, Any]], Resultado]] = {}


# --- Consultas ----------------------------------------------------------------------

def diario_de(mundo: Mundo, faccion: str) -> list[dict[str, Any]]:
	"""Últimas decisiones de una facción de la IA con su motivo (para depurar y para la crónica)."""
	f = mundo.partida.facciones.get(faccion)
	return list(f.banderas.get("ia_diario", [])) if f else []
