"""Compilación con cx_Freeze.

No se ejecuta a mano: lo llama ``herramientas/compilar.py``, que después copia los datos,
los protege y comprueba que la carpeta sale limpia.

``replace_paths`` quita de los módulos compilados la ruta del equipo donde se compila, para
que ninguna traza de error la enseñe en el equipo de un jugador.
"""

from __future__ import annotations

import sys
from pathlib import Path

from cx_Freeze import Executable, setup

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from omnigenesis.nucleo.version import AUTOR, NOMBRE_JUEGO, VERSION  # noqa: E402

DESTINO = RAIZ / "dist" / "OmniGenesis"

opciones = {
	"build_exe": str(DESTINO),
	"packages": ["omnigenesis", "pygame", "wx", "numpy", "sounddevice", "soundfile", "accessible_output2", "sqlite3"],
	"includes": ["omnigenesis.nucleo.sistemas." + nombre for nombre in (
		"modificadores", "biologia", "ecologia", "poblacion", "economia", "infraestructura", "logistica", "tecnologia", "politica", "diplomacia",
		"exploracion", "ingenieria", "misiones", "colonizacion", "conflictos", "megaestructuras", "dominios", "crisis", "eventos", "ia",
		"automatizacion", "eras", "victoria", "estadisticas")] + ["omnigenesis.presentacion." + nombre for nombre in (
		"vistas_general", "vistas_vida", "vistas_asentamientos", "vistas_economia", "vistas_ciencia", "vistas_politica", "vistas_relaciones",
		"vistas_universo", "vistas_espacio")],
	"excludes": ["tkinter", "pytest", "ruff", "unittest", "pydoc_data", "test", "lib2to3", "distutils", "setuptools", "pip"],
	"include_msvcr": True,
	"replace_paths": [("*", "")],
	"optimize": 1,
	"silent": True,
}

# ptts (voces neuronales) es opcional: si no está instalado, el juego usa el lector de pantalla.
try:
	import ptts  # noqa: F401

	opciones["packages"].append("ptts")
except ImportError:
	pass

setup(
	name="OmniGenesis",
	version=VERSION,
	description=f"{NOMBRE_JUEGO}: simulador universal de evolución y civilizaciones",
	author=AUTOR,
	options={"build_exe": opciones},
	executables=[
		Executable(str(RAIZ / "main.py"), target_name="OmniGenesis.exe", base="gui"),
		Executable(str(RAIZ / "editor_mods.py"), target_name="EditorOmniGenesis.exe", base="gui"),
	],
)
