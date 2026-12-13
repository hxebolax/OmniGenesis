"""Genera la documentación de usuario en HTML y las listas que salen del código.

Los manuales se escriben en Markdown sencillo, uno por idioma, en ``docs/usuario/<idioma>/``.
Esta herramienta los convierte en HTML accesible (un solo ``h1``, encabezados sin saltos, tabla
de contenidos con enlaces, sin scripts) y los deja en ``data/docs/<idioma>/``, que es lo que
viaja con el juego.

Lo que depende del código no se escribe a mano: en los Markdown hay marcadores que se
sustituyen por listas generadas:

- ``{{ATAJOS}}``: atajos de serie de la interfaz nativa (``config.ATAJOS``).
- ``{{OPCIONES}}``: todas las opciones, por sección (``config.OPCIONES``).
- ``{{SONIDOS}}``: catálogo de sonidos con su archivo y su significado.
- ``{{MOMENTOS}}``: carpetas de música.
- ``{{ESQUEMAS}}``: secciones de contenido y sus campos (``datos.ESQUEMAS``).

También escribe ``docs/desarrollo/ESQUEMAS.md`` (y su versión en inglés).

Uso::

	python herramientas/generar_docs.py            # genera todo
	python herramientas/generar_docs.py --comprobar # además valida y falla si algo está mal

En inglés, los nombres que salen del código se traducen con ``docs/usuario/en/_terminos.json``
y, si existe, con el catálogo del juego; lo que no tenga traducción se deja en español.
"""

from __future__ import annotations

import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

FUENTES = RAIZ / "docs" / "usuario"
DESTINO = RAIZ / "data" / "docs"
DESARROLLO = RAIZ / "docs" / "desarrollo"
IDIOMAS = ("es", "en", "zh")

ESTILO = """body{font-family:Segoe UI,Arial,sans-serif;font-size:1.1rem;line-height:1.6;max-width:52rem;margin:1rem auto;padding:0 1rem;color:#111;background:#fff}
h1,h2,h3,h4{line-height:1.25}a{color:#0b3d91}a:focus{outline:3px solid #b35900}
table{border-collapse:collapse;margin:1rem 0}th,td{border:1px solid #444;padding:.35rem .6rem;text-align:left;vertical-align:top}
th{background:#e8e8e8}code{background:#eee;padding:0 .2rem}pre{background:#eee;padding:.6rem;overflow:auto}
@media (prefers-color-scheme:dark){body{color:#f2f2f2;background:#121212}a{color:#9cc4ff}th{background:#333}code,pre{background:#2a2a2a}th,td{border-color:#aaa}}"""

TEXTOS = {
	"es": {"contenido": "Contenido", "accion": "Acción", "atajo": "Atajo", "opcion": "Opción", "serie": "De serie", "archivo": "Archivo", "nombre": "Nombre",
		"significa": "Qué significa", "campo": "Campo", "tipo": "Tipo", "obligatorio": "Obligatorio", "si": "sí", "no": "no", "carpeta": "Carpeta", "momento": "Momento",
		"bucle": " (suena en bucle)", "vacio": "vacío"},
	"en": {"contenido": "Contents", "accion": "Action", "atajo": "Shortcut", "opcion": "Option", "serie": "Default", "archivo": "File", "nombre": "Name",
		"significa": "What it means", "campo": "Field", "tipo": "Type", "obligatorio": "Required", "si": "yes", "no": "no", "carpeta": "Folder", "momento": "Moment",
		"bucle": " (loops)", "vacio": "empty"},
	"zh": {"contenido": "目录", "accion": "操作", "atajo": "快捷键", "opcion": "选项", "serie": "默认", "archivo": "文件", "nombre": "名称",
		"significa": "含义", "campo": "字段", "tipo": "类型", "obligatorio": "必填", "si": "是", "no": "否", "carpeta": "文件夹", "momento": "时刻",
		"bucle": "（循环播放）", "vacio": "空"},
}
TECLAS = {
	"en": {"Intro": "Enter", "Espacio": "Space", "Mayús": "Shift", "RePág": "PgUp", "AvPág": "PgDn"},
	"zh": {"Intro": "回车", "Espacio": "空格", "Mayús": "Shift", "RePág": "Page Up", "AvPág": "Page Down",
		"Tabulador": "Tab", "Suprimir": "Delete", "Inicio": "Home", "Fin": "End", "Retroceso": "Backspace",
		"Flecha abajo": "下方向键", "Flecha arriba": "上方向键", "Flecha derecha": "右方向键", "Flecha izquierda": "左方向键"},
}


# --- Traducción de los términos que salen del código -------------------------------------

def cargar_terminos(idioma: str) -> dict[str, str]:
	"""Términos traducidos para un idioma: el archivo de la documentación y el catálogo del juego."""
	terminos: dict[str, str] = {}
	if idioma == "es":
		return terminos
	catalogos = sorted((RAIZ / "data" / "idiomas" / idioma / "textos").glob("*.json")) if (RAIZ / "data" / "idiomas" / idioma / "textos").is_dir() else []
	for archivo in catalogos:
		try:
			terminos.update(json.loads(archivo.read_text(encoding="utf-8")).get("textos", {}))
		except (OSError, ValueError):
			pass
	propio = FUENTES / idioma / "_terminos.json"
	if propio.is_file():
		terminos.update(json.loads(propio.read_text(encoding="utf-8")))
	return terminos


# --- Listas generadas ----------------------------------------------------------------------

def tabla(cabeceras: list[str], filas: list[list[str]]) -> str:
	"""Tabla Markdown."""
	lineas = ["| " + " | ".join(cabeceras) + " |", "|" + "---|" * len(cabeceras)]
	lineas += ["| " + " | ".join(str(celda).replace("|", "/") for celda in fila) + " |" for fila in filas]
	return "\n".join(lineas)


def lista_atajos(idioma: str, t: dict[str, str]) -> str:
	"""Atajos de serie de la interfaz nativa."""
	from omnigenesis import config

	x = TEXTOS[idioma]
	filas = []
	for _accion, (etiqueta, atajo) in config.ATAJOS.items():
		if idioma != "es":
			for origen, destino in TECLAS.get(idioma, {}).items():
				atajo = atajo.replace(origen, destino)
		filas.append([atajo, t.get(etiqueta, etiqueta)])
	return tabla([x["atajo"], x["accion"]], filas)


def lista_opciones(idioma: str, t: dict[str, str]) -> str:
	"""Todas las opciones visibles, una tabla por sección."""
	from omnigenesis import config

	x = TEXTOS[idioma]
	trozos = []
	for clave, titulo in config.SECCIONES.items():
		opciones = [o for o in config.OPCIONES if o.seccion == clave and not o.oculta and o.tipo not in (config.LISTA, config.MAPA)]
		if not opciones:
			continue
		filas = []
		for opcion in opciones:
			serie = opcion.de_serie
			if isinstance(serie, bool):
				serie = x["si"] if serie else x["no"]
			elif serie == "":
				serie = x["vacio"]
			elif opcion.opciones:
				serie = next((t.get(texto, texto) for valor, texto in opcion.opciones if valor == opcion.de_serie), serie)
			filas.append([t.get(opcion.etiqueta, opcion.etiqueta), str(serie)])
		trozos.append(f"### {t.get(titulo, titulo)}\n\n" + tabla([x["opcion"], x["serie"]], filas))
	return "\n\n".join(trozos)


def lista_sonidos(idioma: str, t: dict[str, str]) -> str:
	"""Catálogo de sonidos por grupos."""
	from omnigenesis.audio import catalogo_sonidos

	x = TEXTOS[idioma]
	trozos = []
	for clave, titulo in catalogo_sonidos.GRUPOS.items():
		filas = []
		for sonido in catalogo_sonidos.de_grupo(clave):
			descripcion = t.get(sonido.descripcion, sonido.descripcion if idioma == "es" else "")
			filas.append([f"`{sonido.id}.ogg`", t.get(sonido.nombre, sonido.nombre), (descripcion + (x["bucle"] if sonido.bucle else "")).strip()])
		trozos.append(f"### {t.get(titulo, titulo)}\n\n" + tabla([x["archivo"], x["nombre"], x["significa"]], filas))
	return "\n\n".join(trozos)


def lista_momentos(idioma: str, t: dict[str, str]) -> str:
	"""Carpetas de música, una por momento."""
	from omnigenesis.audio import musica

	return "\n".join(f"- `data/musica/{momento}/`" for momento in musica.MOMENTOS)


def lista_esquemas(idioma: str, t: dict[str, str], nivel: str = "###") -> str:
	"""Secciones de contenido con sus campos."""
	from omnigenesis.nucleo import datos

	x = TEXTOS[idioma]
	trozos = []
	for seccion, campos in datos.ESQUEMAS.items():
		filas = []
		for clave, tipo, obligatorio, extra in campos:
			detalle = tipo
			if tipo in ("ref", "refs", "mapa_ref") and extra:
				detalle += f" → {extra}"
			elif tipo == "opcion" and extra:
				detalle += ": " + ", ".join(extra)
			filas.append([f"`{clave}`", detalle, x["si"] if obligatorio else x["no"]])
		trozos.append(f"{nivel} {seccion}\n\n" + tabla([x["campo"], x["tipo"], x["obligatorio"]], filas))
	return "\n\n".join(trozos)


MARCADORES = {"ATAJOS": lista_atajos, "OPCIONES": lista_opciones, "SONIDOS": lista_sonidos, "MOMENTOS": lista_momentos, "ESQUEMAS": lista_esquemas}


def expandir(texto: str, idioma: str, terminos: dict[str, str]) -> str:
	"""Sustituye los marcadores ``{{NOMBRE}}`` por sus listas."""
	def cambiar(coincidencia: re.Match[str]) -> str:
		return MARCADORES[coincidencia.group(1)](idioma, terminos)

	return re.sub(r"\{\{(" + "|".join(MARCADORES) + r")\}\}", cambiar, texto)


# --- Markdown sencillo -> HTML ---------------------------------------------------------------

def ancla(texto: str, usadas: set[str]) -> str:
	"""Identificador estable para un encabezado."""
	base = re.sub(r"[^a-z0-9]+", "-", texto.lower().translate(str.maketrans("áéíóúüñ", "aeiouun"))).strip("-") or "seccion"
	candidata, numero = base, 2
	while candidata in usadas:
		candidata = f"{base}-{numero}"
		numero += 1
	usadas.add(candidata)
	return candidata


def en_linea(texto: str) -> str:
	"""Formato dentro de una línea: código, negrita y enlaces."""
	texto = html.escape(texto, quote=False)
	texto = re.sub(r"`([^`]+)`", r"<code>\1</code>", texto)
	texto = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", texto)
	texto = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', texto)
	return texto


def a_html(markdown: str, idioma: str) -> str:
	"""Convierte el subconjunto de Markdown que usan los manuales en un documento HTML completo."""
	lineas = markdown.replace("\r\n", "\n").split("\n")
	cuerpo: list[str] = []
	indice: list[tuple[str, str]] = []
	usadas: set[str] = set()
	titulo = ""
	i = 0
	while i < len(lineas):
		linea = lineas[i]
		if not linea.strip():
			i += 1
			continue
		encabezado = re.match(r"^(#{1,4}) (.+)$", linea)
		if encabezado:
			nivel, texto = len(encabezado.group(1)), encabezado.group(2).strip()
			if nivel == 1:
				titulo = texto
				cuerpo.append(f"<h1>{en_linea(texto)}</h1>\n<!--INDICE-->")
			else:
				identificador = ancla(texto, usadas)
				if nivel == 2:
					indice.append((identificador, texto))
				cuerpo.append(f'<h{nivel} id="{identificador}">{en_linea(texto)}</h{nivel}>')
			i += 1
		elif linea.startswith("```"):
			bloque = []
			i += 1
			while i < len(lineas) and not lineas[i].startswith("```"):
				bloque.append(lineas[i])
				i += 1
			i += 1
			cuerpo.append("<pre><code>" + html.escape("\n".join(bloque), quote=False) + "</code></pre>")
		elif linea.startswith("|"):
			filas = []
			while i < len(lineas) and lineas[i].startswith("|"):
				filas.append([celda.strip() for celda in lineas[i].strip().strip("|").split("|")])
				i += 1
			cabecera, datos_tabla = filas[0], [f for f in filas[2:]]
			tabla_html = "<table>\n<thead><tr>" + "".join(f'<th scope="col">{en_linea(c)}</th>' for c in cabecera) + "</tr></thead>\n<tbody>\n"
			tabla_html += "\n".join("<tr>" + "".join(f"<td>{en_linea(c)}</td>" for c in fila) + "</tr>" for fila in datos_tabla)
			cuerpo.append(tabla_html + "\n</tbody>\n</table>")
		elif re.match(r"^(- |\d+\. )", linea):
			ordenada = not linea.startswith("- ")
			elementos = []
			while i < len(lineas) and re.match(r"^(- |\d+\. )", lineas[i]):
				elementos.append(re.sub(r"^(- |\d+\. )", "", lineas[i]))
				i += 1
			etiqueta = "ol" if ordenada else "ul"
			cuerpo.append(f"<{etiqueta}>\n" + "\n".join(f"<li>{en_linea(e)}</li>" for e in elementos) + f"\n</{etiqueta}>")
		else:
			parrafo = []
			while i < len(lineas) and lineas[i].strip() and not re.match(r"^(#{1,4} |- |\d+\. |\||```)", lineas[i]):
				parrafo.append(lineas[i].strip())
				i += 1
			cuerpo.append("<p>" + en_linea(" ".join(parrafo)) + "</p>")
	texto_indice = ""
	if len(indice) > 2:
		texto_indice = f'<nav aria-label="{TEXTOS[idioma]["contenido"]}">\n<h2 id="indice">{TEXTOS[idioma]["contenido"]}</h2>\n<ul>\n'
		texto_indice += "\n".join(f'<li><a href="#{identificador}">{en_linea(texto)}</a></li>' for identificador, texto in indice) + "\n</ul>\n</nav>"
	contenido = "\n".join(cuerpo).replace("<!--INDICE-->", texto_indice, 1)
	return (f'<!DOCTYPE html>\n<html lang="{idioma}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
		f"<title>{html.escape(titulo)}</title>\n<style>{ESTILO}</style>\n</head>\n<body>\n<main>\n{contenido}\n</main>\n</body>\n</html>\n")


# --- Comprobación ------------------------------------------------------------------------------

class Revisor(HTMLParser):
	"""Recoge encabezados, identificadores, enlaces internos e idioma de un documento."""

	def __init__(self) -> None:
		super().__init__()
		self.niveles: list[int] = []
		self.ids: set[str] = set()
		self.enlaces: list[str] = []
		self.idioma = ""
		self.abiertas: list[str] = []
		self.errores: list[str] = []

	def handle_starttag(self, etiqueta: str, atributos: list[tuple[str, str | None]]) -> None:
		datos_etiqueta = dict(atributos)
		if etiqueta == "html":
			self.idioma = datos_etiqueta.get("lang") or ""
		if re.fullmatch(r"h[1-6]", etiqueta):
			self.niveles.append(int(etiqueta[1]))
		if datos_etiqueta.get("id"):
			self.ids.add(str(datos_etiqueta["id"]))
		if etiqueta == "a" and (datos_etiqueta.get("href") or "").startswith("#"):
			self.enlaces.append(str(datos_etiqueta["href"])[1:])
		if etiqueta == "script":
			self.errores.append("contiene un script")
		if etiqueta not in ("meta", "br", "hr", "img", "link"):
			self.abiertas.append(etiqueta)

	def handle_endtag(self, etiqueta: str) -> None:
		if not self.abiertas or self.abiertas[-1] != etiqueta:
			self.errores.append(f"etiqueta mal cerrada: {etiqueta}")
		else:
			self.abiertas.pop()


def revisar(ruta: Path) -> tuple[list[str], list[int]]:
	"""Problemas de un HTML y la lista de niveles de sus encabezados."""
	texto = ruta.read_text(encoding="utf-8")
	revisor = Revisor()
	revisor.feed(texto)
	problemas = list(revisor.errores)
	if revisor.abiertas:
		problemas.append(f"etiquetas sin cerrar: {revisor.abiertas}")
	if revisor.niveles.count(1) != 1:
		problemas.append("debe tener exactamente un h1")
	anterior = 0
	for nivel in revisor.niveles:
		if nivel > anterior + 1:
			problemas.append(f"salto de encabezado de h{anterior} a h{nivel}")
		anterior = nivel
	if revisor.idioma != ruta.parent.name:
		problemas.append(f"lang incorrecto: «{revisor.idioma}»")
	problemas += [f"enlace interno roto: #{destino}" for destino in revisor.enlaces if destino not in revisor.ids]
	if re.search(r"[A-Za-z]:\\\\?(Users|Antigravity)|/Users/", texto):
		problemas.append("contiene una ruta absoluta de un equipo")
	return problemas, revisor.niveles


def comprobar() -> list[str]:
	"""Valida todos los HTML y que cada idioma tenga los mismos encabezados en el mismo orden."""
	problemas: list[str] = []
	estructuras: dict[str, dict[str, list[int]]] = {}
	for idioma in IDIOMAS:
		for ruta in sorted((DESTINO / idioma).glob("*.html")):
			fallos, niveles = revisar(ruta)
			problemas += [f"{idioma}/{ruta.name}: {fallo}" for fallo in fallos]
			estructuras.setdefault(ruta.name, {})[idioma] = niveles
	for nombre, por_idioma in estructuras.items():
		if set(por_idioma) != set(IDIOMAS):
			problemas.append(f"{nombre}: falta en {sorted(set(IDIOMAS) - set(por_idioma))}")
		elif por_idioma["es"] != por_idioma["en"]:
			problemas.append(f"{nombre}: los encabezados no coinciden entre español ({len(por_idioma['es'])}) e inglés ({len(por_idioma['en'])})")
	for ruta in list(RAIZ.glob("*.md")) + list(RAIZ.glob("*.txt")) + list(DESARROLLO.rglob("*.md")) + list(FUENTES.rglob("*.md")):
		if re.search(r"[A-Za-z]:\\(Users|Antigravity)|/Users/", ruta.read_text(encoding="utf-8", errors="replace")):
			problemas.append(f"{ruta.relative_to(RAIZ)}: contiene una ruta absoluta de un equipo")
	return problemas


# --- Principal -----------------------------------------------------------------------------------

def generar() -> int:
	"""Genera los HTML de todos los idiomas y los ESQUEMAS.md. Devuelve cuántos archivos escribe."""
	escritos = 0
	for idioma in IDIOMAS:
		terminos = cargar_terminos(idioma)
		salida = DESTINO / idioma
		salida.mkdir(parents=True, exist_ok=True)
		for fuente in sorted((FUENTES / idioma).glob("*.md")):
			texto = expandir(fuente.read_text(encoding="utf-8"), idioma, terminos)
			(salida / f"{fuente.stem}.html").write_text(a_html(texto, idioma), encoding="utf-8", newline="\n")
			escritos += 1
		cabecera = {
			"es": "# Esquemas del contenido\n\nGenerado por `herramientas/generar_docs.py` a partir de `omnigenesis/nucleo/datos.py`. No lo edites a mano.\n\nCada archivo de contenido declara su `seccion` y una lista de `elementos`. Estos son los campos de cada sección.\n\n",
			"en": "# Content schemas\n\nGenerated by `herramientas/generar_docs.py` from `omnigenesis/nucleo/datos.py`. Do not edit by hand.\n\nEvery content file declares its `seccion` and a list of `elementos`. These are the fields of each section. Field and section names are kept in Spanish because they are the identifiers the game reads.\n\n",
		"zh": "# 内容模式\n\n由 `herramientas/generar_docs.py` 根据 `omnigenesis/nucleo/datos.py` 生成。请勿手工编辑。\n\n每个内容文件都声明其 `seccion` 与一个 `elementos` 列表。以下是各分区的字段。字段与分区名保留西班牙语，因为它们是游戏读取的标识符。\n\n",
		}[idioma]
		destino = DESARROLLO / ("ESQUEMAS.md" if idioma == "es" else f"{idioma}/ESQUEMAS.md")
		destino.parent.mkdir(parents=True, exist_ok=True)
		destino.write_text(cabecera + lista_esquemas(idioma, terminos, "##") + "\n", encoding="utf-8", newline="\n")
		escritos += 1
	return escritos


if __name__ == "__main__":
	print(f"Documentos generados: {generar()}")
	if "--comprobar" in sys.argv:
		fallos = comprobar()
		for fallo in fallos:
			print("PROBLEMA:", fallo)
		print("Comprobación:", "correcta" if not fallos else f"{len(fallos)} problemas")
		sys.exit(1 if fallos else 0)
