"""Pantallas de los asentamientos: su gente, sus edificios, sus obras, su trabajo y su almacén.

La lista de asentamientos es la puerta: desde cada uno se abren sus edificios, la cola de
obras, el reparto del trabajo, el mercado y las redes, y se dan las órdenes de construir,
fundar, trasladar población, renombrar o abandonar.

Cada explicación dice la causa: por qué crece o mengua la población, qué carencia hay y de
dónde viene, por qué un edificio rinde por debajo de lo que puede o por qué una obra va lenta.
"""

from __future__ import annotations

from typing import Any

from ..nucleo import estado as E
from ..nucleo.i18n import numero, tr
from ..nucleo.sistemas import economia, infraestructura, poblacion
from . import textos
from .modelo import Accion, Campo, Documento, Seccion, Vista
from .sesion import Sesion

# Órdenes del núcleo que estas pantallas permiten dar (lo comprueban las pruebas).
ORDENES_CUBIERTAS = ("fundar_asentamiento", "trasladar_poblacion", "renombrar_asentamiento", "abandonar_asentamiento", "construir", "cancelar_obra",
	"priorizar_obra", "desmantelar", "modernizar_edificio", "reparar", "activar_edificio", "fijar_prioridad", "comerciar_interno")

TIPOS = {"campamento": "campamento", "aldea": "aldea", "pueblo": "pueblo", "ciudad": "ciudad", "metropolis": "metrópolis", "colonia": "colonia",
	"estacion": "estación", "habitat_orbital": "hábitat orbital", "habitat_asteroide": "hábitat en un asteroide", "ciudad_submarina": "ciudad submarina",
	"ciudad_flotante": "ciudad flotante"}


def _pct(valor: float) -> str:
	return textos.fraccion(valor)


def _propios(s: Sesion) -> list[E.Asentamiento]:
	jugador = s.jugador
	return s.partida.asentamientos_de(jugador.id) if jugador else []


def _asentamiento(s: Sesion, identificador: str | None) -> E.Asentamiento | None:
	asentamiento = s.partida.asentamientos.get(identificador or "")
	if asentamiento is None or asentamiento.abandonado or s.jugador is None or asentamiento.faccion != s.jugador.id:
		return None
	return asentamiento


def _nombre_region(s: Sesion, asentamiento: E.Asentamiento) -> str:
	habitat = poblacion.habitat_de(s.mundo, asentamiento)
	if habitat is not None:
		return habitat.nombre
	# Fuera del mundo natal no hay regiones generadas: se dice el nombre del mundo, nunca su identificador.
	try:
		from ..nucleo import universo
		return str(universo.cuerpo(s.partida, asentamiento.cuerpo or asentamiento.region)["nombre"])
	except Exception:
		return tr("otro mundo")


def _otros(s: Sesion, identificador: str | None, vacio: str = "") -> list[tuple[str, str]]:
	"""Los demás asentamientos del jugador, como opciones de formulario."""
	opciones = [(a.id, tr("{nombre} ({n} habitantes)", nombre=a.nombre, n=numero(round(a.cohortes.total())))) for a in _propios(s) if a.id != identificador]
	return ([("", vacio)] if vacio else []) + opciones


def _causa(s: Sesion, codigo: str) -> str:
	return textos.rellenar(*economia.explicar_causa(s.mundo, codigo))


# --- Detalle de un asentamiento --------------------------------------------------------------

def _texto_poblacion(s: Sesion, identificador: str) -> str:
	"""Quién vive aquí, cómo vive y por qué crece o mengua."""
	resumen = poblacion.resumen_asentamiento(s.mundo, identificador)
	if not resumen:
		return tr("Ese asentamiento ya no existe.")
	partes = [tr("Viven aquí {total} habitantes: {jovenes} jóvenes, {adultos} adultos y {mayores} mayores.", total=numero(round(resumen["poblacion"])),
		jovenes=numero(round(resumen["jovenes"])), adultos=numero(round(resumen["adultos"])), mayores=numero(round(resumen["mayores"])))]
	partes.append(textos.frases(poblacion.explicar_crecimiento(s.mundo, identificador)))
	partes.append(tr("Salud {salud}. Educación {educacion}. Bienestar {bienestar}. Desigualdad {desigualdad}. Desempleo {desempleo}. Descontento {descontento}.",
		salud=_pct(resumen["salud"]), educacion=_pct(resumen["educacion"]), bienestar=_pct(resumen["bienestar"]), desigualdad=_pct(resumen["desigualdad"]),
		desempleo=_pct(resumen["desempleo"]), descontento=_pct(resumen["descontento"])))
	partes.append(tr("Hay vivienda para {capacidad}. Esperanza de vida: unos {vida} turnos.", capacidad=numero(round(resumen["capacidad_vivienda"])),
		vida=numero(round(poblacion.esperanza_de_vida(s.mundo, identificador)))))
	if resumen["soporte_vital"] < 0.99:
		partes.append(tr("El ambiente es hostil: el soporte vital protege al {n} de quienes lo necesitan.", n=_pct(resumen["soporte_vital"])))
	if len(resumen["especies"]) > 1:
		bio = s.partida.biosferas
		nombres = []
		for linaje, parte in sorted(resumen["especies"].items(), key=lambda par: -par[1]):
			nombre = next((b.linajes[linaje].nombre for b in bio.values() if linaje in b.linajes), linaje)
			nombres.append(tr("{especie} ({parte})", especie=nombre, parte=_pct(parte)))
		partes.append(tr("Especies que conviven: {lista}.", lista=", ".join(nombres)))
	asentamiento = s.partida.asentamientos[identificador]
	pide = poblacion.necesidades(s.mundo, asentamiento)
	if pide:
		partes.append(tr("Cada turno la población pide: {lista}.", lista=textos.lista_recursos(pide, s.contenido)))
	return "\n".join(partes)


def _texto_carencias(s: Sesion, asentamiento: E.Asentamiento) -> str:
	if not asentamiento.carencias:
		return tr("No le falta nada de lo que necesita.")
	lineas = [tr("Carencias de este turno:")]
	for recurso, cantidad in sorted(asentamiento.carencias.items()):
		causa = _causa(s, asentamiento.causas.get(recurso, "")) if asentamiento.causas.get(recurso) else ""
		lineas.append(tr("Faltan {n} de {recurso}. {causa}", n=textos.cantidad(cantidad), recurso=textos.nombre(s.contenido, "recursos", recurso).lower(), causa=causa).strip())
	return "\n".join(lineas)


def _detalle_asentamiento(s: Sesion, identificador: str) -> str:
	asentamiento = _asentamiento(s, identificador)
	if asentamiento is None:
		return tr("Ese asentamiento ya no existe o no es tuyo.")
	partes = [tr("{nombre}, {tipo} en {region}. Fundado en el turno {turno}.", nombre=asentamiento.nombre, tipo=tr(TIPOS.get(asentamiento.tipo, asentamiento.tipo)),
		region=_nombre_region(s, asentamiento), turno=asentamiento.fundado_turno)]
	if s.jugador.capital == identificador:
		partes.append(tr("Es tu capital."))
	partes.append(_texto_poblacion(s, identificador))
	partes.append(_texto_carencias(s, asentamiento))
	edificios = sum(e.cantidad for e in asentamiento.edificios.values())
	flojos = [textos.nombre(s.contenido, "edificios", i) for i, e in sorted(asentamiento.edificios.items()) if e.cantidad and e.rendimiento < 0.98]
	partes.append(tr("Tiene {n} edificios y {obras} obras en marcha.", n=edificios, obras=len(asentamiento.obras)))
	if flojos:
		partes.append(tr("Rinden por debajo de lo que pueden: {lista}. Abre sus edificios para ver la causa de cada uno.", lista=", ".join(flojos[:6])))
	if asentamiento.energia_pedida > 0:
		partes.append(tr("Energía: se generan {generada} y se piden {pedida} por turno.", generada=textos.cantidad(asentamiento.energia_generada), pedida=textos.cantidad(asentamiento.energia_pedida)))
	if asentamiento.inventario:
		partes.append(tr("En el almacén: {lista}.", lista=textos.lista_recursos(dict(sorted(asentamiento.inventario.items())), s.contenido)))
	else:
		partes.append(tr("El almacén está vacío."))
	if asentamiento.autonomia > 0 or asentamiento.turnos_sin_suministro > 0:
		partes.append(tr("Autonomía {a}. Turnos sin recibir suministros: {t}.", a=_pct(asentamiento.autonomia), t=asentamiento.turnos_sin_suministro))
	if asentamiento.gobernador:
		politica = s.jugador.politicas.get(asentamiento.gobernador)
		partes.append(tr("Lo administra un gobernador automático: {nombre}.", nombre=politica.nombre if politica else asentamiento.gobernador))
	return "\n".join(p for p in partes if p)


def _texto_redes(s: Sesion, identificador: str) -> str:
	redes = infraestructura.estado_redes(s.mundo, identificador)
	if not redes:
		return tr("Ese asentamiento ya no existe.")
	energia = redes["energia"]
	partes = []
	if energia["pedida"] <= 0 and energia["generada"] <= 0:
		partes.append(tr("Red eléctrica: todavía no hay nada que genere ni que pida energía."))
	else:
		partes.append(tr("Red eléctrica: se generan {g} y se piden {p}, así que se cubre el {c}. Fuentes: {fuentes}. Resiliencia ante averías: {r}.", g=textos.cantidad(energia["generada"]),
			p=textos.cantidad(energia["pedida"]), c=_pct(energia["cobertura"]), fuentes=", ".join(tr(f) for f in energia["fuentes"]) or tr("ninguna"), r=_pct(energia["resiliencia"])))
		if energia["cobertura"] < 0.99:
			partes.append(tr("Falta energía: los edificios que la usan rinden menos. Construye más generación o apaga lo que menos falta haga."))
		elif energia["redundancia"] < 2:
			partes.append(tr("Toda la energía depende de una sola clase de central: una avería lo pararía todo."))
	agua = redes["agua"]
	partes.append(tr("Agua: entran {entra} por turno y se necesitan {hace}; hay {hay} en reserva. Se cubre el {c}.", entra=textos.cantidad(agua["producida"]),
		hace=textos.cantidad(agua["necesaria"]), hay=textos.cantidad(agua["existencias"]), c=_pct(agua["cobertura"])))
	comunicaciones = redes["comunicaciones"]
	partes.append(tr("Comunicaciones: capacidad {cap}, que alcanza al {c} de la población.", cap=textos.cantidad(comunicaciones["capacidad"]), c=_pct(comunicaciones["cobertura"])))
	transporte = {tipo: valor for tipo, valor in redes["transporte"].items() if valor > 0}
	if transporte:
		partes.append(tr("Transporte, en unidades de carga por turno: {lista}.", lista=", ".join(tr("{tipo} {n}", tipo=textos.clave_legible(tipo).lower(), n=textos.cantidad(v)) for tipo, v in transporte.items())))
	else:
		partes.append(tr("Transporte: no puede mover carga por ninguna vía."))
	return "\n".join(partes)


# --- Construir -----------------------------------------------------------------------------------

def _opciones_edificio(s: Sesion, identificador: str | None) -> list[tuple[str, str]]:
	"""Edificios de la era: primero los que se pueden encargar ya."""
	lista = infraestructura.edificios_disponibles(s.mundo, identificador or "")
	lista.sort(key=lambda e: (not e["puede"], e["categoria"], tr(e["nombre"]).lower()))
	return [(e["id"], tr("{nombre} ({categoria})", nombre=tr(e["nombre"]), categoria=textos.clave_legible(e["categoria"]).lower()) if e["puede"] else tr("{nombre}: no se puede todavía", nombre=tr(e["nombre"])))
		for e in lista]


def _texto_yacimiento(s: Sesion, ficha: dict[str, Any]) -> str:
	"""De qué yacimiento vive una mina o un pozo: el de su región o, con menos rendimiento, el de una vecina."""
	yacimiento = ficha.get("yacimiento")
	if not yacimiento or not yacimiento.get("region"):
		return ""
	recurso = textos.nombre(s.contenido, "recursos", str(yacimiento.get("recurso", ""))).lower()
	queda = textos.cantidad(float(yacimiento.get("queda", 0.0)))
	if yacimiento.get("vecina"):
		return tr("Explota el yacimiento de {recurso} de la región vecina {region}, al {r} de rendimiento por la distancia; quedan {queda}.", recurso=recurso,
			region=yacimiento.get("nombre_region", ""), r=_pct(float(yacimiento.get("rendimiento", 1.0))), queda=queda)
	return tr("Explota el yacimiento de {recurso} de su propia región, {region}; quedan {queda}.", recurso=recurso, region=yacimiento.get("nombre_region", ""), queda=queda)


def _ficha_edificio(s: Sesion, identificador: str | None, edificio: str) -> dict[str, Any] | None:
	"""Ficha de un edificio en este asentamiento, tal como la da el núcleo."""
	return next((e for e in infraestructura.edificios_disponibles(s.mundo, identificador or "", todos=True) if e["id"] == edificio), None)


def _sugerencias(s: Sesion, identificador: str | None) -> list[dict[str, Any]]:
	"""Obras que cubrirían las carencias del asentamiento, según el planificador del núcleo."""
	from ..nucleo import planificacion

	asentamiento = _asentamiento(s, identificador)
	if asentamiento is None or s.jugador is None:
		return []
	propuestas = list(planificacion.obras_para_necesidades(s.mundo, s.jugador, asentamiento, 12))
	for fila in infraestructura.modernizables(s.mundo, identificador or ""):
		if fila["libres"] > 0 and fila["puede"]:
			propuestas.append({"edificio": fila["sucesor"], "cantidad": fila["libres"], "moderniza": fila["id"],
				"motivo": "Modernizar los edificios antiguos de la misma función: rinden menos desde que sabes construir este, y al sustituirlos recuperas parte de sus materiales."})
	return propuestas


def vista_sugerencias(s: Sesion, id_asentamiento: str) -> Vista:
	"""Qué conviene construir en un asentamiento, con el motivo de cada propuesta."""
	def filas() -> list[tuple[str, list[str]]]:
		return [(str(indice), [textos.nombre(s.contenido, "edificios", o["edificio"]), numero(int(o.get("cantidad", 1))), tr(o.get("motivo", ""))]) for indice, o in enumerate(_sugerencias(s, id_asentamiento))]

	def una(fila: str | None) -> dict[str, Any] | None:
		lista = _sugerencias(s, id_asentamiento)
		return lista[int(fila)] if fila is not None and fila.isdigit() and int(fila) < len(lista) else None

	def detalle(fila: str) -> str:
		sugerencia = una(fila)
		if sugerencia is None:
			return tr("Esa propuesta ya no hace falta.")
		if sugerencia.get("moderniza"):
			return tr("Se propone sustituir {n} de {viejo} por {edificio}. Motivo: {motivo}", n=numero(int(sugerencia.get("cantidad", 1))), viejo=textos.nombre(s.contenido, "edificios", sugerencia["moderniza"]),
				edificio=textos.nombre(s.contenido, "edificios", sugerencia["edificio"]), motivo=tr(sugerencia.get("motivo", ""))) + "\n" + _detalle_edificio_catalogo(s, id_asentamiento, sugerencia["edificio"])
		return tr("Se propone construir {n} de {edificio}. Motivo: {motivo}", n=numero(int(sugerencia.get("cantidad", 1))), edificio=textos.nombre(s.contenido, "edificios", sugerencia["edificio"]),
			motivo=tr(sugerencia.get("motivo", ""))) + "\n" + _detalle_edificio_catalogo(s, id_asentamiento, sugerencia["edificio"])

	asentamiento = _asentamiento(s, id_asentamiento)
	return Vista("sugerencias", tr("Qué conviene construir en {lugar}", lugar=asentamiento.nombre if asentamiento else ""), [tr("Edificio"), tr("Cuántos"), tr("Motivo")], filas, detalle, [
		Accion("encargar", tr("Encargar esta obra"), tr("Encarga la obra propuesta. La lista se recalcula después: lo ya encargado deja de proponerse."),
			disponible=lambda fila: "" if una(fila) else tr("Esa propuesta ya no hace falta."),
			orden=lambda fila, v: ({"tipo": "modernizar_edificio", "asentamiento": id_asentamiento, "edificio": (una(fila) or {}).get("moderniza", ""), "cantidad": int((una(fila) or {}).get("cantidad", 1))}
				if (una(fila) or {}).get("moderniza") else
				{"tipo": "construir", "asentamiento": id_asentamiento, "edificio": (una(fila) or {}).get("edificio", ""), "cantidad": int((una(fila) or {}).get("cantidad", 1))})),
	], ayuda=tr("Propuestas de un consejero: obras que cubrirían lo que le falta a este asentamiento (energía, lo que su gente necesita, vivienda). Son consejos, no órdenes: decide tú."),
		vacia=tr("Ahora mismo no hay ninguna obra urgente que proponer aquí: las necesidades están cubiertas o ya hay obras encargadas para ellas."))


def _detalle_edificio_catalogo(s: Sesion, identificador: str | None, edificio: Any) -> str:
	for e in infraestructura.edificios_disponibles(s.mundo, identificador or "", todos=True):
		if e["id"] != edificio:
			continue
		partes = [tr(e["descripcion"]) if e["descripcion"] else tr(e["nombre"])]
		partes.append(tr("Cuesta {coste} y tarda {turnos} turnos. Necesita {trabajadores} trabajadores.", coste=textos.lista_recursos(e["coste"], s.contenido), turnos=e["turnos"],
			trabajadores=textos.cantidad(e["trabajadores"])))
		if e["entradas"]:
			partes.append(tr("Consume por turno: {lista}.", lista=textos.lista_recursos(e["entradas"], s.contenido)))
		if e["salidas"]:
			partes.append(tr("Produce por turno: {lista}.", lista=textos.lista_recursos(e["salidas"], s.contenido)))
		if e["energia"]:
			partes.append(tr("Pide {n} de energía por turno.", n=textos.cantidad(e["energia"])))
		partes.append(tr("Aquí ya hay {n}.", n=e["tiene"]))
		if _texto_yacimiento(s, e):
			partes.append(_texto_yacimiento(s, e))
		if e["obsoleto"]:
			partes.append(tr("Hay un edificio más moderno que hace lo mismo mejor."))
		if not e["puede"]:
			partes.append(tr("No se puede encargar: {motivo}", motivo=textos.rellenar(e["motivo"], e["huecos"])))
		elif e["faltan_materiales"]:
			partes.append(tr("Se puede encargar, pero irá despacio hasta que haya materiales: faltan {lista}.", lista=textos.lista_recursos(e["faltan_materiales"], s.contenido)))
		return " ".join(partes)
	return ""


def _accion_construir(s: Sesion) -> Accion:
	return Accion("construir", tr("Construir"), tr("Encarga un edificio. Los materiales se pagan según avanza la obra y hacen falta trabajadores libres. La lista explica qué le falta a cada edificio."),
		disponible=lambda i: "" if _opciones_edificio(s, i) else tr("No hay ningún edificio que tu civilización sepa construir todavía."),
		campos=lambda i: [
			Campo("edificio", tr("Edificio"), "opcion", _opciones_edificio(s, i), ayuda=tr("Primero aparecen los que se pueden encargar ahora. La explicación de cada uno dice su coste, lo que produce y lo que falta."),
				detalle=lambda valor, _v: _detalle_edificio_catalogo(s, i, valor)),
			Campo("cantidad", tr("Cuántos"), "entero", defecto=1, minimo=1, maximo=50, ayuda=tr("Se construyen de uno en uno dentro de la misma obra.")),
		],
		orden=lambda i, v: {"tipo": "construir", "asentamiento": i, "edificio": v["edificio"], "cantidad": int(v.get("cantidad") or 1)})


# --- Edificios de un asentamiento ---------------------------------------------------------------------

def _detalle_edificado(s: Sesion, id_asentamiento: str, edificio: str) -> str:
	asentamiento = _asentamiento(s, id_asentamiento)
	edificado = asentamiento.edificios.get(edificio) if asentamiento else None
	if edificado is None:
		return tr("Ese edificio ya no está aquí.")
	datos = s.contenido.de("edificios").get(edificio, {})
	partes = [tr("{nombre}: hay {n}. {descripcion}", nombre=textos.nombre(s.contenido, "edificios", edificio), n=edificado.cantidad, descripcion=textos.descripcion(s.contenido, "edificios", edificio))]
	plantilla = float(datos.get("trabajadores", 0.0)) * edificado.cantidad
	partes.append(tr("Trabajan aquí {hay} de {plantilla}. Rinde al {r}. {causa}", hay=numero(round(edificado.trabajadores)), plantilla=numero(round(plantilla)),
		r=_pct(edificado.rendimiento), causa=_causa(s, edificado.causa) if edificado.activo else tr("Está apagado.")))
	partes.append(tr("Estado de conservación: {c}.", c=_pct(edificado.condicion)))
	if edificado.condicion < 0.7:
		coste = infraestructura.coste_reparacion(s.mundo, asentamiento, edificio)
		partes.append(tr("Repararlo cuesta {coste}.", coste=textos.lista_recursos(coste, s.contenido)))
	if datos.get("entradas"):
		partes.append(tr("Cada uno consume por turno: {lista}.", lista=textos.lista_recursos(datos["entradas"], s.contenido)))
	if datos.get("salidas"):
		partes.append(tr("Cada uno produce por turno a pleno rendimiento: {lista}.", lista=textos.lista_recursos(datos["salidas"], s.contenido)))
	if datos.get("energia"):
		partes.append(tr("Cada uno pide {n} de energía.", n=textos.cantidad(datos["energia"])))
	if datos.get("mantenimiento"):
		partes.append(tr("Mantenimiento por turno: {lista}.", lista=textos.lista_recursos(datos["mantenimiento"], s.contenido)))
	if datos.get("efectos"):
		partes.append(tr("Efectos: {efectos}.", efectos=textos.efectos(datos["efectos"])))
	if datos.get("contaminacion"):
		partes.append(tr("Contamina la región."))
	ficha = _ficha_edificio(s, id_asentamiento, edificio) if datos.get("requiere_yacimiento") else None
	if ficha and _texto_yacimiento(s, ficha):
		partes.append(_texto_yacimiento(s, ficha))
	return "\n".join(partes)


def _campo_prioridad() -> Campo:
	return Campo("valor", tr("Prioridad de trabajo"), "entero", defecto=5, minimo=0, maximo=10,
		ayuda=tr("De 0 a 10. Lo que tiene más prioridad recibe trabajadores antes. Con 0 no se le asigna nadie."))


def _modernizable(s: Sesion, id_asentamiento: str, edificio: str | None) -> dict[str, Any] | None:
	"""Ficha de modernización de un edificio del asentamiento, o nada si no tiene sucesor construible."""
	return next((f for f in infraestructura.modernizables(s.mundo, id_asentamiento) if f["id"] == edificio), None)


def _no_modernizable(s: Sesion, id_asentamiento: str, edificio: str | None) -> str:
	"""Por qué no se puede modernizar (vacío si se puede)."""
	ficha = _modernizable(s, id_asentamiento, edificio)
	if ficha is None:
		return tr("Este edificio no tiene todavía un sucesor que sepas construir.")
	if ficha["libres"] <= 0:
		return tr("Todos los de este tipo están ya en obras.")
	if not ficha["puede"]:
		return textos.rellenar(ficha["motivo"], ficha["huecos"])
	return ""


def _confirmar_modernizar(s: Sesion, id_asentamiento: str, edificio: str | None, cantidad: int) -> str:
	ficha = _modernizable(s, id_asentamiento, edificio) or {}
	partes = [tr("¿Sustituir {n} de {viejo} por {nuevo}?", n=cantidad, viejo=tr(ficha.get("nombre", "")), nuevo=tr(ficha.get("nombre_sucesor", "")))]
	if ficha.get("coste"):
		partes.append(tr("Coste de cada uno: {lista}.", lista=textos.lista_recursos(ficha["coste"], s.contenido)))
	if ficha.get("recupera"):
		partes.append(tr("Al terminar recuperas de cada antiguo: {lista}.", lista=textos.lista_recursos(ficha["recupera"], s.contenido)))
	return " ".join(partes)


def vista_edificios(s: Sesion, id_asentamiento: str) -> Vista:
	"""Edificios de un asentamiento con su rendimiento y la causa de cada cuello de botella."""
	def filas() -> list[tuple[str, list[str]]]:
		asentamiento = _asentamiento(s, id_asentamiento)
		if asentamiento is None:
			return []
		resultado = []
		for fila in economia.reparto_trabajo(s.mundo, id_asentamiento):
			if fila["clave"] == "construccion":
				continue
			edificado = asentamiento.edificios[fila["clave"]]
			estado = tr("apagado") if not fila["activo"] else (_causa(s, fila["causa"]) if fila["rendimiento"] < 0.98 else tr("a pleno rendimiento"))
			resultado.append((fila["clave"], [tr(fila["nombre"]), numero(fila["cantidad"]), _pct(fila["rendimiento"]),
				tr("{hay} de {plantilla}", hay=numero(round(fila["trabajadores"])), plantilla=numero(round(fila["plantilla"]))), estado, _pct(edificado.condicion), numero(fila["prioridad"])]))
		return resultado

	def nombre_lugar() -> str:
		asentamiento = _asentamiento(s, id_asentamiento)
		return asentamiento.nombre if asentamiento else ""

	acciones = [
		Accion("prioridad", tr("Cambiar su prioridad de trabajo"), tr("Decide si este edificio recibe trabajadores antes o después que los demás."),
			campos=lambda _i: [_campo_prioridad()], orden=lambda i, v: {"tipo": "fijar_prioridad", "asentamiento": id_asentamiento, "clave": i, "valor": int(v["valor"])}),
		Accion("activar", tr("Encender o apagar"), tr("Un edificio apagado no consume, no produce y no ocupa trabajadores, pero se sigue deteriorando."),
			orden=lambda i, _v: {"tipo": "activar_edificio", "asentamiento": id_asentamiento, "edificio": i,
				"activo": not _asentamiento(s, id_asentamiento).edificios[i].activo}),
		Accion("reparar", tr("Reparar"), tr("Paga materiales para devolver el edificio a buen estado."),
			disponible=lambda i: tr("Está en buen estado; no necesita reparación.") if _asentamiento(s, id_asentamiento).edificios[i].condicion >= 0.99 else "",
			orden=lambda i, _v: {"tipo": "reparar", "asentamiento": id_asentamiento, "edificio": i}),
		Accion("modernizar", tr("Modernizar"), tr("Sustituye edificios de este tipo por su sucesor más moderno. Los antiguos siguen trabajando hasta que el nuevo está listo, la obra tarda menos que una nueva y recuperas parte de los materiales."),
			disponible=lambda i: _no_modernizable(s, id_asentamiento, i),
			campos=lambda i: [Campo("cantidad", tr("Cuántos modernizar"), "entero", defecto=max(1, (_modernizable(s, id_asentamiento, i) or {}).get("libres", 1)), minimo=1,
				maximo=max(1, (_modernizable(s, id_asentamiento, i) or {}).get("libres", 1)), ayuda=tr("De serie, todos los de este tipo que no estén ya en obras."))],
			orden=lambda i, v: {"tipo": "modernizar_edificio", "asentamiento": id_asentamiento, "edificio": i, "cantidad": int(v.get("cantidad") or 1)},
			confirmar=lambda i, v: _confirmar_modernizar(s, id_asentamiento, i, int(v.get("cantidad") or 1))),
		Accion("desmantelar", tr("Desmantelar"), tr("Derriba edificios de este tipo y recupera parte de sus materiales. Es una obra más de la cola."),
			campos=lambda i: [Campo("cantidad", tr("Cuántos"), "entero", defecto=1, minimo=1, maximo=max(1, _asentamiento(s, id_asentamiento).edificios[i].cantidad),
				ayuda=tr("No puedes derribar más de los que hay."))],
			orden=lambda i, v: {"tipo": "desmantelar", "asentamiento": id_asentamiento, "edificio": i, "cantidad": int(v.get("cantidad") or 1)},
			confirmar=lambda i, v: tr("¿Desmantelar {n} de {edificio}? Solo se recupera una parte de los materiales.", n=int(v.get("cantidad") or 1), edificio=textos.nombre(s.contenido, "edificios", i or ""))),
		Accion("construir", tr("Construir otro edificio"), tr("Encarga un edificio nuevo en este asentamiento."), necesita_fila=False,
			campos=lambda _i: _accion_construir(s).campos(id_asentamiento), orden=lambda _i, v: _accion_construir(s).orden(id_asentamiento, v)),
	]
	return Vista("edificios", tr("Edificios de {lugar}", lugar=nombre_lugar()), [tr("Edificio"), tr("Cantidad"), tr("Rendimiento"), tr("Trabajadores"), tr("Estado"), tr("Conservación"), tr("Prioridad")],
		filas, lambda i: _detalle_edificado(s, id_asentamiento, i), acciones,
		ayuda=tr("Cada edificio rinde según sus trabajadores, sus materias primas, la energía, su estado y el yacimiento. La columna de estado dice qué lo frena."),
		vacia=tr("Aquí no hay ningún edificio todavía. La gente vive de recolectar, cazar y acarrear agua."))


# --- Obras ---------------------------------------------------------------------------------------------

def _obra(s: Sesion, id_asentamiento: str, id_obra: str | None) -> dict[str, Any] | None:
	for fila in infraestructura.cola_de_obras(s.mundo, id_asentamiento):
		if fila["id"] == id_obra:
			return fila
	return None


def _detalle_obra(s: Sesion, id_asentamiento: str, id_obra: str) -> str:
	fila = _obra(s, id_asentamiento, id_obra)
	if fila is None:
		return tr("Esa obra ya ha terminado o se ha cancelado.")
	accion = tr("Desmantelar") if fila["desmantelar"] else (tr("Modernizar") if fila.get("sustituye") else tr("Construir"))
	partes = [tr("{accion} {n} de {edificio}. Es la obra número {posicion} de la cola. Avance: {avance}.", accion=accion, n=fila["cantidad"], edificio=tr(fila["nombre"]),
		posicion=fila["posicion"] + 1, avance=_pct(min(1.0, fila["progreso"])))]
	if fila["motivo"]:
		partes.append(textos.rellenar(fila["motivo"], fila["huecos"]))
	else:
		partes.append(tr("Avanza con normalidad."))
	if fila.get("sustituye"):
		partes.append(tr("Sustituye a {viejo}, que sigue trabajando hasta que esta obra termine.", viejo=tr(fila["nombre_sustituido"])))
	if fila["pagado"]:
		partes.append(tr("Materiales ya pagados: {lista}.", lista=textos.lista_recursos(fila["pagado"], s.contenido)))
	coste = s.contenido.de("edificios").get(fila["edificio"], {}).get("coste", {})
	if coste and not fila["desmantelar"]:
		partes.append(tr("Coste total de cada uno: {lista}.", lista=textos.lista_recursos(coste, s.contenido)))
	partes.append(tr("La encargó el gobernador automático.") if fila["ordenada_por"] != "jugador" else tr("La encargaste tú."))
	return "\n".join(partes)


def vista_obras(s: Sesion, id_asentamiento: str) -> Vista:
	"""Cola de obras de un asentamiento."""
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for fila in infraestructura.cola_de_obras(s.mundo, id_asentamiento):
			tipo = tr("desmantelar") if fila["desmantelar"] else (tr("modernizar") if fila.get("sustituye") else tr("construir"))
			estado = textos.rellenar(fila["motivo"], fila["huecos"]) if fila["motivo"] else tr("en marcha")
			resultado.append((fila["id"], [tr("{edificio} ({tipo})", edificio=tr(fila["nombre"]), tipo=tipo), numero(fila["cantidad"]), _pct(min(1.0, fila["progreso"])), estado, numero(fila["posicion"] + 1)]))
		return resultado

	def total() -> int:
		return len(infraestructura.cola_de_obras(s.mundo, id_asentamiento))

	acciones = [
		Accion("priorizar", tr("Cambiar su puesto en la cola"), tr("Las obras se atienden por orden: la primera recibe antes los trabajadores y los materiales."),
			campos=lambda _i: [Campo("posicion", tr("Nuevo puesto en la cola"), "entero", defecto=1, minimo=1, maximo=max(1, total()), ayuda=tr("1 es la primera."))],
			orden=lambda i, v: {"tipo": "priorizar_obra", "asentamiento": id_asentamiento, "obra": i, "posicion": int(v["posicion"]) - 1}),
		Accion("cancelar", tr("Cancelar la obra"), tr("Detiene la obra y devuelve los materiales que ya se habían pagado."),
			orden=lambda i, _v: {"tipo": "cancelar_obra", "asentamiento": id_asentamiento, "obra": i},
			confirmar=lambda _i, _v: tr("¿Cancelar esta obra? Se pierde el trabajo hecho.")),
		Accion("prioridad_obras", tr("Prioridad de trabajo de las obras"), tr("Decide si las obras reciben trabajadores antes o después que los edificios."), necesita_fila=False,
			campos=lambda _i: [_campo_prioridad()], orden=lambda _i, v: {"tipo": "fijar_prioridad", "asentamiento": id_asentamiento, "clave": "construccion", "valor": int(v["valor"])}),
		Accion("construir", tr("Encargar otra obra"), tr("Encarga un edificio nuevo."), necesita_fila=False,
			campos=lambda _i: _accion_construir(s).campos(id_asentamiento), orden=lambda _i, v: _accion_construir(s).orden(id_asentamiento, v)),
	]
	asentamiento = _asentamiento(s, id_asentamiento)
	return Vista("obras", tr("Obras de {lugar}", lugar=asentamiento.nombre if asentamiento else ""), [tr("Obra"), tr("Cantidad"), tr("Avance"), tr("Estado"), tr("Puesto")],
		filas, lambda i: _detalle_obra(s, id_asentamiento, i), acciones,
		ayuda=tr("Las obras avanzan según los trabajadores libres y los materiales que haya en el almacén. Si una va lenta, su estado dice qué le falta."),
		vacia=tr("No hay ninguna obra en marcha."))


# --- Trabajo y prioridades -------------------------------------------------------------------------------

def _claves_generales(s: Sesion) -> list[tuple[str, str]]:
	opciones = [("construccion", tr("Las obras"))]
	opciones += [(f"categoria:{c}", tr("Todos los edificios de {categoria}", categoria=textos.clave_legible(c).lower())) for c in economia.ORDEN_CATEGORIAS]
	tareas = s.mundo.ajuste("economia", "subsistencia", economia.SUBSISTENCIA)
	opciones += [(f"tarea:{t['id']}", tr("Tarea sin edificio: {nombre}", nombre=tr(t["nombre"]))) for t in tareas]
	return opciones


def vista_trabajo(s: Sesion, id_asentamiento: str) -> Vista:
	"""Cómo quedó repartido el trabajo en el último turno y qué prioridad tiene cada cosa."""
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for fila in economia.reparto_trabajo(s.mundo, id_asentamiento):
			nombre = tr("Obras") if fila["clave"] == "construccion" else tr(fila["nombre"])
			resultado.append((fila["clave"], [nombre, numero(fila["prioridad"]), tr("{hay} de {plantilla}", hay=numero(round(fila["trabajadores"])), plantilla=numero(round(fila["plantilla"]))),
				_pct(fila["rendimiento"]), textos.clave_legible(fila["categoria"]) if fila["categoria"] else tr("Obras")]))
		return resultado

	def detalle(clave: str) -> str:
		asentamiento = _asentamiento(s, id_asentamiento)
		if asentamiento is None:
			return tr("Ese asentamiento ya no existe.")
		propia = asentamiento.prioridades.get(clave)
		base = tr("Tiene una prioridad fijada por ti: {n}.", n=propia) if propia is not None else tr("Usa la prioridad de serie de su clase.")
		if clave == "construccion":
			return tr("Trabajadores dedicados a las obras en el último turno: {n}. {base}", n=numero(round(asentamiento.mano_obras)), base=base)
		return _detalle_edificado(s, id_asentamiento, clave) + "\n" + base

	def resumen() -> str:
		asentamiento = _asentamiento(s, id_asentamiento)
		if asentamiento is None:
			return ""
		generales = dict(_claves_generales(s))

		def nombre_de(clave: str) -> str:
			# Una prioridad puede ser de un edificio, de las obras, de una categoría entera o de una tarea sin edificio.
			if clave in generales:
				return generales[clave]
			return textos.nombre(s.contenido, "edificios", clave) if clave in s.contenido.de("edificios") else textos.clave_legible(clave)

		fijadas = ", ".join(f"{nombre_de(clave)} {valor}" for clave, valor in sorted(asentamiento.prioridades.items()))
		return tr("Hay {adultos} adultos; el desempleo es del {d}. Prioridades fijadas a mano: {lista}.", adultos=numero(round(asentamiento.cohortes.adultos)),
			d=_pct(asentamiento.desempleo), lista=fijadas or tr("ninguna"))

	acciones = [
		Accion("prioridad", tr("Fijar su prioridad"), tr("De 0 a 10. Lo más prioritario recibe trabajadores antes; con 0 no recibe ninguno."),
			campos=lambda _i: [_campo_prioridad()], orden=lambda i, v: {"tipo": "fijar_prioridad", "asentamiento": id_asentamiento, "clave": i, "valor": int(v["valor"])}),
		Accion("quitar", tr("Devolverla a su valor de serie"), tr("Quita la prioridad fijada a mano."),
			orden=lambda i, _v: {"tipo": "fijar_prioridad", "asentamiento": id_asentamiento, "clave": i, "valor": None}),
		Accion("general", tr("Prioridad de una categoría o de una tarea"), tr("Fija de una vez la prioridad de todos los edificios de una categoría, de una tarea de subsistencia o de las obras."), necesita_fila=False,
			campos=lambda _i: [Campo("clave", tr("A qué se aplica"), "opcion", _claves_generales(s), ayuda=tr("Las tareas sin edificio son la recolección, el acarreo de agua y la recogida de materiales.")), _campo_prioridad()],
			orden=lambda _i, v: {"tipo": "fijar_prioridad", "asentamiento": id_asentamiento, "clave": v["clave"], "valor": int(v["valor"])}),
	]
	asentamiento = _asentamiento(s, id_asentamiento)
	return Vista("trabajo", tr("Trabajo en {lugar}", lugar=asentamiento.nombre if asentamiento else ""), [tr("Destino"), tr("Prioridad"), tr("Trabajadores"), tr("Rendimiento"), tr("Categoría")],
		filas, detalle, acciones,
		ayuda=tr("Los adultos se reparten solos entre edificios, tareas y obras siguiendo las prioridades. Súbele la prioridad a lo que quieras que no se quede sin gente."),
		vacia=tr("No hay edificios ni obras a los que repartir trabajo."), resumen=resumen)


# --- Mercado y almacén -----------------------------------------------------------------------------------------

def texto_deficit(s: Sesion, id_asentamiento: str, recurso: str) -> str:
	"""Origen de un déficit en un asentamiento y herramientas para corregirlo."""
	explicacion = economia.explicar_deficit(s.mundo, id_asentamiento, recurso)
	partes = [textos.frases(explicacion["origen"])]
	if explicacion["deficit"] > 0:
		partes.append(tr("Déficit por turno: {n}.", n=textos.cantidad(explicacion["deficit"])))
	else:
		partes.append(tr("Ahora mismo no hay déficit de este recurso."))
	if explicacion["herramientas"]:
		partes.append(tr("Qué puedes hacer:"))
		partes.append(textos.frases(explicacion["herramientas"]))
	return "\n".join(p for p in partes if p)


def _campos_envio(s: Sesion, id_asentamiento: str, recurso: str | None) -> list[Campo]:
	asentamiento = _asentamiento(s, id_asentamiento)
	hay = asentamiento.inventario.get(recurso or "", 0.0) if asentamiento else 0.0
	return [
		Campo("destino", tr("Asentamiento de destino"), "opcion", _otros(s, id_asentamiento), ayuda=tr("Tiene que haber una ruta activa entre los dos.")),
		Campo("cantidad", tr("Cantidad que se envía"), "decimal", defecto=round(hay / 2, 1), minimo=0.1, maximo=max(0.1, round(hay, 1)),
			ayuda=tr("Como mucho, lo que hay en el almacén y lo que la ruta puede llevar en un turno.")),
	]


def vista_mercado(s: Sesion, id_asentamiento: str) -> Vista:
	"""Almacén, precios y flujos de un asentamiento, recurso a recurso."""
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for fila in economia.mercado(s.mundo, id_asentamiento):
			saldo = fila["producido"] + fila["importado"] - fila["consumido"] - fila["exportado"] - fila["perdido"]
			resultado.append((fila["recurso"], [tr(fila["nombre"]), textos.cantidad(fila["existencias"]), textos.cantidad(saldo), textos.cantidad(fila["producido"]),
				textos.cantidad(fila["consumido"]), textos.cantidad(fila["carencia"]), textos.cantidad(fila["precio"])]))
		return resultado

	def detalle(recurso: str) -> str:
		fila = next((f for f in economia.mercado(s.mundo, id_asentamiento) if f["recurso"] == recurso), None)
		if fila is None:
			return tr("Ese recurso ya no aparece en el almacén.")
		partes = [tr("{recurso}. {descripcion}", recurso=tr(fila["nombre"]), descripcion=textos.descripcion(s.contenido, "recursos", recurso))]
		partes.append(tr("Precio local {precio}; su valor de referencia es {base}. {lectura}", precio=textos.cantidad(fila["precio"]), base=textos.cantidad(fila["valor_base"]),
			lectura=tr("Está caro: escasea.") if fila["precio"] > fila["valor_base"] * 1.25 else (tr("Está barato: sobra.") if fila["precio"] < fila["valor_base"] * 0.8 else tr("Precio normal."))))
		partes.append(tr("Llegan de otros lugares {importado} y se envían fuera {exportado}; se pierden {perdido} por mermas o por falta de almacén.",
			importado=textos.cantidad(fila["importado"]), exportado=textos.cantidad(fila["exportado"]), perdido=textos.cantidad(fila["perdido"])))
		partes.append(texto_deficit(s, id_asentamiento, recurso))
		return "\n".join(partes)

	def resumen() -> str:
		asentamiento = _asentamiento(s, id_asentamiento)
		if asentamiento is None:
			return ""
		return tr("El almacén guarda {hay} unidades de un máximo de {cabe}.", hay=textos.cantidad(sum(asentamiento.inventario.values())),
			cabe=textos.cantidad(economia.capacidad_almacen(s.mundo, asentamiento)))

	acciones = [
		Accion("deficit", tr("Explicar el déficit"), tr("De dónde viene la falta de este recurso y qué puedes hacer para corregirla."),
			abrir=lambda i: Documento(tr("Déficit de {recurso}", recurso=textos.nombre(s.contenido, "recursos", i or "")), texto_deficit(s, id_asentamiento, i or ""))),
		Accion("enviar", tr("Enviar a otro asentamiento"), tr("Manda existencias de este recurso a otro asentamiento tuyo por una ruta activa."),
			disponible=lambda i: (tr("No tienes otro asentamiento al que enviarlo.") if not _otros(s, id_asentamiento) else
				(tr("No hay existencias de ese recurso en el almacén.") if _asentamiento(s, id_asentamiento).inventario.get(i or "", 0.0) <= 0 else "")),
			campos=lambda i: _campos_envio(s, id_asentamiento, i),
			orden=lambda i, v: {"tipo": "comerciar_interno", "origen": id_asentamiento, "destino": v["destino"], "recurso": i, "cantidad": float(v["cantidad"])}),
	]
	asentamiento = _asentamiento(s, id_asentamiento)
	return Vista("mercado", tr("Almacén y mercado de {lugar}", lugar=asentamiento.nombre if asentamiento else ""),
		[tr("Recurso"), tr("Existencias"), tr("Saldo por turno"), tr("Producido"), tr("Consumido"), tr("Carencia"), tr("Precio")], filas, detalle, acciones,
		ayuda=tr("Las existencias son lo que hay guardado; lo demás son flujos del último turno. El precio sube cuando algo escasea y baja cuando sobra."),
		vacia=tr("El almacén está vacío y no se ha movido nada este turno."), resumen=resumen)


# --- Fundar, trasladar, renombrar, abandonar -----------------------------------------------------------------------

def _regiones(s: Sesion, origen: str | None) -> list[tuple[str, str]]:
	asentamiento = _asentamiento(s, origen)
	if asentamiento is None:
		return []
	bio = s.partida.biosferas.get(asentamiento.cuerpo)
	return [(r, bio.habitats[r].nombre) for r in poblacion.regiones_alcanzables(s.mundo, s.jugador, asentamiento.cuerpo)] if bio else []


def _detalle_region(s: Sesion, origen: str | None, region: Any) -> str:
	asentamiento = _asentamiento(s, origen)
	bio = s.partida.biosferas.get(asentamiento.cuerpo) if asentamiento else None
	habitat = bio.habitats.get(region) if bio else None
	if habitat is None:
		return ""
	riquezas = {r: c for r, c in habitat.yacimientos.items() if c > 0}
	return tr("{nombre}: {tipo}. Temperatura {t} grados, humedad {h}. Riquezas: {lista}. Contaminación {c}.", nombre=habitat.nombre,
		tipo=textos.nombre(s.contenido, "habitats", habitat.tipo), t=textos.cantidad(habitat.temperatura), h=_pct(habitat.humedad),
		lista=textos.lista_recursos(riquezas, s.contenido), c=_pct(habitat.contaminacion))


def _no_fundar(s: Sesion, origen: str | None) -> str:
	asentamiento = _asentamiento(s, origen)
	if asentamiento is None:
		return tr("Elige el asentamiento del que saldrán los colonos.")
	minimo = float(s.mundo.ajuste("poblacion", "colonos_minimos", 20.0))
	if asentamiento.cohortes.total() < minimo * 2:
		return tr("{lugar} tiene muy poca gente: hacen falta al menos {n} habitantes para ceder colonos y no quedarse vacío.", lugar=asentamiento.nombre, n=int(minimo * 2))
	if not _regiones(s, origen):
		return tr("No hay ninguna región libre vecina de las que ya habitas en este mundo.")
	return ""


def _campos_fundar(s: Sesion, origen: str | None) -> list[Campo]:
	asentamiento = _asentamiento(s, origen)
	minimo = int(s.mundo.ajuste("poblacion", "colonos_minimos", 20.0))
	maximo = max(minimo, int(asentamiento.cohortes.total() - minimo)) if asentamiento else minimo
	llevables = sorted(r for r, c in (asentamiento.inventario.items() if asentamiento else []) if c >= 1)
	return [
		Campo("region", tr("Región donde se funda"), "opcion", _regiones(s, origen), ayuda=tr("Solo regiones libres y vecinas de las que ya habitas."),
			detalle=lambda valor, _v: _detalle_region(s, origen, valor)),
		Campo("poblacion", tr("Colonos"), "entero", defecto=min(maximo, max(minimo, 60)), minimo=minimo, maximo=maximo, paso=10,
			ayuda=tr("Salen del asentamiento de origen, que debe quedarse con un mínimo de gente.")),
		Campo("nombre", tr("Nombre del nuevo asentamiento"), "texto", obligatorio=False, ayuda=tr("Déjalo vacío para que reciba un nombre de tu cultura.")),
		Campo("provisiones", tr("Provisiones que se llevan"), "multiple", textos.opciones_recursos(s.contenido, llevables), defecto=[r for r in ("alimento", "agua") if r in llevables],
			obligatorio=False, ayuda=tr("De cada recurso marcado se lleva la parte del almacén que se indica a continuación.")),
		Campo("parte", tr("Porcentaje del almacén que se llevan de cada recurso marcado"), "entero", defecto=20, minimo=1, maximo=90, paso=5,
			ayuda=tr("Lo que se lleven deja de estar en el asentamiento de origen.")),
	]


def _orden_fundar(s: Sesion, origen: str | None, v: dict[str, Any]) -> dict[str, Any]:
	asentamiento = _asentamiento(s, origen)
	parte = float(v.get("parte") or 0) / 100.0
	inventario = {r: round(asentamiento.inventario.get(r, 0.0) * parte, 2) for r in (v.get("provisiones") or [])} if asentamiento else {}
	return {"tipo": "fundar_asentamiento", "origen": origen, "region": v["region"], "poblacion": int(v["poblacion"]), "nombre": v.get("nombre") or "",
		"inventario": {r: c for r, c in inventario.items() if c > 0}}


def vista_asentamientos(s: Sesion) -> Vista:
	"""Lista de asentamientos del jugador."""
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for a in _propios(s):
			carencias = ", ".join(textos.nombre(s.contenido, "recursos", r).lower() for r in sorted(a.carencias)) or tr("ninguna")
			nombre = a.nombre + (tr(" (capital)") if s.jugador.capital == a.id else "")
			resultado.append((a.id, [nombre, tr(TIPOS.get(a.tipo, a.tipo)), numero(round(a.cohortes.total())), _nombre_region(s, a), _pct(a.salud), _pct(a.bienestar),
				carencias, numero(len(a.obras))]))
		return resultado

	def resumen() -> str:
		lugares = _propios(s)
		total = sum(a.cohortes.total() for a in lugares)
		return tr("Tienes {n} asentamientos con {total} habitantes en total.", n=len(lugares), total=numero(round(total)))

	acciones = [
		Accion("edificios", tr("Edificios"), tr("Los edificios de este asentamiento, su rendimiento y qué frena a cada uno. Desde ahí se reparan, se apagan y se desmantelan."),
			abrir=lambda i: vista_edificios(s, i or "")),
		_accion_construir(s),
		Accion("sugerencias", tr("Qué conviene construir aquí"), tr("Un consejero propone las obras que cubrirían lo que falta en este asentamiento, con el motivo de cada una. Útil para empezar."),
			abrir=lambda i: vista_sugerencias(s, i or "")),
		Accion("obras", tr("Obras en marcha"), tr("La cola de obras: avance, qué le falta a cada una, cambiar el orden o cancelar."), abrir=lambda i: vista_obras(s, i or "")),
		Accion("trabajo", tr("Trabajo y prioridades"), tr("Cómo se reparte la gente entre edificios, tareas y obras, y con qué prioridad."), abrir=lambda i: vista_trabajo(s, i or "")),
		Accion("mercado", tr("Almacén y mercado"), tr("Existencias, precios y flujos de cada recurso, con la explicación de cada déficit."), abrir=lambda i: vista_mercado(s, i or "")),
		Accion("poblacion", tr("Población"), tr("Quién vive aquí, por qué crece o mengua la población y qué necesita."),
			abrir=lambda i: Documento(tr("Población"), _texto_poblacion(s, i or ""))),
		Accion("redes", tr("Redes"), tr("Estado de la red eléctrica, del agua, de las comunicaciones y del transporte."),
			abrir=lambda i: Documento(tr("Redes"), _texto_redes(s, i or ""))),
		Accion("fundar", tr("Fundar un asentamiento desde aquí"), tr("Envía colonos y provisiones de este asentamiento a una región libre vecina."),
			disponible=lambda i: _no_fundar(s, i), campos=lambda i: _campos_fundar(s, i), orden=lambda i, v: _orden_fundar(s, i, v)),
		Accion("trasladar", tr("Trasladar población"), tr("Mueve habitantes de este asentamiento a otro tuyo."),
			disponible=lambda i: "" if _otros(s, i) else tr("No tienes otro asentamiento al que llevarlos."),
			campos=lambda i: [
				Campo("destino", tr("Asentamiento de destino"), "opcion", _otros(s, i), ayuda=tr("Adónde va la gente.")),
				Campo("cantidad", tr("Habitantes que se trasladan"), "entero", defecto=20, minimo=1, maximo=max(1, int(_asentamiento(s, i).cohortes.total())) if _asentamiento(s, i) else 1, paso=10,
					ayuda=tr("El asentamiento de origen no puede quedarse vacío.")),
			],
			orden=lambda i, v: {"tipo": "trasladar_poblacion", "origen": i, "destino": v["destino"], "cantidad": int(v["cantidad"])}),
		Accion("renombrar", tr("Cambiar el nombre"), tr("Pone otro nombre al asentamiento."),
			campos=lambda i: [Campo("nombre", tr("Nombre nuevo"), "texto", defecto=_asentamiento(s, i).nombre if _asentamiento(s, i) else "", ayuda=tr("El nombre con el que aparecerá en todas partes."))],
			orden=lambda i, v: {"tipo": "renombrar_asentamiento", "asentamiento": i, "nombre": v["nombre"]}),
		Accion("abandonar", tr("Abandonar el asentamiento"), tr("Evacúa el asentamiento. Si eliges un destino, la gente se muda allí; si no, se dispersa."),
			campos=lambda i: [Campo("destino", tr("Adónde se evacúa la población"), "opcion", _otros(s, i, tr("A ningún sitio: la gente se dispersa")), obligatorio=False,
				ayuda=tr("Si no eliges destino, la población se pierde para tu civilización."))],
			orden=lambda i, v: {"tipo": "abandonar_asentamiento", "asentamiento": i, "destino": v.get("destino") or ""},
			confirmar=lambda i, _v: tr("¿Abandonar {lugar}? Sus edificios se perderán y no se puede deshacer.", lugar=_asentamiento(s, i).nombre if _asentamiento(s, i) else "")),
	]
	return Vista("asentamientos", tr("Asentamientos"), [tr("Nombre"), tr("Tipo"), tr("Población"), tr("Región"), tr("Salud"), tr("Bienestar"), tr("Carencias"), tr("Obras")],
		filas, lambda i: _detalle_asentamiento(s, i), acciones,
		ayuda=tr("Tus lugares habitados. La explicación completa de cada uno cuenta cómo está su gente y qué le falta; las acciones abren sus edificios, sus obras, su trabajo y su almacén."),
		vacia=tr("No tienes ningún asentamiento."), resumen=resumen)


def _estado(s: Sesion) -> str:
	con_carencias = sum(1 for a in _propios(s) if a.carencias)
	return tr("{n} con carencias", n=con_carencias) if con_carencias else tr("{n}", n=len(_propios(s)))


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando para los asentamientos."""
	return [
		Seccion("asentamientos", tr("Asentamientos"), lambda: vista_asentamientos(s),
			tr("Tus lugares habitados: población, edificios, obras, trabajo, almacén y redes. Aquí se construye y se fundan asentamientos nuevos."),
			fases=("social",), estado=lambda: _estado(s)),
	]
