"""Reúne las claves internas que el juego puede enseñar al jugador como texto.

Las claves (``produccion_agricultura``, ``en_camino``, ``pacto_defensivo``...) no son frases:
su nombre legible está en ``omnigenesis/presentacion/nombres_claves.py``. Esta herramienta
recorre el contenido y el código y dice cuáles faltan allí.

Uso: ``python herramientas/i18n/claves.py`` (lista las que faltan; código de salida 1 si hay alguna).
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RAIZ))

# Campos del contenido cuyas CLAVES de mapa se enseñan (efectos, intereses, pesos...).
MAPAS_DE_CLAVES = ("efectos", "intereses", "tensiones", "pesos", "atributos", "recompensas", "afinidad", "apoyos_claves", "efectos_parciales")
# Campos del contenido cuyo VALOR es una clave que se enseña.
VALORES_CLAVE = ("categoria", "rama", "tipo", "ambito", "medio", "dominio", "grupo", "sucesion", "fisica", "terreno", "donde", "fase", "atributo", "clave", "op")
# Constantes de módulo (listas, tuplas o diccionarios) cuyos elementos o claves se enseñan.
CONSTANTES = {
	"omnigenesis/nucleo/estado.py": ("ORDEN_TEC",),
	"omnigenesis/nucleo/sistemas/ingenieria.py": ("MARCAS", "PROPOSITOS", "TIPOS_COMPONENTE"),
	"omnigenesis/nucleo/sistemas/misiones.py": ("TIPOS",),
	"omnigenesis/nucleo/sistemas/diplomacia.py": ("TIPOS",),
	"omnigenesis/nucleo/sistemas/automatizacion.py": ("AMBITOS", "OBJETIVOS", "PERMISOS"),
	"omnigenesis/nucleo/sistemas/politica.py": ("INDICADORES",),
	"omnigenesis/nucleo/sistemas/dominios.py": ("POLITICAS", "CAMINOS"),
	"omnigenesis/nucleo/sistemas/biologia.py": ("FUENTES",),
	"omnigenesis/nucleo/universo.py": ("RENOVABLES",),
	"omnigenesis/nucleo/creacion.py": ("DIFICULTADES",),
}
# Valores que aparecen en esos campos pero son nombres técnicos de operaciones o de condiciones, no texto para el jugador.
CLAVES_TECNICAS = {"op", "clave", "atributo", "cantidad", "factor", "valor", "delta", "turnos", "motivo", "todos", "con", "tec", "rama", "grupo", "nombre",
	"recurso", "bandera", "temporal", "dano", "tec_progreso", "opinion_grupo", "relacion", "hecho", "poblacion", "tesoro", "edificios", "habitat",
	"asentamiento", "crisis", "ruta"}

# Funciones cuyo primer argumento literal es una categoría de aviso o un tipo de hecho.
PRIMER_ARGUMENTO = ("contar", "hecho", "avisar")


def del_contenido() -> set[str]:
	"""Claves que salen de los datos."""
	from omnigenesis.nucleo import datos

	claves: set[str] = set()

	def recorrer(valor: Any, clave: str = "") -> None:
		if isinstance(valor, dict):
			if clave in MAPAS_DE_CLAVES:
				claves.update(str(k) for k in valor)
			for subclave, subvalor in valor.items():
				recorrer(subvalor, subclave)
		elif isinstance(valor, list):
			for elemento in valor:
				recorrer(elemento, clave)
		elif isinstance(valor, str) and clave in VALORES_CLAVE and valor and " " not in valor:
			# Los tipos de condición («poblacion_min», «en_paz») no se enseñan: cada condición trae su propia frase.
			if not valor.endswith(("_min", "_max")) and valor not in ("en_paz", "gobierno_formado", "azar"):
				claves.add(valor)

	contenido = datos.cargar(con_mods=False)
	for seccion, elementos in contenido.secciones.items():
		if seccion in ("ajustes", "nombres", "narracion"):
			continue
		for elemento in elementos.values():
			recorrer(elemento)
	claves.update(contenido.de("eras"))
	return claves


def _elementos(nodo: ast.AST) -> list[str]:
	"""Cadenas de una lista, tupla, conjunto o claves de un diccionario literal."""
	if isinstance(nodo, (ast.Tuple, ast.List, ast.Set)):
		return [e.value for e in nodo.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
	if isinstance(nodo, ast.Dict):
		return [k.value for k in nodo.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
	return []


def del_codigo() -> set[str]:
	"""Claves que salen del código: constantes declaradas, categorías de aviso, tipos de hecho y campos de estado."""
	claves: set[str] = set()
	for ruta, nombres in CONSTANTES.items():
		archivo = RAIZ / ruta
		if not archivo.is_file():
			continue
		for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
			destinos = []
			if isinstance(nodo, ast.Assign):
				destinos = [d.id for d in nodo.targets if isinstance(d, ast.Name)]
				valor = nodo.value
			elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name) and nodo.value is not None:
				destinos = [nodo.target.id]
				valor = nodo.value
			if any(d in nombres for d in destinos):
				claves.update(_elementos(valor))
	for archivo in sorted((RAIZ / "omnigenesis" / "nucleo").rglob("*.py")):
		for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
			if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.func.attr in PRIMER_ARGUMENTO and nodo.args:
				primero = nodo.args[0]
				if isinstance(primero, ast.Constant) and isinstance(primero.value, str):
					claves.add(primero.value)
				# En ``contar`` la categoría del aviso es el sexto argumento.
				if nodo.func.attr == "contar" and len(nodo.args) > 5 and isinstance(nodo.args[5], ast.Constant) and isinstance(nodo.args[5].value, str) and nodo.args[5].value:
					claves.add(nodo.args[5].value)
	return claves


def todas() -> set[str]:
	"""Todas las claves que pueden llegar a enseñarse."""
	return {c for c in del_contenido() | del_codigo() if c}


def faltan() -> list[str]:
	"""Claves sin nombre legible."""
	from omnigenesis.presentacion import nombres_claves

	return sorted(c for c in todas() if c not in nombres_claves.NOMBRES)


if __name__ == "__main__":
	pendientes = faltan()
	for clave in pendientes:
		print(clave)
	print(f"{len(todas())} claves, {len(pendientes)} sin nombre legible.")
	sys.exit(1 if pendientes else 0)
