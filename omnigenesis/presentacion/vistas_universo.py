"""Explorador textual del universo, hallazgos y candidatos de colonización.

El explorador es la representación principal del espacio: no hay mapa que mirar. Se baja por
niveles (universo, galaxia, sistema, cuerpo, región, asentamiento) y cada fila dice a qué
distancia y en qué dirección queda, cuánto se sabe de ella y con qué margen de error.

Solo enseña lo que el jugador conoce. En la fase biológica, sin civilización todavía, se
puede recorrer el sistema natal, que es el escenario de esa parte del juego.
"""

from __future__ import annotations

from typing import Any

from ..nucleo import comun, universo
from ..nucleo import espacio_comun as EC
from ..nucleo.i18n import es, numero, tr
from ..nucleo.sistemas import colonizacion, exploracion
from . import textos
from .modelo import Accion, Campo, Documento, Mensaje, Seccion, Vista
from .sesion import Sesion
from .vistas_general import notas

# Órdenes del núcleo que tienen pantalla en este módulo (lo comprueba una prueba).
ORDENES_CUBIERTAS = ("explorar_region", "observar", "estudiar_hallazgo", "descartar_hallazgo", "evaluar_destino")

FASES = ("biologica", "social")
NIVELES = {0: es("desconocido"), 1: es("detectado"), 2: es("cartografiado"), 3: es("estudiado")}
RAIZ = "universo"


# --- Lo que se sabe -----------------------------------------------------------------------

def nivel(s: Sesion, identificador: str) -> int:
	"""Cuánto sabe el jugador de un lugar: 0 nada, 1 detectado, 2 cartografiado, 3 estudiado."""
	p = s.partida
	jugador = s.jugador
	if jugador is None:
		# Sin civilización, el sistema natal es el escenario del juego y se conoce entero.
		if identificador in (RAIZ, "gal:0") or EC.id_sistema(identificador) == p.sistema_natal:
			return 3
		return 0
	sabido = exploracion.nivel(jugador, identificador)
	if identificador == p.cuerpo_natal:
		return max(sabido, 2)
	if identificador in (p.sistema_natal, EC.id_galaxia(p.sistema_natal), RAIZ):
		return max(sabido, 1)
	return sabido


def nivel_texto(valor: int) -> str:
	"""Nombre del nivel de conocimiento."""
	return tr(NIVELES.get(valor, "desconocido"))


def referencia(s: Sesion) -> str:
	"""Lugar desde el que se dan distancias y direcciones: el mundo de la capital o el natal."""
	jugador = s.jugador
	capital = comun.capital_de(s.mundo, jugador) if jugador is not None else None
	return capital.cuerpo if capital is not None else s.partida.cuerpo_natal


def estimacion(dato: Any, decimales: int = 1, porcentaje: bool = False) -> str:
	"""Un valor estimado con su margen de error dicho en palabras."""
	if not isinstance(dato, dict):
		return ""
	valor = float(dato.get("valor", 0.0))
	margen = float(dato.get("margen", 0.0))
	texto = textos.fraccion(valor) if porcentaje else numero(round(valor, decimales), decimales)
	if margen <= 1e-9:
		return texto
	error = textos.fraccion(margen) if porcentaje else numero(round(margen, decimales), decimales)
	return tr("{valor}, con un margen de más o menos {margen}", valor=texto, margen=error)


def distancia_texto(valor: float, unidad: str) -> str:
	"""Distancia con su unidad en palabras."""
	if not unidad:
		return tr("en el mismo mundo")
	return tr("{n} {unidad}", n=numero(round(valor, 2 if valor < 100 else 0), 2), unidad=tr(unidad))


def separacion(s: Sesion, desde: str, hasta: str) -> tuple[str, str]:
	"""Distancia y dirección en palabras entre dos lugares."""
	try:
		a = EC.lugar_universal(s.mundo, desde)
		b = EC.lugar_universal(s.mundo, hasta)
		if a == b:
			return tr("aquí mismo"), ""
		escala = EC.ambito(a, b)
		return distancia_texto(EC.distancia(s.mundo, a, b), EC.unidad(escala)), tr(universo.direccion(s.partida, a, b))
	except Exception:
		return "", ""


def nombre_lugar(s: Sesion, identificador: str) -> str:
	"""Nombre legible de cualquier identificador del universo o de un asentamiento."""
	p = s.partida
	if identificador in p.asentamientos:
		return p.asentamientos[identificador].nombre
	try:
		clase = identificador.split(":")[0]
		if clase == "gal":
			return universo.galaxia(p.semilla, int(identificador.split(":")[1]))["nombre"]
		if clase == "sis":
			return universo.sistema(p.semilla, identificador)["nombre"]
		if clase == "cue":
			return universo.cuerpo(p, identificador)["nombre"]
		if clase == "reg":
			biosfera = p.biosferas.get(EC.id_cuerpo(identificador))
			if biosfera and identificador in biosfera.habitats:
				return biosfera.habitats[identificador].nombre
	except Exception:
		pass
	return tr("el universo conocido") if identificador == RAIZ else identificador


def _tipo_cuerpo(tipo: str) -> str:
	return textos.clave_legible(str(tipo))


def _asentamientos_visibles(s: Sesion, cuerpo: str = "", region: str = "") -> list[Any]:
	"""Asentamientos propios o de pueblos con los que hay contacto, en un cuerpo o una región."""
	jugador = s.jugador
	if jugador is None:
		return []
	lista = []
	for a in s.partida.asentamientos.values():
		if a.abandonado or (cuerpo and a.cuerpo != cuerpo) or (region and a.region != region):
			continue
		if a.faccion == jugador.id or (jugador.relaciones.get(a.faccion) and jugador.relaciones[a.faccion].contacto):
			lista.append(a)
	return sorted(lista, key=lambda a: a.id)


# --- Hijos de cada nodo -------------------------------------------------------------------

def hijos(s: Sesion, identificador: str) -> list[str]:
	"""Lugares conocidos que cuelgan de un nodo del explorador."""
	p = s.partida
	jugador = s.jugador
	if identificador == RAIZ:
		natal = EC.id_galaxia(p.sistema_natal)
		conocidas = {natal}
		if jugador is not None:
			conocidas |= {i for i in jugador.conocido if i.startswith("gal:")} | {EC.id_galaxia(i) for i in jugador.conocido if i.split(":")[0] in ("sis", "cue")}
		return sorted(conocidas, key=lambda g: int(g.split(":")[1]))
	clase = identificador.split(":")[0]
	if clase == "gal":
		sistemas = {p.sistema_natal} if EC.id_galaxia(p.sistema_natal) == identificador else set()
		if jugador is not None:
			for conocido in jugador.conocido:
				if conocido.split(":")[0] in ("sis", "cue") and EC.id_galaxia(conocido) == identificador:
					sistemas.add(EC.id_sistema(conocido))
		return sorted(sistemas, key=lambda i: [int(x) for x in i.split(":")[1:]])
	if clase == "sis":
		cuerpos = universo.sistema(p.semilla, identificador)["cuerpos"]
		return [c for c in cuerpos if nivel(s, c) > 0 and not universo.cuerpo(p, c).get("padre")]
	if clase == "cue":
		lunas = [luna for luna in universo.cuerpo(p, identificador).get("lunas", []) if nivel(s, luna) > 0]
		biosfera = p.biosferas.get(identificador)
		regiones = [r for r in sorted(biosfera.habitats) if jugador is None or nivel(s, r) > 0] if biosfera and nivel(s, identificador) >= 2 else []
		return lunas + regiones
	if clase == "reg":
		return [a.id for a in _asentamientos_visibles(s, region=identificador)]
	return []


def _fila(s: Sesion, identificador: str) -> list[str]:
	"""Celdas de un lugar en la lista de su nivel."""
	p = s.partida
	sabido = nivel(s, identificador)
	if identificador in p.asentamientos:
		a = p.asentamientos[identificador]
		dueno = p.facciones.get(a.faccion)
		return [a.nombre, textos.clave_legible(a.tipo), dueno.nombre if dueno else "", textos.cantidad(a.cohortes.total()), str(sum(e.cantidad for e in a.edificios.values()))]
	clase = identificador.split(":")[0]
	distancia, direccion = separacion(s, referencia(s), identificador) if clase != "reg" else ("", "")
	if clase == "gal":
		real = universo.galaxia(p.semilla, int(identificador.split(":")[1]))
		return [real["nombre"], textos.clave_legible(str(real.get("tipo", ""))), nivel_texto(sabido), distancia, direccion, str(len(hijos(s, identificador)))]
	if clase == "sis":
		real = universo.sistema(p.semilla, identificador)
		return [real["nombre"], tr("estrella de clase {clase}", clase=_tipo_cuerpo(real["estrella"]["clase"]).lower()), nivel_texto(sabido), distancia, direccion, str(len(hijos(s, identificador)))]
	if clase == "cue":
		habitabilidad = ""
		orbita = ""
		jugador = s.jugador
		if jugador is not None:
			ficha = exploracion.conocido(s.mundo, jugador, identificador)
			orbita = estimacion(ficha.get("orbita_ua"), 2)
			habitabilidad = estimacion(ficha.get("habitabilidad"), porcentaje=True) if ficha.get("habitabilidad") else tr("sin datos")
		real = universo.cuerpo(p, identificador)
		if jugador is None:
			orbita = numero(round(real["orbita_ua"], 2), 2)
			habitabilidad = textos.fraccion(universo.habitabilidad(p, s.contenido, identificador, _linaje_jugador(s))[0])
		return [real["nombre"], _tipo_cuerpo(real["tipo"]), orbita, habitabilidad, nivel_texto(sabido), distancia, direccion]
	if clase == "reg":
		resumen = universo.resumen_region(p, identificador) or {}
		return [str(resumen.get("nombre", identificador)), textos.nombre(s.contenido, "habitats", str(resumen.get("tipo", ""))), textos.clave_legible(str(resumen.get("medio", ""))),
			tr("{n} grados", n=numero(round(float(resumen.get("temperatura", 0.0))))), str(len(_asentamientos_visibles(s, region=identificador))), nivel_texto(sabido)]
	return [identificador]


def _linaje_jugador(s: Sesion) -> Any:
	bio = s.partida.biosfera_natal()
	return bio.linajes.get(s.partida.linaje_jugador) if bio else None


COLUMNAS = {
	RAIZ: (es("Galaxia"), es("Tipo"), es("Conocimiento"), es("Distancia"), es("Dirección"), es("Sistemas conocidos")),
	"gal": (es("Sistema"), es("Estrella"), es("Conocimiento"), es("Distancia"), es("Dirección"), es("Cuerpos conocidos")),
	"sis": (es("Cuerpo"), es("Tipo"), es("Órbita en unidades astronómicas"), es("Habitabilidad estimada"), es("Conocimiento"), es("Distancia"), es("Dirección")),
	"cue": (es("Lugar"), es("Tipo"), es("Medio u órbita"), es("Temperatura o habitabilidad"), es("Asentamientos"), es("Conocimiento"), es("Dirección")),
	"reg": (es("Asentamiento"), es("Tipo"), es("Pueblo"), es("Población"), es("Edificios")),
}


# --- Descripciones ------------------------------------------------------------------------

def describir(s: Sesion, identificador: str) -> str:
	"""Texto completo de lo que se sabe de un lugar, con sus relaciones espaciales en palabras."""
	p = s.partida
	jugador = s.jugador
	if identificador in p.asentamientos:
		a = p.asentamientos[identificador]
		dueno = p.facciones.get(a.faccion)
		lineas = [tr("{lugar}: {tipo} de {pueblo}, con {poblacion} habitantes, en {region}.", lugar=a.nombre, tipo=textos.clave_legible(a.tipo), pueblo=dueno.nombre if dueno else tr("nadie"),
			poblacion=textos.cantidad(a.cohortes.total()), region=nombre_lugar(s, a.region))]
		if jugador is not None and a.faccion == jugador.id and a.edificios:
			lineas.append(tr("Instalaciones: {lista}.", lista=", ".join(f"{e.cantidad} {textos.nombre(s.contenido, 'edificios', i).lower()}" for i, e in sorted(a.edificios.items()) if e.cantidad)))
		return "\n".join(lineas)
	sabido = nivel(s, identificador)
	if sabido <= 0:
		return tr("No sabes nada de este lugar.")
	clase = identificador.split(":")[0]
	distancia, direccion = separacion(s, referencia(s), identificador)
	lineas: list[str] = []
	if clase == "gal":
		real = universo.galaxia(p.semilla, int(identificador.split(":")[1]))
		lineas.append(tr("Galaxia {nombre}, de tipo {tipo}.", nombre=real["nombre"], tipo=textos.clave_legible(str(real.get("tipo", ""))).lower()))
		if sabido >= 2:
			lineas.append(tr("Tiene unos {n} sistemas estelares.", n=numero(real.get("num_sistemas", 0))))
		lineas.append(tr("Conoces {n} de sus sistemas.", n=len(hijos(s, identificador))))
	elif clase == "sis":
		if jugador is None or sabido >= 2:
			dato = universo.describir_sistema(p, identificador)
			lineas.append(textos.rellenar(*dato["resumen"]))
			estrella = dato["estrella"]
			lineas.append(tr("La estrella tiene {masa} masas solares y {luminosidad} veces la luminosidad del Sol.", masa=numero(round(float(estrella.get("masa", 0.0)), 2), 2), luminosidad=numero(round(float(estrella.get("luminosidad", 0.0)), 2), 2)))
			if dato.get("objetos"):
				lineas.append(tr("Otros objetos del sistema: {lista}.", lista=", ".join(_nombre_objeto(o) for o in dato["objetos"])))
		else:
			real = universo.sistema(p.semilla, identificador)
			lineas.append(tr("Sistema {nombre}: solo se ha detectado su estrella, de clase {clase}. Sus cuerpos están por descubrir.", nombre=real["nombre"], clase=_tipo_cuerpo(real["estrella"]["clase"]).lower()))
		conocidos = hijos(s, identificador)
		if conocidos:
			lineas.append(tr("Cuerpos conocidos, de dentro hacia fuera: {lista}.", lista=", ".join(nombre_lugar(s, c) for c in conocidos)))
	elif clase == "cue":
		real = universo.cuerpo(p, identificador)
		if jugador is None or sabido >= 3:
			lineas.append(textos.rellenar(*universo.describir_cuerpo(p, identificador)["resumen"]))
		if jugador is not None:
			ficha = exploracion.conocido(s.mundo, jugador, identificador)
			if sabido < 3:
				lineas.append(tr("{nombre}: cuerpo {tipo}, a {orbita} unidades astronómicas de su estrella.", nombre=real["nombre"], tipo=_tipo_cuerpo(real["tipo"]), orbita=estimacion(ficha.get("orbita_ua"), 2)))
			if sabido >= 2:
				if sabido < 3:
					lineas.append(tr("Gravedad {gravedad} g. Temperatura {temperatura} grados. Presión {presion} atmósferas. Agua {agua}.", gravedad=estimacion(ficha.get("gravedad"), 2),
						temperatura=estimacion(ficha.get("temperatura"), 0), presion=estimacion(ficha.get("presion"), 2), agua=estimacion(ficha.get("agua"), porcentaje=True)))
				lineas.append(tr("Habitabilidad para tu especie: {valor}.", valor=estimacion(ficha.get("habitabilidad"), porcentaje=True)))
				if ficha.get("factores_habitabilidad"):
					lineas.append(tr("Por factores: {lista}.", lista=", ".join(f"{tr(nombre)} {textos.fraccion(valor)}" for nombre, valor in ficha["factores_habitabilidad"])))
				if ficha.get("recursos"):
					lineas.append(tr("Recursos detectados, por abundancia: {lista}.", lista=", ".join(f"{textos.nombre(s.contenido, 'recursos', r).lower()} {estimacion(e, porcentaje=True)}" for r, e in ficha["recursos"].items())))
				habitado = [p.facciones[f].nombre for f in ficha.get("habitado_por", []) if f in p.facciones]
				if habitado:
					lineas.append(tr("Habitado por: {pueblos}.", pueblos=", ".join(habitado)))
			else:
				lineas.append(tr("Solo está detectado: hay que cartografiarlo con telescopios o una sonda para saber cómo es."))
			if ficha.get("hallazgos"):
				lineas.append(tr("Hay {n} hallazgos sin resolver en este lugar.", n=len(ficha["hallazgos"])))
		else:
			valor, factores = universo.habitabilidad(p, s.contenido, identificador, _linaje_jugador(s))
			lineas.append(tr("Habitabilidad: {valor}. Por factores: {lista}.", valor=textos.fraccion(valor), lista=", ".join(f"{tr(nombre)} {textos.fraccion(factor)}" for nombre, factor in factores)))
		if real.get("padre"):
			lineas.append(tr("Es una luna de {padre}.", padre=nombre_lugar(s, real["padre"])))
		lunas = [nombre_lugar(s, luna) for luna in real.get("lunas", []) if nivel(s, luna) > 0]
		if lunas:
			lineas.append(tr("Lunas conocidas: {lista}.", lista=", ".join(lunas)))
	elif clase == "reg":
		resumen = universo.resumen_region(p, identificador)
		if resumen is None:
			return tr("No sabes nada de este lugar.")
		lineas.append(tr("Región {nombre}: {tipo}, medio {medio}, temperatura media {temperatura} grados.", nombre=resumen["nombre"], tipo=textos.nombre(s.contenido, "habitats", resumen["tipo"]).lower(),
			medio=textos.clave_legible(resumen["medio"]).lower(), temperatura=numero(round(resumen["temperatura"]))))
		if jugador is None or sabido >= 2:
			lineas.append(tr("Capacidad de carga {capacidad}. Contaminación {contaminacion}. Biodiversidad {biodiversidad}.", capacidad=textos.cantidad(resumen["capacidad"]),
				contaminacion=textos.fraccion(resumen["contaminacion"]), biodiversidad=textos.fraccion(resumen["biodiversidad"])))
			if resumen["yacimientos"]:
				lineas.append(tr("Yacimientos: {lista}.", lista=textos.lista_recursos(resumen["yacimientos"], s.contenido)))
		else:
			lineas.append(tr("Solo se conoce de oídas: una expedición diría qué hay."))
		vecinos = [v["nombre"] for v in resumen["vecinos"]]
		if vecinos:
			lineas.append(tr("Limita con: {lista}.", lista=", ".join(vecinos)))
		asentados = _asentamientos_visibles(s, region=identificador)
		if asentados:
			lineas.append(tr("Asentamientos: {lista}.", lista=", ".join(a.nombre for a in asentados)))
		return "\n".join(lineas)
	if distancia:
		desde = nombre_lugar(s, referencia(s))
		lineas.append(tr("Desde {origen}: {distancia}, {direccion}.", origen=desde, distancia=distancia, direccion=direccion) if direccion else tr("Desde {origen}: {distancia}.", origen=desde, distancia=distancia))
	lineas.append(tr("Nivel de conocimiento: {nivel}.", nivel=nivel_texto(sabido)))
	return "\n".join(lineas)


def _nombre_objeto(objeto: Any) -> str:
	if isinstance(objeto, dict):
		return textos.clave_legible(str(objeto.get("nombre") or objeto.get("tipo", "")))
	return textos.clave_legible(str(objeto))


def coordenadas(s: Sesion, identificador: str) -> Documento:
	"""Posición de un lugar en números, para quien quiera orientarse con ellos."""
	p = s.partida
	nombre = nombre_lugar(s, identificador)
	lineas = [tr("Identificador de {nombre}: {id}.", nombre=nombre, id=identificador)]
	universal = EC.lugar_universal(s.mundo, identificador) if identificador != RAIZ else ""
	galaxia = EC.id_galaxia(universal) if universal else ""
	sistema = EC.id_sistema(universal) if universal else ""
	cuerpo = EC.id_cuerpo(universal) if universal else ""
	if galaxia:
		real = universo.galaxia(p.semilla, int(galaxia.split(":")[1]))
		lineas.append(tr("Galaxia {nombre}: posición {x}, {y}, {z}, en millones de años luz.", nombre=real["nombre"], x=numero(round(real["x"], 2), 2), y=numero(round(real["y"], 2), 2), z=numero(round(real["z"], 2), 2)))
	if sistema:
		real = universo.sistema(p.semilla, sistema)
		lineas.append(tr("Sistema {nombre}: posición {x}, {y}, {z}, en años luz dentro de su galaxia.", nombre=real["nombre"], x=numero(round(real["x"], 1), 1), y=numero(round(real["y"], 1), 1), z=numero(round(real["z"], 1), 1)))
	if cuerpo:
		real = universo.cuerpo(p, cuerpo)
		lineas.append(tr("Cuerpo {nombre}: órbita a {orbita} unidades astronómicas de su estrella.", nombre=real["nombre"], orbita=numero(round(real["orbita_ua"], 2), 2)))
	if universal.startswith("reg:"):
		biosfera = p.biosferas.get(cuerpo)
		habitat = biosfera.habitats.get(universal) if biosfera else None
		if habitat is not None:
			lineas.append(tr("Región {nombre}: posición {x}, {y} sobre la superficie.", nombre=habitat.nombre, x=numero(round(habitat.x, 1), 1), y=numero(round(habitat.y, 1), 1)))
	distancia, direccion = separacion(s, referencia(s), identificador) if identificador != RAIZ else ("", "")
	if distancia:
		lineas.append(tr("Desde {origen}: {distancia}, {direccion}.", origen=nombre_lugar(s, referencia(s)), distancia=distancia, direccion=direccion or tr("sin dirección definida")))
	return Documento(tr("Coordenadas de {nombre}", nombre=nombre), "\n".join(lineas))


def ruta_hasta(s: Sesion, identificador: str) -> Documento:
	"""Trayecto en palabras desde el mundo de la capital hasta un lugar."""
	origen = referencia(s)
	nombre = nombre_lugar(s, identificador)
	try:
		dato = exploracion.ruta(s.mundo, origen, identificador)
	except Exception:
		return Documento(tr("Ruta hasta {nombre}", nombre=nombre), tr("No se puede trazar una ruta hasta ese lugar."))
	lineas = [tr("De {origen} a {destino}: {distancia}.", origen=nombre_lugar(s, origen), destino=nombre, distancia=distancia_texto(dato["distancia"], dato["unidad"]))]
	if dato.get("direccion"):
		lineas.append(tr("Dirección: {direccion}.", direccion=tr(dato["direccion"])))
	lineas.append(tr("Tramos del viaje:"))
	lineas.append(notas(dato["tramos"]))
	return Documento(tr("Ruta hasta {nombre}", nombre=nombre), "\n".join(lineas))


def informe_colonizacion(s: Sesion, identificador: str) -> str:
	"""Evaluación explicada de un cuerpo como destino de una colonia."""
	jugador = s.jugador
	if jugador is None:
		return tr("Todavía no hay una civilización que pueda colonizar nada.")
	informe = colonizacion.evaluar_destino(s.mundo, jugador, identificador)
	lineas = [tr("Informe de colonización de {nombre}.", nombre=informe.get("nombre", nombre_lugar(s, identificador)))]
	if informe.get("evaluable"):
		lineas.append(tr("Habitabilidad estimada {valor}, con un margen de más o menos {margen}. Puntuación global {puntos}.", valor=textos.fraccion(informe["habitabilidad"]),
			margen=textos.fraccion(informe["margen"]), puntos=textos.fraccion(informe["puntuacion"])))
		lineas.append(tr("Clase de asentamiento aconsejada: {tipo}. Gravedad {gravedad} g, temperatura {temperatura} grados.", tipo=tr(colonizacion.NOMBRE_TIPO.get(informe["tipo_sugerido"], informe["tipo_sugerido"])),
			gravedad=numero(round(informe["gravedad"], 2), 2), temperatura=numero(round(informe["temperatura"]))))
		lineas.append(tr("Distancia desde tu capital: {distancia}.", distancia=distancia_texto(informe["distancia"], informe["unidad"])))
		if informe["recursos"]:
			lineas.append(tr("Recursos conocidos, por abundancia: {lista}.", lista=", ".join(f"{textos.nombre(s.contenido, 'recursos', r).lower()} {textos.fraccion(v)}" for r, v in sorted(informe["recursos"].items()))))
		if informe.get("factores"):
			lineas.append(tr("Habitabilidad por factores: {lista}.", lista=", ".join(f"{tr(nombre)} {textos.fraccion(valor)}" for nombre, valor in informe["factores"])))
	lineas.append(notas(informe.get("notas")))
	return "\n".join(t for t in lineas if t)


# --- Vistas -------------------------------------------------------------------------------

def _propios_en(s: Sesion, cuerpo: str) -> list[tuple[str, str]]:
	jugador = s.jugador
	if jugador is None:
		return []
	return [(a.id, a.nombre) for a in s.partida.asentamientos_de(jugador.id) if a.cuerpo == cuerpo]


def _acciones(s: Sesion) -> list[Accion]:
	"""Acciones comunes a todos los niveles del explorador."""
	hay_pueblo = s.jugador is not None

	def sin_pueblo(_identificador: str | None) -> str:
		return "" if s.jugador is not None else tr("Hace falta una civilización para eso: tu linaje aún no la ha fundado.")

	def entrar(identificador: str | None) -> Vista | Documento | Mensaje:
		if identificador in s.partida.asentamientos:
			return Documento(nombre_lugar(s, identificador), describir(s, identificador))
		if nivel(s, str(identificador)) <= 0:
			return Mensaje(tr("No sabes nada de ese lugar todavía."))
		return vista_nodo(s, str(identificador))

	def solo_cuerpo(identificador: str | None) -> str:
		if not str(identificador).startswith("cue:"):
			return tr("Eso solo vale para planetas, lunas y demás cuerpos celestes.")
		return sin_pueblo(identificador)

	def solo_region(identificador: str | None) -> str:
		if not str(identificador).startswith("reg:"):
			return tr("Eso solo vale para las regiones de un mundo.")
		if not _propios_en(s, EC.id_cuerpo(str(identificador))):
			return tr("No tienes ningún asentamiento en ese mundo desde el que enviar una expedición.")
		return sin_pueblo(identificador)

	def con_vecinos(identificador: str | None) -> str:
		if str(identificador).split(":")[0] not in ("sis", "cue", "reg"):
			return tr("Los lugares cercanos se dan para sistemas, mundos y regiones.")
		return sin_pueblo(identificador)

	def solo_observable(identificador: str | None) -> str:
		if str(identificador).split(":")[0] not in ("sis", "cue", "gal"):
			return tr("Solo se pueden observar sistemas, cuerpos celestes y galaxias.")
		return sin_pueblo(identificador)

	acciones = [
		Accion("entrar", tr("Entrar"), tr("Baja un nivel: enseña lo que hay dentro del lugar elegido."), abrir=entrar),
		Accion("coordenadas", tr("Coordenadas"), tr("Dice la posición del lugar en números y su distancia y dirección desde tu capital."), abrir=lambda i: coordenadas(s, str(i))),
		Accion("ruta", tr("Ruta desde tu capital"), tr("Describe el trayecto hasta ese lugar: escala, distancia, dirección y tramos."), abrir=lambda i: ruta_hasta(s, str(i))),
	]
	if hay_pueblo:
		acciones += [
			Accion("cercanos", tr("Lugares cercanos"), tr("Lista los lugares conocidos cerca del elegido, del más próximo al más lejano."), disponible=con_vecinos,
				abrir=lambda i: vista_cercanos(s, str(i)) if not con_vecinos(i) else Mensaje(con_vecinos(i))),
			Accion("observar", tr("Observar con telescopios y sensores"), tr("Dedica tu capacidad de observación a este objetivo. Con el tiempo sube lo que sabes de él."), disponible=solo_observable,
				orden=lambda i, _v: {"tipo": "observar", "objetivo": i}),
			Accion("explorar_region", tr("Enviar una expedición a esta región"), tr("Manda gente de un asentamiento tuyo a explorar una región de su mismo mundo. Cuesta víveres y tiene riesgo."), disponible=solo_region,
				campos=lambda i: [Campo("asentamiento", tr("Asentamiento que envía la expedición"), "opcion", _propios_en(s, EC.id_cuerpo(str(i))), ayuda=tr("De aquí salen la gente y los víveres."))],
				orden=lambda i, valores: {"tipo": "explorar_region", "asentamiento": valores.get("asentamiento"), "region": i}, titulo=tr("Expedición")),
			Accion("informe_colonizacion", tr("Informe de colonización"), tr("Evalúa este mundo como destino de una colonia con lo que sabes de él: habitabilidad, recursos, distancia y advertencias."), disponible=solo_cuerpo,
				abrir=lambda i: Documento(tr("Informe de colonización"), informe_colonizacion(s, str(i)))),
			Accion("evaluar_destino", tr("Pedir evaluación oficial del destino"), tr("Encarga a tus exploradores la evaluación del mundo y deja el resultado en respuesta a la orden."), disponible=solo_cuerpo,
				orden=lambda i, _v: {"tipo": "evaluar_destino", "destino": i}),
		]
	return acciones


def vista_nodo(s: Sesion, identificador: str = RAIZ) -> Vista:
	"""Un nivel del explorador: los lugares conocidos dentro de uno dado."""
	clase = identificador.split(":")[0] if identificador != RAIZ else RAIZ
	columnas = [tr(c) for c in COLUMNAS.get(clase, COLUMNAS["cue"])]

	def filas() -> list[tuple[str, list[str]]]:
		lista = []
		for hijo in hijos(s, identificador):
			celdas = _fila(s, hijo)
			if clase == "cue":
				# Dentro de un cuerpo conviven lunas y regiones: se igualan a las mismas columnas.
				if hijo.startswith("cue:"):
					celdas = [celdas[0], celdas[1], celdas[2], celdas[3], "", celdas[4], celdas[6]]
				else:
					celdas = celdas + [""]
			lista.append((hijo, celdas))
		return lista

	vacias = {
		RAIZ: tr("No conoces ninguna galaxia."), "gal": tr("No conoces ningún sistema de esta galaxia."), "sis": tr("No se ha detectado ningún cuerpo en este sistema: hay que observarlo."),
		"cue": tr("No se conocen regiones ni lunas de este cuerpo. Cartografíalo para saber más."), "reg": tr("No hay asentamientos conocidos en esta región."),
	}
	titulo = tr("Universo conocido") if identificador == RAIZ else tr("Dentro de {nombre}", nombre=nombre_lugar(s, identificador))
	return Vista(f"explorador:{identificador}", titulo, columnas, filas, lambda hijo: describir(s, hijo), _acciones(s),
		ayuda=tr("Explorador del universo por niveles. Intro entra en el lugar elegido y Escape vuelve al nivel anterior. Cada fila dice distancia y dirección desde tu capital, y cuánto sabes del lugar. Solo aparece lo que conoces."),
		vacia=vacias.get(clase, tr("No hay nada conocido aquí.")), resumen=(lambda: describir(s, identificador)) if identificador != RAIZ else None)


def vista_cercanos(s: Sesion, identificador: str) -> Vista:
	"""Lugares conocidos cerca de uno dado, con distancia y dirección."""

	def filas() -> list[tuple[str, list[str]]]:
		jugador = s.jugador
		if jugador is None:
			return []
		return [(c["id"], [c["nombre"], _tipo_cuerpo(c["tipo"]) if c["id"].startswith("cue:") else tr("estrella de clase {clase}", clase=_tipo_cuerpo(c["tipo"]).lower()),
			distancia_texto(c["distancia"], c["unidad"]), tr(c["direccion"]) if c["direccion"] else "", nivel_texto(c["nivel"])]) for c in exploracion.cercanos(s.mundo, jugador, identificador)]

	def resumen() -> str:
		jugador = s.jugador
		if jugador is None:
			return ""
		dato = exploracion.resumen_region_espacial(s.mundo, jugador, identificador)
		texto = tr("Alrededor de {nombre}: {detectados} lugares detectados, {cartografiados} cartografiados y {estudiados} estudiados. Civilizaciones conocidas: {civilizaciones}. Hallazgos por resolver: {hallazgos}.",
			nombre=nombre_lugar(s, identificador), detectados=dato["detectados"], cartografiados=dato["cartografiados"], estudiados=dato["estudiados"], civilizaciones=dato["civilizaciones"], hallazgos=dato["hallazgos"])
		if dato.get("mas_cercano"):
			texto += " " + tr("El más cercano es {nombre}, a {distancia}.", nombre=dato["mas_cercano"]["nombre"], distancia=distancia_texto(dato["mas_cercano"]["distancia"], dato["mas_cercano"]["unidad"]))
		return texto

	return Vista(f"cercanos:{identificador}", tr("Cerca de {nombre}", nombre=nombre_lugar(s, identificador)), [tr("Lugar"), tr("Tipo"), tr("Distancia"), tr("Dirección"), tr("Conocimiento")],
		filas, lambda hijo: describir(s, hijo), _acciones(s), ayuda=tr("Lugares conocidos alrededor del elegido, del más cercano al más lejano. Desde un mundo, los otros mundos de su sistema; desde un sistema, los sistemas vecinos."),
		vacia=tr("No conoces nada cerca de ahí."), resumen=resumen)


def vista_hallazgos(s: Sesion, resueltos: bool = False) -> Vista:
	"""Anomalías, ruinas y señales encontradas. Nunca se sabe de antemano si son reales."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		return exploracion.hallazgos_de(s.mundo, jugador, resueltos) if jugador is not None else []

	def filas() -> list[tuple[str, list[str]]]:
		return [(h["id"], [tr(h["nombre"]), nombre_lugar(s, h["lugar"]), textos.fraccion(h["certeza"]), textos.fraccion(min(1.0, h["estudiado"])),
			tr("en estudio") if h["en_estudio"] else (tr("resuelto") if resueltos else tr("pendiente")), textos.fraccion(h["riesgo"])]) for h in lista()]

	def detalle(identificador: str) -> str:
		for h in lista():
			if h["id"] == identificador:
				distancia, direccion = separacion(s, referencia(s), h["lugar"])
				lineas = [tr(h["nombre"]), tr(h["descripcion"]) if h["descripcion"] else "",
					tr("Lugar: {lugar}, a {distancia} {direccion}.", lugar=nombre_lugar(s, h["lugar"]), distancia=distancia or tr("distancia desconocida"), direccion=direccion),
					tr("Certeza de que sea real: {certeza}. Puede ser un falso positivo: solo el estudio lo aclara.", certeza=textos.fraccion(h["certeza"])),
					tr("Estudio completado: {estudio}. Riesgo de estudiarlo: {riesgo}. Encontrado en el turno {turno}.", estudio=textos.fraccion(min(1.0, h["estudiado"])), riesgo=textos.fraccion(h["riesgo"]), turno=h["turno"])]
				return "\n".join(t for t in lineas if t)
		return ""

	acciones = [] if resueltos else [
		Accion("estudiar_hallazgo", tr("Estudiar"), tr("Dedica a tus científicos a estudiar el hallazgo. Avanza turno a turno; puede dar tecnología, recursos, contactos o problemas."),
			orden=lambda i, _v: {"tipo": "estudiar_hallazgo", "hallazgo": i}),
		Accion("descartar_hallazgo", tr("Descartar"), tr("Da el hallazgo por cerrado sin estudiarlo. No se puede deshacer."), orden=lambda i, _v: {"tipo": "descartar_hallazgo", "hallazgo": i},
			confirmar=lambda _i, _v: tr("¿Descartar este hallazgo sin estudiarlo? No podrás recuperarlo.")),
		Accion("ruta", tr("Ruta desde tu capital"), tr("Describe el trayecto hasta el lugar del hallazgo."), abrir=lambda i: ruta_hasta(s, next((h["lugar"] for h in lista() if h["id"] == i), referencia(s)))),
		Accion("resueltos", tr("Ver los hallazgos ya resueltos"), tr("Lista lo que ya se estudió o se descartó."), necesita_fila=False, abrir=lambda _i: vista_hallazgos(s, True)),
	]
	return Vista("hallazgos_resueltos" if resueltos else "hallazgos", tr("Hallazgos resueltos") if resueltos else tr("Hallazgos y anomalías"),
		[tr("Hallazgo"), tr("Lugar"), tr("Certeza"), tr("Estudiado"), tr("Estado"), tr("Riesgo")], filas, detalle, acciones,
		ayuda=tr("Anomalías, ruinas y señales que han encontrado tus exploradores. La certeza es una estimación: algunas resultan falsas alarmas. Estudiarlas lleva turnos y tiene riesgos y recompensas."),
		vacia=tr("No hay hallazgos en esta lista. Explora y observa para encontrarlos."))


def vista_candidatos(s: Sesion) -> Vista:
	"""Mundos conocidos y sin asentamiento propio, del mejor al peor para colonizar."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		return colonizacion.candidatos_colonizacion(s.mundo, jugador) if jugador is not None else []

	def filas() -> list[tuple[str, list[str]]]:
		return [(c["id"], [c["nombre"], textos.fraccion(c["puntuacion"]), textos.fraccion(c["habitabilidad"]), tr(colonizacion.NOMBRE_TIPO.get(c["tipo_sugerido"], c["tipo_sugerido"])),
			distancia_texto(c["distancia"], c["unidad"]), nivel_texto(c["nivel"])]) for c in lista()]

	return Vista("candidatos_colonizacion", tr("Candidatos de colonización"), [tr("Mundo"), tr("Puntuación"), tr("Habitabilidad"), tr("Asentamiento aconsejado"), tr("Distancia"), tr("Conocimiento")],
		filas, lambda i: informe_colonizacion(s, i), _acciones(s),
		ayuda=tr("Mundos que conoces lo bastante para evaluarlos, ordenados del mejor al peor. La puntuación combina habitabilidad, recursos y distancia. Tabulador lee el informe completo. La colonia se funda desde la pantalla de colonias."),
		vacia=tr("No conoces ningún mundo lo bastante bien para evaluarlo. Cartografía más mundos con telescopios y sondas."))


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando de esta área."""
	def pendientes() -> str:
		jugador = s.jugador
		if jugador is None:
			return ""
		cuenta = len(exploracion.hallazgos_de(s.mundo, jugador))
		return tr("{n} por resolver", n=cuenta) if cuenta else ""

	return [
		Seccion("explorador", tr("Explorador del universo"), lambda: vista_nodo(s), tr("Recorre por niveles lo que conoces: galaxias, sistemas, mundos, regiones y asentamientos, con distancias y direcciones en palabras."), FASES, atajo="f4"),
		Seccion("hallazgos", tr("Hallazgos y anomalías"), lambda: vista_hallazgos(s), tr("Lo que han encontrado tus exploradores, para estudiarlo o descartarlo."), ("social",), estado=pendientes),
		Seccion("candidatos_colonizacion", tr("Candidatos de colonización"), lambda: vista_candidatos(s), tr("Los mundos conocidos, evaluados y ordenados como destino de una colonia."), ("social",), "orbital"),
	]
