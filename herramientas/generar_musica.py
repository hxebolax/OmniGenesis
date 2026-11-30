"""Genera las pistas de música de serie de todos los momentos y el LEEME de la carpeta.

Uso: python herramientas/generar_musica.py [--forzar] [--pistas N]
Las pistas se llaman gen_<momento>_NN.ogg; no toca ninguna otra que haya en las carpetas.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from omnigenesis.audio import musica  # noqa: E402

LEEME = """MÚSICA DE OMNIGÉNESIS
=====================

Cada carpeta es un momento del juego: el menú, cada una de las doce eras (era_...), crisis,
guerra, paz, descubrimiento, victoria, derrota, transicion_era, tutorial, creditos,
exploracion_espacial, diplomacia, calma y tension.

CÓMO AÑADIR TU MÚSICA
  Copia tus archivos (ogg, flac, wav o mp3) dentro de la carpeta del momento que quieras.
  No hay que tocar nada más: el juego las encuentra solo y las mete en la rotación.
  Puedes poner todas las que quieras en cada carpeta.

CÓMO SUSTITUIR LA GENERADA
  Las pistas que trae el juego se llaman gen_<momento>_01.ogg, gen_<momento>_02.ogg...
  En Opciones, Sonido, Música, elige:
    Mezclar: suenan las tuyas y las generadas.
    Solo mi música: suenan solo las tuyas (si en una carpeta no hay ninguna, suena la generada).
    Solo la generada: se ignoran las tuyas.
  Si borras una pista generada puedes recuperarla con herramientas/generar_musica.py.

CONSEJOS
  Mejor pistas instrumentales que empalmen en bucle, de uno a tres minutos.
  En adjuntos/prompts_musica.md hay indicaciones listas para pedir cada pista a una IA de música.

----------------------------------------------------------------------

OMNIGENESIS MUSIC
=================

Each folder is a moment of the game: the menu, each of the twelve eras (era_...), crisis
(crisis), war (guerra), peace (paz), discovery (descubrimiento), victory (victoria), defeat
(derrota), era transition (transicion_era), tutorial, credits (creditos), space exploration
(exploracion_espacial), diplomacy (diplomacia), calm (calma) and tension.

HOW TO ADD YOUR OWN MUSIC
  Copy your files (ogg, flac, wav or mp3) into the folder of the moment you want.
  Nothing else is needed: the game finds them and adds them to the rotation.
  You can put as many as you like in each folder.

HOW TO REPLACE THE GENERATED MUSIC
  The tracks shipped with the game are named gen_<moment>_01.ogg, gen_<moment>_02.ogg...
  In Options, Sound, Music, choose:
    Mix: both yours and the generated ones play.
    Only my music: only yours play (if a folder has none, the generated one plays).
    Only generated: yours are ignored.
  If you delete a generated track you can get it back with herramientas/generar_musica.py.

TIPS
  Instrumental tracks that loop seamlessly, one to three minutes long, work best.
  adjuntos/prompts_musica.md has ready-made prompts to ask a music AI for each track.
"""


def main() -> int:
	"""Genera lo que falte (o todo con --forzar)."""
	por_momento = 2
	if "--pistas" in sys.argv:
		por_momento = int(sys.argv[sys.argv.index("--pistas") + 1])
	base = musica.carpeta()
	for momento in musica.MOMENTOS:
		(base / momento).mkdir(parents=True, exist_ok=True)
	escritas = musica.generar(por_momento=por_momento, forzar="--forzar" in sys.argv, al_avanzar=lambda ruta: print("  ", ruta.name, flush=True))
	(base / "LEEME.txt").write_text(LEEME, encoding="utf-8")
	print(f"{len(escritas)} pistas escritas en {len(musica.MOMENTOS)} momentos.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
