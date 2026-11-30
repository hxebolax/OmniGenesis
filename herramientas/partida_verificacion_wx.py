"""Partida larga de verificación por la interfaz nativa (wxPython), con la expansión Horizontes.

Juega manejando la ventana real del juego (``VentanaJuego``): sus menús, listas, tablas, botones
de acción, formularios y diálogos, igual que ``pruebas/test_interfaz_nativa.py``. Los diálogos
modales no se muestran: los maneja un conductor por código (rellena formularios, pasa las
narraciones frase a frase, contesta preguntas, ejecuta tareas y da pasos del avance automático).

Quién decide qué hacer: el piloto del núcleo (``nucleo/piloto.py``), que es un gobernante
razonable. Cada orden que el piloto quiere dar **se busca en las pantallas** y se da por ellas:
se abre la sección, se elige la fila, se pulsa la acción y se rellena su formulario. Solo si la
interfaz no ofrece esa orden con esos datos se da directamente al motor, y se cuenta aparte.

Además, cada cierto número de turnos:

- se recorren todas las secciones leyendo sus textos (títulos, filas, detalles, ayudas);
- se hace un «barrido caótico»: se guarda, se pulsa cada acción de cada pantalla con datos al
  azar, se juegan unos turnos con el resultado y se vuelve a cargar lo guardado;
- se guarda, se sale al menú principal y se carga; se cambia de idioma y se vuelve.

Qué se mide: secciones abiertas, acciones pulsadas, órdenes del motor dadas por la interfaz,
elementos de cada mod usados de verdad en la partida y audio de los mods que ha sonado.

Qué se vigila: excepciones (todo lo que llega al registro como error), textos vacíos, huecos
``{x}`` sin rellenar, claves internas a la vista, texto en español con el juego en inglés y los
problemas de teclado que encuentra ``revisar_teclado`` en cada ventana y diálogo.

Lo que NO demuestra: lo que dice un lector de pantalla real ni cómo suena nada.

Uso: ``python herramientas/partida_verificacion_wx.py [etapas...] [--turnos N] [--semilla N] [--salida archivo.json]``

Etapas: ``gestion``, ``principal``, ``escenarios``, ``avanzados``, ``sin_mod``, ``editor`` (todas si no se dice ninguna).
``continuar`` (con ``--partidas carpeta``) sigue la partida principal de otra ejecución hasta ``--turnos``.
"""

from __future__ import annotations

import argparse
import inspect
import json
import logging
import os
import random
import re
import shutil
import sys
import tempfile
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
	sys.path.insert(0, str(RAIZ))

# Todo lo del jugador (opciones, partidas, mods instalados) va a una carpeta temporal: aquí se
# activan, desactivan, desinstalan y editan mods, y nada de eso debe tocar los del proyecto.
CARPETA = Path(tempfile.mkdtemp(prefix="omnigenesis_verif_wx_"))
os.environ["OMNIGENESIS_DATA"] = str(CARPETA)
os.environ.pop("OMNIGENESIS_IDIOMA", None)
(CARPETA / "mods").mkdir(parents=True, exist_ok=True)
for _mod in sorted((RAIZ / "data" / "mods").iterdir()):
	if _mod.is_dir() and (_mod.name.startswith("ejemplo_") or _mod.name == "horizontes"):
		shutil.copytree(_mod, CARPETA / "mods" / _mod.name)

import wx  # noqa: E402

from omnigenesis.nucleo import datos, i18n, persistencia, piloto  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402
from omnigenesis.nucleo.i18n import tr  # noqa: E402
from omnigenesis.nucleo.simulacion import Resultado  # noqa: E402
from omnigenesis.presentacion import aplicacion, nombres_claves  # noqa: E402
from omnigenesis.presentacion import modelo as M  # noqa: E402
from omnigenesis.presentacion.sesion import Sesion  # noqa: E402
from omnigenesis.wx import ventana as V  # noqa: E402
from omnigenesis.wx.accesibilidad import voz as voz_plantillas  # noqa: E402
from omnigenesis.wx.accesibilidad.revision_teclado import revisar_teclado  # noqa: E402
from omnigenesis.wx.dialogos_juego import DialogoAutomatico, DialogoNarracion, DialogoPregunta, DialogoTarea  # noqa: E402
from omnigenesis.wx.formulario import DialogoFormulario  # noqa: E402
from omnigenesis.wx.vista import PanelDocumento, PanelEleccion, PanelVista  # noqa: E402

MODS = ("horizontes", "ejemplo_leyes", "ejemplo_escenario")
HUECO = re.compile(r"\{[a-zA-Z_][a-zA-Z_0-9]*\}")
CLAVE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
IDENT = re.compile(r"\b(?:cue|reg|sis|gal):\d[\d:]*|\b(?:horizontes|ejemplo_leyes|ejemplo_escenario)\.[a-z0-9_]+")
ACENTOS = re.compile(r"[áéíóúñ¿¡]", re.I)
PALABRAS_ES = re.compile(r"\b(el|los|las|que|para|una|con|por|turno|turnos|ningún|ninguna|tus|sus|hay|desde|este|esta|pueblo|años)\b", re.I)
# Tokens con guion bajo que son legítimos en pantalla (nombres de archivo y de ranura).
CLAVES_TOLERADAS = re.compile(r"^(autoguardado_\d+|sesion_\w+|readme_en|version_\w+|ejemplo_leyes_1|omnigenesis_verif_wx_\w+|cronica_\w+)$")
PREFERIDOS = ["replicacion", "membrana", "quimiosintesis", "fotosintesis", "heterotrofia", "nucleo", "multicelularidad", "tejidos", "sistema_nervioso",
	"cerebro", "cognicion", "socialidad", "manipulacion", "comunicacion"]
# Acciones que no se pulsan nunca: abren otro programa o el explorador de archivos.
ACCIONES_VETADAS = {("mods", "editor"), ("mods", "carpeta")}


class Informe:
	"""Todo lo que se mide y lo que se encuentra."""

	def __init__(self) -> None:
		self.problemas: dict[tuple[str, str], dict[str, Any]] = {}
		self.secciones: set[str] = set()
		self.paneles: Counter[str] = Counter()
		self.dialogos: Counter[str] = Counter()
		self.acciones_vistas: set[str] = set()
		self.acciones_pulsadas: Counter[str] = Counter()
		self.ordenes_ui: Counter[str] = Counter()
		self.ordenes_ui_ok: Counter[str] = Counter()
		self.ordenes_directas: Counter[str] = Counter()
		self.ordenes_directas_ok: Counter[str] = Counter()
		self.motivos_directa: Counter[str] = Counter()
		self.sonidos: Counter[str] = Counter()
		self.musica: Counter[str] = Counter()
		self.narradas: Counter[str] = Counter()
		self.usados: dict[str, set[str]] = defaultdict(set)
		self.partidas: list[dict[str, Any]] = []
		self.notas: list[str] = []
		self.textos_revisados = 0
		self.teclado_revisado = 0
		self.contexto = ""

	def problema(self, clase: str, donde: str, texto: str) -> None:
		"""Apunta un problema una sola vez (con la cuenta de las veces que se ha visto)."""
		clave = (clase, re.sub(r"\d+", "#", texto)[:160])
		ficha = self.problemas.get(clave)
		if ficha is None:
			self.problemas[clave] = {"clase": clase, "donde": donde, "texto": texto[:600], "veces": 1, "contexto": self.contexto}
			print(f"  !! {clase} [{donde}] {texto[:300]}", flush=True)
		else:
			ficha["veces"] += 1

	def a_json(self) -> dict[str, Any]:
		return {
			"problemas": sorted(self.problemas.values(), key=lambda f: (f["clase"], f["donde"])),
			"secciones": sorted(self.secciones), "paneles": dict(self.paneles), "dialogos": dict(self.dialogos),
			"acciones_vistas": sorted(self.acciones_vistas), "acciones_pulsadas": dict(self.acciones_pulsadas),
			"ordenes_ui": dict(self.ordenes_ui), "ordenes_ui_ok": dict(self.ordenes_ui_ok),
			"ordenes_directas": dict(self.ordenes_directas), "ordenes_directas_ok": dict(self.ordenes_directas_ok),
			"motivos_directa": dict(self.motivos_directa.most_common(80)),
			"sonidos": dict(self.sonidos), "musica": dict(self.musica), "narradas": dict(self.narradas),
			"usados": {k: sorted(v) for k, v in self.usados.items()}, "partidas": self.partidas, "notas": self.notas,
			"textos_revisados": self.textos_revisados, "teclado_revisado": self.teclado_revisado,
		}


class CapturaRegistro(logging.Handler):
	"""Convierte en problema todo lo que el juego registra como error."""

	def __init__(self, informe: Informe) -> None:
		super().__init__(logging.ERROR)
		self.informe = informe

	def emit(self, registro: logging.LogRecord) -> None:
		try:
			texto = registro.getMessage()
			if registro.exc_info and registro.exc_info[1] is not None:
				marcos = traceback.extract_tb(registro.exc_info[2])
				ultimo = marcos[-1] if marcos else None
				sitio = f"{Path(ultimo.filename).name}:{ultimo.lineno} {ultimo.name}" if ultimo else ""
				texto += f" -> {type(registro.exc_info[1]).__name__}: {registro.exc_info[1]} ({sitio})"
			self.informe.problema("excepción", registro.name, texto)
		except Exception:
			pass


def coincide(emitida: dict[str, Any], pedida: dict[str, Any]) -> bool:
	"""¿La orden que sale de la interfaz es la que quería el piloto?"""
	if emitida.get("tipo") != pedida.get("tipo"):
		return False
	for clave, valor in pedida.items():
		if clave in ("tipo", "faccion"):
			continue
		if clave not in emitida:
			# La carga variada y la región exacta son afinados del piloto que el formulario no pide:
			# la orden que sale de la interfaz es la misma expedición con lo que el formulario permite.
			if valor in (None, "", 0, False, [], {}) or clave in ("carga", "region"):
				continue
			return False
		if clave == "carga":
			continue
		otro = emitida[clave]
		if isinstance(valor, (int, float)) and not isinstance(valor, bool) and isinstance(otro, (int, float)) and not isinstance(otro, bool):
			if abs(float(valor) - float(otro)) > 1e-6 * max(1.0, abs(float(valor))):
				return False
		elif isinstance(valor, (list, tuple)) and isinstance(otro, (list, tuple)):
			if list(valor) != list(otro):
				return False
		elif valor != otro and not (valor in (None, "") and otro in (None, "")):
			return False
	return True


class Jugador:
	"""Maneja la ventana nativa como lo haría una persona muy paciente."""

	def __init__(self, informe: Informe, semilla_azar: int = 1) -> None:
		self.informe = informe
		self.rng = random.Random(semilla_azar)
		self.app = wx.GetApp() or wx.App(False)
		wx.HelpProvider.Set(wx.SimpleHelpProvider())
		voz_plantillas.silenciar(True)
		self.sesion: Sesion = None  # type: ignore[assignment]
		self.ventana: V.VentanaJuego = None  # type: ignore[assignment]
		self.objetivo: dict[str, Any] | None = None
		self.resultado_objetivo: Resultado | None = None
		self.fallo_formulario = ""
		self.modo = "normal"  # normal | bloqueado | azar
		self.conductor_propio: Any = None
		self.responder_si = True
		self.pasos_automatico = 3
		self.indice: dict[str, list[tuple[Any, ...]]] = {}
		self._firma_indice: tuple[Any, ...] = ()
		self._fuentes: dict[Any, set[str]] = {}
		self._vistos: Counter[str] = Counter()
		self._catalogo_en: set[str] = set()
		self.pacifica = True
		self._sin_limpiar = 0
		self.al_terminar_partida: Any = None
		# Con ``muestreo`` N > 1, pasadas las primeras veces de cada tipo de orden, solo se dan por la
		# interfaz las órdenes de uno de cada N turnos; las demás van directas al motor (y se cuentan aparte).
		self.muestreo = 1
		self.siempre_por_ui = 40
		self._legible_original = nombres_claves.legible
		self._instalar_vigilancia_de_claves()
		self.arrancar(primera=True)

	# --- Arranque y reinicio -------------------------------------------------------------

	def arrancar(self, primera: bool = False) -> None:
		"""Abre la sesión y la ventana, como al iniciar el juego."""
		self.sesion = Sesion(pruebas=True, carpeta_config=CARPETA / "config")
		s = self.sesion
		if primera:
			s.cfg.poner("general.idioma", "es")
			s.cfg.poner("general.autoguardado_cada", 25)
			s.cargar_idioma()
		self._envolver_sesion()
		self.ventana = V.VentanaJuego(s, pruebas=True)
		self.ventana.conductor = self.conducir
		decir_original = self.ventana.decir

		def decir(texto: str, interrumpir: bool = True) -> None:
			self.revisar_texto(texto, "mensaje dicho", "mensaje")
			decir_original(texto, interrumpir)

		self.ventana.decir = decir  # type: ignore[method-assign]
		self.examinar_cima()
		self.revisar_menus()

	def reiniciar(self) -> None:
		"""Cierra el juego (se guarda solo) y lo vuelve a abrir."""
		ranura = self.sesion.ranura if self.sesion.partida is not None else ""
		self.ventana.Close()
		self.ventana.Destroy()
		self.sesion.cerrar()
		self.arrancar()
		self.indice, self._firma_indice = {}, ()
		if ranura:
			self.informe.notas.append(f"Reinicio con partida en la ranura «{ranura}».")

	def _envolver_sesion(self) -> None:
		"""Cuenta las órdenes que salen de la interfaz y lo que suena."""
		s = self.sesion
		ordenar_real = s.ordenar

		def ordenar(orden: dict[str, Any]) -> tuple[bool, str, Resultado]:
			tipo = str(orden.get("tipo", ""))
			if self.modo == "bloqueado":
				return False, "", Resultado(False)
			if self.objetivo is not None:
				if not coincide(orden, self.objetivo):
					self.fallo_formulario = f"la interfaz da {json.dumps({k: v for k, v in orden.items() if k != 'tipo'}, ensure_ascii=False, default=str)[:200]}"
					return False, "", Resultado(False)
				ok, texto, resultado = ordenar_real(orden)
				self.resultado_objetivo = resultado
			else:
				ok, texto, resultado = ordenar_real(orden)
			self.informe.ordenes_ui[tipo] += 1
			if ok:
				self.informe.ordenes_ui_ok[tipo] += 1
			return ok, texto, resultado

		s.ordenar = ordenar  # type: ignore[method-assign]
		audio = s.audio
		sonar_real, narrar_real, musica_real, ambiente_real = audio.sonar, audio.narrar, audio.musica.poner, audio.poner_ambiente

		def sonar(nombre: str, *a: Any, **k: Any) -> Any:
			self.informe.sonidos[nombre] += 1
			return sonar_real(nombre, *a, **k)

		def narrar(clave: str, texto: str, *a: Any, **k: Any) -> str:
			if clave:
				self.informe.narradas[clave] += 1
			return narrar_real(clave, texto, *a, **k)

		def poner_musica(momento: str, *a: Any, **k: Any) -> Any:
			self.informe.musica[momento] += 1
			return musica_real(momento, *a, **k)

		def poner_ambiente(nombre: str, *a: Any, **k: Any) -> Any:
			self.informe.sonidos[nombre] += 1
			return ambiente_real(nombre, *a, **k)

		audio.sonar, audio.narrar, audio.musica.poner, audio.poner_ambiente = sonar, narrar, poner_musica, poner_ambiente  # type: ignore[method-assign]

	def _instalar_vigilancia_de_claves(self) -> None:
		"""Apunta las claves internas que el juego enseña sin un nombre legible propio."""
		for carpeta in [RAIZ / "data" / "idiomas" / "en" / "textos", *[CARPETA / "mods" / m / "idiomas" / "en" for m in MODS]]:
			for archivo in sorted(carpeta.rglob("*.json")) if carpeta.is_dir() else []:
				try:
					dato = json.loads(archivo.read_text(encoding="utf-8-sig"))
					self._catalogo_en.update((dato.get("textos") or dato).keys())
				except Exception:
					continue
		original = self._legible_original

		def legible(clave: str) -> str:
			texto = original(clave)
			clave = str(clave)
			if len(clave) > 2 and clave not in nombres_claves.NOMBRES and ":" not in clave and not clave.startswith("soc_"):
				suelta = clave.replace("_", " ")
				if suelta.capitalize() not in self._catalogo_en and suelta not in self._catalogo_en:
					self.informe.problema("clave sin nombre legible", "nombres_claves", clave)
			return texto

		nombres_claves.legible = legible  # type: ignore[assignment]

	# --- Revisión de textos y teclado ---------------------------------------------------------

	def revisar_texto(self, texto: str, donde: str, clase: str) -> None:
		"""Busca en un texto que ve el jugador huecos, claves internas y español en inglés."""
		self.informe.textos_revisados += 1
		if not texto:
			return
		for hueco in HUECO.findall(texto):
			self.informe.problema("hueco sin rellenar", donde, f"{hueco} en «{texto[:200]}»")
		if clase != "campo_editable" and "Créditos" not in donde and "Credits" not in donde:
			for clave in CLAVE.findall(texto):
				if not CLAVES_TOLERADAS.match(clave):
					self.informe.problema("clave interna a la vista", donde, f"{clave} en «{texto[:200]}»")
			for clave in IDENT.findall(texto) if not donde.startswith(("documento:Coordenadas", "documento:Coordinates")) else []:
				self.informe.problema("identificador interno a la vista", donde, f"{clave} en «{texto[:200]}»")
		if i18n.codigo() == "en" and clase != "campo_editable":
			texto = texto.replace("OmniGénesis", "").replace("Español", "").replace("Héctor J. Benítez Corredera", "")
			if ACENTOS.search(texto) or len(set(p.lower() for p in PALABRAS_ES.findall(texto))) >= 2:
				self.informe.problema("español con el juego en inglés", donde, texto[:240])

	def _textos_de(self, raiz: wx.Window) -> list[tuple[str, str]]:
		"""Todos los textos de una ventana o panel: etiquetas, botones, opciones, cuadros y tablas."""
		salida: list[tuple[str, str]] = []
		pendientes = [raiz]
		while pendientes:
			control = pendientes.pop()
			pendientes.extend(control.GetChildren())
			try:
				ayuda = control.GetHelpText()
				if ayuda:
					salida.append(("ayuda", ayuda))
				if isinstance(control, wx.StaticText):
					salida.append(("etiqueta", control.GetLabel()))
				elif isinstance(control, (wx.Button, wx.CheckBox)):
					salida.append(("boton", control.GetLabel()))
				elif isinstance(control, (wx.ListBox, wx.Choice)):
					salida.extend(("opcion", texto) for texto in control.GetStrings()[:400])
				elif isinstance(control, wx.TextCtrl):
					salida.append(("texto" if not control.IsEditable() else "campo_editable", control.GetValue()))
				elif isinstance(control, wx.ListCtrl):
					columnas = control.GetColumnCount()
					salida.extend(("etiqueta", control.GetColumn(c).GetText()) for c in range(columnas))
					for fila in range(min(control.GetItemCount(), 80)):
						salida.extend(("celda" if c else "opcion", control.GetItemText(fila, c)) for c in range(columnas))
			except Exception:
				continue
		return salida

	def _revisar_ventana(self, raiz: wx.Window, donde: str) -> None:
		for clase, texto in self._textos_de(raiz):
			if not texto.strip() and clase in ("etiqueta", "boton", "opcion"):
				self.informe.problema("texto vacío", donde, f"{clase} sin texto")
			self.revisar_texto(texto, donde, clase)

	def _teclado(self, raiz: wx.Window, donde: str, **extra: Any) -> None:
		self.informe.teclado_revisado += 1
		try:
			for problema in revisar_teclado(raiz, **extra):
				self.informe.problema("teclado (aviso)" if problema.aviso else "teclado", donde, f"{problema.codigo}: {problema.mensaje}")
		except Exception as error:
			self.informe.problema("excepción", "revisar_teclado", f"{donde}: {type(error).__name__}: {error}")

	@staticmethod
	def clave_de(vista: M.Vista) -> str:
		"""Clave de una vista sin el identificador de lo que enseña («explorador:sis:0:0» -> «explorador»)."""
		return str(vista.clave).split(":")[0]

	def firma_de(self, panel: Any) -> str:
		"""Nombre estable de una pantalla, sin los datos que cambian."""
		if isinstance(panel, PanelVista):
			return f"vista:{self.clave_de(panel.vista)}"
		if isinstance(panel, PanelEleccion):
			return "menu:" + re.sub(r"[\d.,]+", "#", panel.titulo())[:40]
		if isinstance(panel, PanelDocumento):
			return "documento:" + re.sub(r"[\d.,]+", "#", panel.titulo())[:40]
		return type(panel).__name__

	def examinar_cima(self, a_fondo: bool = False) -> None:
		"""Lee la pantalla visible; las primeras veces de cada pantalla (y cada cierto tiempo) entera."""
		panel = self.ventana.cima()
		if panel is None:
			return
		firma = f"{i18n.codigo()}:{self.firma_de(panel)}"
		self.informe.paneles[self.firma_de(panel)] += 1
		self._vistos[firma] += 1
		veces = self._vistos[firma]
		if not a_fondo and veces > 4 and veces % 40:
			return
		donde = self.firma_de(panel)
		if not panel.titulo().strip():
			self.informe.problema("texto vacío", donde, "pantalla sin título")
		self.revisar_texto(panel.titulo(), donde, "titulo")
		self._revisar_ventana(panel, donde)
		if isinstance(panel, PanelVista):
			for accion in panel.vista.acciones:
				self.informe.acciones_vistas.add(f"{self.clave_de(panel.vista)}/{accion.clave}")
				if not accion.ayuda:
					self.informe.problema("texto vacío", donde, f"la acción «{accion.etiqueta}» no tiene ayuda")
			filas = list(range(panel.lista.numero_filas()))
			elegidas = filas if len(filas) <= 12 else self.rng.sample(filas, 12)
			if a_fondo and len(filas) <= 400:
				elegidas = filas
			for fila in elegidas:
				panel.lista.enfocar_fila(fila, anunciar=False)
				panel._mostrar_detalle()
				detalle = panel.texto.GetValue()
				if not detalle.strip():
					self.informe.problema("texto vacío", donde, f"fila «{panel.lista.GetItemText(fila, 0)}» sin detalle")
				self.revisar_texto(detalle, donde + " (detalle)", "texto")
			if filas:
				panel.lista.enfocar_fila(0, anunciar=False)
				panel._mostrar_detalle()
		elif isinstance(panel, PanelEleccion):
			for opcion in panel.opciones:
				self.revisar_texto(opcion.ayuda, donde + " (ayuda)", "ayuda")
				if opcion.accion is not None and not opcion.ayuda and veces <= 1:
					self.informe.problema("opción sin ayuda", donde, str(opcion.vivo() if opcion.vivo else opcion.texto))
		if veces <= 2:
			self._teclado(self.ventana, donde, teclas_propias=self.ventana.teclas_a_mano())

	def revisar_menus(self) -> None:
		"""Textos y ayudas de la barra de menús."""
		barra = self.ventana.GetMenuBar()
		for indice in range(barra.GetMenuCount()):
			self.revisar_texto(barra.GetMenuLabelText(indice), "barra de menús", "etiqueta")
			for elemento in barra.GetMenu(indice).GetMenuItems():
				if elemento.IsSeparator():
					continue
				self.revisar_texto(elemento.GetItemLabelText(), "barra de menús", "etiqueta")
				self.revisar_texto(elemento.GetHelp(), "barra de menús", "ayuda")

	# --- Conductor de diálogos -----------------------------------------------------------------

	def limpiar(self) -> None:
		"""Sin bucle de eventos, wx no llega a borrar los diálogos ya cerrados: se le pide aquí."""
		try:
			bucle = wx.GUIEventLoop()
			activo = wx.EventLoopActivator(bucle)
			while bucle.Pending():
				bucle.Dispatch()
			bucle.ProcessIdle()
			del activo
		except Exception as error:
			self.informe.problema("excepción", "limpieza de ventanas", f"{type(error).__name__}: {error}")

	@staticmethod
	def objetos_de_ventana() -> int:
		"""Objetos de ventana (USER) que tiene abiertos el proceso; Windows admite 10.000."""
		try:
			import ctypes
			from ctypes import wintypes
			nucleo, usuario = ctypes.windll.kernel32, ctypes.windll.user32
			nucleo.GetCurrentProcess.restype = wintypes.HANDLE
			usuario.GetGuiResources.argtypes = [wintypes.HANDLE, wintypes.DWORD]
			usuario.GetGuiResources.restype = wintypes.DWORD
			return int(usuario.GetGuiResources(nucleo.GetCurrentProcess(), 1))
		except Exception:
			return -1

	def conducir(self, dialogo: wx.Dialog) -> int | None:
		"""Maneja cualquier diálogo modal del juego."""
		clase = type(dialogo).__name__
		titulo = re.sub(r"[\d.,]+", "#", dialogo.GetTitle())[:50]
		firma = f"{clase}:{titulo}"
		self.informe.dialogos[firma] += 1
		clave_vista = f"{i18n.codigo()}:{firma}"
		self._vistos[clave_vista] += 1
		if self._vistos[clave_vista] <= 3 or self._vistos[clave_vista] % 50 == 0:
			self._revisar_ventana(dialogo, firma)
		if self._vistos[clave_vista] <= 2:
			self._teclado(dialogo, firma)
		if self.conductor_propio is not None:
			respuesta = self.conductor_propio(dialogo)
			if respuesta is not None:
				return respuesta
		if isinstance(dialogo, DialogoFormulario):
			if self.objetivo is not None:
				if not self._rellenar_con(dialogo, self.objetivo):
					return wx.ID_CANCEL
			elif self.modo == "azar":
				self._rellenar_al_azar(dialogo)
			if dialogo.aceptar():
				return wx.ID_OK
			self.fallo_formulario = f"el formulario no acepta: {dialogo.ultimo_error}"
			return wx.ID_CANCEL
		if isinstance(dialogo, DialogoNarracion):
			# Se oye entera: cada frase pasa por el narrador.
			for _ in range(len(dialogo.lineas) + 2):
				self.revisar_texto(dialogo.texto.GetValue(), "narración", "texto")
				if not dialogo.siguiente():
					break
			return wx.ID_OK
		if isinstance(dialogo, DialogoTarea):
			return dialogo.ejecutar_ahora()
		if isinstance(dialogo, DialogoPregunta):
			return wx.ID_YES if self.responder_si else wx.ID_NO
		if isinstance(dialogo, DialogoAutomatico):
			for _ in range(self.pasos_automatico):
				if not dialogo.dar_paso():
					break
				self.revisar_texto(dialogo.texto.GetValue(), "avance automático", "texto")
			return wx.ID_CANCEL
		return wx.ID_CANCEL

	def _rellenar_con(self, dialogo: DialogoFormulario, orden: dict[str, Any]) -> bool:
		"""Pone en el formulario los datos de la orden que quiere el piloto."""
		for campo in dialogo.campos:
			if campo.clave not in dialogo.controles or campo.clave not in orden:
				continue
			valor = orden[campo.clave]
			try:
				if campo.tipo == "opcion" and valor not in dialogo.valores_opcion.get(campo.clave, []):
					self.fallo_formulario = f"el campo «{campo.clave}» no ofrece el valor {valor!r}"
					return False
				if campo.tipo == "entero":
					valor = int(valor)
					if (campo.minimo is not None and valor < campo.minimo) or (campo.maximo is not None and valor > campo.maximo):
						self.fallo_formulario = f"el campo «{campo.clave}» no admite {valor} (de {campo.minimo} a {campo.maximo})"
						return False
				elif campo.tipo == "decimal":
					valor = repr(float(valor))
				dialogo.poner(campo.clave, valor)
			except Exception as error:
				self.fallo_formulario = f"no se pudo poner «{campo.clave}»: {type(error).__name__}: {error}"
				return False
		return True

	def _rellenar_al_azar(self, dialogo: DialogoFormulario) -> None:
		"""Elige valores válidos al azar en cada campo."""
		for campo in dialogo.campos:
			if campo.clave not in dialogo.controles:
				continue
			try:
				if campo.tipo == "opcion":
					opciones = dialogo.valores_opcion.get(campo.clave, [])
					if opciones:
						dialogo.poner(campo.clave, self.rng.choice(opciones))
				elif campo.tipo == "multiple":
					opciones = dialogo.valores_opcion.get(campo.clave, [])
					dialogo.poner(campo.clave, [o for o in opciones if self.rng.random() < 0.4])
				elif campo.tipo == "entero":
					minimo = int(campo.minimo if campo.minimo is not None else 0)
					maximo = int(campo.maximo if campo.maximo is not None else minimo + 10)
					dialogo.poner(campo.clave, self.rng.randint(minimo, max(minimo, min(maximo, minimo + 12))))
				elif campo.tipo == "decimal":
					minimo = float(campo.minimo if campo.minimo is not None else 0.0)
					maximo = float(campo.maximo if campo.maximo is not None else minimo + 1.0)
					dialogo.poner(campo.clave, repr(round(self.rng.uniform(minimo, maximo), 2)))
				elif campo.tipo == "si_no":
					dialogo.poner(campo.clave, self.rng.random() < 0.5)
				elif campo.obligatorio or self.rng.random() < 0.5:
					dialogo.poner(campo.clave, "Prueba " + str(self.rng.randint(1, 99)))
			except Exception as error:
				self.informe.problema("excepción", f"formulario {dialogo.GetTitle()}", f"campo {campo.clave}: {type(error).__name__}: {error}")

	# --- Operaciones básicas de la ventana ------------------------------------------------------

	def elegir(self, texto: str, exacto: bool = False) -> bool:
		"""Elige en el menú visible la opción con ese texto (ya traducido)."""
		panel = self.ventana.cima()
		if not isinstance(panel, PanelEleccion):
			return False
		panel.refrescar()
		for indice, etiqueta in enumerate(panel.lista.GetStrings()):
			if (etiqueta == texto) if exacto else (texto.lower() in etiqueta.lower()):
				panel.lista.SetSelection(indice)
				panel._mostrar_ayuda()
				panel.elegir()
				return True
		return False

	def menu(self, etiqueta: str) -> bool:
		"""Elige un elemento de la barra de menús por su texto (ya traducido)."""
		barra = self.ventana.GetMenuBar()
		for indice in range(barra.GetMenuCount()):
			for elemento in barra.GetMenu(indice).GetMenuItems():
				if not elemento.IsSeparator() and elemento.GetItemLabelText() == etiqueta:
					if not elemento.IsEnabled():
						return False
					self.ventana.ProcessEvent(wx.CommandEvent(wx.wxEVT_MENU, elemento.GetId()))
					return True
		return False

	def al_centro(self) -> None:
		self.ventana._al_centro()
		self._sin_limpiar += 1
		if self._sin_limpiar >= 12:
			self._sin_limpiar = 0
			self.limpiar()

	def ir_a(self, clave: str) -> Any:
		"""Abre una sección por el menú «Ir» y devuelve su panel."""
		v = self.ventana
		antes = len(v.pila)
		v.seguro(lambda: v.mostrar(v._ir_a(clave)))
		self.informe.secciones.add(clave)
		panel = v.cima()
		if len(v.pila) <= (2 if self.sesion.partida is not None else 1) and antes >= 0 and not self._es_seccion(panel):
			return None
		self.examinar_cima()
		return panel

	def _es_seccion(self, panel: Any) -> bool:
		return len(self.ventana.pila) > 2

	def pulsar(self, panel: PanelVista, accion: M.Accion, identificador: str | None = None) -> None:
		"""Pulsa el botón de una acción sobre una fila."""
		if identificador is not None:
			panel.enfocar_id(identificador)
		self.informe.acciones_pulsadas[f"{self.clave_de(panel.vista)}/{accion.clave}"] += 1
		boton = panel.botones.get(accion.clave)
		if boton is not None:
			boton.ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, boton.GetId()))
		else:
			panel.lanzar(accion)

	# --- Índice de órdenes: en qué pantalla se da cada una ------------------------------------------

	def _tipos_de_fuente(self, funcion: Any) -> set[str]:
		"""Tipos de orden que aparecen escritos en el código de una acción."""
		codigo = getattr(funcion, "__code__", None)
		if codigo in self._fuentes:
			return self._fuentes[codigo]
		tipos: set[str] = set()
		try:
			tipos.update(re.findall(r"[\"']tipo[\"']\s*:\s*[\"'](\w+)[\"']", inspect.getsource(funcion)))
		except Exception:
			pass
		self._fuentes[codigo] = tipos
		return tipos

	@staticmethod
	def _defectos(campos: Any) -> dict[str, Any]:
		valores: dict[str, Any] = {}
		for campo in campos:
			valor = campo.defecto
			if campo.tipo == "opcion":
				opciones = campo.opciones(valores) if callable(campo.opciones) else campo.opciones
				lista = [o[0] for o in opciones]
				if valor not in lista:
					valor = lista[0] if lista else None
			elif campo.tipo == "multiple" and valor is None:
				valor = []
			elif campo.tipo in ("entero", "decimal") and valor is None:
				valor = campo.minimo if campo.minimo is not None else 0
			elif campo.tipo == "si_no":
				valor = bool(valor)
			elif valor is None:
				valor = ""
			valores[campo.clave] = valor
		return valores

	def indexar(self, forzar: bool = False) -> None:
		"""Recorre las pantallas (sin ejecutar nada) y apunta desde cuál se da cada tipo de orden."""
		s = self.sesion
		p = s.partida
		if p is None:
			return
		firma = (p.fase, p.era_mundo, s.jugador.era if s.jugador else "", p.turno // 60)
		if firma == self._firma_indice and not forzar:
			return
		self._firma_indice = firma
		indice: dict[str, set[tuple[Any, ...]]] = defaultdict(set)
		anterior, self.modo = self.modo, "bloqueado"
		try:
			for seccion in aplicacion.secciones(s):
				try:
					self._indexar(seccion.abrir(), (seccion.clave,), indice, 0)
				except Exception as error:
					self.informe.problema("excepción", f"sección {seccion.clave}", f"al abrirla: {type(error).__name__}: {error}")
		finally:
			self.modo = anterior
		self.indice = {tipo: sorted(rutas, key=lambda r: (len(r), str(r))) for tipo, rutas in indice.items()}

	def _indexar(self, cosa: Any, ruta: tuple[Any, ...], indice: dict[str, set[tuple[Any, ...]]], profundidad: int) -> None:
		for elemento in self.ventana._aplanar(cosa):
			if not isinstance(elemento, M.Vista):
				continue
			try:
				ids = [str(i) for i, _celdas in elemento.filas()]
			except Exception:
				ids = []
			for accion in elemento.acciones:
				if (elemento.clave, accion.clave) in ACCIONES_VETADAS:
					continue
				if accion.orden is not None:
					tipos = set(self._tipos_de_fuente(accion.orden))
					for identificador in (ids[:3] if accion.necesita_fila else [None]):
						try:
							campos = accion.campos(identificador) if accion.campos else []
							orden = accion.orden(identificador, self._defectos(campos))
							tipos.add(str(orden.get("tipo", "")))
						except Exception:
							continue
					for tipo in tipos:
						if tipo:
							indice[tipo].add(ruta + (accion.clave,))
				elif accion.abrir is not None and profundidad < 3:
					for identificador in (ids[:2] if accion.necesita_fila else [None]):
						try:
							self._indexar(accion.abrir(identificador), ruta + (accion.clave,), indice, profundidad + 1)
						except Exception:
							continue

	# --- Dar por la interfaz la orden que quiere el piloto --------------------------------------------

	def ordenar(self, orden: dict[str, Any]) -> Resultado:
		"""Da una orden por las pantallas; si la interfaz no la ofrece, directamente (y se cuenta aparte)."""
		s = self.sesion
		tipo = str(orden.get("tipo", ""))
		motivo = "ninguna pantalla da ese tipo de orden"
		turno = s.partida.turno if s.partida is not None else 0
		if self.muestreo <= 1 or turno % self.muestreo == 0 or self.informe.ordenes_ui[tipo] < self.siempre_por_ui:
			if tipo not in self.indice:
				self.indexar()
			for ruta in self.indice.get(tipo, []):
				self.fallo_formulario = ""
				try:
					resultado = self._por_ruta(ruta, orden)
				except Exception as error:
					self.informe.problema("excepción", f"orden {tipo} por {'/'.join(map(str, ruta))}", f"{type(error).__name__}: {error}")
					resultado = None
				finally:
					self.objetivo = None
				if resultado is not None:
					# La ruta que ha funcionado pasa a ser la primera para la próxima vez.
					rutas = self.indice[tipo]
					if rutas[0] != ruta:
						rutas.remove(ruta)
						rutas.insert(0, ruta)
					return resultado
				motivo = self.fallo_formulario or f"ninguna fila de {'/'.join(map(str, ruta))} corresponde"
			self.al_centro()
		else:
			motivo = "muestreo"
		resultado = s.motor.ordenar(orden)
		self.informe.ordenes_directas[tipo] += 1
		if resultado.ok:
			self.informe.ordenes_directas_ok[tipo] += 1
			if motivo != "muestreo":
				self.informe.motivos_directa[f"{tipo}: {motivo}"] += 1
		return resultado

	def _por_ruta(self, ruta: tuple[Any, ...], orden: dict[str, Any]) -> Resultado | None:
		v = self.ventana
		valores = {str(x) for x in orden.values() if isinstance(x, (str, int)) and not isinstance(x, bool)}
		v.mostrar(v._ir_a(ruta[0]))
		self.informe.secciones.add(str(ruta[0]))
		base = len(v.pila)
		if base <= 2:
			return None
		try:
			return self._bajar(ruta[1:], orden, valores)
		finally:
			self.objetivo = None
			self.al_centro()

	def _bajar(self, pasos: tuple[Any, ...], orden: dict[str, Any], valores: set[str]) -> Resultado | None:
		v = self.ventana
		panel = v.cima()
		if not isinstance(panel, PanelVista) or not pasos:
			return None
		self.examinar_cima()
		accion = next((a for a in panel.vista.acciones if a.clave == pasos[0]), None)
		if accion is None:
			return None
		candidatas: list[str | None]
		if accion.necesita_fila:
			candidatas = [i for i in panel._ids if i in valores][:4]
			if not candidatas and len(pasos) == 1:
				candidatas = list(panel._ids[:5])
			if not candidatas:
				return None
		else:
			candidatas = [None]
		for identificador in candidatas:
			if panel not in v.pila:
				return None
			while v.cima() is not panel:
				v.volver()
			if len(pasos) == 1:
				self.objetivo, self.resultado_objetivo = orden, None
				self.pulsar(panel, accion, identificador)
				self.objetivo = None
				if self.resultado_objetivo is not None:
					return self.resultado_objetivo
				if not self.fallo_formulario and v.historial:
					self.fallo_formulario = f"la interfaz dice: {v.historial[-1][:160]}"
			else:
				antes = len(v.pila)
				self.pulsar(panel, accion, identificador)
				if len(v.pila) > antes:
					resultado = self._bajar(pasos[1:], orden, valores)
					if resultado is not None:
						return resultado
		return None

	# --- Partidas -------------------------------------------------------------------------------------

	def al_menu_principal(self) -> None:
		"""Deja la partida (se guarda sola) y vuelve al menú principal."""
		if self.sesion.partida is not None:
			if not self.menu(tr("Volver al menú principal")):
				self.ventana.mostrar(self.ventana._al_menu_principal())
		self.ventana.volver(len(self.ventana.pila))
		self.indice, self._firma_indice = {}, ()

	def crear_partida(self, nombre: str, inicio: str, semilla: int, rivales: int = 3, victorias: str = "todas", mundo: str = "", **extra: Any) -> bool:
		"""Rellena el formulario de partida nueva y entra."""
		self.al_menu_principal()
		hecho = {"ok": False}

		def conducir(dialogo: wx.Dialog) -> int | None:
			if isinstance(dialogo, DialogoFormulario) and "inicio" in dialogo.controles:
				if inicio not in dialogo.valores_opcion["inicio"]:
					self.informe.problema("partida nueva", "formulario", f"no se ofrece el inicio {inicio}")
					return wx.ID_CANCEL
				dialogo.poner("nombre", nombre)
				dialogo.poner("inicio", inicio)
				if mundo:
					dialogo.poner("mundo", mundo)
				dialogo.poner("rivales", rivales)
				dialogo.poner("victorias", list(dialogo.valores_opcion["victorias"]) if victorias == "todas" else [])
				dialogo.poner("semilla", str(semilla))
				for clave, valor in extra.items():
					dialogo.poner(clave, valor)
				hecho["ok"] = dialogo.aceptar()
				if not hecho["ok"]:
					self.informe.problema("partida nueva", "formulario", f"{inicio}: {dialogo.ultimo_error}")
				return wx.ID_OK if hecho["ok"] else wx.ID_CANCEL
			return None

		self.conductor_propio = conducir
		try:
			self.elegir(tr("Partida nueva"), exacto=True)
		finally:
			self.conductor_propio = None
		ok = hecho["ok"] and self.sesion.partida is not None
		if ok:
			self.indexar(forzar=True)
			self.examinar_cima(a_fondo=True)
		return ok

	def guardar(self) -> None:
		"""Guarda por la opción del centro de mando."""
		self.al_centro()
		if not self.elegir(tr("Guardar la partida"), exacto=True):
			self.informe.problema("guardar", "centro de mando", "no está la opción de guardar")

	def cargar(self, ranura: str) -> bool:
		"""Carga una partida desde la lista de partidas guardadas del menú principal."""
		self.al_menu_principal()
		self.elegir(tr("Cargar partida"), exacto=True)
		panel = self.ventana.cima()
		if not isinstance(panel, PanelVista) or panel.vista.clave != "partidas":
			self.informe.problema("cargar", "menú principal", "no se abre la lista de partidas")
			return False
		self.examinar_cima(a_fondo=True)
		if not panel.enfocar_id(ranura):
			self.informe.problema("cargar", "partidas", f"no aparece la ranura {ranura}; hay {panel._ids}")
			self.ventana.volver()
			return False
		self.pulsar(panel, next(a for a in panel.vista.acciones if a.clave == "cargar"))
		self.indice, self._firma_indice = {}, ()
		return self.sesion.partida is not None

	def huella(self) -> dict[str, Any]:
		"""Cifras de la partida para comprobar que guardar y cargar no cambian nada."""
		p = self.sesion.partida
		jugador = p.faccion_jugador()
		return {"turno": p.turno, "anio": p.anio, "era": p.era_mundo, "asentamientos": len(p.asentamientos), "historia": len(p.historia),
			"tesoro": round(jugador.tesoro, 3) if jugador else 0, "poblacion": round(sum(a.cohortes.total() for a in p.asentamientos.values()), 2),
			"tecs": sum(len(f.tecnologias) for f in p.facciones.values()), "naves": len(p.naves), "azar": hash(str(p.azar_estado))}

	def guardar_salir_y_cargar(self) -> None:
		"""Guarda, vuelve al menú principal, carga y comprueba que todo sigue igual."""
		self.guardar()
		antes = self.huella()
		ranura = self.sesion.ranura
		if not self.cargar(ranura):
			self.informe.problema("cargar", "partidas", f"no se pudo cargar {ranura}")
			return
		despues = self.huella()
		if antes != despues:
			self.informe.problema("guardar y cargar", "persistencia", f"cambia la partida: {antes} -> {despues}")

	# --- Jugar ----------------------------------------------------------------------------------------

	def atender_decisiones(self) -> None:
		"""Resuelve por su pantalla los sucesos, las crisis y las batallas que esperan."""
		s = self.sesion
		for _ in range(12):
			p = s.partida
			pendientes = len(p.decisiones_pendientes) + len(aplicacion._batallas_pendientes(s))
			if not pendientes or p.terminada:
				return
			if p.fase == "biologica" and "extincion" in p.decisiones_pendientes:
				return
			self.al_centro()
			centro = self.ventana.cima()
			self.ventana.seguro(lambda c=centro: self.ventana.mostrar(c.atajos()["f4"]()))
			self.informe.secciones.add("decisiones")
			panel = self.ventana.cima()
			if isinstance(panel, PanelEleccion) and len(self.ventana.pila) > 2:
				panel.lista.SetSelection(self.rng.randrange(max(1, panel.lista.GetCount())))
				panel.elegir()
				panel = self.ventana.cima()
			if not isinstance(panel, PanelVista) or not panel._ids:
				self.al_centro()
				return
			self.examinar_cima(a_fondo=True)
			accion = next((a for a in panel.vista.acciones if a.clave in ("decidir", "decidir_ronda")), None)
			if accion is None:
				self.al_centro()
				return
			anterior, self.modo = self.modo, "azar"
			try:
				self.pulsar(panel, accion, self.rng.choice(panel._ids))
			finally:
				self.modo = anterior
			despues = len(s.partida.decisiones_pendientes) + len(aplicacion._batallas_pendientes(s))
			if despues >= pendientes:
				self.al_centro()
				return
		self.al_centro()

	def jugar_biologia(self) -> None:
		"""Elige cuna y adopta cada turno el rasgo que más acerca a una especie con mente."""
		from omnigenesis.nucleo.sistemas import biologia

		s = self.sesion
		p = s.partida
		bio = p.biosfera_natal()
		if "extincion" in p.decisiones_pendientes:
			opciones = p.decisiones_pendientes["extincion"].get("opciones", [])
			if opciones:
				mejor = max(opciones, key=lambda i: (len(bio.linajes[i].rasgos) if i in bio.linajes else 0, sum(bio.linajes[i].poblacion.values()) if i in bio.linajes else 0.0, i))
				self.ordenar({"tipo": "continuar_con_descendiente", "linaje": mejor})
			return
		if "cuna" not in p.banderas and not p.linaje_jugador:
			for habitat in sorted(bio.habitats.values(), key=lambda h: (-(h.quimica + h.luz), h.id)):
				for energia in ("quimica", "luz", "calor"):
					if self.ordenar({"tipo": "elegir_cuna", "habitat": habitat.id, "energia": energia}).ok:
						return
			return
		if not p.linaje_jugador:
			return
		posibles = [r for r in biologia.rasgos_disponibles(s.mundo) if r.get("disponible") and r["nivel"] < r["nivel_max"]]
		# Los rasgos de los mods se prueban con medida (como mucho cuatro y de tarde en tarde): la variación
		# gastada en adoptarlos todos es la que luego falta para los rasgos que llevan a la mente.
		de_serie = [r for r in posibles if s.contenido.origen.get(f"rasgos/{r['id']}", "base") == "base"]
		linaje = bio.linajes.get(p.linaje_jugador)
		de_mods = sum(1 for r in (linaje.rasgos if linaje else {}) if s.contenido.origen.get(f"rasgos/{r}", "base") != "base")
		posibles = de_serie or (posibles if p.turno % 15 == 0 and de_mods < 4 else [])
		posibles.sort(key=lambda r: (PREFERIDOS.index(r["id"]) if r["id"] in PREFERIDOS else 99, -r.get("etapa", 0), r.get("coste", 0), r["id"]))
		if posibles:
			self.ordenar({"tipo": "adoptar_rasgo", "rasgo": posibles[0]["id"]})

	def dar_ordenes(self) -> None:
		"""Las órdenes de un turno."""
		s = self.sesion
		p = s.partida
		self.atender_decisiones()
		if p.fase == "biologica":
			self.jugar_biologia()
			return
		jugador = p.faccion_jugador()
		if jugador is None or not jugador.viva:
			return
		self.indexar()
		mando = piloto.Mando(s.mundo, jugador, self.ordenar)
		try:
			piloto.gobernar(mando, self.pacifica)
		except Exception as error:
			self.informe.problema("excepción", "piloto", f"{type(error).__name__}: {error}")

	def pasar_turno(self) -> None:
		"""Pasa el turno por la interfaz, alternando las formas que hay de hacerlo."""
		s = self.sesion
		p = s.partida
		self.al_centro()
		centro = self.ventana.cima()
		turno = p.turno
		modo = turno % 60
		if modo == 13:
			self.ventana.seguro(lambda: self.ventana.mostrar(centro.atajos()["f5"]()))
		elif modo == 27:
			self.menu(tr("Pasar al turno siguiente"))
		elif modo == 41 and p.fase == "biologica":
			if self.elegir(tr("Avanzar varios turnos"), exacto=True):
				self.examinar_cima()
				self.elegir(tr("Cinco turnos"), exacto=True)
		elif modo == 55:
			self.elegir(tr("Avance automático"), exacto=True)
		else:
			self.elegir(tr("Pasar al turno siguiente"), exacto=True)
		if s.partida is p and p.turno == turno and not p.terminada:
			# Algo lo ha impedido (una pantalla abierta encima): se insiste por el camino normal.
			self.al_centro()
			self.elegir(tr("Pasar al turno siguiente"), exacto=True)
		self.al_centro()

	def anotar_uso(self) -> None:
		"""Apunta qué elementos del contenido se están usando de verdad en la partida."""
		p = self.sesion.partida
		u = self.informe.usados
		jugador = p.faccion_jugador()
		for a in p.asentamientos.values():
			u["edificios"].update(a.edificios)
			u["edificios"].update(o.edificio for o in a.obras)
			u["recursos"].update(k for k, v in a.inventario.items() if v > 0) if hasattr(a, "inventario") else None
		for f in p.facciones.values():
			u["tecnologias"].update(i for i, t in f.tecnologias.items() if t.estado != "investigando")
			u["leyes"].update(f.leyes)
			u["gobiernos"].add(f.gobierno)
			u["grupos"].update(f.grupos)
			u["perfiles_ia"].add(f.perfil_ia)
		u["crisis"].update(c.tipo for c in p.crisis.values())
		u["eventos"].update(str(e).split(":")[0] for e in p.eventos_vistos)
		u["megaestructuras"].update(m.tipo for m in p.megaproyectos.values())
		u["anomalias"].update(h.tipo for h in p.hallazgos.values())
		for ejercito in p.ejercitos.values():
			u["unidades"].update(ejercito.unidades)
		for diseno in p.disenos.values():
			u["componentes"].update(diseno.componentes)
		for bio in p.biosferas.values():
			u["habitats"].update(h.tipo for h in bio.habitats.values())
			for linaje in bio.linajes.values():
				u["rasgos"].update(linaje.rasgos)
		if p.escenario:
			u["escenarios"].add(p.escenario)
		u["victorias"].update(p.config.victorias)
		if jugador is not None:
			# La especie no queda apuntada en la partida: se cuenta la que declara el escenario.
			u["especies"].add(str(self.sesion.contenido.de("escenarios").get(p.escenario, {}).get("inicio", {}).get("especie", "")))
			u["tecnologias_jugador"].update(i for i, t in jugador.tecnologias.items() if t.estado != "investigando")
			for a in p.asentamientos_de(jugador.id):
				u["edificios_jugador"].update(a.edificios)

	def jugar(self, turnos: int, etiqueta: str, extras: bool = True, hasta: Any = None) -> dict[str, Any]:
		"""Juega turnos. Devuelve el resumen de la partida."""
		p = self.sesion.partida
		inicio = time.perf_counter()
		entradas = {p.era_mundo: p.turno}
		turno_inicial = p.turno
		self.informe.contexto = etiqueta
		ficha = {"etiqueta": etiqueta, "semilla": p.semilla, "inicio": p.era_mundo, "escenario": p.escenario, "mods": list(p.mods_activos)}
		ultimo_informe = time.perf_counter()
		while self.sesion.partida is not None and self.sesion.partida.turno - turno_inicial < turnos and not self.sesion.partida.terminada:
			p = self.sesion.partida
			turno = p.turno
			self.informe.contexto = f"{etiqueta}, turno {turno}, {p.era_mundo}"
			try:
				self.dar_ordenes()
				self.pasar_turno()
			except Exception as error:
				self.informe.problema("excepción", "bucle de juego", f"{type(error).__name__}: {error} | {traceback.format_exc()[-400:]}")
				self.al_centro()
				if self.sesion.partida is not None and self.sesion.partida.turno == turno:
					self.sesion.pasar_turnos(1)
			p = self.sesion.partida
			if p is None:
				break
			if p.era_mundo not in entradas:
				entradas[p.era_mundo] = p.turno
				print(f"    [{etiqueta}] era {p.era_mundo} en el turno {p.turno}", flush=True)
				self.indexar(forzar=True)
				if extras:
					self.recorrer_secciones(a_fondo=True)
			self.limpiar()
			if p.turno % 10 == 0:
				self.anotar_uso()
			if extras and p.turno != turno:
				self._extras(p.turno - turno_inicial)
			if time.perf_counter() - ultimo_informe > 60:
				ultimo_informe = time.perf_counter()
				if self.al_terminar_partida is not None:
					self.al_terminar_partida()
				jugador = p.faccion_jugador()
				print(f"    [{etiqueta}] turno {p.turno}, {p.era_mundo}, {time.perf_counter() - inicio:.0f} s, órdenes por interfaz {sum(self.informe.ordenes_ui.values())}, "
					f"directas {sum(self.informe.ordenes_directas.values())}, problemas {len(self.informe.problemas)}, objetos de ventana {self.objetos_de_ventana()}, asentamientos {len(p.asentamientos_de(jugador.id)) if jugador else 0}", flush=True)
			if hasta is not None and hasta(p):
				break
		p = self.sesion.partida
		if p is not None:
			self.anotar_uso()
			jugador = p.faccion_jugador()
			ficha.update({"turno_final": p.turno, "era_final": p.era_mundo, "eras": entradas, "terminada": p.terminada, "segundos": round(time.perf_counter() - inicio, 1),
				"asentamientos": len(p.asentamientos_de(jugador.id)) if jugador else 0,
				"poblacion": round(sum(a.cohortes.total() for a in p.asentamientos_de(jugador.id))) if jugador else 0,
				"tecnologias": sum(1 for t in jugador.tecnologias.values() if t.estado != "investigando") if jugador else 0,
				"megaestructuras": [(m.tipo, m.terminado) for m in p.megaproyectos.values() if jugador and m.faccion == jugador.id],
				"rivales": [(f.era, f.viva) for f in p.facciones.values() if not f.es_jugador],
				"guerras": len(p.conflictos), "tratados": len(p.tratados), "crisis": len(p.crisis), "eventos": len(p.eventos_vistos), "hallazgos": len(p.hallazgos),
				"errores_en_avisos": sum(1 for a in p.avisos if a.categoria == "error")})
			try:
				from omnigenesis.nucleo.sistemas import victoria
				ficha["victorias_logradas"] = [o["id"] for o in victoria.estado_objetivos(self.sesion.mundo, jugador) if o.get("lograda_turno", -1) >= 0] if jugador else []
			except Exception as error:
				ficha["victorias_logradas"] = f"no se pudo consultar: {error}"
		ficha["objetos_de_ventana"] = self.objetos_de_ventana()
		self.informe.partidas.append(ficha)
		if self.al_terminar_partida is not None:
			self.al_terminar_partida()
		print(f"  [{etiqueta}] fin: {json.dumps(ficha, ensure_ascii=False, default=str)[:700]}", flush=True)
		return ficha

	def _extras(self, jugados: int) -> None:
		"""Lo que se hace de vez en cuando además de jugar."""
		if jugados % 150 == 75:
			self.recorrer_secciones()
		if jugados % 200 == 100:
			self.guardar_salir_y_cargar()
		if jugados % 300 == 150:
			self.barrido_caotico()
		if jugados % 400 == 250:
			self.menus_con_partida()
		if jugados % 700 == 600:
			self.jugar_en_ingles(40)

	# --- Recorridos ------------------------------------------------------------------------------------

	def recorrer_secciones(self, a_fondo: bool = False) -> None:
		"""Abre todas las secciones (por el centro de mando y por el menú «Ir»), sus subpantallas y sus documentos."""
		s = self.sesion
		if s.partida is None:
			return
		self.al_centro()
		self.examinar_cima(a_fondo=True)
		# Por el centro de mando: grupos y secciones como las ve el jugador.
		centro = self.ventana.cima()
		for indice in range(len(centro.opciones)):
			centro = self.ventana.cima()
			if not isinstance(centro, PanelEleccion) or indice >= len(centro.opciones):
				break
			opcion = centro.opciones[indice]
			texto = str(opcion.vivo() if opcion.vivo else opcion.texto)
			if opcion.accion is None or any(texto.startswith(tr(t)) for t in ("Pasar al turno siguiente", "Avanzar varios turnos", "Avance automático", "Guardar la partida", "Menú de la partida", "Decisiones pendientes")):
				continue
			centro.lista.SetSelection(indice)
			centro._mostrar_ayuda()
			centro.elegir()
			self.examinar_cima(a_fondo)
			grupo = self.ventana.cima()
			if isinstance(grupo, PanelEleccion) and len(self.ventana.pila) == 3:
				for sub in range(len(grupo.opciones)):
					if self.ventana.cima() is not grupo or sub >= len(grupo.opciones) or grupo.opciones[sub].accion is None:
						continue
					grupo.lista.SetSelection(sub)
					grupo._mostrar_ayuda()
					grupo.elegir()
					self.examinar_cima(a_fondo)
					while len(self.ventana.pila) > 3:
						self.ventana.al_escape() if self.ventana.cima().escapable else self.ventana.volver()
			self.al_centro()
		# Por el menú «Ir», y dentro de cada sección todo lo que se abre sin dar órdenes.
		for seccion in aplicacion.secciones(s):
			panel = self.ir_a(seccion.clave)
			if panel is not None:
				self.examinar_cima(a_fondo)
				self._abrir_todo(2)
			self.al_centro()

	def _abrir_todo(self, profundidad: int) -> None:
		"""En la vista visible, pulsa cada acción que abre otra pantalla (no las que dan órdenes)."""
		v = self.ventana
		panel = v.cima()
		if not isinstance(panel, PanelVista):
			return
		for accion in panel.vista.acciones:
			if accion.abrir is None or (panel.vista.clave, accion.clave) in ACCIONES_VETADAS:
				continue
			if accion.necesita_fila and not panel._ids:
				continue
			nivel = len(v.pila)
			anterior, self.modo = self.modo, "bloqueado"
			self.responder_si = False
			try:
				self.pulsar(panel, accion, self.rng.choice(panel._ids) if accion.necesita_fila else None)
			finally:
				self.modo = anterior
				self.responder_si = True
			if len(v.pila) > nivel:
				self.examinar_cima()
				if profundidad > 1:
					self._abrir_todo(profundidad - 1)
			while len(v.pila) > nivel:
				v.volver()
			if panel not in v.pila:
				return

	def barrido_caotico(self, turnos_despues: int = 8, tambien_biologica: bool = False) -> None:
		"""Guarda, pulsa cada acción de cada pantalla con datos al azar, juega unos turnos y vuelve a cargar."""
		s = self.sesion
		if s.partida is None or (s.partida.fase != "social" and not tambien_biologica):
			return
		self.guardar()
		ranura = s.ranura
		antes = self.huella()
		contexto = self.informe.contexto
		self.informe.contexto = contexto + " (barrido caótico)"
		ordenes_antes = sum(self.informe.ordenes_ui.values())
		autoguardado = s.cfg.get("general.autoguardado_cada")
		self.modo = "azar"
		try:
			for seccion in aplicacion.secciones(s):
				if s.partida is None or s.partida.terminada:
					break
				if self.ir_a(seccion.clave) is not None:
					self._pulsar_todo(2)
				self.al_centro()
			self.modo = "normal"
			for _ in range(turnos_despues):
				if s.partida is None or s.partida.terminada:
					break
				self.atender_decisiones()
				self.al_centro()
				self.elegir(tr("Pasar al turno siguiente"), exacto=True)
			if s.partida is not None:
				self.recorrer_secciones()
				self.anotar_uso()
		except Exception as error:
			self.informe.problema("excepción", "barrido caótico", f"{type(error).__name__}: {error} | {traceback.format_exc()[-500:]}")
		finally:
			self.modo = "normal"
			self.informe.contexto = contexto
		print(f"    barrido caótico: {sum(self.informe.ordenes_ui.values()) - ordenes_antes} órdenes por la interfaz", flush=True)
		# El autoguardado no pisa la ranura de la partida: se carga lo que se guardó antes del barrido.
		s.cfg.poner("general.autoguardado_cada", 0)
		try:
			if not self.cargar(ranura):
				self.informe.problema("cargar", "barrido caótico", "no se pudo volver a la partida guardada")
		finally:
			s.cfg.poner("general.autoguardado_cada", autoguardado)
		if s.partida is not None and self.huella() != antes:
			self.informe.problema("guardar y cargar", "barrido caótico", f"la partida cargada no es la guardada: {antes} -> {self.huella()}")

	def _pulsar_todo(self, profundidad: int) -> None:
		"""Pulsa todas las acciones de la vista visible: las que dan órdenes (con datos al azar) y las que abren."""
		v = self.ventana
		panel = v.cima()
		if not isinstance(panel, PanelVista):
			return
		for accion in list(panel.vista.acciones):
			if (panel.vista.clave, accion.clave) in ACCIONES_VETADAS or panel not in v.pila:
				continue
			while v.cima() is not panel:
				v.volver()
			if accion.necesita_fila and not panel._ids:
				continue
			nivel = len(v.pila)
			self.pulsar(panel, accion, self.rng.choice(panel._ids) if accion.necesita_fila else None)
			if self.sesion.partida is None:
				return
			if len(v.pila) > nivel:
				self.examinar_cima()
				if profundidad > 1:
					self._pulsar_todo(profundidad - 1)
			while len(v.pila) > nivel:
				v.volver()

	def menus_con_partida(self) -> None:
		"""Usa los elementos de la barra de menús y el menú de la partida."""
		s = self.sesion
		self.al_centro()
		for etiqueta in ("Reglas de esta partida", "Decir el turno, el año y la era", "Resumen de la situación", "Decir el tesoro y el balance", "Decir dónde estoy",
				"Repetir lo último que se ha dicho", "Historial de mensajes...", "Mensaje anterior del historial", "Mensaje siguiente del historial", "Callar la voz",
				"Buscar en la lista", "Cómo se juega", "Teclas de esta ventana", "Aprender los sonidos", "Ayuda del control enfocado", "Poner una marca en el registro",
				"Guardado rápido", "Guardar", "Avanzar varios turnos...", "Cargar partida...", "Opciones...", "Mods...", "Componentes y actualizaciones...", "Manual completo"):
			if not self.menu(tr(etiqueta)):
				self.informe.problema("menú", "barra de menús", f"no se puede elegir «{etiqueta}»")
			self.examinar_cima()
			self.al_centro()
		if not self.menu(tr("Acerca de {juego}", juego=V.NOMBRE_JUEGO)):
			self.informe.problema("menú", "barra de menús", "no se puede elegir «Acerca de»")
		self.examinar_cima(a_fondo=True)
		self.al_centro()
		# Menú de la partida (Escape en el centro de mando): cada opción que no saca de la partida.
		self.ventana.al_escape()
		menu = self.ventana.cima()
		if isinstance(menu, PanelEleccion) and len(self.ventana.pila) == 3:
			self.examinar_cima(a_fondo=True)
			for indice, opcion in enumerate(list(menu.opciones)):
				texto = str(opcion.vivo() if opcion.vivo else opcion.texto)
				if opcion.accion is None or any(tr(t) in texto for t in ("menú principal", "Salir", "Cargar")):
					continue
				if self.ventana.cima() is not menu:
					break
				menu.lista.SetSelection(indice)
				menu.elegir()
				self.examinar_cima()
				while len(self.ventana.pila) > 3:
					self.ventana.volver()
		self.al_centro()
		if s.partida is None:
			self.informe.problema("menú", "menú de la partida", "se ha salido de la partida sin pedirlo")

	def cambiar_idioma(self, codigo: str) -> None:
		"""Cambia el idioma en Opciones y reinicia el juego para que se aplique entero."""
		s = self.sesion
		ranura = s.ranura if s.partida is not None else ""
		if ranura:
			self.guardar()
		hecho = {"ok": False}

		def conducir(dialogo: wx.Dialog) -> int | None:
			if isinstance(dialogo, DialogoFormulario) and "general.idioma" in dialogo.controles:
				dialogo.poner("general.idioma", codigo)
				hecho["ok"] = True
				return wx.ID_OK if dialogo.aceptar() else wx.ID_CANCEL
			return None

		self.conductor_propio = conducir
		try:
			self.menu(tr("Opciones..."))
			panel = self.ventana.cima()
			if isinstance(panel, PanelEleccion):
				panel.lista.SetSelection(0)
				panel.elegir()
		finally:
			self.conductor_propio = None
		if not hecho["ok"] or s.cfg.get("general.idioma") != codigo:
			self.informe.problema("idioma", "opciones", f"no se pudo poner el idioma {codigo}")
			s.cfg.poner("general.idioma", codigo)
		self.reiniciar()
		if i18n.codigo() != codigo:
			self.informe.problema("idioma", "reinicio", f"tras reiniciar el idioma es {i18n.codigo()} y no {codigo}")
		if ranura:
			self.cargar(ranura)

	def jugar_en_ingles(self, turnos: int) -> None:
		"""Cambia a inglés, recorre todo y juega unos turnos; después vuelve al español."""
		contexto = self.informe.contexto
		self.cambiar_idioma("en")
		if self.sesion.partida is not None:
			self.informe.contexto = contexto + " (en inglés)"
			self.indexar(forzar=True)
			self.recorrer_secciones(a_fondo=True)
			self.menus_con_partida()
			for _ in range(turnos):
				if self.sesion.partida is None or self.sesion.partida.terminada:
					break
				self.dar_ordenes()
				self.pasar_turno()
			self.recorrer_secciones()
		self.cambiar_idioma("es")
		self.informe.contexto = contexto
		self.indexar(forzar=True)


# --- Etapas ---------------------------------------------------------------------------------------------

def etapa_gestion(j: Jugador) -> None:
	"""Menú principal, opciones, sonidos, ayuda, gestor de mods y componentes sin red."""
	informe, v, s = j.informe, j.ventana, j.sesion
	informe.contexto = "gestión, menú principal"
	print("Etapa: gestión (menús, opciones, mods, componentes)", flush=True)
	j.examinar_cima(a_fondo=True)
	# Cada opción del menú principal que no empieza ni carga una partida, con todo lo que cuelga de ella.
	for texto in ("Cómo se juega", "Aprender los sonidos", "Acerca de"):
		if not j.elegir(tr(texto), exacto=True):
			informe.problema("menú", "menú principal", f"no está «{texto}»")
			continue
		j.examinar_cima(a_fondo=True)
		menu = v.cima()
		if isinstance(menu, PanelEleccion):
			for indice in range(len(menu.opciones)):
				if v.cima() is not menu or indice >= len(menu.opciones) or menu.opciones[indice].accion is None:
					continue
				menu.lista.SetSelection(indice)
				menu._mostrar_ayuda()
				menu.elegir()
				j.examinar_cima(a_fondo=True)
				sub = v.cima()
				if sub is not menu and isinstance(sub, PanelEleccion):
					for k in range(min(len(sub.opciones), 120)):
						if v.cima() is not sub or sub.opciones[k].accion is None:
							continue
						sub.lista.SetSelection(k)
						sub.elegir()
						while v.cima() is not sub and len(v.pila) > 3:
							v.volver()
				while v.cima() is not menu and len(v.pila) > 2:
					v.volver()
		v.volver(len(v.pila))
	# Opciones: cada sección se abre y se acepta; después se cambian valores de verdad.
	j.elegir(tr("Opciones"), exacto=True)
	menu = v.cima()
	j.examinar_cima(a_fondo=True)
	for indice, opcion in enumerate(list(menu.opciones)):
		if tr("Restablecer") in opcion.texto:
			continue
		menu.lista.SetSelection(indice)
		menu._mostrar_ayuda()
		menu.elegir()
		j.examinar_cima(a_fondo=True)
		sub = v.cima()
		if sub is not menu and isinstance(sub, PanelEleccion):
			for k in range(min(len(sub.opciones), 40)):
				if v.cima() is not sub or sub.opciones[k].accion is None:
					continue
				sub.lista.SetSelection(k)
				sub.elegir()
				j.examinar_cima()
				while v.cima() is not sub and len(v.pila) > 3:
					v.volver()
		while v.cima() is not menu and len(v.pila) > 2:
			v.volver()
	cambios = {"sonido.vol_musica": "0.3", "voz.velocidad": None, "juego.velocidad_auto": None, "narracion.activada": True, "accesibilidad.lectura_columnas": None}
	vistos: dict[str, Any] = {}

	def conducir(dialogo: wx.Dialog) -> int | None:
		if isinstance(dialogo, DialogoFormulario):
			for clave, valor in cambios.items():
				if clave in dialogo.controles and valor is not None:
					dialogo.poner(clave, valor)
					vistos[clave] = valor
			return wx.ID_OK if dialogo.aceptar() else wx.ID_CANCEL
		return None

	j.conductor_propio = conducir
	for indice in range(len(menu.opciones)):
		if tr("Restablecer") in menu.opciones[indice].texto or v.cima() is not menu:
			continue
		menu.lista.SetSelection(indice)
		menu.elegir()
		while v.cima() is not menu and len(v.pila) > 2:
			v.volver()
	j.conductor_propio = None
	if abs(float(s.cfg.get("sonido.vol_musica")) - 0.3) > 1e-6:
		informe.problema("opciones", "sonido", "el volumen de la música no se ha guardado al cambiarlo en el formulario")
	# Restablecer todo y comprobar que vuelve a su valor de serie.
	for indice, opcion in enumerate(menu.opciones):
		if tr("Restablecer") in opcion.texto:
			menu.lista.SetSelection(indice)
			menu.elegir()
	if abs(float(s.cfg.get("sonido.vol_musica")) - 0.3) < 1e-6:
		informe.problema("opciones", "restablecer", "restablecer no devuelve el volumen de la música a su valor de serie")
	s.cfg.poner("general.version_vista", "probada")
	s.cfg.poner("general.idioma", "es")
	s.cfg.poner("general.autoguardado_cada", 25)
	v.volver(len(v.pila))

	# --- Gestor de mods -----------------------------------------------------------------------
	informe.contexto = "gestión, mods"
	desactivados = list(s.cfg.get("mods.desactivados") or [])
	informe.notas.append(f"Mods desactivados de serie: {desactivados}.")
	j.elegir(tr("Mods"), exacto=True)
	panel = v.cima()
	if not isinstance(panel, PanelVista):
		informe.problema("mods", "menú principal", "no se abre el gestor de mods")
		return
	j.examinar_cima(a_fondo=True)
	informe.notas.append("Mods en el gestor: " + "; ".join(" / ".join(panel.lista.GetItemText(f, c) for c in range(2)) for f in range(panel.lista.numero_filas())))
	accion = {a.clave: a for a in panel.vista.acciones}

	def activo(identificador: str) -> bool:
		return any(m.id == identificador and m.activo and not m.errores for m in s.contenido.mods)

	if activo("horizontes"):
		informe.problema("mods", "gestor", "Horizontes ya estaba activo al empezar: debía venir desactivado de serie")
	else:
		j.pulsar(panel, accion["alternar"], "horizontes")
	if not activo("horizontes"):
		informe.problema("mods", "gestor", f"Horizontes no queda activo tras activarlo: {v.historial[-1] if v.historial else ''}")
	edificios_con = len(s.contenido.de("edificios"))
	# Desactivar y volver a activar un mod de ejemplo; el contenido cambia al momento.
	leyes_con = len(s.contenido.de("leyes"))
	j.pulsar(panel, accion["alternar"], "ejemplo_leyes")
	if activo("ejemplo_leyes") or len(s.contenido.de("leyes")) >= leyes_con:
		informe.problema("mods", "gestor", "desactivar el mod de leyes no quita sus leyes")
	j.pulsar(panel, accion["alternar"], "ejemplo_leyes")
	if not activo("ejemplo_leyes") or len(s.contenido.de("leyes")) != leyes_con:
		informe.problema("mods", "gestor", "reactivar el mod de leyes no devuelve sus leyes")
	for clave in ("avisos",):
		j.pulsar(panel, accion[clave])
		j.examinar_cima(a_fondo=True)
		documento = v.cima()
		if isinstance(documento, PanelDocumento):
			informe.notas.append("Avisos de contenido de los mods: " + documento.texto.GetValue()[:600].replace("\n", " | "))
		while v.cima() is not panel:
			v.volver()
	# Exportar, desinstalar e instalar desde el ZIP.
	j.pulsar(panel, accion["exportar"], "ejemplo_leyes")
	exportados = sorted((CARPETA / "exportaciones").glob("*.zip")) if (CARPETA / "exportaciones").is_dir() else []
	if not exportados:
		informe.problema("mods", "gestor", f"exportar no deja ningún ZIP: {v.historial[-1] if v.historial else ''}")
	else:
		j.pulsar(panel, accion["desinstalar"], "ejemplo_leyes")
		if "ejemplo_leyes" in panel._ids or (CARPETA / "mods" / "ejemplo_leyes").exists():
			informe.problema("mods", "gestor", "desinstalar no quita el mod")

		def instalar(dialogo: wx.Dialog) -> int | None:
			if isinstance(dialogo, DialogoFormulario) and "ruta" in dialogo.controles:
				dialogo.poner("ruta", str(exportados[0]))
				return wx.ID_OK if dialogo.aceptar() else wx.ID_CANCEL
			return None

		j.conductor_propio = instalar
		j.pulsar(panel, accion["instalar"])
		j.conductor_propio = None
		while v.cima() is not panel and len(v.pila) > 2:
			v.volver()
		panel.refrescar()
		if not activo("ejemplo_leyes") or len(s.contenido.de("leyes")) != leyes_con:
			informe.problema("mods", "gestor", f"instalar desde el ZIP exportado no devuelve el mod: {v.historial[-1] if v.historial else ''}")

		# Un ZIP que no es un mod se rechaza con explicación y sin romper nada.
		falso = CARPETA / "no_es_un_mod.zip"
		falso.write_bytes(b"esto no es un zip")

		def instalar_falso(dialogo: wx.Dialog) -> int | None:
			if isinstance(dialogo, DialogoFormulario) and "ruta" in dialogo.controles:
				dialogo.poner("ruta", str(falso))
				aceptado = dialogo.aceptar()
				informe.notas.append(f"Instalar un archivo que no es un mod: aceptado={aceptado}, error «{dialogo.ultimo_error}».")
				return wx.ID_OK if aceptado else wx.ID_CANCEL
			return None

		j.conductor_propio = instalar_falso
		j.pulsar(panel, accion["instalar"])
		j.conductor_propio = None
		if isinstance(v.cima(), PanelDocumento):
			informe.notas.append("Explicación del rechazo: " + v.cima().texto.GetValue()[:300].replace("\n", " | "))
		while v.cima() is not panel and len(v.pila) > 2:
			v.volver()
	informe.notas.append("Orden de carga de los mods: " + ", ".join(f"{m.id} ({'activo' if m.activo else 'desactivado'}{', con errores' if m.errores else ''})" for m in s.contenido.mods)
		+ ". El gestor no tiene una acción para cambiar el orden: lo fijan las dependencias y el identificador.")
	informe.notas.append(f"Con los tres mods activos: {edificios_con} edificios, {len(s.contenido.de('tecnologias'))} tecnologías, {len(s.contenido.de('eventos'))} sucesos, "
		f"{len(s.contenido.de('escenarios'))} escenarios. Diagnóstico: {s.contenido.diagnostico or 'ninguno'}.")
	v.volver(len(v.pila))
	j.reiniciar()
	s, v = j.sesion, j.ventana
	if not all(any(m.id == i and m.activo and not m.errores for m in s.contenido.mods) for i in MODS):
		informe.problema("mods", "reinicio", "tras reiniciar el juego no siguen activos los tres mods")

	# --- Audio de los mods ----------------------------------------------------------------------
	from omnigenesis.audio import catalogo_sonidos, mods_audio

	sonidos_mod = sorted(sonido.id for sonido in catalogo_sonidos.extra())
	momentos = mods_audio.momentos()
	voces = {idioma: sum(1 for clave in s.contenido.de("narracion") if s.contenido.origen.get(f"narracion/{clave}") in MODS and mods_audio.ruta_voz(clave, idioma)) for idioma in ("es", "en")}
	narradas_mod = sum(1 for clave in s.contenido.de("narracion") if s.contenido.origen.get(f"narracion/{clave}") in MODS)
	sin_archivo = [nombre for nombre in sonidos_mod if not (mods_audio.ruta_sonido(nombre) and mods_audio.ruta_sonido(nombre).is_file())]
	sin_pistas = [m for m in momentos if not mods_audio.pistas(m)]
	informe.notas.append(f"Audio de mods dado de alta: {len(sonidos_mod)} sonidos ({len(sin_archivo)} sin archivo), {len(momentos)} momentos musicales ({len(sin_pistas)} sin pistas), "
		f"voces grabadas de {narradas_mod} frases del mod: {voces}. Avisos de audio: {mods_audio.avisos() or 'ninguno'}.")
	if sin_archivo or sin_pistas:
		informe.problema("audio de mods", "registro", f"sin archivo {sin_archivo}; sin pistas {sin_pistas}")
	for idioma, cuantas in voces.items():
		if cuantas < narradas_mod:
			informe.problema("audio de mods", "voces", f"faltan voces grabadas en {idioma}: {cuantas} de {narradas_mod}")
	informe.usados["_sonidos_mod"] = set(sonidos_mod)
	informe.usados["_momentos_mod"] = set(momentos)

	# --- Componentes y actualizaciones sin red ------------------------------------------------------
	informe.contexto = "gestión, componentes sin red"
	s.cfg.poner("actualizaciones.fuente", "personalizada")
	s.cfg.poner("actualizaciones.url", "https://127.0.0.1:9/version.json")
	j.elegir(tr("Componentes y actualizaciones"), exacto=True)
	menu = v.cima()
	j.examinar_cima(a_fondo=True)
	for indice in (0, 1):
		antes = len(v.historial)
		menu.lista.SetSelection(indice)
		menu.elegir()
		dicho = " | ".join(v.historial[antes:])
		informe.notas.append(f"Sin red, «{menu.lista.GetString(indice)}» dice: {dicho[:300]}")
		if not dicho.strip() or v.cima() is not menu:
			informe.problema("componentes", "sin red", f"«{menu.lista.GetString(indice)}» no da un mensaje claro: «{dicho[:200]}», pantalla {j.firma_de(v.cima())}")
		while v.cima() is not menu and len(v.pila) > 2:
			v.volver()
	menu.lista.SetSelection(3)
	menu.elegir()
	j.examinar_cima()
	s.cfg.poner("actualizaciones.fuente", "github")
	s.cfg.poner("actualizaciones.url", "")
	v.volver(len(v.pila))


def etapa_principal(j: Jugador, turnos: int, semilla: int, inicio: str = "cosmogenesis") -> None:
	"""La partida larga: campaña completa con Horizontes desde la cosmogénesis."""
	print(f"Etapa: partida principal, semilla {semilla}, {turnos} turnos", flush=True)
	j.informe.contexto = "principal"
	if not j.crear_partida("Verificacion", inicio, semilla):
		j.informe.problema("partida nueva", "principal", "no se pudo crear la partida principal")
		return
	p = j.sesion.partida
	j.informe.notas.append(f"Partida principal: semilla {p.semilla}, mods {p.mods_activos}, mundo natal {p.cuerpo_natal}, rivales {p.config.num_rivales}, victorias {p.config.victorias}.")
	j.recorrer_secciones(a_fondo=True)
	j.jugar(turnos, "principal")
	if j.sesion.partida is not None:
		j.recorrer_secciones(a_fondo=True)
		j.barrido_caotico()
		j.guardar()


def etapa_continuar(j: Jugador, hasta_turno: int, carpeta_partidas: str) -> None:
	"""Sigue la partida principal desde su último guardado (de otra ejecución) hasta el turno pedido."""
	informe = j.informe
	print(f"Etapa: continuar la partida principal hasta el turno {hasta_turno}", flush=True)
	destino = CARPETA / "partidas"
	destino.mkdir(parents=True, exist_ok=True)
	for archivo in sorted(Path(carpeta_partidas).iterdir()):
		shutil.copy2(archivo, destino / archivo.name)
	fichas = [f for f in persistencia.listar() if f.valida]
	if not fichas:
		informe.problema("cargar", "continuar", "no hay ninguna partida que continuar")
		return
	ultima = max(fichas, key=lambda f: f.turno)
	if not j.cargar(ultima.ranura):
		informe.problema("cargar", "continuar", f"no carga {ultima.ranura}")
		return
	p = j.sesion.partida
	informe.notas.append(f"Continuación de la partida principal desde el guardado «{ultima.ranura}», turno {p.turno}, era {p.era_mundo}, semilla {p.semilla}.")
	j.jugar(max(0, hasta_turno - p.turno), "principal (continuación)", extras=False)
	if j.sesion.partida is not None:
		j.guardar_salir_y_cargar()
		j.jugar_en_ingles(15)
		j.recorrer_secciones(a_fondo=True)
		j.menus_con_partida()
		j.barrido_caotico()
		j.guardar()


def etapa_cobertura(j: Jugador, carpeta_partidas: str) -> None:
	"""Barridos en los dos extremos de la partida: la fase biológica y una civilización en la trascendencia."""
	informe = j.informe
	print("Etapa: cobertura de la fase biológica y de la trascendencia", flush=True)
	if j.crear_partida("Cobertura biologica", "cosmogenesis", 31):
		j.jugar(60, "cobertura biológica", extras=False)
		for _ in range(3):
			j.barrido_caotico(3, tambien_biologica=True)
			j.jugar(25, "cobertura biológica", extras=False)
	if carpeta_partidas:
		destino = CARPETA / "partidas"
		destino.mkdir(parents=True, exist_ok=True)
		for archivo in sorted(Path(carpeta_partidas).iterdir()):
			shutil.copy2(archivo, destino / archivo.name)
		fichas = [f for f in persistencia.listar() if f.valida and "obertura" not in f.nombre]
		if fichas and j.cargar(max(fichas, key=lambda f: f.turno).ranura):
			p = j.sesion.partida
			informe.notas.append(f"Cobertura: partida «{p.nombre}» cargada en el turno {p.turno}, era {p.era_mundo}.")
			j.recorrer_secciones(a_fondo=True)
			for _ in range(3):
				j.barrido_caotico(4)
		else:
			informe.problema("cargar", "cobertura", "no se pudo cargar la partida en la trascendencia")
	j.al_menu_principal()


def etapa_sin_mod(j: Jugador) -> None:
	"""Una partida guardada con Horizontes se carga con él y, sin él, avisa y no rompe."""
	informe, s = j.informe, j.sesion
	print("Etapa: cargar la partida con y sin el mod", flush=True)
	informe.contexto = "cargar con y sin el mod"
	ranura = persistencia.nombre_ranura("Verificacion")
	if not any(f.ranura == ranura for f in persistencia.listar()):
		if not j.crear_partida("Verificacion", "industrial", 4242):
			return
		j.jugar(30, "partida corta para la carga", extras=False)
		j.guardar()
	if not j.cargar(ranura):
		informe.problema("cargar", "con el mod", "la partida guardada con Horizontes no carga")
		return
	antes = j.huella()
	for _ in range(5):
		j.dar_ordenes()
		j.pasar_turno()
	j.guardar()
	antes = j.huella()
	usados = sorted(i for a in s.partida.asentamientos.values() for i in a.edificios if s.contenido.origen.get(f"edificios/{i}") == "horizontes")
	informe.notas.append(f"La partida guardada usa {len(set(usados))} edificios de Horizontes y sus mods son {s.partida.mods_activos}.")
	j.al_menu_principal()
	v = j.ventana
	j.elegir(tr("Mods"), exacto=True)
	panel = v.cima()
	alternar = next(a for a in panel.vista.acciones if a.clave == "alternar")
	j.pulsar(panel, alternar, "horizontes")
	v.volver(len(v.pila))
	if any(m.id == "horizontes" and m.activo for m in s.contenido.mods):
		informe.problema("mods", "gestor", "Horizontes no se desactiva")
	antes_dicho = len(v.historial)
	cargada = j.cargar(ranura)
	dicho = " | ".join(v.historial[antes_dicho:])
	informe.notas.append(f"Cargar sin Horizontes una partida guardada con él: cargada={cargada}. El juego dice: {dicho[:700]}")
	if cargada:
		if "horizontes" not in dicho.lower() and "Horizontes" not in dicho:
			informe.problema("cargar sin el mod", "aviso", f"no se nombra el mod que falta: «{dicho[:300]}»")
		try:
			j.recorrer_secciones()
			for _ in range(10):
				j.dar_ordenes()
				j.pasar_turno()
			informe.notas.append(f"Sin el mod se han jugado 10 turnos: turno {s.partida.turno}, era {s.partida.era_mundo}.")
		except Exception as error:
			informe.problema("excepción", "jugar sin el mod", f"{type(error).__name__}: {error}")
	elif not dicho.strip():
		informe.problema("cargar sin el mod", "aviso", "ni carga ni explica por qué")
	# Se deja sin guardar encima: se vuelve a activar el mod y la partida original sigue cargando igual.
	s.cfg.poner("general.autoguardado_cada", 0)
	s.motor = None
	v.volver(len(v.pila))
	j.elegir(tr("Mods"), exacto=True)
	panel = v.cima()
	j.pulsar(panel, next(a for a in panel.vista.acciones if a.clave == "alternar"), "horizontes")
	v.volver(len(v.pila))
	s.cfg.poner("general.autoguardado_cada", 25)
	if j.cargar(ranura):
		if j.huella() != antes:
			informe.problema("guardar y cargar", "con el mod de nuevo", f"la partida ya no es la guardada: {antes} -> {j.huella()}")
	else:
		informe.problema("cargar", "con el mod de nuevo", "tras reactivar Horizontes la partida no carga")
	j.al_menu_principal()


def etapa_escenarios(j: Jugador, turnos: int = 50) -> None:
	"""Cada escenario de los mods: arrancarlo y jugar unos turnos."""
	s = j.sesion
	escenarios = sorted(i for i in s.contenido.de("escenarios") if s.contenido.origen.get(f"escenarios/{i}") in MODS and not s.contenido.de("escenarios")[i].get("prueba"))
	print(f"Etapa: {len(escenarios)} escenarios de los mods, {turnos} turnos cada uno", flush=True)
	for numero, identificador in enumerate(escenarios):
		j.informe.contexto = f"escenario {identificador}"
		if not j.crear_partida(f"Escenario {numero + 1}", f"esc:{identificador}", 7000 + numero, victorias="ninguna"):
			j.informe.problema("escenario", identificador, "no se pudo empezar")
			continue
		j.recorrer_secciones()
		j.jugar(turnos, f"escenario {identificador}", extras=False)
		if numero % 5 == 0 and j.sesion.partida is not None:
			j.barrido_caotico(4)
	j.al_menu_principal()


def etapa_avanzados(j: Jugador, turnos: int, solo: str = "") -> None:
	"""Inicios avanzados con Horizontes, hasta megaestructuras, trascendencia y una victoria.

	``solo`` («interestelar:31») juega un único inicio con esa semilla.
	"""
	print("Etapa: inicios avanzados con Horizontes", flush=True)
	lista = [("interestelar", 31, turnos), ("galactica", 7, turnos), ("contemporanea", 23, max(150, turnos // 2))]
	if solo:
		lista = [(solo.split(":")[0], int(solo.split(":")[1]), turnos)]
	for inicio, semilla, tope in lista:
		j.informe.contexto = f"inicio {inicio}"
		if not j.crear_partida(f"Avanzada {inicio}", inicio, semilla):
			j.informe.problema("partida nueva", inicio, "no se pudo empezar")
			continue
		j.recorrer_secciones(a_fondo=True)
		ficha = j.jugar(tope, f"inicio {inicio}", extras=False, hasta=lambda p: p.era_mundo == "trascendencia" and p.turno % 25 == 0 and bool(p.megaproyectos))
		if j.sesion.partida is not None:
			j.recorrer_secciones(a_fondo=True)
			j.barrido_caotico()
			j.guardar_salir_y_cargar()
		ficha["nota"] = "se juega hasta la trascendencia o hasta el tope de turnos"
	j.al_menu_principal()


def etapa_editor(j: Jugador) -> None:
	"""Editor de mods: abrir Horizontes y un mod de ejemplo, editar, guardar en la copia temporal y validar."""
	from omnigenesis import config as configuracion
	from omnigenesis.editor import modelo
	from omnigenesis.editor.ventana import VentanaEditor

	informe = j.informe
	informe.contexto = "editor de mods"
	print("Etapa: editor de mods", flush=True)
	j.al_menu_principal()
	editor = VentanaEditor(CARPETA / "mods", None, configuracion.Config(CARPETA / "config_editor"))
	try:
		j._teclado(editor, "editor (sin mod)")
		for mod_id, seccion in (("horizontes", "edificios"), ("ejemplo_leyes", "leyes")):
			inicio = time.perf_counter()
			editor.abrir_mod(CARPETA / "mods" / mod_id)
			if editor.mod is None or editor.mod.avisos_de_lectura:
				informe.problema("editor", mod_id, f"no abre limpio: {getattr(editor.mod, 'avisos_de_lectura', None)}")
				continue
			informe.notas.append(f"Editor: {mod_id} abierto en {time.perf_counter() - inicio:.1f} s con {editor.mod.cuenta()} elementos.")
			# Todas las secciones con elementos: se cargan en el formulario y deben volver idénticas.
			revisados = distintos = 0
			for nombre in datos.ESQUEMAS:
				ids = list(editor.mod.elementos(nombre))
				if not ids:
					continue
				editor.seleccionar(nombre)
				j._teclado(editor, f"editor {mod_id}/{nombre}")
				j._revisar_ventana(editor, f"editor {mod_id}/{nombre}") if nombre in ("leyes", "edificios") else None
				for identificador in ids[:25]:
					editor.seleccionar(nombre, identificador)
					revisados += 1
					if editor.formulario.leer() != editor.mod.elementos(nombre)[identificador]:
						distintos += 1
						informe.problema("editor", f"{mod_id}/{nombre}", f"{identificador} no sobrevive al formulario")
			graves_antes = [p for p in modelo.comprobar(editor.mod, editor.catalogo) if p.grave]
			# Editar un elemento, aplicar, guardar y comprobar que el juego lo carga con el cambio.
			identificador = next(iter(editor.mod.elementos(seccion)))
			editor.seleccionar(seccion, identificador)
			campos = {campo.clave: campo for campo in editor.formulario.campos}
			nombre_antes = editor.mod.elementos(seccion)[identificador]["nombre"]
			campos["nombre"].control.SetValue(nombre_antes + " (verificado)")
			if not editor.aplicar():
				informe.problema("editor", mod_id, "aplicar un cambio de nombre falla")
			guardado = editor.guardar(preguntar=False)
			graves = [p for p in editor.comprobar(guardado=True) if p.grave]
			contenido = datos.cargar(carpeta_mods=CARPETA / "mods", desactivados=set())
			nuevo = contenido.de(seccion).get(identificador, {}).get("nombre")
			informe.notas.append(f"Editor: {mod_id}: {revisados} elementos pasados por el formulario ({distintos} cambian), errores graves antes {len(graves_antes)} y después {len(graves)}; "
				f"guardado={guardado}; el juego carga «{nuevo}»; diagnóstico del juego: {contenido.diagnostico or 'ninguno'}.")
			if not guardado or graves or nuevo != nombre_antes + " (verificado)" or contenido.diagnostico:
				informe.problema("editor", mod_id, f"guardado={guardado}, graves={[p.frase() for p in graves][:3]}, nombre cargado={nuevo}, diagnóstico={contenido.diagnostico[:3]}")
			# Se deja como estaba.
			editor.seleccionar(seccion, identificador)
			campos = {campo.clave: campo for campo in editor.formulario.campos}
			campos["nombre"].control.SetValue(nombre_antes)
			editor.aplicar()
			editor.guardar(preguntar=False)
	except Exception as error:
		informe.problema("excepción", "editor", f"{type(error).__name__}: {error} | {traceback.format_exc()[-500:]}")
	finally:
		if editor.mod is not None:
			editor.mod.sucio = False
		editor.Destroy()
	# El juego sigue cargando los mods tal como los ha dejado el editor (ahora protegidos).
	diagnostico = j.sesion.recargar_contenido()
	if diagnostico:
		informe.problema("editor", "recarga en el juego", f"tras guardar con el editor el juego diagnostica: {diagnostico[:3]}")


# --- Resumen ---------------------------------------------------------------------------------------------

def resumen(j: Jugador) -> dict[str, Any]:
	"""Cifras de cobertura."""
	informe = j.informe
	contenido = datos.cargar(carpeta_mods=CARPETA / "mods", desactivados=set())
	todas = sorted(j.sesion.motor.ordenes) if j.sesion.motor else []
	if not todas:
		from omnigenesis.nucleo import creacion
		todas = sorted(creacion.crear_partida(contenido, E.ConfigPartida(), 1, "x", era_inicio="antigua").ordenes)
	por_mod: dict[str, dict[str, Any]] = {}
	usados = informe.usados
	en_partida = {"edificios": usados["edificios"], "tecnologias": usados["tecnologias"], "leyes": usados["leyes"], "gobiernos": usados["gobiernos"], "grupos": usados["grupos"],
		"perfiles_ia": usados["perfiles_ia"], "crisis": usados["crisis"], "eventos": usados["eventos"], "megaestructuras": usados["megaestructuras"], "anomalias": usados["anomalias"],
		"unidades": usados["unidades"], "componentes": usados["componentes"], "habitats": usados["habitats"], "rasgos": usados["rasgos"], "escenarios": usados["escenarios"],
		"victorias": usados["victorias"], "especies": usados["especies"], "recursos": usados["recursos"], "narracion": set(informe.narradas)}
	for clave, origen in contenido.origen.items():
		if origen == "base":
			continue
		seccion, identificador = clave.split("/", 1)
		ficha = por_mod.setdefault(origen, {}).setdefault(seccion, {"total": 0, "usados": 0, "medible": seccion in en_partida, "sin_usar": []})
		ficha["total"] += 1
		if identificador in en_partida.get(seccion, ()):
			ficha["usados"] += 1
		elif seccion in en_partida:
			ficha["sin_usar"].append(identificador)
	return {
		"ordenes_del_motor": len(todas),
		"ordenes_por_interfaz": sorted(set(informe.ordenes_ui)),
		"ordenes_por_interfaz_aceptadas": sorted(set(informe.ordenes_ui_ok)),
		"ordenes_nunca_dadas_por_interfaz": sorted(set(todas) - set(informe.ordenes_ui)),
		"ordenes_nunca_aceptadas_por_interfaz": sorted(set(todas) - set(informe.ordenes_ui_ok)),
		"total_por_interfaz": sum(informe.ordenes_ui.values()), "total_por_interfaz_aceptadas": sum(informe.ordenes_ui_ok.values()),
		"total_directas": sum(informe.ordenes_directas.values()), "total_directas_aceptadas": sum(informe.ordenes_directas_ok.values()),
		"secciones_abiertas": len(informe.secciones), "pantallas_distintas": len(informe.paneles), "dialogos_distintos": len(informe.dialogos),
		"acciones_vistas": len(informe.acciones_vistas), "acciones_pulsadas": len(informe.acciones_pulsadas),
		"acciones_sin_pulsar": sorted(informe.acciones_vistas - set(informe.acciones_pulsadas)),
		"por_mod": por_mod,
		"sonidos_de_mod_que_han_sonado": sorted(usados.get("_sonidos_mod", set()) & set(informe.sonidos)),
		"sonidos_de_mod": len(usados.get("_sonidos_mod", set())),
		"momentos_de_mod_que_han_sonado": sorted(usados.get("_momentos_mod", set()) & set(informe.musica)),
		"momentos_de_mod": len(usados.get("_momentos_mod", set())),
	}


def principal() -> None:
	analizador = argparse.ArgumentParser(description="Partida larga de verificación por la interfaz nativa, con Horizontes.")
	analizador.add_argument("etapas", nargs="*", default=[])
	analizador.add_argument("--turnos", type=int, default=2000)
	analizador.add_argument("--turnos-avanzados", type=int, default=500)
	analizador.add_argument("--turnos-escenario", type=int, default=50)
	analizador.add_argument("--semilla", type=int, default=0)
	analizador.add_argument("--salida", default="")
	analizador.add_argument("--guerra", action="store_true")
	analizador.add_argument("--partidas", default="", help="Carpeta de partidas de otra ejecución, para la etapa «continuar».")
	analizador.add_argument("--solo-inicio", default="", help="Un único inicio avanzado, «era:semilla».")
	analizador.add_argument("--siempre", type=int, default=40, help="Cuántas órdenes de cada tipo se dan siempre por la interfaz antes de muestrear.")
	analizador.add_argument("--muestreo", type=int, default=1, help="1: todas las órdenes por la interfaz. N: pasadas las 40 primeras de cada tipo, solo las de uno de cada N turnos.")
	analizador.add_argument("--inicio", default="cosmogenesis", help="Era de inicio de la partida principal (para ensayos).")
	argumentos = analizador.parse_args()
	etapas = argumentos.etapas or ["gestion", "principal", "sin_mod", "escenarios", "avanzados", "editor"]
	semilla = argumentos.semilla or random.SystemRandom().randrange(1, 2 ** 31)
	logging.basicConfig(level=logging.CRITICAL)
	for manejador in logging.getLogger().handlers:
		manejador.setLevel(logging.CRITICAL)
	informe = Informe()
	logging.getLogger().addHandler(CapturaRegistro(informe))
	inicio = time.perf_counter()
	print(f"Carpeta de datos temporal: creada. Semilla de la partida principal: {semilla}. Etapas: {', '.join(etapas)}", flush=True)
	j = Jugador(informe, semilla)
	j.pacifica = not argumentos.guerra
	j.muestreo = max(1, argumentos.muestreo)
	j.siempre_por_ui = max(0, argumentos.siempre)
	salida = Path(argumentos.salida) if argumentos.salida else None

	def volcar() -> None:
		if salida is not None:
			dato = informe.a_json()
			dato["resumen"] = resumen(j)
			dato["semilla_principal"] = semilla
			dato["segundos"] = round(time.perf_counter() - inicio)
			dato["etapas"] = etapas
			salida.write_text(json.dumps(dato, ensure_ascii=False, indent="\t", default=str), encoding="utf-8")

	j.al_terminar_partida = volcar
	try:
		if "gestion" in etapas:
			etapa_gestion(j)
		else:
			# Sin la etapa de gestión, los mods se activan directamente.
			j.sesion.cfg.poner("mods.desactivados", [])
			j.sesion.recargar_contenido()
			j.reiniciar()
		volcar()
		for nombre, funcion in (("principal", lambda: etapa_principal(j, argumentos.turnos, semilla, argumentos.inicio)), ("continuar", lambda: etapa_continuar(j, argumentos.turnos, argumentos.partidas)), ("sin_mod", lambda: etapa_sin_mod(j)), ("cobertura", lambda: etapa_cobertura(j, argumentos.partidas)),
				("escenarios", lambda: etapa_escenarios(j, argumentos.turnos_escenario)), ("avanzados", lambda: etapa_avanzados(j, argumentos.turnos_avanzados, argumentos.solo_inicio)), ("editor", lambda: etapa_editor(j))):
			if nombre in etapas:
				try:
					funcion()
				except Exception as error:
					informe.problema("excepción", f"etapa {nombre}", f"{type(error).__name__}: {error} | {traceback.format_exc()[-800:]}")
					try:
						j.al_menu_principal()
					except Exception:
						j.reiniciar()
				volcar()
	finally:
		volcar()
		cifras = resumen(j)
		print("\n== Resumen ==")
		print(f"Tiempo: {time.perf_counter() - inicio:.0f} s. Textos revisados: {informe.textos_revisados}. Revisiones de teclado: {informe.teclado_revisado}.")
		print(f"Órdenes del motor: {cifras['ordenes_del_motor']}. Dadas por la interfaz: {len(cifras['ordenes_por_interfaz'])} tipos ({cifras['total_por_interfaz']} órdenes, {cifras['total_por_interfaz_aceptadas']} aceptadas). "
			f"Directas al motor: {cifras['total_directas']} ({cifras['total_directas_aceptadas']} aceptadas).")
		print(f"Nunca dadas por la interfaz: {cifras['ordenes_nunca_dadas_por_interfaz']}")
		print(f"Secciones: {cifras['secciones_abiertas']}. Pantallas distintas: {cifras['pantallas_distintas']}. Diálogos distintos: {cifras['dialogos_distintos']}. "
			f"Acciones vistas: {cifras['acciones_vistas']}, pulsadas: {cifras['acciones_pulsadas']}.")
		for mod, secciones in cifras["por_mod"].items():
			medibles = [(f["usados"], f["total"]) for f in secciones.values() if f["medible"]]
			print(f"Mod {mod}: {sum(u for u, _t in medibles)} de {sum(t for _u, t in medibles)} elementos medibles usados en partida. " + ", ".join(f"{sec} {f['usados']}/{f['total']}" for sec, f in sorted(secciones.items())))
		print(f"Problemas distintos: {len(informe.problemas)}")
		por_clase = Counter(f["clase"] for f in informe.problemas.values())
		print("  " + ", ".join(f"{clase}: {n}" for clase, n in por_clase.most_common()))
		print("Órdenes directas más frecuentes y su motivo:")
		for motivo, veces in informe.motivos_directa.most_common(25):
			print(f"  {veces:6d}  {motivo}")


if __name__ == "__main__":
	principal()
