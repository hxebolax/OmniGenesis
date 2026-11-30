"""Compila el juego en ``dist/OmniGenesis`` y deja la carpeta lista para repartir.

Pasos, en orden:

1. Pruebas rápidas (se pueden saltar con ``--sin-pruebas``).
2. ``setup_cx.py build_exe`` (cx_Freeze, con los runtimes de Visual C++).
3. Copia de los datos que se distribuyen: contenido, idiomas, sonidos, música, voces grabadas,
   documentación, los mods de ejemplo y la expansión Horizontes. Nunca partidas, opciones, registros ni claves.
4. Protección de los JSON (``cifrar_datos.py``): en el juego compilado nada se edita a mano.
5. ``comprobar_limpio.py``: falla si queda algo personal o alguna ruta de este equipo.

Uso: ``python herramientas/compilar.py [--sin-pruebas] [--con-modelo-voz]``

El modelo de voz neuronal (95 MB, licencia CC BY-NC 4.0) no viaja con el juego salvo que se
pida con ``--con-modelo-voz``; se publica aparte como componente.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "dist" / "OmniGenesis"
DATOS = RAIZ / "data"
# Carpetas de data que se distribuyen tal cual.
DISTRIBUIBLES = ("contenido", "idiomas", "sonidos", "musica", "voces", "docs")
EXCLUIR = shutil.ignore_patterns("__pycache__", "*.pyc", "*.tmp", "*.bak", "*.original", "_cache*")


def ejecutar(orden: list[str], titulo: str) -> None:
	"""Ejecuta un paso y corta la compilación si falla."""
	print(f"== {titulo}")
	resultado = subprocess.run(orden, cwd=RAIZ, check=False)
	if resultado.returncode != 0:
		raise SystemExit(f"Ha fallado: {titulo}")


def copiar_datos(con_modelo: bool) -> None:
	"""Copia a ``dist`` solo lo que el juego necesita para arrancar."""
	destino = DIST / "data"
	destino.mkdir(parents=True, exist_ok=True)
	for nombre in DISTRIBUIBLES:
		origen = DATOS / nombre
		if origen.is_dir():
			shutil.copytree(origen, destino / nombre, dirs_exist_ok=True, ignore=EXCLUIR)
	phonon = DATOS / "phonon"
	if phonon.is_dir():
		patrones = ["__pycache__", "*.tmp"] + ([] if con_modelo else ["*.gguf"])
		shutil.copytree(phonon, destino / "phonon", dirs_exist_ok=True, ignore=shutil.ignore_patterns(*patrones))
	mods = DATOS / "mods"
	(destino / "mods").mkdir(exist_ok=True)
	if mods.is_dir():
		for elemento in sorted(mods.iterdir()):
			# Viajan los mods de ejemplo y la gran expansión (que empieza desactivada en las opciones de serie).
			if elemento.is_dir() and (elemento.name.startswith("ejemplo_") or elemento.name == "horizontes"):
				shutil.copytree(elemento, destino / "mods" / elemento.name, dirs_exist_ok=True, ignore=EXCLUIR)
			elif elemento.is_file() and elemento.suffix == ".txt":
				shutil.copy2(elemento, destino / "mods" / elemento.name)
	for nombre in ("LEEME.txt", "README_en.txt", "LICENSE"):
		if (RAIZ / nombre).is_file():
			shutil.copy2(RAIZ / nombre, DIST / nombre)


def principal() -> None:
	"""Compila de principio a fin."""
	python = sys.executable
	if "--sin-pruebas" not in sys.argv:
		ejecutar([python, "-m", "pytest", "pruebas", "-q", "-x", "-m", "not lenta"], "Pruebas")
	if DIST.exists():
		shutil.rmtree(DIST)
	ejecutar([python, "setup_cx.py", "build_exe"], "Compilación con cx_Freeze")
	print("== Copia de datos")
	copiar_datos("--con-modelo-voz" in sys.argv)
	# Antes de proteger: se apunta qué componentes van ya dentro (el archivo se protege con el resto).
	ejecutar([python, "herramientas/publicar_componentes.py", "de-serie", str(DIST)], "Componentes incluidos de serie")
	ejecutar([python, "herramientas/cifrar_datos.py", str(DIST)], "Protección de los datos")
	ejecutar([python, "herramientas/comprobar_limpio.py", str(DIST)], "Comprobación de que la carpeta sale limpia")
	print(f"Compilado en {DIST.relative_to(RAIZ)}")


if __name__ == "__main__":
	principal()
