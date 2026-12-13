"""Extrae todos los textos traducibles del juego a ``traduccion/origen.json``.

El texto de origen es el español. Se recogen:

- Del código (con ``ast``): los literales de ``tr("...")`` y ``es("...")``, y las plantillas en
  español que el núcleo entrega para traducir más tarde (segundo argumento de ``contar``,
  ``hecho`` y ``avisar``; primero de ``bien`` y ``mal``; textos de ``Estado`` y ``_umbral`` en
  las condiciones; y, en general, cualquier literal del núcleo, la presentación y los servicios
  que tenga forma de frase en español, que es como viajan las tuplas ``(plantilla, huecos)``).
- Del contenido de ``data/contenido/base``: los campos visibles (nombre, descripción, textos de
  eventos, opciones, respuestas, fases, condiciones, narración...), nunca identificadores.

El resultado es determinista: mismo código y mismos datos, mismo archivo, byte a byte.

Uso: ``python herramientas/i18n/extraer.py`` (escribe ``traduccion/origen.json`` y
``traduccion/no_literales.json`` con las llamadas a ``tr`` cuyo argumento no es un literal).
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RAIZ))

TRADUCCION = RAIZ / "traduccion"
CARPETAS_CODIGO = ("omnigenesis",)
ARCHIVOS_SUELTOS = ("main.py", "editor_mods.py")
# Paquetes donde las frases sueltas (sin ``tr``) también son texto para el jugador.
PAQUETES_CON_PLANTILLAS = ("nucleo", "servicios", "presentacion", "audio", "editor")
# Las piezas wx de las plantillas de accesibilidad traducen con ``_``.
FUNCIONES_TR = {"tr", "es", "_"}
# Funciones cuyo argumento en esa posición es una plantilla para el jugador.
POSICIONES = {"contar": 1, "hecho": 1, "avisar": 1, "bien": 0, "mal": 0, "_umbral": 2, "Estado": 1, "Resultado": 1}
# Llamadas cuyos literales nunca son para el jugador (registro, excepciones internas, importaciones...).
LLAMADAS_INTERNAS = {"debug", "info", "warning", "error", "exception", "critical", "getLogger", "import_module", "get", "setdefault", "pop",
	"startswith", "endswith", "split", "join", "replace", "strip", "open", "encode", "decode", "getattr", "setattr", "hasattr", "compile",
	"sub", "match", "search", "findall", "strftime", "format", "ValueError", "RuntimeError", "TypeError", "KeyError", "SystemExit",
	"AssertionError", "NotImplementedError", "print", "add_argument", "ArgumentParser"}
# Claves del contenido que son texto visible, estén al nivel que estén.
CLAVES_TEXTO = {"nombre", "descripcion", "texto", "senal", "titulo", "ruta", "narracion_texto", "ayuda", "resumen", "origen"}
# Secciones en las que «ruta» o «nombre» no son texto visible.
EXCLUIR_POR_SECCION = {"nombres": {"nombre", "ruta"}, "ajustes": CLAVES_TEXTO, "eras": set()}

PALABRA = re.compile(r"[a-záéíóúüñ]{3,}", re.IGNORECASE)
SOLO_ID = re.compile(r"^[a-z0-9_.:/\-]+$")
HUECO = re.compile(r"\{[^{}]*\}")
PALABRA_CORTA = re.compile(r"[a-záéíóúüñ]{2,}", re.IGNORECASE)
# Etiqueta de una sola palabra con mayúscula inicial («Radiación», «Mapas»): en el núcleo encabeza pares (etiqueta, valor).
ETIQUETA = re.compile(r"[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]{3,}")
MINUSCULAS = re.compile(r"[a-záéíóúüñ ,;:.()«»{}]+")


def parece_frase(texto: str) -> bool:
	"""¿Tiene forma de frase en español para el jugador (y no de identificador, ruta o formato)?"""
	limpio = texto.strip()
	if len(limpio) < 3 or SOLO_ID.match(limpio):
		return False
	if " " not in limpio:
		return False
	if limpio.startswith(("%", "http", "<", '{"', "{'", "[", "SELECT", "CREATE", "INSERT", "file:")) or "%(" in limpio or "\\" in limpio:
		return False
	palabras = PALABRA.findall(HUECO.sub(" ", limpio))
	if len(palabras) < 2:
		if not palabras:
			return False
		# Una sola palabra entre huecos también es una frase si acaba como tal: «{pueblo} descubre {tec}.»
		if len(HUECO.findall(limpio)) >= 2 and limpio[0] in "{" and limpio[-1] in ".!?" and len(palabras[0]) > 3:
			return True
		# Y una frase hecha de palabras cortas y una larga: «En {lugar} se termina {edificio}.»
		cortas = PALABRA_CORTA.findall(HUECO.sub(" ", limpio))
		return len(cortas) >= 2 and (limpio[0].isupper() or limpio[0] in "¿¡«{") and (limpio[-1] in ".!?:" or bool(HUECO.search(limpio)))
	if limpio[0].isupper() or limpio[0] in "¿¡«{" or limpio[0].isdigit():
		return True
	# Trozos de frase en minúscula («hacia el interior del sistema», «por la fuerza»): solo letras, espacios y puntuación.
	return bool(MINUSCULAS.fullmatch(limpio))


def literal(nodo: ast.AST) -> str | None:
	"""Cadena de un nodo si es un literal (también concatenaciones y f-strings sin expresiones)."""
	if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
		return nodo.value
	if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Add):
		izquierda, derecha = literal(nodo.left), literal(nodo.right)
		if izquierda is not None and derecha is not None:
			return izquierda + derecha
	if isinstance(nodo, ast.JoinedStr) and all(isinstance(v, ast.Constant) for v in nodo.values):
		return "".join(str(v.value) for v in nodo.values)
	return None


def nombre_llamada(nodo: ast.Call) -> str:
	"""Nombre simple de la función llamada (``mundo.contar`` -> ``contar``)."""
	funcion = nodo.func
	if isinstance(funcion, ast.Name):
		return funcion.id
	if isinstance(funcion, ast.Attribute):
		return funcion.attr
	return ""


class Visitante(ast.NodeVisitor):
	"""Recoge los textos de un módulo."""

	def __init__(self, ruta: str, con_plantillas: bool) -> None:
		self.ruta = ruta
		self.con_plantillas = con_plantillas
		self.textos: dict[str, list[str]] = {}
		self.no_literales: list[str] = []
		self.ignorar: set[int] = set()

	def apuntar(self, texto: str, linea: int) -> None:
		if texto and texto.strip():
			self.textos.setdefault(texto, []).append(f"{self.ruta}:{linea}")

	def _docstring(self, nodo: Any) -> None:
		cuerpo = getattr(nodo, "body", [])
		if cuerpo and isinstance(cuerpo[0], ast.Expr) and isinstance(cuerpo[0].value, ast.Constant) and isinstance(cuerpo[0].value.value, str):
			self.ignorar.add(id(cuerpo[0].value))

	def visit_Module(self, nodo: ast.Module) -> None:
		self._docstring(nodo)
		self.generic_visit(nodo)

	def visit_FunctionDef(self, nodo: ast.FunctionDef) -> None:
		self._docstring(nodo)
		self.generic_visit(nodo)

	visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]

	def visit_ClassDef(self, nodo: ast.ClassDef) -> None:
		self._docstring(nodo)
		self.generic_visit(nodo)

	def visit_Raise(self, nodo: ast.Raise) -> None:
		# Los mensajes de las excepciones de programación no se traducen; los errores para el jugador usan tr().
		for hijo in ast.walk(nodo):
			if isinstance(hijo, ast.Call) and nombre_llamada(hijo) in FUNCIONES_TR:
				self.visit(hijo)
			elif isinstance(hijo, ast.Constant):
				self.ignorar.add(id(hijo))

	def visit_Call(self, nodo: ast.Call) -> None:
		nombre = nombre_llamada(nodo)
		if nombre in FUNCIONES_TR and nodo.args:
			texto = literal(nodo.args[0])
			if texto is not None:
				self.apuntar(texto, nodo.lineno)
				for hijo in ast.walk(nodo.args[0]):
					self.ignorar.add(id(hijo))
			elif nombre == "tr":
				self.no_literales.append(f"{self.ruta}:{nodo.lineno}: {ast.unparse(nodo.args[0])[:120]}")
		elif nombre in POSICIONES and len(nodo.args) > POSICIONES[nombre]:
			texto = literal(nodo.args[POSICIONES[nombre]])
			if texto is not None and PALABRA.search(texto):
				self.apuntar(texto, nodo.lineno)
				for hijo in ast.walk(nodo.args[POSICIONES[nombre]]):
					self.ignorar.add(id(hijo))
		elif nombre in LLAMADAS_INTERNAS:
			for posicion, argumento in enumerate(list(nodo.args) + [k.value for k in nodo.keywords]):
				# El valor de respaldo de un ``get`` puede ser una frase para el jugador: «c.get("texto", "Rutas activas")».
				es_respaldo = nombre == "get" and posicion == 1 and isinstance(argumento, ast.Constant) and isinstance(argumento.value, str) \
					and argumento.value[:1].isupper() and " " in argumento.value.strip()
				if isinstance(argumento, ast.Constant) and not es_respaldo:
					self.ignorar.add(id(argumento))
				elif es_respaldo and self.con_plantillas:
					self.apuntar(argumento.value, argumento.lineno)
					self.ignorar.add(id(argumento))
		self.generic_visit(nodo)

	def visit_Tuple(self, nodo: ast.Tuple) -> None:
		# En el núcleo, los pares («Radiación», valor) llevan una etiqueta que el jugador lee.
		if self.ruta.startswith("omnigenesis/nucleo/") and len(nodo.elts) >= 2:
			primero = nodo.elts[0]
			if isinstance(primero, ast.Constant) and isinstance(primero.value, str) and ETIQUETA.fullmatch(primero.value) and id(primero) not in self.ignorar \
					and not isinstance(nodo.elts[1], ast.Constant):
				self.apuntar(primero.value, primero.lineno)
		self.generic_visit(nodo)

	def visit_JoinedStr(self, nodo: ast.JoinedStr) -> None:
		# Los trozos de una f-string no son frases completas: no se extraen.
		for hijo in ast.walk(nodo):
			self.ignorar.add(id(hijo))
		self.generic_visit(nodo)

	def visit_Constant(self, nodo: ast.Constant) -> None:
		if self.con_plantillas and isinstance(nodo.value, str) and id(nodo) not in self.ignorar and parece_frase(nodo.value):
			self.apuntar(nodo.value, nodo.lineno)


def del_codigo() -> tuple[dict[str, list[str]], list[str]]:
	"""Textos del código y lista de llamadas a ``tr`` no literales."""
	textos: dict[str, list[str]] = {}
	no_literales: list[str] = []
	archivos = [RAIZ / nombre for nombre in ARCHIVOS_SUELTOS if (RAIZ / nombre).is_file()]
	for carpeta in CARPETAS_CODIGO:
		archivos += sorted((RAIZ / carpeta).rglob("*.py"))
	for archivo in archivos:
		relativa = archivo.relative_to(RAIZ).as_posix()
		partes = relativa.split("/")
		con_plantillas = len(partes) > 1 and partes[1] in PAQUETES_CON_PLANTILLAS
		arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=relativa)
		visitante = Visitante(relativa, con_plantillas)
		visitante.visit(arbol)
		if archivo.name == "nombres_claves.py":
			# Los nombres legibles de las claves internas son todos los valores de sus tablas.
			for nodo in arbol.body:
				valor = getattr(nodo, "value", None)
				if isinstance(nodo, (ast.Assign, ast.AnnAssign)) and isinstance(valor, ast.Dict):
					for elemento in valor.values:
						if isinstance(elemento, ast.Constant) and isinstance(elemento.value, str):
							visitante.apuntar(elemento.value, elemento.lineno)
		if relativa.startswith("omnigenesis/presentacion/vistas_") or archivo.name == "hitos.py":
			# Las tablas de nombres de las pantallas (tipos de asentamiento, partidas de gasto, medios...) son nombres
			# para el jugador aunque tengan una sola palabra: se recogen todos sus valores.
			for nodo in arbol.body:
				valor = getattr(nodo, "value", None)
				destino = nodo.targets[0] if isinstance(nodo, ast.Assign) else getattr(nodo, "target", None)
				if isinstance(nodo, (ast.Assign, ast.AnnAssign)) and isinstance(valor, ast.Dict) and isinstance(destino, ast.Name) and destino.id.isupper():
					for elemento in valor.values:
						sueltos = list(elemento.elts) if isinstance(elemento, (ast.Tuple, ast.List)) else [elemento]
						for suelto in sueltos:
							if isinstance(suelto, ast.Constant) and isinstance(suelto.value, str) and PALABRA.search(suelto.value):
								visitante.apuntar(suelto.value, suelto.lineno)
		for texto, sitios in visitante.textos.items():
			textos.setdefault(texto, []).extend(sitios)
		no_literales.extend(visitante.no_literales)
	return textos, no_literales


def _recorrer(valor: Any, seccion: str, donde: str, excluidas: set[str], salida: dict[str, list[str]], clave: str = "") -> None:
	"""Recoge los textos visibles de un elemento de contenido, a cualquier profundidad."""
	if isinstance(valor, dict):
		for subclave in sorted(valor):
			_recorrer(valor[subclave], seccion, donde, excluidas, salida, subclave)
	elif isinstance(valor, list):
		for elemento in valor:
			if isinstance(elemento, (dict, list)):
				_recorrer(elemento, seccion, donde, excluidas, salida, clave)
			elif isinstance(elemento, str) and clave in ("lineas", "textos_visibles"):
				_recorrer(elemento, seccion, donde, excluidas, salida, "texto")
	elif isinstance(valor, str) and clave in CLAVES_TEXTO and clave not in excluidas and valor.strip():
		if clave == "ruta" and seccion not in ("eras", "victorias"):
			return
		salida.setdefault(valor, []).append(f"{donde}#{clave}")


def del_contenido(carpeta: Path | None = None) -> dict[str, dict[str, list[str]]]:
	"""Textos del contenido, agrupados por sección."""
	from omnigenesis.nucleo import cifrado

	base = carpeta or RAIZ / "data" / "contenido" / "base"
	por_seccion: dict[str, dict[str, list[str]]] = {}
	for archivo in cifrado.archivos_de_datos(base):
		documento = cifrado.leer_json(archivo)
		seccion = str(documento.get("seccion", ""))
		excluidas = EXCLUIR_POR_SECCION.get(seccion, set())
		salida = por_seccion.setdefault(seccion, {})
		for elemento in documento.get("elementos", []):
			_recorrer(elemento, seccion, f"contenido/{archivo.stem}/{elemento.get('id', '?')}", excluidas, salida)
	return por_seccion


def grupo_de(sitio: str) -> str:
	"""Archivo de catálogo al que pertenece un texto según dónde aparece por primera vez."""
	if sitio.startswith("contenido/"):
		return "contenido"
	if "/editor/" in sitio or sitio.startswith("editor_mods"):
		return "editor"
	if sitio.startswith("omnigenesis/config.py"):
		return "config"
	if "catalogo_sonidos" in sitio:
		return "sonidos"
	if "nombres_claves" in sitio:
		return "claves"
	if "/nucleo/" in sitio or "/servicios/" in sitio:
		return "nucleo"
	return "interfaz"


def extraer() -> tuple[dict[str, Any], list[str]]:
	"""Catálogo de origen completo: ``{grupo: {texto: [sitios]}}``."""
	codigo, no_literales = del_codigo()
	contenido = del_contenido()
	grupos: dict[str, dict[str, list[str]]] = {}
	vistos: set[str] = set()
	for texto in sorted(codigo):
		sitios = sorted(codigo[texto])
		grupos.setdefault(grupo_de(sitios[0]), {})[texto] = sitios
		vistos.add(texto)
	for seccion in sorted(contenido):
		for texto in sorted(contenido[seccion]):
			if texto in vistos:
				continue
			vistos.add(texto)
			grupos.setdefault(f"contenido_{seccion}", {})[texto] = sorted(contenido[seccion][texto])
	return {grupo: grupos[grupo] for grupo in sorted(grupos)}, sorted(no_literales)


def escribir() -> dict[str, Any]:
	"""Escribe ``origen.json`` y ``no_literales.json``."""
	origen, no_literales = extraer()
	TRADUCCION.mkdir(exist_ok=True)
	(TRADUCCION / "origen.json").write_text(json.dumps(origen, ensure_ascii=False, indent="\t", sort_keys=True) + "\n", encoding="utf-8")
	(TRADUCCION / "no_literales.json").write_text(json.dumps(no_literales, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")
	return origen


if __name__ == "__main__":
	resultado = escribir()
	total = sum(len(textos) for textos in resultado.values())
	for grupo, textos in resultado.items():
		print(f"{grupo}: {len(textos)}")
	print(f"Total: {total} textos. Llamadas a tr() no literales: {len(json.loads((TRADUCCION / 'no_literales.json').read_text(encoding='utf-8')))}")
