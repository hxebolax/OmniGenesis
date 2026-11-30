"""Gestor de mods: listar, diagnosticar, activar, instalar, desinstalar y exportar.

Un mod es una carpeta ``data/mods/<id>/`` con:

- ``mod.json`` (o ``mod.omd``): el manifiesto.
- ``contenido/*.json``: secciones de contenido, con el mismo formato que las del juego.
- ``idiomas/<código>/*.json``: traducciones de sus textos.
- ``sonidos/`` y ``voces/``: audio propio, opcional.

**Modelo de confianza.** Un mod es solo datos. El juego nunca importa ni ejecuta nada de un
mod: lee JSON, lo valida contra los esquemas de ``nucleo.datos`` y lo fusiona por
identificador. Al instalar desde un ZIP solo se admiten extensiones de datos y de audio
(``EXTENSIONES``); cualquier otra cosa hace que se rechace el ZIP entero. Un mod puede
desequilibrar una partida, pero no puede ejecutar código ni escribir fuera de su carpeta.

**Un mod con errores no rompe nada.** Se valida entero en una carpeta temporal antes de
copiarlo; si falla, la instalación queda como estaba y se devuelve el diagnóstico. Si un mod ya
instalado deja de ser válido, el juego lo salta y lo dice.

En el juego compilado los mods van protegidos (``.omd``): se crean y se guardan con el editor.
Un ZIP con ``.json`` escritos a mano se rechaza, salvo que venga firmado como componente.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from ..config import Config, cfg
from ..nucleo import cifrado, datos, i18n, rutas
from . import actualizador
from .actualizador import ErrorActualizacion

log = logging.getLogger(__name__)

CLAVE_DESACTIVADOS = "mods.desactivados"
CLAVE_ORDEN = "mods.orden"
# Lo único que puede traer un mod. Nada ejecutable.
EXTENSIONES = (".json", ".omd", ".ogg", ".wav", ".flac", ".mp3", ".txt", ".md", ".safetensors")
CARPETAS = ("contenido", "idiomas", "sonidos", "voces", "musica", "docs")
MAX_ARCHIVOS = 5000
MAX_TAMANO = 1024**3
A_MANO = i18n.es("Este mod está escrito a mano. Ábrelo con el editor del juego y guárdalo para poder usarlo.")


class ErrorMod(Exception):
	"""No se puede hacer lo pedido con el mod. ``diagnostico`` lista los problemas, uno por línea."""

	def __init__(self, mensaje: str, diagnostico: list[str] | None = None) -> None:
		super().__init__(mensaje)
		self.diagnostico = diagnostico or []


@dataclass
class InfoMod:
	"""Un mod instalado, con todo lo que la pantalla de mods necesita decir."""

	id: str
	nombre: str
	version: str
	autor: str
	descripcion: str
	carpeta: str
	activo: bool
	cargado: bool
	orden: int = -1
	errores: list[str] = field(default_factory=list)
	dependencias: list[str] = field(default_factory=list)
	conflictos: list[str] = field(default_factory=list)
	secciones: dict[str, int] = field(default_factory=dict)
	idiomas: list[str] = field(default_factory=list)
	requiere_juego: str = ""

	def estado(self) -> str:
		"""«activo», «desactivado» o «con errores», en español traducible."""
		if not self.activo:
			return i18n.es("desactivado")
		return i18n.es("activo") if self.cargado else i18n.es("con errores")


def desactivados(config: Config | None = None) -> set[str]:
	"""Identificadores de los mods que el jugador ha desactivado."""
	return set((config or cfg()).get(CLAVE_DESACTIVADOS))


def _contar_secciones(carpeta: Path) -> dict[str, int]:
	"""Cuántos elementos aporta el mod a cada sección (sin validar)."""
	cuenta: dict[str, int] = {}
	for archivo in cifrado.archivos_de_datos(carpeta / "contenido"):
		try:
			documento = cifrado.leer_json(archivo)
		except (OSError, ValueError, cifrado.ErrorProteccion):
			continue
		if isinstance(documento, dict) and isinstance(documento.get("seccion"), str):
			elementos = documento.get("elementos", [])
			cuenta[documento["seccion"]] = cuenta.get(documento["seccion"], 0) + (len(elementos) if isinstance(elementos, list) else 0)
	return cuenta


def _idiomas_de(carpeta: Path) -> list[str]:
	"""Idiomas a los que el mod trae traducción."""
	base = carpeta / "idiomas"
	return sorted(sub.name for sub in base.iterdir() if sub.is_dir()) if base.is_dir() else []


def listar(config: Config | None = None, carpeta_mods: Path | None = None, carpeta_base: Path | None = None) -> list[InfoMod]:
	"""Todos los mods instalados con su diagnóstico completo (se carga el contenido para comprobarlos)."""
	apagados = desactivados(config)
	carpeta = carpeta_mods or rutas.mods()
	try:
		contenido = datos.cargar(True, carpeta_base, carpeta, apagados, orden=orden_elegido(config))
		fichas = contenido.mods
	except datos.ErrorContenido as error:
		# El contenido de serie está roto: se listan igualmente los mods, sin poder validarlos.
		log.error("No se puede validar los mods: %s", error)
		fichas = datos.listar_mods(carpeta, apagados)
	orden = [f.id for f in datos.ordenar_mods([_copia_ficha(f) for f in fichas], orden_elegido(config))]
	infos: list[InfoMod] = []
	for ficha in fichas:
		ruta = Path(ficha.carpeta)
		infos.append(InfoMod(id=ficha.id, nombre=i18n.tr(ficha.nombre), version=ficha.version, autor=ficha.autor, descripcion=ficha.descripcion,
			carpeta=ficha.carpeta, activo=ficha.activo, cargado=ficha.activo and not ficha.errores,
			orden=orden.index(ficha.id) if ficha.id in orden and ficha.activo and not ficha.errores else -1,
			errores=list(dict.fromkeys(ficha.errores)), dependencias=list(ficha.dependencias), conflictos=list(ficha.conflictos),
			secciones=_contar_secciones(ruta), idiomas=_idiomas_de(ruta), requiere_juego=ficha.requiere_juego))
	infos.sort(key=lambda m: (m.orden < 0, m.orden, m.nombre.lower()))
	return infos


def orden_elegido(config: Config | None = None) -> list[str]:
	"""Orden de carga que ha elegido el jugador (puede estar vacío: entonces manda el alfabético)."""
	return [str(i) for i in ((config or cfg()).get(CLAVE_ORDEN) or [])]


def mover(identificador: str, pasos: int, config: Config | None = None, carpeta_mods: Path | None = None,
		carpeta_base: Path | None = None) -> tuple[bool, str]:
	"""Sube (``pasos`` negativo) o baja un mod en el orden de carga. Devuelve si se ha movido y la explicación.

	Las dependencias mandan: un mod nunca queda por delante de otro del que depende.
	"""
	config = config or cfg()
	infos = [m for m in listar(config, carpeta_mods, carpeta_base) if m.orden >= 0]
	actual = [m.id for m in infos]
	if identificador not in actual:
		return False, i18n.tr("Ese mod no se está cargando, así que no tiene posición. Actívalo o corrige sus errores primero.")
	lugar = actual.index(identificador)
	destino = lugar + (1 if pasos > 0 else -1)
	if destino < 0:
		return False, i18n.tr("Ya es el primero en cargarse.")
	if destino >= len(actual):
		return False, i18n.tr("Ya es el último en cargarse.")
	deseado = list(actual)
	deseado[lugar], deseado[destino] = deseado[destino], deseado[lugar]
	fichas = [_copia_ficha(f) for f in datos.listar_mods(carpeta_mods or rutas.mods(), desactivados(config))]
	real = [f.id for f in datos.ordenar_mods(fichas, deseado) if f.id in actual]
	nombres = {m.id: m.nombre for m in infos}
	if real == actual:
		otro = actual[destino]
		if pasos < 0:
			return False, i18n.tr("No puede cargarse antes que {otro}, porque depende de él.", otro=nombres[otro])
		return False, i18n.tr("No puede cargarse después de {otro}, porque {otro} depende de él.", otro=nombres[otro])
	config.poner(CLAVE_ORDEN, deseado)
	return True, i18n.tr("{nombre} se carga ahora en la posición {n} de {total}.", nombre=nombres[identificador], n=real.index(identificador) + 1, total=len(real))


def _copia_ficha(ficha: datos.FichaMod) -> datos.FichaMod:
	"""Copia de una ficha sin sus errores de carga, para recalcular solo el orden."""
	return datos.FichaMod(id=ficha.id, nombre=ficha.nombre, version=ficha.version, dependencias=list(ficha.dependencias),
		conflictos=list(ficha.conflictos), cargar_despues_de=list(ficha.cargar_despues_de), carpeta=ficha.carpeta, activo=ficha.activo,
		errores=[])


def activar(identificador: str, activo: bool, config: Config | None = None, carpeta_mods: Path | None = None) -> list[str]:
	"""Activa o desactiva un mod sin borrar nada. Devuelve avisos (mods que dependen de él, conflictos).

	El cambio se nota al reiniciar el juego o al cargar el contenido de nuevo.
	"""
	config = config or cfg()
	fichas = {f.id: f for f in datos.listar_mods(carpeta_mods or rutas.mods(), desactivados(config))}
	if identificador not in fichas:
		raise ErrorMod("Ese mod no está instalado.")
	apagados = desactivados(config)
	avisos: list[str] = []
	if activo:
		apagados.discard(identificador)
		ficha = fichas[identificador]
		for dependencia in ficha.dependencias:
			if dependencia not in fichas:
				avisos.append(i18n.tr("Le falta el mod «{mod}», del que depende; no se cargará hasta que lo instales.", mod=dependencia))
			elif dependencia in apagados:
				avisos.append(i18n.tr("Depende del mod «{mod}», que está desactivado.", mod=fichas[dependencia].nombre))
		for conflicto in ficha.conflictos:
			if conflicto in fichas and conflicto not in apagados:
				avisos.append(i18n.tr("No puede cargarse a la vez que «{mod}»: desactiva uno de los dos.", mod=fichas[conflicto].nombre))
		for otra in fichas.values():
			# El conflicto puede declararlo el otro mod: entonces es el otro el que deja de cargarse.
			if identificador in otra.conflictos and otra.id != identificador and otra.id not in apagados:
				avisos.append(i18n.tr("El mod «{mod}» no puede cargarse a la vez que este y dejará de cargarse.", mod=otra.nombre))
	else:
		apagados.add(identificador)
		for otra in fichas.values():
			if identificador in otra.dependencias and otra.id not in apagados:
				avisos.append(i18n.tr("El mod «{mod}» depende de este y dejará de cargarse.", mod=otra.nombre))
	config.poner(CLAVE_DESACTIVADOS, sorted(apagados))
	return avisos


# --- Instalación desde ZIP -----------------------------------------------------

def _extraer_mod(ruta_zip: Path, destino: Path) -> Path:
	"""Extrae un ZIP de mod a una carpeta temporal, con todas las comprobaciones. Devuelve la carpeta del mod."""
	try:
		with zipfile.ZipFile(ruta_zip) as paquete:
			try:
				seguros = actualizador.miembros_seguros(paquete, MAX_ARCHIVOS, MAX_TAMANO)
			except ErrorActualizacion as error:
				raise ErrorMod("El archivo del mod no es seguro y se ha rechazado.", [str(error)]) from error
			archivos = [(m, r) for m, r in seguros if not m.is_dir()]
			if not archivos:
				raise ErrorMod("El archivo del mod está vacío.")
			# El manifiesto puede estar en la raíz o dentro de una única carpeta.
			prefijo = 0
			if not any(len(r.parts) == 1 and r.name in ("mod.json", "mod.omd") for _m, r in archivos):
				raices = {r.parts[0] for _m, r in archivos}
				if len(raices) == 1 and any(len(r.parts) == 2 and r.name in ("mod.json", "mod.omd") for _m, r in archivos):
					prefijo = 1
				else:
					raise ErrorMod("El archivo no es un mod: no tiene manifiesto.", ["Falta mod.json en la raíz del ZIP."])
			problemas: list[str] = []
			for _miembro, ruta in archivos:
				interna = PurePosixPath(*ruta.parts[prefijo:])
				if interna.suffix.lower() not in EXTENSIONES:
					problemas.append(f"{interna.as_posix()}: los mods solo pueden traer datos y audio, no archivos «{interna.suffix or 'sin extensión'}».")
				elif len(interna.parts) > 1 and interna.parts[0] not in CARPETAS:
					problemas.append(f"{interna.as_posix()}: la carpeta «{interna.parts[0]}» no es de un mod.")
			if problemas:
				raise ErrorMod("El mod trae archivos que no se admiten y se ha rechazado.", problemas)
			carpeta = destino / "extraido"
			for miembro, ruta in archivos:
				try:
					actualizador.extraer_miembro(paquete, miembro, carpeta.joinpath(*ruta.parts[prefijo:]))
				except ErrorActualizacion as error:
					raise ErrorMod("El archivo del mod no es seguro y se ha rechazado.", [str(error)]) from error
			return carpeta
	except zipfile.BadZipFile as error:
		raise ErrorMod("El archivo no es un ZIP válido o está dañado.") from error


def _proteger_carpeta(carpeta: Path, convertir: bool) -> list[str]:
	"""En el juego compilado: comprueba que los JSON del mod van protegidos, o los convierte si viene firmado."""
	problemas: list[str] = []
	for archivo in sorted(carpeta.rglob("*.json")):
		crudo = archivo.read_bytes()
		if cifrado.esta_protegido(crudo):
			continue
		if not convertir:
			problemas.append(f"{archivo.relative_to(carpeta).as_posix()}: {A_MANO}")
			continue
		archivo.with_suffix(cifrado.EXT_PROTEGIDO).write_bytes(cifrado.proteger(crudo))
		archivo.unlink()
	return problemas


def validar_carpeta(carpeta_mod: Path, carpeta_mods: Path | None = None, config: Config | None = None, carpeta_base: Path | None = None) -> tuple[datos.FichaMod, list[str]]:
	"""Valida un mod sin instalarlo: ficha, esquemas, referencias, dependencias y conflictos.

	Lo carga junto al contenido de serie y a los mods ya activos, en una copia temporal.
	"""
	ficha = datos.leer_ficha_mod(carpeta_mod)
	if ficha.errores:
		return ficha, list(ficha.errores)
	instalados = carpeta_mods or rutas.mods()
	apagados = desactivados(config) - {ficha.id}
	with tempfile.TemporaryDirectory(prefix="mod_", dir=rutas.asegurar(rutas.cache())) as temporal:
		ensayo = Path(temporal)
		if instalados.is_dir():
			for otra in datos.listar_mods(instalados, apagados):
				if otra.id == ficha.id or not otra.activo:
					continue
				origen = Path(otra.carpeta)
				copia = ensayo / origen.name
				copia.mkdir()
				manifiesto = cifrado.variante(origen / "mod.json")
				if manifiesto is not None:
					shutil.copy2(manifiesto, copia / manifiesto.name)
				if (origen / "contenido").is_dir():
					shutil.copytree(origen / "contenido", copia / "contenido")
		nombre = ficha.id if re.match(r"^[a-z0-9_]+$", ficha.id) else "mod_nuevo"
		shutil.copytree(carpeta_mod, ensayo / nombre, ignore=shutil.ignore_patterns("sonidos", "voces", "musica"))
		try:
			contenido = datos.cargar(True, carpeta_base, ensayo, apagados)
		except datos.ErrorContenido as error:
			return ficha, [f"No se puede comprobar el mod porque el contenido del juego tiene errores: {error}"]
		for cargada in contenido.mods:
			if cargada.id == ficha.id:
				# El audio que trae el mod (sonidos, música y voces) también se comprueba: debe ser audio de verdad.
				from ..audio import mods_audio
				cargada.errores.extend(mods_audio.validar(carpeta_mod))
				return cargada, list(dict.fromkeys(cargada.errores))
	return ficha, ["El mod no se ha podido cargar."]


def instalar_zip(ruta_zip: Path, config: Config | None = None, carpeta_mods: Path | None = None, compilado: bool | None = None,
		firmado: bool = False, carpeta_base: Path | None = None) -> datos.FichaMod:
	"""Instala (o actualiza) un mod desde un ZIP local, validándolo entero antes de tocar nada.

	Lanza ``ErrorMod`` con el diagnóstico si el mod no es válido; en ese caso la instalación
	queda exactamente como estaba.
	"""
	compilado = cifrado.COMPILADO if compilado is None else compilado
	destino_mods = carpeta_mods or rutas.mods()
	with tempfile.TemporaryDirectory(prefix="zip_", dir=rutas.asegurar(rutas.cache())) as temporal:
		extraido = _extraer_mod(ruta_zip, Path(temporal))
		if compilado:
			a_mano = _proteger_carpeta(extraido, firmado)
			if a_mano:
				raise ErrorMod(i18n.tr(A_MANO), a_mano)
		ficha, errores = validar_carpeta(extraido, destino_mods, config, carpeta_base)
		if errores:
			raise ErrorMod("El mod tiene errores y no se ha instalado.", errores)
		final = destino_mods / ficha.id
		destino_mods.mkdir(parents=True, exist_ok=True)
		apartado = destino_mods / f".{ficha.id}.anterior"
		actualizador._borrar(apartado)
		try:
			if final.exists():
				os.replace(final, apartado)
			shutil.move(str(extraido), str(final))
		except OSError as error:
			# Se deja como estaba: si el nuevo no ha entrado, vuelve el anterior.
			if not final.exists() and apartado.exists():
				os.replace(apartado, final)
			log.exception("No se pudo instalar el mod %s", ficha.id)
			raise ErrorMod("No se ha podido copiar el mod a la carpeta de mods.") from error
		actualizador._borrar(apartado)
	ficha.carpeta = str(final)
	log.info("Mod instalado: %s %s", ficha.id, ficha.version)
	return ficha


def desinstalar(identificador: str, config: Config | None = None, carpeta_mods: Path | None = None) -> None:
	"""Borra un mod instalado. Las partidas que lo usaban avisarán al cargarse."""
	config = config or cfg()
	for ficha in datos.listar_mods(carpeta_mods or rutas.mods()):
		if ficha.id == identificador:
			try:
				actualizador._borrar(Path(ficha.carpeta))
			except OSError as error:
				raise ErrorMod("No se ha podido borrar la carpeta del mod.") from error
			apagados = desactivados(config)
			if identificador in apagados:
				apagados.discard(identificador)
				config.poner(CLAVE_DESACTIVADOS, sorted(apagados))
			log.info("Mod desinstalado: %s", identificador)
			return
	raise ErrorMod("Ese mod no está instalado.")


def exportar(identificador: str, destino: Path, carpeta_mods: Path | None = None) -> Path:
	"""Empaqueta un mod en ``<destino>/<id>_<versión>.zip`` para compartirlo."""
	for ficha in datos.listar_mods(carpeta_mods or rutas.mods()):
		if ficha.id != identificador:
			continue
		carpeta = Path(ficha.carpeta)
		version = "".join(c for c in ficha.version if c.isalnum() or c in "._-") or "1"
		destino.mkdir(parents=True, exist_ok=True)
		salida = destino / f"{ficha.id}_{version}.zip"
		with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as paquete:
			for archivo in sorted(carpeta.rglob("*")):
				if archivo.is_file() and archivo.suffix.lower() in EXTENSIONES:
					paquete.write(archivo, (PurePosixPath(ficha.id) / archivo.relative_to(carpeta).as_posix()).as_posix())
		return salida
	raise ErrorMod("Ese mod no está instalado.")


# --- Partidas ------------------------------------------------------------------

def _partir(entrada: str) -> tuple[str, str]:
	"""«id@versión» en sus dos partes."""
	identificador, _arroba, version = entrada.partition("@")
	return identificador, version


def compatibilidad(mods_de_la_partida: list[str], mods_actuales: list[str], nombres: dict[str, str] | None = None) -> list[str]:
	"""Diferencias entre los mods con los que se guardó una partida y los activos ahora.

	Devuelve frases ya traducidas; lista vacía si coinciden. Se enseña antes de cargar.
	"""
	guardados = dict(_partir(e) for e in mods_de_la_partida)
	actuales = dict(_partir(e) for e in mods_actuales)
	diferencias: list[str] = []
	for identificador, version in sorted(guardados.items()):
		if identificador not in actuales:
			diferencias.append(i18n.tr("La partida usaba el mod «{mod}» versión {version}, que ahora no está activo. Lo que ese mod añadía puede faltar.", mod=i18n.tr((nombres or {}).get(identificador, identificador)), version=version))
		elif actuales[identificador] != version:
			diferencias.append(i18n.tr("El mod «{mod}» ha cambiado de la versión {antes} a la {ahora}.", mod=identificador, antes=version, ahora=actuales[identificador]))
	for identificador, version in sorted(actuales.items()):
		if identificador not in guardados:
			diferencias.append(i18n.tr("Ahora está activo el mod «{mod}» versión {version}, que la partida no usaba.", mod=identificador, version=version))
	return diferencias


def explicar(info: InfoMod, nombres: dict[str, str] | None = None) -> str:
	"""Ficha hablada de un mod: qué es, qué trae y, si no carga, por qué.

	``nombres`` (identificador -> nombre) permite nombrar los mods de los que depende.
	"""
	from ..editor.modelo import titulo_seccion

	nombres = nombres or {}
	trozos = [i18n.tr("{nombre}, versión {version}, {estado}.", nombre=info.nombre, version=info.version, estado=i18n.tr(info.estado()))]
	if info.autor:
		trozos.append(i18n.tr("Autor: {autor}.", autor=info.autor))
	if info.descripcion:
		trozos.append(i18n.tr(info.descripcion))
	if info.secciones:
		detalle = ", ".join(f"{i18n.tr(titulo_seccion(seccion)).lower()} ({cantidad})" for seccion, cantidad in sorted(info.secciones.items()))
		trozos.append(i18n.tr("Aporta: {detalle}.", detalle=detalle))
	if info.dependencias:
		trozos.append(i18n.tr("Depende de: {mods}.", mods=", ".join(nombres.get(d, d) for d in info.dependencias)))
	if info.conflictos:
		trozos.append(i18n.tr("Incompatible con: {mods}.", mods=", ".join(nombres.get(d, d) for d in info.conflictos)))
	if info.orden >= 0:
		trozos.append(i18n.tr("Se carga en la posición {n}.", n=info.orden + 1))
	if info.errores:
		trozos.append(i18n.tr("No se carga por {n} problemas: {lista}", n=len(info.errores), lista=" ".join(info.errores)))
	return " ".join(trozos)
