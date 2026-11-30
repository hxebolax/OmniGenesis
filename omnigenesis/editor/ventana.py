"""Ventana principal del editor de mods.

Tres zonas, siempre en el mismo orden de tabulación: la lista de secciones, la lista de
elementos de la sección y el formulario del elemento elegido, repartido en pestañas. Todo lo
demás está en los menús, cada cosa con su atajo. F1 abre el manual y Control H explica el
campo enfocado.

Lo que se escribe en el formulario pasa al mod al cambiar de elemento, al guardar o al
comprobar; si algo no vale, se dice qué campo es y el foco va a él.
"""

from __future__ import annotations

import builtins
import copy
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import wx

from ..nucleo import cifrado, datos, i18n, rutas
from ..nucleo.i18n import tr
from ..nucleo.version import ANIO, AUTOR, NOMBRE_JUEGO, VERSION
from ..wx import formulario as F
from ..wx.accesibilidad import ayuda, dialogos, nombres, voz
from . import modelo
from .formulario_esquema import Contexto, FormularioEsquema

log = logging.getLogger(__name__)

# Letras que ya usan los menús y los controles fijos de la ventana: las pestañas no pueden repetirlas.
LETRAS_FIJAS = "alhysvmpr"


def decir(texto: str) -> None:
	"""Anuncia el resultado de una acción por el lector de pantalla."""
	voz.hablar(texto, interrumpir=False)


class DialogoProblemas(wx.Dialog):
	"""Lista accesible de lo que ha encontrado «Comprobar». Intro lleva al elemento."""

	def __init__(self, padre: wx.Window, problemas: list[modelo.Problema]) -> None:
		super().__init__(padre, title=tr("Resultado de la comprobación"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.problemas = problemas
		self.elegido: modelo.Problema | None = None
		graves = sum(1 for p in problemas if p.grave)
		caja = wx.BoxSizer(wx.VERTICAL)
		resumen = tr("{graves} errores y {avisos} avisos.", graves=graves, avisos=len(problemas) - graves)
		_e, self.lista = nombres.crear_campo(self, tr("&Problemas encontrados. {resumen}", resumen=resumen), wx.ListBox, sizer=caja,
			choices=[(tr("Error: ") if p.grave else tr("Aviso: ")) + tr(p.frase()) for p in problemas],
			ayuda=tr("Cada línea es un error o un aviso. Intro lleva al elemento donde está."))
		self.lista.SetMinSize(self.FromDIP(wx.Size(620, 300)))
		if problemas:
			self.lista.SetSelection(0)
		fila = wx.BoxSizer(wx.HORIZONTAL)
		ir = wx.Button(self, wx.ID_OK, tr("&Ir al elemento"))
		ir.SetHelpText(tr("Cierra esta lista y abre el elemento del problema elegido."))
		ir.SetDefault()
		cerrar = wx.Button(self, wx.ID_CANCEL, tr("&Cerrar"))
		fila.Add(ir, 0, wx.ALL, 4)
		fila.Add(cerrar, 0, wx.ALL, 4)
		caja.Add(fila, 0, wx.ALIGN_RIGHT | wx.ALL, 4)
		self.SetSizerAndFit(caja)
		self.Bind(wx.EVT_BUTTON, self._ir, id=wx.ID_OK)
		self.lista.Bind(wx.EVT_LISTBOX_DCLICK, self._ir)
		dialogos.preparar_dialogo(self, foco_inicial=self.lista)

	def _ir(self, evento: wx.Event) -> None:
		indice = self.lista.GetSelection()
		if 0 <= indice < len(self.problemas):
			self.elegido = self.problemas[indice]
		self.EndModal(wx.ID_OK)


class DialogoTraducciones(wx.Dialog):
	"""Traducción de los textos del mod a un idioma."""

	def __init__(self, padre: wx.Window, mod: modelo.Mod) -> None:
		super().__init__(padre, title=tr("Traducciones del mod"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.mod = mod
		self.textos = mod.textos_traducibles()
		self.idiomas = sorted(set(mod.idiomas) | {c for c in i18n.disponibles() if c != i18n.IDIOMA_ORIGEN} | {"en"})
		self.actual = -1
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.idioma = nombres.crear_campo(self, tr("&Idioma"), wx.Choice, choices=self.idiomas, sizer=caja, horizontal=True,
			ayuda=tr("Idioma al que traduces. Cada idioma se guarda en su carpeta dentro del mod."))
		self.idioma.SetSelection(self.idiomas.index("en") if "en" in self.idiomas else 0)
		otro = wx.Button(self, label=tr("Añadir &otro idioma"))
		otro.SetHelpText(tr("Escribe el código de dos letras de un idioma nuevo, como fr o pt."))
		caja.Add(otro, 0, wx.ALL, 4)
		_e2, self.lista = nombres.crear_campo(self, tr("&Textos del mod"), wx.ListBox, sizer=caja,
			ayuda=tr("Los textos en español. Los que llevan «falta» delante no están traducidos. Al elegir uno, su traducción aparece debajo."))
		self.lista.SetMinSize(self.FromDIP(wx.Size(620, 220)))
		_e3, self.original = nombres.crear_campo(self, tr("Te&xto original"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=caja,
			ayuda=tr("El texto original completo."))
		self.original.SetMinSize(self.FromDIP(wx.Size(620, 60)))
		_e4, self.traduccion = nombres.crear_campo(self, tr("Tra&ducción"), wx.TextCtrl, style=wx.TE_MULTILINE, sizer=caja,
			ayuda=tr("Escribe la traducción. Conserva igual los huecos entre llaves, como {lugar}. Se guarda al cambiar de texto."))
		self.traduccion.SetMinSize(self.FromDIP(wx.Size(620, 60)))
		siguiente = wx.Button(self, label=tr("Ir al siguiente sin tradu&cir"))
		siguiente.SetHelpText(tr("Salta al siguiente texto que todavía no tiene traducción."))
		caja.Add(siguiente, 0, wx.ALL, 4)
		caja.Add(dialogos.crear_botonera(self, wx.CLOSE), 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(caja)
		self.idioma.Bind(wx.EVT_CHOICE, lambda evento: self._cambiar_idioma())
		self.lista.Bind(wx.EVT_LISTBOX, lambda evento: self._elegir())
		otro.Bind(wx.EVT_BUTTON, lambda evento: self._otro_idioma())
		siguiente.Bind(wx.EVT_BUTTON, lambda evento: self.ir_al_pendiente())
		self.Bind(wx.EVT_BUTTON, self._cerrar, id=wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self._cerrar)
		self._rellenar()
		dialogos.preparar_dialogo(self, id_escape=wx.ID_CLOSE, foco_inicial=self.lista)

	def codigo(self) -> str:
		"""Idioma elegido."""
		return self.idiomas[self.idioma.GetSelection()]

	def _rellenar(self, elegido: int = 0) -> None:
		codigo = self.codigo()
		self.lista.Set([texto if self.mod.traduccion(codigo, texto) else tr("falta: {texto}", texto=texto) for texto in self.textos])
		self.actual = -1
		if self.textos:
			self.lista.SetSelection(max(0, min(elegido, len(self.textos) - 1)))
			self._elegir()

	def guardar_actual(self) -> None:
		"""Pasa al mod la traducción que se está escribiendo."""
		if 0 <= self.actual < len(self.textos):
			self.mod.traducir(self.codigo_actual, self.textos[self.actual], self.traduccion.GetValue().strip())

	def _elegir(self) -> None:
		self.guardar_actual()
		anterior = self.actual
		self.actual = self.lista.GetSelection()
		self.codigo_actual = self.codigo()
		if 0 <= anterior < len(self.textos):
			texto = self.textos[anterior]
			self.lista.SetString(anterior, texto if self.mod.traduccion(self.codigo_actual, texto) else tr("falta: {texto}", texto=texto))
		if 0 <= self.actual < len(self.textos):
			self.original.SetValue(self.textos[self.actual])
			self.traduccion.SetValue(self.mod.traduccion(self.codigo_actual, self.textos[self.actual]))

	codigo_actual = "en"

	def _cambiar_idioma(self) -> None:
		self.guardar_actual()
		self._rellenar(max(0, self.lista.GetSelection()))

	def _otro_idioma(self) -> None:
		codigo = dialogos.pedir_texto(self, tr("&Código del idioma, de dos letras"), tr("Añadir idioma"))
		if codigo is None:
			return
		codigo = codigo.strip().lower()
		if not (2 <= len(codigo) <= 5 and codigo.replace("_", "").isalpha()) or codigo == i18n.IDIOMA_ORIGEN:
			dialogos.mostrar_error(self, tr("Escribe un código de idioma de dos letras, distinto de es."), self.GetTitle())
			return
		self.guardar_actual()
		if codigo not in self.idiomas:
			self.idiomas.append(codigo)
			self.idioma.Append(codigo)
		self.idioma.SetSelection(self.idiomas.index(codigo))
		self.mod.idiomas.setdefault(codigo, {})
		self._rellenar()

	def ir_al_pendiente(self) -> None:
		"""Salta al siguiente texto sin traducir."""
		self.guardar_actual()
		total = len(self.textos)
		for paso in range(1, total + 1):
			candidato = (max(0, self.actual) + paso) % total
			if not self.mod.traduccion(self.codigo(), self.textos[candidato]):
				self.lista.SetSelection(candidato)
				self._elegir()
				self.traduccion.SetFocus()
				return
		dialogos.mostrar_mensaje(self, tr("Todos los textos están traducidos a este idioma."), self.GetTitle())

	def _cerrar(self, evento: wx.Event) -> None:
		self.guardar_actual()
		self.EndModal(wx.ID_CLOSE)


class DialogoActivarMods(wx.Dialog):
	"""Activa o desactiva los mods instalados, sin borrar nada."""

	def __init__(self, padre: wx.Window, config: Any, carpeta_mods: Path | None) -> None:
		super().__init__(padre, title=tr("Activar o desactivar mods"))
		from ..servicios import gestor_mods

		self.gestor = gestor_mods
		self.config = config
		self.carpeta_mods = carpeta_mods
		self.mods = gestor_mods.listar(config, carpeta_mods)
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.lista = nombres.crear_campo(self, tr("&Mods instalados"), wx.CheckListBox, sizer=caja,
			choices=[f"{m.nombre} ({m.id})" + (tr(", con errores") if m.errores else "") for m in self.mods],
			ayuda=tr("Marca los mods que quieres que el juego cargue. Espacio marca o desmarca. No se borra ninguno."))
		self.lista.SetMinSize(self.FromDIP(wx.Size(460, 220)))
		self.lista.SetCheckedItems([i for i, m in enumerate(self.mods) if m.activo])
		caja.Add(dialogos.crear_botonera(self, wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(caja)
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		dialogos.preparar_dialogo(self, foco_inicial=self.lista)

	def _aceptar(self, evento: wx.CommandEvent) -> None:
		marcados = set(self.lista.GetCheckedItems())
		avisos: list[str] = []
		for indice, mod in enumerate(self.mods):
			if (indice in marcados) != mod.activo:
				try:
					avisos += self.gestor.activar(mod.id, indice in marcados, self.config, self.carpeta_mods)
				except Exception as error:
					avisos.append(str(error))
		if avisos:
			dialogos.mostrar_mensaje(self, "\n".join(dict.fromkeys(avisos)), self.GetTitle())
		self.EndModal(wx.ID_OK)


class VentanaEditor(wx.Frame):
	"""Editor de mods y de escenarios."""

	def __init__(self, carpeta_mods: Path | None = None, carpeta_base: Path | None = None, config: Any = None) -> None:
		super().__init__(None, title=tr("Editor de mods de {juego}", juego=NOMBRE_JUEGO), size=wx.Size(1040, 720))
		self.carpeta_mods = carpeta_mods or rutas.mods()
		self.carpeta_base = carpeta_base
		self.config = config
		self.mod: modelo.Mod | None = None
		self.catalogo: modelo.Catalogo | None = None
		self.seccion = ""
		self.id_actual = ""
		self.original: dict[str, Any] | None = None
		self.formulario: FormularioEsquema | None = None
		self.ids_lista: list[tuple[str, bool]] = []
		self.secciones = list(datos.ESQUEMAS)
		self._crear_menus()
		self._crear_controles()
		self.CreateStatusBar()
		ayuda.habilitar_ayuda_contextual(self)
		self.Bind(wx.EVT_CLOSE, self._al_cerrar)
		self._actualizar_todo()

	# --- Construcción ---------------------------------------------------------------------

	def _crear_menus(self) -> None:
		barra = wx.MenuBar()
		self.elementos_menu: dict[str, wx.MenuItem] = {}

		def anadir(menu: wx.Menu, clave: str, etiqueta: str, funcion: Any, explicacion: str = "", clase: int = wx.ITEM_NORMAL) -> None:
			elemento = menu.Append(wx.ID_ANY, etiqueta, explicacion, clase)
			self.Bind(wx.EVT_MENU, lambda evento: funcion(), elemento)
			self.elementos_menu[clave] = elemento

		archivo = wx.Menu()
		anadir(archivo, "nuevo_mod", tr("&Nuevo mod...") + "\tCtrl+Shift+N", self.menu_nuevo_mod, tr("Crea un mod vacío."))
		anadir(archivo, "abrir", tr("&Abrir mod...") + "\tCtrl+O", self.menu_abrir, tr("Abre un mod instalado u otra carpeta."))
		anadir(archivo, "base", tr("Editar el &juego base..."), self.menu_abrir_base, tr("Abre el contenido de serie del juego para cambiarlo directamente."))
		archivo.AppendSeparator()
		anadir(archivo, "guardar", tr("&Guardar") + "\tCtrl+S", self.menu_guardar, tr("Guarda el mod protegido, listo para el juego."))
		anadir(archivo, "legible", tr("Guardar también una copia &legible"), lambda: None, tr("Además del mod protegido, deja una copia en JSON legible para depurar."), wx.ITEM_CHECK)
		anadir(archivo, "datos", tr("&Datos del mod...") + "\tCtrl+D", self.menu_datos, tr("Nombre, versión, autor, dependencias y conflictos."))
		anadir(archivo, "exportar", tr("&Exportar a ZIP...") + "\tCtrl+E", self.menu_exportar, tr("Empaqueta el mod para compartirlo."))
		archivo.AppendSeparator()
		anadir(archivo, "salir", tr("&Salir") + "\tCtrl+Q", self.Close, tr("Cierra el editor."))
		barra.Append(archivo, tr("&Archivo"))

		elemento = wx.Menu()
		anadir(elemento, "nuevo", tr("&Nuevo") + "\tCtrl+N", self.menu_nuevo, tr("Añade un elemento a la sección elegida."))
		anadir(elemento, "duplicar", tr("&Duplicar") + "\tCtrl+Shift+D", self.menu_duplicar, tr("Copia el elemento elegido con otro identificador."))
		anadir(elemento, "copiar", tr("&Copiar del juego original...") + "\tCtrl+J", self.menu_copiar, tr("Trae un elemento del juego para modificarlo."))
		anadir(elemento, "parche", tr("Crear &parche de un elemento del juego...") + "\tCtrl+P", self.menu_parche, tr("Cambia solo unos campos de un elemento del juego, sin copiarlo entero."))
		anadir(elemento, "parches", tr("Editar los parc&hes de esta sección...") + "\tCtrl+Shift+P", self.menu_parches, tr("Abre los parches de la sección elegida para editarlos en JSON validado."))
		anadir(elemento, "renombrar", tr("&Renombrar identificador...") + "\tF2", self.menu_renombrar, tr("Cambia el identificador y actualiza las referencias."))
		anadir(elemento, "restaurar", tr("Res&taurar como estaba") + "\tCtrl+R", self.restaurar, tr("Deshace los cambios hechos al elemento desde que lo abriste."))
		anadir(elemento, "eliminar", tr("&Eliminar") + "\tCtrl+Delete", self.menu_eliminar, tr("Quita el elemento del mod."))
		barra.Append(elemento, tr("E&lemento"))

		herramientas = wx.Menu()
		anadir(herramientas, "comprobar", tr("&Comprobar") + "\tF5", self.menu_comprobar, tr("Revisa el mod y lista los problemas."))
		anadir(herramientas, "activar", tr("&Activar o desactivar mods...") + "\tCtrl+M", self.menu_activar, tr("Decide qué mods carga el juego."))
		anadir(herramientas, "traducir", tr("&Traducciones del mod...") + "\tCtrl+T", self.menu_traducciones, tr("Traduce los textos del mod a otros idiomas."))
		anadir(herramientas, "guion", tr("&Guion de voces") + "\tCtrl+G", self.menu_guion, tr("Exporta las frases de narración para grabarlas o generarlas."))
		anadir(herramientas, "sonido", tr("Añadir &sonido...") + "\tCtrl+Shift+A", self.menu_sonido, tr("Copia un archivo de audio a la carpeta de sonidos del mod."))
		anadir(herramientas, "probar", tr("&Probar en el juego") + "\tF9", self.menu_probar, tr("Guarda, comprueba y abre el juego con el mod."))
		barra.Append(herramientas, tr("&Herramientas"))

		menu_ayuda = wx.Menu()
		anadir(menu_ayuda, "manual", tr("&Manual") + "\tF1", self.menu_manual, tr("Abre el manual del editor."))
		anadir(menu_ayuda, "acerca", tr("&Acerca de"), self.menu_acerca, tr("Versión y autor."))
		barra.Append(menu_ayuda, tr("A&yuda"))
		self.SetMenuBar(barra)

	def _crear_controles(self) -> None:
		self.panel = wx.Panel(self)
		principal = wx.BoxSizer(wx.HORIZONTAL)
		izquierda = wx.BoxSizer(wx.VERTICAL)
		_e, self.lista_secciones = nombres.crear_campo(self.panel, tr("&Secciones"), wx.ListBox, sizer=izquierda,
			ayuda=tr("Clases de contenido del juego. Entre paréntesis, cuántos elementos tiene el mod en cada una."))
		self.ver_todo = wx.CheckBox(self.panel, label=tr("&Ver también el juego y otros mods"))
		self.ver_todo.SetHelpText(tr("Añade a la lista de elementos los del juego y los de otros mods, marcados. No se pueden cambiar: se copian con Elemento, Copiar del juego original."))
		izquierda.Add(self.ver_todo, 0, wx.ALL, 5)
		_e2, self.lista_elementos = nombres.crear_campo(self.panel, tr("Ele&mentos"), wx.ListBox, sizer=izquierda,
			ayuda=tr("Elementos de la sección elegida. Al elegir uno, su formulario aparece en las pestañas. Control N añade uno nuevo."))
		izquierda.SetItemMinSize(self.lista_secciones, self.FromDIP(wx.Size(300, 200)))
		izquierda.SetItemMinSize(self.lista_elementos, self.FromDIP(wx.Size(300, 260)))
		principal.Add(izquierda, 0, wx.EXPAND | wx.ALL, 4)
		self.derecha = wx.BoxSizer(wx.VERTICAL)
		self.cuaderno = wx.Notebook(self.panel)
		self.derecha.Add(self.cuaderno, 1, wx.EXPAND | wx.ALL, 4)
		botones = wx.BoxSizer(wx.HORIZONTAL)
		self.boton_aplicar = wx.Button(self.panel, label=tr("A&plicar cambios"))
		self.boton_aplicar.SetHelpText(tr("Pasa al mod lo escrito en el formulario y lo comprueba. También se aplica solo al cambiar de elemento y al guardar."))
		self.boton_restaurar = wx.Button(self.panel, label=tr("&Restaurar como estaba"))
		self.boton_restaurar.SetHelpText(tr("Deshace los cambios hechos al elemento desde que lo abriste."))
		botones.Add(self.boton_aplicar, 0, wx.ALL, 4)
		botones.Add(self.boton_restaurar, 0, wx.ALL, 4)
		self.derecha.Add(botones, 0, wx.ALL, 2)
		principal.Add(self.derecha, 1, wx.EXPAND)
		self.panel.SetSizer(principal)
		self.lista_secciones.Bind(wx.EVT_LISTBOX, lambda evento: self._al_elegir_seccion())
		self.lista_elementos.Bind(wx.EVT_LISTBOX, lambda evento: self._al_elegir_elemento())
		self.ver_todo.Bind(wx.EVT_CHECKBOX, lambda evento: self._rellenar_elementos(self.id_actual))
		self.boton_aplicar.Bind(wx.EVT_BUTTON, lambda evento: self._aplicar_y_decir())
		self.boton_restaurar.Bind(wx.EVT_BUTTON, lambda evento: self.restaurar())

	# --- Estado general -------------------------------------------------------------------------

	def _actualizar_todo(self) -> None:
		"""Pone la ventana de acuerdo con el mod abierto (o con que no haya ninguno)."""
		hay = self.mod is not None
		for clave in ("guardar", "datos", "exportar", "nuevo", "duplicar", "copiar", "renombrar", "restaurar", "eliminar", "comprobar", "traducir", "guion", "sonido", "probar", "legible"):
			self.elementos_menu[clave].Enable(hay and not (self.mod.es_base and clave in ("datos", "exportar", "traducir", "sonido", "legible", "copiar")))
		for control in (self.lista_secciones, self.lista_elementos, self.ver_todo, self.cuaderno, self.boton_aplicar, self.boton_restaurar):
			control.Enable(hay)
		self._titulo()
		if not hay:
			self.lista_secciones.Clear()
			self.lista_elementos.Clear()
			self._construir_formulario("")
			self.SetStatusText(tr("No hay ningún mod abierto. Archivo, Nuevo mod o Abrir mod."))
			return
		self._rellenar_secciones()

	def _titulo(self) -> None:
		if self.mod is None:
			self.SetTitle(tr("Editor de mods de {juego}", juego=NOMBRE_JUEGO))
		else:
			marca = tr(" (sin guardar)") if self.mod.sucio else ""
			nombre = tr("Contenido de serie del juego") if self.mod.es_base else self.mod.nombre
			self.SetTitle(tr("{mod}{marca}. Editor de mods de {juego}", mod=nombre, marca=marca, juego=NOMBRE_JUEGO))

	def _rellenar_secciones(self) -> None:
		indice = max(0, self.secciones.index(self.seccion)) if self.seccion in self.secciones else 0
		self.lista_secciones.Set([f"{tr(modelo.titulo_seccion(s))} ({len(self.mod.elementos(s))})" for s in self.secciones])
		self.lista_secciones.SetSelection(indice)
		self._cambiar_seccion(self.secciones[indice], self.id_actual)

	def _cambiar_seccion(self, seccion: str, elegir: str = "") -> None:
		if seccion != self.seccion or self.formulario is None:
			self.seccion = seccion
			self._construir_formulario(seccion)
		self._rellenar_elementos(elegir)

	def _construir_formulario(self, seccion: str) -> None:
		"""Rehace las pestañas del formulario para la sección."""
		self.panel.Freeze()
		try:
			self.cuaderno.DeleteAllPages()
			self.formulario = None
			if not seccion or self.mod is None:
				return
			self.formulario = FormularioEsquema(seccion, Contexto(self.mod, self.catalogo), al_cambiar=self._marcar_cambio)
			paginas = self.formulario.grupos()
			for numero, (titulo, campos) in enumerate(paginas):
				pagina = wx.ScrolledWindow(self.cuaderno, style=wx.VSCROLL | wx.TAB_TRAVERSAL)
				pagina.SetScrollRate(0, 20)
				caja = wx.BoxSizer(wx.VERTICAL)
				aceleradores = F.Aceleradores(LETRAS_FIJAS)
				self.formulario.crear_campos(pagina, caja, campos, aceleradores)
				if numero == len(paginas) - 1:
					self.formulario.crear_otros(pagina, caja, aceleradores)
				pagina.SetSizer(caja)
				self.cuaderno.AddPage(pagina, tr(titulo))
			ayuda.asegurar_ayudas(self.cuaderno)
		finally:
			self.panel.Thaw()
			self.panel.Layout()

	def _rellenar_elementos(self, elegir: str = "") -> None:
		"""Lista los elementos de la sección: los del mod y, si se pide, los demás, marcados."""
		if self.mod is None or not self.seccion:
			return
		self.ids_lista = [(identificador, True) for identificador in self.mod.elementos(self.seccion)]
		textos = [f"{e.get('nombre', i)} ({i})" if e.get("nombre") else i for i, e in self.mod.elementos(self.seccion).items()]
		if self.ver_todo.GetValue() and self.catalogo is not None:
			propios = set(self.mod.elementos(self.seccion))
			for identificador, texto in self.catalogo.opciones(self.seccion):
				if identificador in propios:
					continue
				origen = self.catalogo.origen(self.seccion, identificador)
				marca = tr("del juego") if origen in ("", "base") else tr("del mod {mod}", mod=origen)
				self.ids_lista.append((identificador, False))
				textos.append(f"{texto}, {marca}")
		self.lista_elementos.Set(textos)
		ids = [i for i, _propio in self.ids_lista]
		if self.ids_lista:
			self.lista_elementos.SetSelection(ids.index(elegir) if elegir in ids else 0)
		self._cargar_elegido()

	def _cargar_elegido(self) -> None:
		"""Enseña en el formulario el elemento elegido en la lista."""
		indice = self.lista_elementos.GetSelection()
		if self.formulario is None or not (0 <= indice < len(self.ids_lista)):
			self.id_actual = ""
			self.original = None
			self.cuaderno.Enable(False)
			self.SetStatusText(tr("Esta sección está vacía en el mod. Control N añade un elemento."))
			return
		identificador, propio = self.ids_lista[indice]
		elemento = self.mod.elementos(self.seccion)[identificador] if propio else self.catalogo.elemento(self.seccion, identificador)
		self.id_actual = identificador if propio else ""
		self.original = copy.deepcopy(elemento) if propio else None
		self.formulario.cargar(elemento or {})
		self.cuaderno.Enable(propio)
		self.boton_aplicar.Enable(propio)
		self.boton_restaurar.Enable(propio)
		if propio:
			self.SetStatusText(tr("{seccion}: {id}", seccion=tr(modelo.titulo_seccion(self.seccion)), id=identificador))
		else:
			self.SetStatusText(tr("Este elemento no es del mod y no se puede cambiar aquí. Para modificarlo usa Elemento, Copiar del juego original."))

	def _marcar_cambio(self) -> None:
		if self.mod is not None:
			self.mod.sucio = True
			self._titulo()

	# --- Aplicar el formulario ------------------------------------------------------------------

	def aplicar(self) -> bool:
		"""Pasa al mod lo que hay en el formulario. Si algo no vale lo dice, deja el foco allí y devuelve ``False``."""
		if self.mod is None or self.formulario is None or not self.id_actual:
			return True
		try:
			elemento = self.formulario.leer()
			if not datos.ID_VALIDO.match(str(elemento.get("id", ""))):
				raise modelo.ErrorEditor(tr("El identificador solo puede llevar minúsculas, números y guion bajo, con un prefijo opcional y un punto."))
			nuevo_id = self.mod.poner(self.seccion, self.id_actual, elemento)
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), tr("No se puede aplicar"))
			self.formulario.enfocar_fallo()
			return False
		if nuevo_id != self.id_actual:
			self.id_actual = nuevo_id
		self._titulo()
		return True

	def _aplicar_y_decir(self) -> None:
		if self.aplicar():
			self._refrescar_listas()
			decir(tr("Cambios aplicados."))

	def _refrescar_listas(self) -> None:
		"""Actualiza los textos de las dos listas sin mover la selección."""
		if self.mod is None:
			return
		elegido = self.id_actual
		indice = self.lista_secciones.GetSelection()
		self.lista_secciones.Set([f"{tr(modelo.titulo_seccion(s))} ({len(self.mod.elementos(s))})" for s in self.secciones])
		self.lista_secciones.SetSelection(max(0, indice))
		self._rellenar_elementos(elegido)

	def restaurar(self) -> None:
		"""Devuelve el elemento a como estaba al abrirlo."""
		if self.mod is None or self.formulario is None or self.original is None or not self.id_actual:
			return
		self.mod.poner(self.seccion, self.id_actual, copy.deepcopy(self.original))
		self.formulario.cargar(self.original)
		self._titulo()
		decir(tr("Elemento restaurado."))

	def _al_elegir_seccion(self) -> None:
		indice = self.lista_secciones.GetSelection()
		if not (0 <= indice < len(self.secciones)):
			return
		if not self.aplicar():
			self.lista_secciones.SetSelection(self.secciones.index(self.seccion))
			return
		self.id_actual = ""
		self._cambiar_seccion(self.secciones[indice])

	def _al_elegir_elemento(self) -> None:
		ids = [i for i, _propio in self.ids_lista]
		if not self.aplicar():
			if self.id_actual in ids:
				self.lista_elementos.SetSelection(ids.index(self.id_actual))
			return
		self._cargar_elegido()

	def seleccionar(self, seccion: str, identificador: str = "") -> None:
		"""Lleva la ventana a un elemento concreto (lo usa «Comprobar» y las pruebas)."""
		if self.mod is None or seccion not in self.secciones:
			return
		self.lista_secciones.SetSelection(self.secciones.index(seccion))
		self.id_actual = ""
		self._cambiar_seccion(seccion, identificador)
		self.lista_elementos.SetFocus()

	# --- Abrir, crear y guardar -------------------------------------------------------------------

	def _puede_cerrar_mod(self) -> bool:
		"""Con cambios sin guardar, pregunta antes de perderlos."""
		if self.mod is None:
			return True
		if not self.aplicar():
			return False
		if not self.mod.sucio:
			return True
		respuesta = dialogos.confirmar(self, tr("Hay cambios sin guardar en {mod}. ¿Quieres guardarlos?", mod=self.mod.nombre), tr("Cambios sin guardar"), con_cancelar=True)
		if respuesta == wx.ID_CANCEL:
			return False
		if respuesta == wx.ID_YES:
			return self.guardar()
		return True

	def poner_mod(self, mod: modelo.Mod) -> None:
		"""Deja un mod como mod abierto y prepara el catálogo de referencias."""
		self.mod = mod
		self.catalogo = modelo.Catalogo("" if mod.es_base else mod.id, self.carpeta_base, self.carpeta_mods)
		self.seccion = ""
		self.id_actual = ""
		self.formulario = None
		self._actualizar_todo()
		primera = next((s for s in self.secciones if mod.elementos(s)), self.secciones[0])
		self.seleccionar(primera)

	def nuevo_mod(self, identificador: str, nombre: str, autor: str = "") -> None:
		"""Crea un mod vacío y lo abre."""
		self.poner_mod(modelo.Mod.nuevo(identificador, nombre, self.carpeta_mods, autor))

	def abrir_mod(self, carpeta: Path) -> None:
		"""Abre un mod de una carpeta."""
		mod = modelo.Mod.abrir(carpeta)
		self.poner_mod(mod)
		if mod.avisos_de_lectura:
			dialogos.mostrar_mensaje(self, tr("Algunos archivos no se han podido leer:") + "\n" + "\n".join(mod.avisos_de_lectura), tr("Abrir mod"), wx.ICON_WARNING)

	def guardar(self, preguntar: bool = True) -> bool:
		"""Guarda el mod. Con errores graves pregunta antes. Devuelve si se guardó."""
		if self.mod is None or not self.aplicar():
			return False
		graves = [p for p in modelo.comprobar(self.mod, self.catalogo) if p.grave]
		if graves and preguntar:
			texto = tr("El mod tiene {n} errores y el juego lo rechazará hasta que se corrijan. El primero: {primero}\n¿Guardarlo de todos modos?", n=len(graves), primero=tr(graves[0].frase()))
			if dialogos.confirmar(self, texto, tr("Guardar con errores"), peligroso=True) != wx.ID_YES:
				return False
		try:
			self.mod.guardar(protegido=True, copia_legible=self.elementos_menu["legible"].IsChecked())
		except (OSError, cifrado.ErrorProteccion) as error:
			log.exception("No se pudo guardar el mod")
			dialogos.mostrar_error(self, tr("No se ha podido guardar: {motivo}", motivo=str(error)), tr("Guardar"))
			return False
		self._titulo()
		self.SetStatusText(tr("Mod guardado."))
		decir(tr("Mod guardado."))
		return True

	# --- Menú Archivo -----------------------------------------------------------------------------

	def menu_nuevo_mod(self) -> None:
		if not self._puede_cerrar_mod():
			return
		valores = F.pedir(self, tr("Nuevo mod"), [
			F.Campo("id", tr("Identificador"), "texto", ayuda=tr("Nombre interno y de la carpeta: minúsculas, números y guion bajo. Por ejemplo, ana_islas.")),
			F.Campo("nombre", tr("Nombre"), "texto", ayuda=tr("Nombre que verá quien juega.")),
			F.Campo("autor", tr("Autor"), "texto", obligatorio=False, ayuda=tr("Tu nombre o tu apodo.")),
		])
		if valores is None:
			return
		try:
			self.nuevo_mod(valores["id"].strip().lower(), valores["nombre"], valores.get("autor", ""))
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), tr("Nuevo mod"))

	def menu_abrir(self) -> None:
		if not self._puede_cerrar_mod():
			return
		instalados = modelo.listar_carpetas_de_mods(self.carpeta_mods)
		opciones = [(str(carpeta), f"{nombre} ({identificador})") for identificador, nombre, carpeta in instalados] + [("", tr("Otra carpeta..."))]
		valores = F.pedir(self, tr("Abrir mod"), [F.Campo("mod", tr("Mod"), "lista", opciones, ayuda=tr("Mods instalados en la carpeta data, mods. La última opción deja elegir otra carpeta."))])
		if valores is None:
			return
		carpeta = valores["mod"]
		if not carpeta:
			selector = wx.DirDialog(self, tr("Carpeta del mod"), str(self.carpeta_mods))
			try:
				if selector.ShowModal() != wx.ID_OK:
					return
				carpeta = selector.GetPath()
			finally:
				selector.Destroy()
		try:
			self.abrir_mod(Path(carpeta))
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), tr("Abrir mod"))

	def menu_abrir_base(self) -> None:
		if not self._puede_cerrar_mod():
			return
		aviso = tr("Vas a editar el contenido de serie del juego, no un mod. Lo que cambies afecta a todas las partidas y se pierde al actualizar el juego. "
			"Para añadir o cambiar cosas sin ese riesgo, crea un mod. ¿Continuar?")
		if dialogos.confirmar(self, aviso, tr("Editar el juego base"), peligroso=True) != wx.ID_YES:
			return
		try:
			self.poner_mod(modelo.Mod.abrir_base(self.carpeta_base))
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), tr("Editar el juego base"))

	def menu_guardar(self) -> None:
		self.guardar()

	def menu_datos(self) -> None:
		if self.mod is None or self.mod.es_base:
			return
		m = self.mod.manifiesto
		otros = sorted({identificador for identificador, _n, _c in modelo.listar_carpetas_de_mods(self.carpeta_mods) if identificador != self.mod.id}
			| set(m.get("dependencias", [])) | set(m.get("conflictos", [])) | set(m.get("cargar_despues_de", [])))
		opciones = [(o, o) for o in otros]
		campos = [
			F.Campo("nombre", tr("Nombre"), "texto", defecto=m.get("nombre", ""), ayuda=tr("Nombre que verá quien juega.")),
			F.Campo("version", tr("Versión"), "texto", defecto=m.get("version", "1.0"), ayuda=tr("Texto libre, como 1.0. Se apunta en las partidas guardadas.")),
			F.Campo("autor", tr("Autor"), "texto", defecto=m.get("autor", ""), obligatorio=False),
			F.Campo("descripcion", tr("Descripción"), "largo", defecto=m.get("descripcion", ""), obligatorio=False, ayuda=tr("Qué añade o cambia el mod.")),
			F.Campo("requiere_juego", tr("Versión mínima del juego"), "texto", defecto=m.get("requiere_juego", VERSION), obligatorio=False),
		]
		if opciones:
			campos += [
				F.Campo("dependencias", tr("Depende de"), "multiple", opciones, list(m.get("dependencias", [])), obligatorio=False, ayuda=tr("Mods que deben estar instalados y activos. Se cargan antes.")),
				F.Campo("conflictos", tr("Incompatible con"), "multiple", opciones, list(m.get("conflictos", [])), obligatorio=False, ayuda=tr("Mods con los que no puede cargarse a la vez.")),
				F.Campo("cargar_despues_de", tr("Cargar después de"), "multiple", opciones, list(m.get("cargar_despues_de", [])), obligatorio=False, ayuda=tr("Orden preferido, sin exigir que el otro esté.")),
			]
		valores = F.pedir(self, tr("Datos del mod {id}", id=self.mod.id), campos)
		if valores is None:
			return
		for clave, valor in valores.items():
			if m.get(clave) != valor:
				m[clave] = valor
				self.mod.sucio = True
		self._titulo()

	def menu_exportar(self) -> None:
		if self.mod is None or not self.guardar():
			return
		try:
			salida = self.mod.exportar_zip(rutas.asegurar(rutas.exportaciones()))
		except (modelo.ErrorEditor, OSError) as error:
			dialogos.mostrar_error(self, str(error), tr("Exportar"))
			return
		dialogos.mostrar_mensaje(self, tr("Mod exportado en la carpeta data, exportaciones, con el nombre {nombre}.", nombre=salida.name), tr("Exportar"))

	# --- Menú Elemento ----------------------------------------------------------------------------

	def menu_nuevo(self) -> None:
		if self.mod is None or not self.seccion or not self.aplicar():
			return
		elemento = self.mod.crear(self.seccion)
		self._refrescar_listas()
		self.seleccionar(self.seccion, elemento["id"])
		decir(tr("Elemento nuevo: {id}. Rellena sus datos.", id=elemento["id"]))
		if self.formulario and self.formulario.campos:
			self.cuaderno.SetSelection(0)
			self.formulario.campos[0].control.SetFocus()

	def menu_duplicar(self) -> None:
		if self.mod is None or not self.id_actual or not self.aplicar():
			return
		nuevo = self.mod.duplicar(self.seccion, self.id_actual)
		self._refrescar_listas()
		self.seleccionar(self.seccion, nuevo)
		decir(tr("Duplicado como {id}.", id=nuevo))

	def menu_copiar(self) -> None:
		if self.mod is None or self.catalogo is None or not self.seccion or not self.aplicar():
			return
		opciones = [(i, t) for i, t in self.catalogo.opciones(self.seccion)]
		if not opciones:
			dialogos.mostrar_mensaje(self, tr("El juego no tiene elementos en esta sección."), tr("Copiar del juego"))
			return
		valores = F.pedir(self, tr("Copiar del juego original"), [
			F.Campo("elemento", tr("Elemento"), "lista", opciones, ayuda=tr("Elemento del juego o de otro mod que quieres traer.")),
			F.Campo("id_nuevo", tr("Identificador nuevo"), "texto", obligatorio=False,
				ayuda=tr("Déjalo vacío para conservar el mismo identificador: tu versión sustituirá a la del juego. Con otro identificador se añade como elemento nuevo.")),
		])
		if valores is None:
			return
		nuevo_id = valores.get("id_nuevo", "").strip()
		if nuevo_id and not datos.ID_VALIDO.match(nuevo_id):
			dialogos.mostrar_error(self, tr("El identificador solo puede llevar minúsculas, números y guion bajo, con un prefijo opcional y un punto."), tr("Copiar del juego"))
			return
		try:
			destino = self.mod.copiar_de(self.catalogo, self.seccion, valores["elemento"], nuevo_id)
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), tr("Copiar del juego"))
			return
		self._refrescar_listas()
		self.seleccionar(self.seccion, destino)
		decir(tr("Copiado como {id}.", id=destino))

	def menu_parche(self) -> None:
		"""Crea un parche vacío sobre un elemento del juego y abre los parches de la sección para rellenarlo."""
		if self.mod is None or self.catalogo is None or not self.seccion or not self.aplicar():
			return
		opciones = [(i, t) for i, t in self.catalogo.opciones(self.seccion)]
		if not opciones:
			dialogos.mostrar_mensaje(self, tr("El juego no tiene elementos en esta sección."), tr("Crear parche"))
			return
		valores = F.pedir(self, tr("Crear parche de un elemento del juego"), [
			F.Campo("elemento", tr("Elemento"), "lista", opciones, ayuda=tr("Elemento del juego o de otro mod que quieres retocar. Solo cambiarás los campos que digas; el resto seguirá siendo el del juego, aunque cambie en una versión nueva.")),
		], introduccion=tr("Un parche lleva hasta cuatro operaciones: poner (sustituye un campo), anadir (agrega a una lista), fusionar (añade o cambia claves de un mapa) y quitar (retira valores de una lista o claves de un mapa)."))
		if valores is None:
			return
		try:
			self.mod.crear_parche(self.catalogo, self.seccion, valores["elemento"])
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), tr("Crear parche"))
			return
		self._actualizar_titulo() if hasattr(self, "_actualizar_titulo") else None
		self.menu_parches()

	def menu_parches(self) -> None:
		"""Edita en JSON los parches de la sección elegida; no se aceptan si no se pueden aplicar."""
		if self.mod is None or self.catalogo is None or not self.seccion:
			return
		from .formulario_esquema import DialogoJSON

		actuales = [dict(parche) for parche in self.mod.parches_de(self.seccion)]
		while True:
			dialogo = DialogoJSON(self, tr("Parches de {seccion}", seccion=modelo.titulo_seccion(self.seccion)), actuales)
			try:
				if dialogo.ShowModal() != wx.ID_OK:
					return
				actuales = dialogo.resultado
			finally:
				dialogo.Destroy()
			try:
				self.mod.poner_parches(self.catalogo, self.seccion, actuales)
			except modelo.ErrorEditor as error:
				dialogos.mostrar_error(self, str(error), tr("Parches"))
				continue
			decir(tr("Parches guardados en el mod: {n}.", n=len(self.mod.parches_de(self.seccion))))
			return

	def menu_renombrar(self) -> None:
		if self.mod is None or not self.id_actual or not self.aplicar():
			return
		nuevo = dialogos.pedir_texto(self, tr("&Identificador nuevo"), tr("Renombrar {id}", id=self.id_actual), self.id_actual)
		if nuevo is None or nuevo.strip() == self.id_actual:
			return
		try:
			cambiadas = self.mod.renombrar(self.seccion, self.id_actual, nuevo.strip())
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), tr("Renombrar"))
			return
		self.id_actual = nuevo.strip()
		self._refrescar_listas()
		decir(tr("Renombrado. Referencias actualizadas: {n}.", n=cambiadas))

	def menu_eliminar(self) -> None:
		if self.mod is None or not self.id_actual:
			return
		if dialogos.confirmar(self, tr("¿Eliminar {id} del mod?", id=self.id_actual), tr("Eliminar"), peligroso=True) != wx.ID_YES:
			return
		self.mod.eliminar(self.seccion, self.id_actual)
		self.id_actual = ""
		self._refrescar_listas()
		self._titulo()
		decir(tr("Elemento eliminado."))

	# --- Menú Herramientas -------------------------------------------------------------------------

	def comprobar(self, guardado: bool = False) -> list[modelo.Problema]:
		"""Problemas del mod en memoria y, si se pide y está guardado, los de cargarlo como hará el juego."""
		if self.mod is None or self.catalogo is None:
			return []
		problemas = modelo.comprobar(self.mod, self.catalogo)
		if guardado and not self.mod.sucio and self.mod.carpeta.is_dir() and not any(p.grave for p in problemas):
			vistos = {p.texto for p in problemas}
			problemas += [p for p in modelo.comprobar_guardado(self.mod, self.carpeta_base) if p.texto not in vistos]
		return problemas

	def menu_comprobar(self) -> None:
		if self.mod is None or not self.aplicar():
			return
		problemas = self.comprobar(guardado=True)
		if not problemas:
			dialogos.mostrar_mensaje(self, tr("No se ha encontrado ningún problema."), tr("Comprobar"))
			return
		dialogo = DialogoProblemas(self, problemas)
		try:
			dialogo.ShowModal()
			elegido = dialogo.elegido
		finally:
			dialogo.Destroy()
		if elegido is not None and elegido.seccion:
			self.seleccionar(elegido.seccion, elegido.id)

	def menu_activar(self) -> None:
		dialogo = DialogoActivarMods(self, self.config, self.carpeta_mods)
		try:
			dialogo.ShowModal()
		finally:
			dialogo.Destroy()

	def menu_traducciones(self) -> None:
		if self.mod is None or self.mod.es_base or not self.aplicar():
			return
		if not self.mod.textos_traducibles():
			dialogos.mostrar_mensaje(self, tr("El mod todavía no tiene textos que traducir."), tr("Traducciones"))
			return
		dialogo = DialogoTraducciones(self, self.mod)
		try:
			dialogo.ShowModal()
		finally:
			dialogo.Destroy()
		self._titulo()

	def menu_guion(self) -> None:
		if self.mod is None or not self.aplicar():
			return
		if not self.mod.elementos("narracion"):
			dialogos.mostrar_mensaje(self, tr("El mod no tiene frases en la sección Narración."), tr("Guion de voces"))
			return
		destino = rutas.asegurar(rutas.exportaciones()) / f"guion_{self.mod.id}.txt"
		destino.write_text(self.mod.guion_de_voces(), encoding="utf-8")
		orden = f"python herramientas/generar_voces.py --mod {self.mod.id}"
		herramienta = rutas.raiz() / "herramientas" / "generar_voces.py"
		if getattr(sys, "frozen", False) or not herramienta.is_file():
			dialogos.mostrar_mensaje(self, tr("Guion guardado en la carpeta data, exportaciones, con el nombre {nombre}. Las voces del mod se generan dentro de su carpeta, desde el código fuente del juego, con esta orden: {orden}", nombre=destino.name, orden=orden), tr("Guion de voces"))
			return
		pregunta = tr("Guion guardado en la carpeta data, exportaciones, con el nombre {nombre}. ¿Generar ahora las voces del mod en su carpeta? Tarda unos segundos por frase y sigue en segundo plano. La orden es: {orden}", nombre=destino.name, orden=orden)
		if dialogos.confirmar(self, pregunta, tr("Guion de voces")) == wx.ID_YES and self.guardar():
			try:
				subprocess.Popen([sys.executable, str(herramienta), "--mod", str(self.mod.carpeta)], cwd=str(rutas.raiz()))
				dialogos.mostrar_mensaje(self, tr("Generando las voces en segundo plano. Aparecerán en la carpeta voces del mod."), tr("Guion de voces"))
			except OSError as error:
				dialogos.mostrar_error(self, str(error), tr("Guion de voces"))

	def menu_sonido(self) -> None:
		if self.mod is None or self.mod.es_base:
			return
		selector = wx.FileDialog(self, tr("Sonido que añadir"), wildcard=tr("Audio") + " (*.ogg;*.wav;*.flac;*.mp3)|*.ogg;*.wav;*.flac;*.mp3", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
		try:
			if selector.ShowModal() != wx.ID_OK:
				return
			origen = Path(selector.GetPath())
		finally:
			selector.Destroy()
		try:
			destino = self.mod.anadir_sonido(origen)
		except (modelo.ErrorEditor, OSError) as error:
			dialogos.mostrar_error(self, str(error), tr("Añadir sonido"))
			return
		dialogos.mostrar_mensaje(self, tr("Sonido añadido al mod con el nombre {nombre} y apuntado en sonidos.json. Para usarlo, escribe {clave} en el campo Sonido de un suceso, una crisis, una anomalía, una megaestructura o un escenario.", nombre=destino.name, clave=destino.stem), tr("Añadir sonido"))

	def menu_probar(self) -> None:
		if self.mod is None or not self.guardar():
			return
		graves = [p for p in self.comprobar(guardado=True) if p.grave]
		if graves:
			dialogos.mostrar_error(self, tr("El mod tiene errores y el juego no lo cargaría. Usa Herramientas, Comprobar. El primero: {primero}", primero=tr(graves[0].frase())), tr("Probar en el juego"))
			return
		try:
			if getattr(sys, "frozen", False):
				subprocess.Popen([str(rutas.raiz() / "OmniGenesis.exe")], cwd=str(rutas.raiz()))
			else:
				subprocess.Popen([sys.executable, str(rutas.raiz() / "main.py")], cwd=str(rutas.raiz()))
		except OSError:
			log.exception("No se pudo abrir el juego")
			dialogos.mostrar_error(self, tr("No se ha podido abrir el juego."), tr("Probar en el juego"))
			return
		decir(tr("Abriendo el juego en otra ventana."))

	# --- Menú Ayuda ---------------------------------------------------------------------------------

	def menu_manual(self) -> None:
		for codigo in (i18n.codigo(), "en", "es"):
			ruta = rutas.documentos() / codigo / "editor.html"
			if ruta.is_file():
				try:
					os.startfile(str(ruta))  # type: ignore[attr-defined]
				except (OSError, AttributeError):
					log.exception("No se pudo abrir el manual")
				return
		dialogos.mostrar_mensaje(self, tr(
			"El manual del editor no está instalado. Lo esencial: elige una sección y un elemento con las listas; el formulario está en las pestañas, "
			"que se recorren con Control Tabulador. Control H explica el campo enfocado. Control N añade un elemento, Control S guarda y F5 comprueba el mod."), tr("Manual"))

	def menu_acerca(self) -> None:
		dialogos.mostrar_mensaje(self, tr("Editor de mods de {juego}, versión {version}.\nHecho por {autor}. Copyright {anio}. Software libre con licencia MIT.\n"
			"Los mods son solo datos: el juego nunca ejecuta código de un mod.", juego=NOMBRE_JUEGO, version=VERSION, autor=AUTOR, anio=ANIO), tr("Acerca de"))

	def _al_cerrar(self, evento: wx.CloseEvent) -> None:
		if evento.CanVeto() and not self._puede_cerrar_mod():
			evento.Veto()
			return
		self.Destroy()


def preparar_idioma(config: Any = None) -> None:
	"""Activa el idioma de las opciones del juego y deja ``_`` disponible para las piezas wx compartidas."""
	preferido = "auto"
	try:
		if config is None:
			from .. import config as configuracion
			config = configuracion.cfg()
		preferido = str(config.get("general.idioma") or "auto")
	except Exception:
		log.debug("Sin opciones del juego; el editor usa el idioma del sistema", exc_info=True)
	i18n.cargar(i18n.elegir(preferido))
	builtins._ = tr  # type: ignore[attr-defined]


def ejecutar(argumentos: list[str] | None = None) -> int:
	"""Abre el editor. Con una carpeta de mod como argumento, la abre directamente."""
	from ..nucleo import registro
	from ..wx.accesibilidad import idioma

	registro.iniciar()
	preparar_idioma()
	aplicacion = wx.App(False)
	wx.HelpProvider.Set(wx.SimpleHelpProvider())
	aplicacion.locale_es = idioma.fijar_idioma_espanol() if i18n.codigo() == "es" else None
	voz.configurar(retraso_ms=120)
	ventana = VentanaEditor()
	for argumento in (argumentos or [])[:1]:
		try:
			ventana.abrir_mod(Path(argumento))
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(ventana, str(error), tr("Abrir mod"))
	ventana.Show()
	ventana.lista_secciones.SetFocus()
	aplicacion.MainLoop()
	return 0
