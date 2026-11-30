"""Ecología: clima, contaminación, regeneración, biodiversidad y terraformación.

Actúa en las dos fases. En la biológica mueve el clima y mide la biodiversidad de lo que
simula ``biologia``. En la social cierra el circuito entre industria y biosfera:

- La **contaminación** la apuntan los asentamientos en ``Habitat.contaminacion`` (escala:
  0 limpio, 0,3 empieza a dañar, 1 grave). Aquí se dispersa a las regiones vecinas, se degrada
  sola poco a poco y, mientras es alta, **degrada** el hábitat (``Habitat.degradacion``, 0..1).
- Un hábitat degradado pierde capacidad de carga, regenera menos sus recursos renovables,
  pierde biodiversidad, perjudica la salud de quien vive en él y favorece las pandemias.
- La contaminación media y el CO2 empujan el clima (``Biosfera.forzamiento``, en grados).
- Todo es reversible con tiempo, protección y restauración: se simula conservar y adaptarse,
  no solo explotar.

Lo temporal (una glaciación, el invierno de un impacto) se guarda en
``partida.banderas["clima_temporal"]``; los programas de terraformación en
``partida.banderas["terraformacion"]`` y las regiones protegidas en
``partida.banderas["protegidos"]``.

Ajustes (sección ``ajustes``, grupo ``ecologia``): periodo_ciclo, amplitud_ciclo,
degradacion_contaminacion, umbral_contaminacion, difusion, forzamiento_contaminacion,
forzamiento_co2, recuperacion, regeneracion, prob_pandemia, coste_terraformar, coste_restaurar,
efecto_restaurar, terra_temperatura, terra_agua, terra_oxigeno, terra_presion, prob_contratiempo.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from .. import comun, universo
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("biologica", "social")

COSTE_TERRAFORMAR = {"maquinaria": 4.0, "quimicos": 6.0}
COSTE_RESTAURAR = {"herramientas": 8.0}


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	"""Ajuste de ecología leído de los datos."""
	return mundo.ajuste("ecologia", clave, de_serie)


# --- Medidas que usan otros sistemas ---------------------------------------------------

def salud_habitat(habitat: E.Habitat) -> float:
	"""Salud de un hábitat entre 0,05 y 1: baja con la degradación y con la contaminación."""
	return comun.limitar(1.0 - habitat.degradacion - 0.5 * min(1.0, habitat.contaminacion), 0.05, 1.0)


def capacidad_efectiva(habitat: E.Habitat) -> float:
	"""Capacidad de carga real: la nominal recortada por la degradación y la contaminación."""
	return max(0.0, habitat.capacidad * (1.0 - 0.8 * habitat.degradacion) * (1.0 - 0.3 * min(1.0, habitat.contaminacion)))


def habitat_de(mundo: Mundo, region: str) -> E.Habitat | None:
	"""Hábitat de una región, o ``None`` si esa región no tiene biosfera creada."""
	try:
		id_cuerpo = universo.id_cuerpo_de(region)
	except universo.ErrorUniverso:
		return None
	biosfera = mundo.partida.biosferas.get(id_cuerpo)
	return biosfera.habitats.get(region) if biosfera else None


def efecto_salud(mundo: Mundo, region: str) -> float:
	"""Cuánto resta el ambiente a la salud de un asentamiento (entre -0,4 y 0)."""
	habitat = habitat_de(mundo, region)
	if habitat is None:
		return 0.0
	return -(0.3 * min(1.0, habitat.contaminacion) + 0.1 * habitat.degradacion)


def esta_protegido(partida: E.Partida, region: str) -> bool:
	"""¿Está esa región declarada espacio protegido?"""
	return region in partida.banderas.get("protegidos", [])


def perturbaciones(partida: E.Partida, id_cuerpo: str) -> list[dict[str, Any]]:
	"""Perturbaciones temporales del clima de un cuerpo que siguen activas."""
	return partida.banderas.get("clima_temporal", {}).get(id_cuerpo, [])


def perturbar(mundo: Mundo, id_cuerpo: str, tipo: str, turnos: int, temperatura: float = 0.0, luz: float = 0.0) -> None:
	"""Añade una perturbación temporal del clima (glaciación, invierno de impacto...)."""
	todas = mundo.partida.banderas.setdefault("clima_temporal", {})
	todas.setdefault(id_cuerpo, []).append({"tipo": tipo, "turnos": int(turnos), "temperatura": float(temperatura), "luz": float(luz)})


def factor_luz(partida: E.Partida, id_cuerpo: str) -> float:
	"""Multiplicador de la luz por las perturbaciones activas (nunca menos de 0,05)."""
	return max(0.05, 1.0 + sum(p.get("luz", 0.0) for p in perturbaciones(partida, id_cuerpo)))


# --- Turno ----------------------------------------------------------------------------

def _clima(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Mueve el ciclo climático, el forzamiento y la temperatura de cada hábitat."""
	partida = mundo.partida
	plantillas = mundo.contenido.de("habitats")
	periodo = max(2, int(_aj(mundo, "periodo_ciclo", 8)))
	biosfera.estacion = (biosfera.estacion + 1) % periodo
	ciclo = float(_aj(mundo, "amplitud_ciclo", 1.5)) * math.sin(2.0 * math.pi * biosfera.estacion / periodo)
	habitats = list(biosfera.habitats.values())
	contaminacion_media = sum(h.contaminacion for h in habitats) / len(habitats) if habitats else 0.0
	referencia_co2 = float(partida.banderas.setdefault("co2_referencia", {}).setdefault(biosfera.cuerpo, biosfera.co2))
	vida = sum(h.biodiversidad for h in habitats) / len(habitats) if habitats else 0.0
	biosfera.co2 = max(0.0, biosfera.co2 + contaminacion_media * 0.01 - (biosfera.co2 - referencia_co2) * (0.004 + 0.012 * vida))
	objetivo = contaminacion_media * float(_aj(mundo, "forzamiento_contaminacion", 6.0)) + (biosfera.co2 - referencia_co2) * float(_aj(mundo, "forzamiento_co2", 20.0))
	biosfera.forzamiento += (objetivo - biosfera.forzamiento) * 0.2
	activas = perturbaciones(partida, biosfera.cuerpo)
	temporal = sum(p.get("temperatura", 0.0) for p in activas)
	for habitat in habitats:
		desviacion = float(plantillas.get(habitat.tipo, {}).get("temperatura", 0.0))
		habitat.temperatura = round(biosfera.temperatura_media + desviacion + biosfera.forzamiento + temporal + ciclo, 3)
	if activas:
		for perturbacion in activas:
			perturbacion["turnos"] -= 1
		restantes = [p for p in activas if p["turnos"] > 0]
		if restantes:
			partida.banderas["clima_temporal"][biosfera.cuerpo] = restantes
		else:
			partida.banderas["clima_temporal"].pop(biosfera.cuerpo, None)


def _contaminacion(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Dispersa y degrada la contaminación, y calcula el daño o la recuperación de cada hábitat."""
	partida = mundo.partida
	difusion = float(_aj(mundo, "difusion", 0.05))
	umbral = float(_aj(mundo, "umbral_contaminacion", 0.3))
	cambios: dict[str, float] = {h: 0.0 for h in biosfera.habitats}
	for identificador, habitat in biosfera.habitats.items():
		for vecino in habitat.vecinos:
			# Cada par se trata una vez (por orden de id) y lo que sale de uno entra en el otro.
			if vecino in biosfera.habitats and identificador < vecino:
				flujo = (habitat.contaminacion - biosfera.habitats[vecino].contaminacion) * difusion
				cambios[identificador] -= flujo
				cambios[vecino] += flujo
	for identificador, habitat in biosfera.habitats.items():
		protegido = esta_protegido(partida, identificador)
		habitat.contaminacion = max(0.0, habitat.contaminacion + cambios[identificador])
		habitat.contaminacion *= 1.0 - 0.06 * (0.5 + 0.5 * salud_habitat(habitat))
		if habitat.contaminacion < 1e-6:
			habitat.contaminacion = 0.0
		if habitat.contaminacion > umbral:
			habitat.degradacion += (habitat.contaminacion - umbral) * float(_aj(mundo, "degradacion_contaminacion", 0.05))
		else:
			habitat.degradacion -= float(_aj(mundo, "recuperacion", 0.01)) * (2.0 if protegido else 1.0)
		habitat.degradacion = comun.limitar(habitat.degradacion)


def _regeneracion(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Regenera los yacimientos renovables hacia su tope, que depende de la salud del hábitat.

	Es una fuente explícita de recursos: la biosfera produce alimento silvestre, agua, madera y
	fibras. Explotar un recurso casi hasta agotarlo daña el hábitat.
	"""
	plantillas = mundo.contenido.de("habitats")
	tasa = float(_aj(mundo, "regeneracion", 0.15))
	for identificador, habitat in biosfera.habitats.items():
		if not habitat.yacimientos_max:
			# Hábitats creados sin tope (pruebas, mods): el tope es lo que haya ahora o, si está a cero, lo de la plantilla.
			for recurso in universo.RENOVABLES:
				if recurso not in habitat.yacimientos:
					continue
				base = habitat.yacimientos[recurso]
				if base <= 0.0:
					base = float(plantillas.get(habitat.tipo, {}).get("yacimientos", {}).get(recurso, 0.0))
				if base > 0.0:
					habitat.yacimientos_max[recurso] = base
		salud = salud_habitat(habitat)
		extra = 1.5 if esta_protegido(mundo.partida, identificador) else 1.0
		esquilmado = False
		for recurso in sorted(habitat.yacimientos_max):
			tope = habitat.yacimientos_max[recurso] * salud
			actual = habitat.yacimientos.get(recurso, 0.0)
			# Se compara con lo que el hábitat puede dar hoy: un hábitat ya dañado no se castiga dos veces.
			esquilmado = esquilmado or (tope > 0.0 and actual < 0.1 * tope)
			if actual < tope:
				actual += (tope - actual) * min(1.0, tasa * extra)
			else:
				actual -= (actual - tope) * 0.1
			habitat.yacimientos[recurso] = max(0.0, actual)
		if esquilmado:
			# Sobreexplotación: lo que no se deja recuperar acaba dañando el suelo y las aguas. Es lento y
			# se avisa: da tiempo a retirar cazadores, pescadores o leñadores antes de que el daño sea grave.
			habitat.degradacion = comun.limitar(habitat.degradacion + float(_aj(mundo, "degradacion_sobreexplotacion", 0.004)))
			if mundo.partida.fase == "social" and mundo.partida.turno % 12 == 0:
				for asentamiento in mundo.partida.asentamientos.values():
					if asentamiento.region == habitat.id and not asentamiento.abandonado and asentamiento.faccion == mundo.partida.jugador:
						mundo.avisar("ecologia", "En {lugar} se saca del entorno más de lo que se regenera: la caza, la pesca o la leña se agotan y la tierra se está degradando ({valor} por ciento). Conviene apagar o desmantelar parte de esos edificios.",
							E.IMPORTANTE, asentamiento.id, "aviso_importante", "", lugar=asentamiento.nombre, valor=round(habitat.degradacion * 100))
		habitat.nutrientes = max(0.0, min(habitat.nutrientes_max, habitat.nutrientes + (habitat.nutrientes_max * salud - habitat.nutrientes) * 0.05))


def _biodiversidad(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Mide la biodiversidad (fase biológica) o la hace evolucionar con el daño ambiental (fase social)."""
	partida = mundo.partida
	vivos = [lin for lin in biosfera.linajes.values() if lin.extinto_turno < 0]
	if partida.fase == "biologica":
		for identificador, habitat in biosfera.habitats.items():
			poblaciones = [lin.poblacion.get(identificador, 0.0) for lin in vivos]
			total = sum(poblaciones)
			if total <= 0.0:
				habitat.biodiversidad = 0.0
				continue
			# Índice de Simpson (variedad y reparto), matizado por lo lleno que está el hábitat.
			simpson = 1.0 - sum((p / total) ** 2 for p in poblaciones)
			ocupacion = min(1.0, total / max(1.0, habitat.capacidad * 0.2))
			habitat.biodiversidad = round(comun.limitar((0.15 + 0.85 * simpson) * ocupacion), 4)
		return
	referencias = partida.banderas.setdefault("biodiversidad_ref", {})
	for identificador, habitat in biosfera.habitats.items():
		referencia = referencias.setdefault(identificador, habitat.biodiversidad)
		estres = max(0.0, habitat.degradacion + min(1.0, habitat.contaminacion) - 0.3)
		antes = habitat.biodiversidad
		if estres > 0.0:
			habitat.biodiversidad *= 1.0 - 0.06 * min(1.0, estres)
		elif referencia > 0.0:
			tope = referencia * (1.0 - habitat.degradacion)
			habitat.biodiversidad += (tope - habitat.biodiversidad) * (0.03 if esta_protegido(partida, identificador) else 0.012)
		habitat.biodiversidad = comun.limitar(habitat.biodiversidad)
		if referencia > 0.05 and antes >= referencia * 0.5 > habitat.biodiversidad:
			# Cruzar la mitad de la biodiversidad original es una extinción en masa local.
			biosfera.extinciones += 1
			for linaje in vivos:
				if linaje.id != partida.linaje_jugador and identificador in linaje.poblacion:
					linaje.poblacion[identificador] *= 0.5
			mundo.contar("ecologia", "Colapso ecológico en {region}: ha desaparecido la mitad de sus especies.", "", identificador,
				E.IMPORTANTE, "ecologia", "extincion", region=habitat.nombre)


def _pandemias(mundo: Mundo, biosfera: E.Biosfera) -> None:
	"""Pandemias de origen ecológico: más probables en hábitats degradados y muy poblados."""
	partida = mundo.partida
	nivel = {"ninguna": 0.0, "pocas": 0.5, "normal": 1.0, "muchas": 2.0}.get(partida.config.crisis, 1.0)
	if partida.fase != "social" or nivel <= 0.0:
		return
	base = float(_aj(mundo, "prob_pandemia", 0.004)) * nivel
	por_region: dict[str, list[E.Asentamiento]] = {}
	for asentamiento in partida.asentamientos.values():
		if not asentamiento.abandonado and asentamiento.region in biosfera.habitats:
			por_region.setdefault(asentamiento.region, []).append(asentamiento)
	for identificador in sorted(por_region):
		habitat = biosfera.habitats[identificador]
		poblacion = sum(a.cohortes.total() for a in por_region[identificador])
		densidad = min(3.0, poblacion / max(1.0, capacidad_efectiva(habitat) * 10.0))
		if not mundo.azar.probabilidad(base * (1.0 + 4.0 * habitat.degradacion) * (0.5 + densidad)):
			continue
		gravedad = mundo.azar.uniforme(0.1, 0.3) * (1.0 + habitat.degradacion)
		afectadas = [identificador] + [v for v in habitat.vecinos if v in por_region and mundo.azar.probabilidad(0.5)]
		for orden, region in enumerate(afectadas):
			for asentamiento in por_region[region]:
				faccion = partida.facciones.get(asentamiento.faccion)
				defensa = comun.limitar(asentamiento.salud * 0.5 + mundo.mod(faccion, "salud"), 0.0, 0.85)
				golpe = gravedad * (1.0 if orden == 0 else 0.5) * (1.0 - defensa)
				asentamiento.salud = comun.limitar(asentamiento.salud - golpe)
				for cohorte, peso in (("jovenes", 0.08), ("adultos", 0.05), ("mayores", 0.2)):
					setattr(asentamiento.cohortes, cohorte, getattr(asentamiento.cohortes, cohorte) * (1.0 - golpe * peso))
				mundo.contar("epidemia", "Una enfermedad surgida del deterioro de {region} golpea {lugar}.", asentamiento.faccion, asentamiento.id,
					E.IMPORTANTE, "crisis", "epidemia", region=habitat.nombre, lugar=asentamiento.nombre)


def _programas_terraformacion(mundo: Mundo) -> None:
	"""Avanza los programas de terraformación encargados, pagando su coste cada turno."""
	partida = mundo.partida
	programas = partida.banderas.get("terraformacion", {})
	coste = _aj(mundo, "coste_terraformar", COSTE_TERRAFORMAR)
	for id_cuerpo in sorted(programas):
		programa = programas[id_cuerpo]
		faccion = partida.facciones.get(programa.get("faccion", ""))
		asentamiento = partida.asentamientos.get(programa.get("asentamiento", ""))
		if faccion is None or not faccion.viva or asentamiento is None or asentamiento.abandonado or asentamiento.faccion != faccion.id:
			del programas[id_cuerpo]
			continue
		fraccion = comun.fraccion_pagable(asentamiento.inventario, coste)
		if fraccion <= 0.01:
			if not programa.get("parado"):
				programa["parado"] = True
				mundo.contar("ecologia", "La terraformación de {cuerpo} se ha detenido: en {lugar} faltan los materiales.", faccion.id, asentamiento.id,
					E.IMPORTANTE, "ecologia", "aviso_importante", cuerpo=universo.cuerpo(partida, id_cuerpo)["nombre"], lugar=asentamiento.nombre)
			continue
		programa["parado"] = False
		for recurso, cantidad in coste.items():
			gastado = comun.sacar(asentamiento.inventario, recurso, cantidad * fraccion)
			comun.apuntar_flujo(asentamiento, recurso, "consumido", gastado)
		resultado = aplicar_terraformacion(mundo, id_cuerpo, fraccion * mundo.factor(faccion, "terraformacion"), programa.get("objetivo", {}))
		if resultado["completado"]:
			del programas[id_cuerpo]
			mundo.contar("ecologia", "La terraformación de {cuerpo} ha alcanzado sus objetivos.", faccion.id, asentamiento.id,
				E.IMPORTANTE, "ecologia", "exito", cuerpo=universo.cuerpo(partida, id_cuerpo)["nombre"])


def turno(mundo: Mundo) -> None:
	"""Avanza la ecología de todos los cuerpos con biosfera."""
	for id_cuerpo in sorted(mundo.partida.biosferas):
		biosfera = mundo.partida.biosferas[id_cuerpo]
		if not biosfera.habitats:
			continue
		_clima(mundo, biosfera)
		_contaminacion(mundo, biosfera)
		_regeneracion(mundo, biosfera)
		_biodiversidad(mundo, biosfera)
		_pandemias(mundo, biosfera)
	if mundo.partida.fase == "social":
		_programas_terraformacion(mundo)


# --- Terraformación -------------------------------------------------------------------

def aplicar_terraformacion(mundo: Mundo, id_cuerpo: str, esfuerzo: float, objetivo: dict[str, float]) -> dict[str, Any]:
	"""Aplica un turno de esfuerzo de terraformación hacia los objetivos dados.

	``objetivo`` admite ``temperatura`` (grados), ``agua`` (0..1), ``oxigeno`` (0..0,3) y
	``presion`` (atmósferas). El avance tiene incertidumbre, puede haber contratiempos y la vida
	que ya existiera sufre el cambio. Quien llama es responsable de haber pagado el esfuerzo.
	Devuelve ``{"avance": {...}, "completado": bool, "contratiempo": bool}``.
	"""
	partida = mundo.partida
	biosfera = universo.asegurar_biosfera(mundo, id_cuerpo)
	dato = universo.cuerpo(partida, id_cuerpo)
	esfuerzo = max(0.0, float(esfuerzo))
	pasos = {
		"temperatura": float(_aj(mundo, "terra_temperatura", 0.5)), "agua": float(_aj(mundo, "terra_agua", 0.005)),
		"oxigeno": float(_aj(mundo, "terra_oxigeno", 0.002)), "presion": float(_aj(mundo, "terra_presion", 0.02)),
	}
	actuales = {"temperatura": biosfera.temperatura_media, "agua": biosfera.agua, "oxigeno": biosfera.oxigeno, "presion": float(dato["presion"])}
	avance: dict[str, float] = {}
	completado = True
	for clave in sorted(pasos):
		if clave not in objetivo:
			continue
		meta = float(objetivo[clave])
		diferencia = meta - actuales[clave]
		if abs(diferencia) < pasos[clave] * 0.25:
			continue
		completado = False
		paso = min(abs(diferencia), pasos[clave] * esfuerzo * mundo.azar.uniforme(0.5, 1.3))
		actuales[clave] += math.copysign(paso, diferencia)
		avance[clave] = round(math.copysign(paso, diferencia), 5)
	contratiempo = esfuerzo > 0.0 and bool(avance) and mundo.azar.probabilidad(float(_aj(mundo, "prob_contratiempo", 0.06)) * min(2.0, esfuerzo))
	if contratiempo:
		# El clima no obedece del todo: una oscilación deshace parte del trabajo y desestabiliza.
		for clave, valor in avance.items():
			actuales[clave] -= valor * mundo.azar.uniforme(0.5, 1.5)
		for habitat in biosfera.habitats.values():
			habitat.estabilidad = comun.limitar(habitat.estabilidad - 0.05, 0.05, 1.0)
		mundo.contar("ecologia", "Contratiempo en la terraformación de {cuerpo}: el clima ha oscilado de forma imprevista.", "", "",
			E.IMPORTANTE, "ecologia", "aviso_importante", cuerpo=dato["nombre"])
	delta_agua = comun.limitar(actuales["agua"]) - biosfera.agua
	biosfera.temperatura_media = actuales["temperatura"]
	biosfera.agua = comun.limitar(actuales["agua"])
	biosfera.oxigeno = comun.limitar(actuales["oxigeno"], 0.0, 0.35)
	presion = max(0.0, actuales["presion"])
	if avance:
		for habitat in biosfera.habitats.values():
			# La vida adaptada al mundo anterior sufre mientras el mundo cambia.
			habitat.biodiversidad *= 1.0 - min(0.05, 0.01 * esfuerzo)
			habitat.humedad = comun.limitar(habitat.humedad + delta_agua)
			if delta_agua > 0.0 and biosfera.agua > 0.05:
				habitat.yacimientos_max["agua"] = habitat.yacimientos_max.get("agua", 0.0) + delta_agua * 2000.0
	cambios = partida.cuerpos_cambiados.setdefault(id_cuerpo, {})
	cambios["temperatura"] = round(biosfera.temperatura_media, 2)
	cambios["agua"] = round(biosfera.agua, 4)
	cambios["presion"] = round(presion, 3)
	if biosfera.oxigeno >= 0.15 and presion >= 0.3:
		cambios["atmosfera"] = "nitrogeno_oxigeno"
	elif dato["atmosfera"] in ("ninguna", "tenue") and presion >= 0.3:
		cambios["atmosfera"] = "nitrogeno"
	registro = biosfera.terraformacion
	registro["esfuerzo_total"] = registro.get("esfuerzo_total", 0.0) + esfuerzo
	for clave, valor in objetivo.items():
		registro[f"objetivo_{clave}"] = float(valor)
	return {"avance": avance, "completado": completado, "contratiempo": contratiempo}


# --- Órdenes --------------------------------------------------------------------------

def _asentamiento_pagador(mundo: Mundo, faccion: E.Faccion, id_cuerpo: str, pedido: str = "", region: str = "") -> E.Asentamiento | None:
	"""Asentamiento que paga una obra ecológica: el pedido, el de la región, otro del cuerpo o la capital."""
	propios = mundo.partida.asentamientos_de(faccion.id)
	if pedido:
		elegido = mundo.partida.asentamientos.get(pedido)
		return elegido if elegido in propios else None
	for candidato in propios:
		if region and candidato.region == region:
			return candidato
	for candidato in propios:
		if candidato.cuerpo == id_cuerpo:
			return candidato
	return comun.capital_de(mundo, faccion)


def _orden_terraformar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Encarga, cambia o cancela un programa de terraformación: ``cuerpo``, ``objetivo``, ``asentamiento``, ``cancelar``."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay una civilización que pueda dar esa orden.")
	id_cuerpo = str(orden.get("cuerpo", ""))
	programas = mundo.partida.banderas.setdefault("terraformacion", {})
	if orden.get("cancelar"):
		if programas.get(id_cuerpo, {}).get("faccion") != faccion.id:
			return mal("No tienes ningún programa de terraformación en ese mundo.")
		del programas[id_cuerpo]
		return bien("Programa de terraformación cancelado.")
	try:
		dato = universo.cuerpo(mundo.partida, id_cuerpo)
	except universo.ErrorUniverso:
		return mal("Ese cuerpo celeste no existe.")
	if mundo.mod(faccion, "terraformacion") <= 0.0:
		return mal("Tu civilización todavía no sabe terraformar: hace falta una tecnología que dé capacidad de terraformación.")
	if dato["tipo"] in ("gaseoso", "asteroides", "cometa"):
		return mal("{cuerpo} no se puede terraformar: no tiene una superficie sobre la que trabajar.", cuerpo=dato["nombre"])
	objetivo = {k: float(v) for k, v in dict(orden.get("objetivo", {})).items() if k in ("temperatura", "agua", "oxigeno", "presion")}
	if not objetivo:
		return mal("Hay que indicar al menos un objetivo: temperatura, agua, oxígeno o presión.")
	if not -100.0 <= objetivo.get("temperatura", 0.0) <= 100.0 or not 0.0 <= objetivo.get("agua", 0.0) <= 1.0 or not 0.0 <= objetivo.get("oxigeno", 0.0) <= 0.3 or not 0.0 <= objetivo.get("presion", 0.0) <= 5.0:
		return mal("Los objetivos están fuera de los límites admitidos.")
	otro = programas.get(id_cuerpo)
	if otro and otro.get("faccion") != faccion.id:
		return mal("Otra civilización ya está terraformando ese mundo.")
	pagador = _asentamiento_pagador(mundo, faccion, id_cuerpo, str(orden.get("asentamiento", "")))
	if pagador is None:
		return mal("No tienes ningún asentamiento que pueda aportar los materiales.")
	programas[id_cuerpo] = {"faccion": faccion.id, "objetivo": objetivo, "asentamiento": pagador.id, "parado": False}
	mundo.hecho("ecologia", "{faccion} comienza la terraformación de {cuerpo}.", faccion.id, pagador.id, E.IMPORTANTE, faccion=faccion.nombre, cuerpo=dato["nombre"])
	return bien("Comienza la terraformación de {cuerpo}. {lugar} aportará los materiales cada turno.", cuerpo=dato["nombre"], lugar=pagador.nombre)


def _orden_restaurar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Restaura un hábitat degradado pagando materiales: ``region``, ``asentamiento``."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay una civilización que pueda dar esa orden.")
	region = str(orden.get("region", ""))
	habitat = habitat_de(mundo, region)
	if habitat is None:
		return mal("Esa región no existe.")
	if habitat.degradacion <= 0.001 and habitat.contaminacion <= 0.001:
		return mal("{region} no necesita restauración.", region=habitat.nombre)
	pagador = _asentamiento_pagador(mundo, faccion, universo.id_cuerpo_de(region), str(orden.get("asentamiento", "")), region)
	if pagador is None or pagador.cuerpo != universo.id_cuerpo_de(region):
		return mal("Necesitas un asentamiento en ese mismo mundo para restaurar la región.")
	coste = _aj(mundo, "coste_restaurar", COSTE_RESTAURAR)
	faltas = comun.falta_para(pagador.inventario, coste)
	if faltas:
		recurso, cantidad = sorted(faltas.items())[0]
		nombre = mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)
		return mal("En {lugar} faltan {cantidad} de {recurso} para restaurar la región.", lugar=pagador.nombre, cantidad=round(cantidad, 1), recurso=nombre)
	comun.pagar(pagador.inventario, coste)
	for recurso, cantidad in coste.items():
		comun.apuntar_flujo(pagador, recurso, "consumido", cantidad)
	efecto = float(_aj(mundo, "efecto_restaurar", 0.08)) * mundo.factor(faccion, "restauracion")
	habitat.degradacion = comun.limitar(habitat.degradacion - efecto)
	habitat.contaminacion = max(0.0, habitat.contaminacion - efecto * 1.25)
	mundo.hecho("ecologia", "{faccion} restaura {region}.", faccion.id, pagador.id, E.NORMAL, faccion=faccion.nombre, region=habitat.nombre)
	return bien("Restauración hecha en {region}. Degradación actual: {valor} por ciento.", region=habitat.nombre, valor=round(habitat.degradacion * 100))


def _orden_proteger(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Declara o retira la protección de una región: ``region``, ``proteger`` (verdadero por defecto)."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay una civilización que pueda dar esa orden.")
	region = str(orden.get("region", ""))
	habitat = habitat_de(mundo, region)
	if habitat is None:
		return mal("Esa región no existe.")
	id_cuerpo = universo.id_cuerpo_de(region)
	if not any(a.cuerpo == id_cuerpo for a in mundo.partida.asentamientos_de(faccion.id)):
		return mal("Solo puedes proteger regiones de un mundo en el que tengas algún asentamiento.")
	protegidos = set(mundo.partida.banderas.get("protegidos", []))
	if orden.get("proteger", True):
		if region in protegidos:
			return mal("{region} ya está protegida.", region=habitat.nombre)
		protegidos.add(region)
		mundo.partida.banderas["protegidos"] = sorted(protegidos)
		mundo.hecho("ecologia", "{faccion} declara {region} espacio protegido.", faccion.id, "", E.NORMAL, faccion=faccion.nombre, region=habitat.nombre)
		return bien("{region} queda protegida: se recupera antes y sus recursos se regeneran mejor.", region=habitat.nombre)
	if region not in protegidos:
		return mal("{region} no estaba protegida.", region=habitat.nombre)
	protegidos.discard(region)
	mundo.partida.banderas["protegidos"] = sorted(protegidos)
	return bien("{region} deja de estar protegida.", region=habitat.nombre)


ORDENES: dict[str, Callable[[Mundo, dict[str, Any]], Resultado]] = {
	"terraformar": _orden_terraformar,
	"restaurar_habitat": _orden_restaurar,
	"proteger_habitat": _orden_proteger,
}


# --- Consultas ------------------------------------------------------------------------

def estado_ecologico(mundo: Mundo, id_cuerpo: str) -> dict[str, Any]:
	"""Estado ecológico de un cuerpo, hábitat a hábitat, con las causas de cada problema."""
	partida = mundo.partida
	biosfera = partida.biosferas.get(id_cuerpo)
	if biosfera is None:
		return {"cuerpo": id_cuerpo, "habitats": [], "causas": []}
	habitats: list[dict[str, Any]] = []
	for identificador, habitat in biosfera.habitats.items():
		causas: list[tuple[str, dict[str, Any]]] = []
		if habitat.contaminacion > float(_aj(mundo, "umbral_contaminacion", 0.3)):
			causas.append(("La contaminación está dañando el hábitat ({valor} por ciento).", {"valor": round(habitat.contaminacion * 100)}))
		if habitat.degradacion > 0.2:
			causas.append(("El hábitat está degradado ({valor} por ciento): rinde menos y regenera menos.", {"valor": round(habitat.degradacion * 100)}))
		for recurso in sorted(habitat.yacimientos_max):
			tope = habitat.yacimientos_max[recurso]
			if tope > 0.0 and habitat.yacimientos.get(recurso, 0.0) < 0.1 * tope:
				nombre = mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)
				causas.append(("{recurso} sobreexplotado: queda menos de la décima parte.", {"recurso": nombre}))
		habitats.append({
			"id": identificador, "nombre": habitat.nombre, "tipo": habitat.tipo, "salud": round(salud_habitat(habitat), 3),
			"contaminacion": round(habitat.contaminacion, 3), "degradacion": round(habitat.degradacion, 3),
			"biodiversidad": round(habitat.biodiversidad, 3), "capacidad_efectiva": round(capacidad_efectiva(habitat), 1),
			"temperatura": round(habitat.temperatura, 1), "protegido": esta_protegido(partida, identificador), "causas": causas,
		})
	causas_globales: list[tuple[str, dict[str, Any]]] = []
	if abs(biosfera.forzamiento) > 0.5:
		causas_globales.append(("El clima se ha desviado {grados} grados por la actividad industrial.", {"grados": round(biosfera.forzamiento, 1)}))
	for perturbacion in perturbaciones(partida, id_cuerpo):
		causas_globales.append(("Perturbación en curso: {tipo}, {turnos} turnos más.", {"tipo": perturbacion["tipo"], "turnos": perturbacion["turnos"]}))
	return {
		"cuerpo": id_cuerpo, "temperatura_media": round(biosfera.temperatura_media, 2), "forzamiento": round(biosfera.forzamiento, 2),
		"oxigeno": round(biosfera.oxigeno, 4), "co2": round(biosfera.co2, 4), "agua": round(biosfera.agua, 3), "extinciones": biosfera.extinciones,
		"amenazas": dict(biosfera.amenazas), "habitats": habitats, "causas": causas_globales,
		"terraformacion": partida.banderas.get("terraformacion", {}).get(id_cuerpo),
		"salud_media": round(sum(h["salud"] for h in habitats) / len(habitats), 3) if habitats else 0.0,
	}
