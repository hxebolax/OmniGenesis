"""Paneles de la interfaz nativa: una lista con detalle y acciones, un menú y un documento.

Cada panel presenta una de las piezas neutras de ``presentacion.modelo`` con controles
nativos de Windows, que el lector de pantalla lee por sí mismo:

- ``PanelVista`` (``Vista``): filtro, tabla, detalle de la fila elegida y un botón por acción.
- ``PanelEleccion`` (``Eleccion``): lista de opciones, la ayuda de la elegida y «Elegir».
- ``PanelDocumento`` (``Documento``): un cuadro de texto de solo lectura.

Reglas comunes: la etiqueta se crea antes que su control, cada letra de acceso es única en la
ventana y distinta de las de la barra de menús, la lista conserva el elemento enfocado al
refrescarse y el panel no dice con voz nada que el lector ya lea de los controles.
"""

from __future__ import annotations

import logging
from typing import Any

import wx

from ..nucleo.i18n import tr
from ..presentacion import modelo as M
from .accesibilidad import nombres, teclado
from .accesibilidad.lista import ListaAccesible
from .formulario import Aceleradores

log = logging.getLogger(__name__)

# Letras de la barra de menús (Partida, Ir, Acciones, Ver, Ayuda): ningún control puede repetirlas.
LETRAS_MENUS = "picvy"
TITULOS_MENUS = ("&Partida", "&Ir", "A&cciones", "&Ver", "A&yuda")


def letras_menus() -> str:
	"""Letras de la barra de menús en el idioma activo (en español, ``LETRAS_MENUS``)."""
	letras = ""
	for titulo in TITULOS_MENUS:
		traducido = tr(titulo)
		posicion = traducido.find("&")
		if 0 <= posicion < len(traducido) - 1:
			letras += traducido[posicion + 1].lower()
	return letras or LETRAS_MENUS


class PanelBase(wx.Panel):
	"""Lo que la ventana espera de cualquier panel de la pila."""

	escapable = True

	def __init__(self, ventana: Any) -> None:
		super().__init__(ventana.zona)
		self.ventana = ventana
		self.aceleradores = Aceleradores(letras_menus())
		self.foco_guardado: wx.Window | None = None

	def refrescar(self) -> None:
		"""Vuelve a pedir los datos sin mover al jugador de donde está."""

	def control_inicial(self) -> wx.Window:
		"""Control que recibe el foco al mostrarse."""
		return self

	def titulo(self) -> str:
		"""Título para la barra de la ventana."""
		return ""

	def atajos(self) -> dict[str, Any]:
		"""Teclas rápidas propias mientras el panel está arriba."""
		return {}

	def acciones_de_menu(self) -> list[tuple[str, str, Any]]:
		"""Entradas del menú «Acciones»: (etiqueta, ayuda, función)."""
		return []

	def al_escape(self) -> bool:
		"""Escape: devuelve verdadero si el panel lo ha atendido."""
		return False


class PanelVista(PanelBase):
	"""Tabla de una ``Vista`` con su detalle y sus acciones."""

	def __init__(self, ventana: Any, vista: M.Vista) -> None:
		super().__init__(ventana)
		self.vista = vista
		self._ids: list[str] = []
		self._todas: list[tuple[str, list[str]]] = []
		self.botones: dict[str, wx.Button] = {}
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.filtro = nombres.crear_campo(self, self.aceleradores.poner(tr("Filtrar")), wx.TextCtrl, sizer=caja, horizontal=True,
			ayuda=tr("Escribe parte de un nombre para acotar la lista. Bórralo para verla entera. F3 lleva aquí desde la lista."))
		self.filtro.Bind(wx.EVT_TEXT, lambda e: self._aplicar_filtro())
		etiqueta_lista = wx.StaticText(self, label=self.aceleradores.poner(vista.titulo))
		anchos = list(vista.anchos) or [260] + [150] * (len(vista.columnas) - 1)
		columnas = [(str(nombre), self.FromDIP(anchos[i] if i < len(anchos) else 150)) for i, nombre in enumerate(vista.columnas)]
		self.lista = ListaAccesible(self, nombres.nombre_limpio(vista.titulo), columnas, leer_preferencias=ventana.preferencias_lectura)
		ayuda_lista = tr("Arriba y abajo cambian de elemento; izquierda y derecha recorren las columnas; Control más un número lee esa columna; Intro abre las acciones; la tecla Aplicaciones abre el menú de acciones; F3 lleva al filtro.")
		self.lista.SetHelpText((vista.ayuda + " " if vista.ayuda else "") + ayuda_lista)
		caja.Add(etiqueta_lista, 0, wx.LEFT | wx.RIGHT | wx.TOP, 5)
		caja.Add(self.lista, 3, wx.EXPAND | wx.ALL, 5)
		_e2, self.texto = nombres.crear_campo(self, self.aceleradores.poner(tr("Detalles")), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja,
			ayuda=tr("Explicación completa del elemento elegido en la lista. Se actualiza al moverte por ella."))
		caja.SetItemMinSize(self.texto, self.FromDIP(wx.Size(300, 140)))
		fila_botones = wx.WrapSizer(wx.HORIZONTAL)
		for accion in vista.acciones:
			boton = wx.Button(self, label=self.aceleradores.poner(accion.etiqueta))
			boton.SetHelpText(accion.ayuda)
			boton.Bind(wx.EVT_BUTTON, lambda e, a=accion: self.lanzar(a))
			fila_botones.Add(boton, 0, wx.ALL, 3)
			self.botones[accion.clave] = boton
		self.boton_volver = wx.Button(self, label=self.aceleradores.poner(tr("Volver")))
		self.boton_volver.SetHelpText(tr("Vuelve a la pantalla anterior. También sirve Escape."))
		self.boton_volver.Bind(wx.EVT_BUTTON, lambda e: ventana.volver())
		fila_botones.Add(self.boton_volver, 0, wx.ALL, 3)
		caja.Add(fila_botones, 0, wx.EXPAND | wx.ALL, 2)
		self.SetSizer(caja)
		self.lista.Bind(wx.EVT_LIST_ITEM_FOCUSED, self._al_enfocar)
		self.lista.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.activar())
		self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla_lista)
		teclado.vincular_menu_contextual(self.lista, self.menu_contextual)
		self.refrescar()

	def titulo(self) -> str:
		return str(self.vista.titulo)

	def control_inicial(self) -> wx.Window:
		return self.lista

	# --- Datos ------------------------------------------------------------------

	def identificador(self) -> str | None:
		"""Identificador de la fila enfocada, o ``None`` si la lista está vacía."""
		fila = self.lista.fila_actual()
		if 0 <= fila < len(self._ids):
			return self._ids[fila]
		return None

	def refrescar(self) -> None:
		try:
			self._todas = [(str(i), [str(c) for c in celdas]) for i, celdas in self.vista.filas()]
		except Exception:
			log.exception("No se pudieron obtener las filas de la vista %s", self.vista.clave)
			self._todas = []
		self._aplicar_filtro()

	def _aplicar_filtro(self) -> None:
		"""Muestra solo las filas que contienen el texto del filtro, sin perder el sitio."""
		anterior = self.identificador()
		posicion = max(0, self.lista.fila_actual())
		buscado = self.filtro.GetValue().strip().lower()
		visibles = [f for f in self._todas if not buscado or any(buscado in celda.lower() for celda in f[1])]
		self._ids = [identificador for identificador, _celdas in visibles]
		self.lista.reemplazar_filas([celdas for _i, celdas in visibles], conservar_foco=False)
		if self._ids:
			destino = self._ids.index(anterior) if anterior in self._ids else min(posicion, len(self._ids) - 1)
			self.lista.enfocar_fila(destino, anunciar=False)
		self._mostrar_detalle()

	def _al_enfocar(self, evento: wx.ListEvent) -> None:
		self._mostrar_detalle()
		evento.Skip()

	def _mostrar_detalle(self) -> None:
		"""Actualiza el cuadro de detalles con la fila enfocada."""
		identificador = self.identificador()
		if identificador is None:
			texto = self.vista.vacia or tr("No hay nada en esta lista.")
			if self.vista.resumen is not None:
				texto = self.vista.resumen() + "\n\n" + texto
		elif self.vista.detalle is None:
			fila = self._todas[[i for i, _c in self._todas].index(identificador)][1]
			texto = "\n".join(f"{self.vista.columnas[i]}: {celda}" for i, celda in enumerate(fila) if i < len(self.vista.columnas))
		else:
			try:
				texto = self.vista.detalle(identificador)
			except Exception:
				log.exception("Fallo al describir %s en la vista %s", identificador, self.vista.clave)
				texto = tr("No se puede describir este elemento; el error ha quedado registrado.")
		if self.texto.GetValue() != texto:
			self.texto.SetValue(texto)

	def enfocar_id(self, identificador: str) -> bool:
		"""Lleva el foco a un elemento concreto."""
		if identificador not in self._ids:
			self.filtro.ChangeValue("")
			self._aplicar_filtro()
		if identificador in self._ids:
			self.lista.enfocar_fila(self._ids.index(identificador), anunciar=False)
			self._mostrar_detalle()
			return True
		return False

	# --- Acciones ---------------------------------------------------------------

	def lanzar(self, accion: M.Accion) -> None:
		"""Ejecuta una acción sobre la fila enfocada (o sin fila, si no la necesita)."""
		self.ventana.seguro(lambda: self.ventana.ejecutar_accion(self, accion, self.identificador() if accion.necesita_fila else None))

	def acciones_de_menu(self) -> list[tuple[str, str, Any]]:
		return [(a.etiqueta, a.ayuda, lambda a=a: self.lanzar(a)) for a in self.vista.acciones]

	def menu_contextual(self) -> wx.Menu | None:
		"""Menú contextual con las acciones de la vista."""
		if not self.vista.acciones:
			return None
		menu = wx.Menu()
		letras = Aceleradores("")
		for accion in self.vista.acciones:
			elemento = menu.Append(wx.ID_ANY, letras.poner(accion.etiqueta), accion.ayuda)
			menu.Bind(wx.EVT_MENU, lambda e, a=accion: self.lanzar(a), elemento)
		return menu

	def activar(self) -> None:
		"""Intro en la lista: la única acción, o el menú con todas."""
		con_fila = [a for a in self.vista.acciones if a.necesita_fila]
		if self.identificador() is None:
			sin_fila = [a for a in self.vista.acciones if not a.necesita_fila]
			if len(sin_fila) == 1:
				self.lanzar(sin_fila[0])
			elif sin_fila:
				self._desplegar_menu()
			return
		if len(con_fila) == 1:
			self.lanzar(con_fila[0])
		elif self.vista.acciones:
			self._desplegar_menu()

	def _desplegar_menu(self) -> None:
		menu = self.menu_contextual()
		if menu is not None and not self.ventana.pruebas:
			self.lista.PopupMenu(menu)
			menu.Destroy()

	def _tecla_lista(self, evento: wx.KeyEvent) -> None:
		"""F3 lleva al filtro; lo demás sigue su curso."""
		if evento.GetKeyCode() == wx.WXK_F3 and not evento.HasAnyModifiers():
			self.filtro.SetFocus()
			return
		evento.Skip()


class PanelEleccion(PanelBase):
	"""Menú de opciones de una ``Eleccion``."""

	def __init__(self, ventana: Any, eleccion: M.Eleccion) -> None:
		super().__init__(ventana)
		self.eleccion = eleccion
		self.escapable = eleccion.escapable
		self.opciones: list[M.OpcionSimple] = []
		caja = wx.BoxSizer(wx.VERTICAL)
		if eleccion.introduccion:
			_e0, intro = nombres.crear_campo(self, self.aceleradores.poner(tr("Explicación")), wx.TextCtrl, value=eleccion.introduccion,
				style=wx.TE_READONLY, sizer=caja, ayuda=tr("Explica para qué sirve este menú."))
		# La etiqueta lleva el título, que es lo que el lector dice al llegar a la lista. Su letra es fija
		# (la primera de «Menú») porque el título puede cambiar cada turno.
		self._prefijo = tr("Menú: {titulo}", titulo="").strip()
		self.aceleradores.usadas.add(self._prefijo[:1].lower())
		self.etiqueta = wx.StaticText(self, label=self._texto_etiqueta())
		self.lista = wx.ListBox(self, style=wx.LB_SINGLE, name=self.titulo())
		self.lista.SetHelpText((eleccion.ayuda + " " if eleccion.ayuda else "") + tr("Arriba y abajo cambian de opción; Intro la elige. La ayuda de cada opción está en el cuadro siguiente."))
		caja.Add(self.etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 5)
		caja.Add(self.lista, 3, wx.EXPAND | wx.ALL, 5)
		_e, self.ayuda = nombres.crear_campo(self, self.aceleradores.poner(tr("Ayuda de la opción")), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja,
			ayuda=tr("Explica la opción elegida en la lista. Se actualiza al moverte por ella."))
		caja.SetItemMinSize(self.ayuda, self.FromDIP(wx.Size(300, 90)))
		fila = wx.BoxSizer(wx.HORIZONTAL)
		self.boton_elegir = wx.Button(self, label=self.aceleradores.poner(tr("Elegir")))
		self.boton_elegir.SetHelpText(tr("Hace lo que dice la opción elegida. También sirve Intro en la lista."))
		self.boton_elegir.Bind(wx.EVT_BUTTON, lambda e: self.elegir())
		fila.Add(self.boton_elegir, 0, wx.ALL, 3)
		self.boton_volver: wx.Button | None = None
		if self.escapable:
			self.boton_volver = wx.Button(self, label=self.aceleradores.poner(tr("Volver")))
			self.boton_volver.SetHelpText(tr("Vuelve a la pantalla anterior. También sirve Escape."))
			self.boton_volver.Bind(wx.EVT_BUTTON, lambda e: ventana.volver())
			fila.Add(self.boton_volver, 0, wx.ALL, 3)
		caja.Add(fila, 0, wx.ALL, 2)
		self.SetSizer(caja)
		self.lista.Bind(wx.EVT_LISTBOX, lambda e: self._mostrar_ayuda())
		self.lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.elegir())
		self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla_lista)
		self.refrescar()

	def titulo(self) -> str:
		titulo = self.eleccion.titulo
		return str(titulo() if callable(titulo) else titulo)

	def _texto_etiqueta(self) -> str:
		"""Etiqueta de la lista: «&Menú: título»."""
		return "&" + tr("Menú: {titulo}", titulo=self.titulo().replace("&", ""))

	def control_inicial(self) -> wx.Window:
		return self.lista

	def atajos(self) -> dict[str, Any]:
		return dict(self.eleccion.atajos)

	def refrescar(self) -> None:
		"""Vuelve a pedir las opciones (menús vivos) conservando la posición."""
		origen = self.eleccion.opciones
		try:
			self.opciones = list(origen() if callable(origen) else origen)
		except Exception:
			log.exception("No se pudieron obtener las opciones de «%s»", self.titulo())
			self.opciones = []
		textos = [str(o.vivo() if o.vivo else o.texto) for o in self.opciones]
		posicion = max(0, self.lista.GetSelection())
		if list(self.lista.GetStrings()) != textos:
			self.lista.Set(textos)
			if textos:
				self.lista.SetSelection(min(posicion, len(textos) - 1))
		if self.etiqueta.GetLabel() != self._texto_etiqueta():
			self.etiqueta.SetLabel(self._texto_etiqueta())
		self._mostrar_ayuda()

	def opcion_actual(self) -> M.OpcionSimple | None:
		"""Opción elegida en la lista."""
		indice = self.lista.GetSelection()
		return self.opciones[indice] if 0 <= indice < len(self.opciones) else None

	def _mostrar_ayuda(self) -> None:
		opcion = self.opcion_actual()
		texto = opcion.ayuda if opcion else ""
		if opcion is not None and not texto and opcion.accion is None:
			texto = tr("Esta línea es solo informativa.")
		if self.ayuda.GetValue() != texto:
			self.ayuda.SetValue(texto)

	def seleccionar(self, texto: str) -> bool:
		"""Elige en la lista la primera opción que contiene el texto (lo usan las pruebas y «Ir»)."""
		for indice, etiqueta in enumerate(self.lista.GetStrings()):
			if texto.lower() in etiqueta.lower():
				self.lista.SetSelection(indice)
				self._mostrar_ayuda()
				return True
		return False

	def elegir(self) -> None:
		"""Ejecuta la opción elegida y presenta lo que devuelva."""
		opcion = self.opcion_actual()
		if opcion is None or opcion.accion is None:
			return

		def hacer() -> None:
			if not opcion.callado:
				self.ventana.son("menu_ok")
			self.ventana.mostrar(opcion.accion())

		self.ventana.seguro(hacer)

	def _tecla_lista(self, evento: wx.KeyEvent) -> None:
		"""Intro en la lista elige la opción."""
		if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and not evento.HasAnyModifiers():
			self.elegir()
			return
		evento.Skip()


class PanelDocumento(PanelBase):
	"""Texto largo de solo lectura."""

	def __init__(self, ventana: Any, documento: M.Documento) -> None:
		super().__init__(ventana)
		self.documento = documento
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.texto = nombres.crear_campo(self, self.aceleradores.poner(documento.titulo or tr("Texto")), wx.TextCtrl, value=documento.texto,
			style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja, ayuda=tr("Texto de solo lectura. Recórrelo con las flechas o con las órdenes de lectura de tu lector de pantalla."))
		caja.SetItemMinSize(self.texto, self.FromDIP(wx.Size(400, 320)))
		caja.GetItem(self.texto).SetProportion(1)
		self.boton_volver = wx.Button(self, label=self.aceleradores.poner(tr("Cerrar")))
		self.boton_volver.SetHelpText(tr("Cierra el texto y vuelve a la pantalla anterior. También sirve Escape."))
		self.boton_volver.Bind(wx.EVT_BUTTON, lambda e: ventana.volver())
		caja.Add(self.boton_volver, 0, wx.ALL, 5)
		self.SetSizer(caja)

	def titulo(self) -> str:
		return self.documento.titulo

	def control_inicial(self) -> wx.Window:
		return self.texto
