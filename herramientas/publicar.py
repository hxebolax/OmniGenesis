"""Publicación de una versión del juego.

Uso (desde la carpeta del proyecto):

	python herramientas/publicar.py clave               Crea, una sola vez, la clave privada de firma.
	python herramientas/publicar.py version             Empaqueta dist/OmniGenesis y escribe version.json firmado.
	python herramientas/publicar.py verificar ARCHIVO   Comprueba la firma de un manifiesto.

``version`` no sube nada: deja en ``publicacion/`` el ZIP, el ``version.json`` firmado y verificado,
las notas y un archivo con el comando ``gh release create`` listo para que lo ejecute una persona.

La clave privada vive en ``herramientas/claves/firma_ed25519.key``, que git ignora. Si se pierde,
hay que publicar una versión firmada con la antigua que ya incluya la clave pública nueva.
"""

from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
	sys.path.insert(0, str(RAIZ))

from omnigenesis.nucleo.version import REPOSITORIO, VERSION  # noqa: E402
from omnigenesis.servicios import actualizador, firma  # noqa: E402

CARPETA_CLAVES = RAIZ / "herramientas" / "claves"
ARCHIVO_CLAVE = CARPETA_CLAVES / "firma_ed25519.key"
DIST = RAIZ / "dist" / "OmniGenesis"
SALIDA = RAIZ / "publicacion"
NOVEDADES = RAIZ / "docs" / "novedades"


class ErrorPublicacion(Exception):
	"""No se puede publicar; el mensaje dice qué hay que arreglar."""


def cargar_clave(ruta: Path = ARCHIVO_CLAVE) -> bytes:
	"""Semilla privada de 32 bytes."""
	if not ruta.is_file():
		raise ErrorPublicacion(f"No existe la clave privada ({ruta.name}). Créala con: python herramientas/publicar.py clave")
	semilla = base64.b64decode(ruta.read_text(encoding="ascii").strip())
	if len(semilla) != 32:
		raise ErrorPublicacion("La clave privada no tiene el tamaño correcto.")
	return semilla


def crear_clave(ruta: Path = ARCHIVO_CLAVE) -> str:
	"""Crea la clave privada si no existe. Devuelve la clave pública en base64."""
	if ruta.exists():
		raise ErrorPublicacion("La clave privada ya existe. No se sobrescribe: borrarla dejaría a los jugadores sin poder actualizar.")
	ruta.parent.mkdir(parents=True, exist_ok=True)
	semilla = os.urandom(32)
	ruta.write_text(base64.b64encode(semilla).decode("ascii") + "\n", encoding="ascii")
	return firma.publica_de(semilla)


def comprobar_clave_publicada(semilla: bytes) -> None:
	"""La clave pública tiene que estar ya en el código: si no, ningún juego aceptaría lo firmado."""
	if firma.publica_de(semilla) not in firma.CLAVES_PUBLICAS:
		raise ErrorPublicacion("La clave pública de esta clave privada no está en omnigenesis/servicios/firma.py (CLAVES_PUBLICAS).")


def sha256_de(ruta: Path) -> str:
	"""Huella de un archivo."""
	resumen = hashlib.sha256()
	with open(ruta, "rb") as archivo:
		for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
			resumen.update(bloque)
	return resumen.hexdigest()


def crear_zip(carpeta: Path, destino: Path) -> Path:
	"""ZIP de la carpeta compilada, con rutas relativas y orden estable."""
	if not (carpeta / actualizador.EJECUTABLE).is_file():
		raise ErrorPublicacion(f"En {carpeta.name} no está {actualizador.EJECUTABLE}. Compila antes.")
	destino.parent.mkdir(parents=True, exist_ok=True)
	with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as paquete:
		for archivo in sorted(carpeta.rglob("*")):
			if archivo.is_file():
				paquete.write(archivo, archivo.relative_to(carpeta).as_posix())
	return destino


def leer_novedades(version: str, carpeta: Path = NOVEDADES) -> tuple[str, dict[str, str]]:
	"""Novedades de la versión: ``docs/novedades/<versión>_es.txt`` y un archivo por cada otro idioma."""
	principal = ""
	otras: dict[str, str] = {}
	if carpeta.is_dir():
		for archivo in sorted(carpeta.glob(f"{version}_*.txt")):
			idioma = archivo.stem.rsplit("_", 1)[1]
			texto = archivo.read_text(encoding="utf-8").strip()
			if idioma == "es":
				principal = texto
			else:
				otras[idioma] = texto
	return principal, otras


def manifiesto_de(ruta_zip: Path, version: str, semilla: bytes, novedades: str = "", novedades_por_idioma: dict[str, str] | None = None) -> dict:
	"""Manifiesto ``version.json`` firmado."""
	etiqueta = f"v{version}"
	datos = {
		"version": version, "file": ruta_zip.name, "sha256": sha256_de(ruta_zip), "size": ruta_zip.stat().st_size,
		"url": f"https://github.com/{REPOSITORIO}/releases/download/{etiqueta}/{ruta_zip.name}",
		"espejos": {}, "fecha": datetime.date.today().isoformat(), "novedades": novedades,
		"novedades_por_idioma": novedades_por_idioma or {},
	}
	return firma.firmar(datos, semilla)


def publicar_version(dist: Path = DIST, salida: Path = SALIDA, version: str = VERSION, clave: Path = ARCHIVO_CLAVE, comprobar_dist: bool = True) -> Path:
	"""Deja en ``salida`` todo lo necesario para crear la release. Devuelve la ruta de ``version.json``."""
	semilla = cargar_clave(clave)
	comprobar_clave_publicada(semilla)
	if comprobar_dist:
		import comprobar_limpio  # noqa: PLC0415 (herramienta hermana, misma carpeta)
		problemas = comprobar_limpio.comprobar(dist)
		if problemas:
			raise ErrorPublicacion("La compilación no está limpia:\n" + "\n".join(problemas))
	ruta_zip = crear_zip(dist, salida / f"OmniGenesis_v{version}.zip")
	novedades, por_idioma = leer_novedades(version)
	manifiesto = manifiesto_de(ruta_zip, version, semilla, novedades, por_idioma)
	if not firma.verificar(manifiesto):
		raise ErrorPublicacion("El manifiesto recién firmado no supera la verificación.")
	# Se valida como lo hará el juego: si esto falla, ningún jugador podría actualizar.
	actualizador.interpretar(manifiesto, "")
	ruta_manifiesto = salida / "version.json"
	ruta_manifiesto.write_text(json.dumps(manifiesto, ensure_ascii=False, indent="\t"), encoding="utf-8")
	notas = salida / "notas_github.md"
	notas.write_text(f"# OmniGénesis {version}\n\n{novedades or 'Sin notas.'}\n" + "".join(f"\n## {idioma}\n\n{texto}\n" for idioma, texto in por_idioma.items()), encoding="utf-8")
	comando = f'gh release create v{version} "{ruta_zip.name}" version.json --repo {REPOSITORIO} --title "OmniGénesis {version}" --notes-file notas_github.md\n'
	(salida / "comando_release.txt").write_text(comando, encoding="utf-8")
	return ruta_manifiesto


def main(argumentos: list[str] | None = None) -> int:
	"""Punto de entrada de la herramienta."""
	analizador = argparse.ArgumentParser(description="Publicación de versiones de OmniGénesis.")
	ordenes = analizador.add_subparsers(dest="orden", required=True)
	ordenes.add_parser("clave", help="crea la clave privada de firma (una sola vez)")
	version = ordenes.add_parser("version", help="empaqueta dist y escribe version.json firmado")
	version.add_argument("--dist", type=Path, default=DIST)
	version.add_argument("--salida", type=Path, default=SALIDA)
	verificar = ordenes.add_parser("verificar", help="comprueba la firma de un manifiesto")
	verificar.add_argument("archivo", type=Path)
	opciones = analizador.parse_args(argumentos)
	try:
		if opciones.orden == "clave":
			publica = crear_clave()
			print("Clave creada en herramientas/claves (no la subas a ningún sitio).")
			print("Añade esta clave pública a CLAVES_PUBLICAS en omnigenesis/servicios/firma.py:")
			print(publica)
		elif opciones.orden == "version":
			ruta = publicar_version(opciones.dist, opciones.salida)
			print(f"Listo: {ruta.parent.name}/{ruta.name}. El comando para crear la release está en comando_release.txt.")
		elif opciones.orden == "verificar":
			manifiesto = json.loads(opciones.archivo.read_text(encoding="utf-8"))
			valido = firma.verificar(manifiesto)
			print("Firma válida." if valido else "FIRMA NO VÁLIDA.")
			return 0 if valido else 1
	except ErrorPublicacion as error:
		print(f"Error: {error}")
		return 1
	return 0


if __name__ == "__main__":
	sys.exit(main())
