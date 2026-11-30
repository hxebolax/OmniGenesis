"""Misiones espaciales: planificación con validación previa, viaje, llegada y regreso.

Una misión (``estado.Mision``) es un viaje con un propósito. Antes de lanzarla se **planifica**
(``planificar``), y el plan dice si es viable y, si no, por qué y con cifras: delta-v pedido
frente al disponible, autonomía frente a la duración, capacidad frente a la carga. Lo que no
es viable no se lanza.

Reglas de escala (documentadas, no ocultas):

- ``orbita``: del asentamiento a la órbita de su propio mundo. Un turno.
- ``sistema``: entre cuerpos del mismo sistema. Pide delta-v según las órbitas y, en el modo
  clásico, tiene ventanas de transferencia: se espera a la ventana o se paga más delta-v.
- ``galaxia``: entre estrellas. Hace falta velocidad de crucero (fracción de la luz) o un motor
  superlumínico si la partida lo permite. Dura tantos años como años luz entre la velocidad.
- ``universo``: entre galaxias. A velocidad sublumínica el viaje real duraría millones de años;
  el juego aplica una **compresión temporal declarada** (``turnos_por_mal_subluz``) para que
  sea un viaje de enorme duración pero jugable.

El lanzamiento desde la superficie usa la infraestructura del asentamiento (efecto de
edificio ``capacidad_lanzamiento``; cada unidad sube ``toneladas_por_capacidad_lanzamiento``
toneladas por turno, ampliadas por el modificador del mismo nombre): representa los
lanzadores. Las naves de un asentamiento con astillero orbital ya están montadas en órbita
y no necesitan esa capacidad, aunque subir su carga y su gente sí gasta combustible. Cada lanzamiento deja basura orbital
(``partida.banderas["basura_orbital:<cuerpo>"]``), que sube el riesgo de los siguientes.

Datos de una misión (``Mision.datos``): plan, carga (lo que viaja), personas, espera,
estancia, llevar_a, region, tipo_colonia, hambre, poblacion (naves generacionales).
"""

from __future__ import annotations

import math
from typing import Any, Callable

from .. import comun
from .. import espacio_comun as EC
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)

# tipo -> (capacidades de las que basta una, ámbitos admitidos, vuelve al origen, admite tripulación)
TIPOS: dict[str, tuple[tuple[str, ...], tuple[str, ...], bool, bool]] = {
	"lanzamiento_satelite": (("comunicaciones", "sensores"), ("orbita",), False, False),
	"sonda": (("sensores",), ("orbita", "sistema", "galaxia"), False, False),
	"exploracion": (("sensores", "ciencia"), ("orbita", "sistema"), True, True),
	"transporte": (("carga", "pasajeros"), ("orbita", "sistema", "galaxia"), False, True),
	"abastecimiento": (("carga",), ("orbita", "sistema", "galaxia"), True, True),
	"colonizacion": (("colonos",), ("orbita", "sistema", "galaxia"), False, True),
	"rescate": (("pasajeros", "colonos"), ("orbita", "sistema", "galaxia"), True, True),
	"evacuacion": (("pasajeros", "colonos"), ("orbita", "sistema", "galaxia"), True, True),
	"mineria_asteroide": (("mineria",), ("sistema",), True, True),
	"estacion": (("habitat",), ("orbita", "sistema"), False, True),
	"patrulla": (("ataque",), ("orbita", "sistema", "galaxia"), False, True),
	"ataque": (("ataque",), ("orbita", "sistema", "galaxia"), True, True),
	"expedicion_interestelar": (("sensores", "ciencia"), ("galaxia",), False, True),
	"nave_generacional": (("colonos", "habitat"), ("galaxia",), False, True),
	"expedicion_intergalactica": (("colonos", "habitat", "ciencia"), ("universo",), False, True),
}
NOMBRE_TIPO = {
	"lanzamiento_satelite": "Lanzamiento de satélite", "sonda": "Sonda", "exploracion": "Exploración", "transporte": "Transporte",
	"abastecimiento": "Abastecimiento", "colonizacion": "Colonización", "rescate": "Rescate", "evacuacion": "Evacuación",
	"mineria_asteroide": "Minería de asteroides", "estacion": "Montaje de estación", "patrulla": "Patrulla", "ataque": "Ataque",
	"expedicion_interestelar": "Expedición interestelar", "nave_generacional": "Nave generacional", "expedicion_intergalactica": "Expedición intergaláctica",
	"expedicion_terrestre": "Expedición terrestre",
}
NOMBRE_CAPACIDAD = {"comunicaciones": "comunicaciones", "sensores": "sensores", "ciencia": "módulos científicos", "carga": "bodega de carga",
	"pasajeros": "plazas de pasaje", "colonos": "módulos de colonización", "mineria": "equipo minero", "habitat": "módulos habitables", "ataque": "armamento"}
ADITIVAS = ("carga", "pasajeros", "colonos", "kits", "kit_biosfera", "mineria", "limpieza", "sensores", "comunicaciones", "ciencia", "ataque", "defensa",
	"habitat", "masa_total", "personas", "tripulacion", "soporte", "combustible", "integridad")
LIMITANTES = ("delta_v", "aceleracion", "crucero_c", "ftl", "autonomia", "alcance_ambito", "intergalactico", "reentrada", "aterriza", "relativista", "antirradiacion", "antibasura")
MAX_TERMINADAS = 200


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	return float(mundo.ajuste("misiones", clave, de_serie))


def apuntar(mision: E.Mision, texto: str, **huecos: Any) -> None:
	"""Añade una línea al informe de la misión.

	``Mision.informe`` guarda el texto en español ya formado (para registros y exportación) y
	``datos["informe_detalle"]`` la plantilla con sus huecos, que es lo que la interfaz traduce.
	"""
	mision.informe.append(texto.format(**huecos))
	mision.datos.setdefault("informe_detalle", []).append({"texto": texto, "huecos": huecos})


def capacidades(mundo: Mundo, naves: list[E.Nave]) -> dict[str, float]:
	"""Cifras de un grupo de naves: se suman las capacidades y manda la nave más limitada."""
	grupo: dict[str, float] = dict.fromkeys(ADITIVAS, 0.0)
	for clave in LIMITANTES:
		grupo[clave] = math.inf
	grupo["solo_ligera"] = 0.0
	grupo["estacion"] = 0.0
	for nave in naves:
		diseno = mundo.partida.disenos.get(nave.diseno)
		cifras = diseno.cifras if diseno else {}
		for clave in ADITIVAS:
			grupo[clave] += cifras.get(clave, 0.0) * nave.cantidad
		for clave in LIMITANTES:
			grupo[clave] = min(grupo[clave], cifras.get(clave, 0.0))
		grupo["solo_ligera"] = max(grupo["solo_ligera"], cifras.get("solo_ligera", 0.0))
		grupo["estacion"] = max(grupo["estacion"], cifras.get("estacion", 0.0))
	for clave in LIMITANTES:
		if grupo[clave] == math.inf:
			grupo[clave] = 0.0
	return grupo


def capacidad_lanzamiento(mundo: Mundo, asentamiento: E.Asentamiento) -> float:
	"""Toneladas que el asentamiento puede poner en órbita por turno."""
	faccion = mundo.partida.facciones.get(asentamiento.faccion)
	return EC.capacidad_edificios(mundo, asentamiento, "capacidad_lanzamiento") * _aj(mundo, "toneladas_por_capacidad_lanzamiento", 150) * mundo.factor(faccion, "capacidad_lanzamiento")


def basura(mundo: Mundo, cuerpo: str) -> float:
	"""Basura orbital de un cuerpo (0 limpio, 1 órbita casi inutilizable)."""
	return float(mundo.partida.banderas.get(f"basura_orbital:{cuerpo}", 0.0))


def _poner_basura(mundo: Mundo, cuerpo: str, cantidad: float) -> None:
	mundo.partida.banderas[f"basura_orbital:{cuerpo}"] = comun.limitar(basura(mundo, cuerpo) + cantidad)


def _periodo(cuerpo: dict[str, Any]) -> float:
	"""Periodo orbital en años, por la tercera ley de Kepler con una estrella de masa solar."""
	return max(0.01, float(cuerpo.get("orbita_ua", 1.0))) ** 1.5


# --- Planificación ----------------------------------------------------------------------

def planificar(mundo: Mundo, faccion: E.Faccion, tipo: str, naves_ids: list[str], origen: str, destino: str, datos: dict[str, Any] | None = None) -> dict[str, Any]:
	"""Calcula una misión sin lanzarla. Nunca cambia el estado ni consume azar.

	Devuelve ``viable``, ``motivos`` (por qué no), ``riesgos``, ``turnos``, ``turnos_vuelta``,
	``espera`` (ventana), ``dv_pedido``, ``dv_disponible``, ``combustible`` (fracción de los
	depósitos), ``coste`` (recursos que se cargarán en el origen), ``ambito``, ``distancia``,
	``unidad`` y ``retardo`` (turnos que tarda una noticia, en el modo clásico).
	"""
	datos = dict(datos or {})
	p = mundo.partida
	motivos: list[dict[str, Any]] = []
	riesgos: list[dict[str, Any]] = []
	plan: dict[str, Any] = {"viable": False, "motivos": motivos, "riesgos": riesgos, "tipo": tipo, "turnos": 0, "turnos_vuelta": 0, "espera": 0,
		"dv_pedido": 0.0, "dv_disponible": 0.0, "combustible": 0.0, "coste": {}, "ambito": "", "distancia": 0.0, "unidad": "", "retardo": 0}
	definicion = TIPOS.get(tipo)
	if definicion is None:
		motivos.append(EC.nota("No existe el tipo de misión {tipo}.", tipo=tipo))
		return plan
	pide, ambitos, vuelve, _tripulable = definicion
	naves = [p.naves[n] for n in naves_ids if n in p.naves]
	if not naves or len(naves) != len(naves_ids):
		motivos.append(EC.nota("Hay que elegir al menos una nave existente."))
		return plan
	for nave in naves:
		if nave.faccion != faccion.id:
			motivos.append(EC.nota("{nave} no es tuya.", nave=nave.nombre))
		elif nave.mision:
			motivos.append(EC.nota("{nave} ya está ocupada en otra tarea.", nave=nave.nombre))
		elif nave.lugar != origen and EC.lugar_universal(mundo, nave.lugar) != EC.lugar_universal(mundo, origen):
			motivos.append(EC.nota("{nave} no está en el punto de partida.", nave=nave.nombre))
	if motivos:
		return plan
	u_origen = EC.lugar_universal(mundo, origen)
	u_destino = EC.lugar_universal(mundo, destino)
	if not u_origen or not u_destino or u_destino.split(":")[0] not in ("cue", "sis", "gal"):
		motivos.append(EC.nota("El destino no es un lugar válido."))
		return plan
	escala = EC.ambito(u_origen, u_destino)
	grupo = capacidades(mundo, naves)
	modo = p.config.modo_fisica
	plan.update({"ambito": escala, "unidad": EC.unidad(escala), "dv_disponible": grupo["delta_v"]})
	if escala not in ambitos:
		motivos.append(EC.nota("Una misión de {tipo} no puede hacerse a esta distancia.", tipo=NOMBRE_TIPO[tipo]))
	if not any(grupo.get(clave, 0.0) > 0 for clave in pide):
		motivos.append(EC.nota("Para esta misión las naves necesitan {capacidad} y no llevan.", capacidad=" o ".join(NOMBRE_CAPACIDAD[c] for c in pide)))
	if tipo in ("sonda", "lanzamiento_satelite") and grupo["tripulacion"] > 0:
		riesgos.append(EC.nota("Es una misión que no necesita tripulación; llevarla solo añade consumo y riesgo."))
	if grupo["estacion"] and escala not in ("orbita", "sistema"):
		motivos.append(EC.nota("Una estación no puede hacer viajes interestelares."))
	asentamiento_origen = p.asentamientos.get(origen)
	asentamiento_destino = p.asentamientos.get(destino)
	if tipo in ("transporte", "abastecimiento", "rescate", "evacuacion") and asentamiento_destino is None:
		motivos.append(EC.nota("El destino de esta misión tiene que ser un asentamiento."))

	# Carga y personas que se quieren llevar.
	carga = {str(r): float(c) for r, c in (datos.get("carga") or {}).items() if float(c) > 0}
	personas = float(datos.get("colonos", 0.0)) + float(datos.get("pasajeros", 0.0))
	if sum(carga.values()) > grupo["carga"] + 1e-9:
		motivos.append(EC.nota("La carga pesa {carga} y las bodegas admiten {bodega}.", carga=round(sum(carga.values())), bodega=round(grupo["carga"])))
	# En una estación viaja quien va a vivir en ella: sus plazas son las de sus módulos de hábitat.
	plazas = grupo["colonos"] + grupo["pasajeros"] + (grupo["habitat"] if tipo == "estacion" else 0.0)
	if personas > plazas + 1e-9:
		motivos.append(EC.nota("Quieres embarcar a {personas} personas y solo hay plazas para {plazas}.", personas=round(personas), plazas=round(plazas)))
	if tipo == "estacion" and personas < 1.0:
		motivos.append(EC.nota("Una estación necesita gente que se quede a vivir en ella: indica cuántas personas embarcan como colonos."))
	if asentamiento_origen is not None:
		faltas = comun.falta_para(asentamiento_origen.inventario, carga)
		if faltas:
			motivos.append(EC.nota("En {lugar} falta carga para embarcar: {faltas}.", lugar=asentamiento_origen.nombre, faltas=EC.texto_faltas(mundo, faltas)))
		minimo = float(mundo.ajuste("colonizacion", "poblacion_minima_origen", 50))
		if personas > 0 and asentamiento_origen.cohortes.total() - personas < minimo:
			motivos.append(EC.nota("{lugar} no puede desprenderse de {personas} personas: debe conservar al menos {minimo}.", lugar=asentamiento_origen.nombre, personas=round(personas), minimo=round(minimo)))
	elif carga or personas:
		motivos.append(EC.nota("Solo se puede embarcar carga o personas desde un asentamiento."))
	if tipo == "colonizacion" and personas < float(mundo.ajuste("colonizacion", "colonos_minimos", 5)):
		motivos.append(EC.nota("Una colonia necesita colonos: indica cuántos embarcan."))

	cuerpo_origen = EC.cuerpo(mundo, u_origen)
	cuerpo_destino = EC.cuerpo(mundo, u_destino)
	coste: dict[str, float] = {}

	# Lanzamiento desde la superficie.
	en_superficie = asentamiento_origen is not None and asentamiento_origen.tipo not in EC.TIPOS_ARTIFICIALES
	gravedad = float(cuerpo_origen.get("gravedad", 1.0))
	if en_superficie:
		capacidad = capacidad_lanzamiento(mundo, asentamiento_origen)
		propio = grupo["aterriza"] > 0 and (modo != "clasica" or grupo["aceleracion"] > gravedad)
		# Una nave que llegó de un viaje se quedó en órbita: no hay que volver a subirla, solo su carga.
		ya_arriba = all(nave.en_orbita for nave in naves)
		en_orbita = EC.capacidad_edificios(mundo, asentamiento_origen, "capacidad_astillero") > 0 or ya_arriba
		turnos_subida = 0
		if capacidad + 1e-9 < grupo["masa_total"] and not propio and not en_orbita:
			# Una nave más pesada que lo que las plataformas suben en un turno se monta en órbita por partes:
			# tarda más, pero no es imposible. Solo se rechaza sin plataformas o si haría falta una eternidad.
			maximo = int(_aj(mundo, "max_turnos_de_subida", 12))
			turnos_subida = math.ceil(grupo["masa_total"] / capacidad) - 1 if capacidad > 0 else maximo + 1
			if capacidad <= 0 or turnos_subida > maximo:
				turnos_subida = 0
				motivos.append(EC.nota("{lugar} puede poner en órbita {capacidad} toneladas por turno y las naves pesan {masa}. Hacen falta más plataformas de lanzamiento.", lugar=asentamiento_origen.nombre, capacidad=round(capacidad, 1), masa=round(grupo["masa_total"], 1)))
			else:
				riesgos.append(EC.nota("Las naves pesan {masa} toneladas y {lugar} sube {capacidad} por turno: el montaje en órbita añade {turnos} turnos de preparación.", masa=round(grupo["masa_total"]), lugar=asentamiento_origen.nombre, capacidad=round(capacidad, 1), turnos=turnos_subida))
				plan["espera"] = max(int(plan.get("espera", 0)), turnos_subida)
		masa_que_sube = grupo["masa_total"] * (0.1 if ya_arriba else 1.0)
		coste["combustible"] = masa_que_sube * _aj(mundo, "combustible_lanzamiento_por_masa", 0.3) * math.sqrt(max(0.05, gravedad))
		nivel = basura(mundo, u_origen)
		if nivel > 0.2:
			riesgos.append(EC.nota("La órbita tiene mucha basura: nivel {nivel} por ciento. Aumenta el riesgo de impactos al despegar.", nivel=round(nivel * 100)))

	# Delta-v y duración según la escala.
	factor_velocidad = mundo.factor(faccion, "velocidad_naves")
	dv = 0.0
	anios = 0.0
	if escala == "orbita":
		# Una estación no maniobra: la deja en su órbita la infraestructura de lanzamiento.
		dv = 0.0 if grupo["estacion"] else _aj(mundo, "dv_orbita", 0.5)
		turnos = 1
	elif escala == "sistema":
		r1 = max(0.01, float(cuerpo_origen.get("orbita_ua", 1.0)))
		r2 = max(0.01, float(cuerpo_destino.get("orbita_ua", 1.0)))
		plan["distancia"] = EC.distancia(mundo, u_origen, u_destino)
		dv = _aj(mundo, "dv_base_sistema", 3.0) + _aj(mundo, "dv_factor_sistema", 30.0) * abs(1 / math.sqrt(r1) - 1 / math.sqrt(r2))
		if modo == "clasica" and (asentamiento_destino is None or asentamiento_destino.tipo not in EC.TIPOS_ARTIFICIALES) and tipo in ("colonizacion", "transporte", "abastecimiento", "rescate", "evacuacion", "exploracion"):
			freno = 0.5 if float(cuerpo_destino.get("presion", 0.0)) > 0.1 else 1.0
			dv += _aj(mundo, "dv_aterrizaje", 2.0) * math.sqrt(max(0.0, float(cuerpo_destino.get("gravedad", 0.0)))) * freno
		anios = 0.5 * ((r1 + r2) / 2) ** 1.5
		if modo == "clasica" and abs(r1 - r2) > 1e-6:
			# Ventana de transferencia: se repite cada periodo sinódico.
			sinodico = 1.0 / abs(1.0 / _periodo(cuerpo_origen) - 1.0 / _periodo(cuerpo_destino))
			desfase = ((p.anio % sinodico) / sinodico) if sinodico > EC.anios_turno(mundo) else 0.0
			if desfase > 0.05:
				if datos.get("esperar_ventana", True):
					plan["espera"] = EC.turnos_de(mundo, (1.0 - desfase) * sinodico)
				else:
					dv *= 1.0 + 0.6 * min(desfase, 1.0 - desfase) * 2
					riesgos.append(EC.nota("Se sale fuera de la ventana de transferencia: el viaje pide más delta-v."))
		if modo != "clasica":
			dv *= _aj(mundo, "factor_dv_simplificado", 0.7)
		if vuelve:
			dv *= 2
		sobra = grupo["delta_v"] / dv if dv > 0 else 1.0
		turnos = EC.turnos_de(mundo, anios / (min(4.0, max(1.0, sobra)) * factor_velocidad))
	elif escala == "galaxia":
		plan["distancia"] = EC.distancia(mundo, u_origen, u_destino)
		velocidad = grupo["ftl"] if grupo["ftl"] > 0 else grupo["crucero_c"]
		if velocidad <= 0:
			motivos.append(EC.nota("Ninguna de estas naves tiene propulsión capaz de un viaje interestelar."))
			turnos = 0
		else:
			anios = plan["distancia"] / (velocidad * factor_velocidad)
			turnos = EC.turnos_de(mundo, anios)
			if modo == "clasica" and grupo["ftl"] <= 0 and grupo["crucero_c"] > 0.2 and not grupo["relativista"]:
				motivos.append(EC.nota("A {v} por ciento de la velocidad de la luz hace falta un escudo deflector y las naves no lo llevan.", v=round(grupo["crucero_c"] * 100)))
			if grupo["solo_ligera"] and tipo != "sonda":
				motivos.append(EC.nota("Una vela láser no puede frenar en destino: solo sirve para sondas de paso."))
			if modo == "clasica":
				plan["retardo"] = EC.turnos_de(mundo, plan["distancia"])
	else:
		plan["distancia"] = EC.distancia(mundo, u_origen, u_destino)
		if grupo["intergalactico"] <= 0:
			motivos.append(EC.nota("Solo un motor intergaláctico puede cruzar el vacío entre galaxias."))
			turnos = 0
		elif grupo["ftl"] > 0:
			turnos = EC.turnos_de(mundo, plan["distancia"] * 1e6 / (grupo["ftl"] * factor_velocidad))
		else:
			turnos = max(1, math.ceil(plan["distancia"] * _aj(mundo, "turnos_por_mal_subluz", 40) / max(0.01, grupo["crucero_c"] * factor_velocidad)))
	estancia = int(datos.get("estancia", 2 if tipo == "mineria_asteroide" else 0))
	plan.update({"turnos": turnos, "turnos_vuelta": turnos if vuelve else 0, "dv_pedido": dv, "estancia": estancia})

	# Combustible: fracción de los depósitos que gasta el viaje.
	if escala in ("orbita", "sistema"):
		if dv > grupo["delta_v"] + 1e-9:
			motivos.append(EC.nota("Falta delta-v: el viaje pide {pedido} kilómetros por segundo y las naves dan {dado}. Añade propelente o un motor más eficiente.", pedido=round(dv, 1), dado=round(grupo["delta_v"], 1)))
		fraccion = dv / grupo["delta_v"] if grupo["delta_v"] > 0 else 1.0
	else:
		fraccion = 0.0 if grupo["ftl"] > 0 and grupo["combustible"] <= 0 else 0.9
	fraccion = min(1.0, fraccion) if grupo["combustible"] > 0 else 0.0
	plan["combustible"] = fraccion
	minimo_tanque = min((n.combustible for n in naves), default=0.0)
	if grupo["combustible"] > 0:
		if asentamiento_origen is not None:
			coste["combustible"] = coste.get("combustible", 0.0) + sum((1.0 - n.combustible) * (p.disenos[n.diseno].cifras.get("combustible", 0.0) if n.diseno in p.disenos else 0.0) * n.cantidad for n in naves) * _aj(mundo, "combustible_por_masa", 0.05)
		elif minimo_tanque + 1e-9 < fraccion:
			motivos.append(EC.nota("No hay dónde repostar aquí: los depósitos están al {tiene} por ciento y el viaje pide el {pide} por ciento.", tiene=round(minimo_tanque * 100), pide=round(fraccion * 100)))

	# Suministros y soporte vital.
	a_bordo = grupo["tripulacion"] + personas
	duracion = plan["espera"] + turnos + plan["turnos_vuelta"] + estancia
	if a_bordo > grupo["soporte"] + 1e-9:
		motivos.append(EC.nota("Soporte vital insuficiente: irían {personas} personas y el soporte mantiene a {soporte}.", personas=round(a_bordo), soporte=round(grupo["soporte"])))
	if a_bordo > 0:
		autonomia = grupo["autonomia"]
		if asentamiento_origen is not None:
			coste["alimento"] = sum(1.0 - n.suministros for n in naves) / len(naves) * a_bordo * min(autonomia, 400.0) * _aj(mundo, "viveres_por_persona_turno", 0.02)
			disponible = autonomia
		else:
			disponible = autonomia * min((n.suministros for n in naves), default=0.0)
		if duracion > disponible + 1e-9:
			motivos.append(EC.nota("Autonomía insuficiente: la misión dura {dura} turnos y los víveres y el soporte vital aguantan {aguanta}.", dura=duracion, aguanta=round(disponible, 1)))
		elif duracion > disponible * 0.8:
			riesgos.append(EC.nota("La misión apura la autonomía: cualquier retraso dejará a la tripulación sin suministros."))
		if modo == "clasica" and escala != "orbita" and turnos > 2 and not grupo["antirradiacion"]:
			riesgos.append(EC.nota("Un viaje largo sin blindaje antirradiación dañará la salud de la tripulación."))
		if modo == "clasica" and vuelve and en_superficie and float(cuerpo_origen.get("presion", 0.0)) > 0.1 and not (grupo["reentrada"] or grupo["aterriza"]):
			motivos.append(EC.nota("La nave no lleva escudo térmico ni puede aterrizar: no podría volver a la superficie."))
	if asentamiento_origen is not None:
		coste = {r: c for r, c in coste.items() if c > 1e-9}
		faltas = comun.falta_para(asentamiento_origen.inventario, {**coste, **{r: c + coste.get(r, 0.0) for r, c in carga.items() if r in coste}})
		if faltas:
			motivos.append(EC.nota("En {lugar} falta para preparar la misión: {faltas}.", lugar=asentamiento_origen.nombre, faltas=EC.texto_faltas(mundo, faltas)))
	if any(n.estado < 0.5 for n in naves):
		riesgos.append(EC.nota("Alguna nave está en mal estado: conviene repararla antes de salir."))
	plan["coste"] = coste
	plan["viable"] = not motivos
	return plan


def destinos_alcanzables(mundo: Mundo, faccion: E.Faccion, nave_id: str, tipo: str = "exploracion") -> list[dict[str, Any]]:
	"""Destinos conocidos por la facción con su viabilidad para esa nave y el motivo si no se llega."""
	nave = mundo.partida.naves.get(nave_id)
	if nave is None:
		return []
	origen = EC.lugar_universal(mundo, nave.lugar)
	lista: list[dict[str, Any]] = []
	for identificador in sorted(faccion.conocido):
		clase = identificador.split(":")[0]
		if clase not in ("cue", "sis") or identificador == origen:
			continue
		plan = planificar(mundo, faccion, tipo, [nave_id], nave.lugar, identificador)
		lista.append({"id": identificador, "viable": plan["viable"], "turnos": plan["turnos"], "ambito": plan["ambito"], "distancia": plan["distancia"],
			"unidad": plan["unidad"], "motivos": plan["motivos"], "nivel": faccion.conocido[identificador]})
	lista.sort(key=lambda d: (not d["viable"], d["turnos"], d["id"]))
	return lista


def misiones_de(mundo: Mundo, faccion: str, activas: bool = True) -> list[dict[str, Any]]:
	"""Misiones de una facción para la lista de la interfaz."""
	lista = []
	for mision in mundo.partida.misiones.values():
		terminada = mision.estado in ("completada", "fracasada")
		if mision.faccion != faccion or (activas and terminada):
			continue
		lista.append({"id": mision.id, "tipo": mision.tipo, "nombre_tipo": NOMBRE_TIPO.get(mision.tipo, mision.tipo), "estado": mision.estado, "origen": mision.origen,
			"destino": mision.destino, "faltan": max(0, mision.turnos_total - mision.turnos_hechos), "naves": list(mision.naves), "informe": list(mision.informe)})
	return lista


def estado_orbita(mundo: Mundo, cuerpo: str) -> dict[str, Any]:
	"""Qué hay en la órbita de un cuerpo: basura, satélites, naves y estaciones."""
	p = mundo.partida
	satelites = {f.id: f.banderas.get("satelites", {}).get(cuerpo, {}) for f in p.facciones.values() if f.banderas.get("satelites", {}).get(cuerpo)}
	return {"cuerpo": cuerpo, "basura": basura(mundo, cuerpo), "riesgo_por_lanzamiento": basura(mundo, cuerpo) * 0.3, "satelites": satelites,
		"naves": [n.id for n in p.naves.values() if n.lugar == cuerpo],
		"estaciones": [a.id for a in p.asentamientos.values() if a.cuerpo == cuerpo and a.tipo in EC.TIPOS_ORBITALES and not a.abandonado]}


def efectos_de(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Modificadores que dan los satélites en órbita. Lo suma el sistema de modificadores."""
	comunicaciones = sensores = 0.0
	for red in faccion.banderas.get("satelites", {}).values():
		comunicaciones += red.get("comunicaciones", 0.0)
		sensores += red.get("sensores", 0.0)
	return {"comercio_capacidad": min(0.2, comunicaciones * 0.01), "exploracion": min(0.3, sensores * 0.01), "educacion": min(0.05, comunicaciones * 0.002)}


# --- Órdenes -----------------------------------------------------------------------------

def _orden_planificar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``planificar_mision``: mision (tipo), naves, origen, destino, datos. Solo calcula."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	plan = planificar(mundo, faccion, str(orden.get("mision", "")), list(orden.get("naves") or []), str(orden.get("origen", "")), str(orden.get("destino", "")), orden.get("datos"))
	if plan["viable"]:
		resultado = bien("Misión viable: {turnos} turnos de ida y {espera} de espera.", turnos=plan["turnos"], espera=plan["espera"])
	else:
		primero = plan["motivos"][0]
		resultado = mal(primero["texto"], **primero["huecos"])
	resultado.datos = plan
	return resultado


def lanzar(mundo: Mundo, faccion: E.Faccion, tipo: str, naves_ids: list[str], origen: str, destino: str, datos: dict[str, Any] | None = None, ordenada_por: str = "jugador") -> tuple[E.Mision | None, dict[str, Any]]:
	"""Lanza una misión si su plan es viable. Devuelve la misión (o ``None``) y el plan."""
	p = mundo.partida
	datos = dict(datos or {})
	plan = planificar(mundo, faccion, tipo, naves_ids, origen, destino, datos)
	if not plan["viable"]:
		return None, plan
	naves = [p.naves[n] for n in naves_ids]
	asentamiento = p.asentamientos.get(origen)
	if asentamiento is not None:
		for recurso, cantidad in plan["coste"].items():
			comun.apuntar_flujo(asentamiento, recurso, "consumido", comun.sacar(asentamiento.inventario, recurso, cantidad))
		for nave in naves:
			nave.combustible = 1.0
			nave.suministros = 1.0
		carga = {str(r): float(c) for r, c in (datos.get("carga") or {}).items() if float(c) > 0}
		for recurso, cantidad in carga.items():
			comun.apuntar_flujo(asentamiento, recurso, "exportado", comun.sacar(asentamiento.inventario, recurso, cantidad))
		datos["carga"] = carga
		pedidas = float(datos.pop("colonos", 0.0)) + float(datos.pop("pasajeros", 0.0))
		datos["personas"] = EC.sacar_poblacion(asentamiento, pedidas)
		if asentamiento.tipo not in EC.TIPOS_ARTIFICIALES:
			_poner_basura(mundo, asentamiento.cuerpo, _aj(mundo, "basura_por_lanzamiento", 0.01) * len(naves))
	else:
		datos["carga"] = {}
		datos["personas"] = 0.0
	datos["plan"] = {k: plan[k] for k in ("turnos", "turnos_vuelta", "espera", "dv_pedido", "combustible", "ambito", "distancia", "retardo", "estancia")}
	if tipo == "nave_generacional":
		datos["poblacion"] = datos["personas"]
	mision = E.Mision(id=p.nuevo_id("mis"), tipo=tipo, faccion=faccion.id, naves=list(naves_ids), origen=origen, destino=destino,
		turnos_total=plan["turnos"], estado="preparando" if plan["espera"] > 0 else "en_camino", datos=datos, ordenada_por=ordenada_por)
	mision.datos["espera"] = plan["espera"]
	p.misiones[mision.id] = mision
	for nave in naves:
		nave.mision = mision.id
		nave.pasajeros = datos["personas"] / len(naves)
	mundo.hecho("lanzamiento", "{faccion} lanza una misión: {tipo}.", faccion.id, origen, E.DETALLE, faccion=faccion.nombre, tipo=NOMBRE_TIPO[tipo])
	return mision, plan


def _orden_lanzar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``lanzar_mision``: mision (tipo), naves, origen, destino, datos (carga, colonos, pasajeros, esperar_ventana, estancia, llevar_a, region, tipo_colonia, nombre)."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	mision, plan = lanzar(mundo, faccion, str(orden.get("mision", "")), list(orden.get("naves") or []), str(orden.get("origen", "")), str(orden.get("destino", "")), orden.get("datos"), str(orden.get("ordenada_por", "jugador")))
	if mision is None:
		primero = plan["motivos"][0]
		resultado = mal(primero["texto"], **primero["huecos"])
		resultado.datos = plan
		return resultado
	if plan["espera"] > 0:
		resultado = bien("Misión preparada. Sale en {espera} turnos, cuando se abra la ventana de transferencia, y tarda {turnos} en llegar.", espera=plan["espera"], turnos=plan["turnos"])
	else:
		resultado = bien("Misión lanzada. Llega en {turnos} turnos.", turnos=plan["turnos"])
	resultado.datos = {"mision": mision.id, **plan}
	return resultado


def _orden_abortar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``abortar_mision``: mision. En camino, la orden puede tardar en llegar y las naves vuelven al origen."""
	faccion = comun.dueno(orden, mundo)
	mision = mundo.partida.misiones.get(str(orden.get("mision")))
	if faccion is None or mision is None or mision.faccion != faccion.id:
		return mal("Esa misión no es tuya.")
	if mision.estado == "preparando":
		_devolver(mundo, mision)
		_cerrar(mundo, mision, "completada", EC.nota("Misión cancelada antes de salir."))
		return bien("Misión cancelada. La carga y las personas vuelven al asentamiento.")
	if mision.estado != "en_camino":
		return mal("La misión ya no se puede abortar.")
	# Una misión antigua o creada por un suceso puede no llevar plan de viaje: entonces no hay retardo que valga.
	plan = mision.datos.get("plan") or {}
	if mision.tipo in ("nave_generacional", "expedicion_intergalactica") or plan.get("ambito") in ("galaxia", "universo"):
		retardo = int(plan.get("retardo", 0))
		if retardo > mision.turnos_hechos:
			return mal("La orden tardaría {turnos} turnos en alcanzar a las naves y ya no pueden dar la vuelta con su combustible.", turnos=retardo)
	mision.estado = "regresando"
	mision.turnos_total = max(1, mision.turnos_hechos)
	mision.turnos_hechos = 0
	mision.datos["abortada"] = True
	apuntar(mision, "Misión abortada: las naves regresan.")
	return bien("Misión abortada. Las naves regresan en {turnos} turnos.", turnos=mision.turnos_total)


def _orden_limpiar_orbita(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``limpiar_orbita``: asentamiento, naves (con remolque de desechos). Retira basura de la órbita del cuerpo."""
	faccion = comun.dueno(orden, mundo)
	asentamiento = mundo.partida.asentamientos.get(str(orden.get("asentamiento")))
	if faccion is None or asentamiento is None or asentamiento.faccion != faccion.id:
		return mal("Ese asentamiento no es tuyo.")
	if "limpieza_orbital" in mundo.contenido.de("tecnologias") and not mundo.tiene_tec(faccion, "limpieza_orbital"):
		return mal("Hace falta la tecnología {tec} en producción.", tec=mundo.contenido.de("tecnologias")["limpieza_orbital"]["nombre"])
	naves = [mundo.partida.naves[n] for n in (orden.get("naves") or []) if n in mundo.partida.naves]
	naves = [n for n in naves if n.faccion == faccion.id and not n.mision and EC.lugar_universal(mundo, n.lugar) == asentamiento.cuerpo]
	limpieza = capacidades(mundo, naves)["limpieza"] if naves else 0.0
	if limpieza <= 0:
		return mal("Hace falta al menos una nave libre con remolque de desechos en ese mundo.")
	nivel = basura(mundo, asentamiento.cuerpo)
	if nivel <= 0:
		return mal("La órbita ya está limpia.")
	coste = {"combustible": limpieza * 0.5}
	if not comun.pagar(asentamiento.inventario, coste):
		return mal("Falta combustible en {lugar}: {faltas}.", lugar=asentamiento.nombre, faltas=EC.texto_faltas(mundo, comun.falta_para(asentamiento.inventario, coste)))
	comun.apuntar_flujo(asentamiento, "combustible", "consumido", coste["combustible"])
	retirada = min(nivel, limpieza * _aj(mundo, "limpieza_por_unidad", 0.02))
	mundo.partida.banderas[f"basura_orbital:{asentamiento.cuerpo}"] = nivel - retirada
	return bien("Limpieza orbital hecha: la basura baja del {antes} al {despues} por ciento.", antes=round(nivel * 100), despues=round((nivel - retirada) * 100))


# --- Turno ---------------------------------------------------------------------------------

def turno(mundo: Mundo) -> None:
	"""Avanza todas las misiones espaciales."""
	p = mundo.partida
	for mision_id in sorted(p.misiones, key=lambda i: int(i[3:]) if i[3:].isdigit() else 0):
		mision = p.misiones[mision_id]
		if mision.tipo == "expedicion_terrestre" or mision.estado in ("completada", "fracasada"):
			continue
		faccion = p.facciones.get(mision.faccion)
		naves = [p.naves[n] for n in mision.naves if n in p.naves]
		if faccion is None or not naves:
			_cerrar(mundo, mision, "fracasada", EC.nota("Las naves de la misión ya no existen."))
			continue
		if mision.estado == "preparando":
			mision.datos["espera"] = int(mision.datos.get("espera", 0)) - 1
			if mision.datos["espera"] <= 0:
				mision.estado = "en_camino"
				apuntar(mision, "Se abre la ventana de transferencia y la misión parte.")
			continue
		if mision.estado == "en_destino":
			mision.datos["estancia_hecha"] = int(mision.datos.get("estancia_hecha", 0)) + 1
			_consumir(mundo, mision, faccion, naves)
			if mision.estado == "en_destino" and mision.datos["estancia_hecha"] >= int(mision.datos["plan"].get("estancia", 0)):
				_emprender_regreso(mundo, mision)
			continue
		mision.turnos_hechos += 1
		_consumir(mundo, mision, faccion, naves)
		if mision.estado in ("completada", "fracasada"):
			continue
		if mision.turnos_hechos < mision.turnos_total:
			continue
		if mision.estado == "en_camino":
			_llegar(mundo, mision, faccion, naves)
		else:
			_regresar(mundo, mision, faccion, naves)
	terminadas = [m for m in p.misiones.values() if m.estado in ("completada", "fracasada")]
	for vieja in terminadas[:-MAX_TERMINADAS]:
		del p.misiones[vieja.id]


def _consumir(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	"""Gasto de suministros, averías y vida a bordo durante un turno de misión."""
	p = mundo.partida
	grupo = capacidades(mundo, naves)
	a_bordo = grupo["tripulacion"] + float(mision.datos.get("personas", 0.0))
	primer_turno = mision.estado == "en_camino" and mision.turnos_hechos == 1
	if primer_turno:
		reparto = float(mision.datos["plan"]["combustible"])
		for nave in naves:
			nave.combustible = max(0.0, nave.combustible - reparto / (2.0 if mision.datos["plan"]["turnos_vuelta"] else 1.0))
	if a_bordo > 0 and grupo["autonomia"] > 0:
		for nave in naves:
			nave.suministros = max(0.0, nave.suministros - 1.0 / grupo["autonomia"])
		if all(n.suministros <= 0 for n in naves):
			mision.datos["hambre"] = int(mision.datos.get("hambre", 0)) + 1
			for nave in naves:
				nave.moral = max(0.0, nave.moral - 0.2)
			if mision.datos["hambre"] == 1 and faccion.es_jugador:
				mundo.avisar("mision", "La misión {tipo} se ha quedado sin suministros. La tripulación aguantará muy poco.", E.CRITICO, mision.destino, "aviso_critico", tipo=NOMBRE_TIPO[mision.tipo])
			if mision.datos["hambre"] >= _aj(mundo, "turnos_sin_suministros_fatal", 3):
				_fracasar(mundo, mision, faccion, naves, EC.nota("La tripulación ha muerto por falta de suministros. Las naves quedan a la deriva."))
				return
	if mision.tipo == "nave_generacional" and mision.estado == "en_camino":
		# Generaciones a bordo: la población crece hasta el límite del soporte y cae si falta.
		poblacion = float(mision.datos.get("poblacion", 0.0))
		limite = max(1.0, grupo["soporte"] - grupo["tripulacion"])
		tasa = _aj(mundo, "crecimiento_generacional", 0.01) * (1.0 - poblacion / limite)
		mision.datos["poblacion"] = max(0.0, poblacion * (1.0 + tasa + mundo.azar.normal(0.0, 0.004)))
		mision.datos["personas"] = mision.datos["poblacion"]
		mision.datos["generaciones"] = mision.datos.get("generaciones", 0.0) + EC.anios_turno(mundo) / 25.0
	# Averías: más probables con la nave en mal estado y, al despegar, con basura en órbita.
	riesgo = _aj(mundo, "riesgo_base_averia", 0.01)
	if primer_turno and mision.origen in p.asentamientos:
		nivel = basura(mundo, p.asentamientos[mision.origen].cuerpo)
		riesgo += nivel * 0.3 * (0.4 if grupo["antibasura"] else 1.0)
	for nave in naves:
		if mundo.azar.probabilidad(riesgo * (2.0 - nave.estado)):
			nave.estado -= mundo.azar.uniforme(0.05, 0.25)
			apuntar(mision, "Turno {turno}: avería en {nave}.", turno=p.turno, nave=nave.nombre)
			if primer_turno and mision.origen in p.asentamientos and basura(mundo, p.asentamientos[mision.origen].cuerpo) > 0.2:
				_poner_basura(mundo, p.asentamientos[mision.origen].cuerpo, _aj(mundo, "basura_por_colision", 0.08))
	if any(n.estado <= 0.1 for n in naves):
		_fracasar(mundo, mision, faccion, naves, EC.nota("Una avería grave ha destruido la misión."))


def _materiales_de(mundo: Mundo, naves: list[E.Nave], fraccion: float = 0.5) -> tuple[dict[str, float], list[str]]:
	"""Materiales y tecnologías que quedan en los restos de unas naves."""
	materiales: dict[str, float] = {}
	tecnologias: set[str] = set()
	componentes = mundo.contenido.de("componentes")
	for nave in naves:
		diseno = mundo.partida.disenos.get(nave.diseno)
		if diseno is None:
			continue
		for recurso, cantidad in diseno.coste.items():
			materiales[recurso] = materiales.get(recurso, 0.0) + cantidad * nave.cantidad * fraccion
		for componente in diseno.componentes:
			tecnologias.update(componentes.get(componente, {}).get("requiere_tec", []))
	return materiales, sorted(tecnologias)


def _fracasar(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave], motivo: dict[str, Any]) -> None:
	"""La misión se pierde: las naves quedan como restos recuperables donde estuvieran."""
	p = mundo.partida
	en_camino = mision.estado == "en_camino" and mision.turnos_hechos < mision.turnos_total
	lugar = EC.lugar_universal(mundo, mision.origen if en_camino and mision.turnos_hechos * 2 < mision.turnos_total else mision.destino)
	if EC.ambito(EC.lugar_universal(mundo, mision.origen), EC.lugar_universal(mundo, mision.destino)) in ("galaxia", "universo"):
		lugar = EC.id_sistema(lugar) or lugar
	materiales, tecnologias = _materiales_de(mundo, naves)
	for recurso, cantidad in (mision.datos.get("carga") or {}).items():
		materiales[recurso] = materiales.get(recurso, 0.0) + cantidad * 0.5
	EC.crear_restos(mundo, lugar, materiales, faccion.id, tecnologias, NOMBRE_TIPO[mision.tipo])
	for nave in naves:
		p.naves.pop(nave.id, None)
	mision.datos["personas"] = 0.0
	_cerrar(mundo, mision, "fracasada", motivo)
	mundo.contar("mision", "La misión {tipo} ha fracasado. Sus restos quedan donde se perdió y se pueden recuperar.", faccion.id, mision.destino, E.IMPORTANTE, "mision", "aviso_importante", tipo=NOMBRE_TIPO[mision.tipo])
	if faccion.es_jugador:
		mundo.avisar("mision", motivo["texto"], E.IMPORTANTE, mision.destino, "", "", **motivo["huecos"])


def _cerrar(mundo: Mundo, mision: E.Mision, estado: str, apunte: dict[str, Any] | None = None) -> None:
	"""Termina una misión y libera sus naves."""
	mision.estado = estado
	if apunte:
		apuntar(mision, apunte["texto"], **apunte["huecos"])
	for nave_id in mision.naves:
		nave = mundo.partida.naves.get(nave_id)
		if nave is not None and nave.mision == mision.id:
			nave.mision = ""
			nave.pasajeros = 0.0


def _devolver(mundo: Mundo, mision: E.Mision) -> None:
	"""Devuelve carga y personas al asentamiento de origen (o a ``llevar_a``)."""
	destino = mundo.partida.asentamientos.get(str(mision.datos.get("llevar_a") or mision.origen))
	if destino is None or destino.abandonado:
		return
	for recurso, cantidad in (mision.datos.get("carga") or {}).items():
		comun.meter(destino.inventario, recurso, cantidad)
		comun.apuntar_flujo(destino, recurso, "importado", cantidad)
	EC.meter_poblacion(destino, float(mision.datos.get("personas", 0.0)))
	mision.datos["carga"] = {}
	mision.datos["personas"] = 0.0


def _situar(mundo: Mundo, naves: list[E.Nave], lugar: str) -> None:
	for nave in naves:
		nave.lugar = lugar
		nave.en_orbita = True


def _emprender_regreso(mundo: Mundo, mision: E.Mision) -> None:
	mision.estado = "regresando"
	mision.turnos_total = max(1, int(mision.datos["plan"]["turnos_vuelta"]))
	mision.turnos_hechos = 0


def _regresar(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	"""Las naves vuelven: descargan y quedan libres."""
	base = str(mision.datos.get("llevar_a") or mision.origen)
	asentamiento = mundo.partida.asentamientos.get(base)
	if asentamiento is None or asentamiento.abandonado or asentamiento.faccion != faccion.id:
		capital = comun.capital_de(mundo, faccion)
		base = capital.id if capital and EC.id_sistema(capital.cuerpo) == EC.id_sistema(EC.lugar_universal(mundo, base)) else EC.lugar_universal(mundo, base)
		mision.datos["llevar_a"] = base
	_devolver(mundo, mision)
	_situar(mundo, naves, base)
	_cerrar(mundo, mision, "completada", EC.nota("Las naves han regresado."))
	if faccion.es_jugador:
		mundo.avisar("mision", "La misión {tipo} ha regresado.", E.NORMAL, base, "llegada", tipo=NOMBRE_TIPO[mision.tipo])


def _llegar(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	"""Llegada al destino: cada tipo de misión hace lo suyo."""
	_, _, vuelve, _ = TIPOS[mision.tipo]
	_LLEGADAS[mision.tipo](mundo, mision, faccion, naves)
	if mision.estado in ("completada", "fracasada"):
		return
	if vuelve:
		if int(mision.datos["plan"].get("estancia", 0)) > 0:
			mision.estado = "en_destino"
		else:
			_emprender_regreso(mundo, mision)
		return
	if mision.datos.get("naves_consumidas"):
		_cerrar(mundo, mision, "completada")
		return
	_situar(mundo, naves, mision.destino if mision.destino in mundo.partida.asentamientos else EC.lugar_universal(mundo, mision.destino))
	_cerrar(mundo, mision, "completada")


def _revelar(mundo: Mundo, faccion: E.Faccion, identificador: str, nivel: int, mision: E.Mision | None = None) -> None:
	revelar = EC.ajeno("exploracion", "revelar")
	if revelar is not None:
		revelar(mundo, faccion, identificador, nivel, visita=True)
	else:
		faccion.conocido[identificador] = max(faccion.conocido.get(identificador, 0), nivel)


def _llega_satelite(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	cuerpo = EC.lugar_universal(mundo, mision.destino)
	grupo = capacidades(mundo, naves)
	red = faccion.banderas.setdefault("satelites", {}).setdefault(cuerpo, {"comunicaciones": 0.0, "sensores": 0.0, "n": 0})
	red["comunicaciones"] += grupo["comunicaciones"]
	red["sensores"] += grupo["sensores"]
	red["n"] += sum(n.cantidad for n in naves)
	if grupo["sensores"] > 0:
		_revelar(mundo, faccion, cuerpo, 2)
	mision.destino = cuerpo
	mundo.contar("mision", "{faccion} pone en órbita un satélite. La red ya cuenta con {n}.", faccion.id, cuerpo, E.NORMAL, "mision", "lanzamiento", faccion=faccion.nombre, n=red["n"])


def _llega_sonda(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	grupo = capacidades(mundo, naves)
	destino = EC.lugar_universal(mundo, mision.destino)
	_revelar(mundo, faccion, destino, 3 if grupo["ciencia"] > 0 else 2)
	faccion.conocimiento_basico += grupo["ciencia"]
	mundo.contar("mision", "La sonda llega a su destino y envía sus primeros datos.", faccion.id, destino, E.NORMAL, "exploracion", "descubrimiento")
	if grupo["solo_ligera"]:
		# Una sonda de vela no frena: pasa de largo y se pierde tras transmitir.
		for nave in naves:
			mundo.partida.naves.pop(nave.id, None)
		mision.datos["naves_consumidas"] = True


def _llega_exploracion(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	grupo = capacidades(mundo, naves)
	destino = EC.lugar_universal(mundo, mision.destino)
	_revelar(mundo, faccion, destino, 3)
	faccion.conocimiento_basico += grupo["ciencia"] * 2
	mundo.contar("mision", "La expedición alcanza su destino y lo estudia a fondo.", faccion.id, destino, E.NORMAL, "exploracion", "descubrimiento")


def _llega_transporte(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	destino = mundo.partida.asentamientos.get(mision.destino)
	if destino is None or destino.abandonado:
		apuntar(mision, "El asentamiento de destino ya no existe: la carga vuelve.")
		mision.datos["plan"]["turnos_vuelta"] = mision.turnos_total
		_emprender_regreso(mundo, mision)
		return
	personas = float(mision.datos.get("personas", 0.0))
	for recurso, cantidad in (mision.datos.get("carga") or {}).items():
		comun.meter(destino.inventario, recurso, cantidad)
		comun.apuntar_flujo(destino, recurso, "importado", cantidad)
	EC.meter_poblacion(destino, personas)
	mision.datos["carga"] = {}
	mision.datos["personas"] = 0.0
	if faccion.es_jugador:
		mundo.avisar("mision", "El envío llega a {lugar}.", E.NORMAL, destino.id, "llegada", lugar=destino.nombre)


def _llega_colonizacion(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	from . import colonizacion
	if mision.tipo == "nave_generacional":
		mision.datos["personas"] = float(mision.datos.get("poblacion", 0.0))
	colonia = colonizacion.establecer(mundo, mision)
	if colonia is None:
		_fracasar(mundo, mision, faccion, [n for n in naves if n.id in mundo.partida.naves], EC.nota("No se ha podido fundar la colonia en el destino."))


def _llega_recogida(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	colonia = mundo.partida.asentamientos.get(mision.destino)
	grupo = capacidades(mundo, naves)
	if colonia is None:
		apuntar(mision, "No queda nadie a quien recoger.")
		return
	plazas = grupo["pasajeros"] + grupo["colonos"]
	recogidas = EC.sacar_poblacion(colonia, min(plazas, colonia.cohortes.total()))
	mision.datos["personas"] = float(mision.datos.get("personas", 0.0)) + recogidas
	mundo.contar("mision", "Las naves recogen a {n} personas de {lugar}.", faccion.id, colonia.id, E.IMPORTANTE, "mision", "llegada", n=round(recogidas), lugar=colonia.nombre)
	if colonia.cohortes.total() < 1.0:
		from . import colonizacion
		colonizacion.abandonar(mundo, colonia, "evacuada")


def _llega_mineria(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	grupo = capacidades(mundo, naves)
	cuerpo_id = EC.lugar_universal(mundo, mision.destino)
	recursos = EC.cuerpo(mundo, cuerpo_id).get("recursos", {})
	estancia = max(1, int(mision.datos["plan"].get("estancia", 2)))
	bruto = grupo["mineria"] * estancia * _aj(mundo, "factor_mineria", 1.0) * mundo.factor(faccion, "produccion_extraccion")
	total_abundancia = sum(float(v) for v in recursos.values())
	carga = dict(mision.datos.get("carga") or {})
	libre = max(0.0, grupo["carga"] - sum(carga.values()))
	if total_abundancia > 0:
		extraible = min(libre, bruto * min(1.0, total_abundancia))
		for recurso in sorted(recursos):
			carga[recurso] = carga.get(recurso, 0.0) + extraible * float(recursos[recurso]) / total_abundancia
		cambios = mundo.partida.cuerpos_cambiados.setdefault(cuerpo_id, {})
		cambios["extraido"] = float(cambios.get("extraido", 0.0)) + extraible
	mision.datos["carga"] = carga
	_revelar(mundo, faccion, cuerpo_id, 2)
	apuntar(mision, "Extracción: {cantidad} unidades en las bodegas.", cantidad=round(sum(carga.values())))


def _llega_estacion(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	mision.datos.setdefault("tipo_colonia", "estacion")
	_llega_colonizacion(mundo, mision, faccion, naves)


def _llega_patrulla(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	destino = EC.lugar_universal(mundo, mision.destino)
	faccion.banderas.setdefault("patrullas", {})[destino] = capacidades(mundo, naves)["ataque"]
	apuntar(mision, "La patrulla toma posiciones.")


def _llega_ataque(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	p = mundo.partida
	destino = EC.lugar_universal(mundo, mision.destino)
	enemigas = [n for n in p.naves.values() if n.faccion != faccion.id and comun.en_guerra(mundo, faccion.id, n.faccion) and EC.lugar_universal(mundo, n.lugar) == destino]
	if not enemigas:
		apuntar(mision, "No hay naves enemigas en el destino.")
		return
	combate = EC.ajeno("conflictos", "resolver_combate_espacial")
	if combate is not None:
		# El sistema de conflictos resuelve el combate; aquí se retiran las naves destruidas y quedan sus restos.
		informe = combate(mundo, [n.id for n in naves], [n.id for n in enemigas], {"mision": mision.id, "lugar": destino})
		mision.datos["combate"] = {k: informe[k] for k in ("dano_a", "dano_b", "resultado") if k in informe}
		apuntar(mision, "Combate en el destino. Daño recibido: {propio} por ciento. Daño causado: {ajeno} por ciento.", propio=round(informe.get("dano_a", 0.0) * 100), ajeno=round(informe.get("dano_b", 0.0) * 100))
		propias_perdidas = [p.naves[i] for i in informe.get("destruidas", []) if i in p.naves and p.naves[i].faccion == faccion.id]
		for identificador in informe.get("destruidas", []):
			nave = p.naves.get(identificador)
			if nave is not None and nave.faccion != faccion.id:
				nave.cantidad = max(1, nave.cantidad)
				materiales, tecnologias = _materiales_de(mundo, [nave])
				EC.crear_restos(mundo, destino, materiales, nave.faccion, tecnologias, nave.nombre)
				p.naves.pop(identificador, None)
		if propias_perdidas and len(propias_perdidas) == len(naves):
			for nave in propias_perdidas:
				nave.cantidad = max(1, nave.cantidad)
			_fracasar(mundo, mision, faccion, propias_perdidas, EC.nota("La flota ha sido destruida en combate."))
		else:
			for nave in propias_perdidas:
				nave.cantidad = max(1, nave.cantidad)
				materiales, tecnologias = _materiales_de(mundo, [nave])
				EC.crear_restos(mundo, destino, materiales, faccion.id, tecnologias, nave.nombre)
				p.naves.pop(nave.id, None)
				mision.naves.remove(nave.id)
		return
	# Respaldo sencillo si el sistema de conflictos no está: fuerza contra fuerza en el lugar.
	propio = capacidades(mundo, naves)
	ajeno = capacidades(mundo, enemigas) if enemigas else dict.fromkeys(ADITIVAS, 0.0)
	fuerza_propia = propio["ataque"] * mundo.azar.uniforme(0.8, 1.2)
	fuerza_ajena = ajeno["ataque"] * mundo.azar.uniforme(0.8, 1.2)
	for nave in naves:
		nave.estado -= min(0.8, fuerza_ajena / max(1.0, propio["defensa"] + propio["integridad"]))
	for nave in enemigas:
		nave.estado -= min(1.0, fuerza_propia / max(1.0, ajeno["defensa"] + ajeno["integridad"]))
		if nave.estado <= 0.1:
			materiales, tecnologias = _materiales_de(mundo, [nave])
			EC.crear_restos(mundo, destino, materiales, nave.faccion, tecnologias, nave.nombre)
			p.naves.pop(nave.id, None)
	apuntar(mision, "Combate: fuerza propia {propia}, fuerza enemiga {ajena}.", propia=round(fuerza_propia), ajena=round(fuerza_ajena))
	if any(n.estado <= 0.1 for n in naves):
		_fracasar(mundo, mision, faccion, naves, EC.nota("La flota ha sido destruida en combate."))


def _llega_interestelar(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	grupo = capacidades(mundo, naves)
	destino = EC.lugar_universal(mundo, mision.destino)
	sistema = EC.id_sistema(destino) or destino
	_revelar(mundo, faccion, sistema, 3)
	faccion.conocimiento_basico += grupo["ciencia"] * 5
	faccion.banderas["viaje_interestelar"] = True
	mundo.contar("mision", "{faccion} alcanza otra estrella: la expedición llega a su destino tras {turnos} turnos de viaje.", faccion.id, sistema, E.IMPORTANTE, "exploracion", "llegada", faccion=faccion.nombre, turnos=mision.turnos_total)


def _llega_intergalactica(mundo: Mundo, mision: E.Mision, faccion: E.Faccion, naves: list[E.Nave]) -> None:
	from . import dominios
	dominios.fundar_desde_mision(mundo, mision)


_LLEGADAS: dict[str, Callable[[Mundo, E.Mision, E.Faccion, list[E.Nave]], None]] = {
	"lanzamiento_satelite": _llega_satelite, "sonda": _llega_sonda, "exploracion": _llega_exploracion, "transporte": _llega_transporte,
	"abastecimiento": _llega_transporte, "colonizacion": _llega_colonizacion, "rescate": _llega_recogida, "evacuacion": _llega_recogida,
	"mineria_asteroide": _llega_mineria, "estacion": _llega_estacion, "patrulla": _llega_patrulla, "ataque": _llega_ataque,
	"expedicion_interestelar": _llega_interestelar, "nave_generacional": _llega_colonizacion, "expedicion_intergalactica": _llega_intergalactica,
}

def sugerencias_ia(mundo: Mundo, faccion: E.Faccion) -> list[tuple[float, dict[str, Any], str]]:
	"""Propuestas para la IA: poner satélites en órbita y mandar sondas a lo que aún no conoce bien."""
	p = mundo.partida
	sugerencias: list[tuple[float, dict[str, Any], str]] = []
	libres = sorted((n for n in p.naves.values() if n.faccion == faccion.id and not n.mision and n.lugar in p.asentamientos), key=lambda n: n.id)
	for nave in libres:
		diseno = p.disenos.get(nave.diseno)
		if diseno is None or diseno.cifras.get("tripulacion", 0.0) > 0:
			continue
		origen = p.asentamientos[nave.lugar]
		base = {"tipo": "lanzar_mision", "faccion": faccion.id, "naves": [nave.id], "origen": origen.id, "ordenada_por": "ia"}
		if diseno.proposito == "satelite" and planificar(mundo, faccion, "lanzamiento_satelite", [nave.id], origen.id, origen.cuerpo)["viable"]:
			sugerencias.append((0.4, {**base, "mision": "lanzamiento_satelite", "destino": origen.cuerpo}, "Un satélite mejora las comunicaciones y la observación."))
		elif diseno.proposito == "sonda":
			for destino in sorted(i for i in faccion.conocido if i.startswith("cue:") and faccion.conocido[i] < 3 and i != origen.cuerpo):
				if planificar(mundo, faccion, "sonda", [nave.id], origen.id, destino)["viable"]:
					sugerencias.append((0.4, {**base, "mision": "sonda", "destino": destino}, "Hay un mundo cercano por estudiar."))
					break
		if len(sugerencias) >= 2:
			break
	return sugerencias


ORDENES = {
	"planificar_mision": _orden_planificar,
	"lanzar_mision": _orden_lanzar,
	"abortar_mision": _orden_abortar,
	"limpiar_orbita": _orden_limpiar_orbita,
}
