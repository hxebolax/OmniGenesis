"""Audio del juego: voz, sonidos, ambiente, música y narración.

``Audio`` es la fachada que usa el juego. Reúne la voz del lector (``Voz``), el mezclador, el
pack de sonidos activo, la música por momentos y el narrador de voz neuronal. Todo funciona
sin tarjeta de sonido y sin lector (``pruebas=True``) y ningún fallo de audio tumba el juego.

Claves de configuración que lee ``aplicar_config`` (todas opcionales):

- ``vol_maestro``, ``vol_interfaz``, ``vol_avisos``, ``vol_ambiente``, ``vol_musica``,
  ``vol_narracion``, ``vol_guia``: de 0 a 1,5.
- ``vol_sonidos``: ``{sonido: factor}`` para subir o bajar cada sonido por separado.
- ``pack_sonidos``: carpeta del pack (``sintetico`` de serie).
- ``sonido_mono``: mezcla en mono. ``guia_paneo``: las guías suenan a izquierda o derecha.
- ``voz_sapi``, ``voz_velocidad``, ``voz_tono``, ``voz_volumen``, ``voz_detalle``
  (poco, normal, mucho), ``voz_braille``, ``callar_sin_foco``.
- ``ambiente``, ``musica``: encendidos o apagados. ``musica_modo``: mezclar, solo_mia, solo_generada.
- ``narracion``: voz grabada o generada. ``narracion_personalizada``: generar frases con los
  nombres de la partida. ``pronunciacion``: ``{nombre: cómo se dice}``.
"""

from __future__ import annotations

import logging
from typing import Any

from . import catalogo_sonidos, mods_audio, musica, narrador, packs
from .mezclador import Mezclador
from .voz import Voz

log = logging.getLogger(__name__)

__all__ = ["Audio", "Voz", "Mezclador", "CONFIG_DE_SERIE"]

CONFIG_DE_SERIE: dict[str, Any] = {
	"vol_maestro": 1.0, "vol_interfaz": 0.8, "vol_avisos": 0.9, "vol_ambiente": 0.35, "vol_musica": 0.45,
	"vol_narracion": 1.0, "vol_guia": 0.9, "vol_sonidos": {}, "pack_sonidos": packs.DE_SERIE, "sonido_mono": False,
	"guia_paneo": True, "voz_sapi": False, "voz_velocidad": None, "voz_tono": None, "voz_volumen": None,
	"voz_detalle": "normal", "voz_braille": True, "callar_sin_foco": False, "ambiente": True, "musica": True,
	"musica_modo": "mezclar", "narracion": True, "narracion_personalizada": True, "pronunciacion": {},
}

# Sonido de un aviso según su categoría cuando el aviso no trae el suyo.
SONIDO_DE_CATEGORIA: dict[str, str] = {
	"economia": "dinero", "comercio": "comercio", "construccion": "construccion_terminada", "infraestructura": "construccion_terminada",
	"tecnologia": "tecnologia", "ciencia": "tecnologia", "exploracion": "descubrimiento", "descubrimiento": "descubrimiento",
	"crisis": "crisis", "guerra": "guerra", "conflicto": "guerra", "paz": "paz", "diplomacia": "tratado", "tratado": "tratado",
	"fundacion": "fundacion", "colonizacion": "fundacion", "extincion": "extincion", "biologia": "mutacion", "mutacion": "mutacion",
	"era": "era_nueva", "mision": "llegada", "politica": "eleccion", "protesta": "protesta", "megaestructura": "megaestructura",
	"contacto": "contacto", "hambre": "hambre", "epidemia": "epidemia", "victoria": "victoria", "error": "error",
}
SONIDO_DE_PRIORIDAD = {0: "", 1: "aviso_normal", 2: "aviso_importante", 3: "aviso_critico"}


class Audio:
	"""Todo el audio del juego detrás de unas pocas órdenes."""

	def __init__(self, pruebas: bool = False, config: dict[str, Any] | None = None) -> None:
		self.pruebas = pruebas
		self.voz = Voz(muda=pruebas)
		self.mezclador = Mezclador(sin_dispositivo=pruebas)
		self.voz.al_hablar = self.mezclador.hablar
		self.sonidos = packs.Sonidos()
		self.musica = musica.Musica(self.mezclador, en_hilo=not pruebas)
		self.narrador = narrador.Narrador(self.voz, self.mezclador, en_hilo=not pruebas)
		self.ambiente_activo = True
		self.guia_paneo = True
		self._ambiente: Any = None
		self._nombre_ambiente = ""
		self.config = dict(CONFIG_DE_SERIE)
		self.aplicar_config(config or {})

	# --- Arranque y cierre -----------------------------------------------------------

	def iniciar(self) -> bool:
		"""Abre el dispositivo y carga los sonidos cortos. Devuelve si hay salida de sonido."""
		try:
			self.sonidos.precargar(self.mezclador)
		except Exception:
			log.exception("No se han podido cargar los sonidos")
		return self.mezclador.abrir()

	def comprobar_narrador(self) -> bool:
		"""Prueba (en otro proceso, lento la primera vez) si el motor de voz funciona. Llamar desde un hilo."""
		try:
			return narrador.disponible(self.narrador.idioma)
		except Exception:
			log.exception("Fallo al probar el motor de voz")
			return False

	def actualizar(self) -> None:
		"""Mantenimiento periódico (cada pocos segundos): rotación de la música y vigilancia del dispositivo."""
		try:
			self.musica.actualizar()
			self.mezclador.vigilar()
		except Exception:
			log.exception("Fallo en el mantenimiento del audio")

	def cerrar(self) -> None:
		"""Para todo y suelta el dispositivo."""
		self.narrador.detener()
		self.mezclador.parar_todo()
		self.mezclador.cerrar()
		self.voz.cerrar()

	# --- Configuración ---------------------------------------------------------------

	def aplicar_config(self, cfg: dict[str, Any]) -> None:
		"""Aplica al momento las opciones de audio. Las claves que falten conservan su valor."""
		self.config.update({clave: valor for clave, valor in cfg.items() if clave in CONFIG_DE_SERIE})
		c = self.config
		for bus in ("maestro", "interfaz", "avisos", "ambiente", "musica", "narracion", "guia"):
			self.mezclador.fijar_volumen(bus, float(c[f"vol_{bus}"]))
		self.mezclador.vol_sonido = {str(k): float(v) for k, v in dict(c["vol_sonidos"]).items()}
		self.mezclador.mono = bool(c["sonido_mono"])
		self.guia_paneo = bool(c["guia_paneo"])
		self.voz.configurar(bool(c["voz_sapi"]), c["voz_velocidad"], c["voz_tono"], c["voz_volumen"])
		self.voz.detalle = c["voz_detalle"] if c["voz_detalle"] in ("poco", "normal", "mucho") else "normal"
		self.voz.braille = bool(c["voz_braille"])
		self.voz.callar_sin_foco = bool(c["callar_sin_foco"])
		if c["pack_sonidos"] != self.sonidos.pack:
			self.cambiar_pack(str(c["pack_sonidos"]))
		self.musica.fijar_modo(str(c["musica_modo"]))
		if bool(c["musica"]) != self.musica.activa:
			self.musica.activar(bool(c["musica"]))
		if bool(c["ambiente"]) != self.ambiente_activo:
			self.ambiente_activo = bool(c["ambiente"])
			if not self.ambiente_activo:
				self.parar_ambiente()
		self.narrador.activa = bool(c["narracion"])
		self.narrador.generar_personalizadas = bool(c["narracion_personalizada"])
		self.narrador.pronunciacion = {str(k): str(v) for k, v in dict(c["pronunciacion"]).items()}

	def registrar_mods(self, fuentes: list[tuple[str, Any]]) -> list[str]:
		"""Fija los mods activos cuyo audio se usa (id y carpeta). Vale al momento, sin reiniciar.

		Devuelve los avisos (sonidos que chocan con los del juego, fichas con problemas).
		"""
		anteriores = {sonido.id for sonido in catalogo_sonidos.extra()}
		avisos = mods_audio.registrar(list(fuentes))
		self.sonidos.olvidar_mods()
		# Se sueltan del mezclador los sonidos de mods: los que se han ido y los que puede traer ahora otro mod.
		for nombre in anteriores | {sonido.id for sonido in catalogo_sonidos.extra()}:
			self.mezclador.sonidos.pop(nombre, None)
		return avisos

	def cambiar_pack(self, pack: str) -> None:
		"""Cambia de pack de sonidos en caliente."""
		self.sonidos.elegir(pack)
		self.config["pack_sonidos"] = self.sonidos.pack
		self.mezclador.sonidos.clear()
		self.sonidos.precargar(self.mezclador)
		if self._nombre_ambiente:
			nombre, self._nombre_ambiente = self._nombre_ambiente, ""
			self.poner_ambiente(nombre)

	# --- Sonidos ---------------------------------------------------------------------

	def sonar(self, nombre: str, vol: float = 1.0, pan: float = 0.0) -> Any:
		"""Toca un sonido del catálogo por su bus. Un nombre desconocido no suena y se anota."""
		if not nombre:
			return None
		if not self.sonidos.asegurar(self.mezclador, nombre):
			log.debug("Sonido desconocido: %s", nombre)
			return None
		bus = catalogo_sonidos.bus(nombre)
		if bus == "guia" and not self.guia_paneo:
			pan = 0.0
		return self.mezclador.sonar(nombre, bus=bus, vol=vol, pan=pan)

	def guia(self, nombre: str, pan: float = 0.0) -> Any:
		"""Señal de orientación, opcionalmente a izquierda (-1) o derecha (1). La dirección se dice también con palabras."""
		return self.sonar(nombre, pan=pan)

	def sonido_de_aviso(self, aviso: Any) -> str:
		"""Qué sonido le toca a un aviso: el suyo, el de su categoría o el de su prioridad."""
		leer = aviso.get if isinstance(aviso, dict) else lambda clave, defecto=None: getattr(aviso, clave, defecto)
		propio = str(leer("sonido", "") or "")
		if propio in catalogo_sonidos.SONIDOS:
			return propio
		prioridad = int(leer("prioridad", 1) or 0)
		if prioridad >= 3:
			return "aviso_critico"
		categoria = str(leer("categoria", "") or "")
		return SONIDO_DE_CATEGORIA.get(categoria) or SONIDO_DE_PRIORIDAD.get(prioridad, "aviso_normal")

	def aviso(self, aviso: Any) -> str:
		"""Hace sonar el sonido de un aviso del juego. Devuelve el nombre del sonido."""
		nombre = self.sonido_de_aviso(aviso)
		self.sonar(nombre)
		return nombre

	# --- Ambiente y música -------------------------------------------------------------

	def poner_ambiente(self, nombre: str) -> None:
		"""Pone un ambiente en bucle con fundido cruzado."""
		if nombre == self._nombre_ambiente or nombre not in catalogo_sonidos.SONIDOS:
			return
		self.parar_ambiente()
		self._nombre_ambiente = nombre
		if not self.ambiente_activo or not self.sonidos.asegurar(self.mezclador, nombre):
			return
		self._ambiente = self.mezclador.sonar(nombre, bus="ambiente", bucle=True, fundido=2.0)

	def parar_ambiente(self) -> None:
		"""Quita el ambiente."""
		if self._ambiente is not None:
			self._ambiente.parar(1.5)
			self._ambiente = None
		self._nombre_ambiente = ""

	def ambiente_de(self, era: str = "", lugar: str = "") -> str:
		"""Elige el ambiente: el del lugar si se da (oceano, bosque, ciudad...), si no el de la era."""
		nombre = f"amb_{lugar}" if lugar and f"amb_{lugar}" in catalogo_sonidos.SONIDOS else f"amb_{era}"
		self.poner_ambiente(nombre)
		return nombre

	def musica_de(self, momento: str) -> None:
		"""Pasa a la música de un momento (``menu``, ``era_antigua``, ``crisis``...)."""
		self.musica.poner(momento)

	def musica_de_era(self, era: str) -> None:
		"""Música de una era por su identificador."""
		self.musica.poner(musica.momento_de_era(era))

	# --- Voz y narración ---------------------------------------------------------------

	def decir(self, texto: str, interrumpir: bool = False, guardar: bool = True) -> None:
		"""Atajo de ``voz.decir``."""
		self.voz.decir(texto, interrumpir, guardar)

	def narrar(self, clave: str, texto: str, papel: str = "narrador", huecos: dict[str, Any] | None = None, interrumpir: bool = True) -> str:
		"""Frase de historia: voz grabada, generada o lector. ``texto`` va en español; devuelve por dónde salió."""
		try:
			return self.narrador.decir(clave, texto, papel, huecos, interrumpir)
		except Exception:
			log.exception("Fallo al narrar %s", clave)
			self.voz.decir(texto, interrumpir)
			return "lector"

	def callar(self) -> None:
		"""Calla la voz y la narración."""
		self.narrador.callar()
		self.voz.callar()
		self.mezclador.hablar(0)
