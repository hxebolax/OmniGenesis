"""Protege los JSON del juego compilado (``.json`` -> ``.omd``) o los devuelve a texto para depurar.

Uso:

	python herramientas/cifrar_datos.py [carpeta_dist]               Protege los datos de la compilación.
	python herramientas/cifrar_datos.py [carpeta_dist] --descifrar   Los devuelve a JSON legible.

Solo toca los datos que el juego lee con ``cifrado.leer_json`` (``AMBITOS``): contenido, idiomas,
mods, repartos de voces y el catálogo de componentes de serie. Si otro módulo pasa a leer sus
JSON con ``cifrado`` (fichas de packs de sonidos, de música...), se añade aquí su carpeta. No toca nada de las bibliotecas (``lib/``) ni
JSON ajenos, como los del modelo de voz (``config.json``, ``tokenizer.json``), que los lee una
biblioteca externa y deben seguir siendo JSON normales.

La protección evita la edición casual y detecta archivos dañados; no es criptografía fuerte
(la clave va dentro del programa).
"""

from __future__ import annotations

import fnmatch
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
	sys.path.insert(0, str(RAIZ))

from omnigenesis.nucleo import cifrado  # noqa: E402

DIST = RAIZ / "dist" / "OmniGenesis"

# Patrones (relativos a la carpeta del juego, con «/») de lo que se protege.
AMBITOS = (
	"data/contenido/**",
	"data/idiomas/**",
	"data/mods/**",
	"data/componentes_de_serie.json",
)
# Lo que nunca se toca aunque caiga en un ámbito.
EXCLUIDOS = ("data/phonon/config.json", "data/phonon/tokenizer.json")


def _en_ambito(relativa: str) -> bool:
	"""¿Es un archivo de datos del juego? Los patrones se escriben con ``.json`` y valen para su gemelo ``.omd``."""
	if relativa.endswith(cifrado.EXT_PROTEGIDO):
		relativa = relativa[: -len(cifrado.EXT_PROTEGIDO)] + cifrado.EXT_CLARO
	if relativa in EXCLUIDOS:
		return False
	for patron in AMBITOS:
		if patron.endswith("/**"):
			if relativa.startswith(patron[:-2]):
				return True
		elif fnmatch.fnmatchcase(relativa, patron):
			return True
	return False


def candidatos(carpeta: Path, descifrar: bool = False) -> list[Path]:
	"""Archivos que hay que convertir, en orden estable."""
	extension = cifrado.EXT_PROTEGIDO if descifrar else cifrado.EXT_CLARO
	datos = carpeta / "data"
	if not datos.is_dir():
		return []
	encontrados: list[Path] = []
	for archivo in sorted(datos.rglob(f"*{extension}")):
		if archivo.is_file() and _en_ambito(archivo.relative_to(carpeta).as_posix()):
			encontrados.append(archivo)
	return encontrados


def proteger(carpeta: Path = DIST) -> tuple[int, list[str]]:
	"""Convierte cada ``.json`` del juego en ``.omd``. Devuelve (convertidos, problemas)."""
	hechos = 0
	problemas: list[str] = []
	for archivo in candidatos(carpeta):
		relativa = archivo.relative_to(carpeta).as_posix()
		try:
			dato = cifrado.leer_json(archivo)
		except (OSError, ValueError, cifrado.ErrorProteccion) as error:
			# Un JSON roto no se protege: se avisa para arreglarlo antes de publicar.
			problemas.append(f"{relativa}: no se puede leer ({error}).")
			continue
		cifrado.escribir_json(archivo, dato, protegido=True)
		hechos += 1
	return hechos, problemas


def descifrar(carpeta: Path = DIST) -> tuple[int, list[str]]:
	"""Convierte cada ``.omd`` del juego en ``.json`` legible. Devuelve (convertidos, problemas)."""
	hechos = 0
	problemas: list[str] = []
	for archivo in candidatos(carpeta, descifrar=True):
		relativa = archivo.relative_to(carpeta).as_posix()
		try:
			dato = cifrado.leer_json(archivo)
		except (OSError, ValueError, cifrado.ErrorProteccion) as error:
			problemas.append(f"{relativa}: no se puede abrir ({error}).")
			continue
		cifrado.escribir_json(archivo, dato, protegido=False)
		hechos += 1
	return hechos, problemas


def main(argumentos: list[str] | None = None) -> int:
	"""Punto de entrada."""
	lista = list(sys.argv[1:] if argumentos is None else argumentos)
	al_reves = "--descifrar" in lista
	lista = [a for a in lista if a != "--descifrar"]
	carpeta = Path(lista[0]) if lista else DIST
	if not (carpeta / "data").is_dir():
		print(f"No existe la carpeta data dentro de {carpeta.name}.")
		return 1
	hechos, problemas = descifrar(carpeta) if al_reves else proteger(carpeta)
	print(f"{'Descifrados' if al_reves else 'Protegidos'}: {hechos} archivos.")
	for problema in problemas:
		print(f"- {problema}")
	return 1 if problemas else 0


if __name__ == "__main__":
	sys.exit(main())
