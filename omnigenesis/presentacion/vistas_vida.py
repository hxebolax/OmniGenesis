"""Pantallas de la vida: el linaje y sus rasgos, los hábitats, el ecosistema y la ecología.

En la fase biológica son el juego entero: elegir la cuna de la vida, orientar los rasgos del
linaje, migrar, asociarse con otros linajes y vigilar las amenazas. En la fase social quedan
como la pantalla de ecología: salud de cada región, restauración, protección y terraformación.

Todo se explica con causas: por qué un rasgo no se puede adoptar, por qué el linaje prospera o
mengua en un hábitat, qué está dañando una región.
"""

from __future__ import annotations

from typing import Any

from ..nucleo import universo
from ..nucleo.i18n import numero, tr
from ..nucleo.sistemas import biologia, ecologia
from . import textos
from .modelo import Accion, Campo, Documento, Seccion, Vista
from .sesion import Sesion

# Órdenes del núcleo que estas pantallas permiten dar (lo comprueban las pruebas).
ORDENES_CUBIERTAS = ("elegir_cuna", "adoptar_rasgo", "perder_rasgo", "migrar", "simbiosis", "especializar", "continuar_con_descendiente",
	"terraformar", "restaurar_habitat", "proteger_habitat")

FUENTES = (("quimica", "Energía química de las rocas y las fumarolas"), ("luz", "Luz de la estrella"), ("calor", "Calor del interior del mundo"))
AMENAZAS = {"impacto": "impacto de un asteroide", "glaciacion": "glaciación", "vulcanismo": "vulcanismo masivo", "oxigenacion": "oxigenación de la atmósfera"}
MEDIOS = {"acuatico": "acuático", "terrestre": "terrestre", "aereo": "aéreo", "subterraneo": "subterráneo"}


def _bio(s: Sesion):
	"""Biosfera del mundo natal, o ``None``."""
	return s.partida.biosfera_natal() if s.partida else None


def _linaje(s: Sesion):
	"""Linaje del jugador, o ``None`` si aún no hay vida propia."""
	bio = _bio(s)
	return bio.linajes.get(s.partida.linaje_jugador) if bio else None


def _sin_linaje(s: Sesion) -> str:
	"""Motivo por el que aún no se puede actuar sobre el linaje."""
	if _linaje(s) is not None:
		return ""
	if s.partida and "extincion" in s.partida.decisiones_pendientes:
		return tr("Tu linaje se ha extinguido. Elige un descendiente con el que continuar en la pantalla del ecosistema.")
	return tr("Todavía no hay vida propia. Elige primero una cuna para la vida en la pantalla de hábitats y pasa turnos hasta que aparezcan los primeros replicadores.")


def _pct(valor: float) -> str:
	return textos.fraccion(valor)


# --- Rasgos del linaje ------------------------------------------------------------------

def _rasgo(s: Sesion, identificador: str) -> dict[str, Any] | None:
	for rasgo in biologia.rasgos_disponibles(s.mundo):
		if rasgo["id"] == identificador:
			return rasgo
	return None


def _estado_rasgo(rasgo: dict[str, Any]) -> str:
	if rasgo["nivel"] >= rasgo["nivel_max"]:
		return tr("al máximo")
	if rasgo["disponible"]:
		return tr("se puede adoptar")
	return tr("falta algo")


def _detalle_rasgo(s: Sesion, identificador: str) -> str:
	rasgo = _rasgo(s, identificador)
	if rasgo is None:
		return tr("Ese rasgo ya no existe.")
	partes = [tr("{nombre}. Nivel {nivel} de {maximo}.", nombre=tr(rasgo["nombre"]), nivel=rasgo["nivel"], maximo=rasgo["nivel_max"])]
	if rasgo["descripcion"]:
		partes.append(tr(rasgo["descripcion"]))
	partes.append(tr("Subirlo un nivel cuesta {coste} de variación genética y {energia} de energía por turno mientras lo tengas.",
		coste=textos.cantidad(rasgo["coste"]), energia=textos.cantidad(rasgo["coste_energia"])))
	partes.append(tr("Efectos por nivel: {efectos}.", efectos=textos.efectos(rasgo["efectos"])))
	if rasgo["nivel"] >= rasgo["nivel_max"]:
		partes.append(tr("Ya está en su nivel máximo."))
	elif rasgo["motivos"]:
		partes.append(tr("No se puede adoptar ahora:"))
		partes.append(textos.frases(rasgo["motivos"]))
	else:
		partes.append(tr("Se puede adoptar ahora."))
	return "\n".join(partes)


def _no_adoptar(s: Sesion, identificador: str | None) -> str:
	falta = _sin_linaje(s)
	if falta:
		return falta
	rasgo = _rasgo(s, identificador or "")
	if rasgo is None:
		return tr("Elige un rasgo.")
	if rasgo["nivel"] >= rasgo["nivel_max"]:
		return tr("{nombre} ya está en su nivel máximo.", nombre=tr(rasgo["nombre"]))
	if not rasgo["disponible"]:
		return textos.frases(rasgo["motivos"])
	return ""


def _no_perder(s: Sesion, identificador: str | None) -> str:
	falta = _sin_linaje(s)
	if falta:
		return falta
	rasgo = _rasgo(s, identificador or "")
	if rasgo is None or rasgo["nivel"] <= 0:
		return tr("Tu linaje no tiene ese rasgo.")
	return ""


def _resumen_linaje(s: Sesion) -> str:
	"""Ficha completa del linaje del jugador."""
	falta = _sin_linaje(s)
	if falta:
		return falta
	ficha = biologia.resumen_linaje(s.mundo)
	partes = [tr("{nombre}. Población total: {poblacion}. Variación genética disponible: {variacion}. Generación {generacion}.", nombre=ficha["nombre"],
		poblacion=textos.cantidad(ficha["poblacion_total"]), variacion=textos.cantidad(ficha["variacion"]), generacion=ficha["generacion"])]
	partes.append(tr("Forma de vida: {gremio}.", gremio=tr(ficha["gremio"])))
	mente = ficha["mente"]
	partes.append(tr("Capacidades de la mente: cognición {c}, socialidad {s}, manipulación {m}, comunicación {k}.", c=textos.cantidad(mente["cognicion"]),
		s=textos.cantidad(mente["socialidad"]), m=textos.cantidad(mente["manipulacion"]), k=textos.cantidad(mente["comunicacion"])))
	for lugar in ficha["poblacion"]:
		partes.append(tr("En {lugar}: {poblacion} de población, aptitud del {aptitud}.", lugar=lugar["nombre"], poblacion=textos.cantidad(lugar["poblacion"]), aptitud=_pct(lugar["aptitud"])))
	if ficha["rasgos"]:
		partes.append(tr("Rasgos: {lista}.", lista=", ".join(tr("{nombre} nivel {nivel}", nombre=tr(r["nombre"]), nivel=r["nivel"]) for r in ficha["rasgos"])))
	if ficha["simbiontes"]:
		partes.append(tr("Vive en simbiosis con: {lista}.", lista=", ".join(x["nombre"] for x in ficha["simbiontes"])))
	if ficha["especializacion"]:
		partes.append(tr("Está especializado en: {habitat}.", habitat=_nombre_habitat_o_tipo(s, ficha["especializacion"])))
	else:
		partes.append(tr("Es generalista: no está especializado en ningún hábitat."))
	return "\n".join(partes)


def _nombre_habitat_o_tipo(s: Sesion, clave: str) -> str:
	bio = _bio(s)
	if bio and clave in bio.habitats:
		return bio.habitats[clave].nombre
	return textos.nombre(s.contenido, "habitats", clave)


def _campos_especializar(s: Sesion) -> list[Campo]:
	bio = _bio(s)
	tipos = sorted({h.tipo for h in bio.habitats.values()}) if bio else []
	opciones = [("", tr("Ninguno: volver a ser generalista"))] + [(t, textos.nombre(s.contenido, "habitats", t)) for t in tipos]
	return [Campo("habitat", tr("Tipo de hábitat"), "opcion", opciones, obligatorio=False,
		ayuda=tr("Un linaje especializado rinde más en ese tipo de hábitat y menos en los demás. Elige ninguno para volver a ser generalista."),
		detalle=lambda valor, _v: textos.descripcion(s.contenido, "habitats", valor) if valor else tr("Sin especialización: el mismo rendimiento en todas partes."))]


def _otros_vivos(s: Sesion) -> list[tuple[str, str]]:
	bio = _bio(s)
	if bio is None:
		return []
	propio = s.partida.linaje_jugador
	return [(i, tr("{nombre}, {gremio}", nombre=lin.nombre, gremio=tr(biologia.gremio(biologia.efectos(s.mundo, lin)))))
		for i, lin in sorted(bio.linajes.items()) if i != propio and lin.extinto_turno < 0]


def _campos_simbiosis(s: Sesion, fijo: str | None = None) -> list[Campo]:
	campos = []
	if fijo is None:
		campos.append(Campo("con", tr("Linaje con el que asociarse"), "opcion", _otros_vivos(s), ayuda=tr("Solo sirven linajes vivos que compartan algún hábitat contigo."),
			detalle=lambda valor, _v: _detalle_linaje(s, valor)))
	campos.append(Campo("integrar", tr("Integrarlo para siempre dentro de tu linaje"), "si_no", defecto=False,
		ayuda=tr("Sin marcar, los dos linajes se ayudan y siguen siendo distintos. Marcado, el otro linaje pasa a formar parte del tuyo y no se puede deshacer.")))
	return campos


def vista_rasgos(s: Sesion) -> Vista:
	"""Rasgos del linaje: lo que tiene, lo que puede adoptar y lo que le falta para el resto."""
	def filas() -> list[tuple[str, list[str]]]:
		if _linaje(s) is None:
			return []
		return [(r["id"], [tr(r["nombre"]), tr("{n} de {m}", n=r["nivel"], m=r["nivel_max"]), textos.cantidad(r["coste"]), _estado_rasgo(r), tr("etapa {n}", n=r["etapa"]), textos.clave_legible(r["grupo"])])
			for r in biologia.rasgos_disponibles(s.mundo)]

	acciones = [
		Accion("adoptar", tr("Adoptar o mejorar el rasgo"), tr("Gasta variación genética en subir este rasgo un nivel. Cada nivel cuesta energía todos los turnos."),
			disponible=lambda i: _no_adoptar(s, i), orden=lambda i, _v: {"tipo": "adoptar_rasgo", "rasgo": i}),
		Accion("perder", tr("Perder un nivel del rasgo"), tr("Baja el rasgo un nivel para ahorrar la energía que cuesta mantenerlo. La variación gastada no se recupera."),
			disponible=lambda i: _no_perder(s, i), orden=lambda i, _v: {"tipo": "perder_rasgo", "rasgo": i},
			confirmar=lambda i, _v: tr("¿Perder un nivel de {rasgo}? La variación que costó no se recupera.", rasgo=textos.nombre(s.contenido, "rasgos", i or ""))),
		Accion("ficha", tr("Ficha del linaje"), tr("Población por hábitat, rasgos, variación disponible y capacidades de la mente."), necesita_fila=False,
			abrir=lambda _i: Documento(tr("Tu linaje"), _resumen_linaje(s))),
		Accion("especializar", tr("Especializar el linaje"), tr("Hace que el linaje rinda más en un tipo de hábitat a costa de los demás, o lo devuelve a generalista."), necesita_fila=False,
			disponible=lambda _i: _sin_linaje(s), campos=lambda _i: _campos_especializar(s), orden=lambda _i, v: {"tipo": "especializar", "habitat": v.get("habitat") or ""}),
		Accion("simbiosis", tr("Simbiosis con otro linaje"), tr("Se asocia con otro linaje vivo para ayudarse, o lo integra para siempre."), necesita_fila=False,
			disponible=lambda _i: _sin_linaje(s) or ("" if _otros_vivos(s) else tr("No hay ningún otro linaje vivo con el que asociarse.")),
			campos=lambda _i: _campos_simbiosis(s), orden=lambda _i, v: {"tipo": "simbiosis", "con": v["con"], "integrar": bool(v.get("integrar"))},
			confirmar=lambda _i, v: tr("Integrar otro linaje es para siempre. ¿Seguro?") if v.get("integrar") else ""),
	]
	return Vista("rasgos", tr("Rasgos de tu linaje"), [tr("Rasgo"), tr("Nivel"), tr("Coste"), tr("Estado"), tr("Etapa"), tr("Grupo")], filas, lambda i: _detalle_rasgo(s, i), acciones,
		ayuda=tr("Cada rasgo da capacidades y cuesta energía. Tu linaje acumula variación genética cada turno según su población, y la gastas aquí. La explicación de cada rasgo dice qué le falta para poder adoptarlo."),
		vacia=_sin_linaje(s), resumen=lambda: _resumen_linaje(s))


# --- Hábitats -----------------------------------------------------------------------------

def _detalle_habitat(s: Sesion, region: str) -> str:
	bio = _bio(s)
	habitat = bio.habitats.get(region) if bio else None
	if habitat is None:
		return tr("Esa región ya no existe.")
	partes = [tr("{nombre}: {tipo}, medio {medio}.", nombre=habitat.nombre, tipo=textos.nombre(s.contenido, "habitats", habitat.tipo), medio=tr(MEDIOS.get(habitat.medio, habitat.medio)))]
	partes.append(tr("Temperatura {t} grados. Luz {luz}. Energía química {quimica}. Humedad {humedad}. Nutrientes {nutrientes} de {maximo}. Estabilidad {estabilidad}.",
		t=textos.cantidad(habitat.temperatura), luz=_pct(habitat.luz), quimica=_pct(habitat.quimica), humedad=_pct(habitat.humedad),
		nutrientes=textos.cantidad(habitat.nutrientes), maximo=textos.cantidad(habitat.nutrientes_max), estabilidad=_pct(habitat.estabilidad)))
	vecinos = [bio.habitats[v].nombre for v in habitat.vecinos if v in bio.habitats]
	if vecinos:
		partes.append(tr("Limita con: {lista}.", lista=", ".join(vecinos)))
	cuna = s.partida.banderas.get("cuna")
	if cuna and cuna.get("habitat") == region:
		partes.append(tr("Aquí está la cuna de la vida, con energía de tipo {energia}.", energia=tr(dict(FUENTES).get(cuna.get("energia", ""), cuna.get("energia", "")))))
	if _linaje(s) is not None:
		explicacion = biologia.explicar_aptitud(s.mundo, None, region)
		partes.append(tr("Tu linaje tiene aquí {poblacion} de población y una aptitud del {aptitud}. {veredicto}", poblacion=textos.cantidad(explicacion.get("poblacion", 0.0)),
			aptitud=_pct(explicacion["aptitud"]), veredicto=tr("Puede vivir aquí.") if explicacion.get("viable") else tr("Con esta aptitud no puede sostenerse aquí.")))
		for nombre, valor in explicacion["factores"]:
			partes.append(tr("{factor}: {valor}.", factor=tr(nombre), valor=_pct(valor)))
		energia = explicacion.get("energia", {})
		if energia:
			partes.append(tr("Balance de energía: {lista}.", lista=", ".join(f"{textos.clave_legible(k)} {textos.cantidad(v)}" for k, v in sorted(energia.items()))))
	yacimientos = {r: c for r, c in habitat.yacimientos.items() if c > 0}
	if yacimientos:
		partes.append(tr("Riquezas de la región: {lista}.", lista=textos.lista_recursos(yacimientos, s.contenido)))
	return "\n".join(partes)


def _no_cuna(s: Sesion) -> str:
	bio = _bio(s)
	if bio is None:
		return tr("Todavía no hay un mundo natal.")
	if any(lin.extinto_turno < 0 for lin in bio.linajes.values()):
		return tr("La vida ya ha comenzado; la cuna no se puede cambiar.")
	return ""


def _no_migrar(s: Sesion, region: str | None) -> str:
	falta = _sin_linaje(s)
	if falta:
		return falta
	linaje = _linaje(s)
	if linaje.poblacion.get(region or "", 0.0) <= 0.0:
		return tr("Tu linaje no vive en ese hábitat: elige como origen uno donde tenga población.")
	return ""


def _campos_migrar(s: Sesion, region: str | None) -> list[Campo]:
	bio = _bio(s)
	habitat = bio.habitats.get(region or "") if bio else None
	vecinos = [v for v in (habitat.vecinos if habitat else []) if v in bio.habitats]

	def detalle(destino: Any, _v: dict[str, Any]) -> str:
		explicacion = biologia.explicar_aptitud(s.mundo, None, destino)
		return tr("Aptitud de tu linaje en {lugar}: {aptitud}. {veredicto}", lugar=explicacion.get("nombre_region", ""), aptitud=_pct(explicacion["aptitud"]),
			veredicto=tr("Podría vivir allí.") if explicacion.get("viable") else tr("Hoy no podría sostenerse allí."))

	return [
		Campo("destino", tr("Hábitat de destino"), "opcion", [(v, bio.habitats[v].nombre) for v in vecinos], ayuda=tr("Solo se puede migrar a hábitats vecinos."), detalle=detalle),
		Campo("fraccion", tr("Porcentaje de la población que migra"), "entero", defecto=30, minimo=5, maximo=90, paso=5,
			ayuda=tr("Entre el 5 y el 90 por ciento de la población de este hábitat. Parte se pierde por el camino si el linaje se mueve mal.")),
	]


def vista_habitats(s: Sesion) -> Vista:
	"""Regiones del mundo natal como hábitats, con la aptitud del linaje en cada una."""
	def filas() -> list[tuple[str, list[str]]]:
		bio = _bio(s)
		if bio is None:
			return []
		linaje = _linaje(s)
		resultado = []
		for habitat in bio.habitats.values():
			poblacion = linaje.poblacion.get(habitat.id, 0.0) if linaje else 0.0
			aptitud = biologia.explicar_aptitud(s.mundo, None, habitat.id)["aptitud"] if linaje else 0.0
			vivos = sum(1 for lin in bio.linajes.values() if lin.extinto_turno < 0 and lin.poblacion.get(habitat.id, 0.0) > 0.0)
			resultado.append((habitat.id, [habitat.nombre, tr(MEDIOS.get(habitat.medio, habitat.medio)), tr("{t} grados", t=textos.cantidad(habitat.temperatura)),
				textos.cantidad(poblacion), _pct(aptitud) if linaje else tr("sin linaje"), numero(vivos)]))
		return resultado

	acciones = [
		Accion("cuna", tr("Elegir como cuna de la vida"), tr("Decide en qué hábitat y con qué fuente de energía empieza la química de la vida. Solo se puede antes de que aparezca la vida."),
			disponible=lambda _i: _no_cuna(s),
			campos=lambda _i: [Campo("energia", tr("Fuente de energía"), "opcion", [(c, tr(t)) for c, t in FUENTES],
				ayuda=tr("La energía química abunda en fumarolas; la luz, en aguas someras y en la superficie; el calor, en regiones cálidas. Si el hábitat apenas tiene de la elegida, la vida no arrancará."))],
			orden=lambda i, v: {"tipo": "elegir_cuna", "habitat": i, "energia": v["energia"]}),
		Accion("migrar", tr("Migrar desde aquí a un hábitat vecino"), tr("Envía parte de la población de este hábitat a uno vecino. Sirve para ocupar hábitats nuevos o huir de uno que empeora."),
			disponible=lambda i: _no_migrar(s, i), campos=lambda i: _campos_migrar(s, i),
			orden=lambda i, v: {"tipo": "migrar", "origen": i, "destino": v["destino"], "fraccion": float(v["fraccion"]) / 100.0}),
		Accion("especializar_aqui", tr("Especializar el linaje en este tipo de hábitat"), tr("El linaje rendirá más en hábitats de este tipo y menos en los demás."),
			disponible=lambda _i: _sin_linaje(s), orden=lambda i, _v: {"tipo": "especializar", "habitat": i}),
	]
	return Vista("habitats", tr("Hábitats del mundo"), [tr("Hábitat"), tr("Medio"), tr("Temperatura"), tr("Tu población"), tr("Aptitud"), tr("Linajes")], filas,
		lambda i: _detalle_habitat(s, i), acciones,
		ayuda=tr("Cada región del mundo es un hábitat con su temperatura, su luz, su energía química y sus nutrientes. La aptitud dice cómo de bien vive tu linaje en cada uno, y la explicación completa lo desglosa factor a factor."),
		vacia=tr("El mundo natal todavía no tiene regiones."), resumen=lambda: _texto_biosfera(s))


# --- Ecosistema -----------------------------------------------------------------------------

def _detalle_linaje(s: Sesion, identificador: Any) -> str:
	ficha = biologia.resumen_linaje(s.mundo, identificador)
	if not ficha:
		return tr("Ese linaje no existe.")
	partes = [tr("{nombre}. {estado}. Población {poblacion}. Forma de vida: {gremio}.", nombre=ficha["nombre"], estado=tr("Vivo") if ficha["vivo"] else tr("Extinto"),
		poblacion=textos.cantidad(ficha["poblacion_total"]), gremio=tr(ficha["gremio"]))]
	if ficha["del_jugador"]:
		partes.append(tr("Es tu linaje."))
	bio = _bio(s)
	if ficha["ancestro"] and bio and ficha["ancestro"] in bio.linajes:
		partes.append(tr("Desciende de {ancestro}.", ancestro=bio.linajes[ficha["ancestro"]].nombre))
	if ficha["poblacion"]:
		partes.append(tr("Vive en: {lista}.", lista=", ".join(tr("{lugar} ({n})", lugar=x["nombre"], n=textos.cantidad(x["poblacion"])) for x in ficha["poblacion"])))
	mente = ficha["mente"]
	partes.append(tr("Capacidades de la mente: cognición {c}, socialidad {s}, manipulación {m}, comunicación {k}.", c=textos.cantidad(mente["cognicion"]),
		s=textos.cantidad(mente["socialidad"]), m=textos.cantidad(mente["manipulacion"]), k=textos.cantidad(mente["comunicacion"])))
	if ficha["rasgos"]:
		partes.append(tr("Rasgos: {lista}.", lista=", ".join(tr("{nombre} nivel {nivel}", nombre=tr(r["nombre"]), nivel=r["nivel"]) for r in ficha["rasgos"])))
	return "\n".join(partes)


def _no_continuar(s: Sesion, identificador: str | None) -> str:
	decision = s.partida.decisiones_pendientes.get("extincion") if s.partida else None
	if decision is None:
		return tr("Solo hace falta si tu linaje se extingue.")
	if identificador not in decision.get("opciones", []):
		return tr("Ese linaje no es pariente vivo del tuyo. Elige uno de sus descendientes.")
	return ""


def _no_simbiosis_con(s: Sesion, identificador: str | None) -> str:
	falta = _sin_linaje(s)
	if falta:
		return falta
	bio = _bio(s)
	otro = bio.linajes.get(identificador or "")
	if otro is None or otro.extinto_turno >= 0:
		return tr("Ese linaje está extinto.")
	if identificador == s.partida.linaje_jugador:
		return tr("Ese es tu propio linaje.")
	return ""


def vista_ecosistema(s: Sesion) -> Vista:
	"""Todos los linajes del mundo, vivos y extintos, en orden de parentesco."""
	def filas() -> list[tuple[str, list[str]]]:
		bio = _bio(s)
		resultado = []
		for nodo in biologia.arbol_filogenetico(s.mundo) if bio else []:
			ancestro = bio.linajes[nodo["ancestro"]].nombre if nodo["ancestro"] in bio.linajes else tr("origen de la vida")
			nombre = nodo["nombre"] + (tr(" (tu linaje)") if nodo["del_jugador"] else "")
			resultado.append((nodo["id"], [nombre, tr("vivo") if nodo["vivo"] else tr("extinto en el turno {n}", n=nodo["extinto_turno"]), textos.cantidad(nodo["poblacion"]),
				tr(nodo["gremio"]), ancestro, tr("generación {n}", n=nodo["profundidad"])]))
		return resultado

	acciones = [
		Accion("simbiosis_con", tr("Simbiosis con este linaje"), tr("Tu linaje se asocia con el elegido, o lo integra para siempre."),
			disponible=lambda i: _no_simbiosis_con(s, i), campos=lambda i: _campos_simbiosis(s, i),
			orden=lambda i, v: {"tipo": "simbiosis", "con": i, "integrar": bool(v.get("integrar"))},
			confirmar=lambda _i, v: tr("Integrar otro linaje es para siempre. ¿Seguro?") if v.get("integrar") else ""),
		Accion("continuar", tr("Continuar la partida con este linaje"), tr("Si tu linaje se extingue, puedes seguir con uno de sus descendientes vivos."),
			disponible=lambda i: _no_continuar(s, i), orden=lambda i, _v: {"tipo": "continuar_con_descendiente", "linaje": i}),
	]
	return Vista("ecosistema", tr("Ecosistema: el árbol de la vida"), [tr("Linaje"), tr("Estado"), tr("Población"), tr("Forma de vida"), tr("Desciende de"), tr("Profundidad")],
		filas, lambda i: _detalle_linaje(s, i), acciones,
		ayuda=tr("Aquí están todos los linajes que han existido en tu mundo, cada uno detrás de su ancestro. Los demás linajes mutan y se diversifican solos: compiten contigo, te sirven de alimento o pueden ser tus socios."),
		vacia=tr("Todavía no ha aparecido ningún ser vivo."), resumen=lambda: _texto_biosfera(s))


def _texto_biosfera(s: Sesion) -> str:
	"""Estado general de la vida y amenazas que se acercan."""
	resumen = biologia.resumen_biosfera(s.mundo) if _bio(s) else {}
	if not resumen:
		return tr("Todavía no hay un mundo natal.")
	partes = []
	if resumen["linajes_vivos"] == 0:
		partes.append(tr("Aún no hay vida. La química prebiótica va por el {n}.", n=_pct(min(1.0, resumen["etapa_prebiotica"]))))
		cuna = resumen.get("cuna")
		if cuna:
			partes.append(tr("La cuna elegida es {lugar}, con {energia}.", lugar=_nombre_habitat_o_tipo(s, cuna.get("habitat", "")), energia=tr(dict(FUENTES).get(cuna.get("energia", ""), "")).lower()))
		else:
			partes.append(tr("No has elegido cuna: la vida empezará donde la química quiera, o puedes elegirla tú en la lista de hábitats."))
	else:
		partes.append(tr("Hay {n} linajes vivos y se han extinguido {e}. Biomasa total: {b}. Oxígeno en la atmósfera: {o}.", n=resumen["linajes_vivos"], e=resumen["extinciones"],
			b=textos.cantidad(resumen["biomasa_total"]), o=_pct(resumen["oxigeno"])))
	if resumen["amenazas"]:
		for tipo, turnos in resumen["amenazas"].items():
			partes.append(tr("Amenaza que se acerca: {tipo}, dentro de unos {turnos} turnos. Hay tiempo para adaptarse: rasgos de resistencia, migrar o repartir la población.",
				tipo=tr(AMENAZAS.get(tipo, tipo)), turnos=turnos))
	else:
		partes.append(tr("No se anuncia ninguna catástrofe natural."))
	return "\n".join(partes)


# --- Ecología (también en la fase social) ---------------------------------------------------

def _cuerpos_habitados(s: Sesion) -> list[str]:
	"""Mundos con biosfera que interesan al jugador: el natal y los que tienen asentamientos suyos."""
	p = s.partida
	cuerpos = [p.cuerpo_natal] if p.cuerpo_natal in p.biosferas else []
	jugador = s.jugador
	if jugador:
		for asentamiento in p.asentamientos_de(jugador.id):
			if asentamiento.cuerpo in p.biosferas and asentamiento.cuerpo not in cuerpos:
				cuerpos.append(asentamiento.cuerpo)
	return cuerpos


def _nombre_cuerpo(s: Sesion, cuerpo: str) -> str:
	try:
		return universo.cuerpo(s.partida, cuerpo)["nombre"]
	except Exception:
		return cuerpo


def _fila_ecologica(s: Sesion, region: str) -> dict[str, Any] | None:
	estado = ecologia.estado_ecologico(s.mundo, universo.id_cuerpo_de(region))
	for habitat in estado["habitats"]:
		if habitat["id"] == region:
			return habitat
	return None


def _detalle_region(s: Sesion, region: str) -> str:
	fila = _fila_ecologica(s, region)
	if fila is None:
		return tr("Esa región ya no existe.")
	cuerpo = universo.id_cuerpo_de(region)
	partes = [tr("{nombre}, en {mundo}: {tipo}.", nombre=fila["nombre"], mundo=_nombre_cuerpo(s, cuerpo), tipo=textos.nombre(s.contenido, "habitats", fila["tipo"]))]
	partes.append(tr("Salud del hábitat {salud}. Contaminación {contaminacion}. Degradación {degradacion}. Biodiversidad {bio}. Temperatura {t} grados. Puede sostener {capacidad} de población silvestre.",
		salud=_pct(fila["salud"]), contaminacion=_pct(fila["contaminacion"]), degradacion=_pct(fila["degradacion"]), bio=_pct(fila["biodiversidad"]),
		t=textos.cantidad(fila["temperatura"]), capacidad=textos.cantidad(fila["capacidad_efectiva"])))
	partes.append(tr("Está protegida: se recupera antes y sus recursos se regeneran mejor.") if fila["protegido"] else tr("No está protegida."))
	if fila["causas"]:
		partes.append(tr("Problemas:"))
		partes.append(textos.frases(fila["causas"]))
	else:
		partes.append(tr("No tiene problemas ecológicos importantes."))
	habitat = ecologia.habitat_de(s.mundo, region)
	if habitat is not None:
		quedan = {r: c for r, c in habitat.yacimientos.items() if c > 0}
		if quedan:
			partes.append(tr("Yacimientos que quedan: {lista}.", lista=textos.lista_recursos(quedan, s.contenido)))
	return "\n".join(partes)


def _propios_en(s: Sesion, cuerpo: str) -> list[tuple[str, str]]:
	jugador = s.jugador
	if jugador is None:
		return []
	return [(a.id, a.nombre) for a in s.partida.asentamientos_de(jugador.id) if not cuerpo or a.cuerpo == cuerpo]


def _no_restaurar(s: Sesion, region: str | None) -> str:
	if s.jugador is None:
		return tr("Todavía no hay una civilización que pueda restaurar nada.")
	fila = _fila_ecologica(s, region or "")
	if fila is None:
		return tr("Elige una región.")
	if fila["degradacion"] <= 0.001 and fila["contaminacion"] <= 0.001:
		return tr("{region} no necesita restauración.", region=fila["nombre"])
	if not _propios_en(s, universo.id_cuerpo_de(region or "")):
		return tr("Necesitas un asentamiento en ese mismo mundo para restaurar la región.")
	return ""


def _informe_ecologico(s: Sesion) -> str:
	partes = []
	for cuerpo in _cuerpos_habitados(s):
		estado = ecologia.estado_ecologico(s.mundo, cuerpo)
		partes.append(tr("{mundo}. Temperatura media {t} grados. Oxígeno {o}. Dióxido de carbono {c}. Agua {a}. Salud media de las regiones {s}. Extinciones registradas: {e}.",
			mundo=_nombre_cuerpo(s, cuerpo), t=textos.cantidad(estado["temperatura_media"]), o=_pct(estado["oxigeno"]), c=_pct(estado["co2"]), a=_pct(estado["agua"]),
			s=_pct(estado["salud_media"]), e=estado["extinciones"]))
		if estado["causas"]:
			partes.append(textos.frases([(plantilla, {**huecos, "tipo": textos.clave_legible(str(huecos["tipo"])).lower()} if "tipo" in huecos else huecos) for plantilla, huecos in estado["causas"]]))
		for tipo, turnos in sorted(estado["amenazas"].items()):
			partes.append(tr("Amenaza natural: {tipo}, dentro de unos {turnos} turnos.", tipo=tr(AMENAZAS.get(tipo, tipo)), turnos=turnos))
		programa = estado.get("terraformacion")
		if programa:
			objetivo = ", ".join(f"{textos.clave_legible(k).lower()} {textos.cantidad(v)}" for k, v in sorted(programa.get("objetivo", {}).items()))
			partes.append(tr("Hay un programa de terraformación en marcha con estos objetivos: {objetivo}. {parado}", objetivo=objetivo,
				parado=tr("Está parado por falta de materiales.") if programa.get("parado") else tr("Avanza cada turno.")))
		peores = sorted(estado["habitats"], key=lambda h: h["salud"])[:3]
		if peores:
			partes.append(tr("Regiones en peor estado: {lista}.", lista=", ".join(tr("{nombre} ({salud})", nombre=h["nombre"], salud=_pct(h["salud"])) for h in peores)))
	return "\n".join(partes) or tr("No hay ningún mundo con vida que vigilar.")


def _cuerpos_terraformables(s: Sesion) -> list[tuple[str, str]]:
	"""Mundos donde el jugador podría terraformar: los que habita y los que tiene cartografiados."""
	jugador = s.jugador
	if jugador is None:
		return []
	ids = {a.cuerpo for a in s.partida.asentamientos_de(jugador.id)}
	ids |= {i for i, nivel in jugador.conocido.items() if i.startswith("cue:") and nivel >= 2}
	opciones = []
	for identificador in sorted(ids):
		try:
			dato = universo.cuerpo(s.partida, identificador)
		except Exception:
			continue
		if dato["tipo"] not in ("gaseoso", "asteroides", "cometa"):
			opciones.append((identificador, dato["nombre"]))
	return opciones


def _detalle_cuerpo_terraformar(s: Sesion, cuerpo: Any) -> str:
	try:
		dato = universo.cuerpo(s.partida, cuerpo)
	except Exception:
		return ""
	return tr("{nombre}: temperatura {t} grados, agua {a}, presión {p} atmósferas.", nombre=dato["nombre"], t=textos.cantidad(dato["temperatura"]), a=_pct(dato["agua"]), p=textos.cantidad(dato["presion"]))


def _no_terraformar(s: Sesion) -> str:
	jugador = s.jugador
	if jugador is None:
		return tr("Todavía no hay una civilización que pueda terraformar.")
	if s.mundo.mod(jugador, "terraformacion") <= 0.0:
		return tr("Tu civilización todavía no sabe terraformar: hace falta una tecnología que dé capacidad de terraformación.")
	if not _cuerpos_terraformables(s):
		return tr("No conoces ningún mundo con superficie que se pueda terraformar.")
	return ""


def _orden_terraformar(v: dict[str, Any]) -> dict[str, Any]:
	objetivo = {clave: float(v[clave]) for clave in ("temperatura", "agua", "oxigeno", "presion") if v.get(clave) not in (None, "")}
	if "agua" in objetivo:
		objetivo["agua"] /= 100.0
	if "oxigeno" in objetivo:
		objetivo["oxigeno"] /= 100.0
	return {"tipo": "terraformar", "cuerpo": v["cuerpo"], "objetivo": objetivo, "asentamiento": v.get("asentamiento") or ""}


def _programas_propios(s: Sesion) -> list[tuple[str, str]]:
	jugador = s.jugador
	programas = s.partida.banderas.get("terraformacion", {})
	return [(c, _nombre_cuerpo(s, c)) for c, datos in sorted(programas.items()) if jugador and datos.get("faccion") == jugador.id]


def vista_ecologia(s: Sesion) -> Vista:
	"""Salud de cada región de los mundos que habitas, con restauración, protección y terraformación."""
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		varios = len(_cuerpos_habitados(s)) > 1
		for cuerpo in _cuerpos_habitados(s):
			for h in ecologia.estado_ecologico(s.mundo, cuerpo)["habitats"]:
				nombre = tr("{region}, en {mundo}", region=h["nombre"], mundo=_nombre_cuerpo(s, cuerpo)) if varios else h["nombre"]
				resultado.append((h["id"], [nombre, _pct(h["salud"]), _pct(h["contaminacion"]), _pct(h["degradacion"]), _pct(h["biodiversidad"]),
					textos.si_no(h["protegido"]), numero(len(h["causas"]))]))
		return resultado

	acciones = [
		Accion("restaurar", tr("Restaurar la región"), tr("Un asentamiento tuyo del mismo mundo gasta herramientas en reducir la degradación y la contaminación de esta región."),
			disponible=lambda i: _no_restaurar(s, i),
			campos=lambda i: [Campo("asentamiento", tr("Asentamiento que aporta los materiales"), "opcion", _propios_en(s, universo.id_cuerpo_de(i or "")),
				ayuda=tr("Los materiales salen del almacén de este asentamiento."))],
			orden=lambda i, v: {"tipo": "restaurar_habitat", "region": i, "asentamiento": v["asentamiento"]}),
		Accion("proteger", tr("Proteger la región"), tr("Declara la región espacio protegido: se recupera antes y sus recursos renovables se regeneran mejor."),
			disponible=lambda i: tr("Todavía no hay una civilización que pueda proteger nada.") if s.jugador is None else (tr("Ya está protegida.") if ecologia.esta_protegido(s.partida, i or "") else ""),
			orden=lambda i, _v: {"tipo": "proteger_habitat", "region": i, "proteger": True}),
		Accion("desproteger", tr("Retirar la protección"), tr("La región deja de estar protegida."),
			disponible=lambda i: "" if ecologia.esta_protegido(s.partida, i or "") else tr("No está protegida."),
			orden=lambda i, _v: {"tipo": "proteger_habitat", "region": i, "proteger": False}),
		Accion("informe", tr("Informe ecológico"), tr("Clima, atmósfera, amenazas naturales y regiones en peor estado de cada mundo que habitas."), necesita_fila=False,
			abrir=lambda _i: Documento(tr("Informe ecológico"), _informe_ecologico(s))),
		Accion("terraformar", tr("Terraformar un mundo"), tr("Empieza un programa gradual para cambiar la temperatura, el agua, el oxígeno o la presión de un mundo. Gasta maquinaria y productos químicos cada turno y puede traer contratiempos."),
			necesita_fila=False, disponible=lambda _i: _no_terraformar(s),
			campos=lambda _i: [
				Campo("cuerpo", tr("Mundo"), "opcion", _cuerpos_terraformables(s), ayuda=tr("Solo sirven mundos con superficie."), detalle=lambda valor, _v: _detalle_cuerpo_terraformar(s, valor)),
				Campo("temperatura", tr("Temperatura objetivo en grados"), "decimal", minimo=-100, maximo=100, obligatorio=False, ayuda=tr("Déjalo vacío para no tocar la temperatura.")),
				Campo("agua", tr("Agua objetivo, en porcentaje de la superficie"), "decimal", minimo=0, maximo=100, obligatorio=False, ayuda=tr("Déjalo vacío para no tocar el agua.")),
				Campo("oxigeno", tr("Oxígeno objetivo, en porcentaje de la atmósfera"), "decimal", minimo=0, maximo=30, obligatorio=False, ayuda=tr("Déjalo vacío para no tocar el oxígeno.")),
				Campo("presion", tr("Presión objetivo en atmósferas"), "decimal", minimo=0, maximo=5, obligatorio=False, ayuda=tr("Déjalo vacío para no tocar la presión.")),
				Campo("asentamiento", tr("Asentamiento que aporta los materiales"), "opcion", [("", tr("El más cercano, automáticamente"))] + _propios_en(s, ""), obligatorio=False,
					ayuda=tr("Sus almacenes pagan la maquinaria y los productos químicos de cada turno.")),
			],
			orden=lambda _i, v: _orden_terraformar(v)),
		Accion("cancelar_terraformacion", tr("Cancelar una terraformación"), tr("Detiene un programa de terraformación tuyo. Lo ya conseguido se conserva."), necesita_fila=False,
			disponible=lambda _i: "" if _programas_propios(s) else tr("No tienes ningún programa de terraformación en marcha."),
			campos=lambda _i: [Campo("cuerpo", tr("Mundo"), "opcion", _programas_propios(s), ayuda=tr("Programa que se cancela."))],
			orden=lambda _i, v: {"tipo": "terraformar", "cuerpo": v["cuerpo"], "cancelar": True}),
	]
	return Vista("ecologia", tr("Ecología de tus mundos"), [tr("Región"), tr("Salud"), tr("Contaminación"), tr("Degradación"), tr("Biodiversidad"), tr("Protegida"), tr("Problemas")],
		filas, lambda i: _detalle_region(s, i), acciones,
		ayuda=tr("La industria contamina y degrada las regiones, y una región dañada rinde menos, regenera menos recursos y enferma a quien vive en ella. Aquí ves la causa de cada problema y puedes restaurar, proteger o terraformar."),
		vacia=tr("No hay ningún mundo con vida que vigilar."), resumen=lambda: _informe_ecologico(s))


# --- Entradas del centro de mando ---------------------------------------------------------------

def _estado_amenazas(s: Sesion) -> str:
	bio = _bio(s)
	if bio and bio.amenazas:
		return tr("{n} amenazas", n=len(bio.amenazas))
	return ""


def _estado_ecologia(s: Sesion) -> str:
	malas = 0
	for cuerpo in _cuerpos_habitados(s):
		malas += sum(1 for h in ecologia.estado_ecologico(s.mundo, cuerpo)["habitats"] if h["causas"])
	return tr("{n} regiones con problemas", n=malas) if malas else ""


def _estado_linaje(s: Sesion) -> str:
	linaje = _linaje(s)
	if linaje is None:
		return tr("sin vida propia todavía")
	return tr("variación {n}", n=textos.cantidad(linaje.variacion))


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando para la vida y la ecología."""
	return [
		Seccion("rasgos", tr("Linaje y rasgos"), lambda: vista_rasgos(s), tr("Los rasgos de tu linaje: adoptar, mejorar o perder, con lo que falta para cada uno."),
			fases=("biologica",), estado=lambda: _estado_linaje(s)),
		Seccion("habitats", tr("Hábitats"), lambda: vista_habitats(s), tr("Las regiones del mundo, la aptitud de tu linaje en cada una, elegir la cuna de la vida y migrar."),
			fases=("biologica",)),
		Seccion("ecosistema", tr("Ecosistema"), lambda: vista_ecosistema(s), tr("Todos los linajes del mundo y su parentesco. Simbiosis, y continuar con un descendiente si tu linaje se extingue."),
			fases=("biologica",), estado=lambda: tr("elige un descendiente") if "extincion" in s.partida.decisiones_pendientes else ""),
		Seccion("clima", tr("Clima y amenazas naturales"), lambda: Documento(tr("Clima y amenazas naturales"), _texto_biosfera(s) + "\n" + _informe_ecologico(s)),
			tr("Estado de la vida, del clima y de las catástrofes naturales que se acercan."), fases=("biologica",), estado=lambda: _estado_amenazas(s)),
		Seccion("ecologia", tr("Ecología"), lambda: vista_ecologia(s), tr("Salud de las regiones de tus mundos: contaminación, degradación, restauración, protección y terraformación."),
			fases=("social",), estado=lambda: _estado_ecologia(s)),
	]
