"""Narración con voz neuronal (motor Phonon, biblioteca ``ptts``).

Hay tres caminos para una frase, del mejor al de respaldo:

1. **Grabada**: ``data/voces/<idioma>/<clave>.ogg``, generada de antemano con
   ``herramientas/generar_voces.py`` a partir de la sección de contenido ``narracion``.
2. **Personalizada**: si la frase lleva datos de la partida (el nombre del jugador, de su
   especie, de su civilización), se genera en segundo plano y se guarda en
   ``data/cache/voces/<huella>.ogg``. La primera vez la dice el lector; las siguientes, la voz.
3. **Lector de pantalla**: si el motor no está, el procesador no puede con él, la narración
   está desactivada o la frase aún no se ha generado. Nunca se queda nada sin decir.

Carpetas del motor (``data/phonon``): ``config.json``, ``tokenizer.json``, ``model.q8.gguf``,
``voces/<idioma>/<voz>.safetensors`` y ``reparto_<idioma>.json`` (papel -> voz). Añadir un
idioma es añadir su carpeta de voces, su reparto y su carpeta en ``data/voces``.

El motor es código nativo que en algunos equipos se cae sin avisar. Por eso ``disponible`` lo
prueba primero en **otro proceso** y recuerda el resultado; el juego solo lo carga si la
prueba salió bien.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Callable

import numpy as np

from ..nucleo import i18n, rutas
from ..nucleo.version import VERSION
from . import sintesis

log = logging.getLogger(__name__)

# Cambia si cambia la manera de generar: lo ya generado en la caché se rehace.
VERSION_VOCES = 1
PAPELES = ("narrador", "cronista", "cientifico", "militar", "diplomatico", "tutorial")
ARG_PRUEBA = "--probar-motor-voz"
PILA_HILO = 64 * 1024 * 1024
SEMILLAS = (7, 23, 51)
NECESARIAS = ("AVX2", "FMA", "F16C")
_cerrojo_pila = threading.Lock()
_estado: dict[str, Any] = {"ok": None, "motivo": ""}


# --- Rutas ------------------------------------------------------------------------------

def carpeta_motor() -> Path:
	"""Carpeta del motor de voz."""
	return rutas.datos() / "phonon"


def carpeta_voces_motor(idioma: str) -> Path:
	"""Timbres de voz de un idioma."""
	return carpeta_motor() / "voces" / idioma


def carpeta_grabadas(idioma: str) -> Path:
	"""Frases pregeneradas de un idioma."""
	return rutas.voces() / idioma


def carpeta_cache() -> Path:
	"""Frases personalizadas generadas en este equipo."""
	return rutas.cache() / "voces"


def idiomas_con_voz() -> list[str]:
	"""Idiomas para los que hay reparto y voces."""
	encontrados = []
	for archivo in sorted(carpeta_motor().glob("reparto_*.json")):
		codigo = archivo.stem.split("_", 1)[1]
		if carpeta_voces_motor(codigo).is_dir():
			encontrados.append(codigo)
	return encontrados


def reparto(idioma: str) -> dict[str, str]:
	"""Papel -> nombre del archivo de voz (sin extensión) en un idioma."""
	archivo = carpeta_motor() / f"reparto_{idioma}.json"
	try:
		datos = json.loads(archivo.read_text(encoding="utf-8"))
		return {str(k): str(v) for k, v in datos.get("papeles", {}).items()}
	except (OSError, ValueError):
		return {}


# --- Texto ------------------------------------------------------------------------------

def para_decir(texto: str, pronunciacion: dict[str, str] | None = None) -> str:
	"""Prepara un texto para el motor: quita comillas angulares, suaviza signos y aplica pronunciaciones."""
	for palabra, dicho in sorted((pronunciacion or {}).items(), key=lambda par: -len(par[0])):
		if palabra and dicho:
			texto = re.sub(rf"(?<!\w){re.escape(palabra)}(?!\w)", dicho, texto)
	texto = texto.replace("«", "").replace("»", "").replace(";", ",").replace("…", ".").replace("—", ", ")
	return re.sub(r"\s+", " ", texto).strip()


def limpiar(pcm: Any, frecuencia: int) -> np.ndarray:
	"""Recorta el silencio de los extremos y normaliza el pico."""
	pcm = np.asarray(pcm, dtype=np.float32)
	fuerte = np.where(np.abs(pcm) > 0.01)[0]
	if len(fuerte):
		pcm = pcm[max(0, fuerte[0] - int(0.05 * frecuencia)):min(len(pcm), fuerte[-1] + int(0.15 * frecuencia))]
	pico = float(np.abs(pcm).max()) if len(pcm) else 0.0
	return pcm * (0.89 / pico) if pico > 0 else pcm


def huella(idioma: str, voz: str, texto: str) -> str:
	"""Nombre de caché de una frase: cambia con el idioma, la voz, el texto o la forma de generar."""
	return hashlib.sha1(f"{VERSION_VOCES}|{idioma}|{voz}|{texto}".encode("utf-8")).hexdigest()


# --- ¿Se puede usar el motor? -------------------------------------------------------------

def capacidades() -> dict[str, bool | None]:
	"""Lo que tiene el procesador de lo que pide el motor. ``None`` donde no se sabe."""
	caps: dict[str, bool | None] = dict.fromkeys(NECESARIAS)
	try:
		import ctypes
		caps["AVX2"] = bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))
	except Exception:
		log.debug("No se puede preguntar por AVX2 a Windows", exc_info=True)
	try:
		from numpy._core._multiarray_umath import __cpu_features__ as cpu
		for nombre, clave in (("AVX2", "AVX2"), ("FMA", "FMA3"), ("F16C", "F16C")):
			if clave in cpu:
				caps[nombre] = bool(cpu[clave]) and caps[nombre] is not False
	except Exception:
		log.debug("numpy no dice las capacidades del procesador", exc_info=True)
	return caps


def firma_motor() -> str:
	"""Cambia si cambian los archivos del motor: el resultado recordado deja de valer."""
	partes = [VERSION, str(VERSION_VOCES)]
	for nombre in ("model.q8.gguf", "config.json", "tokenizer.json"):
		archivo = carpeta_motor() / nombre
		try:
			dato = archivo.stat()
			partes.append(f"{nombre}:{dato.st_size}:{int(dato.st_mtime)}")
		except OSError:
			partes.append(f"{nombre}:falta")
	return "|".join(partes)


def _ruta_recuerdo() -> Path:
	return carpeta_cache() / "motor_probado.json"


def _leer_recuerdo() -> dict[str, Any] | None:
	try:
		datos = json.loads(_ruta_recuerdo().read_text(encoding="utf-8"))
	except (OSError, ValueError):
		return None
	return datos if datos.get("firma") == firma_motor() else None


def _guardar_recuerdo(ok: bool, motivo: str) -> None:
	try:
		carpeta_cache().mkdir(parents=True, exist_ok=True)
		temporal = _ruta_recuerdo().with_suffix(".tmp")
		temporal.write_text(json.dumps({"firma": firma_motor(), "ok": ok, "motivo": motivo}), encoding="utf-8")
		os.replace(temporal, _ruta_recuerdo())
	except OSError:
		log.debug("No se puede recordar la prueba del motor", exc_info=True)


def orden_prueba() -> list[str]:
	"""Cómo se lanza el proceso de prueba: el propio juego con un argumento."""
	if getattr(sys, "frozen", False):
		return [sys.executable, ARG_PRUEBA, str(carpeta_motor())]
	return [sys.executable, "-m", "omnigenesis.audio.narrador", ARG_PRUEBA, str(carpeta_motor())]


def prueba_en_este_proceso(carpeta: str | None = None) -> int:
	"""Lo que hace el proceso de prueba: cargar el motor y decir «Hola». 0 bien, 10 no carga, 11 no genera.

	Si el motor se cae de golpe, el proceso muere sin devolver nada: justo lo que el juego quiere
	saber sin morir él.
	"""
	try:
		import ctypes
		ctypes.windll.kernel32.SetErrorMode(0x8003)
	except Exception:
		pass
	base = Path(carpeta) if carpeta else carpeta_motor()
	try:
		import ptts
	except BaseException:
		return 10
	try:
		idioma = next((sub.name for sub in sorted((base / "voces").iterdir()) if sub.is_dir()), "es")
		voces = sorted((base / "voces" / idioma).glob("*.safetensors"))
		tts = ptts.TTS(str(base), lang=idioma, quant="q8")
		tts.add_voice(voces[0].stem, str(voces[0]))
		pcm = tts.synth("Hola.", voice=voces[0].stem, seed=7)
		return 0 if len(pcm) > 1000 else 11
	except BaseException:
		return 11


def atender_prueba(argumentos: list[str]) -> bool:
	"""``main.py`` la llama lo primero: si el proceso es la prueba del motor, la hace y termina."""
	if ARG_PRUEBA in argumentos:
		posicion = argumentos.index(ARG_PRUEBA)
		carpeta = argumentos[posicion + 1] if len(argumentos) > posicion + 1 else None
		os._exit(prueba_en_este_proceso(carpeta))
	return False


def _ejecutar_prueba(orden: list[str], tiempo: float = 120.0) -> int:
	"""Lanza la prueba en otro proceso y devuelve su código (o -1 si no termina)."""
	try:
		proceso = subprocess.run(orden, capture_output=True, timeout=tiempo, cwd=str(rutas.raiz()),
			creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
		return proceso.returncode
	except (OSError, subprocess.SubprocessError):
		return -1


def disponible(idioma: str = "es", ejecutar: Callable[[list[str]], int] | None = None, usar_recuerdo: bool = True) -> bool:
	"""¿Se puede generar voz en este equipo y en este idioma? Tarda la primera vez (prueba en otro proceso)."""
	base = carpeta_motor()
	faltan = [n for n in ("config.json", "tokenizer.json", "model.q8.gguf") if not (base / n).is_file()]
	if faltan:
		_estado.update(ok=False, motivo="Faltan archivos del motor de voz: " + ", ".join(faltan))
		return False
	if not reparto(idioma) or not any(carpeta_voces_motor(idioma).glob("*.safetensors")):
		_estado.update(ok=False, motivo=f"No hay voces para el idioma «{idioma}»")
		return False
	sin = [nombre for nombre, tiene in capacidades().items() if tiene is False]
	if sin:
		_estado.update(ok=False, motivo="El procesador no tiene " + ", ".join(sin))
		return False
	recuerdo = _leer_recuerdo() if usar_recuerdo else None
	if recuerdo is not None:
		_estado.update(ok=bool(recuerdo.get("ok")), motivo=str(recuerdo.get("motivo", "")))
		return bool(_estado["ok"])
	codigo = (ejecutar or _ejecutar_prueba)(orden_prueba())
	motivos = {0: "", 10: "El motor de voz no se puede cargar", 11: "El motor de voz no genera sonido", -1: "La prueba del motor de voz no ha terminado"}
	motivo = motivos.get(codigo, f"El motor de voz se ha cerrado de golpe (código {codigo})")
	_estado.update(ok=codigo == 0, motivo=motivo)
	_guardar_recuerdo(codigo == 0, motivo)
	return codigo == 0


def situacion(idioma: str = "es", activada: bool = True) -> str:
	"""Estado del narrador neuronal sin lanzar ninguna prueba: barato y cierto.

	Devuelve ``apagado`` (opción desactivada), ``sin_modelo`` (falta el modelo, que se instala
	como componente), ``sin_voces`` (no hay voces de ese idioma), ``sin_procesador`` (faltan
	instrucciones del procesador), ``fallo`` (se probó y no funciona) o ``activo``.
	"""
	if not activada:
		return "apagado"
	base = carpeta_motor()
	if any(not (base / n).is_file() for n in ("config.json", "tokenizer.json", "model.q8.gguf")):
		return "sin_modelo"
	if not reparto(idioma) or not any(carpeta_voces_motor(idioma).glob("*.safetensors")):
		return "sin_voces"
	if any(tiene is False for tiene in capacidades().values()):
		return "sin_procesador"
	recuerdo = _leer_recuerdo()
	if recuerdo is not None and not recuerdo.get("ok"):
		return "fallo"
	return "activo"


def motivo() -> str:
	"""Por qué no está disponible el motor (vacío si lo está o aún no se ha mirado)."""
	return str(_estado["motivo"])


# --- Motor ------------------------------------------------------------------------------

class Motor:
	"""Envoltorio fino de ``ptts``: carga perezosa, voces por papel y reintento por ritmo raro."""

	def __init__(self, idioma: str) -> None:
		self.idioma = idioma
		self._tts: Any = None
		self._voces: set[str] = set()
		self.hilos = 2

	def sintetizar(self, voz: str, texto: str) -> tuple[np.ndarray, int]:
		"""Una frase con una voz. Devuelve (audio mono float32, frecuencia)."""
		import ptts

		if self._tts is None:
			self._tts = ptts.TTS(str(carpeta_motor()), lang=self.idioma, quant="q8")
			try:
				ptts.set_num_threads(self.hilos)
			except Exception:
				log.debug("No se puede fijar el número de hilos del motor", exc_info=True)
		if voz not in self._voces:
			self._tts.add_voice(voz, str(carpeta_voces_motor(self.idioma) / f"{voz}.safetensors"))
			self._voces.add(voz)
		mejor: np.ndarray | None = None
		frecuencia = int(self._tts.sample_rate)
		for semilla in SEMILLAS:
			pcm = limpiar(self._tts.synth(texto, voice=voz, seed=semilla), frecuencia)
			# Un ritmo raro (letras por segundo) delata que se ha comido algo o ha metido ruido.
			ritmo = len(texto) / max(0.1, len(pcm) / frecuencia)
			if mejor is None:
				mejor = pcm
			if 7 <= ritmo <= 26:
				return pcm, frecuencia
		return mejor if mejor is not None else np.zeros(1, dtype=np.float32), frecuencia


def hilo_con_pila(objetivo: Callable[..., None], nombre: str) -> threading.Thread:
	"""Hilo con pila holgada: el motor y el codificador Vorbis desbordan la de serie en el juego compilado."""
	with _cerrojo_pila:
		antes = threading.stack_size()
		try:
			threading.stack_size(PILA_HILO)
		except (ValueError, RuntimeError):
			log.debug("No se puede agrandar la pila del hilo", exc_info=True)
		try:
			hilo = threading.Thread(target=objetivo, name=nombre, daemon=True)
			hilo.start()
		finally:
			try:
				threading.stack_size(antes)
			except (ValueError, RuntimeError):
				pass
	return hilo


# --- Narrador ---------------------------------------------------------------------------

class Narrador:
	"""Dice frases de historia con voz grabada, generada o, si no, por el lector."""

	def __init__(self, voz: Any, mezclador: Any, idioma: str | None = None, motor: Any = None, en_hilo: bool = True, exigir_salida: bool = True) -> None:
		self.voz = voz
		self.mezclador = mezclador
		self.idioma = idioma or i18n.codigo()
		self.activa = True
		self.generar_personalizadas = True
		# Cómo se pronuncia cada nombre propio (por ejemplo, el del jugador): «Xoán» -> «Shoán».
		self.pronunciacion: dict[str, str] = {}
		# Con ``motor`` se inyecta uno simulado (pruebas) y no se pregunta por la disponibilidad.
		self._motor = motor
		self._motor_inyectado = motor is not None
		self._en_hilo = en_hilo
		self._exigir_salida = exigir_salida
		self._cola: queue.PriorityQueue[tuple[int, int, str, str, Path, Callable[[Path], None] | None]] = queue.PriorityQueue()
		self._orden = 0
		self._hilo: threading.Thread | None = None
		self._parar = threading.Event()
		self._pendientes: set[str] = set()
		self._cerrojo = threading.Lock()
		self._canal: Any = None

	def fijar_idioma(self, idioma: str) -> None:
		"""Cambia el idioma en el que se narra (grabaciones, reparto y motor)."""
		if idioma and idioma != self.idioma:
			self.idioma = idioma
			if not self._motor_inyectado:
				# El motor se carga por idioma: se suelta y se volverá a crear cuando haga falta.
				self._motor = None

	# --- Consultas -------------------------------------------------------------------

	def voz_de(self, papel: str) -> str:
		"""Archivo de voz de un papel; un papel desconocido habla con la del narrador.

		Los mods pueden definir papeles nuevos apuntándolos a un papel o a una voz que ya exista.
		"""
		papeles = reparto(self.idioma)
		if papel not in papeles:
			from . import mods_audio
			destino = mods_audio.reparto(self.idioma).get(papel, "")
			if destino in papeles:
				return papeles[destino]
			if destino and (carpeta_voces_motor(self.idioma) / f"{destino}.safetensors").is_file():
				return destino
		return papeles.get(papel) or papeles.get("narrador") or "narrador"

	def ruta_grabada(self, clave: str) -> Path:
		"""Dónde está (o estaría) la frase pregenerada de una clave: en el juego o en la carpeta de un mod."""
		propia = carpeta_grabadas(self.idioma) / f"{clave}.ogg"
		if not propia.is_file():
			from . import mods_audio
			de_mod = mods_audio.ruta_voz(clave, self.idioma)
			if de_mod is not None:
				return de_mod
		return propia

	def ruta_cache(self, papel: str, texto: str) -> Path:
		"""Dónde se guarda una frase personalizada."""
		return carpeta_cache() / f"{huella(self.idioma, self.voz_de(papel), para_decir(texto, self.pronunciacion))}.ogg"

	def motor_listo(self) -> bool:
		"""¿Hay motor para generar? No lanza la prueba lenta: usa lo que ya se sabe."""
		if self._motor_inyectado:
			return True
		return _estado["ok"] is True

	def _se_oye(self) -> bool:
		return not self._exigir_salida or bool(getattr(self.mezclador, "hay_salida", lambda: False)())

	# --- Decir -----------------------------------------------------------------------

	def decir(self, clave: str, texto: str, papel: str = "narrador", huecos: dict[str, Any] | None = None, interrumpir: bool = True) -> str:
		"""Dice una frase. ``texto`` va en español (plantilla); se traduce y se rellenan sus huecos.

		Devuelve por dónde ha salido: ``"grabada"``, ``"cache"`` o ``"lector"``.
		"""
		final = i18n.tr(texto, **(huecos or {}))
		if not final:
			return "lector"
		if self.activa and self._se_oye():
			archivo = self.ruta_cache(papel, final) if huecos else self.ruta_grabada(clave)
			if archivo.is_file() and self._tocar(archivo, interrumpir):
				self.voz.mostrar(final)
				return "cache" if huecos else "grabada"
			if not huecos and clave and self.generar_personalizadas:
				# Frase sin grabación (por ejemplo, de un mod que no trae voces): si ya se generó antes,
				# suena; si no, se encarga al motor y esta vez la dice el lector.
				generada = self.ruta_cache(papel, final)
				if generada.is_file() and self._tocar(generada, interrumpir):
					self.voz.mostrar(final)
					return "cache"
				self.pedir(papel, final, prioridad=3)
			if huecos and self.generar_personalizadas:
				self.pedir(papel, final, prioridad=0)
		self.voz.decir(final, interrumpir)
		return "lector"

	def _tocar(self, archivo: Path, interrumpir: bool) -> bool:
		"""Reproduce un archivo por el bus de narración."""
		try:
			datos = sintesis.leer_audio(archivo)
		except Exception:
			log.warning("Voz ilegible: %s", archivo.name, exc_info=True)
			return False
		if interrumpir:
			self.callar()
			self.voz.callar()
		self._canal = self.mezclador.sonar(datos, bus="narracion", etiqueta="narracion")
		return self._canal is not None

	def callar(self) -> None:
		"""Corta la narración en curso."""
		if self._canal is not None:
			self._canal.parar(0.08)
			self._canal = None

	def narrando(self) -> bool:
		"""¿Está sonando una frase grabada?"""
		return self._canal is not None and bool(getattr(self._canal, "vivo", False))

	# --- Generación en segundo plano ---------------------------------------------------

	def pedir(self, papel: str, texto_final: str, prioridad: int = 5, al_terminar: Callable[[Path], None] | None = None) -> bool:
		"""Encarga generar una frase ya traducida y con sus huecos puestos. Devuelve si se ha encolado."""
		if not self.activa or not self.motor_listo():
			return False
		voz = self.voz_de(papel)
		limpio = para_decir(texto_final, self.pronunciacion)
		destino = carpeta_cache() / f"{huella(self.idioma, voz, limpio)}.ogg"
		if destino.is_file():
			if al_terminar:
				al_terminar(destino)
			return False
		with self._cerrojo:
			if destino.name in self._pendientes:
				return False
			self._pendientes.add(destino.name)
			self._orden += 1
			self._cola.put((prioridad, self._orden, voz, limpio, destino, al_terminar))
		if self._en_hilo:
			if self._hilo is None or not self._hilo.is_alive():
				self._parar.clear()
				self._hilo = hilo_con_pila(self._correr, "narrador")
		else:
			self._correr(una_vez=True)
		return True

	def precalentar(self, frases: list[tuple[str, str, dict[str, Any]]]) -> int:
		"""Encarga de antemano frases personalizadas (papel, texto en español, huecos), con poca prioridad."""
		encoladas = 0
		for papel, texto, huecos in frases:
			if self.pedir(papel, i18n.tr(texto, **huecos), prioridad=9):
				encoladas += 1
		return encoladas

	def _correr(self, una_vez: bool = False) -> None:
		"""Hilo generador: saca frases de la cola hasta que se vacía o se manda parar."""
		while not self._parar.is_set():
			try:
				_prioridad, _orden, voz, texto, destino, al_terminar = self._cola.get(timeout=0.0 if una_vez else 20.0)
			except queue.Empty:
				return
			try:
				if self._motor is None:
					self._motor = Motor(self.idioma)
				pcm, frecuencia = self._motor.sintetizar(voz, texto)
				if not self._parar.is_set() and len(pcm) > 100:
					sintesis.escribir_ogg(destino, np.asarray(pcm, dtype=np.float32), frecuencia)
					if al_terminar:
						al_terminar(destino)
			except Exception:
				log.exception("No se ha podido generar una frase de voz")
				if not self._motor_inyectado:
					# Un fallo del motor real no se reintenta en esta sesión: el lector sigue hablando.
					_estado.update(ok=False, motivo="El motor de voz ha fallado al generar")
			finally:
				with self._cerrojo:
					self._pendientes.discard(destino.name)
			if una_vez and self._cola.empty():
				return

	def quedan(self) -> int:
		"""Frases que faltan por generar."""
		return len(self._pendientes)

	def detener(self) -> None:
		"""Cancela lo pendiente y para el hilo generador."""
		self._parar.set()
		while True:
			try:
				self._cola.get_nowait()
			except queue.Empty:
				break
		with self._cerrojo:
			self._pendientes.clear()

	def probar_voz(self, papel: str, texto: str, al_terminar: Callable[[bool], None] | None = None) -> bool:
		"""Genera una frase y la reproduce, para oír una voz o cómo pronuncia un nombre desde las opciones."""
		def listo(archivo: Path) -> None:
			sonado = self._tocar(archivo, True)
			if al_terminar:
				al_terminar(sonado)

		existente = self.ruta_cache(papel, texto)
		if existente.is_file():
			listo(existente)
			return True
		encolada = self.pedir(papel, texto, prioridad=-1, al_terminar=listo)
		if not encolada:
			self.voz.decir(texto, True)
			if al_terminar:
				al_terminar(False)
		return encolada

	def limpiar_cache(self) -> int:
		"""Borra las frases personalizadas generadas. Devuelve cuántas."""
		borradas = 0
		if carpeta_cache().is_dir():
			for archivo in carpeta_cache().glob("*.ogg"):
				try:
					archivo.unlink()
					borradas += 1
				except OSError:
					log.debug("No se puede borrar %s", archivo.name, exc_info=True)
		return borradas


if __name__ == "__main__":
	atender_prueba(sys.argv)
