"""Dominios: las escalas galáctica e intergaláctica, por agregación.

A partir de cierto tamaño no se simula ciudad a ciudad. Un **dominio** (``estado.Dominio``)
es una región lejana agregada: un sector de la galaxia o toda una galaxia. Guarda totales
(población, industria, ciencia, energía, existencias) y su relación con el centro.

Regla de agregación (``agregar``), sin duplicar ni perder:

- La población del dominio es la suma exacta de la de los asentamientos absorbidos.
- Sus existencias son la suma exacta de los inventarios.
- Industria, ciencia y energía se cuentan a partir de los edificios (uno por categoría y
  unidad) y de la energía generada.
- Los asentamientos absorbidos **dejan de existir** como entidades: se borran del
  diccionario, sus rutas se cierran y las naves que estaban en ellos pasan al cuerpo.
- El dominio guarda un resumen (nombre, lugar, tipo, parte de la población y edificios de
  cada asentamiento) para poder **desagregar**: los asentamientos se recrean con sus
  edificios y con la población y las existencias actuales repartidas en la misma proporción.
  Es una aproximación declarada: no se recuperan cohortes ni detalles finos.

Lejos del centro las órdenes y las noticias **tardan** (``Dominio.retardo``, en turnos): una
orden entra en ``ordenes_en_camino`` y se aplica al llegar. Con la distancia crecen la
autonomía y la divergencia cultural; si la lealtad se hunde, el dominio se independiza y
nace una facción nueva (``Faccion.origen_faccion`` conserva la genealogía).

Entre galaxias el retardo real sería de millones de años; se usa una escala declarada
(``retardo_por_mal`` turnos por millón de años luz, con tope) salvo que exista comunicación
instantánea, que es especulativa.

La trascendencia ofrece varios caminos (``CAMINOS``), ninguno obligatorio ni «el bueno».
"""

from __future__ import annotations

import math
from typing import Any

from .. import comun, nombres
from .. import espacio_comun as EC
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)

POLITICAS = {
	"equilibrio": {"industria": 1.0, "ciencia": 1.0, "poblacion": 1.0, "lealtad": 0.0},
	"industria": {"industria": 1.6, "ciencia": 0.7, "poblacion": 0.9, "lealtad": -0.002},
	"ciencia": {"industria": 0.7, "ciencia": 1.6, "poblacion": 0.9, "lealtad": 0.0},
	"expansion": {"industria": 0.9, "ciencia": 0.8, "poblacion": 1.6, "lealtad": -0.003},
	"lealtad": {"industria": 0.7, "ciencia": 0.7, "poblacion": 0.9, "lealtad": 0.012},
}
NOMBRE_POLITICA = {"equilibrio": "Equilibrio", "industria": "Industria", "ciencia": "Ciencia", "expansion": "Expansión", "lealtad": "Cohesión"}

# Caminos de ascensión. Las tecnologías y megaestructuras que no existan en el contenido se ignoran.
CAMINOS: dict[str, dict[str, Any]] = {
	"continuidad_biologica": {
		"nombre": "Continuidad biológica", "especulativa": False, "irreversible": False,
		"descripcion": "Seguir siendo seres vivos, perfeccionados: longevidad, salud y adaptación, sin abandonar el cuerpo.",
		"tecs": ["bioingenieria_perpetua"], "coste": {"medicinas": 5000, "nanomateriales": 2000},
		"efectos": {"longevidad": 0.5, "salud": 0.2, "bienestar": 0.1, "estabilidad": 0.05},
	},
	"integracion_ciborg": {
		"nombre": "Integración ciborg", "especulativa": False, "irreversible": False,
		"descripcion": "Fundir cuerpo y máquina poco a poco. Más capacidad y más desigualdad entre quienes se integran y quienes no.",
		"tecs": ["integracion_neuronal", "cuerpos_sinteticos"], "coste": {"computronio": 3000, "nanomateriales": 5000},
		"efectos": {"investigacion": 0.3, "produccion_industria": 0.2, "habitabilidad": 0.2, "desigualdad": 0.1},
	},
	"mentes_digitales": {
		"nombre": "Transformación digital", "especulativa": False, "irreversible": True,
		"descripcion": "Trasladar la civilización a sustrato computacional. Casi no necesita alimento ni mundos habitables; depende por completo de la energía y del computronio.",
		"tecs": ["mentes_digitales", "computacion_extrema"], "megaestructuras": ["cerebro_matrioshka"], "coste": {"computronio": 20000},
		"efectos": {"investigacion": 1.0, "consumo_alimento": -0.9, "habitabilidad": 0.6, "crecimiento": -0.5, "produccion_ciencia": 0.5},
	},
	"civilizacion_maquinas": {
		"nombre": "Civilización de máquinas", "especulativa": False, "irreversible": True,
		"descripcion": "Ceder el relevo a mentes artificiales con fines propios. Enorme capacidad productiva; la cultura de origen pasa a ser herencia, no gobierno.",
		"tecs": ["civilizacion_maquinas_tec"], "coste": {"computronio": 15000, "componentes": 50000},
		"efectos": {"produccion_industria": 0.8, "produccion_extraccion": 0.5, "mantenimiento": -0.2, "consumo_bienes": -0.8, "legitimidad": -0.1},
	},
	"expansion": {
		"nombre": "Expansión", "especulativa": False, "irreversible": False,
		"descripcion": "No transformarse, sino extenderse: más mundos, más galaxias, más tiempo.",
		"tecs": ["propulsion_intergalactica"], "dominios": 2, "coste": {"nanomateriales": 10000},
		"efectos": {"alcance_naves": 0.5, "velocidad_naves": 0.3, "capacidad_administrativa": 1.0, "crecimiento": 0.2},
	},
	"arquitectos_del_cosmos": {
		"nombre": "Arquitectos del cosmos", "especulativa": True, "irreversible": True,
		"descripcion": "Especulativa: manipular el espacio-tiempo y crear universos propios.",
		"tecs": ["manipulacion_espaciotiempo"], "megaestructuras": ["universo_de_bolsillo"], "coste": {"materia_exotica": 50000},
		"efectos": {"investigacion": 2.0, "influencia": 2.0, "produccion_energia": 2.0},
	},
}


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	return mundo.ajuste("dominios", clave, de_serie)


def retardo_hasta(mundo: Mundo, faccion: E.Faccion, lugar: str) -> int:
	"""Turnos que tarda una orden o una noticia entre la capital y un lugar lejano."""
	if "comunicacion_ansible" in mundo.contenido.de("tecnologias") and mundo.tiene_tec(faccion, "comunicacion_ansible"):
		return 1
	capital = comun.capital_de(mundo, faccion)
	origen = capital.cuerpo if capital else mundo.partida.cuerpo_natal
	escala = EC.ambito(origen, lugar)
	maximo = int(_aj(mundo, "retardo_maximo", 40))
	if escala == "universo":
		return max(1, min(maximo, math.ceil(EC.distancia(mundo, origen, lugar) * float(_aj(mundo, "retardo_por_mal", 3.0)))))
	if escala == "galaxia":
		return max(1, min(maximo, math.ceil(EC.distancia(mundo, origen, lugar) / 100.0 * float(_aj(mundo, "retardo_por_100_al", 1.0)))))
	return 1


# --- Agregación ----------------------------------------------------------------------------

def _medidas(mundo: Mundo, asentamiento: E.Asentamiento) -> dict[str, float]:
	"""Industria, ciencia y energía de un asentamiento, en unidades agregadas."""
	industria = EC.edificios_categoria(mundo, asentamiento, "industria") + EC.edificios_categoria(mundo, asentamiento, "extraccion") + EC.edificios_categoria(mundo, asentamiento, "agricultura") * 0.5
	return {"industria": industria, "ciencia": EC.edificios_categoria(mundo, asentamiento, "ciencia"), "energia": asentamiento.energia_generada}


def agregar(mundo: Mundo, faccion: E.Faccion, ids_asentamientos: list[str], nombre: str = "") -> E.Dominio:
	"""Convierte asentamientos lejanos en un dominio agregado, conservando población y existencias.

	Quien llama debe haber comprobado que se puede (``_orden_agregar`` lo hace). La capital
	nunca se agrega.
	"""
	p = mundo.partida
	asentamientos = [p.asentamientos[i] for i in ids_asentamientos]
	galaxia = EC.id_galaxia(asentamientos[0].cuerpo)
	dominio = E.Dominio(id=p.nuevo_id("dom"), faccion=faccion.id, galaxia=galaxia, fundado_turno=p.turno, cultura=faccion.cultura)
	dominio.nombre = nombre or nombres.generar(p.semilla, "sector", dominio.id, faccion.cultura)
	total = sum(a.cohortes.total() for a in asentamientos)
	resumen: list[dict[str, Any]] = []
	sistemas: set[str] = set()
	for asentamiento in asentamientos:
		poblacion = asentamiento.cohortes.total()
		medidas = _medidas(mundo, asentamiento)
		dominio.poblacion += poblacion
		dominio.industria += medidas["industria"]
		dominio.ciencia += medidas["ciencia"]
		dominio.energia += medidas["energia"]
		for recurso, cantidad in asentamiento.inventario.items():
			dominio.existencias[recurso] = dominio.existencias.get(recurso, 0.0) + cantidad
		sistemas.add(EC.id_sistema(asentamiento.cuerpo))
		resumen.append({"nombre": asentamiento.nombre, "region": asentamiento.region, "cuerpo": asentamiento.cuerpo, "tipo": asentamiento.tipo,
			"parte": poblacion / total if total > 0 else 1.0 / len(asentamientos), "soporte_vital": asentamiento.soporte_vital,
			"edificios": {i: h.cantidad for i, h in sorted(asentamiento.edificios.items())}, "fundado_turno": asentamiento.fundado_turno})
		_retirar_asentamiento(mundo, faccion, asentamiento)
	dominio.sistemas = max(1, len(sistemas))
	dominio.resumen = {"asentamientos": resumen, "lugar": asentamientos[0].cuerpo}
	dominio.retardo = retardo_hasta(mundo, faccion, asentamientos[0].cuerpo)
	dominio.autonomia = comun.limitar(sum(a.autonomia for a in asentamientos) / len(asentamientos))
	dominio.lealtad = comun.limitar(1.0 - sum(a.descontento for a in asentamientos) / len(asentamientos))
	p.dominios[dominio.id] = dominio
	mundo.hecho("dominio", "{faccion} reúne {n} asentamientos en el dominio {dominio}.", faccion.id, dominio.id, E.IMPORTANTE, faccion=faccion.nombre, n=len(asentamientos), dominio=dominio.nombre)
	return dominio


def _retirar_asentamiento(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> None:
	"""Borra un asentamiento absorbido y limpia todo lo que lo nombraba."""
	p = mundo.partida
	for ruta_id in [r.id for r in p.rutas.values() if asentamiento.id in (r.origen, r.destino)]:
		del p.rutas[ruta_id]
	for nave in p.naves.values():
		if nave.lugar == asentamiento.id:
			nave.lugar = asentamiento.cuerpo
	for ejercito in p.ejercitos.values():
		if ejercito.lugar == asentamiento.id:
			ejercito.lugar = asentamiento.cuerpo
	capital = comun.capital_de(mundo, faccion)
	for proyecto in p.megaproyectos.values():
		if proyecto.origen_recursos == asentamiento.id:
			proyecto.origen_recursos = capital.id if capital else ""
	p.astilleros.pop(asentamiento.id, None)
	del p.asentamientos[asentamiento.id]


def desagregar(mundo: Mundo, dominio: E.Dominio) -> list[E.Asentamiento]:
	"""Vuelve a convertir un dominio en asentamientos, repartiendo lo que tiene ahora en la proporción original."""
	p = mundo.partida
	faccion = p.facciones[dominio.faccion]
	creados: list[E.Asentamiento] = []
	fichas = dominio.resumen.get("asentamientos") or [{"nombre": dominio.nombre, "region": dominio.resumen.get("lugar", ""), "cuerpo": dominio.resumen.get("lugar", ""), "tipo": "colonia", "parte": 1.0, "edificios": {}, "soporte_vital": 1.0}]
	suma_partes = sum(f["parte"] for f in fichas) or 1.0
	for ficha in fichas:
		parte = ficha["parte"] / suma_partes
		asentamiento = comun.fundar_asentamiento(mundo, faccion, ficha["region"], ficha["cuerpo"], dominio.poblacion * parte, ficha["tipo"], ficha["nombre"],
			{r: c * parte for r, c in dominio.existencias.items() if c * parte > 0})
		asentamiento.soporte_vital = float(ficha.get("soporte_vital", 1.0))
		asentamiento.autonomia = dominio.autonomia
		asentamiento.descontento = comun.limitar(1.0 - dominio.lealtad)
		asentamiento.fundado_turno = int(ficha.get("fundado_turno", p.turno))
		for edificio, cantidad in ficha.get("edificios", {}).items():
			if edificio in mundo.contenido.de("edificios"):
				asentamiento.edificios[edificio] = E.Edificado(cantidad=int(cantidad), condicion=0.8)
		creados.append(asentamiento)
	del p.dominios[dominio.id]
	mundo.hecho("dominio", "El dominio {dominio} vuelve a administrarse asentamiento por asentamiento.", faccion.id, "", E.NORMAL, dominio=dominio.nombre)
	return creados


def fundar_desde_mision(mundo: Mundo, mision: E.Mision) -> E.Dominio | None:
	"""Una expedición intergaláctica llega y funda un dominio en la otra galaxia. Lo llama ``misiones``."""
	p = mundo.partida
	faccion = p.facciones[mision.faccion]
	galaxia = EC.id_galaxia(EC.lugar_universal(mundo, mision.destino))
	personas = float(mision.datos.get("personas", 0.0))
	if personas < 1.0:
		mision.informe.append("La expedición llega sin colonos y no puede fundar nada.")
		faccion.conocido[galaxia] = max(faccion.conocido.get(galaxia, 0), 2)
		return None
	dominio = E.Dominio(id=p.nuevo_id("dom"), faccion=faccion.id, galaxia=galaxia, poblacion=personas, fundado_turno=p.turno, cultura=faccion.cultura)
	dominio.nombre = str(mision.datos.get("nombre") or nombres.generar(p.semilla, "galaxia", dominio.id, faccion.cultura))
	dominio.existencias = dict(mision.datos.get("carga") or {})
	dominio.industria = max(1.0, personas / 20000.0)
	dominio.ciencia = max(0.5, personas / 50000.0)
	dominio.retardo = retardo_hasta(mundo, faccion, galaxia)
	dominio.autonomia = 0.6
	dominio.resumen = {"asentamientos": [], "lugar": galaxia}
	# Las naves se desmontan para levantar la primera infraestructura del dominio.
	for nave_id in mision.naves:
		nave = p.naves.pop(nave_id, None)
		diseno = p.disenos.get(nave.diseno) if nave else None
		for recurso, cantidad in (diseno.coste if diseno else {}).items():
			dominio.existencias[recurso] = dominio.existencias.get(recurso, 0.0) + cantidad * 0.3 * nave.cantidad
	mision.datos["naves_consumidas"] = True
	mision.datos["personas"] = 0.0
	mision.datos["carga"] = {}
	p.dominios[dominio.id] = dominio
	faccion.conocido[galaxia] = 3
	faccion.banderas["viaje_intergalactico"] = True
	mundo.contar("dominio", "{faccion} llega a otra galaxia y funda el dominio {dominio}. Las noticias tardarán {retardo} turnos en ir y venir.", faccion.id, dominio.id, E.CRITICO, "exploracion", "fundacion",
		faccion=faccion.nombre, dominio=dominio.nombre, retardo=dominio.retardo)
	return dominio


# --- Consultas ------------------------------------------------------------------------------

def dominios_de(mundo: Mundo, faccion: str) -> list[dict[str, Any]]:
	"""Dominios de una facción con sus cifras principales."""
	return [estado_dominio(mundo, d.id) for d in mundo.partida.dominios.values() if d.faccion == faccion and not d.independiente]


def estado_dominio(mundo: Mundo, dominio_id: str) -> dict[str, Any]:
	"""Ficha de un dominio. Lo que se ve es lo último que se supo: llega con ``retardo`` turnos."""
	d = mundo.partida.dominios[dominio_id]
	riesgo = "alto" if d.lealtad < 0.35 else ("medio" if d.lealtad < 0.6 else "bajo")
	return {"id": d.id, "nombre": d.nombre, "galaxia": d.galaxia, "poblacion": d.poblacion, "industria": d.industria, "ciencia": d.ciencia, "energia": d.energia,
		"autonomia": d.autonomia, "divergencia": d.divergencia, "lealtad": d.lealtad, "retardo": d.retardo, "politica": d.politica,
		"nombre_politica": NOMBRE_POLITICA.get(d.politica, d.politica), "sistemas": d.sistemas, "existencias": dict(d.existencias),
		"ordenes_en_camino": list(d.ordenes_en_camino), "riesgo_independencia": riesgo, "asentamientos_agregados": len(d.resumen.get("asentamientos", []))}


def caminos_ascension(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Caminos de trascendencia con lo que falta para cada uno."""
	lista = []
	capital = comun.capital_de(mundo, faccion)
	for identificador in sorted(CAMINOS):
		camino = CAMINOS[identificador]
		faltas = _faltas_camino(mundo, faccion, identificador, capital)
		lista.append({"id": identificador, "nombre": camino["nombre"], "descripcion": camino["descripcion"], "especulativa": camino["especulativa"],
			"irreversible": camino["irreversible"], "coste": camino["coste"], "efectos": camino["efectos"], "disponible": not faltas, "faltas": faltas,
			"elegido": faccion.ascension == identificador})
	return lista


def _faltas_camino(mundo: Mundo, faccion: E.Faccion, identificador: str, capital: E.Asentamiento | None) -> list[dict[str, Any]]:
	camino = CAMINOS[identificador]
	faltas: list[dict[str, Any]] = []
	if not mundo.era_alcanzada(faccion, "trascendencia"):
		faltas.append(EC.nota("Hay que alcanzar la era de trascendencia."))
	existentes = [t for t in camino.get("tecs", []) if t in mundo.contenido.de("tecnologias")]
	tecs = EC.tecs_que_faltan(mundo, faccion, existentes, E.TEC_ADOPTADA)
	if tecs:
		faltas.append(EC.nota("La sociedad debe haber adoptado: {tecs}.", tecs=", ".join(tecs)))
	for mega in camino.get("megaestructuras", []):
		if mega in mundo.contenido.de("megaestructuras") and not any(m.tipo == mega and m.terminado and m.faccion == faccion.id for m in mundo.partida.megaproyectos.values()):
			faltas.append(EC.nota("Hace falta terminar la megaestructura {nombre}.", nombre=mundo.contenido.de("megaestructuras")[mega]["nombre"]))
	propios = sum(1 for d in mundo.partida.dominios.values() if d.faccion == faccion.id and not d.independiente)
	if propios < int(camino.get("dominios", 0)):
		faltas.append(EC.nota("Hacen falta {n} dominios y tienes {tienes}.", n=camino["dominios"], tienes=propios))
	if camino["especulativa"] and mundo.partida.config.modo_fisica != "ficcion":
		faltas.append(EC.nota("Es un camino especulativo: solo existe en el modo de física de ciencia ficción."))
	if capital is None:
		faltas.append(EC.nota("Hace falta una capital."))
	else:
		pendiente = comun.falta_para(capital.inventario, camino["coste"])
		if pendiente:
			faltas.append(EC.nota("Faltan recursos en {lugar}: {faltas}.", lugar=capital.nombre, faltas=EC.texto_faltas(mundo, pendiente)))
	return faltas


def efectos_de(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Modificadores del camino de ascensión elegido. Lo suma el sistema de modificadores."""
	camino = CAMINOS.get(faccion.ascension)
	return dict(camino["efectos"]) if camino else {}


# --- Órdenes -------------------------------------------------------------------------------

def _orden_agregar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``agregar_dominio`` / ``crear_sector``: asentamientos (lista de ids), nombre."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	ids = [str(i) for i in (orden.get("asentamientos") or [])]
	if not ids or len(set(ids)) != len(ids):
		return mal("Indica los asentamientos que formarán el dominio, sin repetir ninguno.")
	era = str(_aj(mundo, "era_minima_agregar", "interestelar"))
	if not mundo.era_alcanzada(faccion, era):
		return mal("Los dominios agregados aparecen con la era {era}.", era=mundo.contenido.de("eras").get(era, {}).get("nombre", era))
	capital = comun.capital_de(mundo, faccion)
	galaxias: set[str] = set()
	for identificador in ids:
		asentamiento = p.asentamientos.get(identificador)
		if asentamiento is None or asentamiento.faccion != faccion.id or asentamiento.abandonado:
			return mal("Uno de los asentamientos no es tuyo.")
		if capital is not None and asentamiento.id == capital.id:
			return mal("La capital no puede formar parte de un dominio agregado.")
		if capital is not None and EC.id_sistema(asentamiento.cuerpo) == EC.id_sistema(capital.cuerpo):
			return mal("{lugar} está en el sistema de la capital: solo se agregan asentamientos de otros sistemas.", lugar=asentamiento.nombre)
		galaxias.add(EC.id_galaxia(asentamiento.cuerpo))
	if len(galaxias) > 1:
		return mal("Un dominio no puede mezclar asentamientos de galaxias distintas.")
	dominio = agregar(mundo, faccion, ids, str(orden.get("nombre", "")))
	resultado = bien("Creado el dominio {dominio}: {poblacion} habitantes en {sistemas} sistemas. Las órdenes tardan {retardo} turnos en llegar.", dominio=dominio.nombre, poblacion=round(dominio.poblacion), sistemas=dominio.sistemas, retardo=dominio.retardo)
	resultado.datos = {"dominio": dominio.id}
	return resultado


def _dominio_propio(mundo: Mundo, orden: dict[str, Any]) -> tuple[E.Faccion | None, E.Dominio | None]:
	faccion = comun.dueno(orden, mundo)
	dominio = mundo.partida.dominios.get(str(orden.get("dominio")))
	if faccion is None or dominio is None or dominio.faccion != faccion.id or dominio.independiente:
		return faccion, None
	return faccion, dominio


def _orden_desagregar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``desagregar_dominio``: dominio. Solo para sectores de la galaxia propia con asentamientos resumidos."""
	_faccion, dominio = _dominio_propio(mundo, orden)
	if dominio is None:
		return mal("Ese dominio no es tuyo.")
	if not dominio.resumen.get("asentamientos"):
		return mal("{dominio} nació ya agregado y no guarda el detalle de sus asentamientos.", dominio=dominio.nombre)
	creados = desagregar(mundo, dominio)
	return bien("El dominio vuelve a ser {n} asentamientos administrados uno a uno.", n=len(creados))


def _orden_ordenar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``ordenar_dominio``: dominio, politica (equilibrio, industria, ciencia, expansion, lealtad). Llega con retardo."""
	_faccion, dominio = _dominio_propio(mundo, orden)
	politica = str(orden.get("politica", ""))
	if dominio is None:
		return mal("Ese dominio no es tuyo.")
	if politica not in POLITICAS:
		return mal("Esa política no existe.")
	llega = mundo.partida.turno + dominio.retardo
	dominio.ordenes_en_camino.append({"llega": llega, "politica": politica})
	return bien("Orden enviada a {dominio}: {politica}. Llegará dentro de {retardo} turnos.", dominio=dominio.nombre, politica=NOMBRE_POLITICA[politica], retardo=dominio.retardo)


def _orden_expedicion(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``enviar_expedicion_intergalactica``: naves, origen, galaxia (``gal:N``), colonos, carga, nombre."""
	from . import misiones
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	galaxia = str(orden.get("galaxia", ""))
	if not galaxia.startswith("gal:"):
		return mal("El destino tiene que ser una galaxia.")
	if faccion.conocido.get(galaxia, 0) <= 0:
		return mal("No se ha detectado todavía esa galaxia.")
	datos = {"colonos": float(orden.get("colonos", 0.0)), "carga": dict(orden.get("carga") or {}), "nombre": str(orden.get("nombre", ""))}
	mision, plan = misiones.lanzar(mundo, faccion, "expedicion_intergalactica", list(orden.get("naves") or []), str(orden.get("origen", "")), galaxia, datos, str(orden.get("ordenada_por", "jugador")))
	if mision is None:
		primero = plan["motivos"][0]
		resultado = mal(primero["texto"], **primero["huecos"])
		resultado.datos = plan
		return resultado
	mundo.contar("dominio", "{faccion} envía una expedición a otra galaxia. Tardará {turnos} turnos.", faccion.id, mision.origen, E.IMPORTANTE, "exploracion", "lanzamiento", faccion=faccion.nombre, turnos=plan["turnos"])
	resultado = bien("La expedición intergaláctica ha partido. Llegará en {turnos} turnos.", turnos=plan["turnos"])
	resultado.datos = {"mision": mision.id, **plan}
	return resultado


def _orden_independencia(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``conceder_independencia``: dominio. Se separa en paz y nace una facción amiga."""
	faccion, dominio = _dominio_propio(mundo, orden)
	if dominio is None or faccion is None:
		return mal("Ese dominio no es tuyo.")
	nueva = independizar(mundo, dominio, pacifica=True)
	return bien("{dominio} se independiza en paz y nace {faccion}.", dominio=dominio.nombre, faccion=nueva.nombre)


def _orden_ascension(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``elegir_ascension``: camino. Los caminos irreversibles no se pueden deshacer."""
	faccion = comun.dueno(orden, mundo)
	identificador = str(orden.get("camino", ""))
	if faccion is None or identificador not in CAMINOS:
		return mal("Ese camino no existe.")
	if faccion.ascension == identificador:
		return mal("Ese ya es el camino de tu civilización.")
	if faccion.ascension and CAMINOS[faccion.ascension]["irreversible"]:
		return mal("El camino elegido, {camino}, es irreversible.", camino=CAMINOS[faccion.ascension]["nombre"])
	capital = comun.capital_de(mundo, faccion)
	faltas = _faltas_camino(mundo, faccion, identificador, capital)
	if faltas:
		resultado = mal(faltas[0]["texto"], **faltas[0]["huecos"])
		resultado.datos = {"faltas": faltas}
		return resultado
	camino = CAMINOS[identificador]
	comun.pagar(capital.inventario, camino["coste"])
	for recurso, cantidad in camino["coste"].items():
		comun.apuntar_flujo(capital, recurso, "consumido", cantidad)
	faccion.ascension = identificador
	faccion.banderas["ascension"] = identificador
	mundo.contar("ascension", "{faccion} elige su destino: {camino}.", faccion.id, capital.id, E.CRITICO, "era", "era_nueva", faccion=faccion.nombre, camino=camino["nombre"])
	return bien("Tu civilización emprende el camino de {camino}.", camino=camino["nombre"])


# --- Turno ----------------------------------------------------------------------------------

def independizar(mundo: Mundo, dominio: E.Dominio, pacifica: bool) -> E.Faccion:
	"""El dominio pasa a ser de una facción nueva, heredera de la anterior."""
	p = mundo.partida
	antigua = p.facciones[dominio.faccion]
	nueva = comun.crear_faccion(mundo, linaje=antigua.linaje, era=antigua.era, perfil_ia=antigua.perfil_ia, origen=antigua.id)
	nueva.gobierno = antigua.gobierno
	nueva.leyes = list(antigua.leyes)
	nueva.tecnologias = {t: E.EstadoTec(s.estado, s.progreso, s.adopcion, "difusion") for t, s in antigua.tecnologias.items()}
	nueva.conocido = dict(antigua.conocido)
	nueva.banderas["dominio_origen"] = dominio.id
	dominio.faccion = nueva.id
	dominio.ordenes_en_camino = []
	dominio.lealtad = 0.8
	dominio.turnos_desleal = 0
	dominio.autonomia = 1.0
	for a, b in ((antigua.id, nueva.id), (nueva.id, antigua.id)):
		relacion = comun.relacion(mundo, a, b)
		relacion.contacto = True
		relacion.traduccion = max(0.0, 1.0 - dominio.divergencia)
		relacion.opinion = 0.5 if pacifica else -0.4
		relacion.confianza = 0.4 if pacifica else -0.2
	comun.recordar(mundo, nueva.id, antigua.id, "independencia_concedida" if pacifica else "independencia_arrancada", 0.5 if pacifica else -0.5)
	if pacifica:
		antigua.reputacion += 0.1
		mundo.contar("secesion", "{antigua} concede la independencia a {dominio}: nace {nueva}.", antigua.id, dominio.id, E.IMPORTANTE, "politica", "tratado", antigua=antigua.nombre, dominio=dominio.nombre, nueva=nueva.nombre)
	else:
		antigua.legitimidad = comun.limitar(antigua.legitimidad - 0.05)
		mundo.contar("secesion", "{dominio} rompe con {antigua} tras generaciones de divergencia: nace {nueva}.", antigua.id, dominio.id, E.CRITICO, "politica", "aviso_critico", antigua=antigua.nombre, dominio=dominio.nombre, nueva=nueva.nombre)
	return nueva


def turno(mundo: Mundo) -> None:
	"""Avanza cada dominio: órdenes que llegan, crecimiento agregado, tributo, divergencia y lealtad."""
	p = mundo.partida
	for dominio_id in sorted(p.dominios, key=lambda i: int(i[3:])):
		dominio = p.dominios[dominio_id]
		faccion = p.facciones.get(dominio.faccion)
		if faccion is None or dominio.independiente:
			continue
		for orden in [o for o in dominio.ordenes_en_camino if o["llega"] <= p.turno]:
			dominio.politica = orden["politica"]
			dominio.ordenes_en_camino.remove(orden)
			if faccion.es_jugador:
				mundo.avisar("dominio", "Tu orden ha llegado a {dominio}: aplica la política de {politica}.", E.NORMAL, dominio.id, "aviso_normal", dominio=dominio.nombre, politica=NOMBRE_POLITICA[dominio.politica])
		politica = POLITICAS.get(dominio.politica, POLITICAS["equilibrio"])
		capacidad = dominio.sistemas * float(_aj(mundo, "capacidad_por_sistema", 5000000))
		tasa = float(_aj(mundo, "crecimiento", 0.02)) * politica["poblacion"] * mundo.factor(faccion, "crecimiento")
		dominio.poblacion = max(0.0, dominio.poblacion + dominio.poblacion * tasa * (1.0 - dominio.poblacion / max(1.0, capacidad)))
		if politica["poblacion"] > 1.2 and dominio.poblacion > capacidad * 0.6:
			dominio.sistemas += 1
		objetivo_industria = dominio.poblacion / 20000.0 * politica["industria"]
		objetivo_ciencia = dominio.poblacion / 50000.0 * politica["ciencia"]
		dominio.industria += (objetivo_industria - dominio.industria) * 0.05
		dominio.ciencia += (objetivo_ciencia - dominio.ciencia) * 0.05
		dominio.energia = dominio.industria * 10.0
		# Lo que llega al centro: tributo y conocimiento, mermados por la autonomía y la divergencia.
		vinculo = dominio.lealtad * (1.0 - dominio.autonomia * 0.7)
		if dominio.faccion in p.facciones and p.asentamientos_de(faccion.id):
			tributo = dominio.industria * 1000.0 * float(_aj(mundo, "tributo", 0.002)) * vinculo
			faccion.tesoro += tributo
			faccion.ingresos_ultimo["dominios"] = faccion.ingresos_ultimo.get("dominios", 0.0) + tributo
			faccion.conocimiento_basico += dominio.ciencia * float(_aj(mundo, "ciencia_compartida", 0.05)) * (1.0 - dominio.divergencia) * vinculo
			dominio.divergencia = comun.limitar(dominio.divergencia + float(_aj(mundo, "deriva_divergencia", 0.004)) * math.sqrt(dominio.retardo))
			dominio.autonomia = comun.limitar(dominio.autonomia + float(_aj(mundo, "deriva_autonomia", 0.003)) * math.sqrt(dominio.retardo))
			deriva = politica["lealtad"] - dominio.divergencia * 0.006 - max(0.0, 0.5 - faccion.legitimidad) * 0.01 + mundo.mod(faccion, "estabilidad") * 0.005
			dominio.lealtad = comun.limitar(dominio.lealtad + deriva)
			_vigilar_lealtad(mundo, faccion, dominio)
		else:
			# Facción nacida de un dominio y sin más territorio: se gobierna a sí misma.
			dominio.lealtad = 1.0


def _vigilar_lealtad(mundo: Mundo, faccion: E.Faccion, dominio: E.Dominio) -> None:
	"""Avisa con tiempo de una independencia y la ejecuta si la lealtad no se recupera."""
	umbral = float(_aj(mundo, "lealtad_umbral", 0.25))
	plazo = int(_aj(mundo, "turnos_para_independencia", 6))
	if dominio.lealtad >= umbral:
		if dominio.lealtad < umbral + 0.15 and faccion.es_jugador and EC.aviso_espaciado(mundo, f"lealtad:{dominio.id}", 10):
			mundo.avisar("dominio", "La lealtad de {dominio} cae: está al {lealtad} por ciento. Una política de cohesión o más autonomía concedida pueden frenarlo.", E.IMPORTANTE, dominio.id, "aviso_importante", dominio=dominio.nombre, lealtad=round(dominio.lealtad * 100))
		dominio.turnos_desleal = 0
		return
	dominio.turnos_desleal += 1
	if dominio.turnos_desleal == 1:
		mundo.contar("dominio", "{dominio} habla abiertamente de independencia. Quedan unos {turnos} turnos para evitarla.", faccion.id, dominio.id, E.CRITICO, "politica", "aviso_critico", dominio=dominio.nombre, turnos=plazo)
	if dominio.turnos_desleal >= plazo:
		independizar(mundo, dominio, pacifica=False)


def sugerencias_ia(mundo: Mundo, faccion: E.Faccion) -> list[tuple[float, dict[str, Any], str]]:
	"""Propuestas para la IA: cohesionar dominios inquietos y elegir un camino de ascensión cuando pueda."""
	sugerencias: list[tuple[float, dict[str, Any], str]] = []
	for dominio in sorted(mundo.partida.dominios.values(), key=lambda d: d.id):
		if dominio.faccion != faccion.id or dominio.independiente or dominio.ordenes_en_camino:
			continue
		if dominio.lealtad < 0.45 and dominio.politica != "lealtad":
			sugerencias.append((0.6, {"tipo": "ordenar_dominio", "faccion": faccion.id, "dominio": dominio.id, "politica": "lealtad"}, "Un dominio se aleja y hay que recuperar su lealtad."))
		elif dominio.lealtad > 0.75 and dominio.politica == "lealtad":
			sugerencias.append((0.3, {"tipo": "ordenar_dominio", "faccion": faccion.id, "dominio": dominio.id, "politica": "equilibrio"}, "El dominio vuelve a ser leal."))
	if not faccion.ascension:
		for camino in caminos_ascension(mundo, faccion):
			if camino["disponible"] and not camino["irreversible"]:
				sugerencias.append((0.4, {"tipo": "elegir_ascension", "faccion": faccion.id, "camino": camino["id"]}, "La civilización está lista para decidir su destino."))
				break
	return sugerencias


ORDENES = {
	"agregar_dominio": _orden_agregar,
	"crear_sector": _orden_agregar,
	"desagregar_dominio": _orden_desagregar,
	"ordenar_dominio": _orden_ordenar,
	"enviar_expedicion_intergalactica": _orden_expedicion,
	"conceder_independencia": _orden_independencia,
	"elegir_ascension": _orden_ascension,
}
