"""Pantallas de diplomacia, fuerzas armadas, guerras y automatización.

Solo se enseña lo que el jugador conoce: las civilizaciones con las que hay contacto y los
asentamientos ajenos que ha visto. Las estimaciones de fuerza ajena llevan su certeza. Las
propuestas enseñan antes de enviarse cómo las valoraría la otra parte y por qué.
"""

from __future__ import annotations

from typing import Any

from ..nucleo import comun
from ..nucleo import estado as E
from ..nucleo.i18n import tr
from ..nucleo.sistemas import automatizacion, conflictos, diplomacia, ia
from . import ayudas_b as A
from . import textos
from .modelo import Accion, Campo, Documento, Seccion, Vista
from .sesion import Sesion

ORDENES_CUBIERTAS = ("proponer", "responder_propuesta", "romper_tratado", "declarar_guerra", "proponer_paz", "mejorar_relaciones", "enviar_ayuda",
	"imponer_sanciones", "compartir_mapas", "reclutar", "licenciar", "mover_ejercito", "fijar_postura", "atacar", "fortificar", "retirarse", "rendirse",
	"decidir_ronda", "crear_politica", "editar_politica", "asignar_gobernador", "revocar_politica", "fijar_sector")

OBJETIVOS_GUERRA = {"conquista": "Conquistar territorio", "tributo": "Imponer un tributo", "cambio_regimen": "Cambiar su gobierno",
	"liberacion": "Liberar territorios ocupados", "humillacion": "Humillar al rival"}
POSTURAS = {"defender": "Defender", "atacar": "Atacar", "retirarse": "Retirarse"}
AMBITOS = {"asentamiento": "Gobernador de asentamientos", "sector": "Gobernador de sector", "investigacion": "Investigación", "comercio": "Comercio",
	"logistica": "Logística", "exploracion": "Exploración", "flotas": "Flotas", "diplomacia": "Diplomacia"}
OBJETIVOS_POLITICA = {"crecimiento": "Crecimiento", "industria": "Industria", "ciencia": "Ciencia", "defensa": "Defensa", "bienestar": "Bienestar",
	"ecologia": "Ecología", "comercio": "Comercio"}
PERMISOS = {"construir": "Construir", "desmantelar": "Desmantelar", "comerciar": "Comerciar", "gestionar_rutas": "Gestionar rutas", "reclutar": "Reclutar",
	"fortificar": "Fortificar", "mover": "Mover tropas", "investigar": "Investigar", "explorar": "Explorar", "colonizar": "Colonizar",
	"aceptar_tratados": "Aceptar tratados", "rechazar_tratados": "Rechazar tratados"}
BLOQUEOS = {"permiso": "le falta el permiso", "presupuesto": "no le llega el presupuesto", "excepcion": "es una excepción que no toca",
	"manual": "ya hay una orden tuya y la tuya manda", "inactiva": "la política está apagada", "limite": "ya ha hecho su cupo de acciones del turno"}
POSTURAS_RONDA = {"seguir": "Seguir combatiendo", "cargar": "Cargar", "resistir": "Resistir", "retirarse": "Retirarse"}
DETALLE_POSTURA_RONDA = {
	"seguir": "Seguir combatiendo: la ronda se libra con normalidad.",
	"cargar": "Cargar: la ronda es más sangrienta para los dos bandos. Conviene cuando vas con ventaja y quieres decidir pronto; si vas igualado, también tú pierdes más.",
	"resistir": "Resistir: la ronda es menos sangrienta para los dos bandos. Sirve para ganar tiempo o conservar la moral, pero la batalla tiene un número limitado de rondas.",
	"retirarse": "Retirarse: tu ejército abandona el ataque y la batalla termina. Evita más bajas cuando ya no se puede ganar.",
}
RESULTADOS_BATALLA = {"victoria_atacante": "victoria del atacante", "defensor_se_retira": "el defensor se retira", "atacante_rechazado": "el atacante es rechazado",
	"atacante_se_retira": "el atacante se retira", "indeciso": "resultado indeciso", "rendicion": "rendición", "interrumpida": "se interrumpió"}


# --- Cesta de una propuesta --------------------------------------------------------------------

def _campos_cesta(s: Sesion, otra: str | None) -> list[Campo]:
	"""Campos para montar lo que se ofrece y lo que se pide en una propuesta."""
	jugador = s.jugador
	capital = comun.capital_de(s.mundo, jugador)
	mios = textos.opciones_recursos(s.contenido, sorted(capital.inventario)) if capital else []
	todos = textos.opciones_recursos(s.contenido, [r for r, d in s.contenido.de("recursos").items() if d.get("almacenable", True)])
	rival = s.partida.facciones.get(otra or "")
	mis_tecs = [(t, textos.nombre(s.contenido, "tecnologias", t)) for t, sit in sorted(jugador.tecnologias.items()) if sit.estado != E.TEC_INVESTIGANDO and t in s.contenido.de("tecnologias")
		and (rival is None or t not in rival.tecnologias or rival.tecnologias[t].estado == E.TEC_INVESTIGANDO)]
	ninguno = [("", tr("Nada"))]
	return [
		Campo("ofrece_tesoro", tr("Ofreces dinero"), "decimal", defecto=0, minimo=0, maximo=max(0.0, jugador.tesoro), paso=10, obligatorio=False, ayuda=tr("Dinero de tu tesoro que entregas al firmar.")),
		Campo("pide_tesoro", tr("Pides dinero"), "decimal", defecto=0, minimo=0, paso=10, obligatorio=False, ayuda=tr("Dinero que pides a cambio.")),
		Campo("ofrece_recurso", tr("Ofreces un recurso"), "opcion", ninguno + mios, defecto="", obligatorio=False, ayuda=tr("Sale de las existencias de tu capital.")),
		Campo("ofrece_cantidad", tr("Cantidad que ofreces"), "decimal", defecto=0, minimo=0, paso=5, obligatorio=False, ayuda=tr("Cuánto de ese recurso entregas.")),
		Campo("pide_recurso", tr("Pides un recurso"), "opcion", ninguno + todos, defecto="", obligatorio=False, ayuda=tr("Recurso que pides de su capital.")),
		Campo("pide_cantidad", tr("Cantidad que pides"), "decimal", defecto=0, minimo=0, paso=5, obligatorio=False, ayuda=tr("Cuánto de ese recurso pides.")),
		Campo("ofrece_tec", tr("Ofreces una tecnología"), "opcion", ninguno + mis_tecs, defecto="", obligatorio=False, ayuda=tr("Les enseñas una tecnología que conoces y ellos no.")),
		Campo("mapas", tr("Ofreces tus mapas"), "si_no", defecto=False, ayuda=tr("Compartes lo que has cartografiado.")),
		Campo("pide_mapas", tr("Pides sus mapas"), "si_no", defecto=False, ayuda=tr("Pides lo que ellos han cartografiado.")),
	]


def _cesta(valores: dict[str, Any], lado: str) -> dict[str, Any]:
	"""Convierte los campos del formulario en la cesta que entiende la diplomacia."""
	cesta: dict[str, Any] = {}
	dinero = float(valores.get(f"{lado}_tesoro") or 0)
	if dinero > 0:
		cesta["tesoro"] = dinero
	recurso, cantidad = valores.get(f"{lado}_recurso") or "", float(valores.get(f"{lado}_cantidad") or 0)
	if recurso and cantidad > 0:
		cesta["recursos"] = {recurso: cantidad}
	if lado == "ofrece":
		if valores.get("ofrece_tec"):
			cesta["tecnologias"] = [valores["ofrece_tec"]]
		if valores.get("mapas"):
			cesta["mapas"] = True
	elif valores.get("pide_mapas"):
		cesta["mapas"] = True
	return cesta


def _texto_cesta(s: Sesion, cesta: dict[str, Any]) -> str:
	"""Una cesta dicha en una frase."""
	trozos = []
	if cesta.get("tesoro"):
		trozos.append(tr("{n} de dinero", n=textos.cantidad(float(cesta["tesoro"]))))
	if cesta.get("recursos"):
		trozos.append(A.recursos(s, cesta["recursos"]))
	if cesta.get("tecnologias"):
		trozos.append(tr("las tecnologías {lista}", lista=", ".join(textos.nombre(s.contenido, "tecnologias", t) for t in cesta["tecnologias"])))
	if cesta.get("mapas"):
		trozos.append(tr("los mapas"))
	if cesta.get("asentamientos"):
		trozos.append(tr("los asentamientos {lista}", lista=", ".join(A.nombre_lugar(s, a) for a in cesta["asentamientos"])))
	if cesta.get("tributo"):
		trozos.append(tr("un tributo de {n} por turno", n=textos.cantidad(float(cesta["tributo"]))))
	return ", ".join(trozos) if trozos else tr("nada")


def _previa_propuesta(s: Sesion, otra: str | None, tipo: str, valores: dict[str, Any]) -> str:
	"""Cómo valoraría la otra parte la propuesta, con sus razones, sin enviarla."""
	if not otra or not tipo:
		return tr("Elige antes el tipo de acuerdo.")
	ofrece, pide = _cesta(valores, "ofrece"), _cesta(valores, "pide")
	if valores.get("duracion"):
		ofrece["terminos"] = {"duracion": int(valores["duracion"])}
	propuesta = E.Propuesta(id="previa", de=s.jugador.id, para=otra, tipo=tipo, ofrece=ofrece, pide=pide, turno=s.partida.turno)
	try:
		utilidad, razones = diplomacia.valora(s.mundo, otra, propuesta)
	except Exception:
		return tr("No se puede prever la respuesta a esta propuesta.")
	veredicto = tr("Probablemente aceptaría.") if utilidad > 0 else tr("Probablemente no aceptaría tal como está.")
	return "\n".join([tr("Ofreces {ofrece} y pides {pide}.", ofrece=_texto_cesta(s, ofrece), pide=_texto_cesta(s, pide)), veredicto, tr("Cómo lo ve {faccion}:", faccion=A.nombre_faccion(s, otra)), A.sumandos(razones)])


# --- Diplomacia ----------------------------------------------------------------------------------

def _relacion(s: Sesion, otra: str | None) -> dict[str, Any] | None:
	return next((r for r in diplomacia.relaciones_de(s.mundo, s.jugador.id) if r["id"] == otra), None)


def _detalle_relacion(s: Sesion, otra: str) -> str:
	r = _relacion(s, otra)
	if r is None:
		return tr("Ya no hay contacto con esa civilización.")
	lineas = [tr("{nombre}, en la era {era}.", nombre=r["nombre"], era=A.era(s, r["era"]))]
	if r["en_guerra"]:
		lineas.append(tr("Estáis en guerra."))
	if r.get("exiliada"):
		lineas.append(tr("Es un pueblo en el exilio: ha perdido su territorio."))
	lineas.append(tr("Entendimiento de su lengua: {n}. Sin entenderse bien solo caben tratos sencillos.", n=textos.fraccion(r["traduccion"])))
	lineas.append(tr("Lo que piensan de ti: {o}. Confianza: {c}. Te ven como amenaza: {a}.", o=A.puntos(r["su_opinion"]), c=A.puntos(r["su_confianza"]), a=textos.fraccion(r["amenaza"])))
	lineas.append(tr("Por qué opinan así:"))
	lineas.append(A.sumandos(diplomacia.explicar_opinion(s.mundo, otra, s.jugador.id)))
	lineas.append(tr("Lo que tu pueblo piensa de ellos: {o}.", o=A.puntos(r["mi_opinion"])))
	lineas.append(tr("Tratados en vigor: {lista}.", lista=", ".join(tr(str(t)) for t in r["tratados"]) or tr("ninguno")))
	lineas.append(tr("Qué aceptarían hoy sin nada a cambio:"))
	for pista in diplomacia.que_aceptaria(s.mundo, s.jugador.id, otra):
		veredicto = tr("sí") if pista["aceptaria"] else tr("no")
		razon = ", ".join(f"{tr(n)} {A.puntos(v)}" for n, v in pista["razones"][:3])
		lineas.append(tr("{tratado}: {veredicto}. {razon}", tratado=tr(pista["nombre"]), veredicto=veredicto, razon=razon))
	return "\n".join(lineas)


def _tipos_tratado(s: Sesion, otra: str | None) -> list[tuple[str, str]]:
	"""Tipos de acuerdo que tiene sentido proponer ahora, con su pista de aceptación."""
	pistas = {p["tipo"]: p for p in diplomacia.que_aceptaria(s.mundo, s.jugador.id, otra or "")} if otra else {}
	guerra = comun.en_guerra(s.mundo, s.jugador.id, otra or "")
	opciones = []
	for tipo, datos in diplomacia.TIPOS.items():
		if (tipo == "paz") != guerra:
			continue
		marca = ""
		if tipo in pistas:
			marca = tr(" (lo aceptaría)") if pistas[tipo]["aceptaria"] else tr(" (hoy no lo aceptaría)")
		opciones.append((tipo, tr(datos[0]) + marca))
	if not guerra:
		opciones.append(("intercambio", tr("Intercambio puntual")))
	return opciones


def _detalle_tipo(s: Sesion, otra: str | None, tipo: str) -> str:
	for pista in diplomacia.que_aceptaria(s.mundo, s.jugador.id, otra or ""):
		if pista["tipo"] == tipo:
			return tr("{tratado}. Sin nada a cambio, su valoración es {u}.", tratado=tr(pista["nombre"]), u=A.puntos(pista["utilidad"])) + "\n" + A.sumandos(pista["razones"])
	if tipo == "intercambio":
		return tr("Un trueque de una sola vez: lo que ofreces por lo que pides, sin tratado duradero.")
	return tr(diplomacia.TIPOS[tipo][0]) if tipo in diplomacia.TIPOS else ""


def _fuerzas_comparadas(s: Sesion, otra: str | None) -> Documento:
	datos = conflictos.comparar_fuerzas(s.mundo, s.jugador.id, otra or "")
	nombre = A.nombre_faccion(s, otra or "")
	if not datos.get("conocido"):
		return Documento(tr("Fuerzas de {faccion}", faccion=nombre), tr("No sabes lo suficiente de sus fuerzas para compararlas con las tuyas."))
	lineas = [tr("Tu fuerza militar: {n}.", n=textos.cantidad(datos["propia"])), tr("La suya, estimada: {n}. Certeza de la estimación: {c}.", n=textos.cantidad(datos["estimada"]), c=textos.fraccion(datos["certeza"]))]
	if datos["estimada"] > 0:
		lineas.append(tr("Por cada unidad de fuerza suya tienes {r}.", r=f"{datos['razon']:.1f}".replace(".", ",")))
	lineas.append(tr("Es una estimación con lo que has visto: cuanto mejor los conozcas, más se acercará a la realidad."))
	return Documento(tr("Fuerzas de {faccion}", faccion=nombre), "\n".join(lineas))


def _vista_diplomacia(s: Sesion) -> Vista:
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for r in diplomacia.relaciones_de(s.mundo, s.jugador.id):
			if not r["viva"]:
				continue
			estado = tr("en guerra") if r["en_guerra"] else tr("en paz")
			resultado.append((r["id"], [r["nombre"], estado, A.puntos(r["su_opinion"]), A.puntos(r["su_confianza"]), textos.fraccion(r["traduccion"]), A.era(s, r["era"]), str(len(r["tratados"]))]))
		return resultado

	def en_guerra(i: str | None) -> bool:
		return comun.en_guerra(s.mundo, s.jugador.id, i or "")

	def confirmar_guerra(i: str | None, v: dict[str, Any]) -> str:
		motivos = diplomacia.casus_belli(s.mundo, s.jugador.id, i or "")
		causa = tr("Tienes motivos que los demás verán legítimos: {lista}.", lista=", ".join(textos.clave_legible(m).lower() for m in motivos)) if motivos else tr("No tienes ningún motivo que los demás vean legítimo: tu reputación sufrirá.")
		return tr("¿Declarar la guerra a {faccion}? Se romperán los tratados que tengáis y sus aliados pueden entrar. {causa}", faccion=A.nombre_faccion(s, i or ""), causa=causa)

	return Vista("diplomacia", tr("Relaciones con otras civilizaciones"), [tr("Civilización"), tr("Estado"), tr("Su opinión de ti"), tr("Confianza"), tr("Entendimiento"), tr("Era"), tr("Tratados")],
		filas, lambda i: _detalle_relacion(s, i), [
		Accion("proponer", tr("Proponer un acuerdo"), tr("Propón un tratado o un intercambio, con lo que ofreces y lo que pides. Antes de enviarlo puedes oír cómo lo valoraría la otra parte."),
			disponible=lambda i: tr("Estáis en guerra: lo único que cabe proponer es la paz.") if en_guerra(i) else "",
			campos=lambda i: [
				Campo("tratado", tr("Tipo de acuerdo"), "opcion", _tipos_tratado(s, i), ayuda=tr("F1 sobre cada tipo dice si lo aceptaría hoy y por qué."), detalle=lambda valor, v, i=i: _detalle_tipo(s, i, valor)),
				Campo("duracion", tr("Duración en turnos (0, la habitual)"), "entero", defecto=0, minimo=0, maximo=500, paso=10, obligatorio=False, ayuda=tr("Cero deja la duración habitual de ese tipo de tratado.")),
			] + _campos_cesta(s, i),
			previa=lambda i, v: _previa_propuesta(s, i, v.get("tratado") or "", v),
			orden=lambda i, v: {"tipo": "proponer", "para": i, "tratado": v.get("tratado", ""), "pide": _cesta(v, "pide"),
				"ofrece": {**_cesta(v, "ofrece"), **({"terminos": {"duracion": int(v["duracion"])}} if v.get("duracion") else {})}}),
		Accion("paz", tr("Proponer la paz"), tr("Ofrece terminar la guerra, con o sin condiciones."),
			disponible=lambda i: "" if en_guerra(i) else tr("No estáis en guerra."),
			campos=lambda i: [c for c in _campos_cesta(s, i) if c.clave in ("ofrece_tesoro", "pide_tesoro")],
			previa=lambda i, v: _previa_propuesta(s, i, "paz", v),
			orden=lambda i, v: {"tipo": "proponer_paz", "a": i, "ofrece": _cesta(v, "ofrece"), "pide": _cesta(v, "pide")}),
		Accion("mejorar", tr("Mejorar las relaciones"), tr("Un regalo en dinero. Lo agradecen, cada vez un poco menos."),
			campos=lambda i: [Campo("gasto", tr("Dinero del regalo"), "decimal", defecto=min(50.0, max(0.0, s.jugador.tesoro)), minimo=1, maximo=max(1.0, s.jugador.tesoro), paso=10, ayuda=tr("Sale de tu tesoro."))],
			orden=lambda i, v: {"tipo": "mejorar_relaciones", "con": i, "gasto": float(v.get("gasto") or 0)}),
		Accion("ayuda", tr("Enviar ayuda"), tr("Manda recursos de tu capital a la suya. Lo agradecen más si los necesitaban."),
			campos=lambda i: [
				Campo("recurso", tr("Recurso"), "opcion", lambda v: textos.opciones_recursos(s.contenido, sorted((comun.capital_de(s.mundo, s.jugador) or E.Asentamiento()).inventario)), ayuda=tr("De las existencias de tu capital.")),
				Campo("cantidad", tr("Cantidad"), "decimal", defecto=10, minimo=1, paso=5, ayuda=tr("Cuánto envías.")),
			],
			orden=lambda i, v: {"tipo": "enviar_ayuda", "a": i, "recursos": {v.get("recurso", ""): float(v.get("cantidad") or 0)}}),
		Accion("mapas", tr("Compartir tus mapas"), tr("Les das lo que has cartografiado, sin pedir nada. Mejora la relación."), orden=lambda i, v: {"tipo": "compartir_mapas", "con": i}),
		Accion("sanciones", tr("Imponer sanciones"), tr("Corta el comercio con esa civilización. Les daña, y a ti también si comerciabais."),
			orden=lambda i, v: {"tipo": "imponer_sanciones", "contra": i},
			confirmar=lambda i, v: tr("¿Imponer sanciones a {faccion}? Se cortarán las rutas comerciales entre vosotros.", faccion=A.nombre_faccion(s, i or ""))),
		Accion("guerra", tr("Declarar la guerra"), tr("Declara la guerra con un objetivo. Nunca es obligatoria para progresar, rompe los tratados y cuesta reputación si no hay motivo."),
			disponible=lambda i: tr("Ya estáis en guerra.") if en_guerra(i) else "",
			campos=lambda i: [Campo("objetivo", tr("Objetivo de la guerra"), "opcion", [(o, tr(OBJETIVOS_GUERRA[o])) for o in conflictos.OBJETIVOS], ayuda=tr("Lo que impondrás si ganas. La guerra termina cuando una parte cede o se firma la paz."))],
			orden=lambda i, v: {"tipo": "declarar_guerra", "contra": i, "objetivo": v.get("objetivo", "conquista")}, confirmar=confirmar_guerra),
		Accion("fuerzas", tr("Comparar fuerzas"), tr("Tu fuerza militar frente a lo que sabes de la suya, con la certeza de la estimación."), abrir=lambda i: _fuerzas_comparadas(s, i)),
	], ayuda=tr("Las civilizaciones con las que tienes contacto. La opinión y la confianza van de menos cien a más cien."),
		vacia=tr("Todavía no has entrado en contacto con ninguna otra civilización. Explora para encontrarlas."),
		resumen=lambda: tr("Tu reputación entre las civilizaciones que te conocen: {r}.", r=A.puntos(s.jugador.reputacion)))


def _propuesta(s: Sesion, identificador: str | None) -> E.Propuesta | None:
	return next((p for p in diplomacia.propuestas_pendientes(s.mundo, s.jugador.id) if p.id == identificador), None)


def _nombre_tipo(tipo: str) -> str:
	return tr(diplomacia.TIPOS[tipo][0]) if tipo in diplomacia.TIPOS else tr("Intercambio puntual")


def _vista_propuestas(s: Sesion) -> Vista:
	def detalle(i: str) -> str:
		p = _propuesta(s, i)
		if p is None:
			return tr("Esa propuesta ya no está pendiente.")
		utilidad, razones = diplomacia.valora(s.mundo, s.jugador.id, p)
		return "\n".join([
			tr("{faccion} te propone: {tipo}.", faccion=A.nombre_faccion(s, p.de), tipo=_nombre_tipo(p.tipo)),
			tr("Te ofrecen {ofrece} y te piden {pide}.", ofrece=_texto_cesta(s, p.ofrece), pide=_texto_cesta(s, p.pide)),
			tr("Lo que tus consejeros ven en ella (en conjunto, {u}):", u=A.puntos(utilidad)), A.sumandos(razones),
		])

	def responder(respuesta: str):
		return lambda i, v: {"tipo": "responder_propuesta", "propuesta": i, "respuesta": respuesta, "ofrece": _cesta(v, "ofrece"), "pide": _cesta(v, "pide")}

	return Vista("propuestas", tr("Propuestas recibidas"), [tr("De"), tr("Propuesta"), tr("Te ofrecen"), tr("Te piden"), tr("Turno")],
		lambda: [(p.id, [A.nombre_faccion(s, p.de), _nombre_tipo(p.tipo), _texto_cesta(s, p.ofrece), _texto_cesta(s, p.pide), str(p.turno)]) for p in diplomacia.propuestas_pendientes(s.mundo, s.jugador.id)],
		detalle, [
		Accion("aceptar", tr("Aceptar"), tr("Firma el acuerdo tal como viene."), orden=responder("aceptar")),
		Accion("rechazar", tr("Rechazar"), tr("Di que no. Rechazar sin más no rompe nada."), orden=responder("rechazar")),
		Accion("contraoferta", tr("Hacer una contraoferta"), tr("Devuelve la propuesta cambiando lo que ofreces y lo que pides."),
			campos=lambda i: _campos_cesta(s, getattr(_propuesta(s, i), "de", None)), orden=responder("contraoferta")),
	], ayuda=tr("Lo que otras civilizaciones te han propuesto y espera tu respuesta. Si no contestas, caducan."), vacia=tr("No tienes propuestas pendientes."))


def _vista_tratados(s: Sesion) -> Vista:
	def tratados() -> list[dict[str, Any]]:
		return diplomacia.tratados_de(s.mundo, s.jugador.id, solo_vigentes=False)

	def detalle(i: str) -> str:
		t = next((x for x in tratados() if x["id"] == i), None)
		if t is None:
			return tr("Ese tratado no existe.")
		lineas = [tr("{tratado} con {con}, firmado en el turno {turno}.", tratado=tr(t["nombre"]), con=", ".join(str(c) for c in t["con"]) if isinstance(t["con"], list) else str(t["con"]), turno=t["inicio_turno"])]
		if t["vigente"]:
			lineas.append(tr("Está en vigor.") + (" " + tr("Le quedan {n} turnos.", n=t["turnos_restantes"]) if t.get("turnos_restantes") and t["turnos_restantes"] > 0 else " " + tr("No tiene fecha de fin.")))
		else:
			lineas.append(tr("Ya no está en vigor.") + (" " + tr("Lo rompió {quien}.", quien=A.nombre_faccion(s, t["roto_por"])) if t.get("roto_por") else ""))
		terminos = t.get("terminos") or {}
		if terminos.get("rutas"):
			lineas.append(tr("Sostiene {n} rutas comerciales: si se rompe, se cortan.", n=len(terminos["rutas"])))
		if terminos.get("tributo"):
			lineas.append(tr("Incluye un tributo."))
		return "\n".join(lineas)

	return Vista("tratados", tr("Tratados"), [tr("Tratado"), tr("Con"), tr("Estado"), tr("Turnos que quedan")],
		lambda: [(t["id"], [tr(t["nombre"]), ", ".join(str(c) for c in t["con"]) if isinstance(t["con"], list) else str(t["con"]), tr("en vigor") if t["vigente"] else tr("terminado"),
			str(t["turnos_restantes"]) if t.get("turnos_restantes") and t["turnos_restantes"] > 0 else tr("sin límite")]) for t in tratados()], detalle, [
		Accion("romper", tr("Romper el tratado"), tr("Rompe un tratado en vigor. Queda en la memoria de todos los que lo ven, daña tu reputación y corta las rutas que dependían de él."),
			disponible=lambda i: "" if any(t["id"] == i and t["vigente"] for t in tratados()) else tr("Ese tratado ya no está en vigor."),
			orden=lambda i, v: {"tipo": "romper_tratado", "tratado": i},
			confirmar=lambda i, v: tr("¿Romper este tratado? Lo recordarán, tu reputación bajará y se cortarán las rutas que dependían de él.")),
	], ayuda=tr("Tus acuerdos, vigentes y pasados."), vacia=tr("No has firmado ningún tratado todavía."))


# --- Fuerzas armadas ---------------------------------------------------------------------------

def _ejercito(s: Sesion, identificador: str | None) -> E.Ejercito | None:
	ejercito = s.partida.ejercitos.get(identificador or "")
	return ejercito if ejercito is not None and ejercito.faccion == s.jugador.id else None


def _objetivos_ataque(s: Sesion) -> list[tuple[str, str]]:
	"""Asentamientos enemigos que conoces, con su dueño."""
	opciones = []
	for otra in A.conocidas(s):
		if comun.en_guerra(s.mundo, s.jugador.id, otra.id):
			for lugar in ia.asentamientos_visibles(s.mundo, s.jugador, otra.id):
				opciones.append((lugar.id, tr("{lugar}, de {faccion}", lugar=lugar.nombre, faccion=otra.nombre)))
	return opciones


def _destinos_marcha(s: Sesion) -> list[tuple[str, str]]:
	"""Asentamientos propios y de quienes te dan acceso."""
	opciones = A.asentamientos_propios(s)
	for otra in A.conocidas(s):
		if any(comun.tratado_vigente(s.mundo, s.jugador.id, otra.id, t) for t in ("acceso_militar", "alianza", "federacion")):
			opciones += [(a.id, tr("{lugar}, de {faccion}", lugar=a.nombre, faccion=otra.nombre)) for a in ia.asentamientos_visibles(s.mundo, s.jugador, otra.id)]
	return opciones


def _detalle_unidad(s: Sesion, unidad: str) -> str:
	datos = s.contenido.de("unidades").get(unidad)
	if not datos:
		return ""
	return tr("{nombre}. {descripcion} Fuerza {f}, defensa {d}. Necesita {personal} personas por unidad, que salen de la población adulta. Cuesta {coste} y consume por turno {suministro}.",
		nombre=tr(datos["nombre"]), descripcion=tr(datos.get("descripcion", "")), f=f"{datos.get('fuerza', 0):g}", d=f"{datos.get('defensa', 0):g}", personal=textos.cantidad(float(datos.get("personal", 0))),
		coste=A.recursos(s, datos.get("coste", {})), suministro=A.recursos(s, datos.get("suministro", {})))


def _vista_militar(s: Sesion) -> Vista:
	def detalle(i: str) -> str:
		f = next((x for x in conflictos.fuerzas_de(s.mundo, s.jugador.id) if x["id"] == i), None)
		if f is None:
			return tr("Ese ejército ya no existe.")
		unidades = ", ".join(f"{textos.cantidad(float(n))} {tr(u)}" for u, n in f["unidades"].items()) or tr("ninguna")
		lineas = [tr("{nombre}, en {lugar}. Postura: {postura}.", nombre=f["nombre"], lugar=f["lugar"] or tr("campaña"), postura=tr(POSTURAS.get(f["postura"], f["postura"])).lower()),
			tr("Unidades: {unidades}. Personal: {p}.", unidades=unidades, p=textos.cantidad(f["personal"])),
			tr("Fuerza de ataque {a}, de defensa {d}.", a=textos.cantidad(f["ataque"]), d=textos.cantidad(f["defensa"])),
			tr("Moral {m}, preparación {p}, suministro {s}, experiencia {e}.", m=textos.fraccion(f["moral"]), p=textos.fraccion(f["preparacion"]), s=textos.fraccion(f["suministro"]), e=textos.fraccion(f["experiencia"]))]
		if f["suministro"] < 0.6:
			lineas.append(tr("Le falta suministro: pierde moral y fuerza cada turno hasta que lo reciba."))
		if f.get("turnos_marcha"):
			lineas.append(tr("Está en marcha hacia {destino}: llega en {n} turnos.", destino=f.get("destino") or tr("su destino"), n=f["turnos_marcha"]))
		return "\n".join(lineas)

	def unidades_del(i: str | None) -> list[tuple[str, str]]:
		ejercito = _ejercito(s, i)
		return [("", tr("Todo el ejército"))] + [(u, f"{textos.nombre(s.contenido, 'unidades', u)}: {textos.cantidad(n)}") for u, n in sorted((ejercito.unidades if ejercito else {}).items())]

	return Vista("militar", tr("Fuerzas armadas"), [tr("Ejército"), tr("Lugar"), tr("Postura"), tr("Personal"), tr("Ataque"), tr("Defensa"), tr("Moral"), tr("Suministro")],
		lambda: [(f["id"], [f["nombre"], f["lugar"] or tr("en campaña"), tr(POSTURAS.get(f["postura"], f["postura"])), textos.cantidad(f["personal"]), textos.cantidad(f["ataque"]), textos.cantidad(f["defensa"]),
			textos.fraccion(f["moral"]), textos.fraccion(f["suministro"])]) for f in conflictos.fuerzas_de(s.mundo, s.jugador.id)], detalle, [
		Accion("reclutar", tr("Reclutar tropas"), tr("Recluta unidades en un asentamiento. Su gente sale de la población adulta y vuelve a ella al licenciarlas."), necesita_fila=False,
			disponible=lambda i: "" if conflictos.unidades_disponibles(s.mundo, s.jugador) else tr("Tu civilización no sabe todavía formar ninguna unidad."),
			campos=lambda i: [
				Campo("asentamiento", tr("Asentamiento"), "opcion", A.asentamientos_propios(s), ayuda=tr("Dónde se reclutan; pone la gente y los materiales.")),
				Campo("unidad", tr("Unidad"), "opcion", [(u["id"], tr(u["nombre"])) for u in conflictos.unidades_disponibles(s.mundo, s.jugador)], ayuda=tr("F1 sobre cada unidad dice su fuerza, su coste y lo que consume."),
					detalle=lambda valor, v: _detalle_unidad(s, valor)),
				Campo("cantidad", tr("Cantidad"), "entero", defecto=1, minimo=1, maximo=1000, ayuda=tr("Cuántas unidades.")),
				Campo("ejercito", tr("Ejército al que se suman"), "opcion", lambda v: [("", tr("Uno nuevo"))] + [(e.id, e.nombre) for e in conflictos.ejercitos_de(s.mundo, s.jugador.id) if e.lugar == v.get("asentamiento")],
					defecto="", obligatorio=False, ayuda=tr("Un ejército que ya esté en ese asentamiento, o uno nuevo.")),
			],
			orden=lambda i, v: {"tipo": "reclutar", "asentamiento": v.get("asentamiento", ""), "unidad": v.get("unidad", ""), "cantidad": int(v.get("cantidad") or 1), **({"ejercito": v["ejercito"]} if v.get("ejercito") else {})}),
		Accion("mover", tr("Mover"), tr("Marcha a un asentamiento tuyo o de un aliado que te dé acceso. Tarda según la distancia."),
			campos=lambda i: [Campo("destino", tr("Destino"), "opcion", _destinos_marcha(s), ayuda=tr("A dónde marcha el ejército."))],
			orden=lambda i, v: {"tipo": "mover_ejercito", "ejercito": i, "destino": v.get("destino", "")}),
		Accion("atacar", tr("Atacar"), tr("Lanza el ejército contra un asentamiento enemigo. Hay que estar en guerra con su dueño."),
			disponible=lambda i: "" if _objetivos_ataque(s) else tr("No estás en guerra con nadie, o no conoces ningún asentamiento enemigo."),
			campos=lambda i: [
				Campo("objetivo", tr("Objetivo"), "opcion", _objetivos_ataque(s), ayuda=tr("Asentamientos enemigos que conoces.")),
				Campo("tactica", tr("Dirigir yo la batalla, ronda a ronda"), "si_no", defecto=False,
					ayuda=tr("Si lo marcas, al llegar el ejército la batalla no se resuelve de golpe: cada turno eliges si sigues, cargas, resistes o te retiras, en Batallas que diriges. Si no lo marcas, la resuelve tu comandante y recibes el informe.")),
			],
			orden=lambda i, v: {"tipo": "atacar", "ejercito": i, "objetivo": v.get("objetivo", ""), **({"tactica": True} if v.get("tactica") else {})}),
		Accion("postura", tr("Cambiar la postura"), tr("Defender aguanta mejor, atacar golpea más y retirarse evita el combate si puede."),
			campos=lambda i: [Campo("postura", tr("Postura"), "opcion", [(p, tr(POSTURAS[p])) for p in conflictos.POSTURAS if p != "atacar" or getattr(_ejercito(s, i), "objetivo", "")],
				defecto=getattr(_ejercito(s, i), "postura", "defender"), ayuda=tr("Cómo se comporta al encontrarse con el enemigo. La postura de ataque se toma al dar la orden de atacar un objetivo."))],
			orden=lambda i, v: {"tipo": "fijar_postura", "ejercito": i, "postura": v.get("postura", "defender")}),
		Accion("retirarse", tr("Retirarse a casa"), tr("El ejército deja lo que hace y vuelve a su base."), orden=lambda i, v: {"tipo": "retirarse", "ejercito": i}),
		Accion("licenciar", tr("Licenciar tropas"), tr("Devuelve soldados a la vida civil en un asentamiento tuyo: su gente vuelve a la población."),
			campos=lambda i: [
				Campo("unidad", tr("Qué se licencia"), "opcion", unidades_del(i), defecto="", obligatorio=False, ayuda=tr("Una clase de unidad o el ejército entero.")),
				Campo("cantidad", tr("Cantidad (0, todas)"), "entero", defecto=0, minimo=0, maximo=100000, obligatorio=False, ayuda=tr("Cuántas unidades de esa clase; cero las licencia todas.")),
			],
			orden=lambda i, v: {"tipo": "licenciar", "ejercito": i, **({"unidad": v["unidad"]} if v.get("unidad") else {}), **({"cantidad": int(v["cantidad"])} if v.get("cantidad") else {})},
			confirmar=lambda i, v: tr("¿Licenciar estas tropas? Perderás su experiencia.")),
		Accion("fortificar", tr("Fortificar un asentamiento"), tr("Mejora las defensas de un asentamiento con materiales. Cada mejora cuesta lo que se dice al elegirlo."), necesita_fila=False,
			campos=lambda i: [Campo("asentamiento", tr("Asentamiento"), "opcion", A.asentamientos_propios(s), ayuda=tr("Dónde se levantan las defensas."),
				detalle=lambda valor, v: tr("Fortificación actual: {n}. La mejora cuesta {coste}.", n=textos.fraccion(getattr(s.partida.asentamientos.get(valor), "fortificacion", 0.0)), coste=A.recursos(s, conflictos.coste_fortificar(s.mundo, s.jugador))))],
			orden=lambda i, v: {"tipo": "fortificar", "asentamiento": v.get("asentamiento", "")}),
	], ayuda=tr("Tus ejércitos de tierra, mar y aire. Las naves espaciales están en la sección de espacio."),
		vacia=tr("No tienes ejércitos. Puedes reclutar con N, acciones generales; la guerra nunca es obligatoria para progresar."))


def _texto_batalla(s: Sesion, b: dict[str, Any]) -> str:
	"""Una batalla contada con lo que la decidió."""
	lineas = [tr("Turno {turno}, en {lugar}: {atacante} ataca a {defensor}. Resultado: {resultado}.", turno=b.get("turno", 0), lugar=A.nombre_lugar(s, b.get("lugar", "")),
		atacante=A.nombre_faccion(s, b.get("atacante", "")), defensor=A.nombre_faccion(s, b.get("defensor", "")), resultado=tr(RESULTADOS_BATALLA.get(b.get("resultado", ""), b.get("resultado", ""))))]
	lineas.append(tr("Fuerza del atacante {a}, del defensor {d}. Bajas: {ba} y {bd}.", a=textos.cantidad(float(b.get("fuerza_atacante", 0))), d=textos.cantidad(float(b.get("fuerza_defensor", 0))),
		ba=textos.cantidad(float(b.get("bajas_atacante", 0))), bd=textos.cantidad(float(b.get("bajas_defensor", 0)))))
	explicacion = A.faltan(b.get("explicacion", []))
	if explicacion:
		lineas.append(explicacion)
	for bando, clave in ((tr("A favor del atacante"), "factores_atacante"), (tr("A favor del defensor"), "factores_defensor")):
		factores = ", ".join(f"{tr(str(n))} {tr('por')} {float(v):.2f}".replace(".", ",") for n, v in b.get(clave, []))
		if factores:
			lineas.append(f"{bando}: {factores}.")
	return "\n".join(lineas)


def _vista_guerras(s: Sesion) -> Vista:
	def detalle(i: str) -> str:
		datos = conflictos.informe_conflicto(s.mundo, i)
		if not datos:
			return tr("Esa guerra no existe.")
		lineas = [tr("{nombre}. Agresores: {a}. Defensores: {d}.", nombre=datos["nombre"], a=", ".join(datos["agresores"]), d=", ".join(datos["defensores"])),
			tr("Objetivo del agresor: {o}. Empezó en el turno {t}.", o=tr(OBJETIVOS_GUERRA.get(datos["objetivo"], datos["objetivo"])).lower(), t=datos["inicio_turno"])]
		if datos.get("civil"):
			lineas.append(tr("Es una guerra civil."))
		lineas.append(tr("Marcha de la guerra: {p} (positivo favorece al agresor).", p=A.puntos(float(datos.get("puntuacion", 0.0)))))
		lineas.append(tr("Cansancio de guerra: {lista}.", lista=", ".join(f"{n} {textos.fraccion(v)}" for n, v in datos["cansancio"].items()) or tr("ninguno")))
		lineas.append(tr("Bajas: {lista}.", lista=", ".join(f"{n} {textos.cantidad(v)}" for n, v in datos["bajas"].items()) or tr("ninguna")))
		for ocupado in datos.get("ocupados", []):
			lineas.append(tr("{lugar}, que era de {de}, está ahora en manos de {ahora}.", lugar=ocupado["lugar"], de=ocupado["de"], ahora=ocupado["ahora"]))
		if datos.get("resultado"):
			lineas.append(tr("Terminó: {r}.", r=textos.clave_legible(datos["resultado"])))
		if datos.get("batallas"):
			lineas.append(tr("Batallas, de la más reciente a la más antigua:"))
			lineas.extend(_texto_batalla(s, b) for b in reversed(datos["batallas"][-10:]))
		else:
			lineas.append(tr("Todavía no ha habido batallas."))
		return "\n".join(lineas)

	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for c in conflictos.guerras_de(s.mundo, s.jugador.id):
			datos = conflictos.informe_conflicto(s.mundo, c.id)
			resultado.append((c.id, [datos["nombre"], tr(OBJETIVOS_GUERRA.get(c.objetivo, c.objetivo)), str(c.inicio_turno), A.puntos(float(datos.get("puntuacion", 0.0))), str(len(datos.get("batallas", [])))]))
		return resultado

	return Vista("guerras", tr("Guerras en curso"), [tr("Guerra"), tr("Objetivo"), tr("Desde el turno"), tr("Marcha"), tr("Batallas")], filas, detalle, [
		Accion("rendirse", tr("Rendirse"), tr("Capitulas: el vencedor impone su objetivo y la guerra termina. Cuesta legitimidad, pero tu civilización sigue."),
			disponible=lambda i: "" if (c := s.partida.conflictos.get(i or "")) and s.jugador.id in (c.agresor, c.defensor) else tr("No diriges tú esta guerra: solo participas como aliado."),
			orden=lambda i, v: {"tipo": "rendirse", "conflicto": i},
			confirmar=lambda i, v: tr("¿Rendirte en esta guerra? El vencedor impondrá su objetivo.")),
	], ayuda=tr("Las guerras en las que participas, con sus batallas explicadas factor a factor. La paz se propone desde la tabla de relaciones."),
		vacia=tr("Estás en paz con todo el mundo."))


# --- Batallas dirigidas ronda a ronda ------------------------------------------------------------

def batallas_pendientes(s: Sesion) -> list[dict[str, Any]]:
	"""Batallas que diriges tú y que esperan tu decisión para la ronda de este turno."""
	if s.partida is None or s.jugador is None:
		return []
	return [b for b in conflictos.batalla_en_curso(s.mundo, s.jugador.id) if not b.get("ya_decidida_este_turno")]


def _batalla(s: Sesion, identificador: str | None) -> dict[str, Any]:
	return conflictos.estado_batalla(s.mundo, identificador or "") if identificador else {}


def _texto_ronda(ronda: dict[str, Any]) -> str:
	"""Una ronda ya combatida, contada desde tu lado (tú eres quien ataca)."""
	texto = tr("Ronda {n}: tú decides {tuya} y el enemigo {suya}. Tu fuerza era {fa} y la suya {fd}; tu moral {ma} y la suya {md}.", n=ronda.get("ronda", 0),
		tuya=tr(POSTURAS_RONDA.get(str(ronda.get("atacante", "seguir")), str(ronda.get("atacante", "")))).lower(),
		suya=tr(POSTURAS_RONDA.get(str(ronda.get("defensor", "seguir")), str(ronda.get("defensor", "")))).lower(),
		fa=textos.cantidad(float(ronda.get("fuerza_atacante", 0.0))), fd=textos.cantidad(float(ronda.get("fuerza_defensor", 0.0))),
		ma=textos.fraccion(float(ronda.get("moral_atacante", 0.0))), md=textos.fraccion(float(ronda.get("moral_defensor", 0.0))))
	if "bajas_atacante" in ronda:
		texto += " " + tr("Pierdes un {propias} por ciento de tus fuerzas y el enemigo un {ajenas} por ciento.", propias=round(float(ronda["bajas_atacante"]) * 100), ajenas=round(float(ronda.get("bajas_defensor", 0.0)) * 100))
	if ronda.get("decidida_por") == "automatico":
		texto += " " + tr("Esta ronda la decidió tu comandante, porque pasó el turno sin que eligieras.")
	return texto


def _detalle_batalla(s: Sesion, identificador: str) -> str:
	b = _batalla(s, identificador)
	if not b:
		return tr("Esa batalla ya no está en el recuerdo.")
	lineas = [tr("Batalla de {lugar}. La dirige {ejercito}. Ronda {n} de {max}.", lugar=b.get("nombre_lugar") or tr("un lugar perdido"), ejercito=b.get("nombre_ejercito") or tr("un ejército disuelto"), n=b.get("ronda", 0), max=b.get("max", 0))]
	if b.get("abierta"):
		if "fuerza_propia" in b:
			lineas.append(tr("Ahora mismo: tu fuerza es {propia}, tu moral {moral} y tu suministro {suministro}. La fuerza enemiga se estima en unos {ajena}; es lo que se ve en el campo, no una cifra exacta. Fortificación del lugar: {fort}.",
				propia=textos.cantidad(float(b["fuerza_propia"])), moral=textos.fraccion(float(b.get("moral_propia", 0.0))), suministro=textos.fraccion(float(b.get("suministro_propio", 0.0))),
				ajena=textos.cantidad(float(b.get("fuerza_enemiga_estimada", 0.0))), fort=textos.fraccion(float(b.get("fortificacion", 0.0)))))
		if b.get("ya_decidida_este_turno"):
			lineas.append(tr("Ya se ha combatido la ronda de este turno. La siguiente se decide el turno que viene."))
		else:
			lineas.append(tr("Espera tu decisión para la ronda de este turno. Si pasas el turno sin decidir, decidirá tu comandante."))
	else:
		lineas.append(tr("Ha terminado: {resultado}.", resultado=tr(RESULTADOS_BATALLA.get(b.get("resultado", ""), b.get("resultado", "") or "interrumpida"))))
	if b.get("rondas"):
		lineas.append(tr("Rondas combatidas:"))
		lineas.extend(_texto_ronda(r) for r in b["rondas"])
	else:
		lineas.append(tr("Todavía no se ha combatido ninguna ronda."))
	explicacion = A.faltan(b.get("explicacion", []))
	if explicacion:
		lineas.append(explicacion)
	return "\n".join(lineas)


def _previa_ronda(s: Sesion, identificador: str | None, valores: dict[str, Any]) -> str:
	"""Qué cabe esperar de la ronda con la postura elegida, con lo que se ve en el campo."""
	b = _batalla(s, identificador)
	postura = str(valores.get("postura", "seguir"))
	if not b or "fuerza_propia" not in b:
		return tr(DETALLE_POSTURA_RONDA.get(postura, ""))
	propia, ajena = float(b["fuerza_propia"]), float(b.get("fuerza_enemiga_estimada", 0.0))
	if ajena <= 0:
		balance = tr("No se ve resistencia organizada.")
	elif propia >= ajena * 1.5:
		balance = tr("Vas con clara ventaja.")
	elif propia >= ajena * 0.9:
		balance = tr("Las fuerzas están igualadas.")
	else:
		balance = tr("El enemigo parece más fuerte que tú.")
	return tr(DETALLE_POSTURA_RONDA.get(postura, "")) + " " + balance + " " + tr("Quedan {n} rondas como mucho.", n=max(0, int(b.get("max", 0)) - int(b.get("ronda", 0))))


def _vista_batallas(s: Sesion) -> Vista:
	def todas() -> list[dict[str, Any]]:
		guardadas = s.partida.banderas.get("batallas", {})
		lista = [conflictos.estado_batalla(s.mundo, i) for i in sorted(guardadas) if guardadas[i].get("faccion") == s.jugador.id]
		return sorted((b for b in lista if b), key=lambda b: (not b.get("abierta"), b["id"]))

	def estado(b: dict[str, Any]) -> str:
		if not b.get("abierta"):
			return tr("terminada")
		return tr("ronda combatida este turno") if b.get("ya_decidida_este_turno") else tr("espera tu decisión")

	def no_se_puede(i: str | None) -> str:
		b = _batalla(s, i)
		if not b or not b.get("abierta"):
			return tr("Esa batalla ya ha terminado.")
		if b.get("ya_decidida_este_turno"):
			return tr("Ya se ha combatido una ronda este turno. La siguiente será el turno que viene.")
		return ""

	return Vista("batallas", tr("Batallas que diriges"), [tr("Batalla"), tr("Ejército"), tr("Ronda"), tr("Estado")],
		lambda: [(b["id"], [tr("Batalla de {lugar}", lugar=b.get("nombre_lugar") or tr("un lugar perdido")), b.get("nombre_ejercito", ""), tr("{n} de {max}", n=b.get("ronda", 0), max=b.get("max", 0)), estado(b)]) for b in todas()],
		lambda i: _detalle_batalla(s, i), [
		Accion("decidir_ronda", tr("Decidir la ronda"), tr("Elige cómo combate tu ejército esta ronda. Se combate una ronda por turno; F1 sobre cada postura dice qué supone."),
			disponible=no_se_puede,
			campos=lambda i: [Campo("postura", tr("Cómo combatir esta ronda"), "opcion", [(p, tr(POSTURAS_RONDA.get(p, p))) for p in conflictos.POSTURAS_RONDA], defecto="seguir",
				ayuda=tr("Seguir, cargar, resistir o retirarse. La explicación de cada una se oye al recorrerlas."),
				detalle=lambda valor, v: tr(DETALLE_POSTURA_RONDA.get(str(valor), "")))],
			orden=lambda i, v: {"tipo": "decidir_ronda", "batalla": i, "postura": v.get("postura", "seguir")},
			previa=lambda i, v: _previa_ronda(s, i, v)),
	], ayuda=tr("Las batallas que has pedido dirigir tú al dar la orden de atacar. Cada turno se combate una ronda con la postura que elijas; si no eliges, decide tu comandante. La guerra nunca es obligatoria para progresar."),
		vacia=tr("No diriges ninguna batalla. Al dar la orden de atacar puedes marcar que quieres dirigirla tú, ronda a ronda."))


# --- Automatización ------------------------------------------------------------------------------

def _politica(s: Sesion, identificador: str | None) -> E.Politica | None:
	return s.jugador.politicas.get(identificador or "")


def _campos_politica(s: Sesion, actual: E.Politica | None) -> list[Campo]:
	"""Campos comunes para crear y editar una política."""
	return [
		Campo("nombre", tr("Nombre"), "texto", defecto=actual.nombre if actual else tr("Nueva política"), ayuda=tr("Para reconocerla en las listas.")),
		Campo("ambito", tr("Qué automatiza"), "opcion", [(a, tr(AMBITOS[a])) for a in automatizacion.AMBITOS], defecto=actual.ambito if actual else "asentamiento",
			ayuda=tr("Cada política automatiza una sola cosa, y son independientes entre sí.")),
		Campo("objetivos", tr("Objetivos"), "multiple", [(o, tr(OBJETIVOS_POLITICA[o])) for o in automatizacion.OBJETIVOS], defecto=list(actual.objetivos) if actual else ["crecimiento"], obligatorio=False,
			ayuda=tr("Lo que debe buscar al decidir.")),
		Campo("permisos", tr("Permisos"), "multiple", [(p, tr(PERMISOS[p])) for p in automatizacion.PERMISOS], defecto=[p for p, v in (actual.permisos if actual else {}).items() if v], obligatorio=False,
			ayuda=tr("Solo hará lo que marques aquí. Una política nace sin ningún permiso y se le pueden retirar cuando quieras.")),
		Campo("presupuesto", tr("Presupuesto por turno"), "decimal", defecto=actual.presupuesto if actual else 50.0, minimo=0, paso=10, ayuda=tr("Tope de gasto por turno. Nunca lo supera.")),
	]


def _valores_politica(v: dict[str, Any]) -> dict[str, Any]:
	marcados = set(v.get("permisos") or [])
	return {"nombre": v.get("nombre", ""), "ambito": v.get("ambito", "asentamiento"), "objetivos": list(v.get("objetivos") or []),
		"permisos": {p: p in marcados for p in automatizacion.PERMISOS}, "presupuesto": float(v.get("presupuesto") or 0)}


def _texto_accion_prevista(s: Sesion, a: dict[str, Any]) -> str:
	orden = a.get("orden", {})
	donde = A.nombre_lugar(s, str(orden.get("asentamiento", ""))) if orden.get("asentamiento") else ""
	texto = tr("{accion}{donde}: {motivo} Coste {coste}.", accion=textos.clave_legible(str(orden.get("tipo", ""))).capitalize(), donde=tr(" en {lugar}", lugar=donde) if donde else "",
		motivo=textos.rellenar(a.get("motivo", ""), a.get("huecos")), coste=textos.cantidad(float(a.get("coste", 0))))
	if a.get("bloqueo"):
		texto += " " + tr("No lo hará: {motivo}.", motivo=tr(BLOQUEOS.get(a["bloqueo"], a["bloqueo"])))
	return texto


def _prevision(s: Sesion, i: str | None) -> Documento:
	politica = _politica(s, i)
	if politica is None:
		return Documento(tr("Vista previa"), tr("Esa política no existe."))
	acciones = automatizacion.prever(s.mundo, politica, s.jugador)
	texto = "\n".join(_texto_accion_prevista(s, a) for a in acciones) or tr("Ahora mismo no haría nada: no tiene asentamientos asignados, o no ve nada que merezca la pena con sus permisos y su presupuesto.")
	return Documento(tr("Lo que haría ahora {nombre}", nombre=politica.nombre), tr("Vista previa: nada de esto se ha ejecutado.") + "\n" + texto)


def _historial(s: Sesion, i: str | None) -> Documento:
	politica = _politica(s, i)
	apuntes = automatizacion.historial_politica(s.mundo, s.jugador.id, i or "")
	lineas = []
	for apunte in apuntes:
		resultado = textos.rellenar(apunte.get("respuesta", ""), apunte.get("respuesta_huecos"))
		lineas.append(tr("Turno {turno}: {accion}. Motivo: {motivo} Coste {coste}. {resultado}", turno=apunte.get("turno", 0), accion=textos.clave_legible(str(apunte.get("orden", {}).get("tipo", ""))),
			motivo=textos.rellenar(apunte.get("motivo", ""), apunte.get("huecos")), coste=textos.cantidad(float(apunte.get("coste", 0))), resultado=resultado if apunte.get("ok") else tr("No salió: {r}", r=resultado)))
	return Documento(tr("Historial de {nombre}", nombre=politica.nombre if politica else ""), "\n".join(lineas) or tr("Todavía no ha tomado ninguna decisión."))


def _destinos_gobernador(s: Sesion) -> list[tuple[str, str]]:
	opciones = [(f"a:{i}", nombre) for i, nombre in A.asentamientos_propios(s)]
	opciones += [(f"s:{sector}", tr("Sector {sector}: {lugares}", sector=sector, lugares=", ".join(nombres))) for sector, nombres in sorted(automatizacion.sectores_de(s.mundo, s.jugador.id).items())]
	return opciones


def _orden_asignar(politica: str, destino: str) -> dict[str, Any]:
	clase, _sep, identificador = destino.partition(":")
	return {"tipo": "asignar_gobernador", "politica": politica, ("sector" if clase == "s" else "asentamiento"): identificador}


def _vista_automatizacion(s: Sesion) -> Vista:
	def detalle(i: str) -> str:
		p = next((x for x in automatizacion.politicas_de(s.mundo, s.jugador.id) if x["id"] == i), None)
		if p is None:
			return tr("Esa política no existe.")
		return "\n".join([
			tr("{nombre}: {ambito}. {estado}.", nombre=p["nombre"], ambito=tr(AMBITOS.get(p["ambito"], p["ambito"])).lower(), estado=tr("Encendida") if p["activa"] else tr("Apagada")),
			tr("Objetivos: {lista}.", lista=", ".join(tr(OBJETIVOS_POLITICA.get(o, o)) for o in p["objetivos"]) or tr("ninguno")),
			tr("Permisos: {lista}.", lista=", ".join(tr(PERMISOS.get(x, x)) for x in p["permisos"]) or tr("ninguno: así no hará nada")),
			tr("Presupuesto por turno {pres}; gastado este turno {gas}.", pres=textos.cantidad(p["presupuesto"]), gas=textos.cantidad(p["gastado"])),
			tr("Gobierna: {lista}.", lista=", ".join(str(a) for a in p["asentamientos"]) or tr("nada todavía")),
			tr("Excepciones que no toca: {lista}.", lista=", ".join(str(e) for e in p["excepciones"]) or tr("ninguna")),
			tr("Regla: lo que ordenas tú a mano manda siempre; la política no lo deshace ni lo contradice."),
		])

	con_gobernador = lambda: [(a.id, a.nombre) for a in s.partida.asentamientos_de(s.jugador.id) if a.gobernador]  # noqa: E731

	return Vista("automatizacion", tr("Automatización y gobernadores"), [tr("Política"), tr("Automatiza"), tr("Estado"), tr("Presupuesto"), tr("Gobierna")],
		lambda: [(p["id"], [p["nombre"], tr(AMBITOS.get(p["ambito"], p["ambito"])), tr("encendida") if p["activa"] else tr("apagada"), textos.cantidad(p["presupuesto"]), str(len(p["asentamientos"]))])
			for p in automatizacion.politicas_de(s.mundo, s.jugador.id)], detalle, [
		Accion("previa", tr("Ver qué haría ahora"), tr("Vista previa de sus próximas acciones con su motivo, sin ejecutar nada."), abrir=lambda i: _prevision(s, i)),
		Accion("crear", tr("Crear una política"), tr("Crea una automatización nueva con sus objetivos, permisos y presupuesto. Nace sin hacer nada hasta que le des permisos y la asignes."), necesita_fila=False,
			campos=lambda i: _campos_politica(s, None), orden=lambda i, v: {"tipo": "crear_politica", **_valores_politica(v)}),
		Accion("editar", tr("Editar"), tr("Cambia objetivos, permisos, presupuesto o enciéndela y apágala."),
			campos=lambda i: _campos_politica(s, _politica(s, i)) + [Campo("activa", tr("Encendida"), "si_no", defecto=getattr(_politica(s, i), "activa", True), ayuda=tr("Apagada no hace nada, pero conserva su configuración."))],
			orden=lambda i, v: {"tipo": "editar_politica", "politica": i, **_valores_politica(v), "activa": bool(v.get("activa", True))}),
		Accion("asignar", tr("Asignarla como gobernador"), tr("Pone un asentamiento o un sector entero bajo esta política."),
			campos=lambda i: [Campo("destino", tr("Asentamiento o sector"), "opcion", _destinos_gobernador(s), ayuda=tr("Lo que gobernará."))],
			orden=lambda i, v: _orden_asignar(i or "", v.get("destino", ""))),
		Accion("retirar", tr("Retirar un gobernador"), tr("Devuelve un asentamiento a tu mando directo."), necesita_fila=False,
			disponible=lambda i: "" if con_gobernador() else tr("Ningún asentamiento tiene gobernador."),
			campos=lambda i: [Campo("asentamiento", tr("Asentamiento"), "opcion", con_gobernador(), ayuda=tr("El que vuelve a tu mando."))],
			orden=lambda i, v: {"tipo": "asignar_gobernador", "politica": "", "asentamiento": v.get("asentamiento", "")}),
		Accion("historial", tr("Historial de decisiones"), tr("Lo que ha hecho, cuándo, por qué y cuánto costó."), abrir=lambda i: _historial(s, i)),
		Accion("revocar", tr("Revocar"), tr("Le quita todo lo que gobierna y la apaga; con «borrar» desaparece del todo."),
			campos=lambda i: [Campo("borrar", tr("Borrarla del todo"), "si_no", defecto=False, ayuda=tr("Si no, queda apagada y se puede volver a usar."))],
			orden=lambda i, v: {"tipo": "revocar_politica", "politica": i, "borrar": bool(v.get("borrar"))},
			confirmar=lambda i, v: tr("¿Revocar esta política? Sus asentamientos vuelven a tu mando directo.")),
		Accion("sector", tr("Agrupar asentamientos en un sector"), tr("Un sector es un grupo de asentamientos que se puede dar entero a un gobernador."), necesita_fila=False,
			campos=lambda i: [
				Campo("sector", tr("Nombre del sector"), "texto", ayuda=tr("Vacío los saca de su sector."), obligatorio=False),
				Campo("asentamientos", tr("Asentamientos"), "multiple", A.asentamientos_propios(s), ayuda=tr("Los que forman el sector.")),
			],
			orden=lambda i, v: {"tipo": "fijar_sector", "sector": v.get("sector", ""), "asentamientos": list(v.get("asentamientos") or [])}),
	], ayuda=tr("Delega lo que no quieras llevar a mano. Cada política tiene límite de gasto, permisos que puedes retirar, vista previa e historial."),
		vacia=tr("No has creado ninguna política. Con N, acciones generales, puedes crear la primera."))


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando para diplomacia, ejército y automatización."""
	def n_propuestas() -> str:
		n = len(diplomacia.propuestas_pendientes(s.mundo, s.jugador.id)) if s.jugador else 0
		return tr("{n} pendientes", n=n) if n else ""

	def n_guerras() -> str:
		n = len(conflictos.guerras_de(s.mundo, s.jugador.id)) if s.jugador else 0
		return tr("{n} en curso", n=n) if n else tr("en paz")

	def n_batallas() -> str:
		pendientes = len(batallas_pendientes(s))
		if pendientes:
			return tr("{n} esperan tu decisión", n=pendientes)
		abiertas = len(conflictos.batalla_en_curso(s.mundo, s.jugador.id)) if s.jugador else 0
		return tr("{n} en curso", n=abiertas) if abiertas else ""

	return [
		Seccion("diplomacia", tr("Diplomacia"), lambda: _vista_diplomacia(s), tr("Relaciones, acuerdos, ayuda, sanciones y declaraciones de guerra."), era_minima="primitiva",
			estado=lambda: tr("{n} civilizaciones conocidas", n=len(A.conocidas(s))) if s.jugador else ""),
		Seccion("propuestas", tr("Propuestas recibidas"), lambda: _vista_propuestas(s), tr("Lo que te proponen otras civilizaciones y espera respuesta."), era_minima="primitiva", estado=n_propuestas),
		Seccion("tratados", tr("Tratados"), lambda: _vista_tratados(s), tr("Tus acuerdos, vigentes y pasados."), era_minima="primitiva"),
		Seccion("militar", tr("Fuerzas armadas"), lambda: _vista_militar(s), tr("Ejércitos: reclutar, mover, atacar, fortificar."), era_minima="primitiva"),
		Seccion("guerras", tr("Guerras"), lambda: _vista_guerras(s), tr("Guerras en curso con sus informes de batalla explicados."), era_minima="primitiva", estado=n_guerras),
		Seccion("batallas", tr("Batallas que diriges"), lambda: _vista_batallas(s), tr("Las batallas que has pedido dirigir ronda a ronda: su estado y la decisión de cada turno."), era_minima="primitiva", estado=n_batallas),
		Seccion("automatizacion", tr("Automatización"), lambda: _vista_automatizacion(s), tr("Gobernadores y políticas automáticas, con vista previa e historial."), era_minima="primitiva"),
	]
