"""Biología: de la química prebiótica a una especie capaz de formar sociedades.

Cubre las eras de cosmogénesis y evolución. El jugador no acumula «puntos de experiencia»:
su linaje acumula **variación genética** (más cuanta más población y más tasa de mutación) y
la gasta en adoptar rasgos, que siempre cuestan energía y tienen contrapartidas.

Modelo de un turno, hábitat a hábitat y linaje a linaje:

1. **Aptitud** = medio × temperatura × radiación × sequía × tóxicos × energía × especialización.
   La energía compara lo que el linaje obtiene (química, luz, calor, restos, productores,
   presas, simbiontes; con oxígeno si respira) con lo que cuestan sus rasgos.
2. **Crecimiento** logístico según la aptitud y lo lleno que esté su nicho (gremio trófico:
   productor, descomponedor, herbívoro o carnívoro). Con aptitud baja la población mengua.
3. **Depredación**, **enfermedades** y azar proporcional a la inestabilidad del hábitat.
4. **Ciclo de nutrientes** y **oxígeno**: los productores gastan nutrientes, los descomponedores
   los devuelven; la fotosíntesis oxigénica cambia la atmósfera y envenena a quien no la tolera.
5. Los linajes que no son del jugador **mutan, se dispersan y especian** solos.
6. **Catástrofes** con aviso previo (``Biosfera.amenazas``): impacto, glaciación, vulcanismo.

Claves de ``efectos`` de los rasgos (cada una se multiplica por el nivel del rasgo):

- Energía: ``energia_quimica``, ``energia_luz``, ``energia_calor``, ``heterotrofia``,
  ``herbivoria``, ``depredacion``, ``aerobio``, ``eficiencia``, ``nutrientes_propios``.
- Reproducción y genes: ``replicacion``, ``fidelidad``, ``mutacion``, ``inmunidad``, ``longevidad``.
- Tolerancias: ``tol_frio`` y ``tol_calor`` (grados), ``tol_radiacion``, ``tol_sequia``,
  ``tol_presion``, ``tol_gravedad``, ``tol_toxinas``, ``tol_oxigeno``.
- Medio: ``medio_acuatico``, ``medio_terrestre``, ``medio_aereo``, ``medio_subterraneo``.
- Cuerpo y conducta: ``movilidad``, ``dispersion``, ``defensa``, ``sentidos``, ``tamano``,
  ``simbiosis``, ``oxigeno_produce``.
- Mente: ``cognicion``, ``socialidad``, ``manipulacion``, ``comunicacion``.
- ``soc_<clave>``: modificador que la especie aportará a su civilización (ver ``modificadores_sociales``).

Ajustes (grupo ``biologia``): tasa_prebiotica, tasa_crecimiento, tasa_variacion, umbral_aptitud,
prob_especiacion, max_linajes, prob_catastrofe, prob_enfermedad, poblacion_inicial, coste_especializar,
coste_simbiosis, reembolso_perder.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from .. import comun, nombres, universo
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import ecologia

FASES = ("biologica",)

GREMIOS = ("productor", "descomponedor", "herbivoro", "carnivoro")
FUENTES = ("quimica", "luz", "calor")
MEDIO_BASE = {"acuatico": 1.0, "terrestre": 0.0, "aereo": 0.0, "subterraneo": 0.3}
HITOS_PREBIOTICOS = [
	(0.25, "En {lugar} se acumulan moléculas orgánicas sencillas."),
	(0.5, "En {lugar} las moléculas se encadenan en polímeros largos."),
	(0.75, "En {lugar} aparecen moléculas capaces de copiarse a sí mismas."),
]
SENALES = {
	"impacto": "Los cielos anuncian un peligro: un gran cuerpo se acerca y chocará dentro de {turnos} turnos. Los hábitats profundos y subterráneos serán los más seguros.",
	"glaciacion": "El clima se enfría de forma sostenida: en {turnos} turnos comenzará una glaciación. Resistirán quienes toleren el frío o vivan junto al calor interno.",
	"vulcanismo": "La corteza se agita: en {turnos} turnos empezará un periodo de vulcanismo intenso, con menos luz, más química y aguas envenenadas.",
}


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	"""Ajuste de biología leído de los datos."""
	return mundo.ajuste("biologia", clave, de_serie)


# --- Genoma ---------------------------------------------------------------------------

def efectos(mundo: Mundo, linaje: E.Linaje) -> dict[str, float]:
	"""Efectos sumados del genoma de un linaje (con caché de un turno)."""
	clave = ("efectos", linaje.id, tuple(sorted(linaje.rasgos.items())))
	if clave not in mundo.cache:
		mundo.cache[clave] = universo.efectos_de_rasgos(mundo.contenido, linaje.rasgos)
	return mundo.cache[clave]


def gremio(ef: dict[str, float]) -> str:
	"""Gremio trófico de un linaje según de dónde saca sobre todo su energía."""
	pesos = {
		"productor": ef.get("energia_quimica", 0.0) + ef.get("energia_luz", 0.0) + ef.get("energia_calor", 0.0),
		"descomponedor": ef.get("heterotrofia", 0.0),
		"herbivoro": ef.get("herbivoria", 0.0) * 1.2,
		"carnivoro": ef.get("depredacion", 0.0) * 1.2,
	}
	mejor = max(GREMIOS, key=lambda g: (pesos[g], -GREMIOS.index(g)))
	return mejor if pesos[mejor] > 0.0 else "descomponedor"


def modificadores_sociales(mundo: Mundo, rasgos: dict[str, int]) -> dict[str, float]:
	"""Modificadores que una especie aporta a su civilización: efectos ``soc_`` sin el prefijo."""
	total = universo.efectos_de_rasgos(mundo.contenido, rasgos)
	return {clave[4:]: round(valor, 4) for clave, valor in sorted(total.items()) if clave.startswith("soc_")}


def _vivos(biosfera: E.Biosfera) -> list[E.Linaje]:
	"""Linajes no extintos, en orden estable de identificador."""
	return [biosfera.linajes[i] for i in sorted(biosfera.linajes) if biosfera.linajes[i].extinto_turno < 0]


def _total(linaje: E.Linaje) -> float:
	"""Población total de un linaje."""
	return sum(linaje.poblacion.values())


def _biosfera(mundo: Mundo) -> E.Biosfera | None:
	"""Biosfera del mundo natal."""
	return mundo.partida.biosfera_natal()


def _linaje_jugador(mundo: Mundo) -> E.Linaje | None:
	"""Linaje del jugador, si existe y sigue vivo."""
	biosfera = _biosfera(mundo)
	linaje = biosfera.linajes.get(mundo.partida.linaje_jugador) if biosfera else None
	return linaje if linaje and linaje.extinto_turno < 0 else None


def problemas_rasgo(mundo: Mundo, linaje: E.Linaje, id_rasgo: str) -> list[tuple[str, dict[str, Any]]]:
	"""Motivos por los que un linaje no puede subir un rasgo (sin contar la variación)."""
	catalogo = mundo.contenido.de("rasgos")
	rasgo = catalogo.get(id_rasgo)
	if rasgo is None:
		return [("Ese rasgo no existe.", {})]
	motivos: list[tuple[str, dict[str, Any]]] = []
	nivel = linaje.rasgos.get(id_rasgo, 0)
	if nivel >= int(rasgo.get("nivel_max", 1)):
		motivos.append(("Ya está en su nivel máximo.", {}))
	for requerido, minimo in sorted(rasgo.get("requiere", {}).items()):
		if linaje.rasgos.get(requerido, 0) < minimo:
			motivos.append(("Requiere {rasgo} a nivel {nivel}.", {"rasgo": catalogo.get(requerido, {}).get("nombre", requerido), "nivel": int(minimo)}))
	alguna = rasgo.get("requiere_alguna", {})
	if alguna and not any(linaje.rasgos.get(r, 0) >= m for r, m in alguna.items()):
		opciones = ", ".join(f"{catalogo.get(r, {}).get('nombre', r)} {int(m)}" for r, m in sorted(alguna.items()))
		motivos.append(("Requiere al menos uno de estos rasgos: {opciones}.", {"opciones": opciones}))
	for contrario in sorted(rasgo.get("incompatible", [])):
		if linaje.rasgos.get(contrario, 0) > 0:
			motivos.append(("Es incompatible con {rasgo}.", {"rasgo": catalogo.get(contrario, {}).get("nombre", contrario)}))
	for otro in sorted(linaje.rasgos):
		if id_rasgo in catalogo.get(otro, {}).get("incompatible", []) and linaje.rasgos[otro] > 0 and nivel == 0:
			texto = ("Es incompatible con {rasgo}.", {"rasgo": catalogo.get(otro, {}).get("nombre", otro)})
			if texto not in motivos:
				motivos.append(texto)
	return motivos


def coste_rasgo(mundo: Mundo, linaje: E.Linaje, id_rasgo: str) -> float:
	"""Variación que cuesta subir un rasgo al siguiente nivel: cada nivel cuesta más."""
	rasgo = mundo.contenido.de("rasgos").get(id_rasgo, {})
	return float(rasgo.get("coste_variacion", 10.0)) * (linaje.rasgos.get(id_rasgo, 0) + 1)


# --- Aptitud --------------------------------------------------------------------------

def _biomasa_por_gremio(mundo: Mundo, biosfera: E.Biosfera) -> dict[str, dict[str, float]]:
	"""Biomasa de cada gremio en cada hábitat al empezar el turno."""
	clave = ("biomasa", biosfera.cuerpo)
	if clave in mundo.cache:
		return mundo.cache[clave]
	resultado = {h: {g: 0.0 for g in GREMIOS} for h in biosfera.habitats}
	for linaje in _vivos(biosfera):
		g = gremio(efectos(mundo, linaje))
		for habitat, poblacion in linaje.poblacion.items():
			if habitat in resultado:
				resultado[habitat][g] += poblacion
	mundo.cache[clave] = resultado
	return resultado


def _radiacion_habitat(mundo: Mundo, biosfera: E.Biosfera, habitat: E.Habitat) -> float:
	"""Radiación que llega a un hábitat: la del cuerpo menos lo que tapan el agua o la roca."""
	clave = ("radiacion", biosfera.cuerpo)
	if clave not in mundo.cache:
		try:
			mundo.cache[clave] = float(universo.cuerpo(mundo.partida, biosfera.cuerpo)["radiacion"])
		except universo.ErrorUniverso:
			mundo.cache[clave] = 0.1
	escudo = float(mundo.contenido.de("habitats").get(habitat.tipo, {}).get("escudo", 0.2))
	return mundo.cache[clave] * (1.0 - escudo)


def energia(mundo: Mundo, biosfera: E.Biosfera, linaje: E.Linaje, habitat: E.Habitat) -> dict[str, float]:
	"""Balance de energía de un linaje en un hábitat, fuente a fuente."""
	ef = efectos(mundo, linaje)
	biomasa = _biomasa_por_gremio(mundo, biosfera).get(habitat.id, {g: 0.0 for g in GREMIOS})
	propio = gremio(ef)
	luz = habitat.luz * ecologia.factor_luz(mundo.partida, biosfera.cuerpo)
	desglose = {
		"quimica": ef.get("energia_quimica", 0.0) * habitat.quimica,
		"luz": ef.get("energia_luz", 0.0) * luz,
		"calor": ef.get("energia_calor", 0.0) * comun.limitar((habitat.temperatura - 30.0) / 60.0),
		"restos": ef.get("heterotrofia", 0.0) * 0.9 * comun.limitar(habitat.nutrientes / max(1.0, 0.5 * habitat.nutrientes_max)),
	}
	consumidores = biomasa["herbivoro"] if propio == "herbivoro" else linaje.poblacion.get(habitat.id, 0.0)
	desglose["productores"] = ef.get("herbivoria", 0.0) * comun.limitar(biomasa["productor"] / (max(1.0, consumidores) * 3.0))
	presas = biomasa["herbivoro"] + biomasa["descomponedor"] + 0.5 * biomasa["productor"]
	cazadores = biomasa["carnivoro"] if propio == "carnivoro" else linaje.poblacion.get(habitat.id, 0.0)
	desglose["presas"] = ef.get("depredacion", 0.0) * comun.limitar(presas / (max(1.0, cazadores) * 3.0))
	simbiosis = 0.0
	for socio_id in linaje.simbiontes:
		socio = biosfera.linajes.get(socio_id)
		if socio and socio.extinto_turno < 0 and socio.poblacion.get(habitat.id, 0.0) > 0.0:
			ef_socio = efectos(mundo, socio)
			simbiosis += 0.35 * (ef_socio.get("energia_quimica", 0.0) * habitat.quimica + ef_socio.get("energia_luz", 0.0) * luz) + 0.2 * ef_socio.get("nutrientes_propios", 0.0)
	desglose["simbiosis"] = simbiosis
	ingreso = sum(desglose.values())
	if ef.get("aerobio", 0.0) > 0.0:
		# Respirar oxígeno multiplica el rendimiento, pero solo si hay oxígeno.
		ingreso *= 1.0 + min(1.5, 0.5 * ef["aerobio"]) * comun.limitar(biosfera.oxigeno / 0.15)
	catalogo = mundo.contenido.de("rasgos")
	gasto_rasgos = sum(float(catalogo.get(r, {}).get("coste_energia", 0.0)) * n for r, n in linaje.rasgos.items())
	coste = (1.0 + gasto_rasgos * (1.0 + 0.3 * max(0.0, ef.get("tamano", 0.0)))) * (1.0 - min(0.6, max(0.0, ef.get("eficiencia", 0.0))))
	desglose["ingreso"] = ingreso
	desglose["coste"] = coste
	desglose["balance"] = ingreso / coste if coste > 0 else 0.0
	return desglose


def calcular_aptitud(mundo: Mundo, biosfera: E.Biosfera, linaje: E.Linaje, habitat: E.Habitat) -> tuple[float, list[tuple[str, float]]]:
	"""Aptitud de un linaje en un hábitat (0 a 1,5) y sus factores, para poder explicarla."""
	ef = efectos(mundo, linaje)
	factores: list[tuple[str, float]] = []
	factores.append(("Medio", comun.limitar(MEDIO_BASE.get(habitat.medio, 0.0) + ef.get(f"medio_{habitat.medio}", 0.0))))
	minimo = 2.0 - ef.get("tol_frio", 0.0)
	maximo = 50.0 + ef.get("tol_calor", 0.0)
	if minimo <= habitat.temperatura <= maximo:
		termico = 1.0
	else:
		distancia = minimo - habitat.temperatura if habitat.temperatura < minimo else habitat.temperatura - maximo
		termico = max(0.0, 1.0 - distancia / 30.0)
	factores.append(("Temperatura", termico))
	radiacion = _radiacion_habitat(mundo, biosfera, habitat)
	factores.append(("Radiación", comun.limitar(1.0 - max(0.0, radiacion - 0.25 - 0.2 * ef.get("tol_radiacion", 0.0)) * 1.6)))
	if habitat.medio in ("terrestre", "aereo"):
		necesidad = 0.45 - 0.12 * ef.get("tol_sequia", 0.0)
		factores.append(("Humedad", 1.0 if necesidad <= 0.0 else comun.limitar(habitat.humedad / necesidad, 0.05, 1.0)))
	toxico = 1.0 - max(0.0, habitat.contaminacion - 0.2 * ef.get("tol_toxinas", 0.0)) * 0.8
	if biosfera.oxigeno > 0.02 and ef.get("tol_oxigeno", 0.0) <= 0.0 and ef.get("aerobio", 0.0) <= 0.0 and ef.get("oxigeno_produce", 0.0) <= 0.0:
		# El oxígeno es un veneno para quien no evolucionó con él; lo profundo queda más a salvo.
		refugio = 0.5 if (habitat.luz <= 0.01 or habitat.medio == "subterraneo") else 1.0
		toxico *= max(0.25, 1.0 - (biosfera.oxigeno - 0.02) * 6.0 * refugio)
	factores.append(("Tóxicos", comun.limitar(toxico)))
	factores.append(("Energía", comun.limitar(energia(mundo, biosfera, linaje, habitat)["balance"], 0.0, 1.5)))
	if linaje.especializacion:
		factores.append(("Especialización", 1.2 if linaje.especializacion == habitat.tipo else 0.9))
	valor = 1.0
	for _nombre, factor in factores:
		valor *= factor
	return min(1.5, valor), factores


# --- Turno ----------------------------------------------------------------------------

def _prebiotica(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Avanza la química prebiótica en la cuna elegida y, al completarse, hace nacer la vida."""
	partida = mundo.partida
	cuna = partida.banderas.get("cuna")
	if not cuna or cuna.get("habitat") not in biosfera.habitats:
		if not partida.banderas.get("aviso_cuna"):
			partida.banderas["aviso_cuna"] = True
			mundo.avisar("biologia", "El mundo está listo para la química de la vida. Elige una cuna: un hábitat y una fuente de energía.", E.IMPORTANTE, "", "aviso_importante")
		return
	habitat = biosfera.habitats[cuna["habitat"]]
	disponible = {
		"quimica": habitat.quimica,
		"luz": habitat.luz * 0.8 * ecologia.factor_luz(partida, biosfera.cuerpo),
		"calor": comun.limitar((habitat.temperatura - 20.0) / 60.0),
	}[cuna.get("energia", "quimica")]
	antes = biosfera.etapa_prebiotica
	avance = float(_aj(mundo, "tasa_prebiotica", 0.12)) * (0.25 + disponible) * (0.5 + 0.5 * habitat.estabilidad) * mundo.azar.uniforme(0.8, 1.2)
	biosfera.etapa_prebiotica = min(1.0, antes + avance)
	for umbral, texto in HITOS_PREBIOTICOS:
		if antes < umbral <= biosfera.etapa_prebiotica:
			mundo.contar("biologia", texto, "", habitat.id, E.NORMAL, "biologia", "descubrimiento", lugar=habitat.nombre)
	if biosfera.etapa_prebiotica >= 1.0:
		_nacer_vida(mundo, biosfera, habitat, cuna.get("energia", "quimica"))


def _crear_linaje(mundo: Mundo, biosfera: E.Biosfera, rasgos: dict[str, int], habitat: str, poblacion: float, ancestro: str = "", del_jugador: bool = False) -> E.Linaje:
	"""Da de alta un linaje nuevo con su nombre procedural."""
	partida = mundo.partida
	identificador = partida.nuevo_id("lin")
	madre = biosfera.linajes.get(ancestro)
	linaje = E.Linaje(id=identificador, nombre=nombres.generar(partida.semilla, "linaje", identificador), rasgos=dict(rasgos),
		poblacion={habitat: poblacion}, ancestro=ancestro, nacido_turno=partida.turno, del_jugador=del_jugador,
		generacion=(madre.generacion + 1) if madre else 0)
	biosfera.linajes[identificador] = linaje
	mundo.cache.pop(("biomasa", biosfera.cuerpo), None)
	return linaje


def _rasgos_de_cuna(habitat: E.Habitat, fuente: str) -> dict[str, int]:
	"""Genoma del primer ser vivo, adaptado al lugar donde nació."""
	rasgos = {"replicacion": 1, "membrana": 1}
	if fuente == "luz":
		rasgos["fotosintesis"] = 1
	else:
		rasgos["quimiosintesis"] = 1
	if fuente == "calor" or habitat.temperatura > 48.0:
		rasgos["termofilia"] = 1
	elif habitat.temperatura < 2.0:
		rasgos["psicrofilia"] = 1
	return rasgos


def _nacer_vida(mundo: Mundo, biosfera: E.Biosfera, cuna: E.Habitat, fuente: str) -> None:
	"""Crea el linaje del jugador y los primeros vecinos con los que compartirá el mundo."""
	partida = mundo.partida
	inicial = float(_aj(mundo, "poblacion_inicial", 40.0))
	propio = _crear_linaje(mundo, biosfera, _rasgos_de_cuna(cuna, fuente), cuna.id, inicial, del_jugador=True)
	partida.linaje_jugador = propio.id
	mundo.contar("biologia", "Ha nacido la vida en {lugar}. Tu linaje se llama {linaje}.", "", cuna.id, E.CRITICO, "biologia", "fundacion",
		lugar=cuna.nombre, linaje=propio.nombre)
	# Un reciclador en la misma cuna: sin él los nutrientes se agotan.
	reciclador = {"replicacion": 1, "membrana": 1, "fermentacion": 1}
	if "termofilia" in propio.rasgos:
		reciclador["termofilia"] = 1
	if "psicrofilia" in propio.rasgos:
		reciclador["psicrofilia"] = 1
	_crear_linaje(mundo, biosfera, reciclador, cuna.id, inicial * 0.5)
	# Y un productor distinto en el hábitat que mejor le venga, para que haya competencia.
	candidatos = [h for h in biosfera.habitats.values() if h.id != cuna.id and h.medio == "acuatico"]
	if candidatos:
		otra_fuente = "luz" if fuente != "luz" else "quimica"
		mejor = max(candidatos, key=lambda h: ((h.luz if otra_fuente == "luz" else h.quimica), h.id))
		_crear_linaje(mundo, biosfera, _rasgos_de_cuna(mejor, otra_fuente), mejor.id, inicial)


def _dinamica(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Crecimiento, competencia, depredación y enfermedad de todos los linajes a la vez."""
	partida = mundo.partida
	biomasa = _biomasa_por_gremio(mundo, biosfera)
	tasa = float(_aj(mundo, "tasa_crecimiento", 0.35))
	umbral = float(_aj(mundo, "umbral_aptitud", 0.35))
	prob_enfermedad = float(_aj(mundo, "prob_enfermedad", 0.012))
	nuevas: dict[str, dict[str, float]] = {}
	for linaje in _vivos(biosfera):
		ef = efectos(mundo, linaje)
		propio = gremio(ef)
		peso = 1.0 + 0.3 * max(0.0, ef.get("tamano", 0.0))
		defensa = comun.limitar(ef.get("defensa", 0.0) * 0.3, 0.0, 0.8)
		ritmo = tasa * max(0.1, 1.0 + ef.get("replicacion", 0.0)) / (1.0 + 0.25 * max(0.0, ef.get("tamano", 0.0)))
		resultado: dict[str, float] = {}
		linaje.aptitud = {}
		for id_habitat in sorted(linaje.poblacion):
			habitat = biosfera.habitats.get(id_habitat)
			poblacion = linaje.poblacion[id_habitat]
			if habitat is None or poblacion <= 0.0:
				continue
			aptitud, _factores = calcular_aptitud(mundo, biosfera, linaje, habitat)
			linaje.aptitud[id_habitat] = round(aptitud, 4)
			base = ecologia.capacidad_efectiva(habitat)
			nutrientes = 1.0 if ef.get("nutrientes_propios", 0.0) >= 0.5 else comun.limitar(habitat.nutrientes / max(1.0, 0.5 * habitat.nutrientes_max), 0.2, 1.0)
			en_habitat = biomasa[id_habitat]
			if propio == "productor":
				capacidad = base * nutrientes
			elif propio == "descomponedor":
				capacidad = base * 0.5 * nutrientes
			elif propio == "herbivoro":
				capacidad = float(_aj(mundo, "capacidad_herbivoro", 0.5)) * en_habitat["productor"] + 10.0
			else:
				capacidad = float(_aj(mundo, "capacidad_carnivoro", 0.4)) * (en_habitat["herbivoro"] + en_habitat["descomponedor"] + 0.5 * en_habitat["productor"]) + 8.0
			# Un cuerpo grande ocupa más sitio, pero solo el suyo: antes se multiplicaba por su peso la biomasa de todo
			# el gremio, y cualquier linaje complejo quedaba condenado frente a los microbios en cuanto el hábitat se llenaba.
			carga = (en_habitat[propio] + poblacion * (peso - 1.0)) / max(1.0, capacidad)
			if aptitud >= umbral:
				cambio = poblacion * ritmo * aptitud * (1.0 - carga)
			else:
				cambio = -poblacion * (umbral - aptitud) * 1.2
			cambio *= 1.0 + mundo.azar.normal(0.0, 0.1 * (1.0 - habitat.estabilidad))
			cambio = max(cambio, -0.6 * poblacion)
			if propio == "productor":
				cambio -= min(0.3 * poblacion, 0.08 * en_habitat["herbivoro"] * (1.0 - defensa) * poblacion / max(1.0, en_habitat["productor"]))
			elif propio in ("herbivoro", "descomponedor"):
				cambio -= min(0.3 * poblacion, 0.1 * en_habitat["carnivoro"] * (1.0 - defensa) * poblacion / max(1.0, en_habitat["herbivoro"] + en_habitat["descomponedor"]))
			if carga > 0.6 and poblacion > 30.0 and mundo.azar.probabilidad(prob_enfermedad * (1.0 - comun.limitar(ef.get("inmunidad", 0.0) + ef.get("fidelidad", 0.0) * 0.3, 0.0, 0.9))):
				mortandad = mundo.azar.uniforme(0.1, 0.4) * (1.0 - comun.limitar(ef.get("inmunidad", 0.0), 0.0, 0.8))
				cambio -= poblacion * mortandad
				if linaje.id == partida.linaje_jugador:
					mundo.contar("epidemia", "Una enfermedad diezma a tu linaje en {lugar}.", "", id_habitat, E.IMPORTANTE, "biologia", "epidemia", lugar=habitat.nombre)
			final = poblacion + cambio
			if final >= 1.0 and math.isfinite(final):
				resultado[id_habitat] = final
		nuevas[linaje.id] = resultado
	for identificador, resultado in nuevas.items():
		biosfera.linajes[identificador].poblacion = resultado
	mundo.cache.pop(("biomasa", biosfera.cuerpo), None)


def _nutrientes_y_oxigeno(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Ciclo de nutrientes de cada hábitat y oxigenación de la atmósfera."""
	biomasa = _biomasa_por_gremio(mundo, biosfera)
	for id_habitat, habitat in biosfera.habitats.items():
		en_habitat = biomasa[id_habitat]
		consumo = 0.02 * en_habitat["productor"]
		reciclado = 0.035 * en_habitat["descomponedor"] + 0.004 * (en_habitat["herbivoro"] + en_habitat["carnivoro"])
		habitat.nutrientes = comun.limitar(habitat.nutrientes - consumo + reciclado, 0.0, habitat.nutrientes_max)
	capacidad_total = sum(h.capacidad for h in biosfera.habitats.values()) or 1.0
	productores_o2 = sum(_total(lin) * efectos(mundo, lin).get("oxigeno_produce", 0.0) for lin in _vivos(biosfera))
	antes = biosfera.oxigeno
	biosfera.oxigeno = comun.limitar(antes + 0.006 * min(1.0, productores_o2 / (capacidad_total * 0.15)) - 0.02 * antes, 0.0, 0.35)
	if antes < 0.005 <= biosfera.oxigeno:
		mundo.contar("biologia", "El oxígeno empieza a acumularse en el aire y en el agua. Para casi toda la vida actual es un veneno: quien no lo tolere tendrá que adaptarse o refugiarse en lo profundo.",
			"", "", E.IMPORTANTE, "biologia", "aviso_importante")
	if antes < 0.02 <= biosfera.oxigeno:
		mundo.contar("biologia", "Comienza la gran oxidación: el oxígeno transforma el planeta.", "", "", E.CRITICO, "biologia", "crisis")
	if biosfera.oxigeno > 0.0 and biosfera.oxigeno < 0.02 and productores_o2 > 0.0:
		ritmo = max(1e-6, biosfera.oxigeno - antes)
		biosfera.amenazas["oxigenacion"] = max(1, int((0.02 - biosfera.oxigeno) / ritmo)) if ritmo > 1e-6 else 99
	else:
		biosfera.amenazas.pop("oxigenacion", None)


def _adoptables(mundo: Mundo, linaje: E.Linaje) -> list[str]:
	"""Rasgos que un linaje podría subir ahora mismo."""
	return [i for i in sorted(mundo.contenido.de("rasgos")) if not problemas_rasgo(mundo, linaje, i)]


def _evolucion_autonoma(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Dispersión, mutación y especiación de los linajes que no dirige el jugador."""
	partida = mundo.partida
	vivos = _vivos(biosfera)
	maximo = int(_aj(mundo, "max_linajes", 18))
	prob = float(_aj(mundo, "prob_especiacion", 0.1))
	catalogo = mundo.contenido.de("rasgos")
	for linaje in vivos:
		ef = efectos(mundo, linaje)
		autonomo = linaje.id != partida.linaje_jugador
		alcance = comun.limitar(0.3 + ef.get("movilidad", 0.0) + ef.get("dispersion", 0.0), 0.0, 2.0) if autonomo else max(0.0, ef.get("dispersion", 0.0))
		if alcance > 0.0:
			for id_habitat in sorted(linaje.poblacion):
				poblacion = linaje.poblacion.get(id_habitat, 0.0)
				if poblacion < 20.0:
					continue
				for vecino in biosfera.habitats[id_habitat].vecinos:
					if vecino not in biosfera.habitats or linaje.poblacion.get(vecino, 0.0) > 0.0:
						continue
					if calcular_aptitud(mundo, biosfera, linaje, biosfera.habitats[vecino])[0] < 0.4:
						continue
					colonos = poblacion * 0.04 * min(1.5, alcance)
					if colonos >= 1.0:
						linaje.poblacion[id_habitat] -= colonos
						linaje.poblacion[vecino] = colonos
						poblacion -= colonos
		total = _total(linaje)
		if total < 60.0:
			continue
		activos = len(_vivos(biosfera))
		factor = (1.0 if autonomo else 0.4) * max(0.2, 1.0 + ef.get("mutacion", 0.0))
		if activos < maximo and mundo.azar.probabilidad(prob * factor):
			opciones = _adoptables(mundo, linaje)
			if not opciones:
				continue
			# Los rasgos sencillos aparecen con más facilidad que los complejos.
			pesos = [1.0 / (1.0 + float(catalogo[o].get("coste_variacion", 10.0)) * (linaje.rasgos.get(o, 0) + 1) / 10.0) for o in opciones]
			nuevo_rasgo = mundo.azar.elegir_ponderado(opciones, pesos)
			origen = max(sorted(linaje.poblacion), key=lambda h: linaje.poblacion[h])
			fundadores = linaje.poblacion[origen] * 0.15
			if fundadores < 2.0:
				continue
			rasgos = dict(linaje.rasgos)
			rasgos[nuevo_rasgo] = rasgos.get(nuevo_rasgo, 0) + 1
			linaje.poblacion[origen] -= fundadores
			hija = _crear_linaje(mundo, biosfera, rasgos, origen, fundadores, ancestro=linaje.id)
			hija.especializacion = linaje.especializacion if autonomo else ""
			mundo.hecho("especiacion", "De {madre} surge un linaje nuevo, {hija}, con {rasgo}.", "", origen, E.DETALLE,
				madre=linaje.nombre, hija=hija.nombre, rasgo=catalogo[nuevo_rasgo]["nombre"])
			if not autonomo:
				mundo.avisar("biologia", "De tu linaje se separa una rama nueva, {hija}, con {rasgo}.", E.NORMAL, origen, "mutacion", "",
					hija=hija.nombre, rasgo=catalogo[nuevo_rasgo]["nombre"])
	mundo.cache.pop(("biomasa", biosfera.cuerpo), None)


def _variacion(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""El linaje del jugador acumula variación genética según su población y su tasa de mutación."""
	linaje = _linaje_jugador(mundo)
	if linaje is None:
		return
	ef = efectos(mundo, linaje)
	ganancia = float(_aj(mundo, "tasa_variacion", 1.8)) * math.log10(1.0 + _total(linaje)) * max(0.2, 1.0 + ef.get("mutacion", 0.0))
	linaje.variacion = round(linaje.variacion + ganancia, 4)
	linaje.generacion += 1


def _catastrofes(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Anuncia catástrofes con turnos de margen y las ejecuta cuando llegan."""
	partida = mundo.partida
	nivel = {"ninguna": 0.0, "pocas": 0.5, "normal": 1.0, "muchas": 2.0}.get(partida.config.crisis, 1.0)
	for tipo in sorted(t for t in biosfera.amenazas if t in SENALES):
		biosfera.amenazas[tipo] -= 1
		if biosfera.amenazas[tipo] <= 0:
			del biosfera.amenazas[tipo]
			_golpe(mundo, biosfera, tipo)
	pendientes = [t for t in biosfera.amenazas if t in SENALES]
	if not pendientes and _vivos(biosfera) and mundo.azar.probabilidad(float(_aj(mundo, "prob_catastrofe", 0.02)) * nivel):
		tipo = mundo.azar.elegir(sorted(SENALES))
		turnos = mundo.azar.entero(3, 5)
		biosfera.amenazas[tipo] = turnos
		mundo.contar("catastrofe", SENALES[tipo], "", "", E.IMPORTANTE, "crisis", "aviso_critico", turnos=turnos)


def _golpe(mundo: Mundo, biosfera: E.Biosfera, tipo: str) -> None:
	"""Aplica una catástrofe anunciada."""
	plantillas = mundo.contenido.de("habitats")
	if tipo == "impacto":
		gravedad = mundo.azar.uniforme(0.3, 0.7)
		for linaje in _vivos(biosfera):
			for id_habitat in sorted(linaje.poblacion):
				escudo = float(plantillas.get(biosfera.habitats[id_habitat].tipo, {}).get("escudo", 0.2))
				linaje.poblacion[id_habitat] *= 1.0 - gravedad * (1.0 - 0.85 * escudo)
		ecologia.perturbar(mundo, biosfera.cuerpo, "invierno de impacto", 3, -10.0, -0.5)
		mundo.contar("catastrofe", "Un gran cuerpo ha chocado contra el planeta. El polvo cubre el cielo y la vida de la superficie queda diezmada.", "", "", E.CRITICO, "crisis", "crisis")
	elif tipo == "glaciacion":
		ecologia.perturbar(mundo, biosfera.cuerpo, "glaciación", 6, -14.0, -0.1)
		mundo.contar("catastrofe", "Comienza una glaciación: los hielos avanzan y el mundo entero se enfría.", "", "", E.CRITICO, "crisis", "crisis")
	elif tipo == "vulcanismo":
		ecologia.perturbar(mundo, biosfera.cuerpo, "vulcanismo", 3, 6.0, -0.3)
		for indice, habitat in enumerate(biosfera.habitats.values()):
			habitat.quimica = comun.limitar(habitat.quimica + 0.1)
			habitat.nutrientes = min(habitat.nutrientes_max, habitat.nutrientes * 1.2 + 5.0)
			if indice % 3 == 0:
				habitat.contaminacion += 0.3
		mundo.contar("catastrofe", "Se abre un periodo de vulcanismo intenso: ceniza en el cielo, minerales en el agua y regiones envenenadas.", "", "", E.CRITICO, "crisis", "crisis")
	mundo.cache.pop(("biomasa", biosfera.cuerpo), None)


def parientes_vivos(mundo: Mundo, biosfera: E.Biosfera, id_linaje: str) -> list[E.Linaje]:
	"""Linajes vivos emparentados con uno dado: primero sus descendientes, luego el resto de su estirpe."""
	def ancestros(linaje: E.Linaje) -> list[str]:
		cadena: list[str] = []
		actual = linaje.ancestro
		while actual and actual in biosfera.linajes and actual not in cadena:
			cadena.append(actual)
			actual = biosfera.linajes[actual].ancestro
		return cadena

	origen = biosfera.linajes.get(id_linaje)
	propios = set(ancestros(origen)) | {id_linaje} if origen else {id_linaje}
	descendientes: list[E.Linaje] = []
	parientes: list[E.Linaje] = []
	for candidato in _vivos(biosfera):
		if candidato.id == id_linaje:
			continue
		cadena = ancestros(candidato)
		if id_linaje in cadena:
			descendientes.append(candidato)
		elif propios & set(cadena):
			parientes.append(candidato)
	return descendientes + parientes


def _extinciones(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Da por extintos los linajes sin población y gestiona la extinción del linaje del jugador."""
	partida = mundo.partida
	caidos: list[E.Linaje] = []
	for linaje in _vivos(biosfera):
		if _total(linaje) >= 1.0:
			continue
		linaje.poblacion = {}
		linaje.extinto_turno = partida.turno
		biosfera.extinciones += 1
		caidos.append(linaje)
		mundo.hecho("extincion", "El linaje {linaje} se ha extinguido.", "", "", E.NORMAL, linaje=linaje.nombre)
	# El relevo se busca cuando ya se sabe quién ha sobrevivido de verdad a este turno.
	for linaje in caidos:
		if linaje.id != partida.linaje_jugador:
			continue
		candidatos = parientes_vivos(mundo, biosfera, linaje.id) or _vivos(biosfera)
		if candidatos:
			partida.decisiones_pendientes["extincion"] = {"tipo": "extincion", "opciones": [c.id for c in candidatos[:8]], "linaje": linaje.id}
			mundo.avisar("biologia", "Tu linaje, {linaje}, se ha extinguido. La vida continúa: puedes seguir con uno de sus parientes.", E.CRITICO, "", "extincion", "extincion", linaje=linaje.nombre)
		else:
			# No queda nada vivo: la química sigue ahí y la vida puede empezar otra vez.
			partida.linaje_jugador = ""
			biosfera.etapa_prebiotica = 0.4
			partida.banderas.pop("cuna", None)
			partida.banderas.pop("aviso_cuna", None)
			mundo.avisar("biologia", "Toda la vida ha desaparecido de este mundo. La química continúa: elige una nueva cuna y vuelve a empezar.", E.CRITICO, "", "extincion")
	# La cronología conserva los hechos; del registro de linajes se podan los extintos más antiguos sin descendencia viva.
	if len(biosfera.linajes) > 150:
		necesarios: set[str] = set()
		for vivo in _vivos(biosfera):
			actual = vivo.ancestro
			while actual and actual in biosfera.linajes and actual not in necesarios:
				necesarios.add(actual)
				actual = biosfera.linajes[actual].ancestro
		extintos = sorted((lin for lin in biosfera.linajes.values() if lin.extinto_turno >= 0 and lin.id not in necesarios), key=lambda lin: (lin.extinto_turno, lin.id))
		for viejo in extintos[: len(biosfera.linajes) - 120]:
			del biosfera.linajes[viejo.id]


def turno(mundo: Mundo) -> None:
	"""Avanza un turno la vida del mundo natal."""
	biosfera = _biosfera(mundo)
	if biosfera is None or not biosfera.habitats:
		return
	if not _vivos(biosfera):
		_prebiotica(mundo, biosfera)
		return
	_dinamica(mundo, biosfera)
	_nutrientes_y_oxigeno(mundo, biosfera)
	_evolucion_autonoma(mundo, biosfera)
	_variacion(mundo, biosfera)
	_catastrofes(mundo, biosfera)
	_extinciones(mundo, biosfera)


# --- Funciones públicas para otros sistemas -------------------------------------------

def iniciar_biosfera(mundo: Mundo, id_cuerpo: str, cuna: dict[str, str] | None = None) -> E.Biosfera:
	"""Prepara el mundo natal para la fase biológica. ``cuna`` es ``{"habitat": id, "energia": fuente}``."""
	partida = mundo.partida
	partida.cuerpo_natal = id_cuerpo
	partida.sistema_natal = universo.id_sistema_de(id_cuerpo)
	biosfera = universo.asegurar_biosfera(mundo, id_cuerpo)
	if cuna and cuna.get("habitat") in biosfera.habitats and cuna.get("energia", "quimica") in FUENTES:
		partida.banderas["cuna"] = {"habitat": cuna["habitat"], "energia": cuna.get("energia", "quimica")}
	return biosfera


def sembrar_linaje(mundo: Mundo, id_cuerpo: str, rasgos: dict[str, int], poblacion: dict[str, float], del_jugador: bool = False, tipo: str = "biologica") -> E.Linaje:
	"""Crea un linaje ya evolucionado (escenarios de inicio avanzado y especies rivales)."""
	biosfera = universo.asegurar_biosfera(mundo, id_cuerpo)
	habitats = [h for h in sorted(poblacion) if h in biosfera.habitats and poblacion[h] > 0.0]
	if not habitats:
		raise ValueError("El linaje necesita población en al menos una región del cuerpo")
	linaje = _crear_linaje(mundo, biosfera, rasgos, habitats[0], float(poblacion[habitats[0]]), del_jugador=del_jugador)
	for habitat in habitats[1:]:
		linaje.poblacion[habitat] = float(poblacion[habitat])
	linaje.tipo = tipo
	if del_jugador:
		mundo.partida.linaje_jugador = linaje.id
	biosfera.etapa_prebiotica = 1.0
	return linaje


def datos_para_fase_social(mundo: Mundo) -> dict[str, Any]:
	"""Lo que la transición a la fase social necesita para convertir linajes en pueblos sin duplicar nada.

	Devuelve el linaje del jugador con su población por región y sus modificadores, y los demás
	linajes con mente suficiente para fundar una civilización rival. No cambia el estado: quien
	convierta debe dejar en el linaje la población que no pase a los asentamientos.
	"""
	biosfera = _biosfera(mundo)
	propio = _linaje_jugador(mundo)
	if biosfera is None or propio is None:
		return {"linaje": "", "poblacion_por_region": {}, "rasgos": {}, "modificadores": {}, "rivales": []}
	rivales: list[dict[str, Any]] = []
	for candidato in _vivos(biosfera):
		if candidato.id == propio.id:
			continue
		ef = efectos(mundo, candidato)
		if ef.get("cognicion", 0.0) >= 2.0 and ef.get("socialidad", 0.0) >= 2.0:
			rivales.append({"linaje": candidato.id, "nombre": candidato.nombre, "poblacion_por_region": dict(sorted(candidato.poblacion.items())),
				"cognicion": round(ef.get("cognicion", 0.0), 2), "modificadores": modificadores_sociales(mundo, candidato.rasgos)})
	ef_propio = efectos(mundo, propio)
	return {
		"linaje": propio.id, "nombre": propio.nombre, "poblacion_por_region": dict(sorted(propio.poblacion.items())), "rasgos": dict(propio.rasgos),
		"modificadores": modificadores_sociales(mundo, propio.rasgos), "medio": max(MEDIO_BASE, key=lambda m: (comun.limitar(MEDIO_BASE[m] + ef_propio.get(f"medio_{m}", 0.0)), m)),
		"rivales": sorted(rivales, key=lambda r: (-r["cognicion"], r["linaje"])),
	}


# --- Órdenes --------------------------------------------------------------------------

def _orden_elegir_cuna(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Elige dónde y con qué energía empieza la química de la vida: ``habitat``, ``energia``."""
	biosfera = _biosfera(mundo)
	if biosfera is None:
		return mal("Todavía no hay un mundo natal.")
	if _vivos(biosfera):
		return mal("La vida ya ha comenzado; la cuna no se puede cambiar.")
	habitat = biosfera.habitats.get(str(orden.get("habitat", "")))
	fuente = str(orden.get("energia", "quimica"))
	if habitat is None:
		return mal("Ese hábitat no existe en el mundo natal.")
	if fuente not in FUENTES:
		return mal("La fuente de energía debe ser química, luz o calor.")
	disponible = {"quimica": habitat.quimica, "luz": habitat.luz, "calor": comun.limitar((habitat.temperatura - 20.0) / 60.0)}[fuente]
	if disponible < 0.05:
		return mal("En {lugar} apenas hay energía de ese tipo: la química de la vida no arrancaría.", lugar=habitat.nombre)
	anterior = mundo.partida.banderas.get("cuna")
	if anterior and anterior.get("habitat") != habitat.id and biosfera.etapa_prebiotica > 0.0:
		# Mudar la cuna tiene un precio: parte de lo avanzado se pierde.
		biosfera.etapa_prebiotica *= 0.7
	mundo.partida.banderas["cuna"] = {"habitat": habitat.id, "energia": fuente}
	mundo.hecho("biologia", "La química de la vida se concentra en {lugar}.", "", habitat.id, E.NORMAL, lugar=habitat.nombre)
	return bien("Cuna elegida: {lugar}. Energía disponible: {valor} por ciento.", lugar=habitat.nombre, valor=round(disponible * 100))


def _orden_adoptar_rasgo(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Gasta variación en subir un rasgo un nivel: ``rasgo``."""
	linaje = _linaje_jugador(mundo)
	if linaje is None:
		return mal("No tienes un linaje vivo.")
	id_rasgo = str(orden.get("rasgo", ""))
	motivos = problemas_rasgo(mundo, linaje, id_rasgo)
	if motivos:
		return mal(motivos[0][0], **motivos[0][1])
	coste = coste_rasgo(mundo, linaje, id_rasgo)
	if linaje.variacion + 1e-9 < coste:
		return mal("Falta variación genética: hacen falta {coste} y tu linaje tiene {tienes}.", coste=round(coste, 1), tienes=round(linaje.variacion, 1))
	linaje.variacion = round(linaje.variacion - coste, 4)
	linaje.rasgos[id_rasgo] = linaje.rasgos.get(id_rasgo, 0) + 1
	rasgo = mundo.contenido.uno("rasgos", id_rasgo)
	mundo.hecho("mutacion", "{linaje} desarrolla {rasgo} (nivel {nivel}).", "", "", E.NORMAL, linaje=linaje.nombre, rasgo=rasgo["nombre"], nivel=linaje.rasgos[id_rasgo])
	return bien("{rasgo} sube a nivel {nivel}. Coste de energía por nivel: {energia}.", rasgo=rasgo["nombre"], nivel=linaje.rasgos[id_rasgo], energia=rasgo.get("coste_energia", 0.0))


def _orden_perder_rasgo(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Baja un rasgo un nivel para ahorrar su coste de energía: ``rasgo``."""
	linaje = _linaje_jugador(mundo)
	if linaje is None:
		return mal("No tienes un linaje vivo.")
	id_rasgo = str(orden.get("rasgo", ""))
	nivel = linaje.rasgos.get(id_rasgo, 0)
	if nivel <= 0:
		return mal("Tu linaje no tiene ese rasgo.")
	catalogo = mundo.contenido.de("rasgos")
	for otro in sorted(linaje.rasgos):
		dato = catalogo.get(otro, {})
		if otro != id_rasgo and dato.get("requiere", {}).get(id_rasgo, 0) >= nivel:
			return mal("No se puede reducir: {rasgo} depende de él.", rasgo=dato.get("nombre", otro))
		alguna = dato.get("requiere_alguna", {})
		if otro != id_rasgo and id_rasgo in alguna and alguna[id_rasgo] >= nivel and not any(linaje.rasgos.get(r, 0) >= m for r, m in alguna.items() if r != id_rasgo):
			return mal("No se puede reducir: {rasgo} depende de él.", rasgo=dato.get("nombre", otro))
	if id_rasgo == "replicacion" and nivel == 1:
		return mal("Un linaje no puede dejar de replicarse.")
	reembolso = float(catalogo.get(id_rasgo, {}).get("coste_variacion", 10.0)) * nivel * float(_aj(mundo, "reembolso_perder", 0.3))
	if nivel == 1:
		del linaje.rasgos[id_rasgo]
	else:
		linaje.rasgos[id_rasgo] = nivel - 1
	linaje.variacion = round(linaje.variacion + reembolso, 4)
	nombre = catalogo.get(id_rasgo, {}).get("nombre", id_rasgo)
	mundo.hecho("mutacion", "{linaje} pierde {rasgo}.", "", "", E.NORMAL, linaje=linaje.nombre, rasgo=nombre)
	return bien("{rasgo} baja a nivel {nivel}. Recuperas {variacion} de variación.", rasgo=nombre, nivel=nivel - 1, variacion=round(reembolso, 1))


def _orden_migrar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Envía parte de la población a un hábitat vecino: ``origen``, ``destino``, ``fraccion`` (0,05 a 0,9)."""
	biosfera = _biosfera(mundo)
	linaje = _linaje_jugador(mundo)
	if biosfera is None or linaje is None:
		return mal("No tienes un linaje vivo.")
	origen = biosfera.habitats.get(str(orden.get("origen", "")))
	destino = biosfera.habitats.get(str(orden.get("destino", "")))
	if origen is None or destino is None:
		return mal("Ese hábitat no existe.")
	if destino.id not in origen.vecinos:
		return mal("{destino} no es vecino de {origen}.", destino=destino.nombre, origen=origen.nombre)
	poblacion = linaje.poblacion.get(origen.id, 0.0)
	fraccion = comun.limitar(float(orden.get("fraccion", 0.3)), 0.05, 0.9)
	if poblacion * fraccion < 2.0:
		return mal("En {origen} no hay población suficiente para migrar.", origen=origen.nombre)
	aptitud, factores = calcular_aptitud(mundo, biosfera, linaje, destino)
	if aptitud < 0.05:
		peor = min(factores, key=lambda f: f[1])
		return mal("Tu linaje no sobreviviría en {destino}. El mayor obstáculo: {factor}.", destino=destino.nombre, factor=peor[0])
	ef = efectos(mundo, linaje)
	supervivencia = comun.limitar(0.2 + 0.25 * ef.get("movilidad", 0.0) + 0.2 * ef.get("dispersion", 0.0), 0.1, 0.9)
	salen = poblacion * fraccion
	llegan = salen * supervivencia
	linaje.poblacion[origen.id] = poblacion - salen
	linaje.poblacion[destino.id] = linaje.poblacion.get(destino.id, 0.0) + llegan
	mundo.cache.pop(("biomasa", biosfera.cuerpo), None)
	mundo.hecho("migracion", "{linaje} migra de {origen} a {destino}.", "", destino.id, E.NORMAL, linaje=linaje.nombre, origen=origen.nombre, destino=destino.nombre)
	return bien("Migración a {destino}: salen {salen} y llegan {llegan}. Aptitud allí: {aptitud} por ciento.", destino=destino.nombre,
		salen=round(salen, 1), llegan=round(llegan, 1), aptitud=round(aptitud * 100))


def _orden_simbiosis(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Se asocia con otro linaje, o lo integra para siempre: ``con``, ``integrar``."""
	biosfera = _biosfera(mundo)
	linaje = _linaje_jugador(mundo)
	if biosfera is None or linaje is None:
		return mal("No tienes un linaje vivo.")
	socio = biosfera.linajes.get(str(orden.get("con", "")))
	if socio is None or socio.extinto_turno >= 0 or socio.id == linaje.id:
		return mal("Ese linaje no existe o se ha extinguido.")
	comunes = [h for h in linaje.poblacion if socio.poblacion.get(h, 0.0) > 0.0 and linaje.poblacion[h] > 0.0]
	if not comunes:
		return mal("{socio} no comparte ningún hábitat con tu linaje.", socio=socio.nombre)
	ef = efectos(mundo, linaje)
	if orden.get("integrar"):
		if socio.id not in linaje.simbiontes:
			return mal("Primero hay que establecer la simbiosis con {socio}.", socio=socio.nombre)
		if linaje.rasgos.get("endosimbiosis", 0) < 1:
			return mal("Integrar a un simbionte requiere el rasgo Endosimbiosis.")
		catalogo = mundo.contenido.de("rasgos")
		heredables = [r for r in ("fotosintesis", "quimiosintesis", "respiracion_aerobia", "fijacion_nitrogeno") if socio.rasgos.get(r, 0) > linaje.rasgos.get(r, 0) and r in catalogo]
		if not heredables:
			return mal("{socio} no tiene ningún metabolismo que tu linaje pueda incorporar.", socio=socio.nombre)
		ganado = heredables[0]
		linaje.rasgos[ganado] = linaje.rasgos.get(ganado, 0) + 1
		linaje.simbiontes.remove(socio.id)
		mundo.hecho("simbiosis", "{linaje} integra a {socio} en sus propias células y gana {rasgo}.", "", "", E.IMPORTANTE,
			linaje=linaje.nombre, socio=socio.nombre, rasgo=catalogo[ganado]["nombre"])
		return bien("{socio} pasa a formar parte de tus células. Ganas {rasgo}.", socio=socio.nombre, rasgo=catalogo[ganado]["nombre"])
	if socio.id in linaje.simbiontes:
		return mal("Ya vives en simbiosis con {socio}.", socio=socio.nombre)
	plazas = 1 + int(ef.get("simbiosis", 0.0))
	if len(linaje.simbiontes) >= plazas:
		return mal("Tu linaje no puede mantener más simbiosis: tiene {plazas}. Los rasgos Endosimbiosis y Fijación de nitrógeno dan más.", plazas=plazas)
	coste = float(_aj(mundo, "coste_simbiosis", 5.0))
	if linaje.variacion < coste:
		return mal("Falta variación genética: hacen falta {coste} y tu linaje tiene {tienes}.", coste=coste, tienes=round(linaje.variacion, 1))
	linaje.variacion = round(linaje.variacion - coste, 4)
	linaje.simbiontes.append(socio.id)
	if linaje.id not in socio.simbiontes:
		socio.simbiontes.append(linaje.id)
	mundo.hecho("simbiosis", "{linaje} y {socio} empiezan a vivir en simbiosis.", "", comunes[0], E.NORMAL, linaje=linaje.nombre, socio=socio.nombre)
	return bien("Simbiosis establecida con {socio}: os beneficiáis mutuamente donde convivís.", socio=socio.nombre)


def _orden_especializar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Especializa el linaje en un tipo de hábitat (``habitat``: región o tipo; vacío para generalizar)."""
	biosfera = _biosfera(mundo)
	linaje = _linaje_jugador(mundo)
	if biosfera is None or linaje is None:
		return mal("No tienes un linaje vivo.")
	pedido = str(orden.get("habitat", ""))
	tipo = biosfera.habitats[pedido].tipo if pedido in biosfera.habitats else pedido
	if tipo and tipo not in mundo.contenido.de("habitats"):
		return mal("Ese tipo de hábitat no existe.")
	if tipo == linaje.especializacion:
		return mal("Tu linaje ya está así.")
	coste = float(_aj(mundo, "coste_especializar", 8.0))
	if linaje.variacion < coste:
		return mal("Falta variación genética: hacen falta {coste} y tu linaje tiene {tienes}.", coste=coste, tienes=round(linaje.variacion, 1))
	linaje.variacion = round(linaje.variacion - coste, 4)
	linaje.especializacion = tipo
	if not tipo:
		return bien("Tu linaje vuelve a ser generalista.")
	nombre = mundo.contenido.uno("habitats", tipo)["nombre"]
	mundo.hecho("mutacion", "{linaje} se especializa en {habitat}.", "", "", E.NORMAL, linaje=linaje.nombre, habitat=nombre)
	return bien("Tu linaje se especializa en {habitat}: rinde un 20 por ciento más allí y un 10 por ciento menos fuera.", habitat=nombre)


def _orden_continuar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Tras extinguirse el linaje propio, sigue la partida con un pariente vivo: ``linaje``."""
	partida = mundo.partida
	biosfera = _biosfera(mundo)
	decision = partida.decisiones_pendientes.get("extincion")
	if biosfera is None or decision is None:
		return mal("Tu linaje no se ha extinguido.")
	elegido = biosfera.linajes.get(str(orden.get("linaje", "")))
	if elegido is None or elegido.extinto_turno >= 0 or elegido.id not in decision.get("opciones", []):
		return mal("Ese linaje no está entre los parientes vivos.")
	anterior = biosfera.linajes.get(partida.linaje_jugador)
	if anterior:
		anterior.del_jugador = False
	elegido.del_jugador = True
	partida.linaje_jugador = elegido.id
	del partida.decisiones_pendientes["extincion"]
	mundo.hecho("biologia", "La historia continúa con el linaje {linaje}.", "", "", E.IMPORTANTE, linaje=elegido.nombre)
	return bien("Ahora guías al linaje {linaje}.", linaje=elegido.nombre)


ORDENES: dict[str, Callable[[Mundo, dict[str, Any]], Resultado]] = {
	"elegir_cuna": _orden_elegir_cuna,
	"adoptar_rasgo": _orden_adoptar_rasgo,
	"perder_rasgo": _orden_perder_rasgo,
	"migrar": _orden_migrar,
	"simbiosis": _orden_simbiosis,
	"especializar": _orden_especializar,
	"continuar_con_descendiente": _orden_continuar,
}


# --- Consultas ------------------------------------------------------------------------

def _linaje_o_jugador(mundo: Mundo, id_linaje: str | None) -> tuple[E.Biosfera | None, E.Linaje | None]:
	"""Linaje pedido, o el del jugador si no se indica."""
	biosfera = _biosfera(mundo)
	if biosfera is None:
		return None, None
	return biosfera, biosfera.linajes.get(id_linaje or mundo.partida.linaje_jugador)


def rasgos_disponibles(mundo: Mundo, id_linaje: str | None = None) -> list[dict[str, Any]]:
	"""Todos los rasgos con su nivel, su coste y, si no se pueden adoptar, qué falta y por qué."""
	_biosfera_actual, linaje = _linaje_o_jugador(mundo, id_linaje)
	if linaje is None:
		return []
	lista: list[dict[str, Any]] = []
	for rasgo in sorted(mundo.contenido.de("rasgos").values(), key=lambda r: (r.get("etapa", 0), r["id"])):
		motivos = problemas_rasgo(mundo, linaje, rasgo["id"])
		coste = coste_rasgo(mundo, linaje, rasgo["id"])
		if not motivos and linaje.variacion + 1e-9 < coste:
			motivos = [("Falta variación genética: hacen falta {coste} y tu linaje tiene {tienes}.", {"coste": round(coste, 1), "tienes": round(linaje.variacion, 1)})]
		lista.append({
			"id": rasgo["id"], "nombre": rasgo["nombre"], "descripcion": rasgo.get("descripcion", ""), "grupo": rasgo.get("grupo", ""),
			"etapa": rasgo.get("etapa", 0), "nivel": linaje.rasgos.get(rasgo["id"], 0), "nivel_max": rasgo.get("nivel_max", 1),
			"coste": round(coste, 1), "coste_energia": rasgo.get("coste_energia", 0.0), "efectos": dict(rasgo.get("efectos", {})),
			"disponible": not motivos, "motivos": motivos,
		})
	return lista


def explicar_aptitud(mundo: Mundo, id_linaje: str | None, region: str) -> dict[str, Any]:
	"""Aptitud de un linaje en una región, factor a factor, con su balance de energía."""
	biosfera, linaje = _linaje_o_jugador(mundo, id_linaje)
	habitat = biosfera.habitats.get(region) if biosfera else None
	if biosfera is None or linaje is None or habitat is None:
		return {"aptitud": 0.0, "factores": [], "energia": {}}
	aptitud, factores = calcular_aptitud(mundo, biosfera, linaje, habitat)
	return {
		"linaje": linaje.id, "region": region, "nombre_region": habitat.nombre, "aptitud": round(aptitud, 4),
		"factores": [(nombre, round(valor, 4)) for nombre, valor in factores],
		"energia": {clave: round(valor, 4) for clave, valor in energia(mundo, biosfera, linaje, habitat).items()},
		"gremio": gremio(efectos(mundo, linaje)), "poblacion": round(linaje.poblacion.get(region, 0.0), 1),
		"viable": aptitud >= float(_aj(mundo, "umbral_aptitud", 0.35)),
	}


def resumen_linaje(mundo: Mundo, id_linaje: str | None = None) -> dict[str, Any]:
	"""Ficha de un linaje: población por hábitat, rasgos, variación, gremio y capacidades mentales."""
	biosfera, linaje = _linaje_o_jugador(mundo, id_linaje)
	if biosfera is None or linaje is None:
		return {}
	ef = efectos(mundo, linaje)
	catalogo = mundo.contenido.de("rasgos")
	return {
		"id": linaje.id, "nombre": linaje.nombre, "vivo": linaje.extinto_turno < 0, "del_jugador": linaje.id == mundo.partida.linaje_jugador,
		"poblacion_total": round(_total(linaje), 1), "variacion": round(linaje.variacion, 1), "gremio": gremio(ef), "generacion": linaje.generacion,
		"poblacion": [{"region": h, "nombre": biosfera.habitats[h].nombre, "poblacion": round(p, 1), "aptitud": linaje.aptitud.get(h, 0.0)}
			for h, p in sorted(linaje.poblacion.items()) if h in biosfera.habitats],
		"rasgos": [{"id": r, "nombre": catalogo.get(r, {}).get("nombre", r), "nivel": n} for r, n in sorted(linaje.rasgos.items())],
		"simbiontes": [{"id": s, "nombre": biosfera.linajes[s].nombre} for s in linaje.simbiontes if s in biosfera.linajes],
		"especializacion": linaje.especializacion, "ancestro": linaje.ancestro,
		"mente": {clave: round(ef.get(clave, 0.0), 2) for clave in ("cognicion", "socialidad", "manipulacion", "comunicacion")},
	}


def arbol_filogenetico(mundo: Mundo) -> list[dict[str, Any]]:
	"""Todos los linajes conocidos con su ancestro, para recorrer el árbol de la vida como una lista jerárquica."""
	biosfera = _biosfera(mundo)
	if biosfera is None:
		return []
	hijos: dict[str, list[str]] = {}
	for linaje in biosfera.linajes.values():
		hijos.setdefault(linaje.ancestro if linaje.ancestro in biosfera.linajes else "", []).append(linaje.id)
	lista: list[dict[str, Any]] = []

	def recorrer(identificador: str, profundidad: int) -> None:
		linaje = biosfera.linajes[identificador]
		lista.append({
			"id": linaje.id, "nombre": linaje.nombre, "ancestro": linaje.ancestro, "profundidad": profundidad, "vivo": linaje.extinto_turno < 0,
			"poblacion": round(_total(linaje), 1), "nacido_turno": linaje.nacido_turno, "extinto_turno": linaje.extinto_turno,
			"del_jugador": linaje.id == mundo.partida.linaje_jugador, "gremio": gremio(efectos(mundo, linaje)),
		})
		for hijo in sorted(hijos.get(identificador, []), key=lambda i: (biosfera.linajes[i].nacido_turno, i)):
			recorrer(hijo, profundidad + 1)

	for raiz in sorted(hijos.get("", []), key=lambda i: (biosfera.linajes[i].nacido_turno, i)):
		recorrer(raiz, 0)
	return lista


def resumen_biosfera(mundo: Mundo) -> dict[str, Any]:
	"""Vista general de la vida del mundo natal: etapa, linajes vivos, oxígeno y amenazas."""
	biosfera = _biosfera(mundo)
	if biosfera is None:
		return {}
	vivos = _vivos(biosfera)
	return {
		"etapa_prebiotica": round(biosfera.etapa_prebiotica, 3), "cuna": mundo.partida.banderas.get("cuna"), "linajes_vivos": len(vivos),
		"extinciones": biosfera.extinciones, "oxigeno": round(biosfera.oxigeno, 4), "amenazas": dict(sorted(biosfera.amenazas.items())),
		"biomasa_total": round(sum(_total(lin) for lin in vivos), 1),
		"habitats": [{"id": h.id, "nombre": h.nombre, "tipo": h.tipo, "medio": h.medio, "temperatura": round(h.temperatura, 1), "luz": round(h.luz, 2),
			"quimica": round(h.quimica, 2), "nutrientes": round(h.nutrientes, 1), "estabilidad": h.estabilidad,
			"linajes": sum(1 for lin in vivos if lin.poblacion.get(h.id, 0.0) > 0.0)} for h in biosfera.habitats.values()],
	}
