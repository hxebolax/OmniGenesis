"""Ayudas de las pruebas del bloque «Espacio».

Las pruebas no dependen del generador real del universo ni de los edificios de otros
bloques: usan un universo doble, pequeño y fijo, y unos edificios de prueba añadidos a una
copia del contenido. Así cada prueba comprueba las reglas del espacio y nada más.
"""

from __future__ import annotations

import copy
from typing import Any

from omnigenesis.nucleo import comun, datos
from omnigenesis.nucleo import espacio_comun as EC
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import Mundo
from omnigenesis.nucleo.sistemas import ingenieria

from .conftest import crear_mundo

CUERPOS = {
	0: {"tipo": "rocoso", "orbita_ua": 0.4, "gravedad": 0.4, "temperatura": 160.0, "presion": 0.0, "agua": 0.0, "radiacion": 0.8, "recursos": {"mineral": 0.7}},
	1: {"tipo": "rocoso", "orbita_ua": 0.7, "gravedad": 0.9, "temperatura": 400.0, "presion": 90.0, "agua": 0.0, "radiacion": 0.3, "recursos": {"mineral": 0.4}},
	2: {"tipo": "rocoso", "orbita_ua": 1.0, "gravedad": 1.0, "temperatura": 15.0, "presion": 1.0, "agua": 0.7, "radiacion": 0.1, "recursos": {"mineral": 0.5, "agua": 0.9}},
	3: {"tipo": "rocoso", "orbita_ua": 1.5, "gravedad": 0.38, "temperatura": -60.0, "presion": 0.01, "agua": 0.05, "radiacion": 0.5, "recursos": {"mineral": 0.6, "hielo": 0.4}},
	4: {"tipo": "asteroides", "orbita_ua": 2.7, "gravedad": 0.01, "temperatura": -100.0, "presion": 0.0, "agua": 0.0, "radiacion": 0.6, "recursos": {"mineral": 0.8, "tierras_raras": 0.2}},
	5: {"tipo": "gaseoso", "orbita_ua": 5.2, "gravedad": 2.5, "temperatura": -140.0, "presion": 1000.0, "agua": 0.0, "radiacion": 0.9, "recursos": {"volatiles": 0.9}},
}


class UniversoDoble:
	"""Universo fijo: galaxias en fila cada 2,5 millones de años luz y sistemas en fila cada 4 años luz."""

	def galaxia(self, semilla: int, g: int) -> dict[str, Any]:
		return {"id": f"gal:{g}", "nombre": f"Galaxia {g}", "tipo": "espiral", "num_sistemas": 10, "x": g * 2.5, "y": 0.0, "z": 0.0}

	def sistema(self, semilla: int, identificador: str) -> dict[str, Any]:
		_, g, s = identificador.split(":")[:3]
		return {"id": identificador, "nombre": f"Sol {s}", "x": int(s) * 4.0, "y": 0.0, "z": 0.0, "estrella": {"clase": "G", "masa": 1.0, "luminosidad": 1.0, "edad": 4.5},
			"cuerpos": [f"cue:{g}:{s}:{c}" for c in sorted(CUERPOS)], "objetos": []}

	def cuerpo(self, partida: E.Partida, identificador: str) -> dict[str, Any]:
		_, g, s, c = identificador.split(":")[:4]
		ficha = {"id": identificador, "nombre": f"Mundo {s}-{c}", "sistema": f"sis:{g}:{s}", "masa": 1.0, "atmosfera": "", "lunas": [], **copy.deepcopy(CUERPOS[int(c)])}
		ficha.update({k: v for k, v in partida.cuerpos_cambiados.get(identificador, {}).items() if k in ficha})
		return ficha

	def habitabilidad(self, partida: E.Partida, contenido: Any, identificador: str, linaje: Any) -> tuple[float, list[tuple[str, float]]]:
		valor = 0.9 if identificador.endswith(":2") else 0.1
		return valor, [("temperatura", valor), ("agua", valor)]

	def distancia(self, partida: E.Partida, a: str, b: str) -> float:
		pa, pb = a.split(":"), b.split(":")
		if pa[1] != pb[1]:
			return abs(int(pa[1]) - int(pb[1])) * 2.5
		if pa[2] != pb[2]:
			return abs(int(pa[2]) - int(pb[2])) * 4.0
		return abs(CUERPOS[int(pa[3])]["orbita_ua"] - CUERPOS[int(pb[3])]["orbita_ua"])

	def sistemas_cercanos(self, partida: E.Partida, identificador: str, radio: float, maximo: int) -> list[tuple[str, float]]:
		_, g, s = identificador.split(":")[:3]
		vecinos = [(f"sis:{g}:{n}", abs(n - int(s)) * 4.0) for n in range(10) if n != int(s)]
		return sorted((v for v in vecinos if v[1] <= radio), key=lambda v: (v[1], v[0]))[:maximo]

	def direccion(self, partida: E.Partida, a: str, b: str) -> str:
		return "hacia el borde de la galaxia"

	def asegurar_biosfera(self, mundo: Mundo, identificador: str) -> E.Biosfera:
		biosferas = mundo.partida.biosferas
		if identificador not in biosferas:
			biosferas[identificador] = E.Biosfera(cuerpo=identificador)
		biosfera = biosferas[identificador]
		if not biosfera.habitats:
			_, g, s, c = identificador.split(":")[:4]
			for r, (medio, tipo) in enumerate((("terrestre", "llanura"), ("acuatico", "oceano"), ("terrestre", "montana"))):
				region = f"reg:{g}:{s}:{c}:{r}"
				biosfera.habitats[region] = E.Habitat(id=region, nombre=f"Región {r}", tipo=tipo, medio=medio, capacidad=5000.0 - r * 1000)
			ids = sorted(biosfera.habitats)
			for posicion, region in enumerate(ids):
				biosfera.habitats[region].vecinos = [ids[i] for i in (posicion - 1, posicion + 1) if 0 <= i < len(ids)]
		return biosfera


EDIFICIOS_PRUEBA = [
	{"id": "prueba_plataforma", "nombre": "Plataforma de prueba", "categoria": "espacial", "era_minima": "orbital", "turnos": 1, "efectos": {"capacidad_lanzamiento": 500.0, "capacidad_astillero": 50.0}},
	{"id": "prueba_astillero", "nombre": "Astillero de prueba", "categoria": "espacial", "era_minima": "orbital", "turnos": 1, "efectos": {"capacidad_astillero": 100000.0, "capacidad_lanzamiento": 10000000.0}},
	{"id": "prueba_soporte", "nombre": "Soporte de prueba", "categoria": "soporte", "era_minima": "orbital", "turnos": 1, "efectos": {"capacidad_soporte": 100.0, "vivienda": 100.0}, "coste": {"metales": 10.0}},
	{"id": "prueba_observatorio", "nombre": "Observatorio de prueba", "categoria": "ciencia", "era_minima": "antigua", "turnos": 1, "efectos": {"capacidad_observacion": 40.0}},
	{"id": "prueba_fabrica", "nombre": "Fábrica de prueba", "categoria": "industria", "era_minima": "antigua", "turnos": 1},
]


def contenido_espacio(contenido: datos.Contenido, ajustes: dict[str, dict[str, Any]] | None = None) -> datos.Contenido:
	"""Copia del contenido con edificios de prueba y, si se pide, ajustes cambiados."""
	copia = copy.deepcopy(contenido)
	for edificio in EDIFICIOS_PRUEBA:
		copia.secciones.setdefault("edificios", {})[edificio["id"]] = edificio
	for grupo, valores in (ajustes or {}).items():
		copia.secciones.setdefault("ajustes", {}).setdefault(grupo, {"id": grupo, "valores": {}})["valores"].update(valores)
	return copia


def montar(monkeypatch, contenido: datos.Contenido, era: str = "interplanetaria", modo: str = "simplificada", ajustes: dict[str, dict[str, Any]] | None = None,
		semilla: int = 1234, poblacion: float = 100000.0, tecs: bool = True) -> tuple[Mundo, E.Faccion, E.Asentamiento]:
	"""Mundo con universo doble, una facción con todas las tecnologías espaciales y una capital bien surtida."""
	monkeypatch.setattr(EC, "uni", lambda: UniversoDoble())
	mundo = crear_mundo(contenido_espacio(contenido, ajustes), semilla=semilla)
	mundo.partida.config.modo_fisica = modo
	mundo.partida.config.ftl = modo == "ficcion"
	faccion = comun.crear_faccion(mundo, nombre="Narun", era=era, es_jugador=True)
	if tecs:
		dar_tecs(mundo, faccion)
	UniversoDoble().asegurar_biosfera(mundo, "cue:0:0:2")
	capital = comun.fundar_asentamiento(mundo, faccion, "reg:0:0:2:0", "cue:0:0:2", poblacion, "ciudad", "Capital")
	surtir(capital)
	capital.edificios["prueba_astillero"] = E.Edificado(cantidad=1)
	return mundo, faccion, capital


def dar_tecs(mundo: Mundo, faccion: E.Faccion, estado: str = E.TEC_ADOPTADA, solo: list[str] | None = None) -> None:
	"""Da a la facción las tecnologías de la rama espacial (o las indicadas) en un estado."""
	for identificador, ficha in mundo.contenido.de("tecnologias").items():
		if (solo is None and ficha.get("rama") == "espacio") or (solo is not None and identificador in solo):
			faccion.tecnologias[identificador] = E.EstadoTec(estado, 0.0, 1.0)


def surtir(asentamiento: E.Asentamiento, cantidad: float = 1e9) -> None:
	"""Llena el inventario con todo lo que puede pedir el bloque espacial."""
	for recurso in ("alimento", "agua", "combustible", "metales", "aleaciones", "materiales", "electronica", "maquinaria", "plasticos", "componentes",
			"nanomateriales", "antimateria", "computronio", "quimicos", "uranio", "bienes", "medicinas", "materia_exotica"):
		asentamiento.inventario[recurso] = cantidad


def nave_con(mundo: Mundo, faccion: E.Faccion, lugar: str, componentes: dict[str, int], proposito: str = "", nombre: str = "Diseño") -> E.Nave:
	"""Crea un diseño y una nave ya construida de ese diseño, con depósitos y víveres llenos."""
	diseno = E.Diseno(id=mundo.partida.nuevo_id("dis"), nombre=nombre, faccion=faccion.id, componentes=dict(componentes), proposito=proposito)
	informe = ingenieria.evaluar(mundo, faccion, componentes, proposito)
	assert informe["valido"], [p["texto"].format(**p["huecos"]) for p in informe["problemas"]]
	ingenieria._aplicar(diseno, informe)
	diseno.prototipo_hecho = True
	mundo.partida.disenos[diseno.id] = diseno
	nave = ingenieria.crear_nave(mundo, faccion, diseno, lugar)
	nave.combustible = 1.0
	nave.suministros = 1.0
	return nave


def total(mundo: Mundo, recurso: str) -> float:
	"""Existencias de un recurso sumando asentamientos, cargas de misión y dominios."""
	p = mundo.partida
	suma = sum(a.inventario.get(recurso, 0.0) for a in p.asentamientos.values())
	suma += sum(float((m.datos.get("carga") or {}).get(recurso, 0.0)) for m in p.misiones.values())
	suma += sum(d.existencias.get(recurso, 0.0) for d in p.dominios.values())
	return suma


def personas(mundo: Mundo) -> float:
	"""Personas en asentamientos, a bordo de misiones y en dominios."""
	p = mundo.partida
	suma = sum(a.cohortes.total() for a in p.asentamientos.values())
	suma += sum(float(m.datos.get("personas", 0.0)) for m in p.misiones.values() if m.estado not in ("completada", "fracasada"))
	suma += sum(d.poblacion for d in p.dominios.values())
	return suma


def textos(avisos: list[E.Aviso]) -> list[str]:
	"""Avisos ya formados, para buscar en ellos."""
	return [a.texto.format(**a.huecos) for a in avisos]


SONDA = {"casco_sonda": 1, "motor_quimico": 1, "tanque_quimico": 2, "baterias": 1, "antena_baja": 1, "camara_optica": 1}
SATELITE = {"casco_sonda": 1, "impulsor_maniobra": 1, "tanque_xenon": 1, "paneles_solares": 1, "repetidor_orbital": 1, "camara_optica": 1}
CARGUERO = {"casco_carguero": 1, "motor_nuclear_termico": 1, "tanque_grande": 1, "reactor_fision": 1, "radiadores": 8, "antena_alta_ganancia": 1, "bodega_grande": 1, "soporte_regenerativo": 1, "bodega_viveres": 2}
COLONIZADORA = {"casco_colonial": 1, "motor_nuclear_termico": 2, "tanque_grande": 2, "reactor_fision": 1, "radiadores": 12, "antena_alta_ganancia": 1, "modulo_colonial": 1, "biosfera_cerrada": 2, "bodega_grande": 1}
