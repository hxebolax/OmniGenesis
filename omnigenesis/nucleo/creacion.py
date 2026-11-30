"""Creación de partidas.

La campaña completa empieza en la cosmogénesis; los inicios avanzados son escenarios
opcionales que montan un mundo ya evolucionado con las mismas reglas (un linaje sembrado, la
misma conversión a pueblos y las tecnologías de las eras anteriores ya dominadas).

Ninguna partida es igual a otra: si no se da una semilla, se toma una al azar del sistema.
"""

from __future__ import annotations

import logging
import secrets
from typing import Any

from . import comun, universo
from . import estado as E
from .datos import Contenido, id_meta
from .simulacion import Motor, Mundo
from .sistemas import eras

log = logging.getLogger(__name__)

# Bonificaciones de la IA por dificultad. Se enseñan al jugador al elegirla: no hay ventajas ocultas.
DIFICULTADES = {"relajada": 0.85, "normal": 1.0, "dificil": 1.15, "extrema": 1.3}

ERAS_INICIO = ("cosmogenesis", "evolucion", "primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar", "galactica", "intergalactica", "trascendencia")


def semilla_nueva() -> int:
	"""Semilla aleatoria de 48 bits (cabe de sobra en JSON y es fácil de dictar)."""
	return secrets.randbits(48)


def _dominar_eras_anteriores(mundo: Mundo, faccion: E.Faccion, hasta: str) -> None:
	"""Da por aprendidas y adoptadas las tecnologías no especulativas de las eras anteriores a ``hasta``."""
	limite = mundo.orden_era(hasta)
	for identificador, tec in sorted(mundo.contenido.de("tecnologias").items()):
		if mundo.orden_era(tec.get("era", "")) < limite and not tec.get("especulativa") and not _excluida(faccion, tec):
			faccion.tecnologias[identificador] = E.EstadoTec(E.TEC_ADOPTADA, float(tec.get("coste", 0.0)), 1.0, "propia")


def _excluida(faccion: E.Faccion, tec: dict[str, Any]) -> bool:
	"""¿Excluye esta tecnología a otra que la facción ya tiene? (caminos alternativos)."""
	return any(otra in faccion.tecnologias for otra in tec.get("excluye", []))


def _dotar(mundo: Mundo, faccion: E.Faccion, inicio: dict[str, Any], era: str) -> None:
	"""Lleva una facción recién nacida al nivel de la era de inicio: población, edificios, reservas y gobierno."""
	p = mundo.partida
	_dominar_eras_anteriores(mundo, faccion, era)
	faccion.era = era
	faccion.era_maxima = era
	faccion.tesoro = float(inicio.get("tesoro", 0.0))
	gobierno = str(inicio.get("gobierno", ""))
	if gobierno in mundo.contenido.de("gobiernos"):
		faccion.gobierno = gobierno
	capital = comun.capital_de(mundo, faccion)
	if capital is None:
		return
	objetivo = float(inicio.get("poblacion", 0.0))
	if objetivo > capital.cohortes.total():
		# Un inicio avanzado declara su población: es la fuente explícita de esos habitantes.
		capital.cohortes = E.Cohortes(objetivo * 0.3, objetivo * 0.58, objetivo * 0.12)
	capital.tipo = str(inicio.get("tipo_capital", capital.tipo))
	capital.educacion = float(inicio.get("educacion", capital.educacion))
	edificios = mundo.contenido.de("edificios")
	for identificador, cantidad in sorted(inicio.get("edificios", {}).items()):
		if identificador in edificios:
			capital.edificios[identificador] = E.Edificado(cantidad=int(cantidad))
	for recurso, cantidad in sorted(inicio.get("inventario", {}).items()):
		if recurso in mundo.contenido.de("recursos"):
			comun.meter(capital.inventario, recurso, float(cantidad))
	bio = p.biosferas.get(capital.cuerpo)
	libres = [h for h in sorted(bio.habitats) if not any(a.region == h for a in p.asentamientos.values())] if bio else []
	for indice in range(int(inicio.get("asentamientos", 1)) - 1):
		if indice >= len(libres):
			break
		gente = objetivo * 0.25 if objetivo else 150.0
		otro = comun.fundar_asentamiento(mundo, faccion, libres[indice], capital.cuerpo, gente, "aldea", inventario={k: v * 0.25 for k, v in inicio.get("inventario", {}).items() if k in mundo.contenido.de("recursos")})
		for identificador, cantidad in sorted(inicio.get("edificios_secundarios", {}).items()):
			if identificador in edificios:
				otro.edificios[identificador] = E.Edificado(cantidad=int(cantidad))
	for colonia in inicio.get("colonias", []):
		cuerpo = str(colonia.get("cuerpo", ""))
		try:
			biosfera = universo.asegurar_biosfera(mundo, cuerpo)
		except Exception:
			log.warning("El escenario nombra un cuerpo que no existe: %s", cuerpo)
			continue
		region = sorted(biosfera.habitats)[0] if biosfera.habitats else cuerpo
		nueva = comun.fundar_asentamiento(mundo, faccion, region, cuerpo, float(colonia.get("poblacion", 200.0)), str(colonia.get("tipo", "colonia")),
			inventario={k: float(v) for k, v in colonia.get("inventario", {}).items() if k in mundo.contenido.de("recursos")})
		nueva.soporte_vital = float(colonia.get("soporte_vital", 0.5))
		for identificador, cantidad in sorted(colonia.get("edificios", {}).items()):
			if identificador in edificios:
				nueva.edificios[identificador] = E.Edificado(cantidad=int(cantidad))
		faccion.conocido[cuerpo] = 3


def crear_partida(contenido: Contenido, config: E.ConfigPartida | None = None, semilla: int | None = None, nombre: str = "",
		escenario: str = "", cuerpo_natal: str = "", era_inicio: str = "cosmogenesis", especie: str = "") -> Motor:
	"""Crea una partida nueva y devuelve su motor listo para jugar.

	- ``escenario``: identificador de la sección ``escenarios``; fija era, semilla opcional, ajustes e inicio.
	- ``cuerpo_natal``: mundo donde empieza la vida (uno de ``universo.candidatos_natales``); por defecto, al azar.
	- ``era_inicio`` y ``especie``: inicio avanzado sin escenario.
	"""
	from .sistemas import biologia

	config = config or E.ConfigPartida()
	inicio: dict[str, Any] = {}
	datos_escenario = contenido.de("escenarios").get(escenario) if escenario else None
	if datos_escenario:
		era_inicio = datos_escenario.get("era", era_inicio)
		inicio = dict(datos_escenario.get("inicio", {}))
		if semilla is None and datos_escenario.get("semilla"):
			semilla = int(datos_escenario["semilla"])
		for clave, valor in datos_escenario.get("ajustes", {}).items():
			if hasattr(config, clave):
				setattr(config, clave, valor)
		# Los objetivos son victorias (por su identificador) o condiciones sueltas, que al cargar el
		# contenido se han reunido en la meta propia del escenario.
		objetivos = [o for o in datos_escenario.get("objetivos", []) if isinstance(o, str) and o in contenido.de("victorias")]
		if any(isinstance(o, dict) for o in datos_escenario.get("objetivos", [])) and id_meta(escenario) in contenido.de("victorias"):
			objetivos.append(id_meta(escenario))
		if objetivos:
			config.victorias = objetivos
		cuerpo_natal = cuerpo_natal or str(inicio.get("cuerpo", ""))
		especie = especie or str(inicio.get("especie", ""))
	if semilla is None:
		semilla = semilla_nueva()
	config.bonificacion_ia = DIFICULTADES.get(config.dificultad, 1.0)
	partida = E.Partida(nombre=nombre or "Partida", semilla=int(semilla), config=config, escenario=escenario, mods_activos=contenido.mods_activos())
	motor = Motor(partida, contenido)
	mundo = motor.mundo
	candidatos = universo.candidatos_natales(partida.semilla)
	ids = [c["id"] for c in candidatos]
	if cuerpo_natal not in ids:
		cuerpo_natal = mundo.azar.elegir(ids)
	biosfera = biologia.iniciar_biosfera(mundo, cuerpo_natal)
	era = contenido.de("eras").get(era_inicio, contenido.de("eras")["cosmogenesis"])
	partida.era_mundo = era["id"]
	natal = universo.cuerpo(partida, cuerpo_natal)
	mundo.hecho("origen", "En el sistema {sistema}, el mundo {mundo} se enfría. Aquí empieza esta historia.", "", "", E.IMPORTANTE,
		sistema=universo.sistema(partida.semilla, partida.sistema_natal)["nombre"], mundo=natal["nombre"])
	if era["id"] == "cosmogenesis":
		partida.fase = "biologica"
	else:
		_inicio_avanzado(mundo, biosfera, era, inicio, especie)
	partida.azar_estado = mundo.azar.estado()
	return motor


def _inicio_avanzado(mundo: Mundo, biosfera: E.Biosfera, era: dict[str, Any], inicio: dict[str, Any], especie: str) -> None:
	"""Monta un mundo ya evolucionado para empezar en una era posterior."""
	from .sistemas import biologia

	p = mundo.partida
	especies = mundo.contenido.de("especies")
	if especie not in especies:
		# Por defecto, una especie cuyo medio exista en el mundo natal.
		medios = {h.medio for h in biosfera.habitats.values()}
		aptas = [i for i in sorted(especies) if especies[i].get("medio", "terrestre") in medios and especies[i].get("tipo", "biologica") == "biologica"]
		especie = mundo.azar.elegir(aptas or sorted(especies))
	datos = especies[especie]
	medio = datos.get("medio", "terrestre")
	propias = [h for h in sorted(biosfera.habitats) if biosfera.habitats[h].medio == medio] or sorted(biosfera.habitats)
	reparto = {h: 700.0 for h in propias[: max(2, p.config.num_rivales + 2)]}
	rasgos = dict(datos["rasgos"])
	if era["id"] == "evolucion":
		# Se empieza con el antepasado de la especie, no con la especie hecha: la mente está por evolucionar.
		# (Con la especie completa las condiciones de la era siguiente ya se cumplían y la fase duraba tres turnos.)
		for rasgo in ("cognicion", "manipulacion", "comunicacion", "mente_colonial"):
			rasgos.pop(rasgo, None)
		for rasgo in ("socialidad", "cerebro"):
			if rasgos.get(rasgo, 0) > 1:
				rasgos[rasgo] = 1
	linaje = biologia.sembrar_linaje(mundo, p.cuerpo_natal, rasgos, reparto, True, datos.get("tipo", "biologica"))
	linaje.nombre = datos["nombre"]
	biosfera.oxigeno = max(biosfera.oxigeno, 0.2)
	if era["id"] == "evolucion":
		p.fase = "biologica"
		p.era_mundo = "evolucion"
		return
	jugador = eras.a_fase_social(mundo)
	if jugador is None:
		raise RuntimeError("No se ha podido fundar la civilización inicial del escenario")
	for faccion in comun.facciones_vivas(mundo):
		propio = inicio if faccion.es_jugador else _inicio_rival(inicio)
		if propio.get("edificios") or era["id"] == "primitiva":
			_dotar(mundo, faccion, propio, era["id"])
		else:
			# Sin escenario detallado, la civilización se monta sola con lo propio de su era.
			_dominar_eras_anteriores(mundo, faccion, era["id"])
			faccion.era = era["id"]
			faccion.era_maxima = era["id"]
			_dotar_automaticamente(mundo, faccion, era["id"], faccion.es_jugador)
			if "poblacion" in propio or "tesoro" in propio:
				faccion.tesoro = float(propio.get("tesoro", faccion.tesoro))
	p.era_mundo = era["id"]


def _inicio_rival(inicio: dict[str, Any]) -> dict[str, Any]:
	"""Los rivales empiezan con lo mismo que el jugador, sin colonias de regalo."""
	copia = {clave: valor for clave, valor in inicio.items() if clave != "colonias"}
	return copia


def descripcion_dificultad(dificultad: str) -> tuple[str, dict[str, Any]]:
	"""Texto (plantilla y huecos) que declara la bonificación de la IA en esa dificultad."""
	factor = DIFICULTADES.get(dificultad, 1.0)
	if factor == 1.0:
		return "Las demás civilizaciones juegan con las mismas reglas que tú, sin ventajas.", {}
	if factor < 1.0:
		return "Las demás civilizaciones producen e investigan un {n} por ciento menos que tú.", {"n": round((1 - factor) * 100)}
	return "Las demás civilizaciones producen e investigan un {n} por ciento más que tú. No tienen ninguna otra ventaja ni ven lo que tú no has descubierto.", {"n": round((factor - 1) * 100)}


# --- Dotación automática de los inicios avanzados -------------------------------------------

# Población de partida de una civilización según la era en la que empieza. Es la fuente explícita
# de esos habitantes: un inicio avanzado es un escenario, no algo que la simulación produzca sola.
POBLACION_INICIAL = {"antigua": 900.0, "industrial": 4000.0, "contemporanea": 14000.0, "orbital": 30000.0, "interplanetaria": 60000.0,
	"interestelar": 150000.0, "galactica": 400000.0, "intergalactica": 900000.0, "trascendencia": 2000000.0}
# Parte de los trabajadores que una sociedad en marcha dedica a cada función.
CUOTAS_INICIALES = (("agricultura", 0.30), ("extraccion", 0.10), ("industria", 0.15), ("ciencia", 0.10), ("servicios", 0.08), ("comercio", 0.04),
	("transporte", 0.03), ("gobierno", 0.02), ("espacial", 0.03))


def _edificable(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, datos: dict[str, Any]) -> bool:
	"""¿Tiene sentido que este asentamiento tenga ese edificio al empezar? Tecnología, era y yacimiento."""
	if not mundo.era_alcanzada(faccion, datos.get("era_minima", "primitiva")):
		return False
	if any(not mundo.tiene_tec(faccion, tec) for tec in datos.get("requiere_tec", [])):
		return False
	bio = mundo.partida.biosferas.get(asentamiento.cuerpo)
	habitat = bio.habitats.get(asentamiento.region) if bio else None
	yacimiento = datos.get("requiere_yacimiento")
	if yacimiento and (habitat is None or habitat.yacimientos.get(yacimiento, 0.0) <= 0.0):
		return False
	for recurso in datos.get("entradas", {}):
		# No se dota de fábricas cuya materia prima no existe en el mundo de partida.
		if recurso in ("antimateria", "computronio", "materia_exotica"):
			return False
	return True


def _mejor_de(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, categoria: str, recurso: str = "") -> str:
	"""El edificio más moderno de una categoría que este asentamiento puede tener (el que más rinde si se pide un recurso)."""
	candidatos = []
	for identificador, datos in sorted(mundo.contenido.de("edificios").items()):
		if datos.get("categoria") != categoria or datos.get("unico") and categoria not in ("gobierno",):
			continue
		if recurso and recurso not in datos.get("salidas", {}):
			continue
		if _edificable(mundo, faccion, asentamiento, datos):
			rinde = float(datos.get("salidas", {}).get(recurso, 0.0)) / max(1.0, float(datos.get("trabajadores", 1.0))) if recurso else 0.0
			# La energía y el agua de partida no deben depender de un combustible que quizá nadie produce.
			autonomo = not [r for r in datos.get("entradas", {}) if r != "herramientas"]
			candidatos.append((autonomo if recurso in ("energia", "agua") else True, mundo.orden_era(datos.get("era_minima", "primitiva")), rinde, identificador))
	return max(candidatos)[3] if candidatos else ""


def dotacion_automatica(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, poblacion: float) -> None:
	"""Da a un asentamiento la población, los edificios y las reservas propias de la era de la facción.

	Reparte a los trabajadores entre funciones con ``CUOTAS_INICIALES``, eligiendo en cada una el
	edificio más moderno que la facción sabe hacer y que el lugar admite; añade vivienda para todos,
	energía para lo que lo pide y almacenes con reservas para unos turnos.
	"""
	from .sistemas import poblacion as POB

	edificios = mundo.contenido.de("edificios")
	asentamiento.cohortes = E.Cohortes(poblacion * 0.3, poblacion * 0.58, poblacion * 0.12)
	asentamiento.educacion = min(0.9, 0.08 * mundo.orden_era(faccion.era))
	asentamiento.salud = 0.75
	asentamiento.edificios.clear()
	fuerza = asentamiento.cohortes.adultos * 0.85

	def poner(identificador: str, cantidad: int) -> None:
		if identificador and cantidad > 0:
			previo = asentamiento.edificios.get(identificador)
			asentamiento.edificios[identificador] = E.Edificado(cantidad=cantidad + (previo.cantidad if previo else 0))

	necesita = POB.necesidades(mundo, asentamiento)
	comida = _mejor_de(mundo, faccion, asentamiento, "agricultura", "alimento")
	if comida:
		por_edificio = float(edificios[comida]["salidas"]["alimento"])
		poner(comida, max(1, int(necesita.get("alimento", poblacion * 0.5) * 1.25 / max(1.0, por_edificio)) + 1))
	agua = next((i for i in sorted(edificios) if "agua" in edificios[i].get("salidas", {}) and _edificable(mundo, faccion, asentamiento, edificios[i])), "")
	if agua:
		poner(agua, max(1, int(necesita.get("agua", poblacion * 0.1) * 1.2 / float(edificios[agua]["salidas"]["agua"])) + 1))
	for categoria, cuota in CUOTAS_INICIALES:
		if categoria == "agricultura":
			continue
		elegidos: list[str] = []
		if categoria in ("industria", "extraccion", "servicios"):
			# Variedad: un edificio distinto por cada bien que la gente o las fábricas necesitan.
			for recurso in ("herramientas", "materiales", "metales", "ropa", "bienes", "medicinas", "combustible", "maquinaria", "electronica", "componentes",
					"madera", "piedra", "mineral", "carbon", "arcilla", "fibras", "petroleo", "servicios", "aleaciones", "quimicos", "plasticos",
					"silicatos", "nanomateriales", "volatiles", "antimateria"):
				mejor = _mejor_de(mundo, faccion, asentamiento, categoria, recurso)
				if mejor and mejor not in elegidos:
					elegidos.append(mejor)
		else:
			mejor = _mejor_de(mundo, faccion, asentamiento, categoria, "conocimiento" if categoria == "ciencia" else "")
			if mejor:
				elegidos.append(mejor)
		if not elegidos:
			continue
		brazos = fuerza * cuota / len(elegidos)
		for identificador in elegidos:
			plantilla = float(edificios[identificador].get("trabajadores", 0.0))
			poner(identificador, 1 if plantilla <= 0 or edificios[identificador].get("unico") else max(1, int(brazos / plantilla)))
	# Lo que la gente consume cada turno debe salir de sus propias fábricas y servicios desde el primer día:
	# un inicio avanzado nace en equilibrio, no con carencias que tarden decenas de turnos en corregirse.
	for recurso in ("medicinas", "ropa", "bienes", "servicios"):
		pide = float(necesita.get(recurso, 0.0)) * 1.15
		da = sum(float(edificios[i].get("salidas", {}).get(recurso, 0.0)) * e.cantidad for i, e in asentamiento.edificios.items())
		if pide <= da:
			continue
		mejor = max((_mejor_de(mundo, faccion, asentamiento, categoria, recurso) for categoria in ("servicios", "industria", "comercio")),
			key=lambda i: (float(edificios[i]["salidas"][recurso]) / max(1.0, float(edificios[i].get("trabajadores", 1.0))) if i else 0.0, i))
		if mejor:
			poner(mejor, int((pide - da) / float(edificios[mejor]["salidas"][recurso])) + 1)
	pedida = sum(float(edificios[i].get("energia", 0.0)) * e.cantidad for i, e in asentamiento.edificios.items()) + necesita.get("energia", 0.0)
	central = _mejor_de(mundo, faccion, asentamiento, "energia", "energia")
	if central and pedida > 0.0:
		poner(central, max(1, int(pedida * 1.3 / max(1.0, float(edificios[central]["salidas"]["energia"]))) + 1))
	casas = [(float(d.get("efectos", {}).get("vivienda", 0.0)), i) for i, d in sorted(edificios.items()) if d.get("efectos", {}).get("vivienda") and _edificable(mundo, faccion, asentamiento, d) and d.get("medio", "") != "artificial"]
	if casas:
		cabida, casa = max(casas)
		poner(casa, int(poblacion * 1.15 / cabida) + 1)
	almacenes = [(float(d.get("efectos", {}).get("almacenamiento", 0.0)), i) for i, d in sorted(edificios.items()) if d.get("efectos", {}).get("almacenamiento") and _edificable(mundo, faccion, asentamiento, d)]
	if almacenes:
		poner(max(almacenes)[1], 2 + int(poblacion / 5000))
	# Reservas: varios turnos de lo que la gente consume y un fondo de materiales para obras y mantenimiento.
	asentamiento.inventario.clear()
	for recurso, cantidad in sorted(necesita.items()):
		if recurso in mundo.contenido.de("recursos") and mundo.contenido.de("recursos")[recurso].get("almacenable", True) and recurso not in ("energia", "servicios", "conocimiento"):
			comun.meter(asentamiento.inventario, recurso, cantidad * 6.0)
	for identificador, edificado in asentamiento.edificios.items():
		for recurso, cantidad in edificios[identificador].get("entradas", {}).items():
			if recurso not in ("energia", "servicios", "conocimiento"):
				comun.meter(asentamiento.inventario, recurso, cantidad * edificado.cantidad * 12.0)
	if central:
		# Una central que quema algo arranca con combustible para una temporada larga.
		for recurso, cantidad in edificios[central].get("entradas", {}).items():
			if recurso not in ("energia", "servicios", "conocimiento"):
				comun.meter(asentamiento.inventario, recurso, cantidad * asentamiento.edificios[central].cantidad * 60.0)
	for recurso in ("madera", "piedra", "herramientas", "materiales", "metales"):
		if recurso in mundo.contenido.de("recursos") and mundo.orden_era(faccion.era) >= (3 if recurso in ("materiales", "metales") else 0):
			comun.meter(asentamiento.inventario, recurso, 40.0 + poblacion * 0.05)
	# Fondo de obra de las eras avanzadas: con lo que se construye entonces.
	for recurso, era_desde in (("aleaciones", "contemporanea"), ("maquinaria", "contemporanea"), ("electronica", "contemporanea"), ("componentes", "orbital"),
			("nanomateriales", "interplanetaria"), ("combustible", "orbital")):
		if recurso in mundo.contenido.de("recursos") and mundo.era_alcanzada(faccion, era_desde):
			comun.meter(asentamiento.inventario, recurso, 40.0 + poblacion * (0.02 if recurso == "nanomateriales" else 0.05))
	POB._tipo_por_tamano(mundo, asentamiento)


def _dotar_automaticamente(mundo: Mundo, faccion: E.Faccion, era: str, con_colonias: bool) -> None:
	"""Monta la civilización entera de un inicio avanzado sin escenario detallado."""
	p = mundo.partida
	capital = comun.capital_de(mundo, faccion)
	if capital is None:
		return
	total = POBLACION_INICIAL.get(era, 400.0)
	if not faccion.es_jugador:
		total *= 0.8
	gobiernos = [(mundo.orden_era(g["era_minima"]), i) for i, g in sorted(mundo.contenido.de("gobiernos").items())
		if mundo.orden_era(g["era_minima"]) < mundo.orden_era(era) and all(mundo.tiene_tec(faccion, t) for t in g.get("requiere_tec", []))]
	if gobiernos:
		faccion.gobierno = max(gobiernos)[1]
	faccion.tesoro = total * 1.5
	bio = p.biosferas.get(capital.cuerpo)
	from .sistemas import eras as _eras
	libres = sorted((h for h in (bio.habitats if bio else {}) if not any(a.region == h and not a.abandonado for a in p.asentamientos.values())),
		key=lambda h: (-_eras.aptitud_social(mundo, h), h))
	habitables = [h for h in libres if _eras.aptitud_social(mundo, h) > 0.0]
	# Una civilización en marcha ya explota las materias primas de su era: sus pueblos secundarios
	# están donde hay mineral, carbón o petróleo, aunque no sean los mejores sitios para vivir.
	claves = ["mineral", "carbon"] if mundo.orden_era(era) >= 3 else []
	if mundo.orden_era(era) >= mundo.orden_era("contemporanea"):
		claves += ["petroleo", "tierras_raras", "uranio"]
	propias = {a.region for a in p.asentamientos.values() if a.faccion == faccion.id}
	elegidas: list[str] = []
	for clave in claves:
		cubierto = any(bio.habitats[r].yacimientos.get(clave, 0.0) > 20.0 for r in list(propias) + elegidas if r in bio.habitats)
		if cubierto:
			continue
		con_clave = sorted((h for h in libres if h not in elegidas and bio.habitats[h].yacimientos.get(clave, 0.0) > 20.0),
			key=lambda h: (-sum(1 for c in claves if bio.habitats[h].yacimientos.get(c, 0.0) > 20.0), -_eras.aptitud_social(mundo, h), -bio.habitats[h].yacimientos.get(clave, 0.0), h))
		if con_clave:
			elegidas.append(con_clave[0])
	tope = (3 if mundo.orden_era(era) >= mundo.orden_era("industrial") else 2) if mundo.orden_era(era) >= 3 else 1
	if not faccion.es_jugador:
		tope = min(tope, 2)
	libres = (elegidas + [h for h in habitables if h not in elegidas])[:tope]
	secundarios = len(libres)
	dotacion_automatica(mundo, faccion, capital, total * (0.6 if secundarios else 1.0))
	for indice in range(secundarios):
		otro = comun.fundar_asentamiento(mundo, faccion, libres[indice], capital.cuerpo, 10.0, "aldea")
		dotacion_automatica(mundo, faccion, otro, total * 0.4 / secundarios)
		ruta = E.Ruta(id=p.nuevo_id("rut"), origen=capital.id, destino=otro.id, faccion=faccion.id, tipo="terrestre", activa=True, automatica=True)
		p.rutas[ruta.id] = ruta
	if con_colonias and mundo.orden_era(era) >= mundo.orden_era("interplanetaria"):
		_colonias_iniciales(mundo, faccion, capital, era)
	for identificador in bio.habitats if bio else []:
		faccion.conocido[identificador] = 3
	faccion.conocido[p.sistema_natal] = 2


def _colonias_iniciales(mundo: Mundo, faccion: E.Faccion, capital: E.Asentamiento, era: str) -> None:
	"""Colonias con las que empieza una civilización que ya ha salido de su mundo."""
	p = mundo.partida
	edificios = mundo.contenido.de("edificios")
	cuantas = {"interplanetaria": 1, "interestelar": 2, "galactica": 3, "intergalactica": 4}.get(era, 5)
	candidatos = [c["id"] for c in universo.candidatos_natales(p.semilla) if c["id"] != capital.cuerpo]
	for cuerpo in candidatos[:cuantas]:
		biosfera = universo.asegurar_biosfera(mundo, cuerpo)
		regiones = [h for h in sorted(biosfera.habitats) if not any(a.region == h for a in p.asentamientos.values())]
		if not regiones:
			continue
		colonia = comun.fundar_asentamiento(mundo, faccion, regiones[0], cuerpo, 600.0, "colonia")
		habitabilidad = universo.habitabilidad(p, mundo.contenido, cuerpo, None)[0]
		colonia.soporte_vital = max(0.2, min(1.0, habitabilidad))
		colonia.autonomia = 0.5
		colonia.educacion = 0.6
		for identificador, cantidad in (("modulo_habitat", 8), ("domo_habitat", 2), ("soporte_vital", 4), ("hidroponia", 6)):
			if identificador in edificios and all(mundo.tiene_tec(faccion, t) for t in edificios[identificador].get("requiere_tec", [])):
				colonia.edificios[identificador] = E.Edificado(cantidad=cantidad)
		central = _mejor_de(mundo, faccion, colonia, "energia", "energia")
		if central:
			pedida = sum(float(edificios[i].get("energia", 0.0)) * e.cantidad for i, e in colonia.edificios.items()) + 400.0
			colonia.edificios[central] = E.Edificado(cantidad=max(1, int(pedida * 1.3 / max(1.0, float(edificios[central]["salidas"]["energia"]))) + 1))
		for recurso, cantidad in (("alimento", 2500.0), ("agua", 2500.0), ("materiales", 300.0), ("componentes", 60.0), ("medicinas", 100.0), ("combustible", 200.0)):
			if recurso in mundo.contenido.de("recursos"):
				comun.meter(colonia.inventario, recurso, cantidad)
		faccion.conocido[cuerpo] = 3
		tipo = "interplanetaria"
		ruta = E.Ruta(id=p.nuevo_id("rut"), origen=capital.id, destino=colonia.id, faccion=faccion.id, tipo=tipo, activa=True, automatica=True)
		p.rutas[ruta.id] = ruta
