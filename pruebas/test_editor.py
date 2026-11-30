"""Pruebas del editor de mods: el modelo sin ventanas y la ventana con wx real sin mostrarla."""

from __future__ import annotations

import json
import zipfile

import pytest

from omnigenesis.editor import modelo
from omnigenesis.nucleo import cifrado, datos

wx = pytest.importorskip("wx")


# --- Modelo, sin wx -------------------------------------------------------------------------

@pytest.fixture(scope="module")
def catalogo(tmp_path_factory):
	"""Catálogo con el contenido de serie y sin mods."""
	return modelo.Catalogo("", None, tmp_path_factory.mktemp("sin_mods"))


def _mod_de_prueba(carpeta_mods, catalogo) -> modelo.Mod:
	mod = modelo.Mod.nuevo("prueba_editor", "Mod de prueba", carpeta_mods, "Ana")
	ley = mod.crear("leyes")
	ley.update({"nombre": "Ley de los faros", "descripcion": "Todo puerto mantiene un faro.", "ambito": "economia", "era_minima": "antigua", "efectos": {"comercio_capacidad": 0.05}})
	evento = mod.crear("eventos", "prueba_editor.niebla")
	evento.update({"nombre": "Niebla en la costa", "descripcion": "Una niebla espesa cubre {lugar}.", "era_minima": "antigua",
		"condiciones": [{"tipo": "poblacion_min", "valor": 50}],
		"opciones": [{"id": "esperar", "texto": "Esperar a que levante", "efectos": [{"op": "recurso", "recurso": "alimento", "cantidad": -5}], "defecto": True}]})
	frase = mod.crear("narracion", "prueba_editor.saludo")
	frase.update({"texto": "Los faros se encienden por primera vez.", "voz": "narrador"})
	return mod


def test_crear_mod_y_elementos_de_varias_secciones(tmp_path, catalogo):
	mod = _mod_de_prueba(tmp_path, catalogo)
	assert mod.cuenta() == 3
	assert list(mod.elementos("leyes"))[0].startswith("prueba_editor.")
	assert not [p for p in modelo.comprobar(mod, catalogo) if p.grave]
	with pytest.raises(modelo.ErrorEditor):
		modelo.Mod.nuevo("Mal Id", "x", tmp_path)


def test_comprobar_detecta_referencias_rotas_y_campos_que_faltan(tmp_path, catalogo):
	mod = _mod_de_prueba(tmp_path, catalogo)
	ley = next(iter(mod.elementos("leyes").values()))
	ley["requiere_tec"] = ["tecnologia_que_no_existe"]
	ley["era_minima"] = "era_inventada"
	del mod.elementos("eventos")["prueba_editor.niebla"]["nombre"]
	problemas = [p for p in modelo.comprobar(mod, catalogo) if p.grave]
	textos = " | ".join(p.frase() for p in problemas)
	assert "tecnologia_que_no_existe" in textos and "era_inventada" in textos and "nombre" in textos
	assert all(p.seccion and p.id for p in problemas)


def test_guardar_protegido_y_reabrir_da_lo_mismo(tmp_path, catalogo):
	mod = _mod_de_prueba(tmp_path, catalogo)
	mod.traducir("en", "Ley de los faros", "Lighthouse law")
	antes = json.dumps({"m": mod.manifiesto, "s": mod.secciones, "i": mod.idiomas}, sort_keys=True, ensure_ascii=False)
	escritos = mod.guardar(protegido=True, copia_legible=True)
	assert not mod.sucio
	assert all(ruta.suffix == cifrado.EXT_PROTEGIDO for ruta in escritos)
	assert "Ley de los faros".encode() not in (tmp_path / "prueba_editor" / "contenido" / "leyes.omd").read_bytes()
	assert (tmp_path / "prueba_editor" / "copia_legible" / "contenido" / "leyes.json").is_file()
	otra = modelo.Mod.abrir(tmp_path / "prueba_editor")
	despues = json.dumps({"m": otra.manifiesto, "s": otra.secciones, "i": otra.idiomas}, sort_keys=True, ensure_ascii=False)
	assert despues == antes
	assert not otra.avisos_de_lectura


def test_el_mod_guardado_lo_carga_el_juego(tmp_path, catalogo):
	mod = _mod_de_prueba(tmp_path, catalogo)
	mod.guardar()
	contenido = datos.cargar(carpeta_mods=tmp_path)
	assert "prueba_editor.niebla" in contenido.de("eventos")
	assert contenido.mods_activos() == ["prueba_editor@1.0"]
	assert not modelo.comprobar_guardado(mod)


def test_un_mod_escrito_a_mano_se_convierte_y_se_aparta_el_original(tmp_path, catalogo):
	carpeta = tmp_path / "a_mano"
	(carpeta / "contenido").mkdir(parents=True)
	(carpeta / "mod.json").write_text(json.dumps({"id": "a_mano", "nombre": "A mano"}), encoding="utf-8")
	(carpeta / "contenido" / "cosas.json").write_text(json.dumps({"formato": 1, "seccion": "narracion", "elementos": [{"id": "a_mano.hola", "texto": "Hola."}]}), encoding="utf-8")
	mod = modelo.Mod.abrir(carpeta)
	assert mod.elementos("narracion")["a_mano.hola"]["texto"] == "Hola."
	mod.sucio = True
	mod.guardar()
	assert (carpeta / "mod.omd").is_file() and not (carpeta / "mod.json").exists()
	assert (carpeta / "mod.json.original").is_file()
	assert (carpeta / "contenido" / "cosas.omd").is_file() and (carpeta / "contenido" / "cosas.json.original").is_file()
	assert modelo.Mod.abrir(carpeta).elementos("narracion")["a_mano.hola"]["texto"] == "Hola."


def test_copiar_del_juego_sustituye_o_anade(tmp_path, catalogo):
	mod = modelo.Mod.nuevo("copias", "Copias", tmp_path)
	identificador = next(iter(catalogo.contenido.de("leyes")))
	assert mod.copiar_de(catalogo, "leyes", identificador) == identificador
	assert mod.copiar_de(catalogo, "leyes", identificador, "copias.variante") == "copias.variante"
	assert mod.elementos("leyes")["copias.variante"]["id"] == "copias.variante"
	assert mod.elementos("leyes")[identificador]["nombre"] == catalogo.elemento("leyes", identificador)["nombre"]
	avisos = [p for p in modelo.comprobar(mod, catalogo) if not p.grave and "Sustituye" in p.texto]
	assert avisos


def test_renombrar_actualiza_las_referencias(tmp_path, catalogo):
	mod = modelo.Mod.nuevo("refs", "Refs", tmp_path)
	tec = mod.crear("tecnologias", "refs.vela")
	tec.update({"nombre": "Vela", "era": "antigua", "rama": "mar", "tipo": "aplicada", "coste": 10})
	otra = mod.crear("tecnologias", "refs.timon")
	otra.update({"nombre": "Timón", "era": "antigua", "rama": "mar", "tipo": "aplicada", "coste": 10, "requiere": ["refs.vela"]})
	evento = mod.crear("eventos", "refs.regata")
	evento.update({"nombre": "Regata", "condiciones": [{"tipo": "tec", "tec": "refs.vela"}]})
	assert mod.renombrar("tecnologias", "refs.vela", "refs.vela_latina") == 2
	assert otra["requiere"] == ["refs.vela_latina"]
	assert evento["condiciones"][0]["tec"] == "refs.vela_latina"
	assert not [p for p in modelo.comprobar(mod, catalogo) if p.grave]


def test_traducciones_y_guion_de_voces(tmp_path, catalogo):
	mod = _mod_de_prueba(tmp_path, catalogo)
	textos = mod.textos_traducibles()
	assert "Ley de los faros" in textos and "Esperar a que levante" in textos and "Mod de prueba" in textos
	assert "prueba_editor.niebla" not in textos
	mod.traducir("en", "Ley de los faros", "Lighthouse law")
	assert "Ley de los faros" not in mod.pendientes_de_traducir("en")
	mod.guardar()
	guardado = cifrado.leer_json(tmp_path / "prueba_editor" / "idiomas" / "en" / "textos.json")
	assert guardado == {"textos": {"Ley de los faros": "Lighthouse law"}}
	assert "Los faros se encienden" in mod.guion_de_voces()


def test_exportar_zip_solo_lleva_lo_que_el_juego_admite(tmp_path, catalogo):
	mod = _mod_de_prueba(tmp_path / "mods", catalogo)
	mod.guardar(copia_legible=True)
	(tmp_path / "campana.wav").write_bytes(b"RIFF0000WAVE")
	assert mod.anadir_sonido(tmp_path / "campana.wav").name == "campana.wav"
	salida = mod.exportar_zip(tmp_path / "salida")
	with zipfile.ZipFile(salida) as paquete:
		nombres = paquete.namelist()
	assert "prueba_editor/mod.omd" in nombres and "prueba_editor/sonidos/campana.wav" in nombres
	assert not any("copia_legible" in nombre for nombre in nombres)


def test_el_juego_base_se_abre_y_se_guarda_en_su_formato(tmp_path):
	from omnigenesis.nucleo import rutas

	base = tmp_path / "base"
	base.mkdir()
	for nombre in ("eras.json", "victorias.json"):
		(base / nombre).write_bytes((rutas.contenido_base() / nombre).read_bytes())
	mod = modelo.Mod.abrir_base(base)
	assert mod.es_base and len(mod.elementos("eras")) == 12
	mod.elementos("eras")["primitiva"]["nombre"] = "Edad de las cuevas"
	mod.sucio = True
	escritos = mod.guardar()
	assert {ruta.name for ruta in escritos} == {"eras.json", "victorias.json"}
	assert json.loads((base / "eras.json").read_text(encoding="utf-8"))["elementos"][2]["nombre"] == "Edad de las cuevas"


def test_mapas_y_numeros_escritos_a_mano():
	assert modelo.mapa_de_texto("madera = 10\n piedra=2,5\n\n") == {"madera": 10, "piedra": 2.5}
	assert modelo.texto_de_mapa({"madera": 10, "piedra": 2.5}) == "madera = 10\npiedra = 2.5"
	with pytest.raises(modelo.ErrorEditor, match="Línea 2"):
		modelo.mapa_de_texto("madera = 10\npiedra dos")
	with pytest.raises(modelo.ErrorEditor):
		modelo.numero_de_texto("1,5", True, "Turnos")
	with pytest.raises(modelo.ErrorEditor, match="línea 1"):
		modelo.json_de_texto("{mal", "Datos", dict)


def test_todas_las_secciones_tienen_titulo_y_los_subesquemas_existen():
	for seccion in datos.ESQUEMAS:
		assert seccion in modelo.TITULOS_SECCION
	for nombre in modelo.SUBESQUEMA_DE.values():
		assert nombre in modelo.SUBESQUEMAS


# --- Ventana, con wx real y sin mostrar nada ------------------------------------------------------

@pytest.fixture(scope="module")
def app_wx():
	"""Aplicación wx compartida, con la voz en silencio."""
	from omnigenesis.editor import ventana as modulo_ventana
	from omnigenesis.wx.accesibilidad import voz

	aplicacion = wx.App(False)
	wx.HelpProvider.Set(wx.SimpleHelpProvider())
	modulo_ventana.preparar_idioma(type("Cfg", (), {"get": lambda self, clave: "es"})())
	voz.silenciar(True)
	yield aplicacion
	aplicacion.Destroy() if hasattr(aplicacion, "Destroy") else None


@pytest.fixture
def editor(app_wx, tmp_path):
	"""Ventana del editor sobre una carpeta de mods temporal."""
	from omnigenesis import config as configuracion
	from omnigenesis.editor.ventana import VentanaEditor

	ventana = VentanaEditor(tmp_path / "mods", None, configuracion.Config(tmp_path / "config"))
	yield ventana
	if ventana.mod is not None:
		ventana.mod.sucio = False
	ventana.Destroy()


def test_la_ventana_arranca_sin_mod_y_crea_uno(editor):
	assert editor.mod is None
	assert not editor.elementos_menu["guardar"].IsEnabled()
	editor.nuevo_mod("mi_mod", "Mi mod")
	assert editor.mod is not None and editor.elementos_menu["guardar"].IsEnabled()
	assert editor.lista_secciones.GetCount() == len(datos.ESQUEMAS)
	assert "sin guardar" in editor.GetTitle()


def test_formulario_generado_para_todas_las_secciones_con_elementos_reales(editor, catalogo):
	"""Cada sección carga un elemento real del juego y lo devuelve idéntico al leerlo."""
	editor.nuevo_mod("ida_vuelta", "Ida y vuelta")
	revisadas = 0
	for seccion in datos.ESQUEMAS:
		reales = list(catalogo.contenido.de(seccion))[:4]
		for identificador in reales:
			editor.mod.copiar_de(catalogo, seccion, identificador)
		if not reales:
			editor.mod.crear(seccion)
		editor.seleccionar(seccion)
		assert editor.formulario is not None and editor.cuaderno.GetPageCount() >= 1
		# Un elemento recién creado tiene campos obligatorios vacíos: solo se compara lo que viene del juego.
		for identificador in list(editor.mod.elementos(seccion)) if reales else []:
			editor.seleccionar(seccion, identificador)
			original = editor.mod.elementos(seccion)[identificador]
			leido = editor.formulario.leer()
			assert leido == original, f"{seccion}/{identificador} no sobrevive al formulario"
			revisadas += 1
	assert revisadas >= 40


def test_editar_en_el_formulario_aplicar_restaurar_y_guardar(editor):
	editor.nuevo_mod("edicion", "Edición")
	editor.seleccionar("leyes")
	editor.menu_nuevo()
	identificador = editor.id_actual
	campos = {campo.clave: campo for campo in editor.formulario.campos}
	campos["nombre"].control.SetValue("Ley del agua")
	campos["ambito"].control.SetValue("ecologia")
	campos["era_minima"].control.SetSelection(campos["era_minima"].valores_opcion.index("antigua"))
	campos["efectos"].control.SetValue("salud = 0,05\nproduccion_agricultura = -0.02")
	assert editor.aplicar()
	ley = editor.mod.elementos("leyes")[identificador]
	assert ley["nombre"] == "Ley del agua" and ley["era_minima"] == "antigua"
	assert ley["efectos"] == {"salud": 0.05, "produccion_agricultura": -0.02}
	campos["nombre"].control.SetValue("Otra cosa")
	editor.restaurar()
	assert editor.mod.elementos("leyes")[identificador]["nombre"] == "Sin nombre"
	campos["nombre"].control.SetValue("Ley del agua")
	campos["ambito"].control.SetValue("ecologia")
	campos["era_minima"].control.SetSelection(campos["era_minima"].valores_opcion.index("antigua"))
	assert editor.guardar(preguntar=False)
	assert not editor.mod.sucio and "sin guardar" not in editor.GetTitle()
	assert datos.cargar(carpeta_mods=editor.carpeta_mods).de("leyes")[identificador]["nombre"] == "Ley del agua"
	assert not [p for p in editor.comprobar(guardado=True) if p.grave]


def test_ver_tambien_el_juego_marca_lo_ajeno_y_no_deja_cambiarlo(editor):
	editor.nuevo_mod("ajenos", "Ajenos")
	editor.seleccionar("eras")
	assert editor.lista_elementos.GetCount() == 0
	editor.ver_todo.SetValue(True)
	editor._rellenar_elementos()
	assert editor.lista_elementos.GetCount() == 12
	assert "del juego" in editor.lista_elementos.GetString(0)
	assert not editor.cuaderno.IsEnabled() and editor.id_actual == ""


def test_abrir_un_mod_de_ejemplo_del_juego(editor):
	from omnigenesis.nucleo import rutas

	ejemplo = rutas.datos() / "mods" / "ejemplo_leyes"
	if not ejemplo.is_dir():
		pytest.skip("No está el mod de ejemplo")
	editor.abrir_mod(ejemplo)
	assert editor.mod.elementos("leyes")
	assert editor.mod.idiomas.get("en")
	assert not editor.mod.sucio


def test_teclado_de_la_ventana_y_de_los_dialogos(editor, catalogo):
	"""Etiquetas, letras de acceso y atajos, sección a sección y en cada diálogo."""
	from omnigenesis.editor import formulario_esquema as FE
	from omnigenesis.editor.ventana import DialogoActivarMods, DialogoProblemas, DialogoTraducciones
	from omnigenesis.wx.accesibilidad.revision_teclado import afirmar_teclado_correcto

	editor.nuevo_mod("teclado", "Teclado")
	for seccion in datos.ESQUEMAS:
		real = next(iter(catalogo.contenido.de(seccion)), None)
		if real:
			editor.mod.copiar_de(catalogo, seccion, real)
		else:
			editor.mod.crear(seccion)
		editor.seleccionar(seccion)
		afirmar_teclado_correcto(editor)
	contexto = FE.Contexto(editor.mod, editor.catalogo)
	evento = next(iter(editor.mod.elementos("eventos").values()))
	dialogos_a_revisar = [
		DialogoProblemas(editor, [modelo.Problema("leyes", "x", "Algo falla")]),
		DialogoTraducciones(editor, editor.mod),
		DialogoActivarMods(editor, editor.config, editor.carpeta_mods),
		FE.DialogoLista(editor, "Condiciones", list(evento.get("condiciones", [])), "condicion", contexto),
		FE.DialogoLista(editor, "Opciones", list(evento.get("opciones", [])), "opcion_evento", contexto),
		FE.DialogoJSON(editor, "Datos", {"a": 1}),
		FE.DialogoEntradaMapa(editor, "Efectos", [("salud", "salud")], libre=True),
	]
	for nombre in modelo.SUBESQUEMAS:
		dialogos_a_revisar.append(FE.DialogoSubelemento(editor, nombre, {}, nombre, contexto))
	try:
		for dialogo in dialogos_a_revisar:
			afirmar_teclado_correcto(dialogo)
	finally:
		for dialogo in dialogos_a_revisar:
			dialogo.Destroy()


def test_subelementos_ida_y_vuelta(editor, catalogo):
	"""Los formularios de condiciones, opciones, fases y respuestas no pierden ni cambian nada."""
	from omnigenesis.editor import formulario_esquema as FE

	editor.nuevo_mod("subs", "Subs")
	contexto = FE.Contexto(editor.mod, editor.catalogo)
	casos = [("eventos", "opciones", "opcion_evento"), ("megaestructuras", "fases", "fase"), ("crisis", "respuestas", "respuesta"), ("eventos", "condiciones", "condicion")]
	probados = 0
	for seccion, clave, esquema in casos:
		for elemento in list(catalogo.contenido.de(seccion).values())[:6]:
			for sub in elemento.get(clave, []):
				if not isinstance(sub, dict) or "todas" in sub:
					continue
				dialogo = FE.DialogoSubelemento(editor, "x", sub, esquema, contexto)
				try:
					assert dialogo.formulario.leer() == sub, f"{seccion}/{elemento['id']}/{clave}"
				finally:
					dialogo.Destroy()
				probados += 1
	assert probados > 10


@pytest.mark.parametrize("nombre", ["ejemplo_leyes", "ejemplo_escenario", "horizontes"])
def test_abrir_y_leer_cada_elemento_de_un_mod_real_no_cambia_nada(editor, nombre):
	"""Pasar por el formulario no reordena listas ni mapas ni cambia tipos: guardar sin tocar deja el JSON idéntico."""
	from omnigenesis.nucleo import rutas

	carpeta = rutas.datos() / "mods" / nombre
	if not carpeta.is_dir():
		pytest.skip("No está ese mod")
	editor.abrir_mod(carpeta)
	distintos = []
	revisados = 0
	for seccion in datos.ESQUEMAS:
		for identificador in list(editor.mod.elementos(seccion)):
			editor.seleccionar(seccion, identificador)
			original = editor.mod.elementos(seccion)[identificador]
			leido = editor.formulario.leer()
			revisados += 1
			if json.dumps(leido, ensure_ascii=False) != json.dumps(original, ensure_ascii=False):
				distintos.append(f"{seccion}/{identificador}: {json.dumps(original, ensure_ascii=False)[:300]} -> {json.dumps(leido, ensure_ascii=False)[:300]}")
	assert revisados
	assert not distintos, f"{len(distintos)} elementos cambian al pasar por el formulario: {distintos[:4]}"
	assert not editor.mod.sucio
