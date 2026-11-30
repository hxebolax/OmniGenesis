"""Sesión de juego: lo que comparten las dos interfaces.

La sesión reúne las opciones, el audio, el contenido y la partida en curso, y ofrece las
operaciones que cualquier interfaz necesita: crear, guardar y cargar partidas, dar órdenes,
pasar turnos y saber qué decir y qué hacer sonar. No sabe nada de pygame ni de wxPython.
"""

from __future__ import annotations

import builtins
import logging
from pathlib import Path
from typing import Any, Callable

from .. import config as configuracion
from ..audio import Audio
from ..nucleo import creacion, datos, i18n, persistencia
from ..nucleo import estado as E
from ..nucleo.i18n import tr
from ..nucleo.simulacion import Motor, Mundo, Resultado
from . import textos

log = logging.getLogger(__name__)

# Opción del jugador -> clave que entiende el audio.
MAPA_AUDIO = {
	"sonido.vol_maestro": "vol_maestro", "sonido.vol_interfaz": "vol_interfaz", "sonido.vol_avisos": "vol_avisos",
	"sonido.vol_ambiente": "vol_ambiente", "sonido.vol_musica": "vol_musica", "sonido.vol_narracion": "vol_narracion",
	"sonido.vol_guia": "vol_guia", "sonido.volumenes": "vol_sonidos", "sonido.pack": "pack_sonidos", "sonido.mono": "sonido_mono",
	"sonido.ambiente": "ambiente", "accesibilidad.audio_espacial": "guia_paneo", "voz.velocidad": "voz_velocidad", "voz.tono": "voz_tono",
	"voz.volumen": "voz_volumen", "voz.detalle": "voz_detalle", "voz.braille": "voz_braille", "narracion.activada": "narracion",
	"narracion.voces_neuronales": "narracion_personalizada",
}
MODOS_MUSICA = {"generada": "solo_generada", "mezclar": "mezclar", "mia": "solo_mia"}
PAPELES = {"": "narrador", "Narrador": "narrador", "Cronista": "cronista", "Consejera científica": "cientifico", "Consejero militar": "militar",
	"Diplomática": "diplomatico", "Tutorial": "tutorial"}


class Sesion:
	"""Estado de la aplicación mientras está abierta."""

	def __init__(self, pruebas: bool = False, carpeta_config: Path | None = None) -> None:
		self.pruebas = pruebas
		self.cfg = configuracion.Config(carpeta_config) if (pruebas or carpeta_config) else configuracion.cfg()
		self.audio = Audio(pruebas=pruebas, config=self.config_audio())
		self.contenido: datos.Contenido = datos.Contenido()
		self.motor: Motor | None = None
		self.ranura = ""
		self.oyentes: list[Callable[[str], None]] = []
		self.tareas: list[Callable[[float], bool]] = []
		self._momento_musica = ""
		self._ducking_de_serie: float | None = None
		self.cargar_idioma()
		self.recargar_contenido()
		self.aplicar_opciones_generales()
		if not pruebas:
			try:
				self.audio.iniciar()
			except Exception:
				log.exception("No se pudo iniciar el audio; el juego sigue sin sonido")
		self.cfg.escuchar(self._al_cambiar_opcion)

	# --- Opciones, idioma y contenido ---------------------------------------------

	def opcion(self, clave: str, de_serie: Any = None) -> Any:
		"""Valor de una opción, con respaldo si no existe."""
		try:
			return self.cfg.get(clave)
		except Exception:
			return de_serie

	def config_audio(self) -> dict[str, Any]:
		"""Opciones del jugador traducidas a las claves del audio."""
		resultado: dict[str, Any] = {}
		for clave, destino in MAPA_AUDIO.items():
			valor = self.opcion(clave)
			if valor is not None:
				resultado[destino] = valor
		resultado["voz_sapi"] = self.opcion("voz.motor", "lector") == "sapi"
		resultado["callar_sin_foco"] = not self.opcion("voz.hablar_sin_foco", False)
		modo = self.opcion("sonido.musica", "mezclar")
		resultado["musica"] = modo != "ninguna" and bool(self.opcion("sonido.activado", True))
		resultado["musica_modo"] = MODOS_MUSICA.get(modo, "mezclar")
		if not self.opcion("sonido.activado", True):
			resultado["vol_maestro"] = 0.0
		nombre = str(self.opcion("general.nombre_jugador", "") or "")
		dicho = str(self.opcion("narracion.pronunciacion_nombre", "") or "")
		if nombre and dicho:
			resultado["pronunciacion"] = {nombre: dicho}
		return resultado

	def aplicar_opciones_generales(self) -> None:
		"""Aplica las opciones que no pasan por ``Audio.aplicar_config``: registro, cifras, ducking e hilos de voz."""
		logging.getLogger().setLevel(logging.DEBUG if self.opcion("registro.nivel", "info") == "debug" else logging.INFO)
		i18n.poner_formato_numeros(str(self.opcion("juego.numeros", "palabras") or "palabras"))
		try:
			from ..audio import mezclador as modulo_mezclador
			if self._ducking_de_serie is None:
				self._ducking_de_serie = float(modulo_mezclador.NIVEL_DUCKING)
			# Sin la opción, la música y el ambiente no bajan mientras habla el narrador.
			modulo_mezclador.NIVEL_DUCKING = self._ducking_de_serie if self.opcion("sonido.bajar_al_hablar", True) else 1.0
			self.audio.narrador.hilos = max(1, int(self.opcion("narracion.hilos", 2) or 2))
		except Exception:
			log.debug("No se pudieron aplicar las opciones de mezcla", exc_info=True)

	def _al_cambiar_opcion(self, clave: str, valor: Any) -> None:
		"""Aplica al momento los cambios de opciones que afectan al sonido y a la voz."""
		if clave in ("registro.nivel", "juego.numeros", "sonido.bajar_al_hablar", "narracion.hilos"):
			self.aplicar_opciones_generales()
		if clave.split(".")[0] in ("sonido", "voz", "narracion", "accesibilidad", "general"):
			try:
				self.audio.aplicar_config(self.config_audio())
			except Exception:
				log.exception("No se pudo aplicar la opción %s", clave)
		if clave == "general.genero_jugador":
			i18n.poner_genero(int(valor or 0))

	def cargar_idioma(self) -> None:
		"""Activa el idioma elegido (o el del sistema) con las traducciones de los mods."""
		from ..nucleo import rutas
		codigo = i18n.elegir(str(self.opcion("general.idioma", "auto") or "auto"))
		carpetas = [c for c in rutas.mods().iterdir() if c.is_dir()] if rutas.mods().is_dir() else []
		i18n.cargar(codigo, carpetas)
		# El narrador habla en el idioma del juego: busca sus grabaciones y su reparto en ese idioma.
		self.audio.narrador.fijar_idioma(codigo)
		i18n.poner_genero(int(self.opcion("general.genero_jugador", 0) or 0))
		# Las piezas wx compartidas traducen con ``_``, como es costumbre con gettext.
		builtins._ = tr  # type: ignore[attr-defined]

	def recargar_contenido(self) -> list[str]:
		"""Carga el contenido con los mods activos. Devuelve el diagnóstico de los mods rechazados."""
		desactivados = set(self.opcion("mods.desactivados", []) or [])
		try:
			self.contenido = datos.cargar(con_mods=True, desactivados=desactivados, orden=list(self.opcion("mods.orden", []) or []))
		except datos.ErrorContenido:
			log.exception("El contenido con mods no carga; se usa solo el de serie")
			self.contenido = datos.cargar(con_mods=False)
			self.contenido.diagnostico.append("Los mods no se han podido cargar; se juega solo con el contenido de serie.")
		self._cargar_audio_de_mods(desactivados)
		return list(self.contenido.diagnostico)

	def _cargar_audio_de_mods(self, desactivados: set[str]) -> None:
		"""Da de alta los sonidos, la música y las voces de los mods activos.

		Un mod cuyo audio no es válido (un archivo que no es audio, una ficha rota) se rechaza
		entero, igual que si tuviera un error en sus datos: nada se carga a medias.
		"""
		from ..audio import catalogo_sonidos, mods_audio

		rechazados: dict[str, list[str]] = {}
		for ficha in self.contenido.mods:
			if ficha.activo and not ficha.errores:
				problemas = mods_audio.validar(Path(ficha.carpeta))
				if problemas:
					rechazados[ficha.id] = problemas
		if rechazados:
			try:
				self.contenido = datos.cargar(con_mods=True, desactivados=desactivados | set(rechazados), orden=list(self.opcion("mods.orden", []) or []))
			except datos.ErrorContenido:
				log.exception("No se pudo recargar sin los mods con audio inválido")
				self.contenido = datos.cargar(con_mods=False)
			for ficha in self.contenido.mods:
				if ficha.id in rechazados:
					ficha.errores.extend(rechazados[ficha.id])
					for problema in rechazados[ficha.id]:
						self.contenido.diagnostico.append(f"Mod «{ficha.nombre}»: {problema}")
		fuentes = [(ficha.id, Path(ficha.carpeta)) for ficha in self.contenido.mods if ficha.activo and not ficha.errores and ficha.id not in rechazados]
		try:
			avisos = self.audio.registrar_mods(fuentes)
		except Exception:
			log.exception("No se pudo registrar el audio de los mods")
			avisos = []
		self.contenido.avisos.extend(avisos)
		# Un sonido nombrado en el contenido que no existe no rompe nada (suena el de serie), pero se avisa.
		for seccion in ("eventos", "crisis", "anomalias", "megaestructuras", "escenarios"):
			for identificador, elemento in sorted(self.contenido.de(seccion).items()):
				sonido = elemento.get("sonido")
				if sonido and sonido not in catalogo_sonidos.SONIDOS:
					self.contenido.avisos.append(f"{seccion}/{identificador}: nombra el sonido «{sonido}», que no existe ni en el juego ni en ningún mod activo.")

	# --- Acceso a la partida ---------------------------------------------------------

	@property
	def partida(self) -> E.Partida | None:
		"""Partida en curso."""
		return self.motor.partida if self.motor else None

	@property
	def mundo(self) -> Mundo:
		"""Mundo de la partida en curso (solo se usa con partida)."""
		assert self.motor is not None
		return self.motor.mundo

	@property
	def jugador(self) -> E.Faccion | None:
		"""Facción del jugador, o ``None`` en la fase biológica."""
		return self.partida.faccion_jugador() if self.partida else None

	def avisar_cambio(self, que: str = "estado") -> None:
		"""Dice a la interfaz que algo ha cambiado y debe refrescarse."""
		for oyente in list(self.oyentes):
			try:
				oyente(que)
			except Exception:
				log.exception("Un oyente de la sesión ha fallado")

	# --- Partidas ---------------------------------------------------------------------

	def nueva_partida(self, nombre: str, config: E.ConfigPartida, semilla: int | None = None, escenario: str = "", cuerpo_natal: str = "",
			era_inicio: str = "cosmogenesis", especie: str = "") -> Motor:
		"""Crea una partida y la deja como partida en curso."""
		config.nombre_jugador = str(self.opcion("general.nombre_jugador", "") or "")
		config.genero_jugador = int(self.opcion("general.genero_jugador", 0) or 0)
		config.autoguardado_cada = int(self.opcion("general.autoguardado_cada", 5) or 0)
		config.interrumpir_desde = int(self.opcion("juego.interrumpir_desde", E.CRITICO) or E.CRITICO)
		self.motor = creacion.crear_partida(self.contenido, config, semilla, nombre, escenario, cuerpo_natal, era_inicio, especie)
		textos.fijar_ausentes(None)
		self.ranura = persistencia.nombre_ranura(nombre)
		log.info("Partida nueva: era %s, escenario %s, mods %s", era_inicio, escenario or "ninguno", len(self.partida.mods_activos))
		self.ambientar()
		return self.motor

	def guardar(self, ranura: str = "") -> str:
		"""Guarda la partida en curso. Devuelve la ranura usada."""
		if self.motor is None:
			raise persistencia.ErrorGuardado(tr("No hay ninguna partida que guardar."))
		ranura = ranura or self.ranura or "partida"
		self.partida.azar_estado = self.mundo.azar.estado()
		self._apuntar_nombres_de_mods()
		persistencia.guardar(self.partida, ranura)
		if not ranura.startswith(persistencia.RANURA_AUTO):
			self.ranura = ranura
			self.cfg.poner("general.ultima_partida", ranura)
		log.info("Partida guardada en el turno %s", self.partida.turno)
		return ranura

	def autoguardar(self) -> None:
		"""Guardado automático; un fallo se registra y no molesta.

		Se conservan los últimos «general.num_autoguardados»: el más reciente es ``autoguardado``
		y los anteriores ``autoguardado_2``, ``autoguardado_3``...
		"""
		try:
			cuantos = max(1, int(self.opcion("general.num_autoguardados", 3) or 1))
			for numero in range(cuantos, 1, -1):
				anterior = persistencia.ruta_de(persistencia.RANURA_AUTO if numero == 2 else f"{persistencia.RANURA_AUTO}_{numero - 1}")
				if anterior.exists():
					anterior.replace(persistencia.ruta_de(f"{persistencia.RANURA_AUTO}_{numero}"))
			self.guardar(persistencia.RANURA_AUTO)
		except persistencia.ErrorGuardado:
			log.exception("Fallo del autoguardado")

	def cargar(self, ranura: str) -> list[str]:
		"""Carga una partida. Devuelve avisos (mods distintos, recuperada de una copia)."""
		partida = persistencia.cargar(ranura)
		avisos: list[str] = []
		try:
			from ..servicios import gestor_mods
			avisos.extend(gestor_mods.compatibilidad(partida.mods_activos, self.contenido.mods_activos(), dict((partida.banderas.get("nombres_de_mods") or {}).get("mods", {}))))
		except Exception:
			log.debug("No se pudo comparar los mods de la partida", exc_info=True)
		if partida.banderas.pop("recuperada_de_copia", None):
			avisos.append(tr("El archivo de la partida estaba dañado y se ha recuperado la copia de seguridad anterior."))
		self.motor = Motor(partida, self.contenido)
		guardados = (partida.banderas.get("nombres_de_mods") or {}).get("elementos", {})
		textos.fijar_ausentes({clave.split("/", 1)[1]: nombre for clave, nombre in guardados.items()
			if "/" in clave and clave.split("/", 1)[1] not in self.contenido.de(clave.split("/", 1)[0])},
			faltan_mods=bool({e.partition("@")[0] for e in partida.mods_activos} - {e.partition("@")[0] for e in self.contenido.mods_activos()}))
		self.ranura = ranura if not ranura.startswith(persistencia.RANURA_AUTO) else (persistencia.nombre_ranura(partida.nombre) or "partida")
		log.info("Partida cargada en el turno %s", partida.turno)
		self.ambientar()
		return avisos

	def _apuntar_nombres_de_mods(self) -> None:
		"""Guarda con la partida cómo se llama lo que aportan los mods, para poder decirlo si un día faltan."""
		elementos: dict[str, str] = {}
		for clave, origen in self.contenido.origen.items():
			if origen == "base" or "/" not in clave:
				continue
			seccion, identificador = clave.split("/", 1)
			nombre = self.contenido.de(seccion).get(identificador, {}).get("nombre")
			if isinstance(nombre, str) and nombre:
				elementos[clave] = nombre
		previos = self.partida.banderas.get("nombres_de_mods") or {}
		# Lo apuntado en guardados anteriores se conserva: el mod puede faltar ya ahora.
		elementos = {**previos.get("elementos", {}), **elementos}
		mods = {**previos.get("mods", {}), **{m.id: m.nombre for m in self.contenido.mods if m.activo and not m.errores}}
		if elementos or mods:
			self.partida.banderas["nombres_de_mods"] = {"mods": mods, "elementos": elementos}

	def cerrar_partida(self) -> None:
		"""Vuelve al menú principal."""
		self.motor = None
		textos.fijar_ausentes(None)
		self.audio.parar_ambiente()
		self.musica("menu")

	def guardar_por_si_acaso(self) -> bool:
		"""Guardado de emergencia antes de cerrarse por un error."""
		if self.motor is None:
			return False
		try:
			self.guardar(persistencia.RANURA_AUTO)
			return True
		except Exception:
			log.exception("No se pudo hacer el guardado de emergencia")
			return False

	# --- Órdenes y turnos --------------------------------------------------------------

	def ordenar(self, orden: dict[str, Any]) -> tuple[bool, str, Resultado]:
		"""Da una orden. Devuelve si se aceptó, la frase para decir y el resultado completo."""
		if self.motor is None:
			return False, tr("No hay ninguna partida en curso."), Resultado(False)
		resultado = self.motor.ordenar(orden)
		return resultado.ok, textos.resultado(resultado), resultado

	def pasar_turnos(self, cuantos: int = 1) -> list[E.Aviso]:
		"""Avanza turnos (se detiene ante avisos importantes o decisiones) y autoguarda cuando toca."""
		if self.motor is None:
			return []
		era_antes = self.partida.era_mundo
		# Qué avisos detienen el avance lo decide la opción de ahora, no la que había al crear la partida.
		avisos = self.motor.avanzar(cuantos, int(self.opcion("juego.interrumpir_desde", E.CRITICO) or E.CRITICO))
		cada = int(self.opcion("general.autoguardado_cada", 5) or 0)
		if cada > 0 and self.partida.turno % cada == 0:
			self.autoguardar()
		if self.partida.era_mundo != era_antes:
			self.ambientar()
		return avisos

	def avisos_para_decir(self, avisos: list[E.Aviso]) -> list[E.Aviso]:
		"""Los avisos del turno que merece la pena decir, los más importantes primero y con un tope."""
		minimo = E.NORMAL if self.opcion("voz.anunciar_avisos", True) else E.IMPORTANTE
		elegidos = sorted((a for a in avisos if a.prioridad >= minimo), key=lambda a: (-a.prioridad, a.id))
		return elegidos[: int(self.opcion("voz.max_avisos_dichos", 6) or 6)]

	def sin_leer(self) -> int:
		"""Cuántos avisos quedan sin leer."""
		return sum(1 for a in self.partida.avisos if not a.leido) if self.partida else 0

	# --- Sonido, música y narración --------------------------------------------------------

	def ambientar(self) -> None:
		"""Pone el ambiente y la música de la era en curso."""
		if self.partida is None:
			return
		try:
			del_lugar = self.ambiente_del_lugar()
			if del_lugar:
				self.audio.poner_ambiente(del_lugar)
			else:
				self.audio.ambiente_de(self.partida.era_mundo)
			propia = self.musica_de_escenario()
			if propia:
				self.audio.musica_de(propia)
			else:
				self.audio.musica_de_era(self.partida.era_mundo)
			self._momento_musica = "era"
		except Exception:
			log.debug("No se pudo ambientar", exc_info=True)

	def ambiente_del_lugar(self) -> str:
		"""Ambiente sonoro del hábitat donde vive el jugador, si su contenido declara uno (campo ``ambiente``).

		En la fase social es la región de la capital; en la biológica, la cuna de la vida.
		"""
		from ..audio import catalogo_sonidos

		p = self.partida
		if p is None:
			return ""
		region = ""
		jugador = p.faccion_jugador()
		if jugador is not None:
			capital = p.asentamientos.get(jugador.capital)
			region = capital.region if capital else ""
		elif isinstance(p.banderas.get("cuna"), dict):
			region = str(p.banderas["cuna"].get("habitat", ""))
		biosfera = p.biosfera_natal()
		habitat = biosfera.habitats.get(region) if biosfera and region else None
		if habitat is None:
			return ""
		ambiente = str(self.contenido.de("habitats").get(habitat.tipo, {}).get("ambiente") or "")
		return ambiente if ambiente in catalogo_sonidos.SONIDOS and catalogo_sonidos.es_bucle(ambiente) else ""

	def musica_de_escenario(self) -> str:
		"""Momento musical propio del escenario, mientras dura su planteamiento.

		Un escenario (del juego o de un mod) puede pedir su música con el campo ``musica``. Suena
		en lugar de la de la era hasta que el jugador pasa a otra era; después manda la era.
		"""
		p = self.partida
		if p is None or not p.escenario:
			return ""
		escenario = self.contenido.de("escenarios").get(p.escenario, {})
		momento = str(escenario.get("musica") or "")
		if not momento or p.era_mundo != escenario.get("era", p.era_mundo):
			return ""
		from ..audio import musica as musica_audio
		return momento if musica_audio.pistas(momento) else ""

	def sonido_de_aviso(self, aviso: Any) -> str:
		"""Sonido de un aviso: el que declare el contenido para ese suceso, crisis, hallazgo o megaestructura; si no, el de serie.

		El núcleo avisa con sonidos genéricos; el contenido (también el de los mods) puede dar a
		cada cosa el suyo con el campo ``sonido``, y aquí se casan.
		"""
		from ..audio import catalogo_sonidos

		p = self.partida
		propio = ""
		if p is not None:
			jugador = p.jugador
			decision = p.decisiones_pendientes.get(getattr(aviso, "decision", "") or "")
			if decision and decision.get("tipo") == "evento":
				propio = self.contenido.de("eventos").get(decision.get("evento", ""), {}).get("sonido", "")
			elif decision and decision.get("tipo") == "crisis":
				propio = self.contenido.de("crisis").get(decision.get("crisis_tipo", ""), {}).get("sonido", "")
			elif getattr(aviso, "categoria", "") == "crisis":
				candidatas = [c for c in p.crisis.values() if not c.resuelta and (not jugador or c.faccion == jugador)]
				del_lugar = [c for c in candidatas if c.lugar == getattr(aviso, "lugar", "")] or candidatas
				if del_lugar:
					ultima = max(del_lugar, key=lambda c: (c.inicio_turno, c.id))
					propio = self.contenido.de("crisis").get(ultima.tipo, {}).get("sonido", "")
			elif getattr(aviso, "categoria", "") in ("exploracion", "descubrimiento", "hallazgo"):
				nuevos = [h for h in p.hallazgos.values() if h.turno == p.turno and (not jugador or h.descubridor == jugador)]
				if nuevos:
					propio = self.contenido.de("anomalias").get(max(nuevos, key=lambda h: h.id).tipo, {}).get("sonido", "")
			elif getattr(aviso, "categoria", "") == "megaestructura":
				propias = [m for m in p.megaproyectos.values() if (not jugador or m.faccion == jugador) and m.lugar == getattr(aviso, "lugar", m.lugar)]
				if propias:
					propio = self.contenido.de("megaestructuras").get(max(propias, key=lambda m: m.id).tipo, {}).get("sonido", "")
		if propio and propio in catalogo_sonidos.SONIDOS:
			return str(propio)
		return self.audio.sonido_de_aviso(aviso)

	def musica_de_crisis(self) -> str:
		"""Momento musical propio de la crisis activa más grave del jugador, si su contenido lo declara."""
		p = self.partida
		if p is None:
			return ""
		from ..audio import musica as musica_audio
		activas = [c for c in p.crisis.values() if c.activa and not c.resuelta and (not p.jugador or c.faccion == p.jugador)]
		for crisis in sorted(activas, key=lambda c: (-c.gravedad, c.id)):
			momento = str(self.contenido.de("crisis").get(crisis.tipo, {}).get("musica") or "")
			if momento and musica_audio.pistas(momento):
				return momento
		return ""

	def musica(self, momento: str) -> None:
		"""Cambia la música a un momento (menu, crisis, guerra, descubrimiento...)."""
		if momento == self._momento_musica:
			return
		self._momento_musica = momento
		try:
			self.audio.musica_de(momento)
		except Exception:
			log.debug("No se pudo poner la música de %s", momento, exc_info=True)

	def papel_de(self, quien: str) -> str:
		"""Voz del reparto que corresponde a quien habla (también los papeles nuevos que definen los mods)."""
		if quien in PAPELES:
			return PAPELES[quien]
		from ..audio import mods_audio
		for papel, nombre in mods_audio.nombres_de_papeles().items():
			if quien in (nombre, papel):
				return papel
		return "narrador"

	def huecos_narracion(self) -> dict[str, Any]:
		"""Datos del jugador que pueden aparecer en frases narradas personalizadas."""
		jugador = self.jugador
		return {"jugador": str(self.opcion("general.nombre_jugador", "") or tr("viajero")), "pueblo": jugador.nombre if jugador else tr("tu linaje"),
			"mundo": self.nombre_mundo_natal()}

	def huecos_de(self, texto: str) -> dict[str, Any] | None:
		"""Huecos para narrar una frase, o ``None`` si no lleva ninguno.

		La diferencia importa: una frase sin huecos tiene su voz grabada de antemano; una con
		huecos es personalizada y se genera (y se guarda en caché) en el equipo del jugador.
		"""
		return self.huecos_narracion() if ("{" in texto or "[" in texto) else None

	def texto_narracion(self, texto: str) -> str:
		"""Texto narrado ya traducido y con los datos del jugador puestos."""
		return textos.rellenar(texto, self.huecos_narracion())

	def nombre_mundo_natal(self) -> str:
		"""Nombre del mundo de origen."""
		if self.partida is None or not self.partida.cuerpo_natal:
			return ""
		from ..nucleo import universo
		try:
			return universo.cuerpo(self.partida, self.partida.cuerpo_natal)["nombre"]
		except Exception:
			return ""

	# --- Vida de la aplicación ----------------------------------------------------------------

	def paso(self, dt: float) -> None:
		"""Avanza las tareas en segundo plano que la interfaz ha registrado (descargas, comprobaciones)."""
		for tarea in list(self.tareas):
			try:
				if tarea(dt):
					self.tareas.remove(tarea)
			except Exception:
				log.exception("Una tarea de fondo ha fallado")
				self.tareas.remove(tarea)

	def al_cerrar_ventana(self) -> None:
		"""Al cerrar la ventana con una partida abierta, se guarda sola."""
		if self.motor is not None and self.opcion("general.autoguardado_cada", 5):
			self.autoguardar()

	def cerrar(self) -> None:
		"""Guarda las opciones y apaga el audio."""
		try:
			self.cfg.guardar()
		except Exception:
			log.exception("No se pudieron guardar las opciones")
		try:
			self.audio.cerrar()
		except Exception:
			log.debug("Fallo al cerrar el audio", exc_info=True)
