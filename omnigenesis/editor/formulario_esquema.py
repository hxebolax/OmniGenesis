"""Formularios del editor generados desde los esquemas del contenido.

Un mismo esquema da el formulario, la ayuda de cada campo (Control H) y la comprobación.
Cada tipo de campo tiene su control nativo:

- texto, entero y decimal: cuadro de texto (los números se validan al leer);
- largo y textos: cuadro de varias líneas (en «textos», uno por línea);
- sí o no: casilla; opción y referencia: lista desplegable con todo lo que existe;
- varias referencias: lista de casillas;
- mapas (recurso = cantidad, clave = número): cuadro de varias líneas con una entrada por
  línea; F4 abre la lista de claves válidas para añadir una sin escribirla;
- listas de objetos y objetos con subesquema: un botón que dice cuántos hay y abre su editor;
- lo que el esquema no conoce se conserva y se edita en «Otros campos», en JSON.

Las reglas de accesibilidad son las de las piezas compartidas: etiqueta creada antes que su
control, letra de acceso única en lo que se ve a la vez y ayuda en cada campo.
"""

from __future__ import annotations

import json
from typing import Any, Callable

import wx

from ..nucleo.i18n import tr
from ..presentacion import nombres_claves
from ..wx.accesibilidad import dialogos, nombres
from ..wx.formulario import Aceleradores
from . import modelo

# Reparto de los campos en pestañas, por su clave. Lo que no esté va a «Otros datos».
GRUPOS: list[tuple[str, tuple[str, ...]]] = [
	("Identidad", ("id", "nombre", "descripcion", "categoria", "grupo", "tipo", "rama", "ambito", "dominio", "medio", "era", "era_minima", "era_maxima",
		"orden", "fase", "anios_por_turno", "etapa", "terreno", "voz", "texto", "semilla", "narracion", "donde", "unidad")),
	("Requisitos", ("requiere", "requiere_alguna", "requiere_tec", "requiere_edificio", "requiere_yacimiento", "incompatible", "excluye", "condiciones",
		"retroceso", "obsoleto_por", "obsoleta", "sustituye_a", "unico", "especulativa", "fisica", "prueba", "fin_de_era", "almacenable", "sucesion")),
	("Costes y producción", ("coste", "coste_variacion", "coste_energia", "coste_legitimidad", "turnos", "trabajadores", "entradas", "salidas", "mantenimiento",
		"energia", "prototipo", "industria", "masa", "volumen", "potencia", "calor", "tripulacion", "personal", "suministro", "valor_base", "perecedero",
		"contaminacion", "nivel_max", "periodo_electoral")),
	("Efectos y cifras", ("efectos", "atributos", "intereses", "tensiones", "apoyos", "recompensas", "pesos", "rasgos", "yacimientos", "valores", "fuerza",
		"defensa", "riesgo", "probabilidad", "peso", "peso_base", "avisos", "duracion", "falso_positivo", "estudio", "temperatura", "luz", "quimica",
		"humedad", "nutrientes", "capacidad", "estabilidad")),
]
MAX_POR_PAGINA = 11
SIN_VALOR = ""


class Contexto:
	"""Lo que un formulario necesita saber del mod abierto para ofrecer referencias."""

	def __init__(self, mod: modelo.Mod | None, catalogo: modelo.Catalogo | None) -> None:
		self.mod = mod
		self.catalogo = catalogo

	def opciones(self, seccion: str) -> list[tuple[str, str]]:
		"""Opciones para una referencia a esa sección."""
		if self.catalogo is None:
			return [(i, i) for i in (self.mod.elementos(seccion) if self.mod else {})]
		return self.catalogo.opciones(seccion, self.mod)


class Campo:
	"""Un campo del formulario: su control y cómo se carga y se lee."""

	def __init__(self, formulario: "FormularioEsquema", padre: wx.Window, sizer: wx.Sizer, clave: str, tipo: str, obligatorio: bool, extra: Any,
			aceleradores: Aceleradores) -> None:
		self.formulario = formulario
		self.clave = clave
		self.tipo = tipo
		self.obligatorio = obligatorio
		self.extra = extra
		self.valor_complejo: Any = None
		self.valores_opcion: list[str] = []
		self.estaba = False
		self.tipo_cargado = tipo
		self.nombre = tr(modelo.etiqueta_campo(clave, formulario.sub))
		ayuda = tr(modelo.ayuda_campo(clave, formulario.sub)) if modelo.ayuda_campo(clave, formulario.sub) else ""
		self.sub = modelo.subesquema(formulario.esquema, clave)
		etiqueta = aceleradores.poner(self.nombre)
		contexto = formulario.contexto
		if tipo == "si_no":
			self.control: wx.Window = wx.CheckBox(padre, label=etiqueta)
			sizer.Add(self.control, 0, wx.ALL, 6)
		elif tipo in ("opcion", "ref"):
			_e, self.control = nombres.crear_campo(padre, etiqueta, wx.Choice, sizer=sizer)
			if tipo == "opcion":
				self.valores_opcion = ([] if obligatorio and SIN_VALOR not in (extra or []) else [SIN_VALOR]) + [str(v) for v in (extra or []) if v != SIN_VALOR]
				self.control.Set([tr("(sin valor)") if v == SIN_VALOR else nombres_claves.legible(v) for v in self.valores_opcion])
			else:
				opciones = contexto.opciones(str(extra))
				self.valores_opcion = [SIN_VALOR] + [i for i, _t in opciones]
				self.control.Set([tr("(ninguno)")] + [t for _i, t in opciones])
			ayuda = (ayuda + " " if ayuda else "") + tr("Escribe las primeras letras para saltar a una opción.")
		elif tipo == "refs":
			_e, self.control = nombres.crear_campo(padre, etiqueta, wx.CheckListBox, sizer=sizer)
			opciones = contexto.opciones(str(extra))
			self.valores_opcion = [i for i, _t in opciones]
			self.control.Set([t for _i, t in opciones])
			self.control.SetMinSize(padre.FromDIP(wx.Size(420, 110)))
			ayuda = (ayuda + " " if ayuda else "") + tr("Espacio marca o desmarca cada elemento.")
		elif tipo in ("mapa_ref", "mapa"):
			_e, self.control = nombres.crear_campo(padre, etiqueta, wx.TextCtrl, style=wx.TE_MULTILINE, sizer=sizer)
			self.control.SetMinSize(padre.FromDIP(wx.Size(420, 80)))
			self.control.Bind(wx.EVT_KEY_DOWN, self._tecla_mapa)
			ayuda = (ayuda + " " if ayuda else "") + tr("Una entrada por línea, con la forma clave = número. F4 abre la lista de claves válidas para añadir una.")
		elif tipo == "lista" or (tipo == "objeto" and self.sub):
			self.control = wx.Button(padre, label=etiqueta)
			self.etiqueta_base = etiqueta
			self.control.Bind(wx.EVT_BUTTON, lambda evento: self._editar_complejo())
			sizer.Add(self.control, 0, wx.ALL, 6)
			ayuda = (ayuda + " " if ayuda else "") + tr("Intro abre su editor.")
		elif tipo in ("largo", "textos", "objeto"):
			_e, self.control = nombres.crear_campo(padre, etiqueta, wx.TextCtrl, style=wx.TE_MULTILINE, sizer=sizer)
			self.control.SetMinSize(padre.FromDIP(wx.Size(420, 80)))
			if tipo == "textos":
				ayuda = (ayuda + " " if ayuda else "") + tr("Un texto por línea.")
			if tipo == "objeto":
				ayuda = (ayuda + " " if ayuda else "") + tr("En formato JSON, entre llaves.")
		else:
			_e, self.control = nombres.crear_campo(padre, etiqueta, wx.TextCtrl, sizer=sizer)
		if obligatorio:
			ayuda = (ayuda + " " if ayuda else "") + tr("Es obligatorio.")
		self.control.SetHelpText(ayuda or self.nombre)

	# --- Mapas: F4 propone claves --------------------------------------------------

	def _tecla_mapa(self, evento: wx.KeyEvent) -> None:
		if evento.GetKeyCode() == wx.WXK_F4 and evento.GetModifiers() == wx.MOD_NONE:
			self._anadir_a_mapa()
			return
		evento.Skip()

	def _anadir_a_mapa(self) -> None:
		"""Diálogo para añadir una entrada al mapa eligiendo la clave de una lista."""
		if self.tipo == "mapa_ref":
			opciones = self.formulario.contexto.opciones(str(self.extra))
		else:
			# Las claves que algún sistema entiende en este campo de esta sección (vocabulario del juego).
			seccion = getattr(self.formulario, "seccion", "") or getattr(self.formulario, "esquema", "")
			opciones = [(clave, nombres_claves.legible(clave)) for clave in modelo.claves_conocidas(str(seccion), self.clave if hasattr(self, "clave") else "efectos")]
		dialogo = DialogoEntradaMapa(self.control.GetTopLevelParent(), self.nombre, opciones, libre=self.tipo == "mapa")
		try:
			if dialogo.ShowModal() == wx.ID_OK:
				clave, valor = dialogo.resultado
				texto = self.control.GetValue().rstrip("\n")
				self.control.SetValue((texto + "\n" if texto else "") + f"{clave} = {valor:g}")
		finally:
			dialogo.Destroy()
			self.control.SetFocus()

	# --- Listas y objetos con editor propio --------------------------------------------

	def _resumen(self) -> str:
		"""Texto del botón: el nombre del campo y cuántas cosas tiene."""
		if self.tipo_cargado == "lista":
			cuantos = len(self.valor_complejo or [])
			return tr("{campo}: {n} elementos", campo=self.etiqueta_base, n=cuantos)
		lleno = bool(self.valor_complejo)
		return tr("{campo}: con datos", campo=self.etiqueta_base) if lleno else tr("{campo}: vacío", campo=self.etiqueta_base)

	def _editar_complejo(self) -> None:
		ventana = self.control.GetTopLevelParent()
		if self.tipo == "lista":
			dialogo: wx.Dialog = DialogoLista(ventana, self.nombre, list(self.valor_complejo or []), self.sub, self.formulario.contexto)
		else:
			dialogo = DialogoSubelemento(ventana, self.nombre, dict(self.valor_complejo or {}), self.sub, self.formulario.contexto)
		try:
			if dialogo.ShowModal() == wx.ID_OK:
				self.valor_complejo = dialogo.resultado
				self.control.SetLabel(self._resumen())
				self.formulario.cambiado()
		finally:
			dialogo.Destroy()
			self.control.SetFocus()

	# --- Cargar y leer ----------------------------------------------------------------------

	def admite(self, valor: Any) -> bool:
		"""¿Cabe este valor en el control? Lo que no cabe se edita en «Otros campos» para no perderlo."""
		numero = isinstance(valor, (int, float)) and not isinstance(valor, bool)
		if valor is None:
			return False
		if self.tipo == "si_no":
			return isinstance(valor, bool)
		if self.tipo in ("texto", "largo", "ref", "opcion"):
			return isinstance(valor, str) and (self.tipo != "texto" or chr(10) not in valor)
		if self.tipo == "entero":
			return isinstance(valor, int) and not isinstance(valor, bool)
		if self.tipo == "decimal":
			return numero
		if self.tipo in ("refs", "textos"):
			return isinstance(valor, list) and all(isinstance(v, str) for v in valor)
		if self.tipo == "mapa_ref":
			return numero or (isinstance(valor, dict) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in valor.values()))
		if self.tipo == "mapa":
			return isinstance(valor, dict) and all(not isinstance(v, (dict, list)) for v in valor.values())
		if self.tipo == "lista":
			return isinstance(valor, list)
		return isinstance(valor, dict)

	def cargar(self, elemento: dict[str, Any]) -> None:
		"""Pone en el control el valor del elemento (o lo deja vacío si no lo tiene)."""
		self.estaba = self.clave in elemento
		valor = elemento.get(self.clave)
		self.valor_cargado = valor
		self.tipo_cargado = self.tipo
		if self.tipo == "si_no":
			self.control.SetValue(bool(valor))
		elif self.tipo in ("opcion", "ref"):
			texto = "" if valor is None else str(valor)
			if texto not in self.valores_opcion:
				self.valores_opcion.append(texto)
				self.control.Append(tr("{id} (no existe)", id=texto) if self.tipo == "ref" else texto)
			self.control.SetSelection(self.valores_opcion.index(texto))
		elif self.tipo == "refs":
			lista = [str(v) for v in (valor or [])] if isinstance(valor, list) else []
			for falta in lista:
				if falta not in self.valores_opcion:
					self.valores_opcion.append(falta)
					self.control.Append(tr("{id} (no existe)", id=falta))
			self.control.SetCheckedItems([self.valores_opcion.index(v) for v in lista])
			# Se recuerda el orden escrito: guardar sin cambios no debe reordenar el archivo.
			self.orden_cargado = lista
		elif self.tipo in ("mapa_ref", "mapa"):
			if isinstance(valor, dict) or valor is None:
				self.control.SetValue(modelo.texto_de_mapa(valor or {}))
			else:
				# Hay campos, como el coste de una tecnología, que el juego guarda como un número suelto.
				self.tipo_cargado = "decimal"
				self.control.SetValue(f"{valor:g}" if isinstance(valor, (int, float)) and not isinstance(valor, bool) else json.dumps(valor, ensure_ascii=False))
		elif self.tipo == "lista" or (self.tipo == "objeto" and self.sub):
			self.valor_complejo = valor if valor is not None else ([] if self.tipo == "lista" else {})
			self.control.SetLabel(self._resumen())
		elif self.tipo == "textos":
			self.control.SetValue("\n".join(str(v) for v in (valor or [])) if isinstance(valor, list) else "")
		elif self.tipo == "objeto":
			self.control.SetValue(json.dumps(valor, ensure_ascii=False, indent="\t") if valor else "")
		elif valor is None:
			self.control.SetValue("")
		elif isinstance(valor, float):
			self.control.SetValue(f"{valor:g}")
		else:
			self.control.SetValue(str(valor))

	def leer(self) -> tuple[bool, Any]:
		"""Devuelve ``(hay_valor, valor)``. Lanza ``ErrorEditor`` si lo escrito no vale.

		Si lo leído vale lo mismo que lo cargado se devuelve lo cargado tal cual, para no cambiar
		«4.0» por «4» ni el orden de un mapa en un elemento que nadie ha tocado.
		"""
		hay, valor = self._leer()
		previo = getattr(self, "valor_cargado", None)
		if hay and self.estaba and valor == previo and isinstance(valor, bool) == isinstance(previo, bool):
			return hay, previo
		return hay, valor

	def _leer(self) -> tuple[bool, Any]:
		"""Lectura del control, sin comparar con lo cargado."""
		if self.tipo == "si_no":
			marcado = bool(self.control.GetValue())
			return (marcado or self.estaba or self.obligatorio), marcado
		if self.tipo in ("opcion", "ref"):
			indice = self.control.GetSelection()
			valor = self.valores_opcion[indice] if 0 <= indice < len(self.valores_opcion) else SIN_VALOR
			if valor == SIN_VALOR and self.obligatorio and self.tipo == "ref":
				raise modelo.ErrorEditor(tr("Falta elegir «{campo}».", campo=self.nombre))
			return valor != SIN_VALOR or self.obligatorio, valor
		if self.tipo == "refs":
			elegidos = [self.valores_opcion[i] for i in self.control.GetCheckedItems() if i < len(self.valores_opcion)]
			previos = [v for v in getattr(self, "orden_cargado", []) if v in elegidos]
			elegidos = previos + [v for v in elegidos if v not in previos]
			return bool(elegidos) or self.estaba or self.obligatorio, elegidos
		if self.tipo in ("mapa_ref", "mapa"):
			texto = self.control.GetValue()
			if self.tipo_cargado == "decimal" and "=" not in texto and texto.strip():
				return True, modelo.numero_de_texto(texto, False, self.nombre)
			try:
				mapa = modelo.mapa_de_texto(texto, solo_numeros=self.tipo == "mapa_ref")
			except modelo.ErrorEditor as error:
				raise modelo.ErrorEditor(f"{self.nombre}. {error}") from None
			return bool(mapa) or self.estaba or self.obligatorio, mapa
		if self.tipo == "lista" or (self.tipo == "objeto" and self.sub):
			return bool(self.valor_complejo) or self.estaba or self.obligatorio, self.valor_complejo
		texto = self.control.GetValue()
		if self.tipo == "textos":
			lineas = [linea.strip() for linea in texto.splitlines() if linea.strip()]
			return bool(lineas) or self.estaba or self.obligatorio, lineas
		if self.tipo == "objeto":
			objeto = modelo.json_de_texto(texto, self.nombre, dict)
			return bool(objeto) or self.estaba or self.obligatorio, objeto
		if self.tipo in ("entero", "decimal"):
			if not texto.strip():
				if self.obligatorio:
					raise modelo.ErrorEditor(tr("Falta rellenar «{campo}».", campo=self.nombre))
				return False, None
			return True, modelo.numero_de_texto(texto, self.tipo == "entero", self.nombre)
		if not texto.strip() and self.obligatorio:
			raise modelo.ErrorEditor(tr("Falta rellenar «{campo}».", campo=self.nombre))
		return bool(texto.strip()) or self.obligatorio, texto.strip() if self.tipo == "texto" else texto.rstrip()


class FormularioEsquema:
	"""Conjunto de campos de un esquema. No es una ventana: crea sus controles dentro de las que le den."""

	def __init__(self, esquema: str, contexto: Contexto, sub: bool = False, al_cambiar: Callable[[], None] | None = None) -> None:
		self.esquema = esquema
		self.contexto = contexto
		self.sub = sub
		self.campos: list[Campo] = []
		self.otros: wx.TextCtrl | None = None
		self._al_cambiar = al_cambiar

	def cambiado(self) -> None:
		"""Un editor hijo ha cambiado un valor."""
		if self._al_cambiar is not None:
			self._al_cambiar()

	def grupos(self) -> list[tuple[str, list[modelo.datos.Campo]]]:
		"""Campos del esquema repartidos en páginas, sin dejar ninguna demasiado larga."""
		pendientes = list(modelo.esquema_de(self.esquema))
		paginas: list[tuple[str, list[Any]]] = []
		for titulo, claves in GRUPOS:
			propios = [campo for campo in pendientes if campo[0] in claves]
			pendientes = [campo for campo in pendientes if campo[0] not in claves]
			for inicio in range(0, len(propios), MAX_POR_PAGINA):
				sufijo = f" {inicio // MAX_POR_PAGINA + 1}" if len(propios) > MAX_POR_PAGINA else ""
				paginas.append((titulo + sufijo, propios[inicio:inicio + MAX_POR_PAGINA]))
		if pendientes:
			paginas.append(("Otros datos", pendientes))
		return paginas

	def crear_campos(self, padre: wx.Window, sizer: wx.Sizer, campos: list[Any], aceleradores: Aceleradores) -> None:
		"""Crea los controles de unos campos dentro de un panel."""
		for clave, tipo, obligatorio, extra in campos:
			self.campos.append(Campo(self, padre, sizer, clave, tipo, obligatorio, extra, aceleradores))

	def crear_otros(self, padre: wx.Window, sizer: wx.Sizer, aceleradores: Aceleradores) -> None:
		"""Cuadro para lo que el esquema no conoce: se conserva siempre y se puede editar en JSON."""
		_e, self.otros = nombres.crear_campo(padre, aceleradores.poner(tr("Otros campos, en JSON")), wx.TextCtrl, style=wx.TE_MULTILINE, sizer=sizer,
			ayuda=tr("Campos que el formulario no conoce. Se guardan tal cual. Deben formar un objeto JSON, entre llaves; vacío si no hay ninguno."))
		self.otros.SetMinSize(padre.FromDIP(wx.Size(420, 110)))

	def cargar(self, elemento: dict[str, Any]) -> None:
		"""Enseña un elemento."""
		# Un valor con una forma que su control no admite no se pierde: pasa a «Otros campos».
		conocidas = {campo.clave for campo in self.campos if campo.clave not in elemento or campo.admite(elemento[campo.clave])}
		self._orden_claves = list(elemento)
		visibles = {clave: valor for clave, valor in elemento.items() if clave in conocidas}
		for campo in self.campos:
			campo.cargar(visibles)
		if self.otros is not None:
			resto = {clave: valor for clave, valor in elemento.items() if clave not in conocidas}
			self.otros.SetValue(json.dumps(resto, ensure_ascii=False, indent="\t") if resto else "")
		self._sin_formulario = {clave: valor for clave, valor in elemento.items() if clave not in conocidas} if self.otros is None else {}

	def leer(self) -> dict[str, Any]:
		"""Elemento con lo que hay en el formulario. Lanza ``ErrorEditor`` y deja el foco en el campo que falla."""
		elemento: dict[str, Any] = {}
		for campo in self.campos:
			try:
				hay, valor = campo.leer()
			except modelo.ErrorEditor:
				self.ultimo_fallo = campo
				raise
			if hay:
				elemento[campo.clave] = valor
		if self.otros is not None:
			try:
				elemento.update(modelo.json_de_texto(self.otros.GetValue(), tr("Otros campos"), dict))
			except modelo.ErrorEditor:
				self.ultimo_fallo = None
				raise
		else:
			elemento.update(self._sin_formulario)
		# Las claves salen en el orden en que estaban escritas (las nuevas, al final): guardar no reordena el archivo.
		lugar = {clave: indice for indice, clave in enumerate(self._orden_claves)}
		return dict(sorted(elemento.items(), key=lambda par: lugar.get(par[0], len(lugar))))

	_sin_formulario: dict[str, Any] = {}
	_orden_claves: list[str] = []
	ultimo_fallo: Campo | None = None

	def enfocar_fallo(self) -> None:
		"""Lleva el foco al campo que no se pudo leer."""
		if self.ultimo_fallo is not None:
			self.ultimo_fallo.control.SetFocus()
		elif self.otros is not None:
			self.otros.SetFocus()


class DialogoEntradaMapa(wx.Dialog):
	"""Añadir una entrada «clave = número» eligiendo la clave de una lista."""

	def __init__(self, padre: wx.Window, campo: str, opciones: list[tuple[str, str]], libre: bool = False) -> None:
		super().__init__(padre, title=tr("Añadir a {campo}", campo=campo))
		self.ids = [i for i, _t in opciones]
		self.resultado: tuple[str, float] = ("", 0.0)
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.lista = nombres.crear_campo(self, tr("&Elemento"), wx.Choice, choices=[t for _i, t in opciones], sizer=caja,
			ayuda=tr("Lo que se añade. Escribe las primeras letras para saltar."))
		if opciones:
			self.lista.SetSelection(0)
		self.libre: wx.TextCtrl | None = None
		if libre:
			_e2, self.libre = nombres.crear_campo(self, tr("&O escribe otra clave"), wx.TextCtrl, sizer=caja, ayuda=tr("Si la clave no está en la lista, escríbela aquí."))
		_e3, self.numero = nombres.crear_campo(self, tr("&Número"), wx.TextCtrl, value="1", sizer=caja, ayuda=tr("Cantidad o valor. Admite decimales y números negativos."))
		caja.Add(dialogos.crear_botonera(self, wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(caja)
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		dialogos.preparar_dialogo(self, foco_inicial=self.lista)

	def _aceptar(self, evento: wx.CommandEvent) -> None:
		clave = self.libre.GetValue().strip() if self.libre is not None and self.libre.GetValue().strip() else ""
		if not clave:
			indice = self.lista.GetSelection()
			clave = self.ids[indice] if 0 <= indice < len(self.ids) else ""
		if not clave:
			dialogos.mostrar_error(self, tr("Elige o escribe una clave."), self.GetTitle())
			return
		try:
			valor = float(modelo.numero_de_texto(self.numero.GetValue(), False, tr("Número")))
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), self.GetTitle())
			self.numero.SetFocus()
			return
		self.resultado = (clave, valor)
		self.EndModal(wx.ID_OK)


class DialogoSubelemento(wx.Dialog):
	"""Formulario de un objeto que vive dentro de un elemento (una condición, una fase, la situación inicial...)."""

	def __init__(self, padre: wx.Window, titulo: str, elemento: dict[str, Any], esquema: str, contexto: Contexto) -> None:
		super().__init__(padre, title=titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.resultado: dict[str, Any] = {}
		self.formulario = FormularioEsquema(esquema, contexto, sub=True)
		aceleradores = Aceleradores("ac")
		panel = wx.ScrolledWindow(self, style=wx.VSCROLL | wx.TAB_TRAVERSAL)
		panel.SetScrollRate(0, 20)
		caja_panel = wx.BoxSizer(wx.VERTICAL)
		self.formulario.crear_campos(panel, caja_panel, list(modelo.esquema_de(esquema)), aceleradores)
		self.formulario.crear_otros(panel, caja_panel, aceleradores)
		panel.SetSizer(caja_panel)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(panel, 1, wx.EXPAND | wx.ALL, 4)
		caja.Add(dialogos.crear_botonera(self, wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizer(caja)
		self.SetSize(self.FromDIP(wx.Size(520, 560)))
		self.formulario.cargar(elemento)
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		primero = self.formulario.campos[0].control if self.formulario.campos else None
		dialogos.preparar_dialogo(self, foco_inicial=primero)
		self.CentreOnParent()

	def _aceptar(self, evento: wx.CommandEvent) -> None:
		try:
			self.resultado = self.formulario.leer()
		except modelo.ErrorEditor as error:
			dialogos.mostrar_error(self, str(error), self.GetTitle())
			self.formulario.enfocar_fallo()
			return
		self.EndModal(wx.ID_OK)


class DialogoJSON(wx.Dialog):
	"""Editor de un valor en JSON, con un mensaje claro si lo escrito no es válido."""

	def __init__(self, padre: wx.Window, titulo: str, valor: Any) -> None:
		super().__init__(padre, title=titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.resultado: Any = valor
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.texto = nombres.crear_campo(self, tr("&Datos en JSON"), wx.TextCtrl, value=json.dumps(valor, ensure_ascii=False, indent="\t"), style=wx.TE_MULTILINE, sizer=caja,
			ayuda=tr("Escribe el valor en formato JSON. Si hay un error, al aceptar se dice en qué línea y columna está."))
		self.texto.SetMinSize(self.FromDIP(wx.Size(480, 300)))
		caja.Add(dialogos.crear_botonera(self, wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(caja)
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		dialogos.preparar_dialogo(self, foco_inicial=self.texto)

	def _aceptar(self, evento: wx.CommandEvent) -> None:
		try:
			self.resultado = json.loads(self.texto.GetValue() or "null")
		except ValueError as error:
			dialogos.mostrar_error(self, tr("No es un JSON válido: línea {linea}, columna {columna}. {motivo}.", linea=getattr(error, "lineno", 0),
				columna=getattr(error, "colno", 0), motivo=getattr(error, "msg", str(error))), self.GetTitle())
			self.texto.SetFocus()
			return
		self.EndModal(wx.ID_OK)


class DialogoLista(wx.Dialog):
	"""Editor de una lista de objetos: añadir, editar, quitar y ordenar."""

	def __init__(self, padre: wx.Window, titulo: str, elementos: list[Any], esquema: str, contexto: Contexto) -> None:
		super().__init__(padre, title=titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.elementos = elementos
		self.resultado: list[Any] = elementos
		self.esquema = esquema
		self.contexto = contexto
		caja = wx.BoxSizer(wx.VERTICAL)
		_e, self.lista = nombres.crear_campo(self, tr("&Lista de elementos"), wx.ListBox, sizer=caja,
			ayuda=tr("Los elementos, en orden. Intro edita el elegido, Suprimir lo quita."))
		self.lista.SetMinSize(self.FromDIP(wx.Size(480, 220)))
		botones = wx.WrapSizer(wx.HORIZONTAL)
		definidos = [(tr("&Nuevo"), self._nuevo, tr("Añade un elemento al final.")), (tr("&Editar"), self._editar, tr("Abre el elemento elegido.")),
			(tr("&Quitar"), self._quitar, tr("Quita el elemento elegido.")), (tr("&Subir"), lambda: self._mover(-1), tr("Lo adelanta un puesto.")),
			(tr("&Bajar"), lambda: self._mover(1), tr("Lo retrasa un puesto.")), (tr("Editar en &JSON"), self._editar_json, tr("Edita el elemento elegido como texto JSON."))]
		if esquema == "condicion":
			definidos.insert(1, (tr("Nueva &ruta alternativa"), self._nueva_ruta, tr("Añade un camino alternativo con sus propias condiciones. Basta con cumplir una ruta.")))
		for etiqueta, funcion, ayuda in definidos:
			boton = wx.Button(self, label=etiqueta)
			boton.SetHelpText(ayuda)
			boton.Bind(wx.EVT_BUTTON, lambda evento, f=funcion: f())
			botones.Add(boton, 0, wx.ALL, 3)
		caja.Add(botones, 0, wx.EXPAND | wx.ALL, 4)
		caja.Add(dialogos.crear_botonera(self, wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(caja)
		self.lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda evento: self._editar())
		self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla)
		self._refrescar(0)
		dialogos.preparar_dialogo(self, foco_inicial=self.lista)
		self.CentreOnParent()

	def _refrescar(self, elegido: int) -> None:
		self.lista.Set([modelo.resumen_subelemento(elemento) for elemento in self.elementos])
		if self.elementos:
			self.lista.SetSelection(max(0, min(elegido, len(self.elementos) - 1)))

	def _tecla(self, evento: wx.KeyEvent) -> None:
		if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
			self._editar()
		elif evento.GetKeyCode() == wx.WXK_DELETE:
			self._quitar()
		else:
			evento.Skip()

	def _esquema_de(self, elemento: Any) -> str:
		"""Subesquema con el que se edita un elemento, o vacío si hay que hacerlo en JSON."""
		if not isinstance(elemento, dict):
			return ""
		if "todas" in elemento:
			return "ruta"
		return self.esquema

	def _abrir(self, elemento: Any, titulo: str) -> Any:
		"""Abre el editor adecuado. Devuelve el elemento editado o ``None`` si se cancela."""
		esquema = self._esquema_de(elemento)
		dialogo: wx.Dialog = DialogoSubelemento(self, titulo, elemento, esquema, self.contexto) if esquema else DialogoJSON(self, titulo, elemento)
		try:
			return dialogo.resultado if dialogo.ShowModal() == wx.ID_OK else None
		finally:
			dialogo.Destroy()
			self.lista.SetFocus()

	def _nuevo(self) -> None:
		vacio: dict[str, Any] = {}
		for clave, tipo, obligatorio, extra in modelo.esquema_de(self.esquema):
			if obligatorio:
				vacio[clave] = modelo.valor_vacio(tipo, extra)
		nuevo = self._abrir(vacio, tr("Elemento nuevo"))
		if nuevo is not None:
			self.elementos.append(nuevo)
			self._refrescar(len(self.elementos) - 1)

	def _nueva_ruta(self) -> None:
		nueva = self._abrir({"ruta": "", "todas": []}, tr("Ruta nueva"))
		if nueva is not None:
			self.elementos.append(nueva)
			self._refrescar(len(self.elementos) - 1)

	def _editar(self) -> None:
		indice = self.lista.GetSelection()
		if 0 <= indice < len(self.elementos):
			editado = self._abrir(self.elementos[indice], tr("Editar elemento"))
			if editado is not None:
				self.elementos[indice] = editado
				self._refrescar(indice)

	def _editar_json(self) -> None:
		indice = self.lista.GetSelection()
		if 0 <= indice < len(self.elementos):
			dialogo = DialogoJSON(self, tr("Editar en JSON"), self.elementos[indice])
			try:
				if dialogo.ShowModal() == wx.ID_OK:
					self.elementos[indice] = dialogo.resultado
					self._refrescar(indice)
			finally:
				dialogo.Destroy()
				self.lista.SetFocus()

	def _quitar(self) -> None:
		indice = self.lista.GetSelection()
		if 0 <= indice < len(self.elementos):
			del self.elementos[indice]
			self._refrescar(indice)

	def _mover(self, paso: int) -> None:
		indice = self.lista.GetSelection()
		destino = indice + paso
		if 0 <= indice < len(self.elementos) and 0 <= destino < len(self.elementos):
			self.elementos[indice], self.elementos[destino] = self.elementos[destino], self.elementos[indice]
			self._refrescar(destino)
