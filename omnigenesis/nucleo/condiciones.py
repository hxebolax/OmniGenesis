"""Evaluador de condiciones declaradas en los datos.

Las transiciones de era, las crisis, los eventos y las victorias no se deciden con un contador
ni con una fecha: se declaran en JSON como condiciones materiales, sociales y tecnológicas, y
este módulo las evalúa y **explica**. Cada condición es ``{"tipo": ..., "valor": ..., ...}`` y
devuelve su estado con el valor actual y el objetivo, para que el jugador sepa qué le falta.

Un bloque de condiciones puede ser:

- una lista de condiciones (deben cumplirse todas), o
- una lista de **rutas** ``{"ruta": "nombre", "todas": [...]}`` (basta con cumplir una).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from . import estado as E
from .simulacion import Mundo


@dataclass
class Estado:
	"""Resultado de evaluar una condición."""

	cumple: bool
	texto: str
	actual: float = 0.0
	objetivo: float = 0.0
	huecos: dict[str, Any] | None = None


Evaluador = Callable[[Mundo, E.Faccion | None, dict[str, Any]], Estado]
EVALUADORES: dict[str, Evaluador] = {}


def condicion(tipo: str) -> Callable[[Evaluador], Evaluador]:
	"""Registra un evaluador. Otros módulos pueden añadir los suyos."""
	def registrar(funcion: Evaluador) -> Evaluador:
		EVALUADORES[tipo] = funcion
		return funcion
	return registrar


def _umbral(actual: float, objetivo: float, texto: str, **huecos: Any) -> Estado:
	"""Condición del tipo «al menos tanto»."""
	return Estado(actual + 1e-9 >= objetivo, texto, actual, objetivo, huecos)


def _asentamientos(mundo: Mundo, faccion: E.Faccion | None) -> list[E.Asentamiento]:
	return mundo.partida.asentamientos_de(faccion.id) if faccion else []


def _linaje(mundo: Mundo) -> E.Linaje | None:
	bio = mundo.partida.biosfera_natal()
	return bio.linajes.get(mundo.partida.linaje_jugador) if bio else None


# --- Fase biológica --------------------------------------------------------------

@condicion("etapa_prebiotica_min")
def _etapa(mundo, faccion, c):
	bio = mundo.partida.biosfera_natal()
	return _umbral(bio.etapa_prebiotica if bio else 0.0, c["valor"], "Química prebiótica avanzada")


@condicion("rasgo_min")
def _rasgo(mundo, faccion, c):
	linaje = _linaje(mundo)
	nombre = mundo.contenido.de("rasgos").get(c["rasgo"], {}).get("nombre", c["rasgo"])
	return _umbral(linaje.rasgos.get(c["rasgo"], 0) if linaje else 0, c.get("valor", 1), "Rasgo {rasgo} desarrollado", rasgo=nombre)


@condicion("suma_rasgos_min")
def _suma_rasgos(mundo, faccion, c):
	linaje = _linaje(mundo)
	total = sum(linaje.rasgos.get(r, 0) for r in c["rasgos"]) if linaje else 0
	return _umbral(total, c["valor"], c.get("texto", "Capacidades combinadas suficientes"))


@condicion("poblacion_linaje_min")
def _poblacion_linaje(mundo, faccion, c):
	linaje = _linaje(mundo)
	return _umbral(sum(linaje.poblacion.values()) if linaje else 0.0, c["valor"], "Población del linaje")


@condicion("habitats_ocupados_min")
def _habitats(mundo, faccion, c):
	linaje = _linaje(mundo)
	ocupados = sum(1 for v in linaje.poblacion.values() if v >= c.get("minimo", 10.0)) if linaje else 0
	return _umbral(ocupados, c["valor"], "Hábitats ocupados")


@condicion("linajes_vivos_min")
def _linajes(mundo, faccion, c):
	bio = mundo.partida.biosfera_natal()
	vivos = sum(1 for linaje in bio.linajes.values() if linaje.extinto_turno < 0) if bio else 0
	return _umbral(vivos, c["valor"], "Linajes vivos en el ecosistema")


@condicion("biodiversidad_min")
def _biodiversidad(mundo, faccion, c):
	bio = mundo.partida.biosfera_natal()
	media = sum(h.biodiversidad for h in bio.habitats.values()) / max(1, len(bio.habitats)) if bio else 0.0
	return _umbral(media, c["valor"], "Biodiversidad media")


@condicion("oxigeno_min")
def _oxigeno(mundo, faccion, c):
	bio = mundo.partida.biosfera_natal()
	return _umbral(bio.oxigeno if bio else 0.0, c["valor"], "Oxígeno en la atmósfera")


# --- Fase social -----------------------------------------------------------------

@condicion("poblacion_min")
def _poblacion(mundo, faccion, c):
	from . import comun
	return _umbral(comun.poblacion_de(mundo, faccion.id) if faccion else 0.0, c["valor"], "Población total")


@condicion("asentamientos_min")
def _n_asentamientos(mundo, faccion, c):
	validos = [a for a in _asentamientos(mundo, faccion) if a.cohortes.total() >= c.get("poblacion", 0)]
	return _umbral(len(validos), c["valor"], "Asentamientos estables")


@condicion("tec")
def _tec(mundo, faccion, c):
	nombre = mundo.contenido.de("tecnologias").get(c["tec"], {}).get("nombre", c["tec"])
	tiene = bool(faccion) and mundo.tiene_tec(faccion, c["tec"], c.get("estado", E.TEC_PRODUCCION))
	return Estado(tiene, "Tecnología {tec}", 1.0 if tiene else 0.0, 1.0, {"tec": nombre})


@condicion("tecs_era_min")
def _tecs_era(mundo, faccion, c):
	minimo = c.get("estado", E.TEC_ADOPTADA)
	cuenta = 0
	if faccion:
		for identificador in faccion.tecnologias:
			if mundo.contenido.de("tecnologias").get(identificador, {}).get("era") == c["era"] and mundo.tiene_tec(faccion, identificador, minimo):
				cuenta += 1
	nombre = mundo.contenido.de("eras").get(c["era"], {}).get("nombre", c["era"])
	return _umbral(cuenta, c["valor"], "Tecnologías de la era {era}", era=nombre)


@condicion("tecs_era_fraccion_min")
def _tecs_fraccion(mundo, faccion, c):
	"""Parte (0..1) de las tecnologías de una era que la facción domina. Aguanta mods que añadan más."""
	minimo = c.get("estado", E.TEC_CONOCIDA)
	de_la_era = [i for i, t in mundo.contenido.de("tecnologias").items() if t.get("era") == c["era"] and not t.get("especulativa")]
	tiene = sum(1 for i in de_la_era if faccion and mundo.tiene_tec(faccion, i, minimo))
	nombre = mundo.contenido.de("eras").get(c["era"], {}).get("nombre", c["era"])
	return _umbral(tiene / len(de_la_era) if de_la_era else 1.0, c["valor"], "Dominio de las tecnologías de la era {era}", era=nombre)


@condicion("naves_min")
def _naves(mundo, faccion, c):
	total = sum(n.cantidad for n in mundo.partida.naves.values() if faccion and n.faccion == faccion.id)
	return _umbral(total, c["valor"], "Naves en servicio")


@condicion("estabilidad_min")
def _estabilidad(mundo, faccion, c):
	return _umbral(faccion.estabilidad if faccion else 0.0, c["valor"], "Estabilidad")


@condicion("edificio_min")
def _edificio(mundo, faccion, c):
	total = sum(a.edificios[c["edificio"]].cantidad for a in _asentamientos(mundo, faccion) if c["edificio"] in a.edificios)
	nombre = mundo.contenido.de("edificios").get(c["edificio"], {}).get("nombre", c["edificio"])
	return _umbral(total, c.get("valor", 1), "Edificios: {edificio}", edificio=nombre)


@condicion("categoria_edificios_min")
def _categoria(mundo, faccion, c):
	edificios = mundo.contenido.de("edificios")
	total = 0
	for a in _asentamientos(mundo, faccion):
		total += sum(e.cantidad for i, e in a.edificios.items() if edificios.get(i, {}).get("categoria") == c["categoria"])
	return _umbral(total, c["valor"], c.get("texto", "Edificios de la categoría {categoria}"), categoria=c["categoria"])


@condicion("flujo_min")
def _flujo(mundo, faccion, c):
	total = sum(a.flujos.get(c["recurso"], {}).get("producido", 0.0) for a in _asentamientos(mundo, faccion))
	nombre = mundo.contenido.de("recursos").get(c["recurso"], {}).get("nombre", c["recurso"])
	return _umbral(total, c["valor"], "Producción por turno de {recurso}", recurso=nombre)


@condicion("existencias_min")
def _existencias(mundo, faccion, c):
	total = sum(a.inventario.get(c["recurso"], 0.0) for a in _asentamientos(mundo, faccion))
	nombre = mundo.contenido.de("recursos").get(c["recurso"], {}).get("nombre", c["recurso"])
	return _umbral(total, c["valor"], "Existencias de {recurso}", recurso=nombre)


@condicion("energia_min")
def _energia(mundo, faccion, c):
	return _umbral(sum(a.energia_generada for a in _asentamientos(mundo, faccion)), c["valor"], "Energía generada por turno")


@condicion("educacion_min")
def _educacion(mundo, faccion, c):
	lugares = _asentamientos(mundo, faccion)
	peso = sum(a.cohortes.total() for a in lugares)
	media = sum(a.educacion * a.cohortes.total() for a in lugares) / peso if peso > 0 else 0.0
	return _umbral(media, c["valor"], "Educación media")


@condicion("atributo_faccion_min")
def _atributo(mundo, faccion, c):
	return _umbral(float(getattr(faccion, c["atributo"], 0.0)) if faccion else 0.0, c["valor"], c.get("texto", "Requisito de gobierno"))


@condicion("atributo_faccion_max")
def _atributo_max(mundo, faccion, c):
	actual = float(getattr(faccion, c["atributo"], 0.0)) if faccion else 0.0
	return Estado(actual <= c["valor"], c.get("texto", "Límite de gobierno"), actual, c["valor"])


@condicion("gobierno_formado")
def _gobierno(mundo, faccion, c):
	tiene = bool(faccion and faccion.gobierno)
	return Estado(tiene, "Gobierno constituido", 1.0 if tiene else 0.0, 1.0)


@condicion("leyes_min")
def _leyes(mundo, faccion, c):
	return _umbral(len(faccion.leyes) if faccion else 0, c["valor"], "Leyes en vigor")


@condicion("rutas_min")
def _rutas(mundo, faccion, c):
	tipos = c.get("tipos")
	rutas = [r for r in mundo.partida.rutas.values() if faccion and r.faccion == faccion.id and r.activa and (not tipos or r.tipo in tipos)]
	return _umbral(len(rutas), c["valor"], c.get("texto", "Rutas activas"))


@condicion("misiones_min")
def _misiones(mundo, faccion, c):
	hechas = [m for m in mundo.partida.misiones.values() if faccion and m.faccion == faccion.id and m.estado == "completada" and m.tipo in c["tipos"]]
	return _umbral(len(hechas), c["valor"], c.get("texto", "Misiones completadas"))


@condicion("asentamientos_fuera_min")
def _fuera(mundo, faccion, c):
	"""Asentamientos fuera del mundo natal, del sistema natal o de la galaxia natal."""
	ambito = c.get("ambito", "cuerpo")
	from . import comun
	natal = comun.cuerpo_natal_de(mundo, faccion)
	cuenta = 0
	for a in _asentamientos(mundo, faccion):
		if a.cohortes.total() < c.get("poblacion", 0):
			continue
		partes_a = a.cuerpo.split(":")
		partes_n = natal.split(":")
		if ambito == "cuerpo" and a.cuerpo != natal:
			cuenta += 1
		elif ambito == "sistema" and partes_a[:3] != partes_n[:3]:
			cuenta += 1
		elif ambito == "galaxia" and partes_a[:2] != partes_n[:2]:
			cuenta += 1
		elif ambito == "orbita" and a.tipo in ("estacion", "habitat_orbital"):
			cuenta += 1
	return _umbral(cuenta, c["valor"], c.get("texto", "Asentamientos fuera del mundo natal"))


@condicion("autonomia_colonias_min")
def _autonomia(mundo, faccion, c):
	from . import comun
	natal = comun.cuerpo_natal_de(mundo, faccion)
	fuera = [a for a in _asentamientos(mundo, faccion) if a.cuerpo != natal]
	mejor = max((a.autonomia for a in fuera), default=0.0)
	return _umbral(mejor, c["valor"], "Autonomía de la mejor colonia")


@condicion("megaestructura")
def _mega(mundo, faccion, c):
	hechas = [m for m in mundo.partida.megaproyectos.values() if faccion and m.faccion == faccion.id and m.terminado and (not c.get("tipos") or m.tipo in c["tipos"])]
	return _umbral(len(hechas), c.get("valor", 1), c.get("texto", "Megaestructuras terminadas"))


@condicion("dominios_min")
def _dominios(mundo, faccion, c):
	propios = [d for d in mundo.partida.dominios.values() if faccion and d.faccion == faccion.id and not d.independiente]
	return _umbral(len(propios), c["valor"], "Dominios en otras galaxias")


@condicion("sistemas_min")
def _sistemas(mundo, faccion, c):
	gente: dict[str, float] = {}
	for a in _asentamientos(mundo, faccion):
		clave = ":".join(a.cuerpo.split(":")[:3])
		gente[clave] = gente.get(clave, 0.0) + a.cohortes.total()
	minimo = float(c.get("poblacion", 0) or 0)
	if minimo > 0:
		# Un sistema cuenta cuando su colonia ha arraigado, no con el primer desembarco.
		return _umbral(sum(1 for total in gente.values() if total >= minimo), c["valor"], "Sistemas estelares con al menos {n} habitantes", n=int(minimo))
	return _umbral(len(gente), c["valor"], "Sistemas estelares habitados")


@condicion("modificador_min")
def _modificador(mundo, faccion, c):
	return _umbral(mundo.mod(faccion, c["clave"]), c["valor"], c.get("texto", "Capacidad suficiente"))


@condicion("tratados_min")
def _tratados(mundo, faccion, c):
	tipos = c.get("tipos")
	vigentes = [t for t in mundo.partida.tratados.values() if faccion and t.vigente and faccion.id in t.partes and (not tipos or t.tipo in tipos)]
	return _umbral(len(vigentes), c["valor"], c.get("texto", "Tratados en vigor"))


@condicion("en_paz")
def _paz(mundo, faccion, c):
	guerra = bool(faccion) and any(r.en_guerra for r in faccion.relaciones.values())
	return Estado(not guerra, "Sin guerras en curso", 0.0 if guerra else 1.0, 1.0)


@condicion("contaminacion_max")
def _contaminacion(mundo, faccion, c):
	bio = mundo.partida.biosfera_natal()
	media = sum(h.contaminacion for h in bio.habitats.values()) / max(1, len(bio.habitats)) if bio else 0.0
	return Estado(media <= c["valor"], "Contaminación media bajo control", media, c["valor"])


@condicion("tesoro_min")
def _tesoro(mundo, faccion, c):
	return _umbral(faccion.tesoro if faccion else 0.0, c["valor"], "Tesoro")


@condicion("bandera")
def _bandera(mundo, faccion, c):
	origen = faccion.banderas if (faccion and c.get("de") != "partida") else mundo.partida.banderas
	tiene = bool(origen.get(c["clave"]))
	return Estado(tiene, c.get("texto", "Hito alcanzado"), 1.0 if tiene else 0.0, 1.0)


@condicion("era_min")
def _era_min(mundo, faccion, c):
	actual = mundo.orden_era(mundo.era_de(faccion.id if faccion else ""))
	return _umbral(actual, mundo.orden_era(c["era"]), "Era alcanzada")


@condicion("turno_min")
def _turno(mundo, faccion, c):
	return _umbral(mundo.partida.turno, c["valor"], "Tiempo transcurrido")


@condicion("azar")
def _azar(mundo, faccion, c):
	"""Condición aleatoria; consume azar de la partida, así que es reproducible."""
	sale = mundo.azar.probabilidad(c["valor"])
	return Estado(sale, "Azar", 1.0 if sale else 0.0, 1.0)


# --- Evaluación --------------------------------------------------------------------

def evaluar_una(mundo: Mundo, faccion: E.Faccion | None, c: dict[str, Any]) -> Estado:
	"""Evalúa una condición. Un tipo desconocido no se cumple y lo dice."""
	evaluador = EVALUADORES.get(str(c.get("tipo")))
	if evaluador is None:
		return Estado(False, "Condición desconocida: {tipo}", huecos={"tipo": c.get("tipo")})
	estado = evaluador(mundo, faccion, c)
	if c.get("no"):
		estado.cumple = not estado.cumple
	return estado


def evaluar(mundo: Mundo, faccion: E.Faccion | None, bloque: list[dict[str, Any]]) -> tuple[bool, list[tuple[str, list[Estado]]]]:
	"""Evalúa un bloque. Devuelve si se cumple y, por cada ruta, el estado de sus condiciones."""
	if not bloque:
		return True, []
	if all("todas" in elemento for elemento in bloque):
		rutas = [(str(elemento.get("ruta", "")), elemento["todas"]) for elemento in bloque]
	else:
		rutas = [("", bloque)]
	detalle: list[tuple[str, list[Estado]]] = []
	alguna = False
	for nombre, condiciones in rutas:
		estados = [evaluar_una(mundo, faccion, c) for c in condiciones if c.get("tipo") != "azar"]
		cumple = all(e.cumple for e in estados)
		if cumple:
			# El azar solo se tira cuando lo demás ya se cumple, para no gastar tiradas en vano.
			cumple = all(evaluar_una(mundo, faccion, c).cumple for c in condiciones if c.get("tipo") == "azar")
		detalle.append((nombre, estados))
		alguna = alguna or cumple
	return alguna, detalle


def cumple(mundo: Mundo, faccion: E.Faccion | None, bloque: list[dict[str, Any]]) -> bool:
	"""Atajo cuando solo interesa el sí o el no."""
	return evaluar(mundo, faccion, bloque)[0]
