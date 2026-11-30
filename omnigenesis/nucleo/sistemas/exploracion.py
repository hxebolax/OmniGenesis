"""Exploración: lo que una facción **sabe** del universo, separado de lo que el universo **es**.

``Faccion.conocido[id]`` guarda el nivel de conocimiento de cada lugar:

- 1, detectado: se sabe que existe y poco más.
- 2, cartografiado: valores estimados con un margen de error.
- 3, estudiado: valores reales.

Las consultas de este módulo (``conocido``, ``cercanos``, ``ruta``...) solo devuelven lo que
la facción conoce, con su incertidumbre: son la niebla de guerra en forma de texto. La IA
usa las mismas consultas, así que no ve nada oculto.

La realidad es fija: qué anomalía hay en un sitio y si allí vive una civilización salen de la
semilla de la partida y del identificador del lugar, no de quién llegue primero. Los
**falsos positivos** (``config.falsos_positivos``) son hallazgos que parecen algo y, al
estudiarlos, resultan no ser nada: el jugador ve una certeza estimada, nunca la verdad.

Efecto propio de edificio que lee este módulo: ``capacidad_observacion``.

Recompensas de una anomalía (``recompensas`` en ``anomalias.json``): conocimiento, tesoro,
``recurso:<id>``, ``yacimiento:<id>``, tecnologia, mapa (radio en años luz), mapa_regiones,
contacto, crisis (probabilidad) y ``bandera:<clave>``.
"""

from __future__ import annotations

from typing import Any

from .. import comun, nombres
from .. import espacio_comun as EC
from .. import estado as E
from ..azar import derivar
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)

CAMPOS_CUERPO = ("orbita_ua", "masa", "gravedad", "temperatura", "presion", "agua", "radiacion")
ERAS_CIVILIZACION = ("primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar")
POBLACION_ERA = {"primitiva": 500.0, "antigua": 8000.0, "industrial": 60000.0, "contemporanea": 400000.0, "orbital": 900000.0, "interplanetaria": 3000000.0, "interestelar": 9000000.0}
ARQUETIPOS = (("terrestre", "biologica"), ("acuatico", "biologica"), ("terrestre", "biologica"), ("subterraneo", "sintetica"), ("aereo", "exotica"))


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	return float(mundo.ajuste("exploracion", clave, de_serie))


def nivel(faccion: E.Faccion, identificador: str) -> int:
	"""Nivel de conocimiento de un lugar (0 si no se sabe nada)."""
	return int(faccion.conocido.get(identificador, 0))


def _subir(faccion: E.Faccion, identificador: str, a_nivel: int) -> bool:
	"""Sube el conocimiento de un lugar. Devuelve si ha cambiado."""
	if a_nivel > nivel(faccion, identificador):
		faccion.conocido[identificador] = a_nivel
		return True
	return False


# --- La realidad: anomalías y civilizaciones ------------------------------------------------

def anomalias_reales(mundo: Mundo, lugar: str) -> list[str]:
	"""Anomalías que de verdad hay en un lugar. No depende de quién ni cuándo lo explore."""
	clase = {"reg": "region", "cue": "cuerpo", "sis": "sistema", "gal": "galaxia"}.get(lugar.split(":")[0], "")
	if not clase:
		return []
	rng = derivar(mundo.partida.semilla, "anomalia", lugar)
	if not rng.probabilidad(_aj(mundo, f"probabilidad_anomalia_{clase}", 0.15)):
		return []
	admitidas = {"sistema": ("sistema", "galaxia"), "galaxia": ("galaxia", "universo")}.get(clase, (clase,))
	candidatas = [a for a in mundo.contenido.ordenados("anomalias", "peso") if a.get("donde") in admitidas]
	if not candidatas:
		return []
	return [rng.elegir_ponderado(candidatas, [a.get("peso", 1.0) for a in candidatas])["id"]]


def _buscar_hallazgos(mundo: Mundo, faccion: E.Faccion, lugar: str, nivel_logrado: int) -> None:
	"""Al cartografiar un lugar aparecen sus anomalías reales y, a veces, espejismos."""
	rastreados = faccion.banderas.setdefault("rastreado", {})
	if lugar in rastreados:
		return
	rastreados[lugar] = mundo.partida.turno
	p = mundo.partida
	catalogo = mundo.contenido.de("anomalias")
	reales = [a for a in anomalias_reales(mundo, lugar) if mundo.era_alcanzada(faccion, catalogo[a].get("era_minima", "cosmogenesis"))]
	for anomalia in reales:
		certeza = comun.limitar(0.35 + 0.15 * nivel_logrado + mundo.azar.uniforme(-0.1, 0.15), 0.05, 0.95)
		_nuevo_hallazgo(mundo, faccion, anomalia, lugar, certeza, True)
	if reales:
		return
	clase = {"reg": "region", "cue": "cuerpo", "sis": "sistema", "gal": "galaxia"}.get(lugar.split(":")[0], "")
	posibles = [a for a in mundo.contenido.ordenados("anomalias", "peso") if a.get("donde") == clase and mundo.era_alcanzada(faccion, a.get("era_minima", "cosmogenesis"))]
	if posibles and mundo.azar.probabilidad(p.config.falsos_positivos * 0.5):
		falsa = mundo.azar.elegir_ponderado(posibles, [a.get("peso", 1.0) * a.get("falso_positivo", 0.2) for a in posibles])
		_nuevo_hallazgo(mundo, faccion, falsa["id"], lugar, mundo.azar.uniforme(0.25, 0.7), False)


def _nuevo_hallazgo(mundo: Mundo, faccion: E.Faccion, tipo: str, lugar: str, certeza: float, real: bool) -> E.Hallazgo:
	p = mundo.partida
	hallazgo = E.Hallazgo(id=p.nuevo_id("hal"), tipo=tipo, lugar=lugar, descubridor=faccion.id, turno=p.turno, certeza=certeza, real=real)
	p.hallazgos[hallazgo.id] = hallazgo
	nombre = mundo.contenido.de("anomalias")[tipo]["nombre"]
	mundo.hecho("hallazgo", "{faccion} detecta un posible hallazgo: {hallazgo}.", faccion.id, lugar, E.DETALLE, faccion=faccion.nombre, hallazgo=nombre)
	if faccion.es_jugador:
		mundo.avisar("exploracion", "Posible hallazgo: {hallazgo}. Certeza estimada: {certeza} por ciento. Hay que estudiarlo para confirmarlo.", E.NORMAL, lugar, "descubrimiento", hallazgo=nombre, certeza=round(certeza * 100))
	return hallazgo


def civilizacion_en(mundo: Mundo, sistema_id: str, descubridor: E.Faccion | None = None) -> E.Faccion | None:
	"""Civilización nativa de un sistema, generándola la primera vez que alguien lo cartografía.

	Que exista sale de la semilla y del sistema. Su número total está acotado por
	``config.num_rivales`` más ``rivales_extra``, para que la galaxia no crezca sin límite.
	"""
	p = mundo.partida
	clave = f"civ:{sistema_id}"
	if clave in p.banderas:
		return p.facciones.get(p.banderas[clave]) if p.banderas[clave] else None
	p.banderas[clave] = ""
	if sistema_id == EC.id_sistema(p.cuerpo_natal) or sistema_id == p.sistema_natal:
		return None
	rng = derivar(p.semilla, "civilizacion", sistema_id)
	if not rng.probabilidad(_aj(mundo, "densidad_civilizaciones", 0.06)):
		return None
	generadas = int(p.banderas.get("civilizaciones_generadas", 0))
	if generadas >= p.config.num_rivales + int(_aj(mundo, "rivales_extra", 2)):
		return None
	faccion = _crear_civilizacion(mundo, sistema_id, rng, descubridor)
	if faccion is not None:
		p.banderas[clave] = faccion.id
		p.banderas["civilizaciones_generadas"] = generadas + 1
	return faccion


def _crear_civilizacion(mundo: Mundo, sistema_id: str, rng: Any, descubridor: E.Faccion | None) -> E.Faccion | None:
	"""Crea una facción de IA con su especie, su biosfera y sus asentamientos, coherentes con su era."""
	p = mundo.partida
	cuerpos = [EC.cuerpo(mundo, c) for c in EC.sistema(mundo, sistema_id).get("cuerpos", [])]
	cuerpos = [c for c in cuerpos if c and c.get("tipo") not in ("gaseoso", "asteroides", "cometa")] or [c for c in cuerpos if c]
	if not cuerpos:
		return None
	especies = mundo.contenido.ordenados("especies", "id")
	if especies:
		especie = rng.elegir(especies)
		medio, tipo, rasgos = str(especie.get("medio", "terrestre")), str(especie.get("tipo", "biologica")), dict(especie.get("rasgos", {}))
	else:
		medio, tipo = rng.elegir(ARQUETIPOS)
		rasgos = {}
	# Mundo natal: el más templado para especies biológicas; cualquiera para sintéticas y exóticas.
	if tipo == "biologica":
		mundo_natal = min(cuerpos, key=lambda c: (abs(float(c.get("temperatura", -200.0)) - 15.0) - 40.0 * float(c.get("agua", 0.0)), c["id"]))
	else:
		mundo_natal = rng.elegir(sorted(cuerpos, key=lambda c: c["id"]))
	biosfera = EC.uni().asegurar_biosfera(mundo, mundo_natal["id"])
	if not biosfera.habitats:
		return None
	tope = min(len(ERAS_CIVILIZACION) - 1, max(0, (mundo.orden_era(descubridor.era) if descubridor else 9) - 1))
	era = ERAS_CIVILIZACION[rng.entero(0, tope)]
	perfiles = sorted(mundo.contenido.de("perfiles_ia"))
	faccion = comun.crear_faccion(mundo, linaje="", era=era, perfil_ia=rng.elegir(perfiles) if perfiles else "")
	habitats = sorted(biosfera.habitats.values(), key=lambda h: (h.medio != medio, -h.capacidad, h.id))
	cantidad = min(len(habitats), 1 + ERAS_CIVILIZACION.index(era) // 2)
	reparto = {h.id: POBLACION_ERA[era] * rng.uniforme(0.5, 1.5) / cantidad for h in habitats[:cantidad]}
	linaje = None
	sembrar = EC.ajeno("biologia", "sembrar_linaje")
	if sembrar is not None and rasgos:
		try:
			linaje = sembrar(mundo, mundo_natal["id"], {r: int(v) for r, v in rasgos.items()}, dict(reparto), False, tipo)
		except ValueError:
			linaje = None
	if linaje is None:
		linaje = E.Linaje(id=p.nuevo_id("lin"), nombre=nombres.generar(p.semilla, "especie", faccion.id), rasgos={r: int(v) for r, v in rasgos.items()}, nacido_turno=p.turno, tipo=tipo)
		biosfera.linajes[linaje.id] = linaje
	faccion.linaje = linaje.id
	faccion.banderas["alienigena"] = True
	faccion.banderas["medio"] = medio
	gobiernos = [g for g in mundo.contenido.ordenados("gobiernos", "id") if mundo.orden_era(g.get("era_minima", "primitiva")) <= mundo.orden_era(era) and not g.get("requiere_tec")]
	if gobiernos:
		faccion.gobierno = rng.elegir(gobiernos)["id"]
	for identificador in sorted(mundo.contenido.de("tecnologias")):
		if mundo.orden_era(mundo.contenido.de("tecnologias")[identificador].get("era", era)) < mundo.orden_era(era):
			faccion.tecnologias[identificador] = E.EstadoTec(E.TEC_ADOPTADA, 0.0, 1.0, "propia")
	for habitat in habitats[:cantidad]:
		poblacion = reparto[habitat.id]
		linaje.poblacion[habitat.id] = poblacion
		asentamiento = comun.fundar_asentamiento(mundo, faccion, habitat.id, mundo_natal["id"], poblacion, "ciudad" if era != "primitiva" else "aldea",
			inventario={"alimento": poblacion * 0.5, "agua": poblacion * 0.5, "madera": poblacion * 0.05, "herramientas": poblacion * 0.02})
		asentamiento.soporte_vital = 1.0
	faccion.tesoro = POBLACION_ERA[era] * 0.01
	faccion.conocido[sistema_id] = 3
	faccion.conocido[mundo_natal["id"]] = 3
	mundo.hecho("civilizacion", "En {sistema} vive una civilización: {faccion}.", faccion.id, sistema_id, E.DETALLE, sistema=EC.sistema(mundo, sistema_id).get("nombre", sistema_id), faccion=faccion.nombre)
	return faccion


def _contactar(mundo: Mundo, a: E.Faccion, b: E.Faccion, lugar: str) -> None:
	"""Primer contacto entre dos facciones (lo formaliza la diplomacia si existe)."""
	if a.id == b.id or comun.relacion(mundo, a.id, b.id).contacto:
		return
	establecer = EC.ajeno("diplomacia", "establecer_contacto")
	if establecer is not None:
		establecer(mundo, a.id, b.id)
	if not comun.relacion(mundo, a.id, b.id).contacto:
		comun.relacion(mundo, a.id, b.id).contacto = True
		comun.relacion(mundo, b.id, a.id).contacto = True
		mundo.contar("contacto", "Primer contacto entre {a} y {b}.", a.id, lugar, E.IMPORTANTE, "diplomacia", "contacto", a=a.nombre, b=b.nombre)


# --- Revelar ----------------------------------------------------------------------------

def revelar(mundo: Mundo, faccion: E.Faccion, identificador: str, a_nivel: int, visita: bool = False) -> None:
	"""Sube el conocimiento de un lugar y desencadena lo que eso descubre.

	``visita`` indica presencia física (nave, sonda, expedición): permite el contacto directo
	con quien viva allí y da conocimiento de las regiones de un cuerpo.
	"""
	if not identificador:
		return
	clase = identificador.split(":")[0]
	a_nivel = max(1, min(3, a_nivel))
	_subir(faccion, identificador, a_nivel)
	p = mundo.partida
	if clase == "sis":
		for cuerpo_id in EC.sistema(mundo, identificador).get("cuerpos", []):
			_subir(faccion, cuerpo_id, max(1, a_nivel - 1))
		if a_nivel >= 2:
			_buscar_hallazgos(mundo, faccion, identificador, a_nivel)
			civilizacion = civilizacion_en(mundo, identificador, faccion)
			if civilizacion is not None and civilizacion.viva:
				if visita or a_nivel >= 3:
					_contactar(mundo, faccion, civilizacion, identificador)
				elif faccion.es_jugador and EC.aviso_espaciado(mundo, f"indicios:{identificador}", 9999):
					mundo.avisar("exploracion", "Las observaciones de {sistema} muestran indicios de actividad artificial.", E.IMPORTANTE, identificador, "descubrimiento", sistema=EC.sistema(mundo, identificador).get("nombre", identificador))
	elif clase == "cue":
		_subir(faccion, EC.id_sistema(identificador), 1)
		if a_nivel >= 2:
			_buscar_hallazgos(mundo, faccion, identificador, a_nivel)
			for asentamiento in sorted(p.asentamientos.values(), key=lambda a: a.id):
				if asentamiento.cuerpo == identificador and asentamiento.faccion != faccion.id and not asentamiento.abandonado and (visita or a_nivel >= 3):
					_contactar(mundo, faccion, p.facciones[asentamiento.faccion], identificador)
		if visita and identificador in p.biosferas:
			for region in p.biosferas[identificador].habitats:
				_subir(faccion, region, 2)
	elif clase == "reg":
		_subir(faccion, EC.id_cuerpo(identificador), 1)
		if a_nivel >= 2:
			_buscar_hallazgos(mundo, faccion, identificador, a_nivel)
			for asentamiento in sorted(p.asentamientos.values(), key=lambda a: a.id):
				if asentamiento.region == identificador and asentamiento.faccion != faccion.id and not asentamiento.abandonado:
					_contactar(mundo, faccion, p.facciones[asentamiento.faccion], identificador)
			habitat = p.biosferas.get(EC.id_cuerpo(identificador), E.Biosfera()).habitats.get(identificador)
			for vecino in (habitat.vecinos if habitat else []):
				_subir(faccion, vecino, 1)


# --- Consultas (niebla de guerra) -----------------------------------------------------------

def _estimar(mundo: Mundo, faccion: E.Faccion, identificador: str, campo: str, real: float, nivel_actual: int) -> dict[str, float]:
	"""Valor estimado con su margen. El error es estable: no cambia de un turno a otro."""
	margen = {1: _aj(mundo, "margen_nivel_1", 0.5), 2: _aj(mundo, "margen_nivel_2", 0.2)}.get(nivel_actual, 0.0)
	if margen <= 0:
		return {"valor": real, "margen": 0.0}
	error = derivar(mundo.partida.semilla, "estimacion", faccion.id, identificador, campo).uniforme(-margen, margen)
	base = abs(real) if abs(real) > 1e-9 else 1.0
	return {"valor": real + base * error, "margen": base * margen}


def conocido(mundo: Mundo, faccion: E.Faccion, identificador: str) -> dict[str, Any]:
	"""Ficha de un lugar tal como la facción lo conoce. Lo que no sabe, no aparece."""
	actual = nivel(faccion, identificador)
	ficha: dict[str, Any] = {"id": identificador, "nivel": actual, "conocido": actual > 0}
	if actual <= 0:
		return ficha
	p = mundo.partida
	clase = identificador.split(":")[0]
	ficha["hallazgos"] = [h.id for h in p.hallazgos.values() if h.lugar == identificador and h.descubridor == faccion.id and not h.resuelto]
	if clase == "cue":
		real = EC.cuerpo(mundo, identificador)
		ficha.update({"nombre": real.get("nombre", identificador), "tipo": real.get("tipo", ""), "sistema": EC.id_sistema(identificador)})
		ficha["orbita_ua"] = _estimar(mundo, faccion, identificador, "orbita_ua", float(real.get("orbita_ua", 0.0)), actual)
		if actual >= 2:
			for campo in CAMPOS_CUERPO[1:]:
				ficha[campo] = _estimar(mundo, faccion, identificador, campo, float(real.get(campo, 0.0)), actual)
			ficha["atmosfera"] = real.get("atmosfera", "")
			recursos = {r: float(v) for r, v in real.get("recursos", {}).items() if actual >= 3 or float(v) >= 0.3}
			ficha["recursos"] = {r: _estimar(mundo, faccion, identificador, f"recurso:{r}", v, actual) for r, v in sorted(recursos.items())}
			valor, factores = EC.uni().habitabilidad(p, mundo.contenido, identificador, EC.linaje_de(mundo, faccion))
			ficha["habitabilidad"] = _estimar(mundo, faccion, identificador, "habitabilidad", float(valor), actual)
			ficha["habitabilidad"]["valor"] = comun.limitar(ficha["habitabilidad"]["valor"])
			if actual >= 3:
				ficha["factores_habitabilidad"] = list(factores)
			ficha["regiones"] = [r for r in p.biosferas.get(identificador, E.Biosfera()).habitats if nivel(faccion, r) > 0]
			ficha["habitado_por"] = sorted({a.faccion for a in p.asentamientos.values() if a.cuerpo == identificador and not a.abandonado and (a.faccion == faccion.id or comun.relacion(mundo, faccion.id, a.faccion).contacto)})
	elif clase == "sis":
		real = EC.sistema(mundo, identificador)
		ficha.update({"nombre": real.get("nombre", identificador), "estrella": dict(real.get("estrella", {})) if actual >= 2 else {"clase": real.get("estrella", {}).get("clase", "")}})
		ficha["cuerpos"] = [c for c in real.get("cuerpos", []) if nivel(faccion, c) > 0]
		ficha["cuerpos_sin_detectar"] = actual < 2
		if actual >= 2:
			ficha["objetos"] = list(real.get("objetos", []))
	elif clase == "reg":
		habitat = p.biosferas.get(EC.id_cuerpo(identificador), E.Biosfera()).habitats.get(identificador)
		if habitat is not None:
			ficha.update({"nombre": habitat.nombre, "tipo": habitat.tipo, "medio": habitat.medio})
			if actual >= 2:
				ficha["temperatura"] = _estimar(mundo, faccion, identificador, "temperatura", habitat.temperatura, actual)
				ficha["capacidad"] = _estimar(mundo, faccion, identificador, "capacidad", habitat.capacidad, actual)
				ficha["yacimientos"] = {r: _estimar(mundo, faccion, identificador, f"yacimiento:{r}", v, actual) for r, v in sorted(habitat.yacimientos.items())}
				ficha["vecinos"] = list(habitat.vecinos)
				ficha["asentamientos"] = [a.id for a in p.asentamientos.values() if a.region == identificador and not a.abandonado]
	elif clase == "gal":
		real = dict(EC.uni().galaxia(p.semilla, int(identificador.split(":")[1])))
		ficha.update({"nombre": real.get("nombre", identificador), "tipo": real.get("tipo", "")})
		if actual >= 2:
			ficha["num_sistemas"] = real.get("num_sistemas", 0)
	return ficha


def _direccion(mundo: Mundo, a: str, b: str) -> str:
	try:
		return str(EC.uni().direccion(mundo.partida, a, b))
	except Exception:
		return ""


def cercanos(mundo: Mundo, faccion: E.Faccion, identificador: str, radio: float = 0.0, maximo: int = 30) -> list[dict[str, Any]]:
	"""Lugares conocidos cerca de uno dado, con distancia y dirección en palabras.

	Desde un cuerpo o una región: los otros cuerpos conocidos del sistema (en UA). Desde un
	sistema: los sistemas conocidos dentro del radio (en años luz).
	"""
	lista: list[dict[str, Any]] = []
	universal = EC.lugar_universal(mundo, identificador)
	if EC.id_cuerpo(universal):
		origen = EC.id_cuerpo(universal)
		for cuerpo_id in EC.sistema(mundo, origen).get("cuerpos", []):
			if cuerpo_id == origen or nivel(faccion, cuerpo_id) <= 0:
				continue
			real = EC.cuerpo(mundo, cuerpo_id)
			lista.append({"id": cuerpo_id, "nombre": real.get("nombre", cuerpo_id), "tipo": real.get("tipo", ""), "nivel": nivel(faccion, cuerpo_id),
				"distancia": EC.distancia(mundo, origen, cuerpo_id), "unidad": EC.unidad("sistema"), "direccion": _direccion(mundo, origen, cuerpo_id)})
	else:
		origen = EC.id_sistema(universal) or universal
		radio = radio or _aj(mundo, "radio_base_al", 15) * 4
		for sistema_id, distancia in EC.uni().sistemas_cercanos(mundo.partida, origen, radio, maximo * 4):
			if nivel(faccion, sistema_id) <= 0:
				continue
			real = EC.sistema(mundo, sistema_id)
			lista.append({"id": sistema_id, "nombre": real.get("nombre", sistema_id), "tipo": real.get("estrella", {}).get("clase", ""), "nivel": nivel(faccion, sistema_id),
				"distancia": float(distancia), "unidad": EC.unidad("galaxia"), "direccion": _direccion(mundo, origen, sistema_id)})
	lista.sort(key=lambda e: (e["distancia"], e["id"]))
	return lista[:maximo]


def ruta(mundo: Mundo, a: str, b: str) -> dict[str, Any]:
	"""Descripción textual del trayecto entre dos lugares: escala, distancia, dirección y tramos."""
	ua, ub = EC.lugar_universal(mundo, a), EC.lugar_universal(mundo, b)
	escala = EC.ambito(ua, ub)
	tramos: list[dict[str, Any]] = []
	if escala == "orbita":
		tramos.append(EC.nota("El destino está en el mismo mundo: basta con alcanzar su órbita."))
	elif escala == "sistema":
		tramos.append(EC.nota("Transferencia entre dos mundos del mismo sistema."))
	elif escala == "galaxia":
		tramos.append(EC.nota("Salida del sistema de origen."))
		tramos.append(EC.nota("Travesía interestelar."))
		tramos.append(EC.nota("Entrada en el sistema de destino."))
	else:
		tramos.append(EC.nota("Salida de la galaxia de origen."))
		tramos.append(EC.nota("Travesía del vacío intergaláctico."))
		tramos.append(EC.nota("Llegada a la galaxia de destino."))
	return {"ambito": escala, "distancia": EC.distancia(mundo, ua, ub), "unidad": EC.unidad(escala), "direccion": _direccion(mundo, ua, ub), "tramos": tramos}


def resumen_region_espacial(mundo: Mundo, faccion: E.Faccion, centro: str, radio: float = 0.0) -> dict[str, Any]:
	"""Resumen en cifras de lo conocido alrededor de un sistema."""
	vecinos = cercanos(mundo, faccion, EC.id_sistema(EC.lugar_universal(mundo, centro)) or centro, radio, 500)
	p = mundo.partida
	resumen = {"detectados": 0, "cartografiados": 0, "estudiados": 0, "civilizaciones": 0, "hallazgos": 0, "mas_cercano": vecinos[0] if vecinos else None}
	for vecino in vecinos:
		resumen[{1: "detectados", 2: "cartografiados", 3: "estudiados"}[vecino["nivel"]]] += 1
		civilizacion = p.facciones.get(str(p.banderas.get(f"civ:{vecino['id']}", "")))
		if civilizacion is not None and comun.relacion(mundo, faccion.id, civilizacion.id).contacto:
			resumen["civilizaciones"] += 1
		resumen["hallazgos"] += sum(1 for h in p.hallazgos.values() if h.descubridor == faccion.id and not h.resuelto and (h.lugar == vecino["id"] or EC.id_sistema(h.lugar) == vecino["id"]))
	return resumen


def hallazgos_de(mundo: Mundo, faccion: E.Faccion, resueltos: bool = False) -> list[dict[str, Any]]:
	"""Hallazgos de una facción. Nunca revela si son reales: solo la certeza estimada."""
	estudios = mundo.partida.banderas.get("estudios", {})
	lista = []
	for hallazgo in mundo.partida.hallazgos.values():
		if hallazgo.descubridor != faccion.id or hallazgo.resuelto != resueltos:
			continue
		anomalia = mundo.contenido.de("anomalias").get(hallazgo.tipo, {})
		lista.append({"id": hallazgo.id, "tipo": hallazgo.tipo, "nombre": anomalia.get("nombre", hallazgo.tipo), "descripcion": anomalia.get("descripcion", ""),
			"lugar": hallazgo.lugar, "certeza": hallazgo.certeza, "estudiado": hallazgo.estudiado, "en_estudio": hallazgo.id in estudios, "riesgo": anomalia.get("riesgo", 0.0), "turno": hallazgo.turno})
	return lista


# --- Órdenes ------------------------------------------------------------------------------

def _orden_explorar_region(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``explorar_region``: asentamiento, region. Envía una expedición a pie o por mar a una región vecina."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	asentamiento = p.asentamientos.get(str(orden.get("asentamiento")))
	region = str(orden.get("region", ""))
	if faccion is None or asentamiento is None or asentamiento.faccion != faccion.id or asentamiento.abandonado:
		return mal("Ese asentamiento no es tuyo.")
	biosfera = p.biosferas.get(asentamiento.cuerpo)
	if biosfera is None or region not in biosfera.habitats:
		return mal("Esa región no está en el mismo mundo que {lugar}.", lugar=asentamiento.nombre)
	if nivel(faccion, region) >= 3:
		return mal("{region} ya está explorada del todo.", region=biosfera.habitats[region].nombre)
	if nivel(faccion, region) <= 0 and not mundo.era_alcanzada(faccion, "contemporanea"):
		return mal("Nadie sabe todavía que esa región existe: explora antes una región vecina a ella.")
	if any(m.tipo == "expedicion_terrestre" and m.faccion == faccion.id and m.destino == region and m.estado == "en_camino" for m in p.misiones.values()):
		return mal("Ya hay una expedición camino de {region}.", region=biosfera.habitats[region].nombre)
	personas = _aj(mundo, "personas_expedicion", 10)
	coste = {"alimento": _aj(mundo, "coste_alimento_expedicion", 20)}
	if asentamiento.cohortes.adultos < personas * 3:
		return mal("{lugar} no tiene gente suficiente para prescindir de {n} personas.", lugar=asentamiento.nombre, n=round(personas))
	if not comun.pagar(asentamiento.inventario, coste):
		return mal("Falta para equipar la expedición: {faltas}.", faltas=EC.texto_faltas(mundo, comun.falta_para(asentamiento.inventario, coste)))
	comun.apuntar_flujo(asentamiento, "alimento", "consumido", coste["alimento"])
	asentamiento.cohortes.adultos -= personas
	habitat = biosfera.habitats[region]
	origen = biosfera.habitats.get(asentamiento.region)
	turnos = int(_aj(mundo, "turnos_expedicion", 2)) + (1 if origen is not None and origen.medio != habitat.medio else 0)
	turnos = max(1, round(turnos / mundo.factor(faccion, "exploracion")))
	mision = E.Mision(id=p.nuevo_id("mis"), tipo="expedicion_terrestre", faccion=faccion.id, origen=asentamiento.id, destino=region, turnos_total=turnos,
		datos={"personas": personas}, ordenada_por=str(orden.get("ordenada_por", "jugador")))
	p.misiones[mision.id] = mision
	return bien("Una expedición de {n} personas sale de {lugar} hacia {region}. Volverá en {turnos} turnos.", n=round(personas), lugar=asentamiento.nombre, region=habitat.nombre, turnos=turnos)


def _orden_observar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``observar``: objetivo (id de sistema o cuerpo; vacío = barrido general). Dirige los telescopios."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	objetivo = str(orden.get("objetivo", ""))
	if not objetivo:
		faccion.banderas.pop("observar", None)
		return bien("Los observatorios vuelven al barrido general del cielo.")
	if objetivo.split(":")[0] not in ("sis", "cue") or nivel(faccion, objetivo) <= 0:
		return mal("Solo se puede apuntar a un sistema o a un cuerpo ya detectado.")
	if poder_observacion(mundo, faccion) <= 0:
		return mal("No tienes observatorios ni instalaciones científicas capaces de observar el cielo.")
	faccion.banderas["observar"] = objetivo
	return bien("Los observatorios se centran en el objetivo elegido.")


def _capacidad_estudio(mundo: Mundo, faccion: E.Faccion, hallazgo: E.Hallazgo) -> tuple[float, str]:
	"""Capacidad de estudio por turno sobre un hallazgo y, si es cero, el motivo."""
	p = mundo.partida
	anomalia = mundo.contenido.de("anomalias").get(hallazgo.tipo, {})
	lugar = hallazgo.lugar
	cuerpo = EC.id_cuerpo(lugar)
	sistema = EC.id_sistema(lugar)
	propios = p.asentamientos_de(faccion.id)
	capacidad = 0.0
	for asentamiento in propios:
		if (cuerpo and asentamiento.cuerpo == cuerpo) or asentamiento.region == lugar:
			capacidad += 2.0 + EC.edificios_categoria(mundo, asentamiento, "ciencia") * 2.0
	for nave in p.naves.values():
		if nave.faccion == faccion.id and EC.lugar_universal(mundo, nave.lugar) in (lugar, cuerpo, sistema):
			diseno = p.disenos.get(nave.diseno)
			capacidad += (diseno.cifras.get("ciencia", 0.0) if diseno else 0.0) * nave.cantidad
	if capacidad <= 0 and anomalia.get("donde") in ("sistema", "galaxia", "universo"):
		# Las señales y los objetos lejanos se pueden estudiar a distancia, más despacio.
		capacidad = poder_observacion(mundo, faccion) * 0.25
	if capacidad <= 0:
		return 0.0, "Para estudiarlo hace falta un asentamiento en ese mundo o una nave con módulos científicos en el lugar."
	return capacidad * mundo.factor(faccion, "investigacion"), ""


def _orden_estudiar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``estudiar_hallazgo``: hallazgo. El estudio avanza cada turno mientras haya medios en el lugar."""
	faccion = comun.dueno(orden, mundo)
	hallazgo = mundo.partida.hallazgos.get(str(orden.get("hallazgo")))
	if faccion is None or hallazgo is None or hallazgo.descubridor != faccion.id or hallazgo.resuelto:
		return mal("Ese hallazgo no está pendiente de estudio.")
	capacidad, motivo = _capacidad_estudio(mundo, faccion, hallazgo)
	if capacidad <= 0:
		return mal(motivo)
	mundo.partida.banderas.setdefault("estudios", {})[hallazgo.id] = faccion.id
	anomalia = mundo.contenido.de("anomalias")[hallazgo.tipo]
	turnos = max(1, round((1.0 - hallazgo.estudiado) * anomalia.get("estudio", 20) / capacidad))
	return bien("Comienza el estudio de {hallazgo}. Con los medios actuales llevará unos {turnos} turnos.", hallazgo=anomalia["nombre"], turnos=turnos)


def _orden_descartar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``descartar_hallazgo``: hallazgo. Deja de ocupar la lista; si era real, se pierde la ocasión."""
	faccion = comun.dueno(orden, mundo)
	hallazgo = mundo.partida.hallazgos.get(str(orden.get("hallazgo")))
	if faccion is None or hallazgo is None or hallazgo.descubridor != faccion.id or hallazgo.resuelto:
		return mal("Ese hallazgo no está pendiente.")
	hallazgo.resuelto = True
	mundo.partida.banderas.get("estudios", {}).pop(hallazgo.id, None)
	return bien("Hallazgo descartado.")


# --- Turno ----------------------------------------------------------------------------------

def poder_observacion(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Capacidad de observar el cielo: observatorios, ciencia y satélites con sensores."""
	total = 0.0
	for asentamiento in mundo.partida.asentamientos_de(faccion.id):
		total += EC.capacidad_edificios(mundo, asentamiento, "capacidad_observacion")
		if mundo.era_alcanzada(faccion, "industrial"):
			total += EC.edificios_categoria(mundo, asentamiento, "ciencia") * 0.5
	total += sum(red.get("sensores", 0.0) for red in faccion.banderas.get("satelites", {}).values()) * 0.5
	return total * mundo.factor(faccion, "exploracion")


def turno(mundo: Mundo) -> None:
	"""Conocimiento básico de lo propio, expediciones terrestres, observación del cielo y estudios."""
	p = mundo.partida
	for faccion_id in sorted(p.facciones):
		faccion = p.facciones[faccion_id]
		if not faccion.viva:
			continue
		_conocer_lo_propio(mundo, faccion)
		_observar(mundo, faccion)
	_expediciones(mundo)
	_estudios(mundo)


def _conocer_lo_propio(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Una facción conoce a fondo donde vive, y sabe que existen las regiones vecinas."""
	p = mundo.partida
	for asentamiento in p.asentamientos_de(faccion.id):
		if nivel(faccion, asentamiento.cuerpo) < 3:
			_subir(faccion, asentamiento.cuerpo, 3)
			_subir(faccion, EC.id_sistema(asentamiento.cuerpo), 1)
		if asentamiento.region.startswith("reg:") and nivel(faccion, asentamiento.region) < 3:
			revelar(mundo, faccion, asentamiento.region, 3, visita=True)


def _observar(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Reparte los puntos de observación del turno: primero el objetivo, luego el sistema propio y después el vecindario."""
	poder = poder_observacion(mundo, faccion)
	if poder <= 0:
		return
	capital = comun.capital_de(mundo, faccion)
	if capital is None:
		return
	puntos = float(faccion.banderas.get("obs_puntos", 0.0)) + poder
	coste = _aj(mundo, "puntos_por_sistema", 30)
	natal = EC.id_sistema(capital.cuerpo)
	objetivo = str(faccion.banderas.get("observar", ""))
	if objetivo and nivel(faccion, objetivo) < 2 and puntos >= coste * 2:
		puntos -= coste * 2
		revelar(mundo, faccion, objetivo, 2)
		if faccion.es_jugador:
			mundo.avisar("exploracion", "Los observatorios han cartografiado el objetivo.", E.NORMAL, objetivo, "descubrimiento")
	if objetivo.startswith("sis:") and nivel(faccion, objetivo) >= 2:
		# Cartografiado el sistema, los telescopios siguen con sus mundos uno a uno: sin eso no se
		# pueden evaluar como destino y habría que apuntar a cada cuerpo a mano.
		for cuerpo_id in EC.sistema(mundo, objetivo).get("cuerpos", []):
			if nivel(faccion, cuerpo_id) >= 2:
				continue
			if puntos < coste * 0.5:
				break
			puntos -= coste * 0.5
			revelar(mundo, faccion, cuerpo_id, 2)
		if any(nivel(faccion, c) < 2 for c in EC.sistema(mundo, objetivo).get("cuerpos", [])):
			objetivo = ""  # sigue pendiente: no se borra la orden
		elif faccion.es_jugador:
			mundo.avisar("exploracion", "Los observatorios han cartografiado todos los mundos de {sistema}.", E.NORMAL, str(faccion.banderas.get("observar", "")), "descubrimiento",
				sistema=EC.sistema(mundo, str(faccion.banderas.get("observar", ""))).get("nombre", ""))
	if objetivo and nivel(faccion, objetivo) >= 2:
		faccion.banderas.pop("observar", None)
	for cuerpo_id in EC.sistema(mundo, natal).get("cuerpos", []):
		if puntos < coste * 0.2:
			break
		if nivel(faccion, cuerpo_id) < 2:
			puntos -= coste * 0.2
			revelar(mundo, faccion, cuerpo_id, 2)
	if nivel(faccion, natal) < 2 and all(nivel(faccion, c) >= 2 for c in EC.sistema(mundo, natal).get("cuerpos", [])):
		revelar(mundo, faccion, natal, 2)
	if mundo.era_alcanzada(faccion, "contemporanea") and puntos >= coste:
		radio = _aj(mundo, "radio_base_al", 15) * (1.0 + min(10.0, poder / 50.0))
		for sistema_id, _distancia in EC.uni().sistemas_cercanos(mundo.partida, natal, radio, 60):
			if puntos < coste:
				break
			if nivel(faccion, sistema_id) <= 0:
				puntos -= coste
				revelar(mundo, faccion, sistema_id, 1)
				if faccion.es_jugador:
					mundo.avisar("exploracion", "Los observatorios detectan un sistema: {sistema}.", E.DETALLE, sistema_id, "descubrimiento", sistema=EC.sistema(mundo, sistema_id).get("nombre", sistema_id))
	if mundo.era_alcanzada(faccion, "galactica") and puntos >= coste * 3:
		# Los grandes observatorios de un imperio galáctico catalogan las galaxias vecinas, de la más cercana a la más lejana.
		universo = EC.uni()
		propia = universo.id_galaxia_de(natal)
		vecinas = sorted((g["id"] for g in universo.galaxias(mundo.partida.semilla) if g["id"] != propia), key=lambda g: (universo.distancia(mundo.partida, propia, g), g))
		for galaxia_id in vecinas[:int(_aj(mundo, "galaxias_observables", 8))]:
			if puntos < coste * 3:
				break
			if nivel(faccion, galaxia_id) <= 0:
				puntos -= coste * 3
				_subir(faccion, galaxia_id, 1)
				if faccion.es_jugador:
					mundo.avisar("exploracion", "Los observatorios catalogan una galaxia vecina: {galaxia}.", E.NORMAL, galaxia_id, "descubrimiento",
						galaxia=universo.galaxia(mundo.partida.semilla, int(galaxia_id.split(":")[1])).get("nombre", galaxia_id))
				break
	faccion.banderas["obs_puntos"] = min(puntos, coste * 5)


def _expediciones(mundo: Mundo) -> None:
	"""Avanza las expediciones terrestres y resuelve su regreso."""
	p = mundo.partida
	for mision in sorted((m for m in p.misiones.values() if m.tipo == "expedicion_terrestre" and m.estado == "en_camino"), key=lambda m: int(m.id[3:])):
		mision.turnos_hechos += 1
		if mision.turnos_hechos < mision.turnos_total:
			continue
		faccion = p.facciones[mision.faccion]
		origen = p.asentamientos.get(mision.origen)
		personas = float(mision.datos.get("personas", 0.0))
		habitat = p.biosferas.get(EC.id_cuerpo(mision.destino), E.Biosfera()).habitats.get(mision.destino)
		nombre = habitat.nombre if habitat else mision.destino
		riesgo = _aj(mundo, "riesgo_expedicion", 0.08) * (1.5 - (habitat.estabilidad if habitat else 0.8))
		if mundo.azar.probabilidad(riesgo):
			mision.estado = "fracasada"
			mision.informe.append("La expedición no ha vuelto.")
			mundo.contar("exploracion", "La expedición a {region} no ha regresado. Se da por perdida.", faccion.id, mision.destino, E.IMPORTANTE, "exploracion", "aviso_importante", region=nombre)
			_subir(faccion, mision.destino, 1)
			continue
		if origen is not None and not origen.abandonado:
			origen.cohortes.adultos += personas
		mision.estado = "completada"
		mision.informe.append("La expedición ha regresado con sus mapas.")
		revelar(mundo, faccion, mision.destino, 3, visita=True)
		mundo.contar("exploracion", "La expedición regresa de {region}: la región queda cartografiada.", faccion.id, mision.destino, E.NORMAL, "exploracion", "descubrimiento", region=nombre)


def _estudios(mundo: Mundo) -> None:
	"""Avanza los estudios de hallazgos y resuelve los que terminan."""
	p = mundo.partida
	estudios = p.banderas.get("estudios", {})
	for hallazgo_id in sorted(estudios, key=lambda i: int(i[3:])):
		hallazgo = p.hallazgos.get(hallazgo_id)
		faccion = p.facciones.get(estudios[hallazgo_id])
		if hallazgo is None or faccion is None or hallazgo.resuelto:
			del estudios[hallazgo_id]
			continue
		capacidad, _motivo = _capacidad_estudio(mundo, faccion, hallazgo)
		if capacidad <= 0:
			continue
		anomalia = mundo.contenido.de("anomalias")[hallazgo.tipo]
		hallazgo.estudiado = min(1.0, hallazgo.estudiado + capacidad / max(1.0, float(anomalia.get("estudio", 20))))
		# La certeza se acerca a la verdad conforme avanza el estudio.
		verdad = 1.0 if hallazgo.real else 0.0
		hallazgo.certeza += (verdad - hallazgo.certeza) * hallazgo.estudiado * 0.5
		if hallazgo.estudiado >= 1.0:
			del estudios[hallazgo_id]
			_resolver(mundo, faccion, hallazgo, anomalia)


def _resolver(mundo: Mundo, faccion: E.Faccion, hallazgo: E.Hallazgo, anomalia: dict[str, Any]) -> None:
	"""Fin de un estudio: falso positivo, o recompensas y riesgos con consecuencias en el resto del juego."""
	p = mundo.partida
	hallazgo.resuelto = True
	nombre = anomalia["nombre"]
	if not hallazgo.real:
		hallazgo.certeza = 0.0
		mundo.contar("exploracion", "El estudio de {hallazgo} concluye: era un falso positivo. No había nada.", faccion.id, hallazgo.lugar, E.NORMAL, "exploracion", "aviso_normal", hallazgo=nombre)
		return
	hallazgo.certeza = 1.0
	mundo.contar("exploracion", "El estudio de {hallazgo} concluye y confirma el hallazgo.", faccion.id, hallazgo.lugar, E.IMPORTANTE, "exploracion", "descubrimiento", hallazgo=nombre)
	capital = comun.capital_de(mundo, faccion)
	cuerpo = EC.id_cuerpo(hallazgo.lugar)
	for clave in sorted(anomalia.get("recompensas", {})):
		valor = anomalia["recompensas"][clave]
		if clave == "conocimiento":
			faccion.conocimiento_basico += float(valor)
		elif clave == "tesoro":
			faccion.tesoro += float(valor)
		elif clave.startswith("recurso:") and capital is not None:
			comun.meter(capital.inventario, clave[8:], float(valor))
			comun.apuntar_flujo(capital, clave[8:], "importado", float(valor))
		elif clave.startswith("yacimiento:"):
			_dar_yacimiento(mundo, hallazgo.lugar, clave[11:], float(valor))
		elif clave.startswith("bandera:"):
			faccion.banderas[clave[8:]] = True
		elif clave == "tecnologia":
			_dar_tecnologia(mundo, faccion)
		elif clave == "mapa":
			centro = EC.id_sistema(hallazgo.lugar) or EC.id_sistema(p.cuerpo_natal)
			for sistema_id, _d in EC.uni().sistemas_cercanos(p, centro, float(valor), 80):
				_subir(faccion, sistema_id, 2)
		elif clave == "mapa_regiones" and cuerpo in p.biosferas:
			pendientes = [r for r in sorted(p.biosferas[cuerpo].habitats) if nivel(faccion, r) < 2]
			for region in pendientes[: int(valor)]:
				_subir(faccion, region, 2)
		elif clave == "contacto":
			_dar_contacto(mundo, faccion, hallazgo.lugar)
		elif clave == "crisis" and mundo.azar.probabilidad(float(valor)):
			p.banderas.setdefault("crisis_latentes", []).append({"origen": hallazgo.tipo, "faccion": faccion.id, "lugar": hallazgo.lugar, "turno": p.turno})
			mundo.contar("exploracion", "El estudio de {hallazgo} ha despertado algo. Conviene prepararse.", faccion.id, hallazgo.lugar, E.CRITICO, "crisis", "aviso_critico", hallazgo=nombre)
	if mundo.azar.probabilidad(float(anomalia.get("riesgo", 0.0))):
		afectadas = [n for n in p.naves.values() if n.faccion == faccion.id and EC.lugar_universal(mundo, n.lugar) in (hallazgo.lugar, cuerpo, EC.id_sistema(hallazgo.lugar))]
		for nave in afectadas:
			nave.estado = max(0.15, nave.estado - mundo.azar.uniforme(0.1, 0.4))
		mundo.contar("exploracion", "Un accidente durante el estudio de {hallazgo} causa daños al equipo.", faccion.id, hallazgo.lugar, E.IMPORTANTE, "exploracion", "aviso_importante", hallazgo=nombre)


def _dar_yacimiento(mundo: Mundo, lugar: str, recurso: str, cantidad: float) -> None:
	"""Un hallazgo revela un yacimiento que ya estaba allí: se añade a la región o al cuerpo."""
	p = mundo.partida
	cuerpo = EC.id_cuerpo(lugar)
	biosfera = p.biosferas.get(cuerpo)
	if biosfera is not None and biosfera.habitats:
		habitat = biosfera.habitats.get(lugar) or biosfera.habitats[sorted(biosfera.habitats)[0]]
		habitat.yacimientos[recurso] = habitat.yacimientos.get(recurso, 0.0) + cantidad
		return
	extra = p.cuerpos_cambiados.setdefault(cuerpo or lugar, {}).setdefault("yacimientos_extra", {})
	extra[recurso] = float(extra.get(recurso, 0.0)) + cantidad


def _dar_tecnologia(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Pistas de una tecnología desconocida de la era propia o de la siguiente."""
	catalogo = mundo.contenido.de("tecnologias")
	limite = mundo.orden_era(faccion.era) + 1
	candidatas = [t for t in sorted(catalogo) if not mundo.tiene_tec(faccion, t, E.TEC_CONOCIDA) and mundo.orden_era(catalogo[t].get("era", faccion.era)) <= limite and not catalogo[t].get("especulativa")]
	if not candidatas:
		faccion.conocimiento_basico += 200.0
		return
	elegida = mundo.azar.elegir(candidatas)
	inversa = EC.ajeno("tecnologia", "ingenieria_inversa")
	if inversa is not None:
		inversa(mundo, faccion, elegida, 0.8)
	else:
		faccion.tecnologias[elegida] = E.EstadoTec(E.TEC_CONOCIDA, 0.0, 0.0, "hallazgo")
	mundo.contar("tecnologia", "El hallazgo aporta conocimientos sobre {tec}.", faccion.id, "", E.IMPORTANTE, "tecnologia", "tecnologia", tec=catalogo[elegida]["nombre"])


def _dar_contacto(mundo: Mundo, faccion: E.Faccion, lugar: str) -> None:
	"""El hallazgo conduce a otra civilización, si hay alguna que aún no se conozca."""
	p = mundo.partida
	otras = [f for f in comun.facciones_vivas(mundo) if f.id != faccion.id and not comun.relacion(mundo, faccion.id, f.id).contacto]
	en_region = [f for f in otras if any(a.region == lugar or a.cuerpo == EC.id_cuerpo(lugar) for a in p.asentamientos_de(f.id))]
	alienigenas = [f for f in otras if f.banderas.get("alienigena")]
	candidatas = en_region or (alienigenas if lugar.split(":")[0] != "reg" else [])
	if candidatas:
		_contactar(mundo, faccion, sorted(candidatas, key=lambda f: f.id)[0], lugar)
	else:
		faccion.conocimiento_basico += 100.0


def sugerencias_ia(mundo: Mundo, faccion: E.Faccion) -> list[tuple[float, dict[str, Any], str]]:
	"""Propuestas para la IA: explorar regiones vecinas y estudiar hallazgos pendientes."""
	p = mundo.partida
	sugerencias: list[tuple[float, dict[str, Any], str]] = []
	en_marcha = {m.destino for m in p.misiones.values() if m.tipo == "expedicion_terrestre" and m.faccion == faccion.id and m.estado == "en_camino"}
	for asentamiento in p.asentamientos_de(faccion.id):
		biosfera = p.biosferas.get(asentamiento.cuerpo)
		if biosfera is None or asentamiento.cohortes.adultos < _aj(mundo, "personas_expedicion", 10) * 3:
			continue
		pendientes = [r for r in sorted(biosfera.habitats) if 0 < nivel(faccion, r) < 3 and r not in en_marcha]
		if pendientes and asentamiento.inventario.get("alimento", 0.0) >= _aj(mundo, "coste_alimento_expedicion", 20) * 3:
			sugerencias.append((0.4, {"tipo": "explorar_region", "faccion": faccion.id, "asentamiento": asentamiento.id, "region": pendientes[0], "ordenada_por": "ia"},
				"Hay regiones vecinas sin explorar."))
			break
	estudios = p.banderas.get("estudios", {})
	for hallazgo in sorted((h for h in p.hallazgos.values() if h.descubridor == faccion.id and not h.resuelto and h.id not in estudios), key=lambda h: -h.certeza):
		if _capacidad_estudio(mundo, faccion, hallazgo)[0] > 0:
			sugerencias.append((0.3 + 0.3 * hallazgo.certeza, {"tipo": "estudiar_hallazgo", "faccion": faccion.id, "hallazgo": hallazgo.id}, "Hay un hallazgo prometedor sin estudiar."))
			break
	return sugerencias


ORDENES = {
	"explorar_region": _orden_explorar_region,
	"observar": _orden_observar,
	"estudiar_hallazgo": _orden_estudiar,
	"descartar_hallazgo": _orden_descartar,
}
