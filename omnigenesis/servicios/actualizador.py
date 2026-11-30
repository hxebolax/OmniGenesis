"""Actualización del juego desde GitHub.

Flujo, siempre a petición del jugador o con su permiso en las opciones:

1. ``comprobar``: lee ``version.json`` de la última *release*, **verifica su firma Ed25519 antes
   de mirar ningún otro campo** y compara la versión con la instalada.
2. ``descargar``: baja el ZIP (reanudable) y comprueba tamaño y SHA-256 contra el manifiesto.
3. ``extraer``: descomprime en ``data/actualizacion/nueva`` rechazando rutas absolutas, ``..``,
   enlaces y bombas ZIP, exige que esté el ejecutable y quita del árbol todo lo del jugador.
4. ``escribir_instalador`` + ``lanzar_instalador``: un ``.bat`` espera a que el juego se cierre,
   hace copia de seguridad, copia la versión nueva con robocopy, restaura si algo falla, deja
   un registro y vuelve a abrir el juego con ``--tras-actualizar`` o ``--actualizacion-fallida``.

Lo del jugador (``INTOCABLES``) no se toca jamás: partidas, opciones, mods, registros, caché
(voces generadas), exportaciones. La música que el jugador añade a ``data/musica`` tampoco: los
archivos de serie empiezan por ``gen_`` y son los únicos que una versión trae.

Solo se instala en el juego compilado; desde el código fuente se informa y se ofrece la página.
"""

from __future__ import annotations

import logging
import os
import shutil
import stat
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from ..nucleo import i18n, rutas
from ..nucleo.version import NOMBRE_JUEGO, REPOSITORIO, VERSION, comparar_versiones
from . import firma, red
from .red import Abridor, ErrorRed, Progreso

log = logging.getLogger(__name__)

EJECUTABLE = "OmniGenesis.exe"
OTROS_PROGRAMAS = ("EditorOmniGenesis.exe",)
URL_GITHUB = f"https://github.com/{REPOSITORIO}/releases/latest/download/version.json"
URL_GITHUB_PRUEBAS = f"https://github.com/{REPOSITORIO}/releases/download/pruebas/version.json"
PAGINA_DESCARGAS = f"https://github.com/{REPOSITORIO}/releases/latest"
FUENTES = ("github", "personalizada")
ARG_TRAS_ACTUALIZAR = "--tras-actualizar"
ARG_FALLIDA = "--actualizacion-fallida"
REGISTRO_INSTALADOR = "actualizacion.log"
NOMBRE_INSTALADOR = "instalar_actualizacion.bat"

# Carpetas de ``data`` que pertenecen al jugador. Una versión nueva nunca las trae ni las pisa.
INTOCABLES = ("partidas", "config", "mods", "logs", "cache", "exportaciones", "actualizacion")
# Archivos sueltos de ``data`` que son del jugador.
ARCHIVOS_INTOCABLES = ("componentes.json", "componentes.omd")
PREFIJO_MUSICA_DE_SERIE = "gen_"
# Los mods que vienen con el juego viajan aparte en la versión extraída: la carpeta de mods es del
# jugador y no se copia, pero los de serie que siga teniendo instalados sí se ponen al día.
MODS_DE_SERIE = "mods_de_serie"

MAX_MIEMBROS = 80000
MAX_EXPANDIDO = 8 * 1024**3
MARGEN_DISCO = 64 * 1024**2
_RAROS = '%"!^&'


class ErrorActualizacion(Exception):
	"""No se puede actualizar; el mensaje (en español, traducible) es para el jugador."""


@dataclass
class InfoVersion:
	"""Lo que dice un manifiesto ya verificado."""

	version: str
	archivo: str
	sha256: str
	tamano: int
	urls: list[str]
	novedades: str = ""
	fecha: str = ""
	fuente: str = "github"
	novedades_por_idioma: dict[str, str] = field(default_factory=dict)

	def novedades_en(self, idioma: str | None = None) -> str:
		"""Novedades en el idioma del juego; si no las hay, en inglés y, si tampoco, en español."""
		codigo = idioma or i18n.codigo()
		if self.novedades_por_idioma.get(codigo):
			return self.novedades_por_idioma[codigo]
		if codigo != i18n.IDIOMA_ORIGEN and self.novedades_por_idioma.get("en"):
			return self.novedades_por_idioma["en"]
		return self.novedades


# --- Comprobación --------------------------------------------------------------

def url_manifiesto(fuente: str = "github", url_personalizada: str = "", canal: str = "estable") -> str:
	"""Dirección del ``version.json`` según las opciones."""
	if fuente == "personalizada":
		if not url_personalizada.strip():
			raise ErrorActualizacion("Falta la dirección personalizada. Escríbela en Opciones, Actualizaciones.")
		try:
			return red.comprobar_url(url_personalizada)
		except ErrorRed as error:
			raise ErrorActualizacion(str(error)) from error
	return URL_GITHUB_PRUEBAS if canal == "pruebas" else URL_GITHUB


def _es_hex(texto: Any, largo: int) -> bool:
	"""¿Es un texto hexadecimal de esa longitud?"""
	return isinstance(texto, str) and len(texto) == largo and all(c in "0123456789abcdefABCDEF" for c in texto)


def nombre_seguro(nombre: Any, extension: str = ".zip") -> bool:
	"""¿Es un nombre de archivo simple, sin ruta ni caracteres peligrosos?"""
	if not isinstance(nombre, str) or not nombre.lower().endswith(extension) or len(nombre) > 120:
		return False
	return all(c.isalnum() or c in "._-" for c in nombre) and not nombre.startswith(".")


def urls_de(manifiesto: dict[str, Any], url_del_manifiesto: str) -> list[str]:
	"""Direcciones de descarga de un manifiesto: la principal, los espejos y junto al manifiesto."""
	candidatas: list[str] = []
	principal = manifiesto.get("url")
	if isinstance(principal, str):
		candidatas.append(principal)
	espejos = manifiesto.get("espejos")
	if isinstance(espejos, dict):
		candidatas.extend(str(v) for _k, v in sorted(espejos.items()))
	archivo = manifiesto.get("file")
	if isinstance(archivo, str) and url_del_manifiesto:
		candidatas.append(url_del_manifiesto.rsplit("/", 1)[0] + "/" + archivo)
	validas: list[str] = []
	for candidata in candidatas:
		try:
			limpia = red.comprobar_url(candidata)
		except ErrorRed:
			continue
		if limpia not in validas:
			validas.append(limpia)
	return validas


def interpretar(manifiesto: Any, url_del_manifiesto: str = "", fuente: str = "github", claves: tuple[str, ...] | None = None) -> InfoVersion:
	"""Verifica la firma y, solo después, valida y lee los campos del manifiesto."""
	if not firma.verificar(manifiesto, claves):
		raise ErrorActualizacion("La información de la versión nueva no está firmada por el autor del juego. No se instala nada.")
	version = manifiesto.get("version")
	archivo = manifiesto.get("file")
	tamano = manifiesto.get("size")
	if not isinstance(version, str) or not version.strip() or len(version) > 40:
		raise ErrorActualizacion("La información de la versión nueva no es válida.")
	if not nombre_seguro(archivo) or not _es_hex(manifiesto.get("sha256"), 64):
		raise ErrorActualizacion("La información de la versión nueva no es válida.")
	if not isinstance(tamano, int) or isinstance(tamano, bool) or not (0 < tamano <= red.MAX_DESCARGA):
		raise ErrorActualizacion("La información de la versión nueva no es válida.")
	urls = urls_de(manifiesto, url_del_manifiesto)
	if not urls:
		raise ErrorActualizacion("La versión nueva no tiene ninguna dirección de descarga segura.")
	por_idioma = manifiesto.get("novedades_por_idioma")
	return InfoVersion(version=version.strip(), archivo=archivo, sha256=str(manifiesto["sha256"]).lower(), tamano=tamano, urls=urls,
		novedades=str(manifiesto.get("novedades", "")), fecha=str(manifiesto.get("fecha", "")), fuente=fuente,
		novedades_por_idioma={str(k): str(v) for k, v in por_idioma.items()} if isinstance(por_idioma, dict) else {})


def comprobar(fuente: str = "github", url_personalizada: str = "", canal: str = "estable", abrir: Abridor | None = None,
		claves: tuple[str, ...] | None = None, version_actual: str | None = None) -> InfoVersion | None:
	"""Busca una versión nueva. Devuelve su información o ``None`` si ya se tiene la última.

	Lanza ``ErrorActualizacion`` si no se puede comprobar o si el manifiesto no está bien firmado.
	"""
	url = url_manifiesto(fuente, url_personalizada, canal)
	try:
		manifiesto = red.leer_json(url, abrir)
	except ErrorRed as error:
		raise ErrorActualizacion(str(error)) from error
	info = interpretar(manifiesto, url, fuente, claves)
	if comparar_versiones(info.version, version_actual or VERSION) <= 0:
		return None
	log.info("Hay una versión nueva: %s (manifiesto con firma válida)", info.version)
	return info


# --- Descarga y extracción -----------------------------------------------------

def carpeta_trabajo() -> Path:
	"""Carpeta donde se descargan y preparan las actualizaciones."""
	return rutas.asegurar(rutas.usuario() / "actualizacion")


def espacio_libre(carpeta: Path) -> int:
	"""Bytes libres en el disco de una carpeta (enorme si no se puede saber)."""
	try:
		return shutil.disk_usage(carpeta).free
	except OSError:
		return 1 << 62


def megas(cantidad: int) -> str:
	"""Tamaño en megas, para decirlo."""
	return i18n.numero(max(1, round(cantidad / 1024**2)))


def descargar(info: InfoVersion, carpeta: Path | None = None, progreso: Progreso | None = None,
		cancelado: Callable[[], bool] | None = None, abrir: Abridor | None = None) -> Path:
	"""Descarga el ZIP de la versión, comprobado. Devuelve su ruta."""
	destino = (carpeta or carpeta_trabajo()) / info.archivo
	if espacio_libre(destino.parent) < info.tamano * 3 + MARGEN_DISCO:
		raise ErrorActualizacion("No hay sitio en el disco para descargar e instalar la versión nueva.")
	try:
		return red.descargar(info.urls, destino, info.sha256, info.tamano, progreso, cancelado, abrir)
	except red.Cancelado:
		raise
	except ErrorRed as error:
		raise ErrorActualizacion(str(error)) from error


def _borrar(ruta: Path) -> None:
	"""Borra un archivo o una carpeta aunque tenga archivos de solo lectura."""
	def forzar(funcion, camino, _exc) -> None:
		os.chmod(camino, stat.S_IWRITE)
		funcion(camino)

	if ruta.is_dir() and not ruta.is_symlink():
		shutil.rmtree(ruta, onexc=forzar)
	elif ruta.exists() or ruta.is_symlink():
		ruta.unlink()


def miembros_seguros(paquete: zipfile.ZipFile, max_miembros: int = MAX_MIEMBROS, max_expandido: int = MAX_EXPANDIDO) -> list[tuple[zipfile.ZipInfo, PurePosixPath]]:
	"""Comprueba TODOS los miembros de un ZIP antes de extraer ninguno.

	Rechaza el archivo entero si alguno tiene ruta absoluta, ``..``, unidad, enlace simbólico,
	caracteres de control, o si el conjunto es una bomba (demasiados archivos o demasiado grande).
	"""
	infos = paquete.infolist()
	if len(infos) > max_miembros:
		raise ErrorActualizacion("El archivo descargado tiene demasiados archivos dentro. Se ha descartado.")
	total = 0
	seguros: list[tuple[zipfile.ZipInfo, PurePosixPath]] = []
	for miembro in infos:
		nombre = miembro.filename.replace("\\", "/")
		ruta = PurePosixPath(nombre)
		tipo = (miembro.external_attr >> 16) & 0o170000
		peligroso = (
			not nombre or nombre.startswith("/") or ":" in nombre or ".." in ruta.parts
			or any(ord(c) < 32 for c in nombre) or tipo == stat.S_IFLNK
			or any(parte.strip() != parte or parte.endswith(".") for parte in ruta.parts)
		)
		if peligroso:
			raise ErrorActualizacion("El archivo descargado contiene rutas peligrosas. Se ha descartado.")
		total += miembro.file_size
		if total > max_expandido:
			raise ErrorActualizacion("El archivo descargado es demasiado grande al descomprimirlo. Se ha descartado.")
		# Un archivo grande que se comprime cientos de veces no es contenido real: es relleno para llenar el disco.
		if miembro.file_size > 16 * 1024**2 and miembro.file_size / max(1, miembro.compress_size) > 200:
			raise ErrorActualizacion("El archivo descargado no es normal. Se ha descartado.")
		seguros.append((miembro, ruta))
	return seguros


def extraer_miembro(paquete: zipfile.ZipFile, miembro: zipfile.ZipInfo, destino: Path) -> None:
	"""Extrae un miembro a una ruta ya decidida por quien llama (nunca la del ZIP tal cual)."""
	destino.parent.mkdir(parents=True, exist_ok=True)
	limite = miembro.file_size
	with paquete.open(miembro) as origen, open(destino, "wb") as salida:
		escrito = 0
		while True:
			bloque = origen.read(1024 * 256)
			if not bloque:
				break
			escrito += len(bloque)
			if escrito > limite:
				raise ErrorActualizacion("El archivo descargado no es normal. Se ha descartado.")
			salida.write(bloque)


def nombre_de_mod_seguro(nombre: str) -> bool:
	"""Nombre de carpeta de mod que se puede escribir tal cual en el instalador."""
	return bool(nombre) and len(nombre) <= 64 and all(c.isascii() and (c.isalnum() or c in "_-") for c in nombre)


def quitar_lo_del_jugador(arbol: Path) -> None:
	"""Quita de una versión extraída todo lo que pertenece al jugador, por si lo trajera."""
	datos = arbol / "data"
	mods = datos / "mods"
	if mods.is_dir():
		for sub in sorted(mods.iterdir()):
			if sub.is_dir() and nombre_de_mod_seguro(sub.name) and any((sub / n).is_file() for n in ("mod.json", "mod.omd")):
				(datos / MODS_DE_SERIE).mkdir(exist_ok=True)
				os.replace(sub, datos / MODS_DE_SERIE / sub.name)
	for nombre in INTOCABLES:
		_borrar(datos / nombre)
	for nombre in ARCHIVOS_INTOCABLES:
		_borrar(datos / nombre)
	musica = datos / "musica"
	if musica.is_dir():
		for archivo in musica.rglob("*"):
			# Solo viaja la música de serie; así nunca se pisa una pista del jugador con el mismo nombre.
			if archivo.is_file() and not archivo.name.startswith(PREFIJO_MUSICA_DE_SERIE) and archivo.suffix.lower() not in (".json", ".omd", ".txt", ".md"):
				archivo.unlink()


def extraer(ruta_zip: Path, carpeta: Path | None = None) -> Path:
	"""Extrae la versión nueva de forma segura. Devuelve la carpeta que contiene el ejecutable."""
	base = carpeta or carpeta_trabajo()
	nueva = base / "nueva"
	_borrar(nueva)
	try:
		with zipfile.ZipFile(ruta_zip) as paquete:
			seguros = miembros_seguros(paquete)
			# El ZIP puede traer el juego en la raíz o dentro de una única carpeta.
			raices = {ruta.parts[0] for _m, ruta in seguros if ruta.parts}
			prefijo = 0
			if not any(len(ruta.parts) == 1 and ruta.name.lower() == EJECUTABLE.lower() for _m, ruta in seguros):
				if len(raices) == 1 and any(len(ruta.parts) == 2 and ruta.name.lower() == EJECUTABLE.lower() for _m, ruta in seguros):
					prefijo = 1
				else:
					raise ErrorActualizacion("El archivo descargado no contiene el juego. Se ha descartado.")
			if espacio_libre(base) < sum(m.file_size for m, _r in seguros) + MARGEN_DISCO:
				raise ErrorActualizacion("No hay sitio en el disco para preparar la versión nueva.")
			for miembro, ruta in seguros:
				partes = ruta.parts[prefijo:]
				if not partes or miembro.is_dir():
					continue
				extraer_miembro(paquete, miembro, nueva.joinpath(*partes))
	except zipfile.BadZipFile as error:
		_borrar(nueva)
		raise ErrorActualizacion("El archivo descargado está dañado.") from error
	except ErrorActualizacion:
		_borrar(nueva)
		raise
	except OSError as error:
		_borrar(nueva)
		log.exception("No se pudo extraer la actualización")
		raise ErrorActualizacion("No se ha podido preparar la versión nueva en el disco.") from error
	quitar_lo_del_jugador(nueva)
	return nueva


# --- Instalación ---------------------------------------------------------------

def puede_instalar() -> bool:
	"""Solo el juego compilado se sustituye a sí mismo."""
	return bool(getattr(sys, "frozen", False))


def carpeta_programa() -> Path:
	"""Carpeta del juego instalado."""
	return rutas.raiz()


def carpeta_escribible(programa: Path | None = None) -> bool:
	"""¿Deja Windows escribir en la carpeta del juego?"""
	prueba = (programa or carpeta_programa()) / f".prueba_escritura_{os.getpid()}"
	try:
		prueba.write_bytes(b"")
		prueba.unlink()
		return True
	except OSError:
		return False


def problemas_para_instalar(nueva: Path, programa: Path | None = None) -> list[str]:
	"""Lo que impide instalar ahora mismo, explicado. Lista vacía = se puede."""
	programa = programa or carpeta_programa()
	problemas: list[str] = []
	if not puede_instalar():
		problemas.append("Estás usando el juego desde el código fuente: actualízalo con git o descarga la versión nueva de la página del proyecto.")
	if not carpeta_escribible(programa):
		problemas.append("Windows no deja escribir en la carpeta del juego. Muévelo a una carpeta tuya, como Documentos, y vuelve a intentarlo.")
	if any(c in str(ruta) for ruta in (nueva, programa) for c in _RAROS):
		problemas.append("El juego está en una carpeta con símbolos especiales en el nombre y no se puede actualizar solo. Descarga la versión nueva a mano.")
	necesario = sum(a.stat().st_size for a in nueva.rglob("*") if a.is_file()) * 2 + MARGEN_DISCO if nueva.is_dir() else MARGEN_DISCO
	if espacio_libre(programa) < necesario:
		problemas.append("No hay sitio en el disco para instalar la versión nueva.")
	return problemas


def escribir_instalador(nueva: Path, programa: Path | None = None, pid: int | None = None, version: str = "") -> Path:
	"""Escribe el ``.bat`` que sustituye el programa cuando el juego se haya cerrado.

	El ``.bat`` apunta cada paso en ``data\\logs\\actualizacion.log`` con su código de resultado.
	"""
	programa = programa or carpeta_programa()
	pid = os.getpid() if pid is None else pid
	if any(c in str(ruta) for ruta in (nueva, programa) for c in _RAROS):
		raise ErrorActualizacion("El juego está en una carpeta con símbolos especiales en el nombre y no se puede actualizar solo. Descarga la versión nueva a mano.")
	trabajo = nueva.parent
	copia = trabajo / "anterior"
	# La salida de robocopy no va al registro: nombra carpetas del equipo (con /mir, incluso con /ndl).
	# Del resultado basta el código de cada paso.
	callado = "/njh /njs /ndl /nfl /np >nul 2>&1"
	# Con su ruta entera: con otro «find» por delante en el PATH (Git Bash), las esperas no esperarían.
	robocopy, tasklist, find, ping = ('"%SYS%\\' + n + '"' for n in ("robocopy.exe", "tasklist.exe", "find.exe", "ping.exe"))
	# Rutas completas, no nombres: «config» o «cache» existen también dentro de las bibliotecas.
	excluir_nueva = " ".join(f'"%NUEVA%\\data\\{n}"' for n in (*INTOCABLES, MODS_DE_SERIE))
	excluir_app = " ".join(f'"%APP%\\data\\{n}"' for n in INTOCABLES)
	excluir_archivos = " ".join(f'"{n}"' for n in ARCHIVOS_INTOCABLES)
	limpio = "".join(c for c in version if c.isalnum() or c in ".-_")

	def apunta(texto: str) -> str:
		return f'>>"%REG%" echo {texto}'

	def paso(nombre: str, orden: str, vital: bool = True, si: str = "") -> list[str]:
		"""Un paso de robocopy: se apunta, se hace y se apunta su código (8 o más es fallo)."""
		lineas_paso = [f"set PASO={nombre}", apunta(f"PASO {nombre}"), orden, "set RC=%errorlevel%", apunta(f"RESULTADO {nombre} codigo=%RC%")]
		if vital:
			lineas_paso.append("if %RC% geq 8 goto fallo")
		if si:
			salto = f"sin_{nombre}"
			lineas_paso = [f'if not exist "{si}" goto {salto}'] + lineas_paso + [f":{salto}"]
		return lineas_paso

	lineas = [
		"@echo off", "setlocal", 'set "SYS=%SystemRoot%\\System32"', 'if not exist "%SYS%\\robocopy.exe" set "SYS=%windir%\\System32"',
		'"%SYS%\\chcp.com" 65001 >nul',
		f'set "APP={programa}"', f'set "NUEVA={nueva}"', f'set "COPIA={copia}"',
		f'set "REG=%APP%\\data\\logs\\{REGISTRO_INSTALADOR}"', "set PASO=empezar", "set RC=0",
		'if not exist "%APP%\\data\\logs" mkdir "%APP%\\data\\logs"',
		f'>"%REG%" echo Instalador de OmniGenesis. Actualizacion a la version {limpio}.',
		apunta("EMPIEZA"),
		f"echo Actualizando OmniGenesis a la version {limpio}. No cierres esta ventana.",
		"set PASO=esperar_cierre", apunta("PASO esperar_cierre"),
		"set /a N=0", ":espera",
		f'{tasklist} /fi "PID eq {pid}" 2>nul | {find} " {pid} " >nul',
		"if errorlevel 1 goto programas",
		"set /a N+=1", "if %N% geq 90 goto no_cierra",
		f"{ping} -n 2 127.0.0.1 >nul", "goto espera",
		":programas", "set PASO=esperar_programas", apunta("PASO esperar_programas"), "set /a N=0", ":mirar",
	]
	for exe in OTROS_PROGRAMAS:
		lineas += [f'{tasklist} /fi "IMAGENAME eq {exe}" /fo csv /nh 2>nul | {find} /i "{exe}" >nul', "if not errorlevel 1 goto ocupado"]
	lineas += [
		"goto copiar",
		":ocupado",
		"if %N%==0 echo Cierra el editor de OmniGenesis para continuar.",
		"set /a N+=1", "if %N% geq 180 goto no_cierra",
		f"{ping} -n 2 127.0.0.1 >nul", "goto mirar",
		":no_cierra", apunta("FALLO paso=%PASO% codigo=0 motivo=sigue_abierto"), "goto abrir",
		":copiar",
		'if exist "%COPIA%" rmdir /s /q "%COPIA%"',
	]
	# Copia de seguridad: el programa y los datos de serie, nunca lo del jugador (que tampoco se toca).
	lineas += paso("copia_seguridad", f'{robocopy} "%APP%" "%COPIA%" /e /xd {excluir_app} "%APP%\\data\\sonidos" "%APP%\\data\\musica" "%APP%\\data\\voces" "%APP%\\data\\phonon" /r:2 /w:1 {callado}')
	lineas += paso("copiar_nueva", f'{robocopy} "%NUEVA%" "%APP%" /e /xd {excluir_nueva} /xf {excluir_archivos} /r:3 /w:1 {callado}')
	# Las bibliotecas y el contenido de serie se dejan idénticos a los nuevos: lo que sobra de la versión vieja estorba.
	lineas += paso("copiar_lib", f'{robocopy} "%NUEVA%\\lib" "%APP%\\lib" /mir /r:3 /w:1 {callado}', si="%NUEVA%\\lib")
	lineas += paso("copiar_contenido", f'{robocopy} "%NUEVA%\\data\\contenido" "%APP%\\data\\contenido" /mir /r:3 /w:1 {callado}', si="%NUEVA%\\data\\contenido")
	# Los mods de serie que el jugador conserva se ponen al día; los que quitó no vuelven, y los suyos no se tocan.
	de_serie = nueva / "data" / MODS_DE_SERIE
	for sub in sorted(de_serie.iterdir()) if de_serie.is_dir() else []:
		if sub.is_dir() and nombre_de_mod_seguro(sub.name):
			lineas += paso(f"mod_{sub.name}", f'{robocopy} "%NUEVA%\\data\\{MODS_DE_SERIE}\\{sub.name}" "%APP%\\data\\mods\\{sub.name}" /mir /r:2 /w:1 {callado}',
				vital=False, si=f"%APP%\\data\\mods\\{sub.name}")
	lineas += [
		'rmdir /s /q "%NUEVA%"', 'rmdir /s /q "%COPIA%"',
		apunta("TERMINADA bien"),
		f'start "" "%APP%\\{EJECUTABLE}" {ARG_TRAS_ACTUALIZAR}',
		"goto fin",
		":fallo",
		apunta("FALLO paso=%PASO% codigo=%RC% motivo=copia"),
		"echo La actualizacion ha fallado. Se restaura la version anterior.",
	]
	lineas += paso("restaurar", f'{robocopy} "%COPIA%" "%APP%" /e /r:3 /w:1 {callado}', vital=False, si="%COPIA%")
	lineas += [
		":abrir", apunta("TERMINADA mal"),
		f'start "" "%APP%\\{EJECUTABLE}" {ARG_FALLIDA}',
		":fin", "endlocal",
		'(goto) 2>nul & del "%~f0"',
	]
	ruta = trabajo / NOMBRE_INSTALADOR
	with open(ruta, "w", encoding="utf-8", newline="\r\n") as archivo:
		archivo.write("\n".join(lineas) + "\n")
	return ruta


def lanzar_instalador(ruta_bat: Path) -> None:
	"""Arranca el instalador desligado del juego. Después hay que cerrar el juego."""
	if not puede_instalar():
		raise ErrorActualizacion("Estás usando el juego desde el código fuente: actualízalo con git o descarga la versión nueva de la página del proyecto.")
	banderas = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
	try:
		subprocess.Popen(["cmd.exe", "/c", str(ruta_bat)], cwd=str(ruta_bat.parent), creationflags=banderas, close_fds=True)
	except OSError as error:
		log.exception("No se pudo lanzar el instalador")
		raise ErrorActualizacion("No se ha podido iniciar la instalación.") from error


def preparar(info: InfoVersion, progreso: Progreso | None = None, cancelado: Callable[[], bool] | None = None,
		abrir: Abridor | None = None) -> Path:
	"""Descarga, extrae y deja escrito el instalador. Devuelve la ruta del ``.bat`` (falta lanzarlo y cerrar)."""
	paquete = descargar(info, None, progreso, cancelado, abrir)
	log.info("Versión %s descargada: tamaño (%s bytes) y SHA-256 comprobados", info.version, info.tamano)
	nueva = extraer(paquete)
	problemas = problemas_para_instalar(nueva)
	if problemas:
		raise ErrorActualizacion(problemas[0])
	instalador = escribir_instalador(nueva, version=info.version)
	log.info("Versión %s extraída; el instalador queda listo para cuando se cierre el juego", info.version)
	try:
		paquete.unlink()
	except OSError:
		log.debug("No se pudo borrar el ZIP ya extraído", exc_info=True)
	return instalador


# --- Después de instalar -------------------------------------------------------

PASOS = {
	"esperar_cierre": i18n.es("esperar a que el juego se cerrara"),
	"esperar_programas": i18n.es("esperar a que se cerrara el editor"),
	"copia_seguridad": i18n.es("hacer la copia de seguridad"),
	"copiar_nueva": i18n.es("copiar la versión nueva"),
	"copiar_lib": i18n.es("copiar las bibliotecas"),
	"copiar_contenido": i18n.es("copiar el contenido del juego"),
	"restaurar": i18n.es("restaurar la versión anterior"),
}


def ruta_registro_instalador(programa: Path | None = None) -> Path:
	"""Registro que deja el instalador."""
	return (programa or carpeta_programa()) / "data" / "logs" / REGISTRO_INSTALADOR


def motivo_del_fallo(ruta: Path | None = None) -> str:
	"""Explica, a partir del registro del instalador, en qué paso falló la última actualización."""
	registro = ruta or ruta_registro_instalador()
	try:
		texto = registro.read_text(encoding="utf-8", errors="replace")
	except OSError:
		return i18n.tr("La actualización no se ha podido instalar y no ha quedado registro del motivo.")
	paso = ""
	motivo = ""
	for linea in texto.splitlines():
		if linea.startswith("FALLO "):
			campos = dict(trozo.split("=", 1) for trozo in linea.split()[1:] if "=" in trozo)
			paso = campos.get("paso", "")
			motivo = campos.get("motivo", "")
	if not paso:
		return i18n.tr("La actualización no se ha podido instalar.")
	que = i18n.tr(PASOS.get(paso, paso))
	if motivo == "sigue_abierto":
		return i18n.tr("La actualización no se ha instalado porque un programa del juego seguía abierto al {paso}. Sigues con la versión anterior.", paso=que)
	return i18n.tr("La actualización ha fallado al {paso}. Se ha restaurado la versión anterior. Suele deberse a un antivirus o a falta de permisos en la carpeta.", paso=que)


def limpiar(carpeta: Path | None = None) -> None:
	"""Borra restos de descargas y versiones a medio preparar."""
	base = carpeta or (rutas.usuario() / "actualizacion")
	if not base.is_dir():
		return
	for resto in base.iterdir():
		if resto.name == "componentes":
			continue
		try:
			_borrar(resto)
		except OSError:
			log.debug("No se pudo borrar %s", resto.name, exc_info=True)


def descripcion(info: InfoVersion) -> str:
	"""Frase para anunciar la versión nueva."""
	return i18n.tr("Hay una versión nueva de {juego}: la {version}. Ocupa {megas} megas. Tienes la {actual}.",
		juego=NOMBRE_JUEGO, version=info.version, megas=megas(info.tamano), actual=VERSION)
