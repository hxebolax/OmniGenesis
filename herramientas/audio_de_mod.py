"""Genera el audio que un mod lleva dentro de su carpeta: sonidos, música y voces.

Un mod no necesita grabar nada para sonar:

- **Sonidos**: ``sonidos/recetas.json`` describe cada sonido (ver ``omnigenesis/audio/recetas.py``)
  y aquí se sintetizan a ``sonidos/<id>.ogg``.
- **Música**: ``musica/estilos.json`` describe cada momento musical con los mismos campos que los
  estilos del juego (tempo, escala, tónica, progresión, capas, percusión, timbres, segundos) y
  cuántas pistas quiere; aquí se componen a ``musica/<momento>/gen_<momento>_NN.ogg``.
- **Voces**: las frases de su sección ``narracion`` se generan con el motor de voz del juego a
  ``voces/<idioma>/<id>.ogg`` (delega en ``generar_voces.py --mod``).

Todo es reproducible (semillas) y reanudable: no rehace lo que ya existe salvo con ``--forzar``.
Cualquier archivo de audio que el autor ponga a mano con otro nombre se respeta.

Uso: ``python herramientas/audio_de_mod.py <id del mod o carpeta> [sonidos] [musica] [voces] [--forzar]``
(sin decir qué, hace las tres cosas).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import numpy as np  # noqa: E402

from omnigenesis.audio import recetas, sintesis, sintesis_musica  # noqa: E402
from omnigenesis.nucleo import rutas  # noqa: E402

ARCHIVO_RECETAS = "recetas.json"
ARCHIVO_ESTILOS = "estilos.json"


def carpeta_de(mod: str) -> Path:
	"""Carpeta de un mod a partir de su id o de una ruta."""
	directa = Path(mod)
	if directa.is_dir() and (directa / "mod.json").exists():
		return directa
	return rutas.mods() / mod


def generar_sonidos(carpeta: Path, forzar: bool = False) -> int:
	"""Sintetiza los sonidos de ``sonidos/recetas.json``. Devuelve cuántos ha escrito."""
	archivo = carpeta / "sonidos" / ARCHIVO_RECETAS
	if not archivo.is_file():
		return 0
	documento = json.loads(archivo.read_text(encoding="utf-8"))
	escritos = 0
	for receta in documento.get("recetas", []):
		problemas = recetas.validar(receta)
		if problemas:
			raise SystemExit("Receta de sonido inválida: " + "; ".join(problemas))
		destino = carpeta / "sonidos" / f"{receta['id']}.ogg"
		if destino.is_file() and not forzar:
			continue
		sintesis.escribir_ogg(destino, recetas.sintetizar(receta))
		escritos += 1
	return escritos


def generar_musica(carpeta: Path, forzar: bool = False) -> int:
	"""Compone las pistas de ``musica/estilos.json``. Devuelve cuántas ha escrito."""
	archivo = carpeta / "musica" / ARCHIVO_ESTILOS
	if not archivo.is_file():
		return 0
	documento = json.loads(archivo.read_text(encoding="utf-8"))
	escritas = 0
	for momento, datos in sorted(documento.get("momentos", {}).items()):
		campos = {clave: valor for clave, valor in datos.items() if clave != "pistas"}
		estilo = sintesis_musica.Estilo(**campos)
		for numero in range(1, int(datos.get("pistas", 1)) + 1):
			destino = carpeta / "musica" / momento / f"gen_{momento}_{numero:02d}.ogg"
			if destino.is_file() and not forzar:
				continue
			pista = sintesis_musica.componer(momento, numero, estilo)
			sintesis.escribir_ogg(destino, np.asarray(pista), calidad=0.3)
			escritas += 1
			print(f"  musica/{momento}/{destino.name}  {len(pista) / sintesis_musica.SR:.0f} s", flush=True)
	return escritas


def principal() -> int:
	"""Punto de entrada."""
	argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
	if not argumentos:
		print(__doc__)
		return 1
	carpeta = carpeta_de(argumentos[0])
	if not carpeta.is_dir():
		print(f"No existe el mod: {argumentos[0]}")
		return 1
	que = set(argumentos[1:]) or {"sonidos", "musica", "voces"}
	forzar = "--forzar" in sys.argv
	if "sonidos" in que:
		print(f"Sonidos sintetizados: {generar_sonidos(carpeta, forzar)}")
	if "musica" in que:
		print(f"Pistas compuestas: {generar_musica(carpeta, forzar)}")
	if "voces" in que:
		orden = [sys.executable, str(RAIZ / "herramientas" / "generar_voces.py"), "--mod", str(carpeta)] + (["--forzar"] if forzar else [])
		return subprocess.run(orden, cwd=RAIZ, check=False).returncode
	return 0


if __name__ == "__main__":
	sys.exit(principal())
