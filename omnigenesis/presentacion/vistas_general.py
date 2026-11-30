"""Pantallas generales: situación, guía, avisos, cronología, eras, objetivos y estadísticas.

Valen en las dos fases del juego. Como todas las pantallas de esta capa, solo describen qué se
enseña y qué se puede hacer; la interfaz decide cómo presentarlo.
"""

from __future__ import annotations

import html
import logging
from typing import Any

from ..nucleo import comun, condiciones, rutas
from ..nucleo import estado as E
from ..nucleo.i18n import es, numero, tr
from ..nucleo.sistemas import eras, estadisticas, victoria
from . import textos
from .modelo import Accion, Campo, Documento, Eleccion, Mensaje, OpcionSimple, Seccion, Vista
from .sesion import Sesion

log = logging.getLogger(__name__)

# Órdenes del núcleo que tienen pantalla en este módulo (lo comprueba una prueba).
ORDENES_CUBIERTAS = ("nombrar_pueblo", "fijar_objetivos", "continuar_como", "decidir", "continuar_con_descendiente")

FASES = ("biologica", "social")
CIFRAS = (("poblacion", es("Población")), ("asentamientos", es("Asentamientos")), ("tesoro", es("Tesoro")), ("tecnologias", es("Tecnologías dominadas")),
	("estabilidad", es("Estabilidad")), ("energia", es("Energía generada")))


# --- Ayudas de formato compartidas con las demás pantallas de esta área ----------------

def notas(lista: Any) -> str:
	"""Une en párrafos las explicaciones ``{"texto", "huecos"}`` o ``(texto, huecos)`` del núcleo."""
	trozos: list[str] = []
	for nota in lista or []:
		if isinstance(nota, dict):
			trozos.append(textos.rellenar(str(nota.get("texto", "")), nota.get("huecos")))
		elif isinstance(nota, (tuple, list)) and nota:
			trozos.append(textos.rellenar(str(nota[0]), nota[1] if len(nota) > 1 and isinstance(nota[1], dict) else None))
		elif nota:
			trozos.append(tr(str(nota)))
	return "\n".join(t for t in trozos if t)


def era_nombre(s: Sesion, era: str) -> str:
	"""Nombre traducido de una era."""
	return textos.nombre(s.contenido, "eras", era)


def prioridad_nombre(prioridad: int) -> str:
	"""Nombre de una prioridad de aviso."""
	return tr(textos.PRIORIDADES.get(prioridad, "Normal"))


def estado_condicion(c: dict[str, Any]) -> str:
	"""Una condición dicha como «cumplido» o «falta: tienes X de Y»."""
	texto = textos.rellenar(c["texto"], c.get("huecos"))
	if c["cumple"]:
		return tr("{condicion}: cumplido.", condicion=texto)
	objetivo = float(c.get("objetivo", 0.0))
	actual = float(c.get("actual", 0.0))
	if objetivo == 1.0 and actual in (0.0, 1.0):
		return tr("{condicion}: falta.", condicion=texto)
	if 0.0 < objetivo <= 1.0:
		return tr("{condicion}: falta. Tienes {actual} de {objetivo}.", condicion=texto, actual=textos.fraccion(actual), objetivo=textos.fraccion(objetivo))
	return tr("{condicion}: falta. Tienes {actual} de {objetivo}.", condicion=texto, actual=textos.cantidad(actual), objetivo=textos.cantidad(objetivo))


def _foto(s: Sesion) -> dict[str, Any]:
	"""Última fotografía de estadísticas, o vacía."""
	return s.partida.estadisticas[-1] if s.partida and s.partida.estadisticas else {}


def _conocidas(s: Sesion) -> list[E.Faccion]:
	"""La facción del jugador y las que conoce por contacto, en orden estable."""
	jugador = s.jugador
	if jugador is None:
		return []
	lista = [jugador]
	for otra in comun.facciones_vivas(s.mundo):
		if otra.id != jugador.id and jugador.relaciones.get(otra.id) and jugador.relaciones[otra.id].contacto:
			lista.append(otra)
	return lista


# --- Resumen y guía ----------------------------------------------------------------------

def resumen(s: Sesion) -> Documento:
	"""Situación general en pocas frases: dónde estás, cómo vas y qué pide atención."""
	p = s.partida
	lineas = [tr("Turno {turno}, {anio}. Era: {era}.", turno=p.turno, anio=textos.anio(p.anio), era=era_nombre(s, p.era_mundo))]
	if p.fase == "biologica":
		bio = p.biosfera_natal()
		linaje = bio.linajes.get(p.linaje_jugador) if bio else None
		lineas.append(tr("Mundo natal: {mundo}.", mundo=s.nombre_mundo_natal()))
		if bio is not None and linaje is None:
			if "cuna" in p.banderas:
				lineas.append(tr("La química prebiótica avanza: {n} completada. Todavía no hay vida.", n=textos.fraccion(min(1.0, bio.etapa_prebiotica))))
			else:
				lineas.append(tr("Todavía no has elegido la cuna de la vida: el hábitat y la fuente de energía donde empezará la química."))
		elif linaje is not None:
			ocupados = sum(1 for v in linaje.poblacion.values() if v > 0)
			lineas.append(tr("Tu linaje, {nombre}: población {poblacion} en {habitats} hábitats, {rasgos} rasgos y {variacion} de variación genética disponible.",
				nombre=linaje.nombre, poblacion=textos.cantidad(sum(linaje.poblacion.values())), habitats=ocupados, rasgos=len(linaje.rasgos), variacion=textos.cantidad(linaje.variacion)))
			vivos = sum(1 for otro in bio.linajes.values() if otro.extinto_turno < 0)
			lineas.append(tr("En el mundo viven {n} linajes. Extinciones hasta ahora: {extintos}.", n=vivos, extintos=bio.extinciones))
		if bio is not None:
			for amenaza, turnos in sorted(bio.amenazas.items()):
				lineas.append(tr("Amenaza natural en camino: {amenaza}, dentro de unos {turnos} turnos.", amenaza=textos.clave_legible(amenaza), turnos=turnos))
	else:
		jugador = s.jugador
		if jugador is None:
			lineas.append(tr("No diriges ningún pueblo en este momento."))
		else:
			lugares = p.asentamientos_de(jugador.id)
			lineas.append(tr("{pueblo}: {poblacion} habitantes en {n} asentamientos. Tesoro {tesoro}. Estabilidad {estabilidad}, legitimidad {legitimidad}.",
				pueblo=jugador.nombre, poblacion=textos.cantidad(comun.poblacion_de(s.mundo, jugador.id)), n=len(lugares), tesoro=textos.cantidad(jugador.tesoro),
				estabilidad=textos.fraccion(jugador.estabilidad), legitimidad=textos.fraccion(jugador.legitimidad)))
			if jugador.gobierno:
				lineas.append(tr("Gobierno: {gobierno}.", gobierno=textos.nombre(s.contenido, "gobiernos", jugador.gobierno)))
			if jugador.investigando:
				lineas.append(tr("Investigando: {tecs}.", tecs=", ".join(textos.nombre(s.contenido, "tecnologias", t) for t in jugador.investigando[:4])))
			else:
				lineas.append(tr("No estás investigando nada."))
			con_carencias = [a for a in lugares if a.carencias]
			if con_carencias:
				lineas.append(tr("Asentamientos con carencias: {lugares}.", lugares=", ".join(a.nombre for a in con_carencias[:6])))
			guerras = [o for o, r in sorted(jugador.relaciones.items()) if r.en_guerra and o in p.facciones]
			if guerras:
				lineas.append(tr("En guerra con: {pueblos}.", pueblos=", ".join(p.facciones[o].nombre for o in guerras)))
			activas = [c for c in p.crisis.values() if c.faccion == jugador.id and not c.resuelta]
			if activas:
				lineas.append(tr("Crisis en curso o anunciadas: {crisis}.", crisis=", ".join(textos.nombre(s.contenido, "crisis", c.tipo) for c in activas[:5])))
	if p.decisiones_pendientes:
		lineas.append(tr("Hay {n} decisiones esperando tu respuesta. Están en los avisos.", n=len(p.decisiones_pendientes)))
	sin_leer = s.sin_leer()
	if sin_leer:
		lineas.append(tr("Tienes {n} avisos sin leer.", n=sin_leer))
	logradas = p.banderas.get("victorias_logradas", {})
	if logradas:
		lineas.append(tr("Objetivos alcanzados: {lista}.", lista=", ".join(textos.nombre(s.contenido, "victorias", v) for v in sorted(logradas))))
	return Documento(tr("Situación"), "\n".join(lineas))


def _ruta_mas_cercana(informe: dict[str, Any]) -> dict[str, Any] | None:
	"""De las rutas hacia la siguiente era, la que más condiciones tiene cumplidas."""
	mejor = None
	mejor_parte = -1.0
	for ruta in informe.get("rutas", []):
		total = len(ruta["condiciones"]) or 1
		parte = sum(1 for c in ruta["condiciones"] if c["cumple"]) / total
		if parte > mejor_parte:
			mejor, mejor_parte = ruta, parte
	return mejor


def guia(s: Sesion) -> Documento:
	"""Consejos de qué hacer ahora: los pasos siguientes más útiles según el estado de la partida."""
	p = s.partida
	pasos: list[str] = []
	if p.decisiones_pendientes:
		pasos.append(tr("Responde a las decisiones pendientes: abre los avisos y usa «Decidir» en los que la piden. Mientras haya una decisión sin responder, el avance de varios turnos se detiene."))
	if p.fase == "biologica":
		bio = p.biosfera_natal()
		linaje = bio.linajes.get(p.linaje_jugador) if bio else None
		if linaje is None and "cuna" not in p.banderas:
			pasos.append(tr("Elige la cuna de la vida en la pantalla de tu linaje: un hábitat con mucha energía química o mucha luz hace que la química prebiótica vaya más deprisa."))
		elif linaje is None:
			pasos.append(tr("Pasa turnos hasta que aparezcan los primeros replicadores. No hay nada más que decidir por ahora."))
		else:
			pasos.append(tr("Gasta la variación genética de tu linaje en rasgos. Cada rasgo cuesta energía: mira su coste y lo que da antes de adoptarlo."))
			if sum(1 for v in linaje.poblacion.values() if v > 0) < 2:
				pasos.append(tr("Migra parte de la población a un hábitat vecino: un linaje que vive en un solo sitio puede desaparecer con una sola catástrofe."))
			if bio is not None and bio.amenazas:
				pasos.append(tr("Se acerca una catástrofe natural. Prepárate repartiendo la población y adoptando rasgos de resistencia."))
	else:
		jugador = s.jugador
		if jugador is not None:
			if not jugador.investigando:
				pasos.append(tr("Elige algo que investigar en la pantalla de investigación: sin investigación no hay tecnologías nuevas ni cambio de era."))
			lugares = p.asentamientos_de(jugador.id)
			con_carencias = [a for a in lugares if a.carencias]
			if con_carencias:
				pasos.append(tr("Resuelve las carencias de {lugar}: abre su ficha y mira qué falta y por qué.", lugar=con_carencias[0].nombre))
			if any(not a.obras for a in lugares):
				pasos.append(tr("Hay asentamientos sin obras en marcha. Encarga edificios que cubran lo que más falta."))
			if not jugador.gobierno:
				pasos.append(tr("Tu pueblo no tiene gobierno. Adopta uno en la pantalla de política."))
	informe = eras.progreso(s.mundo, s.jugador)
	ruta = _ruta_mas_cercana(informe)
	if informe.get("siguiente") and ruta is not None:
		pendientes = [c for c in ruta["condiciones"] if not c["cumple"]]
		if pendientes:
			nombre_ruta = tr(ruta["ruta"]) if ruta["ruta"] else tr("el camino conocido")
			pasos.append(tr("Para llegar a la era {era} por {ruta} te falta:", era=era_nombre(s, informe["siguiente"]), ruta=nombre_ruta))
			pasos.extend(estado_condicion(c) for c in pendientes[:4])
		else:
			pasos.append(tr("Cumples todo lo necesario para la era {era}: mantenlo unos turnos y llegará.", era=era_nombre(s, informe["siguiente"])))
	if not pasos:
		pasos.append(tr("Todo marcha. Pasa el turno o explora las pantallas para planear lo siguiente."))
	pasos.append(tr("F1 explica cualquier opción en la que estés. La pantalla «Situación» resume cómo vas."))
	return Documento(tr("Qué hacer ahora"), "\n".join(pasos))


# --- Avisos ------------------------------------------------------------------------------

def _opciones_decision(s: Sesion, decision: str) -> list[tuple[str, str]]:
	"""Opciones de una decisión pendiente, con su texto para leer."""
	p = s.partida
	datos = p.decisiones_pendientes.get(decision, {})
	tipo = datos.get("tipo")
	if tipo == "derrota":
		return [(f, p.facciones[f].nombre) for f in datos.get("opciones", []) if f in p.facciones]
	if tipo == "extincion":
		bio = p.biosfera_natal()
		return [(lin, bio.linajes[lin].nombre) for lin in datos.get("opciones", []) if bio and lin in bio.linajes]
	jugador = s.jugador
	if jugador is not None:
		from ..nucleo.sistemas import eventos
		for ficha in eventos.decisiones(s.mundo, jugador):
			if ficha["id"] == decision:
				return [(o["id"], textos.rellenar(o["texto"], ficha.get("huecos"))) for o in ficha["opciones"]]
	return [(str(o), str(o)) for o in datos.get("opciones", [])]


def _detalle_opcion_decision(s: Sesion, decision: str, opcion: Any) -> str:
	"""Explicación de una opción de un evento o de una crisis."""
	jugador = s.jugador
	if jugador is None:
		return ""
	from ..nucleo.sistemas import eventos
	for ficha in eventos.decisiones(s.mundo, jugador):
		if ficha["id"] == decision:
			for o in ficha["opciones"]:
				if o["id"] == opcion and o.get("descripcion"):
					return textos.rellenar(o["descripcion"], ficha.get("huecos"))
	return ""


def _orden_decision(s: Sesion, decision: str, opcion: Any) -> dict[str, Any]:
	"""Orden que resuelve una decisión, según su clase."""
	tipo = s.partida.decisiones_pendientes.get(decision, {}).get("tipo")
	if tipo == "derrota":
		return {"tipo": "continuar_como", "faccion_nueva": opcion}
	if tipo == "extincion":
		return {"tipo": "continuar_con_descendiente", "linaje": opcion}
	return {"tipo": "decidir", "decision": decision, "opcion": opcion}


def _aviso_por_id(s: Sesion, identificador: str | None) -> E.Aviso | None:
	for aviso in s.partida.avisos:
		if str(aviso.id) == str(identificador):
			return aviso
	return None


def _lugar_texto(s: Sesion, lugar: str) -> str:
	"""Descripción corta de un lugar nombrado por un aviso o un hecho."""
	p = s.partida
	if not lugar:
		return ""
	asentamiento = p.asentamientos.get(lugar)
	if asentamiento is not None:
		return tr("{lugar}, {tipo} con {poblacion} habitantes.", lugar=asentamiento.nombre, tipo=textos.clave_legible(asentamiento.tipo), poblacion=textos.cantidad(asentamiento.cohortes.total()))
	for biosfera in p.biosferas.values():
		if lugar in biosfera.habitats:
			return tr("Región {lugar}.", lugar=biosfera.habitats[lugar].nombre)
	return ""


def vista_avisos(s: Sesion, titulo: str = "", prioridad_min: int = E.DETALLE, categoria: str = "", solo_sin_leer: bool = False) -> Vista:
	"""Bandeja de avisos, del más reciente al más antiguo, con filtros opcionales."""

	def elegidos() -> list[E.Aviso]:
		lista = [a for a in s.partida.avisos if a.prioridad >= prioridad_min and (not categoria or a.categoria == categoria) and (not solo_sin_leer or not a.leido)]
		return sorted(lista, key=lambda a: -a.id)

	def filas() -> list[tuple[str, list[str]]]:
		return [(str(a.id), [textos.aviso(a), prioridad_nombre(a.prioridad), textos.clave_legible(a.categoria) if a.categoria else "", str(a.turno),
			tr("pide decisión") if a.decision and a.decision in s.partida.decisiones_pendientes else (tr("leído") if a.leido else tr("sin leer"))]) for a in elegidos()]

	def detalle(identificador: str) -> str:
		aviso = _aviso_por_id(s, identificador)
		if aviso is None:
			return ""
		lineas = [textos.aviso(aviso), tr("Prioridad {prioridad}. Turno {turno}, {anio}.", prioridad=prioridad_nombre(aviso.prioridad).lower(), turno=aviso.turno, anio=textos.anio(aviso.anio))]
		lugar = _lugar_texto(s, aviso.lugar)
		if lugar:
			lineas.append(tr("Lugar: {lugar}", lugar=lugar))
		if aviso.decision and aviso.decision in s.partida.decisiones_pendientes:
			lineas.append(tr("Este aviso pide una decisión. Opciones:"))
			lineas.extend(texto for _valor, texto in _opciones_decision(s, aviso.decision))
		return "\n".join(lineas)

	def marcar(identificador: str | None) -> Mensaje:
		aviso = _aviso_por_id(s, identificador)
		if aviso is not None:
			aviso.leido = True
		return Mensaje(tr("Marcado como leído."))

	def marcar_todos(_identificador: str | None) -> Mensaje:
		cuenta = 0
		for aviso in elegidos():
			if not aviso.leido:
				aviso.leido = True
				cuenta += 1
		return Mensaje(tr("{n} avisos marcados como leídos.", n=cuenta))

	def puede_decidir(identificador: str | None) -> str:
		aviso = _aviso_por_id(s, identificador)
		if aviso is None or not aviso.decision or aviso.decision not in s.partida.decisiones_pendientes:
			return tr("Este aviso no tiene ninguna decisión pendiente.")
		return ""

	def campos_decidir(identificador: str | None) -> list[Campo]:
		aviso = _aviso_por_id(s, identificador)
		decision = aviso.decision if aviso else ""
		return [Campo("opcion", tr("Qué decides"), "opcion", _opciones_decision(s, decision), ayuda=tr("Elige una de las respuestas posibles. F1 sobre cada una explica sus consecuencias cuando se conocen."),
			detalle=lambda valor, _valores: _detalle_opcion_decision(s, decision, valor))]

	def orden_decidir(identificador: str | None, valores: dict[str, Any]) -> dict[str, Any]:
		aviso = _aviso_por_id(s, identificador)
		if aviso is not None:
			aviso.leido = True
		return _orden_decision(s, aviso.decision if aviso else "", valores.get("opcion"))

	def ver_lugar(identificador: str | None) -> Documento | Mensaje:
		aviso = _aviso_por_id(s, identificador)
		texto = _lugar_texto(s, aviso.lugar) if aviso else ""
		if not texto:
			return Mensaje(tr("Este aviso no señala ningún lugar."))
		return Documento(tr("Lugar del aviso"), texto + "\n" + tr("Lo encontrarás en la pantalla de asentamientos o en el explorador del universo."))

	def filtrar(_identificador: str | None) -> Eleccion:
		categorias = sorted({a.categoria for a in s.partida.avisos if a.categoria})
		opciones = [
			OpcionSimple(tr("Solo sin leer"), lambda: vista_avisos(s, tr("Avisos sin leer"), solo_sin_leer=True), tr("Los avisos que todavía no has marcado como leídos.")),
			OpcionSimple(tr("Solo críticos"), lambda: vista_avisos(s, tr("Avisos críticos"), E.CRITICO), tr("Lo más grave: crisis, guerras, cambios de era.")),
			OpcionSimple(tr("Importantes y críticos"), lambda: vista_avisos(s, tr("Avisos importantes"), E.IMPORTANTE), tr("Deja fuera los avisos normales y de detalle.")),
		]
		for una in categorias:
			nombre = textos.clave_legible(una)
			opciones.append(OpcionSimple(tr("Categoría: {categoria}", categoria=nombre), lambda c=una, n=nombre: vista_avisos(s, tr("Avisos de {categoria}", categoria=n), categoria=c),
				tr("Solo los avisos de esta categoría.")))
		return Eleccion(tr("Filtrar avisos"), opciones, ayuda=tr("Elige qué avisos quieres ver. Dentro de cada lista, F3 busca por texto."))

	return Vista("avisos", titulo or tr("Avisos"), [tr("Aviso"), tr("Prioridad"), tr("Categoría"), tr("Turno"), tr("Estado")], filas, detalle, [
		Accion("marcar_leido", tr("Marcar como leído"), tr("Marca este aviso como leído para que deje de contar como pendiente."), abrir=marcar),
		Accion("decidir", tr("Decidir"), tr("Responde a la decisión que pide este aviso."), disponible=puede_decidir, campos=campos_decidir, orden=orden_decidir, titulo=tr("Decisión")),
		Accion("ver_lugar", tr("Ver el lugar"), tr("Dice a qué asentamiento o región se refiere el aviso."), abrir=ver_lugar),
		Accion("marcar_todos", tr("Marcar todos como leídos"), tr("Marca como leídos todos los avisos de esta lista."), necesita_fila=False, abrir=marcar_todos),
		Accion("filtrar", tr("Filtrar por prioridad o categoría"), tr("Abre una lista más corta: sin leer, críticos, importantes o de una categoría."), necesita_fila=False, abrir=filtrar),
	], ayuda=tr("Todo lo que ha pasado y te afecta, lo más reciente primero. Los avisos repetidos del mismo turno se agrupan. Los que piden una decisión se responden con «Decidir»."),
		vacia=tr("No hay avisos en esta lista."), resumen=lambda: tr("{n} avisos sin leer.", n=s.sin_leer()))


# --- Cronología ------------------------------------------------------------------------------

def _texto_cronica(s: Sesion, hechos: list[E.Hecho]) -> str:
	"""Crónica en HTML sencillo y accesible: un encabezado por era y una lista de hechos."""
	p = s.partida
	titulo = tr("Crónica de {nombre}", nombre=p.nombre)
	partes = ["<!DOCTYPE html>", f'<html lang="{html.escape(_idioma())}">', "<head>", '<meta charset="utf-8">', f"<title>{html.escape(titulo)}</title>", "</head>", "<body>",
		f"<h1>{html.escape(titulo)}</h1>", f"<p>{html.escape(tr('Semilla {semilla}. Turno {turno}, {anio}.', semilla=p.semilla, turno=p.turno, anio=textos.anio(p.anio)))}</p>"]
	era_actual = None
	abierta = False
	for hecho in hechos:
		if hecho.era != era_actual:
			if abierta:
				partes.append("</ul>")
			era_actual = hecho.era
			partes.append(f"<h2>{html.escape(era_nombre(s, hecho.era) if hecho.era else tr('Sin era'))}</h2>")
			partes.append("<ul>")
			abierta = True
		partes.append(f"<li>{html.escape(textos.hecho(hecho))}</li>")
	if abierta:
		partes.append("</ul>")
	partes.extend(["</body>", "</html>"])
	return "\n".join(partes)


def _idioma() -> str:
	from ..nucleo import i18n
	return i18n.codigo()


def exportar_cronica(s: Sesion) -> Documento:
	"""Escribe la crónica completa en la carpeta de exportaciones y dice dónde ha quedado."""
	from ..nucleo import persistencia
	p = s.partida
	carpeta = rutas.asegurar(rutas.exportaciones())
	archivo = carpeta / f"cronica_{persistencia.nombre_ranura(p.nombre)}_turno_{p.turno}.html"
	archivo.write_text(_texto_cronica(s, list(p.historia)), encoding="utf-8")
	log.info("Crónica exportada: %s hechos", len(p.historia))
	return Documento(tr("Crónica exportada"), tr("La crónica completa, con {n} hechos ordenados por eras, se ha guardado en el archivo {archivo}, dentro de la carpeta de exportaciones del juego.", n=len(p.historia), archivo=archivo.name)
		+ "\n" + tr("Es una página con encabezados: ábrela con tu navegador y salta de era en era con la tecla de encabezados de tu lector.") + "\n" + str(archivo))


def vista_cronologia(s: Sesion, titulo: str = "", era: str = "", tipo: str = "", prioridad_min: int = E.DETALLE, maximo: int = 600) -> Vista:
	"""Cronología persistente: del hecho más reciente al más antiguo, con filtros por era y por tipo."""

	def elegidos() -> list[tuple[int, E.Hecho]]:
		lista = [(i, h) for i, h in enumerate(s.partida.historia) if (not era or h.era == era) and (not tipo or h.tipo == tipo) and h.prioridad >= prioridad_min]
		return list(reversed(lista))[:maximo]

	def filas() -> list[tuple[str, list[str]]]:
		return [(str(i), [textos.rellenar(h.texto, h.huecos), str(h.turno), textos.anio(h.anio), era_nombre(s, h.era) if h.era else "", textos.clave_legible(h.tipo)]) for i, h in elegidos()]

	def detalle(identificador: str) -> str:
		indice = int(identificador)
		if not 0 <= indice < len(s.partida.historia):
			return ""
		hecho = s.partida.historia[indice]
		lineas = [textos.hecho(hecho), tr("Era: {era}. Clase de hecho: {tipo}.", era=era_nombre(s, hecho.era) if hecho.era else tr("sin era"), tipo=textos.clave_legible(hecho.tipo))]
		faccion = s.partida.facciones.get(hecho.faccion)
		if faccion is not None:
			lineas.append(tr("Protagonista: {pueblo}.", pueblo=faccion.nombre))
		lugar = _lugar_texto(s, hecho.lugar)
		if lugar:
			lineas.append(tr("Lugar: {lugar}", lugar=lugar))
		return "\n".join(lineas)

	def filtrar(_identificador: str | None) -> Eleccion:
		historia = s.partida.historia
		opciones = [OpcionSimple(tr("Solo hechos importantes"), lambda: vista_cronologia(s, tr("Hechos importantes"), prioridad_min=E.IMPORTANTE), tr("Fundaciones, guerras, tratados, cambios de era y lo demás que marca la historia."))]
		for una in [e["id"] for e in s.contenido.ordenados("eras") if any(h.era == e["id"] for h in historia)]:
			opciones.append(OpcionSimple(tr("Era: {era}", era=era_nombre(s, una)), lambda e=una: vista_cronologia(s, tr("Cronología de la era {era}", era=era_nombre(s, e)), era=e), tr("Solo lo ocurrido en esta era.")))
		for uno in sorted({h.tipo for h in historia if h.tipo}):
			nombre = textos.clave_legible(uno)
			opciones.append(OpcionSimple(tr("Clase: {tipo}", tipo=nombre), lambda t=uno, n=nombre: vista_cronologia(s, tr("Cronología: {tipo}", tipo=n), tipo=t), tr("Solo los hechos de esta clase.")))
		return Eleccion(tr("Filtrar la cronología"), opciones, ayuda=tr("Elige una era o una clase de hechos. Dentro de cada lista, F3 busca por texto."))

	return Vista("cronologia", titulo or tr("Cronología"), [tr("Hecho"), tr("Turno"), tr("Año"), tr("Era"), tr("Clase")], filas, detalle, [
		Accion("filtrar", tr("Filtrar por era o por clase"), tr("Abre una cronología más corta: una era, una clase de hechos o solo lo importante."), necesita_fila=False, abrir=filtrar),
		Accion("exportar", tr("Exportar la crónica completa"), tr("Guarda toda la historia de la partida en una página con encabezados por era, en la carpeta de exportaciones."), necesita_fila=False,
			abrir=lambda _i: exportar_cronica(s)),
	], ayuda=tr("La historia de la partida: fundaciones, descubrimientos, tratados, guerras, migraciones y transformaciones. Lo más reciente va primero. F3 busca por texto."),
		vacia=tr("Todavía no ha pasado nada digno de la crónica."), resumen=lambda: tr("{n} hechos registrados.", n=len(s.partida.historia)))


# --- Eras, objetivos y estadísticas ----------------------------------------------------------

def progreso_era(s: Sesion) -> Documento:
	"""Qué falta para la siguiente era, ruta a ruta y condición a condición."""
	informe = eras.progreso(s.mundo, s.jugador)
	lineas = [tr("Estás en la era {era}.", era=era_nombre(s, informe["era"]))]
	actual = s.contenido.de("eras").get(informe["era"], {})
	if actual.get("descripcion"):
		lineas.append(tr(actual["descripcion"]))
	if not informe.get("siguiente"):
		lineas.append(tr("Es la última era: a partir de aquí los objetivos los pones tú."))
		return Documento(tr("Progreso de era"), "\n".join(lineas))
	lineas.append(tr("La siguiente es la era {era}. No llega por una fecha: llega cuando se cumplen todas las condiciones de una de sus rutas.", era=era_nombre(s, informe["siguiente"])))
	for ruta in informe["rutas"]:
		hechas = sum(1 for c in ruta["condiciones"] if c["cumple"])
		nombre = tr(ruta["ruta"]) if ruta["ruta"] else tr("Ruta única")
		lineas.append(tr("Ruta «{ruta}»: {hechas} de {total} condiciones cumplidas.", ruta=nombre, hechas=hechas, total=len(ruta["condiciones"])))
		lineas.extend(estado_condicion(c) for c in ruta["condiciones"])
	jugador = s.jugador
	if jugador is not None and actual.get("retroceso"):
		turnos = int(jugador.banderas.get("retroceso_turnos", 0))
		if turnos > 0:
			lineas.append(tr("Atención: tu civilización lleva {n} turnos sin poder sostener esta era. Si sigue así, retrocederá a la anterior.", n=turnos))
		else:
			lineas.append(tr("Una era también se puede perder: si tu civilización deja de sostenerla durante varios turnos, retrocede. Lo construido y lo aprendido no desaparecen."))
	return Documento(tr("Progreso de era"), "\n".join(lineas))


def vista_objetivos(s: Sesion) -> Vista:
	"""Victorias posibles: cuáles persigues, cuáles has logrado y qué pide cada una."""

	def condiciones_de(identificador: str) -> list[dict[str, Any]]:
		datos = s.contenido.de("victorias").get(identificador, {})
		_cumple, detalle = condiciones.evaluar(s.mundo, s.jugador, [c for c in datos.get("condiciones", []) if c.get("tipo") != "azar"])
		return [{"texto": e.texto, "huecos": e.huecos or {}, "cumple": e.cumple, "actual": e.actual, "objetivo": e.objetivo} for _ruta, lista in detalle for e in lista]

	def filas() -> list[tuple[str, list[str]]]:
		p = s.partida
		logradas = p.banderas.get("victorias_logradas", {})
		lista = []
		for victoria_datos in victoria.ofrecidas(s.contenido, p.escenario, p.config.victorias):
			identificador = victoria_datos["id"]
			estado = tr("lograda en el turno {turno}", turno=logradas[identificador]) if identificador in logradas else (tr("en curso") if identificador in p.config.victorias else tr("no la persigues"))
			hechas = condiciones_de(identificador) if p.fase == "social" else []
			avance = tr("{hechas} de {total}", hechas=sum(1 for c in hechas if c["cumple"]), total=len(hechas)) if hechas else ""
			lista.append((identificador, [tr(victoria_datos["nombre"]), estado, avance]))
		return lista

	def detalle(identificador: str) -> str:
		lineas = [textos.nombre(s.contenido, "victorias", identificador), textos.descripcion(s.contenido, "victorias", identificador)]
		if s.partida.fase == "social":
			lineas.extend(estado_condicion(c) for c in condiciones_de(identificador))
		else:
			lineas.append(tr("Sus condiciones se empezarán a medir cuando tu linaje funde su primera sociedad."))
		lineas.append(tr("Ninguna victoria termina la partida: al lograrla queda anotada en la crónica y puedes seguir jugando."))
		return "\n".join(t for t in lineas if t)

	def alternar(identificador: str | None, _valores: dict[str, Any]) -> dict[str, Any]:
		actuales = list(s.partida.config.victorias)
		if identificador in actuales:
			actuales.remove(identificador)
		elif identificador:
			actuales.append(identificador)
		return {"tipo": "fijar_objetivos", "victorias": actuales}

	def campos_fijar(_identificador: str | None) -> list[Campo]:
		opciones = [(v["id"], tr(v["nombre"])) for v in victoria.ofrecidas(s.contenido, s.partida.escenario, s.partida.config.victorias)]
		return [Campo("victorias", tr("Objetivos que persigues"), "multiple", opciones, list(s.partida.config.victorias), obligatorio=False,
			ayuda=tr("Marca las victorias que quieres perseguir. Si no marcas ninguna, la partida es abierta, sin objetivo."),
			detalle=lambda valor, _valores: textos.descripcion(s.contenido, "victorias", str(valor)))]

	return Vista("objetivos", tr("Objetivos y victorias"), [tr("Objetivo"), tr("Estado"), tr("Condiciones cumplidas")], filas, detalle, [
		Accion("alternar_objetivo", tr("Perseguir o dejar este objetivo"), tr("Añade este objetivo a los que persigues, o lo quita si ya estaba."), orden=alternar),
		Accion("fijar_objetivos", tr("Elegir todos los objetivos"), tr("Marca de una vez qué victorias persigues. Sin ninguna, la partida es abierta."), necesita_fila=False, campos=campos_fijar,
			orden=lambda _i, valores: {"tipo": "fijar_objetivos", "victorias": list(valores.get("victorias") or [])}, titulo=tr("Objetivos de la partida")),
	], ayuda=tr("Las victorias son metas opcionales: científica, cultural, diplomática, económica, ecológica, militar o de supervivencia. Ninguna es obligatoria y ninguna acaba la partida."),
		vacia=tr("No hay objetivos definidos."))


def _frase_cambio(actual: float, anterior: float, turnos: int) -> str:
	"""«Se ha multiplicado por 2,1 en 40 turnos» y sus variantes."""
	if abs(anterior) < 1e-9:
		if abs(actual) < 1e-9:
			return tr("sin cambios en {turnos} turnos", turnos=turnos)
		return tr("ha pasado de cero a {actual} en {turnos} turnos", actual=textos.cantidad(actual), turnos=turnos)
	razon = actual / anterior
	if abs(razon - 1.0) < 0.02:
		return tr("apenas ha cambiado en {turnos} turnos", turnos=turnos)
	if razon >= 1.5:
		return tr("se ha multiplicado por {factor} en {turnos} turnos", factor=numero(round(razon, 1), 1), turnos=turnos)
	if razon > 1.0:
		return tr("ha crecido un {n} por ciento en {turnos} turnos", n=round((razon - 1.0) * 100), turnos=turnos)
	if razon <= 0.0:
		return tr("ha caído a {actual} en {turnos} turnos", actual=textos.cantidad(actual), turnos=turnos)
	return tr("ha bajado un {n} por ciento en {turnos} turnos", n=round((1.0 - razon) * 100), turnos=turnos)


def _valor_cifra(clave: str, valor: float) -> str:
	return textos.fraccion(valor) if clave == "estabilidad" else textos.cantidad(valor)


def vista_estadisticas(s: Sesion) -> Vista:
	"""Cifras comparables turno a turno, en palabras, y frente a los pueblos que conoces."""

	def filas() -> list[tuple[str, list[str]]]:
		p = s.partida
		if p.fase == "biologica":
			puntos = [(f["turno"], float(f.get("poblacion_linaje", 0.0))) for f in p.estadisticas if "poblacion_linaje" in f]
			linajes = [(f["turno"], float(f.get("linajes", 0))) for f in p.estadisticas if "linajes" in f]
			lista = []
			for clave, nombre, serie in (("poblacion_linaje", tr("Población de tu linaje"), puntos), ("linajes", tr("Linajes vivos"), linajes)):
				if serie:
					anterior = next((v for t, v in serie if t >= p.turno - 20), serie[0][1])
					lista.append((clave, [nombre, textos.cantidad(serie[-1][1]), textos.cantidad(anterior), _frase_cambio(serie[-1][1], anterior, min(20, p.turno))]))
			return lista
		jugador = s.jugador
		if jugador is None:
			return []
		lista = []
		for clave, nombre in CIFRAS:
			actual, hace10 = estadisticas.comparar(s.mundo, jugador.id, clave, 10)
			_actual, hace50 = estadisticas.comparar(s.mundo, jugador.id, clave, 50)
			lista.append((clave, [tr(nombre), _valor_cifra(clave, actual), _valor_cifra(clave, hace10), _valor_cifra(clave, hace50), _frase_cambio(actual, hace50, min(50, p.turno))]))
		return lista

	def detalle(identificador: str) -> str:
		p = s.partida
		jugador = s.jugador
		if p.fase == "biologica" or jugador is None:
			return tr("Evolución de esta cifra a lo largo de la partida. En la fase biológica se guarda la población de tu linaje y el número de linajes vivos.")
		nombre = tr(dict(CIFRAS).get(identificador, identificador))
		lineas = []
		for atras in (10, 50, 200):
			if p.turno >= atras:
				actual, anterior = estadisticas.comparar(s.mundo, jugador.id, identificador, atras)
				lineas.append(tr("{cifra}: {frase}. Ahora {actual}; entonces {anterior}.", cifra=nombre, frase=_frase_cambio(actual, anterior, atras), actual=_valor_cifra(identificador, actual), anterior=_valor_cifra(identificador, anterior)))
		foto = _foto(s).get("facciones", {})
		propio = float(foto.get(jugador.id, {}).get(identificador, 0.0))
		otras = [f for f in _conocidas(s) if f.id != jugador.id and f.id in foto]
		if otras:
			lineas.append(tr("Frente a los pueblos que conoces:"))
			for otra in otras:
				valor = float(foto[otra.id].get(identificador, 0.0))
				if abs(valor - propio) <= 0.05 * max(abs(valor), abs(propio), 1e-9):
					comparacion = tr("está a tu nivel")
				else:
					comparacion = tr("te supera") if valor > propio else tr("va por detrás de ti")
				lineas.append(tr("{pueblo}: {valor}; {comparacion}.", pueblo=otra.nombre, valor=_valor_cifra(identificador, valor), comparacion=comparacion))
		elif not lineas:
			lineas.append(tr("Todavía no hay turnos suficientes para comparar."))
		return "\n".join(lineas)

	columnas = [tr("Cifra"), tr("Ahora"), tr("Hace 10 turnos"), tr("Hace 50 turnos"), tr("Tendencia")]
	if s.partida.fase == "biologica":
		columnas = [tr("Cifra"), tr("Ahora"), tr("Hace 20 turnos"), tr("Tendencia")]
	return Vista("estadisticas", tr("Estadísticas"), columnas, filas, detalle,
		ayuda=tr("Cómo han cambiado tus cifras principales con el tiempo, dicho en palabras, y cómo quedan frente a los pueblos que conoces. Tabulador da la explicación completa de cada cifra."),
		vacia=tr("Todavía no hay estadísticas: pasa al menos un turno."))


def vista_pueblos(s: Sesion) -> Vista:
	"""Tu civilización y las que conoces, con sus cifras a la vista para compararlas."""

	def filas() -> list[tuple[str, list[str]]]:
		foto = _foto(s).get("facciones", {})
		lista = []
		for faccion in _conocidas(s):
			datos = foto.get(faccion.id, {})
			quien = tr("{pueblo} (tu civilización)", pueblo=faccion.nombre) if faccion.es_jugador else faccion.nombre
			lista.append((faccion.id, [quien, era_nombre(s, faccion.era), textos.cantidad(float(datos.get("poblacion", comun.poblacion_de(s.mundo, faccion.id)))),
				str(datos.get("asentamientos", len(s.partida.asentamientos_de(faccion.id)))), str(datos.get("tecnologias", 0))]))
		return lista

	def detalle(identificador: str) -> str:
		faccion = s.partida.facciones.get(identificador)
		if faccion is None:
			return ""
		lineas = [tr("{pueblo}, de gentilicio {gentilicio}. Era: {era}.", pueblo=faccion.nombre, gentilicio=faccion.gentilicio, era=era_nombre(s, faccion.era))]
		if faccion.gobierno:
			lineas.append(tr("Gobierno: {gobierno}.", gobierno=textos.nombre(s.contenido, "gobiernos", faccion.gobierno)))
		if faccion.origen_faccion and faccion.origen_faccion in s.partida.facciones:
			lineas.append(tr("Nació como escisión de {origen}.", origen=s.partida.facciones[faccion.origen_faccion].nombre))
		if faccion.es_jugador:
			puntos = victoria.puntuacion(s.mundo, faccion)
			lineas.append(tr("Tus cifras: población {poblacion}, ciencia {ciencia}, economía {economia}, cultura {cultura}, territorio {territorio}.",
				poblacion=textos.cantidad(puntos["poblacion"]), ciencia=textos.cantidad(puntos["ciencia"]), economia=textos.cantidad(puntos["economia"]),
				cultura=textos.cantidad(puntos["cultura"]), territorio=textos.cantidad(puntos["territorio"])))
		else:
			lineas.append(tr("Lo que sabes de este pueblo es lo que se ve desde fuera: su tamaño y su nivel aproximados."))
		return "\n".join(lineas)

	def puede_nombrar(_identificador: str | None) -> str:
		return "" if s.jugador is not None else tr("Todavía no tienes una civilización a la que poner nombre.")

	return Vista("pueblos", tr("Civilizaciones conocidas"), [tr("Pueblo"), tr("Era"), tr("Población"), tr("Asentamientos"), tr("Tecnologías")], filas, detalle, [
		Accion("nombrar_pueblo", tr("Cambiar el nombre de tu civilización"), tr("Pone a tu civilización el nombre que quieras. Queda anotado en la crónica."), necesita_fila=False, disponible=puede_nombrar,
			campos=lambda _i: [Campo("nombre", tr("Nombre nuevo"), "texto", defecto=s.jugador.nombre if s.jugador else "", ayuda=tr("Hasta 40 letras."))],
			orden=lambda _i, valores: {"tipo": "nombrar_pueblo", "nombre": valores.get("nombre", "")}, titulo=tr("Nombre de tu civilización")),
	], ayuda=tr("Tu civilización y las que has conocido, con su era y su tamaño para compararlas. Las que no has encontrado todavía no aparecen."),
		vacia=tr("Todavía no existe ninguna civilización: tu linaje aún no ha fundado su primera sociedad."))


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando de esta área."""
	return [
		Seccion("situacion", tr("Situación"), lambda: resumen(s), tr("Resumen de cómo vas: turno, era, lo más importante y lo que pide atención."), FASES, atajo="f2"),
		Seccion("guia", tr("Qué hacer ahora"), lambda: guia(s), tr("Consejos según el estado de la partida: los pasos siguientes más útiles."), FASES),
		Seccion("avisos", tr("Avisos"), lambda: vista_avisos(s), tr("Lo que ha pasado y te afecta, con filtros, y las decisiones pendientes."), FASES,
			estado=lambda: tr("{n} sin leer", n=s.sin_leer()) if s.sin_leer() else "", atajo="f3"),
		Seccion("progreso_era", tr("Progreso de era"), lambda: progreso_era(s), tr("Qué falta para la siguiente era, condición a condición, por cada ruta posible."), FASES),
		Seccion("cronologia", tr("Cronología"), lambda: vista_cronologia(s), tr("La historia de la partida, con filtros por era y clase, y la exportación de la crónica."), FASES,
			estado=lambda: tr("{n} hechos", n=len(s.partida.historia))),
		Seccion("objetivos", tr("Objetivos y victorias"), lambda: vista_objetivos(s), tr("Las victorias opcionales: cuáles persigues y qué pide cada una."), FASES),
		Seccion("estadisticas", tr("Estadísticas"), lambda: vista_estadisticas(s), tr("Cómo han cambiado tus cifras con el tiempo, en palabras."), FASES),
		Seccion("pueblos", tr("Civilizaciones conocidas"), lambda: vista_pueblos(s), tr("Tu civilización y las que conoces, para compararlas, y el cambio de nombre de la tuya."), ("social",)),
	]
