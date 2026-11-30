"""Población: cohortes, necesidades, salud, educación, bienestar y migración.

**Entidades**: ``Asentamiento.cohortes`` (jóvenes, adultos, mayores), ``especies``, ``salud``,
``educacion``, ``bienestar``, ``desigualdad``, ``carencias``, ``causas`` y ``cobertura``.

**Unidades**: habitantes; las necesidades son unidades de recurso por habitante y turno.

**Invariantes**: ninguna cohorte es negativa; lo que consume la población sale del inventario
del asentamiento y queda apuntado como ``consumido``; la población que se traslada sale de un
sitio y entra en otro sin crearse ni perderse.

Es el primer sistema económico del turno: reinicia los flujos y las carencias del asentamiento
y después consume. La producción llega luego con ``economia``.

Los motivos de una carencia se guardan como códigos independientes del idioma
(``sin_existencias``, ``ruta_interrumpida:<ruta>``...); ``economia.explicar_deficit`` los
convierte en frases.
"""

from __future__ import annotations

import math
from typing import Any

from .. import comun
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)

ESENCIALES = ("alimento", "agua")
NO_ALMACENABLES = ("energia", "servicios", "conocimiento")
# Tipos que cambian con el tamaño, con la población a partir de la cual se alcanzan.
ESCALA_TIPOS = [("campamento", 0.0), ("aldea", 150.0), ("pueblo", 1000.0), ("ciudad", 8000.0), ("metropolis", 500000.0)]
TIPOS_FIJOS = ("colonia", "estacion", "habitat", "habitat_orbital", "puesto")

# Necesidades por habitante y turno según la era. Se pueden cambiar en ajustes («poblacion», «necesidades»).
NECESIDADES: dict[str, dict[str, float]] = {
	"primitiva": {"alimento": 0.5, "agua": 0.1, "ropa": 0.01},
	"antigua": {"alimento": 0.5, "agua": 0.1, "ropa": 0.02, "bienes": 0.02, "servicios": 0.02},
	"industrial": {"alimento": 0.5, "agua": 0.1, "ropa": 0.03, "bienes": 0.05, "servicios": 0.05, "medicinas": 0.005, "energia": 0.02},
	"contemporanea": {"alimento": 0.5, "agua": 0.1, "ropa": 0.04, "bienes": 0.1, "servicios": 0.12, "medicinas": 0.01, "energia": 0.1},
	"orbital": {"alimento": 0.5, "agua": 0.1, "ropa": 0.04, "bienes": 0.12, "servicios": 0.15, "medicinas": 0.012, "energia": 0.15},
	"interplanetaria": {"alimento": 0.5, "agua": 0.1, "ropa": 0.04, "bienes": 0.13, "servicios": 0.18, "medicinas": 0.012, "energia": 0.2},
	"interestelar": {"alimento": 0.5, "agua": 0.1, "ropa": 0.04, "bienes": 0.14, "servicios": 0.2, "medicinas": 0.012, "energia": 0.3},
	"galactica": {"alimento": 0.5, "agua": 0.1, "ropa": 0.04, "bienes": 0.15, "servicios": 0.22, "medicinas": 0.012, "energia": 0.4},
	"intergalactica": {"alimento": 0.5, "agua": 0.1, "ropa": 0.04, "bienes": 0.15, "servicios": 0.25, "medicinas": 0.012, "energia": 0.5},
	"trascendencia": {"alimento": 0.5, "agua": 0.1, "ropa": 0.04, "bienes": 0.15, "servicios": 0.3, "medicinas": 0.012, "energia": 0.6},
}
# Cuánto pesa cada necesidad en el bienestar.
PESO_BIENESTAR = {"alimento": 0.3, "agua": 0.2, "ropa": 0.08, "bienes": 0.12, "servicios": 0.12, "medicinas": 0.08, "energia": 0.1}


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	"""Ajuste del grupo «poblacion»."""
	return mundo.ajuste("poblacion", clave, de_serie)


def habitat_de(mundo: Mundo, asentamiento: E.Asentamiento) -> E.Habitat | None:
	"""Región en la que está un asentamiento, si su cuerpo tiene biosfera generada."""
	biosfera = mundo.partida.biosferas.get(asentamiento.cuerpo)
	if biosfera is None:
		return None
	return biosfera.habitats.get(asentamiento.region)


def faccion_de(mundo: Mundo, asentamiento: E.Asentamiento) -> E.Faccion | None:
	"""Facción dueña de un asentamiento."""
	return mundo.partida.facciones.get(asentamiento.faccion)


def necesidades(mundo: Mundo, asentamiento: E.Asentamiento) -> dict[str, float]:
	"""Consumo total por turno de cada recurso que pide la población del asentamiento."""
	faccion = faccion_de(mundo, asentamiento)
	era = faccion.era if faccion else "primitiva"
	tabla = _aj(mundo, "necesidades", NECESIDADES)
	por_habitante = tabla.get(era) or NECESIDADES.get(era) or NECESIDADES["primitiva"]
	poblacion = asentamiento.cohortes.total()
	resultado: dict[str, float] = {}
	for recurso in sorted(por_habitante):
		cantidad = por_habitante[recurso] * poblacion
		if recurso == "alimento":
			cantidad *= mundo.factor(faccion, "consumo_alimento")
		elif recurso == "bienes":
			cantidad *= mundo.factor(faccion, "consumo_bienes")
		resultado[recurso] = cantidad
	return resultado


def demanda_energia_hogares(mundo: Mundo, asentamiento: E.Asentamiento) -> float:
	"""Energía que piden los hogares; la economía la suma a la de los edificios."""
	return necesidades(mundo, asentamiento).get("energia", 0.0)


def efecto_edificios(mundo: Mundo, asentamiento: E.Asentamiento, clave: str, minimo: float = 0.0) -> float:
	"""Suma de un efecto de los edificios activos, ponderado por su rendimiento y su número.

	``minimo`` es el rendimiento que se da por bueno aunque el edificio funcione peor: una casa
	sin luz sigue siendo una casa.
	"""
	catalogo = mundo.contenido.de("edificios")
	total = 0.0
	for identificador in sorted(asentamiento.edificios):
		edificado = asentamiento.edificios[identificador]
		valor = catalogo.get(identificador, {}).get("efectos", {}).get(clave)
		if valor and edificado.activo and edificado.cantidad > 0:
			total += float(valor) * edificado.cantidad * max(minimo, min(1.0, edificado.rendimiento))
	return total


def capacidad_vivienda(mundo: Mundo, asentamiento: E.Asentamiento) -> float:
	"""Habitantes que caben sin hacinamiento."""
	base = float(_aj(mundo, "vivienda_base", 150.0))
	if asentamiento.soporte_vital < 1.0:
		# Fuera de un ambiente habitable solo cuenta lo construido.
		base *= asentamiento.soporte_vital
	# Un bloque sin electricidad o en mal estado aloja peor, pero no deja a su gente en la calle.
	return base + efecto_edificios(mundo, asentamiento, "vivienda", float(_aj(mundo, "vivienda_minima_sin_servicio", 0.7)))


def cobertura_soporte_vital(mundo: Mundo, asentamiento: E.Asentamiento) -> float:
	"""Fracción (0..1) de la población protegida donde el ambiente no es habitable."""
	faccion = faccion_de(mundo, asentamiento)
	habitable = comun.limitar(asentamiento.soporte_vital + mundo.mod(faccion, "habitabilidad") * 0.5)
	expuestos = asentamiento.cohortes.total() * (1.0 - habitable)
	if expuestos <= 0.0:
		return 1.0
	capacidad = efecto_edificios(mundo, asentamiento, "capacidad_soporte") * mundo.factor(faccion, "soporte_vital")
	return comun.limitar(capacidad / expuestos)


def mover_poblacion(origen: E.Asentamiento, destino: E.Asentamiento, cantidad: float) -> float:
	"""Traslada habitantes entre dos asentamientos y mezcla sus especies. Devuelve los trasladados."""
	total = origen.cohortes.total()
	cantidad = min(cantidad, total)
	if cantidad <= 0.0 or total <= 0.0:
		return 0.0
	fraccion = cantidad / total
	antes_destino = destino.cohortes.total()
	for cohorte in ("jovenes", "adultos", "mayores"):
		parte = getattr(origen.cohortes, cohorte) * fraccion
		setattr(origen.cohortes, cohorte, getattr(origen.cohortes, cohorte) - parte)
		setattr(destino.cohortes, cohorte, getattr(destino.cohortes, cohorte) + parte)
	despues = antes_destino + cantidad
	mezcla: dict[str, float] = {}
	for especie, parte in destino.especies.items():
		mezcla[especie] = mezcla.get(especie, 0.0) + parte * antes_destino
	for especie, parte in origen.especies.items():
		mezcla[especie] = mezcla.get(especie, 0.0) + parte * cantidad
	if despues > 0.0 and mezcla:
		suma = sum(mezcla.values()) or 1.0
		destino.especies = {especie: valor / suma for especie, valor in sorted(mezcla.items()) if valor / suma > 1e-6}
	return cantidad


def _consumir(mundo: Mundo, asentamiento: E.Asentamiento) -> dict[str, float]:
	"""La población consume lo que necesita. Devuelve la fracción cubierta de cada necesidad."""
	recursos = mundo.contenido.de("recursos")
	cobertura: dict[str, float] = {}
	for recurso, pedido in necesidades(mundo, asentamiento).items():
		if pedido <= 0.0:
			cobertura[recurso] = 1.0
			continue
		if recurso == "energia":
			# La red se resuelve en la economía; aquí se usa el reparto del turno anterior.
			if asentamiento.energia_pedida > 0.0:
				cubierto = comun.limitar(asentamiento.energia_generada / asentamiento.energia_pedida)
			else:
				cubierto = 0.0
			cobertura[recurso] = cubierto
			if cubierto < 0.999:
				asentamiento.carencias[recurso] = pedido * (1.0 - cubierto)
				asentamiento.causas[recurso] = "red_insuficiente"
			continue
		sacado = comun.sacar(asentamiento.inventario, recurso, pedido)
		comun.apuntar_flujo(asentamiento, recurso, "consumido", sacado)
		falta = pedido - sacado
		if falta > 1e-9:
			# Sustitución: otro recurso declarado como sustituto cubre lo que falte, uno por uno.
			for sustituto in sorted(recursos):
				if recurso in recursos[sustituto].get("sustituye_a", []) and falta > 1e-9:
					usado = comun.sacar(asentamiento.inventario, sustituto, falta)
					comun.apuntar_flujo(asentamiento, sustituto, "consumido", usado)
					falta -= usado
		cobertura[recurso] = comun.limitar(1.0 - falta / pedido)
		if falta > pedido * 0.001:
			asentamiento.carencias[recurso] = falta
			asentamiento.causas[recurso] = "sin_existencias"
	return cobertura


def tasas(mundo: Mundo, asentamiento: E.Asentamiento, cobertura: dict[str, float] | None = None) -> dict[str, float]:
	"""Natalidad y mortalidad del turno con cada factor por separado, para poder explicarlas."""
	faccion = faccion_de(mundo, asentamiento)
	cobertura = asentamiento.cobertura if cobertura is None else cobertura
	alimento = cobertura.get("alimento", 1.0)
	agua = cobertura.get("agua", 1.0)
	poblacion = asentamiento.cohortes.total()
	capacidad = max(1.0, capacidad_vivienda(mundo, asentamiento))
	hacinamiento = poblacion / capacidad
	freno_vivienda = 1.0 if hacinamiento <= 1.0 else 1.0 / (hacinamiento ** 3)
	soporte = cobertura_soporte_vital(mundo, asentamiento)
	habitat = habitat_de(mundo, asentamiento)
	contaminacion = habitat.contaminacion if habitat else 0.0
	natalidad = float(_aj(mundo, "natalidad_base", 0.055))
	natalidad *= (0.25 + 0.75 * alimento) * (0.6 + 0.4 * asentamiento.salud) * freno_vivienda
	# Transición demográfica: con más educación nacen menos.
	natalidad *= 1.0 - float(_aj(mundo, "freno_educacion", 0.55)) * asentamiento.educacion
	natalidad *= mundo.factor(faccion, "natalidad") * mundo.factor(faccion, "crecimiento")
	if soporte < 0.5 or alimento < 0.3:
		natalidad *= 0.2
	# La mala salud mata; una salud corriente (0,6 o más) no añade mortalidad.
	recargo = 3.0 * (1.0 - alimento) ** 1.5 + 4.0 * (1.0 - agua) ** 1.5 + 2.0 * max(0.0, 0.6 - asentamiento.salud)
	recargo += 8.0 * (1.0 - soporte) + min(2.0, contaminacion) + 0.5 * max(0.0, hacinamiento - 1.0)
	mortalidad = (1.0 + recargo) * mundo.factor(faccion, "mortalidad") / mundo.factor(faccion, "longevidad")
	return {"natalidad": natalidad, "mortalidad": mortalidad, "alimento": alimento, "agua": agua, "hacinamiento": hacinamiento,
		"soporte_vital": soporte, "contaminacion": contaminacion, "salud": asentamiento.salud, "educacion": asentamiento.educacion,
		"capacidad_vivienda": capacidad}


def _demografia(mundo: Mundo, asentamiento: E.Asentamiento, cobertura: dict[str, float]) -> None:
	"""Nacimientos, muertes y paso de una cohorte a la siguiente."""
	t = tasas(mundo, asentamiento, cobertura)
	c = asentamiento.cohortes
	nacimientos = c.adultos * t["natalidad"]
	muerte_j = min(0.9, float(_aj(mundo, "mortalidad_jovenes", 0.012)) * t["mortalidad"])
	muerte_a = min(0.9, float(_aj(mundo, "mortalidad_adultos", 0.008)) * t["mortalidad"])
	muerte_m = min(0.95, float(_aj(mundo, "mortalidad_mayores", 0.06)) * t["mortalidad"])
	crecen = c.jovenes * float(_aj(mundo, "paso_a_adultos", 0.06))
	envejecen = c.adultos * float(_aj(mundo, "paso_a_mayores", 0.025))
	c.jovenes = max(0.0, c.jovenes * (1.0 - muerte_j) - crecen + nacimientos)
	c.adultos = max(0.0, c.adultos * (1.0 - muerte_a) + crecen - envejecen)
	c.mayores = max(0.0, c.mayores * (1.0 - muerte_m) + envejecen)


def _indicadores(mundo: Mundo, asentamiento: E.Asentamiento, cobertura: dict[str, float]) -> None:
	"""Salud, educación, bienestar, desigualdad y descontento se acercan poco a poco a su objetivo."""
	from . import economia  # Importación tardía: economía importa este módulo.

	faccion = faccion_de(mundo, asentamiento)
	poblacion = max(1.0, asentamiento.cohortes.total())
	habitat = habitat_de(mundo, asentamiento)
	contaminacion = habitat.contaminacion if habitat else 0.0
	hacinamiento = poblacion / max(1.0, capacidad_vivienda(mundo, asentamiento))
	gasto_salud = economia.nivel_gasto(mundo, faccion, "salud") if faccion else 0.0
	gasto_educacion = economia.nivel_gasto(mundo, faccion, "educacion") if faccion else 0.0

	objetivo_salud = 0.3 + 0.22 * cobertura.get("alimento", 1.0) + 0.12 * cobertura.get("agua", 1.0)
	objetivo_salud += 0.12 * cobertura.get("medicinas", 0.0) + 0.06 * cobertura.get("servicios", 0.0)
	objetivo_salud += efecto_edificios(mundo, asentamiento, "salud") / poblacion + 0.1 * gasto_salud + mundo.mod(faccion, "salud")
	objetivo_salud -= 0.3 * min(1.5, contaminacion) + 0.15 * max(0.0, hacinamiento - 1.0)
	asentamiento.salud = comun.limitar(asentamiento.salud + 0.2 * (comun.limitar(objetivo_salud) - asentamiento.salud))

	objetivo_educacion = efecto_edificios(mundo, asentamiento, "educacion") / poblacion
	objetivo_educacion = objetivo_educacion * (0.5 + 0.5 * cobertura.get("servicios", 0.0)) + 0.1 * gasto_educacion + mundo.mod(faccion, "educacion")
	asentamiento.educacion = comun.limitar(asentamiento.educacion + 0.06 * (comun.limitar(objetivo_educacion) - asentamiento.educacion))

	base_desigualdad = float(_aj(mundo, "desigualdad_base", 0.25)) + mundo.mod(faccion, "desigualdad")
	base_desigualdad += 0.15 * asentamiento.desempleo + (0.3 * min(1.0, faccion.inflacion) if faccion else 0.0) - 0.1 * asentamiento.educacion
	asentamiento.desigualdad = comun.limitar(asentamiento.desigualdad + 0.08 * (comun.limitar(base_desigualdad) - asentamiento.desigualdad))

	necesarias = [r for r in cobertura if r in PESO_BIENESTAR]
	peso_total = sum(PESO_BIENESTAR[r] for r in necesarias) or 1.0
	cubierto = sum(PESO_BIENESTAR[r] * cobertura[r] for r in necesarias) / peso_total
	objetivo_bienestar = 0.15 + 0.5 * cubierto + 0.2 * asentamiento.salud + mundo.mod(faccion, "bienestar")
	objetivo_bienestar += efecto_edificios(mundo, asentamiento, "bienestar") / poblacion
	objetivo_bienestar -= 0.25 * asentamiento.desigualdad + 0.2 * asentamiento.desempleo + 0.1 * max(0.0, hacinamiento - 1.0)
	if faccion:
		objetivo_bienestar -= 0.2 * min(1.0, faccion.inflacion)
	asentamiento.bienestar = comun.limitar(asentamiento.bienestar + 0.25 * (comun.limitar(objetivo_bienestar) - asentamiento.bienestar))
	asentamiento.descontento = comun.limitar((0.5 - asentamiento.bienestar) * 1.6 + 0.4 * (1.0 - cobertura.get("alimento", 1.0)))


def _tipo_por_tamano(mundo: Mundo, asentamiento: E.Asentamiento) -> None:
	"""Un campamento que crece pasa a aldea, pueblo, ciudad y metrópolis; y al revés si mengua."""
	if asentamiento.tipo in TIPOS_FIJOS:
		return
	poblacion = asentamiento.cohortes.total()
	nuevo = ESCALA_TIPOS[0][0]
	for tipo, umbral in ESCALA_TIPOS:
		# Histéresis: para bajar de categoría hay que caer bastante por debajo del umbral.
		limite = umbral * 0.7 if _rango(tipo) <= _rango(asentamiento.tipo) else umbral
		if poblacion >= limite:
			nuevo = tipo
	if nuevo != asentamiento.tipo:
		crece = _rango(nuevo) > _rango(asentamiento.tipo)
		asentamiento.tipo = nuevo
		texto = "{lugar} crece y ya es {tipo}." if crece else "{lugar} mengua y queda como {tipo}."
		mundo.contar("poblacion", texto, asentamiento.faccion, asentamiento.id, E.NORMAL, "poblacion", "aviso_normal", lugar=asentamiento.nombre, tipo=nuevo)


def _rango(tipo: str) -> int:
	"""Posición de un tipo en la escala de tamaños."""
	for indice, (nombre, _umbral) in enumerate(ESCALA_TIPOS):
		if nombre == tipo:
			return indice
	return 0


def _abandonar(mundo: Mundo, asentamiento: E.Asentamiento, motivo: str) -> None:
	"""Marca un asentamiento como abandonado y lo cuenta. Sus existencias quedan en las ruinas."""
	asentamiento.abandonado = True
	asentamiento.cohortes = E.Cohortes()
	asentamiento.obras.clear()
	mundo.contar("abandono", motivo, asentamiento.faccion, asentamiento.id, E.IMPORTANTE, "poblacion", "aviso_importante", lugar=asentamiento.nombre)


def _migracion(mundo: Mundo) -> None:
	"""La gente se va de donde se vive mal hacia donde se vive mejor, dentro de su facción y de su mundo."""
	p = mundo.partida
	grupos: dict[tuple[str, str], list[E.Asentamiento]] = {}
	for asentamiento in p.asentamientos.values():
		if asentamiento.abandonado or asentamiento.soporte_vital < 1.0 or asentamiento.cohortes.total() < 1.0:
			continue
		grupos.setdefault((asentamiento.faccion, asentamiento.cuerpo), []).append(asentamiento)
	tasa = float(_aj(mundo, "tasa_migracion", 0.03))
	for (id_faccion, _cuerpo), lugares in sorted(grupos.items()):
		if len(lugares) < 2:
			continue
		faccion = p.facciones.get(id_faccion)
		atractivo: dict[str, float] = {}
		for a in lugares:
			hacinamiento = a.cohortes.total() / max(1.0, capacidad_vivienda(mundo, a))
			atractivo[a.id] = a.bienestar - 0.3 * max(0.0, hacinamiento - 1.0) - 0.4 * (1.0 - a.cobertura.get("alimento", 1.0))
		total = sum(a.cohortes.total() for a in lugares)
		media = sum(atractivo[a.id] * a.cohortes.total() for a in lugares) / total
		mejores = [a for a in lugares if atractivo[a.id] > media + 1e-6]
		if not mejores:
			continue
		peso_total = sum(atractivo[a.id] - media for a in mejores)
		for origen in lugares:
			diferencia = media - atractivo[origen.id]
			if diferencia <= 1e-6:
				continue
			salen = origen.cohortes.total() * min(0.2, tasa * diferencia * mundo.factor(faccion, "migracion"))
			for destino in mejores:
				mover_poblacion(origen, destino, salen * (atractivo[destino.id] - media) / peso_total)


def _refugiados(mundo: Mundo) -> None:
	"""Quien pasa hambre grave huye a la facción vecina que le abra la puerta."""
	p = mundo.partida
	for origen in list(p.asentamientos.values()):
		if origen.abandonado or origen.cobertura.get("alimento", 1.0) >= 0.4 or origen.soporte_vital < 1.0:
			continue
		candidatos = []
		for destino in p.asentamientos.values():
			if destino.abandonado or destino.faccion == origen.faccion or destino.cuerpo != origen.cuerpo or destino.soporte_vital < 1.0:
				continue
			relacion = p.facciones[origen.faccion].relaciones.get(destino.faccion) if origen.faccion in p.facciones else None
			if relacion is None or not relacion.contacto or relacion.en_guerra:
				continue
			if destino.bienestar > origen.bienestar and destino.cobertura.get("alimento", 1.0) > 0.8:
				candidatos.append(destino)
		if not candidatos:
			continue
		destino = max(candidatos, key=lambda a: (a.bienestar, a.id))
		cantidad = origen.cohortes.total() * 0.03 * (1.0 - origen.cobertura.get("alimento", 0.0))
		if cantidad < 1.0:
			continue
		mover_poblacion(origen, destino, cantidad)
		mundo.contar("migracion", "{n} habitantes de {origen} huyen del hambre y se refugian en {destino}.", origen.faccion, origen.id, E.NORMAL,
			"poblacion", "aviso_normal", n=int(cantidad), origen=origen.nombre, destino=destino.nombre)


def turno(mundo: Mundo) -> None:
	"""Reinicia la contabilidad del turno, consume, y aplica demografía, indicadores y migración."""
	p = mundo.partida
	for asentamiento in p.asentamientos.values():
		asentamiento.flujos = {}
		asentamiento.carencias = {}
		asentamiento.causas = {}
		if asentamiento.abandonado:
			continue
		if asentamiento.cohortes.total() < 1.0:
			_abandonar(mundo, asentamiento, "{lugar} queda sin habitantes y se abandona.")
			continue
		cobertura = _consumir(mundo, asentamiento)
		asentamiento.cobertura = cobertura
		_demografia(mundo, asentamiento, cobertura)
		_indicadores(mundo, asentamiento, cobertura)
		for esencial in ESENCIALES:
			if cobertura.get(esencial, 1.0) < 0.6:
				nombre = mundo.contenido.de("recursos").get(esencial, {}).get("nombre", esencial)
				# A la cronología va una vez por episodio (cuando empieza y, si sigue, cada veinte turnos): una escasez que
				# dura cien turnos escribía cien hechos importantes y la historia crecía sin límite. El aviso al jugador
				# sí llega cada turno mientras dure, porque pide una respuesta.
				marca = f"escasez:{asentamiento.id}:{esencial}"
				ultima = int(mundo.partida.banderas.get(marca, -999))
				texto = "{lugar} sufre escasez grave de {recurso}: solo se cubre el {cubierto} por ciento de lo necesario."
				huecos = {"lugar": asentamiento.nombre, "recurso": nombre, "cubierto": int(cobertura[esencial] * 100)}
				if mundo.partida.turno - ultima >= 20:
					mundo.partida.banderas[marca] = mundo.partida.turno
					mundo.hecho("carencia", texto, asentamiento.faccion, asentamiento.id, E.IMPORTANTE, **huecos)
				if asentamiento.faccion == mundo.partida.jugador:
					mundo.avisar("poblacion", texto, E.IMPORTANTE, asentamiento.id, "hambre", "", **huecos)
		if asentamiento.cohortes.total() < 1.0:
			_abandonar(mundo, asentamiento, "Los últimos habitantes de {lugar} mueren o se marchan; el lugar queda abandonado.")
			continue
		_tipo_por_tamano(mundo, asentamiento)
	_migracion(mundo)
	_refugiados(mundo)


# --- Órdenes ------------------------------------------------------------------------

def _propio(mundo: Mundo, orden: dict[str, Any], clave: str = "asentamiento") -> tuple[E.Faccion | None, E.Asentamiento | None, Resultado | None]:
	"""Facción que ordena y asentamiento suyo nombrado en la orden, o el rechazo que corresponda."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None or not faccion.viva:
		return None, None, mal("No existe la facción que da la orden.")
	asentamiento = mundo.partida.asentamientos.get(str(orden.get(clave, "")))
	if asentamiento is None or asentamiento.abandonado:
		return faccion, None, mal("Ese asentamiento no existe o está abandonado.")
	if asentamiento.faccion != faccion.id:
		return faccion, None, mal("{lugar} no es tuyo.", lugar=asentamiento.nombre)
	return faccion, asentamiento, None


def region_libre(mundo: Mundo, region: str) -> bool:
	"""¿No hay ningún asentamiento vivo en esa región?"""
	return not any(a.region == region and not a.abandonado for a in mundo.partida.asentamientos.values())


def regiones_alcanzables(mundo: Mundo, faccion: E.Faccion, cuerpo: str) -> list[str]:
	"""Regiones libres del cuerpo a las que la facción puede llegar a pie: las vecinas de las que ya habita."""
	biosfera = mundo.partida.biosferas.get(cuerpo)
	if biosfera is None:
		return []
	propias = {a.region for a in mundo.partida.asentamientos_de(faccion.id) if a.cuerpo == cuerpo}
	alcanzables: set[str] = set()
	for region in propias:
		habitat = biosfera.habitats.get(region)
		if habitat is None:
			continue
		vecinos = habitat.vecinos or [h for h in biosfera.habitats if h != region]
		alcanzables.update(vecinos)
	return sorted(r for r in alcanzables if r in biosfera.habitats and region_libre(mundo, r))


def _fundar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Funda un asentamiento con colonos y existencias de otro propio, en una región libre y alcanzable."""
	faccion, origen, rechazo = _propio(mundo, orden, "origen")
	if rechazo or faccion is None or origen is None:
		return rechazo or mal("Orden incompleta.")
	region = str(orden.get("region", ""))
	colonos = float(orden.get("poblacion", 0) or 0)
	minimo = float(_aj(mundo, "colonos_minimos", 20.0))
	if colonos < minimo:
		return mal("Hacen falta al menos {n} colonos para fundar un asentamiento.", n=int(minimo))
	if origen.cohortes.total() - colonos < minimo:
		return mal("{lugar} tiene {hay} habitantes; no puede ceder {n} colonos y quedarse con al menos {minimo}.", lugar=origen.nombre,
			hay=int(origen.cohortes.total()), n=int(colonos), minimo=int(minimo))
	biosfera = mundo.partida.biosferas.get(origen.cuerpo)
	if biosfera is not None:
		if region not in biosfera.habitats:
			return mal("Esa región no existe en este mundo.")
		if region not in regiones_alcanzables(mundo, faccion, origen.cuerpo):
			if not region_libre(mundo, region):
				return mal("Ya hay un asentamiento en esa región.")
			return mal("Esa región no es vecina de ninguna que habites; todavía no se puede llegar.")
	elif not region or not region_libre(mundo, region):
		return mal("Ya hay un asentamiento en esa región o no se ha indicado ninguna.")
	equipaje = {str(r): float(c) for r, c in dict(orden.get("inventario") or {}).items() if float(c) > 0}
	faltas = comun.falta_para(origen.inventario, equipaje)
	if faltas:
		recurso = sorted(faltas)[0]
		nombre = mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)
		return mal("{lugar} no tiene bastante {recurso} para la expedición: faltan {n}.", lugar=origen.nombre, recurso=nombre, n=round(faltas[recurso], 1))
	nuevo = comun.fundar_asentamiento(mundo, faccion, region, origen.cuerpo, 0.0, "campamento", str(orden.get("nombre", "")))
	nuevo.especies = {}
	nuevo.soporte_vital = origen.soporte_vital
	mover_poblacion(origen, nuevo, colonos)
	for recurso, cantidad in sorted(equipaje.items()):
		sacado = comun.sacar(origen.inventario, recurso, cantidad)
		comun.apuntar_flujo(origen, recurso, "exportado", sacado)
		comun.meter(nuevo.inventario, recurso, sacado)
		comun.apuntar_flujo(nuevo, recurso, "importado", sacado)
	resultado = bien("{n} colonos de {origen} fundan {lugar}.", n=int(colonos), origen=origen.nombre, lugar=nuevo.nombre)
	resultado.datos["asentamiento"] = nuevo.id
	return resultado


def _trasladar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Traslada habitantes entre dos asentamientos propios del mismo mundo o unidos por una ruta."""
	faccion, origen, rechazo = _propio(mundo, orden, "origen")
	if rechazo or faccion is None or origen is None:
		return rechazo or mal("Orden incompleta.")
	_f, destino, rechazo = _propio(mundo, orden, "destino")
	if rechazo or destino is None:
		return rechazo or mal("Orden incompleta.")
	if destino.id == origen.id:
		return mal("El origen y el destino son el mismo lugar.")
	cantidad = float(orden.get("cantidad", 0) or 0)
	if cantidad <= 0:
		return mal("Indica cuántos habitantes se trasladan.")
	if origen.cuerpo != destino.cuerpo:
		unidos = any(r.activa and not r.interrumpida_por and {r.origen, r.destino} == {origen.id, destino.id} for r in mundo.partida.rutas.values())
		if not unidos:
			return mal("{origen} y {destino} están en mundos distintos y no hay una ruta activa entre ellos.", origen=origen.nombre, destino=destino.nombre)
	if origen.cohortes.total() - cantidad < 1.0:
		return mal("{lugar} solo tiene {hay} habitantes. Para vaciarlo del todo usa la orden de abandonar.", lugar=origen.nombre, hay=int(origen.cohortes.total()))
	movidos = mover_poblacion(origen, destino, cantidad)
	return bien("{n} habitantes se trasladan de {origen} a {destino}.", n=int(movidos), origen=origen.nombre, destino=destino.nombre)


def _renombrar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Cambia el nombre de un asentamiento propio."""
	_faccion, asentamiento, rechazo = _propio(mundo, orden)
	if rechazo or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	nombre = str(orden.get("nombre", "")).strip()
	if not nombre or len(nombre) > 60:
		return mal("El nombre debe tener entre 1 y 60 caracteres.")
	anterior = asentamiento.nombre
	asentamiento.nombre = nombre
	mundo.hecho("renombrar", "{anterior} pasa a llamarse {lugar}.", asentamiento.faccion, asentamiento.id, E.DETALLE, anterior=anterior, lugar=nombre)
	return bien("{anterior} pasa a llamarse {lugar}.", anterior=anterior, lugar=nombre)


def _abandonar_orden(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Evacúa un asentamiento hacia otro propio y lo abandona."""
	faccion, asentamiento, rechazo = _propio(mundo, orden)
	if rechazo or faccion is None or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	destino = mundo.partida.asentamientos.get(str(orden.get("destino", "")))
	if destino is None:
		otros = [a for a in mundo.partida.asentamientos_de(faccion.id) if a.id != asentamiento.id and a.cuerpo == asentamiento.cuerpo]
		otros = otros or [a for a in mundo.partida.asentamientos_de(faccion.id) if a.id != asentamiento.id]
		if not otros:
			return mal("No tienes otro asentamiento al que evacuar a la población de {lugar}.", lugar=asentamiento.nombre)
		destino = max(otros, key=lambda a: (a.bienestar, a.id))
	elif destino.faccion != faccion.id or destino.abandonado or destino.id == asentamiento.id:
		return mal("El destino de la evacuación no es válido.")
	evacuados = mover_poblacion(asentamiento, destino, asentamiento.cohortes.total())
	_abandonar(mundo, asentamiento, "{lugar} se evacúa y queda abandonado.")
	if faccion.capital == asentamiento.id:
		faccion.capital = ""
		comun.capital_de(mundo, faccion)
	return bien("{n} habitantes de {lugar} se evacúan a {destino}.", n=int(evacuados), lugar=asentamiento.nombre, destino=destino.nombre)


ORDENES = {
	"fundar_asentamiento": _fundar,
	"trasladar_poblacion": _trasladar,
	"renombrar_asentamiento": _renombrar,
	"abandonar_asentamiento": _abandonar_orden,
}


# --- Consultas ---------------------------------------------------------------------

def resumen_asentamiento(mundo: Mundo, id_asentamiento: str) -> dict[str, Any]:
	"""Datos principales de un asentamiento para la interfaz y la IA."""
	a = mundo.partida.asentamientos.get(id_asentamiento)
	if a is None:
		return {}
	t = tasas(mundo, a)
	adultos = a.cohortes.adultos
	return {
		"id": a.id, "nombre": a.nombre, "tipo": a.tipo, "faccion": a.faccion, "region": a.region, "cuerpo": a.cuerpo,
		"abandonado": a.abandonado, "poblacion": a.cohortes.total(), "jovenes": a.cohortes.jovenes, "adultos": adultos,
		"mayores": a.cohortes.mayores, "especies": dict(a.especies), "salud": a.salud, "educacion": a.educacion,
		"bienestar": a.bienestar, "desigualdad": a.desigualdad, "desempleo": a.desempleo, "descontento": a.descontento,
		"capacidad_vivienda": t["capacidad_vivienda"], "hacinamiento": t["hacinamiento"], "soporte_vital": t["soporte_vital"],
		"carencias": dict(a.carencias), "causas": dict(a.causas), "cobertura": dict(a.cobertura), "autonomia": a.autonomia,
		"turnos_sin_suministro": a.turnos_sin_suministro,
	}


def explicar_crecimiento(mundo: Mundo, id_asentamiento: str) -> list[tuple[str, dict[str, Any]]]:
	"""Frases (plantilla y huecos) que explican por qué la población crece o mengua."""
	a = mundo.partida.asentamientos.get(id_asentamiento)
	if a is None or a.abandonado:
		return []
	t = tasas(mundo, a)
	total = max(1.0, a.cohortes.total())
	nacen = a.cohortes.adultos * t["natalidad"]
	base = (a.cohortes.jovenes * float(_aj(mundo, "mortalidad_jovenes", 0.012)) + a.cohortes.adultos * float(_aj(mundo, "mortalidad_adultos", 0.008))
		+ a.cohortes.mayores * float(_aj(mundo, "mortalidad_mayores", 0.06)))
	mueren = base * t["mortalidad"]
	frases: list[tuple[str, dict[str, Any]]] = [
		("Nacen unos {nacen} y mueren unos {mueren} por turno: el saldo es de {saldo} sobre {total} habitantes.",
			{"nacen": int(nacen), "mueren": int(mueren), "saldo": int(nacen - mueren), "total": int(total)}),
	]
	if t["alimento"] < 0.99:
		frases.append(("Solo se cubre el {n} por ciento del alimento: nacen menos y mueren más.", {"n": int(t["alimento"] * 100)}))
	if t["agua"] < 0.99:
		frases.append(("Solo se cubre el {n} por ciento del agua: la mortalidad sube mucho.", {"n": int(t["agua"] * 100)}))
	if t["hacinamiento"] > 1.0:
		frases.append(("Hay {total} habitantes y vivienda para {capacidad}: el hacinamiento frena los nacimientos.", {"total": int(total), "capacidad": int(t["capacidad_vivienda"])}))
	if t["soporte_vital"] < 0.99:
		frases.append(("El soporte vital solo protege al {n} por ciento de quienes lo necesitan.", {"n": int(t["soporte_vital"] * 100)}))
	if t["salud"] < 0.4:
		frases.append(("La salud es baja ({n} por ciento) y aumenta la mortalidad.", {"n": int(t["salud"] * 100)}))
	if t["contaminacion"] > 0.2:
		frases.append(("La contaminación de la región ({n} por ciento) daña la salud.", {"n": int(t["contaminacion"] * 100)}))
	if t["educacion"] > 0.4:
		frases.append(("Con una educación del {n} por ciento las familias tienen menos hijos.", {"n": int(t["educacion"] * 100)}))
	if len(frases) == 1 and nacen >= mueren:
		frases.append(("No hay ningún freno importante al crecimiento.", {}))
	return frases


def esperanza_de_vida(mundo: Mundo, id_asentamiento: str) -> float:
	"""Esperanza de vida aproximada, en turnos, con las tasas actuales."""
	a = mundo.partida.asentamientos.get(id_asentamiento)
	if a is None or a.abandonado:
		return 0.0
	t = tasas(mundo, a)
	media = (float(_aj(mundo, "mortalidad_jovenes", 0.012)) + float(_aj(mundo, "mortalidad_adultos", 0.008)) + float(_aj(mundo, "mortalidad_mayores", 0.06))) / 3.0
	tasa = media * t["mortalidad"]
	return 0.0 if tasa <= 0 or math.isnan(tasa) else 1.0 / tasa
