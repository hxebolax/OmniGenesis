"""Genera ``omnigenesis/nucleo/vocabulario.py``: las claves que los sistemas conocen.

Los campos de tipo «mapa» del contenido (``efectos``, ``atributos``, ``recompensas``,
``pesos``...) llevan claves libres que el esquema no puede validar: una clave mal escrita
carga sin error y no hace nada. Este script reúne el vocabulario real:

- las claves de modificador del contrato (``docs/desarrollo/CONTRATOS.md``), y
- todas las claves que usa el contenido de serie, campo a campo.

Con él, el juego avisa a quien hace mods de una clave desconocida y el editor las ofrece en
una lista. Una prueba comprueba que el contenido de serie no se sale del vocabulario: si se
añade una clave nueva al juego, hay que volver a ejecutar este script.

Uso: ``python herramientas/generar_vocabulario.py``
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from omnigenesis.nucleo import datos  # noqa: E402

DESTINO = RAIZ / "omnigenesis" / "nucleo" / "vocabulario.py"
CONTRATOS = RAIZ / "docs" / "desarrollo" / "CONTRATOS.md"


def claves_del_contrato() -> list[str]:
	"""Claves de modificador que fija el contrato entre sistemas."""
	texto = CONTRATOS.read_text(encoding="utf-8")
	inicio = texto.index("### Claves de modificador")
	fin = texto.index("### Sonidos de aviso")
	parrafos = [p for p in texto[inicio:fin].split("\n\n") if p.strip() and not p.startswith("#")]
	# El párrafo de la lista es el que es casi todo identificadores separados por comas.
	lista = max(parrafos, key=lambda p: p.count(","))
	return sorted(set(re.findall(r"[a-z][a-z0-9_]+", lista)))


def reunir() -> tuple[dict[tuple[str, str], list[str]], dict[tuple[str, str], str]]:
	"""Claves usadas por el contenido de serie y campos cuyas claves son identificadores de otra sección."""
	contenido = datos.cargar(con_mods=False)
	claves: dict[tuple[str, str], set[str]] = {}
	for seccion, esquema in datos.ESQUEMAS.items():
		for campo, tipo, _obligatorio, _extra in esquema:
			if tipo != "mapa":
				continue
			for elemento in contenido.de(seccion).values():
				for clave in elemento.get(campo, {}) or {}:
					claves.setdefault((seccion, campo), set()).add(str(clave))
	referencias: dict[tuple[str, str], str] = {}
	vocabulario: dict[tuple[str, str], list[str]] = {}
	for (seccion, campo), usadas in sorted(claves.items()):
		referida = next((otra for otra in sorted(datos.ESQUEMAS) if usadas and usadas <= set(contenido.de(otra))), "")
		if referida:
			referencias[(seccion, campo)] = referida
			continue
		# «recurso:hierro» -> «recurso:*»: lo que va tras los dos puntos es un identificador, no vocabulario.
		vocabulario[(seccion, campo)] = sorted({clave.split(":", 1)[0] + ":*" if ":" in clave else clave for clave in usadas})
	return vocabulario, referencias


def principal() -> None:
	"""Escribe el módulo."""
	contrato = claves_del_contrato()
	vocabulario, referencias = reunir()
	lineas = [
		'"""Vocabulario de claves que los sistemas del juego conocen.',
		"",
		"ARCHIVO GENERADO por ``herramientas/generar_vocabulario.py``: no lo edites a mano.",
		"",
		"Sirve para avisar de claves mal escritas en los mods y para que el editor las ofrezca.",
		'"""',
		"",
		"from __future__ import annotations",
		"",
		"from typing import Any",
		"",
		"# Claves de modificador del contrato: valen en cualquier campo «efectos».",
		"CONTRATO: frozenset[str] = frozenset({",
	]
	for clave in contrato:
		lineas.append(f'\t"{clave}",')
	lineas += ["})", "", "# Claves que usa el contenido de serie, por sección y campo.", "CLAVES: dict[tuple[str, str], frozenset[str]] = {"]
	for (seccion, campo), claves in vocabulario.items():
		lineas.append(f'\t("{seccion}", "{campo}"): frozenset({{')
		for clave in claves:
			lineas.append(f'\t\t"{clave}",')
		lineas.append("\t}),")
	lineas += ["}", "", "# Campos cuyas claves son identificadores de otra sección (no vocabulario): se validan como referencias.", "REFERENCIAS: dict[tuple[str, str], str] = {"]
	for (seccion, campo), referida in sorted(referencias.items()):
		lineas.append(f'\t("{seccion}", "{campo}"): "{referida}",')
	lineas += [
		"}",
		"",
		"",
		"def conocidas(seccion: str, campo: str) -> frozenset[str]:",
		'\t"""Claves válidas para un campo: las del contenido de serie y, en «efectos», las del contrato."""',
		"\tpropias = CLAVES.get((seccion, campo), frozenset())",
		'\treturn propias | CONTRATO if campo == "efectos" else propias',
		"",
		"",
		"def es_conocida(seccion: str, campo: str, clave: str) -> bool:",
		'\t"""¿Conoce algún sistema esta clave? Las de la forma «prefijo:identificador» se miran por su prefijo."""',
		"\tvalidas = conocidas(seccion, campo)",
		'\tif ":" in clave:',
		'\t\treturn clave.split(":", 1)[0] + ":*" in validas',
		"\treturn clave in validas",
		"",
		"",
		"def desconocidas(seccion: str, elemento: dict[str, Any]) -> list[tuple[str, str]]:",
		'\t"""Pares (campo, clave) de un elemento cuyas claves no conoce ningún sistema."""',
		"\tresultado: list[tuple[str, str]] = []",
		"\tfor (otra, campo), _claves in CLAVES.items():",
		"\t\tif otra != seccion or not isinstance(elemento.get(campo), dict):",
		"\t\t\tcontinue",
		"\t\tfor clave in elemento[campo]:",
		"\t\t\tif not es_conocida(seccion, campo, str(clave)):",
		"\t\t\t\tresultado.append((campo, str(clave)))",
		"\treturn resultado",
		"",
	]
	DESTINO.write_text("\n".join(lineas), encoding="utf-8", newline="\n")
	print(f"Vocabulario escrito: {len(contrato)} claves de contrato y {sum(len(c) for c in vocabulario.values())} de contenido en {len(vocabulario)} campos.")


if __name__ == "__main__":
	principal()
