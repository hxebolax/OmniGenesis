"""Interfaz nativa del juego: una ventana de Windows con controles que lee el lector de pantalla.

Presenta exactamente lo mismo que la interfaz hablada, porque interpreta la misma capa común
(``presentacion``): cada cosa neutra se convierte aquí en un panel o en un diálogo nativo.

- ``Eleccion``, ``Vista`` y ``Documento`` son **paneles** que se apilan en la ventana; solo se ve
  el de arriba, y Escape vuelve al anterior devolviendo el foco a donde estaba.
- ``Formulario``, ``Narracion``, ``Tarea`` y ``Pregunta`` son **diálogos modales**.
- ``Mensaje`` se anuncia con la voz, queda en la barra de estado y en un historial consultable.
- ``Control`` son órdenes para la propia ventana (volver, salir, abrir una dirección...).

La voz solo dice lo que el lector no puede saber por sí mismo (el resultado de una orden, los
avisos del turno); lo que hay en los controles lo lee el lector de pantalla.

Los diálogos se abren por ``modal``, que en las pruebas no los muestra: un «conductor» los
maneja por código. Así se prueba todo sin bucle de eventos.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from typing import Any, Callable

import wx

from ..nucleo import i18n, registro
from .. import config as configuracion
from ..nucleo.i18n import tr
from ..nucleo.version import NOMBRE_JUEGO
from ..presentacion import aplicacion
from ..presentacion import hitos, textos
from ..presentacion import modelo as M
from .accesibilidad import ayuda as ayuda_contextual
from .accesibilidad import dialogos, idioma, teclado, visual
from .accesibilidad import voz as voz_plantillas
from .accesibilidad.composicion import PreferenciasLectura
from .dialogos_juego import DialogoAutomatico, DialogoHistorial, DialogoNarracion, DialogoPregunta, DialogoTarea
from .formulario import Aceleradores, DialogoFormulario
from .vista import PanelBase, PanelDocumento, PanelEleccion, PanelVista

log = logging.getLogger(__name__)

# Nombres de tecla de las opciones del jugador -> como los escribe wx en un menú.
TECLAS_WX = {"ctrl": "Ctrl", "control": "Ctrl", "alt": "Alt", "mayús": "Shift", "mayus": "Shift", "shift": "Shift", "intro": "Enter", "enter": "Enter",
	"espacio": "Space", "repág": "PgUp", "avpág": "PgDn", "re pág": "PgUp", "av pág": "PgDn", "supr": "Del", "escape": "Esc", "inicio": "Home", "fin": "End"}
# Atajos que no se pueden usar en esta ventana: los necesita la accesibilidad o Windows.
RESERVADOS = {"Ctrl+H", "F10", "Shift+F10", "Alt+F4", "Alt+Space"} | {f"Ctrl+{n}" for n in "1234567890"}
MAX_HISTORIAL = 300


def atajo_wx(texto: str) -> str:
	"""Convierte «Ctrl+Mayús+R» en «Ctrl+Shift+R». Devuelve cadena vacía si no vale o está reservado."""
	partes = [parte.strip() for parte in texto.split("+") if parte.strip()]
	if not partes:
		return ""
	convertidas = [TECLAS_WX.get(parte.lower(), parte if len(parte) > 1 else parte.upper()) for parte in partes]
	resultado = "+".join(convertidas)
	return "" if resultado in RESERVADOS else resultado


def tecla_de_atajo(nombre: str) -> tuple[int, int] | None:
	"""Código de acelerador para un atajo neutro de menú («f5»): solo teclas de función, que no estorban al escribir."""
	nombre = nombre.lower()
	if nombre.startswith("f") and nombre[1:].isdigit() and 1 <= int(nombre[1:]) <= 12 and int(nombre[1:]) != 10:
		return wx.ACCEL_NORMAL, wx.WXK_F1 + int(nombre[1:]) - 1
	return None


class VentanaJuego(wx.Frame):
	"""Ventana principal de la interfaz nativa."""

	def __init__(self, sesion: Any, pruebas: bool = False) -> None:
		super().__init__(None, title=NOMBRE_JUEGO, size=wx.Size(980, 700), name=NOMBRE_JUEGO)
		self.sesion = sesion
		self.pruebas = pruebas
		self.pila: list[PanelBase] = []
		self.historial: list[str] = []
		# En las pruebas, función que maneja un diálogo por código y devuelve su resultado (o None para lo de serie).
		self.conductor: Callable[[wx.Dialog], int | None] | None = None
		self._firma_menus: tuple[Any, ...] = ()
		self._firma_acciones: tuple[Any, tuple[str, ...]] = (None, ("",))
		self._con_partida: list[wx.MenuItem] = []
		self._ids_atajos: list[int] = []
		self._cerrando = False
		self._dirigir_voz_de_plantillas()
		tamano = int(sesion.opcion("accesibilidad.tamano_fuente", 12) or 12)
		fuente = self.GetFont()
		if tamano != fuente.GetPointSize() and 8 <= tamano <= 36:
			fuente.SetPointSize(tamano)
			self.SetFont(fuente)
		self.zona = wx.Panel(self)
		self.zona.SetSizer(wx.BoxSizer(wx.VERTICAL))
		self.CreateStatusBar()
		self._crear_menus()
		self.Bind(wx.EVT_CHAR_HOOK, self._al_pulsar)
		self.Bind(wx.EVT_CLOSE, self._al_cerrar)
		self.reloj = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._al_reloj, self.reloj)
		if not pruebas:
			self.reloj.Start(1000)
		sesion.oyentes.append(self._al_cambiar_sesion)
		self.mostrar(aplicacion.al_arrancar(sesion))

	# --- Voz y sonido ------------------------------------------------------------

	def _dirigir_voz_de_plantillas(self) -> None:
		"""Las piezas de accesibilidad (lectura por columnas, Ctrl+H, progreso) hablan por la misma voz que el juego."""
		voz = self.sesion.audio.voz

		def emitir(texto: str, interrumpir: bool) -> None:
			voz.decir(texto, interrumpir, False)

		voz_plantillas._emitir = emitir

	def decir(self, texto: str, interrumpir: bool = True) -> None:
		"""Anuncia algo que el lector no puede saber solo, y lo deja en la barra de estado y en el historial."""
		if not texto:
			return
		self.historial.append(texto)
		del self.historial[:-MAX_HISTORIAL]
		if self.GetStatusBar():
			self.SetStatusText(texto.replace("\n", " ")[:300])
		self.sesion.audio.voz.con_foco = self.IsActive() or self.pruebas
		self.sesion.audio.decir(texto, interrumpir, True)

	def son(self, nombre: str) -> None:
		"""Hace sonar un sonido del catálogo; un sonido que falta nunca rompe nada."""
		try:
			self.sesion.audio.sonar(nombre)
		except Exception:
			log.debug("No se pudo sonar %s", nombre, exc_info=True)

	def preferencias_lectura(self) -> PreferenciasLectura:
		"""Qué se dice al leer una celda con las flechas, según la opción del jugador."""
		modo = str(self.sesion.opcion("accesibilidad.lectura_columnas", "todas") or "todas")
		return PreferenciasLectura(numero_fila=bool(self.sesion.opcion("accesibilidad.anunciar_posicion", True)) and modo == "todas", cabecera=modo == "todas", contenido=True)

	def seguro(self, funcion: Callable[[], Any]) -> Any:
		"""Ejecuta algo sin dejar que un error cierre el juego: se registra, suena y se dice."""
		try:
			return funcion()
		except Exception:
			log.exception("Error en la interfaz nativa")
			self.son("error")
			self.decir(tr("Ha ocurrido un error; ha quedado registrado. Puedes seguir jugando."))
			return None

	# --- Pila de paneles -------------------------------------------------------------

	def cima(self) -> PanelBase | None:
		"""Panel visible."""
		return self.pila[-1] if self.pila else None

	def _apilar(self, panel: PanelBase) -> None:
		"""Pone un panel encima y le da el foco, recordando dónde estaba el foco en el anterior."""
		anterior = self.cima()
		if anterior is not None:
			foco = wx.Window.FindFocus()
			anterior.foco_guardado = foco if foco is not None and anterior.IsDescendant(foco) else None
			anterior.Hide()
		self.zona.GetSizer().Add(panel, 1, wx.EXPAND)
		self._aplicar_contraste(panel)
		self.pila.append(panel)
		self._al_cambiar_pila()

	def _quitar(self, panel: PanelBase) -> None:
		"""Retira un panel de la ventana."""
		panel.Hide()
		self.zona.GetSizer().Detach(panel)
		if self.pruebas:
			panel.Destroy()
		else:
			panel.DestroyLater()

	def volver(self, niveles: int = 1, hasta: int = 1, refrescar: bool = True) -> None:
		"""Cierra paneles de arriba y vuelve al anterior, con el foco donde estaba."""
		quitados = 0
		while quitados < niveles and len(self.pila) > hasta:
			self._quitar(self.pila.pop())
			quitados += 1
		if quitados:
			cima = self.cima()
			if cima is not None and refrescar:
				cima.refrescar()
			self._al_cambiar_pila(restaurar_foco=True)

	def _titular(self, cima: Any) -> None:
		"""Pone en la barra de título el de la pantalla de arriba (cambia con cada turno)."""
		titulo = cima.titulo()
		# El menú principal ya lleva el nombre del juego: no se repite.
		nuevo = titulo if titulo and NOMBRE_JUEGO in titulo else (f"{titulo} - {NOMBRE_JUEGO}" if titulo else NOMBRE_JUEGO)
		if nuevo != self.GetTitle():
			self.SetTitle(nuevo)

	def _al_cambiar_pila(self, restaurar_foco: bool = False) -> None:
		"""Enseña el panel de arriba, le da el foco y pone al día título, atajos y menús."""
		cima = self.cima()
		if cima is None:
			return
		cima.Show()
		self.zona.Layout()
		self._titular(cima)
		destino = cima.foco_guardado if restaurar_foco and cima.foco_guardado else cima.control_inicial()
		if destino and not self.pruebas:
			dialogos.enfocar(destino)
		entradas = []
		# Si una tecla del panel ya es el atajo de un menú (F6 guarda en los dos sitios), manda el menú.
		de_menus = {self.sesion.cfg.atajo(accion).lower() for accion in configuracion.ATAJOS}
		for nombre, funcion in cima.atajos().items():
			codigo = tecla_de_atajo(nombre)
			if codigo is not None and nombre.lower() not in de_menus:
				entradas.append((codigo[0], codigo[1], lambda f=funcion: self.seguro(lambda: self.mostrar(f()))))
		self._ids_atajos = teclado.instalar_atajos(self, entradas)
		self.actualizar_menus()

	# --- Intérprete de la capa común ---------------------------------------------------

	def mostrar(self, cosa: Any) -> None:
		"""Presenta lo que devuelve una acción: una cosa, una lista de cosas o nada."""
		if cosa is None:
			return
		elementos = self._aplanar(cosa)
		mensajes = [e for e in elementos if isinstance(e, M.Mensaje)]
		paneles = [e for e in elementos if isinstance(e, (M.Vista, M.Eleccion, M.Documento))]
		modales = [e for e in elementos if isinstance(e, (M.Formulario, M.Narracion, M.Tarea, M.Pregunta, M.Automatico))]
		for control in (e for e in elementos if isinstance(e, M.Control)):
			# Las órdenes a la ventana se cumplen antes de abrir lo que venga detrás.
			self._control(control)
		if mensajes:
			for sonido in dict.fromkeys(m.sonido for m in mensajes if m.sonido):
				self.son(sonido)
			self.decir(" ".join(m.texto for m in mensajes if m.texto), not all(m.sin_interrumpir for m in mensajes))
		# Los paneles se apilan al revés para que el primero quede arriba; los diálogos van en orden.
		for elemento in reversed(paneles):
			self._apilar(self._panel(elemento))
		for elemento in modales:
			self._modal_de(elemento)
		cima = self.cima()
		if cima is not None and not paneles:
			cima.refrescar()
			self._titular(cima)
			self.actualizar_menus()

	def _aplanar(self, cosa: Any) -> list[Any]:
		"""Lista plana de lo que hay que presentar."""
		if isinstance(cosa, (list, tuple)):
			plana: list[Any] = []
			for elemento in cosa:
				plana.extend(self._aplanar(elemento))
			return plana
		return [] if cosa is None else [cosa]

	def _panel(self, cosa: Any) -> PanelBase:
		"""Panel nativo de una vista, un menú o un documento."""
		if isinstance(cosa, M.Vista):
			return PanelVista(self, cosa)
		if isinstance(cosa, M.Eleccion):
			return PanelEleccion(self, cosa)
		return PanelDocumento(self, cosa)

	def modal(self, dialogo: wx.Dialog) -> int:
		"""Ejecuta un diálogo. En las pruebas no se muestra: lo maneja el conductor."""
		if self.conductor is not None:
			respuesta = self.conductor(dialogo)
			if respuesta is not None:
				return respuesta
		if self.pruebas:
			return self._conducir_de_serie(dialogo)
		return dialogo.ShowModal()

	def _conducir_de_serie(self, dialogo: wx.Dialog) -> int:
		"""En las pruebas, sin conductor: acepta formularios, ejecuta tareas, salta narraciones y dice que sí."""
		if isinstance(dialogo, DialogoFormulario):
			return wx.ID_OK if dialogo.aceptar() else wx.ID_CANCEL
		if isinstance(dialogo, DialogoTarea):
			return dialogo.ejecutar_ahora()
		if isinstance(dialogo, DialogoPregunta):
			return wx.ID_YES
		if isinstance(dialogo, DialogoAutomatico):
			# Sin temporizador: unos pocos turnos seguidos, hasta que el juego pida parar.
			for _ in range(3):
				if not dialogo.dar_paso():
					break
		return wx.ID_CANCEL

	def _modal_de(self, cosa: Any) -> None:
		"""Abre el diálogo que corresponde y presenta lo que resulte al cerrarlo."""
		if isinstance(cosa, M.Formulario):
			dialogo = DialogoFormulario(self, cosa.titulo, cosa.campos, cosa.al_aceptar, cosa.previa, cosa.introduccion, cosa.etiqueta_aceptar,
				cosa.al_cambiar, con_cancelar=cosa.al_aceptar is not None, silencioso=self.pruebas)
			try:
				codigo = self.modal(dialogo)
				siguiente = dialogo.siguiente if codigo == wx.ID_OK else None
			finally:
				dialogo.Destroy()
			self.mostrar(siguiente)
		elif isinstance(cosa, M.Narracion):
			dialogo = DialogoNarracion(self, cosa.lineas, self._narrar, self.sesion.audio.callar, cosa.espera)
			try:
				self.modal(dialogo)
			finally:
				dialogo.Destroy()
			if cosa.al_terminar is not None:
				self.mostrar(cosa.al_terminar())
		elif isinstance(cosa, M.Automatico):
			dialogo = DialogoAutomatico(self, cosa, lambda mensajes: self.mostrar(list(mensajes)))
			try:
				self.modal(dialogo)
				pendiente, por_juego = dialogo.pendiente, dialogo.parado_por_juego
			finally:
				dialogo.Destroy()
			if por_juego:
				self.mostrar(pendiente)
			elif cosa.al_parar is not None:
				self.mostrar(cosa.al_parar())
		elif isinstance(cosa, M.Pregunta):
			dialogo = DialogoPregunta(self, cosa.texto, cosa.etiqueta_si, cosa.etiqueta_no)
			try:
				codigo = self.modal(dialogo)
			finally:
				dialogo.Destroy()
			if codigo == wx.ID_YES:
				self.mostrar(cosa.al_si())
		elif isinstance(cosa, M.Tarea):
			dialogo = DialogoTarea(self, cosa)
			try:
				self.modal(dialogo)
				resultado, error, cancelada = dialogo.resultado, dialogo.error, dialogo.cancelada.is_set()
			finally:
				dialogo.Destroy()
			from ..servicios.red import Cancelado
			if isinstance(error, Cancelado) or (cancelada and error is not None):
				self.decir(tr("Cancelado."))
				return
			self.mostrar(cosa.al_terminar(resultado, error))

	def _narrar(self, quien: str, texto: str, clave: str) -> str:
		"""Dice una línea narrada (voz grabada o generada si existe; si no, el lector) y devuelve el texto que se enseña."""
		hablante = "" if quien in ("", "Narrador") else tr(quien) + ": "
		mostrado = hablante + self.sesion.texto_narracion(texto)
		if clave and self.sesion.opcion("narracion.activada", True):
			como = self.sesion.audio.narrar(clave, texto, self.sesion.papel_de(quien), self.sesion.huecos_de(texto))
			if como != "lector":
				# Suena la grabación: el texto va al braille y al historial de la voz.
				self.sesion.audio.voz.mostrar(mostrado)
			self.historial.append(mostrado)
			return mostrado
		self.decir(mostrado)
		return mostrado

	def _control(self, control: M.Control) -> None:
		"""Órdenes para la propia ventana."""
		if control.accion == "volver":
			self.volver(max(1, control.niveles), refrescar=False)
		elif control.accion == "base":
			self.volver(len(self.pila), refrescar=False)
		elif control.accion == "inicio":
			self.sesion.cerrar_partida()
			self.volver(len(self.pila))
		elif control.accion == "refrescar":
			cima = self.cima()
			if cima is not None:
				cima.refrescar()
				self._titular(cima)
		elif control.accion == "salir":
			if self.pruebas:
				self._cerrando = True
			else:
				self.Close()
		elif control.accion == "abrir_url":
			try:
				if not self.pruebas:
					os.startfile(control.dato)  # type: ignore[attr-defined]
				self.decir(tr("Abriendo en tu navegador."))
			except (OSError, AttributeError):
				self.son("error")
				self.decir(tr("No se pudo abrir. La dirección es {url}", url=control.dato))

	def ejecutar_accion(self, panel: PanelVista, accion: M.Accion, identificador: str | None) -> None:
		"""Lleva a cabo una acción de una vista: comprueba, pide datos, confirma y da la orden."""
		if accion.necesita_fila and identificador is None:
			self.son("error")
			self.decir(tr("Elige antes un elemento de la lista."))
			return
		motivo = accion.disponible(identificador) if accion.disponible else ""
		if motivo:
			self.son("error")
			self.decir(motivo)
			return
		if accion.abrir is not None:
			self.mostrar(accion.abrir(identificador))
			return
		if accion.orden is None:
			return
		valores: dict[str, Any] = {}
		campos = list(accion.campos(identificador)) if accion.campos else []
		if campos:
			previa = (lambda v: accion.previa(identificador, v)) if accion.previa else None
			dialogo = DialogoFormulario(self, accion.titulo or accion.etiqueta, campos, None, previa, silencioso=self.pruebas)
			try:
				if self.modal(dialogo) != wx.ID_OK or dialogo.resultado is None:
					return
				valores = dialogo.resultado
			finally:
				dialogo.Destroy()
		elif accion.previa is not None and not accion.confirmar:
			self.decir(accion.previa(identificador, {}))
		pregunta = accion.confirmar(identificador, valores) if accion.confirmar else ""
		if pregunta and self.sesion.opcion("juego.confirmar_irreversibles", True):
			confirmacion = DialogoPregunta(self, pregunta)
			try:
				if self.modal(confirmacion) != wx.ID_YES:
					return
			finally:
				confirmacion.Destroy()
		orden = accion.orden(identificador, valores)
		ok, texto, resultado = self.sesion.ordenar(orden)
		self.son("exito" if ok else "error")
		if panel in self.pila:
			panel.refrescar()
		self.decir(texto)
		self.sesion.avisar_cambio("orden")
		siguiente = resultado.datos.get("abrir") if resultado.datos else None
		if siguiente is not None:
			self.mostrar(siguiente)
		# Una voz puede explicar lo que se acaba de hacer (como mucho una frase por orden).
		explicacion = hitos.pendientes_tras_orden(self.sesion, orden, resultado) if ok else None
		if explicacion is not None:
			self.mostrar(explicacion)
		if ok:
			# Una victoria o la ascensión que esta orden acaba de traer tiene su cierre.
			self.mostrar(aplicacion.epilogo_pendiente(self.sesion))

	# --- Menús -------------------------------------------------------------------------

	def _crear_menus(self) -> None:
		"""Barra de menús. Las letras de sus títulos están reservadas en ``vista.LETRAS_MENUS``."""
		s = self.sesion
		barra = wx.MenuBar()
		self.menu_partida = wx.Menu()
		self.menu_ir = wx.Menu()
		self.menu_acciones = wx.Menu()
		self.menu_ver = wx.Menu()
		self.menu_ayuda = wx.Menu()
		con = self._con_partida
		letras = Aceleradores("")
		con.append(self._elemento(self.menu_partida, letras, tr("Pasar al turno siguiente"), "turno_siguiente", lambda: aplicacion.pasar_turno(s, 1), tr("Avanza el tiempo un turno.")))
		con.append(self._elemento(self.menu_partida, letras, tr("Avanzar varios turnos..."), "", lambda: aplicacion.avanzar_varios(s), tr("Avanza varios turnos; se detiene ante un aviso importante o una decisión.")))
		con.append(self._elemento(self.menu_partida, letras, tr("Avance automático"), "avance_automatico", lambda: aplicacion.avance_automatico(s), tr("El tiempo pasa solo, un turno cada pocos segundos, hasta que algo pida atención o pulses una tecla.")))
		self.menu_partida.AppendSeparator()
		con.append(self._elemento(self.menu_partida, letras, tr("Guardar"), "guardar", lambda: aplicacion.guardar_rapido(s), tr("Guarda la partida en su ranura.")))
		con.append(self._elemento(self.menu_partida, letras, tr("Guardado rápido"), "guardado_rapido", lambda: aplicacion.guardar_rapido(s), tr("Guarda en la ranura de la partida sin preguntar nada.")))
		con.append(self._elemento(self.menu_partida, letras, tr("Guardar con otro nombre..."), "", lambda: aplicacion.guardar_como(s), tr("Guarda en una ranura nueva.")))
		self._elemento(self.menu_partida, letras, tr("Cargar partida..."), "cargar", lambda: aplicacion.lista_partidas(s), tr("Elige una de tus partidas guardadas."))
		con.append(self._elemento(self.menu_partida, letras, tr("Reglas de esta partida"), "", lambda: aplicacion.reglas_partida(s), tr("Dificultad, física, semilla y mods.")))
		self.menu_partida.AppendSeparator()
		self._elemento(self.menu_partida, letras, tr("Opciones..."), "opciones", lambda: aplicacion.opciones_juego(s), tr("Voz, sonido, música, narración, juego, accesibilidad y teclas."))
		self._elemento(self.menu_partida, letras, tr("Mods..."), "", lambda: aplicacion.mods(s), tr("Activa, desactiva e instala mods."))
		self._elemento(self.menu_partida, letras, tr("Componentes y actualizaciones..."), "", lambda: aplicacion.menu_descargas(s), tr("Idiomas, voces, sonidos, música, mods y versiones nuevas."))
		self.menu_partida.AppendSeparator()
		con.append(self._elemento(self.menu_partida, letras, tr("Volver al menú principal"), "", self._al_menu_principal, tr("Guarda la partida y vuelve al menú principal.")))
		self._elemento(self.menu_partida, letras, tr("Salir"), "", lambda: M.Control("salir"), tr("Cierra el juego."))
		letras = Aceleradores("")
		self._elemento(self.menu_ver, letras, tr("Historial de mensajes..."), "", self._abrir_historial, tr("Todo lo que el juego ha anunciado, para repasarlo con calma."))
		self._elemento(self.menu_ver, letras, tr("Repetir lo último que se ha dicho"), "repetir", self._repetir, tr("Vuelve a decir el último anuncio."))
		self._elemento(self.menu_ver, letras, tr("Callar la voz"), "callar", lambda: self.sesion.audio.voz.callar(), tr("Corta lo que se esté diciendo."))
		con.append(self._elemento(self.menu_ver, letras, tr("Decir el turno, el año y la era"), "decir_fecha", lambda: M.Mensaje(aplicacion._situacion(s)), tr("Dice en qué momento de la partida estás.")))
		con.append(self._elemento(self.menu_ver, letras, tr("Resumen de la situación"), "resumen", lambda: self._ir_a("situacion"), tr("Abre el resumen de la situación.")))
		con.append(self._elemento(self.menu_ver, letras, tr("Decir el tesoro y el balance"), "decir_tesoro", lambda: aplicacion.decir_tesoro(s), tr("Dice cuánto hay en el tesoro y lo que entró y salió el último turno.")))
		self._elemento(self.menu_ver, letras, tr("Decir dónde estoy"), "donde_estoy", self._donde_estoy, tr("Dice en qué pantalla estás y qué elemento tienes elegido."))
		self._elemento(self.menu_ver, letras, tr("Buscar en la lista"), "buscar", self._buscar, tr("Lleva al campo de filtro de la tabla visible."))
		self._elemento(self.menu_ver, letras, tr("Mensaje anterior del historial"), "historial_anterior", lambda: self.sesion.audio.voz.repasar(-1) and None, tr("Repasa hacia atrás lo que el juego ha ido diciendo."))
		self._elemento(self.menu_ver, letras, tr("Mensaje siguiente del historial"), "historial_siguiente", lambda: self.sesion.audio.voz.repasar(1) and None, tr("Repasa hacia delante lo que el juego ha ido diciendo."))
		letras = Aceleradores("")
		self._elemento(self.menu_ayuda, letras, tr("Cómo se juega"), "", lambda: aplicacion.ayuda(s), tr("Una introducción, las teclas y consejos."))
		self._elemento(self.menu_ayuda, letras, tr("Teclas de esta ventana"), "", lambda: M.Documento(tr("Teclas de la interfaz nativa"), self.texto_teclas()), tr("Las teclas de la interfaz nativa."))
		self._elemento(self.menu_ayuda, letras, tr("Manual completo"), "manual", lambda: aplicacion.abrir_documento(s, "manual"), tr("Abre el manual en tu navegador."))
		self._elemento(self.menu_ayuda, letras, tr("Aprender los sonidos"), "", lambda: aplicacion.aprender_sonidos(s), tr("Escucha cada sonido del juego con su nombre y lo que significa."))
		self._elemento(self.menu_ayuda, letras, tr("Ayuda del control enfocado"), "ayuda_contextual", lambda: ayuda_contextual.describir_control_enfocado(self), tr("Dice para qué sirve el control que tiene el foco. También con Control H."))
		self._elemento(self.menu_ayuda, letras, tr("Poner una marca en el registro"), "marca_registro", self._marcar, tr("Apunta este momento en el registro, para informar de un fallo."))
		self._elemento(self.menu_ayuda, letras, tr("Acerca de {juego}", juego=NOMBRE_JUEGO), "", lambda: aplicacion.acerca_de(s), tr("La versión, el autor, dónde avisar de un fallo y cómo invitarle a un café."))
		barra.Append(self.menu_partida, tr("&Partida"))
		barra.Append(self.menu_ir, tr("&Ir"))
		barra.Append(self.menu_acciones, tr("A&cciones"))
		barra.Append(self.menu_ver, tr("&Ver"))
		barra.Append(self.menu_ayuda, tr("A&yuda"))
		self.SetMenuBar(barra)

	def _elemento(self, menu: wx.Menu, letras: Aceleradores, etiqueta: str, accion_atajo: str, funcion: Callable[[], Any], ayuda: str = "") -> wx.MenuItem:
		"""Añade un elemento de menú con su letra, su atajo configurable y su función protegida."""
		texto = letras.poner(etiqueta)
		atajo = atajo_wx(self.sesion.cfg.atajo(accion_atajo)) if accion_atajo else ""
		if atajo:
			texto += "\t" + atajo
		elemento = menu.Append(wx.ID_ANY, texto, ayuda)
		self.Bind(wx.EVT_MENU, lambda _e, f=funcion: self.seguro(lambda: self.mostrar(f())), elemento)
		return elemento

	def _vaciar(self, menu: wx.Menu) -> None:
		for elemento in list(menu.GetMenuItems()):
			# ``DestroyItem`` se lleva también el submenú, si lo tiene.
			menu.DestroyItem(elemento)

	def actualizar_menus(self) -> None:
		"""Pone al día «Ir» (secciones de la partida) y «Acciones» (las de la vista visible)."""
		s = self.sesion
		hay = s.partida is not None
		for elemento in self._con_partida:
			elemento.Enable(hay)
		cima = self.cima()
		acciones = cima.acciones_de_menu() if cima is not None else []
		# Rehacer un menú es lento: «Acciones» solo se rehace si cambia la pantalla o lo que ofrece.
		firma_acciones = (cima, tuple(etiqueta for etiqueta, _ayuda, _funcion in acciones))
		if firma_acciones[0] is not self._firma_acciones[0] or firma_acciones[1] != self._firma_acciones[1]:
			self._firma_acciones = firma_acciones
			self._vaciar(self.menu_acciones)
			letras = Aceleradores("")
			for etiqueta, ayuda, funcion in acciones:
				elemento = self.menu_acciones.Append(wx.ID_ANY, letras.poner(etiqueta), ayuda)
				self.Bind(wx.EVT_MENU, lambda _e, f=funcion: f(), elemento)
			if not acciones:
				vacio = self.menu_acciones.Append(wx.ID_ANY, letras.poner(tr("No hay acciones en esta pantalla")))
				vacio.Enable(False)
		firma = (hay, s.partida.fase if hay else "", s.partida.era_mundo if hay else "", len(s.partida.decisiones_pendientes) if hay else 0)
		if firma == self._firma_menus:
			return
		self._firma_menus = firma
		self._vaciar(self.menu_ir)
		letras = Aceleradores("")
		if not hay:
			vacio = self.menu_ir.Append(wx.ID_ANY, letras.poner(tr("Empieza o carga una partida")))
			vacio.Enable(False)
			return
		elemento = self.menu_ir.Append(wx.ID_ANY, letras.poner(tr("Centro de mando")), tr("Vuelve al centro de mando de la partida."))
		self.Bind(wx.EVT_MENU, lambda _e: self.seguro(self._al_centro), elemento)
		secciones = [seccion for seccion in aplicacion.secciones(s) if seccion.clave != "decisiones"]

		def anadir(menu: wx.Menu, letras_menu: Aceleradores, seccion: Any) -> None:
			elemento = menu.Append(wx.ID_ANY, letras_menu.poner(seccion.titulo), seccion.ayuda)
			self.Bind(wx.EVT_MENU, lambda _e, c=seccion.clave: self.seguro(lambda: self.mostrar(self._ir_a(c))), elemento)

		resto = [seccion for seccion in secciones if seccion.clave not in aplicacion.DIRECTAS]
		for seccion in secciones:
			if seccion.clave in aplicacion.DIRECTAS or len(resto) <= aplicacion.MAXIMO_SIN_AGRUPAR:
				anadir(self.menu_ir, letras, seccion)
		if len(resto) > aplicacion.MAXIMO_SIN_AGRUPAR:
			# Con muchas secciones, un submenú por área (las mismas del centro de mando): así cada
			# elemento conserva su letra de acceso y el menú no se hace interminable.
			for _clave, titulo, ayuda_grupo, modulos in aplicacion.GRUPOS:
				del_grupo = [seccion for seccion in resto if getattr(seccion, "modulo", "") in modulos]
				if not del_grupo:
					continue
				submenu = wx.Menu()
				letras_grupo = Aceleradores("")
				for seccion in del_grupo:
					anadir(submenu, letras_grupo, seccion)
				self.menu_ir.AppendSubMenu(submenu, letras.poner(tr(titulo)), tr(ayuda_grupo))

	def _al_centro(self) -> None:
		"""Cierra lo que haya encima del centro de mando (menú principal y centro son los dos primeros paneles)."""
		self.volver(len(self.pila), hasta=2 if self.sesion.partida is not None else 1)

	def _ir_a(self, clave: str) -> Any:
		"""Abre una sección desde cualquier sitio, sin dejar pantallas apiladas debajo."""
		self._al_centro()
		return aplicacion.seccion(self.sesion, clave)

	def _al_menu_principal(self) -> Any:
		self.sesion.autoguardar()
		return M.Control("inicio")

	def _abrir_historial(self) -> None:
		dialogo = DialogoHistorial(self, self.historial)
		try:
			self.modal(dialogo)
		finally:
			dialogo.Destroy()

	def _donde_estoy(self) -> Any:
		"""Dice la pantalla actual y, si es una tabla, el elemento elegido."""
		cima = self.cima()
		if cima is None:
			return None
		texto = cima.titulo() or NOMBRE_JUEGO
		lista = getattr(cima, "lista", None)
		if lista is not None:
			try:
				fila = lista.fila_actual() if hasattr(lista, "fila_actual") else lista.GetSelection()
				elegido = " ".join(lista.valores_fila(fila)[:1]) if hasattr(lista, "valores_fila") and fila >= 0 else (lista.GetString(fila) if fila >= 0 else "")
				if elegido:
					texto = tr("{pantalla}. Elegido: {elemento}", pantalla=texto, elemento=elegido)
			except Exception:
				log.debug("No se pudo leer el elemento elegido", exc_info=True)
		return M.Mensaje(texto)

	def _buscar(self) -> Any:
		"""Lleva el foco al filtro de la tabla visible, si la hay."""
		filtro = getattr(self.cima(), "filtro", None)
		if filtro is None:
			return M.Mensaje(tr("Esta pantalla no tiene nada que filtrar."))
		filtro.SetFocus()
		return None

	def _aplicar_contraste(self, raiz: wx.Window) -> None:
		"""Con la opción de alto contraste, texto blanco sobre fondo negro en todos los controles."""
		if not self.sesion.opcion("accesibilidad.alto_contraste", False):
			return
		pendientes = [raiz]
		while pendientes:
			control = pendientes.pop()
			try:
				control.SetBackgroundColour(wx.BLACK)
				control.SetForegroundColour(wx.WHITE)
			except Exception:
				log.debug("Control sin colores propios", exc_info=True)
			pendientes.extend(control.GetChildren())
		raiz.Refresh()

	def _repetir(self) -> None:
		if self.historial:
			self.sesion.audio.decir(self.historial[-1], True, False)

	def _marcar(self) -> Any:
		cima = self.cima()
		registro.marcar(type(cima).__name__ if cima else "")
		return M.Mensaje(tr("Marca añadida al registro de la sesión."), "marca")

	def texto_teclas(self) -> str:
		"""Teclas de la interfaz nativa, con los atajos que el jugador tenga puestos."""
		cfg = self.sesion.cfg
		return tr(
			"Tabulador y Mayúsculas más Tabulador pasan de un control a otro. Alt más la letra subrayada lleva a un control o abre un menú.\n"
			"En los menús de opciones: arriba y abajo cambian de opción e Intro la elige. Escape vuelve a la pantalla anterior.\n"
			"En las tablas: arriba y abajo cambian de fila; izquierda y derecha recorren las columnas; Control más un número lee esa columna; Intro abre las acciones; la tecla Aplicaciones abre el menú de acciones; F3 lleva al filtro.\n"
			"Control H dice para qué sirve el control enfocado.\n"
			"En el centro de mando: F2 resumen, F3 avisos, F4 decisiones pendientes, F5 pasar el turno, F6 guardar, F7 qué falta para la era siguiente, F8 consejos, F9 avanzar varios turnos y F10 avance automático.\n"
			"Pasar el turno desde cualquier pantalla: {turno}. Guardar: {guardar}. Cargar: {cargar}. Repetir lo último dicho: {repetir}. Callar la voz: {callar}. Marca en el registro: {marca}.",
			**{hueco: textos.atajo_legible(cfg.atajo(accion)) for hueco, accion in (("turno", "turno_siguiente"), ("guardar", "guardar"), ("cargar", "cargar"), ("repetir", "repetir"), ("callar", "callar"), ("marca", "marca_registro"))})

	# --- Eventos de la ventana -------------------------------------------------------------

	def _al_pulsar(self, evento: wx.KeyEvent) -> None:
		"""Escape vuelve (respetando los desplegables abiertos) y Control H da la ayuda del control."""
		tecla, modificadores = evento.GetKeyCode(), evento.GetModifiers()
		if modificadores == wx.MOD_CONTROL and tecla == ord("H"):
			ayuda_contextual.describir_control_enfocado(self)
			return
		if tecla == wx.WXK_ESCAPE and modificadores == wx.MOD_NONE:
			if dialogos.desplegable_abierto(wx.Window.FindFocus()):
				evento.Skip()
				return
			self.seguro(self.al_escape)
			return
		evento.Skip()

	def teclas_a_mano(self) -> list[str]:
		"""Teclas que la pantalla visible atiende por su cuenta (para la revisión de teclado y la ayuda)."""
		teclas = ["Escape", "Intro"]
		if isinstance(self.cima(), PanelVista):
			# F3 lleva al filtro solo en las tablas; en los menús puede ser un atajo del panel.
			teclas.append("F3")
		return teclas

	def al_escape(self) -> None:
		"""Escape: el atajo propio del panel si lo tiene; si no, volver al anterior."""
		cima = self.cima()
		if cima is None:
			return
		propio = cima.atajos().get("escape")
		if propio is not None:
			self.mostrar(propio())
		elif cima.escapable and len(self.pila) > 1:
			self.son("menu_atras")
			self.volver()

	def _al_cambiar_sesion(self, _que: str) -> None:
		"""La sesión avisa de un cambio (orden, turno): los menús se ponen al día."""
		if not self._cerrando:
			self.actualizar_menus()

	def _al_reloj(self, _evento: wx.TimerEvent) -> None:
		"""Cada segundo: tareas de fondo de la sesión y mantenimiento del audio."""
		self.seguro(lambda: self.sesion.paso(1.0))
		try:
			self.sesion.audio.actualizar()
		except Exception:
			log.debug("Fallo al actualizar el audio", exc_info=True)

	def _al_cerrar(self, evento: wx.CloseEvent) -> None:
		"""Cierre ordenado: la partida se guarda sola."""
		self._cerrando = True
		self.reloj.Stop()
		try:
			self.sesion.al_cerrar_ventana()
		except Exception:
			log.exception("Fallo al guardar al cerrar")
		if self._al_cambiar_sesion in self.sesion.oyentes:
			self.sesion.oyentes.remove(self._al_cambiar_sesion)
		evento.Skip()


def crear_aplicacion() -> wx.App:
	"""Crea la aplicación wx con la ayuda contextual y los botones estándar en el idioma del juego."""
	visual.activar_conciencia_dpi()
	app = wx.App(False)
	wx.HelpProvider.Set(wx.SimpleHelpProvider())
	if i18n.codigo() == "es":
		# Se conserva la referencia: si el Locale se destruye, los botones vuelven al inglés.
		app._idioma = idioma.fijar_idioma_espanol()
	return app


def ejecutar(sesion: Any) -> int:
	"""Abre la ventana nativa y juega hasta que se cierre."""
	app = crear_aplicacion()
	ventana = VentanaJuego(sesion)
	ventana.Show()
	# El motor de voz neuronal se comprueba aparte: la primera vez tarda y no debe retrasar la ventana.
	threading.Thread(target=sesion.audio.comprobar_narrador, name="narrador", daemon=True).start()
	if "--tras-actualizar" in sys.argv or "--actualizacion-fallida" in sys.argv:
		# Lo abre el instalador, que va escondido: sin esto Windows puede dejar la ventana detrás.
		ventana.Raise()
		ventana.RequestUserAttention()
	for tarea in aplicacion.tareas_al_arrancar(sesion):
		def buscar(tarea: Any = tarea) -> None:
			resultado: Any = None
			error: Exception | None = None
			try:
				resultado = tarea.trabajo(lambda *_a: None, lambda: False)
			except Exception as fallo:
				error = fallo
			siguiente = tarea.al_terminar(resultado, error)
			if siguiente is not None:
				wx.CallAfter(lambda: ventana.seguro(lambda: ventana.mostrar(siguiente)) if ventana else None)

		threading.Thread(target=buscar, name="actualizaciones", daemon=True).start()
	app.MainLoop()
	sesion.cerrar()
	return 0
