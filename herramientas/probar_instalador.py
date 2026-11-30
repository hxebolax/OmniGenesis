"""Prueba real del instalador de actualizaciones (el ``.bat``) sobre un árbol de mentira.

Monta una carpeta de juego falsa con una versión «vieja», una versión «nueva» extraída y datos
del jugador; escribe el instalador con ``actualizador.escribir_instalador`` y lo ejecuta de
verdad con ``cmd.exe`` y ``robocopy``. No toca el juego ni necesita red.

Uso: ``python herramientas/probar_instalador.py bien`` o ``... fallo``

- ``bien``: todo se copia; lo del jugador y sus mods propios quedan intactos; los mods de serie
  que conserva se ponen al día y los que quitó no vuelven.
- ``fallo``: un archivo del programa no se puede sobrescribir (está abierto por otro proceso), la
  copia falla a medias y el instalador restaura la versión anterior.

Termina con código 0 si todo sale como debe. Solo funciona en Windows.
"""

from __future__ import annotations

import ctypes
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from omnigenesis.servicios import actualizador as A  # noqa: E402

VIEJO = "viejo"
NUEVO = "nuevo, y más largo"


def escribir(ruta: Path, texto: str) -> None:
	"""Crea un archivo de texto con sus carpetas."""
	ruta.parent.mkdir(parents=True, exist_ok=True)
	ruta.write_text(texto, encoding="utf-8")


def montar(base: Path) -> tuple[Path, Path]:
	"""Crea el juego falso y la versión nueva ya extraída. Devuelve (juego, nueva)."""
	app = base / "app"
	nueva = app / "data" / "actualizacion" / "nueva"
	# Un ejecutable de verdad que no hace nada visible: el instalador lo arranca al terminar.
	inofensivo = Path(r"C:\Windows\System32\whoami.exe")
	for carpeta in (app, nueva):
		carpeta.mkdir(parents=True)
		shutil.copy(inofensivo, carpeta / A.EJECUTABLE)
	for relativa in ("aaa_primero.txt", "lib/a.py", "zzz_bloqueado.dll", "data/contenido/c.json"):
		escribir(app / relativa, VIEJO)
		escribir(nueva / relativa, NUEVO)
	escribir(app / "data" / "partidas" / "mia.omni", "partida del jugador")
	escribir(app / "data" / "mods" / "serie_a" / "mod.omd", VIEJO)
	escribir(app / "data" / "mods" / "serie_a" / "sobra.omd", "archivo que la versión nueva ya no trae")
	escribir(app / "data" / "mods" / "mio" / "mod.omd", "mod del jugador")
	escribir(nueva / "data" / "mods" / "serie_a" / "mod.omd", NUEVO)
	escribir(nueva / "data" / "mods" / "serie_b" / "mod.omd", NUEVO)
	A.quitar_lo_del_jugador(nueva)
	# Aunque el paquete trajera una partida, no debe llegar nunca a la carpeta del jugador.
	escribir(nueva / "data" / "partidas" / "mia.omni", "NO DEBE LLEGAR")
	return app, nueva


def bloquear(ruta: Path) -> int:
	"""Abre un archivo dejando leerlo pero no escribirlo, como haría un antivirus o el propio programa."""
	kernel = ctypes.windll.kernel32
	kernel.CreateFileW.restype = ctypes.c_void_p
	asa = kernel.CreateFileW(str(ruta), 0x80000000, 1, None, 3, 0, None)
	if not asa or asa == ctypes.c_void_p(-1).value:
		raise OSError("No se pudo bloquear el archivo de prueba")
	return asa


def principal() -> int:
	"""Ejecuta el caso pedido y comprueba el resultado."""
	modo = sys.argv[1] if len(sys.argv) > 1 else "bien"
	if modo not in ("bien", "fallo"):
		print(__doc__)
		return 2
	base = Path(tempfile.mkdtemp(prefix="omni_instalador_"))
	fallos: list[str] = []
	try:
		app, nueva = montar(base)
		bat = A.escribir_instalador(nueva, app, pid=999999, version="9.9.9")
		asa = bloquear(app / "zzz_bloqueado.dll") if modo == "fallo" else None
		try:
			subprocess.run(["cmd.exe", "/c", str(bat)], cwd=str(bat.parent), capture_output=True, timeout=300, check=False)
			time.sleep(1)
		finally:
			if asa:
				ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(asa))
		registro = (app / "data" / "logs" / A.REGISTRO_INSTALADOR).read_text(encoding="utf-8", errors="replace")
		print(registro.strip())
		esperado = NUEVO if modo == "bien" else VIEJO

		def comprobar(condicion: bool, texto: str) -> None:
			if not condicion:
				fallos.append(texto)

		for relativa in ("aaa_primero.txt", "lib/a.py", "zzz_bloqueado.dll", "data/contenido/c.json", "data/mods/serie_a/mod.omd"):
			comprobar((app / relativa).read_text(encoding="utf-8") == esperado, f"{relativa} no ha quedado como se esperaba")
		comprobar((app / "data" / "partidas" / "mia.omni").read_text(encoding="utf-8") == "partida del jugador", "se ha tocado la partida del jugador")
		comprobar((app / "data" / "mods" / "mio" / "mod.omd").read_text(encoding="utf-8") == "mod del jugador", "se ha tocado un mod del jugador")
		comprobar(not (app / "data" / "mods" / "serie_b").exists(), "ha vuelto un mod de serie que el jugador no tenía")
		comprobar(not (app / "data" / A.MODS_DE_SERIE).exists(), "la carpeta de mods de serie se ha copiado al juego")
		comprobar((app / "data" / "mods" / "serie_a" / "sobra.omd").exists() == (modo == "fallo"), "el mod de serie no ha quedado idéntico al nuevo")
		comprobar(("TERMINADA bien" in registro) == (modo == "bien"), "el registro no dice cómo ha terminado")
		comprobar(str(base) not in registro and ":\\" not in registro, "el registro del instalador nombra carpetas del equipo")
		comprobar(not bat.exists(), "el instalador no se ha borrado a sí mismo")
		if modo == "fallo":
			comprobar("FALLO paso=copiar_nueva" in registro and "PASO restaurar" in registro, "no se ha restaurado la versión anterior")
			print(A.motivo_del_fallo(app / "data" / "logs" / A.REGISTRO_INSTALADOR))
		else:
			comprobar(not nueva.exists() and not (nueva.parent / "anterior").exists(), "no se han limpiado los temporales")
	finally:
		shutil.rmtree(base, ignore_errors=True)
	for fallo in fallos:
		print("MAL:", fallo)
	print("Resultado:", "correcto" if not fallos else "con fallos")
	return 1 if fallos else 0


if __name__ == "__main__":
	sys.exit(principal())
