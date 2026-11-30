"""Ingeniería espacial: diseños por componentes y astilleros.

Un diseño (``estado.Diseno``) es una lista de componentes. ``evaluar`` calcula sus cifras y
explica cada problema con números («faltan 40 de potencia»), para que se pueda corregir sin
ver ningún gráfico. Desbloquear una tecnología **no crea naves**: hay que diseñarlas y
construirlas en un astillero, que gasta materiales reales del asentamiento turno a turno.

Modos de física (``config.modo_fisica``), claramente distintos:

- ``clasica``: cuenta el delta-v (ecuación del cohete), la aceleración, las ventanas de
  transferencia y los retardos. Es una aproximación jugable, no una simulación validada.
- ``simplificada``: mismo cálculo de delta-v pero con requisitos rebajados y sin ventanas.
- ``ficcion``: como la simplificada, y además admite componentes especulativos
  (``fisica: "ficcion"``), como el motor de curvatura. El viaje superlumínico exige ``config.ftl``.

Convenio de los componentes: ``potencia`` positiva genera y negativa consume; ``calor``
positivo calienta y negativo disipa. Atributos leídos (``atributos``): volumen_casco,
disipacion, integridad, estacion, aterriza, empuje (kN), ve (km/s), dv_gratis, crucero_c,
ftl (años luz por año), intergalactico, solo_ligera, capacidad_combustible, sensores,
comunicaciones, repetidor, instantaneo, soporte, viveres, reciclado, hibernacion,
capacidad_carga, pasajeros, mineria, limpieza, defensa, reentrada, antibasura,
antirradiacion, relativista, ciencia, ataque, colonos, kit_colonia, kit_biosfera, habitat.

Efecto de edificio que lee este módulo: ``capacidad_astillero``. Cada unidad monta
``toneladas_por_capacidad_astillero`` toneladas de nave por turno (un astillero orbital vale 1
y un dique intergaláctico, 100). Un asentamiento con astillero monta sus naves ya en órbita.

Claves de ``Diseno.cifras``: masa_seca, masa_total, combustible, volumen_usado,
volumen_casco, potencia_generada, potencia_pedida, calor_generado, disipacion, empuje,
delta_v, aceleracion, crucero_c, ftl, intergalactico, alcance_ambito (0 ninguno, 1 órbita,
2 sistema, 3 galaxia, 4 universo), tripulacion, personas, soporte, autonomia, carga,
pasajeros, colonos, kits, mineria, limpieza, sensores, comunicaciones, ciencia, ataque,
defensa, integridad, coste_valor, mantenimiento, estacion, aterriza, reentrada, antibasura,
antirradiacion, relativista, hibernacion, habitat, solo_ligera, instantaneo, repetidor, velocidad.
"""

from __future__ import annotations

import math
from typing import Any

from .. import comun
from .. import espacio_comun as EC
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)

SUMABLES = ("sensores", "comunicaciones", "soporte", "viveres", "capacidad_carga", "pasajeros", "mineria", "limpieza", "defensa",
	"ciencia", "ataque", "colonos", "kit_colonia", "kit_biosfera", "habitat", "capacidad_combustible", "empuje", "dv_gratis")
MARCAS = ("estacion", "aterriza", "reentrada", "antibasura", "antirradiacion", "relativista", "hibernacion", "solo_ligera", "instantaneo", "repetidor", "intergalactico")
PROPOSITOS = ("satelite", "sonda", "tripulada", "transporte", "colonizadora", "minera", "militar", "estacion", "generacional", "exploracion")


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	return mundo.ajuste("ingenieria", clave, de_serie)


# --- Disponibilidad -----------------------------------------------------------------

def _motivos_componente(mundo: Mundo, faccion: E.Faccion, componente: dict[str, Any], minimo: str = E.TEC_PROTOTIPO) -> list[dict[str, Any]]:
	"""Por qué una facción no puede usar un componente (lista vacía si puede)."""
	motivos: list[dict[str, Any]] = []
	config = mundo.partida.config
	if componente.get("fisica") == "ficcion" and config.modo_fisica != "ficcion":
		motivos.append(EC.nota("Es un componente especulativo: solo existe en el modo de física de ciencia ficción."))
	if componente.get("atributos", {}).get("ftl") and not config.ftl:
		motivos.append(EC.nota("El viaje más rápido que la luz está desactivado en esta partida."))
	faltan = EC.tecs_que_faltan(mundo, faccion, componente.get("requiere_tec", []), minimo)
	if faltan:
		motivos.append(EC.nota("Falta la tecnología: {tecs}.", tecs=", ".join(faltan)))
	return motivos


def componentes_disponibles(mundo: Mundo, faccion: E.Faccion, tipo: str = "") -> list[dict[str, Any]]:
	"""Todos los componentes (o los de un tipo) con su disponibilidad y lo que falta."""
	lista: list[dict[str, Any]] = []
	for identificador in sorted(mundo.contenido.de("componentes")):
		componente = mundo.contenido.de("componentes")[identificador]
		if tipo and componente["tipo"] != tipo:
			continue
		motivos = _motivos_componente(mundo, faccion, componente)
		lista.append({"id": identificador, "nombre": componente["nombre"], "tipo": componente["tipo"], "disponible": not motivos,
			"motivos": motivos, "masa": componente["masa"], "volumen": componente.get("volumen", 0.0), "potencia": componente.get("potencia", 0.0),
			"calor": componente.get("calor", 0.0), "coste": componente.get("coste", {}), "atributos": componente.get("atributos", {}),
			"especulativo": componente.get("fisica") == "ficcion", "descripcion": componente.get("descripcion", "")})
	return lista


# --- Evaluación ---------------------------------------------------------------------

def evaluar(mundo: Mundo, faccion: E.Faccion, componentes: dict[str, int], proposito: str = "") -> dict[str, Any]:
	"""Calcula las cifras de un diseño y explica sus problemas y avisos.

	Devuelve ``{"cifras", "problemas", "avisos", "valido", "coste", "en_serie"}``. Los
	problemas impiden construir; los avisos solo informan. ``en_serie`` indica si todas las
	tecnologías están ya en producción industrial (si no, solo se pueden hacer prototipos).
	"""
	catalogo = mundo.contenido.de("componentes")
	problemas: list[dict[str, Any]] = []
	avisos: list[dict[str, Any]] = []
	cifras: dict[str, float] = dict.fromkeys(SUMABLES + MARCAS, 0.0)
	coste: dict[str, float] = {}
	masa = volumen = generada = pedida = calor = disipacion = tripulacion = 0.0
	cascos = 0
	volumen_casco = integridad = reciclado = crucero = ftl = 0.0
	motores: list[tuple[float, float]] = []
	tipos: set[str] = set()
	en_serie = True
	for identificador in sorted(componentes):
		cantidad = int(componentes[identificador])
		if cantidad <= 0:
			continue
		componente = catalogo.get(identificador)
		if componente is None:
			problemas.append(EC.nota("El componente {id} no existe.", id=identificador))
			continue
		for motivo in _motivos_componente(mundo, faccion, componente):
			# La plantilla sigue siendo traducible: se antepone el nombre del componente como hueco.
			problemas.append(EC.nota("{componente}: " + motivo["texto"], componente=componente["nombre"], **motivo["huecos"]))
		if EC.tecs_que_faltan(mundo, faccion, componente.get("requiere_tec", []), E.TEC_PRODUCCION):
			en_serie = False
		atributos = componente.get("atributos", {})
		tipos.add(componente["tipo"])
		masa += componente["masa"] * cantidad
		tripulacion += componente.get("tripulacion", 0.0) * cantidad
		potencia = componente.get("potencia", 0.0) * cantidad
		generada += max(0.0, potencia)
		pedida += max(0.0, -potencia)
		calor_c = componente.get("calor", 0.0) * cantidad
		calor += max(0.0, calor_c)
		disipacion += max(0.0, -calor_c)
		for recurso, unidades in componente.get("coste", {}).items():
			coste[recurso] = coste.get(recurso, 0.0) + unidades * cantidad
		if componente["tipo"] == "casco":
			cascos += cantidad
			volumen_casco += atributos.get("volumen_casco", 0.0) * cantidad
			disipacion += atributos.get("disipacion", 0.0) * cantidad
			integridad += atributos.get("integridad", 0.0) * cantidad
		else:
			volumen += componente.get("volumen", 0.0) * cantidad
		for clave in SUMABLES:
			cifras[clave] += atributos.get(clave, 0.0) * cantidad
		for clave in MARCAS:
			cifras[clave] = max(cifras[clave], float(atributos.get(clave, 0.0)))
		reciclado = max(reciclado, float(atributos.get("reciclado", 0.0)))
		crucero = max(crucero, float(atributos.get("crucero_c", 0.0)))
		ftl = max(ftl, float(atributos.get("ftl", 0.0)))
		if componente["tipo"] == "propulsion" and atributos.get("empuje", 0.0) > 0:
			motores.append((atributos["empuje"] * cantidad, float(atributos.get("ve", 0.0))))

	es_estacion = proposito == "estacion" or cifras["estacion"] > 0
	if cascos == 0:
		problemas.append(EC.nota("Falta el casco: todo diseño necesita exactamente uno."))
	elif cascos > 1:
		problemas.append(EC.nota("Hay {n} cascos y solo puede haber uno.", n=cascos))
	if volumen > volumen_casco + 1e-9 and cascos:
		problemas.append(EC.nota("No cabe: los componentes ocupan {usado} de volumen y el casco ofrece {casco}. Quita componentes o elige un casco mayor.", usado=round(volumen, 1), casco=round(volumen_casco, 1)))
	if pedida > generada + 1e-9:
		problemas.append(EC.nota("Falta potencia: los componentes piden {pedida} y los generadores dan {generada}. Añade energía o quita consumidores.", pedida=round(pedida, 1), generada=round(generada, 1)))
	if calor > disipacion + 1e-9:
		problemas.append(EC.nota("Se sobrecalienta: genera {calor} de calor y solo disipa {disipacion}. Añade radiadores.", calor=round(calor, 1), disipacion=round(disipacion, 1)))
	if "propulsion" not in tipos and not es_estacion:
		problemas.append(EC.nota("No tiene propulsión: solo las estaciones pueden prescindir de ella."))

	# Ecuación del cohete: delta-v = velocidad de escape por el logaritmo de la relación de masas.
	propelente = cifras["capacidad_combustible"]
	empuje = cifras["empuje"]
	ve_media = sum(e * v for e, v in motores) / empuje if empuje > 0 else 0.0
	delta_v = cifras["dv_gratis"]
	if masa > 0 and propelente > 0 and ve_media > 0:
		delta_v += ve_media * math.log((masa + propelente) / masa)
	if motores and propelente <= 0 and cifras["dv_gratis"] <= 0:
		problemas.append(EC.nota("Tiene motores pero ningún depósito de propelente."))
	if cifras["solo_ligera"] and masa > 1.0:
		problemas.append(EC.nota("La vela láser solo empuja naves de menos de una tonelada y esta pesa {masa}.", masa=round(masa, 2)))
	masa_total = masa + propelente
	aceleracion = empuje / masa_total / 9.81 if masa_total > 0 else 0.0

	personas = tripulacion + cifras["pasajeros"] + cifras["colonos"]
	if personas > cifras["soporte"] + 1e-9:
		problemas.append(EC.nota("Soporte vital insuficiente: van {personas} personas y el soporte mantiene a {soporte}.", personas=round(personas), soporte=round(cifras["soporte"])))
	if personas > 0:
		consumo = personas * (1.0 - min(reciclado, 0.9995))
		autonomia = cifras["viveres"] / consumo if consumo > 0 else 9999.0
		if cifras["hibernacion"]:
			autonomia *= 10.0
	else:
		autonomia = 9999.0
	if tripulacion <= 0 and cifras["comunicaciones"] <= 0 and cascos:
		problemas.append(EC.nota("Es una nave sin tripulación y sin comunicaciones: nadie podría dirigirla."))
	if proposito == "colonizadora" and cifras["colonos"] <= 0:
		problemas.append(EC.nota("Una nave colonizadora necesita al menos un módulo de colonización."))
	if proposito == "minera" and cifras["mineria"] <= 0:
		problemas.append(EC.nota("Una nave minera necesita equipo minero."))
	if proposito in ("sonda", "exploracion", "satelite") and cifras["sensores"] <= 0 and cifras["comunicaciones"] <= 0:
		problemas.append(EC.nota("No lleva sensores ni comunicaciones: no serviría para observar ni para enlazar."))
	if proposito == "militar" and cifras["ataque"] <= 0:
		avisos.append(EC.nota("No lleva armamento."))
	if personas > 0 and autonomia < 2:
		avisos.append(EC.nota("La autonomía es de solo {turnos} turnos: añade víveres o reciclaje para viajes largos.", turnos=round(autonomia, 1)))
	if personas > 0 and not cifras["reentrada"] and not cifras["aterriza"] and not es_estacion:
		avisos.append(EC.nota("No lleva escudo térmico: no puede volver a la superficie de un mundo con atmósfera."))

	ftl_util = ftl if mundo.partida.config.ftl else 0.0
	alcance = 0.0
	if cascos:
		alcance = 1.0
		if delta_v >= float(mundo.ajuste("misiones", "dv_base_sistema", 3.0)) and not es_estacion:
			alcance = 2.0
		if (crucero > 0 or ftl_util > 0) and not es_estacion:
			alcance = 3.0
		if cifras["intergalactico"] and not es_estacion:
			alcance = 4.0
	valor = EC.valor_de(mundo, coste)
	cifras.update({"masa_seca": masa, "masa_total": masa_total, "combustible": propelente, "volumen_usado": volumen, "volumen_casco": volumen_casco,
		"potencia_generada": generada, "potencia_pedida": pedida, "calor_generado": calor, "disipacion": disipacion, "delta_v": delta_v,
		"aceleracion": aceleracion, "crucero_c": crucero, "ftl": ftl_util, "alcance_ambito": alcance, "tripulacion": tripulacion, "personas": personas,
		"autonomia": autonomia, "carga": cifras["capacidad_carga"], "kits": cifras["kit_colonia"], "integridad": integridad, "coste_valor": valor,
		"mantenimiento": valor * float(_aj(mundo, "mantenimiento_fraccion", 0.02)), "estacion": 1.0 if es_estacion else 0.0,
		"velocidad": ftl_util if ftl_util > 0 else crucero})
	return {"cifras": cifras, "problemas": problemas, "avisos": avisos, "valido": not problemas, "coste": coste, "en_serie": en_serie}


def _aplicar(diseno: E.Diseno, informe: dict[str, Any]) -> None:
	"""Guarda en el diseño el resultado de una evaluación."""
	diseno.cifras = informe["cifras"]
	diseno.valido = informe["valido"]
	diseno.problemas = [p["texto"] for p in informe["problemas"]]
	diseno.detalle = [{"clase": "problema", **p} for p in informe["problemas"]] + [{"clase": "aviso", **a} for a in informe["avisos"]]
	diseno.coste = informe["coste"]


def ficha_diseno(mundo: Mundo, diseno_id: str) -> dict[str, Any]:
	"""Ficha completa de un diseño para leerla o compararla."""
	diseno = mundo.partida.disenos[diseno_id]
	catalogo = mundo.contenido.de("componentes")
	return {"id": diseno.id, "nombre": diseno.nombre, "proposito": diseno.proposito, "valido": diseno.valido, "retirado": diseno.retirado,
		"prototipo_hecho": diseno.prototipo_hecho, "cifras": dict(diseno.cifras), "coste": dict(diseno.coste), "detalle": list(diseno.detalle),
		"componentes": [{"id": c, "nombre": catalogo.get(c, {}).get("nombre", c), "cantidad": n, "tipo": catalogo.get(c, {}).get("tipo", "")} for c, n in sorted(diseno.componentes.items())],
		"unidades": sum(n.cantidad for n in mundo.partida.naves.values() if n.diseno == diseno_id)}


def comparar_disenos(mundo: Mundo, ids: list[str], claves: tuple[str, ...] = ("masa_total", "delta_v", "aceleracion", "autonomia", "carga", "pasajeros", "colonos", "sensores", "ataque", "defensa", "coste_valor")) -> dict[str, Any]:
	"""Tabla comparativa: una fila por cifra y una columna por diseño."""
	disenos = [mundo.partida.disenos[i] for i in ids if i in mundo.partida.disenos]
	return {"columnas": [d.nombre for d in disenos], "filas": [{"clave": clave, "valores": [d.cifras.get(clave, 0.0) for d in disenos]} for clave in claves]}


# --- Plantillas ------------------------------------------------------------------------

# Qué lleva cada clase de nave (sin casco, energía ni depósitos, que se calculan) y qué delta-v busca.
_RECETAS: dict[str, tuple[list[tuple[str, int]], float]] = {
	"satelite": ([("comunicaciones", 1), ("sensores", 1), ("propulsion", 1)], 1.0),
	"sonda": ([("comunicaciones", 1), ("sensores", 1), ("ciencia", 1), ("propulsion", 1)], 12.0),
	"tripulada": ([("comunicaciones", 1), ("soporte_vital", 1), ("proteccion", 1), ("propulsion", 1)], 6.0),
	"exploracion": ([("comunicaciones", 1), ("sensores", 1), ("ciencia", 1), ("soporte_vital", 1), ("propulsion", 1)], 12.0),
	"transporte": ([("comunicaciones", 1), ("carga", 2), ("propulsion", 1)], 12.0),
	"colonizadora": ([("comunicaciones", 1), ("colonizacion", 1), ("soporte_vital", 1), ("carga", 1), ("propulsion", 1)], 12.0),
	"minera": ([("comunicaciones", 1), ("carga", 1), ("soporte_vital", 1), ("propulsion", 1)], 14.0),
	"militar": ([("comunicaciones", 1), ("sensores", 1), ("armamento", 2), ("proteccion", 1), ("soporte_vital", 1), ("propulsion", 1)], 12.0),
	"estacion": ([("comunicaciones", 1), ("habitat", 2), ("ciencia", 1)], 0.0),
	"generacional": ([("comunicaciones", 1), ("habitat", 1), ("colonizacion", 1), ("propulsion", 2)], 20.0),
}


def plantillas(mundo: Mundo, faccion: E.Faccion, proposito: str) -> list[dict[str, Any]]:
	"""Diseños sugeridos y válidos con lo que la facción tiene, para no obligar a microgestionar.

	Monta hasta tres variantes (la más avanzada, una intermedia y una más modesta): elige
	los componentes de cada clase, añade la energía, los radiadores y el soporte que hagan
	falta, busca el casco más pequeño en el que quepa y carga depósitos hasta el delta-v que
	suele pedir ese propósito. Solo devuelve las que salen válidas, ya evaluadas.
	"""
	if proposito not in _RECETAS:
		return []
	receta, dv_objetivo = _RECETAS[proposito]
	tecnologias = mundo.contenido.de("tecnologias")
	por_tipo: dict[str, list[dict[str, Any]]] = {}
	for componente in componentes_disponibles(mundo, faccion):
		if componente["disponible"]:
			requeridas = mundo.contenido.de("componentes")[componente["id"]].get("requiere_tec", [])
			componente["nivel"] = max((mundo.orden_era(tecnologias.get(t, {}).get("era", "contemporanea")) for t in requeridas), default=0)
			componente["valor"] = EC.valor_de(mundo, componente["coste"])
			por_tipo.setdefault(componente["tipo"], []).append(componente)
	ligera = proposito == "satelite"
	filtros = {
		"carga": (lambda c: bool(c["atributos"].get("mineria"))) if proposito == "minera" else (lambda c: bool(c["atributos"].get("capacidad_carga")) and not c["atributos"].get("mineria")),
		"proteccion": lambda c: c["calor"] >= 0 and (proposito == "militar" or bool(c["atributos"].get("reentrada"))),
		"propulsion": lambda c: not c["atributos"].get("solo_ligera") and not c["atributos"].get("intergalactico") and (c["atributos"].get("empuje", 0) < 100) == ligera,
		"soporte_vital": lambda c: bool(c["atributos"].get("soporte")),
		"comunicaciones": lambda c: not c["atributos"].get("instantaneo"),
	}
	cascos = sorted((c for c in por_tipo.get("casco", []) if bool(c["atributos"].get("estacion")) == (proposito == "estacion")), key=lambda c: (c["atributos"].get("volumen_casco", 0.0), c["id"]))
	depositos = sorted(por_tipo.get("combustible", []), key=lambda c: (c["atributos"].get("capacidad_combustible", 0.0), c["id"]))
	sugerencias: list[dict[str, Any]] = []
	# La cuarta variante solo existe para las naves generacionales: un arca con motores capaces de cruzar
	# entre galaxias, si la facción sabe hacerlos. Sin ella nadie podría diseñar una sin montarla pieza a pieza.
	for puesto in (0, 1, 2, 3):
		if puesto == 3 and proposito != "generacional":
			continue
		filtros_variante = dict(filtros)
		if puesto == 3:
			filtros_variante["propulsion"] = lambda c: bool(c["atributos"].get("intergalactico"))
		base: dict[str, int] = {}
		completa = True
		for tipo, cantidad in receta:
			candidatos = sorted((c for c in por_tipo.get(tipo, []) if filtros_variante.get(tipo, lambda c: True)(c)), key=lambda c: (-c["nivel"], -c["valor"], c["id"]))
			if not candidatos:
				if tipo in ("propulsion", "colonizacion", "habitat", "comunicaciones"):
					completa = False
					break
				continue
			elegido = candidatos[0 if puesto == 3 else min(puesto, len(candidatos) - 1)]
			base[elegido["id"]] = base.get(elegido["id"], 0) + cantidad
		if not completa:
			continue
		for casco in cascos:
			seleccion = {**base, casco["id"]: 1}
			informe = _ajustar(mundo, faccion, seleccion, proposito, por_tipo)
			if informe["cifras"]["volumen_usado"] > informe["cifras"]["volumen_casco"]:
				continue
			libre = informe["cifras"]["volumen_casco"] - informe["cifras"]["volumen_usado"]
			aptos = [d for d in depositos if 0 < d["volumen"] <= libre]
			if dv_objetivo > 0 and aptos:
				# El depósito mayor del que quepan al menos dos: así se puede afinar el delta-v.
				deposito = max((d for d in aptos if d["volumen"] * 2 <= libre), key=lambda d: d["atributos"]["capacidad_combustible"], default=aptos[0])
				for _ in range(12):
					if informe["cifras"]["delta_v"] >= dv_objetivo or informe["cifras"]["volumen_usado"] + deposito["volumen"] > informe["cifras"]["volumen_casco"]:
						break
					seleccion[deposito["id"]] = seleccion.get(deposito["id"], 0) + 1
					informe = _ajustar(mundo, faccion, seleccion, proposito, por_tipo)
			# Una plantilla con gente a bordo y sin víveres no sirve para ningún viaje: no se propone.
			sin_viveres = informe["cifras"].get("personas", 0.0) > 0 and informe["cifras"].get("autonomia", 0.0) < 2 and proposito != "estacion"
			if informe["valido"] and not sin_viveres:
				if not any(s["componentes"] == seleccion for s in sugerencias):
					sugerencias.append({"componentes": dict(seleccion), "cifras": informe["cifras"], "coste": informe["coste"], "avisos": informe["avisos"]})
				break
	return sugerencias


def _el_justo(candidatos: list[dict[str, Any]], clave: Any, falta: float) -> dict[str, Any]:
	"""El componente más pequeño que cubre lo que falta o, si ninguno llega, el mayor."""
	bastan = [c for c in candidatos if clave(c) >= falta]
	return min(bastan, key=clave) if bastan else max(candidatos, key=clave)


def _ajustar(mundo: Mundo, faccion: E.Faccion, seleccion: dict[str, int], proposito: str, por_tipo: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
	"""Añade generadores, radiadores y soporte vital hasta que el diseño cierre, si es posible."""
	informe = evaluar(mundo, faccion, seleccion, proposito)
	radiadores = [c for c in por_tipo.get("proteccion", []) if c["calor"] < 0]
	generadores = [c for c in por_tipo.get("energia", []) if c["potencia"] > 0]
	soportes = [c for c in por_tipo.get("soporte_vital", []) if c["atributos"].get("soporte")]
	# En física clásica una nave relativista sin escudo deflector no puede hacer el viaje: la plantilla se lo pone.
	deflectores = sorted((c for c in por_tipo.get("proteccion", []) if c["atributos"].get("relativista")), key=lambda c: (c["masa"], c["id"]))
	cifras_iniciales = informe["cifras"]
	if (mundo.partida.config.modo_fisica == "clasica" and deflectores and cifras_iniciales.get("crucero_c", 0.0) > 0.2
			and cifras_iniciales.get("ftl", 0.0) <= 0 and not cifras_iniciales.get("relativista")):
		seleccion[deflectores[0]["id"]] = seleccion.get(deflectores[0]["id"], 0) + 1
		informe = evaluar(mundo, faccion, seleccion, proposito)
	for _ in range(60):
		cifras = informe["cifras"]
		if cifras["potencia_pedida"] > cifras["potencia_generada"] and generadores:
			elegido = _el_justo(generadores, lambda c: c["potencia"], cifras["potencia_pedida"] - cifras["potencia_generada"])
		elif cifras["calor_generado"] > cifras["disipacion"] and radiadores:
			elegido = _el_justo(radiadores, lambda c: -c["calor"], cifras["calor_generado"] - cifras["disipacion"])
		elif cifras["personas"] > cifras["soporte"] and soportes:
			elegido = _el_justo(soportes, lambda c: c["atributos"]["soporte"], cifras["personas"] - cifras["soporte"])
		else:
			break
		seleccion[elegido["id"]] = seleccion.get(elegido["id"], 0) + 1
		informe = evaluar(mundo, faccion, seleccion, proposito)
	return informe


# --- Órdenes de diseño --------------------------------------------------------------------

def _componentes_de(orden: dict[str, Any]) -> dict[str, int]:
	crudos = orden.get("componentes") or {}
	return {str(c): int(n) for c, n in crudos.items() if int(n) > 0}


def _orden_crear_diseno(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``crear_diseno``: nombre, componentes {id: cantidad}, proposito. Se guarda aunque tenga problemas, para poder corregirlo."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	componentes = _componentes_de(orden)
	if not componentes:
		return mal("Un diseño necesita al menos un componente.")
	nombre = str(orden.get("nombre") or "").strip()
	if not nombre:
		return mal("El diseño necesita un nombre.")
	if any(d.faccion == faccion.id and d.nombre == nombre and not d.retirado for d in mundo.partida.disenos.values()):
		return mal("Ya tienes un diseño llamado {nombre}.", nombre=nombre)
	diseno = E.Diseno(id=mundo.partida.nuevo_id("dis"), nombre=nombre, faccion=faccion.id, componentes=componentes, proposito=str(orden.get("proposito", "")))
	_aplicar(diseno, evaluar(mundo, faccion, componentes, diseno.proposito))
	mundo.partida.disenos[diseno.id] = diseno
	if diseno.valido:
		resultado = bien("Diseño {nombre} guardado y válido.", nombre=nombre)
	else:
		resultado = bien("Diseño {nombre} guardado con {n} problemas por resolver.", nombre=nombre, n=len(diseno.problemas))
	resultado.datos = {"diseno": diseno.id, "valido": diseno.valido, "detalle": diseno.detalle}
	return resultado


def _orden_modificar_diseno(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``modificar_diseno``: diseno, componentes. Si ya hay naves construidas, crea una variante nueva."""
	faccion = comun.dueno(orden, mundo)
	diseno = mundo.partida.disenos.get(str(orden.get("diseno")))
	if faccion is None or diseno is None or diseno.faccion != faccion.id:
		return mal("Ese diseño no es tuyo.")
	componentes = _componentes_de(orden)
	if not componentes:
		return mal("Un diseño necesita al menos un componente.")
	if any(n.diseno == diseno.id for n in mundo.partida.naves.values()) or diseno.prototipo_hecho:
		numero = 2
		while any(d.nombre == f"{diseno.nombre} {numero}" and d.faccion == faccion.id for d in mundo.partida.disenos.values()):
			numero += 1
		return _orden_crear_diseno(mundo, {**orden, "nombre": f"{diseno.nombre} {numero}", "proposito": orden.get("proposito", diseno.proposito)})
	diseno.componentes = componentes
	diseno.proposito = str(orden.get("proposito", diseno.proposito))
	_aplicar(diseno, evaluar(mundo, faccion, componentes, diseno.proposito))
	resultado = bien("Diseño {nombre} actualizado. Problemas: {n}.", nombre=diseno.nombre, n=len(diseno.problemas))
	resultado.datos = {"diseno": diseno.id, "valido": diseno.valido, "detalle": diseno.detalle}
	return resultado


def _orden_retirar_diseno(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``retirar_diseno``: diseno. Deja de poder construirse; las naves existentes siguen."""
	faccion = comun.dueno(orden, mundo)
	diseno = mundo.partida.disenos.get(str(orden.get("diseno")))
	if faccion is None or diseno is None or diseno.faccion != faccion.id:
		return mal("Ese diseño no es tuyo.")
	diseno.retirado = True
	# Los pedidos de ese diseño que el astillero aún no ha empezado se cancelan: si no, un pedido parado por un
	# material que ya no se consigue bloquearía el astillero para siempre.
	cancelados = 0
	for cola in mundo.partida.astilleros.values():
		for pedido in list(cola):
			if pedido.get("diseno") == diseno.id and float(pedido.get("progreso", 0.0)) <= 0.0 and not pedido.get("reconvertir"):
				cola.remove(pedido)
				cancelados += 1
	if cancelados:
		return bien("Diseño {nombre} retirado. Las naves ya construidas siguen en servicio y se cancelan {n} pedidos que el astillero no había empezado.", nombre=diseno.nombre, n=cancelados)
	return bien("Diseño {nombre} retirado. Las naves ya construidas siguen en servicio.", nombre=diseno.nombre)


# --- Astilleros ---------------------------------------------------------------------------

def capacidad_astillero(mundo: Mundo, asentamiento: E.Asentamiento) -> float:
	"""Toneladas de nave que el asentamiento puede montar por turno."""
	faccion = mundo.partida.facciones.get(asentamiento.faccion)
	directa = EC.capacidad_edificios(mundo, asentamiento, "capacidad_astillero") * float(_aj(mundo, "toneladas_por_capacidad_astillero", 200))
	if directa <= 0:
		# Tolerancia: si los edificios espaciales no declaran capacidad, cada uno aporta una base.
		directa = EC.edificios_categoria(mundo, asentamiento, "espacial") * float(_aj(mundo, "capacidad_por_edificio_espacial", 20))
	return directa * mundo.factor(faccion, "construccion")


def cola_astillero(mundo: Mundo, asentamiento_id: str) -> list[dict[str, Any]]:
	"""Pedidos del astillero con su avance y el motivo de la parada, si la hay."""
	lista = []
	for pedido in mundo.partida.astilleros.get(asentamiento_id, []):
		diseno = mundo.partida.disenos.get(pedido["diseno"])
		lista.append({**pedido, "nombre": diseno.nombre if diseno else pedido["diseno"]})
	return lista


def _orden_construir_nave(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``construir_nave``: diseno, asentamiento, cantidad. La primera unidad de un diseño es siempre un prototipo."""
	faccion = comun.dueno(orden, mundo)
	diseno = mundo.partida.disenos.get(str(orden.get("diseno")))
	asentamiento = mundo.partida.asentamientos.get(str(orden.get("asentamiento")))
	if faccion is None or diseno is None or diseno.faccion != faccion.id:
		return mal("Ese diseño no es tuyo.")
	if asentamiento is None or asentamiento.faccion != faccion.id or asentamiento.abandonado:
		return mal("Ese asentamiento no es tuyo.")
	if diseno.retirado:
		return mal("El diseño {nombre} está retirado.", nombre=diseno.nombre)
	informe = evaluar(mundo, faccion, diseno.componentes, diseno.proposito)
	_aplicar(diseno, informe)
	if not informe["valido"]:
		resultado = mal("El diseño {nombre} tiene {n} problemas y no se puede construir. Revisa su ficha.", nombre=diseno.nombre, n=len(informe["problemas"]))
		resultado.datos = {"detalle": informe["problemas"]}
		return resultado
	if capacidad_astillero(mundo, asentamiento) <= 0:
		return mal("{lugar} no tiene astillero ni instalaciones espaciales para montar naves.", lugar=asentamiento.nombre)
	cantidad = max(1, int(orden.get("cantidad", 1)))
	if not informe["en_serie"] and (cantidad > 1 or diseno.prototipo_hecho):
		return mal("Algunas tecnologías del diseño aún no están en producción industrial: solo se puede construir un prototipo.")
	cola = mundo.partida.astilleros.setdefault(asentamiento.id, [])
	prototipo = not diseno.prototipo_hecho and not any(p["diseno"] == diseno.id and p["prototipo"] for c in mundo.partida.astilleros.values() for p in c)
	cola.append({"id": mundo.partida.nuevo_id("ped"), "diseno": diseno.id, "cantidad": cantidad, "hechas": 0, "progreso": 0.0, "prototipo": prototipo,
		"reconvertir": "", "parada_por": "", "ordenada_por": str(orden.get("ordenada_por", "jugador"))})
	if prototipo:
		return bien("Encargado el prototipo de {nombre} en {lugar}. Cuesta más y tarda más que las unidades de serie.", nombre=diseno.nombre, lugar=asentamiento.nombre)
	return bien("Encargadas {n} unidades de {nombre} en {lugar}.", n=cantidad, nombre=diseno.nombre, lugar=asentamiento.nombre)


def _orden_reconvertir_nave(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``reconvertir_nave``: nave, diseno. La nave debe estar en un asentamiento propio con astillero y sin misión."""
	faccion = comun.dueno(orden, mundo)
	nave = mundo.partida.naves.get(str(orden.get("nave")))
	nuevo = mundo.partida.disenos.get(str(orden.get("diseno")))
	if faccion is None or nave is None or nave.faccion != faccion.id:
		return mal("Esa nave no es tuya.")
	if nuevo is None or nuevo.faccion != faccion.id or not nuevo.valido or nuevo.retirado:
		return mal("El diseño de destino no es válido.")
	if nave.mision:
		return mal("{nave} está en misión y no puede entrar en el astillero.", nave=nave.nombre)
	asentamiento = mundo.partida.asentamientos.get(nave.lugar)
	if asentamiento is None or asentamiento.faccion != faccion.id or capacidad_astillero(mundo, asentamiento) <= 0:
		return mal("{nave} tiene que estar en un asentamiento tuyo con astillero.", nave=nave.nombre)
	if not nuevo.prototipo_hecho:
		return mal("Antes de reconvertir naves a {nombre} hay que construir su prototipo.", nombre=nuevo.nombre)
	mundo.partida.astilleros.setdefault(asentamiento.id, []).append({"id": mundo.partida.nuevo_id("ped"), "diseno": nuevo.id, "cantidad": 1, "hechas": 0,
		"progreso": 0.0, "prototipo": False, "reconvertir": nave.id, "parada_por": "", "ordenada_por": str(orden.get("ordenada_por", "jugador"))})
	nave.mision = "astillero"
	return bien("{nave} entra en el astillero de {lugar} para reconvertirse a {nombre}.", nave=nave.nombre, lugar=asentamiento.nombre, nombre=nuevo.nombre)


def _orden_desguazar_nave(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``desguazar_nave``: nave, cantidad. Recupera parte de los materiales en el asentamiento donde está."""
	faccion = comun.dueno(orden, mundo)
	nave = mundo.partida.naves.get(str(orden.get("nave")))
	if faccion is None or nave is None or nave.faccion != faccion.id:
		return mal("Esa nave no es tuya.")
	if nave.mision:
		return mal("{nave} está ocupada y no se puede retirar ahora.", nave=nave.nombre)
	asentamiento = mundo.partida.asentamientos.get(nave.lugar)
	if asentamiento is None or asentamiento.faccion != faccion.id:
		return mal("{nave} tiene que estar en un asentamiento tuyo para desguazarla.", nave=nave.nombre)
	diseno = mundo.partida.disenos.get(nave.diseno)
	cantidad = min(nave.cantidad, max(1, int(orden.get("cantidad", nave.cantidad))))
	fraccion = float(_aj(mundo, "recuperacion_desguace", 0.5)) * nave.estado
	for recurso, unidades in (diseno.coste if diseno else {}).items():
		comun.meter(asentamiento.inventario, recurso, unidades * cantidad * fraccion)
	for recurso, unidades in nave.carga.items():
		comun.meter(asentamiento.inventario, recurso, unidades * cantidad / nave.cantidad)
	nave.carga = {r: c * (1 - cantidad / nave.cantidad) for r, c in nave.carga.items()}
	nombre = nave.nombre
	nave.cantidad -= cantidad
	if nave.cantidad <= 0:
		del mundo.partida.naves[nave.id]
	mundo.hecho("nave_retirada", "{faccion} retira del servicio {nave}.", faccion.id, asentamiento.id, E.DETALLE, faccion=faccion.nombre, nave=nombre)
	return bien("{nave} desguazada. Se ha recuperado el {parte} por ciento de sus materiales.", nave=nombre, parte=round(fraccion * 100))


def restos_en(mundo: Mundo, lugar: str) -> list[dict[str, Any]]:
	"""Restos recuperables que hay en un cuerpo o sistema."""
	universal = EC.lugar_universal(mundo, lugar)
	return [r for r in mundo.partida.restos.values() if r["lugar"] == universal or EC.lugar_universal(mundo, r["lugar"]) == universal]


def _orden_recuperar_restos(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``recuperar_restos``: restos, asentamiento. Hace falta un asentamiento propio en el mismo cuerpo o una nave propia con bodega allí."""
	faccion = comun.dueno(orden, mundo)
	restos = mundo.partida.restos.get(str(orden.get("restos")))
	if faccion is None or restos is None:
		return mal("No existen esos restos.")
	lugar = EC.lugar_universal(mundo, restos["lugar"])
	destino = mundo.partida.asentamientos.get(str(orden.get("asentamiento")))
	if destino is None or destino.faccion != faccion.id:
		return mal("Indica un asentamiento tuyo que reciba lo recuperado.")
	en_sitio = destino.cuerpo == lugar or EC.id_sistema(destino.cuerpo) == lugar
	bodega = 0.0
	for nave in mundo.partida.naves.values():
		if nave.faccion == faccion.id and not nave.mision and EC.lugar_universal(mundo, nave.lugar) in (lugar, EC.id_sistema(lugar)):
			diseno = mundo.partida.disenos.get(nave.diseno)
			bodega += (diseno.cifras.get("carga", 0.0) if diseno else 0.0) * nave.cantidad
	if not en_sitio and bodega <= 0:
		return mal("Para recuperar los restos necesitas un asentamiento en el mismo cuerpo o una nave libre con bodega en el lugar.")
	fraccion = float(_aj(mundo, "recuperacion_restos", 0.6))
	total = sum(restos["materiales"].values()) * fraccion
	limite = 1.0 if en_sitio or total <= 0 else min(1.0, bodega / total)
	recuperado = 0.0
	for recurso in sorted(restos["materiales"]):
		unidades = restos["materiales"][recurso] * fraccion * limite
		comun.meter(destino.inventario, recurso, unidades)
		recuperado += unidades
	aprendido = ""
	if restos["origen"] != faccion.id and restos["tecnologias"]:
		desconocidas = [t for t in restos["tecnologias"] if not mundo.tiene_tec(faccion, t, E.TEC_CONOCIDA) and t in mundo.contenido.de("tecnologias")]
		inversa = EC.ajeno("tecnologia", "ingenieria_inversa")
		if desconocidas and inversa is not None and mundo.azar.probabilidad(float(_aj(mundo, "probabilidad_ingenieria_inversa", 0.35))):
			aprendido = mundo.azar.elegir(desconocidas)
			inversa(mundo, faccion, aprendido, 0.6)
	del mundo.partida.restos[restos["id"]]
	mundo.hecho("salvamento", "{faccion} recupera restos y obtiene {cantidad} unidades de materiales.", faccion.id, destino.id, E.DETALLE, faccion=faccion.nombre, cantidad=round(recuperado))
	if aprendido:
		nombre_tec = mundo.contenido.de("tecnologias")[aprendido]["nombre"]
		return bien("Restos recuperados: {cantidad} unidades de materiales. Además, su estudio revela pistas sobre {tec}.", cantidad=round(recuperado), tec=nombre_tec)
	return bien("Restos recuperados: {cantidad} unidades de materiales llegan a {lugar}.", cantidad=round(recuperado), lugar=destino.nombre)


def crear_nave(mundo: Mundo, faccion: E.Faccion, diseno: E.Diseno, lugar: str, cantidad: int = 1, estado: float = 1.0) -> E.Nave:
	"""Da de alta una nave ya construida. Quien llama responde de que sus materiales se han pagado."""
	p = mundo.partida
	identificador = p.nuevo_id("nav")
	numero = p.contadores.get(f"serie:{diseno.id}", 0) + 1
	p.contadores[f"serie:{diseno.id}"] = numero
	nave = E.Nave(id=identificador, nombre=f"{diseno.nombre} {numero}", faccion=faccion.id, diseno=diseno.id, cantidad=cantidad, lugar=lugar, estado=estado, combustible=0.0, suministros=0.0)
	p.naves[identificador] = nave
	return nave


def turno(mundo: Mundo) -> None:
	"""Avanza las colas de astillero pagando materiales reales según la capacidad de cada asentamiento."""
	p = mundo.partida
	for asentamiento_id in sorted(p.astilleros):
		cola = p.astilleros[asentamiento_id]
		asentamiento = p.asentamientos.get(asentamiento_id)
		if asentamiento is None or asentamiento.abandonado:
			for pedido in cola:
				nave = p.naves.get(pedido["reconvertir"])
				if nave is not None:
					nave.mision = ""
			del p.astilleros[asentamiento_id]
			continue
		faccion = p.facciones[asentamiento.faccion]
		capacidad = capacidad_astillero(mundo, asentamiento)
		while cola and capacidad > 1e-9:
			pedido = cola[0]
			diseno = p.disenos.get(pedido["diseno"])
			if diseno is None:
				cola.pop(0)
				continue
			capacidad = _trabajar(mundo, faccion, asentamiento, pedido, diseno, capacidad)
			if pedido["hechas"] >= pedido["cantidad"]:
				cola.pop(0)
			elif pedido["parada_por"]:
				break
		if not cola:
			del p.astilleros[asentamiento_id]


def _trabajar(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, pedido: dict[str, Any], diseno: E.Diseno, capacidad: float) -> float:
	"""Avanza un pedido con la capacidad disponible y devuelve la que sobra."""
	p = mundo.partida
	coste = dict(diseno.coste)
	masa = max(0.1, diseno.cifras.get("masa_seca", 1.0))
	antigua = p.naves.get(pedido["reconvertir"])
	if pedido["reconvertir"]:
		if antigua is None:
			pedido["hechas"] = pedido["cantidad"]
			return capacidad
		viejo = p.disenos.get(antigua.diseno)
		sobrecoste = 1.0 + float(_aj(mundo, "sobrecoste_reconversion", 0.2))
		coste = {r: max(0.0, c - (viejo.coste.get(r, 0.0) if viejo else 0.0)) * sobrecoste for r, c in coste.items()}
		coste = {r: c for r, c in coste.items() if c > 0}
		masa *= 0.5
	if pedido["prototipo"]:
		coste = {r: c * float(_aj(mundo, "factor_coste_prototipo", 1.5)) for r, c in coste.items()}
		masa *= float(_aj(mundo, "factor_tiempo_prototipo", 2.0))
	pendiente = 1.0 - pedido["progreso"]
	avance = min(pendiente, capacidad / masa)
	pagable = comun.fraccion_pagable(asentamiento.inventario, {r: c * avance for r, c in coste.items()}) if coste else 1.0
	avance *= pagable
	if avance <= 1e-9:
		faltas = comun.falta_para(asentamiento.inventario, {r: c * min(pendiente, capacidad / masa) for r, c in coste.items()})
		pedido["parada_por"] = EC.texto_faltas(mundo, faltas)
		if faccion.es_jugador and EC.aviso_espaciado(mundo, f"astillero:{asentamiento.id}"):
			mundo.avisar("construccion", "El astillero de {lugar} está parado: falta {faltas}.", E.NORMAL, asentamiento.id, "aviso_normal", lugar=asentamiento.nombre, faltas=pedido["parada_por"])
		return capacidad
	for recurso, unidades in coste.items():
		pagado = comun.sacar(asentamiento.inventario, recurso, unidades * avance)
		comun.apuntar_flujo(asentamiento, recurso, "consumido", pagado)
	pedido["progreso"] += avance
	pedido["parada_por"] = "" if pagable >= 1.0 - 1e-9 else EC.texto_faltas(mundo, comun.falta_para(asentamiento.inventario, {r: c * 0.01 for r, c in coste.items()}))
	capacidad -= avance * masa
	if pedido["progreso"] >= 1.0 - 1e-9:
		pedido["progreso"] = 0.0
		pedido["hechas"] += 1
		_botar(mundo, faccion, asentamiento, pedido, diseno, antigua)
	return capacidad


def _botar(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, pedido: dict[str, Any], diseno: E.Diseno, antigua: E.Nave | None) -> None:
	"""Termina una unidad: nave nueva, reconversión acabada o prototipo con sus posibles defectos."""
	if antigua is not None:
		antigua.diseno = diseno.id
		antigua.mision = ""
		antigua.estado = 1.0
		mundo.contar("construccion", "{nave} sale del astillero de {lugar} reconvertida al diseño {nombre}.", faccion.id, asentamiento.id, E.NORMAL, "construccion", "construccion_terminada", nave=antigua.nombre, lugar=asentamiento.nombre, nombre=diseno.nombre)
		return
	nave = crear_nave(mundo, faccion, diseno, asentamiento.id)
	if pedido["prototipo"]:
		pedido["prototipo"] = False
		diseno.prototipo_hecho = True
		if mundo.azar.probabilidad(float(_aj(mundo, "probabilidad_defecto_prototipo", 0.25))):
			nave.estado = 0.7
			mundo.contar("construccion", "El prototipo {nave} está terminado en {lugar}, pero las pruebas revelan defectos: sale al 70 por ciento de su estado. Las unidades de serie ya los corrigen.", faccion.id, asentamiento.id, E.NORMAL, "construccion", "construccion_terminada", nave=nave.nombre, lugar=asentamiento.nombre)
			return
		mundo.contar("construccion", "El prototipo {nave} supera las pruebas en {lugar}. El diseño ya puede fabricarse en serie.", faccion.id, asentamiento.id, E.NORMAL, "construccion", "construccion_terminada", nave=nave.nombre, lugar=asentamiento.nombre)
		return
	mundo.contar("construccion", "{nave} está terminada en {lugar}.", faccion.id, asentamiento.id, E.NORMAL, "construccion", "construccion_terminada", nave=nave.nombre, lugar=asentamiento.nombre)


def naves_de(mundo: Mundo, faccion: str) -> list[dict[str, Any]]:
	"""Naves de una facción con lo que la interfaz necesita para listarlas."""
	lista = []
	for nave in mundo.partida.naves.values():
		if nave.faccion != faccion:
			continue
		diseno = mundo.partida.disenos.get(nave.diseno)
		asentamiento = mundo.partida.asentamientos.get(nave.lugar)
		lista.append({"id": nave.id, "nombre": nave.nombre, "diseno": diseno.nombre if diseno else "", "cantidad": nave.cantidad, "lugar": nave.lugar,
			"lugar_nombre": asentamiento.nombre if asentamiento else nave.lugar, "estado": nave.estado, "combustible": nave.combustible,
			"suministros": nave.suministros, "mision": nave.mision, "moral": nave.moral, "pasajeros": nave.pasajeros})
	return lista


def sugerencias_ia(mundo: Mundo, faccion: E.Faccion) -> list[tuple[float, dict[str, Any], str]]:
	"""Propuestas para la IA: diseñar lo que le falta con las plantillas y construirlo si tiene astillero."""
	p = mundo.partida
	astilleros = [a for a in p.asentamientos_de(faccion.id) if capacidad_astillero(mundo, a) > 0]
	if not astilleros:
		return []
	sugerencias: list[tuple[float, dict[str, Any], str]] = []
	propios = [d for d in p.disenos.values() if d.faccion == faccion.id and d.valido and not d.retirado]
	en_cola = {pedido["diseno"] for cola in p.astilleros.values() for pedido in cola}
	deseados = [("satelite", 0.3, 1), ("sonda", 0.35, 1)]
	if mundo.era_alcanzada(faccion, "interplanetaria"):
		deseados += [("colonizadora", 0.45, 1), ("transporte", 0.3, 1)]
	for proposito, utilidad, cuantas in deseados:
		del_proposito = [d for d in propios if d.proposito == proposito]
		if not del_proposito:
			sugeridas = plantillas(mundo, faccion, proposito)
			if sugeridas:
				nombre = f"{proposito.capitalize()} {p.contadores.get('dis', 0) + 1}"
				sugerencias.append((utilidad, {"tipo": "crear_diseno", "faccion": faccion.id, "nombre": nombre, "componentes": sugeridas[-1]["componentes"], "proposito": proposito},
					"Falta un diseño para este cometido."))
			continue
		diseno = sorted(del_proposito, key=lambda d: d.id)[-1]
		unidades = sum(n.cantidad for n in p.naves.values() if n.diseno == diseno.id)
		astillero = max(astilleros, key=lambda a: (capacidad_astillero(mundo, a), a.id))
		if unidades < cuantas and diseno.id not in en_cola and comun.puede_pagar(astillero.inventario, diseno.coste, 1.5):
			sugerencias.append((utilidad, {"tipo": "construir_nave", "faccion": faccion.id, "diseno": diseno.id, "asentamiento": astillero.id, "cantidad": 1, "ordenada_por": "ia"},
				"Hay materiales y astillero para construir la nave."))
	return sugerencias


ORDENES = {
	"crear_diseno": _orden_crear_diseno,
	"modificar_diseno": _orden_modificar_diseno,
	"retirar_diseno": _orden_retirar_diseno,
	"construir_nave": _orden_construir_nave,
	"reconvertir_nave": _orden_reconvertir_nave,
	"desguazar_nave": _orden_desguazar_nave,
	"recuperar_restos": _orden_recuperar_restos,
}
