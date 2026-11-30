"""Infraestructura: obras, desgaste, reparación, desmantelamiento y redes.

**Entidades**: ``Asentamiento.obras`` (cola), ``Asentamiento.edificios`` (``Edificado``).

**Unidades**: una obra avanza de 0 a 1; los materiales se pagan en proporción al avance.

**Invariantes**:

- Encargar una obra no cuesta nada: los materiales salen del inventario según avanza, y solo
  si los hay. Varias obras a la vez compiten por los mismos trabajadores y materiales reales.
- Desbloquear una tecnología **no crea edificios**: solo permite encargarlos.
- Lo recuperado al cancelar o desmantelar vuelve al inventario y queda apuntado.

``Obra.parada_por`` guarda un código (``materiales:<recursos>``, ``mano_de_obra``) que
``cola_de_obras`` convierte en frase.

Claves de efecto propias de los edificios que lee este módulo: ``comunicaciones`` y
``transporte_<tipo>`` (capacidad de las redes), ``capacidad_agua``.
"""

from __future__ import annotations

from typing import Any

from .. import comun
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import economia as ECO
from . import poblacion as POB

FASES = ("social",)

TIPOS_TRANSPORTE = ("terrestre", "maritima", "aerea", "orbital", "interplanetaria", "interestelar")


def _aj(mundo: Mundo, clave: str, de_serie: Any) -> Any:
	"""Ajuste del grupo «infraestructura»."""
	return mundo.ajuste("infraestructura", clave, de_serie)


def _nombre(mundo: Mundo, edificio: str) -> str:
	"""Nombre de un edificio."""
	return str(mundo.contenido.de("edificios").get(edificio, {}).get("nombre", edificio))


def puede_construir(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento, edificio: str, cantidad: int = 1,
		_ctx: dict[str, Any] | None = None) -> tuple[bool, str, dict[str, Any]]:
	"""¿Se puede encargar ese edificio aquí? Devuelve también el motivo si no (plantilla y huecos).

	``_ctx`` es un diccionario de trabajo de quien pregunta por muchos edificios del mismo asentamiento seguidos
	(la lista de edificios disponibles): guarda lo que no cambia de uno a otro. No altera el resultado.
	"""
	datos = mundo.contenido.de("edificios").get(edificio)
	if datos is None:
		return False, "No existe ningún edificio llamado {edificio}.", {"edificio": edificio}
	nombre = datos.get("nombre", edificio)
	# La era y las técnicas dependen solo de la facción: quien pregunta por muchos asentamientos de la misma
	# (el gobernante automático) trae en ``_ctx["faccion"]`` lo ya resuelto para ella en esta pasada.
	de_faccion = _ctx.get("faccion") if _ctx is not None else None
	if de_faccion is not None and edificio in de_faccion:
		rechazo = de_faccion[edificio]
	else:
		rechazo = None
		if not mundo.era_alcanzada(faccion, datos.get("era_minima", "primitiva")):
			era = mundo.contenido.de("eras").get(datos.get("era_minima", ""), {}).get("nombre", datos.get("era_minima", ""))
			rechazo = (False, "{edificio} pertenece a una era que aún no has alcanzado: {era}.", {"edificio": nombre, "era": era})
		else:
			faltan = [t for t in datos.get("requiere_tec", []) if not mundo.tiene_tec(faccion, t)]
			if faltan:
				tecnologias = mundo.contenido.de("tecnologias")
				lista = ", ".join(str(tecnologias.get(t, {}).get("nombre", t)) for t in faltan)
				rechazo = (False, "Para construir {edificio} hace falta llevar a producción industrial: {lista}.", {"edificio": nombre, "lista": lista})
		if de_faccion is not None:
			de_faccion[edificio] = rechazo
	if rechazo is not None:
		return rechazo
	if datos.get("unico"):
		ya = asentamiento.edificios.get(edificio)
		if _ctx is None:
			en_cola = any(o.edificio == edificio and not o.desmantelar for o in asentamiento.obras)
		else:
			if "en_cola" not in _ctx:
				_ctx["en_cola"] = {o.edificio for o in asentamiento.obras if not o.desmantelar}
			en_cola = edificio in _ctx["en_cola"]
		if (ya and ya.cantidad > 0) or en_cola or cantidad > 1:
			return False, "Solo puede haber un {edificio} en cada asentamiento.", {"edificio": nombre}
	if _ctx is None:
		habitat = POB.habitat_de(mundo, asentamiento)
	else:
		if "habitat" not in _ctx:
			_ctx["habitat"] = POB.habitat_de(mundo, asentamiento)
		habitat = _ctx["habitat"]
	yacimiento = datos.get("requiere_yacimiento")
	if yacimiento:
		if _ctx is None:
			habitat_mina, _factor = ECO.habitat_del_yacimiento(mundo, asentamiento, yacimiento)
		else:
			clave_mina = ("mina", yacimiento)
			if clave_mina not in _ctx:
				_ctx[clave_mina] = ECO.habitat_del_yacimiento(mundo, asentamiento, yacimiento)
			habitat_mina, _factor = _ctx[clave_mina]
		if habitat is None or habitat_mina is None or habitat_mina.yacimientos.get(yacimiento, 0.0) <= 0.0:
			return False, "En la región de {lugar} no hay yacimiento de {recurso}, ni en las regiones vecinas libres.", {"lugar": asentamiento.nombre, "recurso": ECO.nombre_recurso(mundo, yacimiento)}
	medio = str(datos.get("medio", ""))
	if medio in ("acuatico", "terrestre", "aereo", "subterraneo") and habitat is not None and habitat.medio != medio and not (medio == "acuatico" and habitat.humedad >= 0.7):
		return False, "{edificio} necesita un medio {medio} y esta región no lo es.", {"edificio": nombre, "medio": medio}
	if medio == "orbital" and asentamiento.tipo not in ("estacion", "habitat_orbital", "habitat"):
		return False, "{edificio} solo se puede montar en una estación o un hábitat en órbita.", {"edificio": nombre}
	if medio == "superficie" and asentamiento.tipo in ("estacion", "habitat_orbital"):
		return False, "{edificio} necesita suelo firme; no se puede montar en órbita.", {"edificio": nombre}
	if _ctx is None:
		llena = len(asentamiento.obras) >= int(_aj(mundo, "obras_maximas", 8))
	else:
		if "cola_llena" not in _ctx:
			_ctx["cola_llena"] = len(asentamiento.obras) >= int(_aj(mundo, "obras_maximas", 8))
		llena = _ctx["cola_llena"]
	if llena:
		return False, "La cola de obras de {lugar} está llena.", {"lugar": asentamiento.nombre}
	return True, "", {}


def encolar(mundo: Mundo, asentamiento: E.Asentamiento, edificio: str, cantidad: int = 1, ordenada_por: str = "jugador") -> E.Obra:
	"""Añade una obra a la cola sin comprobar nada: quien llama ya ha validado."""
	obra = E.Obra(id=mundo.partida.nuevo_id("obr"), edificio=edificio, ordenada_por=ordenada_por, cantidad=max(1, int(cantidad)))
	asentamiento.obras.append(obra)
	return obra


def _terminar(mundo: Mundo, asentamiento: E.Asentamiento, obra: E.Obra) -> None:
	"""Entrega una obra acabada: suma edificios o, si era un desmantelamiento, los quita y recupera materiales."""
	datos = mundo.contenido.de("edificios").get(obra.edificio, {})
	edificado = asentamiento.edificios.get(obra.edificio)
	if obra.desmantelar:
		if edificado is not None:
			quitados = min(edificado.cantidad, obra.cantidad)
			edificado.cantidad -= quitados
			recuperable = float(_aj(mundo, "recuperacion_desmantelar", 0.5)) * edificado.condicion
			for recurso, cantidad in sorted(datos.get("coste", {}).items()):
				devuelto = cantidad * quitados * recuperable
				comun.meter(asentamiento.inventario, recurso, devuelto)
				comun.apuntar_flujo(asentamiento, recurso, "producido", devuelto)
			if edificado.cantidad <= 0:
				del asentamiento.edificios[obra.edificio]
		mundo.contar("obra", "En {lugar} se termina de desmantelar {edificio}.", asentamiento.faccion, asentamiento.id, E.NORMAL, "construccion",
			"construccion_terminada", lugar=asentamiento.nombre, edificio=_nombre(mundo, obra.edificio))
		return
	if obra.sustituye:
		_retirar_sustituidos(mundo, asentamiento, obra)
	if edificado is None:
		edificado = E.Edificado()
		asentamiento.edificios[obra.edificio] = edificado
	total = edificado.cantidad + obra.cantidad
	edificado.condicion = (edificado.condicion * edificado.cantidad + 1.0 * obra.cantidad) / total
	edificado.cantidad = total
	texto = "En {lugar} se termina {edificio}." if obra.cantidad == 1 else "En {lugar} se terminan {n} unidades de {edificio}."
	mundo.contar("obra", texto, asentamiento.faccion, asentamiento.id, E.NORMAL, "construccion", "construccion_terminada",
		lugar=asentamiento.nombre, edificio=_nombre(mundo, obra.edificio), n=obra.cantidad)


def _retirar_sustituidos(mundo: Mundo, asentamiento: E.Asentamiento, obra: E.Obra) -> None:
	"""Al acabar una modernización se retiran los edificios antiguos y vuelve al almacén parte de sus materiales."""
	viejo = asentamiento.edificios.get(obra.sustituye)
	if viejo is None or viejo.cantidad <= 0:
		return
	quitados = min(viejo.cantidad, obra.cantidad)
	recuperable = float(_aj(mundo, "recuperacion_modernizar", 0.6)) * viejo.condicion
	for recurso, cantidad in sorted(mundo.contenido.de("edificios").get(obra.sustituye, {}).get("coste", {}).items()):
		devuelto = cantidad * quitados * recuperable
		comun.meter(asentamiento.inventario, recurso, devuelto)
		comun.apuntar_flujo(asentamiento, recurso, "producido", devuelto)
	viejo.cantidad -= quitados
	if viejo.cantidad <= 0:
		del asentamiento.edificios[obra.sustituye]


def sucesor_de(mundo: Mundo, faccion: E.Faccion, edificio: str) -> str:
	"""Edificio más moderno que la facción ya puede levantar en lugar de este (vacío si no hay)."""
	catalogo = mundo.contenido.de("edificios")
	mejor = ""
	actual = edificio
	vistos = {edificio}
	while True:
		siguiente = str(catalogo.get(actual, {}).get("obsoleto_por", "") or "")
		if not siguiente or siguiente in vistos or siguiente not in catalogo:
			break
		vistos.add(siguiente)
		if ECO._puede_edificar(mundo, faccion, siguiente):
			mejor = siguiente
		actual = siguiente
	return mejor


def _avanzar_obras(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> None:
	"""Avanza la cola en orden; cada obra toma los trabajadores y materiales que queden."""
	catalogo = mundo.contenido.de("edificios")
	mano_libre = asentamiento.mano_obras
	# Las obras de delante tienen reservado lo que aún les falta: las de detrás solo usan lo que sobre.
	sin_reservar = dict(asentamiento.inventario)
	velocidad = mundo.factor(faccion, "construccion") * (1.0 + 0.2 * ECO.nivel_gasto(mundo, faccion, "infraestructura"))
	terminadas: list[E.Obra] = []
	for obra in asentamiento.obras:
		datos = catalogo.get(obra.edificio)
		if datos is None:
			# El contenido cambió (un mod se quitó): la obra no tiene sentido y se retira.
			terminadas.append(obra)
			obra.progreso = -1.0
			continue
		pedida = ECO.mano_por_obra(mundo, obra)
		dotacion = comun.limitar(mano_libre / pedida) if pedida > 0.0 else 1.0
		mano_libre -= pedida * dotacion
		turnos = max(1, int(datos.get("turnos", 1)))
		if obra.desmantelar:
			turnos = max(1, turnos // 2)
		elif obra.sustituye:
			# Se aprovecha el solar, los cimientos y las acometidas del edificio antiguo.
			turnos = max(1, round(turnos * float(_aj(mundo, "tiempo_modernizar", 0.6))))
		avance = min(1.0 - obra.progreso, velocidad * dotacion / turnos)
		obra.parada_por = ""
		if dotacion <= 0.01:
			obra.parada_por = "mano_de_obra"
			continue
		if not obra.desmantelar:
			coste = {recurso: cantidad * obra.cantidad * avance for recurso, cantidad in datos.get("coste", {}).items()}
			fraccion = comun.fraccion_pagable(sin_reservar, coste)
			if fraccion < 0.999:
				escasos = sorted(r for r, c in coste.items() if sin_reservar.get(r, 0.0) + 1e-9 < c)
				obra.parada_por = "materiales:" + ",".join(escasos)
			for recurso, cantidad in datos.get("coste", {}).items():
				falta_obra = max(0.0, cantidad * obra.cantidad - obra.pagado.get(recurso, 0.0))
				sin_reservar[recurso] = max(0.0, sin_reservar.get(recurso, 0.0) - falta_obra)
			for recurso, cantidad in sorted(coste.items()):
				pagado = comun.sacar(asentamiento.inventario, recurso, cantidad * fraccion)
				comun.apuntar_flujo(asentamiento, recurso, "consumido", pagado)
				obra.pagado[recurso] = obra.pagado.get(recurso, 0.0) + pagado
			avance *= fraccion
		obra.progreso += avance
		if obra.progreso >= 1.0 - 1e-9:
			terminadas.append(obra)
	for obra in terminadas:
		asentamiento.obras.remove(obra)
		if obra.progreso >= 0.0:
			_terminar(mundo, asentamiento, obra)


def _desgaste(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> None:
	"""Los edificios se gastan; el mantenimiento los conserva y sin él acaban cayéndose."""
	catalogo = mundo.contenido.de("edificios")
	cuidado = 1.0 - 0.3 * ECO.nivel_gasto(mundo, faccion, "infraestructura")
	factor = mundo.factor(faccion, "mantenimiento")
	recuperacion = float(_aj(mundo, "recuperacion_mantenido", 0.01))
	sin_mantener = float(_aj(mundo, "desgaste_sin_mantener", 0.03))
	conservacion_base = float(_aj(mundo, "conservacion", 0.002))
	desgaste_base = float(_aj(mundo, "desgaste_base", 0.003))
	ruina = float(_aj(mundo, "condicion_ruina", 0.12))
	for identificador in sorted(asentamiento.edificios):
		edificado = asentamiento.edificios[identificador]
		datos = catalogo.get(identificador, {})
		mantenimiento: dict[str, float] = datos.get("mantenimiento", {})
		if mantenimiento and edificado.activo:
			pedido = {recurso: cantidad * edificado.cantidad * factor for recurso, cantidad in mantenimiento.items()}
			fraccion = comun.fraccion_pagable(asentamiento.inventario, pedido)
			for recurso, cantidad in sorted(pedido.items()):
				usado = comun.sacar(asentamiento.inventario, recurso, cantidad * fraccion)
				comun.apuntar_flujo(asentamiento, recurso, "consumido", usado)
			cambio = recuperacion * fraccion - sin_mantener * (1.0 - fraccion)
		else:
			# Sin mantenimiento declarado, la conservación corriente gasta una pizca de los materiales de la obra.
			conservacion = conservacion_base * factor
			pedido = {recurso: cantidad * edificado.cantidad * conservacion for recurso, cantidad in datos.get("coste", {}).items()}
			fraccion = comun.fraccion_pagable(asentamiento.inventario, pedido) if pedido else 1.0
			for recurso, cantidad in sorted(pedido.items()):
				usado = comun.sacar(asentamiento.inventario, recurso, cantidad * fraccion)
				comun.apuntar_flujo(asentamiento, recurso, "consumido", usado)
			desgaste = desgaste_base * (0.5 if not edificado.activo else 1.0)
			cambio = recuperacion * 0.5 * fraccion - desgaste * (1.0 - fraccion)
		if cambio < 0.0:
			cambio *= cuidado
		edificado.condicion = comun.limitar(edificado.condicion + cambio)
		if edificado.condicion < ruina and edificado.cantidad > 0:
			# Una unidad se viene abajo; las demás quedan algo mejor porque se aprovechan sus restos.
			edificado.cantidad -= 1
			edificado.condicion = 0.4
			mundo.contar("ruina", "En {lugar} se viene abajo {edificio} por falta de mantenimiento.", asentamiento.faccion, asentamiento.id, E.IMPORTANTE,
				"construccion", "aviso_importante", lugar=asentamiento.nombre, edificio=_nombre(mundo, identificador))
			if edificado.cantidad <= 0:
				del asentamiento.edificios[identificador]


def _resiliencia_electrica(mundo: Mundo, asentamiento: E.Asentamiento) -> float:
	"""Margen y redundancia de la red eléctrica, de 0 a 1 (lo mismo que da ``estado_redes``, sin calcular lo demás)."""
	catalogo = mundo.contenido.de("edificios")
	generadores = [i for i in sorted(asentamiento.edificios) if "energia" in catalogo.get(i, {}).get("salidas", {}) and asentamiento.edificios[i].activo]
	generada = asentamiento.energia_generada
	pedida = asentamiento.energia_pedida
	margen = comun.limitar((generada - pedida) / pedida) if pedida > 0.0 else 1.0
	return comun.limitar(margen * 2.0 + 0.25 * max(0, len(generadores) - 1))


def _averias(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> None:
	"""Una red eléctrica sin margen ni redundancia sufre averías de vez en cuando."""
	if not mundo.era_alcanzada(faccion, "industrial") or asentamiento.energia_pedida <= 0.0:
		return
	riesgo = float(_aj(mundo, "riesgo_averia", 0.03)) * (1.0 - _resiliencia_electrica(mundo, asentamiento))
	if riesgo <= 0.0 or not mundo.azar.probabilidad(riesgo):
		return
	catalogo = mundo.contenido.de("edificios")
	generadores = [i for i in sorted(asentamiento.edificios) if "energia" in catalogo.get(i, {}).get("salidas", {})]
	if not generadores:
		return
	averiado = mundo.azar.elegir(generadores)
	asentamiento.edificios[averiado].condicion = comun.limitar(asentamiento.edificios[averiado].condicion - 0.25)
	mundo.contar("averia", "Avería en {edificio} de {lugar}: la red no tiene margen ni fuentes alternativas. Repáralo o añade generación de otro tipo.",
		asentamiento.faccion, asentamiento.id, E.IMPORTANTE, "construccion", "aviso_importante", edificio=_nombre(mundo, averiado), lugar=asentamiento.nombre)


def turno(mundo: Mundo) -> None:
	"""Avanza obras, aplica desgaste y mantenimiento, y tira averías."""
	for faccion in comun.facciones_vivas(mundo):
		for asentamiento in mundo.partida.asentamientos_de(faccion.id):
			_avanzar_obras(mundo, faccion, asentamiento)
			_desgaste(mundo, faccion, asentamiento)
			_averias(mundo, faccion, asentamiento)


# --- Órdenes --------------------------------------------------------------------------

def _lugar(mundo: Mundo, orden: dict[str, Any]) -> tuple[E.Faccion | None, E.Asentamiento | None, Resultado | None]:
	"""Facción y asentamiento propio de una orden, o el rechazo."""
	faccion = comun.dueno(orden, mundo)
	asentamiento = mundo.partida.asentamientos.get(str(orden.get("asentamiento", "")))
	if faccion is None or not faccion.viva:
		return None, None, mal("No existe la facción que da la orden.")
	if asentamiento is None or asentamiento.abandonado:
		return faccion, None, mal("Ese asentamiento no existe o está abandonado.")
	if asentamiento.faccion != faccion.id:
		return faccion, None, mal("{lugar} no es tuyo.", lugar=asentamiento.nombre)
	return faccion, asentamiento, None


def _construir(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Encarga una obra. No cobra nada todavía: los materiales se pagan según avanza."""
	faccion, asentamiento, rechazo = _lugar(mundo, orden)
	if rechazo or faccion is None or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	edificio = str(orden.get("edificio", ""))
	try:
		cantidad = int(orden.get("cantidad", 1))
	except (TypeError, ValueError):
		return mal("La cantidad debe ser un número entero.")
	if not 1 <= cantidad <= int(_aj(mundo, "cantidad_maxima_obra", 1000)):
		return mal("La cantidad debe estar entre 1 y {n}.", n=int(_aj(mundo, "cantidad_maxima_obra", 1000)))
	puede, motivo, huecos = puede_construir(mundo, faccion, asentamiento, edificio, cantidad)
	if not puede:
		return mal(motivo, **huecos)
	obra = encolar(mundo, asentamiento, edificio, cantidad, str(orden.get("ordenada_por", "jugador")))
	datos = mundo.contenido.de("edificios")[edificio]
	faltas = comun.falta_para(asentamiento.inventario, datos.get("coste", {}), cantidad)
	resultado = bien("Obra encargada en {lugar}: {edificio}. Tardará unos {turnos} turnos si no faltan manos ni materiales.",
		lugar=asentamiento.nombre, edificio=datos.get("nombre", edificio), turnos=int(datos.get("turnos", 1)))
	if faltas:
		lista = ", ".join(f"{ECO.nombre_recurso(mundo, r)} ({round(c, 1)})" for r, c in sorted(faltas.items()))
		resultado = bien("Obra encargada en {lugar}: {edificio}. Aviso: ahora mismo faltan materiales para acabarla: {lista}.",
			lugar=asentamiento.nombre, edificio=datos.get("nombre", edificio), lista=lista)
	resultado.datos["obra"] = obra.id
	return resultado


def _buscar_obra(asentamiento: E.Asentamiento, identificador: str) -> E.Obra | None:
	"""Obra de la cola por su id."""
	return next((o for o in asentamiento.obras if o.id == identificador), None)


def _cancelar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Cancela una obra y devuelve al almacén parte de lo ya pagado."""
	_faccion, asentamiento, rechazo = _lugar(mundo, orden)
	if rechazo or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	obra = _buscar_obra(asentamiento, str(orden.get("obra", "")))
	if obra is None:
		return mal("Esa obra ya no está en la cola.")
	asentamiento.obras.remove(obra)
	recuperable = float(_aj(mundo, "recuperacion_cancelar", 0.8))
	for recurso, cantidad in sorted(obra.pagado.items()):
		devuelto = cantidad * recuperable
		comun.meter(asentamiento.inventario, recurso, devuelto)
		comun.apuntar_flujo(asentamiento, recurso, "producido", devuelto)
	return bien("Obra cancelada: {edificio}. Se recupera el {n} por ciento de los materiales ya puestos.", edificio=_nombre(mundo, obra.edificio), n=int(recuperable * 100))


def _priorizar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Mueve una obra a otra posición de la cola (0 = la primera)."""
	_faccion, asentamiento, rechazo = _lugar(mundo, orden)
	if rechazo or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	obra = _buscar_obra(asentamiento, str(orden.get("obra", "")))
	if obra is None:
		return mal("Esa obra ya no está en la cola.")
	try:
		posicion = int(orden.get("posicion", 0) or 0)
	except (TypeError, ValueError):
		return mal("La posición debe ser un número.")
	posicion = max(0, min(len(asentamiento.obras) - 1, posicion))
	asentamiento.obras.remove(obra)
	asentamiento.obras.insert(posicion, obra)
	return bien("{edificio} pasa al puesto {n} de la cola.", edificio=_nombre(mundo, obra.edificio), n=posicion + 1)


def _desmantelar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Encarga desmontar edificios; al terminar se recupera parte de sus materiales."""
	_faccion, asentamiento, rechazo = _lugar(mundo, orden)
	if rechazo or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	edificio = str(orden.get("edificio", ""))
	edificado = asentamiento.edificios.get(edificio)
	try:
		cantidad = int(orden.get("cantidad", 1))
	except (TypeError, ValueError):
		return mal("La cantidad debe ser un número entero.")
	en_cola = sum(o.cantidad for o in asentamiento.obras if o.desmantelar and o.edificio == edificio)
	if edificado is None or cantidad < 1 or edificado.cantidad - en_cola < cantidad:
		return mal("En {lugar} no hay tantos edificios de ese tipo que desmantelar.", lugar=asentamiento.nombre)
	obra = E.Obra(id=mundo.partida.nuevo_id("obr"), edificio=edificio, desmantelar=True, cantidad=cantidad, ordenada_por=str(orden.get("ordenada_por", "jugador")))
	asentamiento.obras.append(obra)
	resultado = bien("Se desmantelará {edificio} en {lugar}.", edificio=_nombre(mundo, edificio), lugar=asentamiento.nombre)
	resultado.datos["obra"] = obra.id
	return resultado


def _modernizar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Sustituye edificios obsoletos por su sucesor: los antiguos siguen trabajando hasta que el nuevo está listo."""
	faccion, asentamiento, rechazo = _lugar(mundo, orden)
	if rechazo or faccion is None or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	edificio = str(orden.get("edificio", ""))
	edificado = asentamiento.edificios.get(edificio)
	if edificado is None or edificado.cantidad <= 0:
		return mal("En {lugar} no hay ningún edificio de ese tipo que modernizar.", lugar=asentamiento.nombre)
	sucesor = sucesor_de(mundo, faccion, edificio)
	if not sucesor:
		return mal("{edificio} no tiene todavía un sucesor que sepas construir.", edificio=_nombre(mundo, edificio))
	en_marcha = sum(o.cantidad for o in asentamiento.obras if o.sustituye == edificio) + sum(o.cantidad for o in asentamiento.obras if o.desmantelar and o.edificio == edificio)
	libres = edificado.cantidad - en_marcha
	pedida = orden.get("cantidad", 1)
	try:
		cantidad = libres if pedida in (0, "0", "todos", "") else int(pedida)
	except (TypeError, ValueError):
		return mal("La cantidad debe ser un número entero.")
	if libres <= 0:
		return mal("Todos los edificios de ese tipo en {lugar} están ya en obras.", lugar=asentamiento.nombre)
	if cantidad < 1 or cantidad > libres:
		return mal("En {lugar} solo quedan {n} edificios de ese tipo sin modernizar.", lugar=asentamiento.nombre, n=libres)
	datos = mundo.contenido.de("edificios")[sucesor]
	if datos.get("unico"):
		cantidad = 1
	puede, motivo, huecos = puede_construir(mundo, faccion, asentamiento, sucesor, cantidad)
	if not puede:
		return mal(motivo, **huecos)
	obra = encolar(mundo, asentamiento, sucesor, cantidad, str(orden.get("ordenada_por", "jugador")))
	obra.sustituye = edificio
	faltas = comun.falta_para(asentamiento.inventario, datos.get("coste", {}), cantidad)
	porcentaje = int(float(_aj(mundo, "recuperacion_modernizar", 0.6)) * 100)
	if faltas:
		lista = ", ".join(f"{ECO.nombre_recurso(mundo, r)} ({round(c, 1)})" for r, c in sorted(faltas.items()))
		resultado = bien("Modernización encargada en {lugar}: {n} de {viejo} pasarán a ser {nuevo}. Los antiguos siguen trabajando hasta entonces. Aviso: ahora mismo faltan materiales: {lista}.",
			lugar=asentamiento.nombre, n=cantidad, viejo=_nombre(mundo, edificio), nuevo=_nombre(mundo, sucesor), lista=lista)
	else:
		resultado = bien("Modernización encargada en {lugar}: {n} de {viejo} pasarán a ser {nuevo}. Los antiguos siguen trabajando hasta entonces y al acabar recuperas el {p} por ciento de sus materiales.",
			lugar=asentamiento.nombre, n=cantidad, viejo=_nombre(mundo, edificio), nuevo=_nombre(mundo, sucesor), p=porcentaje)
	resultado.datos["obra"] = obra.id
	resultado.datos["sucesor"] = sucesor
	return resultado


def modernizables(mundo: Mundo, id_asentamiento: str) -> list[dict[str, Any]]:
	"""Edificios del asentamiento que ya tienen un sucesor construible, con lo que cuesta y lo que se recupera."""
	asentamiento = mundo.partida.asentamientos.get(id_asentamiento)
	faccion = POB.faccion_de(mundo, asentamiento) if asentamiento else None
	if asentamiento is None or faccion is None:
		return []
	catalogo = mundo.contenido.de("edificios")
	recuperable = float(_aj(mundo, "recuperacion_modernizar", 0.6))
	filas: list[dict[str, Any]] = []
	for identificador in sorted(asentamiento.edificios):
		edificado = asentamiento.edificios[identificador]
		sucesor = sucesor_de(mundo, faccion, identificador) if edificado.cantidad > 0 else ""
		if not sucesor:
			continue
		en_marcha = sum(o.cantidad for o in asentamiento.obras if o.sustituye == identificador or (o.desmantelar and o.edificio == identificador))
		puede, motivo, huecos = puede_construir(mundo, faccion, asentamiento, sucesor)
		filas.append({"id": identificador, "nombre": _nombre(mundo, identificador), "tiene": edificado.cantidad, "libres": max(0, edificado.cantidad - en_marcha),
			"sucesor": sucesor, "nombre_sucesor": _nombre(mundo, sucesor), "coste": dict(catalogo[sucesor].get("coste", {})),
			"recupera": {r: c * recuperable * edificado.condicion for r, c in catalogo.get(identificador, {}).get("coste", {}).items()},
			"faltan_materiales": comun.falta_para(asentamiento.inventario, catalogo[sucesor].get("coste", {})), "puede": puede, "motivo": motivo, "huecos": huecos})
	return filas


def coste_reparacion(mundo: Mundo, asentamiento: E.Asentamiento, edificio: str) -> dict[str, float]:
	"""Materiales que cuesta dejar como nuevos los edificios de un tipo."""
	edificado = asentamiento.edificios.get(edificio)
	if edificado is None:
		return {}
	coste = mundo.contenido.de("edificios").get(edificio, {}).get("coste", {})
	parte = float(_aj(mundo, "coste_reparacion", 0.3)) * (1.0 - edificado.condicion) * edificado.cantidad
	return {recurso: cantidad * parte for recurso, cantidad in coste.items() if cantidad * parte > 0.0}


def _reparar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Repara de una vez los edificios de un tipo pagando los materiales."""
	_faccion, asentamiento, rechazo = _lugar(mundo, orden)
	if rechazo or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	edificio = str(orden.get("edificio", ""))
	edificado = asentamiento.edificios.get(edificio)
	if edificado is None:
		return mal("En {lugar} no hay ese edificio.", lugar=asentamiento.nombre)
	if edificado.condicion >= 0.999:
		return mal("{edificio} está en perfecto estado.", edificio=_nombre(mundo, edificio))
	coste = coste_reparacion(mundo, asentamiento, edificio)
	faltas = comun.falta_para(asentamiento.inventario, coste)
	if faltas:
		lista = ", ".join(f"{ECO.nombre_recurso(mundo, r)} ({round(c, 1)})" for r, c in sorted(faltas.items()))
		return mal("Faltan materiales para reparar {edificio}: {lista}.", edificio=_nombre(mundo, edificio), lista=lista)
	for recurso, cantidad in sorted(coste.items()):
		comun.apuntar_flujo(asentamiento, recurso, "consumido", comun.sacar(asentamiento.inventario, recurso, cantidad))
	edificado.condicion = 1.0
	return bien("{edificio} queda reparado en {lugar}.", edificio=_nombre(mundo, edificio), lugar=asentamiento.nombre)


def _activar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Enciende o apaga los edificios de un tipo. Apagados no consumen ni ocupan trabajadores."""
	_faccion, asentamiento, rechazo = _lugar(mundo, orden)
	if rechazo or asentamiento is None:
		return rechazo or mal("Orden incompleta.")
	edificio = str(orden.get("edificio", ""))
	edificado = asentamiento.edificios.get(edificio)
	if edificado is None:
		return mal("En {lugar} no hay ese edificio.", lugar=asentamiento.nombre)
	edificado.activo = bool(orden.get("activo", not edificado.activo))
	texto = "{edificio} vuelve a funcionar en {lugar}." if edificado.activo else "{edificio} queda apagado en {lugar}."
	return bien(texto, edificio=_nombre(mundo, edificio), lugar=asentamiento.nombre)


ORDENES = {
	"construir": _construir,
	"cancelar_obra": _cancelar,
	"priorizar_obra": _priorizar,
	"desmantelar": _desmantelar,
	"modernizar_edificio": _modernizar,
	"reparar": _reparar,
	"activar_edificio": _activar,
}


# --- Consultas ------------------------------------------------------------------------

def edificios_disponibles(mundo: Mundo, id_asentamiento: str, todos: bool = False, _memo: dict[str, Any] | None = None) -> list[dict[str, Any]]:
	"""Edificios de la era de la facción (o todos), con si se pueden encargar y qué falta.

	``_memo`` es un diccionario que quien llama conserva mientras la era y las técnicas de la facción no pueden
	cambiar (una pasada del gobernante automático) y comparte entre los asentamientos de esa facción: ahí queda lo
	que es igual para todos. No cambia lo que se devuelve; las fichas hechas así comparten los mapas de coste,
	entradas y salidas, que nadie debe modificar.
	"""
	asentamiento = mundo.partida.asentamientos.get(id_asentamiento)
	faccion = POB.faccion_de(mundo, asentamiento) if asentamiento else None
	if asentamiento is None or faccion is None:
		return []
	catalogo = mundo.contenido.de("edificios")
	filas: list[dict[str, Any]] = []
	# El orden del catálogo y la era de cada edificio no cambian durante la partida: se calculan una vez.
	ordenados = getattr(mundo, "_orden_edificios", None)
	if ordenados is None or ordenados[0] != len(catalogo) or ordenados[2] is not catalogo:
		ordenados = (len(catalogo), [(i, mundo.orden_era(catalogo[i].get("era_minima", "primitiva"))) for i in sorted(catalogo, key=lambda i: (catalogo[i].get("categoria", ""), i))], catalogo)
		mundo._orden_edificios = ordenados  # type: ignore[attr-defined]
	era_faccion = mundo.orden_era(faccion.era)
	ctx: dict[str, Any] = {}
	sucesor_listo: dict[str, bool] = {}
	plantillas: dict[str, dict[str, Any]] | None = None
	if _memo is not None:
		ctx["faccion"] = _memo.setdefault("veredictos", {})
		sucesor_listo = _memo.setdefault("sucesores", {})
		plantillas = _memo.setdefault("plantillas", {})
	edificados = asentamiento.edificios
	inventario = asentamiento.inventario
	for identificador, era_edificio in ordenados[1]:
		datos = catalogo[identificador]
		en_era = era_faccion >= era_edificio
		if not en_era and not todos:
			continue
		puede, motivo, huecos = puede_construir(mundo, faccion, asentamiento, identificador, 1, ctx)
		faltas = comun.falta_para(inventario, datos.get("coste", {}))
		sucesor = datos.get("obsoleto_por")
		if sucesor and sucesor not in sucesor_listo:
			sucesor_listo[sucesor] = ECO._puede_edificar(mundo, faccion, sucesor)
		obsoleto = bool(sucesor) and sucesor_listo[sucesor]
		if plantillas is None:
			fila = {"id": identificador, "nombre": datos.get("nombre", identificador), "descripcion": datos.get("descripcion", ""),
				"categoria": datos.get("categoria", ""), "coste": dict(datos.get("coste", {})), "turnos": int(datos.get("turnos", 1)), "trabajadores": float(datos.get("trabajadores", 0.0)),
				"entradas": dict(datos.get("entradas", {})), "salidas": dict(datos.get("salidas", {})), "energia": float(datos.get("energia", 0.0))}
		else:
			plantilla = plantillas.get(identificador)
			if plantilla is None:
				plantilla = plantillas[identificador] = {"id": identificador, "nombre": datos.get("nombre", identificador), "descripcion": datos.get("descripcion", ""),
					"categoria": datos.get("categoria", ""), "coste": dict(datos.get("coste", {})), "turnos": int(datos.get("turnos", 1)), "trabajadores": float(datos.get("trabajadores", 0.0)),
					"entradas": dict(datos.get("entradas", {})), "salidas": dict(datos.get("salidas", {})), "energia": float(datos.get("energia", 0.0))}
			fila = dict(plantilla)
		fila["puede"] = puede
		fila["motivo"] = motivo
		fila["huecos"] = huecos
		fila["faltan_materiales"] = faltas
		fila["tiene"] = edificados[identificador].cantidad if identificador in edificados else 0
		fila["obsoleto"] = obsoleto
		filas.append(fila)
		recurso_mina = datos.get("requiere_yacimiento")
		if recurso_mina:
			# De qué región saldría lo extraído: la propia o, con peor rendimiento, una vecina sin dueño ajeno.
			clave_mina = ("mina", recurso_mina)
			if clave_mina not in ctx:
				ctx[clave_mina] = ECO.habitat_del_yacimiento(mundo, asentamiento, recurso_mina)
			habitat_mina, rinde = ctx[clave_mina]
			if "habitat" not in ctx:
				ctx["habitat"] = POB.habitat_de(mundo, asentamiento)
			propia = ctx["habitat"]
			filas[-1]["yacimiento"] = {"recurso": recurso_mina, "region": habitat_mina.id if habitat_mina else "", "nombre_region": habitat_mina.nombre if habitat_mina else "",
				"vecina": habitat_mina is not None and habitat_mina is not propia, "rendimiento": rinde,
				"queda": ECO.disponible_en_yacimiento(mundo, habitat_mina, recurso_mina) * ECO.profundidad_minera(mundo, faccion, recurso_mina) if habitat_mina else 0.0}
	return filas


def cola_de_obras(mundo: Mundo, id_asentamiento: str) -> list[dict[str, Any]]:
	"""Obras en curso con su avance y, si están paradas, por qué."""
	asentamiento = mundo.partida.asentamientos.get(id_asentamiento)
	if asentamiento is None:
		return []
	filas: list[dict[str, Any]] = []
	for posicion, obra in enumerate(asentamiento.obras):
		clase, _sep, detalle = obra.parada_por.partition(":")
		if clase == "materiales":
			motivo = ("Va más despacio porque faltan materiales: {lista}.", {"lista": ", ".join(ECO.nombre_recurso(mundo, r) for r in detalle.split(",") if r)})
		elif clase == "mano_de_obra":
			motivo = ("Está parada porque no hay trabajadores libres para las obras.", {})
		else:
			motivo = ("", {})
		filas.append({"id": obra.id, "posicion": posicion, "edificio": obra.edificio, "nombre": _nombre(mundo, obra.edificio), "cantidad": obra.cantidad,
			"progreso": obra.progreso, "desmantelar": obra.desmantelar, "parada_por": obra.parada_por, "motivo": motivo[0], "huecos": motivo[1],
			"ordenada_por": obra.ordenada_por, "pagado": dict(obra.pagado), "sustituye": obra.sustituye, "nombre_sustituido": _nombre(mundo, obra.sustituye) if obra.sustituye else ""})
	return filas


TIPOS_CON_MUELLE = ("estacion", "habitat_orbital", "habitat_asteroide", "colonia", "ciudad_submarina", "ciudad_flotante")


def capacidad_transporte(mundo: Mundo, asentamiento: E.Asentamiento, tipo: str) -> float:
	"""Unidades de carga por turno que el asentamiento puede mover por un tipo de vía."""
	faccion = POB.faccion_de(mundo, asentamiento)
	capacidad = POB.efecto_edificios(mundo, asentamiento, f"transporte_{tipo}")
	if tipo == "terrestre":
		# Sin caminos ni carros siempre queda cargar a hombros.
		capacidad += asentamiento.cohortes.adultos * float(_aj(mundo, "porteadores", 0.05))
	elif tipo in ("orbital", "interplanetaria", "interestelar") and (asentamiento.tipo in TIPOS_CON_MUELLE or asentamiento.cuerpo != mundo.partida.cuerpo_natal):
		# Una estación o una colonia fundada desde una nave tiene su propio muelle: pequeño, pero
		# suficiente para que le lleguen suministros sin construir antes un puerto.
		capacidad += float(_aj(mundo, "muelle_colonia", 30.0)) + asentamiento.cohortes.total() * float(_aj(mundo, "muelle_por_habitante", 0.05))
	return capacidad * mundo.factor(faccion, "logistica") * mundo.factor(faccion, "comercio_capacidad")


def estado_redes(mundo: Mundo, id_asentamiento: str) -> dict[str, dict[str, Any]]:
	"""Situación de las redes eléctrica, de agua, de comunicaciones y de transporte."""
	asentamiento = mundo.partida.asentamientos.get(id_asentamiento)
	if asentamiento is None:
		return {}
	catalogo = mundo.contenido.de("edificios")
	generadores = [i for i in sorted(asentamiento.edificios) if "energia" in catalogo.get(i, {}).get("salidas", {}) and asentamiento.edificios[i].activo]
	generada = asentamiento.energia_generada
	pedida = asentamiento.energia_pedida
	margen = comun.limitar((generada - pedida) / pedida) if pedida > 0.0 else 1.0
	resiliencia = comun.limitar(margen * 2.0 + 0.25 * max(0, len(generadores) - 1))
	poblacion = max(1.0, asentamiento.cohortes.total())
	agua = asentamiento.flujos.get("agua", {})
	necesidad_agua = POB.necesidades(mundo, asentamiento).get("agua", 0.0)
	comunicaciones = POB.efecto_edificios(mundo, asentamiento, "comunicaciones")
	return {
		"energia": {"generada": generada, "pedida": pedida, "cobertura": comun.limitar(generada / pedida) if pedida > 0.0 else 1.0,
			"fuentes": [catalogo[i].get("nombre", i) for i in generadores], "redundancia": len(generadores), "resiliencia": resiliencia},
		"agua": {"producida": agua.get("producido", 0.0) + agua.get("importado", 0.0), "necesaria": necesidad_agua,
			"existencias": asentamiento.inventario.get("agua", 0.0), "cobertura": asentamiento.cobertura.get("agua", 1.0)},
		"comunicaciones": {"capacidad": comunicaciones, "cobertura": comun.limitar(comunicaciones / poblacion)},
		"transporte": {tipo: capacidad_transporte(mundo, asentamiento, tipo) for tipo in TIPOS_TRANSPORTE},
	}
