"""Pruebas de la traducción: extracción, cobertura, huecos y ausencia de español en la interfaz inglesa."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas" / "i18n"))

import claves  # noqa: E402
import extraer  # noqa: E402
import fusionar  # noqa: E402

from omnigenesis.nucleo import estado as E  # noqa: E402
from omnigenesis.nucleo import i18n  # noqa: E402
from omnigenesis.presentacion import aplicacion, nombres_claves, textos  # noqa: E402
from omnigenesis.presentacion import modelo as M  # noqa: E402
from omnigenesis.presentacion.sesion import Sesion  # noqa: E402

# Textos que se dejan igual en todos los idiomas, con su motivo.
EXCLUSIONES = {
	"Abrible | None": "anotación de tipo que el extractor toma por frase",
}
# Palabras que delatan una frase en español dentro de la interfaz inglesa.
DELATORES = re.compile(r"(?<![\w{])(el|la|los|las|del|una|unos|unas|que|para|por|con|sin|está|están|hay|sus|más|también|según|aún|todavía|ningún|ninguna)(?![\w}])", re.IGNORECASE)
LETRAS_ESPANOLAS = re.compile(r"[ñ¿¡]|ción\b|ía\b")


@pytest.fixture
def en_ingles():
	"""Activa el inglés durante la prueba y vuelve al español al terminar."""
	i18n.cargar("en")
	yield
	i18n.cargar("es")


def test_la_extraccion_es_determinista():
	primera, _ = extraer.extraer()
	segunda, _ = extraer.extraer()
	assert json.dumps(primera, sort_keys=True, ensure_ascii=False) == json.dumps(segunda, sort_keys=True, ensure_ascii=False)
	assert sum(len(textos_grupo) for textos_grupo in primera.values()) > 5000


def test_el_extractor_recoge_cada_clase_de_texto():
	origen, _ = extraer.extraer()
	todos = {texto for grupo in origen.values() for texto in grupo}
	assert "Partida nueva" in todos  # tr() en la presentación
	assert "{faccion} funda {lugar}." in todos  # plantilla del núcleo
	assert "Producción agrícola" in todos  # nombre legible de una clave
	assert "Sociedades primitivas" in todos  # contenido: nombre de una era
	assert "Volumen de la música" in todos  # opciones, con es()
	assert any(grupo.startswith("contenido_narracion") for grupo in origen)


def test_el_catalogo_de_origen_guardado_esta_al_dia():
	guardado = json.loads((RAIZ / "traduccion" / "origen.json").read_text(encoding="utf-8"))
	actual, _ = extraer.extraer()
	faltan = {t for g in actual.values() for t in g} - {t for g in guardado.values() for t in g}
	assert not faltan, f"Hay {len(faltan)} textos nuevos sin extraer: ejecuta herramientas/i18n/extraer.py. Ejemplos: {sorted(faltan)[:5]}"


def test_el_ingles_cubre_todo_lo_extraido():
	_catalogo, faltan, malas, _obsoletas = fusionar.revisar("en")
	assert not malas, f"Traducciones con problemas: {malas[:5]}"
	assert not faltan, f"Faltan {len(faltan)} traducciones al inglés. Ejemplos: {faltan[:5]}"


def test_el_catalogo_instalado_coincide_con_lo_revisado():
	catalogo, _faltan, _malas, _obsoletas = fusionar.revisar("en")
	instalado: dict[str, str] = {}
	for archivo in sorted((RAIZ / "data" / "idiomas" / "en" / "textos").glob("*.json")):
		instalado.update(json.loads(archivo.read_text(encoding="utf-8"))["textos"])
	esperado = {texto: traduccion for grupo in catalogo.values() for texto, traduccion in grupo.items()}
	assert instalado == esperado, "El catálogo instalado no está al día: ejecuta herramientas/i18n/fusionar.py en --instalar"


def test_las_traducciones_conservan_los_huecos():
	hueco = re.compile(r"\{[^{}]*\}")
	for archivo in sorted((RAIZ / "data" / "idiomas" / "en" / "textos").glob("*.json")):
		for origen, traduccion in json.loads(archivo.read_text(encoding="utf-8"))["textos"].items():
			assert sorted(hueco.findall(origen)) == sorted(hueco.findall(traduccion)), f"{archivo.name}: {origen!r}"


def test_las_comprobaciones_detectan_traducciones_malas():
	assert fusionar.problemas_de("Hola, {nombre}.", "Hello, {name}.")
	assert fusionar.problemas_de("&Guardar", "Save")
	assert fusionar.problemas_de("Aviso: ", "Warning:")
	assert not fusionar.problemas_de("Bienvenid[o|a], {nombre}.", "Welcome, {nombre}.")


def test_el_genero_no_rompe_en_ingles(en_ingles):
	texto = i18n.tr("Bienvenid[o|a|e], {nombre}. Si has elegido otra interfaz, se usará la próxima vez que abras el juego.", nombre="Ana")
	assert texto.startswith("Welcome, Ana.")
	assert "[" not in texto


def test_cambiar_de_idioma_en_caliente():
	i18n.cargar("en")
	assert i18n.tr("Partida nueva") == "New game"
	assert i18n.codigo() == "en"
	i18n.cargar("es")
	assert i18n.tr("Partida nueva") == "Partida nueva"
	assert "en" in i18n.disponibles() and i18n.disponibles()["en"] == "English"


def test_toda_clave_de_efecto_del_contenido_tiene_nombre_legible():
	sin_nombre = []
	for clave in sorted(claves.del_contenido()):
		if clave in nombres_claves.NOMBRES or ":" in clave or (clave.startswith("soc_") and clave[4:] in nombres_claves.NOMBRES):
			continue
		sin_nombre.append(clave)
	# Los valores que son identificadores de contenido (un recurso, una era) se nombran por el contenido mismo.
	from omnigenesis.nucleo import datos

	contenido = datos.cargar(con_mods=False)
	ids_contenido = {identificador for seccion in contenido.secciones.values() for identificador in seccion}
	sin_nombre = [c for c in sin_nombre if c not in ids_contenido and c not in claves.CLAVES_TECNICAS]
	assert not sin_nombre, f"Claves sin nombre legible en nombres_claves.NOMBRES: {sin_nombre}"


def test_los_nombres_legibles_se_traducen(en_ingles):
	assert textos.clave_legible("produccion_agricultura") == "Farm output"
	assert textos.clave_legible("soc_salud") == "Health of the civilization"
	assert textos.clave_legible("recurso:metales").startswith("Resource: ")
	assert textos.clave_legible("clave_que_no_existe") == "clave que no existe"


def _recoger(cosa, salida: list[str], profundidad: int = 0) -> None:
	"""Reúne los textos visibles de algo que la interfaz presentaría."""
	if cosa is None or profundidad > 2:
		return
	if isinstance(cosa, (list, tuple)):
		for elemento in cosa:
			_recoger(elemento, salida, profundidad)
	elif isinstance(cosa, M.Mensaje):
		salida.append(cosa.texto)
	elif isinstance(cosa, M.Documento):
		salida += [cosa.titulo, cosa.texto]
	elif isinstance(cosa, M.Eleccion):
		salida.append(cosa.titulo() if callable(cosa.titulo) else cosa.titulo)
		opciones = cosa.opciones() if callable(cosa.opciones) else cosa.opciones
		for opcion in opciones:
			salida += [opcion.vivo() if opcion.vivo else opcion.texto, opcion.ayuda]
	elif isinstance(cosa, M.Formulario):
		salida.append(cosa.titulo)
		for campo in cosa.campos:
			salida += [campo.etiqueta, campo.ayuda]
			if not callable(campo.opciones):
				salida += [str(texto) for _valor, texto in campo.opciones]
	elif isinstance(cosa, M.Vista):
		salida += [cosa.titulo, cosa.ayuda, cosa.vacia, *cosa.columnas]
		filas = cosa.filas()
		for identificador, celdas in filas[:4]:
			salida += [str(c) for c in celdas]
			if cosa.detalle:
				salida.append(cosa.detalle(identificador))
		for accion in cosa.acciones:
			salida += [accion.etiqueta, accion.ayuda]
			fila = filas[0][0] if filas else None
			if accion.campos and (fila is not None or not accion.necesita_fila):
				try:
					for campo in accion.campos(fila if accion.necesita_fila else None):
						salida += [campo.etiqueta, campo.ayuda]
				except Exception:  # noqa: BLE001 - aquí solo se recogen textos; los fallos los cubren las pruebas de vistas
					pass


def _restos_de_espanol(textos_vistos: list[str], nombres_propios: set[str]) -> list[str]:
	"""Frases que parecen seguir en español."""
	sospechosas = []
	for texto in textos_vistos:
		for linea in str(texto or "").split("\n"):
			limpia = linea
			for nombre in nombres_propios:
				limpia = limpia.replace(nombre, "")
			if len(DELATORES.findall(limpia)) >= 2 or (LETRAS_ESPANOLAS.search(limpia) and DELATORES.search(limpia)):
				sospechosas.append(linea.strip()[:160])
	return sorted(set(sospechosas))


@pytest.mark.parametrize("era", ["cosmogenesis", "antigua", "orbital"])
def test_la_interfaz_en_ingles_no_deja_espanol(tmp_path, en_ingles, era):
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	i18n.cargar("en")
	sesion.nueva_partida("Test", E.ConfigPartida(num_rivales=2), 4242, era_inicio=era)
	if era == "cosmogenesis":
		bio = sesion.partida.biosfera_natal()
		for habitat in sorted(bio.habitats.values(), key=lambda h: -(h.quimica + h.luz)):
			if sesion.ordenar({"tipo": "elegir_cuna", "habitat": habitat.id, "energia": "quimica"})[0]:
				break
	vistos: list[str] = []
	_recoger(aplicacion.menu_principal(sesion), vistos)
	_recoger(aplicacion.acerca_de(sesion), vistos)
	_recoger(aplicacion.nueva_partida(sesion), vistos)
	for _ in range(30):
		_recoger(aplicacion.pasar_turno(sesion), vistos)
	_recoger(aplicacion.centro_de_mando(sesion), vistos)
	for seccion in aplicacion.secciones(sesion):
		vistos += [seccion.titulo, seccion.ayuda]
		_recoger(seccion.abrir(), vistos)
	partida = sesion.partida
	vistos += [textos.aviso(a) for a in partida.avisos]
	vistos += [textos.hecho(h) for h in partida.historia]
	propios = {f.nombre for f in partida.facciones.values()} | {a.nombre for a in partida.asentamientos.values()}
	propios |= {f.cultura for f in partida.facciones.values()} | {f.gobernante for f in partida.facciones.values() if f.gobernante}
	restos = _restos_de_espanol(vistos, {n for n in propios if n})
	sesion.cerrar()
	assert not restos, f"Quedan {len(restos)} textos en español con el juego en inglés:\n" + "\n".join(restos[:40])
