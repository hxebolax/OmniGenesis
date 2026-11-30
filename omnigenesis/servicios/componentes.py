"""Componentes descargables: lo que se publica sin esperar a una versión nueva del juego.

Secciones (``TIPOS``): idiomas, voces, documentación, packs de sonidos, música, mods y
escenarios. El catálogo es un ``componentes.json`` **firmado** que vive en la *release* fija
``componentes`` del repositorio. Cada componente es un ZIP con rutas relativas a la carpeta del
juego (``data/sonidos/mi_pack/...``).

Garantías:

- El catálogo se verifica con Ed25519 antes de leerlo; cada ZIP, con su tamaño y su SHA-256.
- Un componente **solo puede escribir en las carpetas de su tipo**. Si un solo archivo del ZIP
  cae fuera, se rechaza entero y no se escribe nada.
- La instalación es atómica: se extrae todo a una carpeta de preparación y solo entonces se
  mueve a su sitio.
- Se apunta qué archivos instaló cada componente (``data/componentes.json``, protegido en el
  juego compilado) para poder **desinstalarlo** limpiamente.
- Nada se descarga ni se instala sin que el jugador lo pida o lo haya autorizado en las opciones.

En el juego compilado los mods deben ir protegidos (``.omd``). Un componente de tipo mod llega
firmado por quien publica el juego, así que sus ``.json`` se convierten a ``.omd`` al instalar.
"""

from __future__ import annotations

import logging
import os
import urllib.parse
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from ..nucleo import cifrado, i18n, rutas
from ..nucleo.version import REPOSITORIO, VERSION, comparar_versiones
from . import actualizador, firma, red
from .actualizador import ErrorActualizacion
from .red import Abridor, ErrorRed, Progreso

log = logging.getLogger(__name__)

FORMATO = 1
URL_GITHUB = f"https://github.com/{REPOSITORIO}/releases/download/componentes/componentes.json"
ARCHIVO_INSTALADOS = "componentes.json"
ARCHIVO_DE_SERIE = "componentes_de_serie.json"

# Tipo -> carpetas (relativas a la carpeta del juego) donde puede escribir.
TIPOS: dict[str, tuple[str, ...]] = {
	"idioma": ("data/idiomas/", "data/docs/"),
	"voces": ("data/voces/", "data/phonon/"),
	"documentacion": ("data/docs/",),
	"sonidos": ("data/sonidos/",),
	"musica": ("data/musica/",),
	"mod": ("data/mods/",),
	"escenario": ("data/mods/",),
}

NOMBRE_TIPO: dict[str, str] = {
	"idioma": i18n.es("Idiomas"),
	"voces": i18n.es("Voces"),
	"documentacion": i18n.es("Guías y manuales"),
	"sonidos": i18n.es("Packs de sonidos"),
	"musica": i18n.es("Música"),
	"mod": i18n.es("Mods"),
	"escenario": i18n.es("Escenarios"),
}

# Tipos que no se aplican hasta reiniciar el juego.
CON_REINICIO = ("idioma", "voces", "mod", "escenario")

NO_INSTALADO = "no_instalado"
INSTALADO = "instalado"
ACTUALIZABLE = "actualizable"
INCOMPATIBLE = "incompatible"

NOMBRE_ESTADO: dict[str, str] = {
	NO_INSTALADO: i18n.es("no instalado"),
	INSTALADO: i18n.es("instalado"),
	ACTUALIZABLE: i18n.es("hay una versión nueva"),
	INCOMPATIBLE: i18n.es("necesita una versión más nueva del juego"),
}


@dataclass
class Componente:
	"""Una entrada del catálogo, ya validada."""

	id: str
	tipo: str
	nombre: str
	descripcion: str
	version: int
	archivo: str
	sha256: str
	tamano: int
	urls: list[str]
	requiere_juego: str = ""
	borra: list[str] = field(default_factory=list)
	novedades: list[dict[str, Any]] = field(default_factory=list)
	nombres: dict[str, str] = field(default_factory=dict)
	descripciones: dict[str, str] = field(default_factory=dict)
	autor: str = ""
	licencia: str = ""

	def nombre_en(self, idioma: str | None = None) -> str:
		"""Nombre en el idioma del juego."""
		return self.nombres.get(idioma or i18n.codigo(), self.nombres.get("en", self.nombre) if (idioma or i18n.codigo()) != "es" else self.nombre)

	def descripcion_en(self, idioma: str | None = None) -> str:
		"""Descripción en el idioma del juego."""
		codigo = idioma or i18n.codigo()
		return self.descripciones.get(codigo, self.descripciones.get("en", self.descripcion) if codigo != "es" else self.descripcion)

	def compatible(self, version_juego: str | None = None) -> bool:
		"""¿Sirve para la versión del juego instalada?"""
		return not self.requiere_juego or comparar_versiones(version_juego or VERSION, self.requiere_juego) >= 0

	def novedades_desde(self, instalada: int = 0, idioma: str | None = None) -> list[str]:
		"""Qué trae cada versión posterior a la instalada, de la más nueva a la más antigua."""
		codigo = idioma or i18n.codigo()
		textos: list[str] = []
		for nota in sorted(self.novedades, key=lambda n: int(n.get("version", 0)), reverse=True):
			if int(nota.get("version", 0)) <= instalada:
				continue
			traducciones = nota.get("textos") if isinstance(nota.get("textos"), dict) else {}
			texto = traducciones.get(codigo) or (traducciones.get("en") if codigo != "es" else None) or nota.get("texto", "")
			if texto:
				textos.append(str(texto))
		return textos


@dataclass
class EstadoComponente:
	"""Un componente del catálogo junto con su situación en este equipo."""

	componente: Componente
	instalada: int = 0
	estado: str = NO_INSTALADO
	de_serie: bool = False


@dataclass
class ResultadoInstalacion:
	"""Lo que ha pasado al instalar."""

	id: str
	version: int
	archivos: list[str]
	reinicio: bool


class Gestor:
	"""Instala, actualiza y desinstala componentes en una carpeta de juego concreta.

	Las rutas se pueden inyectar para las pruebas; por defecto son las del juego.
	"""

	def __init__(self, carpeta_datos: Path | None = None, carpeta_usuario: Path | None = None, carpeta_mods: Path | None = None,
			compilado: bool | None = None) -> None:
		self.carpeta_datos = carpeta_datos or rutas.datos()
		self.carpeta_usuario = carpeta_usuario or rutas.usuario()
		self.carpeta_mods = carpeta_mods or (rutas.mods() if carpeta_usuario is None else self.carpeta_usuario / "mods")
		self.compilado = cifrado.COMPILADO if compilado is None else compilado

	# --- Rutas -------------------------------------------------------------------

	def destino(self, relativa: str) -> Path:
		"""Ruta real de una ruta del ZIP (``data/...``). Los mods van a la carpeta de mods del jugador."""
		partes = PurePosixPath(relativa).parts
		if len(partes) >= 2 and partes[0] == "data" and partes[1] == "mods":
			return self.carpeta_mods.joinpath(*partes[2:])
		return self.carpeta_datos.joinpath(*partes[1:])

	def carpeta_descargas(self) -> Path:
		"""Donde se bajan y preparan los componentes."""
		return rutas.asegurar(self.carpeta_usuario / "actualizacion" / "componentes")

	# --- Registro de instalados --------------------------------------------------

	def _ruta_instalados(self) -> Path:
		return self.carpeta_usuario / ARCHIVO_INSTALADOS

	def instalados(self) -> dict[str, dict[str, Any]]:
		"""Componentes instalados por el jugador: id -> {version, tipo, nombre, archivos}."""
		try:
			documento = cifrado.leer_json(self._ruta_instalados())
		except FileNotFoundError:
			return {}
		except (OSError, ValueError, cifrado.ErrorProteccion):
			log.warning("El registro de componentes instalados está dañado; se empieza de nuevo", exc_info=True)
			return {}
		registro = documento.get("instalados", {}) if isinstance(documento, dict) else {}
		return {str(k): v for k, v in registro.items() if isinstance(v, dict)}

	def quitados(self) -> set[str]:
		"""Componentes de serie que el jugador ha desinstalado: ya no cuentan como instalados."""
		try:
			documento = cifrado.leer_json(self._ruta_instalados())
		except (OSError, ValueError, cifrado.ErrorProteccion):
			return set()
		lista = documento.get("quitados", []) if isinstance(documento, dict) else []
		return {str(i) for i in lista} if isinstance(lista, list) else set()

	def _guardar_instalados(self, registro: dict[str, dict[str, Any]], quitados: set[str] | None = None) -> None:
		quitados = (self.quitados() if quitados is None else quitados) - set(registro)
		cifrado.escribir_json(self._ruta_instalados(), {"formato": FORMATO, "instalados": registro, "quitados": sorted(quitados)}, protegido=self.compilado)

	def de_serie(self) -> dict[str, int]:
		"""Componentes que ya venían con el juego: id -> versión."""
		try:
			documento = cifrado.leer_json(self.carpeta_datos / ARCHIVO_DE_SERIE)
		except (OSError, ValueError, cifrado.ErrorProteccion):
			return {}
		origen = documento.get("componentes", {}) if isinstance(documento, dict) else {}
		quitados = self.quitados()
		return {str(k): int(v) for k, v in origen.items() if isinstance(v, int) and str(k) not in quitados}

	def version_instalada(self, identificador: str) -> int:
		"""Versión instalada de un componente (0 si no lo está)."""
		propia = int(self.instalados().get(identificador, {}).get("version", 0))
		return max(propia, self.de_serie().get(identificador, 0))

	# --- Listado -----------------------------------------------------------------

	def estados(self, catalogo_: list[Componente]) -> list[EstadoComponente]:
		"""Situación de cada componente del catálogo."""
		propios = self.instalados()
		serie = self.de_serie()
		resultado: list[EstadoComponente] = []
		for componente in catalogo_:
			instalada = max(int(propios.get(componente.id, {}).get("version", 0)), serie.get(componente.id, 0))
			if not componente.compatible():
				estado = INCOMPATIBLE if instalada < componente.version else INSTALADO
			elif instalada <= 0:
				estado = NO_INSTALADO
			elif instalada < componente.version:
				estado = ACTUALIZABLE
			else:
				estado = INSTALADO
			resultado.append(EstadoComponente(componente, instalada, estado, componente.id in serie and componente.id not in propios))
		return resultado

	def por_seccion(self, catalogo_: list[Componente]) -> dict[str, list[EstadoComponente]]:
		"""Componentes agrupados por tipo, en el orden de ``TIPOS`` y por nombre."""
		secciones: dict[str, list[EstadoComponente]] = {tipo: [] for tipo in TIPOS}
		for estado in self.estados(catalogo_):
			secciones[estado.componente.tipo].append(estado)
		for lista in secciones.values():
			lista.sort(key=lambda e: e.componente.nombre_en().lower())
		return secciones

	def pendientes(self, catalogo_: list[Componente], categorias: list[str] | None = None) -> tuple[list[EstadoComponente], list[EstadoComponente]]:
		"""(nuevos sin instalar, instalados con actualización) de las categorías que interesan."""
		interesan = set(categorias) if categorias is not None else set(TIPOS)
		estados = [e for e in self.estados(catalogo_) if e.componente.tipo in interesan]
		return [e for e in estados if e.estado == NO_INSTALADO], [e for e in estados if e.estado == ACTUALIZABLE]

	# --- Instalación -------------------------------------------------------------

	def comprobar_zip(self, paquete: zipfile.ZipFile, tipo: str) -> list[tuple[zipfile.ZipInfo, str]]:
		"""Valida todos los miembros: rutas seguras y solo dentro de las carpetas del tipo."""
		permitidas = TIPOS[tipo]
		validos: list[tuple[zipfile.ZipInfo, str]] = []
		for miembro, ruta in actualizador.miembros_seguros(paquete, 20000, 3 * 1024**3):
			if miembro.is_dir():
				continue
			relativa = ruta.as_posix()
			if not _dentro(relativa, permitidas):
				raise ErrorActualizacion("El componente intenta escribir fuera de su carpeta. No se ha instalado nada.")
			validos.append((miembro, relativa))
		if not validos:
			raise ErrorActualizacion("El componente está vacío.")
		return validos

	def instalar_zip(self, componente: Componente, ruta_zip: Path) -> ResultadoInstalacion:
		"""Instala un ZIP ya descargado y verificado."""
		preparacion = self.carpeta_descargas() / f"{componente.id}.preparando"
		actualizador._borrar(preparacion)
		anteriores = set(self.instalados().get(componente.id, {}).get("archivos", []))
		instalados: list[str] = []
		try:
			with zipfile.ZipFile(ruta_zip) as paquete:
				validos = self.comprobar_zip(paquete, componente.tipo)
				for miembro, relativa in validos:
					actualizador.extraer_miembro(paquete, miembro, preparacion / relativa)
			for _miembro, relativa in validos:
				origen = preparacion / relativa
				final = relativa
				if self.compilado and componente.tipo in ("mod", "escenario") and relativa.endswith(cifrado.EXT_CLARO):
					# Viene firmado por quien publica: se guarda protegido, como exige el juego compilado.
					datos = origen.read_bytes()
					if not cifrado.esta_protegido(datos):
						origen.write_bytes(cifrado.proteger(datos))
					final = relativa[: -len(cifrado.EXT_CLARO)] + cifrado.EXT_PROTEGIDO
				destino = self.destino(final)
				destino.parent.mkdir(parents=True, exist_ok=True)
				gemelo = destino.with_suffix(cifrado.EXT_CLARO if destino.suffix == cifrado.EXT_PROTEGIDO else cifrado.EXT_PROTEGIDO)
				if destino.suffix in (cifrado.EXT_CLARO, cifrado.EXT_PROTEGIDO) and gemelo.exists():
					gemelo.unlink()
				os.replace(origen, destino)
				instalados.append(final)
		except zipfile.BadZipFile as error:
			raise ErrorActualizacion("El componente descargado está dañado.") from error
		except OSError as error:
			log.exception("No se pudo instalar el componente %s", componente.id)
			raise ErrorActualizacion("No se ha podido escribir el componente en el disco.") from error
		finally:
			actualizador._borrar(preparacion)
		# Lo que la versión anterior instaló y esta ya no trae, y lo que el componente pide borrar.
		sobrantes = (anteriores - set(instalados)) | {r for r in componente.borra if _dentro(r, TIPOS[componente.tipo])}
		for relativa in sorted(sobrantes - set(instalados)):
			self._quitar(relativa)
		registro = self.instalados()
		registro[componente.id] = {"version": componente.version, "tipo": componente.tipo, "nombre": componente.nombre, "archivos": sorted(instalados)}
		self._guardar_instalados(registro)
		log.info("Componente instalado: %s versión %s (%s archivos)", componente.id, componente.version, len(instalados))
		return ResultadoInstalacion(componente.id, componente.version, sorted(instalados), componente.tipo in CON_REINICIO)

	def instalar(self, componente: Componente, progreso: Progreso | None = None, cancelado: Callable[[], bool] | None = None,
			abrir: Abridor | None = None) -> ResultadoInstalacion:
		"""Descarga, verifica e instala (o actualiza) un componente."""
		if componente.tipo not in TIPOS:
			raise ErrorActualizacion("Este componente es de una clase que esta versión del juego no conoce.")
		if not componente.compatible():
			raise ErrorActualizacion("Este componente necesita una versión más nueva del juego.")
		destino = self.carpeta_descargas() / componente.archivo
		if actualizador.espacio_libre(destino.parent) < componente.tamano * 3 + actualizador.MARGEN_DISCO:
			raise ErrorActualizacion("No hay sitio en el disco para instalar el componente.")
		try:
			paquete = red.descargar(componente.urls, destino, componente.sha256, componente.tamano, progreso, cancelado, abrir)
		except red.Cancelado:
			raise
		except ErrorRed as error:
			raise ErrorActualizacion(str(error)) from error
		try:
			return self.instalar_zip(componente, paquete)
		finally:
			try:
				paquete.unlink()
			except OSError:
				log.debug("No se pudo borrar la descarga del componente", exc_info=True)

	def _quitar(self, relativa: str) -> bool:
		"""Borra un archivo instalado y las carpetas que queden vacías, sin salir de ``data``."""
		destino = self.destino(relativa)
		quitado = False
		try:
			if destino.is_file():
				destino.unlink()
				quitado = True
		except OSError:
			log.warning("No se pudo borrar %s", relativa, exc_info=True)
			return False
		topes = {self.carpeta_datos.resolve(), self.carpeta_mods.resolve()}
		carpeta = destino.parent
		# Solo se suben niveles dentro de la carpeta del tipo; nunca se borra data ni la carpeta de mods.
		for _nivel in range(len(PurePosixPath(relativa).parts) - 3):
			try:
				if carpeta.resolve() in topes or any(carpeta.iterdir()):
					break
				carpeta.rmdir()
			except OSError:
				break
			carpeta = carpeta.parent
		return quitado

	def desinstalar(self, identificador: str) -> list[str]:
		"""Quita un componente instalado por el jugador. Devuelve los archivos borrados."""
		registro = self.instalados()
		ficha = registro.get(identificador)
		if ficha is None:
			if identificador in self.de_serie():
				raise ErrorActualizacion("Este componente viene con el juego y no se puede desinstalar.")
			raise ErrorActualizacion("Ese componente no está instalado.")
		permitidas = TIPOS.get(str(ficha.get("tipo")), ())
		borrados = [r for r in sorted(ficha.get("archivos", []), reverse=True) if isinstance(r, str) and _dentro(r, permitidas) and self._quitar(r)]
		del registro[identificador]
		# Si además venía con el juego, se apunta como quitado: si no, volvería a contar como instalado.
		self._guardar_instalados(registro, self.quitados() | {identificador})
		log.info("Componente desinstalado: %s (%s archivos)", identificador, len(borrados))
		return borrados

	def actualizar_instalados(self, catalogo_: list[Componente], abrir: Abridor | None = None,
			cancelado: Callable[[], bool] | None = None) -> tuple[list[ResultadoInstalacion], list[tuple[str, str]]]:
		"""Pone al día los componentes ya instalados. Devuelve (hechos, [(id, error)])."""
		hechos: list[ResultadoInstalacion] = []
		fallos: list[tuple[str, str]] = []
		for estado in self.estados(catalogo_):
			if estado.estado != ACTUALIZABLE:
				continue
			if cancelado and cancelado():
				break
			try:
				hechos.append(self.instalar(estado.componente, None, cancelado, abrir))
			except red.Cancelado:
				break
			except ErrorActualizacion as error:
				fallos.append((estado.componente.id, str(error)))
		return hechos, fallos


def _dentro(relativa: str, permitidas: tuple[str, ...]) -> bool:
	"""¿Cae la ruta dentro de alguna carpeta permitida, sin trucos?"""
	ruta = PurePosixPath(relativa.replace("\\", "/"))
	if ruta.is_absolute() or ".." in ruta.parts or ":" in relativa:
		return False
	texto = ruta.as_posix()
	for permitida in permitidas:
		# Tiene que haber algo después de la carpeta: no se sustituye la carpeta entera por un archivo.
		if texto.startswith(permitida) and len(texto) > len(permitida):
			return True
	return False


# --- Catálogo ------------------------------------------------------------------

def url_catalogo(fuente: str = "github", url_personalizada: str = "") -> str:
	"""Dirección del catálogo según las opciones de actualización."""
	if fuente == "personalizada" and url_personalizada.strip():
		try:
			return urllib.parse.urljoin(red.comprobar_url(url_personalizada), "componentes/componentes.json")
		except ErrorRed as error:
			raise ErrorActualizacion(str(error)) from error
	return URL_GITHUB


def interpretar(manifiesto: Any, url_del_catalogo: str = "", claves: tuple[str, ...] | None = None) -> list[Componente]:
	"""Verifica la firma del catálogo y devuelve sus componentes válidos (los inválidos se saltan)."""
	if not firma.verificar(manifiesto, claves):
		raise ErrorActualizacion("El catálogo de componentes no está firmado por el autor del juego. No se instala nada.")
	if int(manifiesto.get("formato", 1)) > FORMATO:
		raise ErrorActualizacion("El catálogo de componentes es para una versión más nueva del juego.")
	componentes: list[Componente] = []
	vistos: set[str] = set()
	for entrada in manifiesto.get("componentes", []):
		componente = _componente_de(entrada, url_del_catalogo)
		if componente is None or componente.id in vistos:
			log.warning("Entrada de componente no válida, se ignora: %s", entrada.get("id") if isinstance(entrada, dict) else "?")
			continue
		vistos.add(componente.id)
		componentes.append(componente)
	return componentes


def _componente_de(entrada: Any, url_del_catalogo: str) -> Componente | None:
	"""Valida una entrada del catálogo."""
	if not isinstance(entrada, dict):
		return None
	identificador = entrada.get("id")
	tipo = entrada.get("tipo")
	version = entrada.get("version")
	tamano = entrada.get("size")
	if not isinstance(identificador, str) or not identificador or not all(c.isalnum() or c in "_-" for c in identificador) or len(identificador) > 80:
		return None
	if tipo not in TIPOS or not isinstance(version, int) or isinstance(version, bool) or version < 1:
		return None
	if not actualizador.nombre_seguro(entrada.get("file")) or not actualizador._es_hex(entrada.get("sha256"), 64):
		return None
	if not isinstance(tamano, int) or isinstance(tamano, bool) or not (0 < tamano <= red.MAX_DESCARGA):
		return None
	urls = actualizador.urls_de(entrada, url_del_catalogo)
	if not urls:
		return None

	def textos(clave: str) -> dict[str, str]:
		valor = entrada.get(clave)
		return {str(k): str(v) for k, v in valor.items()} if isinstance(valor, dict) else {}

	novedades = [n for n in entrada.get("novedades", []) if isinstance(n, dict) and isinstance(n.get("version"), int)] if isinstance(entrada.get("novedades"), list) else []
	borra = [str(r) for r in entrada.get("borra", []) if isinstance(r, str)] if isinstance(entrada.get("borra"), list) else []
	return Componente(id=identificador, tipo=tipo, nombre=str(entrada.get("nombre", identificador)), descripcion=str(entrada.get("descripcion", "")),
		version=version, archivo=entrada["file"], sha256=str(entrada["sha256"]).lower(), tamano=tamano, urls=urls,
		requiere_juego=str(entrada.get("requiere_juego", "")), borra=borra, novedades=novedades, nombres=textos("nombres"),
		descripciones=textos("descripciones"), autor=str(entrada.get("autor", "")), licencia=str(entrada.get("licencia", "")))


def catalogo(fuente: str = "github", url_personalizada: str = "", abrir: Abridor | None = None, claves: tuple[str, ...] | None = None) -> list[Componente]:
	"""Descarga y verifica el catálogo de componentes."""
	url = url_catalogo(fuente, url_personalizada)
	try:
		manifiesto = red.leer_json(url, abrir, 2 * 1024 * 1024)
	except ErrorRed as error:
		raise ErrorActualizacion(str(error)) from error
	return interpretar(manifiesto, url, claves)


def reinicio_necesario(tipo: str) -> bool:
	"""¿Hay que reiniciar el juego para que se note un componente de este tipo?"""
	return tipo in CON_REINICIO


def resumen_pendientes(nuevos: list[EstadoComponente], actualizables: list[EstadoComponente]) -> str:
	"""Frase para avisar al arrancar, o cadena vacía si no hay nada."""
	trozos: list[str] = []
	if actualizables:
		trozos.append(i18n.tr("{n} componentes instalados tienen versión nueva", n=len(actualizables)) if len(actualizables) != 1 else i18n.tr("Un componente instalado tiene versión nueva"))
	if nuevos:
		trozos.append(i18n.tr("hay {n} componentes nuevos para descargar", n=len(nuevos)) if len(nuevos) != 1 else i18n.tr("hay un componente nuevo para descargar"))
	if not trozos:
		return ""
	frase = ", ".join(trozos)
	return frase[:1].upper() + frase[1:] + i18n.tr(". Están en el menú principal, en Componentes y actualizaciones.")
