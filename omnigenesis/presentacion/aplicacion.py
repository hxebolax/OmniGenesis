"""Menús generales del juego, descritos una sola vez para las dos interfaces.

Aquí está todo lo que no es una pantalla de un sistema concreto: el menú principal, la
partida nueva, guardar y cargar, el centro de mando (desde donde se llega a todo durante la
partida), pasar turnos, las opciones, aprender los sonidos, los mods, los componentes, las
actualizaciones, la ayuda y «Acerca de».
"""

from __future__ import annotations

import importlib
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from .. import config as configuracion
from ..audio import catalogo_sonidos, packs
from ..nucleo import creacion, i18n, persistencia, registro, rutas
from ..nucleo import estado as E
from ..nucleo.azar import semilla_de
from ..nucleo.sistemas import dominios
from ..nucleo.i18n import tr
from ..nucleo.version import ANIO, AUTOR, CAFE, FALLOS, MASTODON, NOMBRE_JUEGO, VERSION, WEB
from . import hitos, textos
from .modelo import Accion, Automatico, Campo, Control, Documento, Eleccion, Formulario, Mensaje, Narracion, OpcionSimple, Pregunta, Seccion, Tarea, Vista
from .sesion import Sesion

log = logging.getLogger(__name__)

MODULOS_VISTAS = ("vistas_general", "vistas_vida", "vistas_asentamientos", "vistas_economia", "vistas_ciencia", "vistas_politica",
	"vistas_relaciones", "vistas_universo", "vistas_espacio")
# Las secciones se agrupan en el centro de mando por áreas, para que el menú no sea interminable.
GRUPOS = (
	("pueblo", "Asentamientos y economía", "Tus asentamientos, sus edificios y obras, la economía, la hacienda y las rutas.", ("vistas_asentamientos", "vistas_economia")),
	("vida", "Vida y ecología", "Tu linaje, los hábitats, el ecosistema y la salud del mundo.", ("vistas_vida",)),
	("ciencia", "Ciencia y tecnología", "Investigación, árbol tecnológico, prototipos e industria.", ("vistas_ciencia",)),
	("sociedad", "Gobierno y sociedad", "Gobierno, leyes, grupos de interés, territorio, crisis y modificadores.", ("vistas_politica",)),
	("relaciones", "Diplomacia, defensa y automatización", "Otros pueblos, tratados, ejércitos, guerras y gobernadores automáticos.", ("vistas_relaciones",)),
	("espacio", "Universo y espacio", "Explorador del universo, hallazgos, naves, misiones, colonias, megaproyectos y dominios.", ("vistas_universo", "vistas_espacio")),
	("historia", "Historia, progreso y objetivos", "Cronología, progreso hacia la era siguiente, objetivos, estadísticas y pueblos conocidos.", ("vistas_general",)),
)
# Secciones que se ofrecen directamente en el centro de mando, fuera de los grupos.
DIRECTAS = ("situacion", "avisos", "guia")
# Con pocas secciones (fase biológica) no hace falta agrupar.
MAXIMO_SIN_AGRUPAR = 12

MUNDOS_NATALES = {
	"": ("Al azar", "El juego elige uno de los mundos del sistema natal."),
	"cue:0:0:2": ("Mundo oceánico templado", "Mundo templado cubierto de océanos. El lugar más amable para empezar."),
	"cue:0:0:1": ("Mundo desértico", "Mundo seco y cálido, con mares pequeños. Mucha luz y poca agua: la vida tendrá que resistir la sequía."),
	"cue:0:0:4": ("Luna de un gigante gaseoso", "Luna fría y bañada en radiación, con mares bajo un cielo dominado por su planeta."),
	"cue:0:0:5": ("Mundo helado con océano interior", "Mundo helado con un océano oscuro bajo la corteza. Sin luz: toda la energía sale de las fumarolas."),
}


# --- Utilidades -------------------------------------------------------------------------

def secciones(s: Sesion) -> list[Seccion]:
	"""Todas las secciones del centro de mando que tienen sentido ahora (fase y era)."""
	if s.partida is None:
		return []
	p = s.partida
	era = s.mundo.orden_era(s.jugador.era_maxima if s.jugador else p.era_mundo)
	lista: list[Seccion] = []
	for nombre in MODULOS_VISTAS:
		try:
			modulo = importlib.import_module(f"omnigenesis.presentacion.{nombre}")
			nuevas = modulo.secciones(s)
		except ModuleNotFoundError:
			continue
		except Exception:
			log.exception("No se pudieron preparar las pantallas de %s", nombre)
			continue
		for seccion in nuevas:
			if p.fase in seccion.fases and (not seccion.era_minima or era >= s.mundo.orden_era(seccion.era_minima)):
				seccion.modulo = nombre  # type: ignore[attr-defined]
				lista.append(seccion)
	return lista


def _opcion_de_seccion(s: Sesion, entrada: Seccion) -> OpcionSimple:
	"""Opción de menú que abre una sección, con su estado al lado («3 sin leer»)."""
	def texto() -> str:
		estado = entrada.estado() if entrada.estado else ""
		return f"{entrada.titulo}: {estado}" if estado else entrada.titulo

	return OpcionSimple(entrada.titulo, lambda: abrir_seccion(s, entrada), entrada.ayuda, vivo=texto)


def abrir_seccion(s: Sesion, entrada: Seccion) -> Any:
	"""Abre una sección; la primera vez, la voz del tutorial la explica antes."""
	cosa = entrada.abrir()
	explicacion = hitos.al_abrir_seccion(s, entrada.clave)
	return [explicacion, cosa] if explicacion is not None else cosa


def _grupo(s: Sesion, modulos: tuple[str, ...], titulo: str) -> Eleccion:
	"""Menú con las secciones de un área."""
	return Eleccion(tr(titulo), lambda: [_opcion_de_seccion(s, e) for e in secciones(s) if getattr(e, "modulo", "") in modulos and e.clave not in DIRECTAS and e.clave != "decisiones"])


def seccion(s: Sesion, clave: str) -> Any:
	"""Abre una sección por su clave, o dice que ahora no existe."""
	for candidata in secciones(s):
		if candidata.clave == clave:
			return abrir_seccion(s, candidata)
	return Mensaje(tr("Eso todavía no está disponible en este momento de la partida."), "error")


def _narracion(s: Sesion, clave: str) -> tuple[str, str, str] | None:
	"""Línea narrada del contenido: (quien, texto, clave de voz)."""
	dato = s.contenido.de("narracion").get(clave)
	if not dato:
		return None
	return hitos.linea(dato)


def _situacion(s: Sesion) -> str:
	"""Cabecera corta: turno, fecha y era."""
	p = s.partida
	return tr("Turno {turno}, {anio}. {era}", turno=p.turno, anio=textos.anio(p.anio), era=textos.nombre(s.contenido, "eras", p.era_mundo))


# --- Menú principal -----------------------------------------------------------------------

def menu_principal(s: Sesion) -> Eleccion:
	"""Primera pantalla del juego."""
	s.musica("menu")

	def opciones() -> list[OpcionSimple]:
		lista: list[OpcionSimple] = []
		ultima = str(s.opcion("general.ultima_partida", "") or "")
		guardadas = persistencia.listar()
		if guardadas:
			elegida = next((f for f in guardadas if f.ranura == ultima), guardadas[0])
			# Al volver al menú o cerrar la ventana el juego se guarda solo en el autoguardado: si es de la misma partida
			# y va más adelantado que el último guardado a mano, «Continuar» sigue desde ahí y no se pierde ningún turno.
			auto = next((f for f in guardadas if f.ranura == persistencia.RANURA_AUTO and f.valida), None)
			if auto is not None and auto.nombre == elegida.nombre and auto.turno > elegida.turno:
				elegida = auto
			lista.append(OpcionSimple(tr("Continuar: {nombre}", nombre=elegida.nombre), lambda r=elegida.ranura: cargar(s, r),
				tr("Sigue con la última partida a la que jugaste.")))
		lista += [
			OpcionSimple(tr("Partida nueva"), lambda: nueva_partida(s), tr("Empieza una historia nueva. Puedes empezar desde el origen de la vida o en una era más avanzada.")),
			OpcionSimple(tr("Cargar partida"), lambda: lista_partidas(s), tr("Elige una de tus partidas guardadas.")),
			OpcionSimple(tr("Cómo se juega"), lambda: ayuda(s), tr("El manual, las teclas y una introducción para empezar.")),
			OpcionSimple(tr("Aprender los sonidos"), lambda: aprender_sonidos(s), tr("Escucha cada sonido del juego con su nombre y lo que significa.")),
			OpcionSimple(tr("Opciones"), lambda: opciones_juego(s), tr("Voz, sonido, música, narración, juego, accesibilidad, actualizaciones y teclas.")),
			OpcionSimple(tr("Mods"), lambda: mods(s), tr("Activa, desactiva e instala contenido hecho por la comunidad, y abre el editor.")),
			OpcionSimple(tr("Componentes y actualizaciones"), lambda: menu_descargas(s), tr("Idiomas, voces, packs de sonidos, música, mods y versiones nuevas del juego, descargados de internet solo cuando tú lo pidas.")),
			OpcionSimple(tr("Acerca de"), lambda: acerca_de(s), tr("La versión, quién ha hecho el juego, dónde avisar de un fallo y cómo invitarle a un café.")),
			OpcionSimple(tr("Salir"), lambda: hitos.saludo(s, "salir") or Control("salir"), tr("Cierra el juego.")),
		]
		return lista

	return Eleccion(tr("{juego}. Menú principal", juego=NOMBRE_JUEGO), opciones, escapable=False,
		ayuda=tr("Flechas arriba y abajo para moverte, Intro para elegir, F1 para la ayuda de cada opción. Re Pág y Av Pág repasan lo último que se ha dicho."))


def primera_vez(s: Sesion) -> Formulario | None:
	"""La primera vez se pregunta cómo dirigirse al jugador y qué interfaz prefiere."""
	if str(s.opcion("general.version_vista", "") or ""):
		return None

	def aceptar(valores: dict[str, Any]) -> Any:
		s.cfg.poner("general.nombre_jugador", valores["nombre"])
		s.cfg.poner("general.genero_jugador", valores["genero"])
		s.cfg.poner("general.interfaz", valores["interfaz"])
		s.cfg.poner("general.version_vista", VERSION)
		s.cfg.guardar()
		return Mensaje(tr("Bienvenid[o|a|e], {nombre}. Si has elegido otra interfaz, se usará la próxima vez que abras el juego.", nombre=valores["nombre"] or tr("viajero")))

	return Formulario(tr("Antes de empezar"), [
		Campo("nombre", tr("Tu nombre"), "texto", obligatorio=False, ayuda=tr("El juego lo usará para dirigirse a ti, también con la voz del narrador. Puedes dejarlo vacío.")),
		Campo("genero", tr("Cómo quieres que te trate el juego"), "opcion", [("0", tr("En masculino")), ("1", tr("En femenino")), ("2", tr("En neutro"))], "0",
			ayuda=tr("Cambia frases como «bienvenido» o «bienvenida».")),
		Campo("interfaz", tr("Interfaz del juego"), "opcion", [("hablada", tr("Hablada: menús que dice el juego, con sonidos")), ("nativa", tr("Nativa: ventanas de Windows con listas y tablas"))],
			"hablada", ayuda=tr("Las dos ofrecen exactamente lo mismo. La hablada es como un audiojuego; la nativa usa controles de Windows que lee tu lector de pantalla. Se puede cambiar en Opciones.")),
	], aceptar, introduccion=tr("Tres preguntas rápidas. Todo se puede cambiar después en Opciones."))


# --- Partida nueva, guardar y cargar ------------------------------------------------------------

def nueva_partida(s: Sesion) -> Formulario:
	"""Formulario de partida nueva."""
	eras = s.contenido.de("eras")
	inicios: list[tuple[str, str]] = [("cosmogenesis", tr("Campaña completa: desde el origen de la vida"))]
	inicios += [(era, tr("Inicio avanzado: {era}", era=tr(eras[era]["nombre"]))) for era in creacion.ERAS_INICIO[1:] if era in eras]
	for identificador, escenario in sorted(s.contenido.de("escenarios").items()):
		if not escenario.get("prueba"):
			inicios.append((f"esc:{identificador}", tr("Escenario: {nombre}", nombre=tr(escenario["nombre"]))))
	especies = [("", tr("Al azar"))] + [(i, tr(e["nombre"])) for i, e in sorted(s.contenido.de("especies").items())]

	def detalle_inicio(valor: Any, _valores: dict[str, Any]) -> str:
		if str(valor).startswith("esc:"):
			return textos.descripcion(s.contenido, "escenarios", str(valor)[4:])
		if valor == "cosmogenesis":
			return tr("La experiencia central: eliges un mundo, guías la química de la vida, haces evolucionar tu linaje y, cuando tenga mente, lo llevas hasta las estrellas. Toda la historia se conserva de una era a otra.")
		return textos.descripcion(s.contenido, "eras", str(valor))

	def detalle_dificultad(valor: Any, _valores: dict[str, Any]) -> str:
		plantilla, huecos = creacion.descripcion_dificultad(str(valor))
		return textos.rellenar(plantilla, huecos)

	def aceptar(valores: dict[str, Any]) -> Any:
		config = E.ConfigPartida(dificultad=valores["dificultad"], modo_fisica=valores["fisica"], ftl=bool(valores["ftl"]), num_rivales=int(valores["rivales"]),
			crisis=valores["crisis"], guerras=str(valores.get("guerras", "normal")), victorias=list(valores["victorias"]), falsos_positivos=0.15)
		semilla: int | None = None
		texto_semilla = str(valores.get("semilla", "")).strip()
		if texto_semilla:
			semilla = int(texto_semilla) if texto_semilla.lstrip("-").isdigit() else semilla_de(texto_semilla) % (2 ** 48)
		inicio = str(valores["inicio"])
		escenario = inicio[4:] if inicio.startswith("esc:") else ""
		try:
			s.nueva_partida(valores["nombre"] or tr("Mi partida"), config, semilla, escenario, str(valores["mundo"] or ""), "cosmogenesis" if escenario else inicio, str(valores["especie"] or ""))
		except Exception:
			log.exception("No se pudo crear la partida")
			return tr("No se ha podido crear la partida; el error ha quedado registrado.")
		return [Control("base")] + entrar_en_partida(s, nueva=True)

	return Formulario(tr("Partida nueva"), [
		Campo("nombre", tr("Nombre de la partida"), "texto", defecto=tr("Mi partida"), ayuda=tr("Con este nombre se guardará.")),
		Campo("inicio", tr("Dónde empieza"), "opcion", inicios, "cosmogenesis", detalle=detalle_inicio, ayuda=tr("La campaña completa empieza en el origen de la vida. Los inicios avanzados y los escenarios son opcionales.")),
		Campo("mundo", tr("Mundo natal"), "opcion", [(clave, tr(nombre)) for clave, (nombre, _d) in MUNDOS_NATALES.items()], "",
			detalle=lambda v, _vs: tr(MUNDOS_NATALES.get(str(v or ""), ("", ""))[1]), ayuda=tr("El mundo donde nace la vida. Cada uno pide adaptaciones distintas.")),
		Campo("especie", tr("Especie, para inicios avanzados"), "opcion", especies, "", obligatorio=False,
			detalle=lambda v, _vs: textos.descripcion(s.contenido, "especies", str(v)) if v else tr("El juego elige una especie adecuada al mundo."),
			ayuda=tr("Solo cuenta si no empiezas desde el origen de la vida.")),
		Campo("dificultad", tr("Dificultad"), "opcion", [("relajada", tr("Relajada")), ("normal", tr("Normal")), ("dificil", tr("Difícil")), ("extrema", tr("Extrema"))], "normal",
			detalle=detalle_dificultad, ayuda=tr("Solo cambia una bonificación declarada de las demás civilizaciones. Nunca hacen trampas ni ven lo que no han descubierto.")),
		Campo("rivales", tr("Otros pueblos en tu mundo"), "entero", defecto=3, minimo=0, maximo=6, ayuda=tr("Cuántas civilizaciones más nacerán en tu mundo natal. Más adelante puedes encontrar otras entre las estrellas.")),
		Campo("crisis", tr("Frecuencia de las crisis"), "opcion", [("ninguna", tr("Ninguna al azar")), ("pocas", tr("Pocas")), ("normal", tr("Normal")), ("muchas", tr("Muchas"))], "normal",
			ayuda=tr("Sequías, epidemias, crisis económicas y amenazas mayores. Siempre avisan antes y se pueden preparar.")),
		Campo("guerras", tr("Guerras de las demás civilizaciones"), "opcion", [("normal", tr("Pueden declararlas, siempre con un motivo y avisando antes")), ("ninguna", tr("Mundo en paz: nadie te declara la guerra ni se la declaran entre ellas"))], "normal",
			ayuda=tr("Los pueblos más belicosos atacan a quien ven débil, a quien les disputa una tierra o a quien rompió una promesa. Antes concentran tropas y te llega un aviso: si te armas o mejoras la relación, desisten. En un mundo en paz solo hay guerra si la declaras tú.")),
		Campo("fisica", tr("Física del viaje espacial"), "opcion", [("simplificada", tr("Simplificada")), ("clasica", tr("Clásica, con delta-v y ventanas de lanzamiento")), ("ficcion", tr("Ciencia ficción"))], "simplificada",
			ayuda=tr("La clásica pide planificar combustible y ventanas de transferencia. La de ciencia ficción admite motores especulativos.")),
		Campo("ftl", tr("Permitir viajes más rápidos que la luz"), "si_no", defecto=True, ayuda=tr("Si lo quitas, las estrellas solo se alcanzan con viajes muy largos: sondas, hibernación y naves generacionales.")),
		Campo("victorias", tr("Objetivos de victoria"), "multiple", [(i, tr(v["nombre"])) for i, v in sorted(s.contenido.de("victorias").items()) if not v.get("escenario")], [], obligatorio=False,
			detalle=lambda v, _vs: textos.descripcion(s.contenido, "victorias", str(v)), ayuda=tr("Son opcionales y ninguno termina la partida: al lograrlo puedes seguir jugando. Sin ninguno, la partida es abierta.")),
		Campo("semilla", tr("Semilla del universo"), "texto", obligatorio=False, ayuda=tr("Déjala vacía para un universo al azar: ninguna partida será igual a otra. Escribe la misma semilla para repetir un universo.")),
	], aceptar, introduccion=tr("Izquierda y derecha cambian cada valor; Intro lo abre. F1 explica cada campo. Baja hasta Aceptar para empezar."), etiqueta_aceptar=tr("Empezar la partida"))


def entrar_en_partida(s: Sesion, nueva: bool = False, avisos: list[str] | None = None) -> list[Any]:
	"""Lo que se abre al entrar en una partida: la narración de bienvenida (si es nueva) y el centro de mando."""
	p = s.partida
	cosas: list[Any] = []
	if nueva:
		lineas = [linea for linea in (_narracion(s, "bienvenida"), _narracion(s, f"intro_{p.era_mundo}")) if linea]
		if not s.opcion("narracion.activada", True):
			lineas = []
		lineas += hitos.al_entrar(s, True)
		# Un escenario (del juego o de un mod) puede presentarse con su propio sonido.
		sonido = str(s.contenido.de("escenarios").get(p.escenario, {}).get("sonido") or "") if p.escenario else ""
		if sonido in catalogo_sonidos.SONIDOS:
			s.audio.sonar(sonido)
		if lineas:
			cosas.append(Narracion(lineas))
	else:
		texto = tr("Partida cargada. {situacion}.", situacion=_situacion(s))
		if avisos:
			texto += " " + " ".join(avisos)
		cosas.append(Mensaje(texto, "cargado"))
		lineas = hitos.al_entrar(s, False)
		saludo = hitos.saludo(s, "continuar")
		if saludo is not None:
			lineas = list(saludo.lineas) + lineas
		if lineas:
			cosas.append(Narracion(lineas))
	cosas.append(centro_de_mando(s))
	return cosas


def cargar(s: Sesion, ranura: str) -> Any:
	"""Carga una ranura y entra en la partida."""
	try:
		avisos = s.cargar(ranura)
	except persistencia.ErrorGuardado as error:
		return Mensaje(tr("No se puede cargar: {motivo}", motivo=str(error)), "error")
	return [Control("base")] + entrar_en_partida(s, avisos=avisos)


def lista_partidas(s: Sesion) -> Vista:
	"""Partidas guardadas."""
	def filas() -> list[tuple[str, list[str]]]:
		return [(f.ranura, [f.nombre if f.valida else tr("{nombre} (dañada)", nombre=f.nombre), tr("turno {n}", n=f.turno), textos.nombre(s.contenido, "eras", f.era) if f.era else "", f.fecha.replace("T", " "), f.version])
			for f in persistencia.listar()]

	def detalle(ranura: str) -> str:
		ficha = next((f for f in persistencia.listar() if f.ranura == ranura), None)
		if ficha is None:
			return ""
		lineas = [tr("Partida {nombre}, guardada el {fecha} con la versión {version}.", nombre=ficha.nombre, fecha=ficha.fecha.replace("T", " "), version=ficha.version),
			tr("Turno {turno}, {anio}.", turno=ficha.turno, anio=textos.anio(ficha.anio))]
		if ficha.mods:
			nombres_mods = {m.id: tr(m.nombre) for m in s.contenido.mods}
			lineas.append(tr("Mods con los que se guardó: {mods}.", mods=", ".join(nombres_mods.get(m.split("@")[0], m.split("@")[0]) for m in ficha.mods)))
		if not ficha.valida:
			lineas.append(tr("El archivo está dañado: {motivo}. Al cargarla se intentará recuperar la copia de seguridad.", motivo=ficha.problema))
		return "\n".join(lineas)

	def borrar(ranura: str | None) -> Any:
		persistencia.borrar(str(ranura))
		return [Mensaje(tr("Partida borrada."), "exito"), Control("refrescar")]

	return Vista("partidas", tr("Partidas guardadas"), [tr("Nombre"), tr("Turno"), tr("Era"), tr("Guardada"), tr("Versión")], filas, detalle, [
		Accion("cargar", tr("Cargar"), tr("Carga esta partida y sigue jugando."), abrir=lambda ranura: cargar(s, str(ranura))),
		Accion("borrar", tr("Borrar"), tr("Borra esta partida y sus copias de seguridad. No se puede deshacer."),
			abrir=lambda ranura: Pregunta(tr("¿Borrar esta partida para siempre?"), lambda: borrar(ranura), tr("Sí, borrarla"))),
	], ayuda=tr("Tus partidas, la más reciente primero. El autoguardado es la partida llamada autoguardado."), vacia=tr("Todavía no has guardado ninguna partida."))


def guardar_rapido(s: Sesion) -> Mensaje:
	"""Guarda en la ranura de la partida."""
	try:
		s.guardar()
	except persistencia.ErrorGuardado as error:
		return Mensaje(str(error), "error")
	explicacion = hitos.tras_momento(s, "guardar")
	mensaje = Mensaje(tr("Partida guardada."), "guardado")
	return [mensaje, explicacion] if explicacion is not None else mensaje


def guardar_como(s: Sesion) -> Formulario:
	"""Guarda con otro nombre (otra ranura)."""
	def aceptar(valores: dict[str, Any]) -> Any:
		nombre = valores["nombre"].strip()
		s.partida.nombre = nombre
		try:
			s.guardar(persistencia.nombre_ranura(nombre))
		except persistencia.ErrorGuardado as error:
			return str(error)
		return Mensaje(tr("Partida guardada como {nombre}.", nombre=nombre), "guardado")

	return Formulario(tr("Guardar con otro nombre"), [Campo("nombre", tr("Nombre de la partida"), "texto", defecto=s.partida.nombre, ayuda=tr("Se guardará en una ranura nueva; la anterior no se toca."))], aceptar)


# --- Centro de mando y turnos -------------------------------------------------------------------------

def centro_de_mando(s: Sesion) -> Eleccion:
	"""Pantalla principal de la partida: desde aquí se llega a todo."""
	def opciones() -> list[OpcionSimple]:
		p = s.partida
		lista = [OpcionSimple(tr("Pasar al turno siguiente"), lambda: pasar_turno(s, 1), tr("Avanza el tiempo un turno. Lo que dura un turno depende de la era: de millones de años a un año."), callado=True)]
		pendientes = len(p.decisiones_pendientes) + len(_batallas_pendientes(s))
		if pendientes:
			lista.append(OpcionSimple(tr("Decisiones pendientes: {n}", n=pendientes), lambda: decisiones(s), tr("Hay algo que espera tu decisión. El tiempo no avanza más de un turno mientras siga pendiente.")))
		todas = [e for e in secciones(s) if e.clave != "decisiones"]
		lista += [_opcion_de_seccion(s, e) for e in todas if e.clave in DIRECTAS]
		resto = [e for e in todas if e.clave not in DIRECTAS]
		if len(resto) <= MAXIMO_SIN_AGRUPAR:
			lista += [_opcion_de_seccion(s, e) for e in resto]
		else:
			for _clave, titulo, ayuda_grupo, modulos in GRUPOS:
				if any(getattr(e, "modulo", "") in modulos for e in resto):
					lista.append(OpcionSimple(tr(titulo), lambda m=modulos, t=titulo: _grupo(s, m, t), tr(ayuda_grupo)))
		lista += [
			OpcionSimple(tr("Avanzar varios turnos"), lambda: avanzar_varios(s), tr("Avanza hasta diez, cincuenta o los turnos que digas. Se detiene solo si llega un aviso importante o una decisión.")),
			OpcionSimple(tr("Avance automático"), lambda: avance_automatico(s), tr("El tiempo pasa solo, un turno cada pocos segundos, y se detiene con cualquier tecla, ante un aviso importante o una decisión. La velocidad se cambia en Opciones, Juego."), callado=True),
			OpcionSimple(tr("Guardar la partida"), lambda: guardar_rapido(s), tr("Guarda ahora. También se guarda sola cada pocos turnos.")),
			OpcionSimple(tr("Menú de la partida"), lambda: menu_partida(s), tr("Guardar con otro nombre, cargar, opciones, sonidos, ayuda y volver al menú principal.")),
		]
		return lista

	return Eleccion(lambda: _situacion(s), opciones, escapable=False, atajos={
		"f2": lambda: seccion(s, "situacion"), "f3": lambda: seccion(s, "avisos"), "f4": lambda: decisiones(s), "f5": lambda: pasar_turno(s, 1),
		"f6": lambda: guardar_rapido(s), "f7": lambda: seccion(s, "progreso_era"), "f8": lambda: seccion(s, "guia"), "f9": lambda: avanzar_varios(s), "f10": lambda: avance_automatico(s),
		"escape": lambda: menu_partida(s),
	}, ayuda=tr("Centro de mando. F2 dice el resumen, F3 abre los avisos, F4 las decisiones pendientes, F5 pasa el turno, F6 guarda, F7 dice qué falta para la era siguiente, F8 da consejos, F9 avanza varios turnos, F10 pone el avance automático y Escape abre el menú de la partida."))


def _batallas_pendientes(s: Sesion) -> list[Any]:
	"""Batallas dirigidas por el jugador que esperan su decisión para la ronda de este turno."""
	if s.partida is None or s.partida.fase != "social":
		return []
	try:
		from . import vistas_relaciones
		return vistas_relaciones.batallas_pendientes(s)
	except Exception:
		log.exception("No se pudieron consultar las batallas en curso")
		return []


def decisiones(s: Sesion) -> Any:
	"""Abre las decisiones pendientes: sucesos, crisis y batallas que diriges."""
	batallas = _batallas_pendientes(s)
	if s.partida is None or (not s.partida.decisiones_pendientes and not batallas):
		return Mensaje(tr("No hay ninguna decisión pendiente."))
	if batallas and not s.partida.decisiones_pendientes:
		return seccion(s, "batallas")
	if batallas:
		# Hay de las dos clases: se elige cuál atender primero.
		return Eleccion(tr("Decisiones pendientes"), [
			OpcionSimple(tr("Sucesos y crisis: {n}", n=len(s.partida.decisiones_pendientes)), lambda: seccion(s, "decisiones"), tr("Sucesos y crisis que esperan tu respuesta.")),
			OpcionSimple(tr("Batallas que diriges: {n}", n=len(batallas)), lambda: seccion(s, "batallas"), tr("Batallas que esperan tu decisión para la ronda de este turno.")),
		])
	if s.partida.fase == "biologica" and "extincion" in s.partida.decisiones_pendientes:
		return seccion(s, "ecosistema")
	return seccion(s, "decisiones")


def avanzar_varios(s: Sesion) -> Eleccion:
	"""Elegir cuántos turnos avanzar de una vez."""
	def con(n: int) -> Any:
		return [Control("volver"), *pasar_turno(s, n)]

	def otro() -> Formulario:
		return Formulario(tr("Avanzar turnos"), [Campo("n", tr("Cuántos turnos"), "entero", defecto=20, minimo=1, maximo=1000)], lambda v: [Control("volver"), *pasar_turno(s, int(v["n"]))])

	def ayuda_de(n: int) -> str:
		return tr("Avanza {n} turnos seguidos. Se detiene antes solo si empieza algo grave o hay que decidir; qué lo detiene se elige en Opciones, Juego.", n=n)

	return Eleccion(tr("Avanzar varios turnos"), [
		OpcionSimple(tr("Cinco turnos"), lambda: con(5), ayuda_de(5), callado=True), OpcionSimple(tr("Diez turnos"), lambda: con(10), ayuda_de(10), callado=True),
		OpcionSimple(tr("Veinticinco turnos"), lambda: con(25), ayuda_de(25), callado=True), OpcionSimple(tr("Cincuenta turnos"), lambda: con(50), ayuda_de(50), callado=True),
		OpcionSimple(tr("Otra cantidad"), otro, tr("Escribe cuántos turnos quieres avanzar, hasta mil.")),
	], introduccion=tr("El avance se detiene solo ante algo grave que empieza o una decisión que no puede esperar"))


def pasar_turno(s: Sesion, cuantos: int = 1) -> list[Any]:
	"""Avanza el tiempo y cuenta lo que ha pasado sin inundar: lo importante primero y con un tope."""
	p = s.partida
	if p is None:
		return []
	if p.terminada:
		return [Mensaje(tr("La crónica de este pueblo ha terminado. Puedes repasarla en la cronología o empezar otra partida."), "error")]
	turno_antes, era_antes, fase_antes = p.turno, p.era_mundo, p.fase
	avisos = s.pasar_turnos(cuantos)
	hechos = p.turno - turno_antes
	partes = [tr("Turno {turno}, {anio}.", turno=p.turno, anio=textos.anio(p.anio))]
	causa = None
	if cuantos > 1 and hechos < cuantos:
		partes.append(_motivo_de_parada(s, hechos, cuantos))
		causas = sorted(getattr(s.motor, "motivo_parada", []) or [], key=lambda a: (-a.prioridad, a.id))
		causa = causas[0] if causas else None
	elif cuantos > 1:
		partes.append(tr("Han pasado los {n} turnos sin nada que te detenga.", n=hechos))
	# Lo que detuvo el avance ya se ha dicho: no se repite en el resumen.
	para_decir = [a for a in s.avisos_para_decir(avisos) if a is not causa]
	partes += [textos.aviso(a) for a in para_decir]
	resto = len([a for a in avisos if a.prioridad >= E.NORMAL]) - len(para_decir) - (1 if causa is not None else 0)
	if resto > 0:
		partes.append(tr("Y {n} avisos más en la bandeja.", n=resto))
		if s.opcion("juego.agrupar_avisos", True):
			# Agrupados por categoría: se sabe de qué van sin oírlos uno a uno.
			dichos = {a.id for a in para_decir}
			cuenta: dict[str, int] = {}
			for aviso in avisos:
				if aviso.prioridad >= E.NORMAL and aviso.id not in dichos:
					cuenta[aviso.categoria] = cuenta.get(aviso.categoria, 0) + aviso.repeticiones
			grupos = sorted(cuenta.items(), key=lambda par: (-par[1], par[0]))[:5]
			partes.append(", ".join(tr("{n} de {categoria}", n=n, categoria=textos.clave_legible(categoria).lower()) for categoria, n in grupos) + ".")
	if not avisos and s.opcion("juego.decir_resumen_turno", True):
		partes.append(tr("Sin novedades."))
	if p.decisiones_pendientes:
		partes.append(tr("Hay una decisión pendiente: pulsa F4."))
	elif _batallas_pendientes(s):
		partes.append(tr("Una batalla que diriges espera tu decisión: pulsa F4."))
	consejo = _consejo_del_turno(s, avisos)
	if consejo:
		partes.append(consejo)
	sonido = "turno_fin"
	if avisos:
		mayor = max(avisos, key=lambda a: (a.prioridad, -a.id))
		try:
			sonido = s.sonido_de_aviso(mayor) or sonido
		except Exception:
			log.debug("Sin sonido para el aviso", exc_info=True)
	cosas: list[Any] = [Mensaje(" ".join(partes), sonido)]
	_musica_de_situacion(s, avisos)
	narrada = False
	if p.era_mundo != era_antes:
		linea = _narracion(s, f"intro_{p.era_mundo}")
		if linea and s.opcion("narracion.activada", True):
			cosas.append(Narracion([linea], espera=True))
			narrada = True
		if p.fase != fase_antes:
			cosas.append(Mensaje(tr("El centro de mando tiene ahora secciones nuevas: asentamientos, economía, ciencia, política y más."), sin_interrumpir=True))
	# Hitos narrados: como mucho uno por avance; si ya suena la entrada en una era, esperan en la cola.
	hito = hitos.pendientes_tras_turno(s, avisos, narrar=not narrada)
	if hito is not None:
		cosas.append(hito)
	if p.terminada:
		cosas.append(Documento(tr("Fin de la crónica"), "\n".join(textos.hecho(h) for h in p.historia[-40:])))
	cosas.extend(epilogo_pendiente(s))
	s.avisar_cambio("turno")
	return cosas


def cronica_resumida(s: Sesion) -> str:
	"""La historia de la civilización del jugador en una página: eras con su turno, hitos mayores y victorias."""
	p = s.partida
	jugador = s.jugador
	if p is None or jugador is None:
		return ""
	propios = p.asentamientos_de(jugador.id)
	lineas = [tr("Crónica de {pueblo}, en el turno {turno}, {anio}.", pueblo=jugador.nombre, turno=p.turno, anio=textos.anio(p.anio)),
		tr("Hoy sois {poblacion} habitantes en {n} asentamientos, en la era {era}.", poblacion=textos.cantidad(sum(a.cohortes.total() for a in propios)), n=len(propios), era=textos.nombre(s.contenido, "eras", jugador.era)), ""]
	eras = [h for h in p.historia if h.tipo == "era" and h.faccion in ("", jugador.id)]
	if eras:
		lineas.append(tr("Las eras que habéis cruzado:"))
		lineas += [tr("Turno {turno}, {anio}: {texto}", turno=h.turno, anio=textos.anio(h.anio), texto=textos.hecho(h)) for h in eras]
		lineas.append("")
	logradas = p.banderas.get("victorias_logradas", {})
	if logradas:
		lineas.append(tr("Lo que habéis logrado:"))
		lineas += [tr("Turno {turno}: {victoria}.", turno=turno, victoria=textos.nombre(s.contenido, "victorias", clave)) for clave, turno in sorted(logradas.items(), key=lambda par: (par[1], par[0]))]
		lineas.append("")
	if jugador.ascension:
		camino = dominios.CAMINOS.get(jugador.ascension, {})
		lineas += [tr("El camino elegido: {camino}. {descripcion}", camino=tr(camino.get("nombre", jugador.ascension)), descripcion=tr(camino.get("descripcion", ""))), ""]
	mayores = [h for h in p.historia if h.prioridad >= E.CRITICO and h.tipo != "era" and h.faccion == jugador.id]
	if len(mayores) > 24:
		# Demasiados para leerlos todos: una muestra repartida por toda la historia, sin perder el primero ni el último.
		paso = (len(mayores) - 1) / 23
		mayores = [mayores[round(i * paso)] for i in range(24)]
	if mayores:
		lineas.append(tr("Momentos que marcaron vuestra historia:"))
		lineas += [tr("Turno {turno}, {anio}: {texto}", turno=h.turno, anio=textos.anio(h.anio), texto=textos.hecho(h)) for h in mayores]
	return "\n".join(lineas).strip()


def epilogo_pendiente(s: Sesion) -> list[Any]:
	"""Cierre de una victoria o de la ascensión, una vez por cada una: la voz, la crónica y la elección de seguir o no.

	Ninguna victoria termina la partida. Aquí se dice con claridad y se deja elegir.
	"""
	p = s.partida
	jugador = s.jugador
	if p is None or jugador is None or p.terminada:
		return []
	vistos: list[str] = p.banderas.setdefault("epilogos_vistos", [])
	nuevos = [f"victoria:{clave}" for clave in sorted(p.banderas.get("victorias_logradas", {})) if f"victoria:{clave}" not in vistos]
	if jugador.ascension and f"ascension:{jugador.ascension}" not in vistos:
		nuevos.append(f"ascension:{jugador.ascension}")
	if not nuevos:
		return []
	vistos.extend(nuevos)
	es_ascension = any(n.startswith("ascension:") for n in nuevos)
	nombres = [textos.nombre(s.contenido, "victorias", n.split(":", 1)[1]) for n in nuevos if n.startswith("victoria:")]
	if es_ascension:
		titulo = tr("Epílogo: {camino}", camino=tr(dominios.CAMINOS.get(jugador.ascension, {}).get("nombre", jugador.ascension)))
		introduccion = tr("{pueblo} ha elegido lo que quiere ser. La historia que empezó en una charca llega aquí a su última página escrita; las siguientes, si las quieres, están en blanco.", pueblo=jugador.nombre)
	else:
		titulo = tr("Objetivo logrado: {victorias}", victorias=", ".join(nombres))
		introduccion = tr("{pueblo} ha logrado lo que se propuso: {victorias}. La partida no termina: puedes seguir, y quedan más cosas por lograr.", pueblo=jugador.nombre, victorias=", ".join(nombres))

	def al_menu() -> Any:
		try:
			s.guardar()
		except Exception:
			log.exception("No se pudo guardar antes de volver al menú")
			return Mensaje(tr("No se ha podido guardar la partida; el error ha quedado registrado. Sigues en ella."), "error")
		return [Mensaje(tr("Partida guardada.")), Control("inicio")]

	cosas: list[Any] = [Eleccion(titulo, [
		OpcionSimple(tr("Leer la crónica de tu civilización"), lambda: Documento(tr("Crónica de {pueblo}", pueblo=jugador.nombre), cronica_resumida(s)), tr("Las eras que habéis cruzado con su turno, lo logrado y los momentos que marcaron vuestra historia.")),
		OpcionSimple(tr("Seguir jugando"), lambda: Control("volver"), tr("Vuelve a la partida. Nada se cierra: el universo sigue ahí.")),
		OpcionSimple(tr("Guardar y volver al menú principal"), al_menu, tr("Guarda la partida y sale al menú. Podrás continuarla cuando quieras.")),
	], introduccion=introduccion, ayuda=tr("Ninguna victoria termina la partida. Elige si sigues o si lo dejas aquí por ahora."))]
	linea = _narracion(s, "epilogo_ascension" if es_ascension else "epilogo_victoria")
	if linea and s.opcion("narracion.activada", True):
		cosas.append(Narracion([linea], espera=True))
	return cosas


def _motivo_de_parada(s: Sesion, hechos: int, pedidos: int) -> str:
	"""Por qué se ha detenido antes de tiempo un avance de varios turnos, dicho con el aviso que lo causó."""
	p = s.partida
	if p.terminada:
		return tr("El avance se ha detenido en el turno {turno}, tras {n} de {total} turnos: la crónica ha terminado.", turno=p.turno, n=hechos, total=pedidos)
	causas = sorted(getattr(s.motor, "motivo_parada", []) or [], key=lambda a: (-a.prioridad, a.id))
	if causas:
		return tr("El avance se ha detenido en el turno {turno}, tras {n} de {total} turnos, por esto: {motivo}", turno=p.turno, n=hechos, total=pedidos, motivo=textos.aviso(causas[0]))
	return tr("El avance se ha detenido en el turno {turno}, tras {n} de {total} turnos: hay una decisión que no puede esperar.", turno=p.turno, n=hechos, total=pedidos)


def _musica_de_situacion(s: Sesion, avisos: list[E.Aviso]) -> None:
	"""Elige la música según lo que está pasando: crisis, guerra, descubrimiento o la de la era."""
	p = s.partida
	jugador = s.jugador
	if any(c.activa and not c.resuelta and (not jugador or c.faccion == jugador.id) for c in p.crisis.values()):
		# Una crisis puede traer su propia música (campo «musica» de su contenido, también en mods).
		s.musica(s.musica_de_crisis() or "crisis")
	elif jugador and any(r.en_guerra for r in jugador.relaciones.values()):
		s.musica("guerra")
	elif any(a.categoria in ("descubrimiento", "exploracion") and a.prioridad >= E.IMPORTANTE for a in avisos):
		s.musica("descubrimiento")
	else:
		s._momento_musica = ""
		s.ambientar()


def menu_partida(s: Sesion) -> Eleccion:
	"""Menú de pausa."""
	def salir_al_menu() -> Any:
		s.autoguardar()
		return Control("inicio")

	return Eleccion(tr("Menú de la partida"), [
		OpcionSimple(tr("Seguir jugando"), lambda: Control("volver"), tr("Vuelve al centro de mando.")),
		OpcionSimple(tr("Guardar"), lambda: guardar_rapido(s), tr("Guarda en la ranura de esta partida.")),
		OpcionSimple(tr("Guardar con otro nombre"), lambda: guardar_como(s), tr("Guarda en una ranura nueva, sin tocar la anterior.")),
		OpcionSimple(tr("Cargar otra partida"), lambda: lista_partidas(s), tr("Deja esta partida y carga otra. Se guarda sola antes.")),
		OpcionSimple(tr("Reglas de esta partida"), lambda: reglas_partida(s), tr("Dificultad, física, semilla y mods con los que se juega.")),
		OpcionSimple(tr("Opciones"), lambda: opciones_juego(s), tr("Voz, sonido, música, narración, juego, accesibilidad y teclas.")),
		OpcionSimple(tr("Aprender los sonidos"), lambda: aprender_sonidos(s), tr("Escucha cada sonido del juego con su nombre y lo que significa.")),
		OpcionSimple(tr("Cómo se juega"), lambda: ayuda(s), tr("El manual, las teclas y consejos.")),
		OpcionSimple(tr("Volver al menú principal"), salir_al_menu, tr("Guarda la partida y vuelve al menú principal.")),
	])


def _nombre_de_mod(s: Sesion, marca: str) -> str:
	"""Nombre y versión de un mod a partir de su marca interna («identificador@versión»)."""
	identificador, _arroba, version = marca.partition("@")
	nombre = next((tr(m.nombre) for m in s.contenido.mods if m.id == identificador), identificador.replace("_", " "))
	return tr("{nombre}, versión {version}", nombre=nombre, version=version) if version else nombre


def reglas_partida(s: Sesion) -> Documento:
	"""Reglas con las que se creó la partida, incluida la bonificación declarada de la IA."""
	p = s.partida
	plantilla, huecos = creacion.descripcion_dificultad(p.config.dificultad)
	lineas = [
		tr("Partida {nombre}. Semilla del universo: {semilla}.", nombre=p.nombre, semilla=str(p.semilla)),
		tr("Dificultad {dificultad}.", dificultad=textos.clave_legible(p.config.dificultad)) + (" " + textos.rellenar(plantilla, huecos) if s.opcion("juego.mostrar_bonificaciones_ia", True) else ""),
		tr("Física del viaje espacial: {modo}. Viajes más rápidos que la luz: {ftl}.", modo=textos.clave_legible(p.config.modo_fisica), ftl=textos.si_no(p.config.ftl)),
		tr("Frecuencia de las crisis: {crisis}.", crisis=textos.clave_legible(p.config.crisis)),
		tr("Las demás civilizaciones pueden declarar guerras con motivo.") if p.config.guerras != "ninguna" else tr("Mundo en paz: las demás civilizaciones no declaran guerras."),
		tr("Mods activos: {mods}.", mods=", ".join(_nombre_de_mod(s, m) for m in p.mods_activos) if p.mods_activos else tr("ninguno")),
	]
	return Documento(tr("Reglas de esta partida"), "\n".join(lineas))


# --- Opciones ---------------------------------------------------------------------------------------

def _campo_de_opcion(s: Sesion, opcion: configuracion.Opcion) -> Campo | None:
	"""Convierte la declaración de una opción en un campo de formulario."""
	valor = s.cfg.get(opcion.clave)
	etiqueta, ayuda_campo = tr(opcion.etiqueta), tr(opcion.ayuda) if opcion.ayuda else ""
	if opcion.reinicio:
		ayuda_campo = (ayuda_campo + " " if ayuda_campo else "") + tr("Se aplica la próxima vez que abras el juego.")
	if opcion.tipo == configuracion.SI_NO:
		return Campo(opcion.clave, etiqueta, "si_no", defecto=bool(valor), ayuda=ayuda_campo)
	if opcion.tipo == configuracion.ENTERO:
		return Campo(opcion.clave, etiqueta, "entero", defecto=valor, minimo=opcion.minimo, maximo=opcion.maximo, paso=opcion.paso or 1, ayuda=ayuda_campo)
	if opcion.tipo == configuracion.DECIMAL:
		return Campo(opcion.clave, etiqueta, "decimal", defecto=valor, minimo=opcion.minimo, maximo=opcion.maximo, paso=opcion.paso or 0.05, ayuda=ayuda_campo)
	if opcion.tipo == configuracion.TEXTO:
		return Campo(opcion.clave, etiqueta, "texto", defecto=valor, obligatorio=False, ayuda=ayuda_campo)
	if opcion.tipo == configuracion.OPCION:
		elecciones = [(v, tr(t)) for v, t in opcion.opciones]
		if opcion.clave == "general.idioma":
			elecciones = [("auto", tr("El de Windows"))] + list(i18n.disponibles().items())
		elif opcion.clave == "sonido.pack":
			elecciones = [("", tr("Sintetizado, de serie"))] + [(p["id"], tr(p.get("nombre", p["id"]))) for p in packs.listar() if p["id"] != packs.DE_SERIE]
		elif opcion.clave == "sonido.dispositivo":
			elecciones = [("", tr("El predeterminado de Windows"))]
		if not elecciones:
			return None
		if valor not in [v for v, _t in elecciones]:
			elecciones.append((valor, str(valor)))
		return Campo(opcion.clave, etiqueta, "opcion", elecciones, valor, ayuda=ayuda_campo)
	if opcion.clave == "general.categorias_componentes":
		from ..servicios import componentes
		return Campo(opcion.clave, etiqueta, "multiple", [(t, tr(n)) for t, n in componentes.NOMBRE_TIPO.items()], list(valor or []), obligatorio=False, ayuda=ayuda_campo)
	return None


def opciones_juego(s: Sesion) -> Eleccion:
	"""Opciones por secciones. Cada cambio se aplica y se guarda al momento."""
	def abrir(clave_seccion: str, titulo: str) -> Formulario:
		campos = [c for c in (_campo_de_opcion(s, o) for o in s.cfg.de_seccion(clave_seccion)) if c is not None]

		def cambiar(clave: str, valor: Any) -> None:
			try:
				s.cfg.poner(clave, valor)
				if clave == "sonido.pack":
					s.audio.cambiar_pack(str(valor) or packs.DE_SERIE)
				if clave == "general.idioma":
					s.cargar_idioma()
			except Exception:
				log.exception("No se pudo cambiar la opción %s", clave)

		return Formulario(tr(titulo), campos, None, al_cambiar=cambiar, etiqueta_aceptar=tr("Hecho"),
			introduccion=tr("Cada cambio se aplica al momento. Izquierda y derecha cambian el valor; F1 lo explica"))

	def restablecer() -> Any:
		# Lo que no es una preferencia se conserva: quién eres, tu última partida, qué mods tienes apagados y lo que el
		# juego ya te ha enseñado. Si no, volvería a salir el formulario del primer arranque y se perdería «Continuar».
		conservar = ("general.nombre_jugador", "general.genero_jugador", "general.ultima_partida", "general.version_vista",
			"actualizaciones.ultima_comprobacion", "mods.desactivados", "mods.orden", "mods.aviso_expansion_visto")
		guardado = {clave: s.cfg.get(clave) for clave in conservar}
		s.cfg.restablecer()
		for clave, valor in guardado.items():
			try:
				s.cfg.poner(clave, valor)
			except Exception:
				log.exception("No se pudo conservar la opción %s", clave)
		s.cargar_idioma()
		s.aplicar_opciones_generales()
		s.audio.aplicar_config(s.config_audio())
		return Mensaje(tr("Todas las opciones han vuelto a sus valores de serie."), "exito")

	lista = [OpcionSimple(tr(titulo), lambda c=clave, t=titulo: abrir(c, t), tr("Abre las opciones de {seccion}.", seccion=tr(titulo).lower()))
		for clave, titulo in configuracion.SECCIONES.items() if clave not in ("teclado", "mods") and any(_campo_de_opcion(s, o) for o in s.cfg.de_seccion(clave))]
	lista += [
		OpcionSimple(tr("Voces del juego"), lambda: hitos.voces_del_juego(s), tr("Escucha todas las frases narradas, agrupadas por voz, y comprueba cómo pronuncian.")),
		OpcionSimple(tr("Estado de la voz neuronal del narrador"), lambda: estado_narrador(s), tr("Dice si el motor de voz neuronal está instalado y funcionando y, si falta, te lleva a instalarlo.")),
		OpcionSimple(tr("Probar la voz del narrador"), lambda: probar_narrador(s), tr("Genera y reproduce una frase con tu nombre para comprobar cómo lo pronuncia."), callado=True),
		OpcionSimple(tr("Atajos de teclado"), lambda: atajos(s), tr("Consulta y cambia las teclas rápidas de la interfaz nativa.")),
		OpcionSimple(tr("Registro para informar de fallos"), lambda: menu_registro(s), tr("Dónde está el registro de la sesión y cómo prepararlo para enviarlo.")),
		OpcionSimple(tr("Restablecer todas las opciones"), lambda: Pregunta(tr("¿Volver todas las opciones a sus valores de serie?"), restablecer), tr("Deja todo como recién instalado. Tus partidas no se tocan.")),
	]
	return Eleccion(tr("Opciones"), lista)


def _situacion_narrador(s: Sesion) -> str:
	"""Estado real del narrador neuronal: ``apagado``, ``sin_modelo``, ``sin_voces``, ``sin_procesador``, ``fallo`` o ``activo``."""
	from ..audio import narrador

	try:
		return narrador.situacion(getattr(s.audio.narrador, "idioma", i18n.codigo()), bool(getattr(s.audio.narrador, "activa", False)))
	except Exception:
		log.debug("No se pudo mirar el estado del narrador", exc_info=True)
		return "apagado"


def estado_narrador(s: Sesion) -> Any:
	"""Dice en qué estado está la voz neuronal y, si falta el modelo, lleva a instalarlo."""
	situacion = _situacion_narrador(s)
	textos_estado = {
		"activo": tr("La voz neuronal del narrador está instalada y activada."),
		"apagado": tr("La voz neuronal del narrador está desactivada en las opciones de narración. Las frases las dice tu lector de pantalla."),
		"sin_voces": tr("El motor de voz está instalado, pero no tiene voces para este idioma. Las frases nuevas las dice tu lector de pantalla."),
		"sin_procesador": tr("Este procesador no tiene las instrucciones que pide el motor de voz neuronal. Se usan las frases grabadas y tu lector de pantalla."),
		"fallo": tr("El motor de voz neuronal está instalado, pero la última prueba falló en este equipo. Se usan las frases grabadas y tu lector de pantalla."),
	}
	if situacion != "sin_modelo":
		return Mensaje(textos_estado[situacion], sin_interrumpir=True)
	return Pregunta(tr("El motor de voz neuronal no está instalado: el narrador usa las frases ya grabadas y tu lector de pantalla dice el resto. Se instala desde Componentes, Voces, y ocupa unos 95 megas. ¿Abrir ahora los componentes?"), lambda: buscar_componentes(s))


def probar_narrador(s: Sesion) -> Any:
	"""Dice una frase personalizada con la voz del narrador (o con el lector si no hay motor de voz)."""
	if _situacion_narrador(s) == "sin_modelo":
		return estado_narrador(s)
	texto = "Hola, {jugador}. Así suena mi voz cuando te cuento la historia de tu pueblo."
	try:
		como = s.audio.narrar("", texto, "narrador", s.huecos_narracion())
	except Exception:
		log.exception("Fallo al probar la voz")
		return Mensaje(tr("No se ha podido probar la voz; el error ha quedado registrado."), "error")
	if como == "lector":
		return Mensaje(tr("La voz neuronal todavía no está lista o no está instalada; mientras tanto, las frases las dice tu lector de pantalla. Si se está generando, vuelve a probar en unos segundos."), sin_interrumpir=True)
	return None


def atajos(s: Sesion) -> Vista:
	"""Atajos de teclado configurables."""
	def filas() -> list[tuple[str, list[str]]]:
		return [(accion, [tr(etiqueta), textos.atajo_legible(s.cfg.atajo(accion))]) for accion, (etiqueta, _serie) in configuracion.ATAJOS.items()]

	def cambiar(accion: str | None, valores: dict[str, Any]) -> Any:
		ocupado = s.cfg.poner_atajo(str(accion), textos.atajo_canonico(valores["atajo"]))
		if ocupado:
			return Mensaje(tr("Ese atajo ya lo usa «{accion}»; elige otro.", accion=tr(configuracion.ATAJOS.get(ocupado, (ocupado, ""))[0])), "error")
		return [Mensaje(tr("Atajo cambiado."), "exito"), Control("refrescar")]

	return Vista("atajos", tr("Atajos de teclado"), [tr("Acción"), tr("Atajo")], filas, None, [
		Accion("cambiar", tr("Cambiar el atajo"), tr("Escribe el atajo nuevo, por ejemplo Ctrl+T o F7."),
			abrir=lambda accion: Formulario(tr("Cambiar atajo"), [Campo("atajo", tr("Atajo nuevo"), "texto", defecto=textos.atajo_legible(s.cfg.atajo(str(accion))), ayuda=tr("Combina Ctrl, Alt o Mayús con una letra, una cifra o una tecla de función."))],
				lambda valores: cambiar(accion, valores))),
	], ayuda=tr("Estos atajos valen en la interfaz nativa. En la interfaz hablada, las teclas del centro de mando son fijas y se oyen con F1."))


def menu_registro(s: Sesion) -> Eleccion:
	"""Registro de la sesión, para avisar de fallos."""
	def comprimir() -> Mensaje:
		destino = registro.comprimir_sesion()
		if destino is None:
			return Mensaje(tr("No hay registro de esta sesión."), "error")
		return Mensaje(tr("Registro comprimido en la carpeta data, exportaciones, con el nombre {nombre}. No contiene datos personales ni rutas de tu equipo.", nombre=destino.name), "exito")

	return Eleccion(tr("Registro para informar de fallos"), [
		OpcionSimple(tr("Cómo avisar de un fallo"), lambda: Documento(tr("Cómo avisar de un fallo"), tr(
			"Cuando notes algo raro, pulsa F12: deja una marca en el registro en ese momento.\nDespués vuelve aquí y elige Comprimir el registro de esta sesión.\nEnvía ese archivo ZIP por la página de incidencias del proyecto, contando qué estabas haciendo.\nEl registro no contiene datos personales ni rutas de tu equipo.")), tr("Los pasos para marcar el momento del fallo y enviar el registro.")),
		OpcionSimple(tr("Comprimir el registro de esta sesión"), comprimir, tr("Crea un ZIP listo para adjuntar.")),
		OpcionSimple(tr("Abrir la carpeta de registros"), lambda: Control("abrir_url", dato=str(rutas.registros())), tr("Abre la carpeta data, logs, en el Explorador.")),
		OpcionSimple(tr("Abrir la página de incidencias"), lambda: Control("abrir_url", dato=FALLOS), tr("Abre en tu navegador la página donde avisar de fallos.")),
	])


# --- Sonidos ----------------------------------------------------------------------------------------

def aprender_sonidos(s: Sesion) -> Eleccion:
	"""Todos los sonidos del juego, por grupos, con su nombre y su significado."""
	def grupo(clave: str, titulo: str) -> Eleccion:
		def sonar(sonido: Any) -> Mensaje:
			if sonido.bucle:
				s.audio.poner_ambiente(sonido.id)
			else:
				s.audio.sonar(sonido.id)
			return Mensaje(tr(sonido.descripcion), sin_interrumpir=True)

		lista = [OpcionSimple(tr(sonido.nombre), lambda so=sonido: sonar(so), tr(sonido.descripcion), callado=True) for sonido in catalogo_sonidos.de_grupo(clave)]
		if any(so.bucle for so in catalogo_sonidos.de_grupo(clave)):
			lista.append(OpcionSimple(tr("Parar el ambiente"), lambda: (s.audio.parar_ambiente(), s.ambientar(), None)[2], tr("Deja de sonar el ambiente de prueba.")))
		return Eleccion(tr(titulo), lista, introduccion=tr("Intro hace sonar cada uno y dice lo que significa"))

	def cambiar_pack() -> Formulario:
		campo = _campo_de_opcion(s, s.cfg.declaracion("sonido.pack"))
		return Formulario(tr("Pack de sonidos"), [campo] if campo else [], None, etiqueta_aceptar=tr("Hecho"),
			al_cambiar=lambda clave, valor: (s.cfg.poner(clave, valor), s.audio.cambiar_pack(str(valor) or packs.DE_SERIE)) and None)

	lista = [OpcionSimple(tr(titulo), lambda c=clave, t=titulo: grupo(c, t), tr("Escucha los sonidos de este grupo.")) for clave, titulo in catalogo_sonidos.GRUPOS.items()]
	lista.append(OpcionSimple(tr("Cambiar de pack de sonidos"), cambiar_pack, tr("Elige entre el pack sintetizado, el grabado y los que instales. Las guías de orientación suenan igual en todos.")))
	return Eleccion(tr("Aprender los sonidos"), lista, introduccion=tr("Cada sonido del juego significa una cosa y solo una"))


# --- Mods, componentes y actualizaciones ----------------------------------------------------------------

def mods(s: Sesion) -> Vista:
	"""Gestor de mods."""
	from ..servicios import gestor_mods

	def lista() -> list[Any]:
		return gestor_mods.listar(s.cfg)

	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		for mod in lista():
			estado = tr("con errores") if mod.errores else (tr("activo") if mod.activo else tr("desactivado"))
			resultado.append((mod.id, [mod.nombre, estado, mod.version, mod.autor]))
		return resultado

	def detalle(identificador: str) -> str:
		mod = next((m for m in lista() if m.id == identificador), None)
		return gestor_mods.explicar(mod, {m.id: m.nombre for m in lista()}) if mod else ""

	def alternar(identificador: str | None) -> Any:
		mod = next((m for m in lista() if m.id == identificador), None)
		if mod is None:
			return None
		avisos = gestor_mods.activar(mod.id, not mod.activo, s.cfg)
		diagnostico = s.recargar_contenido()
		texto = tr("Mod {nombre} desactivado.", nombre=mod.nombre) if mod.activo else tr("Mod {nombre} activado.", nombre=mod.nombre)
		if s.partida is not None:
			texto += " " + tr("La partida en curso sigue con los mods con los que se cargó; el cambio vale para la próxima que abras.")
		return [Mensaje(" ".join([texto, *avisos, *[d for d in diagnostico if mod.nombre in d]]), "exito"), Control("refrescar")]

	def mover(identificador: str | None, pasos: int) -> Any:
		movido, texto = gestor_mods.mover(str(identificador), pasos, s.cfg)
		if not movido:
			return Mensaje(texto, "error")
		s.recargar_contenido()
		if s.partida is not None:
			texto += " " + tr("La partida en curso sigue con los mods con los que se cargó; el cambio vale para la próxima que abras.")
		return [Mensaje(texto, "exito"), Control("refrescar")]

	def instalar(valores: dict[str, Any]) -> Any:
		ruta = Path(str(valores["ruta"]).strip().strip('"'))
		try:
			ficha = gestor_mods.instalar_zip(ruta, s.cfg)
		except gestor_mods.ErrorMod as error:
			return Documento(tr("El mod no se ha instalado"), "\n".join([str(error), *getattr(error, "diagnostico", [])]))
		except OSError as error:
			return tr("No se puede leer ese archivo: {motivo}", motivo=str(error))
		s.recargar_contenido()
		return [Mensaje(tr("Mod {nombre} instalado y activado.", nombre=ficha.nombre), "exito"), Control("refrescar")]

	def desinstalar(identificador: str | None) -> Any:
		gestor_mods.desinstalar(str(identificador))
		s.recargar_contenido()
		return [Mensaje(tr("Mod desinstalado."), "exito"), Control("refrescar")]

	def exportar(identificador: str | None) -> Mensaje:
		destino = gestor_mods.exportar(str(identificador), rutas.asegurar(rutas.exportaciones()))
		return Mensaje(tr("Mod exportado a la carpeta data, exportaciones, como {nombre}.", nombre=Path(destino).name), "exito")

	return Vista("mods", tr("Mods"), [tr("Nombre"), tr("Estado"), tr("Versión"), tr("Autor")], filas, detalle, [
		Accion("alternar", tr("Activar o desactivar"), tr("No borra nada: solo decide si el mod se carga."), abrir=alternar),
		Accion("subir", tr("Cargar antes"), tr("Sube el mod un puesto en el orden de carga. Cuando dos mods cambian lo mismo, manda el que se carga después."), abrir=lambda i: mover(i, -1)),
		Accion("bajar", tr("Cargar después"), tr("Baja el mod un puesto en el orden de carga. Cuando dos mods cambian lo mismo, manda el que se carga después."), abrir=lambda i: mover(i, 1)),
		Accion("exportar", tr("Exportar a un ZIP"), tr("Crea un archivo para compartir el mod."), abrir=exportar),
		Accion("desinstalar", tr("Desinstalar"), tr("Borra el mod de tu equipo."), abrir=lambda i: Pregunta(tr("¿Desinstalar este mod? Se borrará su carpeta."), lambda: desinstalar(i))),
		Accion("instalar", tr("Instalar un mod desde un archivo ZIP"), tr("Comprueba el mod entero antes de instalarlo; si tiene errores no se instala y se explica por qué."), necesita_fila=False,
			abrir=lambda _i: Formulario(tr("Instalar un mod"), [Campo("ruta", tr("Ruta del archivo ZIP"), "texto", ayuda=tr("Escribe o pega con Control V la ruta completa del archivo."))], instalar)),
		Accion("avisos", tr("Avisos de contenido"), tr("Claves de efectos de los mods que ningún sistema del juego conoce: cargan, pero no hacen nada. Ayuda a encontrar erratas."), necesita_fila=False,
			abrir=lambda _i: Documento(tr("Avisos de contenido"), "\n".join(s.contenido.avisos) or tr("No hay ningún aviso: todas las claves de los mods activos son conocidas."))),
		Accion("editor", tr("Abrir el editor de mods"), tr("Abre el editor accesible para crear y modificar mods."), necesita_fila=False, abrir=lambda _i: abrir_editor()),
		Accion("carpeta", tr("Abrir la carpeta de mods"), tr("Abre la carpeta data, mods, en el Explorador."), necesita_fila=False, abrir=lambda _i: Control("abrir_url", dato=str(rutas.asegurar(rutas.mods())))),
	], ayuda=tr("Los mods son solo datos: nunca se ejecuta código suyo. Un mod con errores se rechaza entero y el juego sigue sin él."),
		vacia=tr("No hay mods instalados. Pulsa N para instalar uno o abrir el editor; también puedes descargarlos en Componentes."))


def abrir_editor() -> Mensaje:
	"""Lanza el editor de mods, que es un programa aparte."""
	try:
		if getattr(sys, "frozen", False):
			subprocess.Popen([str(rutas.raiz() / "EditorOmniGenesis.exe")], cwd=str(rutas.raiz()))
		else:
			subprocess.Popen([sys.executable, str(rutas.raiz() / "editor_mods.py")], cwd=str(rutas.raiz()))
	except OSError:
		log.exception("No se pudo abrir el editor")
		return Mensaje(tr("No se ha podido abrir el editor de mods."), "error")
	return Mensaje(tr("Abriendo el editor de mods en otra ventana."), "exito")


def _fuente(s: Sesion) -> tuple[str, str]:
	"""Fuente de actualizaciones elegida en las opciones."""
	return str(s.opcion("actualizaciones.fuente", "github") or "github"), str(s.opcion("actualizaciones.url", "") or "")


def _error_red(error: Exception | None) -> Mensaje:
	"""Mensaje para un fallo de red o de firma."""
	return Mensaje(tr("No se ha podido completar: {motivo}", motivo=str(error) if error else tr("error desconocido")), "error")


def menu_descargas(s: Sesion) -> Eleccion:
	"""Componentes y actualizaciones."""
	return Eleccion(tr("Componentes y actualizaciones"), [
		OpcionSimple(tr("Buscar una versión nueva del juego"), lambda: buscar_actualizacion(s), tr("Mira en internet si hay una versión más nueva. No instala nada sin preguntarte.")),
		OpcionSimple(tr("Componentes: idiomas, voces, sonidos, música y mods"), lambda: buscar_componentes(s), tr("Descarga el catálogo y te deja instalar, actualizar o quitar cada componente.")),
		OpcionSimple(tr("Opciones de actualización"), lambda: opciones_juego(s), tr("Decide si el juego busca novedades al arrancar y de dónde.")),
		OpcionSimple(tr("Novedades de esta versión"), lambda: abrir_documento(s, "novedades"), tr("Lo que ha cambiado en cada versión.")),
	], introduccion=tr("El juego funciona entero sin conexión; esto es opcional"))


def buscar_actualizacion(s: Sesion, silencioso: bool = False) -> Tarea:
	"""Busca una versión nueva y, si la hay, ofrece instalarla."""
	from ..servicios import actualizador

	fuente, url = _fuente(s)

	def trabajo(progreso: Any, _cancelado: Any) -> Any:
		progreso(0.1, tr("Consultando"))
		return actualizador.comprobar(fuente, url, str(s.opcion("actualizaciones.canal", "estable") or "estable"))

	def al_terminar(info: Any, error: Exception | None) -> Any:
		if error is not None:
			return None if silencioso else _error_red(error)
		try:
			import datetime
			s.cfg.poner("actualizaciones.ultima_comprobacion", datetime.date.today().isoformat())
		except Exception:
			log.debug("No se pudo apuntar la fecha de la comprobación", exc_info=True)
		if info is None:
			return None if silencioso else Mensaje(tr("Tienes la última versión, la {version}.", version=VERSION), "exito")
		texto = actualizador.descripcion(info) + "\n" + (info.novedades_en(i18n.codigo()) or "")
		if not actualizador.puede_instalar():
			return Pregunta(texto + "\n" + tr("Estás usando el juego desde el código fuente, así que no se puede instalar sola. ¿Abrir la página de descargas?"),
				lambda: Control("abrir_url", dato=actualizador.PAGINA_DESCARGAS), tr("Sí, abrir la página"))
		return Pregunta(texto + "\n" + tr("¿Descargarla e instalarla ahora? Tus partidas, opciones, mods y música no se tocan."), lambda: instalar_actualizacion(s, info), tr("Sí, actualizar"), tr("Ahora no"))

	return Tarea(tr("Buscando actualizaciones"), trabajo, al_terminar)


def instalar_actualizacion(s: Sesion, info: Any) -> Tarea:
	"""Descarga, verifica y prepara la versión nueva; después cierra el juego para instalarla."""
	from ..servicios import actualizador

	def trabajo(progreso: Any, cancelado: Any) -> Any:
		return actualizador.preparar(info, lambda hecho, total=0, *_a: progreso(hecho / total if total else 0.0, tr("Descargando")), cancelado)

	def al_terminar(instalador: Any, error: Exception | None) -> Any:
		if error is not None:
			return _error_red(error)
		s.al_cerrar_ventana()
		actualizador.lanzar_instalador(instalador)
		return [Mensaje(tr("El juego se cierra para instalar la versión nueva y se abrirá solo al terminar.")), Control("salir")]

	return Tarea(tr("Descargando la versión {version}", version=info.version), trabajo, al_terminar)


def buscar_componentes(s: Sesion) -> Tarea:
	"""Descarga el catálogo de componentes y lo enseña por secciones."""
	from ..servicios import componentes

	fuente, url = _fuente(s)

	def trabajo(progreso: Any, _cancelado: Any) -> Any:
		progreso(0.1, tr("Descargando el catálogo"))
		return componentes.catalogo(fuente, url)

	def al_terminar(catalogo: Any, error: Exception | None) -> Any:
		if error is not None:
			return _error_red(error)
		return secciones_componentes(s, catalogo)

	return Tarea(tr("Buscando componentes"), trabajo, al_terminar)


def secciones_componentes(s: Sesion, catalogo: list[Any]) -> Eleccion:
	"""Secciones del catálogo: idiomas, voces, guías, sonidos, música, mods y escenarios."""
	from ..servicios import componentes

	gestor = componentes.Gestor()

	def vista(tipo: str, titulo: str) -> Vista:
		def estados() -> list[Any]:
			return gestor.por_seccion(catalogo).get(tipo, [])

		def filas() -> list[tuple[str, list[str]]]:
			return [(e.componente.id, [e.componente.nombre_en(), tr(componentes.NOMBRE_ESTADO.get(e.estado, e.estado)), tr("versión {n}", n=e.componente.version),
				tr("{megas} megas", megas=round(e.componente.tamano / 1048576, 1))]) for e in estados()]

		def uno(identificador: str | None) -> Any:
			return next((e for e in estados() if e.componente.id == identificador), None)

		def detalle(identificador: str) -> str:
			estado = uno(identificador)
			if estado is None:
				return ""
			c = estado.componente
			lineas = [c.descripcion_en(), tr("Estado: {estado}.", estado=tr(componentes.NOMBRE_ESTADO.get(estado.estado, estado.estado)))]
			if c.autor:
				lineas.append(tr("Autor: {autor}. Licencia: {licencia}.", autor=c.autor, licencia=c.licencia or tr("no indicada")))
			novedades = c.novedades_desde(gestor.version_instalada(c.id), i18n.codigo())
			if novedades:
				lineas.append(tr("Novedades:"))
				lineas += [str(n) for n in novedades]
			return "\n".join(linea for linea in lineas if linea)

		def instalar(identificador: str | None) -> Any:
			estado = uno(identificador)
			if estado is None:
				return None
			if estado.estado == componentes.INCOMPATIBLE:
				return Mensaje(tr("Este componente necesita una versión más nueva del juego."), "error")

			def trabajo(progreso: Any, cancelado: Any) -> Any:
				return gestor.instalar(estado.componente, lambda hecho, total=0, *_a: progreso(hecho / total if total else 0.0, tr("Descargando")), cancelado)

			def al_terminar(resultado: Any, error: Exception | None) -> Any:
				if error is not None:
					return _error_red(error)
				s.recargar_contenido()
				texto = tr("{nombre} instalado.", nombre=estado.componente.nombre_en())
				if getattr(resultado, "reinicio", False):
					texto += " " + tr("Se usará la próxima vez que abras el juego.")
				return [Mensaje(texto, "exito"), Control("refrescar")]

			return Tarea(tr("Instalando {nombre}", nombre=estado.componente.nombre_en()), trabajo, al_terminar)

		def desinstalar(identificador: str | None) -> Any:
			try:
				gestor.desinstalar(str(identificador))
			except Exception as error:
				return Mensaje(tr("No se puede desinstalar: {motivo}", motivo=str(error)), "error")
			s.recargar_contenido()
			return [Mensaje(tr("Componente desinstalado."), "exito"), Control("refrescar")]

		return Vista(f"componentes_{tipo}", tr(titulo), [tr("Nombre"), tr("Estado"), tr("Versión"), tr("Tamaño")], filas, detalle, [
			Accion("instalar", tr("Instalar o actualizar"), tr("Descarga el componente, comprueba su firma y su huella y lo instala."), abrir=instalar),
			Accion("desinstalar", tr("Desinstalar"), tr("Quita los archivos que instaló este componente."), abrir=lambda i: Pregunta(tr("¿Desinstalar este componente?"), lambda: desinstalar(i))),
		], vacia=tr("No hay componentes de esta clase publicados todavía."))

	nuevos, actualizables = gestor.pendientes(catalogo)
	lista = [OpcionSimple(f"{tr(titulo)}: {len(gestor.por_seccion(catalogo).get(tipo, []))}", lambda t=tipo, ti=titulo: vista(t, ti), tr("Componentes de esta clase."))
		for tipo, titulo in componentes.NOMBRE_TIPO.items()]
	return Eleccion(tr("Componentes"), lista, introduccion=componentes.resumen_pendientes(nuevos, actualizables))


# --- Ayuda y acerca de ---------------------------------------------------------------------------------------

def abrir_documento(s: Sesion, nombre: str) -> Any:
	"""Abre un manual en el idioma del juego (cae al inglés y luego al español)."""
	for codigo in (i18n.codigo(), "en", "es"):
		ruta = rutas.documentos() / codigo / f"{nombre}.html"
		if ruta.is_file():
			return Control("abrir_url", dato=str(ruta))
	return Mensaje(tr("Ese documento no está instalado."), "error")


def texto_teclas() -> str:
	"""Teclas de la interfaz hablada, en un texto que se puede leer dentro del juego."""
	return tr(
		"En cualquier menú: flechas arriba y abajo para moverte, Intro para elegir, Escape para volver, F1 para la ayuda de la opción, punto para repetir y una letra para saltar a la opción que empieza por ella.\n"
		"En las opciones y formularios: izquierda y derecha cambian el valor; con Control, de diez en diez; Intro abre la lista o deja escribir.\n"
		"En las tablas: arriba y abajo cambian de fila; izquierda y derecha recorren las columnas; Control más un número lee esa columna; Espacio lee la fila entera; Tabulador abre la explicación completa; Intro abre las acciones; N abre las acciones generales; F3 filtra.\n"
		"En los textos largos: flecha abajo o Intro leen el párrafo siguiente, flecha arriba el anterior y Control A lo lee todo.\n"
		"En el centro de mando: F2 resumen, F3 avisos, F4 decisiones pendientes, F5 pasar el turno, F6 guardar, F7 qué falta para la era siguiente, F8 consejos, F9 avanzar varios turnos, F10 avance automático y Escape el menú de la partida.\n"
		"En todo el juego: Re Pág y Av Pág repasan lo último que se ha dicho; con Control van al primero y al último. Control calla la voz. F12 pone una marca en el registro para informar de un fallo.\n"
		"Con mando: la cruceta mueve, A acepta, B vuelve, X lee la fila, Y da la ayuda, los gatillos superiores repasan el historial y Start pasa el turno.")


def ayuda(s: Sesion) -> Eleccion:
	"""Cómo se juega."""
	lista = [
		OpcionSimple(tr("Empezar a jugar en dos minutos"), lambda: Documento(tr("Empezar a jugar"), tr(
			"OmniGénesis es un juego de estrategia por turnos. Tú decides y el tiempo solo avanza cuando pasas el turno.\n"
			"Todo se hace desde el centro de mando: es un menú con secciones. Entra en una, elige un elemento con Intro y verás lo que puedes hacer con él.\n"
			"Al principio guías la química de la vida y la evolución de tu linaje: eliges dónde nace, qué rasgos adopta y a qué hábitats se extiende.\n"
			"Cuando tu especie tenga mente, cooperación, manos o algo que haga su papel y lenguaje, nacerán los primeros clanes y el juego crecerá: asentamientos, economía, ciencia, política, diplomacia y, mucho después, el espacio.\n"
			"No hay una única forma de avanzar. F7 te dice siempre qué falta para la era siguiente y F8 te aconseja qué hacer ahora.\n"
			"Nada es obligatorio: ni la guerra, ni ganar. Una derrota no termina la partida si queda alguien que recoja el legado.")),
			tr("Lo imprescindible para empezar, en seis párrafos.")),
		OpcionSimple(tr("Teclas"), lambda: Documento(tr("Teclas"), texto_teclas()), tr("Todas las teclas de la interfaz hablada.")),
		OpcionSimple(tr("Abrir el manual completo"), lambda: abrir_documento(s, "manual"), tr("Abre el manual en tu navegador, navegable por encabezados.")),
		OpcionSimple(tr("Abrir la lista de teclas"), lambda: abrir_documento(s, "teclas"), tr("Abre en tu navegador la lista de teclas de las dos interfaces.")),
		OpcionSimple(tr("Abrir la guía para crear mods"), lambda: abrir_documento(s, "mods"), tr("Abre en tu navegador cómo crear mods con el editor o a mano.")),
	]
	if s.contenido.de("tutorial"):
		lista.insert(1, OpcionSimple(tr("Tutoriales"), lambda: tutoriales(s), tr("Guías paso a paso: los primeros pasos y las que traigan los mods.")))
	lista.append(OpcionSimple(tr("Voces del juego"), lambda: hitos.voces_del_juego(s), tr("Escucha todo lo que dicen el narrador, la cronista, los consejeros y la voz del tutorial.")))
	if s.partida is not None:
		lista.insert(1, OpcionSimple(tr("Qué puedo hacer ahora"), lambda: seccion(s, "guia"), tr("Consejos según el momento de tu partida.")))
		lista.append(OpcionSimple(tr("Volver a oír las explicaciones"), lambda: _reiniciar_tutorial(s), tr("Las voces volverán a explicar cada sección y cada paso del tutorial, como al principio de la partida.")))
	return Eleccion(tr("Cómo se juega"), lista)


def _reiniciar_tutorial(s: Sesion) -> Mensaje:
	"""Reactiva las explicaciones del tutorial en la partida en curso."""
	cuantas = hitos.reiniciar_tutorial(s)
	if not s.opcion("juego.tutorial", True):
		return Mensaje(tr("El tutorial está desactivado en Opciones, Juego. Actívalo para volver a oír las explicaciones."), "error")
	return Mensaje(tr("Hecho. Volverás a oír {n} explicaciones cuando llegue su momento.", n=cuantas), "exito")


def acerca_de(s: Sesion) -> Eleccion:
	"""Versión, autor, licencia, enlaces y la invitación a un café."""
	return Eleccion(tr("Acerca de {juego}", juego=NOMBRE_JUEGO), [
		OpcionSimple(tr("{juego}, versión {version}", juego=NOMBRE_JUEGO, version=VERSION), None, tr("La versión que tienes instalada. Las versiones nuevas se buscan en Componentes y actualizaciones.")),
		OpcionSimple(tr("Hecho por {autor}", autor=AUTOR), None, tr("Más abajo están la página del proyecto, dónde avisar de un fallo y el perfil del autor en Mastodon.")),
		OpcionSimple(tr("Copyright {anio}, {autor}. Software libre con licencia MIT: puedes usarlo, modificarlo y repartirlo", anio=ANIO, autor=AUTOR), None,
			tr("El texto completo de la licencia está en la página del proyecto. Las voces neuronales tienen su propia licencia, de uso no comercial.")),
		OpcionSimple(tr("Un simulador de evolución y civilizaciones, del origen de la vida a las galaxias, pensado desde el principio para jugarse sin ver la pantalla"), None,
			tr("Todo se juega con tu lector de pantalla o con la voz de Windows, y con el teclado o con un mando.")),
		OpcionSimple(tr("Invítame a un café si te gusta mi trabajo"), lambda: Control("abrir_url", dato=CAFE),
			tr("El juego es gratis y lo seguirá siendo. Si te ha hecho pasar un buen rato y quieres agradecerlo, Intro abre la página de donaciones en el navegador.")),
		OpcionSimple(tr("Página del proyecto en GitHub"), lambda: Control("abrir_url", dato=WEB), tr("La descripción completa, el código fuente y todas las versiones.")),
		OpcionSimple(tr("Avisar de un fallo o proponer una mejora"), lambda: Control("abrir_url", dato=FALLOS), tr("En Opciones, Registro para informar de fallos, se explica qué adjuntar.")),
		OpcionSimple(tr("Mastodon del autor"), lambda: Control("abrir_url", dato=MASTODON), tr("Abre en tu navegador el perfil del autor en Mastodon.")),
		OpcionSimple(tr("Novedades de esta versión"), lambda: abrir_documento(s, "novedades"), tr("Lo que ha cambiado en cada versión del juego.")),
		OpcionSimple(tr("Créditos de sonidos, música y voces"), lambda: creditos(s), tr("De dónde sale cada sonido y con qué licencia.")),
		OpcionSimple(tr("Agradecimientos: a quienes prueban el juego y avisan de los fallos"), None, tr("Toda ayuda con los sonidos, las traducciones y los mods es bienvenida.")),
	])


def creditos(s: Sesion) -> Documento:
	"""Créditos de los packs de sonido y de las voces."""
	lineas = [tr("Sonidos y música de serie: sintetizados por el propio juego."), tr("Voces del narrador: motor Phonon, con licencia Creative Commons de uso no comercial.")]
	for pack in packs.listar():
		archivo = packs.carpeta(pack["id"]) / "CREDITOS.txt"
		if archivo.is_file():
			lineas.append(tr("Pack {nombre}:", nombre=pack.get("nombre", pack["id"])))
			lineas += [linea for linea in archivo.read_text(encoding="utf-8", errors="replace").splitlines() if linea.strip()][:120]
	return Documento(tr("Créditos"), "\n".join(lineas))


def al_arrancar(s: Sesion) -> list[Any]:
	"""Lo que se abre al iniciar el juego: menú principal, preguntas de la primera vez y avisos."""
	cosas: list[Any] = [menu_principal(s)]
	primera = primera_vez(s)
	if primera is not None:
		cosas.insert(0, primera)
	else:
		saludo = hitos.saludo(s, "menu")
		if saludo is not None:
			cosas.insert(0, saludo)
	for linea in s.contenido.diagnostico:
		log.warning("Diagnóstico de contenido: %s", linea)
	if s.contenido.diagnostico:
		cosas.insert(0, Mensaje(tr("Algún mod no se ha cargado. Los detalles están en el menú Mods."), "aviso_importante", True))
	aviso_expansion = _aviso_expansion(s)
	if aviso_expansion is not None and primera is None:
		cosas.insert(0, aviso_expansion)
	registrar_arranque(s)
	if "--tras-actualizar" in sys.argv:
		cosas.insert(0, Mensaje(tr("Juego actualizado a la versión {version}.", version=VERSION), "exito", True))
	elif "--actualizacion-fallida" in sys.argv:
		cosas.insert(0, Mensaje(tr("La actualización no se ha podido instalar y se ha dejado todo como estaba. El motivo está en el registro."), "error", True))
	return cosas


def buscar_al_arrancar(s: Sesion) -> Tarea | None:
	"""Búsqueda silenciosa de versión nueva al arrancar, si el jugador la tiene activada."""
	if s.pruebas or not s.opcion("general.comprobar_actualizaciones", True) or os.environ.get("OMNIGENESIS_SIN_RED"):
		return None
	return buscar_actualizacion(s, silencioso=True)


# --- Avance automático, consejos y tutoriales -----------------------------------------------------------

def avance_automatico(s: Sesion) -> Any:
	"""Deja pasar el tiempo solo: un turno cada «juego.velocidad_auto» segundos, hasta que algo pida atención."""
	if s.partida is None:
		return Mensaje(tr("No hay ninguna partida en curso."), "error")
	if s.partida.terminada:
		return Mensaje(tr("La crónica de este pueblo ha terminado."), "error")

	def paso() -> tuple[bool, Any]:
		p = s.partida
		cosas = pasar_turno(s, 1)
		# El mismo criterio que el avance de varios turnos: solo detiene lo que empieza y lo que pide decidir.
		importante = bool(getattr(s.motor, "motivo_parada", None)) or s.motor._decision_ineludible()
		narracion = any(isinstance(c, (Narracion, Documento)) for c in cosas)
		seguir = not (p.terminada or importante or narracion)
		return seguir, cosas

	return Automatico(tr("Avance automático"), lambda: max(0.5, float(s.opcion("juego.velocidad_auto", 2.0) or 2.0)), paso,
		lambda: Mensaje(tr("Avance automático detenido. {situacion}.", situacion=_situacion(s)), "menu_atras"))


def _consejo_del_turno(s: Sesion, avisos: list[E.Aviso]) -> str:
	"""Cada diez turnos tranquilos, un consejo breve sacado de «Qué hacer ahora» (opción «juego.consejos»)."""
	p = s.partida
	if not s.opcion("juego.consejos", True) or avisos or p.turno % 10 != 0 or p.decisiones_pendientes:
		return ""
	try:
		from . import vistas_general
		lineas = [linea.strip() for linea in vistas_general.guia(s).texto.splitlines() if linea.strip()]
	except Exception:
		log.debug("No se pudo preparar el consejo", exc_info=True)
		return ""
	# La primera línea suele ser el encabezado; el primer consejo concreto es la segunda.
	consejo = lineas[1] if len(lineas) > 1 else (lineas[0] if lineas else "")
	return tr("Consejo: {consejo} F8 da más.", consejo=consejo) if consejo else ""


def tutoriales(s: Sesion) -> Eleccion:
	"""Tutoriales del juego y de los mods: guías paso a paso que se pueden seguir mientras se juega."""
	eras = s.contenido.de("eras")
	lista = []
	for identificador, tutorial in sorted(s.contenido.de("tutorial").items(), key=lambda par: (s.contenido.origen.get(f"tutorial/{par[0]}", "base") != "base", par[0])):
		era = textos.nombre(s.contenido, "eras", tutorial["era"]) if tutorial.get("era") in eras else ""
		titulo = tr(tutorial["nombre"]) + (f" ({era})" if era else "")
		lista.append(OpcionSimple(titulo, lambda i=identificador: paso_de_tutorial(s, i, _paso_guardado(s, i)), tr(tutorial.get("descripcion", "")) or tr("Guía paso a paso.")))
	return Eleccion(tr("Tutoriales"), lista, introduccion=tr("Elige una guía. Puedes dejarla y volver: recuerda por dónde ibas"))


def _paso_guardado(s: Sesion, identificador: str) -> int:
	"""Paso por el que iba el jugador en un tutorial (se guarda con la partida, si la hay)."""
	if s.partida is None:
		return 0
	return int(s.partida.tutorial.get("pasos", {}).get(identificador, 0))


def paso_de_tutorial(s: Sesion, identificador: str, indice: int) -> Any:
	"""Un paso de un tutorial: su texto y cómo seguir. Un paso puede pedir una condición antes de avanzar."""
	tutorial = s.contenido.de("tutorial").get(identificador)
	if not tutorial or not tutorial.get("pasos"):
		return Mensaje(tr("Ese tutorial no está disponible."), "error")
	pasos = tutorial["pasos"]
	indice = max(0, min(indice, len(pasos) - 1))
	paso = pasos[indice]
	if s.partida is not None:
		s.partida.tutorial.setdefault("pasos", {})[identificador] = indice

	def falta() -> str:
		"""Qué falta para dar el paso por hecho, o cadena vacía si se puede seguir."""
		bloque = paso.get("condicion") or []
		if not bloque or s.partida is None:
			return ""
		from ..nucleo import condiciones
		cumple, detalle = condiciones.evaluar(s.mundo, s.jugador, bloque)
		if cumple:
			return ""
		pendientes = [textos.rellenar(e.texto, e.huecos) for _ruta, estados in detalle for e in estados if not e.cumple]
		return tr("Todavía no: falta {cosas}.", cosas=", ".join(pendientes[:3]).lower()) if pendientes else tr("Todavía no se cumple lo que pide este paso.")

	def siguiente() -> Any:
		motivo = falta()
		if motivo:
			return Mensaje(motivo, "error")
		if indice + 1 >= len(pasos):
			if s.partida is not None:
				s.partida.tutorial.setdefault("pasos", {})[identificador] = 0
			return [Control("volver"), Mensaje(tr("Has terminado el tutorial {nombre}.", nombre=tr(tutorial["nombre"])), "exito")]
		return [Control("volver"), paso_de_tutorial(s, identificador, indice + 1)]

	opciones = [
		OpcionSimple(tr("Paso siguiente") if indice + 1 < len(pasos) else tr("Terminar el tutorial"), siguiente, tr("Sigue con la guía. Si el paso pide hacer algo antes, te dirá qué falta.")),
		OpcionSimple(tr("Repetir este paso"), lambda: Mensaje(tr(paso.get("texto", ""))), tr("Vuelve a decir el texto de este paso."), callado=True),
	]
	if indice > 0:
		opciones.append(OpcionSimple(tr("Paso anterior"), lambda: [Control("volver"), paso_de_tutorial(s, identificador, indice - 1)], tr("Vuelve al paso anterior.")))
	opciones.append(OpcionSimple(tr("Dejarlo por ahora"), lambda: Control("volver"), tr("Cierra la guía; al volver a abrirla seguirá por este paso.")))
	return Eleccion(tr("{nombre}, paso {n} de {total}", nombre=tr(tutorial["nombre"]), n=indice + 1, total=len(pasos)), opciones, introduccion=tr(paso.get("texto", "")))


# --- Arranque: expansión incluida, registro y búsquedas en segundo plano -------------------------------------

EXPANSION = "horizontes"


def _aviso_expansion(s: Sesion) -> Mensaje | None:
	"""La primera vez, recuerda que hay una gran expansión incluida y desactivada. Se dice una sola vez."""
	if s.opcion("mods.aviso_expansion_visto", False):
		return None
	instalada = any(m.id == EXPANSION for m in s.contenido.mods)
	if not instalada or EXPANSION not in (s.opcion("mods.desactivados", []) or []):
		return None
	s.cfg.poner("mods.aviso_expansion_visto", True)
	return Mensaje(tr("Hay una gran expansión incluida, Horizontes, que está desactivada: si quieres mucho más contenido, actívala en el menú Mods."), "aviso_normal", True)


def registrar_arranque(s: Sesion) -> None:
	"""Apunta en el registro de la sesión con qué se ha arrancado. Sin datos personales ni rutas."""
	try:
		audio = s.audio
		log.info("Arranque: interfaz %s, idioma %s, voz %s, sonido %s, pack %s, mods cargados %s de %s, narrador neuronal %s",
			s.opcion("general.interfaz", "preguntar"), i18n.codigo(), audio.voz.motor(),
			"con dispositivo" if audio.mezclador.hay_salida() else "sin dispositivo",
			audio.sonidos.pack, len(s.contenido.mods_activos()), len(s.contenido.mods), _situacion_narrador(s).replace("_", " "))
	except Exception:
		log.debug("No se pudo apuntar el arranque", exc_info=True)


def buscar_componentes_al_arrancar(s: Sesion) -> Tarea | None:
	"""Búsqueda silenciosa de componentes nuevos al arrancar («general.buscar_componentes»).

	Solo avisa. Si el jugador lo ha autorizado con «general.instalar_componentes_solos», además
	actualiza los componentes que ya tenía instalados (nunca instala uno nuevo por su cuenta).
	"""
	if s.pruebas or not s.opcion("general.buscar_componentes", True) or os.environ.get("OMNIGENESIS_SIN_RED"):
		return None
	from ..servicios import componentes

	fuente, url = _fuente(s)

	def trabajo(_progreso: Any, cancelado: Any) -> Any:
		catalogo = componentes.catalogo(fuente, url)
		gestor = componentes.Gestor()
		categorias = list(s.opcion("general.categorias_componentes", []) or []) or None
		actualizados: list[Any] = []
		if s.opcion("general.instalar_componentes_solos", False):
			actualizados = list(gestor.actualizar_instalados(catalogo, None, cancelado)[0])
		nuevos, actualizables = gestor.pendientes(catalogo, categorias)
		return nuevos, actualizables, actualizados

	def al_terminar(resultado: Any, error: Exception | None) -> Any:
		if error is not None or resultado is None:
			return None
		nuevos, actualizables, actualizados = resultado
		partes = []
		if actualizados:
			partes.append(tr("Se han actualizado {n} componentes que tenías instalados.", n=len(actualizados)))
			s.recargar_contenido()
		if nuevos or actualizables:
			partes.append(componentes.resumen_pendientes(nuevos, actualizables))
		return Mensaje(" ".join(p for p in partes if p), "aviso_normal", True) if any(partes) else None

	return Tarea(tr("Buscando componentes"), trabajo, al_terminar)


def tareas_al_arrancar(s: Sesion) -> list[Tarea]:
	"""Búsquedas silenciosas que la interfaz lanza en segundo plano al abrirse."""
	return [t for t in (buscar_al_arrancar(s), buscar_componentes_al_arrancar(s)) if t is not None]


def decir_tesoro(s: Sesion) -> Mensaje:
	"""El tesoro y el balance del último turno, en una frase."""
	jugador = s.jugador
	if jugador is None:
		return Mensaje(tr("Todavía no hay tesoro: tu linaje aún no forma una sociedad."))
	ingresos = sum(jugador.ingresos_ultimo.values())
	gastos = sum(jugador.gastos_ultimo.values())
	return Mensaje(tr("Tesoro: {tesoro}. El último turno entraron {ingresos} y salieron {gastos}. Deuda: {deuda}.", tesoro=textos.cantidad(jugador.tesoro),
		ingresos=textos.cantidad(ingresos), gastos=textos.cantidad(gastos), deuda=textos.cantidad(jugador.deuda)))
