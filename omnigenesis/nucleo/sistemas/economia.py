"""Economía: trabajo, producción por recetas, precios, hacienda y sectores.

**Entidades**: inventarios y edificios de cada ``Asentamiento``, yacimientos de su ``Habitat``,
y la hacienda de cada ``Faccion`` (tesoro, deuda, inflación, impuestos, gasto por partidas).

**Unidades**: unidades de recurso por turno; el dinero es ``Faccion.tesoro``.

**Invariantes**:

- Nada se crea de la nada. Un recurso solo aparece por una receta (con sus entradas), por un
  yacimiento que se agota, o por una tarea de subsistencia que explota el hábitat.
- Todo movimiento queda apuntado en ``Asentamiento.flujos`` (producido, consumido, importado,
  exportado, perdido), y ``balance_global`` permite comprobar que las existencias cuadran.
- Las existencias nunca son negativas.

**Flujos y existencias**: ``flujos`` es lo ocurrido en el turno; ``inventario`` es lo que hay.
La energía no se almacena: se genera y se reparte en el turno. Los servicios y el conocimiento
sobrantes caducan al turno siguiente.

Claves de efecto propias de los edificios que lee este módulo: ``ingresos`` (dinero por turno),
``almacenamiento`` (unidades por recurso), y las de sector ``sector_privado`` y
``sector_cooperativo`` en los modificadores de la facción.

Las causas de un bajo rendimiento se guardan como códigos (``trabajadores``, ``energia``,
``entradas:<recurso>``, ``yacimiento:<recurso>``, ``condicion``, ``apagado``) y se convierten en
frases con ``explicar_causa``.
"""

from __future__ import annotations

from typing import Any

from .. import comun
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import poblacion as POB

FASES = ("social",)

PARTIDAS = ("educacion", "salud", "ciencia", "militar", "infraestructura", "administracion")
# Prioridad de serie de cada categoría al repartir el trabajo (más alto, antes se cubre).
PRIORIDAD_CATEGORIA = {
	"soporte": 10, "agricultura": 9, "energia": 7, "extraccion": 6, "industria": 5, "espacial": 4, "servicios": 4,
	"ciencia": 4, "transporte": 3, "comercio": 3, "gobierno": 3, "militar": 3, "vivienda": 0,
}
# La recogida urgente va justo detrás de los cultivos: rinde menos que ellos por trabajador.
PRIORIDAD_SUBSISTENCIA = 8
PRIORIDAD_AGUA = 11
PRIORIDAD_OBRAS = 5
PRIORIDAD_RESERVA = 2
# Orden en que producen las categorías dentro de un turno: primero lo que alimenta a lo demás.
ORDEN_CATEGORIAS = ("energia", "soporte", "extraccion", "agricultura", "industria", "servicios", "ciencia", "comercio", "transporte", "gobierno", "militar", "espacial", "vivienda")
# Tareas sin edificio: lo que una banda saca del entorno con sus manos.
SUBSISTENCIA: list[dict[str, Any]] = [
	{"id": "recoleccion", "nombre": "Recolección, caza y pesca", "recurso": "alimento", "por_trabajador": 1.6, "esencial": True},
	{"id": "acarreo_agua", "nombre": "Acarreo de agua", "recurso": "agua", "por_trabajador": 4.0, "esencial": True},
	{"id": "lena", "nombre": "Recogida de leña", "recurso": "madera", "por_trabajador": 1.0, "esencial": False},
	{"id": "cantos", "nombre": "Recogida de piedra", "recurso": "piedra", "por_trabajador": 0.8, "esencial": False},
	{"id": "fibras", "nombre": "Recogida de fibras y pieles", "recurso": "fibras", "por_trabajador": 0.8, "esencial": False},
	{"id": "barro", "nombre": "Recogida de arcilla", "recurso": "arcilla", "por_trabajador": 0.8, "esencial": False},
]
# Cada punto de riqueza de un yacimiento rinde muchas unidades de recurso (ver ``escala_yacimiento``).
# Lo renovable lo regenera la ecología; lo demás se acaba.
RENOVABLES = ("alimento", "agua", "madera", "fibras")
ERAS_RECOGIDA = ("primitiva", "antigua")
# Materiales que siempre se pueden rebuscar en pequeña cantidad, haya o no yacimiento (fuente explícita y acotada).
REBUSCA = ("madera", "piedra", "fibras", "arcilla")
# Entradas que ayudan pero no son la materia prima: si faltan, el edificio rinde la mitad en vez de pararse.
AUXILIARES = ("herramientas",)


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	"""Ajuste del grupo «economia»."""
	return mundo.ajuste("economia", clave, de_serie)


def valor_base(mundo: Mundo, recurso: str) -> float:
	"""Valor de referencia de un recurso."""
	return float(mundo.contenido.de("recursos").get(recurso, {}).get("valor_base", 1.0))


def nombre_recurso(mundo: Mundo, recurso: str) -> str:
	"""Nombre de un recurso (en español, la interfaz lo traduce)."""
	return str(mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso))


def valor_de(mundo: Mundo, cantidades: dict[str, float]) -> float:
	"""Valor de referencia de un lote de recursos."""
	return sum(valor_base(mundo, recurso) * cantidad for recurso, cantidad in cantidades.items())


def nivel_gasto(mundo: Mundo, faccion: E.Faccion | None, partida: str) -> float:
	"""Nivel (0..1,5) de una partida de gasto público: 1 equivale a dedicarle un 4 % de la producción."""
	if faccion is None:
		return 0.0
	pib = float(faccion.banderas.get("pib", 0.0))
	if pib <= 0.0:
		return 0.0
	referencia = pib * float(_aj(mundo, "gasto_referencia", 0.04))
	return comun.limitar(faccion.gastos_ultimo.get(f"gasto_{partida}", 0.0) / referencia, 0.0, 1.5)


# --- Trabajo --------------------------------------------------------------------------

def mano_por_obra(mundo: Mundo, obra: E.Obra) -> float:
	"""Trabajadores que pide una obra por turno."""
	datos = mundo.contenido.de("edificios").get(obra.edificio, {})
	return max(float(_aj(mundo, "mano_minima_obra", 4.0)), 0.5 * float(datos.get("trabajadores", 0.0))) * max(1, obra.cantidad)


def escala_yacimiento(mundo: Mundo, recurso: str) -> float:
	"""Unidades de recurso que da cada punto de riqueza de un yacimiento."""
	if recurso == "agua":
		return float(_aj(mundo, "escala_agua", 500.0))
	if recurso in RENOVABLES:
		return float(_aj(mundo, "escala_renovable", 20.0))
	return float(_aj(mundo, "escala_yacimiento", 200.0))


def profundidad_minera(mundo: Mundo, faccion: E.Faccion | None, recurso: str) -> float:
	"""Cuánto más rinde cada punto de un yacimiento no renovable según la era de quien lo explota.

	Un yacimiento no es solo lo que aflora: con mejor técnica se llega más hondo y se aprovecha
	mineral más pobre. Por cada era a partir de la industrial las reservas alcanzables se
	multiplican por ``profundidad_por_era``. Sin esto, la industria de una civilización espacial
	agotaba su planeta entero en una veintena de turnos. Lo renovable no cambia.
	"""
	if faccion is None or recurso in RENOVABLES or recurso == "agua":
		return 1.0
	eras_de_mas = max(0, mundo.orden_era(faccion.era_maxima) - 3)
	return float(_aj(mundo, "profundidad_por_era", 3.0)) ** eras_de_mas


def disponible_en_yacimiento(mundo: Mundo, habitat: E.Habitat | None, recurso: str) -> float:
	"""Unidades que aún se pueden sacar del yacimiento de la región."""
	if habitat is None:
		return 0.0
	return max(veta_pobre(mundo, habitat, recurso), habitat.yacimientos.get(recurso, 0.0)) * escala_yacimiento(mundo, recurso)


def veta_pobre(mundo: Mundo, habitat: E.Habitat, recurso: str) -> float:
	"""Riqueza mínima que conserva siempre un yacimiento no renovable que existió en la región.

	Un filón se agota, pero la roca de alrededor sigue llevando algo: se puede seguir sacando
	poco a poco para siempre (``veta_pobre`` puntos por turno, que es poco frente a un filón
	vivo). Así ninguna partida se queda sin salida por haber tardado: lo imprescindible nunca
	desaparece del todo, solo se vuelve lento y caro.
	"""
	if recurso in RENOVABLES or recurso not in habitat.yacimientos:
		return 0.0
	return float(_aj(mundo, "veta_pobre", 0.05))


def habitat_del_yacimiento(mundo: Mundo, asentamiento: E.Asentamiento, recurso: str) -> tuple[E.Habitat | None, float]:
	"""Región de la que un asentamiento saca un recurso del subsuelo, y con qué rendimiento.

	Lo primero es la región propia. Si en ella no hay, las minas y pozos pueden explotar una
	región **vecina** donde no viva otro pueblo, con peor rendimiento por el acarreo
	(``rendimiento_region_vecina``). Así una ciudad no depende de fundar un poblado encima de
	cada yacimiento, aunque fundarlo siga rindiendo más. Lo renovable (comida, agua, madera,
	fibras) solo se recoge en la región propia.
	"""
	propio = POB.habitat_de(mundo, asentamiento)
	if propio is None:
		return None, 0.0
	if propio.yacimientos.get(recurso, 0.0) > 0.0 or recurso in RENOVABLES_LOCALES:
		return propio, 1.0
	bio = mundo.partida.biosferas.get(asentamiento.cuerpo)
	if bio is None:
		return propio, 1.0
	ocupadas = mundo.cache.get("regiones_ocupadas")
	if ocupadas is None:
		ocupadas = {a.region: a.faccion for a in mundo.partida.asentamientos.values() if not a.abandonado}
		mundo.cache["regiones_ocupadas"] = ocupadas
	mejor: E.Habitat | None = None
	for id_vecina in sorted(propio.vecinos):
		vecina = bio.habitats.get(id_vecina)
		if vecina is None or ocupadas.get(id_vecina, asentamiento.faccion) != asentamiento.faccion:
			continue
		if vecina.yacimientos.get(recurso, 0.0) > 0.0 and (mejor is None or vecina.yacimientos[recurso] > mejor.yacimientos.get(recurso, 0.0)):
			mejor = vecina
	if mejor is None:
		return propio, 1.0
	return mejor, float(_aj(mundo, "rendimiento_region_vecina", 0.6))


RENOVABLES_LOCALES = ("alimento", "agua", "madera", "fibras")


def _agotar(mundo: Mundo, habitat: E.Habitat, recurso: str, extraido: float) -> None:
	"""Descuenta del yacimiento lo extraído."""
	if extraido > 0.0 and recurso in habitat.yacimientos:
		habitat.yacimientos[recurso] = max(veta_pobre(mundo, habitat, recurso), habitat.yacimientos[recurso] - extraido / escala_yacimiento(mundo, recurso))


def _tope_subsistencia(mundo: Mundo, asentamiento: E.Asentamiento, recurso: str) -> float:
	"""Lo máximo que se puede recoger del entorno en un turno sin edificios."""
	habitat = POB.habitat_de(mundo, asentamiento)
	if habitat is None:
		# Sin región generada: un mundo habitable da sin tope conocido; fuera de él no hay nada que recoger.
		return 1e18 if asentamiento.soporte_vital >= 1.0 else 0.0
	tope = disponible_en_yacimiento(mundo, habitat, recurso) * float(_aj(mundo, "fraccion_recogida", 0.5))
	if recurso in REBUSCA and asentamiento.soporte_vital >= 0.5 and habitat.yacimientos:
		# Aunque la región no tenga un yacimiento que merezca ese nombre, siempre hay cantos, matorral,
		# huesos o barro que rebuscar: poca cosa, pero impide que un pueblo se quede sin poder levantar nada.
		tope = max(tope, float(_aj(mundo, "rebusca_minima", 4.0)))
	return tope


def _manos(mundo: Mundo, cantidad: float, rendimiento: float, saturacion: float) -> float:
	"""Trabajadores que hacen falta para recoger una cantidad del entorno."""
	# Más allá de la saturación el entorno rinde una cuarta parte: hay que cultivar para crecer.
	if cantidad <= rendimiento * saturacion:
		return cantidad / rendimiento
	# Y nunca se manda a más del doble de esa gente: sería quitar manos a lo que sí produce.
	return min(saturacion * float(_aj(mundo, "tope_recogida", 2.0)), saturacion + (cantidad - rendimiento * saturacion) / (rendimiento * 0.25))


def _tareas(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, necesidades: dict[str, float]) -> list[dict[str, Any]]:
	"""Tareas de subsistencia posibles aquí, con los trabajadores que harían falta este turno."""
	habitat = POB.habitat_de(mundo, asentamiento)
	saturacion = (habitat.capacidad if habitat else 1000.0) * float(_aj(mundo, "saturacion_subsistencia", 0.15))
	catalogo = mundo.contenido.de("edificios")
	reserva = float(_aj(mundo, "reserva_turnos", 3.0))
	esperado: dict[str, float] = {}
	gasto_edificios: dict[str, float] = {}
	for identificador, edificado in asentamiento.edificios.items():
		if edificado.activo:
			# Si lo único que le faltó fueron manos, se cuenta con que este turno las tendrá: van antes que la recogida.
			previsto = (1.0 if edificado.causa in ("", "trabajadores", "productividad") else edificado.rendimiento) * edificado.productividad
			for recurso, cantidad in catalogo.get(identificador, {}).get("salidas", {}).items():
				esperado[recurso] = esperado.get(recurso, 0.0) + cantidad * edificado.cantidad * previsto
			for recurso, cantidad in catalogo.get(identificador, {}).get("entradas", {}).items():
				gasto_edificios[recurso] = gasto_edificios.get(recurso, 0.0) + cantidad * edificado.cantidad
	pendiente_obras: dict[str, float] = {}
	for obra in asentamiento.obras:
		if not obra.desmantelar:
			for recurso, cantidad in catalogo.get(obra.edificio, {}).get("coste", {}).items():
				pendiente_obras[recurso] = pendiente_obras.get(recurso, 0.0) + cantidad * obra.cantidad - obra.pagado.get(recurso, 0.0)
	tareas: list[dict[str, Any]] = []
	cubierto: dict[str, float] = {}
	for tarea in _aj(mundo, "subsistencia", SUBSISTENCIA):
		recurso = tarea["recurso"]
		# La recogida a mano de materiales sigue existiendo en cualquier era: rinde poco frente a una
		# cantera o un aserradero, pero quitarla de golpe al cambiar de era paralizaba todas las obras.
		tope = _tope_subsistencia(mundo, asentamiento, recurso)
		rendimiento = float(tarea["por_trabajador"]) * (1.0 - 0.7 * comun.limitar(habitat.degradacion) if habitat else 1.0)
		if rendimiento <= 0.0 or tope <= 0.0:
			continue
		if tarea.get("esencial"):
			objetivo = necesidades.get(recurso, 0.0) * (1.0 + reserva)
		else:
			objetivo = float(_aj(mundo, "reserva_materiales", 25.0)) + max(0.0, pendiente_obras.get(recurso, 0.0)) + 2.0 * gasto_edificios.get(recurso, 0.0)
		tengo = asentamiento.inventario.get(recurso, 0.0) + esperado.get(recurso, 0.0) + cubierto.get(recurso, 0.0)
		falta = min(objetivo - tengo, tope)
		if falta <= 0.0:
			continue
		# Lo urgente es lo que hará falta el turno que viene; el resto es hacer reserva y puede esperar.
		urgente = min(falta, max(0.0, necesidades.get(recurso, 0.0) - tengo)) if tarea.get("esencial") else 0.0
		# El agua se acarrea sin estorbarse; lo demás se agota alrededor del asentamiento.
		saturacion_tarea = 1e18 if recurso == "agua" else saturacion

		cubierto[recurso] = cubierto.get(recurso, 0.0) + falta
		tareas.append({"id": tarea["id"], "recurso": recurso, "rendimiento": rendimiento, "saturacion": saturacion_tarea, "pedido": _manos(mundo, falta, rendimiento, saturacion_tarea),
			"urgente": _manos(mundo, urgente, rendimiento, saturacion_tarea), "tope": tope})
	return tareas


def _prioridad(asentamiento: E.Asentamiento, clave: str, categoria: str, de_serie: int) -> int:
	"""Prioridad de una tarea o edificio: la fijada por el jugador, la de su categoría o la de serie."""
	if clave in asentamiento.prioridades:
		return asentamiento.prioridades[clave]
	if categoria and f"categoria:{categoria}" in asentamiento.prioridades:
		return asentamiento.prioridades[f"categoria:{categoria}"]
	return de_serie


def _repartir_trabajo(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, tareas: list[dict[str, Any]]) -> dict[str, float]:
	"""Reparte a los adultos entre edificios, tareas y obras por orden de prioridad. Estable y determinista."""
	catalogo = mundo.contenido.de("edificios")
	fuerza = asentamiento.cohortes.adultos * float(_aj(mundo, "participacion", 0.85))
	peticiones: list[tuple[int, str, float]] = []
	for identificador in sorted(asentamiento.edificios):
		edificado = asentamiento.edificios[identificador]
		datos = catalogo.get(identificador, {})
		pedido = float(datos.get("trabajadores", 0.0)) * edificado.cantidad if edificado.activo else 0.0
		if pedido > 0.0 and edificado.causa.startswith("entradas:"):
			# Un taller sin materia prima no retiene a su gente: pide manos solo para lo que puede trabajar
			# con lo que hay en el almacén. Los que sobran pueden ir a traer precisamente esa materia prima.
			entradas = {r: c * edificado.cantidad for r, c in datos.get("entradas", {}).items() if r not in AUXILIARES and r != "energia"}
			pedido *= max(0.1, comun.fraccion_pagable(asentamiento.inventario, entradas))
		if pedido > 0.0:
			categoria = str(datos.get("categoria", ""))
			peticiones.append((_prioridad(asentamiento, identificador, categoria, PRIORIDAD_CATEGORIA.get(categoria, 3)), identificador, pedido))
	for tarea in tareas:
		clave = f"tarea:{tarea['id']}"
		if tarea["urgente"] > 0.0:
			# El agua va antes que nada: sin ella no hay quien trabaje los campos.
			de_serie = PRIORIDAD_AGUA if tarea["recurso"] == "agua" else PRIORIDAD_SUBSISTENCIA
			peticiones.append((_prioridad(asentamiento, clave, "", de_serie), clave, tarea["urgente"]))
		if tarea["pedido"] > tarea["urgente"]:
			# Hacer reserva (o recoger materiales) va detrás de todo lo que produce.
			prioridad = min(PRIORIDAD_RESERVA, _prioridad(asentamiento, clave, "", PRIORIDAD_RESERVA))
			peticiones.append((prioridad, clave + "#reserva", tarea["pedido"] - tarea["urgente"]))
	obras = sum(mano_por_obra(mundo, obra) for obra in asentamiento.obras)
	if obras > 0.0:
		peticiones.append((_prioridad(asentamiento, "construccion", "", PRIORIDAD_OBRAS), "construccion", obras))
	hambre = asentamiento.cobertura.get("alimento", 1.0) < float(_aj(mundo, "umbral_hambre", 0.9))

	# Comer y beber van siempre delante, digan lo que digan las prioridades: primero el agua, después
	# lo que produce alimento (rinde más por persona que buscarlo) y después la recolección que haga
	# falta para completar el turno. Las prioridades del jugador ordenan todo lo demás. Una prioridad
	# 0 sigue significando «aquí no trabaja nadie».
	# Lo que les falta a los campos para rendir (herramientas, sobre todo): quien lo fabrica va por delante
	# de los propios campos. Si no, un pueblo hambriento mete a todos a cavar con las manos, nadie hace
	# azadas y cada vez hacen falta más brazos para la misma cosecha.
	falta_al_campo = {e.causa.split(":", 1)[1] for i, e in asentamiento.edificios.items()
		if e.causa.startswith("entradas:") and "alimento" in catalogo.get(i, {}).get("salidas", {})}

	def vital(peticion: tuple[int, str, float]) -> tuple[int, str, float]:
		prioridad, clave, pedido = peticion
		if prioridad <= 0:
			return peticion
		if clave == "tarea:acarreo_agua":
			return (100, clave, pedido)
		if "agua" in catalogo.get(clave, {}).get("salidas", {}) and not [r for r in catalogo.get(clave, {}).get("entradas", {}) if r not in AUXILIARES and r != "energia"]:
			# Los pozos y captaciones van con el agua: el acarreo a mano ya no se pide cuando existen (se cuenta con
			# lo que darán), así que si se quedan sin gente el pueblo entero pasa sed un turno sí y otro no.
			return (98, clave, pedido)
		if falta_al_campo and set(catalogo.get(clave, {}).get("salidas", {})) & falta_al_campo:
			return (93, clave, pedido)
		if "alimento" in catalogo.get(clave, {}).get("salidas", {}):
			return (90, clave, pedido)
		ficha = catalogo.get(clave, {})
		if ficha.get("efectos", {}).get("capacidad_soporte") or (asentamiento.soporte_vital < 1.0 and "energia" in ficha.get("salidas", {})):
			# Donde el ambiente mata, el aire y la luz van antes que el pan: sin soporte vital no queda nadie que coma.
			return (95, clave, pedido)
		if "energia" in ficha.get("salidas", {}) and not [r for r in ficha.get("entradas", {}) if r not in AUXILIARES]:
			# Las centrales que no gastan combustible piden muy poca gente y de ellas depende todo lo demás.
			return (85, clave, pedido)
		if clave == "tarea:recoleccion":
			return (80, clave, pedido)
		return peticion

	peticiones = [vital(peticion) for peticion in peticiones]
	peticiones.sort(key=lambda peticion: (-peticion[0], peticion[1]))
	asignado: dict[str, float] = {}
	libre = fuerza
	# Ni la banda más hambrienta dedica a todos a buscar comida ni a los campos: una cuadrilla queda
	# siempre para recoger materiales y para las obras. Sin ella, un pueblo al límite de lo que da el
	# entorno nunca podría conservar sus casas ni levantar el taller que lo sacaría de ahí.
	cuadrilla = fuerza * float(_aj(mundo, "mano_reservada", 0.15))
	esenciales = {f"tarea:{t['id']}#reserva" for t in tareas if t["recurso"] not in ("alimento", "agua")} | {"construccion"}
	for prioridad, clave, pedido in sorted(peticiones, key=lambda peticion: (peticion[1] == "construccion", peticion[1])):
		if clave in esenciales and prioridad > 0 and cuadrilla > 0.0:
			dado = min(libre, pedido, cuadrilla)
			asignado[clave] = dado
			libre -= dado
			cuadrilla -= dado
	# La búsqueda de comida tampoco se lleva a todos: pasado cierto punto rinde tan poco que es mejor
	# que el resto atienda los talleres y edificios que ya existen.
	tope_recogida = fuerza * (0.85 if hambre else float(_aj(mundo, "tope_mano_recogida", 0.6)))
	for prioridad, clave, pedido in peticiones:
		ya = asignado.get(clave, 0.0)
		dado = 0.0 if prioridad <= 0 else min(libre, pedido - ya)
		if clave == "tarea:recoleccion":
			dado = min(dado, max(0.0, tope_recogida - ya))
		asignado[clave] = ya + max(0.0, dado)
		libre -= max(0.0, dado)
	# Quien solo está haciendo reserva o recogiendo materiales cuenta como mano de obra disponible para invertir.
	en_reserva = sum(dado for clave, dado in asignado.items() if clave.endswith("#reserva"))
	for tarea in tareas:
		# También quien recoge más allá de lo que el entorno da bien: trabaja, pero rinde una cuarta parte.
		urgentes = asignado.get(f"tarea:{tarea['id']}", 0.0)
		en_reserva += max(0.0, urgentes - tarea["saturacion"]) * 0.75
	asentamiento.desempleo = comun.limitar(libre / fuerza) if fuerza > 0.0 else 0.0
	mundo.cache[("manos_disponibles", asentamiento.id)] = libre + en_reserva
	asentamiento.mano_obras = asignado.get("construccion", 0.0)
	return asignado


# --- Producción -----------------------------------------------------------------------

def _operar(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, identificador: str, datos: dict[str, Any],
		asignado: float, reparto_energia: float) -> dict[str, float]:
	"""Hace funcionar un tipo de edificio un turno. Devuelve lo producido (la energía, sin almacenar)."""
	edificado = asentamiento.edificios[identificador]
	if not edificado.activo or edificado.cantidad <= 0:
		edificado.rendimiento = 0.0
		edificado.causa = "apagado"
		edificado.trabajadores = 0.0
		return {}
	plena = float(datos.get("trabajadores", 0.0)) * edificado.cantidad
	edificado.trabajadores = asignado
	limites: list[tuple[float, str]] = [(1.0, "")]
	if plena > 0.0:
		limites.append((comun.limitar(asignado / plena), "trabajadores"))
	limites.append((1.0 if edificado.condicion >= 0.7 else max(0.0, edificado.condicion / 0.7), "condicion"))
	if float(datos.get("energia", 0.0)) > 0.0:
		limites.append((reparto_energia, "energia"))
	rendimiento = 1.0
	for valor, _causa in limites:
		rendimiento *= valor
	categoria = str(datos.get("categoria", ""))
	productividad = mundo.factor(faccion, f"produccion_{categoria}")
	habitat = POB.habitat_de(mundo, asentamiento)
	if categoria == "agricultura" and habitat is not None and datos.get("medio", "") != "artificial":
		productividad *= (0.5 + 0.5 * comun.limitar(habitat.nutrientes / max(1.0, habitat.nutrientes_max))) * (1.0 - 0.5 * comun.limitar(habitat.degradacion))
	obsoleto = datos.get("obsoleto_por")
	if obsoleto:
		# Durante el turno económico las técnicas no cambian: lo que la facción sabe construir se mira una vez.
		sabidos = mundo.cache.get("economia_sucesores")
		if sabidos is None:
			sabe = _puede_edificar(mundo, faccion, obsoleto)
		else:
			clave = (faccion.id, obsoleto)
			if clave not in sabidos:
				sabidos[clave] = _puede_edificar(mundo, faccion, obsoleto)
			sabe = sabidos[clave]
		if sabe:
			productividad *= float(_aj(mundo, "penalizacion_obsoleto", 0.85))
	salidas: dict[str, float] = dict(datos.get("salidas", {}))
	yacimiento = datos.get("requiere_yacimiento")
	if yacimiento and rendimiento > 0.0 and habitat is not None and habitat.id in mundo.partida.banderas.get("protegidos", []):
		# Espacio protegido: los edificios que explotan el entorno paran. La recogida a mano de subsistencia sigue.
		limites.append((0.0, "protegido"))
		rendimiento = 0.0
	habitat_mina = habitat
	if yacimiento and rendimiento > 0.0:
		habitat_mina, factor_vecina = habitat_del_yacimiento(mundo, asentamiento, yacimiento)
		if habitat_mina is not None and habitat_mina is not habitat:
			# La mina está en la región de al lado: el acarreo se come parte de lo extraído.
			productividad *= factor_vecina
	if yacimiento and rendimiento > 0.0:
		if habitat_mina is None:
			limites.append((0.0, f"yacimiento:{yacimiento}"))
			rendimiento = 0.0
		else:
			# Lo extraído sale del yacimiento: si queda menos de lo que se sacaría, se saca lo que queda.
			quiere = salidas.get(yacimiento, 0.0) * edificado.cantidad * rendimiento * productividad
			queda = disponible_en_yacimiento(mundo, habitat_mina, yacimiento) * profundidad_minera(mundo, faccion, yacimiento)
			if quiere > 0.0 and queda < quiere:
				limites.append((queda / quiere, f"yacimiento:{yacimiento}"))
				rendimiento *= queda / quiere
	entradas: dict[str, float] = datos.get("entradas", {})
	if entradas and rendimiento > 0.0 and any(recurso not in AUXILIARES for recurso in entradas):
		# Una fábrica no gasta materia prima en fabricar lo que ya sobra: si el almacén guarda muchos
		# turnos de todo lo que produce, para hasta que se le dé salida. Así un taller no deja sin
		# metal a las obras para acumular algo que nadie pide.
		turnos_sobrante = float(_aj(mundo, "turnos_de_sobrante", 25.0))
		minimo_sobrante = float(_aj(mundo, "sobrante_minimo", 120.0))
		almacenables = [recurso for recurso in salidas if recurso not in POB.NO_ALMACENABLES]
		# Si además da algo que no se guarda (servicios, energía, conocimiento), nunca «sobra»: sigue trabajando.
		if almacenables and len(almacenables) == len(salidas) and all(asentamiento.inventario.get(recurso, 0.0) >= max(minimo_sobrante, turnos_sobrante * salidas[recurso] * edificado.cantidad) for recurso in almacenables):
			limites.append((0.0, "sin_demanda"))
			rendimiento = 0.0
	if entradas and rendimiento > 0.0:
		materias = {recurso: cantidad * edificado.cantidad * rendimiento for recurso, cantidad in entradas.items() if recurso not in AUXILIARES}
		auxiliares = {recurso: cantidad * edificado.cantidad * rendimiento for recurso, cantidad in entradas.items() if recurso in AUXILIARES}
		fraccion = comun.fraccion_pagable(asentamiento.inventario, materias) if materias else 1.0
		if fraccion < 0.999:
			escaso = min(sorted(materias), key=lambda r: asentamiento.inventario.get(r, 0.0) / materias[r] if materias[r] > 0 else 9e9)
			limites.append((fraccion, f"entradas:{escaso}"))
			rendimiento *= fraccion
		for recurso, cantidad in sorted(materias.items()):
			usado = comun.sacar(asentamiento.inventario, recurso, cantidad * min(1.0, fraccion))
			comun.apuntar_flujo(asentamiento, recurso, "consumido", usado)
		if auxiliares:
			auxiliares = {recurso: cantidad * min(1.0, fraccion) for recurso, cantidad in auxiliares.items()}
			cubierto = comun.fraccion_pagable(asentamiento.inventario, auxiliares)
			for recurso, cantidad in sorted(auxiliares.items()):
				usado = comun.sacar(asentamiento.inventario, recurso, cantidad * cubierto)
				comun.apuntar_flujo(asentamiento, recurso, "consumido", usado)
			if cubierto < 0.999:
				minimo = float(_aj(mundo, "rendimiento_sin_auxiliares", 0.5))
				factor_auxiliar = minimo + (1.0 - minimo) * cubierto
				limites.append((factor_auxiliar, f"entradas:{sorted(auxiliares)[0]}"))
				rendimiento *= factor_auxiliar
	producido: dict[str, float] = {}
	for recurso, cantidad in sorted(salidas.items()):
		total = cantidad * edificado.cantidad * rendimiento * productividad
		if total <= 0.0:
			continue
		if recurso == yacimiento and habitat_mina is not None:
			hondura = profundidad_minera(mundo, faccion, recurso)
			total = min(total, disponible_en_yacimiento(mundo, habitat_mina, recurso) * hondura)
			_agotar(mundo, habitat_mina, recurso, total / hondura)
		producido[recurso] = total
		if recurso != "energia":
			comun.meter(asentamiento.inventario, recurso, total)
			comun.apuntar_flujo(asentamiento, recurso, "producido", total)
	contaminacion = float(datos.get("contaminacion", 0.0)) * edificado.cantidad * rendimiento * mundo.factor(faccion, "contaminacion")
	if contaminacion != 0.0 and habitat is not None:
		habitat.contaminacion = max(0.0, habitat.contaminacion + contaminacion * float(_aj(mundo, "escala_contaminacion", 0.0005)))
	edificado.rendimiento = comun.limitar(rendimiento)
	edificado.productividad = productividad
	peor = min(limites, key=lambda limite: limite[0])
	edificado.causa = peor[1] if peor[0] < 0.98 else ""
	if not edificado.causa and productividad < 0.75:
		# Trabaja toda la plantilla, pero el suelo agotado o una crisis hacen que rinda poco.
		edificado.causa = "productividad"
	return producido


def _puede_edificar(mundo: Mundo, faccion: E.Faccion, edificio: str) -> bool:
	"""¿Tiene la facción la era y las tecnologías para levantar ese edificio?"""
	datos = mundo.contenido.de("edificios").get(edificio)
	if datos is None or not mundo.era_alcanzada(faccion, datos.get("era_minima", "primitiva")):
		return False
	return all(mundo.tiene_tec(faccion, tec) for tec in datos.get("requiere_tec", []))


def capacidad_almacen(mundo: Mundo, asentamiento: E.Asentamiento) -> float:
	"""Unidades de cada recurso que caben en el asentamiento."""
	faccion = POB.faccion_de(mundo, asentamiento)
	base = float(_aj(mundo, "almacen_base", 2000.0)) + asentamiento.cohortes.total() * float(_aj(mundo, "almacen_por_habitante", 20.0))
	return (base + POB.efecto_edificios(mundo, asentamiento, "almacenamiento")) * mundo.factor(faccion, "almacenamiento")


def _producir(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> float:
	"""Turno económico de un asentamiento. Devuelve el valor de lo producido."""
	catalogo = mundo.contenido.de("edificios")
	recursos = mundo.contenido.de("recursos")
	# Lo no almacenable que sobró del turno anterior caduca ahora.
	for recurso in ("servicios", "conocimiento"):
		sobrante = comun.sacar(asentamiento.inventario, recurso, asentamiento.inventario.get(recurso, 0.0))
		comun.apuntar_flujo(asentamiento, recurso, "perdido", sobrante)
	asentamiento.inventario.pop("energia", None)
	necesidades = POB.necesidades(mundo, asentamiento)
	tareas = _tareas(mundo, faccion, asentamiento, necesidades)
	asignado = _repartir_trabajo(mundo, faccion, asentamiento, tareas)

	def clave_orden(identificador: str) -> tuple[int, str]:
		categoria = catalogo.get(identificador, {}).get("categoria", "")
		return (ORDEN_CATEGORIAS.index(categoria) if categoria in ORDEN_CATEGORIAS else len(ORDEN_CATEGORIAS), identificador)

	ordenados = sorted(asentamiento.edificios, key=clave_orden)
	generadores = [i for i in ordenados if "energia" in catalogo.get(i, {}).get("salidas", {})]
	generada = 0.0
	for identificador in generadores:
		generada += _operar(mundo, faccion, asentamiento, identificador, catalogo.get(identificador, {}), asignado.get(identificador, 0.0), 1.0).get("energia", 0.0)
	pedida = POB.demanda_energia_hogares(mundo, asentamiento)
	for identificador in ordenados:
		if identificador in generadores:
			continue
		edificado = asentamiento.edificios[identificador]
		datos = catalogo.get(identificador, {})
		consumo = float(datos.get("energia", 0.0))
		if consumo > 0.0 and edificado.activo:
			plena = float(datos.get("trabajadores", 0.0)) * edificado.cantidad
			dotacion = comun.limitar(asignado.get(identificador, 0.0) / plena) if plena > 0.0 else 1.0
			pedida += consumo * edificado.cantidad * dotacion
	reparto = 1.0 if pedida <= 0.0 else comun.limitar(generada / pedida)
	asentamiento.energia_generada = generada
	asentamiento.energia_pedida = pedida
	comun.apuntar_flujo(asentamiento, "energia", "producido", generada)
	comun.apuntar_flujo(asentamiento, "energia", "consumido", min(generada, pedida))
	for identificador in ordenados:
		if identificador not in generadores:
			_operar(mundo, faccion, asentamiento, identificador, catalogo.get(identificador, {}), asignado.get(identificador, 0.0), reparto)
	for tarea in tareas:
		trabajadores = asignado.get(f"tarea:{tarea['id']}", 0.0) + asignado.get(f"tarea:{tarea['id']}#reserva", 0.0)
		eficaces = min(trabajadores, tarea["saturacion"]) + 0.25 * max(0.0, trabajadores - tarea["saturacion"])
		total = min(eficaces * tarea["rendimiento"], tarea["tope"])
		if total > 0.0:
			habitat_tarea = POB.habitat_de(mundo, asentamiento)
			if habitat_tarea is not None:
				_agotar(mundo, habitat_tarea, tarea["recurso"], total)
			comun.meter(asentamiento.inventario, tarea["recurso"], total)
			comun.apuntar_flujo(asentamiento, tarea["recurso"], "producido", total)
	# Mermas: lo perecedero se estropea y lo que no cabe en el almacén se pierde.
	capacidad = capacidad_almacen(mundo, asentamiento)
	for recurso in sorted(asentamiento.inventario):
		if recurso in POB.NO_ALMACENABLES:
			continue
		perecedero = float(recursos.get(recurso, {}).get("perecedero", 0.0))
		if perecedero > 0.0:
			merma = comun.sacar(asentamiento.inventario, recurso, asentamiento.inventario.get(recurso, 0.0) * perecedero)
			comun.apuntar_flujo(asentamiento, recurso, "perdido", merma)
		exceso = asentamiento.inventario.get(recurso, 0.0) - capacidad
		if exceso > 1e-9:
			comun.apuntar_flujo(asentamiento, recurso, "perdido", comun.sacar(asentamiento.inventario, recurso, exceso))
			asentamiento.causas.setdefault(recurso, "almacen_lleno")
	_actualizar_precios(mundo, asentamiento)
	valor = 0.0
	for recurso, flujo in asentamiento.flujos.items():
		valor += flujo.get("producido", 0.0) * valor_base(mundo, recurso)
	return valor


def _actualizar_precios(mundo: Mundo, asentamiento: E.Asentamiento) -> None:
	"""Los precios locales suben con la escasez y bajan con la abundancia, poco a poco."""
	reserva = float(_aj(mundo, "reserva_precio", 4.0))
	claves = set(asentamiento.inventario) | set(asentamiento.flujos) | set(asentamiento.carencias)
	for recurso in sorted(claves):
		if recurso == "energia":
			continue
		base = valor_base(mundo, recurso)
		flujo = asentamiento.flujos.get(recurso, {})
		demanda = flujo.get("consumido", 0.0) + asentamiento.carencias.get(recurso, 0.0)
		oferta = asentamiento.inventario.get(recurso, 0.0) + flujo.get("producido", 0.0) * 0.5
		if demanda <= 0.0:
			objetivo = base * (0.7 if oferta > 0.0 else 1.0)
		else:
			objetivo = base * max(0.25, min(4.0, (demanda * reserva / (oferta + 1e-6)) ** 0.5))
		actual = asentamiento.precios.get(recurso, base)
		asentamiento.precios[recurso] = actual + 0.3 * (objetivo - actual)


# --- Hacienda -------------------------------------------------------------------------

def _finanzas(mundo: Mundo, faccion: E.Faccion, pib: float, lugares: list[E.Asentamiento]) -> None:
	"""Recauda, paga mantenimiento, intereses y gasto público; lo que no se cubre se emite y trae inflación."""
	catalogo = mundo.contenido.de("edificios")
	faccion.banderas["pib"] = pib
	corrupcion = comun.limitar(faccion.corrupcion + mundo.mod(faccion, "corrupcion"))
	eficiencia = mundo.factor(faccion, "impuestos_eficiencia") * (1.0 - 0.8 * corrupcion) * (1.0 - 0.5 * min(1.0, faccion.inflacion))
	impuestos = pib * comun.limitar(faccion.impuestos, 0.0, 0.9) * max(0.0, eficiencia)
	comercio = sum(POB.efecto_edificios(mundo, a, "ingresos") for a in lugares) * mundo.factor(faccion, "produccion_comercio")
	faccion.ingresos_ultimo = {"impuestos": impuestos, "comercio": comercio}
	faccion.tesoro += impuestos + comercio
	valor_edificado = 0.0
	for asentamiento in lugares:
		for identificador, edificado in asentamiento.edificios.items():
			valor_edificado += valor_de(mundo, catalogo.get(identificador, {}).get("coste", {})) * edificado.cantidad
	mantenimiento = valor_edificado * float(_aj(mundo, "mantenimiento_monetario", 0.002)) * mundo.factor(faccion, "mantenimiento")
	total_ingresos = impuestos + comercio
	tipo = float(_aj(mundo, "interes_base", 0.02)) + 0.03 * min(1.0, faccion.deuda / (10.0 * total_ingresos + 1.0))
	intereses = faccion.deuda * tipo
	gastos: dict[str, float] = {"mantenimiento": mantenimiento, "intereses": intereses}
	for partida in PARTIDAS:
		gastos[f"gasto_{partida}"] = max(0.0, float(faccion.gasto.get(partida, 0.0)))
	total = sum(gastos.values())
	faccion.tesoro -= total
	faccion.gastos_ultimo = gastos
	faccion.inflacion *= float(_aj(mundo, "amortiguacion_inflacion", 0.9))
	if faccion.tesoro < 0.0:
		# Gasto sin respaldo: se cubre emitiendo, y eso es inflación.
		emitido = -faccion.tesoro
		faccion.tesoro = 0.0
		subida = float(_aj(mundo, "inflacion_por_emision", 0.5)) * emitido / max(1.0, pib)
		faccion.inflacion = min(5.0, faccion.inflacion + subida)
		faccion.gastos_ultimo["emitido"] = emitido
		if subida > 0.01 or faccion.inflacion > 0.2:
			mundo.contar("economia", "El tesoro de {faccion} no cubre sus gastos: se emiten {n} sin respaldo y la inflación sube al {inflacion} por ciento.",
				faccion.id, "", E.IMPORTANTE, "economia", "dinero", faccion=faccion.nombre, n=int(emitido), inflacion=int(faccion.inflacion * 100))
	if faccion.impuestos > 0.3:
		for asentamiento in lugares:
			asentamiento.descontento = comun.limitar(asentamiento.descontento + (faccion.impuestos - 0.3) * 0.6)


def limite_credito(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Cuánto más se puede pedir prestado: seis veces los ingresos de un turno, menos lo ya debido."""
	ingresos = sum(faccion.ingresos_ultimo.values())
	return max(0.0, max(float(_aj(mundo, "credito_minimo", 100.0)), ingresos * float(_aj(mundo, "credito_turnos", 6.0))) - faccion.deuda)


# --- Sectores privado y cooperativo ---------------------------------------------------

def _sectores(mundo: Mundo, faccion: E.Faccion, pib: float, lugares: list[E.Asentamiento]) -> None:
	"""Los agentes privados y cooperativos acumulan capital e invierten por su cuenta donde ven demanda."""
	from . import infraestructura  # Importación tardía: infraestructura importa este módulo.

	if not mundo.era_alcanzada(faccion, "antigua") or not lugares:
		return
	sectores = faccion.banderas.setdefault("sectores", {"privado": 0.0, "cooperativo": 0.0, "historial": []})
	peso = {
		"privado": comun.limitar(float(_aj(mundo, "peso_privado", 0.5)) + mundo.mod(faccion, "sector_privado")),
		"cooperativo": comun.limitar(float(_aj(mundo, "peso_cooperativo", 0.15)) + mundo.mod(faccion, "sector_cooperativo")),
	}
	ahorro = pib * (1.0 - comun.limitar(faccion.impuestos)) * float(_aj(mundo, "tasa_inversion", 0.04))
	catalogo = mundo.contenido.de("edificios")
	for sector in ("privado", "cooperativo"):
		sectores[sector] = float(sectores.get(sector, 0.0)) + ahorro * peso[sector]
		if peso[sector] <= 0.0:
			continue
		mejor: tuple[float, str, str, str] | None = None
		for asentamiento in lugares:
			# Nadie invierte donde no hay brazos libres: el edificio se quedaría vacío.
			if len(asentamiento.obras) >= 2 or asentamiento.desempleo < float(_aj(mundo, "desempleo_para_invertir", 0.04)):
				continue
			for edificio, motivo, interes in _oportunidades(mundo, faccion, asentamiento, sector):
				coste = valor_de(mundo, catalogo[edificio].get("coste", {}))
				if coste <= sectores[sector] and infraestructura.puede_construir(mundo, faccion, asentamiento, edificio)[0]:
					candidato = (interes, asentamiento.id, edificio, motivo)
					if mejor is None or candidato[0] > mejor[0]:
						mejor = candidato
		if mejor is None:
			continue
		_interes, id_asentamiento, edificio, motivo = mejor
		asentamiento = mundo.partida.asentamientos[id_asentamiento]
		sectores[sector] -= valor_de(mundo, catalogo[edificio].get("coste", {}))
		infraestructura.encolar(mundo, asentamiento, edificio, 1, f"sector_{sector}")
		sectores["historial"] = (sectores["historial"] + [{"turno": mundo.partida.turno, "sector": sector, "asentamiento": id_asentamiento, "edificio": edificio, "motivo": motivo}])[-30:]
		mundo.hecho("inversion", "El sector {sector} invierte en {edificio} en {lugar}.", faccion.id, id_asentamiento, E.DETALLE,
			sector=sector, edificio=catalogo[edificio].get("nombre", edificio), lugar=asentamiento.nombre)


def _oportunidades(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, sector: str) -> list[tuple[str, str, float]]:
	"""Edificios en los que un sector querría invertir aquí: (edificio, motivo, interés)."""
	catalogo = mundo.contenido.de("edificios")
	candidatos: list[tuple[str, str, float]] = []
	hacinamiento = asentamiento.cohortes.total() / max(1.0, POB.capacidad_vivienda(mundo, asentamiento))
	disponibles = float(mundo.cache.get(("manos_disponibles", asentamiento.id), 0.0))
	categorias = ("agricultura", "industria", "extraccion", "comercio", "servicios") if sector == "privado" else ("agricultura", "vivienda", "servicios")
	for identificador in sorted(catalogo):
		datos = catalogo[identificador]
		if datos.get("categoria") not in categorias or datos.get("unico") or not _puede_edificar(mundo, faccion, identificador):
			continue
		if datos.get("obsoleto_por") and _puede_edificar(mundo, faccion, datos["obsoleto_por"]):
			continue
		if datos.get("categoria") == "vivienda":
			if hacinamiento > 0.9:
				candidatos.append((identificador, "vivienda", hacinamiento * 2.0 + float(datos.get("efectos", {}).get("vivienda", 0.0)) * 1e-6))
			continue
		interes = 0.0
		for recurso in datos.get("salidas", {}):
			if recurso == "energia":
				continue
			relativo = asentamiento.precios.get(recurso, valor_base(mundo, recurso)) / max(1e-6, valor_base(mundo, recurso))
			if recurso in asentamiento.carencias:
				relativo += 1.0
			interes = max(interes, relativo)
		if sector == "privado" and datos.get("efectos", {}).get("ingresos") and disponibles > asentamiento.cohortes.adultos * 0.1:
			interes = max(interes, 1.2)
		# Solo se invierte donde hay escasez clara y gente sin trabajo que pueda ocupar el edificio.
		# Tampoco donde ya faltan las materias primas que el edificio gastaría.
		abastecido = True
		for recurso, cantidad in datos.get("entradas", {}).items():
			flujo = asentamiento.flujos.get(recurso, {})
			sobra = flujo.get("producido", 0.0) + flujo.get("importado", 0.0) - flujo.get("consumido", 0.0) - flujo.get("exportado", 0.0)
			if recurso in asentamiento.carencias or (asentamiento.inventario.get(recurso, 0.0) < cantidad * 40.0 and sobra < cantidad):
				abastecido = False
		if not abastecido:
			continue
		if interes > 1.3 and disponibles >= float(datos.get("trabajadores", 0.0)) * 0.5:
			candidatos.append((identificador, "demanda", interes))
	return candidatos


def turno(mundo: Mundo) -> None:
	"""Produce en cada asentamiento y cierra las cuentas de cada facción."""
	mundo.cache["economia_sucesores"] = {}
	try:
		for faccion in comun.facciones_vivas(mundo):
			lugares = mundo.partida.asentamientos_de(faccion.id)
			pib = 0.0
			for asentamiento in lugares:
				pib += _producir(mundo, faccion, asentamiento)
			_finanzas(mundo, faccion, pib, lugares)
			_sectores(mundo, faccion, pib, lugares)
	finally:
		mundo.cache.pop("economia_sucesores", None)


# --- Órdenes --------------------------------------------------------------------------

def _fijar_impuestos(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Fija el tipo impositivo (0 a 0,6)."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe la facción que da la orden.")
	try:
		valor = float(orden.get("valor"))
	except (TypeError, ValueError):
		return mal("Indica el tipo de impuestos como un número entre 0 y 60 por ciento.")
	if not 0.0 <= valor <= 0.6:
		return mal("Los impuestos deben estar entre el 0 y el 60 por ciento.")
	faccion.impuestos = valor
	return bien("Impuestos fijados en el {n} por ciento.", n=round(valor * 100, 1))


def _fijar_gasto(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Fija el gasto por turno de una partida pública."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe la facción que da la orden.")
	partida = str(orden.get("partida", ""))
	if partida not in PARTIDAS:
		return mal("Partida de gasto desconocida: {partida}.", partida=partida)
	try:
		valor = float(orden.get("valor"))
	except (TypeError, ValueError):
		return mal("Indica la cantidad que se gasta por turno.")
	if valor < 0.0 or valor != valor:
		return mal("El gasto no puede ser negativo.")
	faccion.gasto[partida] = valor
	return bien("Gasto en {partida} fijado en {n} por turno.", partida=partida, n=round(valor, 1))


def _pedir_credito(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Pide un préstamo: entra en el tesoro y se suma a la deuda, que paga intereses cada turno."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe la facción que da la orden.")
	cantidad = float(orden.get("cantidad", 0) or 0)
	if cantidad <= 0.0:
		return mal("Indica cuánto quieres pedir prestado.")
	limite = limite_credito(mundo, faccion)
	if cantidad > limite + 1e-9:
		return mal("Nadie te presta tanto: puedes pedir como mucho {limite} más y ya debes {deuda}.", limite=int(limite), deuda=int(faccion.deuda))
	faccion.tesoro += cantidad
	faccion.deuda += cantidad
	mundo.hecho("credito", "{faccion} pide un crédito de {n}.", faccion.id, "", E.DETALLE, faccion=faccion.nombre, n=int(cantidad))
	return bien("Recibes un crédito de {n}. La deuda es ahora de {deuda}.", n=int(cantidad), deuda=int(faccion.deuda))


def _devolver_deuda(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Devuelve parte de la deuda con dinero del tesoro."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe la facción que da la orden.")
	cantidad = float(orden.get("cantidad", 0) or 0)
	if cantidad <= 0.0:
		return mal("Indica cuánto quieres devolver.")
	if faccion.deuda <= 0.0:
		return mal("No tienes deuda.")
	cantidad = min(cantidad, faccion.deuda)
	if cantidad > faccion.tesoro + 1e-9:
		return mal("En el tesoro hay {hay}; no alcanza para devolver {n}.", hay=int(faccion.tesoro), n=int(cantidad))
	faccion.tesoro -= cantidad
	faccion.deuda -= cantidad
	return bien("Devuelves {n}. Quedan {deuda} de deuda.", n=int(cantidad), deuda=int(faccion.deuda))


def _fijar_prioridad(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Fija la prioridad de trabajo (0 a 10) de un edificio, una categoría, una tarea o las obras."""
	faccion = comun.dueno(orden, mundo)
	asentamiento = mundo.partida.asentamientos.get(str(orden.get("asentamiento", "")))
	if faccion is None or asentamiento is None or asentamiento.abandonado or asentamiento.faccion != faccion.id:
		return mal("Ese asentamiento no existe o no es tuyo.")
	clave = str(orden.get("clave", ""))
	valida = clave == "construccion" or clave in asentamiento.edificios
	valida = valida or (clave.startswith("categoria:") and clave[10:] in PRIORIDAD_CATEGORIA)
	valida = valida or (clave.startswith("tarea:") and any(t["id"] == clave[6:] for t in _aj(mundo, "subsistencia", SUBSISTENCIA)))
	if not valida:
		return mal("No hay nada con esa clave a lo que dar prioridad en {lugar}.", lugar=asentamiento.nombre)
	if orden.get("valor") is None:
		asentamiento.prioridades.pop(clave, None)
		return bien("Prioridad devuelta a su valor de serie.")
	try:
		valor = int(orden["valor"])
	except (TypeError, ValueError):
		return mal("La prioridad debe ser un número entero entre 0 y 10.")
	if not 0 <= valor <= 10:
		return mal("La prioridad debe estar entre 0 y 10. Con 0 no se le asigna nadie.")
	asentamiento.prioridades[clave] = valor
	return bien("Prioridad fijada en {n}.", n=valor)


def _comerciar_interno(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Envía existencias de un asentamiento propio a otro por una ruta activa entre ambos."""
	from . import logistica  # Importación tardía: logística importa este módulo.

	faccion = comun.dueno(orden, mundo)
	p = mundo.partida
	origen = p.asentamientos.get(str(orden.get("origen", "")))
	destino = p.asentamientos.get(str(orden.get("destino", "")))
	if faccion is None or origen is None or destino is None or origen.abandonado or destino.abandonado:
		return mal("El origen o el destino no existen.")
	if origen.faccion != faccion.id or destino.faccion != faccion.id:
		return mal("Solo puedes mover existencias entre asentamientos tuyos.")
	recurso = str(orden.get("recurso", ""))
	cantidad = float(orden.get("cantidad", 0) or 0)
	if recurso not in mundo.contenido.de("recursos") or recurso in POB.NO_ALMACENABLES:
		return mal("Ese recurso no se puede transportar.")
	if cantidad <= 0.0:
		return mal("Indica la cantidad que se envía.")
	ruta = next((r for r in sorted(p.rutas.values(), key=lambda r: r.id) if r.activa and {r.origen, r.destino} == {origen.id, destino.id}), None)
	if ruta is None:
		return mal("No hay ninguna ruta entre {origen} y {destino}. Crea una primero.", origen=origen.nombre, destino=destino.nombre)
	if ruta.interrumpida_por:
		return mal("La ruta entre {origen} y {destino} está interrumpida.", origen=origen.nombre, destino=destino.nombre)
	hay = origen.inventario.get(recurso, 0.0)
	if hay + 1e-9 < cantidad:
		return mal("{lugar} solo tiene {hay} de {recurso}.", lugar=origen.nombre, hay=round(hay, 1), recurso=nombre_recurso(mundo, recurso))
	capacidad = max(ruta.capacidad, logistica.capacidad_ruta(mundo, ruta))
	if cantidad > capacidad + 1e-9:
		return mal("La ruta solo puede llevar {n} por turno.", n=round(capacidad, 1))
	enviado = logistica.enviar(mundo, ruta, origen, destino, recurso, cantidad)
	return bien("Se envían {n} de {recurso} de {origen} a {destino}.", n=round(enviado, 1), recurso=nombre_recurso(mundo, recurso), origen=origen.nombre, destino=destino.nombre)


ORDENES = {
	"fijar_impuestos": _fijar_impuestos,
	"fijar_gasto": _fijar_gasto,
	"pedir_credito": _pedir_credito,
	"devolver_deuda": _devolver_deuda,
	"fijar_prioridad": _fijar_prioridad,
	"comerciar_interno": _comerciar_interno,
}


# --- Consultas ------------------------------------------------------------------------

def explicar_causa(mundo: Mundo, codigo: str) -> tuple[str, dict[str, Any]]:
	"""Convierte un código de causa en una frase (plantilla y huecos)."""
	clase, _sep, detalle = codigo.partition(":")
	recurso = nombre_recurso(mundo, detalle) if detalle else ""
	frases = {
		"": ("Funciona a pleno rendimiento.", {}),
		"trabajadores": ("Faltan trabajadores.", {}),
		"energia": ("La red eléctrica no da energía suficiente.", {}),
		"condicion": ("Está en mal estado y necesita reparación.", {}),
		"productividad": ("Tiene a toda su gente, pero rinde poco: el suelo está agotado o una crisis lo castiga.", {}),
		"apagado": ("Está apagado.", {}),
		"sin_demanda": ("Está parado porque el almacén ya guarda de sobra lo que fabrica; volverá a trabajar cuando se le dé salida.", {}),
		"protegido": ("La región es un espacio protegido: no se explota su entorno.", {}),
		"entradas": ("Falta {recurso} para trabajar.", {"recurso": recurso}),
		"yacimiento": ("El yacimiento de {recurso} está agotado o no existe aquí.", {"recurso": recurso}),
		"sin_existencias": ("El consumo supera lo que hay en el almacén.", {}),
		"almacen_lleno": ("El almacén está lleno y el sobrante se pierde.", {}),
		"red_insuficiente": ("Se genera menos energía de la que se pide.", {}),
		"ruta_interrumpida": ("La ruta de suministro está interrumpida.", {}),
		"sin_ruta": ("No llega ninguna ruta de suministro.", {}),
	}
	return frases.get(clase, ("Causa desconocida: {codigo}.", {"codigo": codigo}))


def balance_global(mundo: Mundo) -> dict[str, dict[str, float]]:
	"""Auditoría: existencias (almacenes y mercancía en tránsito) y flujos del turno, recurso a recurso.

	Entre dos llamadas separadas por un turno debe cumplirse, para cada recurso almacenable:
	``existencias + en_transito`` final = inicial + producido - consumido - perdido, y además
	exportado - importado = variación de lo que está en tránsito.
	"""
	balance: dict[str, dict[str, float]] = {}

	def fila(recurso: str) -> dict[str, float]:
		return balance.setdefault(recurso, {"existencias": 0.0, "en_transito": 0.0, "producido": 0.0, "consumido": 0.0, "importado": 0.0, "exportado": 0.0, "perdido": 0.0})

	for asentamiento in mundo.partida.asentamientos.values():
		for recurso, cantidad in asentamiento.inventario.items():
			fila(recurso)["existencias"] += cantidad
		for recurso, flujo in asentamiento.flujos.items():
			for concepto, cantidad in flujo.items():
				if concepto in fila(recurso):
					fila(recurso)[concepto] += cantidad
	for ruta in mundo.partida.rutas.values():
		for envio in ruta.en_transito:
			fila(str(envio["recurso"]))["en_transito"] += float(envio["cantidad"])
	return dict(sorted(balance.items()))


def tabla_economica(mundo: Mundo, id_faccion: str) -> list[dict[str, Any]]:
	"""Una fila por recurso con existencias y flujos de toda la facción, lista para una tabla navegable."""
	filas: dict[str, dict[str, Any]] = {}
	lugares = mundo.partida.asentamientos_de(id_faccion)
	for asentamiento in lugares:
		claves = set(asentamiento.inventario) | set(asentamiento.flujos) | set(asentamiento.carencias)
		for recurso in claves:
			fila = filas.setdefault(recurso, {"recurso": recurso, "nombre": nombre_recurso(mundo, recurso),
				"categoria": mundo.contenido.de("recursos").get(recurso, {}).get("categoria", ""), "existencias": 0.0, "producido": 0.0,
				"consumido": 0.0, "importado": 0.0, "exportado": 0.0, "perdido": 0.0, "carencia": 0.0, "_precio": 0.0, "_peso": 0.0})
			fila["existencias"] += asentamiento.inventario.get(recurso, 0.0)
			for concepto in ("producido", "consumido", "importado", "exportado", "perdido"):
				fila[concepto] += asentamiento.flujos.get(recurso, {}).get(concepto, 0.0)
			fila["carencia"] += asentamiento.carencias.get(recurso, 0.0)
			peso = max(1.0, asentamiento.cohortes.total())
			fila["_precio"] += asentamiento.precios.get(recurso, valor_base(mundo, recurso)) * peso
			fila["_peso"] += peso
	resultado: list[dict[str, Any]] = []
	for recurso in sorted(filas):
		fila = filas[recurso]
		fila["saldo"] = fila["producido"] + fila["importado"] - fila["consumido"] - fila["exportado"] - fila["perdido"]
		fila["precio"] = fila.pop("_precio") / max(1.0, fila.pop("_peso"))
		fila["turnos_de_reserva"] = fila["existencias"] / fila["consumido"] if fila["consumido"] > 0 else -1.0
		resultado.append(fila)
	return resultado


def mercado(mundo: Mundo, id_asentamiento: str) -> list[dict[str, Any]]:
	"""Precios, existencias y flujos de cada recurso en un asentamiento."""
	asentamiento = mundo.partida.asentamientos.get(id_asentamiento)
	if asentamiento is None:
		return []
	filas: list[dict[str, Any]] = []
	for recurso in sorted(set(asentamiento.inventario) | set(asentamiento.flujos) | set(asentamiento.carencias)):
		flujo = asentamiento.flujos.get(recurso, {})
		base = valor_base(mundo, recurso)
		filas.append({"recurso": recurso, "nombre": nombre_recurso(mundo, recurso), "existencias": asentamiento.inventario.get(recurso, 0.0),
			"precio": asentamiento.precios.get(recurso, base), "valor_base": base, "producido": flujo.get("producido", 0.0),
			"consumido": flujo.get("consumido", 0.0), "importado": flujo.get("importado", 0.0), "exportado": flujo.get("exportado", 0.0),
			"perdido": flujo.get("perdido", 0.0), "carencia": asentamiento.carencias.get(recurso, 0.0), "causa": asentamiento.causas.get(recurso, "")})
	return filas


def mercado_regional(mundo: Mundo, id_faccion: str, cuerpo: str) -> list[dict[str, Any]]:
	"""Precio medio, mínimo y máximo de cada recurso entre los asentamientos de la facción en un mundo."""
	lugares = [a for a in mundo.partida.asentamientos_de(id_faccion) if a.cuerpo == cuerpo]
	recursos: set[str] = set()
	for asentamiento in lugares:
		recursos |= set(asentamiento.precios)
	filas: list[dict[str, Any]] = []
	for recurso in sorted(recursos):
		precios = [(a.precios.get(recurso, valor_base(mundo, recurso)), a.nombre) for a in lugares]
		minimo = min(precios)
		maximo = max(precios)
		filas.append({"recurso": recurso, "nombre": nombre_recurso(mundo, recurso), "medio": sum(pr for pr, _n in precios) / len(precios),
			"minimo": minimo[0], "donde_minimo": minimo[1], "maximo": maximo[0], "donde_maximo": maximo[1],
			"existencias": sum(a.inventario.get(recurso, 0.0) for a in lugares)})
	return filas


def explicar_deficit(mundo: Mundo, id_asentamiento: str, recurso: str) -> dict[str, Any]:
	"""Origen de un déficit y herramientas para corregirlo, como frases (plantilla y huecos)."""
	asentamiento = mundo.partida.asentamientos.get(id_asentamiento)
	if asentamiento is None:
		return {"deficit": 0.0, "origen": [], "herramientas": []}
	catalogo = mundo.contenido.de("edificios")
	faccion = POB.faccion_de(mundo, asentamiento)
	nombre = nombre_recurso(mundo, recurso)
	flujo = asentamiento.flujos.get(recurso, {})
	entra = flujo.get("producido", 0.0) + flujo.get("importado", 0.0)
	sale = flujo.get("consumido", 0.0) + flujo.get("exportado", 0.0) + flujo.get("perdido", 0.0)
	carencia = asentamiento.carencias.get(recurso, 0.0)
	origen: list[tuple[str, dict[str, Any]]] = [
		("En {lugar} entran {entra} de {recurso} por turno (producción {producido}, llegadas {importado}) y salen {sale} (consumo {consumido}, envíos {exportado}, mermas {perdido}).",
			{"lugar": asentamiento.nombre, "recurso": nombre, "entra": round(entra, 1), "sale": round(sale, 1), "producido": round(flujo.get("producido", 0.0), 1),
			"importado": round(flujo.get("importado", 0.0), 1), "consumido": round(flujo.get("consumido", 0.0), 1), "exportado": round(flujo.get("exportado", 0.0), 1),
			"perdido": round(flujo.get("perdido", 0.0), 1)}),
	]
	if carencia > 0.0:
		origen.append(("Quedan sin cubrir {n} de {recurso} por turno.", {"n": round(carencia, 1), "recurso": nombre}))
	if recurso in asentamiento.causas:
		origen.append(explicar_causa(mundo, asentamiento.causas[recurso]))
	herramientas: list[tuple[str, dict[str, Any]]] = []
	productores = [i for i in sorted(asentamiento.edificios) if recurso in catalogo.get(i, {}).get("salidas", {})]
	for identificador in productores:
		edificado = asentamiento.edificios[identificador]
		if edificado.rendimiento < 0.98:
			plantilla, huecos = explicar_causa(mundo, edificado.causa)
			origen.append(("{edificio} rinde al {n} por ciento. " + plantilla, {"edificio": catalogo[identificador].get("nombre", identificador), "n": int(edificado.rendimiento * 100), **huecos}))
			if edificado.causa == "trabajadores":
				herramientas.append(("Sube la prioridad de trabajo de {edificio}.", {"edificio": catalogo[identificador].get("nombre", identificador)}))
			elif edificado.causa == "condicion":
				herramientas.append(("Repara {edificio}.", {"edificio": catalogo[identificador].get("nombre", identificador)}))
	if not productores:
		origen.append(("Aquí no hay ningún edificio que produzca {recurso}.", {"recurso": nombre}))
	if faccion is not None:
		construibles = [catalogo[i].get("nombre", i) for i in sorted(catalogo) if recurso in catalogo[i].get("salidas", {}) and _puede_edificar(mundo, faccion, i)]
		if construibles:
			herramientas.append(("Construye más edificios que lo produzcan: {lista}.", {"lista": ", ".join(construibles[:4])}))
		otros = [a for a in mundo.partida.asentamientos_de(faccion.id) if a.id != asentamiento.id and a.inventario.get(recurso, 0.0) > 0.0]
		if otros:
			mejor = max(otros, key=lambda a: (a.inventario.get(recurso, 0.0), a.id))
			herramientas.append(("{lugar} tiene {n} de {recurso}: crea una ruta o envíalo.", {"lugar": mejor.nombre, "n": round(mejor.inventario.get(recurso, 0.0), 1), "recurso": nombre}))
	interrumpidas = [r for r in mundo.partida.rutas.values() if r.activa and r.interrumpida_por and asentamiento.id in (r.origen, r.destino)]
	if interrumpidas:
		herramientas.append(("Restablece las rutas interrumpidas que llegan a {lugar}.", {"lugar": asentamiento.nombre}))
	sustitutos = [nombre_recurso(mundo, s) for s, d in sorted(mundo.contenido.de("recursos").items()) if recurso in d.get("sustituye_a", [])]
	if sustitutos:
		herramientas.append(("Se puede sustituir por: {lista}.", {"lista": ", ".join(sustitutos)}))
	if flujo.get("exportado", 0.0) > 0.0:
		herramientas.append(("Reduce los envíos de {recurso} a otros lugares.", {"recurso": nombre}))
	return {"deficit": carencia if carencia > 0.0 else max(0.0, sale - entra), "origen": origen, "herramientas": herramientas}


def reparto_trabajo(mundo: Mundo, id_asentamiento: str) -> list[dict[str, Any]]:
	"""Cómo quedó repartido el trabajo en el último turno, edificio a edificio."""
	asentamiento = mundo.partida.asentamientos.get(id_asentamiento)
	if asentamiento is None:
		return []
	catalogo = mundo.contenido.de("edificios")
	filas: list[dict[str, Any]] = []
	for identificador in sorted(asentamiento.edificios):
		edificado = asentamiento.edificios[identificador]
		datos = catalogo.get(identificador, {})
		categoria = str(datos.get("categoria", ""))
		filas.append({"clave": identificador, "nombre": datos.get("nombre", identificador), "categoria": categoria, "cantidad": edificado.cantidad,
			"trabajadores": edificado.trabajadores, "plantilla": float(datos.get("trabajadores", 0.0)) * edificado.cantidad,
			"prioridad": _prioridad(asentamiento, identificador, categoria, PRIORIDAD_CATEGORIA.get(categoria, 3)),
			"rendimiento": edificado.rendimiento, "causa": edificado.causa, "activo": edificado.activo})
	filas.append({"clave": "construccion", "nombre": "Obras", "categoria": "", "cantidad": len(asentamiento.obras), "trabajadores": asentamiento.mano_obras,
		"plantilla": sum(mano_por_obra(mundo, o) for o in asentamiento.obras), "prioridad": _prioridad(asentamiento, "construccion", "", PRIORIDAD_OBRAS),
		"rendimiento": 1.0, "causa": "", "activo": True})
	return filas


def finanzas(mundo: Mundo, id_faccion: str) -> dict[str, Any]:
	"""Estado de la hacienda de una facción."""
	faccion = mundo.partida.facciones.get(id_faccion)
	if faccion is None:
		return {}
	ingresos = sum(faccion.ingresos_ultimo.values())
	gastos = sum(v for k, v in faccion.gastos_ultimo.items() if k != "emitido")
	sectores = faccion.banderas.get("sectores", {})
	return {"tesoro": faccion.tesoro, "deuda": faccion.deuda, "inflacion": faccion.inflacion, "impuestos": faccion.impuestos,
		"ingresos": dict(faccion.ingresos_ultimo), "gastos": dict(faccion.gastos_ultimo), "saldo": ingresos - gastos,
		"produccion": float(faccion.banderas.get("pib", 0.0)), "limite_credito": limite_credito(mundo, faccion),
		"gasto": {partida: float(faccion.gasto.get(partida, 0.0)) for partida in PARTIDAS},
		"nivel_gasto": {partida: nivel_gasto(mundo, faccion, partida) for partida in PARTIDAS},
		"capital_privado": float(sectores.get("privado", 0.0)), "capital_cooperativo": float(sectores.get("cooperativo", 0.0)),
		"inversiones": list(sectores.get("historial", []))}


def conocimiento_producido(mundo: Mundo, id_faccion: str) -> float:
	"""Conocimiento generado este turno por los edificios de ciencia de la facción (lo usa «tecnologia»)."""
	return sum(a.flujos.get("conocimiento", {}).get("producido", 0.0) for a in mundo.partida.asentamientos_de(id_faccion))
