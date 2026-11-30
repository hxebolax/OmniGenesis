"""Motor de la simulación: el único sitio por el que pasan las órdenes y el tiempo.

Está desacoplado de la interfaz: la interfaz (o una prueba, o la IA) da **órdenes** y hace
**consultas**; el motor aplica las reglas y deja **hechos** en la cronología y **avisos** en
la bandeja del jugador.

Cada sistema es un módulo de ``nucleo/sistemas`` con este contrato:

- ``FASES``: tupla con las fases en las que actúa (``"biologica"``, ``"social"``).
- ``turno(mundo)``: avanza el sistema un turno.
- ``ORDENES``: diccionario ``tipo -> función(mundo, orden) -> Resultado``.

Una orden es un diccionario ``{"tipo": ..., "faccion": ..., ...}``. Se valida y se ejecuta al
darla (el juego es por turnos); queda apuntada en ``registro_ordenes`` con su turno, así que
repetir el registro sobre la misma semilla reproduce la partida.
"""

from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any, Callable

from . import estado as E
from .azar import Azar
from .datos import Contenido

log = logging.getLogger(__name__)

# Orden fijo de los sistemas en cada turno. Cambiarlo cambia los resultados: es parte de las reglas.
SISTEMAS = (
	"modificadores", "biologia", "ecologia", "poblacion", "economia", "infraestructura", "logistica",
	"tecnologia", "politica", "diplomacia", "exploracion", "ingenieria", "misiones", "colonizacion",
	"conflictos", "megaestructuras", "dominios", "crisis", "eventos", "ia", "automatizacion", "eras",
	"victoria", "estadisticas",
)

MAX_HISTORIA = 20000
MAX_AVISOS = 600
# Avance de varios turnos: un aviso repetido con menos de estos turnos de separación es el mismo episodio.
PAUSA_EPISODIO = 12
# Un problema crítico que no cede vuelve a detener el avance cada tantos turnos.
RECUERDO_CRITICO = 50
# Valores de «qué detiene el avance» por encima de las prioridades de aviso.
SOLO_DECISIONES = 4
NADA = 5

# Noticias que se dicen y quedan en la crónica como importantes, pero que no piden nada al jugador:
# resultados de lo que él mismo encargó o buenas noticias. No detienen un avance de varios turnos
# (salvo con «todos»). Son textos de origen exactos; una prueba comprueba que siguen existiendo.
INFORMATIVOS = frozenset({
	"{pueblo} descubre {tec}.",
	"{pueblo} aprende {tec} de sus vecinos.",
	"{pueblo} recibe {tec} por un acuerdo.",
	"{pueblo} se hace con los secretos de {tec}.",
	"{pueblo} descifra {tec} estudiando restos ajenos.",
	"{pueblo} da con {tec} casi por casualidad.",
	"Termina la crisis en {lugar}: {crisis}. Empieza la recuperación.",
	"{faccion} funda {lugar} en {mundo}: {n} colonos y una dependencia total de los suministros de casa.",
	"{nombre}: terminada la fase {fase}. Quedan {quedan}.",
})


def clave_de_episodio(aviso: E.Aviso) -> str:
	"""Identidad de un aviso para saber si continúa algo ya avisado: su texto, su lugar y los huecos que no son cifras."""
	fijos = [f"{nombre}={valor}" for nombre, valor in sorted(aviso.huecos.items()) if isinstance(valor, str) and not valor.replace(".", "").replace(",", "").replace("%", "").strip().isdigit()]
	return "|".join([aviso.categoria, aviso.texto, aviso.lugar, *fijos])


@dataclass
class Resultado:
	"""Respuesta a una orden. ``mensaje`` es una plantilla en español con ``huecos``."""

	ok: bool = True
	mensaje: str = ""
	huecos: dict[str, Any] = field(default_factory=dict)
	datos: dict[str, Any] = field(default_factory=dict)


def bien(mensaje: str = "", **huecos: Any) -> Resultado:
	"""Orden aceptada."""
	return Resultado(True, mensaje, huecos)


def mal(mensaje: str, **huecos: Any) -> Resultado:
	"""Orden rechazada, con el motivo que se dirá al jugador."""
	return Resultado(False, mensaje, huecos)


class Mundo:
	"""Lo que un sistema necesita para trabajar: la partida, el contenido y el azar."""

	def __init__(self, partida: E.Partida, contenido: Contenido) -> None:
		self.partida = partida
		self.contenido = contenido
		# Los nombres de pueblos y lugares usan las familias del contenido con el que se juega.
		from . import nombres
		nombres.registrar(contenido.de("nombres"))
		self.azar = Azar(partida.semilla)
		if partida.azar_estado:
			self.azar.restaurar(partida.azar_estado)
		# Datos derivados que se recalculan y nunca se guardan (cachés de un turno).
		self.cache: dict[str, Any] = {}
		# El contenido no cambia durante una partida: el orden de las eras y los grupos de ajustes se consultan
		# cientos de miles de veces por turno y se guardan aquí la primera vez. Se guarda el diccionario de valores
		# de cada grupo, no una copia: un cambio hecho en él (las pruebas lo hacen) se sigue viendo.
		self._orden_eras: dict[str, int] = {}
		self._ajustes: dict[str, dict[str, Any]] = {}

	# --- Cronología y avisos -------------------------------------------------

	def hecho(self, tipo: str, texto: str, faccion: str = "", lugar: str = "", prioridad: int = E.NORMAL, /, **huecos: Any) -> E.Hecho:
		"""Apunta un acontecimiento en la cronología persistente."""
		p = self.partida
		hecho = E.Hecho(p.turno, p.anio, tipo, texto, dict(huecos), faccion, lugar, prioridad, self.era_de(faccion))
		p.historia.append(hecho)
		if len(p.historia) > MAX_HISTORIA:
			# Se conservan siempre los importantes; se aligeran los detalles más antiguos.
			antiguos = p.historia[: MAX_HISTORIA // 2]
			p.historia = [h for h in antiguos if h.prioridad >= E.IMPORTANTE] + p.historia[MAX_HISTORIA // 2:]
		return hecho

	def avisar(self, categoria: str, texto: str, prioridad: int = E.NORMAL, lugar: str = "", sonido: str = "", decision: str = "", /, **huecos: Any) -> E.Aviso:
		"""Deja un aviso al jugador. Los avisos iguales del mismo turno se agrupan."""
		p = self.partida
		for anterior in reversed(p.avisos[-40:]):
			if anterior.turno != p.turno:
				break
			if anterior.texto == texto and anterior.huecos == huecos and anterior.lugar == lugar and not decision:
				anterior.repeticiones += 1
				return anterior
		aviso = E.Aviso(p.contadores.get("aviso", 0) + 1, p.turno, p.anio, categoria, texto, dict(huecos), prioridad, False, lugar, sonido, decision)
		p.contadores["aviso"] = aviso.id
		p.avisos.append(aviso)
		if len(p.avisos) > MAX_AVISOS:
			# De lo antiguo solo se conservan los avisos de decisiones que siguen pendientes de verdad.
			p.avisos = [a for a in p.avisos[:-MAX_AVISOS // 2] if a.decision and a.decision in p.decisiones_pendientes] + p.avisos[-MAX_AVISOS // 2:]
		return aviso

	def contar(self, tipo: str, texto: str, faccion: str = "", lugar: str = "", prioridad: int = E.NORMAL, categoria: str = "", sonido: str = "", /, **huecos: Any) -> None:
		"""Apunta un hecho y, si afecta al jugador o es de alcance general, también lo avisa."""
		self.hecho(tipo, texto, faccion, lugar, prioridad, **huecos)
		if not faccion or faccion == self.partida.jugador or prioridad >= E.CRITICO:
			self.avisar(categoria or tipo, texto, prioridad, lugar, sonido, **huecos)

	# --- Ayudas comunes -------------------------------------------------------

	def era_de(self, faccion: str) -> str:
		"""Era de una facción, o la del mundo si no hay facción."""
		f = self.partida.facciones.get(faccion)
		return f.era if f else self.partida.era_mundo

	def orden_era(self, era: str) -> int:
		"""Posición de una era en la sucesión (0 = cosmogénesis)."""
		orden = self._orden_eras.get(era)
		if orden is None:
			eras = self.contenido.de("eras")
			orden = int(eras.get(era, {}).get("orden", 0))
			if era in eras:
				self._orden_eras[era] = orden
		return orden

	def era_alcanzada(self, faccion: E.Faccion, era: str) -> bool:
		"""¿Está la facción en esa era o en una posterior?"""
		return self.orden_era(faccion.era) >= self.orden_era(era)

	def mod(self, faccion: E.Faccion | None, clave: str, base: float = 0.0) -> float:
		"""Modificador sumado de una facción (lo calcula el sistema ``modificadores``)."""
		if faccion is None:
			return base
		return base + faccion.modificadores.get(clave, 0.0)

	def factor(self, faccion: E.Faccion | None, clave: str) -> float:
		"""Multiplicador ``1 + modificador``, nunca por debajo de 0,05."""
		return max(0.05, 1.0 + self.mod(faccion, clave))

	def ajuste(self, grupo: str, clave: str, de_serie: Any) -> Any:
		"""Número de equilibrio leído de los datos, con su valor de serie."""
		valores = self._ajustes.get(grupo)
		if valores is None:
			valores = self.contenido.secciones.get("ajustes", {}).get(grupo, {}).get("valores")
			if valores is None:
				return de_serie
			self._ajustes[grupo] = valores
		return valores.get(clave, de_serie)

	def tiene_tec(self, faccion: E.Faccion, tecnologia: str, minimo: str = E.TEC_PRODUCCION) -> bool:
		"""¿Tiene la facción esa tecnología al menos en el estado indicado?"""
		situacion = faccion.tecnologias.get(tecnologia)
		if situacion is None:
			return False
		return _PUESTO_TEC[situacion.estado] >= _PUESTO_TEC[minimo]


# Puesto de cada estado de una tecnología, para no buscarlo en la lista cada vez.
_PUESTO_TEC = {estado: puesto for puesto, estado in enumerate(E.ORDEN_TEC)}


class Motor:
	"""Aplica órdenes y avanza turnos sobre una partida."""

	def __init__(self, partida: E.Partida, contenido: Contenido) -> None:
		self.mundo = Mundo(partida, contenido)
		self.sistemas: list[ModuleType] = []
		self.ordenes: dict[str, Callable[[Mundo, dict[str, Any]], Resultado]] = {}
		self.oyentes: list[Callable[[str, dict[str, Any]], None]] = []
		# Avisos del último turno que empiezan algo (no continúan un episodio) y los que detuvieron el último avance.
		self.novedades: set[int] = set()
		self.motivo_parada: list[E.Aviso] = []
		for nombre in SISTEMAS:
			try:
				modulo = importlib.import_module(f"omnigenesis.nucleo.sistemas.{nombre}")
			except ModuleNotFoundError as error:
				if error.name and error.name.endswith(nombre):
					log.debug("Sistema no disponible: %s", nombre)
					continue
				raise
			self.sistemas.append(modulo)
			for tipo, funcion in getattr(modulo, "ORDENES", {}).items():
				if tipo in self.ordenes:
					raise RuntimeError(f"La orden «{tipo}» está definida en dos sistemas")
				self.ordenes[tipo] = funcion

	@property
	def partida(self) -> E.Partida:
		"""Partida en curso."""
		return self.mundo.partida

	def escuchar(self, oyente: Callable[[str, dict[str, Any]], None]) -> None:
		"""La interfaz se apunta para saber cuándo ha cambiado algo (``turno``, ``orden``)."""
		self.oyentes.append(oyente)

	def _emitir(self, suceso: str, datos: dict[str, Any]) -> None:
		"""Notifica a los oyentes sin dejar que un fallo suyo rompa la simulación."""
		for oyente in list(self.oyentes):
			try:
				oyente(suceso, datos)
			except Exception:
				log.exception("Un oyente del motor ha fallado en «%s»", suceso)

	def ordenar(self, orden: dict[str, Any], registrar: bool = True) -> Resultado:
		"""Valida y ejecuta una orden. Nunca lanza: un fallo se devuelve como rechazo y se registra."""
		tipo = str(orden.get("tipo", ""))
		funcion = self.ordenes.get(tipo)
		if funcion is None:
			return mal("Orden desconocida: {tipo}", tipo=tipo)
		if self.partida.terminada and tipo != "continuar_tras_final":
			return mal("La partida ha terminado.")
		try:
			resultado = funcion(self.mundo, orden)
		except Exception:
			log.exception("La orden %s ha fallado", orden)
			return mal("La orden no se ha podido ejecutar por un error interno; ha quedado registrado.")
		if resultado.ok and registrar:
			self.partida.registro_ordenes.append({"turno": self.partida.turno, **orden})
		self.partida.azar_estado = self.mundo.azar.estado()
		self._emitir("orden", {"orden": orden, "resultado": resultado})
		return resultado

	def avanzar_turno(self) -> list[E.Aviso]:
		"""Avanza un turno todos los sistemas de la fase actual. Devuelve los avisos nuevos."""
		p = self.partida
		primer_aviso = p.contadores.get("aviso", 0)
		p.turno += 1
		era = self.mundo.contenido.de("eras").get(self.mundo.era_de(p.jugador), {})
		p.anio += int(era.get("anios_por_turno", 1))
		self.mundo.cache.clear()
		for modulo in self.sistemas:
			# La fase se mira en cada sistema: una transición de era puede cambiarla a mitad de turno.
			if p.fase not in getattr(modulo, "FASES", ()):
				continue
			try:
				modulo.turno(self.mundo)
			except Exception:
				# Un error en un sistema no debe perder la partida: se registra y sigue el resto.
				log.exception("El sistema %s ha fallado en el turno %s", modulo.__name__, p.turno)
				self.mundo.avisar("error", "Un sistema del juego ha fallado este turno; el error ha quedado registrado.", E.IMPORTANTE, "", "error")
		p.azar_estado = self.mundo.azar.estado()
		nuevos = [a for a in p.avisos if a.id > primer_aviso]
		self._anotar_episodios(nuevos)
		self._emitir("turno", {"avisos": nuevos})
		return nuevos

	def _anotar_episodios(self, nuevos: list[E.Aviso]) -> None:
		"""Distingue lo que empieza de lo que continúa: un problema que dura solo es novedad el primer turno.

		La memoria vive en ``partida.banderas["episodios_aviso"]`` (clave -> [turno de inicio, último turno]).
		Un episodio sigue abierto mientras el aviso se repita con menos de ``PAUSA_EPISODIO`` turnos de
		separación; los críticos que no ceden vuelven a contar como novedad cada ``RECUERDO_CRITICO`` turnos.
		"""
		p = self.partida
		memoria: dict[str, list[int]] = p.banderas.setdefault("episodios_aviso", {})
		self.novedades = set()
		for aviso in nuevos:
			if aviso.prioridad < E.IMPORTANTE:
				continue
			if aviso.decision:
				self.novedades.add(aviso.id)
				continue
			if aviso.texto in INFORMATIVOS or self._es_ajeno(aviso):
				continue
			clave = clave_de_episodio(aviso)
			previo = memoria.get(clave)
			if previo is None or p.turno - previo[1] > PAUSA_EPISODIO or (aviso.prioridad >= E.CRITICO and p.turno - previo[0] >= RECUERDO_CRITICO):
				memoria[clave] = [p.turno, p.turno]
				self.novedades.add(aviso.id)
			else:
				previo[1] = p.turno
		if p.turno % 25 == 0:
			for clave in [c for c, par in memoria.items() if p.turno - par[1] > PAUSA_EPISODIO]:
				del memoria[clave]

	def _es_ajeno(self, aviso: E.Aviso) -> bool:
		"""¿Habla el aviso de un asentamiento de otro pueblo? Las desgracias ajenas se cuentan, pero no detienen."""
		lugar = self.partida.asentamientos.get(aviso.lugar)
		return lugar is not None and bool(self.partida.jugador) and lugar.faccion != self.partida.jugador

	def detienen(self, nuevos: list[E.Aviso], limite: int) -> list[E.Aviso]:
		"""Avisos del último turno que deben detener un avance de varios turnos con el criterio dado.

		``limite``: 1 todos, 2 importantes y críticos, 3 solo críticos, ``SOLO_DECISIONES`` (solo lo que
		pide decidir) o ``NADA`` (ni eso: las decisiones siguen su costumbre al vencer el plazo). Salvo
		con «todos», lo que ya venía pasando no detiene: solo lo que empieza. Las decisiones sin salida
		(extinción, derrota) y el final de la partida detienen siempre, y eso lo mira ``avanzar``.
		"""
		if limite >= NADA:
			return []
		if limite >= SOLO_DECISIONES:
			return [a for a in nuevos if a.decision]
		if limite <= E.NORMAL:
			return [a for a in nuevos if a.prioridad >= limite]
		return [a for a in nuevos if a.prioridad >= limite and a.id in self.novedades]

	def _decision_ineludible(self) -> bool:
		"""¿Hay pendiente una decisión que no se resuelve sola (ni evento ni crisis)?"""
		return any(d.get("tipo") not in ("evento", "crisis") for d in self.partida.decisiones_pendientes.values())

	def avanzar(self, turnos: int, parar_en: int | None = None) -> list[E.Aviso]:
		"""Avanza varios turnos y se detiene antes si llega un aviso de prioridad suficiente o una decisión."""
		limite = self.partida.config.interrumpir_desde if parar_en is None else parar_en
		acumulados: list[E.Aviso] = []
		self.motivo_parada = []
		for _ in range(max(1, turnos)):
			nuevos = self.avanzar_turno()
			acumulados.extend(nuevos)
			if self.partida.terminada or self._decision_ineludible():
				break
			self.motivo_parada = self.detienen(nuevos, limite)
			if self.motivo_parada:
				break
		return acumulados

	def reproducir(self, registro: list[dict[str, Any]], hasta_turno: int) -> None:
		"""Repite un registro de órdenes turno a turno (pruebas de determinismo)."""
		pendientes = sorted(registro, key=lambda o: o.get("turno", 0))
		indice = 0
		while self.partida.turno <= hasta_turno:
			while indice < len(pendientes) and pendientes[indice].get("turno", 0) == self.partida.turno:
				orden = {k: v for k, v in pendientes[indice].items() if k != "turno"}
				self.ordenar(orden)
				indice += 1
			if self.partida.turno == hasta_turno:
				break
			self.avanzar_turno()
