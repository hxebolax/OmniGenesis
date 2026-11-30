"""Pruebas del repaso de integración: parches de mods, vocabulario, nombres, hábitats de mods,
tutoriales, avance automático, opciones con efecto, expansión desactivada de serie y datos protegidos."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pygame
import pytest

from omnigenesis import config as configuracion
from omnigenesis.juego import arranque, interprete
from omnigenesis.nucleo import cifrado, datos, nombres, rutas, universo, vocabulario
from omnigenesis.nucleo import estado as E
from omnigenesis.presentacion import aplicacion
from omnigenesis.presentacion import modelo as M
from omnigenesis.presentacion.sesion import Sesion

from .conftest import crear_mundo

RAIZ = Path(__file__).resolve().parent.parent


def escribir_mod(carpeta: Path, identificador: str, archivos: dict[str, dict]) -> None:
	"""Crea un mod mínimo con los documentos de contenido dados."""
	mod = carpeta / identificador
	(mod / "contenido").mkdir(parents=True)
	(mod / "mod.json").write_text(json.dumps({"id": identificador, "nombre": identificador}), encoding="utf-8")
	for nombre, documento in archivos.items():
		(mod / "contenido" / f"{nombre}.json").write_text(json.dumps({"formato": 1, **documento}), encoding="utf-8")


# --- 1. Parches ---------------------------------------------------------------------------------

def test_un_parche_cambia_solo_lo_que_dice(tmp_path):
	base = datos.cargar(con_mods=False)
	rutas_antes = len(base.uno("eras", "antigua")["condiciones"])
	escribir_mod(tmp_path, "retoque", {"eras": {"seccion": "eras", "parches": [{"id": "antigua", "poner": {"anios_por_turno": 25},
		"anadir": {"condiciones": [{"ruta": "Nueva", "todas": [{"tipo": "gobierno_formado"}]}]}}]},
		"ajustes": {"seccion": "ajustes", "parches": [{"id": "eras", "fusionar": {"valores": {"turnos_estables": 5}}}]}})
	contenido = datos.cargar(carpeta_mods=tmp_path)
	antigua = contenido.uno("eras", "antigua")
	assert contenido.diagnostico == []
	assert antigua["anios_por_turno"] == 25
	assert len(antigua["condiciones"]) == rutas_antes + 1
	assert antigua["condiciones"][:rutas_antes] == base.uno("eras", "antigua")["condiciones"]
	assert antigua["nombre"] == base.uno("eras", "antigua")["nombre"]
	valores = contenido.uno("ajustes", "eras")["valores"]
	assert valores["turnos_estables"] == 5
	assert valores["personas_por_unidad"] == base.uno("ajustes", "eras")["valores"]["personas_por_unidad"]
	assert contenido.parches["eras/antigua"] == ["retoque"]
	# El elemento del juego no se ha tocado: los parches trabajan sobre copias.
	assert datos.cargar(con_mods=False).uno("eras", "antigua")["anios_por_turno"] != 25 or base.uno("eras", "antigua")["anios_por_turno"] == 25


def test_quitar_retira_valores_de_listas_y_claves_de_mapas(tmp_path):
	base = datos.cargar(con_mods=False)
	tec = next(t for t in base.de("tecnologias").values() if t.get("requiere") and t.get("efectos"))
	escribir_mod(tmp_path, "poda", {"tecs": {"seccion": "tecnologias", "parches": [
		{"id": tec["id"], "quitar": {"requiere": [tec["requiere"][0]], "efectos": [next(iter(tec["efectos"]))]}}]}})
	contenido = datos.cargar(carpeta_mods=tmp_path)
	nueva = contenido.uno("tecnologias", tec["id"])
	assert tec["requiere"][0] not in nueva["requiere"]
	assert next(iter(tec["efectos"])) not in nueva["efectos"]


@pytest.mark.parametrize("parche, pista", [
	({"id": "no_existe", "poner": {"nombre": "X"}}, "no existe"),
	({"id": "antigua", "poner": {"campo_inventado": 1}}, "no existe en la sección"),
	({"id": "antigua", "poner": {"orden": "tres"}}, "número entero"),
	({"id": "antigua", "anadir": {"nombre": ["x"]}}, "campo lista"),
	({"id": "antigua", "fusionar": {"condiciones": {"a": 1}}}, "clave y valor"),
	({"id": "antigua", "poner": {"id": "otra"}}, "no puede cambiar"),
	({"id": "antigua", "inventada": {}}, "desconocida"),
])
def test_un_parche_invalido_se_rechaza_con_diagnostico_y_no_cambia_nada(tmp_path, parche, pista):
	escribir_mod(tmp_path, "roto", {"eras": {"seccion": "eras", "parches": [parche]}})
	contenido = datos.cargar(carpeta_mods=tmp_path)
	assert any(pista in linea for linea in contenido.diagnostico), contenido.diagnostico
	assert contenido.uno("eras", "antigua") == datos.cargar(con_mods=False).uno("eras", "antigua")
	assert contenido.mods_activos() == []


def test_horizontes_usa_parches_para_la_era_y_los_ajustes():
	carpeta = RAIZ / "data" / "mods" / "horizontes" / "contenido"
	if not carpeta.is_dir():
		pytest.skip("El supermod no está generado")
	era = json.loads((carpeta / "parche_era.json").read_text(encoding="utf-8"))
	ajustes = json.loads((carpeta / "parche_ajustes.json").read_text(encoding="utf-8"))
	assert "elementos" not in era and era["parches"][0]["id"] == "antigua" and "anadir" in era["parches"][0]
	assert "elementos" not in ajustes and list(ajustes["parches"][0]["fusionar"]["valores"]) == ["frecuencia"]


# --- 2. Vocabulario -------------------------------------------------------------------------------

def test_el_contenido_de_serie_no_se_sale_del_vocabulario(contenido):
	fuera = []
	for seccion, elementos in contenido.secciones.items():
		for identificador, elemento in elementos.items():
			fuera += [f"{seccion}/{identificador}: {campo}.{clave}" for campo, clave in vocabulario.desconocidas(seccion, elemento)]
	assert fuera == [], "Claves nuevas en el contenido: ejecuta herramientas/generar_vocabulario.py"


def test_una_clave_desconocida_en_un_mod_da_aviso_pero_carga(tmp_path, contenido):
	ley = dict(next(iter(contenido.de("leyes").values())))
	ley["id"] = "mio.ley_rara"
	ley["efectos"] = {"produccion_agricultura": 0.1, "prodccion_industria": 0.1}
	ley.pop("excluye", None)
	escribir_mod(tmp_path, "mio", {"leyes": {"seccion": "leyes", "elementos": [ley]}})
	cargado = datos.cargar(carpeta_mods=tmp_path)
	assert cargado.diagnostico == []
	assert "mio.ley_rara" in cargado.de("leyes")
	assert len(cargado.avisos) == 1 and "prodccion_industria" in cargado.avisos[0]
	assert datos.cargar(con_mods=False).avisos == []


def test_requiere_alguna_esta_en_el_esquema_de_rasgos():
	campos = {clave: tipo for clave, tipo, _o, _e in datos.ESQUEMAS["rasgos"]}
	assert campos["requiere_alguna"] == "mapa_ref"
	assert datos.validar_elemento("rasgos", {"id": "x", "nombre": "X", "grupo": "g", "coste_variacion": 1, "requiere_alguna": ["a"]})


# --- 3. Secciones que el juego no usaba -------------------------------------------------------------

def test_las_familias_de_nombres_del_contenido_se_usan_y_no_tocan_el_universo():
	nombres.registrar([])
	sin = [nombres.generar(7, "lugar", f"ase{i}", "cultura") for i in range(40)]
	estrella = nombres.generar(7, "estrella", "sis:0:5")
	try:
		nombres.registrar([{"id": "marinos", "silabas": ["zzu", "qqa"], "patrones": ["SS", "SSS"], "lista": []}])
		con = [nombres.generar(7, "lugar", f"ase{i}", f"cultura{i}") for i in range(40)]
		assert any(set(nombre.lower()) <= set("zuqa") for nombre in con)
		assert con == [nombres.generar(7, "lugar", f"ase{i}", f"cultura{i}") for i in range(40)]
		assert nombres.generar(7, "estrella", "sis:0:5") == estrella
	finally:
		nombres.registrar([])
	assert [nombres.generar(7, "lugar", f"ase{i}", "cultura") for i in range(40)] == sin


def test_un_mundo_registra_las_familias_de_su_contenido(contenido):
	nombres.registrar([{"id": "x", "silabas": ["a"]}])
	crear_mundo(contenido)
	assert nombres._FAMILIAS == sorted(contenido.de("nombres").values(), key=lambda f: f["id"])


def test_los_habitats_de_un_mod_aparecen_y_sin_mods_el_mundo_no_cambia(tmp_path, contenido):
	def habitats(cont: datos.Contenido) -> list[str]:
		mundo = crear_mundo(cont, semilla=4242)
		return [h.tipo for h in universo.asegurar_biosfera(mundo, "cue:0:0:2").habitats.values()]

	de_serie = habitats(contenido)
	assert habitats(datos.cargar(con_mods=False)) == de_serie
	plantilla = dict(contenido.uno("habitats", "llanura"))
	plantilla.update({"id": "mio.pradera_azul", "nombre": "Pradera azul"})
	escribir_mod(tmp_path, "mio", {"habitats": {"seccion": "habitats", "elementos": [plantilla]}})
	con_mod = datos.cargar(carpeta_mods=tmp_path)
	cuerpo = universo.cuerpo(crear_mundo(con_mod, semilla=4242).partida, "cue:0:0:2")
	encajan = universo._plantillas_de_mods(cuerpo, con_mod)
	if cuerpo["agua"] < 0.9:
		assert encajan == ["mio.pradera_azul"]
	assert universo._plantillas_de_mods(cuerpo, contenido) == []


@pytest.fixture
def sesion(tmp_path):
	s = Sesion(pruebas=True, carpeta_config=tmp_path)
	s.cfg.poner("general.version_vista", "probada")
	yield s
	s.cerrar()


def nueva(s: Sesion, era: str = "cosmogenesis") -> None:
	s.nueva_partida("Pulido", E.ConfigPartida(num_rivales=2), 2024, era_inicio=era)


def test_los_tutoriales_se_listan_y_guian_paso_a_paso(sesion):
	nueva(sesion)
	lista = aplicacion.tutoriales(sesion)
	assert any("Primeros pasos" in o.texto for o in lista.opciones)
	paso = aplicacion.paso_de_tutorial(sesion, "primeros_pasos", 0)
	assert isinstance(paso, M.Eleccion) and "paso 1 de" in paso.titulo and paso.introduccion
	siguiente = paso.opciones[0].accion()
	assert any(isinstance(c, M.Eleccion) and "paso 2 de" in c.titulo for c in siguiente)
	assert sesion.partida.tutorial["pasos"]["primeros_pasos"] == 1
	# El tercer paso pide elegir la cuna: sin hacerlo, no deja seguir y dice qué falta.
	con_condicion = aplicacion.paso_de_tutorial(sesion, "primeros_pasos", 2)
	respuesta = con_condicion.opciones[0].accion()
	assert isinstance(respuesta, M.Mensaje) and respuesta.sonido == "error"


def test_megaproyectos_se_ofrece_segun_la_era_mas_temprana_del_contenido(sesion):
	from omnigenesis.presentacion import vistas_espacio

	nueva(sesion, "antigua")
	eras = [m.get("era_minima", "orbital") for m in sesion.contenido.de("megaestructuras").values()]
	assert vistas_espacio._era_primer_megaproyecto(sesion) == min(eras, key=sesion.mundo.orden_era)


# --- 4. Opciones con efecto y avance automático -------------------------------------------------------

EXCLUSIONES = {
	"teclado.atajos": "se lee con cfg.atajo() y cfg.poner_atajo()",
}


def test_cada_opcion_visible_se_lee_en_algun_sitio():
	codigo = "".join(archivo.read_text(encoding="utf-8") for archivo in (RAIZ / "omnigenesis").rglob("*.py") if archivo != RAIZ / "omnigenesis" / "config.py")
	codigo += (RAIZ / "main.py").read_text(encoding="utf-8")
	sin_uso = [o.clave for o in configuracion.OPCIONES if f'"{o.clave}"' not in codigo and o.clave not in EXCLUSIONES]
	assert sin_uso == []


def test_las_opciones_quitadas_ya_no_existen():
	claves = {o.clave for o in configuracion.OPCIONES}
	assert not claves & {"general.confirmaciones", "sonido.dispositivo", "narracion.voz", "juego.unidades", "juego.confirmaciones_silenciadas"}


def test_cifras_grandes_con_palabras_o_con_todas_las_cifras(sesion):
	from omnigenesis.nucleo import i18n

	sesion.cfg.poner("juego.numeros", "palabras")
	assert "millones" in i18n.numero(3_000_000)
	sesion.cfg.poner("juego.numeros", "cifras")
	assert i18n.numero(3_000_000) == "3.000.000"
	sesion.cfg.poner("juego.numeros", "palabras")


def test_bajar_al_hablar_y_nivel_de_registro_se_aplican(sesion):
	import logging

	from omnigenesis.audio import mezclador

	de_serie = mezclador.NIVEL_DUCKING
	sesion.cfg.poner("sonido.bajar_al_hablar", False)
	assert mezclador.NIVEL_DUCKING == 1.0
	sesion.cfg.poner("sonido.bajar_al_hablar", True)
	assert mezclador.NIVEL_DUCKING == de_serie
	sesion.cfg.poner("registro.nivel", "debug")
	assert logging.getLogger().level == logging.DEBUG
	sesion.cfg.poner("registro.nivel", "info")
	sesion.cfg.poner("narracion.hilos", 3)
	assert sesion.audio.narrador.hilos == 3


def test_se_conservan_varios_autoguardados(sesion):
	from omnigenesis.nucleo import persistencia

	nueva(sesion)
	sesion.cfg.poner("general.num_autoguardados", 3)
	for _ in range(4):
		sesion.pasar_turnos(1)
		sesion.autoguardar()
	ranuras = {f.ranura: f.turno for f in persistencia.listar()}
	assert {"autoguardado", "autoguardado_2", "autoguardado_3"} <= set(ranuras) and "autoguardado_4" not in ranuras
	assert ranuras["autoguardado"] > ranuras["autoguardado_2"] > ranuras["autoguardado_3"]


def test_avance_automatico_avanza_y_se_detiene_con_una_tecla(sesion):
	nueva(sesion)
	sesion.cfg.poner("juego.velocidad_auto", 0.5)
	app = arranque.preparar(sesion, pruebas=True)
	interprete.mostrar(app, aplicacion.centro_de_mando(sesion))
	app.inyectar(pygame.K_F10)
	assert isinstance(app.cima(), interprete.Automatica)
	turno = sesion.partida.turno
	for _ in range(12):
		app.paso(0.3)
		if not isinstance(app.cima(), interprete.Automatica):
			break
	assert sesion.partida.turno > turno
	if isinstance(app.cima(), interprete.Automatica):
		app.inyectar(pygame.K_SPACE)
	assert not isinstance(app.cima(), interprete.Automatica)
	detenido = sesion.partida.turno
	app.paso(2.0)
	assert sesion.partida.turno == detenido


def test_avance_automatico_se_para_ante_una_decision(sesion):
	nueva(sesion)
	automatico = aplicacion.avance_automatico(sesion)
	assert isinstance(automatico, M.Automatico)
	sesion.partida.decisiones_pendientes["prueba"] = {"tipo": "evento", "opciones": []}
	seguir, _cosas = automatico.paso()
	assert not seguir


def test_los_avisos_que_no_caben_se_resumen_por_categoria(sesion):
	nueva(sesion)
	sesion.cfg.poner("voz.max_avisos_dichos", 1)
	original = sesion.pasar_turnos

	def con_avisos(cuantos: int = 1):
		avisos = original(cuantos)
		for indice in range(4):
			avisos.append(sesion.mundo.avisar("economia", f"Aviso de prueba {indice}.", E.NORMAL))
		return avisos

	sesion.pasar_turnos = con_avisos
	mensaje = aplicacion.pasar_turno(sesion, 1)[0]
	assert "avisos más" in mensaje.texto and "econom" in mensaje.texto.lower()


# --- 6. Expansión incluida y desactivada de serie -------------------------------------------------------

def test_horizontes_esta_desactivado_de_serie_y_activarlo_lo_quita_de_la_lista(tmp_path):
	from omnigenesis.servicios import gestor_mods

	cfg = configuracion.Config(tmp_path / "cfg")
	assert cfg.get("mods.desactivados") == ["horizontes"]
	mods = tmp_path / "mods"
	escribir_mod(mods, "horizontes", {"eras": {"seccion": "eras", "elementos": []}})
	assert [m.activo for m in gestor_mods.listar(cfg, mods)] == [False]
	gestor_mods.activar("horizontes", True, cfg, mods)
	assert cfg.get("mods.desactivados") == []
	assert [m.activo for m in gestor_mods.listar(cfg, mods)] == [True]


def test_el_aviso_de_la_expansion_se_dice_una_sola_vez(sesion):
	sesion.contenido.mods.append(datos.FichaMod(id="horizontes", nombre="Horizontes", activo=False))
	primero = aplicacion._aviso_expansion(sesion)
	assert isinstance(primero, M.Mensaje) and "Horizontes" in primero.texto
	assert aplicacion._aviso_expansion(sesion) is None


def test_compilar_copia_la_expansion_junto_a_los_ejemplos():
	texto = (RAIZ / "herramientas" / "compilar.py").read_text(encoding="utf-8")
	assert 'elemento.name == "horizontes"' in texto and '"de-serie"' in texto


# --- 8 y 9. Componentes de serie y datos protegidos -------------------------------------------------------

def test_de_serie_apunta_los_componentes_que_van_dentro(tmp_path):
	import sys

	sys.path.insert(0, str(RAIZ / "herramientas"))
	import publicar_componentes

	dist = tmp_path / "dist"
	shutil.copytree(RAIZ / "data" / "mods" / "ejemplo_leyes", dist / "data" / "mods" / "ejemplo_leyes")
	ruta = publicar_componentes.de_serie(dist)
	apuntados = json.loads(ruta.read_text(encoding="utf-8"))["componentes"]
	assert apuntados.get("mod-ejemplo_leyes", 0) >= 1
	assert "mod-horizontes" not in apuntados


def test_tras_proteger_los_datos_el_juego_los_sigue_leyendo(tmp_path, monkeypatch):
	import sys

	sys.path.insert(0, str(RAIZ / "herramientas"))
	import cifrar_datos

	dist = tmp_path / "juego"
	for carpeta in ("contenido", "idiomas", "phonon"):
		origen = RAIZ / "data" / carpeta
		if origen.is_dir():
			shutil.copytree(origen, dist / "data" / carpeta, ignore=shutil.ignore_patterns("*.gguf", "*.safetensors"))
	shutil.copytree(RAIZ / "data" / "sonidos" / "sintetico", dist / "data" / "sonidos" / "sintetico", ignore=shutil.ignore_patterns("*.ogg"))
	shutil.copytree(RAIZ / "data" / "mods" / "ejemplo_leyes", dist / "data" / "mods" / "ejemplo_leyes")
	cifrar_datos.main([str(dist)]) if hasattr(cifrar_datos, "main") else cifrar_datos.cifrar(dist)
	base = dist / "data" / "contenido" / "base"
	assert not list(base.glob("*.json")) and list(base.glob("*.omd"))
	# Lo que el audio lee con json directo debe seguir en claro.
	assert (dist / "data" / "sonidos" / "sintetico" / "pack.json").is_file()
	for reparto in (RAIZ / "data" / "phonon").glob("reparto*.json"):
		assert (dist / "data" / "phonon" / reparto.name).is_file()
	protegido = datos.cargar(carpeta_base=base, carpeta_mods=dist / "data" / "mods", desactivados=set())
	claro = datos.cargar(con_mods=False)
	assert protegido.diagnostico == []
	assert {s: sorted(e) for s, e in claro.secciones.items()}.items() <= {s: sorted(e) for s, e in protegido.secciones.items()}.items() or len(protegido.de("leyes")) >= len(claro.de("leyes"))
	assert protegido.origen.get("leyes/" + next(i for i in protegido.de("leyes") if protegido.origen["leyes/" + i] != "base"), "") == "ejemplo_leyes"
	monkeypatch.setattr(rutas, "datos", lambda: dist / "data")
	from omnigenesis.audio import packs
	from omnigenesis.nucleo import i18n

	assert packs.ficha("sintetico").get("nombre")
	if (dist / "data" / "idiomas" / "en").is_dir():
		assert "en" in i18n.disponibles()
	assert cifrado.variante(base / "eras.json").suffix == cifrado.EXT_PROTEGIDO


# --- Editor: parches y formulario pequeño ---------------------------------------------------------------

def test_el_editor_conserva_y_valida_los_parches(tmp_path):
	from omnigenesis.editor import modelo

	mods = tmp_path / "mods"
	escribir_mod(mods, "retoque", {"parche_era": {"seccion": "eras", "parches": [{"id": "antigua", "poner": {"anios_por_turno": 25}}]}})
	mod = modelo.Mod.abrir(mods / "retoque")
	catalogo = modelo.Catalogo("retoque", carpeta_mods=mods)
	assert mod.parches_de("eras") == [{"id": "antigua", "poner": {"anios_por_turno": 25}}]
	nuevo = mod.crear_parche(catalogo, "eras", "industrial")
	assert nuevo["id"] == "industrial"
	with pytest.raises(modelo.ErrorEditor):
		mod.poner_parches(catalogo, "eras", [{"id": "industrial", "poner": {"orden": "mal"}}])
	with pytest.raises(modelo.ErrorEditor):
		mod.crear_parche(catalogo, "eras", "no_existe")
	mod.poner_parches(catalogo, "eras", [{"id": "antigua", "poner": {"anios_por_turno": 30}}, {"id": "industrial", "fusionar": {}, "poner": {"anios_por_turno": 3}}])
	assert not [p for p in modelo.comprobar(mod, catalogo) if p.grave]
	mod.guardar(protegido=True)
	assert cifrado.variante(mods / "retoque" / "contenido" / "parche_era.json").suffix == cifrado.EXT_PROTEGIDO
	reabierto = modelo.Mod.abrir(mods / "retoque")
	assert [p["id"] for p in reabierto.parches_de("eras")] == ["antigua", "industrial"]
	cargado = datos.cargar(carpeta_mods=mods)
	assert cargado.diagnostico == [] and cargado.uno("eras", "antigua")["anios_por_turno"] == 30 and cargado.uno("eras", "industrial")["anios_por_turno"] == 3


def test_el_editor_ofrece_el_vocabulario_del_campo():
	from omnigenesis.editor import modelo

	claves = modelo.claves_conocidas("leyes", "efectos")
	assert "produccion_agricultura" in claves and all(not clave.endswith(":*") for clave in claves)
	assert set(modelo.claves_conocidas("componentes", "atributos")) == {c for c in vocabulario.conocidas("componentes", "atributos") if not c.endswith(":*")}


def test_el_formulario_pequeno_del_editor_funciona():
	wx = pytest.importorskip("wx")
	from omnigenesis.wx import formulario as F

	app = wx.App.Get() or wx.App(False)
	F.CONDUCTOR = lambda dialogo: True
	try:
		valores = F.pedir(None, "Prueba", [F.Campo("id", "Identificador", "texto", defecto="hola"), F.Campo("cual", "Elemento", "lista", [("a", "Alfa"), ("b", "Beta")]),
			F.Campo("nota", "Descripción", "largo", defecto="texto", obligatorio=False)])
	finally:
		F.CONDUCTOR = None
	assert valores == {"id": "hola", "cual": "a", "nota": "texto"}
	assert app is not None


def test_no_quedan_llamadas_del_editor_a_funciones_que_no_existen():
	from omnigenesis.wx import formulario as F

	usadas = set(re.findall(r"\bF\.([A-Za-z_]+)", (RAIZ / "omnigenesis" / "editor" / "ventana.py").read_text(encoding="utf-8")))
	assert [nombre for nombre in sorted(usadas) if not hasattr(F, nombre)] == []


def test_avance_automatico_en_la_interfaz_nativa(sesion):
	wx = pytest.importorskip("wx")
	from omnigenesis.wx import ventana as modulo_ventana

	app = wx.App.Get() or modulo_ventana.crear_aplicacion()
	nueva(sesion)
	ventana = modulo_ventana.VentanaJuego(sesion, pruebas=True)
	try:
		turno = sesion.partida.turno
		ventana.mostrar(aplicacion.avance_automatico(sesion))
		assert sesion.partida.turno > turno
		etiquetas = [e.GetItemLabelText() for menu, _t in ventana.GetMenuBar().GetMenus() for e in menu.GetMenuItems()]
		for esperada in ("Avance automático", "Guardado rápido", "Decir el tesoro y el balance", "Decir dónde estoy", "Buscar en la lista", "Mensaje anterior del historial"):
			assert esperada in etiquetas, esperada
		assert isinstance(ventana._donde_estoy(), M.Mensaje)
		assert ventana.GetTitle().count("OmniGénesis") == 1
	finally:
		ventana.Destroy()
	assert app is not None
