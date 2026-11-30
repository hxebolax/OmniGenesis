"""Publicación de componentes descargables (idiomas, voces, guías, sonidos, música, mods, escenarios).

Cada componente se define en ``componentes_extra/<carpeta>/componente.json``::

	{
		"id": "mod-ejemplo_leyes", "tipo": "mod",
		"nombre": "Leyes de ejemplo", "nombres": {"en": "Example laws"},
		"descripcion": "...", "descripciones": {"en": "..."},
		"autor": "...", "licencia": "MIT", "requiere_juego": "0.1.0",
		"archivos": [{"origen": "../../data/mods/ejemplo_leyes", "destino": "data/mods/ejemplo_leyes"}],
		"borra": []
	}

``origen`` es un archivo o una carpeta (relativo a la carpeta de la definición) y ``destino`` es
la ruta dentro del juego. Junto a la definición puede haber un ``novedades.json``
(``{"texto": "...", "textos": {"en": "..."}}``) con lo que trae la próxima versión.

Uso:

	python herramientas/publicar_componentes.py lista        Qué componentes hay y cuáles han cambiado.
	python herramientas/publicar_componentes.py construir    Crea los ZIP que han cambiado y el catálogo firmado.
	python herramientas/publicar_componentes.py de-serie [dist]  Apunta en el juego compilado los componentes que ya lleva.

La versión de un componente solo sube cuando cambia su contenido (se compara una huella).
``construir`` no sube nada: deja en ``publicacion/componentes`` los ZIP, ``componentes.json``
firmado y ``comando_componentes.txt`` con el comando ``gh`` para subirlos a la release
``componentes``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
	sys.path.insert(0, str(RAIZ))
if str(Path(__file__).resolve().parent) not in sys.path:
	sys.path.insert(0, str(Path(__file__).resolve().parent))

import publicar  # noqa: E402

from omnigenesis.nucleo.version import REPOSITORIO, VERSION  # noqa: E402
from omnigenesis.servicios import componentes, firma  # noqa: E402

DEFINICIONES = RAIZ / "componentes_extra"
ESTADO = RAIZ / "herramientas" / "componentes_publicados.json"
SALIDA = RAIZ / "publicacion" / "componentes"
FECHA_FIJA = (2026, 1, 1, 0, 0, 0)
IGNORAR = ("__pycache__", ".tmp", ".bak", "desktop.ini", "Thumbs.db")


def leer_definiciones(carpeta: Path = DEFINICIONES) -> list[tuple[Path, dict[str, Any]]]:
	"""Definiciones válidas, por orden de carpeta."""
	definiciones: list[tuple[Path, dict[str, Any]]] = []
	if not carpeta.is_dir():
		return definiciones
	for sub in sorted(carpeta.iterdir()):
		archivo = sub / "componente.json"
		if not archivo.is_file():
			continue
		definicion = json.loads(archivo.read_text(encoding="utf-8"))
		for campo in ("id", "tipo", "nombre", "archivos"):
			if campo not in definicion:
				raise publicar.ErrorPublicacion(f"{sub.name}/componente.json: falta «{campo}».")
		if definicion["tipo"] not in componentes.TIPOS:
			raise publicar.ErrorPublicacion(f"{sub.name}/componente.json: el tipo «{definicion['tipo']}» no existe.")
		definiciones.append((sub, definicion))
	return definiciones


def archivos_de(carpeta: Path, definicion: dict[str, Any]) -> list[tuple[str, Path]]:
	"""(ruta dentro del juego, archivo de origen) de todo lo que lleva el componente, en orden estable."""
	permitidas = componentes.TIPOS[definicion["tipo"]]
	resultado: dict[str, Path] = {}
	for entrada in definicion["archivos"]:
		origen = (carpeta / entrada["origen"]).resolve()
		destino = str(entrada["destino"]).strip("/")
		if origen.is_file():
			resultado[destino] = origen
		elif origen.is_dir():
			for archivo in sorted(origen.rglob("*")):
				if archivo.is_file() and not any(marca in archivo.as_posix() for marca in IGNORAR):
					resultado[f"{destino}/{archivo.relative_to(origen).as_posix()}"] = archivo
		else:
			raise publicar.ErrorPublicacion(f"{definicion['id']}: no existe el origen {entrada['origen']}.")
	for destino in resultado:
		if not componentes._dentro(destino, permitidas):
			raise publicar.ErrorPublicacion(f"{definicion['id']}: «{destino}» cae fuera de las carpetas de un componente de tipo {definicion['tipo']}.")
	if not resultado:
		raise publicar.ErrorPublicacion(f"{definicion['id']}: no tiene archivos.")
	return sorted(resultado.items())


def huella_de(definicion: dict[str, Any], archivos: list[tuple[str, Path]]) -> str:
	"""Huella del contenido: cambia si cambia un archivo, una ruta o lo que se pide borrar."""
	resumen = hashlib.sha256()
	resumen.update(json.dumps({"tipo": definicion["tipo"], "borra": definicion.get("borra", [])}, sort_keys=True).encode())
	for destino, origen in archivos:
		resumen.update(destino.encode("utf-8") + b"\0")
		resumen.update(hashlib.sha256(origen.read_bytes()).digest())
	return resumen.hexdigest()


def crear_zip(destino: Path, archivos: list[tuple[str, Path]]) -> Path:
	"""ZIP reproducible: mismas entradas, mismo orden y fecha fija dan los mismos bytes."""
	destino.parent.mkdir(parents=True, exist_ok=True)
	with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as paquete:
		for ruta, origen in archivos:
			info = zipfile.ZipInfo(ruta, FECHA_FIJA)
			info.compress_type = zipfile.ZIP_DEFLATED
			info.external_attr = 0o644 << 16
			paquete.writestr(info, origen.read_bytes())
	return destino


def leer_estado(ruta: Path = ESTADO) -> dict[str, dict[str, Any]]:
	"""Lo publicado hasta ahora: id -> {version, huella, entrada, novedades}."""
	if not ruta.is_file():
		return {}
	return json.loads(ruta.read_text(encoding="utf-8"))


def situacion(definiciones: Path = DEFINICIONES, estado: Path = ESTADO) -> list[tuple[str, str, int, bool]]:
	"""(id, tipo, versión publicada, ha cambiado) de cada componente definido."""
	publicado = leer_estado(estado)
	filas: list[tuple[str, str, int, bool]] = []
	for carpeta, definicion in leer_definiciones(definiciones):
		huella = huella_de(definicion, archivos_de(carpeta, definicion))
		anterior = publicado.get(definicion["id"], {})
		filas.append((definicion["id"], definicion["tipo"], int(anterior.get("version", 0)), anterior.get("huella") != huella))
	return filas


def construir(definiciones: Path = DEFINICIONES, salida: Path = SALIDA, estado: Path = ESTADO, clave: Path = publicar.ARCHIVO_CLAVE,
		comprobar_clave: bool = True) -> Path:
	"""Crea los ZIP cambiados y el catálogo firmado. Devuelve la ruta de ``componentes.json``."""
	semilla = publicar.cargar_clave(clave)
	if comprobar_clave:
		publicar.comprobar_clave_publicada(semilla)
	publicado = leer_estado(estado)
	gestor = componentes.Gestor(salida, salida, compilado=False)
	entradas: list[dict[str, Any]] = []
	nuevos: list[str] = []
	for carpeta, definicion in leer_definiciones(definiciones):
		identificador = definicion["id"]
		archivos = archivos_de(carpeta, definicion)
		huella = huella_de(definicion, archivos)
		anterior = publicado.get(identificador, {})
		version = int(anterior.get("version", 0))
		novedades = list(anterior.get("novedades", []))
		entrada = dict(anterior.get("entrada", {}))
		if anterior.get("huella") != huella or not entrada:
			version += 1
			nombre_zip = f"{identificador}_{version}.zip"
			ruta_zip = crear_zip(salida / nombre_zip, archivos)
			with zipfile.ZipFile(ruta_zip) as paquete:
				# Lo mismo que comprobará el juego al instalarlo.
				gestor.comprobar_zip(paquete, definicion["tipo"])
			nota_pendiente = carpeta / "novedades.json"
			nota: dict[str, Any] = {"version": version, "juego": VERSION, "texto": "Primera versión." if version == 1 else "Actualización."}
			if nota_pendiente.is_file():
				nota.update(json.loads(nota_pendiente.read_text(encoding="utf-8")))
				nota["version"] = version
			novedades.append(nota)
			entrada = {
				"file": nombre_zip, "sha256": publicar.sha256_de(ruta_zip), "size": ruta_zip.stat().st_size,
				"url": f"https://github.com/{REPOSITORIO}/releases/download/componentes/{nombre_zip}",
			}
			nuevos.append(nombre_zip)
		entrada.update({
			"id": identificador, "tipo": definicion["tipo"], "nombre": definicion["nombre"], "nombres": definicion.get("nombres", {}),
			"descripcion": definicion.get("descripcion", ""), "descripciones": definicion.get("descripciones", {}),
			"autor": definicion.get("autor", ""), "licencia": definicion.get("licencia", ""), "version": version,
			"requiere_juego": definicion.get("requiere_juego", ""), "borra": definicion.get("borra", []), "novedades": novedades[-10:],
		})
		entradas.append(entrada)
		publicado[identificador] = {"version": version, "huella": huella, "entrada": {k: entrada[k] for k in ("file", "sha256", "size", "url")}, "novedades": novedades[-10:]}
	manifiesto = firma.firmar({"formato": componentes.FORMATO, "componentes": entradas}, semilla)
	claves = None if comprobar_clave else (firma.publica_de(semilla),)
	if len(componentes.interpretar(manifiesto, "", claves)) != len(entradas):
		raise publicar.ErrorPublicacion("El catálogo recién creado tiene entradas que el juego rechazaría.")
	salida.mkdir(parents=True, exist_ok=True)
	ruta_catalogo = salida / "componentes.json"
	ruta_catalogo.write_text(json.dumps(manifiesto, ensure_ascii=False, indent="\t"), encoding="utf-8")
	estado.parent.mkdir(parents=True, exist_ok=True)
	estado.write_text(json.dumps(publicado, ensure_ascii=False, indent="\t", sort_keys=True), encoding="utf-8")
	subir = " ".join(f'"{nombre}"' for nombre in nuevos + ["componentes.json"])
	(salida / "comando_componentes.txt").write_text(
		f'gh release create componentes --repo {REPOSITORIO} --title "Componentes" --notes "Componentes descargables de OmniGénesis."\n'
		f"gh release upload componentes {subir} --repo {REPOSITORIO} --clobber\n", encoding="utf-8")
	return ruta_catalogo


def de_serie(dist: Path, definiciones: Path = DEFINICIONES, estado: Path = ESTADO) -> Path:
	"""Escribe ``data/componentes_de_serie.json`` en una carpeta compilada.

	Apunta qué componentes viajan ya dentro del juego (todos sus archivos están en ``dist``) y
	con qué versión, para que el juego no los ofrezca como «no instalados». La versión es la
	última publicada si el contenido no ha cambiado desde entonces; si ha cambiado, la
	siguiente, que es la que le dará ``construir`` al publicarlo (si no, el juego ofrecería
	descargar lo que ya trae). Un archivo cuenta como presente también si está en su forma
	protegida (``.omd`` en lugar de ``.json``).
	"""
	publicado = leer_estado(estado)
	incluidos: dict[str, int] = {}
	for carpeta, definicion in leer_definiciones(definiciones):
		archivos = archivos_de(carpeta, definicion)
		destinos = [destino for destino, _origen in archivos]

		def presente(destino: str) -> bool:
			ruta = dist / destino
			return ruta.is_file() or (ruta.suffix == ".json" and ruta.with_suffix(".omd").is_file())

		if destinos and all(presente(destino) for destino in destinos):
			anterior = publicado.get(definicion["id"], {})
			version = int(anterior.get("version", 0))
			if anterior.get("huella") != huella_de(definicion, archivos) or not anterior.get("entrada"):
				version += 1
			incluidos[definicion["id"]] = max(1, version)
	destino_archivo = dist / "data" / "componentes_de_serie.json"
	destino_archivo.parent.mkdir(parents=True, exist_ok=True)
	destino_archivo.write_text(json.dumps({"componentes": dict(sorted(incluidos.items()))}, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8", newline="\n")
	return destino_archivo


def main(argumentos: list[str] | None = None) -> int:
	"""Punto de entrada."""
	analizador = argparse.ArgumentParser(description="Publicación de componentes de OmniGénesis.")
	ordenes = analizador.add_subparsers(dest="orden", required=True)
	ordenes.add_parser("lista", help="componentes definidos y cuáles han cambiado")
	ordenes.add_parser("construir", help="crea los ZIP cambiados y el catálogo firmado")
	serie = ordenes.add_parser("de-serie", help="apunta en una carpeta compilada los componentes que ya lleva dentro")
	serie.add_argument("dist", nargs="?", default=str(RAIZ / "dist" / "OmniGenesis"), help="carpeta del juego compilado")
	opciones = analizador.parse_args(argumentos)
	try:
		if opciones.orden == "de-serie":
			ruta = de_serie(Path(opciones.dist))
			print(f"Componentes de serie apuntados en {ruta.name}.")
		elif opciones.orden == "lista":
			for identificador, tipo, version, cambiado in situacion():
				print(f"{identificador} ({tipo}): versión publicada {version}{', con cambios sin publicar' if cambiado else ''}")
		else:
			ruta = construir()
			print(f"Catálogo listo en {ruta.parent.name}/{ruta.name}. El comando para subirlo está en comando_componentes.txt.")
	except publicar.ErrorPublicacion as error:
		print(f"Error: {error}")
		return 1
	return 0


if __name__ == "__main__":
	sys.exit(main())
