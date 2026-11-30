"""Maneja el juego compilado por su ventana nativa, como lo vería un lector de pantalla.

Sirve para las pruebas con el ejecutable real (la de actualización, por ejemplo): arranca el
juego, pulsa botones, elige elementos de lista, rellena campos y enseña el árbol de
accesibilidad (UI Automation) de sus ventanas, con el foco y la selección marcados.

Necesita ``pywinauto`` (dependencia de desarrollo) y la interfaz nativa (``--nativa``).

Uso: ``python herramientas/manejar_ventana.py <carpeta del juego> orden [args] orden [args]...``

Órdenes, que se ejecutan en fila:

- ``abrir [--nativa ...]``: arranca el ejecutable con esos argumentos.
- ``ver``: no hace nada; al final siempre se enseña el árbol de las ventanas.
- ``poner <campo> <texto>``: escribe en el cuadro de texto cuyo nombre empieza así.
- ``combo <campo> <valor>``: elige un valor en una lista desplegable.
- ``item <nombre>``: selecciona el elemento de lista cuyo nombre empieza así.
- ``boton <nombre>``: pulsa un botón.
- ``espera <segundos>``.
- ``cerrar``: cierra la ventana principal (no funciona con un diálogo abierto).
- ``vivo``: dice si el juego sigue abierto, sin enseñar el árbol.

Ejemplo: ``python herramientas/manejar_ventana.py dist/OmniGenesis abrir --nativa item "Acerca de" boton Elegir``
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PROFUNDIDAD = 7
SIN_INTERES = ("ScrollBar", "Thumb", "TitleBar")


def ventanas(ejecutable: Path) -> list[Any]:
	"""Ventanas de primer nivel del juego en marcha."""
	from pywinauto import Application

	return Application(backend="uia").connect(path=str(ejecutable), timeout=15).windows()


def volcar(control: Any, nivel: int = 0, lineas: list[str] | None = None) -> list[str]:
	"""Árbol de accesibilidad de un control: tipo, nombre, valor, foco y selección."""
	lineas = lineas if lineas is not None else []
	try:
		info = control.element_info
		tipo = info.control_type
		if tipo in SIN_INTERES:
			return lineas
		nombre = (info.name or "")[:300].replace("\r", "").replace("\n", " / ")
		valor = ""
		if tipo in ("Edit", "Document"):
			try:
				valor = " = " + (control.get_value() or "")[:2500].replace("\r", "").replace("\n", " / ")
			except Exception:
				valor = ""
		foco = " [FOCO]" if control.has_keyboard_focus() else ""
		elegido = ""
		if tipo == "ListItem":
			try:
				elegido = " [SEL]" if control.is_selected() else ""
			except Exception:
				elegido = ""
		lineas.append("  " * nivel + f"{tipo}: {nombre}{valor}{foco}{elegido}")
	except Exception as error:
		lineas.append("  " * nivel + f"?? {type(error).__name__}")
	if nivel < PROFUNDIDAD:
		try:
			for hijo in control.children():
				volcar(hijo, nivel + 1, lineas)
		except Exception:
			return lineas
	return lineas


def buscar(ejecutable: Path, nombre: str, tipo: str | None = None) -> Any:
	"""Primer control cuyo nombre empieza por ``nombre`` (y es del tipo pedido)."""
	for ventana in ventanas(ejecutable):
		for control in [ventana, *ventana.descendants()]:
			info = control.element_info
			if (info.name or "").strip().lower().startswith(nombre.lower()) and (tipo is None or info.control_type == tipo):
				return control
	raise SystemExit(f"No encuentro: {nombre}")


def principal() -> int:
	"""Ejecuta las órdenes de la línea de órdenes y enseña cómo quedan las ventanas."""
	if len(sys.argv) < 3:
		print(__doc__)
		return 2
	carpeta = Path(sys.argv[1]).resolve()
	ejecutable = carpeta / "OmniGenesis.exe"
	ordenes = sys.argv[2:]
	posicion = 0
	callado = False
	while posicion < len(ordenes):
		orden = ordenes[posicion]
		if orden == "abrir":
			extra = []
			while posicion + 1 < len(ordenes) and ordenes[posicion + 1].startswith("--"):
				extra.append(ordenes[posicion + 1])
				posicion += 1
			subprocess.Popen([str(ejecutable), *extra], cwd=str(carpeta), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
				creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
			time.sleep(10)
			posicion += 1
		elif orden == "ver":
			posicion += 1
		elif orden == "poner":
			buscar(ejecutable, ordenes[posicion + 1], "Edit").set_edit_text(ordenes[posicion + 2])
			posicion += 3
		elif orden == "combo":
			buscar(ejecutable, ordenes[posicion + 1], "ComboBox").select(ordenes[posicion + 2])
			posicion += 3
		elif orden == "item":
			buscar(ejecutable, ordenes[posicion + 1], "ListItem").select()
			posicion += 2
		elif orden == "boton":
			buscar(ejecutable, ordenes[posicion + 1], "Button").invoke()
			posicion += 2
		elif orden == "espera":
			time.sleep(float(ordenes[posicion + 1]))
			posicion += 2
		elif orden == "cerrar":
			try:
				ventanas(ejecutable)[0].close()
			except Exception as error:
				print("No se pudo cerrar:", type(error).__name__)
			posicion += 1
		elif orden == "vivo":
			try:
				print("Ventanas abiertas:", len(ventanas(ejecutable)))
			except Exception:
				print("El juego no está abierto.")
			callado = True
			posicion += 1
		else:
			raise SystemExit(f"Orden desconocida: {orden}")
		time.sleep(0.5)
	if not callado:
		time.sleep(1.5)
		try:
			for ventana in ventanas(ejecutable):
				print("=== VENTANA:", ventana.window_text())
				print("\n".join(volcar(ventana)))
		except Exception:
			print("El juego no está abierto.")
	return 0


if __name__ == "__main__":
	sys.exit(principal())
