"""Partida larga de verificación por la interfaz hablada: un robot que juega pulsando teclas.

No llama al motor para jugar: maneja la aplicación hablada (pygame en modo de pruebas, sin
ventana ni sonido) igual que una persona, inyectando teclas en sus menús, tablas y formularios.

Qué hace:

- Recorre el menú principal entero (opciones, aprender los sonidos, mods, componentes sin red,
  ayuda, acerca de) y crea la partida con el formulario de partida nueva.
- Juega turno a turno. Las decisiones las toma el piloto del núcleo (``omnigenesis.nucleo.piloto``),
  pero cada orden se intenta dar por su pantalla: se abre la sección, se elige la fila, se
  rellena el formulario y se acepta. Si la pantalla no puede expresar esa orden, se da directa
  y queda contado aparte.
- Cada cierto número de turnos, y al entrar en cada era, hace un **barrido**: guarda con F6,
  abre todas las secciones, lee tablas y detalles, ejecuta todas las acciones con valores
  variados y después carga la partida guardada desde la pantalla de partidas, comprobando que
  el estado cargado es idéntico al guardado. Los barridos son ramas: no alteran la campaña.
- Vigila todo lo que se dice: huecos ``{x}`` sin rellenar, claves internas, textos vacíos,
  español estando en inglés, y cualquier error o excepción que llegue al registro.

Uso::

	python herramientas/partida_verificacion.py campana [opciones]    # partida larga (el modo principal)
	python herramientas/partida_verificacion.py mods                  # gestor de mods con los dos mods de ejemplo
	python herramientas/partida_verificacion.py servicios             # guardado, copias, opciones, continuar y salir

Opciones de ``campana``:

- ``--turnos N`` (2500): turnos que se juegan.
- ``--semilla N``: semilla del universo y del robot; sin ella se elige una al azar y se dice.
- ``--inicio ERA`` (cosmogenesis): ``cosmogenesis`` o un inicio avanzado (``antigua`` ... ``galactica``).
- ``--rivales N`` (3), ``--mundo ID``, ``--crisis``, ``--fisica``: lo mismo que el formulario de partida nueva.
- ``--victorias a,b``: objetivos de victoria marcados en el formulario.
- ``--barrido-cada N`` (150): cada cuántos turnos hay barrido; además hay uno al entrar en cada era. Con 0 no hay ninguno.
- ``--segundos-barrido S`` (90): tiempo máximo de cada barrido (después se insiste hasta un minuto más en las órdenes sin lograr).
- ``--episodios``: una guerra dirigida por era (hasta tres), como rama que no altera la campaña.
- ``--guerra``: el piloto no busca la paz.
- ``--hundimiento``: en vez de la campaña, el episodio que provoca un retroceso de era (con ``--inicio antigua``).
- ``--hasta-ascension``: juega hasta 40 turnos después de elegir camino de trascendencia (``--turnos`` queda como tope).
- ``--medir-avance``: en cada era mide, en una rama, cuántos turnos recorre «avanzar 50» tres veces seguidas.
- ``--dificultad`` (normal).
- ``--continuar``: con ``OMNIGENESIS_DATA`` apuntando a la carpeta de otra ejecución, carga su partida más avanzada por la pantalla de partidas y sigue con ella.
- ``--guerras-reales``: con ``--episodios``, las guerras (hasta cinco, una por era) se libran en la propia campaña y dejan huella.
- ``--sin-menu``: no recorre antes el menú principal.
- ``--salida CARPETA``: dónde escribir ``informe.json`` (por defecto ``build/verificacion/<inicio>_<semilla>``).

Con ``OMNIGENESIS_DATA`` ya definida se usa esa carpeta de usuario (por ejemplo, una con mods instalados); si no, una temporal.

El informe (``informe.json``) trae: la partida (turno, eras, victorias), ``secciones`` abiertas, ``acciones`` de cada vista
(ejecutadas o no disponibles), ``ordenes`` por tipo (por pantalla o directas, aceptadas o rechazadas), ``ordenes_sin_pantalla``,
``enrutadas`` y ``motivos_directa`` (órdenes del piloto que no se pudieron dar por pantalla y por qué), ``discrepancias``
(la pantalla niega algo que el motor acepta), ``hitos`` narrados, ``sin_traducir`` y ``problemas`` (clase, texto, veces, lugar, turno, idioma).

Como módulo: ``Robot(salida, semilla)`` y sus métodos ``nueva_partida``, ``jugar``, ``barrido``, ``hacer`` (una acción concreta por
pantalla), ``insistir``, ``cobertura_dirigida``, ``episodio_guerra``, ``episodio_hundimiento``, ``rama`` e ``informe``.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import re
import secrets
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
if "OMNIGENESIS_DATA" not in os.environ:
	os.environ["OMNIGENESIS_DATA"] = tempfile.mkdtemp(prefix="omnigenesis_verificacion_")

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from omnigenesis.juego import arranque, interprete, menus  # noqa: E402
from omnigenesis.nucleo import i18n, persistencia, piloto, serial  # noqa: E402
from omnigenesis.nucleo.i18n import tr  # noqa: E402
from omnigenesis.nucleo.simulacion import Resultado  # noqa: E402
from omnigenesis.presentacion import aplicacion, nombres_claves  # noqa: E402
from omnigenesis.presentacion.sesion import Sesion  # noqa: E402
from omnigenesis.servicios import red  # noqa: E402

RE_HUECO = re.compile(r"\{[A-Za-z_]\w*\}")
RE_GENERO = re.compile(r"\[[^\]\[]*\|[^\]\[]*\]")
RE_CLAVE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
RE_ID = re.compile(r"\b(?:cue|reg|sis|gal|ase|fac|nav|mis|tra|eje|edi|hab|lin|cri|hal|dis|rut|pol|meg|dom|sec|bat|col|pro):[\w:]+")
RE_RARO = re.compile(r"\bNone\b|\bnan\b|object at 0x|Traceback|<function|<bound|\{'|\['")
PALABRAS_ES = re.compile(r"\b(el|los|las|del|que|una|para|está|están|más|también|año|años|turno|ningún|ninguna|hay|tus|puede|pueblo|aquí|según|cada|todavía|ahora|sobre|desde|hacia|entre|pero|porque|cuando|donde|quién|cuál|esta|este|estos|muy|sus|nuestro|nuestra)\b", re.IGNORECASE)
PREFERIDOS = ["replicacion", "membrana", "quimiosintesis", "fotosintesis", "heterotrofia", "nucleo", "multicelularidad", "tejidos", "sistema_nervioso",
	"cerebro", "cognicion", "socialidad", "manipulacion", "comunicacion"]


class _Catalogo(dict):
	"""Catálogo de traducciones que apunta lo que se pide y no está (solo fuera del español)."""

	fallos: dict[str, int] = {}
	cortos: dict[str, int] = {}

	def get(self, clave: Any, defecto: Any = None) -> Any:  # noqa: D102
		if clave in self:
			return self[clave]
		if isinstance(clave, str) and len(clave.split()) >= 3 and PALABRAS_ES.search(clave):
			_Catalogo.fallos[clave] = _Catalogo.fallos.get(clave, 0) + 1
		elif isinstance(clave, str) and 2 < len(clave) < 60 and clave[:1].isalpha() and (clave in _Catalogo.cortos or len(_Catalogo.cortos) < 30000):
			# Palabras sueltas: pueden ser nombres propios (no se traducen) o términos del juego sin traducir; se criban después.
			_Catalogo.cortos[clave] = _Catalogo.cortos.get(clave, 0) + 1
		return defecto


class _Captura(logging.Handler):
	"""Recoge los avisos y errores del registro del juego."""

	def __init__(self, robot: "Robot") -> None:
		super().__init__(logging.WARNING)
		self.robot = robot

	def emit(self, record: logging.LogRecord) -> None:  # noqa: D102
		try:
			texto = record.getMessage()
			if record.exc_info and record.exc_info[1] is not None:
				import traceback
				pila = traceback.format_exception(*record.exc_info)
				texto += " || " + " | ".join(linea.strip().replace(str(RAIZ), "").replace("\n", " ") for linea in pila[-3:])
			if "Ha fallado la tarea" in texto and "No se ha podido conectar" in texto:
				self.robot.contar("tareas_sin_red")
				return
			self.robot.problema("registro_" + record.levelname.lower(), texto[:600])
		except Exception:
			pass


class Robot:
	"""Jugador automático que maneja la interfaz hablada."""

	def __init__(self, salida: Path, semilla_robot: int = 1) -> None:
		self.salida = salida
		salida.mkdir(parents=True, exist_ok=True)
		self.rng = random.Random(semilla_robot)
		self.problemas: dict[tuple[str, str], dict[str, Any]] = {}
		self.lugar: list[str] = []
		self.camino: list[tuple[str, ...]] = []
		self.secciones: dict[str, int] = {}
		self.acciones: dict[str, dict[str, int]] = {}
		self.ordenes: dict[str, dict[str, int]] = {}
		self.rutas: dict[str, list[tuple[tuple[str, ...], ...]]] = {}
		self.potenciales: dict[str, list[tuple[tuple[str, ...], ...]]] = {}
		self.tipos_vistos: set[tuple[tuple[str, ...], ...]] = set()
		self.generales: dict[str, int] = {}
		self.hitos: dict[str, int] = {}
		self.enrutadas: dict[str, int] = {}
		self.motivos_directa: dict[str, int] = {}
		self.discrepancias: dict[str, int] = {}
		self.cuentas: dict[str, int] = {}
		self.eras: dict[str, int] = {}
		self.avance_50: dict[str, list[int]] = {}
		self.sucesos: list[str] = []
		self.origen = "pantalla"
		self.capturadas: list[tuple[dict[str, Any], Resultado]] = []
		self.barrido_hechas: dict[str, int] = {}
		self.limite_barrido = 0.0
		self.en_barrido = False
		self.teclas = 0
		self.inicio = time.time()
		self.sesion = Sesion(pruebas=True, carpeta_config=Path(os.environ["OMNIGENESIS_DATA"]) / "config")
		logging.getLogger().addHandler(_Captura(self))
		self._parchear()
		self.app = arranque.preparar(self.sesion, pruebas=True)
		self.revisar()

	# --- Trampas de observación ------------------------------------------------------------

	def _parchear(self) -> None:
		"""Engancha los puntos por los que pasa todo: órdenes, nombres de claves, red y programas externos."""
		original = self.sesion.ordenar

		def ordenar(orden: dict[str, Any]) -> tuple[bool, str, Resultado]:
			ok, texto, resultado = original(orden)
			tipo = str(orden.get("tipo", ""))
			cuenta = self.ordenes.setdefault(tipo, {"pantalla_ok": 0, "pantalla_no": 0, "directa_ok": 0, "directa_no": 0})
			cuenta[f"{self.origen}_{'ok' if ok else 'no'}"] += 1
			self.capturadas.append((dict(orden), resultado))
			self.comprobar(texto, f"respuesta a la orden {tipo}")
			if not texto.strip():
				self.problema("vacio", f"respuesta vacía a la orden {tipo}")
			if self.origen == "pantalla" and self.camino and all(paso[0] in ("seccion", "accion") for paso in self.camino) and self.camino[0][0] == "seccion":
				rutas = self.rutas.setdefault(tipo, [])
				camino = tuple(self.camino)
				if camino not in rutas:
					rutas.append(camino)
			return ok, texto, resultado

		self.sesion.ordenar = ordenar  # type: ignore[method-assign]
		legible_original = nombres_claves.legible

		def legible(clave: str) -> str:
			texto = legible_original(clave)
			clave = str(clave)
			if clave and clave not in nombres_claves.NOMBRES and ":" not in clave and texto == clave.replace("_", " ") and "_" in clave:
				self.problema("clave_sin_nombre", clave)
			return texto

		nombres_claves.legible = legible  # type: ignore[assignment]

		def sin_red(url: str, desde: int = 0) -> Any:
			self.contar("intentos_de_red")
			raise OSError("sin conexión (verificación)")

		red.abrir_red = sin_red  # type: ignore[assignment]
		os.startfile = lambda ruta, *a: self.contar("abrir_url")  # type: ignore[attr-defined]
		import subprocess
		aplicacion.subprocess = type("SinProcesos", (), {"Popen": staticmethod(lambda *a, **k: self.contar("abrir_editor"))})  # type: ignore[attr-defined]
		del subprocess

	def contar(self, clave: str, n: int = 1) -> None:
		"""Suma a un contador del informe."""
		self.cuentas[clave] = self.cuentas.get(clave, 0) + n

	def problema(self, clase: str, texto: str) -> None:
		"""Apunta un problema, sin repetirlo."""
		# Los que nacen de una palabra suelta (una clave, un hueco) se agrupan por ella, no por la frase donde salió.
		clave = (clase, texto.split(" en: ")[0] if " en: " in texto and clase in ("clave_interna", "identificador_interno", "hueco", "genero_sin_resolver") else texto[:160])
		ficha = self.problemas.get(clave)
		if ficha is None:
			partida = self.sesion.partida if hasattr(self, "sesion") else None
			self.problemas[clave] = {"clase": clase, "texto": texto, "veces": 1, "lugar": " > ".join(self.lugar[-5:]), "idioma": i18n.codigo(),
				"turno": partida.turno if partida else -1, "era": partida.era_mundo if partida else ""}
		else:
			ficha["veces"] += 1

	def comprobar(self, texto: Any, donde: str = "") -> None:
		"""Revisa un texto que el jugador puede oír."""
		if not isinstance(texto, str):
			self.problema("no_texto", f"{donde}: {texto!r}"[:200])
			return
		for hueco in RE_HUECO.findall(texto):
			self.problema("hueco", f"{hueco} en: {texto[:200]}")
		for marca in RE_GENERO.findall(texto):
			self.problema("genero_sin_resolver", f"{marca} en: {texto[:200]}")
		de_archivos = any(marca in texto for marca in (".ogg", ".wav", ".flac", ".html", ".omni", "://", ":\\", "kenney", "Pack "))
		for clave in RE_CLAVE.findall(texto):
			if not de_archivos and not clave.startswith(("autoguardado", "partida_", "mi_partida", "prueba_", "copia_")):
				self.problema("clave_interna", f"{clave} en: {texto[:160]}")
		if "copia de seguridad" in texto and ("recuperado" in texto or "dañado" in texto):
			self.contar("aviso_copia")
		if tr("Identificador de {nombre}: {id}.", nombre="", id="").split(":")[0].strip() not in texto:
			for clave in RE_ID.findall(texto):
				self.problema("identificador_interno", f"{clave} en: {texto[:160]}")
		raro = RE_RARO.search(texto)
		if raro and not (raro.group(0) == "None" and i18n.codigo() != "es"):
			self.problema("texto_raro", texto[:240])
		if i18n.codigo() != "es" and not self.cambiando_idioma:
			halladas = {p.lower() for p in PALABRAS_ES.findall(texto)}
			if len(halladas) >= 2:
				primera = min(texto.lower().find(palabra) for palabra in halladas)
				self.problema("espanol_en_otro_idioma", f"[{', '.join(sorted(halladas))}] ...{texto[max(0, primera - 60):primera + 200]}")

	def revisar(self) -> None:
		"""Revisa lo dicho desde la última vez y vacía el cuaderno de la voz muda."""
		dicho = self.app.voz.dicho
		if dicho:
			for texto in dicho:
				self.comprobar(texto, "dicho")
			self.contar("frases_dichas", len(dicho))
			del dicho[:]
		textos = i18n._estado.get("textos")
		if i18n.codigo() != "es" and not isinstance(textos, _Catalogo):
			i18n._estado["textos"] = _Catalogo(textos or {})

	# --- Teclas y pila --------------------------------------------------------------------------

	def tecla(self, codigo: int, mod: int = 0, unicode: str = "") -> None:
		"""Pulsa una tecla."""
		self.teclas += 1
		self.app.inyectar(codigo, mod, unicode)
		if self.teclas % 50 == 0:
			self.revisar()

	def cima(self) -> Any:
		"""Pantalla de arriba."""
		return self.app.cima()

	def bombear(self, segundos: float = 0.1, pasos: int = 1) -> None:
		"""Deja pasar el tiempo de la aplicación."""
		for _ in range(pasos):
			self.app.paso(segundos)

	def leer_dialogos(self) -> None:
		"""Escucha enteras las escenas narradas que hayan quedado arriba."""
		guarda = 0
		while isinstance(self.cima(), menus.Dialogo) and guarda < 200:
			dialogo = self.cima()
			for linea in dialogo.lineas:
				if len(linea) > 2 and linea[2]:
					self.hitos[linea[2]] = self.hitos.get(linea[2], 0) + 1
				self.comprobar(self.sesion.texto_narracion(linea[1]), "narración")
			self.contar("narraciones")
			if guarda == 0 and self.rng.random() < 0.2:
				self.tecla(pygame.K_F1)
				self.tecla(pygame.K_UP)
			self.tecla(pygame.K_RETURN)
			guarda += 1

	def cerrar_hasta(self, nivel: int) -> None:
		"""Vuelve atrás con las teclas hasta dejar la pila en ``nivel`` pantallas."""
		guarda = 0
		while len(self.app.pila) > nivel and guarda < 60:
			guarda += 1
			cima = self.cima()
			antes = len(self.app.pila)
			if isinstance(cima, interprete.Espera):
				self._esperar_tarea()
			elif isinstance(cima, interprete.Automatica):
				self.tecla(pygame.K_SPACE)
			else:
				self.tecla(pygame.K_ESCAPE)
			if len(self.app.pila) >= antes and self.cima() is cima:
				if isinstance(cima, menus.Dialogo):
					continue
				# Una pantalla de la que no se sale con Escape: se apunta y se quita a mano.
				self.problema("sin_salida", f"{type(cima).__name__}: {getattr(cima, 'titulo', '')}")
				self.app.pila.remove(cima)
		self.revisar()

	def _esperar_tarea(self) -> None:
		"""Espera a que termine un trabajo en segundo plano."""
		espera = self.cima()
		limite = time.time() + 30
		self.tecla(pygame.K_SPACE)
		while espera in self.app.pila and time.time() < limite:
			self.bombear(0.05)
			time.sleep(0.01)
		if espera in self.app.pila:
			self.problema("tarea_colgada", str(getattr(espera.tarea, "titulo", "")))
			self.tecla(pygame.K_ESCAPE)
			self.app.pila.remove(espera)

	def elegir(self, menu: Any, indice: int) -> None:
		"""Lleva el cursor de un menú o una tabla a una posición, con las teclas."""
		total = len(menu.filas) if isinstance(menu, menus.Tabla) else len(menu.opciones)
		if total == 0:
			return
		indice = max(0, min(indice, total - 1))
		if indice > 40:
			# Las listas largas se recorren con Fin y flecha arriba cuando queda cerca; si no, de un salto.
			if total - 1 - indice <= 40:
				self.tecla(pygame.K_END)
				for _ in range(total - 1 - indice):
					self.tecla(pygame.K_UP)
			else:
				menu.i = indice
				self.tecla(pygame.K_PERIOD)
			return
		self.tecla(pygame.K_HOME)
		for _ in range(indice):
			self.tecla(pygame.K_DOWN)

	def buscar(self, menu: Any, texto: str, exacto: bool = False) -> int:
		"""Posición de la opción cuyo texto empieza por ``texto``, o -1."""
		for indice, opcion in enumerate(menu.opciones):
			actual = opcion.texto
			if actual == texto or (not exacto and actual.startswith(texto)):
				return indice
		return -1

	def escoger(self, texto: str, exacto: bool = False) -> bool:
		"""En el menú de arriba, va a la opción con ese texto y pulsa Intro."""
		menu = self.cima()
		if not isinstance(menu, menus.Menu):
			return False
		indice = self.buscar(menu, texto, exacto)
		if indice < 0:
			return False
		self.elegir(menu, indice)
		self.tecla(pygame.K_RETURN)
		return True

	# --- Visita genérica de pantallas -------------------------------------------------------------

	def peligrosas(self) -> set[str]:
		"""Opciones que la visita genérica no pulsa (cambian de partida, cierran o hacen pasar el tiempo)."""
		return {tr(t) for t in ("Volver al menú principal", "Salir", "Cargar otra partida", "Seguir jugando", "Pasar al turno siguiente", "Avanzar varios turnos",
			"Avance automático", "Restablecer todas las opciones", "Menú de la partida", "Partida nueva", "Cargar partida", "Volver", "Guardar la partida",
			"Guardar", "Guardar con otro nombre", "Cargar", "Borrar")}

	def sin_tiempo(self) -> bool:
		"""¿Se ha agotado el tiempo del barrido en curso?"""
		return bool(self.limite_barrido) and time.time() > self.limite_barrido

	def titulos_de_secciones(self) -> dict[str, str]:
		"""Título -> clave de las secciones disponibles ahora."""
		try:
			return {entrada.titulo: entrada.clave for entrada in aplicacion.secciones(self.sesion)}
		except Exception:
			return {}

	def visitar(self, prof: int = 0) -> None:
		"""Atiende la pantalla de arriba según su clase."""
		cima = self.cima()
		if cima is None or prof > 7:
			return
		if isinstance(cima, menus.Dialogo):
			self.leer_dialogos()
			if self.cima() is not cima:
				self.visitar(prof)
		elif isinstance(cima, menus.Lector):
			self._visitar_lector(cima)
		elif isinstance(cima, menus.EntradaTexto):
			self.tecla(pygame.K_F1)
			self.tecla(pygame.K_ESCAPE)
		elif isinstance(cima, interprete.Espera):
			nivel = len(self.app.pila) - 1
			self._esperar_tarea()
			if len(self.app.pila) > nivel:
				self.visitar(prof + 1)
		elif isinstance(cima, interprete.Automatica):
			self.tecla(pygame.K_SPACE)
		elif isinstance(cima, interprete.PantallaVista):
			self._visitar_vista(cima, prof)
		elif isinstance(cima, menus.Tabla):
			self._visitar_tabla_simple(cima)
		elif isinstance(cima, menus.Formulario):
			self._visitar_formulario(cima, prof)
		elif isinstance(cima, menus.Menu):
			self._visitar_menu(cima, prof)

	def _visitar_lector(self, lector: Any) -> None:
		self.comprobar(lector.titulo, "título de documento")
		for linea in lector.lineas:
			self.comprobar(linea, "documento")
		self.contar("documentos")
		self.tecla(pygame.K_F1)
		for _ in range(min(3, len(lector.lineas))):
			self.tecla(pygame.K_DOWN)
		self.tecla(pygame.K_END)
		self.tecla(pygame.K_DOWN)
		self.tecla(pygame.K_UP)
		self.tecla(pygame.K_a, pygame.KMOD_CTRL)
		self.tecla(pygame.K_ESCAPE)

	def _visitar_tabla_simple(self, tabla: Any) -> None:
		self.tecla(pygame.K_F1)
		self.tecla(pygame.K_DOWN)
		self.tecla(pygame.K_SPACE)
		self.tecla(pygame.K_ESCAPE)

	def _es_confirmacion(self, pantalla: Any) -> bool:
		return isinstance(pantalla, menus.Menu) and not isinstance(pantalla, menus.Formulario) and not pantalla.escapable and pygame.K_ESCAPE in pantalla.teclas \
			and len(pantalla.opciones) == 2

	def _confirmar(self, si: bool = True) -> None:
		"""Responde a una pregunta de sí o no."""
		pregunta = self.cima()
		self.comprobar(pregunta.titulo, "pregunta")
		self.tecla(pygame.K_F1)
		self.contar("confirmaciones")
		if si:
			self.tecla(pygame.K_DOWN)
			self.tecla(pygame.K_RETURN)
		else:
			self.tecla(pygame.K_RETURN)

	def _visitar_menu(self, menu: Any, prof: int) -> None:
		if self._es_confirmacion(menu):
			self._confirmar(self.rng.random() < 0.8)
			self.leer_dialogos()
			return
		nivel = len(self.app.pila)
		self.comprobar(menu.titulo, "título de menú")
		peligrosas = self.peligrosas()
		secciones = self.titulos_de_secciones()
		indice = 0
		while indice < len(menu.opciones) and menu in self.app.pila and not self.sin_tiempo():
			self.elegir(menu, indice)
			opcion = menu.opciones[menu.i]
			texto = opcion.texto
			indice += 1
			self.comprobar(texto, "opción de menú")
			if not texto.strip():
				self.problema("vacio", f"opción vacía en el menú «{menu.titulo}»")
			self.tecla(pygame.K_F1)
			if not opcion.ayuda and texto != tr("Volver") and opcion.accion is not None and prof <= 1:
				self.problema("sin_ayuda", f"«{texto}» en «{menu.titulo[:60]}»")
			if texto in peligrosas or opcion.accion is None:
				continue
			titulo = next((t for t in secciones if texto == t or texto.startswith(t + ":")), "")
			if titulo:
				clave = secciones[titulo]
				self.secciones[clave] = self.secciones.get(clave, 0) + 1
				self.camino = [("seccion", clave)]
			elif prof == 0 or not self.camino:
				self.camino = [("opcion", texto)]
			else:
				self.camino = self.camino + [("opcion", texto)]
			self.generales[texto.split(":")[0][:60]] = self.generales.get(texto.split(":")[0][:60], 0) + 1
			self.lugar.append(texto[:50])
			guardado = list(self.camino)
			self.tecla(pygame.K_RETURN)
			if self.cima() is not menu:
				self.visitar(prof + 1)
			self.cerrar_hasta(nivel)
			self.camino = guardado[:-1]
			self.lugar.pop()

	def _es_de_opciones(self, formulario: Any) -> bool:
		return bool(formulario.campos) and all("." in campo.clave for campo in formulario.campos)

	def _visitar_formulario(self, formulario: Any, prof: int, valores: dict[str, Any] | None = None, aceptar: bool = True) -> None:
		"""Recorre un formulario: lee cada campo, lo cambia y acepta."""
		self.comprobar(formulario.titulo, "título de formulario")
		de_opciones = self._es_de_opciones(formulario)
		for indice, campo in enumerate(formulario.campos):
			if formulario not in self.app.pila:
				return
			self.elegir(formulario, indice)
			self.comprobar(formulario.opciones[formulario.i].texto, "campo")
			if not campo.etiqueta.strip():
				self.problema("vacio", f"campo sin etiqueta ({campo.clave}) en «{formulario.titulo}»")
			self.tecla(pygame.K_F1)
			if not campo.ayuda and de_opciones:
				self.problema("sin_ayuda", f"opción «{campo.etiqueta}»")
			if campo.tipo in ("opcion", "multiple"):
				lista = formulario._lista(campo)
				for valor, texto in lista:
					self.comprobar(texto, f"opción del campo {campo.clave}")
					if campo.detalle is not None and self.rng.random() < 0.15:
						try:
							self.comprobar(campo.detalle(valor, formulario.valores), f"detalle del campo {campo.clave}")
						except Exception as error:
							self.problema("excepcion", f"detalle del campo {campo.clave}: {error!r}")
			if de_opciones:
				self._tocar_opcion(formulario, campo)
				continue
			if valores is not None and campo.clave in valores:
				self._poner(formulario, campo, valores[campo.clave])
			elif valores is None and (self.variando or (campo.tipo == "texto" and campo.obligatorio and not formulario.valores[campo.clave])):
				self._variar(formulario, campo)
		if formulario not in self.app.pila:
			return
		previa = self.buscar(formulario, tr("Oír qué pasará"), True)
		if previa >= 0:
			self.elegir(formulario, previa)
			self.tecla(pygame.K_RETURN)
		if not aceptar or de_opciones:
			self.cerrar_hasta(self.app.pila.index(formulario))
			return
		nivel = self.app.pila.index(formulario)
		self.elegir(formulario, len(formulario.opciones) - 2)
		self.tecla(pygame.K_RETURN)
		if self._es_confirmacion(self.cima()):
			self._confirmar(True)
		self.leer_dialogos()
		if formulario in self.app.pila:
			# No se ha aceptado (falta algo o la orden no vale): se deja.
			self.cerrar_hasta(nivel)
		elif len(self.app.pila) > nivel and self.cima() is not None and prof < 6:
			# Lo que el formulario abre al aceptarse.
			cima = self.cima()
			if isinstance(cima, (menus.Lector, menus.Dialogo, interprete.Espera)) or self._es_confirmacion(cima):
				self.visitar(prof + 1)

	def _tocar_opcion(self, formulario: Any, campo: Any) -> None:
		"""En las opciones del juego: cambia el valor y lo devuelve a como estaba."""
		if campo.clave in ("general.idioma", "general.interfaz", "voz.motor", "sonido.dispositivo", "registro.nivel"):
			return
		antes = formulario.valores[campo.clave]
		if campo.tipo in ("opcion", "si_no", "entero", "decimal"):
			self.tecla(pygame.K_RIGHT)
			self.tecla(pygame.K_LEFT)
			if formulario.valores[campo.clave] != antes:
				# En un extremo, derecha no hace nada y la izquierda sí: se deshace.
				self.tecla(pygame.K_RIGHT)
			if formulario.valores[campo.clave] != antes:
				self.problema("opcion_no_vuelve", campo.clave)
				formulario.valores[campo.clave] = antes
				self.sesion.cfg.poner(campo.clave, antes)
			self.contar("opciones_tocadas")

	def _variar(self, formulario: Any, campo: Any) -> None:
		"""Cambia un campo con las teclas, con un valor al azar."""
		if campo.tipo == "opcion":
			lista = formulario._lista(campo)
			if not lista:
				self.tecla(pygame.K_RETURN)
				return
			if self.rng.random() < 0.3:
				self.tecla(pygame.K_RETURN)
				if isinstance(self.cima(), menus.Menu) and self.cima() is not formulario:
					submenu = self.cima()
					self.elegir(submenu, self.rng.randrange(len(lista)))
					self.tecla(pygame.K_F1)
					self.tecla(pygame.K_RETURN)
			else:
				for _ in range(self.rng.randrange(min(len(lista), 6))):
					self.tecla(pygame.K_RIGHT)
		elif campo.tipo == "multiple":
			lista = formulario._lista(campo)
			self.tecla(pygame.K_RETURN)
			submenu = self.cima()
			if isinstance(submenu, menus.Menu) and submenu is not formulario:
				for _ in range(min(len(lista), self.rng.randrange(1, 3))):
					self.elegir(submenu, self.rng.randrange(len(lista)))
					self.tecla(pygame.K_F1)
					self.tecla(pygame.K_RETURN)
				self.tecla(pygame.K_ESCAPE)
		elif campo.tipo == "si_no":
			if self.rng.random() < 0.5:
				self.tecla(pygame.K_RIGHT)
		elif campo.tipo in ("entero", "decimal"):
			azar = self.rng.random()
			if azar < 0.5:
				for _ in range(self.rng.randrange(4)):
					self.tecla(pygame.K_RIGHT)
			elif azar < 0.7:
				self.tecla(pygame.K_LEFT)
			elif azar < 0.85:
				self.tecla(pygame.K_RIGHT, pygame.KMOD_CTRL)
			else:
				self._escribir_en_campo(str(self.rng.choice([1, 2, 5, 10, 50])))
		else:
			if not formulario.valores[campo.clave] or self.rng.random() < 0.3:
				self.tecla(pygame.K_RETURN)
				entrada = self.cima()
				if isinstance(entrada, menus.EntradaTexto):
					self.tecla(pygame.K_F1)
					if entrada.propuestas() and self.rng.random() < 0.7:
						self.tecla(pygame.K_TAB)
					else:
						self.tecla(pygame.K_DELETE)
						self.app.escribir("Prueba " + str(self.rng.randrange(1000)))
						self.tecla(pygame.K_BACKSPACE)
					self.tecla(pygame.K_RETURN)

	def _escribir_en_campo(self, texto: str) -> None:
		"""Abre el campo de arriba para escribir, teclea y acepta."""
		self.tecla(pygame.K_RETURN)
		entrada = self.cima()
		if isinstance(entrada, menus.EntradaTexto):
			self.tecla(pygame.K_DELETE)
			self.app.escribir(texto)
			self.tecla(pygame.K_RETURN)

	def _poner(self, formulario: Any, campo: Any, valor: Any) -> bool:
		"""Deja un campo con un valor concreto usando las teclas. Devuelve si lo ha conseguido."""
		if formulario.valores.get(campo.clave) == valor:
			return True
		if campo.tipo == "opcion":
			lista = [v for v, _t in formulario._lista(campo)]
			if valor not in lista:
				return False
			if len(lista) > 12:
				self.tecla(pygame.K_RETURN)
				submenu = self.cima()
				if isinstance(submenu, menus.Menu) and submenu is not formulario:
					self.elegir(submenu, lista.index(valor))
					self.tecla(pygame.K_RETURN)
			else:
				for _ in range(len(lista)):
					if formulario.valores[campo.clave] == valor:
						break
					self.tecla(pygame.K_RIGHT)
		elif campo.tipo == "si_no":
			self.tecla(pygame.K_RIGHT)
		elif campo.tipo == "multiple":
			lista = [v for v, _t in formulario._lista(campo)]
			deseados = list(valor or [])
			if any(v not in lista for v in deseados):
				return False
			self.tecla(pygame.K_RETURN)
			submenu = self.cima()
			if isinstance(submenu, menus.Menu) and submenu is not formulario:
				for indice, candidato in enumerate(lista):
					if (candidato in deseados) != (candidato in formulario.valores[campo.clave]):
						self.elegir(submenu, indice)
						self.tecla(pygame.K_RETURN)
				self.tecla(pygame.K_ESCAPE)
			return sorted(map(str, formulario.valores[campo.clave])) == sorted(map(str, deseados))
		elif campo.tipo in ("entero", "decimal"):
			self._escribir_en_campo(str(valor).replace(".", ","))
			if campo.tipo == "decimal":
				return abs(float(formulario.valores[campo.clave]) - float(valor)) < 1e-6
		else:
			self._escribir_en_campo(str(valor))
		return formulario.valores.get(campo.clave) == valor

	def _visitar_vista(self, pantalla: Any, prof: int) -> None:
		"""Recorre una tabla: lee filas y columnas, abre detalles y ejecuta sus acciones."""
		vista = pantalla.vista
		nivel = len(self.app.pila)
		self.contar("vistas_abiertas")
		self.comprobar(pantalla.titulo, "título de vista")
		for columna in pantalla.columnas:
			self.comprobar(columna, "columna")
			if not str(columna).strip():
				self.problema("vacio", f"columna sin nombre en la vista {vista.clave}")
		self.tecla(pygame.K_F1)
		if vista.resumen is not None:
			try:
				self.comprobar(vista.resumen(), f"resumen de {vista.clave}")
			except Exception as error:
				self.problema("excepcion", f"resumen de {vista.clave}: {error!r}")
		for identificador, celdas in pantalla.filas[:80]:
			for celda in celdas:
				self.comprobar(str(celda), f"celda de {vista.clave}")
			if not str(celdas[0] if celdas else "").strip():
				self.problema("vacio", f"fila sin nombre ({identificador}) en la vista {vista.clave}")
		self._acciones_generales(pantalla, prof, nivel)
		if pantalla not in self.app.pila:
			return
		total = len(pantalla.filas)
		elegidas = sorted({0, total - 1, self.rng.randrange(total)}) if total else []
		for fila in elegidas:
			if pantalla not in self.app.pila or self.sin_tiempo():
				break
			if fila >= len(pantalla.filas):
				break
			self.elegir(pantalla, fila)
			self.tecla(pygame.K_SPACE)
			for _ in range(len(pantalla.columnas)):
				self.tecla(pygame.K_RIGHT)
			for _ in range(len(pantalla.columnas)):
				self.tecla(pygame.K_LEFT)
			self.tecla(pygame.K_2, pygame.KMOD_CTRL)
			if vista.detalle is not None:
				self.tecla(pygame.K_TAB)
				if isinstance(self.cima(), menus.Lector):
					self._visitar_lector(self.cima())
				self.cerrar_hasta(nivel)
			self._acciones_de_fila(pantalla, prof, fila, nivel)
		if pantalla in self.app.pila and total and posicion_valida(pantalla):
			# Filtro: se escribe parte de un nombre y se quita.
			if self.rng.random() < 0.15:
				self.tecla(pygame.K_F3)
				if isinstance(self.cima(), menus.EntradaTexto):
					self.app.escribir(str(pantalla.filas[0][1][0])[:3])
					self.tecla(pygame.K_RETURN)
					self.tecla(pygame.K_F3)
					if isinstance(self.cima(), menus.EntradaTexto):
						self.tecla(pygame.K_DELETE)
						self.tecla(pygame.K_RETURN)
				self.cerrar_hasta(nivel)
		if total == 0 and pantalla in self.app.pila:
			for accion in vista.acciones:
				if accion.necesita_fila:
					self._apuntar_potencial(vista, accion, None)
			self.comprobar(pantalla.vacia, f"vista vacía {vista.clave}")
			self.tecla(pygame.K_RETURN)
			self.cerrar_hasta(nivel)

	def _clave_accion(self, vista: Any, accion: Any) -> str:
		# El explorador del universo tiene una vista por lugar («explorador:gal:0»): para la cobertura es una sola.
		clave = re.sub(r"^ciencia_(?!arbol$|panorama$).+", "ciencia_de_una_era", vista.clave.split(":")[0])
		return f"{clave}/{accion.clave}"

	def _apuntar_accion(self, vista: Any, accion: Any, que: str) -> None:
		ficha = self.acciones.setdefault(self._clave_accion(vista, accion), {"ejecutada": 0, "no_disponible": 0, "etiqueta": accion.etiqueta})  # type: ignore[dict-item]
		ficha[que] += 1

	def _apuntar_potencial(self, vista: Any, accion: Any, identificador: str | None) -> None:
		"""Apunta qué orden daría esta acción (sin darla), para saber por dónde se llega a cada orden."""
		if accion.orden is None or not self.camino or self.camino[0][0] != "seccion" or not all(paso[0] in ("seccion", "accion") for paso in self.camino):
			return
		camino = tuple(self.camino) + (("accion", vista.clave, accion.clave),)
		if camino in self.tipos_vistos:
			return
		self.tipos_vistos.add(camino)
		try:
			valores, _motivo = self._valores_de(accion, identificador, {"tipo": "?"}, True)
			tipo = str(accion.orden(identificador, dict(valores or {})).get("tipo", ""))
		except Exception:
			try:
				# Sin una fila de verdad (tabla vacía) los campos no se pueden calcular: casi siempre basta con pedir la orden a secas.
				tipo = str(accion.orden(identificador or "", {}).get("tipo", ""))
			except Exception:
				self.tipos_vistos.discard(camino)
				return
		if tipo:
			lista = self.potenciales.setdefault(tipo, [])
			if camino not in lista:
				lista.append(camino)

	def _quiere(self, vista: Any, accion: Any) -> bool:
		"""¿Toca ejecutar esta acción en este barrido? Una vez por barrido cada una, y con preferencia las menos vistas."""
		clave = self._clave_accion(vista, accion)
		if accion.clave in ("cargar", "borrar") and vista.clave == "partidas":
			return False
		if self.barrido_hechas.get(clave, 0) >= (2 if self.en_barrido else 1):
			return False
		return True

	def _acciones_de_fila(self, pantalla: Any, prof: int, fila: int, nivel: int) -> None:
		vista = pantalla.vista
		for accion in vista.acciones:
			if pantalla not in self.app.pila or self.sin_tiempo() or not pantalla.filas:
				return
			if not accion.necesita_fila:
				continue
			self.comprobar(accion.etiqueta, "acción")
			self.comprobar(accion.ayuda, "ayuda de acción")
			if not accion.ayuda:
				self.problema("sin_ayuda", f"acción «{accion.etiqueta}» de la vista {vista.clave}")
			self._apuntar_potencial(vista, accion, pantalla.filas[min(fila, len(pantalla.filas) - 1)][0])
			if not self._quiere(vista, accion):
				continue
			self.elegir(pantalla, min(fila, len(pantalla.filas) - 1))
			identificador = pantalla.identificador()
			try:
				motivo = accion.disponible(identificador) if accion.disponible else ""
			except Exception as error:
				self.problema("excepcion", f"disponible de {self._clave_accion(vista, accion)}: {error!r}")
				continue
			self._camino_previo = list(self.camino)
			self.camino = self.camino + [("accion", vista.clave, accion.clave)]
			self.tecla(pygame.K_RETURN)
			menu = self.cima()
			if menu is not pantalla and isinstance(menu, menus.Menu) and not isinstance(menu, menus.Formulario) and len(self.app.pila) == nivel + 1 \
					and self.buscar(menu, accion.etiqueta, True) >= 0:
				self.elegir(menu, self.buscar(menu, accion.etiqueta, True))
				self.tecla(pygame.K_F1)
				self.tecla(pygame.K_RETURN)
			self._tras_accion(pantalla, vista, accion, motivo, prof, nivel)

	def _acciones_generales(self, pantalla: Any, prof: int, nivel: int) -> None:
		vista = pantalla.vista
		for accion in vista.acciones:
			if pantalla not in self.app.pila or self.sin_tiempo():
				return
			if accion.necesita_fila:
				continue
			self.comprobar(accion.etiqueta, "acción")
			if not accion.ayuda:
				self.problema("sin_ayuda", f"acción «{accion.etiqueta}» de la vista {vista.clave}")
			self._apuntar_potencial(vista, accion, None)
			if not self._quiere(vista, accion):
				continue
			try:
				motivo = accion.disponible(None) if accion.disponible else ""
			except Exception as error:
				self.problema("excepcion", f"disponible de {self._clave_accion(vista, accion)}: {error!r}")
				continue
			self.tecla(pygame.K_n, 0, "n")
			menu = self.cima()
			if menu is pantalla or not isinstance(menu, menus.Menu):
				self.problema("sin_menu_general", f"vista {vista.clave}")
				return
			indice = self.buscar(menu, accion.etiqueta, True)
			if indice < 0:
				self.cerrar_hasta(nivel)
				continue
			self.elegir(menu, indice)
			self.tecla(pygame.K_F1)
			self._camino_previo = list(self.camino)
			self.camino = self.camino + [("accion", vista.clave, accion.clave)]
			self.tecla(pygame.K_RETURN)
			self._tras_accion(pantalla, vista, accion, motivo, prof, nivel)

	def _tras_accion(self, pantalla: Any, vista: Any, accion: Any, motivo: str, prof: int, nivel: int) -> None:
		"""Atiende lo que abre una acción recién elegida y vuelve a la tabla."""
		clave = self._clave_accion(vista, accion)
		guardado = list(self._camino_previo)
		if motivo:
			self.comprobar(motivo, f"motivo de {clave}")
			self._apuntar_accion(vista, accion, "no_disponible")
			self.camino = guardado
		else:
			self._apuntar_accion(vista, accion, "ejecutada")
			self.barrido_hechas[clave] = self.barrido_hechas.get(clave, 0) + 1
			# La primera vez de cada barrido se aceptan los valores de serie del formulario; la segunda se varían.
			self.variando = self.barrido_hechas[clave] % 2 == 0
			self.lugar.append(clave)
			cima = self.cima()
			if cima is not pantalla and cima is not None and len(self.app.pila) > nivel:
				if self._es_confirmacion(cima):
					self._confirmar(True)
					self.leer_dialogos()
					if len(self.app.pila) > nivel:
						self.visitar(prof + 1)
				else:
					self.visitar(prof + 1)
			self.camino = guardado
			self.lugar.pop()
			self.variando = True
		self.cerrar_hasta(nivel)
		if pantalla in self.app.pila and self.cima() is pantalla:
			pantalla.refrescar()

	# --- Navegación dirigida -----------------------------------------------------------------------

	def nivel_centro(self) -> int:
		"""Tamaño de la pila cuando arriba está el centro de mando."""
		return 2

	def al_centro(self) -> None:
		"""Vuelve al centro de mando."""
		self.leer_dialogos()
		self.cerrar_hasta(self.nivel_centro())
		self.leer_dialogos()

	def abrir_seccion(self, clave: str) -> bool:
		"""Abre una sección desde el centro de mando, entrando en su grupo si hace falta."""
		self.al_centro()
		centro = self.cima()
		titulos = {c: t for t, c in self.titulos_de_secciones().items()}
		titulo = titulos.get(clave)
		if titulo is None or not isinstance(centro, menus.Menu):
			return False
		indice = next((i for i, o in enumerate(centro.opciones) if o.texto == titulo or o.texto.startswith(titulo + ":")), -1)
		if indice < 0:
			grupos = {tr(t) for _c, t, _a, _m in aplicacion.GRUPOS}
			for posicion, opcion in enumerate(list(centro.opciones)):
				if opcion.texto not in grupos:
					continue
				self.elegir(centro, posicion)
				self.tecla(pygame.K_RETURN)
				grupo = self.cima()
				if isinstance(grupo, menus.Menu) and grupo is not centro:
					dentro = next((i for i, o in enumerate(grupo.opciones) if o.texto == titulo or o.texto.startswith(titulo + ":")), -1)
					if dentro >= 0:
						self.elegir(grupo, dentro)
						self.tecla(pygame.K_RETURN)
						self.leer_dialogos()
						self.secciones[clave] = self.secciones.get(clave, 0) + 1
						return True
				self.cerrar_hasta(self.nivel_centro())
			return False
		self.elegir(centro, indice)
		self.tecla(pygame.K_RETURN)
		self.leer_dialogos()
		self.secciones[clave] = self.secciones.get(clave, 0) + 1
		return True

	def _valores_de(self, accion: Any, identificador: str | None, orden: dict[str, Any], solo_valores: bool = False) -> tuple[dict[str, Any] | None, str]:
		"""Valores de formulario con los que esta acción daría exactamente esa orden, o el motivo por el que no puede."""
		try:
			campos = list(accion.campos(identificador)) if accion.campos else []
		except Exception as error:
			return None, f"campos: {error!r}"
		valores: dict[str, Any] = {}
		for campo in campos:
			if campo.clave in orden:
				valores[campo.clave] = orden[campo.clave]
			else:
				lista = list(campo.opciones(valores) if callable(campo.opciones) else campo.opciones)
				if campo.tipo == "opcion":
					validos = [v for v, _t in lista]
					valores[campo.clave] = campo.defecto if campo.defecto in validos else (validos[0] if validos else None)
				elif campo.tipo == "multiple":
					valores[campo.clave] = list(campo.defecto or [])
				elif campo.tipo == "si_no":
					valores[campo.clave] = bool(campo.defecto)
				elif campo.tipo in ("entero", "decimal"):
					base = campo.defecto if campo.defecto is not None else (campo.minimo if campo.minimo is not None else 0)
					valores[campo.clave] = int(base) if campo.tipo == "entero" else float(base)
				else:
					valores[campo.clave] = str(campo.defecto or "")
		if solo_valores:
			return valores, ""
		try:
			prevista = accion.orden(identificador, dict(valores))
		except Exception as error:
			return None, f"orden: {error!r}"
		if _equivale(prevista, orden):
			return valores, ""
		# La pantalla puede contar de otra forma que el motor (el puesto 1 de una cola es la posición 0): se prueba un paso arriba y abajo.
		for campo in campos:
			if campo.tipo in ("entero", "decimal") and campo.clave in orden and isinstance(orden[campo.clave], (int, float)):
				for desplazado in (orden[campo.clave] + 1, orden[campo.clave] - 1):
					prueba = {**valores, campo.clave: desplazado}
					try:
						if _equivale(accion.orden(identificador, dict(prueba)), orden):
							return prueba, ""
					except Exception:
						continue
		# Segundo intento: los campos se llaman de otra forma que las claves de la orden; se prueban los valores de la orden por tipo.
		return None, "la pantalla daría otra orden"

	def dar_por_pantalla(self, orden: dict[str, Any]) -> Resultado | None:
		"""Intenta dar una orden por su pantalla. Devuelve el resultado, o ``None`` si no hay camino."""
		tipo = str(orden.get("tipo", ""))
		motivo_final = "sin camino aprendido"
		caminos = list(dict.fromkeys(self.rutas.get(tipo, []) + self.potenciales.get(tipo, [])))
		for numero, camino in enumerate(sorted(caminos, key=len)[:4]):
			resultado, motivo = self._seguir(camino, orden)
			if resultado is not None:
				return resultado
			if numero == 0:
				motivo_final = motivo
		clave = f"{tipo}: {motivo_final}"
		self.motivos_directa[clave] = self.motivos_directa.get(clave, 0) + 1
		return None

	def _seguir(self, camino: tuple[tuple[str, ...], ...], orden: dict[str, Any]) -> tuple[Resultado | None, str]:
		tipo = str(orden.get("tipo", ""))
		valores_orden = {str(v) for v in orden.values() if isinstance(v, (str, int))}
		if not self.abrir_seccion(camino[0][1]):
			return None, "la sección no está disponible"
		try:
			for numero, paso in enumerate(camino[1:]):
				ultimo = numero == len(camino) - 2
				pantalla = self.cima()
				if not isinstance(pantalla, interprete.PantallaVista) or pantalla.vista.clave != paso[1]:
					return None, "la pantalla esperada no se abre"
				vista = pantalla.vista
				accion = next((a for a in vista.acciones if a.clave == paso[2]), None)
				if accion is None:
					return None, "la acción ya no está"
				candidatas: list[str | None] = [None]
				if accion.necesita_fila:
					candidatas = [i for i, _c in pantalla.filas if str(i) in valores_orden]
					if not candidatas:
						return None, "ninguna fila corresponde a la orden"
				elegido: str | None = None
				valores: dict[str, Any] | None = {}
				motivo = ""
				if ultimo:
					if accion.orden is None:
						return None, "la acción no da órdenes"
					for candidata in candidatas:
						valores, motivo = self._valores_de(accion, candidata, orden)
						if valores is not None:
							elegido = candidata
							break
					if valores is None:
						return None, motivo
				else:
					elegido = candidatas[0]
				negado = accion.disponible(elegido) if accion.disponible else ""
				if negado:
					if ultimo:
						self.contar("pantalla_niega")
						self._negada = (tipo, negado)
					return None, f"la pantalla dice que no se puede: {negado[:80]}"
				nivel = len(self.app.pila)
				if ultimo:
					del self.capturadas[:]
				if accion.necesita_fila:
					self.elegir(pantalla, next(i for i, (ident, _c) in enumerate(pantalla.filas) if ident == elegido))
					self.tecla(pygame.K_RETURN)
				else:
					self.tecla(pygame.K_n, 0, "n")
				menu = self.cima()
				if menu is not pantalla and isinstance(menu, menus.Menu) and not isinstance(menu, menus.Formulario) and not self._es_confirmacion(menu) \
						and len(self.app.pila) == nivel + 1 and self.buscar(menu, accion.etiqueta, True) >= 0:
					self.elegir(menu, self.buscar(menu, accion.etiqueta, True))
					self.tecla(pygame.K_RETURN)
				if not ultimo:
					self.leer_dialogos()
					continue
				formulario = self.cima()
				if isinstance(formulario, menus.Formulario):
					for indice, campo in enumerate(formulario.campos):
						self.elegir(formulario, indice)
						if not self._poner(formulario, campo, (valores or {}).get(campo.clave)):
							return None, f"el campo «{campo.clave}» no admite el valor pedido"
					self.elegir(formulario, len(formulario.opciones) - 2)
					self.tecla(pygame.K_RETURN)
				if self._es_confirmacion(self.cima()):
					self._confirmar(True)
				self.leer_dialogos()
				for dada, resultado in self.capturadas:
					if _equivale(dada, orden):
						self.enrutadas[tipo] = self.enrutadas.get(tipo, 0) + 1
						return resultado, ""
				if self.capturadas:
					self.problema("orden_distinta", f"se quería {_sin_faccion(orden)} y la pantalla dio {_sin_faccion(self.capturadas[-1][0])}"[:400])
					return self.capturadas[-1][1], ""
				return None, "la pantalla no llegó a dar la orden"
			return None, "camino vacío"
		finally:
			self.al_centro()

	_negada: tuple[str, str] | None = None
	cambiando_idioma = False
	variando = True
	eras_con_guerra: set[str] = set()
	segundos_dirigidos = 60.0
	_camino_previo: list[tuple[str, ...]] = []

	def ordenar(self, orden: dict[str, Any], por_pantalla: bool = True) -> Resultado:
		"""Da una orden del piloto: por su pantalla si se puede; si no, directa (y se apunta)."""
		tipo = str(orden.get("tipo", ""))
		self.contar("ordenes_del_piloto")
		if por_pantalla:
			self._negada = None
			self.origen = "pantalla"
			try:
				resultado = self.dar_por_pantalla(orden)
			except Exception as error:
				self.problema("excepcion", f"al dar {tipo} por pantalla: {error!r}")
				resultado = None
				self.recuperar()
			if resultado is not None:
				return resultado
		self.origen = "directa"
		try:
			ok, _texto, resultado = self.sesion.ordenar(orden)
		finally:
			self.origen = "pantalla"
		if por_pantalla and self._negada is not None and ok:
			clave = f"{self._negada[0]}: la pantalla lo niega («{self._negada[1][:90]}») y el motor lo acepta"
			self.discrepancias[clave] = self.discrepancias.get(clave, 0) + 1
		return resultado

	ultimo_motivo = ""

	def hacer(self, seccion: str, pasos: list[tuple[str, Any]], valores: dict[str, Any] | None = None, confirmar: bool = True,
			variar: bool = False) -> list[tuple[dict[str, Any], Resultado]]:
		"""Hace algo concreto por las pantallas: abre la sección y encadena acciones.

		``pasos`` es una lista de ``(clave_de_accion, fila)``; la fila es un identificador, una
		función que la elige entre las filas, o ``None`` (la primera, o ninguna si la acción no la
		necesita). ``valores`` rellena el formulario de la última. Devuelve las órdenes dadas.
		"""
		self.ultimo_motivo = ""
		if not self.abrir_seccion(seccion):
			self.ultimo_motivo = "la sección no está disponible"
			return []
		del self.capturadas[:]
		self.camino = [("seccion", seccion)]
		self.lugar = [f"dirigido: {seccion} {' '.join(p[0] for p in pasos)}"]
		try:
			for numero, (clave, fila) in enumerate(pasos):
				pantalla = self.cima()
				if not isinstance(pantalla, interprete.PantallaVista):
					self.ultimo_motivo = "no hay una tabla arriba"
					return []
				vista = pantalla.vista
				accion = next((a for a in vista.acciones if a.clave == clave), None)
				if accion is None:
					self.ultimo_motivo = f"la vista {vista.clave} no tiene la acción {clave}"
					return []
				identificador: str | None = None
				if accion.necesita_fila:
					if not pantalla.filas:
						self.ultimo_motivo = f"la vista {vista.clave} está vacía"
						return []
					identificador = fila(pantalla.filas) if callable(fila) else (pantalla.filas[0][0] if fila is None else fila)
					posicion = next((i for i, (ident, _c) in enumerate(pantalla.filas) if ident == identificador), -1)
					if posicion < 0:
						self.ultimo_motivo = f"la fila {identificador} no está en {vista.clave}"
						return []
				motivo = accion.disponible(identificador) if accion.disponible else ""
				self._apuntar_accion(vista, accion, "no_disponible" if motivo else "ejecutada")
				if motivo:
					self.ultimo_motivo = motivo
					return []
				self.camino = self.camino + [("accion", vista.clave, accion.clave)]
				nivel = len(self.app.pila)
				if accion.necesita_fila:
					self.elegir(pantalla, posicion)
					self.tecla(pygame.K_RETURN)
				else:
					self.tecla(pygame.K_n, 0, "n")
				menu = self.cima()
				if menu is not pantalla and isinstance(menu, menus.Menu) and not isinstance(menu, menus.Formulario) and not self._es_confirmacion(menu) 						and len(self.app.pila) == nivel + 1 and self.buscar(menu, accion.etiqueta, True) >= 0:
					self.elegir(menu, self.buscar(menu, accion.etiqueta, True))
					self.tecla(pygame.K_RETURN)
				if numero < len(pasos) - 1:
					self.leer_dialogos()
					continue
				formulario = self.cima()
				if isinstance(formulario, menus.Formulario):
					for indice, campo in enumerate(formulario.campos):
						if valores and campo.clave in valores:
							self.elegir(formulario, indice)
							if not self._poner(formulario, campo, valores[campo.clave]):
								self.ultimo_motivo = f"el campo {campo.clave} no admite {valores[campo.clave]!r}"
						elif variar or (campo.tipo == "texto" and campo.obligatorio and not formulario.valores[campo.clave]):
							self.elegir(formulario, indice)
							self._variar(formulario, campo)
					previa = self.buscar(formulario, tr("Oír qué pasará"), True)
					if previa >= 0:
						self.elegir(formulario, previa)
						self.tecla(pygame.K_RETURN)
					self.elegir(formulario, len(formulario.opciones) - 2)
					self.tecla(pygame.K_RETURN)
				if self._es_confirmacion(self.cima()):
					self._confirmar(confirmar)
				self.leer_dialogos()
				if isinstance(self.cima(), menus.Lector):
					self._visitar_lector(self.cima())
			if self.capturadas and not self.capturadas[-1][1].ok:
				self.ultimo_motivo = self.capturadas[-1][1].mensaje
			return list(self.capturadas)
		finally:
			self.camino = []
			self.al_centro()

	def filas_de(self, seccion: str, pasos: list[tuple[str, Any]]) -> list[str]:
		"""Identificadores de las filas de la tabla a la que se llega por ese camino."""
		if not self.abrir_seccion(seccion):
			return []
		try:
			for clave, fila in pasos:
				pantalla = self.cima()
				if not isinstance(pantalla, interprete.PantallaVista):
					return []
				accion = next((a for a in pantalla.vista.acciones if a.clave == clave), None)
				if accion is None or accion.abrir is None:
					return []
				nivel = len(self.app.pila)
				if accion.necesita_fila:
					posicion = next((i for i, (ident, _c) in enumerate(pantalla.filas) if ident == fila), -1)
					if posicion < 0 or (accion.disponible and accion.disponible(fila)):
						return []
					self.elegir(pantalla, posicion)
					self.tecla(pygame.K_RETURN)
				else:
					if accion.disponible and accion.disponible(None):
						return []
					self.tecla(pygame.K_n, 0, "n")
				menu = self.cima()
				if menu is not pantalla and isinstance(menu, menus.Menu) and len(self.app.pila) == nivel + 1 and self.buscar(menu, accion.etiqueta, True) >= 0:
					self.elegir(menu, self.buscar(menu, accion.etiqueta, True))
					self.tecla(pygame.K_RETURN)
				self.leer_dialogos()
			pantalla = self.cima()
			return [ident for ident, _c in pantalla.filas] if isinstance(pantalla, interprete.PantallaVista) else []
		finally:
			self.al_centro()

	def insistir(self, camino: tuple[tuple[str, ...], ...], limite: float) -> bool:
		"""Recorre las filas de un camino conocido hasta que el motor acepta la orden: primero con los valores de serie y luego variándolos."""
		seccion = camino[0][1]
		claves = [paso[2] for paso in camino[1:]]
		if not claves:
			return False

		def muestra(lista: list[str], cuantas: int) -> list[Any]:
			if not lista:
				return [None]
			elegidas = lista[: cuantas // 2 + 1] + lista[-(cuantas // 2):]
			return list(dict.fromkeys(elegidas))

		def bajar(previos: list[tuple[str, Any]], resto: list[str]) -> bool:
			if time.time() > limite:
				return False
			filas = self.filas_de(seccion, previos)
			if len(resto) == 1:
				for variar in (False, True):
					for fila in muestra(filas, 6):
						if time.time() > limite:
							return False
						dadas = self.hacer(seccion, previos + [(resto[0], fila)], None, True, variar)
						if any(r.ok for _o, r in dadas):
							return True
				return False
			for fila in muestra(filas, 3):
				if bajar(previos + [(resto[0], fila)], resto[1:]):
					return True
			return False

		return bajar([], claves)

	def cobertura_dirigida(self, segundos: float = 60.0) -> list[str]:
		"""Busca, para cada orden que todavía no se ha dado con éxito por pantalla, una fila y unos valores con los que el motor la acepte."""
		motor = self.sesion.motor
		if motor is None:
			return []
		limite = time.time() + segundos
		logradas: list[str] = []
		pendientes = [t for t in sorted(motor.ordenes) if not self.ordenes.get(t, {}).get("pantalla_ok")]
		self.rng.shuffle(pendientes)
		# Dos vueltas: lo que se logra en la primera (crear un dominio, una política) puede abrir lo que antes no se podía.
		for tipo in pendientes + pendientes:
			if self.ordenes.get(tipo, {}).get("pantalla_ok"):
				continue
			caminos = list(dict.fromkeys(self.rutas.get(tipo, []) + self.potenciales.get(tipo, [])))
			for camino in sorted(caminos, key=len)[:3]:
				if time.time() > limite or self.sesion.partida.terminada:
					return logradas
				try:
					self.insistir(camino, min(limite, time.time() + 12))
				except Exception as error:
					self.problema("excepcion_robot", f"insistir {tipo}: {error!r}")
					self.recuperar()
				if self.ordenes.get(tipo, {}).get("pantalla_ok"):
					logradas.append(tipo)
					break
		self.contar("ordenes_logradas_insistiendo", len(logradas))
		return logradas

	def turnos(self, cuantos: int, piloto_activo: bool = False, pacifica: bool = True) -> None:
		"""Pasa turnos con F5, atendiendo decisiones (y, si se pide, con las órdenes del piloto)."""
		for _ in range(cuantos):
			if self.sesion.partida.terminada:
				return
			self.decisiones()
			if piloto_activo:
				self.turno_de_ordenes(pacifica)
			self.pasar_turno()

	def episodio_guerra(self, turnos: int = 40) -> dict[str, Any]:
		"""Declara una guerra, recluta, ataca dirigiendo la batalla ronda a ronda, prueba posturas y firma la paz. Todo por las pantallas."""
		s = self.sesion
		p = s.partida
		cuenta: dict[str, Any] = {"turno_inicio": p.turno, "guerra": False, "reclutas": 0, "ataques": 0, "rondas": 0, "batallas": 0, "paz": False, "motivos": []}

		def nota(que: str) -> None:
			if self.ultimo_motivo and f"{que}: {self.ultimo_motivo}"[:160] not in cuenta["motivos"] and len(cuenta["motivos"]) < 14:
				cuenta["motivos"].append(f"{que}: {self.ultimo_motivo}"[:160])

		dadas = self.hacer("diplomacia", [("fuerzas", None)])
		dadas = self.hacer("diplomacia", [("guerra", None)])
		cuenta["guerra"] = any(r.ok for _o, r in dadas)
		nota("declarar guerra")
		enemigo = next((o.get("a") or o.get("objetivo_faccion") or o.get("contra") or o.get("faccion_objetivo") for o, r in dadas if r.ok), None)
		for _ in range(6):
			dadas = self.hacer("militar", [("reclutar", None)], {"cantidad": 2})
			cuenta["reclutas"] += sum(1 for _o, r in dadas if r.ok)
			nota("reclutar")
		self.hacer("militar", [("fortificar", None)])
		nota("fortificar")
		posturas = ["cargar", "seguir", "resistir", "seguir", "cargar", "retirarse"]
		probado: set[str] = set()
		for numero in range(turnos):
			if p.terminada:
				break
			from omnigenesis.nucleo.sistemas import conflictos
			ejercitos = conflictos.ejercitos_de(s.mundo, s.jugador.id)
			if ejercitos and numero % 3 == 0:
				# Se ataca primero la capital enemiga (la mejor defendida), para que haya batalla que dirigir.
				capitales = {f.capital for f in p.facciones.values() if not f.es_jugador}
				from omnigenesis.presentacion import vistas_relaciones
				conocidos = [i for i, _t in vistas_relaciones._objetivos_ataque(s)]
				defendidos = [i for i in conocidos if i in capitales or sum(p.asentamientos[i].guarnicion.values()) > 0 or conflictos.ejercitos_en(s.mundo, i)]
				valores_ataque: dict[str, Any] = {"tactica": True}
				if defendidos:
					valores_ataque["objetivo"] = defendidos[numero // 3 % len(defendidos)]
				libres = [e.id for e in ejercitos if e.postura != "atacar" and not getattr(e, "turnos_marcha", 0)]
				dadas = self.hacer("militar", [("atacar", libres[0] if libres else None)], valores_ataque)
				cuenta["ataques"] += sum(1 for _o, r in dadas if r.ok)
				nota("atacar")
				if not any(r.ok for _o, r in dadas) and "mapas" not in probado:
					probado.add("mapas")
					self.hacer("explorador", [("entrar", None)])
			for clave, valores in (("postura", None), ("mover", None)):
				ociosos = [e.id for e in ejercitos if e.postura != "atacar" and not getattr(e, "turnos_marcha", 0)]
				if len(ociosos) >= 2 and clave not in probado and numero >= 2:
					probado.add(clave)
					self.hacer("militar", [(clave, ociosos[-1])], valores)
					nota(clave)
			pendientes = aplicacion._batallas_pendientes(s)
			if os.environ.get("VERIFICACION_TRAZA"):
				print(p.turno, [(e.nombre, e.lugar, getattr(e, "objetivo", ""), getattr(e, "postura", ""), getattr(e, "llegada", "")) for e in ejercitos], len(pendientes),
					[(b.id, getattr(b, "ronda", "")) for b in getattr(p, "batallas", {}).values()][:3], [o for o, r in s.jugador.relaciones.items() if r.en_guerra], flush=True)
			if pendientes:
				cuenta["batallas"] = max(cuenta["batallas"], len(pendientes))
				self.al_centro()
				self.tecla(pygame.K_F4)
				self.leer_dialogos()
				self.al_centro()
				dadas = self.hacer("batallas", [("decidir_ronda", None)], {"postura": posturas[cuenta["rondas"] % len(posturas)]})
				cuenta["rondas"] += sum(1 for _o, r in dadas if r.ok)
				nota("decidir ronda")
			if numero == 9:
				en_marcha = [e.id for e in ejercitos if e.postura == "atacar"]
				self.hacer("militar", [("retirarse", en_marcha[0] if en_marcha else None)])
				nota("retirarse")
			if numero == 11:
				for otra in [o for o, relacion in s.jugador.relaciones.items() if relacion.en_guerra][:2]:
					self.hacer("diplomacia", [("paz", otra)])
					nota("proponer paz")
			# Las decisiones de sucesos se atienden; las batallas ya se han decidido arriba.
			if p.decisiones_pendientes:
				self.decisiones()
			self.pasar_turno()
		en_guerra = [otra for otra, relacion in s.jugador.relaciones.items() if relacion.en_guerra]
		cuenta["guerras_al_final"] = len(en_guerra)
		for otra in en_guerra:
			dadas = self.hacer("diplomacia", [("paz", otra)])
			nota("proponer paz")
		self.turnos(2)
		if any(relacion.en_guerra for relacion in s.jugador.relaciones.values()):
			self.hacer("guerras", [("rendirse", None)])
			nota("rendirse")
		cuenta["paz"] = not any(relacion.en_guerra for relacion in s.jugador.relaciones.values())
		self.hacer("militar", [("licenciar", None)])
		nota("licenciar")
		cuenta["turno_fin"] = p.turno
		cuenta["enemigo"] = enemigo
		self.sucesos.append(f"episodio de guerra: {json.dumps(cuenta, ensure_ascii=False)}")
		return cuenta

	def episodio_hundimiento(self, turnos: int = 220) -> dict[str, Any]:
		"""Deja al pueblo sin comida ni agua (abandona lo que no es la capital y derriba sus edificios) y espera el retroceso de era."""
		s = self.sesion
		p = s.partida
		cuenta: dict[str, Any] = {"turno_inicio": p.turno, "era_inicio": s.jugador.era, "abandonados": 0, "derribos": 0}
		# Se conserva solo el asentamiento más pequeño: los demás se abandonan y su gente se dispersa.
		propios = sorted(p.asentamientos_de(s.jugador.id), key=lambda a: (a.cohortes.total(), a.id))
		for asentamiento in propios[1:]:
			dadas = self.hacer("asentamientos", [("abandonar", asentamiento.id)], {"destino": ""})
			cuenta["abandonados"] += sum(1 for _o, r in dadas if r.ok)
			if not any(r.ok for _o, r in dadas):
				cuenta.setdefault("motivos", []).append(self.ultimo_motivo[:120])
		# Del que queda sale un grupo mínimo de colonos sin provisiones, y después también ese se abandona: quedan veinte personas.
		quedan = p.asentamientos_de(s.jugador.id)
		if len(quedan) == 1:
			dadas = self.hacer("asentamientos", [("fundar", quedan[0].id)], {"poblacion": 20, "provisiones": [], "parte": 1})
			cuenta["fundado"] = any(r.ok for _o, r in dadas)
			if cuenta["fundado"]:
				dadas = self.hacer("asentamientos", [("abandonar", quedan[0].id)], {"destino": ""})
				cuenta["abandonados"] += sum(1 for _o, r in dadas if r.ok)
				if not any(r.ok for _o, r in dadas):
					cuenta.setdefault("motivos", []).append(("abandonar el origen: " + self.ultimo_motivo)[:160])
			else:
				cuenta.setdefault("motivos", []).append(self.ultimo_motivo[:120])
		capital = s.jugador.capital
		for _ in range(3):
			for edificio in self.filas_de("asentamientos", [("edificios", capital)])[:60]:
				dadas = self.hacer("asentamientos", [("edificios", capital), ("desmantelar", edificio)], {"cantidad": 9999})
				cuenta["derribos"] += sum(1 for _o, r in dadas if r.ok)
			self.turnos(4)
		for numero in range(turnos):
			if p.terminada or s.jugador is None or s.jugador.era != cuenta["era_inicio"]:
				break
			if numero % 25 == 10:
				for edificio in self.filas_de("asentamientos", [("edificios", s.jugador.capital)])[:60]:
					self.hacer("asentamientos", [("edificios", s.jugador.capital), ("desmantelar", edificio)], {"cantidad": 9999})
			self.turnos(1)
		jugador = s.jugador
		cuenta.update({"turno_fin": p.turno, "era_fin": jugador.era if jugador else "", "terminada": p.terminada,
			"poblacion": round(sum(a.cohortes.total() for a in p.asentamientos_de(jugador.id))) if jugador else 0})
		cuenta["retroceso"] = bool(jugador) and s.mundo.orden_era(cuenta["era_fin"]) < s.mundo.orden_era(cuenta["era_inicio"])
		if cuenta["retroceso"]:
			# Tras el retroceso se abren la situación, el progreso de era y la cronología, que deben contarlo.
			for clave in ("situacion", "progreso_era", "cronologia"):
				if self.abrir_seccion(clave):
					self.visitar(1)
				self.al_centro()
		self.sucesos.append(f"episodio de hundimiento: {json.dumps(cuenta, ensure_ascii=False)}")
		return cuenta

	def rama(self, funcion: Any, *argumentos: Any) -> Any:
		"""Ejecuta un episodio como rama: guarda antes y, al acabar, carga lo guardado por la pantalla de partidas."""
		self.guardar_rapido()
		ranura = self.sesion.ranura
		try:
			return funcion(*argumentos)
		except Exception as error:
			import traceback
			self.problema("excepcion_robot", f"episodio {getattr(funcion, '__name__', '')}: {error!r} {traceback.format_exc()[-400:]}".replace(str(RAIZ), ""))
			return None
		finally:
			self.recuperar()
			if not self.cargar_por_pantalla(ranura):
				del self.app.pila[1:]
				interprete.mostrar(self.app, aplicacion.cargar(self.sesion, ranura))
				self.leer_dialogos()

	def recuperar(self) -> None:
		"""Tras un fallo del robot, deja la interfaz en el centro de mando."""
		try:
			self.al_centro()
		except Exception:
			del self.app.pila[self.nivel_centro():]

	# --- Flujos concretos ----------------------------------------------------------------------------

	def primera_vez(self) -> None:
		"""Contesta a las tres preguntas del primer arranque."""
		formulario = self.cima()
		if isinstance(formulario, menus.Formulario):
			self._visitar_formulario(formulario, 0, {"nombre": "Prueba", "genero": "2", "interfaz": "hablada"})
			self.contar("primera_vez")
		self.cerrar_hasta(1)

	def recorrer_menu_principal(self) -> None:
		"""Abre todo lo del menú principal que no es jugar."""
		menu = self.cima()
		self.lugar = ["menú principal"]
		self.limite_barrido = 0.0
		self._visitar_menu(menu, 0)
		self.cerrar_hasta(1)
		self.revisar()

	def nueva_partida(self, inicio: str, semilla: int, rivales: int = 3, victorias: list[str] | None = None, mundo: str = "", nombre: str = "Verificación",
			crisis: str = "normal", fisica: str = "simplificada", dificultad: str = "normal", especie: str = "", guerras: str = "normal") -> None:
		"""Crea la partida con el formulario de partida nueva."""
		self.cerrar_hasta(1)
		if not self.escoger(tr("Partida nueva"), True):
			raise RuntimeError("No encuentro «Partida nueva»")
		formulario = self.cima()
		valores = {"nombre": nombre, "inicio": inicio, "mundo": mundo, "especie": especie, "dificultad": dificultad, "rivales": rivales, "crisis": crisis, "guerras": guerras,
			"fisica": fisica, "ftl": True, "victorias": victorias or [], "semilla": str(semilla)}
		self._visitar_formulario(formulario, 0, valores)
		self.leer_dialogos()
		if self.sesion.partida is None:
			raise RuntimeError("La partida no se ha creado")
		self.contar("partidas_creadas")
		self.eras = {self.sesion.partida.era_mundo: self.sesion.partida.turno}
		self.revisar()

	def menu_partida(self) -> None:
		"""Recorre el menú de la partida (pausa) entero."""
		self.al_centro()
		self.tecla(pygame.K_ESCAPE)
		menu = self.cima()
		if isinstance(menu, menus.Menu) and len(self.app.pila) == self.nivel_centro() + 1:
			self.lugar = ["menú de la partida"]
			self._visitar_menu(menu, 0)
			# Guardar con otro nombre, de verdad.
			if self.cima() is menu and self.escoger(tr("Guardar con otro nombre"), True):
				formulario = self.cima()
				if isinstance(formulario, menus.Formulario):
					self._visitar_formulario(formulario, 0, {"nombre": f"Copia turno {self.sesion.partida.turno}"})
					self.contar("guardar_como")
		self.al_centro()

	def teclas_generales(self) -> dict[str, Any]:
		"""Las teclas comunes a todas las pantallas, en el centro de mando: historial, repetir, saltar por letra, bordes, marca del registro y callar."""
		self.al_centro()
		centro = self.cima()
		cuenta: dict[str, Any] = {}
		if not isinstance(centro, menus.Menu):
			return cuenta
		self.revisar()
		antes = self.cuentas.get("frases_dichas", 0)
		for codigo, mod, letra in ((pygame.K_PAGEUP, 0, ""), (pygame.K_PAGEUP, 0, ""), (pygame.K_PAGEDOWN, 0, ""), (pygame.K_PAGEDOWN, pygame.KMOD_CTRL, ""),
				(pygame.K_PAGEUP, pygame.KMOD_CTRL, ""), (pygame.K_PERIOD, 0, "."), (pygame.K_END, 0, ""), (pygame.K_DOWN, 0, ""), (pygame.K_UP, 0, ""), (pygame.K_HOME, 0, ""),
				(pygame.K_UP, 0, ""), (pygame.K_F1, 0, ""), (pygame.K_LCTRL, 0, ""), (pygame.K_F12, 0, "")):
			self.tecla(codigo, mod, letra)
		# Saltar por inicial: se va a la primera opción que empieza por la letra de la tercera.
		if len(centro.opciones) > 3:
			letra = menus.llana(centro.opciones[3].texto[:1])
			self.tecla(pygame.K_HOME)
			self.tecla(ord(letra) if letra.isascii() else pygame.K_a, 0, letra)
			cuenta["salto_por_letra"] = menus.llana(centro.opciones[centro.i].texto[:1]) == letra
		self.tecla(pygame.K_HOME)
		self.revisar()
		cuenta["frases"] = self.cuentas.get("frases_dichas", 0) - antes
		cuenta["sigue_en_el_centro"] = self.cima() is centro
		self.contar("teclas_generales")
		return cuenta

	def guardar_rapido(self) -> None:
		"""F6."""
		self.al_centro()
		self.tecla(pygame.K_F6)
		self.leer_dialogos()
		self.contar("guardados_rapidos")

	def cargar_por_pantalla(self, ranura: str) -> bool:
		"""Menú de la partida, cargar otra partida, elegir la ranura y cargar."""
		self.al_centro()
		self.tecla(pygame.K_ESCAPE)
		if not self.escoger(tr("Cargar otra partida"), True):
			return False
		tabla = self.cima()
		if not isinstance(tabla, interprete.PantallaVista):
			return False
		indice = next((i for i, (ident, _c) in enumerate(tabla.filas) if ident == ranura), -1)
		if indice < 0:
			self.problema("carga", f"la ranura {ranura} no aparece en la lista de partidas")
			self.al_centro()
			return False
		self.elegir(tabla, indice)
		self.tecla(pygame.K_SPACE)
		self.tecla(pygame.K_RETURN)
		if not self.escoger(tr("Cargar"), True):
			return False
		self.leer_dialogos()
		self.contar("cargas")
		return self.sesion.partida is not None

	def cambiar_opcion(self, seccion: str, clave: str, valor: Any) -> bool:
		"""Cambia una opción desde el menú de la partida, opciones."""
		self.al_centro()
		self.tecla(pygame.K_ESCAPE)
		if not self.escoger(tr("Opciones"), True):
			return False
		from omnigenesis import config as configuracion
		if not self.escoger(tr(configuracion.SECCIONES[seccion]), True):
			self.al_centro()
			return False
		formulario = self.cima()
		hecho = False
		if isinstance(formulario, menus.Formulario):
			for indice, campo in enumerate(formulario.campos):
				if campo.clave == clave:
					self.elegir(formulario, indice)
					hecho = self._poner(formulario, campo, valor)
		self.al_centro()
		self.contar("opciones_cambiadas")
		return hecho and self.sesion.cfg.get(clave) == valor

	def idioma(self, codigo: str) -> None:
		"""Cambia el idioma del juego por la pantalla de opciones."""
		self.revisar()
		self.cambiando_idioma = True
		try:
			hecho = self.cambiar_opcion("general", "general.idioma", codigo)
			self.revisar()
		finally:
			self.cambiando_idioma = False
		if not hecho:
			self.problema("idioma", f"no se pudo cambiar el idioma a {codigo} por la pantalla")
		if i18n.codigo() != codigo:
			self.problema("idioma", f"tras elegir {codigo}, el idioma activo es {i18n.codigo()}")
		self.revisar()
		self.contar(f"idioma_{codigo}")

	def barrido(self, segundos: float = 90.0, etiqueta: str = "") -> None:
		"""Guarda, recorre todas las pantallas ejecutando acciones y vuelve a cargar lo guardado."""
		p = self.sesion.partida
		if p is None:
			return
		self.guardar_rapido()
		ranura = self.sesion.ranura
		guardado = json.loads(json.dumps(serial.a_dict(self.sesion.partida), default=str))
		turno = p.turno
		self.en_barrido = True
		self.barrido_hechas = {}
		self.limite_barrido = time.time() + segundos
		self.lugar = [f"barrido {etiqueta} turno {turno}"]
		try:
			centro = self.cima()
			if isinstance(centro, menus.Menu):
				# Se empieza cada vez por un sitio distinto para que el tiempo no se lo lleven siempre las mismas secciones.
				self._visitar_centro(centro)
		except Exception as error:
			import traceback
			self.problema("excepcion_robot", f"barrido: {error!r} {traceback.format_exc()[-400:]}".replace(str(RAIZ), ""))
		finally:
			self.en_barrido = False
			self.limite_barrido = 0.0
			self.camino = []
		self.contar("barridos")
		self.recuperar()
		try:
			logradas = self.cobertura_dirigida(self.segundos_dirigidos)
			if logradas:
				self.sucesos.append(f"turno {turno}: logradas insistiendo {', '.join(logradas)}")
		except Exception as error:
			self.problema("excepcion_robot", f"cobertura dirigida: {error!r}")
		self.recuperar()
		self.revisar()
		# Vuelta a la partida guardada, por la pantalla de partidas.
		if not self.cargar_por_pantalla(ranura):
			self.problema("carga", f"no se pudo cargar {ranura} por la pantalla tras el barrido")
			del self.app.pila[1:]
			interprete.mostrar(self.app, aplicacion.cargar(self.sesion, ranura))
			self.leer_dialogos()
		cargado = json.loads(json.dumps(serial.a_dict(self.sesion.partida), default=str))
		distintas = [d for d in _diferencias(guardado, cargado) if not d.startswith(BENIGNAS)]
		if distintas or self.sesion.partida.turno != turno:
			self.problema("guardado_infiel", f"la partida cargada no coincide con la guardada: {'; '.join(distintas[:6])}")
		else:
			self.contar("cargas_identicas")

	def _visitar_centro(self, centro: Any) -> None:
		"""Visita genérica del centro de mando, empezando por una opción al azar."""
		nivel = len(self.app.pila)
		peligrosas = self.peligrosas()
		secciones = self.titulos_de_secciones()
		orden = list(range(len(centro.opciones)))
		giro = self.rng.randrange(len(orden)) if orden else 0
		orden = orden[giro:] + orden[:giro]
		for indice in orden:
			if centro not in self.app.pila or self.sin_tiempo() or indice >= len(centro.opciones):
				break
			self.elegir(centro, indice)
			opcion = centro.opciones[centro.i]
			texto = opcion.texto
			self.comprobar(texto, "centro de mando")
			self.tecla(pygame.K_F1)
			if not opcion.ayuda:
				self.problema("sin_ayuda", f"«{texto}» en el centro de mando")
			if texto in peligrosas or texto.startswith(tr("Decisiones pendientes: {n}", n=0).split(":")[0]):
				continue
			titulo = next((t for t in secciones if texto == t or texto.startswith(t + ":")), "")
			if titulo:
				self.secciones[secciones[titulo]] = self.secciones.get(secciones[titulo], 0) + 1
				self.camino = [("seccion", secciones[titulo])]
			else:
				self.camino = [("grupo", texto)]
			self.lugar.append(texto[:50])
			self.tecla(pygame.K_RETURN)
			self.leer_dialogos()
			cima = self.cima()
			if cima is not centro:
				if not titulo and isinstance(cima, menus.Menu) and not isinstance(cima, menus.Formulario):
					self._visitar_grupo(cima)
				else:
					self.visitar(1)
			self.cerrar_hasta(nivel)
			self.lugar.pop()
		# Las teclas rápidas del centro de mando.
		for tecla in (pygame.K_F2, pygame.K_F3, pygame.K_F7, pygame.K_F8):
			if centro in self.app.pila and not self.sin_tiempo():
				self.tecla(tecla)
				self.leer_dialogos()
				if self.cima() is not centro:
					self.cerrar_hasta(nivel)

	def _visitar_grupo(self, grupo: Any) -> None:
		"""Menú de un área del centro de mando: cada opción es una sección."""
		nivel = len(self.app.pila)
		secciones = self.titulos_de_secciones()
		orden = list(range(len(grupo.opciones)))
		self.rng.shuffle(orden)
		for indice in orden:
			if grupo not in self.app.pila or self.sin_tiempo() or indice >= len(grupo.opciones):
				break
			self.elegir(grupo, indice)
			opcion = grupo.opciones[grupo.i]
			texto = opcion.texto
			self.comprobar(texto, "grupo")
			self.tecla(pygame.K_F1)
			if texto == tr("Volver"):
				continue
			if not opcion.ayuda:
				self.problema("sin_ayuda", f"sección «{texto}»")
			titulo = next((t for t in secciones if texto == t or texto.startswith(t + ":")), "")
			if not titulo:
				continue
			self.secciones[secciones[titulo]] = self.secciones.get(secciones[titulo], 0) + 1
			self.camino = [("seccion", secciones[titulo])]
			self.lugar.append(texto[:50])
			self.tecla(pygame.K_RETURN)
			self.leer_dialogos()
			if self.cima() is not grupo:
				self.visitar(2)
			self.cerrar_hasta(nivel)
			self.lugar.pop()

	# --- La partida ------------------------------------------------------------------------------------

	def decisiones(self) -> None:
		"""Atiende con F4 lo que espera una decisión."""
		p = self.sesion.partida
		intentos = 0
		while p.decisiones_pendientes and intentos < 4 and not p.terminada:
			intentos += 1
			antes = set(p.decisiones_pendientes)
			if p.fase == "biologica" and "extincion" in p.decisiones_pendientes:
				bio = p.biosfera_natal()
				opciones = p.decisiones_pendientes["extincion"].get("opciones", [])
				if opciones:
					mejor = max(opciones, key=lambda i: (len(bio.linajes[i].rasgos) if i in bio.linajes else 0, sum(bio.linajes[i].poblacion.values()) if i in bio.linajes else 0.0, i))
					dadas = self.hacer("ecosistema", [("continuar", mejor)])
					if not any(r.ok for _o, r in dadas):
						self.ordenar({"tipo": "continuar_con_descendiente", "linaje": mejor})
				if set(p.decisiones_pendientes) != antes:
					continue
			self.al_centro()
			self.lugar = ["decisiones (F4)"]
			self.camino = [("seccion", "decisiones")]
			self.barrido_hechas = {}
			self.tecla(pygame.K_F4)
			self.leer_dialogos()
			if self.cima() is not None and len(self.app.pila) > self.nivel_centro():
				self.visitar(1)
			self.al_centro()
			self.camino = []
			self.contar("decisiones_atendidas", len(antes - set(p.decisiones_pendientes)))
			if set(p.decisiones_pendientes) == antes and intentos >= 2:
				for clave, decision in list(p.decisiones_pendientes.items()):
					opciones = decision.get("opciones") or []
					if decision.get("tipo") in ("evento", "crisis") and opciones:
						opcion = opciones[0]["id"] if isinstance(opciones[0], dict) else opciones[0]
						self.origen = "directa"
						self.sesion.ordenar({"tipo": "decidir", "decision": clave, "opcion": opcion})
						self.origen = "pantalla"
						self.contar("decisiones_directas")
		pendientes = aplicacion._batallas_pendientes(self.sesion)
		if pendientes and not p.terminada:
			self.al_centro()
			self.lugar = ["batallas (F4)"]
			self.camino = [("seccion", "batallas")]
			self.barrido_hechas = {}
			self.tecla(pygame.K_F4)
			self.leer_dialogos()
			if len(self.app.pila) > self.nivel_centro():
				self.visitar(1)
			self.al_centro()
			self.camino = []
			self.contar("rondas_de_batalla_atendidas")

	def _ordenes_biologia(self, por_pantalla: bool) -> None:
		from omnigenesis.nucleo.sistemas import biologia
		p = self.sesion.partida
		bio = p.biosfera_natal()
		if "extincion" in p.decisiones_pendientes:
			return
		if "cuna" not in p.banderas and not p.linaje_jugador:
			for habitat in sorted(bio.habitats.values(), key=lambda h: (-(h.quimica + h.luz), h.id)):
				for energia in ("quimica", "luz", "calor"):
					if self.ordenar({"tipo": "elegir_cuna", "habitat": habitat.id, "energia": energia}, por_pantalla).ok:
						return
			return
		if not p.linaje_jugador:
			return
		posibles = [r for r in biologia.rasgos_disponibles(self.sesion.mundo) if r.get("disponible") and r["nivel"] < r["nivel_max"]]
		posibles.sort(key=lambda r: (PREFERIDOS.index(r["id"]) if r["id"] in PREFERIDOS else 99, -r.get("etapa", 0), r.get("coste", 0), r["id"]))
		if posibles:
			self.ordenar({"tipo": "adoptar_rasgo", "rasgo": posibles[0]["id"]}, por_pantalla)

	def turno_de_ordenes(self, pacifica: bool) -> None:
		"""Las órdenes de un turno: las decide el piloto y entran por las pantallas cuando hay camino."""
		p = self.sesion.partida
		muestra = p.turno % 5 == 0

		def dar(orden: dict[str, Any]) -> Resultado:
			tipo = str(orden.get("tipo", ""))
			por_pantalla = muestra or self.enrutadas.get(tipo, 0) < 40 and self.cuentas.get(f"intentos_{tipo}", 0) < 120
			if por_pantalla:
				self.contar(f"intentos_{tipo}")
			return self.ordenar(orden, por_pantalla)

		if p.fase == "biologica":
			self._ordenes_biologia(muestra or self.enrutadas.get("adoptar_rasgo", 0) < 40)
			return
		jugador = p.faccion_jugador()
		if jugador is None:
			return
		mando = piloto.Mando(self.sesion.mundo, jugador, dar)
		try:
			piloto.gobernar(mando, pacifica)
		except Exception as error:
			self.problema("excepcion", f"piloto: {error!r}")
			self.recuperar()

	def pasar_turno(self) -> None:
		"""Pasa el turno con F5 (y de vez en cuando con «avanzar varios» o con el avance automático)."""
		p = self.sesion.partida
		self.al_centro()
		antes = p.turno
		azar = self.rng.random()
		if azar < 0.004:
			self.tecla(pygame.K_F9)
			menu = self.cima()
			if isinstance(menu, menus.Menu) and len(self.app.pila) > self.nivel_centro():
				self.tecla(pygame.K_F1)
				self.tecla(pygame.K_RETURN)
				self.contar("avances_de_varios")
		elif azar < 0.008:
			self.tecla(pygame.K_F10)
			automatica = self.cima()
			if isinstance(automatica, interprete.Automatica):
				for _ in range(3):
					if self.cima() is not automatica:
						break
					self.bombear(max(0.6, automatica.automatico.intervalo() + 0.1))
				if self.cima() is automatica:
					self.tecla(pygame.K_SPACE)
				self.contar("avances_automaticos")
		else:
			centro = self.cima()
			if self.rng.random() < 0.02 and isinstance(centro, menus.Menu):
				self.escoger(tr("Pasar al turno siguiente"), True)
			else:
				self.tecla(pygame.K_F5)
		self.leer_dialogos()
		if isinstance(self.cima(), menus.Lector):
			self._visitar_lector(self.cima())
		self.al_centro()
		if p.turno == antes and not p.terminada:
			self.contar("turnos_sin_avanzar")
		if p.era_mundo not in self.eras:
			self.eras[p.era_mundo] = p.turno
			self.sucesos.append(f"turno {p.turno}: era {p.era_mundo}")

	def jugar(self, turnos: int, pacifica: bool = True, barrido_cada: int = 150, segundos_barrido: float = 90.0, idiomas: bool = True,
			al_turno: Any = None, episodios: bool = False, hasta_ascension: bool = False, medir_avance: bool = False, guerras_reales: bool = False) -> None:
		"""Bucle principal de la partida.

		Con ``hasta_ascension`` la partida no acaba al cumplir los turnos sino 40 turnos después de que la
		civilización elija su camino de trascendencia (``turnos`` queda como tope). Con ``medir_avance``, al
		entrar en cada era se mide en una rama cuántos turnos seguidos logra «avanzar 50».
		"""
		p = self.sesion.partida
		fin = p.turno + turnos
		turno_ascension = 0
		ultimo_informe = time.time()
		numero_barrido = 0
		eras_barridas: set[str] = set()
		while self.sesion.partida.turno < fin and not self.sesion.partida.terminada:
			p = self.sesion.partida
			if hasta_ascension:
				actual = p.faccion_jugador()
				if actual is not None and actual.ascension and not turno_ascension:
					turno_ascension = p.turno
					self.sucesos.append(f"turno {p.turno}: ascensión elegida, {actual.ascension}")
				if turno_ascension and p.turno >= turno_ascension + 40:
					break
			try:
				toca = p.era_mundo not in eras_barridas or (barrido_cada and p.turno % barrido_cada == 0 and p.turno > 0)
				if toca and barrido_cada:
					eras_barridas.add(p.era_mundo)
					numero_barrido += 1
					en_ingles = idiomas and numero_barrido % 3 == 0
					if en_ingles:
						self.idioma("en")
					self.barrido(segundos_barrido, "en inglés" if en_ingles else "")
					if en_ingles:
						self.idioma("es")
					if numero_barrido % 4 == 1:
						self.menu_partida()
					p = self.sesion.partida
					if medir_avance and p.era_mundo not in self.avance_50:
						self.avance_50[p.era_mundo] = self.rama(self.medir_avance_de_50) or []
						self.sucesos.append(f"turno {p.turno}: «avanzar 50» en {p.era_mundo} recorre {self.avance_50[p.era_mundo]}")
						p = self.sesion.partida
					if episodios and p.fase == "social" and p.era_mundo not in self.eras_con_guerra and self.sesion.mundo.orden_era(p.era_mundo) >= 3 and len(self.eras_con_guerra) < (5 if guerras_reales else 3):
						# Una guerra por era (hasta tres), como rama: no altera la campaña. Con ``guerras_reales`` se libra en la propia campaña.
						self.eras_con_guerra.add(p.era_mundo)
						if guerras_reales:
							antes = len(p.asentamientos_de(p.jugador))
							ajenos = {f.id: len(p.asentamientos_de(f.id)) for f in p.facciones.values() if not f.es_jugador}
							self.episodio_guerra(30)
							p = self.sesion.partida
							self.sucesos.append(f"turno {p.turno}: tras la guerra, asentamientos propios {antes} -> {len(p.asentamientos_de(p.jugador))}; ajenos {ajenos} -> " + str({f.id: len(p.asentamientos_de(f.id)) for f in p.facciones.values() if not f.es_jugador}))
						else:
							self.rama(self.episodio_guerra, 16)
						p = self.sesion.partida
				self.decisiones()
				if hasta_ascension and not turno_ascension and p.era_mundo == "trascendencia" and p.turno % 5 == 0:
					# El destino de la civilización se elige por su pantalla, no lo decide el piloto por detrás.
					from omnigenesis.nucleo.sistemas import dominios
					actual = p.faccion_jugador()
					libres = [c["id"] for c in dominios.caminos_ascension(self.sesion.mundo, actual) if c["disponible"]] if actual is not None and not actual.ascension else []
					if libres:
						dadas = self.hacer("ascension", [("elegir_ascension", libres[0])])
						self.sucesos.append(f"turno {p.turno}: elegir ascensión por su pantalla: {[(o.get('camino'), r.ok) for o, r in dadas]} {self.ultimo_motivo}")
				self.turno_de_ordenes(pacifica)
				if al_turno is not None:
					al_turno(self)
				self.pasar_turno()
			except Exception as error:
				import traceback
				self.problema("excepcion_robot", f"{error!r} {traceback.format_exc()[-500:]}".replace(str(RAIZ), ""))
				self.recuperar()
				self.origen = "directa"
				self.sesion.pasar_turnos(1)
				self.origen = "pantalla"
			self.revisar()
			if time.time() - ultimo_informe > 120:
				ultimo_informe = time.time()
				self.informe()
				p = self.sesion.partida
				print(f"[{(time.time() - self.inicio) / 60:.0f} min] turno {p.turno} era {p.era_mundo} problemas {len(self.problemas)} órdenes por pantalla {sum(self.enrutadas.values())}", flush=True)
		self.informe()

	# --- Informe ---------------------------------------------------------------------------------------

	def medir_avance_de_50(self, veces: int = 3) -> list[int]:
		"""Pide «avanzar 50» varias veces seguidas por su pantalla (F9, otra cantidad) y devuelve cuántos turnos recorrió cada vez."""
		recorridos: list[int] = []
		for _ in range(veces):
			self.al_centro()
			turno = self.sesion.partida.turno
			self.tecla(pygame.K_F9)
			if self.escoger(tr("Otra cantidad"), True) and isinstance(self.cima(), menus.Formulario):
				self._visitar_formulario(self.cima(), 0, {"n": 50})
			self.leer_dialogos()
			self.al_centro()
			recorridos.append(self.sesion.partida.turno - turno)
			if self.sesion.partida.terminada:
				break
		return recorridos

	def estado_final(self) -> dict[str, Any]:
		"""Resumen de la partida en curso."""
		p = self.sesion.partida
		if p is None:
			return {}
		jugador = p.faccion_jugador()
		datos: dict[str, Any] = {"turno": p.turno, "era": p.era_mundo, "fase": p.fase, "semilla": p.semilla, "terminada": p.terminada, "eras": dict(self.eras)}
		if jugador is not None:
			lugares = p.asentamientos_de(jugador.id)
			datos.update({"asentamientos": len(lugares), "poblacion": round(sum(a.cohortes.total() for a in lugares)), "tecnologias": len(jugador.tecnologias),
				"leyes": len(jugador.leyes), "naves": sum(n.cantidad for n in p.naves.values() if n.faccion == jugador.id),
				"megaproyectos": len([m for m in p.megaproyectos.values() if m.faccion == jugador.id]),
				"tratados": len([t for t in p.tratados.values() if jugador.id in getattr(t, "partes", [])]) if hasattr(p, "tratados") else 0,
				"rivales": {f.nombre: f.era for f in p.facciones.values() if not f.es_jugador and f.viva}})
			for nombre in ("victorias", "victorias_logradas"):
				if hasattr(p, nombre):
					datos[nombre] = getattr(p, nombre)
			datos["ascension"] = jugador.ascension
			datos["avance_50"] = dict(self.avance_50)
			datos["banderas_victoria"] = {k: v for k, v in p.banderas.items() if "victoria" in k or "ascension" in k or "retroceso" in k}
		return datos

	def informe(self) -> dict[str, Any]:
		"""Escribe el informe en disco y lo devuelve."""
		self.revisar()
		motor = self.sesion.motor
		todas = sorted(motor.ordenes) if motor else []
		informe = {
			"minutos": round((time.time() - self.inicio) / 60, 1), "teclas": self.teclas, "cuentas": dict(sorted(self.cuentas.items())),
			"partida": self.estado_final(), "sucesos": self.sucesos,
			"secciones": dict(sorted(self.secciones.items())), "acciones": dict(sorted(self.acciones.items())),
			"ordenes": dict(sorted(self.ordenes.items())), "ordenes_del_motor": todas,
			"ordenes_sin_pantalla": [t for t in todas if not (self.ordenes.get(t, {}).get("pantalla_ok") or self.ordenes.get(t, {}).get("pantalla_no"))],
			"ordenes_sin_aceptar_por_pantalla": [t for t in todas if not self.ordenes.get(t, {}).get("pantalla_ok")],
			"enrutadas": dict(sorted(self.enrutadas.items())), "motivos_directa": dict(sorted(self.motivos_directa.items(), key=lambda par: -par[1])),
			"discrepancias": self.discrepancias, "potenciales": {t: [list(map(list, c)) for c in cs] for t, cs in sorted(self.potenciales.items())}, "rutas": {t: [list(map(list, c)) for c in cs] for t, cs in sorted(self.rutas.items())},
			"menus": dict(sorted(self.generales.items())), "hitos": dict(sorted(self.hitos.items())),
			"sin_traducir": dict(sorted(_Catalogo.fallos.items(), key=lambda par: -par[1])[:300]),
			"sin_traducir_cortos": dict(sorted(_Catalogo.cortos.items(), key=lambda par: -par[1])),
			"problemas": sorted(self.problemas.values(), key=lambda f: (f["clase"], -f["veces"])),
		}
		(self.salida / "informe.json").write_text(json.dumps(informe, ensure_ascii=False, indent="\t", default=str), encoding="utf-8")
		return informe


# Lo que cambia legítimamente entre guardar y volver a entrar: las frases del tutorial ya oídas.
BENIGNAS: tuple[str, ...] = ("/tutorial/",)


def _diferencias(a: Any, b: Any, ruta: str = "") -> list[str]:
	"""Rutas en las que dos estados serializados difieren."""
	if type(a) is not type(b):
		return [f"{ruta}: {str(a)[:40]} / {str(b)[:40]}"]
	if isinstance(a, dict):
		salida: list[str] = []
		for clave in sorted(set(a) | set(b)):
			if clave not in a or clave not in b:
				salida.append(f"{ruta}/{clave}: solo en {'lo cargado' if clave not in a else 'lo guardado'}")
			else:
				salida += _diferencias(a[clave], b[clave], f"{ruta}/{clave}")
		return salida
	if isinstance(a, list):
		if len(a) != len(b):
			return [f"{ruta}: {len(a)} / {len(b)} elementos"]
		salida = []
		for indice, (x, y) in enumerate(zip(a, b, strict=True)):
			salida += _diferencias(x, y, f"{ruta}[{indice}]")
		return salida
	return [] if a == b else [f"{ruta}: {str(a)[:40]} / {str(b)[:40]}"]


def posicion_valida(pantalla: Any) -> bool:
	"""¿Tiene la tabla una fila bajo el cursor?"""
	return 0 <= pantalla.i < len(pantalla.filas)


def _equivale(de_pantalla: dict[str, Any], pedida: dict[str, Any]) -> bool:
	"""¿Da la pantalla la misma orden? Puede añadir campos con su valor de serie (falso, vacío, cantidad uno)."""
	a, b = _sin_faccion(de_pantalla), _sin_faccion(pedida)
	if any(clave not in a or a[clave] != valor for clave, valor in b.items()):
		return False
	# Lo demás que añade la pantalla son los valores de serie de los campos que el piloto no fija (lo que enviaría quien acepta sin tocarlos).
	return True


def _sin_faccion(orden: dict[str, Any]) -> dict[str, Any]:
	"""La orden sin el campo de facción, para comparar."""
	return {k: v for k, v in orden.items() if k != "faccion"}


def modo_mods(robot: "Robot", semilla: int) -> dict[str, Any]:
	"""Gestor de mods con los dos mods de ejemplo: detalle, exportar, desactivar, activar, desinstalar, instalar desde ZIP y jugar su escenario."""
	from omnigenesis.nucleo import rutas
	from omnigenesis.servicios import gestor_mods

	cuenta: dict[str, Any] = {}
	sesion = robot.sesion

	def abrir_mods() -> Any:
		robot.cerrar_hasta(1)
		robot.escoger(tr("Mods"), True)
		return robot.cima()

	def de_fila(identificador: str, etiqueta: str, si: bool = True) -> None:
		tabla = abrir_mods()
		posicion = next((i for i, (ident, _c) in enumerate(tabla.filas) if ident == identificador), -1)
		if posicion < 0:
			return
		robot.elegir(tabla, posicion)
		robot.tecla(pygame.K_SPACE)
		robot.tecla(pygame.K_TAB)
		if isinstance(robot.cima(), menus.Lector):
			robot._visitar_lector(robot.cima())
		robot.tecla(pygame.K_RETURN)
		robot.escoger(tr(etiqueta), True)
		if robot._es_confirmacion(robot.cima()):
			robot._confirmar(si)
		robot.revisar()

	def estado() -> dict[str, str]:
		return {m.id: ("errores" if m.errores else ("activo" if m.activo else "desactivado")) for m in gestor_mods.listar(sesion.cfg)}

	robot.lugar = ["mods"]
	abrir_mods()
	cuenta["al_empezar"] = estado()
	robot.limite_barrido = 0.0
	# Acciones generales: avisos de contenido, carpeta y editor (los programas externos están sustituidos).
	for etiqueta in ("Avisos de contenido", "Abrir la carpeta de mods", "Abrir el editor de mods"):
		abrir_mods()
		robot.tecla(pygame.K_n, 0, "n")
		robot.escoger(tr(etiqueta), True)
		if isinstance(robot.cima(), menus.Lector):
			robot._visitar_lector(robot.cima())
	for identificador in ("ejemplo_escenario", "ejemplo_leyes"):
		de_fila(identificador, "Exportar a un ZIP")
	exportados = sorted(rutas.exportaciones().glob("*.zip")) if rutas.exportaciones().is_dir() else []
	cuenta["exportados"] = [z.name for z in exportados]
	# Desactivar el mod del que depende el otro: el dependiente debe quedar rechazado o avisado, no romper nada.
	de_fila("ejemplo_leyes", "Activar o desactivar")
	cuenta["sin_leyes"] = estado()
	cuenta["escenario_sin_dependencia"] = "ejemplo_delta" in sesion.contenido.de("escenarios") or any("delta" in i for i in sesion.contenido.de("escenarios"))
	de_fila("ejemplo_leyes", "Activar o desactivar")
	cuenta["reactivado"] = estado()
	# Desinstalar y volver a instalar desde el ZIP exportado.
	de_fila("ejemplo_escenario", "Desinstalar", True)
	cuenta["desinstalado"] = estado()
	zip_escenario = next((z for z in exportados if "escenario" in z.name), None)
	if zip_escenario is not None:
		abrir_mods()
		robot.tecla(pygame.K_n, 0, "n")
		robot.escoger(tr("Instalar un mod desde un archivo ZIP"), True)
		formulario = robot.cima()
		if isinstance(formulario, menus.Formulario):
			# Primero una ruta que no existe (debe explicarlo sin romperse) y después la buena.
			robot.cambiando_idioma = True
			robot._visitar_formulario(formulario, 0, {"ruta": str(zip_escenario) + ".no_existe"})
			robot.revisar()
			robot.cerrar_hasta(1)
			abrir_mods()
			robot.tecla(pygame.K_n, 0, "n")
			robot.escoger(tr("Instalar un mod desde un archivo ZIP"), True)
			formulario = robot.cima()
			if isinstance(formulario, menus.Formulario):
				robot._visitar_formulario(formulario, 0, {"ruta": str(zip_escenario)})
			robot.revisar()
			robot.cambiando_idioma = False
	cuenta["reinstalado"] = estado()
	robot.cerrar_hasta(1)
	# Se juega el escenario del mod y se comprueba que su contenido está en las pantallas.
	propios = [i for i, e in sesion.contenido.de("escenarios").items() if not e.get("prueba") and str(e.get("_mod", "")) or "delta" in i]
	del_mod = [i for i in sesion.contenido.de("escenarios") if i not in ESCENARIOS_BASE]
	cuenta["escenarios_del_mod"] = del_mod or propios
	leyes_del_mod = [i for i in sesion.contenido.de("leyes") if i.startswith(("ejemplo", "mod_")) or i not in LEYES_BASE]
	cuenta["leyes_del_mod"] = leyes_del_mod
	if cuenta["escenarios_del_mod"]:
		robot.nueva_partida("esc:" + cuenta["escenarios_del_mod"][0], semilla, 2, nombre="Con mods")
		robot.jugar(40, True, 30, 60.0, idiomas=True)
		cuenta["partida"] = robot.estado_final()
		cuenta["mods_de_la_partida"] = list(sesion.partida.mods_activos)
		if leyes_del_mod:
			filas = robot.filas_de("leyes", [])
			cuenta["ley_del_mod_en_pantalla"] = any(ley in filas for ley in leyes_del_mod)
	robot.sucesos.append(f"mods: {json.dumps(cuenta, ensure_ascii=False, default=str)}")
	return cuenta


def modo_servicios(robot: "Robot", semilla: int) -> dict[str, Any]:
	"""Guardado rápido, autoguardado, copia de seguridad, borrar, continuar, opciones que cambian de verdad, restablecer y salir."""
	sesion = robot.sesion
	cuenta: dict[str, Any] = {}
	robot.nueva_partida("antigua", semilla, 3, nombre="Servicios")
	cuenta["teclas_generales"] = robot.teclas_generales()
	robot.turnos(12, True)
	p = sesion.partida
	# Autoguardado: tras doce turnos debe haber al menos dos, y el más reciente es de un turno múltiplo de cinco.
	fichas = {f.ranura: f for f in persistencia.listar()}
	cuenta["ranuras_tras_12_turnos"] = sorted(fichas)
	cuenta["autoguardado_turno"] = fichas[persistencia.RANURA_AUTO].turno if persistencia.RANURA_AUTO in fichas else None
	robot.guardar_rapido()
	turno_guardado = p.turno
	huella_guardada = persistencia.huella(sesion.partida)
	ranura = sesion.ranura
	if persistencia.RANURA_AUTO in fichas:
		cuenta["carga_autoguardado"] = robot.cargar_por_pantalla(persistencia.RANURA_AUTO)
		cuenta["turno_del_autoguardado_cargado"] = sesion.partida.turno
		cuenta["ranura_tras_cargar_autoguardado"] = sesion.ranura
	cuenta["carga_principal"] = robot.cargar_por_pantalla(ranura)
	cuenta["principal_identica"] = not [d for d in _diferencias(json.loads(json.dumps(serial.a_dict(sesion.partida), default=str)), json.loads(json.dumps(serial.a_dict(persistencia.cargar(ranura)), default=str))) if not d.startswith(BENIGNAS)]
	cuenta["turno_principal"] = sesion.partida.turno
	del huella_guardada
	# Copia de seguridad: se juega, se guarda otra vez (la anterior pasa a copia), se estropea el archivo y se carga.
	robot.turnos(3, True)
	robot.guardar_rapido()
	turno_segundo = sesion.partida.turno
	archivo = persistencia.ruta_de(ranura)
	datos = archivo.read_bytes()
	archivo.write_bytes(datos[: len(datos) // 2])
	robot.cambiando_idioma = True
	# La lista de partidas debe marcarla como dañada y explicarlo en su detalle.
	robot.al_centro()
	robot.tecla(pygame.K_ESCAPE)
	robot.escoger(tr("Cargar otra partida"), True)
	tabla = robot.cima()
	if isinstance(tabla, interprete.PantallaVista):
		fila = next((celdas for ident, celdas in tabla.filas if ident == ranura), None)
		cuenta["marcada_como_danada"] = bool(fila) and tr("{nombre} (dañada)", nombre="x").split("x")[1].strip() in str(fila[0])
	robot.al_centro()
	cuenta["carga_con_archivo_roto"] = robot.cargar_por_pantalla(ranura)
	robot.cambiando_idioma = False
	cuenta["turno_recuperado"] = sesion.partida.turno if sesion.partida else None
	cuenta["turnos_guardados"] = [turno_guardado, turno_segundo]
	robot.revisar()
	cuenta["aviso_de_copia_dicho"] = robot.cuentas.get("aviso_copia", 0)
	# Guardar con otro nombre y borrar esa copia desde la lista de partidas.
	robot.menu_partida()
	antes = {f.ranura for f in persistencia.listar()}
	cuenta["copia_creada"] = next((f.ranura for f in persistencia.listar() if f.nombre.startswith("Copia turno")), None)
	cuenta["ranura_tras_guardar_como"] = sesion.ranura
	# «Guardar con otro nombre» deja la partida en la ranura nueva: se borra la antigua, que ya no es la actual.
	copia = ranura if cuenta["copia_creada"] and sesion.ranura != ranura else None
	if copia:
		ranura_actual = sesion.ranura
		robot.al_centro()
		robot.tecla(pygame.K_ESCAPE)
		robot.escoger(tr("Cargar otra partida"), True)
		tabla = robot.cima()
		posicion = next((i for i, (ident, _c) in enumerate(tabla.filas) if ident == copia), -1) if isinstance(tabla, interprete.PantallaVista) else -1
		if posicion >= 0:
			robot.elegir(tabla, posicion)
			robot.tecla(pygame.K_RETURN)
			robot.escoger(tr("Borrar"), True)
			if robot._es_confirmacion(robot.cima()):
				robot._confirmar(False)
			robot.tecla(pygame.K_RETURN) if robot.cima() is tabla else None
			if robot.cima() is not tabla:
				robot.escoger(tr("Borrar"), True)
			if robot._es_confirmacion(robot.cima()):
				robot._confirmar(True)
		robot.al_centro()
		cuenta["copia_borrada"] = copia not in {f.ranura for f in persistencia.listar()}
		cuenta["ranura_actual_intacta"] = ranura_actual in {f.ranura for f in persistencia.listar()}
	del antes
	# Opciones que cambian la forma de hablar: mucho detalle, cifras completas y sin posición en los menús; un barrido corto así.
	cambios = [("voz", "voz.detalle", "mucho"), ("juego", "juego.numeros", "cifras"), ("voz", "voz.posicion_menus", False), ("juego", "juego.velocidad_auto", 0.5),
		("juego", "juego.confirmar_irreversibles", False), ("juego", "juego.agrupar_avisos", False), ("voz", "voz.max_avisos_dichos", 3)]
	cuenta["opciones_cambiadas"] = {}
	for seccion, clave, valor in cambios:
		try:
			antes_valor = sesion.cfg.get(clave)
		except Exception:
			cuenta["opciones_cambiadas"][clave] = "no existe"
			continue
		hecho = robot.cambiar_opcion(seccion, clave, valor)
		cuenta["opciones_cambiadas"][clave] = f"{antes_valor!r} -> {sesion.cfg.get(clave)!r}" + ("" if hecho else " (no se pudo por pantalla)")
	robot.barrido(45.0, "con otras opciones")
	robot.turnos(5, True)
	# Avance de varios turnos con cantidad escrita y avance automático de verdad.
	robot.al_centro()
	turno = sesion.partida.turno
	robot.tecla(pygame.K_F9)
	if robot.escoger(tr("Otra cantidad"), True) and isinstance(robot.cima(), menus.Formulario):
		robot._visitar_formulario(robot.cima(), 0, {"n": 7})
	robot.leer_dialogos()
	robot.al_centro()
	cuenta["avance_de_siete"] = sesion.partida.turno - turno
	turno = sesion.partida.turno
	robot.tecla(pygame.K_F10)
	automatica = robot.cima()
	pasos = 0
	while isinstance(robot.cima(), interprete.Automatica) and pasos < 12:
		robot.bombear(0.6)
		pasos += 1
	if robot.cima() is automatica:
		robot.tecla(pygame.K_SPACE)
	robot.leer_dialogos()
	robot.al_centro()
	cuenta["avance_automatico_turnos"] = sesion.partida.turno - turno
	# Restablecer todas las opciones: no debe olvidar quién eres ni volver a preguntar lo del primer arranque.
	nombre_antes = sesion.cfg.get("general.nombre_jugador")
	robot.al_centro()
	robot.tecla(pygame.K_ESCAPE)
	robot.escoger(tr("Opciones"), True)
	robot.escoger(tr("Restablecer todas las opciones"), True)
	if robot._es_confirmacion(robot.cima()):
		robot._confirmar(True)
	robot.al_centro()
	cuenta["tras_restablecer"] = {"detalle": sesion.cfg.get("voz.detalle"), "nombre_conservado": sesion.cfg.get("general.nombre_jugador") == nombre_antes,
		"primera_vez_no_vuelve": aplicacion.primera_vez(sesion) is None, "idioma": i18n.codigo()}
	sesion.cfg.poner("general.idioma", "es")
	sesion.cargar_idioma()
	# Volver al menú principal, «Continuar» y salir.
	turno = sesion.partida.turno
	robot.al_centro()
	robot.tecla(pygame.K_ESCAPE)
	robot.escoger(tr("Volver al menú principal"), True)
	robot.leer_dialogos()
	cuenta["en_menu_principal"] = sesion.partida is None and len(robot.app.pila) == 1
	menu = robot.cima()
	cuenta["primera_opcion"] = menu.opciones[0].texto if isinstance(menu, menus.Menu) and menu.opciones else ""
	robot.elegir(menu, 0)
	robot.tecla(pygame.K_RETURN)
	robot.leer_dialogos()
	cuenta["continuar_carga_el_turno"] = sesion.partida.turno if sesion.partida else None
	cuenta["turno_al_salir_al_menu"] = turno
	robot.al_centro()
	robot.tecla(pygame.K_ESCAPE)
	robot.escoger(tr("Volver al menú principal"), True)
	robot.leer_dialogos()
	robot.escoger(tr("Salir"), True)
	robot.leer_dialogos()
	cuenta["juego_cerrado"] = not robot.app.activo
	robot.revisar()
	robot.sucesos.append(f"servicios: {json.dumps(cuenta, ensure_ascii=False, default=str)}")
	return cuenta


ESCENARIOS_BASE: set[str] = set()
LEYES_BASE: set[str] = set()


def principal() -> None:
	"""Entrada por línea de órdenes."""
	analizador = argparse.ArgumentParser(description=__doc__.split("\n")[0])
	analizador.add_argument("modo", choices=["campana", "mods", "servicios"])
	analizador.add_argument("--turnos", type=int, default=2500)
	analizador.add_argument("--semilla", type=int, default=0)
	analizador.add_argument("--inicio", default="cosmogenesis")
	analizador.add_argument("--rivales", type=int, default=3)
	analizador.add_argument("--barrido-cada", type=int, default=150)
	analizador.add_argument("--segundos-barrido", type=float, default=90.0)
	analizador.add_argument("--salida", default="")
	analizador.add_argument("--guerra", action="store_true")
	analizador.add_argument("--victorias", default="")
	analizador.add_argument("--mundo", default="")
	analizador.add_argument("--crisis", default="normal")
	analizador.add_argument("--fisica", default="simplificada")
	analizador.add_argument("--sin-menu", action="store_true")
	analizador.add_argument("--episodios", action="store_true")
	analizador.add_argument("--hundimiento", action="store_true")
	analizador.add_argument("--hasta-ascension", action="store_true", help="Juega hasta 40 turnos después de elegir camino de trascendencia (--turnos es el tope).")
	analizador.add_argument("--medir-avance", action="store_true", help="En cada era mide, en una rama, cuántos turnos recorre «avanzar 50».")
	analizador.add_argument("--dificultad", default="normal")
	analizador.add_argument("--continuar", action="store_true", help="No crea partida: carga por la pantalla de partidas la más avanzada de OMNIGENESIS_DATA y sigue con ella.")
	analizador.add_argument("--guerras-reales", action="store_true", help="Con --episodios: las guerras se libran en la propia campaña, no en una rama.")
	argumentos = analizador.parse_args()
	semilla = argumentos.semilla or secrets.randbelow(2 ** 31)
	salida = Path(argumentos.salida) if argumentos.salida else RAIZ / "build" / "verificacion" / f"{argumentos.inicio}_{semilla}"
	print(f"Semilla {semilla}. Salida en {salida}", flush=True)
	if argumentos.modo == "mods":
		# Los mods de ejemplo se copian a la carpeta de usuario de esta verificación (la expansión grande no: este frente es el contenido base).
		import shutil
		from omnigenesis.nucleo import datos, rutas
		base = datos.cargar(con_mods=False)
		ESCENARIOS_BASE.update(base.de("escenarios"))
		LEYES_BASE.update(base.de("leyes"))
		for nombre in ("ejemplo_leyes", "ejemplo_escenario"):
			shutil.copytree(rutas.datos() / "mods" / nombre, rutas.mods() / nombre, dirs_exist_ok=True)
	robot = Robot(salida, semilla)
	robot.primera_vez()
	robot.sesion.cfg.poner("general.idioma", "es")
	robot.sesion.cargar_idioma()
	if argumentos.modo == "mods":
		cuenta = modo_mods(robot, semilla)
		informe = robot.informe()
		print(json.dumps(cuenta, ensure_ascii=False, default=str)[:3000])
		print(f"Problemas: {len(informe['problemas'])}")
		robot.sesion.cerrar()
		return
	if argumentos.modo == "servicios":
		cuenta = modo_servicios(robot, semilla)
		informe = robot.informe()
		print(json.dumps(cuenta, ensure_ascii=False, default=str)[:4000])
		print(f"Problemas: {len(informe['problemas'])}")
		return
	if argumentos.continuar:
		fichas = [f for f in persistencia.listar() if not getattr(f, "problema", "")]
		ficha = max(fichas, key=lambda f: getattr(f, "turno", 0))
		if not robot.cargar_por_pantalla(ficha.ranura):
			interprete.mostrar(robot.app, aplicacion.cargar(robot.sesion, ficha.ranura))
			robot.leer_dialogos()
		p = robot.sesion.partida
		robot.eras = {p.era_mundo: p.turno}
		print(f"Continúa «{ficha.ranura}» en el turno {p.turno}, era {p.era_mundo}", flush=True)
		robot.jugar(argumentos.turnos, not argumentos.guerra, argumentos.barrido_cada, argumentos.segundos_barrido, episodios=argumentos.episodios,
			hasta_ascension=argumentos.hasta_ascension, medir_avance=argumentos.medir_avance, guerras_reales=argumentos.guerras_reales)
		informe = robot.informe()
		print(json.dumps({k: informe[k] for k in ("minutos", "teclas", "partida")}, ensure_ascii=False, default=str))
		print(f"Problemas: {len(informe['problemas'])}")
		robot.sesion.cerrar()
		return
	if not argumentos.sin_menu:
		robot.recorrer_menu_principal()
		robot.informe()
		print(f"Menú principal recorrido: {len(robot.generales)} opciones, {len(robot.problemas)} problemas", flush=True)
	robot.nueva_partida(argumentos.inicio, semilla, argumentos.rivales, [v for v in argumentos.victorias.split(",") if v], argumentos.mundo,
		crisis=argumentos.crisis, fisica=argumentos.fisica, dificultad=argumentos.dificultad, guerras="normal" if argumentos.guerra else "ninguna")
	if argumentos.hundimiento:
		robot.turnos(10, True)
		print(robot.episodio_hundimiento(argumentos.turnos))
	else:
		robot.jugar(argumentos.turnos, not argumentos.guerra, argumentos.barrido_cada, argumentos.segundos_barrido, episodios=argumentos.episodios,
			hasta_ascension=argumentos.hasta_ascension, medir_avance=argumentos.medir_avance, guerras_reales=argumentos.guerras_reales)
	informe = robot.informe()
	print(json.dumps({k: informe[k] for k in ("minutos", "teclas", "partida")}, ensure_ascii=False, default=str))
	print(f"Órdenes del motor sin dar por pantalla: {len(informe['ordenes_sin_pantalla'])} de {len(informe['ordenes_del_motor'])}")
	print(f"Problemas: {len(informe['problemas'])}")
	robot.sesion.cerrar()


if __name__ == "__main__":
	principal()
