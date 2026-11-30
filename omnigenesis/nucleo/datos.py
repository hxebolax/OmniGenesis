"""Contenido del juego: carga, mods y validación.

Todo el contenido (eras, recursos, edificios, tecnologías, rasgos...) vive en JSON, separado
del motor. Cada archivo de ``data/contenido/base`` tiene la forma::

	{"formato": 1, "seccion": "edificios", "elementos": [{"id": "granja", ...}]}

Además de ``elementos``, un archivo puede traer ``parches``: cambios parciales sobre un
elemento que ya existe (del juego o de un mod cargado antes), para no tener que copiarlo
entero::

	{"formato": 1, "seccion": "eras", "parches": [
		{"id": "antigua", "poner": {"anios_por_turno": 25},
		 "anadir": {"condiciones": [{"ruta": "...", "todas": [...]}]},
		 "fusionar": {"efectos": {"clave": 0.1}}, "quitar": {"requiere": ["algo"]}}]}

``poner`` sustituye campos; ``anadir`` agrega al final de un campo lista; ``fusionar`` añade o
cambia claves de un campo mapa; ``quitar`` retira valores de una lista o claves de un mapa.

Un **mod** es una carpeta ``data/mods/<id>/`` con un ``mod.json`` (manifiesto) y los mismos
archivos de sección dentro de ``contenido/``. Se carga encima del juego: un elemento con un
``id`` que ya existe lo sustituye y uno nuevo se añade. Los mods son declarativos: nunca se
ejecuta código suyo.

Los esquemas de ``ESQUEMAS`` son la única fuente para validar, para documentar y para que el
editor genere sus formularios.
"""

from __future__ import annotations

import copy
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import cifrado, rutas
from .version import VERSION, VERSION_FORMATO_CONTENIDO, comparar_versiones

log = logging.getLogger(__name__)

ID_VALIDO = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)?$")

# Tipos de campo: texto, largo, entero, decimal, si_no, opcion, ref, refs, mapa_ref (id -> número),
# mapa (clave libre -> número), textos (lista de textos), lista (de objetos libres), objeto.
# Cada campo: (clave, tipo, obligatorio, extra) donde extra es la sección referida o las opciones.
Campo = tuple[str, str, bool, Any]


def _c(clave: str, tipo: str, obligatorio: bool = False, extra: Any = None) -> Campo:
	"""Atajo para declarar un campo de esquema."""
	return (clave, tipo, obligatorio, extra)


_COMUNES: list[Campo] = [_c("id", "texto", True), _c("nombre", "texto", True), _c("descripcion", "largo")]

ESQUEMAS: dict[str, list[Campo]] = {
	"eras": _COMUNES + [
		_c("orden", "entero", True), _c("fase", "opcion", True, ["biologica", "social"]),
		_c("anios_por_turno", "entero", True), _c("condiciones", "lista"), _c("retroceso", "lista"),
		_c("narracion", "largo"),
	],
	"recursos": _COMUNES + [
		_c("categoria", "opcion", True, ["primario", "intermedio", "consumo", "servicio", "energia", "conocimiento", "logistica", "exotico"]),
		_c("valor_base", "decimal", True), _c("era_minima", "ref", False, "eras"), _c("perecedero", "decimal"),
		_c("almacenable", "si_no"), _c("sustituye_a", "refs", False, "recursos"), _c("unidad", "texto"),
	],
	"rasgos": _COMUNES + [
		_c("grupo", "texto", True), _c("nivel_max", "entero"), _c("coste_variacion", "decimal", True),
		_c("coste_energia", "decimal"), _c("requiere", "mapa_ref", False, "rasgos"),
		_c("incompatible", "refs", False, "rasgos"), _c("efectos", "mapa"), _c("etapa", "entero"),
		# Basta con tener uno de estos rasgos (rutas alternativas, como la mente colonial).
		_c("requiere_alguna", "mapa_ref", False, "rasgos"),
	],
	"habitats": _COMUNES + [
		_c("medio", "opcion", True, ["acuatico", "terrestre", "aereo", "subterraneo"]),
		_c("temperatura", "decimal"), _c("luz", "decimal"), _c("quimica", "decimal"), _c("humedad", "decimal"),
		_c("nutrientes", "decimal"), _c("capacidad", "decimal"), _c("estabilidad", "decimal"),
		_c("yacimientos", "mapa_ref", False, "recursos"), _c("terreno", "texto"),
		# Ambiente sonoro del hábitat (un sonido en bucle del juego o de un mod); suena cuando el jugador vive ahí.
		_c("ambiente", "texto"),
	],
	"edificios": _COMUNES + [
		_c("categoria", "texto", True), _c("era_minima", "ref", True, "eras"),
		_c("requiere_tec", "refs", False, "tecnologias"), _c("coste", "mapa_ref", False, "recursos"),
		_c("turnos", "entero", True), _c("trabajadores", "decimal"), _c("entradas", "mapa_ref", False, "recursos"),
		_c("salidas", "mapa_ref", False, "recursos"), _c("mantenimiento", "mapa_ref", False, "recursos"),
		_c("energia", "decimal"), _c("efectos", "mapa"), _c("requiere_yacimiento", "ref", False, "recursos"),
		_c("contaminacion", "decimal"), _c("medio", "texto"), _c("unico", "si_no"), _c("obsoleto_por", "ref", False, "edificios"),
	],
	"tecnologias": _COMUNES + [
		_c("era", "ref", True, "eras"), _c("rama", "texto", True), _c("tipo", "opcion", True, ["basica", "aplicada"]),
		_c("coste", "decimal", True), _c("requiere", "refs", False, "tecnologias"),
		_c("requiere_alguna", "refs", False, "tecnologias"), _c("requiere_edificio", "ref", False, "edificios"),
		_c("prototipo", "mapa_ref", False, "recursos"), _c("industria", "decimal"), _c("efectos", "mapa"),
		_c("excluye", "refs", False, "tecnologias"), _c("especulativa", "si_no"), _c("obsoleta", "refs", False, "tecnologias"),
	],
	"gobiernos": _COMUNES + [
		_c("era_minima", "ref", True, "eras"), _c("requiere_tec", "refs", False, "tecnologias"),
		_c("efectos", "mapa"), _c("sucesion", "opcion", False, ["herencia", "eleccion", "consejo", "fuerza", "consenso", "algoritmo"]),
		_c("tensiones", "mapa"), _c("periodo_electoral", "entero"),
	],
	"leyes": _COMUNES + [
		_c("ambito", "texto", True), _c("era_minima", "ref", True, "eras"), _c("requiere_tec", "refs", False, "tecnologias"),
		_c("efectos", "mapa"), _c("apoyos", "mapa"), _c("excluye", "refs", False, "leyes"), _c("coste_legitimidad", "decimal"),
	],
	"grupos": _COMUNES + [_c("era_minima", "ref", True, "eras"), _c("intereses", "mapa"), _c("peso_base", "decimal")],
	"componentes": _COMUNES + [
		_c("tipo", "opcion", True, ["casco", "propulsion", "energia", "combustible", "sensores", "comunicaciones", "soporte_vital", "carga", "proteccion", "ciencia", "armamento", "colonizacion", "habitat"]),
		_c("requiere_tec", "refs", False, "tecnologias"), _c("masa", "decimal", True), _c("volumen", "decimal"),
		_c("potencia", "decimal"), _c("calor", "decimal"), _c("coste", "mapa_ref", False, "recursos"),
		_c("tripulacion", "decimal"), _c("atributos", "mapa"), _c("fisica", "opcion", False, ["clasica", "simplificada", "ficcion"]),
	],
	"unidades": _COMUNES + [
		_c("dominio", "opcion", True, ["tierra", "mar", "aire", "espacio"]), _c("era_minima", "ref", True, "eras"),
		_c("requiere_tec", "refs", False, "tecnologias"), _c("coste", "mapa_ref", False, "recursos"),
		_c("fuerza", "decimal", True), _c("defensa", "decimal"), _c("suministro", "mapa_ref", False, "recursos"),
		_c("personal", "decimal"), _c("turnos", "entero"),
	],
	"megaestructuras": _COMUNES + [
		_c("era_minima", "ref", True, "eras"), _c("requiere_tec", "refs", False, "tecnologias"),
		_c("fases", "lista", True), _c("mantenimiento", "mapa_ref", False, "recursos"), _c("efectos", "mapa"),
		_c("riesgo", "decimal"), _c("especulativa", "si_no"), _c("ambito", "opcion", False, ["cuerpo", "sistema", "galaxia", "universo"]),
		# Sonido propio (del catálogo del juego o de la carpeta «sonidos» de un mod) que suena con sus avisos.
		_c("sonido", "texto"),
	],
	"crisis": _COMUNES + [
		_c("era_minima", "ref", True, "eras"), _c("era_maxima", "ref", False, "eras"), _c("ambito", "texto", True),
		_c("condiciones", "lista"), _c("probabilidad", "decimal"), _c("avisos", "entero"), _c("duracion", "entero"),
		_c("efectos", "mapa"), _c("respuestas", "lista"), _c("senal", "largo"), _c("fin_de_era", "si_no"),
		# Sonido de sus avisos y momento musical que suena mientras dura (carpeta de música del juego o de un mod).
		_c("sonido", "texto"), _c("musica", "texto"),
	],
	"eventos": _COMUNES + [
		_c("era_minima", "ref", False, "eras"), _c("era_maxima", "ref", False, "eras"), _c("condiciones", "lista"),
		_c("peso", "decimal"), _c("opciones", "lista"), _c("unico", "si_no"), _c("ambito", "texto"),
		_c("sonido", "texto"),
	],
	"anomalias": _COMUNES + [
		_c("era_minima", "ref", False, "eras"), _c("donde", "texto"), _c("peso", "decimal"), _c("riesgo", "decimal"),
		_c("recompensas", "mapa"), _c("falso_positivo", "decimal"), _c("estudio", "decimal"),
		_c("sonido", "texto"),
	],
	"escenarios": _COMUNES + [
		_c("era", "ref", True, "eras"), _c("semilla", "entero"), _c("ajustes", "objeto"), _c("inicio", "objeto"),
		_c("objetivos", "lista"), _c("prueba", "si_no"),
		# Frase de la sección «narracion» que presenta el escenario al empezar (si falta, se busca «intro_escenario_<id>»).
		_c("narracion", "ref", False, "narracion"),
		# Momento musical del planteamiento (suena en lugar del de la era hasta que el jugador cambia de era)
		# y sonido con el que se presenta.
		_c("musica", "texto"), _c("sonido", "texto"),
	],
	"especies": _COMUNES + [_c("rasgos", "mapa_ref", True, "rasgos"), _c("medio", "texto"), _c("tipo", "opcion", False, ["biologica", "sintetica", "exotica"])],
	"perfiles_ia": _COMUNES + [_c("pesos", "mapa", True), _c("rasgos", "textos")],
	"nombres": [_c("id", "texto", True), _c("silabas", "textos"), _c("patrones", "textos"), _c("lista", "textos")],
	"ajustes": [_c("id", "texto", True), _c("valores", "objeto", True)],
	"tutorial": _COMUNES + [_c("era", "ref", False, "eras"), _c("pasos", "lista", True)],
	"narracion": [_c("id", "texto", True), _c("texto", "largo", True), _c("voz", "texto"), _c("grupo", "texto"), _c("prioridad", "entero"), _c("una_vez", "si_no"), _c("hito", "objeto")],
	"victorias": _COMUNES + [_c("condiciones", "lista", True)],
}

SECCIONES = tuple(ESQUEMAS)


class ErrorContenido(Exception):
	"""El contenido no se puede usar; el mensaje dice dónde y por qué."""


@dataclass
class FichaMod:
	"""Manifiesto de un mod (``mod.json``)."""

	id: str
	nombre: str
	version: str = "1.0"
	autor: str = ""
	descripcion: str = ""
	requiere_juego: str = ""
	dependencias: list[str] = field(default_factory=list)
	conflictos: list[str] = field(default_factory=list)
	cargar_despues_de: list[str] = field(default_factory=list)
	carpeta: str = ""
	activo: bool = True
	errores: list[str] = field(default_factory=list)


@dataclass
class Contenido:
	"""Contenido ya fusionado. ``secciones[seccion][id]`` es un diccionario de solo lectura."""

	secciones: dict[str, dict[str, dict[str, Any]]] = field(default_factory=dict)
	mods: list[FichaMod] = field(default_factory=list)
	diagnostico: list[str] = field(default_factory=list)
	origen: dict[str, str] = field(default_factory=dict)
	# Avisos que no impiden cargar nada: claves de efectos que ningún sistema conoce, por ejemplo.
	avisos: list[str] = field(default_factory=list)
	# Parches aplicados: «seccion/id» -> orígenes que lo han retocado, en orden.
	parches: dict[str, list[str]] = field(default_factory=dict)

	def de(self, seccion: str) -> dict[str, dict[str, Any]]:
		"""Todos los elementos de una sección, por identificador."""
		return self.secciones.get(seccion, {})

	def uno(self, seccion: str, identificador: str) -> dict[str, Any]:
		"""Un elemento. Falla con un mensaje claro si no existe."""
		try:
			return self.secciones[seccion][identificador]
		except KeyError:
			raise ErrorContenido(f"No existe «{identificador}» en «{seccion}»") from None

	def ajuste(self, grupo: str, clave: str, de_serie: Any) -> Any:
		"""Número o frase ajustable desde los datos, con su valor de serie en el código."""
		valores = self.secciones.get("ajustes", {}).get(grupo, {}).get("valores", {})
		return valores.get(clave, de_serie)

	def ordenados(self, seccion: str, clave: str = "orden") -> list[dict[str, Any]]:
		"""Elementos de una sección ordenados por un campo numérico y por id."""
		return sorted(self.de(seccion).values(), key=lambda e: (e.get(clave, 0), e["id"]))

	def mods_activos(self) -> list[str]:
		"""Identificadores y versiones de los mods cargados, para apuntarlos en los guardados."""
		return [f"{m.id}@{m.version}" for m in self.mods if m.activo and not m.errores]


def leer_json(ruta: Path, exigir_protegido: bool = False) -> Any:
	"""Lee un JSON claro o protegido, con un error que dice el archivo y el motivo."""
	try:
		return cifrado.leer_json(ruta, exigir_protegido=exigir_protegido)
	except cifrado.ErrorProteccion as error:
		raise ErrorContenido(f"{ruta.name}: {error}") from error
	except OSError as error:
		raise ErrorContenido(f"No se puede leer {ruta.name}: {error}") from error
	except ValueError as error:
		raise ErrorContenido(f"{ruta.name} no es un JSON válido: {error}") from error


def _comprobar_tipo(valor: Any, tipo: str, extra: Any) -> str | None:
	"""Devuelve el problema de un valor respecto a su tipo, o ``None`` si está bien."""
	numero = isinstance(valor, (int, float)) and not isinstance(valor, bool)
	if tipo in ("texto", "largo"):
		return None if isinstance(valor, str) else "debe ser un texto"
	if tipo == "entero":
		return None if isinstance(valor, int) and not isinstance(valor, bool) else "debe ser un número entero"
	if tipo == "decimal":
		return None if numero else "debe ser un número"
	if tipo == "si_no":
		return None if isinstance(valor, bool) else "debe ser verdadero o falso"
	if tipo == "opcion":
		return None if valor in extra else f"debe ser uno de: {', '.join(extra)}"
	if tipo == "ref":
		return None if isinstance(valor, str) else "debe ser un identificador"
	if tipo in ("refs", "textos"):
		bien = isinstance(valor, list) and all(isinstance(v, str) for v in valor)
		return None if bien else "debe ser una lista de textos"
	if tipo in ("mapa_ref", "mapa"):
		if not isinstance(valor, dict):
			return "debe ser un objeto de clave y valor"
		if tipo == "mapa_ref" and not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in valor.values()):
			return "sus valores deben ser números"
		return None
	if tipo == "lista":
		return None if isinstance(valor, list) else "debe ser una lista"
	if tipo == "objeto":
		return None if isinstance(valor, dict) else "debe ser un objeto"
	return None


def validar_elemento(seccion: str, elemento: Any) -> list[str]:
	"""Problemas de forma de un elemento (tipos y campos obligatorios)."""
	if not isinstance(elemento, dict):
		return ["el elemento debe ser un objeto"]
	problemas: list[str] = []
	identificador = elemento.get("id")
	if not isinstance(identificador, str) or not ID_VALIDO.match(identificador):
		problemas.append("el «id» debe tener solo minúsculas, números y guion bajo, con un prefijo opcional «mod.»")
	for clave, tipo, obligatorio, extra in ESQUEMAS[seccion]:
		if clave not in elemento:
			if obligatorio:
				problemas.append(f"falta el campo obligatorio «{clave}»")
			continue
		problema = _comprobar_tipo(elemento[clave], tipo, extra)
		if problema:
			problemas.append(f"el campo «{clave}» {problema}")
	return problemas


def validar_referencias(contenido: Contenido) -> list[str]:
	"""Referencias a elementos que no existen, en todo el contenido fusionado."""
	problemas: list[str] = []
	for seccion, elementos in contenido.secciones.items():
		for identificador, elemento in elementos.items():
			for clave, tipo, _obligatorio, extra in ESQUEMAS.get(seccion, []):
				if clave not in elemento or tipo not in ("ref", "refs", "mapa_ref"):
					continue
				valor = elemento[clave]
				referidos = [valor] if tipo == "ref" else list(valor)
				for referido in referidos:
					if referido not in contenido.de(extra):
						problemas.append(f"{seccion}/{identificador}: «{clave}» nombra «{referido}», que no existe en «{extra}»")
	return problemas


OPERACIONES_PARCHE = ("poner", "anadir", "fusionar", "quitar")


def aplicar_parche(seccion: str, elemento: dict[str, Any], parche: dict[str, Any]) -> list[str]:
	"""Aplica un parche sobre ``elemento`` (que se modifica) y devuelve los problemas encontrados.

	Quien llama debe pasar una copia: si hay problemas, el elemento puede quedar a medias.
	"""
	problemas: list[str] = []
	campos = {clave: (tipo, extra) for clave, tipo, _obligatorio, extra in ESQUEMAS[seccion]}
	desconocidas = [clave for clave in parche if clave not in OPERACIONES_PARCHE and clave != "id"]
	if desconocidas:
		problemas.append(f"operación de parche desconocida: {', '.join(sorted(desconocidas))}")
	for operacion in OPERACIONES_PARCHE:
		cambios = parche.get(operacion, {})
		if not isinstance(cambios, dict):
			problemas.append(f"«{operacion}» debe ser un objeto de campo y valor")
			continue
		for campo, valor in cambios.items():
			if campo == "id":
				problemas.append("un parche no puede cambiar el «id»")
				continue
			if campo not in campos:
				problemas.append(f"«{operacion}»: el campo «{campo}» no existe en la sección «{seccion}»")
				continue
			tipo = campos[campo][0]
			actual = elemento.get(campo)
			if operacion == "poner":
				elemento[campo] = copy.deepcopy(valor)
			elif operacion == "anadir":
				if tipo not in ("lista", "refs", "textos") or not isinstance(valor, list):
					problemas.append(f"«anadir»: «{campo}» debe ser un campo lista y recibir una lista")
					continue
				elemento[campo] = list(actual or []) + [copy.deepcopy(v) for v in valor if tipo == "lista" or v not in (actual or [])]
			elif operacion == "fusionar":
				if tipo not in ("mapa", "mapa_ref", "objeto") or not isinstance(valor, dict):
					problemas.append(f"«fusionar»: «{campo}» debe ser un campo de clave y valor y recibir un objeto")
					continue
				elemento[campo] = {**(actual or {}), **copy.deepcopy(valor)}
			else:
				if not isinstance(valor, list):
					problemas.append(f"«quitar»: «{campo}» debe recibir una lista de valores o de claves")
					continue
				if isinstance(actual, dict):
					elemento[campo] = {clave: v for clave, v in actual.items() if clave not in valor}
				elif isinstance(actual, list):
					elemento[campo] = [v for v in actual if v not in valor]
				elif actual is not None:
					problemas.append(f"«quitar»: «{campo}» no es una lista ni un mapa")
	if not problemas:
		problemas.extend(validar_elemento(seccion, elemento))
	return problemas


def _cargar_carpeta(carpeta: Path, destino: dict[str, dict[str, dict[str, Any]]], origen: dict[str, str], nombre_origen: str,
		exigir_protegido: bool = False, parches_hechos: dict[str, list[str]] | None = None) -> list[str]:
	"""Fusiona los archivos de sección de una carpeta. Devuelve los problemas encontrados."""
	problemas: list[str] = []
	nuevos: dict[str, dict[str, dict[str, Any]]] = {}
	ya_vistos: dict[str, str] = {}
	pendientes: list[tuple[str, str, dict[str, Any]]] = []
	for archivo in cifrado.archivos_de_datos(carpeta):
		try:
			documento = leer_json(archivo, exigir_protegido)
		except ErrorContenido as error:
			problemas.append(str(error))
			continue
		seccion = documento.get("seccion") if isinstance(documento, dict) else None
		if seccion not in ESQUEMAS:
			problemas.append(f"{archivo.name}: sección desconocida «{seccion}»")
			continue
		if documento.get("formato", 1) > VERSION_FORMATO_CONTENIDO:
			problemas.append(f"{archivo.name}: está hecho para un formato de contenido más nuevo")
			continue
		vistos: set[str] = set()
		for elemento in documento.get("elementos", []):
			fallos = validar_elemento(seccion, elemento)
			identificador = elemento.get("id", "?") if isinstance(elemento, dict) else "?"
			if identificador in vistos:
				fallos.append("identificador repetido en el mismo archivo")
			vistos.add(identificador)
			clave_global = f"{seccion}/{identificador}"
			if clave_global in ya_vistos and ya_vistos[clave_global] != archivo.name:
				fallos.append(f"identificador repetido: ya está en {ya_vistos[clave_global]}")
			ya_vistos[clave_global] = archivo.name
			if fallos:
				problemas.extend(f"{archivo.name}, {identificador}: {fallo}" for fallo in fallos)
				continue
			nuevos.setdefault(seccion, {})[identificador] = elemento
		parches = documento.get("parches", [])
		if not isinstance(parches, list):
			problemas.append(f"{archivo.name}: «parches» debe ser una lista")
			continue
		for parche in parches:
			if not isinstance(parche, dict) or not isinstance(parche.get("id"), str):
				problemas.append(f"{archivo.name}: cada parche debe ser un objeto con su «id»")
				continue
			pendientes.append((archivo.name, seccion, parche))
	# Los parches se aplican sobre copias, después de los elementos nuevos de esta misma carpeta.
	parcheados: dict[tuple[str, str], dict[str, Any]] = {}
	for nombre_archivo, seccion, parche in pendientes:
		identificador = parche["id"]
		clave = (seccion, identificador)
		actual = parcheados.get(clave) or nuevos.get(seccion, {}).get(identificador) or destino.get(seccion, {}).get(identificador)
		if actual is None:
			problemas.append(f"{nombre_archivo}, parche de {identificador}: no existe ningún «{identificador}» en «{seccion}» que parchear")
			continue
		copia = copy.deepcopy(actual)
		fallos = aplicar_parche(seccion, copia, parche)
		if fallos:
			problemas.extend(f"{nombre_archivo}, parche de {identificador}: {fallo}" for fallo in fallos)
			continue
		parcheados[clave] = copia
	if problemas:
		# Todo o nada: un mod con errores no deja el contenido a medias.
		return problemas
	for seccion, elementos in nuevos.items():
		for identificador, elemento in elementos.items():
			destino.setdefault(seccion, {})[identificador] = elemento
			origen[f"{seccion}/{identificador}"] = nombre_origen
	for (seccion, identificador), elemento in parcheados.items():
		destino.setdefault(seccion, {})[identificador] = elemento
		clave_origen = f"{seccion}/{identificador}"
		if clave_origen not in origen or (seccion in nuevos and identificador in nuevos[seccion]):
			origen[clave_origen] = nombre_origen
		if parches_hechos is not None:
			parches_hechos.setdefault(clave_origen, []).append(nombre_origen)
	return problemas


def leer_ficha_mod(carpeta: Path) -> FichaMod:
	"""Lee el manifiesto de un mod. Los errores quedan apuntados en la propia ficha."""
	ficha = FichaMod(id=carpeta.name, nombre=carpeta.name, carpeta=str(carpeta))
	try:
		datos_mod = leer_json(carpeta / "mod.json", cifrado.COMPILADO)
	except ErrorContenido as error:
		ficha.errores.append(str(error))
		return ficha
	if not isinstance(datos_mod, dict):
		ficha.errores.append("mod.json debe ser un objeto")
		return ficha
	ficha.id = str(datos_mod.get("id", carpeta.name))
	ficha.nombre = str(datos_mod.get("nombre", ficha.id))
	ficha.version = str(datos_mod.get("version", "1.0"))
	ficha.autor = str(datos_mod.get("autor", ""))
	ficha.descripcion = str(datos_mod.get("descripcion", ""))
	ficha.requiere_juego = str(datos_mod.get("requiere_juego", ""))
	for clave in ("dependencias", "conflictos", "cargar_despues_de"):
		valor = datos_mod.get(clave, [])
		if isinstance(valor, list):
			setattr(ficha, clave, [str(v) for v in valor])
		else:
			ficha.errores.append(f"«{clave}» debe ser una lista")
	if not re.match(r"^[a-z0-9_]+$", ficha.id):
		ficha.errores.append("el «id» del mod debe tener solo minúsculas, números y guion bajo")
	if ficha.requiere_juego and comparar_versiones(VERSION, ficha.requiere_juego) < 0:
		ficha.errores.append(f"necesita la versión {ficha.requiere_juego} del juego o una posterior")
	return ficha


def listar_mods(carpeta_mods: Path | None = None, desactivados: set[str] | None = None) -> list[FichaMod]:
	"""Fichas de todos los mods instalados, estén activos o no."""
	carpeta = carpeta_mods or rutas.mods()
	fichas: list[FichaMod] = []
	if not carpeta.is_dir():
		return fichas
	for sub in sorted(carpeta.iterdir()):
		if sub.is_dir() and cifrado.variante(sub / "mod.json") is not None:
			ficha = leer_ficha_mod(sub)
			ficha.activo = ficha.id not in (desactivados or set())
			fichas.append(ficha)
	return fichas


def ordenar_mods(fichas: list[FichaMod], preferencia: list[str] | None = None) -> list[FichaMod]:
	"""Orden de carga: dependencias primero, y alfabético entre iguales para que sea estable.

	``preferencia`` es el orden que ha elegido el jugador (una lista de identificadores): se
	respeta siempre que no obligue a cargar un mod antes que otro del que depende.
	Apunta en cada ficha lo que impide cargarla: dependencia ausente, conflicto o ciclo.
	"""
	vistos: set[str] = set()
	for ficha in fichas:
		if ficha.activo and not ficha.errores:
			if ficha.id in vistos:
				# Dos carpetas con el mismo mod: solo se carga la primera.
				ficha.errores.append(f"hay otro mod instalado con el mismo identificador, «{ficha.id}»")
			vistos.add(ficha.id)
	activos = {f.id: f for f in fichas if f.activo and not f.errores}
	for ficha in list(activos.values()):
		for dependencia in ficha.dependencias:
			if dependencia not in activos:
				ficha.errores.append(f"le falta el mod «{dependencia}», del que depende")
		for conflicto in ficha.conflictos:
			if conflicto in activos:
				ficha.errores.append(f"no puede cargarse a la vez que «{conflicto}»")
	activos = {i: f for i, f in activos.items() if not f.errores}
	ordenados: list[FichaMod] = []
	puestos: set[str] = set()
	pendientes = sorted(activos)
	if preferencia:
		# Con orden elegido se coloca de uno en uno: el preferido de entre los que ya pueden cargarse.
		puesto = {identificador: lugar for lugar, identificador in enumerate(preferencia)}
		while pendientes:
			listos = [i for i in pendientes if all(p in puestos for p in activos[i].dependencias + activos[i].cargar_despues_de if p in activos)]
			if not listos:
				break
			elegido = min(listos, key=lambda i: (puesto.get(i, len(puesto)), i))
			ordenados.append(activos[elegido])
			puestos.add(elegido)
			pendientes.remove(elegido)
	while pendientes:
		avanzo = False
		for identificador in list(pendientes):
			ficha = activos[identificador]
			antes = [p for p in ficha.dependencias + ficha.cargar_despues_de if p in activos]
			if all(p in puestos for p in antes):
				ordenados.append(ficha)
				puestos.add(identificador)
				pendientes.remove(identificador)
				avanzo = True
		if not avanzo:
			for identificador in pendientes:
				activos[identificador].errores.append("forma un ciclo de dependencias con otro mod")
			break
	return ordenados


def cargar(con_mods: bool = True, carpeta_base: Path | None = None, carpeta_mods: Path | None = None,
		desactivados: set[str] | None = None, estricto: bool = False, orden: list[str] | None = None) -> Contenido:
	"""Carga el contenido de serie y, encima, los mods activos.

	Un mod con errores se rechaza entero, con su diagnóstico, y el juego sigue sin él. Con
	``estricto`` cualquier problema del contenido de serie es un error (lo usan las pruebas).
	"""
	contenido = Contenido()
	base = carpeta_base or rutas.contenido_base()
	problemas = _cargar_carpeta(base, contenido.secciones, contenido.origen, "base", parches_hechos=contenido.parches)
	if problemas:
		raise ErrorContenido("El contenido de serie tiene errores:\n" + "\n".join(problemas))
	if con_mods:
		fichas = listar_mods(carpeta_mods, desactivados)
		contenido.mods = fichas
		rotas_previas = set(validar_referencias(contenido))
		for ficha in ordenar_mods(fichas, orden):
			copia = {seccion: dict(elementos) for seccion, elementos in contenido.secciones.items()}
			copia_origen = dict(contenido.origen)
			copia_parches = {clave: list(valor) for clave, valor in contenido.parches.items()}
			# En el juego compilado solo valen los mods guardados por el editor (protegidos).
			errores = _cargar_carpeta(Path(ficha.carpeta) / "contenido", copia, copia_origen, ficha.id, cifrado.COMPILADO, copia_parches)
			if not errores:
				# Solo cuentan las referencias rotas que introduce este mod, no las que ya hubiera.
				prueba = Contenido(secciones=copia)
				errores = [problema for problema in validar_referencias(prueba) if problema not in rotas_previas]
			if errores:
				ficha.errores.extend(errores)
				continue
			contenido.secciones = copia
			contenido.origen = copia_origen
			contenido.parches = copia_parches
		for ficha in fichas:
			for error in ficha.errores:
				contenido.diagnostico.append(f"Mod «{ficha.nombre}»: {error}")
				log.warning("Mod %s rechazado: %s", ficha.id, error)
	_metas_de_escenarios(contenido)
	rotas = validar_referencias(contenido)
	if rotas and estricto:
		raise ErrorContenido("Referencias rotas en el contenido:\n" + "\n".join(rotas))
	contenido.diagnostico.extend(rotas)
	contenido.avisos.extend(avisos_de_claves(contenido))
	return contenido


def id_meta(escenario: str) -> str:
	"""Identificador de la meta propia de un escenario cuyos ``objetivos`` son condiciones."""
	prefijo, punto, resto = escenario.rpartition(".")
	return f"{prefijo}{punto}meta_{resto}"


def _metas_de_escenarios(contenido: Contenido) -> None:
	"""Convierte en una victoria propia las condiciones que un escenario propone como objetivos.

	``objetivos`` admite identificadores de victorias y también condiciones sueltas (es lo que
	escribe el editor). Con las condiciones se crea una victoria que lleva el nombre del
	escenario y el campo ``escenario``, para que solo se ofrezca en ese escenario.
	"""
	victorias = contenido.secciones.setdefault("victorias", {})
	for identificador, escenario in sorted(contenido.de("escenarios").items()):
		propias = [o for o in escenario.get("objetivos", []) if isinstance(o, dict)]
		meta = id_meta(identificador)
		if propias and meta not in victorias:
			victorias[meta] = {"id": meta, "nombre": escenario.get("nombre", identificador), "descripcion": escenario.get("descripcion", ""),
				"condiciones": propias, "escenario": identificador}
			contenido.origen[f"victorias/{meta}"] = contenido.origen.get(f"escenarios/{identificador}", "base")


def avisos_de_claves(contenido: Contenido) -> list[str]:
	"""Claves de efectos de los mods que ningún sistema conoce: cargan, pero no harían nada.

	Es un aviso, no un error: ayuda a quien hace mods a encontrar una clave mal escrita.
	Solo se miran los elementos que aporta o parchea un mod; el contenido de serie es el que
	define el vocabulario (y una prueba vigila que no se salga de él).
	"""
	from . import vocabulario

	avisos: list[str] = []
	for seccion, elementos in contenido.secciones.items():
		for identificador, elemento in elementos.items():
			clave_origen = f"{seccion}/{identificador}"
			autores = [contenido.origen.get(clave_origen, "base"), *contenido.parches.get(clave_origen, [])]
			if all(autor == "base" for autor in autores):
				continue
			for campo, clave in vocabulario.desconocidas(seccion, elemento):
				autor = next((a for a in reversed(autores) if a != "base"), "base")
				avisos.append(f"Mod «{autor}», {seccion}/{identificador}: la clave «{clave}» de «{campo}» no la usa ningún sistema del juego; revisa si está bien escrita.")
	return avisos
