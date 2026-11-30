"""Pantallas de gobierno, leyes, grupos de interés, crisis y decisiones.

Todo se explica con sus causas: por qué la estabilidad es la que es, qué grupo apoya o rechaza
una ley, qué falta para adoptar un gobierno, qué condiciones están gestando una crisis y qué
consecuencias tiene cada opción de una decisión.
"""

from __future__ import annotations

from typing import Any

from ..nucleo.i18n import tr
from ..nucleo.sistemas import crisis, eventos, modificadores, politica, victoria
from . import ayudas_b as A
from . import textos
from .modelo import Accion, Campo, Documento, Seccion, Vista
from .sesion import Sesion

ORDENES_CUBIERTAS = ("adoptar_gobierno", "promulgar_ley", "derogar_ley", "blindar_ley", "conceder_autonomia", "reprimir", "negociar_con_grupo",
	"reformar", "convocar_elecciones", "preparar_crisis", "responder_crisis", "decidir", "continuar_como", "fijar_objetivos", "continuar_con_descendiente")

SUCESIONES = {"herencia": "por herencia", "eleccion": "por elección", "consejo": "la decide un consejo", "fuerza": "por la fuerza",
	"consenso": "por consenso", "algoritmo": "la decide un algoritmo"}


def _grupo(s: Sesion, identificador: str) -> str:
	return textos.nombre(s.contenido, "grupos", identificador)


def _apoyos(s: Sesion, mapa: dict[str, float]) -> str:
	"""Quién gana y quién pierde con algo: «Mercaderes más 12, Nobleza menos 8»."""
	if not mapa:
		return tr("a nadie en especial")
	return ", ".join(f"{_grupo(s, g)} {A.puntos(v)}" for g, v in sorted(mapa.items(), key=lambda par: -par[1]))


def describir_operaciones(s: Sesion, operaciones: list[dict[str, Any]]) -> str:
	"""Consecuencias de una opción, dichas en frases a partir de sus operaciones declaradas."""
	frases: list[str] = []
	for op in operaciones or []:
		clase = op.get("op")
		if clase == "recurso":
			nombre = textos.nombre(s.contenido, "recursos", op.get("recurso", "")).lower()
			cantidad = float(op.get("cantidad", 0))
			frases.append(tr("ganas {n} de {recurso}", n=textos.cantidad(cantidad), recurso=nombre) if cantidad >= 0 else tr("pierdes {n} de {recurso}", n=textos.cantidad(-cantidad), recurso=nombre))
		elif clase == "tesoro":
			if "cantidad" in op:
				cantidad = float(op["cantidad"])
				frases.append(tr("el tesoro gana {n}", n=textos.cantidad(cantidad)) if cantidad >= 0 else tr("el tesoro pierde {n}", n=textos.cantidad(-cantidad)))
			else:
				frases.append(tr("el tesoro se multiplica por {n}", n=f"{float(op.get('factor', 1)):g}"))
		elif clase == "poblacion":
			cambio = float(op.get("factor", 1.0)) - 1.0
			frases.append(tr("la población cambia un {n}", n=A.puntos(cambio) + " " + tr("por ciento")))
		elif clase in ("atributo", "asentamiento", "habitat"):
			frases.append(tr("{atributo}: {n}", atributo=textos.clave_legible(str(op.get("atributo", ""))), n=A.puntos(float(op.get("delta", 0)))))
		elif clase == "edificios":
			frases.append(tr("daña edificios un {n}", n=textos.fraccion(float(op.get("dano", 0)))))
		elif clase == "temporal":
			frases.append(tr("{clave} {n} durante {turnos} turnos", clave=textos.clave_legible(str(op.get("clave", ""))), n=A.puntos(float(op.get("valor", 0))), turnos=op.get("turnos", 0)))
		elif clase == "tec_progreso":
			frases.append(tr("avanza la investigación"))
		elif clase == "opinion_grupo":
			frases.append(tr("{grupo}: {n}", grupo=_grupo(s, str(op.get("grupo", ""))), n=A.puntos(float(op.get("delta", 0)))))
		elif clase == "relacion":
			frases.append(tr("cambia la opinión de otras civilizaciones: {n}", n=A.puntos(float(op.get("opinion", 0)))))
		elif clase == "crisis":
			frases.append(tr("puede desatar una crisis: {crisis}", crisis=textos.nombre(s.contenido, "crisis", str(op.get("tipo", "")))))
		elif clase == "ruta":
			frases.append(tr("interrumpe rutas") if op.get("interrumpir") else tr("restablece rutas"))
	return "; ".join(frases) if frases else tr("sin efectos inmediatos conocidos")


# --- Gobierno ---------------------------------------------------------------------------

def _panorama(s: Sesion) -> Documento:
	jugador = s.jugador
	datos = politica.panorama_politico(s.mundo, jugador)
	lineas = [
		tr("Gobierno: {gobierno}. Gobierna {gobernante}.", gobierno=tr(datos.get("nombre_gobierno") or "ninguno"), gobernante=datos.get("gobernante") or tr("nadie todavía")),
		tr("Estabilidad {e}, legitimidad {l}, corrupción {c}.", e=textos.fraccion(datos["estabilidad"]), l=textos.fraccion(datos["legitimidad"]), c=textos.fraccion(datos["corrupcion"])),
		tr("Gobiernas {n} asentamientos; tu administración da para {cap} sin penalización.", n=datos["asentamientos"], cap=textos.cantidad(datos["capacidad_administrativa"])),
	]
	if datos.get("exceso_administrativo", 0) > 0:
		lineas.append(tr("Te pasas un {n} de tu capacidad: sube la corrupción y baja la estabilidad. Concede autonomía, cambia de gobierno o mejora la administración.", n=textos.fraccion(datos["exceso_administrativo"])))
	if datos.get("en_transicion"):
		lineas.append(tr("El país está en transición tras un cambio de gobierno: la estabilidad anda tocada unos turnos."))
	if datos.get("sucesion"):
		lineas.append(tr("La sucesión se resuelve {como}.", como=tr(SUCESIONES.get(datos["sucesion"], datos["sucesion"]))))
	lineas.append(tr("Por qué la estabilidad tiende a donde tiende:"))
	lineas.append(A.sumandos(datos.get("estabilidad_detalle") or politica.explicar_estabilidad(s.mundo, jugador)))
	lineas.append(tr("Grupos de interés, de más a menos apoyo:"))
	for grupo in sorted(datos["grupos"], key=lambda g: -g["apoyo"]):
		lineas.append(tr("{grupo}: apoyo {a}, satisfacción {sat}, radicalización {r}.", grupo=tr(grupo["nombre"]), a=textos.fraccion(grupo["apoyo"]), sat=textos.fraccion(grupo["satisfaccion"]), r=textos.fraccion(grupo["radicalizacion"])))
	leyes = [textos.nombre(s.contenido, "leyes", ley) for ley in jugador.leyes]
	lineas.append(tr("Leyes en vigor: {lista}.", lista=", ".join(leyes) or tr("ninguna")))
	return Documento(tr("Panorama político"), "\n".join(lineas))


def _detalle_gobierno(s: Sesion, identificador: str) -> str:
	for g in politica.gobiernos_disponibles(s.mundo, s.jugador):
		if g["id"] == identificador:
			lineas = [f"{tr(g['nombre'])}. {tr(g['descripcion'])}", tr("Desde la era {era}. Sucesión {como}.", era=A.era(s, g["era_minima"]), como=tr(SUCESIONES.get(g.get("sucesion", ""), "sin regla fija")))]
			lineas.append(tr("Efectos: {efectos}.", efectos=textos.efectos(g.get("efectos", {}))))
			if g.get("tensiones"):
				lineas.append(tr("Lo que lo desgasta: {tensiones}.", tensiones=textos.efectos(g["tensiones"])))
			lineas.append(tr("A quién agrada y a quién no: {apoyos}.", apoyos=_apoyos(s, g.get("afinidad", {}))))
			if g["actual"]:
				lineas.append(tr("Es tu gobierno actual."))
			elif g["puede"]:
				lineas.append(tr("Puedes adoptarlo. Cambiar de gobierno cuesta legitimidad y trae unos turnos de inestabilidad."))
			else:
				lineas.append(tr("Para adoptarlo falta:"))
				lineas.append(A.faltan(g["faltan"]))
			return "\n".join(lineas)
	return tr("No hay datos de ese gobierno.")


def _vista_gobiernos(s: Sesion) -> Vista:
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for g in politica.gobiernos_disponibles(s.mundo, s.jugador):
			estado = tr("actual") if g["actual"] else (tr("se puede adoptar") if g["puede"] else tr("faltan requisitos"))
			resultado.append((g["id"], [tr(g["nombre"]), estado, A.era(s, g["era_minima"]), textos.efectos(g.get("efectos", {}))]))
		return resultado

	def puede(identificador: str | None) -> str:
		for g in politica.gobiernos_disponibles(s.mundo, s.jugador):
			if g["id"] == identificador:
				if g["actual"]:
					return tr("Ya es tu forma de gobierno.")
				return "" if g["puede"] else A.faltan(g["faltan"])
		return tr("Ese gobierno no existe.")

	return Vista("gobiernos", tr("Formas de gobierno"), [tr("Gobierno"), tr("Estado"), tr("Era"), tr("Efectos")], filas, lambda i: _detalle_gobierno(s, i), [
		Accion("adoptar", tr("Adoptar este gobierno"), tr("Cambia la forma de gobierno. Cuesta legitimidad y trae unos turnos de inestabilidad."), disponible=puede,
			orden=lambda i, v: {"tipo": "adoptar_gobierno", "gobierno": i},
			confirmar=lambda i, v: tr("¿Cambiar el gobierno a {gobierno}? Costará legitimidad y habrá unos turnos de transición inestable.", gobierno=textos.nombre(s.contenido, "gobiernos", i or ""))),
		Accion("elecciones", tr("Convocar elecciones"), tr("Adelanta la elección de gobernante, si tu gobierno elige a sus gobernantes. El resultado depende del apoyo y del ánimo de los grupos."),
			necesita_fila=False, orden=lambda i, v: {"tipo": "convocar_elecciones"},
			confirmar=lambda i, v: tr("¿Convocar elecciones ahora? Puede ganar un grupo que no te convenga.")),
		Accion("panorama", tr("Panorama político"), tr("Resumen de estabilidad, legitimidad, corrupción y grupos, con sus causas."), necesita_fila=False, abrir=lambda i: _panorama(s)),
	], ayuda=tr("Ningún gobierno es el mejor en todo: cada uno tiene ventajas, costes y tensiones según el tamaño y el estado de tu civilización."),
		resumen=lambda: tr("Gobierno actual: {g}. Estabilidad {e}, legitimidad {l}.", g=textos.nombre(s.contenido, "gobiernos", s.jugador.gobierno) if s.jugador.gobierno else tr("ninguno"),
			e=textos.fraccion(s.jugador.estabilidad), l=textos.fraccion(s.jugador.legitimidad)))


# --- Leyes ------------------------------------------------------------------------------

def _ley(s: Sesion, identificador: str | None) -> dict[str, Any] | None:
	for ley in politica.leyes_disponibles(s.mundo, s.jugador):
		if ley["id"] == identificador:
			return ley
	return None


def _detalle_ley(s: Sesion, identificador: str) -> str:
	ley = _ley(s, identificador)
	if ley is None:
		return tr("No hay datos de esa ley.")
	lineas = [f"{tr(ley['nombre'])}. {tr(ley['descripcion'])}", tr("Ámbito: {ambito}. Desde la era {era}.", ambito=textos.clave_legible(ley["ambito"]).lower(), era=A.era(s, ley["era_minima"])),
		tr("Efectos: {efectos}.", efectos=textos.efectos(ley.get("efectos", {}))), tr("Quién la apoya y quién la rechaza: {apoyos}.", apoyos=_apoyos(s, ley.get("apoyos", {}))),
		tr("Promulgarla cuesta {n} de legitimidad.", n=A.puntos(float(ley.get("coste_legitimidad", 0))).replace(tr("más "), ""))]
	if ley["vigente"]:
		lineas.append(tr("Está en vigor.") + (" " + tr("Además está blindada en la constitución: derogarla hay que forzarlo y sale caro.") if ley["blindada"] else ""))
	elif ley["puede"]:
		lineas.append(tr("Se puede promulgar ahora."))
	else:
		lineas.append(tr("Para promulgarla falta:"))
		lineas.append(A.faltan(ley["faltan"]))
	return "\n".join(lineas)


def _vista_leyes(s: Sesion) -> Vista:
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for ley in politica.leyes_disponibles(s.mundo, s.jugador):
			if ley["vigente"]:
				estado = tr("en vigor y blindada") if ley["blindada"] else tr("en vigor")
			else:
				estado = tr("se puede promulgar") if ley["puede"] else tr("faltan requisitos")
			resultado.append((ley["id"], [tr(ley["nombre"]), textos.clave_legible(ley["ambito"]), estado, _apoyos(s, ley.get("apoyos", {}))]))
		return resultado

	def para_promulgar(i: str | None) -> str:
		ley = _ley(s, i)
		if ley is None:
			return tr("Esa ley no existe.")
		if ley["vigente"]:
			return tr("Esa ley ya está en vigor.")
		return "" if ley["puede"] else A.faltan(ley["faltan"])

	def vigente(i: str | None) -> str:
		ley = _ley(s, i)
		return "" if ley and ley["vigente"] else tr("Esa ley no está en vigor.")

	return Vista("leyes", tr("Leyes"), [tr("Ley"), tr("Ámbito"), tr("Estado"), tr("Apoyos y rechazos")], filas, lambda i: _detalle_ley(s, i), [
		Accion("promulgar", tr("Promulgar"), tr("Pone la ley en vigor. Cuesta legitimidad y mueve el ánimo de los grupos que la apoyan o la rechazan."), disponible=para_promulgar,
			orden=lambda i, v: {"tipo": "promulgar_ley", "ley": i}),
		Accion("derogar", tr("Derogar"), tr("Retira una ley en vigor. Si está blindada en la constitución hay que forzarlo, y sale caro en legitimidad."), disponible=vigente,
			campos=lambda i: [Campo("forzar", tr("Forzar aunque esté blindada"), "si_no", defecto=False, ayuda=tr("Solo hace falta si la ley está en la constitución."))] if (_ley(s, i) or {}).get("blindada") else [],
			orden=lambda i, v: {"tipo": "derogar_ley", "ley": i, "forzar": bool(v.get("forzar"))},
			confirmar=lambda i, v: tr("¿Derogar {ley}? Quienes la apoyaban lo tomarán mal.", ley=textos.nombre(s.contenido, "leyes", i or ""))),
		Accion("blindar", tr("Blindar en la constitución"), tr("Mete la ley en la constitución: da seguridad a quien la apoya y ata las manos a los gobiernos futuros."),
			disponible=lambda i: vigente(i) or (tr("Ya está blindada.") if (_ley(s, i) or {}).get("blindada") else ""),
			orden=lambda i, v: {"tipo": "blindar_ley", "ley": i}),
	], ayuda=tr("Las leyes cambian las reglas de tu civilización. Usa el filtro para ver un ámbito: derechos, economía, trabajo, religión, educación, ecología, ejército, justicia, migración, ciencia o autonomía."),
		resumen=lambda: tr("Tienes {n} leyes en vigor. Legitimidad: {l}.", n=len(s.jugador.leyes), l=textos.fraccion(s.jugador.legitimidad)))


# --- Grupos, territorio y modificadores ----------------------------------------------------

def _vista_grupos(s: Sesion) -> Vista:
	def grupos() -> list[dict[str, Any]]:
		return sorted(politica.panorama_politico(s.mundo, s.jugador)["grupos"], key=lambda g: -g["apoyo"])

	def detalle(i: str) -> str:
		datos = s.contenido.de("grupos").get(i, {})
		estado = next((g for g in grupos() if g["id"] == i), None)
		lineas = [f"{textos.nombre(s.contenido, 'grupos', i)}. {textos.descripcion(s.contenido, 'grupos', i)}"]
		if estado:
			lineas.append(tr("Representa al {a} de la sociedad. Satisfacción {sat}. Radicalización {r}.", a=textos.fraccion(estado["apoyo"]), sat=textos.fraccion(estado["satisfaccion"]), r=textos.fraccion(estado["radicalizacion"])))
		if datos.get("intereses"):
			indicadores = politica.indicadores(s.mundo, s.jugador)
			lineas.append(tr("Lo que le importa, y cómo está ahora:"))
			for interes, peso in sorted(datos["intereses"].items(), key=lambda par: -abs(par[1])):
				sentido = tr("quiere más") if peso > 0 else tr("quiere menos")
				lineas.append(tr("{sentido} {interes}: ahora está al {n}.", sentido=sentido, interes=textos.clave_legible(interes), n=textos.fraccion(indicadores.get(interes, 0.0))))
		afines = [textos.nombre(s.contenido, "leyes", ley["id"]) for ley in politica.leyes_disponibles(s.mundo, s.jugador) if ley.get("apoyos", {}).get(i, 0) > 0 and not ley["vigente"] and ley["puede"]]
		if afines:
			lineas.append(tr("Leyes que le agradarían y puedes promulgar: {lista}.", lista=", ".join(afines[:8])))
		return "\n".join(lineas)

	return Vista("grupos", tr("Grupos de interés"), [tr("Grupo"), tr("Apoyo"), tr("Satisfacción"), tr("Radicalización")],
		lambda: [(g["id"], [tr(g["nombre"]), textos.fraccion(g["apoyo"]), textos.fraccion(g["satisfaccion"]), textos.fraccion(g["radicalizacion"])]) for g in grupos()], detalle, [
		Accion("negociar", tr("Negociar con el grupo"), tr("Concesiones y dinero a cambio de calma. Sube su satisfacción y baja su radicalización; cuesta según la población."),
			orden=lambda i, v: {"tipo": "negociar_con_grupo", "grupo": i}),
		Accion("reformar", tr("Reforma a su favor"), tr("Reforma de fondo que integra al grupo en el sistema, a costa de quienes quieren lo contrario."),
			orden=lambda i, v: {"tipo": "reformar", "grupo": i},
			confirmar=lambda i, v: tr("¿Hacer una reforma a favor de {grupo}? Los grupos con intereses opuestos lo tomarán mal.", grupo=_grupo(s, i or ""))),
	], ayuda=tr("Partidos, estamentos y facciones internas. Un grupo grande, descontento y radicalizado trae protestas, huelgas, golpes o secesiones."))


def _vista_territorio(s: Sesion) -> Vista:
	def lugares() -> list[Any]:
		return s.partida.asentamientos_de(s.jugador.id)

	def detalle(i: str) -> str:
		lugar = s.partida.asentamientos.get(i)
		if lugar is None:
			return tr("Ese asentamiento ya no existe.")
		objetivo = politica.descontento_objetivo(s.mundo, s.jugador, lugar)
		tendencia = tr("tiende a subir") if objetivo > lugar.descontento + 0.02 else (tr("tiende a bajar") if objetivo < lugar.descontento - 0.02 else tr("se mantiene"))
		return "\n".join([
			tr("{lugar}: {n} habitantes.", lugar=lugar.nombre, n=textos.cantidad(lugar.cohortes.total())),
			tr("Descontento {d}; {tendencia} hacia {o}.", d=textos.fraccion(lugar.descontento), tendencia=tendencia, o=textos.fraccion(objetivo)),
			tr("Autonomía {a}. Más autonomía calma el descontento y alivia la administración, pero el lugar obedece y aporta menos, y puede acabar separándose.", a=textos.fraccion(lugar.autonomia)),
			tr("Bienestar {b}, desigualdad {d}.", b=textos.fraccion(lugar.bienestar), d=textos.fraccion(lugar.desigualdad)),
		])

	return Vista("territorio", tr("Autonomía y orden público"), [tr("Asentamiento"), tr("Descontento"), tr("Autonomía"), tr("Población")],
		lambda: [(a.id, [a.nombre, textos.fraccion(a.descontento), textos.fraccion(a.autonomia), textos.cantidad(a.cohortes.total())]) for a in lugares()], detalle, [
		Accion("autonomia", tr("Fijar su autonomía"), tr("Grado de autogobierno del asentamiento, de 0 a 100 por ciento."),
			campos=lambda i: [Campo("nivel", tr("Autonomía en porcentaje"), "entero", defecto=round(getattr(s.partida.asentamientos.get(i or ""), "autonomia", 0.0) * 100), minimo=0, maximo=100, paso=5,
				ayuda=tr("Cero es control directo desde la capital; cien, autogobierno casi completo."))],
			orden=lambda i, v: {"tipo": "conceder_autonomia", "asentamiento": i, "nivel": float(v.get("nivel", 0)) / 100.0}),
		Accion("reprimir", tr("Reprimir el descontento"), tr("Baja el descontento por la fuerza ahora, a costa de legitimidad, bienestar y de radicalizar a los grupos."),
			orden=lambda i, v: {"tipo": "reprimir", "asentamiento": i},
			confirmar=lambda i, v: tr("¿Reprimir en {lugar}? Calma ahora y se paga después.", lugar=A.nombre_lugar(s, i or ""))),
	], ayuda=tr("El descontento de cada asentamiento y cuánto se gobierna solo."))


def _vista_modificadores(s: Sesion) -> Vista:
	def filas() -> list[tuple[str, list[str]]]:
		return [(clave, [textos.clave_legible(clave), A.puntos(valor)]) for clave, valor in sorted(s.jugador.modificadores.items()) if abs(valor) > 1e-6]

	def detalle(clave: str) -> str:
		return tr("De dónde sale {clave}:", clave=textos.clave_legible(clave)) + "\n" + A.sumandos(modificadores.explicar_modificador(s.mundo, s.jugador, clave))

	return Vista("modificadores", tr("Lo que modifica a tu civilización"), [tr("Efecto"), tr("Total")], filas, detalle, [],
		ayuda=tr("Suma de los efectos de tu gobierno, leyes, tecnologías, especie, megaestructuras y crisis. El detalle dice de dónde sale cada uno."),
		vacia=tr("Ahora mismo nada modifica a tu civilización."))


# --- Crisis ------------------------------------------------------------------------------

def _crisis(s: Sesion, identificador: str | None) -> dict[str, Any] | None:
	for c in crisis.crisis_activas(s.mundo, s.jugador):
		if c["id"] == identificador:
			return c
	return None


def _detalle_crisis(s: Sesion, identificador: str) -> str:
	c = _crisis(s, identificador)
	if c is None:
		return tr("Esa crisis ya ha pasado.")
	lineas = [f"{tr(c['nombre'])}. {tr(c['descripcion'])}"]
	if c.get("texto"):
		lineas.append(textos.rellenar(c["texto"], c.get("huecos")))
	if c["estado"] == "aviso":
		lineas.append(tr("Se acerca: faltan {n} turnos. Todavía puedes prepararte.", n=c["turnos"]))
	else:
		lineas.append(tr("Está en curso: le quedan {n} turnos.", n=c["turnos"]))
	lineas.append(tr("Gravedad {g}. Preparación {p}. Con lo hecho hasta ahora, el daño será {d}.", g=f"{c['gravedad']:.1f}".replace(".", ","), p=textos.fraccion(c["preparacion"]), d=f"{c['dano_actual']:.1f}".replace(".", ",")))
	coste = A.recursos(s, c.get("coste_preparar", {}))
	lineas.append(tr("Cada paso de preparación cuesta {coste} y {dinero} del tesoro.", coste=coste, dinero=textos.cantidad(c.get("coste_preparar_tesoro", 0.0))))
	if c.get("efectos"):
		lineas.append(tr("Mientras dure: {efectos}.", efectos=textos.efectos(c["efectos"])))
	if c.get("respuesta"):
		elegida = next((r for r in c["respuestas"] if r["id"] == c["respuesta"]), None)
		lineas.append(tr("Respuesta elegida: {r}.", r=tr(elegida["nombre"]) if elegida else c["respuesta"]))
	else:
		lineas.append(tr("Respuestas posibles:"))
		for r in c["respuestas"]:
			lineas.append(_texto_respuesta(s, r))
	return "\n".join(lineas)


def _texto_respuesta(s: Sesion, r: dict[str, Any]) -> str:
	texto = tr("{nombre}: {descripcion} Reduce el daño un {m}. Cuesta {coste} y {dinero} del tesoro.", nombre=tr(r["nombre"]), descripcion=tr(r.get("descripcion", "")), m=textos.fraccion(r.get("mitigacion", 0.0)),
		coste=A.recursos(s, r.get("coste", {})), dinero=textos.cantidad(r.get("coste_tesoro", 0.0)))
	if not r.get("puede", True):
		texto += " " + tr("Ahora no puedes: {motivo}", motivo=A.faltan(r.get("faltan", [])).replace("\n", " "))
	return texto


def _riesgos(s: Sesion) -> Documento:
	lineas = []
	for r in crisis.riesgos(s.mundo, s.jugador):
		if r.get("en_curso"):
			continue
		estado = tr("las condiciones ya se dan") if r["se_dan_las_condiciones"] else tr("aún no se dan las condiciones")
		lineas.append(tr("{crisis}: {estado}. Probabilidad por turno cuando se dan: {p}.", crisis=tr(r["nombre"]), estado=estado, p=textos.fraccion(r["probabilidad"])))
		for cond in r.get("condiciones", []):
			lineas.append("  " + tr("{texto}: {estado} ({actual} de {objetivo}).", texto=textos.rellenar(cond["texto"], cond.get("huecos")), estado=tr("se cumple") if cond["cumple"] else tr("no se cumple"),
				actual=textos.cantidad(float(cond.get("actual", 0))), objetivo=textos.cantidad(float(cond.get("objetivo", 0)))))
	return Documento(tr("Riesgos que se están gestando"), "\n".join(lineas) or tr("No se aprecia ningún riesgo en esta era."))


def _vista_crisis(s: Sesion) -> Vista:
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for c in crisis.crisis_activas(s.mundo, s.jugador):
			estado = tr("se acerca") if c["estado"] == "aviso" else tr("en curso")
			respuesta = tr("respondida") if c.get("respuesta") else tr("sin respuesta")
			resultado.append((c["id"], [tr(c["nombre"]), estado, str(c["turnos"]), A.nombre_lugar(s, c.get("lugar", "")) or tr("toda la civilización"), textos.fraccion(c["preparacion"]), respuesta]))
		return resultado

	return Vista("crisis", tr("Crisis"), [tr("Crisis"), tr("Estado"), tr("Turnos"), tr("Lugar"), tr("Preparación"), tr("Respuesta")], filas, lambda i: _detalle_crisis(s, i), [
		Accion("preparar", tr("Prepararse"), tr("Un paso de preparación (hasta tres): acopio, refuerzos y planes. Reduce el daño que vendrá."),
			disponible=lambda i: "" if (_crisis(s, i) or {}).get("preparacion", 1.0) < 0.999 else tr("Ya no se puede preparar más."),
			orden=lambda i, v: {"tipo": "preparar_crisis", "crisis": i}),
		Accion("responder", tr("Elegir la respuesta"), tr("Decide cómo se afronta la crisis. Solo se puede responder una vez: cada respuesta tiene su coste y su efecto."),
			disponible=lambda i: tr("Ya elegiste una respuesta para esta crisis.") if (_crisis(s, i) or {}).get("respuesta") else "",
			campos=lambda i: [Campo("respuesta", tr("Respuesta"), "opcion", [(r["id"], tr(r["nombre"]) + ("" if r.get("puede", True) else tr(" (ahora no puedes)"))) for r in (_crisis(s, i) or {}).get("respuestas", [])],
				ayuda=tr("F1 sobre cada respuesta dice qué cuesta y cuánto reduce el daño."),
				detalle=lambda valor, v, i=i: next((_texto_respuesta(s, r) for r in (_crisis(s, i) or {}).get("respuestas", []) if r["id"] == valor), ""))],
			orden=lambda i, v: {"tipo": "responder_crisis", "crisis": i, "respuesta": v.get("respuesta", "")}),
		Accion("riesgos", tr("Riesgos que se gestan"), tr("Qué crisis pueden llegar en esta era y qué condiciones las favorecen: lo que puedes corregir antes de que estallen."),
			necesita_fila=False, abrir=lambda i: _riesgos(s)),
	], ayuda=tr("Toda crisis avisa antes de estallar. Mientras avisa, prepárate; cuando llega, elige cómo responder."),
		vacia=tr("No hay ninguna crisis anunciada ni en curso. Mira los riesgos que se gestan para adelantarte."))


# --- Decisiones -----------------------------------------------------------------------------

def _decisiones(s: Sesion) -> list[dict[str, Any]]:
	"""Todas las decisiones pendientes del jugador: eventos, crisis, derrota y extinción."""
	jugador = s.jugador
	propias = {i for i, d in s.partida.decisiones_pendientes.items() if d.get("tipo") in ("derrota", "extincion") or i == "extincion"}
	lista = [d for d in eventos.decisiones(s.mundo, jugador) if d["id"] not in propias] if jugador else []
	vistas = {d["id"] for d in lista}
	for identificador, datos in s.partida.decisiones_pendientes.items():
		if identificador in vistas:
			continue
		if datos.get("tipo") == "derrota":
			opciones = [{"id": f, "texto": A.nombre_faccion(s, f), "descripcion": tr("Pasas a dirigir a este pueblo, que recoge tu legado."), "efectos": []} for f in datos.get("opciones", [])]
			lista.append({"id": identificador, "tipo": "derrota", "nombre": "Tu pueblo lo ha perdido todo", "texto": "Puedes continuar la historia con uno de los pueblos herederos.", "huecos": {}, "lugar": "", "turno": datos.get("turno", 0), "opciones": opciones})
		elif datos.get("tipo") == "extincion" or identificador == "extincion":
			bio = s.partida.biosfera_natal()
			opciones = [{"id": linaje, "texto": bio.linajes[linaje].nombre if bio and linaje in bio.linajes else linaje, "descripcion": tr("Continúas con este linaje emparentado."), "efectos": []} for linaje in datos.get("opciones", [])]
			lista.append({"id": identificador, "tipo": "extincion", "nombre": "Tu linaje se ha extinguido", "texto": "Quedan linajes emparentados con los que seguir.", "huecos": {}, "lugar": "", "turno": datos.get("turno", 0), "opciones": opciones})
	return lista


def _decision(s: Sesion, identificador: str | None) -> dict[str, Any] | None:
	return next((d for d in _decisiones(s) if d["id"] == identificador), None)


def _texto_opcion(s: Sesion, opcion: dict[str, Any]) -> str:
	texto = tr(opcion.get("texto", opcion["id"]))
	if opcion.get("descripcion"):
		texto += ". " + tr(opcion["descripcion"])
	if opcion.get("efectos"):
		texto += " " + tr("Consecuencias: {efectos}.", efectos=describir_operaciones(s, opcion["efectos"]))
	return texto


def _detalle_decision(s: Sesion, identificador: str) -> str:
	d = _decision(s, identificador)
	if d is None:
		return tr("Esa decisión ya está tomada.")
	lineas = [tr(d["nombre"]), textos.rellenar(d.get("texto", ""), d.get("huecos"))]
	if d.get("lugar"):
		lineas.append(tr("Lugar: {lugar}.", lugar=A.nombre_lugar(s, d["lugar"])))
	lineas.append(tr("Opciones:"))
	lineas.extend(_texto_opcion(s, o) for o in d["opciones"])
	return "\n".join(linea for linea in lineas if linea)


def _orden_decision(s: Sesion, identificador: str | None, valores: dict[str, Any]) -> dict[str, Any]:
	d = _decision(s, identificador) or {}
	if d.get("tipo") == "derrota":
		return {"tipo": "continuar_como", "faccion_nueva": valores.get("opcion", "")}
	if d.get("tipo") == "extincion":
		return {"tipo": "continuar_con_descendiente", "linaje": valores.get("opcion", "")}
	return {"tipo": "decidir", "decision": identificador, "opcion": valores.get("opcion", "")}


def _objetivos(s: Sesion) -> Documento:
	lineas = []
	for objetivo in victoria.estado_objetivos(s.mundo, s.jugador):
		cabecera = tr("{nombre}: lograda en el turno {turno}.", nombre=tr(objetivo["nombre"]), turno=objetivo["lograda_turno"]) if objetivo["lograda_turno"] >= 0 else tr("{nombre}: en marcha.", nombre=tr(objetivo["nombre"]))
		lineas.append(cabecera)
		for cond in objetivo["condiciones"]:
			lineas.append("  " + tr("{texto}: {estado} ({actual} de {objetivo}).", texto=textos.rellenar(cond["texto"], cond["huecos"]), estado=tr("cumplido") if cond["cumple"] else tr("pendiente"),
				actual=textos.cantidad(float(cond["actual"])), objetivo=textos.cantidad(float(cond["objetivo"]))))
	return Documento(tr("Objetivos de victoria"), "\n".join(lineas) or tr("Juegas sin objetivo de victoria: la partida es abierta y no termina nunca por sí sola."))


def _vista_decisiones(s: Sesion) -> Vista:
	return Vista("decisiones", tr("Decisiones pendientes"), [tr("Asunto"), tr("Clase"), tr("Lugar"), tr("Desde el turno")],
		lambda: [(d["id"], [tr(d["nombre"]), textos.clave_legible(d["tipo"]), A.nombre_lugar(s, d.get("lugar", "")) or tr("general"), str(d.get("turno", ""))]) for d in _decisiones(s)],
		lambda i: _detalle_decision(s, i), [
		Accion("decidir", tr("Decidir"), tr("Elige una de las opciones. Cada una tiene consecuencias reales, que se explican al recorrerlas."),
			campos=lambda i: [Campo("opcion", tr("Opción"), "opcion", [(o["id"], tr(o.get("texto", o["id"]))) for o in (_decision(s, i) or {}).get("opciones", [])],
				ayuda=tr("F1 sobre cada opción dice sus consecuencias."),
				detalle=lambda valor, v, i=i: next((_texto_opcion(s, o) for o in (_decision(s, i) or {}).get("opciones", []) if o["id"] == valor), ""))],
			orden=lambda i, v: _orden_decision(s, i, v)),
		Accion("objetivos", tr("Ver los objetivos de victoria"), tr("Cómo va cada objetivo que persigues, condición a condición."), necesita_fila=False, abrir=lambda i: _objetivos(s)),
		Accion("fijar_objetivos", tr("Cambiar los objetivos de victoria"), tr("Elige qué victorias persigues, o ninguna para una partida abierta. Lograr una nunca termina la partida."), necesita_fila=False,
			campos=lambda i: [Campo("victorias", tr("Objetivos"), "multiple", [(v["id"], tr(v["nombre"])) for v in victoria.ofrecidas(s.contenido, s.partida.escenario, s.partida.config.victorias)], defecto=list(s.partida.config.victorias), obligatorio=False,
				ayuda=tr("Marca los que quieras perseguir."), detalle=lambda valor, v: textos.descripcion(s.contenido, "victorias", valor))],
			orden=lambda i, v: {"tipo": "fijar_objetivos", "victorias": list(v.get("victorias") or [])}),
	], ayuda=tr("Sucesos y crisis que esperan tu decisión. Si no decides en unos turnos, se aplica la opción por defecto."),
		vacia=tr("No hay ninguna decisión pendiente."))


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando para la política, las crisis y las decisiones."""
	def n_decisiones() -> str:
		n = len(_decisiones(s)) if s.partida else 0
		return tr("{n} pendientes", n=n) if n else ""

	def n_crisis() -> str:
		n = len(crisis.crisis_activas(s.mundo, s.jugador)) if s.jugador else 0
		return tr("{n} activas", n=n) if n else ""

	return [
		Seccion("decisiones", tr("Decisiones pendientes"), lambda: _vista_decisiones(s), tr("Sucesos y crisis que esperan que elijas, y tus objetivos de victoria."), era_minima="primitiva", estado=n_decisiones, atajo="d"),
		Seccion("crisis", tr("Crisis y riesgos"), lambda: _vista_crisis(s), tr("Crisis anunciadas o en curso, cómo prepararse y responder, y los riesgos que se gestan."), era_minima="primitiva", estado=n_crisis),
		Seccion("gobierno", tr("Gobierno"), lambda: _vista_gobiernos(s), tr("Formas de gobierno, elecciones y panorama político con sus causas."), era_minima="primitiva",
			estado=lambda: tr("estabilidad {e}", e=textos.fraccion(s.jugador.estabilidad)) if s.jugador else ""),
		Seccion("leyes", tr("Leyes"), lambda: _vista_leyes(s), tr("Promulgar, derogar y blindar leyes, con quién las apoya y quién las rechaza."), era_minima="primitiva"),
		Seccion("grupos", tr("Grupos de interés"), lambda: _vista_grupos(s), tr("Partidos y estamentos: su peso, su ánimo y cómo tratarlos."), era_minima="primitiva"),
		Seccion("territorio", tr("Autonomía y orden público"), lambda: _vista_territorio(s), tr("Descontento y autogobierno de cada asentamiento."), era_minima="primitiva"),
		Seccion("modificadores", tr("Efectos sobre tu civilización"), lambda: _vista_modificadores(s), tr("Todo lo que suma o resta a tu civilización y de dónde sale."), era_minima="primitiva"),
	]
