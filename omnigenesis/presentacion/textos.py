"""Convierte lo que produce el núcleo en frases para el jugador, en su idioma.

El núcleo guarda plantillas en español con huecos (para que una partida guardada se pueda leer
en cualquier idioma). Aquí se traducen y se rellenan en el momento de enseñarlas.
"""

from __future__ import annotations

import re
from typing import Any

from ..nucleo import estado as E
from ..nucleo.i18n import es, numero, tr
from ..nucleo.i18n import traducido as i18n_traducido
from ..nucleo.simulacion import Resultado

PRIORIDADES = {E.CRITICO: es("Crítico"), E.IMPORTANTE: es("Importante"), E.NORMAL: es("Normal"), E.DETALLE: es("Detalle")}


# Nombres de tecla con los que se escriben los atajos (en español, que es como se guardan).
TECLAS = {"ctrl": "Ctrl", "alt": "Alt", "mayús": es("Mayús"), "intro": es("Intro"), "espacio": es("Espacio"), "supr": es("Supr"),
	"inicio": es("Inicio"), "fin": es("Fin"), "repág": es("RePág"), "avpág": es("AvPág"), "retroceso": es("Retroceso"),
	"tabulador": es("Tabulador"), "escape": es("Escape")}
# Otras formas de escribir esas teclas (sin tilde o en inglés) y a cuál equivalen.
_TECLAS_EQUIVALENTES = {"control": "ctrl", "mayus": "mayús", "mayúsculas": "mayús", "shift": "mayús", "enter": "intro", "return": "intro",
	"space": "espacio", "del": "supr", "delete": "supr", "home": "inicio", "end": "fin", "pgup": "repág", "pageup": "repág", "pgdn": "avpág",
	"pagedown": "avpág", "backspace": "retroceso", "tab": "tabulador", "esc": "escape"}


def atajo_canonico(texto: str) -> str:
	"""Atajo tal como se guarda: «ctrl+shift+r» y «Control+Mayus+R» pasan a «Ctrl+Mayús+R»."""
	partes = []
	for parte in (trozo.strip() for trozo in texto.split("+")):
		if not parte:
			continue
		clave = _TECLAS_EQUIVALENTES.get(parte.lower(), parte.lower())
		partes.append(TECLAS[clave] if clave in TECLAS else (parte.upper() if len(parte) == 1 or parte[:1].lower() == "f" and parte[1:].isdigit() else parte))
	return "+".join(partes)


def atajo_legible(texto: str) -> str:
	"""Atajo con los nombres de tecla en el idioma del jugador: «Ctrl+Mayús+R» se enseña «Ctrl+Shift+R» en inglés."""
	return "+".join(tr(TECLAS[parte.lower()]) if parte.lower() in TECLAS else parte for parte in atajo_canonico(texto).split("+") if parte)


_CLAVE_SUELTA = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")


def _nombres_de_claves() -> dict[str, str]:
	"""Tabla de nombres legibles de las claves internas (se importa tarde para no cruzar módulos al arrancar)."""
	from . import nombres_claves

	return nombres_claves.NOMBRES


_CON_CIFRA = re.compile(r"^(.+?) \(([-\d.,]+)\)$")


_CIFRA_DETRAS = re.compile(r"^(.*\D) (\d+(?:\.\d+)?)$")


def _parte_de_lista(parte: str) -> str:
	"""Traduce un elemento de una lista de nombres; «Arcilla (8.8)» conserva su cifra."""
	con_cifra = _CON_CIFRA.match(parte)
	if con_cifra and not i18n_traducido(parte):
		return f"{tr(con_cifra.group(1))} ({con_cifra.group(2)})"
	# «Electrónica 15.0», «Materia exótica 50000»: lo que falta de un recurso, con su cantidad detrás.
	suelta = _CIFRA_DETRAS.match(parte)
	if suelta and not i18n_traducido(parte):
		cantidad = float(suelta.group(2))
		return f"{tr(suelta.group(1))} {numero(cantidad, 0 if cantidad == int(cantidad) else 1)}"
	return tr(parte)


def rellenar(plantilla: str, huecos: dict[str, Any] | None) -> str:
	"""Traduce una plantilla y rellena sus huecos, formateando los números."""
	valores: dict[str, Any] = {}
	for clave, valor in (huecos or {}).items():
		if isinstance(valor, bool):
			valores[clave] = tr("sí") if valor else tr("no")
		elif isinstance(valor, float):
			valores[clave] = numero(valor, 1 if abs(valor) < 100 else 0)
		elif isinstance(valor, int):
			valores[clave] = numero(valor)
		elif isinstance(valor, str):
			# Los nombres de contenido vienen en español: se traducen si hay traducción; los propios quedan igual.
			# Una lista de nombres («Agua, Alimento») se traduce nombre a nombre.
			if _CLAVE_SUELTA.fullmatch(valor) and valor in _nombres_de_claves():
				# El núcleo a veces pasa una clave («metropolis», «enana_blanca»): se dice su nombre, en minúscula por ir dentro de una frase.
				valores[clave] = tr(_nombres_de_claves()[valor]).lower()
			else:
				valores[clave] = tr(valor) if i18n_traducido(valor) else ", ".join(_parte_de_lista(parte) for parte in valor.split(", "))
		else:
			valores[clave] = valor
	try:
		return _traducir(plantilla, valores)
	except Exception:
		return plantilla


_FRONTERA = re.compile(r"(?<=[.!?:]) (?=\S)")


def _traducir(plantilla: str, valores: dict[str, Any]) -> str:
	"""Traduce una plantilla. Si es la unión de varias frases, las traduce una a una.

	El núcleo a veces une dos plantillas («X rinde al 40 por ciento. » + «Falta Y.»): la frase
	entera no está en el catálogo, pero sus partes sí.
	"""
	from ..nucleo import i18n

	if i18n.codigo() == i18n.IDIOMA_ORIGEN or i18n.traducido(plantilla) or not _FRONTERA.search(plantilla):
		return tr(plantilla, **valores) if valores else tr(plantilla)
	trozos = _FRONTERA.split(plantilla)
	salida = []
	indice = 0
	while indice < len(trozos):
		# Se busca en el catálogo el tramo más largo de frases seguidas: una plantilla del núcleo puede traer dos
		# frases en un mismo texto, o dos puntos en medio, y estar traducida entera.
		clave, salto = trozos[indice], 1
		for fin in range(len(trozos), indice, -1):
			candidata = " ".join(trozos[indice:fin])
			con_espacio = candidata + " "
			if fin < len(trozos) and i18n.traducido(con_espacio):
				clave, salto = con_espacio, fin - indice
				break
			if i18n.traducido(candidata):
				clave, salto = candidata, fin - indice
				break
			if indice > 0 and i18n.traducido(" " + candidata):
				# La coletilla que el núcleo añade al final va en el catálogo con su espacio delante.
				clave, salto = " " + candidata, fin - indice
				break
		usados = {k: v for k, v in valores.items() if "{" + k + "}" in clave}
		salida.append((tr(clave, **usados) if usados else tr(clave)).strip())
		indice += salto
	return " ".join(salida)


def resultado(r: Resultado) -> str:
	"""Frase de respuesta a una orden."""
	return rellenar(r.mensaje, r.huecos) if r.mensaje else (tr("Hecho.") if r.ok else tr("No se puede."))


def anio(valor: int) -> str:
	"""Año del calendario del juego, legible también cuando son millones."""
	if valor < 0:
		return tr("hace {n} años", n=numero(-valor))
	return tr("año {n}", n=numero(valor))


def aviso(a: E.Aviso, con_fecha: bool = False) -> str:
	"""Frase de un aviso, con las repeticiones agrupadas."""
	texto = rellenar(a.texto, a.huecos)
	if a.repeticiones > 1:
		texto = tr("{texto} ({n} veces)", texto=texto, n=a.repeticiones)
	if con_fecha:
		texto = tr("Turno {turno}: {texto}", turno=a.turno, texto=texto)
	return texto


def hecho(h: E.Hecho) -> str:
	"""Línea de la cronología."""
	return tr("Turno {turno}, {anio}: {texto}", turno=h.turno, anio=anio(h.anio), texto=rellenar(h.texto, h.huecos))


def cantidad(valor: float) -> str:
	"""Cantidad de un recurso: sin decimales cuando es grande."""
	if abs(valor) >= 100:
		return numero(round(valor))
	return numero(round(valor, 1), 1)


def lista_recursos(mapa: dict[str, float], contenido: Any) -> str:
	"""«12 de madera, 4 de piedra» a partir de un mapa recurso -> cantidad."""
	if not mapa:
		return tr("nada")
	trozos = []
	for recurso, valor in mapa.items():
		trozos.append(tr("{n} de {recurso}", n=cantidad(valor), recurso=nombre(contenido, "recursos", recurso).lower()))
	return ", ".join(trozos)


# Nombres de lo que la partida cargada usaba de mods que ahora no están: identificador -> nombre guardado.
_AUSENTES: dict[str, str] = {}
# ¿Usaba la partida cargada algún mod que ahora no está? Entonces un identificador desconocido es, casi seguro, suyo.
_estado_mods = {"faltan": False}


def fijar_ausentes(nombres: dict[str, str] | None, faltan_mods: bool = False) -> None:
	"""Apunta los nombres guardados con la partida de los elementos de mods que ya no están cargados."""
	_AUSENTES.clear()
	_AUSENTES.update(nombres or {})
	_estado_mods["faltan"] = bool(faltan_mods)


def nombre_ausente(identificador: str) -> str:
	"""Nombre de un elemento de un mod que falta, dicho de forma que se entienda; cadena vacía si no se conoce."""
	guardado = _AUSENTES.get(str(identificador))
	return tr("{nombre} (de un mod que no está activo)", nombre=tr(guardado)) if guardado else ""


def nombre(contenido: Any, seccion: str, identificador: str) -> str:
	"""Nombre traducido de un elemento de contenido. Lo que no existe se dice con su nombre guardado o con una frase clara."""
	elemento = contenido.de(seccion).get(identificador)
	if elemento:
		return tr(elemento["nombre"])
	if not identificador:
		return ""
	ausente = nombre_ausente(identificador)
	if ausente:
		return ausente
	if _estado_mods["faltan"] and str(identificador) not in _nombres_de_claves():
		return tr("algo de un mod que no está activo")
	return clave_legible(str(identificador))


def descripcion(contenido: Any, seccion: str, identificador: str) -> str:
	"""Descripción traducida de un elemento de contenido."""
	elemento = contenido.de(seccion).get(identificador)
	return tr(elemento.get("descripcion", "")) if elemento and elemento.get("descripcion") else ""


def fraccion(valor: float) -> str:
	"""Un valor entre 0 y 1 dicho como porcentaje."""
	return tr("{n} por ciento", n=numero(round(valor * 100)))


def frases(pares: Any) -> str:
	"""Une en párrafos una lista de frases ``(plantilla, huecos)`` del núcleo, ya traducidas."""
	return "\n".join(rellenar(plantilla, huecos) for plantilla, huecos in pares if plantilla)


def si_no(valor: Any) -> str:
	"""«sí» o «no»."""
	return tr("sí") if valor else tr("no")


def opciones_recursos(contenido: Any, ids: Any) -> list[tuple[str, str]]:
	"""Opciones de formulario ``(id, nombre traducido)`` para una lista de recursos, por orden alfabético."""
	return sorted(((i, nombre(contenido, "recursos", i)) for i in ids), key=lambda par: par[1].lower())


def clave_legible(clave: str) -> str:
	"""Nombre legible y traducido de una clave interna (``produccion_agricultura`` -> «Producción agrícola»)."""
	from . import nombres_claves

	return nombres_claves.legible(clave)


def efectos(mapa: dict[str, Any]) -> str:
	"""Lista de efectos «clave: valor» en una frase."""
	if not mapa:
		return tr("ninguno")
	return ", ".join(f"{clave_legible(clave)} {valor:+g}" if isinstance(valor, (int, float)) else f"{clave_legible(clave)} {valor}" for clave, valor in sorted(mapa.items()))
