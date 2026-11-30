"""Hitos narrados: las voces explican lo que pasa, sin saturar.

Las frases viven en el contenido (sección ``narracion``) y cada una declara en su campo
``hito`` cuándo debe sonar. Este módulo decide, en cada momento del juego, si hay algo que
narrar. Es neutro: devuelve objetos ``Narracion`` que cada interfaz presenta a su manera.

Clases de hito (claves del objeto ``hito``; ``fase`` es opcional en todas):

- ``momento``: ``menu``, ``continuar``, ``salir``, ``guardar``.
- ``seccion``: al abrir esa sección del centro de mando (``veces``: en qué visita; de serie, la primera).
- ``orden``: tras una orden de ese tipo aceptada.
- ``hecho``: al aparecer en la cronología un hecho de ese tipo (``de``: ``jugador`` u ``otros``;
  ``contiene``: trozo de su texto; ``veces``: cuántos hacen falta).
- ``aviso``: al llegar un aviso de esa categoría (``contiene`` opcional).
- ``condicion``: lista de condiciones del evaluador común (``nucleo/condiciones.py``).
- ``crisis`` (lista de tipos), ``victoria``, ``victoria_cualquiera``, ``ascension``, ``decision``,
  ``guerra`` (``declarada``, ``sufrida``, ``civil``), ``batalla`` (``ganada``, ``perdida``),
  ``cansancio``, ``plaza_perdida``, ``tratado_roto`` (``propio``, ``ajeno``), ``contacto``
  (``mundo``, ``estrellas``), ``propuesta``, ``propuesta_rechazada``, ``tec_estado`` con ``valor``,
  ``asentamiento_tipo``, ``cuenta`` con ``valor``, ``amenaza``, ``traduccion``, ``amenaza_natural``,
  ``basura`` (orbital), ``sin_suministro`` y ``escenario``. ``guerra`` admite además ``ajena`` y ``terminada``.

Reglas para no saturar:

- Como mucho **una** narración por turno o por orden: la de más prioridad. Las demás esperan
  en una cola que se guarda con la partida.
- Al avanzar varios turnos de golpe solo se mira al terminar.
- Lo ya narrado se apunta en ``partida.tutorial["narrados"]`` y no se repite, ni tras cargar.
- El tutorial y las explicaciones de sección dependen de la opción ``juego.tutorial``; los
  consejeros, de ``narracion.consejeros``; el resto, de ``narracion.hitos``. La opción
  ``narracion.frecuencia`` (pocas, normal, todas) filtra por prioridad.
"""

from __future__ import annotations

import logging
from typing import Any

from ..nucleo import condiciones
from ..nucleo import estado as E
from ..nucleo.i18n import tr
from .modelo import Control, Eleccion, Narracion, OpcionSimple
from .sesion import Sesion

log = logging.getLogger(__name__)

# Nombre con el que se presenta cada voz (y con el que la sesión elige el papel del reparto).
NOMBRES_VOZ = {"narrador": "Narrador", "cronista": "Cronista", "cientifico": "Consejera científica", "militar": "Consejero militar",
	"diplomatico": "Diplomática", "tutorial": "Tutorial"}
GRUPOS_TUTORIAL = ("tutorial", "seccion")
# Prioridad mínima que se narra con cada frecuencia.
FRECUENCIAS = {"pocas": 8, "normal": 5, "todas": 0}
MAX_COLA = 12
CUENTAS = {
	"obras": lambda s, j: sum(len(a.obras) for a in s.partida.asentamientos_de(j.id)),
	"politicas": lambda s, j: len(j.politicas),
	"disenos": lambda s, j: sum(1 for d in s.partida.disenos.values() if d.faccion == j.id),
	"naves": lambda s, j: sum(n.cantidad for n in s.partida.naves.values() if n.faccion == j.id),
	"megaproyectos": lambda s, j: sum(1 for m in s.partida.megaproyectos.values() if m.faccion == j.id),
	"dominios": lambda s, j: sum(1 for d in s.partida.dominios.values() if d.faccion == j.id and not d.independiente),
	"rutas": lambda s, j: sum(1 for r in s.partida.rutas.values() if r.faccion == j.id),
	"colonias": lambda s, j: sum(1 for a in s.partida.asentamientos_de(j.id) if a.cuerpo != s.partida.cuerpo_natal),
}


# --- Datos y estado ------------------------------------------------------------------------

def frases(s: Sesion) -> list[dict[str, Any]]:
	"""Todas las frases de narración que declaran un hito, en orden estable."""
	return [e for _i, e in sorted(s.contenido.de("narracion").items()) if isinstance(e.get("hito"), dict)]


def _estado(s: Sesion) -> dict[str, Any]:
	"""Memoria de lo narrado, guardada dentro de la partida."""
	memoria = s.partida.tutorial
	memoria.setdefault("narrados", [])
	memoria.setdefault("cola", [])
	memoria.setdefault("cuentas", {})
	if "indice_hechos" not in memoria:
		# Una partida cargada de antes no debe narrar de golpe toda su historia pasada.
		memoria["indice_hechos"] = len(s.partida.historia)
		memoria["ultimo_aviso"] = s.partida.contadores.get("aviso", 0)
	return memoria


def linea(entrada: dict[str, Any]) -> tuple[str, str, str]:
	"""Línea de narración ``(quien, texto, clave de voz)`` de una frase."""
	voz = str(entrada.get("voz", "narrador"))
	if voz not in NOMBRES_VOZ:
		# Papel de voz definido por un mod (en su «voces/reparto_<idioma>.json»), con su nombre visible.
		from ..audio import mods_audio
		return (mods_audio.nombres_de_papeles().get(voz, "Narrador"), entrada["texto"], entrada["id"])
	return (NOMBRES_VOZ[voz], entrada["texto"], entrada["id"])


def permitida(s: Sesion, entrada: dict[str, Any]) -> bool:
	"""¿Quiere el jugador oír esta clase de frase?"""
	grupo = str(entrada.get("grupo", "historia"))
	if grupo in GRUPOS_TUTORIAL:
		return bool(s.opcion("juego.tutorial", True))
	if grupo == "consejero" and not s.opcion("narracion.consejeros", True):
		return False
	if grupo != "consejero" and not s.opcion("narracion.hitos", True):
		return False
	minimo = FRECUENCIAS.get(str(s.opcion("narracion.frecuencia", "normal") or "normal"), 5)
	return int(entrada.get("prioridad", 5)) >= minimo


def _necesita_nombre(entrada: dict[str, Any]) -> bool:
	return "{jugador}" in entrada["texto"]


def _narracion(entradas: list[dict[str, Any]], al_terminar: Any = None, espera: bool = False) -> Narracion | None:
	"""Narración con las frases dadas, o ``None`` si no hay ninguna."""
	if not entradas:
		return None
	return Narracion([linea(e) for e in entradas], al_terminar, espera)


# --- Comprobación de cada clase de hito --------------------------------------------------------

def _del_jugador(s: Sesion, hecho: E.Hecho) -> bool:
	"""¿Es un hecho del jugador? En la fase biológica los hechos del mundo no llevan facción."""
	return hecho.faccion in ("", s.partida.jugador)


def _coincide_hecho(s: Sesion, hito: dict[str, Any], hecho: E.Hecho) -> bool:
	if hecho.tipo != hito["hecho"]:
		return False
	propio = _del_jugador(s, hecho)
	if (hito.get("de", "jugador") == "jugador") != propio:
		return False
	return str(hito.get("contiene", "")) in hecho.texto


def _conflictos_del_jugador(s: Sesion) -> list[E.Conflicto]:
	jugador = s.partida.jugador
	return [c for c in s.partida.conflictos.values() if jugador and jugador in (c.agresor, c.defensor, *c.aliados_agresor, *c.aliados_defensor)]


def _contacto(s: Sesion, donde: str) -> bool:
	"""¿Hay contacto con un pueblo del propio sistema («mundo») o de otro sistema («estrellas»)?"""
	p = s.partida
	jugador = s.jugador
	natal = ":".join(p.cuerpo_natal.split(":")[:3])
	for otro, relacion in jugador.relaciones.items():
		if not relacion.contacto or otro not in p.facciones:
			continue
		lugares = p.asentamientos_de(otro)
		fuera = bool(lugares) and all(":".join(a.cuerpo.split(":")[:3]) != natal for a in lugares)
		if (donde == "estrellas") == fuera:
			return True
	return False


def _salta(s: Sesion, entrada: dict[str, Any], contexto: dict[str, Any]) -> bool:
	"""¿Se cumple ahora el hito de esta frase?"""
	hito = entrada["hito"]
	p = s.partida
	jugador = s.jugador
	if hito.get("fase") and hito["fase"] != p.fase:
		return False
	if "momento" in hito:
		return contexto.get("momento") == hito["momento"]
	if "seccion" in hito:
		return contexto.get("seccion") == hito["seccion"] and contexto.get("visita", 1) == int(hito.get("veces", 1))
	if "orden" in hito:
		return contexto.get("orden") == hito["orden"]
	if "escenario" in hito:
		return contexto.get("momento") == "entrada" and p.escenario == hito["escenario"]
	if "hecho" in hito:
		vistos = sum(1 for h in contexto.get("hechos", []) if _coincide_hecho(s, hito, h))
		if not vistos:
			return False
		cuentas = _estado(s)["cuentas"]
		cuentas[entrada["id"]] = cuentas.get(entrada["id"], 0) + vistos
		return cuentas[entrada["id"]] >= int(hito.get("veces", 1))
	if "aviso" in hito:
		return any(a.categoria == hito["aviso"] and str(hito.get("contiene", "")) in a.texto for a in contexto.get("avisos", []))
	if "decision" in hito:
		return any(clave == hito["decision"] or d.get("tipo") == hito["decision"] for clave, d in p.decisiones_pendientes.items())
	if "amenaza_natural" in hito:
		biosfera = p.biosfera_natal()
		return bool(biosfera and biosfera.amenazas)
	if "basura" in hito:
		return any(clave.startswith("basura_orbital:") and isinstance(valor, (int, float)) and valor >= float(hito["basura"]) for clave, valor in p.banderas.items())
	if "condicion" in hito:
		if p.fase == "social" and jugador is None:
			return False
		return condiciones.cumple(s.mundo, jugador, hito["condicion"])
	if "victoria" in hito:
		return hito["victoria"] in p.banderas.get("victorias_logradas", {})
	if "victoria_cualquiera" in hito:
		return bool(p.banderas.get("victorias_logradas"))
	if jugador is None:
		return False
	if "crisis" in hito:
		return any(c.tipo in hito["crisis"] and c.faccion in ("", jugador.id) and not c.resuelta for c in p.crisis.values())
	if "ascension" in hito:
		return jugador.ascension == hito["ascension"]
	if "guerra" in hito:
		clase = hito["guerra"]
		if clase == "ajena":
			propias = {c.id for c in _conflictos_del_jugador(s)}
			conocidas = {f for f, r in jugador.relaciones.items() if r.contacto}
			return any(c.id not in propias and c.fin_turno < 0 and (c.agresor in conocidas or c.defensor in conocidas) for c in p.conflictos.values())
		if clase == "terminada":
			return any(c.fin_turno >= 0 for c in _conflictos_del_jugador(s))
		for c in _conflictos_del_jugador(s):
			if clase == "civil" and c.civil:
				return True
			if not c.civil and ((clase == "declarada" and c.agresor == jugador.id) or (clase == "sufrida" and c.defensor == jugador.id)):
				return True
		return False
	if "batalla" in hito:
		for c in _conflictos_del_jugador(s):
			propias = c.victorias.get(jugador.id, 0)
			ajenas = sum(v for f, v in c.victorias.items() if f != jugador.id)
			if (hito["batalla"] == "ganada" and propias >= 1) or (hito["batalla"] == "perdida" and ajenas >= 1):
				return True
		return False
	if "cansancio" in hito:
		return any(c.fin_turno < 0 and c.cansancio.get(jugador.id, 0.0) >= float(hito["cansancio"]) for c in _conflictos_del_jugador(s))
	if "plaza_perdida" in hito:
		return any(jugador.id in c.ocupados.values() for c in p.conflictos.values())
	if "tratado_roto" in hito:
		for t in p.tratados.values():
			if not t.roto_por or jugador.id not in t.partes:
				continue
			if (hito["tratado_roto"] == "propio") == (t.roto_por == jugador.id):
				return True
		return False
	if "contacto" in hito:
		return _contacto(s, hito["contacto"])
	if "propuesta_rechazada" in hito:
		return any(pr.de == jugador.id and pr.estado == "rechazada" for pr in p.propuestas.values())
	if "sin_suministro" in hito:
		return any(e.faccion == jugador.id and e.suministro < float(hito["sin_suministro"]) for e in p.ejercitos.values())
	if "propuesta" in hito:
		return any(pr.para == jugador.id and pr.estado == "pendiente" for pr in p.propuestas.values())
	if "tec_estado" in hito:
		minimo = E.ORDEN_TEC.index(hito["tec_estado"])
		return sum(1 for t in jugador.tecnologias.values() if E.ORDEN_TEC.index(t.estado) >= minimo) >= int(hito.get("valor", 1))
	if "asentamiento_tipo" in hito:
		return any(a.tipo in hito["asentamiento_tipo"] for a in p.asentamientos_de(jugador.id))
	if "cuenta" in hito:
		contador = CUENTAS.get(hito["cuenta"])
		return bool(contador) and contador(s, jugador) >= int(hito.get("valor", 1))
	if "amenaza" in hito:
		return any(r.contacto and not r.en_guerra and r.amenaza >= float(hito["amenaza"]) for r in jugador.relaciones.values())
	if "traduccion" in hito:
		return any(r.contacto and r.traduccion >= float(hito["traduccion"]) for r in jugador.relaciones.values())
	return False


# --- Cola ---------------------------------------------------------------------------------------

def _evaluar(s: Sesion, contexto: dict[str, Any]) -> None:
	"""Mete en la cola las frases cuyo hito se cumple ahora."""
	memoria = _estado(s)
	narrados = set(memoria["narrados"])
	cola: list[str] = memoria["cola"]
	for entrada in frases(s):
		identificador = entrada["id"]
		if identificador in cola or (entrada.get("una_vez", True) and identificador in narrados):
			continue
		if "seccion" in entrada["hito"] and "seccion" not in contexto:
			continue
		if not permitida(s, entrada):
			continue
		if _necesita_nombre(entrada) and not s.opcion("general.nombre_jugador", ""):
			continue
		try:
			if _salta(s, entrada, contexto):
				cola.append(identificador)
		except Exception:
			# Un hito mal declarado (por ejemplo, en un mod) no debe estropear el turno.
			log.exception("No se pudo evaluar el hito de la frase %s", identificador)
			narrados.add(identificador)
			memoria["narrados"].append(identificador)


def _tomar(s: Sesion) -> Narracion | None:
	"""Saca de la cola la frase de más prioridad y la da por narrada."""
	memoria = _estado(s)
	catalogo = s.contenido.de("narracion")
	cola = [i for i in memoria["cola"] if i in catalogo and permitida(s, catalogo[i])]
	if not cola:
		memoria["cola"] = []
		return None
	elegida = max(cola, key=lambda i: (int(catalogo[i].get("prioridad", 5)), -cola.index(i)))
	cola.remove(elegida)
	# La cola no crece sin fin: lo menos importante se descarta y queda como ya contado.
	cola.sort(key=lambda i: -int(catalogo[i].get("prioridad", 5)))
	for sobrante in cola[MAX_COLA:]:
		if catalogo[sobrante].get("una_vez", True):
			memoria["narrados"].append(sobrante)
	memoria["cola"] = cola[:MAX_COLA]
	if catalogo[elegida].get("una_vez", True):
		memoria["narrados"].append(elegida)
	# Llega junto al resumen del turno o al resultado de una orden: espera a que el jugador la pida.
	return _narracion([catalogo[elegida]], espera=True)


def _contexto_del_turno(s: Sesion, avisos: list[E.Aviso] | None) -> dict[str, Any]:
	"""Hechos y avisos nuevos desde la última vez que se miró."""
	p = s.partida
	memoria = _estado(s)
	indice = min(int(memoria["indice_hechos"]), len(p.historia))
	nuevos = p.historia[indice:]
	memoria["indice_hechos"] = len(p.historia)
	ultimo = int(memoria.get("ultimo_aviso", 0))
	nuevos_avisos = [a for a in p.avisos if a.id > ultimo] if avisos is None else list(avisos)
	memoria["ultimo_aviso"] = p.contadores.get("aviso", 0)
	return {"hechos": nuevos, "avisos": nuevos_avisos}


# --- Interfaz del módulo -------------------------------------------------------------------------

def pendientes_tras_turno(s: Sesion, avisos: list[E.Aviso] | None = None, narrar: bool = True) -> Narracion | None:
	"""Tras pasar uno o varios turnos: como mucho una narración. Con ``narrar`` falso solo se llena la cola."""
	if s.partida is None:
		return None
	_evaluar(s, _contexto_del_turno(s, avisos))
	return _tomar(s) if narrar else None


def pendientes_tras_orden(s: Sesion, orden: dict[str, Any], resultado: Any = None) -> Narracion | None:
	"""Tras una orden aceptada: la frase que la explica o, si no hay, la siguiente de la cola."""
	if s.partida is None or (resultado is not None and not getattr(resultado, "ok", True)):
		return None
	contexto = _contexto_del_turno(s, None)
	contexto["orden"] = str(orden.get("tipo", ""))
	_evaluar(s, contexto)
	return _tomar(s)


def tras_momento(s: Sesion, momento: str) -> Narracion | None:
	"""Tras un momento de la partida que no es un turno ni una orden (guardar)."""
	if s.partida is None:
		return None
	_evaluar(s, {"momento": momento})
	return _tomar(s)


def al_abrir_seccion(s: Sesion, clave: str) -> Narracion | None:
	"""La explicación de una sección la primera vez que se abre (y frases ligadas a visitas posteriores)."""
	if s.partida is None:
		return None
	memoria = _estado(s)
	visita = int(memoria["cuentas"].get(f"sec:{clave}", 0)) + 1
	memoria["cuentas"][f"sec:{clave}"] = visita
	elegidas = []
	for entrada in frases(s):
		hito = entrada["hito"]
		if hito.get("seccion") != clave or int(hito.get("veces", 1)) != visita or not permitida(s, entrada):
			continue
		if entrada.get("una_vez", True) and entrada["id"] in memoria["narrados"]:
			continue
		elegidas.append(entrada)
		memoria["narrados"].append(entrada["id"])
	return _narracion(elegidas[:1])


def al_entrar(s: Sesion, nueva: bool) -> list[tuple[str, str, str]]:
	"""Líneas que se añaden al entrar en la partida: introducción del escenario y primera explicación del centro de mando."""
	if s.partida is None:
		return []
	memoria = _estado(s)
	catalogo = s.contenido.de("narracion")
	lineas: list[tuple[str, str, str]] = []
	if nueva and s.partida.escenario:
		# El escenario dice qué frase lo presenta en su campo «narracion»; si no, vale la convención «intro_escenario_<id>».
		propia = s.contenido.de("escenarios").get(s.partida.escenario, {}).get("narracion", "")
		entrada = catalogo.get(propia) or catalogo.get(f"intro_escenario_{s.partida.escenario}")
		if entrada and s.opcion("narracion.hitos", True):
			lineas.append(linea(entrada))
			memoria["narrados"].append(entrada["id"])
	inicio = catalogo.get("tutorial_inicio")
	if inicio and s.opcion("juego.tutorial", True) and "tutorial_inicio" not in memoria["narrados"]:
		lineas.append((NOMBRES_VOZ["tutorial"], inicio["texto"], "tutorial_inicio"))
		memoria["narrados"].append("tutorial_inicio")
	return lineas


def saludo(s: Sesion, momento: str = "menu") -> Narracion | None:
	"""Saludo o despedida personalizados. El del menú, una sola vez por sesión."""
	if not s.opcion("narracion.activada", True) or not s.opcion("narracion.hitos", True) or not s.opcion("general.nombre_jugador", ""):
		return None
	if str(s.opcion("narracion.frecuencia", "normal")) == "pocas":
		return None
	dichos: set[str] = getattr(s, "_saludos_dichos", set())
	s._saludos_dichos = dichos  # type: ignore[attr-defined]
	if momento in dichos and momento != "salir":
		return None
	dichos.add(momento)
	entradas = [e for e in frases(s) if e["hito"].get("momento") == momento]
	if momento == "continuar" and s.jugador is None:
		return None
	return _narracion(entradas[:1], (lambda: Control("salir")) if momento == "salir" else None)


def reiniciar_tutorial(s: Sesion) -> int:
	"""Olvida lo narrado del tutorial para volver a oírlo. Devuelve cuántas frases se reactivan."""
	if s.partida is None:
		return 0
	memoria = _estado(s)
	catalogo = s.contenido.de("narracion")
	del_tutorial = {i for i in memoria["narrados"] if i == "tutorial_inicio" or str(catalogo.get(i, {}).get("grupo", "")) in GRUPOS_TUTORIAL}
	memoria["narrados"] = [i for i in memoria["narrados"] if i not in del_tutorial]
	memoria["cuentas"] = {clave: valor for clave, valor in memoria["cuentas"].items() if not clave.startswith("sec:") and clave not in del_tutorial}
	return len(del_tutorial)


def voces_del_juego(s: Sesion) -> Eleccion:
	"""Todas las frases narradas, agrupadas por voz, para escucharlas y comprobar la pronunciación."""
	from ..audio import mods_audio

	# Las voces del juego y los papeles nuevos que definan los mods activos.
	voces = {**mods_audio.nombres_de_papeles(), **NOMBRES_VOZ}
	catalogo = sorted(s.contenido.de("narracion").values(), key=lambda e: e["id"])

	def de_voz(voz: str) -> Eleccion:
		def decir(entrada: dict[str, Any]) -> None:
			s.audio.narrar(entrada["id"], entrada["texto"], voz, s.huecos_de(entrada["texto"]))

		opciones = [OpcionSimple(tr(e["texto"]) if "{" not in e["texto"] else s.texto_narracion(e["texto"]), lambda e=e: decir(e),
			tr("Intro la reproduce. Las frases con tu nombre se generan la primera vez y pueden tardar unos segundos."), callado=True)
			for e in catalogo if str(e.get("voz", "narrador")) == voz]
		return Eleccion(tr(voces[voz]), opciones, introduccion=tr("{n} frases", n=len(opciones)))

	lista = []
	for voz, nombre in voces.items():
		cuantas = sum(1 for e in catalogo if str(e.get("voz", "narrador")) == voz)
		lista.append(OpcionSimple(tr("{voz}: {n} frases", voz=tr(nombre), n=cuantas), lambda v=voz: de_voz(v), tr("Escucha las frases de esta voz.")))
	return Eleccion(tr("Voces del juego"), lista, introduccion=tr("Aquí puedes oír todo lo que dicen las voces y comprobar cómo pronuncian"))
