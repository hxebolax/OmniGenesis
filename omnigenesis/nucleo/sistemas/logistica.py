"""Logística: rutas de suministro y de comercio, mercancía en tránsito y dependencia de las colonias.

**Entidades**: ``Ruta`` (origen, destino, tipo, capacidad, carga, tránsito, interrupción).

**Unidades**: unidades de recurso por turno; el viaje se mide en turnos.

**Invariantes**:

- Lo que sale de un asentamiento se apunta como ``exportado`` y lo que llega como ``importado``;
  entre medias está en ``Ruta.en_transito``. Nunca se duplica ni se pierde.
- Una ruta interrumpida no mueve nada y retiene lo que llevaba en camino.
- Una ruta ligada a un tratado se cierra cuando el tratado deja de estar vigente.

Motivos de interrupción (``Ruta.interrumpida_por``): ``guerra`` y ``combustible`` se levantan
solos cuando desaparece la causa; ``orden``, ``bloqueo``, ``crisis`` y cualquier otro que ponga
otro sistema con ``interrumpir`` duran hasta que alguien llame a ``restablecer``.
"""

from __future__ import annotations

import math
from typing import Any

from .. import comun
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import economia as ECO
from . import infraestructura as INF
from . import poblacion as POB

FASES = ("social",)

TIPOS = INF.TIPOS_TRANSPORTE
# Combustible que gasta el origen por unidad transportada, y coste en dinero por unidad.
COMBUSTIBLE = {"terrestre": 0.0, "maritima": 0.0, "aerea": 0.02, "orbital": 0.05, "interplanetaria": 0.05, "interestelar": 0.1}
COSTE = {"terrestre": 0.01, "maritima": 0.005, "aerea": 0.03, "orbital": 0.05, "interplanetaria": 0.08, "interestelar": 0.15}
SE_LEVANTAN_SOLOS = ("guerra", "combustible")


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	"""Ajuste del grupo «logistica»."""
	return mundo.ajuste("logistica", clave, de_serie)


def _extremos(mundo: Mundo, ruta: E.Ruta) -> tuple[E.Asentamiento | None, E.Asentamiento | None]:
	"""Asentamientos de los dos extremos de una ruta."""
	return mundo.partida.asentamientos.get(ruta.origen), mundo.partida.asentamientos.get(ruta.destino)


def _rutas_de(mundo: Mundo) -> dict[str, list[E.Ruta]]:
	"""Rutas que tocan cada asentamiento, en el orden de la partida (caché de un turno).

	Con cientos de rutas, recorrerlas todas para cada ruta era lo más caro de la logística. El índice solo
	dice qué rutas mirar: lo que se lee de cada una (si está activa, lo que lleva en camino) se lee en el
	momento, así que el resultado es el mismo que recorriéndolas todas.
	"""
	rutas = mundo.partida.rutas
	guardado = mundo.cache.get("logistica_rutas_de")
	if guardado is not None and guardado[0] == len(rutas):
		return guardado[1]
	indice: dict[str, list[E.Ruta]] = {}
	for r in rutas.values():
		indice.setdefault(r.origen, []).append(r)
		if r.destino != r.origen:
			indice.setdefault(r.destino, []).append(r)
	mundo.cache["logistica_rutas_de"] = (len(rutas), indice)
	return indice


def capacidad_ruta(mundo: Mundo, ruta: E.Ruta) -> float:
	"""Carga por turno y sentido: la del extremo más débil, repartida entre sus rutas del mismo tipo."""
	origen, destino = _extremos(mundo, ruta)
	if origen is None or destino is None:
		return 0.0
	capacidad = math.inf
	rutas_de = _rutas_de(mundo)
	for extremo in (origen, destino):
		iguales = sum(1 for r in rutas_de.get(extremo.id, ()) if r.activa and r.tipo == ruta.tipo)
		recordado = mundo.cache.get("logistica_transporte")
		if recordado is None:
			transporte = INF.capacidad_transporte(mundo, extremo, ruta.tipo)
		else:
			# Mientras se despachan las rutas del turno no cambian ni los edificios ni la gente del asentamiento.
			clave = (extremo.id, ruta.tipo)
			if clave not in recordado:
				recordado[clave] = INF.capacidad_transporte(mundo, extremo, ruta.tipo)
			transporte = recordado[clave]
		capacidad = min(capacidad, transporte / max(1, iguales))
	return max(0.0, capacidad)


def enviar(mundo: Mundo, ruta: E.Ruta, origen: E.Asentamiento, destino: E.Asentamiento, recurso: str, cantidad: float) -> float:
	"""Saca mercancía del origen y la pone en camino (o la entrega, si el viaje es inmediato)."""
	sacado = comun.sacar(origen.inventario, recurso, cantidad)
	if sacado <= 0.0:
		return 0.0
	comun.apuntar_flujo(origen, recurso, "exportado", sacado)
	ruta.movido_ultimo[recurso] = ruta.movido_ultimo.get(recurso, 0.0) + sacado
	if ruta.turnos_viaje <= 0:
		comun.meter(destino.inventario, recurso, sacado)
		comun.apuntar_flujo(destino, recurso, "importado", sacado)
	else:
		ruta.en_transito.append({"recurso": recurso, "cantidad": sacado, "llega": mundo.partida.turno + ruta.turnos_viaje, "hacia": destino.id})
	return sacado


def _entregar(mundo: Mundo, ruta: E.Ruta, todo: bool = False) -> None:
	"""Entrega lo que ya ha llegado (o todo, al cerrar la ruta)."""
	p = mundo.partida
	pendientes: list[dict[str, Any]] = []
	for envio in ruta.en_transito:
		if not todo and int(envio["llega"]) > p.turno:
			pendientes.append(envio)
			continue
		destino = p.asentamientos.get(str(envio["hacia"]))
		if destino is None:
			otro = ruta.origen if envio["hacia"] == ruta.destino else ruta.destino
			destino = p.asentamientos.get(otro)
		if destino is None:
			continue
		comun.meter(destino.inventario, str(envio["recurso"]), float(envio["cantidad"]))
		comun.apuntar_flujo(destino, str(envio["recurso"]), "importado", float(envio["cantidad"]))
	ruta.en_transito = pendientes


def interrumpir(mundo: Mundo, ruta: E.Ruta, motivo: str) -> None:
	"""Interrumpe una ruta por el motivo dado y lo cuenta. Lo usan guerras, crisis y bloqueos."""
	if not ruta.activa or ruta.interrumpida_por == motivo:
		return
	ruta.interrumpida_por = motivo or "orden"
	origen, destino = _extremos(mundo, ruta)
	plantilla, huecos = _frase_motivo(ruta.interrumpida_por)
	mundo.contar("ruta", "La ruta entre {origen} y {destino} queda interrumpida. " + plantilla, ruta.faccion, ruta.destino, E.IMPORTANTE, "logistica",
		"aviso_importante", origen=origen.nombre if origen else "?", destino=destino.nombre if destino else "?", **huecos)


def restablecer(mundo: Mundo, ruta: E.Ruta) -> None:
	"""Vuelve a abrir una ruta interrumpida."""
	if not ruta.activa or not ruta.interrumpida_por:
		return
	ruta.interrumpida_por = ""
	origen, destino = _extremos(mundo, ruta)
	mundo.contar("ruta", "La ruta entre {origen} y {destino} vuelve a funcionar.", ruta.faccion, ruta.destino, E.NORMAL, "logistica", "comercio",
		origen=origen.nombre if origen else "?", destino=destino.nombre if destino else "?")


def cerrar(mundo: Mundo, ruta: E.Ruta, motivo: str = "") -> None:
	"""Cierra una ruta para siempre. Lo que iba en camino se entrega."""
	if not ruta.activa:
		return
	_entregar(mundo, ruta, todo=True)
	ruta.activa = False
	ruta.interrumpida_por = motivo
	ruta.capacidad = 0.0


def _frase_motivo(motivo: str) -> tuple[str, dict[str, Any]]:
	"""Frase que explica un motivo de interrupción."""
	frases = {
		"guerra": "Hay guerra entre sus extremos.",
		"combustible": "El origen se ha quedado sin combustible para los transportes.",
		"bloqueo": "Un bloqueo enemigo corta el paso.",
		"crisis": "Una crisis ha dejado la vía intransitable.",
		"orden": "Se ha cerrado por orden del gobierno.",
		"tratado": "El tratado que la amparaba ya no está en vigor.",
		"abandono": "Uno de sus extremos ya no existe.",
		"capacidad": "No queda capacidad de transporte en alguno de sus extremos.",
		"asentamiento abandonado": "Uno de sus extremos ya no existe.",
		"ocupacion": "Uno de sus extremos está ocupado por otro pueblo.",
		"sanciones": "Hay sanciones comerciales entre sus extremos.",
		"aislamiento": "Uno de sus extremos se ha aislado del exterior.",
		"cuarentena": "Hay una cuarentena en vigor.",
		"pandemia": "Una pandemia obliga a cerrar el paso.",
		"colapso_logistico": "El transporte se ha venido abajo y nada circula.",
	}
	if motivo in frases:
		return frases[motivo], {}
	# Un motivo que no se conoce (lo puede traer el contenido de un mod) no se enseña tal cual: es una clave interna.
	return "Algo ha dejado la vía intransitable.", {}


def _consumo(asentamiento: E.Asentamiento, recurso: str) -> float:
	"""Lo que el asentamiento ha necesitado este turno de un recurso (consumido más lo que le faltó)."""
	return asentamiento.flujos.get(recurso, {}).get("consumido", 0.0) + asentamiento.carencias.get(recurso, 0.0)


def _demanda_talleres(mundo: Mundo, asentamiento: E.Asentamiento) -> dict[str, float]:
	"""Materia prima que los edificios encendidos gastarían por turno a pleno rendimiento.

	Hace falta porque un taller parado por falta de materia no consume nada, y sin consumo la
	ruta no sabría que tiene que traérsela.
	"""
	cache = mundo.cache.setdefault("logistica_talleres", {})
	if asentamiento.id in cache:
		return cache[asentamiento.id]
	catalogo = mundo.contenido.de("edificios")
	demanda: dict[str, float] = {}
	for identificador, edificado in asentamiento.edificios.items():
		if not edificado.activo or edificado.cantidad <= 0 or edificado.causa == "sin_demanda":
			continue
		for recurso, cantidad in catalogo.get(identificador, {}).get("entradas", {}).items():
			if recurso not in POB.NO_ALMACENABLES:
				demanda[recurso] = demanda.get(recurso, 0.0) + float(cantidad) * edificado.cantidad
	cache[asentamiento.id] = demanda
	return demanda


def _gasto(mundo: Mundo, asentamiento: E.Asentamiento, recurso: str) -> float:
	"""Gasto por turno de un recurso: el real o, si es mayor, el que tendrían sus talleres con materia."""
	return max(_consumo(asentamiento, recurso), _demanda_talleres(mundo, asentamiento).get(recurso, 0.0))


def _pendiente_obras(mundo: Mundo, asentamiento: E.Asentamiento) -> dict[str, float]:
	"""Materiales que aún piden las obras en cola."""
	recordado = mundo.cache.get("logistica_obras")
	if recordado is not None:
		# Mientras se despachan las rutas del turno las obras no cambian: se calcula una vez por asentamiento.
		if asentamiento.id not in recordado:
			recordado[asentamiento.id] = _pendiente_obras_ahora(mundo, asentamiento)
		return recordado[asentamiento.id]
	return _pendiente_obras_ahora(mundo, asentamiento)


def _pendiente_obras_ahora(mundo: Mundo, asentamiento: E.Asentamiento) -> dict[str, float]:
	"""Materiales que aún piden las obras en cola, calculados en el momento."""
	catalogo = mundo.contenido.de("edificios")
	pendiente: dict[str, float] = {}
	for obra in asentamiento.obras:
		if obra.desmantelar:
			continue
		for recurso, cantidad in catalogo.get(obra.edificio, {}).get("coste", {}).items():
			resto = cantidad * obra.cantidad - obra.pagado.get(recurso, 0.0)
			if resto > 0.0:
				pendiente[recurso] = pendiente.get(recurso, 0.0) + resto
	# El astillero es una obra más: lo que pide la nave que tiene en grada también hay que traerlo.
	for pedido in mundo.partida.astilleros.get(asentamiento.id, [])[:1]:
		diseno = mundo.partida.disenos.get(str(pedido.get("diseno")))
		coste = diseno.coste if diseno is not None and isinstance(diseno.coste, dict) else {}
		avance = float(pedido.get("progreso", 0.0))
		for recurso, cantidad in coste.items():
			resto = float(cantidad) * max(0.0, 1.0 - avance) * (1.5 if pedido.get("prototipo") else 1.0)
			if resto > 0.0 and recurso not in POB.NO_ALMACENABLES:
				pendiente[recurso] = pendiente.get(recurso, 0.0) + resto
	return pendiente


def _falta_propia(mundo: Mundo, asentamiento: E.Asentamiento) -> dict[str, float]:
	"""Lo que a un asentamiento le falta de cada recurso para su consumo y sus obras (caché de un turno)."""
	cache = mundo.cache.setdefault("logistica_falta", {})
	if asentamiento.id in cache:
		return cache[asentamiento.id]
	reserva = float(_aj(mundo, "reserva_destino", 4.0))
	obras = _pendiente_obras(mundo, asentamiento)
	faltas: dict[str, float] = {}
	for recurso in set(asentamiento.carencias) | set(obras) | set(_demanda_talleres(mundo, asentamiento)) | {r for r in asentamiento.flujos if asentamiento.flujos[r].get("consumido", 0.0) > 0.0}:
		if recurso in POB.NO_ALMACENABLES:
			continue
		falta = _gasto(mundo, asentamiento, recurso) * reserva + obras.get(recurso, 0.0) - asentamiento.inventario.get(recurso, 0.0)
		if falta > 1e-6:
			faltas[recurso] = falta
	cache[asentamiento.id] = faltas
	return faltas


def _falta_de_paso(mundo: Mundo, ruta: E.Ruta, desde: E.Asentamiento, hacia: E.Asentamiento) -> dict[str, float]:
	"""Lo que piden los vecinos de ``hacia`` (por otras rutas propias y abiertas) y debe pasar por él.

	Sin esto una red con un nudo central no reparte: el puesto minero pide herramientas a la
	capital, la capital no las tiene, y el pueblo que las tiene de sobra solo mira a la capital.
	Se mira un solo salto: lo que llega al nudo sale hacia el vecino en el turno siguiente.
	"""
	indice = mundo.cache.get("logistica_vecinos")
	if indice is None:
		indice = {}
		for otra in mundo.partida.rutas.values():
			if otra.activa and not otra.interrumpida_por and otra.automatica and not otra.carga:
				indice.setdefault(otra.origen, []).append((otra.id, otra.destino))
				indice.setdefault(otra.destino, []).append((otra.id, otra.origen))
		mundo.cache["logistica_vecinos"] = indice
	total: dict[str, float] = {}
	for id_ruta, id_vecino in indice.get(hacia.id, []):
		if id_ruta == ruta.id or id_vecino == desde.id:
			continue
		vecino = mundo.partida.asentamientos.get(id_vecino)
		if vecino is None or vecino.abandonado or vecino.faccion != hacia.faccion or vecino.faccion != desde.faccion:
			continue
		for recurso, falta in _falta_propia(mundo, vecino).items():
			total[recurso] = total.get(recurso, 0.0) + falta
	return total


def _plan_automatico(mundo: Mundo, ruta: E.Ruta, desde: E.Asentamiento, hacia: E.Asentamiento) -> list[tuple[str, float]]:
	"""Qué conviene llevar de un extremo al otro: lo que falta allí y sobra aquí, lo esencial primero."""
	reserva_destino = float(_aj(mundo, "reserva_destino", 4.0))
	reserva_origen = float(_aj(mundo, "reserva_origen", 6.0))
	obras_hacia = _pendiente_obras(mundo, hacia)
	obras_desde = _pendiente_obras(mundo, desde)
	de_paso = _falta_de_paso(mundo, ruta, desde, hacia)
	en_camino: dict[str, float] = {}
	for otra in _rutas_de(mundo).get(hacia.id, ()):
		for envio in otra.en_transito:
			if envio["hacia"] == hacia.id:
				en_camino[str(envio["recurso"])] = en_camino.get(str(envio["recurso"]), 0.0) + float(envio["cantidad"])
	plan: list[tuple[str, float]] = []
	talleres_hacia = _demanda_talleres(mundo, hacia)
	talleres_desde = _demanda_talleres(mundo, desde)
	flujos_hacia, flujos_desde = hacia.flujos, desde.flujos
	carencias_hacia, carencias_desde = hacia.carencias, desde.carencias
	vacio: dict[str, float] = {}
	candidatos = set(carencias_hacia) | set(obras_hacia) | set(de_paso) | set(talleres_hacia) | {r for r in flujos_hacia if flujos_hacia[r].get("consumido", 0.0) > 0.0}
	for recurso in sorted(candidatos, key=lambda r: (r not in POB.ESENCIALES, r)):
		if recurso in POB.NO_ALMACENABLES:
			continue
		# Lo mismo que ``_gasto`` para cada extremo, sin repetir las consultas que no cambian de un recurso a otro.
		gasto_hacia = max(flujos_hacia.get(recurso, vacio).get("consumido", 0.0) + carencias_hacia.get(recurso, 0.0), talleres_hacia.get(recurso, 0.0))
		gasto_desde = max(flujos_desde.get(recurso, vacio).get("consumido", 0.0) + carencias_desde.get(recurso, 0.0), talleres_desde.get(recurso, 0.0))
		tiene_hacia = hacia.inventario.get(recurso, 0.0) + en_camino.get(recurso, 0.0)
		tiene_desde = desde.inventario.get(recurso, 0.0) - obras_desde.get(recurso, 0.0)
		falta = gasto_hacia * reserva_destino + obras_hacia.get(recurso, 0.0) + de_paso.get(recurso, 0.0) - tiene_hacia
		# Lo que sobra con holgura se envía sin más. Si el origen también anda justo, se reparte:
		# los dos extremos quedan con los mismos turnos de reserva y el origen nunca con menos de uno.
		sobra = tiene_desde - gasto_desde * reserva_origen
		if sobra < falta and gasto_desde + gasto_hacia > 0.0:
			turnos_comunes = (tiene_desde + tiene_hacia) / (gasto_desde + gasto_hacia)
			sobra = max(sobra, tiene_desde - gasto_desde * max(1.0, turnos_comunes))
		cantidad = min(falta, sobra)
		if cantidad > 1e-6:
			plan.append((recurso, cantidad))
	return plan


def _despachar(mundo: Mundo, ruta: E.Ruta, origen: E.Asentamiento, destino: E.Asentamiento) -> None:
	"""Mueve la carga de un turno por una ruta abierta."""
	p = mundo.partida
	faccion_origen = p.facciones.get(origen.faccion)
	faccion_destino = p.facciones.get(destino.faccion)
	ruta.capacidad = capacidad_ruta(mundo, ruta)
	if ruta.capacidad <= 0.0:
		return
	sentidos: list[tuple[E.Asentamiento, E.Asentamiento, list[tuple[str, float]]]] = []
	if ruta.automatica and not ruta.carga:
		sentidos.append((origen, destino, _plan_automatico(mundo, ruta, origen, destino)))
		sentidos.append((destino, origen, _plan_automatico(mundo, ruta, destino, origen)))
	else:
		sentidos.append((origen, destino, [(r, c) for r, c in sorted(ruta.carga.items()) if c > 0.0]))
	gasto_por_unidad = COMBUSTIBLE.get(ruta.tipo, 0.0)
	coste_por_unidad = float(_aj(mundo, "coste_" + ruta.tipo, COSTE.get(ruta.tipo, 0.0)))
	sin_combustible = False
	for desde, hacia, plan in sentidos:
		libre = ruta.capacidad
		vendedor = p.facciones.get(desde.faccion)
		comprador = p.facciones.get(hacia.faccion)
		for recurso, cantidad in plan:
			cantidad = min(cantidad, libre, desde.inventario.get(recurso, 0.0))
			if cantidad <= 1e-9:
				continue
			if gasto_por_unidad > 0.0 and recurso != "combustible":
				posible = desde.inventario.get("combustible", 0.0) / gasto_por_unidad
				if posible < cantidad:
					sin_combustible = sin_combustible or posible <= 1e-9
					cantidad = posible
				if cantidad <= 1e-9:
					continue
			if vendedor is not None and comprador is not None and vendedor.id != comprador.id:
				# Comercio entre facciones: el comprador paga al precio del vendedor y solo lo que puede pagar.
				precio = desde.precios.get(recurso, ECO.valor_base(mundo, recurso))
				if precio > 0.0:
					cantidad = min(cantidad, max(0.0, comprador.tesoro) / precio)
				if cantidad <= 1e-9:
					continue
				pago = cantidad * precio
				comprador.tesoro -= pago
				vendedor.tesoro += pago
				comprador.gastos_ultimo["importaciones"] = comprador.gastos_ultimo.get("importaciones", 0.0) + pago
				vendedor.ingresos_ultimo["exportaciones"] = vendedor.ingresos_ultimo.get("exportaciones", 0.0) + pago
			enviado = enviar(mundo, ruta, desde, hacia, recurso, cantidad)
			libre -= enviado
			if gasto_por_unidad > 0.0 and recurso != "combustible":
				quemado = comun.sacar(desde.inventario, "combustible", enviado * gasto_por_unidad)
				comun.apuntar_flujo(desde, "combustible", "consumido", quemado)
			pagador = faccion_origen if desde is origen else faccion_destino
			if pagador is not None and enviado > 0.0:
				coste = enviado * coste_por_unidad
				pagado = min(coste, max(0.0, pagador.tesoro))
				pagador.tesoro -= pagado
				# Lo que el tesoro no alcanza a pagar se queda a deber a los transportistas.
				pagador.deuda += coste - pagado
				pagador.gastos_ultimo["logistica"] = pagador.gastos_ultimo.get("logistica", 0.0) + coste
	if sin_combustible and not ruta.movido_ultimo:
		interrumpir(mundo, ruta, "combustible")


def _revisar(mundo: Mundo, ruta: E.Ruta) -> bool:
	"""Comprueba si la ruta puede funcionar este turno. Devuelve si está abierta."""
	p = mundo.partida
	origen, destino = _extremos(mundo, ruta)
	if origen is None or destino is None or origen.abandonado or destino.abandonado:
		cerrar(mundo, ruta, "abandono")
		return False
	if ruta.tratado:
		tratado = p.tratados.get(ruta.tratado)
		if tratado is None or not tratado.vigente:
			cerrar(mundo, ruta, "tratado")
			mundo.contar("ruta", "La ruta comercial entre {origen} y {destino} se cierra: el tratado que la amparaba ya no está en vigor.", ruta.faccion,
				ruta.destino, E.IMPORTANTE, "logistica", "aviso_importante", origen=origen.nombre, destino=destino.nombre)
			return False
	elif origen.faccion != destino.faccion:
		# Un extremo ha cambiado de manos y no hay tratado que ampare el comercio.
		cerrar(mundo, ruta, "tratado")
		return False
	guerra = comun.en_guerra(mundo, origen.faccion, destino.faccion)
	if guerra and ruta.interrumpida_por != "guerra":
		interrumpir(mundo, ruta, "guerra")
	elif not guerra and ruta.interrumpida_por == "guerra":
		restablecer(mundo, ruta)
	if ruta.interrumpida_por == "combustible" and origen.inventario.get("combustible", 0.0) > 0.0:
		restablecer(mundo, ruta)
	return not ruta.interrumpida_por


def _suministros(mundo: Mundo) -> None:
	"""Mide la dependencia de cada asentamiento y explica las carencias que vienen de una ruta cortada."""
	p = mundo.partida
	por_extremo: dict[str, list[E.Ruta]] = {}
	for ruta in p.rutas.values():
		if ruta.activa:
			por_extremo.setdefault(ruta.origen, []).append(ruta)
			por_extremo.setdefault(ruta.destino, []).append(ruta)
	for asentamiento in p.asentamientos.values():
		if asentamiento.abandonado:
			continue
		propia = 1.0
		for esencial in POB.ESENCIALES:
			necesario = _consumo(asentamiento, esencial)
			if necesario > 0.0:
				propia = min(propia, comun.limitar(asentamiento.flujos.get(esencial, {}).get("producido", 0.0) / necesario))
		asentamiento.autonomia = comun.limitar(asentamiento.autonomia + 0.25 * (propia - asentamiento.autonomia))
		faltan = sorted(r for r in asentamiento.carencias if r in POB.ESENCIALES)
		rutas = por_extremo.get(asentamiento.id, [])
		cortadas = [r for r in rutas if r.interrumpida_por]
		if not faltan or (rutas and not cortadas) or (not rutas and asentamiento.tipo not in POB.TIPOS_FIJOS):
			asentamiento.turnos_sin_suministro = 0
			continue
		asentamiento.turnos_sin_suministro += 1
		lista = ", ".join(ECO.nombre_recurso(mundo, r) for r in faltan)
		if cortadas:
			ruta = sorted(cortadas, key=lambda r: r.id)[0]
			for recurso in faltan:
				asentamiento.causas[recurso] = f"ruta_interrumpida:{ruta.id}"
			if asentamiento.turnos_sin_suministro == 1 or asentamiento.turnos_sin_suministro % 5 == 0:
				otro = p.asentamientos.get(ruta.origen if ruta.destino == asentamiento.id else ruta.destino)
				plantilla, huecos = _frase_motivo(ruta.interrumpida_por)
				mundo.contar("suministro", "{lugar} lleva sin recibir suministros estos turnos: {n}. Le falta {lista}. Su ruta con {otro} está interrumpida. " + plantilla
					+ " Restablecerla permitirá que se recupere.", asentamiento.faccion, asentamiento.id, E.CRITICO if asentamiento.turnos_sin_suministro >= 5 else E.IMPORTANTE,
					"logistica", "aviso_importante", lugar=asentamiento.nombre, n=asentamiento.turnos_sin_suministro, lista=lista, otro=otro.nombre if otro else "?", **huecos)
		else:
			for recurso in faltan:
				asentamiento.causas[recurso] = "sin_ruta"
			if asentamiento.turnos_sin_suministro == 1 or asentamiento.turnos_sin_suministro % 5 == 0:
				mundo.contar("suministro", "{lugar} no produce lo que necesita y no le llega ninguna ruta de suministro. Le falta: {lista}.", asentamiento.faccion,
					asentamiento.id, E.IMPORTANTE, "logistica", "aviso_importante", lugar=asentamiento.nombre, lista=lista)


def _bloqueos_por_patrullas(mundo: Mundo) -> None:
	"""Las patrullas espaciales de un enemigo cortan las rutas que tocan el mundo o el lugar que vigilan.

	La patrulla deja apuntado dónde está (``banderas["patrullas"]``); aquí se interrumpen por «bloqueo»
	las rutas del enemigo que pasan por allí y se restablecen cuando ya no hay nadie bloqueando.
	"""
	p = mundo.partida
	vigilados: dict[str, set[str]] = {}
	for faccion in comun.facciones_vivas(mundo):
		for lugar, fuerza in faccion.banderas.get("patrullas", {}).items():
			if float(fuerza or 0.0) > 0.0:
				vigilados.setdefault(str(lugar), set()).add(faccion.id)
	for identificador in sorted(p.rutas):
		ruta = p.rutas[identificador]
		origen, destino = _extremos(mundo, ruta)
		if origen is None or destino is None:
			continue
		lugares = {origen.id, destino.id, origen.cuerpo, destino.cuerpo}
		bloquea = any(comun.en_guerra(mundo, ruta.faccion, enemigo) for lugar in sorted(lugares) for enemigo in sorted(vigilados.get(lugar, ())))
		if bloquea and ruta.activa and ruta.tipo in ("orbital", "interplanetaria", "interestelar") and not ruta.interrumpida_por:
			interrumpir(mundo, ruta, "bloqueo")
		elif not bloquea and ruta.interrumpida_por == "bloqueo" and p.banderas.get("bloqueos_patrulla", {}).get(ruta.id):
			restablecer(mundo, ruta)
			p.banderas.get("bloqueos_patrulla", {}).pop(ruta.id, None)
		if bloquea and ruta.interrumpida_por == "bloqueo":
			p.banderas.setdefault("bloqueos_patrulla", {})[ruta.id] = True


def turno(mundo: Mundo) -> None:
	"""Entrega lo que llega, despacha la carga del turno y revisa los suministros."""
	p = mundo.partida
	_bloqueos_por_patrullas(mundo)
	mundo.cache["logistica_obras"] = {}
	mundo.cache["logistica_transporte"] = {}
	try:
		for identificador in sorted(p.rutas):
			ruta = p.rutas[identificador]
			ruta.movido_ultimo = {}
			if not ruta.activa:
				continue
			abierta = _revisar(mundo, ruta)
			if not ruta.activa or not abierta:
				continue
			_entregar(mundo, ruta)
			origen, destino = _extremos(mundo, ruta)
			if origen is not None and destino is not None:
				_despachar(mundo, ruta, origen, destino)
	finally:
		mundo.cache.pop("logistica_obras", None)
		mundo.cache.pop("logistica_transporte", None)
	_suministros(mundo)


# --- Órdenes --------------------------------------------------------------------------

def tipo_natural(mundo: Mundo, origen: E.Asentamiento, destino: E.Asentamiento) -> str:
	"""Tipo de ruta que corresponde a dos lugares según dónde están."""
	if origen.cuerpo == destino.cuerpo:
		en_orbita = ("estacion", "habitat_orbital")
		if (origen.tipo in en_orbita) != (destino.tipo in en_orbita) or (origen.tipo in en_orbita and destino.tipo in en_orbita):
			return "orbital"
		return "terrestre"
	if origen.cuerpo.split(":")[:3] == destino.cuerpo.split(":")[:3]:
		return "interplanetaria"
	return "interestelar"


def turnos_de_viaje(mundo: Mundo, faccion: E.Faccion | None, origen: E.Asentamiento, destino: E.Asentamiento, tipo: str) -> int:
	"""Turnos que tarda la mercancía. Dentro de un mismo mundo o en su órbita llega en el turno."""
	if tipo not in ("interplanetaria", "interestelar"):
		return 0
	distancia = None
	try:
		from .. import universo
		distancia = float(universo.distancia(mundo.partida, origen.cuerpo, destino.cuerpo))
	except Exception:
		# El universo aún no sabe medir esta pareja: se usa una estimación fija.
		distancia = None
	velocidad = mundo.factor(faccion, "velocidad_naves")
	if tipo == "interplanetaria":
		base = float(_aj(mundo, "ua_por_turno", 4.0)) * velocidad
		return max(1, min(20, math.ceil(distancia / base))) if distancia is not None else 2
	base = float(_aj(mundo, "al_por_turno", 2.0)) * velocidad
	return max(1, min(60, math.ceil(distancia / base))) if distancia is not None else 5


def _crear_ruta(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Abre una ruta entre un asentamiento propio y otro propio o de un socio con tratado."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	origen = p.asentamientos.get(str(orden.get("origen", "")))
	destino = p.asentamientos.get(str(orden.get("destino", "")))
	if faccion is None or origen is None or destino is None or origen.abandonado or destino.abandonado:
		return mal("El origen o el destino no existen.")
	if origen.id == destino.id:
		return mal("Una ruta necesita dos lugares distintos.")
	if origen.faccion != faccion.id:
		return mal("La ruta debe salir de un asentamiento tuyo.")
	id_tratado = str(orden.get("tratado", "") or "")
	if destino.faccion != faccion.id:
		tratado = p.tratados.get(id_tratado)
		if tratado is None or not tratado.vigente or faccion.id not in tratado.partes or destino.faccion not in tratado.partes:
			return mal("Para comerciar con {lugar} hace falta un tratado en vigor con su facción.", lugar=destino.nombre)
		if comun.en_guerra(mundo, faccion.id, destino.faccion):
			return mal("No se puede abrir una ruta con una facción con la que estás en guerra.")
	else:
		id_tratado = ""
	natural = tipo_natural(mundo, origen, destino)
	# La clase de ruta va en «tipo_ruta»: «tipo» es el nombre de la propia orden cuando llega por el motor.
	pedido = str(orden.get("tipo_ruta", "") or "")
	if not pedido and str(orden.get("tipo", "")) != "crear_ruta":
		pedido = str(orden.get("tipo", "") or "")
	tipo = pedido or natural
	if tipo not in TIPOS:
		return mal("Tipo de ruta desconocido: {tipo}.", tipo=tipo)
	en_superficie = ("terrestre", "maritima", "aerea")
	if (natural in en_superficie) != (tipo in en_superficie) or (natural not in en_superficie and tipo != natural):
		return mal("Entre {origen} y {destino} la ruta tiene que ser de tipo {tipo}.", origen=origen.nombre, destino=destino.nombre, tipo=natural)
	if any(r.activa and r.tipo == tipo and {r.origen, r.destino} == {origen.id, destino.id} for r in p.rutas.values()):
		return mal("Ya hay una ruta de ese tipo entre {origen} y {destino}.", origen=origen.nombre, destino=destino.nombre)
	for extremo in (origen, destino):
		if INF.capacidad_transporte(mundo, extremo, tipo) <= 0.0:
			return mal("{lugar} no tiene infraestructura para una ruta de tipo {tipo}. Construye antes el edificio de transporte adecuado.", lugar=extremo.nombre, tipo=tipo)
	carga = {str(r): float(c) for r, c in dict(orden.get("carga") or {}).items() if float(c) > 0.0}
	desconocidos = [r for r in carga if r not in mundo.contenido.de("recursos") or r in POB.NO_ALMACENABLES]
	if desconocidos:
		return mal("Este recurso no se puede transportar: {recurso}.", recurso=desconocidos[0])
	ruta = E.Ruta(id=p.nuevo_id("rut"), origen=origen.id, destino=destino.id, faccion=faccion.id, tipo=tipo, carga=carga,
		tratado=id_tratado, automatica=bool(orden.get("automatica", not carga)), turnos_viaje=turnos_de_viaje(mundo, faccion, origen, destino, tipo))
	p.rutas[ruta.id] = ruta
	ruta.capacidad = capacidad_ruta(mundo, ruta)
	mundo.hecho("ruta", "{faccion} abre una ruta entre {origen} y {destino}.", faccion.id, destino.id, E.NORMAL, faccion=faccion.nombre, origen=origen.nombre, destino=destino.nombre)
	resultado = bien("Ruta abierta entre {origen} y {destino}: hasta {n} unidades por turno, {turnos} turnos de viaje.", origen=origen.nombre,
		destino=destino.nombre, n=round(ruta.capacidad, 1), turnos=ruta.turnos_viaje)
	resultado.datos["ruta"] = ruta.id
	return resultado


def _ruta_propia(mundo: Mundo, orden: dict[str, Any]) -> tuple[E.Ruta | None, Resultado | None]:
	"""Ruta nombrada en la orden si pertenece a quien ordena."""
	faccion = comun.dueno(orden, mundo)
	ruta = mundo.partida.rutas.get(str(orden.get("ruta", "")))
	if faccion is None or ruta is None or not ruta.activa:
		return None, mal("Esa ruta no existe o ya está cerrada.")
	if ruta.faccion != faccion.id:
		return None, mal("Esa ruta no es tuya.")
	return ruta, None


def _cerrar_ruta(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Cierra una ruta propia; lo que iba en camino se entrega."""
	ruta, rechazo = _ruta_propia(mundo, orden)
	if rechazo or ruta is None:
		return rechazo or mal("Orden incompleta.")
	cerrar(mundo, ruta, "orden")
	return bien("Ruta cerrada.")


def _fijar_carga(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Fija la carga por turno de una ruta, o la deja en automático si no se indica carga."""
	ruta, rechazo = _ruta_propia(mundo, orden)
	if rechazo or ruta is None:
		return rechazo or mal("Orden incompleta.")
	try:
		carga = {str(r): float(c) for r, c in dict(orden.get("carga") or {}).items() if float(c) > 0.0}
	except (TypeError, ValueError):
		return mal("La carga debe indicar una cantidad por cada recurso.")
	for recurso in carga:
		if recurso not in mundo.contenido.de("recursos") or recurso in POB.NO_ALMACENABLES:
			return mal("Este recurso no se puede transportar: {recurso}.", recurso=recurso)
	ruta.carga = carga
	ruta.automatica = bool(orden.get("automatica", not carga))
	if carga:
		return bien("Carga fija establecida: la ruta llevará eso cada turno del origen al destino.")
	return bien("La ruta queda en automático: llevará en cada sentido lo que falte y sobre.")


def _interrumpir_orden(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Interrumpe una ruta propia por decisión del jugador."""
	ruta, rechazo = _ruta_propia(mundo, orden)
	if rechazo or ruta is None:
		return rechazo or mal("Orden incompleta.")
	if ruta.interrumpida_por:
		return mal("Esa ruta ya está interrumpida.")
	interrumpir(mundo, ruta, str(orden.get("motivo", "orden") or "orden"))
	return bien("Ruta interrumpida.")


def _restablecer_orden(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Restablece una ruta propia, si la causa de la interrupción lo permite."""
	ruta, rechazo = _ruta_propia(mundo, orden)
	if rechazo or ruta is None:
		return rechazo or mal("Orden incompleta.")
	if not ruta.interrumpida_por:
		return mal("Esa ruta no está interrumpida.")
	origen, destino = _extremos(mundo, ruta)
	if ruta.interrumpida_por == "guerra" and origen and destino and comun.en_guerra(mundo, origen.faccion, destino.faccion):
		return mal("No se puede restablecer mientras dure la guerra entre sus extremos.")
	if ruta.interrumpida_por == "combustible" and origen and origen.inventario.get("combustible", 0.0) <= 0.0:
		return mal("{lugar} sigue sin combustible para los transportes.", lugar=origen.nombre)
	restablecer(mundo, ruta)
	return bien("Ruta restablecida.")


ORDENES = {
	"crear_ruta": _crear_ruta,
	"cerrar_ruta": _cerrar_ruta,
	"fijar_carga_ruta": _fijar_carga,
	"interrumpir_ruta": _interrumpir_orden,
	"restablecer_ruta": _restablecer_orden,
}


# --- Consultas ------------------------------------------------------------------------

def rutas_de(mundo: Mundo, id_faccion: str = "", id_asentamiento: str = "", cerradas: bool = False) -> list[dict[str, Any]]:
	"""Rutas de una facción o de un asentamiento, con su situación."""
	p = mundo.partida
	filas: list[dict[str, Any]] = []
	for identificador in sorted(p.rutas):
		ruta = p.rutas[identificador]
		if not ruta.activa and not cerradas:
			continue
		if id_faccion and ruta.faccion != id_faccion and not any(a and a.faccion == id_faccion for a in _extremos(mundo, ruta)):
			continue
		if id_asentamiento and id_asentamiento not in (ruta.origen, ruta.destino):
			continue
		origen, destino = _extremos(mundo, ruta)
		filas.append({"id": ruta.id, "origen": ruta.origen, "destino": ruta.destino, "nombre_origen": origen.nombre if origen else "?",
			"nombre_destino": destino.nombre if destino else "?", "tipo": ruta.tipo, "capacidad": ruta.capacidad, "activa": ruta.activa,
			"interrumpida_por": ruta.interrumpida_por, "automatica": ruta.automatica, "carga": dict(ruta.carga), "movido": dict(ruta.movido_ultimo),
			"en_transito": sum(float(e["cantidad"]) for e in ruta.en_transito), "turnos_viaje": ruta.turnos_viaje, "tratado": ruta.tratado})
	return filas


def explicar_ruta(mundo: Mundo, id_ruta: str) -> list[tuple[str, dict[str, Any]]]:
	"""Frases (plantilla y huecos) que cuentan qué hace una ruta y por qué no hace más."""
	ruta = mundo.partida.rutas.get(id_ruta)
	if ruta is None:
		return []
	origen, destino = _extremos(mundo, ruta)
	nombres = {"origen": origen.nombre if origen else "?", "destino": destino.nombre if destino else "?"}
	frases: list[tuple[str, dict[str, Any]]] = [("Ruta de tipo {tipo} entre {origen} y {destino}.", {"tipo": ruta.tipo, **nombres})]
	if not ruta.activa:
		plantilla, huecos = _frase_motivo(ruta.interrumpida_por or "orden")
		frases.append(("Está cerrada. " + plantilla, huecos))
		return frases
	if ruta.interrumpida_por:
		plantilla, huecos = _frase_motivo(ruta.interrumpida_por)
		frases.append(("Está interrumpida y no mueve nada. " + plantilla, huecos))
	frases.append(("Puede llevar {n} unidades por turno en cada sentido y la mercancía tarda {turnos} turnos.", {"n": round(ruta.capacidad, 1), "turnos": ruta.turnos_viaje}))
	if ruta.movido_ultimo:
		lista = ", ".join(f"{ECO.nombre_recurso(mundo, r)} ({round(c, 1)})" for r, c in sorted(ruta.movido_ultimo.items()))
		frases.append(("En el último turno movió: {lista}.", {"lista": lista}))
	elif not ruta.interrumpida_por:
		frases.append(("En el último turno no movió nada: a ningún extremo le faltaba algo que al otro le sobrara.", {}))
	if ruta.en_transito:
		frases.append(("Hay {n} unidades en camino.", {"n": round(sum(float(e["cantidad"]) for e in ruta.en_transito), 1)}))
	if ruta.carga and not ruta.automatica:
		frases.append(("Lleva una carga fija del origen al destino.", {}))
	else:
		frases.append(("Funciona en automático: lleva en cada sentido lo que falta en un extremo y sobra en el otro.", {}))
	if COMBUSTIBLE.get(ruta.tipo, 0.0) > 0.0:
		frases.append(("Gasta {n} de combustible por unidad transportada.", {"n": COMBUSTIBLE[ruta.tipo]}))
	if ruta.tratado:
		frases.append(("Depende de un tratado: si deja de estar en vigor, la ruta se cierra.", {}))
	return frases
