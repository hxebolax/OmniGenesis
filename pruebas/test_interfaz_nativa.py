"""Pruebas de la interfaz nativa (wxPython) sin mostrar ventanas ni bucle de eventos.

La ventana se construye de verdad, con controles reales, y se maneja llamando a los métodos de
sus paneles. Los diálogos no se muestran: los conduce ``ventana.conductor`` (o el conductor de
serie, que acepta formularios, ejecuta tareas, salta narraciones y contesta que sí).

Lo que estas pruebas NO demuestran: lo que dice un lector de pantalla real.
"""

from __future__ import annotations

import pytest

wx = pytest.importorskip("wx")

from omnigenesis.presentacion import aplicacion  # noqa: E402
from omnigenesis.presentacion import modelo as M  # noqa: E402
from omnigenesis.presentacion.sesion import Sesion  # noqa: E402
from omnigenesis.wx import ventana as V  # noqa: E402
from omnigenesis.wx.accesibilidad import voz as voz_plantillas  # noqa: E402
from omnigenesis.wx.accesibilidad.revision_teclado import afirmar_teclado_correcto  # noqa: E402
from omnigenesis.wx.dialogos_juego import DialogoHistorial, DialogoNarracion, DialogoPregunta, DialogoTarea  # noqa: E402
from omnigenesis.wx.formulario import Aceleradores, DialogoFormulario  # noqa: E402
from omnigenesis.wx.vista import PanelDocumento, PanelEleccion, PanelVista  # noqa: E402

# La aplicación wx se guarda en el módulo y nunca se destruye: crear otra después de destruir la
# primera corrompe la memoria cuando estas pruebas se juntan con las demás.
_APLICACION_WX = None


@pytest.fixture(scope="module")
def app_wx():
	"""La aplicación wx de la sesión de pruebas: se reutiliza la que exista."""
	global _APLICACION_WX
	_APLICACION_WX = wx.GetApp() or wx.App(False)
	wx.HelpProvider.Set(wx.SimpleHelpProvider())
	voz_plantillas.silenciar(True)
	return _APLICACION_WX


@pytest.fixture
def ventana(app_wx, tmp_path):
	"""Ventana nativa de pruebas, ya pasada la pantalla de la primera vez."""
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	sesion.cfg.poner("general.version_vista", "probada")
	marco = V.VentanaJuego(sesion, pruebas=True)
	yield marco
	marco.Destroy()
	sesion.cerrar()


def dicho(ventana) -> str:
	"""Todo lo anunciado por la ventana."""
	return " | ".join(ventana.historial)


def elegir(ventana, texto: str) -> None:
	"""Elige en el menú visible la opción que contiene el texto."""
	panel = ventana.cima()
	assert isinstance(panel, PanelEleccion), type(panel).__name__
	assert panel.seleccionar(texto), f"No hay «{texto}» en {list(panel.lista.GetStrings())}"
	panel.elegir()


def crear_partida(ventana, inicio: str = "cosmogenesis") -> None:
	"""Rellena el diálogo de partida nueva por código y entra en la partida."""
	def conducir(dialogo):
		if isinstance(dialogo, DialogoFormulario) and "inicio" in dialogo.controles:
			dialogo.poner("inicio", inicio)
			dialogo.poner("semilla", "12345")
			return wx.ID_OK if dialogo.aceptar() else wx.ID_CANCEL
		return None

	ventana.conductor = conducir
	elegir(ventana, "Partida nueva")
	ventana.conductor = None
	assert ventana.sesion.partida is not None


def test_arranca_en_el_menu_principal(ventana):
	panel = ventana.cima()
	assert isinstance(panel, PanelEleccion)
	assert "Menú principal" in panel.titulo()
	assert "Menú principal" in panel.etiqueta.GetLabel()
	assert panel.lista.GetSelection() == 0
	assert not panel.escapable
	ventana.al_escape()
	assert len(ventana.pila) == 1
	for opcion in panel.opciones:
		assert opcion.ayuda, f"«{opcion.texto}» no tiene ayuda"


def test_acerca_de_lleva_el_autor_y_el_cafe(ventana):
	elegir(ventana, "Acerca de")
	textos = list(ventana.cima().lista.GetStrings())
	assert any("Héctor J. Benítez Corredera" in t for t in textos)
	assert any("café" in t for t in textos)
	ventana.cima().seleccionar("café")
	assert "donaciones" in ventana.cima().ayuda.GetValue()
	ventana.al_escape()
	assert len(ventana.pila) == 1


def test_las_opciones_se_aplican_al_momento(ventana):
	antes = ventana.sesion.cfg.get("sonido.vol_musica")

	def conducir(dialogo):
		if isinstance(dialogo, DialogoFormulario) and "sonido.vol_musica" in dialogo.controles:
			dialogo.poner("sonido.vol_musica", "0,2")
			return wx.ID_OK if dialogo.aceptar() else wx.ID_CANCEL
		return None

	ventana.conductor = conducir
	elegir(ventana, "Opciones")
	elegir(ventana, "Sonido")
	assert ventana.sesion.cfg.get("sonido.vol_musica") == pytest.approx(0.2)
	assert antes != pytest.approx(0.2)


def test_partida_nueva_centro_de_mando_y_turnos(ventana):
	crear_partida(ventana)
	centro = ventana.cima()
	assert isinstance(centro, PanelEleccion)
	assert "Turno 0" in centro.titulo()
	assert len(ventana.pila) == 2
	elegir(ventana, "Pasar al turno siguiente")
	assert ventana.sesion.partida.turno == 1
	assert "Turno 1" in dicho(ventana)
	assert "Turno 1" in ventana.cima().etiqueta.GetLabel()
	assert "f5" in ventana.cima().atajos()
	ventana.mostrar(ventana.cima().atajos()["f5"]())
	assert ventana.sesion.partida.turno == 2


def test_todas_las_secciones_se_abren_y_se_cierran(ventana):
	crear_partida(ventana, "antigua")
	assert ventana.sesion.partida.fase == "social"
	secciones = aplicacion.secciones(ventana.sesion)
	assert len(secciones) > 5
	for seccion in secciones:
		ventana.mostrar(seccion.abrir())
		panel = ventana.cima()
		assert isinstance(panel, (PanelVista, PanelEleccion, PanelDocumento)), seccion.clave
		assert panel.titulo(), seccion.clave
		afirmar_teclado_correcto(ventana, teclas_propias=ventana.teclas_a_mano())
		ventana._al_centro()
		assert len(ventana.pila) == 2


def test_vista_con_filas_detalle_y_orden_real(ventana):
	crear_partida(ventana, "antigua")
	s = ventana.sesion
	impuestos_antes = s.jugador.impuestos
	ordenes = []
	vista = M.Vista("prueba", "Asentamientos de prueba", ["Nombre", "Población"],
		lambda: [(a.id, [a.nombre, str(round(a.cohortes.total()))]) for a in s.partida.asentamientos_de(s.jugador.id)],
		lambda i: f"Detalle de {s.partida.asentamientos[i].nombre}",
		[M.Accion("impuestos", "Fijar impuestos", "Cambia los impuestos.", necesita_fila=False,
			campos=lambda _i: [M.Campo("valor", "Tipo impositivo", "decimal", defecto=0.2, minimo=0, maximo=0.6)],
			orden=lambda _i, valores: ordenes.append(valores) or {"tipo": "fijar_impuestos", "valor": valores["valor"]})])
	ventana.mostrar(vista)
	panel = ventana.cima()
	assert isinstance(panel, PanelVista)
	assert panel.lista.numero_filas() >= 1
	assert panel.identificador() is not None
	assert panel.texto.GetValue().startswith("Detalle de")
	panel.filtro.SetValue("zzzz no existe")
	assert panel.lista.numero_filas() == 0
	panel.filtro.SetValue("")
	assert panel.lista.numero_filas() >= 1
	panel.lanzar(vista.acciones[0])
	assert ordenes == [{"valor": pytest.approx(0.2)}]
	assert s.jugador.impuestos == pytest.approx(0.2)
	assert s.jugador.impuestos != impuestos_antes or impuestos_antes == pytest.approx(0.2)
	afirmar_teclado_correcto(ventana, teclas_propias=ventana.teclas_a_mano())


def test_accion_no_disponible_dice_el_motivo_y_no_ordena(ventana):
	crear_partida(ventana, "antigua")
	vista = M.Vista("p", "Cosas", ["Nombre"], lambda: [("a", ["Alfa"])], None,
		[M.Accion("x", "Hacer", disponible=lambda _i: "Hoy no se puede.", orden=lambda _i, _v: {"tipo": "no_existe"})])
	ventana.mostrar(vista)
	ventana.cima().lanzar(vista.acciones[0])
	assert "Hoy no se puede." in ventana.historial[-1]


def test_guardar_volver_al_menu_y_continuar(ventana):
	crear_partida(ventana)
	elegir(ventana, "Pasar al turno siguiente")
	elegir(ventana, "Guardar la partida")
	assert "guardada" in ventana.historial[-1].lower()
	ventana.mostrar(ventana._al_menu_principal())
	assert ventana.sesion.partida is None
	assert len(ventana.pila) == 1
	assert "Continuar" in ventana.cima().lista.GetString(0)
	ventana.cima().lista.SetSelection(0)
	ventana.cima().elegir()
	assert ventana.sesion.partida is not None and ventana.sesion.partida.turno == 1
	assert len(ventana.pila) == 2


def test_menus_se_activan_solo_con_partida(ventana):
	assert not ventana._con_partida[0].IsEnabled()
	crear_partida(ventana, "antigua")
	assert ventana._con_partida[0].IsEnabled()
	etiquetas = [e.GetItemLabelText() for e in ventana.menu_ir.GetMenuItems()]
	assert "Centro de mando" in etiquetas[0]
	assert len(etiquetas) > 5


def test_documento_y_pregunta(ventana):
	hechos = []
	ventana.mostrar(M.Documento("Informe", "Primera línea.\nSegunda línea."))
	assert isinstance(ventana.cima(), PanelDocumento)
	assert "Segunda línea." in ventana.cima().texto.GetValue()
	afirmar_teclado_correcto(ventana, teclas_propias=ventana.teclas_a_mano())
	ventana.al_escape()
	ventana.mostrar(M.Pregunta("¿Seguro?", lambda: hechos.append("sí") or M.Mensaje("Hecho.")))
	assert hechos == ["sí"]
	assert ventana.historial[-1] == "Hecho."
	ventana.conductor = lambda d: wx.ID_NO if isinstance(d, DialogoPregunta) else None
	ventana.mostrar(M.Pregunta("¿Seguro?", lambda: hechos.append("otra")))
	assert hechos == ["sí"]


def test_tarea_entrega_resultado_y_error(ventana):
	ventana.mostrar(M.Tarea("Calcular", lambda progreso, cancelado: 41 + 1, lambda r, e: M.Mensaje(f"Resultado {r}")))
	assert ventana.historial[-1] == "Resultado 42"

	def falla(_p, _c):
		raise RuntimeError("sin red")

	ventana.mostrar(M.Tarea("Fallar", falla, lambda r, e: M.Mensaje(f"Error: {e}")))
	assert ventana.historial[-1] == "Error: sin red"


def test_un_error_en_una_accion_no_cierra_la_ventana(ventana):
	def romper():
		raise RuntimeError("fallo de prueba")

	ventana.mostrar(M.Eleccion("Roto", [M.OpcionSimple("Romper", romper, "Falla a propósito.")]))
	ventana.cima().elegir()
	assert "error" in ventana.historial[-1].lower()
	assert isinstance(ventana.cima(), PanelEleccion)


def test_formulario_valida_depende_y_devuelve(app_wx):
	recibido = {}
	cambios = []
	campos = [
		M.Campo("grupo", "Grupo", "opcion", [("a", "Letras"), ("n", "Números")], "a", detalle=lambda v, _vs: f"Explica {v}"),
		M.Campo("cosa", "Cosa", "opcion", lambda vs: [("x", "Equis"), ("y", "Ye")] if vs.get("grupo") == "a" else [("1", "Uno")]),
		M.Campo("cuantos", "Cuántos", "entero", defecto=2, minimo=0, maximo=5),
		M.Campo("precio", "Precio", "decimal", defecto=1.5, minimo=0, maximo=10),
		M.Campo("nombre", "Nombre", "texto"),
		M.Campo("varios", "Varios", "multiple", [("r", "Rojo"), ("v", "Verde")], ["r"], obligatorio=False),
		M.Campo("seguro", "Seguro", "si_no", defecto=False),
	]
	dialogo = DialogoFormulario(None, "Prueba", campos, lambda v: recibido.update(v) or M.Mensaje("vale"), lambda v: f"Saldrá {v.get('cosa')}",
		"Rellena todo.", "Empezar", lambda c, v: cambios.append((c, v)), silencioso=True)
	try:
		afirmar_teclado_correcto(dialogo)
		assert dialogo.cuadro_previa.GetValue() == "Saldrá x"
		assert not dialogo.aceptar()
		assert "Nombre" in dialogo.ultimo_error
		dialogo.poner("grupo", "n")
		assert dialogo.valores()["cosa"] == "1"
		assert "Explica n" in dialogo.detalle.GetValue()
		assert dialogo.cuadro_previa.GetValue() == "Saldrá 1"
		dialogo.poner("precio", "99")
		dialogo.poner("nombre", "Ana")
		assert not dialogo.aceptar()
		assert "mayor" in dialogo.ultimo_error
		dialogo.poner("precio", "2,5")
		dialogo.poner("seguro", True)
		dialogo.poner("varios", ["r", "v"])
		assert dialogo.aceptar()
		assert recibido == {"grupo": "n", "cosa": "1", "cuantos": 2, "precio": 2.5, "nombre": "Ana", "varios": ["r", "v"], "seguro": True}
		assert isinstance(dialogo.siguiente, M.Mensaje)
		assert ("grupo", "n") in cambios and ("seguro", True) in cambios
	finally:
		dialogo.Destroy()


def test_formulario_devuelve_error_de_al_aceptar_y_sigue_abierto(app_wx):
	dialogo = DialogoFormulario(None, "Prueba", [M.Campo("n", "Nombre", "texto", defecto="x")], lambda _v: "No vale.", silencioso=True)
	try:
		assert not dialogo.aceptar()
		assert dialogo.ultimo_error == "No vale."
		assert dialogo.siguiente is None
	finally:
		dialogo.Destroy()


def test_narracion_avanza_repite_y_salta(app_wx):
	dichas = []
	calladas = []
	dialogo = DialogoNarracion(None, [("Narrador", "Uno.", "c1"), ("Cronista", "Dos.", "")], lambda q, t, c: dichas.append((q, t, c)) or t, lambda: calladas.append(1))
	try:
		afirmar_teclado_correcto(dialogo)
		assert dialogo.texto.GetValue() == "Uno."
		dialogo.decir()
		assert dialogo.siguiente()
		assert dialogo.texto.GetValue() == "Dos."
		assert not dialogo.siguiente()
		dialogo.saltar()
		assert [d[1] for d in dichas] == ["Uno.", "Uno.", "Dos."]
		assert calladas == [1]
	finally:
		dialogo.Destroy()


def test_teclado_de_la_ventana_y_de_cada_dialogo(ventana):
	afirmar_teclado_correcto(ventana, teclas_propias=ventana.teclas_a_mano())
	crear_partida(ventana, "antigua")
	afirmar_teclado_correcto(ventana, teclas_propias=ventana.teclas_a_mano())
	for dialogo in (
		DialogoPregunta(ventana, "¿Borrar?", "Sí, borrarla"),
		DialogoHistorial(ventana, ["uno", "dos"]),
		DialogoTarea(ventana, M.Tarea("Esperar", lambda p, c: None, lambda r, e: None)),
		DialogoFormulario(ventana, "Partida nueva", aplicacion.nueva_partida(ventana.sesion).campos, None, None, "Instrucciones", "Empezar la partida", silencioso=True),
	):
		try:
			afirmar_teclado_correcto(dialogo)
		finally:
			dialogo.Destroy()


def test_formularios_de_opciones_pasan_la_revision_de_teclado(ventana):
	vistos = []

	def conducir(dialogo):
		if isinstance(dialogo, DialogoFormulario):
			afirmar_teclado_correcto(dialogo)
			vistos.append(dialogo.GetTitle())
			return wx.ID_OK
		return None

	ventana.conductor = conducir
	elegir(ventana, "Opciones")
	menu = ventana.cima()
	for indice, opcion in enumerate(menu.opciones):
		if "Restablecer" in opcion.texto or "narrador" in opcion.texto:
			continue
		menu.lista.SetSelection(indice)
		menu.elegir()
		while ventana.cima() is not menu:
			ventana.volver()
	assert len(vistos) >= 5


def test_aceleradores_no_repiten_letra_ni_usan_tildes():
	letras = Aceleradores("p")
	etiquetas = [letras.poner(t) for t in ("Partida", "Población", "Pan", "Árbol", "Ñu", "Eco")]
	usadas = [e[e.index("&") + 1].lower() for e in etiquetas]
	assert len(set(usadas)) == len(usadas)
	assert "p" not in usadas and "á" not in usadas


def test_atajos_configurables_y_reservados():
	assert V.atajo_wx("Ctrl+Intro") == "Ctrl+Enter"
	assert V.atajo_wx("Ctrl+Mayús+R") == "Ctrl+Shift+R"
	assert V.atajo_wx("Ctrl+H") == ""
	assert V.atajo_wx("Ctrl+1") == ""
	assert V.tecla_de_atajo("f5") == (wx.ACCEL_NORMAL, wx.WXK_F5)
	assert V.tecla_de_atajo("a") is None


def test_msaa_lo_que_ve_un_lector_en_los_paneles(ventana):
	"""Nombre y atajo que un lector de pantalla obtiene por MSAA de los controles principales."""
	msaa = pytest.importorskip("pruebas.accesibilidad_wx.msaa")
	menu = ventana.cima()
	datos = msaa.propiedades(menu.lista)
	assert "Menú principal" in datos["nombre"]
	assert datos["atajo"] == "Alt+m"
	assert "Ayuda de la opción" in msaa.propiedades(menu.ayuda)["nombre"]
	ventana.mostrar(M.Vista("p", "Naves de prueba", ["Nombre", "Estado"], lambda: [("a", ["Alfa", "Lista"])], lambda i: "Detalle"))
	panel = ventana.cima()
	assert msaa.propiedades(panel.lista)["nombre"] == "Naves de prueba"
	assert msaa.propiedades(panel.filtro)["nombre"].rstrip(":") == "Filtrar"
	assert msaa.propiedades(panel.texto)["nombre"].rstrip(":") == "Detalles"
	assert msaa.propiedades(panel.texto)["valor"] == "Detalle"
	ventana.al_escape()
	ventana.mostrar(M.Documento("Informe anual", "Texto del informe."))
	assert msaa.propiedades(ventana.cima().texto)["nombre"] == "Informe anual"


def test_msaa_formulario_nombra_cada_campo(app_wx):
	msaa = pytest.importorskip("pruebas.accesibilidad_wx.msaa")
	dialogo = DialogoFormulario(None, "Prueba", [
		M.Campo("que", "Qué construir", "opcion", [("a", "Granja")], "a"),
		M.Campo("n", "Cantidad", "entero", defecto=1, minimo=1, maximo=9),
		M.Campo("t", "Nombre nuevo", "texto"),
	], silencioso=True)
	try:
		assert msaa.propiedades(dialogo.controles["que"])["nombre"] == "Qué construir"
		assert msaa.propiedades(dialogo.controles["t"])["nombre"] == "Nombre nuevo"
		assert msaa.propiedades(dialogo.controles["t"])["atajo"].startswith("Alt+")
	finally:
		dialogo.Destroy()


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_el_diseno_a_medida_da_letra_de_acceso_a_todos_sus_campos(ventana, idioma):
	"""Es el formulario con más campos del juego: ninguna etiqueta puede quedarse sin letra, tampoco en inglés."""
	from omnigenesis.nucleo import i18n
	from omnigenesis.presentacion import vistas_espacio

	crear_partida(ventana, "orbital")
	i18n.cargar(idioma)
	try:
		vista = vistas_espacio.vista_disenos(ventana.sesion)
		accion = next(a for a in vista.acciones if a.clave == "crear_diseno")
		campos = accion.campos(None)
		assert len(campos) >= 28
		dialogo = DialogoFormulario(ventana, accion.titulo, campos, None, lambda valores: accion.previa(None, valores), silencioso=True)
		try:
			afirmar_teclado_correcto(dialogo)
			def etiquetas(ventana_wx):
				for hijo in ventana_wx.GetChildren():
					if isinstance(hijo, (wx.StaticText, wx.Button)) and hijo.GetLabel().strip():
						yield hijo.GetLabel()
					yield from etiquetas(hijo)

			todas = list(etiquetas(dialogo))
			assert len(todas) >= 30 and all("&" in e for e in todas), [e for e in todas if "&" not in e]
		finally:
			dialogo.Destroy()
	finally:
		i18n.cargar("es")


def test_los_atajos_se_ensenan_con_los_nombres_de_tecla_del_idioma(ventana):
	from omnigenesis import config as configuracion
	from omnigenesis.nucleo import i18n
	from omnigenesis.presentacion import textos

	for _accion, (_etiqueta, serie) in configuracion.ATAJOS.items():
		assert textos.atajo_canonico(serie) == serie, serie
	assert textos.atajo_canonico("ctrl+shift+r") == "Ctrl+Mayús+R"
	assert textos.atajo_canonico("Control+enter") == "Ctrl+Intro"
	i18n.cargar("en")
	try:
		assert textos.atajo_legible("Ctrl+Mayús+R") == "Ctrl+Shift+R"
		assert textos.atajo_legible("Ctrl+Intro") == "Ctrl+Enter"
		filas = aplicacion.atajos(ventana.sesion).filas()
		assert not any("Mayús" in celda or "Intro" in celda for _clave, celdas in filas for celda in celdas)
		assert "Mayús" not in ventana.texto_teclas() if hasattr(ventana, "texto_teclas") else True
	finally:
		i18n.cargar("es")
