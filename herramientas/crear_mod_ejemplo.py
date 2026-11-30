"""Crea los mods de ejemplo que acompañan al juego.

Uso:

	python herramientas/crear_mod_ejemplo.py [carpeta_de_mods]

Escribe en ``data/mods`` (o en la carpeta indicada) dos mods declarativos, con su traducción al
inglés, que sirven de plantilla para quien quiera hacer el suyo:

- ``ejemplo_leyes``: añade leyes nuevas.
- ``ejemplo_escenario``: añade un escenario y una lista de nombres, y depende del anterior
  para enseñar cómo se declaran las dependencias.

Los identificadores llevan el prefijo del mod (``ejemplo_leyes.descanso_semanal``) para no chocar
con el juego ni con otros mods. Los textos van en español; la traducción es por texto de origen.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
	sys.path.insert(0, str(RAIZ))

MODS = RAIZ / "data" / "mods"

LEYES: list[dict[str, Any]] = [
	{
		"id": "ejemplo_leyes.descanso_semanal", "nombre": "Descanso semanal",
		"descripcion": "Un día de cada siete no se trabaja. La gente vive mejor, pero se produce algo menos.",
		"ambito": "trabajo", "era_minima": "antigua",
		"efectos": {"bienestar": 0.06, "salud": 0.02, "produccion_industria": -0.04, "produccion_extraccion": -0.03},
		"apoyos": {"trabajadores": 0.3, "campesinos": 0.2, "artesanos": 0.1, "industriales": -0.3, "mercaderes": -0.1},
		"coste_legitimidad": 0.02,
	},
	{
		"id": "ejemplo_leyes.bosques_comunales", "nombre": "Bosques comunales",
		"descripcion": "Los bosques son de todos y se talan con turnos. Menos madera hoy, bosques sanos mañana.",
		"ambito": "ecologia", "era_minima": "primitiva",
		"efectos": {"restauracion": 0.10, "contaminacion": -0.05, "produccion_extraccion": -0.05, "estabilidad": 0.02},
		"apoyos": {"ancianos": 0.2, "campesinos": 0.2, "ecologistas": 0.4, "industriales": -0.3},
		"excluye": ["ejemplo_leyes.tala_libre"], "coste_legitimidad": 0.01,
	},
	{
		"id": "ejemplo_leyes.tala_libre", "nombre": "Tala libre",
		"descripcion": "Cualquiera puede talar donde quiera. Mucha madera ahora y bosques que se agotan.",
		"ambito": "ecologia", "era_minima": "primitiva",
		"efectos": {"produccion_extraccion": 0.08, "contaminacion": 0.04, "restauracion": -0.10},
		"apoyos": {"artesanos": 0.2, "industriales": 0.3, "mercaderes": 0.1, "ecologistas": -0.5, "ancianos": -0.1},
		"excluye": ["ejemplo_leyes.bosques_comunales"], "coste_legitimidad": 0.01,
	},
	{
		"id": "ejemplo_leyes.escuelas_itinerantes", "nombre": "Escuelas itinerantes",
		"descripcion": "Maestros que viajan de asentamiento en asentamiento. Enseñan a más gente con pocos medios.",
		"ambito": "educacion", "era_minima": "antigua",
		"efectos": {"educacion": 0.08, "adopcion": 0.05, "mantenimiento": 0.03},
		"apoyos": {"intelectuales": 0.4, "campesinos": 0.1, "sacerdotes": -0.2, "nobleza": -0.1},
		"coste_legitimidad": 0.02,
	},
]

NOMBRES: list[dict[str, Any]] = [
	{
		"id": "ejemplo_escenario.nombres_del_delta",
		"silabas": ["na", "ru", "mel", "tho", "si", "ka", "vel", "o", "dan", "ye"],
		"patrones": ["SS", "SSS", "{s}{s} del Delta"],
		"lista": ["Melthosi", "Karuvel", "Nadanye", "Thovelka"],
	},
]

ESCENARIOS: list[dict[str, Any]] = [
	{
		"id": "ejemplo_escenario.pueblos_del_delta", "nombre": "Los pueblos del delta",
		"descripcion": "Tres aldeas en un delta fértil y un río que cada vez baja con menos agua. Un comienzo tranquilo para aprender a legislar y a cuidar la tierra.",
		"era": "antigua", "semilla": 240319,
		"ajustes": {"dificultad": "facil", "num_rivales": 2, "crisis": "pocas"},
		"inicio": {
			"asentamientos": 3, "poblacion": 2400,
			"inventario": {"alimento": 600, "agua": 400, "madera": 300, "piedra": 150, "herramientas": 40},
			"leyes": ["ejemplo_leyes.bosques_comunales"],
			"nombres": "ejemplo_escenario.nombres_del_delta",
		},
		"objetivos": [
			{"tipo": "poblacion_min", "valor": 8000},
			{"tipo": "leyes_min", "valor": 4},
			{"tipo": "contaminacion_max", "valor": 0.2},
		],
	},
]

MODS_DE_EJEMPLO: list[dict[str, Any]] = [
	{
		"manifiesto": {
			"id": "ejemplo_leyes", "nombre": "Leyes de ejemplo", "version": "1.2", "autor": "Héctor J. Benítez Corredera",
			"descripcion": "Cuatro leyes nuevas sobre trabajo, bosques y enseñanza. Sirve de plantilla para hacer tus propios mods.",
			"requiere_juego": "0.1.0", "dependencias": [], "conflictos": [], "cargar_despues_de": [],
		},
		"contenido": {"leyes": LEYES},
		"idiomas": {"en": {
			"Leyes de ejemplo": "Example laws",
			"Cuatro leyes nuevas sobre trabajo, bosques y enseñanza. Sirve de plantilla para hacer tus propios mods.": "Four new laws about work, forests and teaching. A template for making your own mods.",
			"Descanso semanal": "Weekly rest",
			"Un día de cada siete no se trabaja. La gente vive mejor, pero se produce algo menos.": "One day in seven nobody works. People live better, but a little less is produced.",
			"Bosques comunales": "Common forests",
			"Los bosques son de todos y se talan con turnos. Menos madera hoy, bosques sanos mañana.": "Forests belong to everyone and are felled by turns. Less wood today, healthy forests tomorrow.",
			"Tala libre": "Free logging",
			"Cualquiera puede talar donde quiera. Mucha madera ahora y bosques que se agotan.": "Anyone may fell wherever they like. Plenty of wood now and forests that run out.",
			"Escuelas itinerantes": "Travelling schools",
			"Maestros que viajan de asentamiento en asentamiento. Enseñan a más gente con pocos medios.": "Teachers who travel from settlement to settlement. They teach more people with few resources.",
		}},
	},
	{
		"manifiesto": {
			"id": "ejemplo_escenario", "nombre": "Escenario de ejemplo: los pueblos del delta", "version": "1.0", "autor": "Héctor J. Benítez Corredera",
			"descripcion": "Un escenario de comienzo tranquilo y una lista de nombres propia. Enseña cómo depender de otro mod.",
			"requiere_juego": "0.1.0", "dependencias": ["ejemplo_leyes"], "conflictos": [], "cargar_despues_de": [],
		},
		"contenido": {"escenarios": ESCENARIOS, "nombres": NOMBRES},
		"idiomas": {"en": {
			"Escenario de ejemplo: los pueblos del delta": "Example scenario: the delta villages",
			"Un escenario de comienzo tranquilo y una lista de nombres propia. Enseña cómo depender de otro mod.": "A scenario with a calm start and its own list of names. It shows how to depend on another mod.",
			"Los pueblos del delta": "The delta villages",
			"Tres aldeas en un delta fértil y un río que cada vez baja con menos agua. Un comienzo tranquilo para aprender a legislar y a cuidar la tierra.": "Three villages on a fertile delta and a river that carries less water every year. A calm start for learning to legislate and to look after the land.",
		}},
	},
]

LEEME_ES = """MODS DE OMNIGÉNESIS

Un mod añade o cambia contenido del juego: leyes, eventos, tecnologías, edificios, especies,
escenarios, nombres, traducciones... Un mod es solo datos. El juego nunca ejecuta código de un mod.

DÓNDE ESTÁN
  Cada mod es una carpeta dentro de data\\mods. Dentro tiene:
    mod.json      Quién es: nombre, versión, autor, de qué otros mods depende.
    contenido     Lo que añade, en archivos con el mismo formato que los del juego.
    idiomas       Sus traducciones, una carpeta por idioma (en, pt...).

CÓMO SE USAN
  En el juego, Opciones, Mods: ahí se activan y se desactivan, se ve el orden de carga y, si un
  mod tiene errores, se lee por qué no se carga. Los cambios valen al reiniciar el juego.
  Para instalar un mod que te han pasado en un ZIP: Opciones, Mods, Instalar desde un archivo.
  Para descargar los publicados: menú principal, Componentes y actualizaciones, Componentes, Mods.

CÓMO SE HACEN
  Con el editor del juego (EditorOmniGenesis.exe), que es accesible con lector de pantalla,
  comprueba el mod y lo guarda en el formato que el juego admite.
  En el juego compilado los mods no se escriben a mano: se guardan con el editor.

LOS DE EJEMPLO
  ejemplo_leyes        Cuatro leyes nuevas. La plantilla más sencilla.
  ejemplo_escenario    Un escenario y una lista de nombres. Depende del anterior.

SI UN MOD FALLA
  No rompe el juego ni tus partidas: se salta y se dice el motivo en Opciones, Mods.
  Al cargar una partida guardada con otros mods, el juego te avisa de las diferencias.
"""

LEEME_EN = """OMNIGÉNESIS MODS

A mod adds or changes game content: laws, events, technologies, buildings, species, scenarios,
names, translations... A mod is data only. The game never runs code from a mod.

WHERE THEY ARE
  Each mod is a folder inside data\\mods. It contains:
    mod.json      Who it is: name, version, author, which other mods it depends on.
    contenido     What it adds, in files with the same format as the game's own.
    idiomas       Its translations, one folder per language (en, pt...).

HOW TO USE THEM
  In the game, Options, Mods: turn them on and off, see the load order and, if a mod has errors,
  read why it is not loaded. Changes take effect when the game restarts.
  To install a mod someone gave you as a ZIP: Options, Mods, Install from a file.
  To download the published ones: main menu, Components and updates, Components, Mods.

HOW TO MAKE THEM
  With the game's editor (EditorOmniGenesis.exe), which works with a screen reader, checks the
  mod and saves it in the format the game accepts.
  In the compiled game mods are not written by hand: they are saved with the editor.

THE EXAMPLES
  ejemplo_leyes        Four new laws. The simplest template.
  ejemplo_escenario    A scenario and a list of names. It depends on the previous one.

IF A MOD FAILS
  It does not break the game or your saves: it is skipped and the reason is given in Options, Mods.
  When you load a game saved with other mods, the game tells you the differences.
"""


def _escribir(ruta: Path, dato: Any) -> None:
	"""JSON legible, con tabulaciones."""
	ruta.parent.mkdir(parents=True, exist_ok=True)
	ruta.write_text(json.dumps(dato, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")


def crear(carpeta: Path = MODS) -> list[Path]:
	"""Escribe los mods de ejemplo y los LEEME. Devuelve las carpetas creadas."""
	creadas: list[Path] = []
	for mod in MODS_DE_EJEMPLO:
		destino = carpeta / mod["manifiesto"]["id"]
		_escribir(destino / "mod.json", mod["manifiesto"])
		for seccion, elementos in mod["contenido"].items():
			_escribir(destino / "contenido" / f"{seccion}.json", {"formato": 1, "seccion": seccion, "elementos": elementos})
		for idioma, textos in mod["idiomas"].items():
			_escribir(destino / "idiomas" / idioma / "textos.json", {"textos": textos})
		creadas.append(destino)
	(carpeta / "LEEME_mods.txt").write_text(LEEME_ES, encoding="utf-8", newline="\r\n")
	(carpeta / "README_mods_en.txt").write_text(LEEME_EN, encoding="utf-8", newline="\r\n")
	return creadas


def main(argumentos: list[str] | None = None) -> int:
	"""Punto de entrada."""
	lista = sys.argv[1:] if argumentos is None else argumentos
	carpeta = Path(lista[0]) if lista else MODS
	for creada in crear(carpeta):
		print(f"Mod de ejemplo escrito: {creada.name}")
	return 0


if __name__ == "__main__":
	sys.exit(main())
