"""Diálogos propios del juego en la interfaz nativa: narración, tareas largas, preguntas e historial.

Todos separan lo que hacen de su ejecución modal, para poder manejarlos desde una prueba sin
mostrarlos: la narración con ``siguiente`` y ``saltar``, la tarea con ``ejecutar_ahora``.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Sequence

import wx

from ..nucleo.i18n import tr
from ..presentacion import modelo as M
from .accesibilidad import dialogos, nombres
from .accesibilidad.progreso import IndicadorProgreso
from .formulario import Aceleradores

log = logging.getLogger(__name__)


class DialogoNarracion(wx.Dialog):
	"""Escena narrada: cada línea suena con la voz del narrador (o el lector) y se ve en un cuadro de texto."""

	def __init__(self, padre: wx.Window | None, lineas: Sequence[Sequence[str]], narrar: Callable[[str, str, str], str], callar: Callable[[], None],
			espera: bool = False) -> None:
		super().__init__(padre, title=tr("Narración"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER, name=tr("Narración"))
		self.lineas = [tuple(linea) for linea in lineas]
		self.i = 0
		# En espera, la voz no empieza sola (se pisaría con lo que lee el lector): suena al pulsar Siguiente.
		self.en_espera = bool(espera) and bool(self.lineas)
		self._narrar = narrar
		self._callar = callar
		letras = Aceleradores("")
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.texto = nombres.crear_campo(self, letras.poner(tr("Texto de la narración")), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja,
			ayuda=tr("Lo que está contando el narrador. Si suena una voz grabada, aquí puedes leerlo también."))
		caja.SetItemMinSize(self.texto, self.FromDIP(wx.Size(520, 160)))
		fila = wx.BoxSizer(wx.HORIZONTAL)
		self.boton_siguiente = wx.Button(self, wx.ID_OK, letras.poner(tr("Siguiente")))
		self.boton_siguiente.SetHelpText(tr("Pasa a la frase siguiente; en la última, cierra."))
		self.boton_repetir = wx.Button(self, label=letras.poner(tr("Repetir")))
		self.boton_repetir.SetHelpText(tr("Vuelve a decir esta frase."))
		self.boton_saltar = wx.Button(self, wx.ID_CANCEL, letras.poner(tr("Saltar la narración")))
		self.boton_saltar.SetHelpText(tr("Corta la narración y sigue con el juego. También sirve Escape."))
		for boton in (self.boton_siguiente, self.boton_repetir, self.boton_saltar):
			fila.Add(boton, 0, wx.ALL, 4)
		caja.Add(fila, 0, wx.ALL, 4)
		self.SetSizerAndFit(caja)
		self.boton_siguiente.SetDefault()
		self.boton_siguiente.Bind(wx.EVT_BUTTON, lambda e: self.siguiente())
		self.boton_repetir.Bind(wx.EVT_BUTTON, lambda e: self.decir())
		self.boton_saltar.Bind(wx.EVT_BUTTON, lambda e: self.saltar())
		dialogos.preparar_dialogo(self, foco_inicial=self.boton_siguiente)
		self.CentreOnParent()
		if self.en_espera:
			quien = self.lineas[0][0] or "Narrador"
			self.texto.SetValue(tr("{quien} tiene algo que contarte. Pulsa Intro para oírlo o Escape para dejarlo.", quien=tr(quien)))
		else:
			self.decir()

	def decir(self) -> None:
		"""Dice la línea actual y la pone en el cuadro."""
		if not (0 <= self.i < len(self.lineas)):
			return
		linea = self.lineas[self.i]
		quien, texto = linea[0], linea[1]
		clave = linea[2] if len(linea) > 2 else ""
		try:
			mostrado = self._narrar(quien, texto, clave)
		except Exception:
			log.exception("Fallo al narrar")
			mostrado = texto
		self.texto.SetValue(mostrado)

	def siguiente(self) -> bool:
		"""Pasa a la línea siguiente. Devuelve falso si ya no hay más (y cierra)."""
		if self.en_espera:
			self.en_espera = False
			self.decir()
			return True
		self.i += 1
		if self.i >= len(self.lineas):
			self._cerrar(wx.ID_OK)
			return False
		self.decir()
		return True

	def saltar(self) -> None:
		"""Corta la narración."""
		self._callar()
		self._cerrar(wx.ID_CANCEL)

	def _cerrar(self, codigo: int) -> None:
		if self.IsModal():
			self.EndModal(codigo)


class DialogoTarea(wx.Dialog):
	"""Trabajo largo en un hilo, con progreso consultable y cancelación."""

	def __init__(self, padre: wx.Window | None, tarea: M.Tarea) -> None:
		super().__init__(padre, title=tarea.titulo, style=wx.DEFAULT_DIALOG_STYLE, name=tarea.titulo)
		self.tarea = tarea
		self.resultado: Any = None
		self.error: Exception | None = None
		self.cancelada = threading.Event()
		self._hilo: threading.Thread | None = None
		caja = wx.BoxSizer(wx.VERTICAL)
		self.progreso = IndicadorProgreso(self, tarea.titulo)
		caja.Add(self.progreso, 1, wx.EXPAND | wx.ALL, 8)
		self.boton_cancelar = wx.Button(self, wx.ID_CANCEL, tr("&Cancelar"))
		self.boton_cancelar.SetHelpText(tr("Detiene el trabajo. Lo ya descargado no se instala."))
		self.boton_cancelar.Enable(tarea.cancelable)
		caja.Add(self.boton_cancelar, 0, wx.ALL | wx.ALIGN_RIGHT, 8)
		self.SetSizerAndFit(caja)
		self.SetMinSize(self.FromDIP(wx.Size(420, 160)))
		self.boton_cancelar.Bind(wx.EVT_BUTTON, lambda e: self.cancelar())
		self.Bind(wx.EVT_CLOSE, lambda e: self.cancelar() if tarea.cancelable else None)
		self.Bind(wx.EVT_INIT_DIALOG, self._al_iniciar)
		self.CentreOnParent()

	def _al_iniciar(self, evento: wx.InitDialogEvent) -> None:
		self.progreso.fase(self.tarea.titulo, indeterminado=True)
		self._hilo = threading.Thread(target=self._trabajar, name="tarea", daemon=True)
		self._hilo.start()
		evento.Skip()

	def _avance(self, fraccion: float, texto: str = "") -> None:
		"""Llamado desde el hilo de trabajo."""
		self.progreso.actualizar_desde_hilo(int(max(0.0, min(1.0, float(fraccion))) * 100), texto)

	def _trabajar(self) -> None:
		try:
			self.resultado = self.tarea.trabajo(self._avance, self.cancelada.is_set)
		except Exception as error:
			log.info("La tarea «%s» ha terminado con error: %s", self.tarea.titulo, error)
			self.error = error
		wx.CallAfter(self._terminar)

	def _terminar(self) -> None:
		if self and self.IsModal():
			self.EndModal(wx.ID_CANCEL if self.cancelada.is_set() else wx.ID_OK)

	def cancelar(self) -> None:
		"""Pide al trabajo que pare; el diálogo se cierra cuando el hilo termina."""
		self.cancelada.set()
		self.boton_cancelar.Enable(False)

	def ejecutar_ahora(self) -> int:
		"""Hace el trabajo en este mismo hilo, sin mostrar nada (pruebas)."""
		try:
			self.resultado = self.tarea.trabajo(lambda *_a: None, self.cancelada.is_set)
		except Exception as error:
			self.error = error
		return wx.ID_OK


class DialogoPregunta(wx.Dialog):
	"""Confirmación con botones que dicen la acción. Intro y Escape eligen siempre la opción segura."""

	def __init__(self, padre: wx.Window | None, pregunta: str, etiqueta_si: str = "", etiqueta_no: str = "") -> None:
		super().__init__(padre, title=tr("Confirmación"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER, name=tr("Confirmación"))
		letras = Aceleradores("")
		texto_no = letras.poner(etiqueta_no or tr("No, dejarlo como está"))
		texto_si = letras.poner(etiqueta_si or tr("Sí, hacerlo"))
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.texto = nombres.crear_campo(self, letras.poner(tr("Pregunta")), wx.TextCtrl, value=pregunta, style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja,
			ayuda=tr("Lo que se va a hacer si confirmas."))
		caja.SetItemMinSize(self.texto, self.FromDIP(wx.Size(480, 110)))
		fila = wx.BoxSizer(wx.HORIZONTAL)
		self.boton_no = wx.Button(self, wx.ID_NO, texto_no)
		self.boton_no.SetHelpText(tr("No hace nada y vuelve."))
		self.boton_si = wx.Button(self, wx.ID_YES, texto_si)
		self.boton_si.SetHelpText(tr("Confirma la acción."))
		fila.Add(self.boton_no, 0, wx.ALL, 4)
		fila.Add(self.boton_si, 0, wx.ALL, 4)
		caja.Add(fila, 0, wx.ALL | wx.ALIGN_RIGHT, 4)
		self.SetSizerAndFit(caja)
		self.boton_no.SetDefault()
		for boton in (self.boton_no, self.boton_si):
			boton.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(e.GetId()) if self.IsModal() else None)
		dialogos.preparar_dialogo(self, id_escape=wx.ID_NO, foco_inicial=self.texto)
		self.CentreOnParent()


class DialogoHistorial(wx.Dialog):
	"""Mensajes que el juego ha dicho, del más reciente al más antiguo, para repasarlos con calma."""

	def __init__(self, padre: wx.Window | None, mensajes: Sequence[str]) -> None:
		super().__init__(padre, title=tr("Historial de mensajes"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER, name=tr("Historial de mensajes"))
		letras = Aceleradores("")
		texto_cerrar = letras.poner(tr("Cerrar"))
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.lista = nombres.crear_campo(self, letras.poner(tr("Mensajes, el más reciente primero")), wx.ListBox, choices=[m.replace("\n", " ") for m in reversed(list(mensajes))],
			style=wx.LB_SINGLE, sizer=caja, ayuda=tr("Todo lo que el juego ha anunciado en esta sesión. El texto completo del elegido está en el cuadro siguiente."))
		caja.SetItemMinSize(self.lista, self.FromDIP(wx.Size(560, 220)))
		self._mensajes = list(reversed(list(mensajes)))
		_e2, self.texto = nombres.crear_campo(self, letras.poner(tr("Texto completo")), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja,
			ayuda=tr("El mensaje elegido, entero."))
		caja.SetItemMinSize(self.texto, self.FromDIP(wx.Size(560, 110)))
		boton = wx.Button(self, wx.ID_CLOSE, texto_cerrar)
		caja.Add(boton, 0, wx.ALL | wx.ALIGN_RIGHT, 8)
		self.SetSizerAndFit(caja)
		boton.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE) if self.IsModal() else None)
		self.lista.Bind(wx.EVT_LISTBOX, lambda e: self._mostrar())
		if self._mensajes:
			self.lista.SetSelection(0)
			self._mostrar()
		dialogos.preparar_dialogo(self, id_escape=wx.ID_CLOSE, foco_inicial=self.lista)
		self.CentreOnParent()

	def _mostrar(self) -> None:
		indice = self.lista.GetSelection()
		self.texto.SetValue(self._mensajes[indice] if 0 <= indice < len(self._mensajes) else "")


class DialogoAutomatico(wx.Dialog):
	"""Avance automático: el tiempo pasa solo, un turno cada pocos segundos, hasta que algo pide atención.

	Cualquier tecla o el botón lo detienen. La lógica (``dar_paso``) está separada del
	temporizador para poder probarla sin mostrar el diálogo.
	"""

	def __init__(self, padre: wx.Window | None, automatico: M.Automatico, decir: Callable[[Any], None]) -> None:
		super().__init__(padre, title=automatico.titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER, name=automatico.titulo)
		self.automatico = automatico
		self._decir = decir
		# Lo que quedó por presentar cuando el avance se detuvo solo (None si lo paró el jugador).
		self.pendiente: Any = None
		self.parado_por_juego = False
		letras = Aceleradores("")
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.texto = nombres.crear_campo(self, letras.poner(tr("Último turno")), wx.TextCtrl, value=tr("El tiempo pasa solo. Cualquier tecla lo detiene."),
			style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja, ayuda=tr("Resumen del último turno que ha pasado."))
		caja.SetItemMinSize(self.texto, self.FromDIP(wx.Size(480, 110)))
		self.boton = wx.Button(self, wx.ID_CANCEL, letras.poner(tr("Detener")))
		self.boton.SetHelpText(tr("Detiene el avance automático y vuelve al juego."))
		caja.Add(self.boton, 0, wx.ALL | wx.ALIGN_RIGHT, 6)
		self.SetSizerAndFit(caja)
		self.boton.SetDefault()
		self.reloj = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, lambda _e: self.dar_paso(), self.reloj)
		self.Bind(wx.EVT_CHAR_HOOK, lambda _e: self._cerrar())
		self.Bind(wx.EVT_INIT_DIALOG, self._al_abrir)
		self.Bind(wx.EVT_CLOSE, lambda _e: self._cerrar())
		self.CentreOnParent()

	def _al_abrir(self, evento: wx.InitDialogEvent) -> None:
		self.reloj.Start(int(self.automatico.intervalo() * 1000))
		self.boton.SetFocus()
		evento.Skip()

	def dar_paso(self) -> bool:
		"""Avanza un turno. Devuelve si el avance continúa."""
		seguir, cosas = self.automatico.paso()
		mensajes = [c for c in (cosas or []) if isinstance(c, M.Mensaje)]
		if mensajes:
			self.texto.SetValue(" ".join(m.texto for m in mensajes if m.texto))
		if seguir:
			self._decir(mensajes)
			return True
		self.pendiente = cosas
		self.parado_por_juego = True
		self._cerrar()
		return False

	def _cerrar(self) -> None:
		self.reloj.Stop()
		if self.IsModal():
			self.EndModal(wx.ID_CANCEL)
