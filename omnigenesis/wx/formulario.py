"""Formularios accesibles generados desde los ``Campo`` de la capa común.

Casi todas las órdenes del juego se dan rellenando unos pocos campos (qué construir, dónde,
cuánto). Cada acción declara sus campos una sola vez (``presentacion.modelo.Campo``) y este
módulo construye el diálogo nativo siguiendo las reglas de accesibilidad: etiqueta creada
antes que su control, letra de acceso única en la ventana, ayuda con Ctrl+H, Escape para
cancelar y foco inicial en el primer campo.

La construcción y la validación están separadas de la ejecución modal: ``poner`` y ``aceptar``
permiten manejar el diálogo desde una prueba sin mostrarlo.
"""

from __future__ import annotations

import dataclasses
import unicodedata
from typing import Any, Callable, Sequence

import wx

from ..nucleo.i18n import tr
from ..presentacion.modelo import Campo
from .accesibilidad import dialogos, nombres


def sin_tildes(letra: str) -> str:
	"""Letra base en minúscula, sin tilde."""
	return unicodedata.normalize("NFD", letra)[0].lower()


class Aceleradores:
	"""Reparte letras de acceso sin repetir ninguna dentro de una ventana."""

	def __init__(self, reservadas: str = "") -> None:
		self.usadas: set[str] = {sin_tildes(letra) for letra in reservadas}

	def poner(self, etiqueta: str) -> str:
		"""Devuelve la etiqueta con ``&`` delante de la primera letra libre."""
		if "&" in etiqueta:
			# Quien ya eligió letra la conserva, si sigue libre.
			posicion = etiqueta.index("&")
			letra = sin_tildes(etiqueta[posicion + 1]) if posicion + 1 < len(etiqueta) else ""
			if letra and letra not in self.usadas:
				self.usadas.add(letra)
				return etiqueta
			etiqueta = etiqueta.replace("&", "")
		# Se prefieren las iniciales de palabra, que son las que la gente espera.
		candidatas = [i for i, letra in enumerate(etiqueta) if letra.isalnum() and (i == 0 or not etiqueta[i - 1].isalnum())]
		candidatas += [i for i, letra in enumerate(etiqueta) if letra.isalnum()]
		for indice in candidatas:
			letra = sin_tildes(etiqueta[indice])
			if letra.isascii() and letra.isalnum() and letra == etiqueta[indice].lower() and letra not in self.usadas:
				self.usadas.add(letra)
				return etiqueta[:indice] + "&" + etiqueta[indice:]
		# Sin letras libres en el texto: se añade al final una cifra libre o, si tampoco quedan, una letra libre; las dos valen con Alt.
		for cifra in "1234567890abcdefghijklmnopqrstuvwxyz":
			if cifra not in self.usadas:
				self.usadas.add(cifra)
				return f"{etiqueta} (&{cifra})"
		return etiqueta


class DialogoFormulario(wx.Dialog):
	"""Diálogo construido a partir de una lista de ``Campo``.

	``al_aceptar(valores)`` devuelve un texto de error (el diálogo sigue abierto) o cualquier
	otra cosa, que queda en ``siguiente`` para que la ventana la presente al cerrarse.
	"""

	def __init__(self, padre: wx.Window | None, titulo: str, campos: Sequence[Campo], al_aceptar: Callable[[dict[str, Any]], Any] | None = None,
			previa: Callable[[dict[str, Any]], str] | None = None, introduccion: str = "", etiqueta_aceptar: str = "",
			al_cambiar: Callable[[str, Any], None] | None = None, con_cancelar: bool = True, silencioso: bool = False) -> None:
		super().__init__(padre, title=titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER, name=titulo)
		self.campos = list(campos)
		self.controles: dict[str, wx.Window] = {}
		self.valores_opcion: dict[str, list[Any]] = {}
		self._al_aceptar = al_aceptar
		self._previa = previa
		self._al_cambiar = al_cambiar
		self._silencioso = silencioso
		self.resultado: dict[str, Any] | None = None
		self.siguiente: Any = None
		self.ultimo_error = ""
		self.aceleradores = Aceleradores("")
		# Los botones eligen letra primero: son los que la gente pulsa de memoria.
		texto_aceptar = self.aceleradores.poner(etiqueta_aceptar or tr("Aceptar"))
		texto_cancelar = self.aceleradores.poner(tr("Cancelar")) if con_cancelar else ""
		caja = wx.BoxSizer(wx.VERTICAL)
		desplazable = wx.ScrolledWindow(self, style=wx.VSCROLL | wx.TAB_TRAVERSAL)
		desplazable.SetScrollRate(0, 16)
		self.zona = desplazable
		interior = wx.BoxSizer(wx.VERTICAL)
		if introduccion:
			_e, texto = nombres.crear_campo(desplazable, self.aceleradores.poner(tr("Instrucciones")), wx.TextCtrl, value=introduccion,
				style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=interior, ayuda=tr("Explica cómo se rellena este formulario."))
			interior.SetItemMinSize(texto, self.FromDIP(wx.Size(480, 54)))
		for campo in self.campos:
			self._crear(campo, interior)
		self.detalle: wx.TextCtrl | None = None
		if any(c.detalle is not None for c in self.campos):
			_e, self.detalle = nombres.crear_campo(desplazable, self.aceleradores.poner(tr("Explicación de la opción elegida")), wx.TextCtrl,
				style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=interior, ayuda=tr("Explica la opción elegida en el último campo de lista que has cambiado."))
			interior.SetItemMinSize(self.detalle, self.FromDIP(wx.Size(480, 80)))
		self.cuadro_previa: wx.TextCtrl | None = None
		if previa is not None:
			_e, self.cuadro_previa = nombres.crear_campo(desplazable, self.aceleradores.poner(tr("Resultado previsto")), wx.TextCtrl,
				style=wx.TE_MULTILINE | wx.TE_READONLY, sizer=interior, ayuda=tr("Lo que pasará si aceptas, calculado con los valores actuales."))
			interior.SetItemMinSize(self.cuadro_previa, self.FromDIP(wx.Size(480, 80)))
		desplazable.SetSizer(interior)
		caja.Add(desplazable, 1, wx.EXPAND | wx.ALL, 4)
		botones = wx.StdDialogButtonSizer()
		self.boton_aceptar = wx.Button(self, wx.ID_OK, texto_aceptar)
		self.boton_aceptar.SetDefault()
		botones.AddButton(self.boton_aceptar)
		if con_cancelar:
			botones.AddButton(wx.Button(self, wx.ID_CANCEL, texto_cancelar))
		botones.Realize()
		caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizer(caja)
		alto = min(640, 150 + 58 * len(self.campos) + (100 if self.detalle else 0) + (100 if previa else 0) + (70 if introduccion else 0))
		self.SetSize(self.FromDIP(wx.Size(560, alto)))
		self.Bind(wx.EVT_BUTTON, self._al_pulsar_aceptar, id=wx.ID_OK)
		primero = next((self.controles[c.clave] for c in self.campos if c.clave in self.controles), self.boton_aceptar)
		dialogos.preparar_dialogo(self, id_escape=wx.ID_CANCEL if con_cancelar else wx.ID_OK, foco_inicial=primero)
		self._rellenar(None)
		self.CentreOnParent()

	# --- Construcción -----------------------------------------------------------

	def _crear(self, campo: Campo, caja: wx.Sizer) -> None:
		"""Crea la etiqueta y el control de un campo."""
		padre = self.zona
		etiqueta = self.aceleradores.poner(campo.etiqueta)
		if campo.tipo == "si_no":
			control = wx.CheckBox(padre, label=etiqueta)
			control.SetValue(bool(campo.defecto))
			control.SetHelpText(campo.ayuda)
			control.Bind(wx.EVT_CHECKBOX, lambda e, c=campo: self._cambiado(c))
			caja.Add(control, 0, wx.ALL, 6)
		elif campo.tipo == "opcion":
			_e, control = nombres.crear_campo(padre, etiqueta, wx.Choice, sizer=caja, ayuda=campo.ayuda)
			control.Bind(wx.EVT_CHOICE, lambda e, c=campo: self._cambiado(c))
		elif campo.tipo == "multiple":
			_e, control = nombres.crear_campo(padre, etiqueta, wx.CheckListBox, sizer=caja, ayuda=campo.ayuda)
			caja.SetItemMinSize(control, self.FromDIP(wx.Size(480, 110)))
			control.Bind(wx.EVT_CHECKLISTBOX, lambda e, c=campo: self._cambiado(c))
			control.Bind(wx.EVT_LISTBOX, lambda e, c=campo: self._explicar(c, self._valor_enfocado(c)))
		elif campo.tipo == "entero":
			minimo = int(campo.minimo if campo.minimo is not None else -1_000_000_000)
			maximo = int(campo.maximo if campo.maximo is not None else 1_000_000_000)
			inicial = int(campo.defecto if campo.defecto is not None else max(minimo, 0))
			_e, control = nombres.crear_campo(padre, etiqueta, wx.SpinCtrl, min=minimo, max=maximo, initial=max(minimo, min(maximo, inicial)), sizer=caja, ayuda=campo.ayuda)
			control.Bind(wx.EVT_SPINCTRL, lambda e, c=campo: self._cambiado(c))
			control.Bind(wx.EVT_TEXT, lambda e, c=campo: self._cambiado(c))
		else:
			# «decimal» usa un campo de texto validado: SpinCtrlDouble no es accesible en Windows.
			inicial_texto = "" if campo.defecto is None else str(campo.defecto)
			if campo.tipo == "decimal" and campo.defecto is not None:
				inicial_texto = f"{float(campo.defecto):g}".replace(".", ",")
			_e, control = nombres.crear_campo(padre, etiqueta, wx.TextCtrl, value=inicial_texto, sizer=caja, ayuda=campo.ayuda)
			control.Bind(wx.EVT_TEXT, lambda e, c=campo: self._cambiado(c))
		self.controles[campo.clave] = control

	def _opciones_de(self, campo: Campo, valores: dict[str, Any]) -> list[tuple[Any, str]]:
		"""Opciones de un campo, calculadas si dependen de otros."""
		return list(campo.opciones(valores) if callable(campo.opciones) else campo.opciones)

	def _rellenar(self, cambiado: Campo | None) -> None:
		"""Rellena las listas: todas al abrir; al cambiar un campo, solo las que dependen de otros."""
		for campo in self.campos:
			if campo.tipo not in ("opcion", "multiple") or campo is cambiado:
				continue
			if cambiado is not None and not callable(campo.opciones):
				continue
			valores = self.valores(parcial=True)
			opciones = self._opciones_de(campo, valores)
			control = self.controles[campo.clave]
			anterior = valores.get(campo.clave) if cambiado is not None else campo.defecto
			nuevos = [valor for valor, _texto in opciones]
			textos = [texto for _valor, texto in opciones]
			if nuevos == self.valores_opcion.get(campo.clave) and list(control.GetStrings()) == textos:
				continue
			self.valores_opcion[campo.clave] = nuevos
			control.Set(textos)
			if campo.tipo == "multiple":
				marcados = anterior or []
				control.SetCheckedItems([i for i, valor in enumerate(nuevos) if valor in marcados])
			elif opciones:
				control.SetSelection(nuevos.index(anterior) if anterior in nuevos else 0)
		self._actualizar_previa()

	def _actualizar_previa(self) -> None:
		"""Recalcula el resultado previsto."""
		if self.cuadro_previa is not None and self._previa is not None:
			try:
				texto = self._previa(self.valores(parcial=True))
			except Exception:
				texto = tr("No se puede calcular todavía.")
			if self.cuadro_previa.GetValue() != texto:
				self.cuadro_previa.SetValue(texto)

	def _valor_enfocado(self, campo: Campo) -> Any:
		"""Valor de la opción bajo el cursor en una lista de casillas."""
		control = self.controles[campo.clave]
		indice = control.GetSelection()
		lista = self.valores_opcion.get(campo.clave, [])
		return lista[indice] if 0 <= indice < len(lista) else None

	def _explicar(self, campo: Campo, valor: Any) -> None:
		"""Pone en el cuadro de explicación lo que significa una opción."""
		if self.detalle is None or campo.detalle is None or valor is None:
			return
		try:
			texto = campo.detalle(valor, self.valores(parcial=True))
		except Exception:
			texto = ""
		self.detalle.SetValue(f"{campo.etiqueta}: {texto}" if texto else "")

	def _cambiado(self, campo: Campo) -> None:
		"""Un campo ha cambiado: se revisan los que dependen de él, la explicación y la previsión."""
		self._rellenar(campo)
		valor = self.valores(parcial=True).get(campo.clave)
		if campo.tipo == "opcion":
			self._explicar(campo, valor)
		if self._al_cambiar is not None and valor is not None:
			self._al_cambiar(campo.clave, valor)

	# --- Lectura y escritura ----------------------------------------------------

	def valores(self, parcial: bool = False) -> dict[str, Any]:
		"""Valores actuales. Con ``parcial`` no falla si un número está a medio escribir."""
		resultado: dict[str, Any] = {}
		for campo in self.campos:
			control = self.controles.get(campo.clave)
			if control is None:
				continue
			if campo.tipo == "si_no":
				resultado[campo.clave] = control.GetValue()
			elif campo.tipo == "opcion":
				indice = control.GetSelection()
				lista = self.valores_opcion.get(campo.clave, [])
				resultado[campo.clave] = lista[indice] if 0 <= indice < len(lista) else None
			elif campo.tipo == "multiple":
				lista = self.valores_opcion.get(campo.clave, [])
				resultado[campo.clave] = [lista[i] for i in control.GetCheckedItems() if i < len(lista)]
			elif campo.tipo == "entero":
				resultado[campo.clave] = control.GetValue()
			elif campo.tipo == "decimal":
				texto = control.GetValue().strip().replace(",", ".")
				try:
					resultado[campo.clave] = float(texto) if texto else None
				except ValueError:
					if not parcial:
						raise
					resultado[campo.clave] = None
			else:
				resultado[campo.clave] = control.GetValue().strip()
		return resultado

	def poner(self, clave: str, valor: Any) -> None:
		"""Pone un valor en un campo como si lo hubiera elegido el jugador (lo usan las pruebas)."""
		campo = next(c for c in self.campos if c.clave == clave)
		control = self.controles[clave]
		if campo.tipo == "si_no":
			control.SetValue(bool(valor))
		elif campo.tipo == "opcion":
			control.SetSelection(self.valores_opcion[clave].index(valor))
		elif campo.tipo == "multiple":
			control.SetCheckedItems([i for i, v in enumerate(self.valores_opcion[clave]) if v in valor])
		elif campo.tipo == "entero":
			control.SetValue(int(valor))
		else:
			control.ChangeValue(str(valor))
		self._cambiado(campo)

	def _problema(self, valores: dict[str, Any]) -> tuple[str, str]:
		"""Primer problema de los campos: (texto, clave del campo) o cadenas vacías."""
		for campo in self.campos:
			valor = valores.get(campo.clave)
			nombre = nombres.nombre_limpio(campo.etiqueta)
			escrito = self.controles[campo.clave].GetValue().strip() if campo.tipo == "decimal" else ""
			if campo.tipo == "decimal" and valor is None and (campo.obligatorio or escrito):
				return tr("Escribe un número en «{campo}».", campo=nombre), campo.clave
			# En una lista, la cadena vacía es un valor legítimo («al azar»): solo falta si no hay opción.
			vacio = valor is None or (valor == "" and campo.tipo != "opcion") or (campo.tipo == "multiple" and not valor)
			if campo.obligatorio and vacio and campo.tipo != "si_no":
				return tr("Falta rellenar «{campo}».", campo=nombre), campo.clave
			if campo.tipo == "decimal" and valor is not None:
				if campo.minimo is not None and valor < campo.minimo:
					return tr("«{campo}» no puede ser menor que {limite}.", campo=nombre, limite=campo.minimo), campo.clave
				if campo.maximo is not None and valor > campo.maximo:
					return tr("«{campo}» no puede ser mayor que {limite}.", campo=nombre, limite=campo.maximo), campo.clave
		return "", ""

	def aceptar(self) -> bool:
		"""Valida y entrega los valores. Devuelve si el diálogo debe cerrarse; si no, deja el motivo en ``ultimo_error``."""
		try:
			valores = self.valores()
		except ValueError:
			valores = self.valores(parcial=True)
		problema, clave = self._problema(valores)
		if not problema and self._al_aceptar is not None:
			respuesta = self._al_aceptar(valores)
			if isinstance(respuesta, str):
				problema = respuesta
			else:
				self.siguiente = respuesta
		if problema:
			self.ultimo_error = problema
			if not self._silencioso:
				dialogos.mostrar_error(self, problema, self.GetTitle())
			if clave:
				self.controles[clave].SetFocus()
			return False
		self.resultado = valores
		return True

	def _al_pulsar_aceptar(self, _evento: wx.CommandEvent) -> None:
		"""Aceptar: cierra solo si todo está bien."""
		if self.aceptar():
			if self.IsModal():
				self.EndModal(wx.ID_OK)
			else:
				self.Close()


# En las pruebas, función que maneja el diálogo por código en vez de mostrarlo (recibe el diálogo
# y devuelve si se acepta). ``None`` = se muestra de verdad.
CONDUCTOR: Callable[["DialogoFormulario"], bool] | None = None


def pedir(padre: wx.Window | None, titulo: str, campos: Sequence[Campo], introduccion: str = "", etiqueta_aceptar: str = "") -> dict[str, Any] | None:
	"""Muestra un formulario y devuelve sus valores, o ``None`` si se cancela.

	Es el atajo que usa el editor para sus diálogos pequeños. Los tipos «lista» y «largo» de
	otras pantallas se presentan aquí como una lista desplegable y un cuadro de texto.
	"""
	adaptados = [dataclasses.replace(campo, tipo={"lista": "opcion", "largo": "texto"}.get(campo.tipo, campo.tipo)) for campo in campos]
	dialogo = DialogoFormulario(padre, titulo, adaptados, None, None, introduccion, etiqueta_aceptar, silencioso=CONDUCTOR is not None)
	try:
		if CONDUCTOR is not None:
			return dialogo.resultado if CONDUCTOR(dialogo) and dialogo.aceptar() else None
		return dialogo.resultado if dialogo.ShowModal() == wx.ID_OK else None
	finally:
		dialogo.Destroy()
