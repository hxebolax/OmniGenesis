"""Colonización: elegir destino, llevar gente y mantenerla viva lejos de casa.

Colonizar no es pulsar un botón. Hace falta: evaluar el destino (``evaluar_destino``), una
nave con módulos de colonización, colonos reales que salen de un asentamiento, víveres y
soporte vital para el viaje, y una misión de colonización (``misiones``) que, al llegar,
llama a ``establecer``. La colonia nace pequeña y **dependiente**:

- ``Asentamiento.soporte_vital`` es la parte de las necesidades de aire, presión y
  temperatura que el ambiente cubre solo (1 = habitable sin ayuda; 0 = todo artificial).
  Lo que falta lo cubren los edificios con el efecto ``capacidad_soporte`` (personas que
  mantiene cada uno). Los módulos de colonización se despliegan al llegar como esos
  edificios: son la infraestructura inicial. Si dejan de bastar (crece la población, se
  estropean, falta energía), este sistema avisa con tiempo; la mortalidad la aplica el
  sistema de población, que lee esa misma cobertura.
- ``Asentamiento.autonomia`` (0..1) mide cuánto de lo que consume produce ella misma. Sube
  con la industria local; una colonia autónoma, lejana y descontenta deriva políticamente
  (la secesión la resuelve el sistema político).

Una colonia que se queda sin gente se abandona y deja restos recuperables; antes de eso se
puede **evacuar**, **rescatar** o **reforzar**. Que una colonia fracase no acaba la partida.

Tipos de asentamiento que crea: colonia, estacion, habitat_orbital, habitat_asteroide,
ciudad_submarina, ciudad_flotante.
"""

from __future__ import annotations

import math
from typing import Any

from .. import comun
from .. import espacio_comun as EC
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)

TIPOS_COLONIA = ("colonia", "estacion", "habitat_orbital", "habitat_asteroide", "ciudad_submarina", "ciudad_flotante")
TEC_TIPO = {"ciudad_submarina": "habitats_submarinos", "ciudad_flotante": "ciudades_flotantes", "habitat_asteroide": "mineria_espacial"}
NOMBRE_TIPO = {"colonia": "Colonia", "estacion": "Estación orbital", "habitat_orbital": "Hábitat orbital", "habitat_asteroide": "Hábitat en asteroide",
	"ciudad_submarina": "Ciudad submarina", "ciudad_flotante": "Ciudad flotante"}


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	return float(mundo.ajuste("colonizacion", clave, de_serie))


def tipo_sugerido(cuerpo: dict[str, Any], habitabilidad: float) -> str:
	"""Clase de asentamiento más razonable para un cuerpo."""
	tipo = cuerpo.get("tipo", "")
	if tipo == "gaseoso":
		return "ciudad_flotante" if float(cuerpo.get("gravedad", 9.0)) < 3.0 else "habitat_orbital"
	if tipo in ("asteroides", "cometa"):
		return "habitat_asteroide"
	if habitabilidad < 0.3 and float(cuerpo.get("agua", 0.0)) > 0.8 and float(cuerpo.get("presion", 0.0)) > 0.1:
		return "ciudad_submarina"
	return "colonia"


def evaluar_destino(mundo: Mundo, faccion: E.Faccion, destino: str) -> dict[str, Any]:
	"""Informe de un cuerpo como destino de colonización, con lo que la facción sabe de él.

	Usa el conocimiento de la facción (con su incertidumbre), no la realidad: un mundo solo
	detectado apenas se puede evaluar.
	"""
	from . import exploracion
	cuerpo_id = EC.id_cuerpo(EC.lugar_universal(mundo, destino))
	informe: dict[str, Any] = {"id": cuerpo_id, "evaluable": False, "notas": []}
	if not cuerpo_id:
		informe["notas"].append(EC.nota("El destino tiene que ser un cuerpo celeste."))
		return informe
	ficha = exploracion.conocido(mundo, faccion, cuerpo_id)
	informe["nivel"] = ficha["nivel"]
	informe["nombre"] = ficha.get("nombre", cuerpo_id)
	if ficha["nivel"] < 2:
		informe["notas"].append(EC.nota("Apenas se sabe nada de este mundo: hay que cartografiarlo con telescopios o una sonda antes de evaluarlo."))
		return informe
	habitabilidad = ficha["habitabilidad"]["valor"]
	real = EC.cuerpo(mundo, cuerpo_id)
	tipo = tipo_sugerido({"tipo": ficha.get("tipo"), "gravedad": ficha["gravedad"]["valor"], "agua": ficha["agua"]["valor"], "presion": ficha["presion"]["valor"]}, habitabilidad)
	capital = comun.capital_de(mundo, faccion)
	origen = capital.cuerpo if capital else mundo.partida.cuerpo_natal
	escala = EC.ambito(origen, cuerpo_id)
	distancia = EC.distancia(mundo, origen, cuerpo_id)
	recursos = {r: e["valor"] for r, e in ficha.get("recursos", {}).items()}
	riqueza = sum(recursos.values())
	lejania = {"orbita": 0.0, "sistema": 0.1 + min(0.3, distancia / 60.0), "galaxia": 0.5 + min(0.3, distancia / 100.0), "universo": 0.95}[escala]
	ocupado = sorted({a.faccion for a in mundo.partida.asentamientos.values() if a.cuerpo == cuerpo_id and not a.abandonado})
	informe.update({"evaluable": True, "habitabilidad": habitabilidad, "margen": ficha["habitabilidad"]["margen"], "factores": ficha.get("factores_habitabilidad", []),
		"soporte_vital": habitabilidad if tipo == "colonia" else (0.3 if tipo in ("ciudad_submarina", "ciudad_flotante") else 0.0), "tipo_sugerido": tipo,
		"recursos": recursos, "ambito": escala, "distancia": distancia, "unidad": EC.unidad(escala), "ocupado_por": ocupado,
		"puntuacion": comun.limitar(habitabilidad * 0.5 + min(1.0, riqueza / 3.0) * 0.35 + (1.0 - lejania) * 0.15 - (0.3 if ocupado and faccion.id not in ocupado else 0.0)),
		"gravedad": ficha["gravedad"]["valor"], "temperatura": ficha["temperatura"]["valor"]})
	necesita = TEC_TIPO.get(tipo)
	if necesita and necesita in mundo.contenido.de("tecnologias") and not mundo.tiene_tec(faccion, necesita):
		informe["notas"].append(EC.nota("Para asentarse allí hace falta la tecnología {tec}.", tec=mundo.contenido.de("tecnologias")[necesita]["nombre"]))
	if habitabilidad < 0.4:
		informe["notas"].append(EC.nota("El ambiente es hostil: la colonia dependerá por completo de sus instalaciones de soporte vital."))
	elif habitabilidad < 0.8:
		informe["notas"].append(EC.nota("El ambiente es duro: hará falta soporte vital parcial."))
	else:
		informe["notas"].append(EC.nota("Se puede vivir al aire libre."))
	if ficha["nivel"] < 3:
		informe["notas"].append(EC.nota("Los datos son estimaciones: una sonda o una expedición los confirmaría."))
	if ocupado and faccion.id not in ocupado:
		informe["notas"].append(EC.nota("Ya vive alguien allí: asentarse tendrá consecuencias diplomáticas."))
	if float(real.get("radiacion", 0.0)) > 0.6 and ficha["nivel"] >= 3:
		informe["notas"].append(EC.nota("La radiación es alta: sin blindaje dañará la salud de los colonos."))
	return informe


def candidatos_colonizacion(mundo: Mundo, faccion: E.Faccion, maximo: int = 20) -> list[dict[str, Any]]:
	"""Cuerpos conocidos y sin asentamiento propio, del mejor al peor, con su explicación."""
	propios = {a.cuerpo for a in mundo.partida.asentamientos_de(faccion.id)}
	candidatos = []
	for identificador in sorted(faccion.conocido):
		if not identificador.startswith("cue:") or identificador in propios or faccion.conocido[identificador] < 2:
			continue
		informe = evaluar_destino(mundo, faccion, identificador)
		if informe["evaluable"]:
			candidatos.append(informe)
	candidatos.sort(key=lambda i: (-i["puntuacion"], i["id"]))
	return candidatos[:maximo]


def cobertura_soporte(mundo: Mundo, asentamiento: E.Asentamiento) -> tuple[float, float]:
	"""Personas que necesitan soporte artificial y personas que las instalaciones mantienen.

	Es el mismo cálculo que usa el sistema de población para la mortalidad.
	"""
	faccion = mundo.partida.facciones.get(asentamiento.faccion)
	ambiente = comun.limitar(asentamiento.soporte_vital + mundo.mod(faccion, "habitabilidad") * 0.5)
	necesitan = asentamiento.cohortes.total() * (1.0 - ambiente)
	capacidad = EC.capacidad_edificios(mundo, asentamiento, "capacidad_soporte") * mundo.factor(faccion, "soporte_vital")
	return necesitan, capacidad


def estado_colonia(mundo: Mundo, asentamiento_id: str) -> dict[str, Any]:
	"""De qué depende una colonia y cuánto aguantaría si se cortaran los suministros."""
	asentamiento = mundo.partida.asentamientos[asentamiento_id]
	necesitan, capacidad = cobertura_soporte(mundo, asentamiento)
	dependencias = []
	aguante = 9999.0
	for recurso in sorted(asentamiento.flujos):
		flujo = asentamiento.flujos[recurso]
		deficit = flujo.get("consumido", 0.0) - flujo.get("producido", 0.0)
		if deficit > 1e-6:
			turnos = asentamiento.inventario.get(recurso, 0.0) / deficit
			dependencias.append({"recurso": recurso, "nombre": EC.nombre_recurso(mundo, recurso), "deficit": deficit, "existencias": asentamiento.inventario.get(recurso, 0.0), "turnos": turnos})
			if recurso in ("alimento", "agua"):
				aguante = min(aguante, turnos)
	rutas = [r.id for r in mundo.partida.rutas.values() if r.destino == asentamiento_id and r.activa and not r.interrumpida_por]
	return {"id": asentamiento_id, "nombre": asentamiento.nombre, "tipo": asentamiento.tipo, "soporte_vital": asentamiento.soporte_vital, "necesitan_soporte": necesitan,
		"capacidad_soporte": capacidad, "soporte_cubierto": 1.0 if necesitan <= 0 else min(1.0, capacidad / necesitan), "autonomia": asentamiento.autonomia,
		"dependencias": dependencias, "turnos_sin_suministro": aguante, "rutas_de_entrada": rutas, "descontento": asentamiento.descontento,
		"poblacion": asentamiento.cohortes.total()}


# --- Fundación ---------------------------------------------------------------------------

def establecer(mundo: Mundo, mision: E.Mision) -> E.Asentamiento | None:
	"""Funda la colonia de una misión que ha llegado. Lo llama ``misiones`` al aterrizar.

	La población es la que viaja (``datos["personas"]``) y el inventario, la carga de la
	misión: nada aparece de la nada. Los módulos de colonización se desmontan para levantar
	el soporte vital inicial, de modo que las naves que los llevan se consumen.
	"""
	from . import exploracion, misiones
	p = mundo.partida
	faccion = p.facciones[mision.faccion]
	naves = [p.naves[n] for n in mision.naves if n in p.naves]
	personas = float(mision.datos.get("personas", 0.0))
	cuerpo_id = EC.id_cuerpo(EC.lugar_universal(mundo, mision.destino))
	if personas < 1.0 or not cuerpo_id:
		return None
	existente = p.asentamientos.get(mision.destino)
	if existente is not None and existente.faccion == faccion.id and not existente.abandonado:
		# El destino ya es una colonia propia: la expedición la refuerza.
		EC.meter_poblacion(existente, personas)
		for recurso, cantidad in (mision.datos.get("carga") or {}).items():
			comun.meter(existente.inventario, recurso, cantidad)
			comun.apuntar_flujo(existente, recurso, "importado", cantidad)
		mision.datos["personas"] = 0.0
		mision.datos["carga"] = {}
		mundo.contar("colonizacion", "{n} colonos refuerzan {lugar}.", faccion.id, existente.id, E.NORMAL, "colonizacion", "llegada", n=round(personas), lugar=existente.nombre)
		return existente
	real = EC.cuerpo(mundo, cuerpo_id)
	habitabilidad, _factores = EC.uni().habitabilidad(p, mundo.contenido, cuerpo_id, EC.linaje_de(mundo, faccion))
	tipo = str(mision.datos.get("tipo_colonia") or tipo_sugerido(real, float(habitabilidad)))
	if tipo not in TIPOS_COLONIA:
		tipo = "colonia"
	grupo = misiones.capacidades(mundo, naves)
	if tipo in EC.TIPOS_ORBITALES:
		region = cuerpo_id
		ambiente = 0.0
	else:
		biosfera = EC.uni().asegurar_biosfera(mundo, cuerpo_id)
		pedida = str(mision.datos.get("region", ""))
		if pedida in biosfera.habitats:
			region = pedida
		elif biosfera.habitats:
			medio = "acuatico" if tipo == "ciudad_submarina" else ("aereo" if tipo == "ciudad_flotante" else "terrestre")
			region = min(biosfera.habitats.values(), key=lambda h: (h.medio != medio, -h.capacidad * h.estabilidad, h.id)).id
		else:
			region = cuerpo_id
		ambiente = float(habitabilidad) if tipo == "colonia" else (0.3 if tipo in ("ciudad_submarina", "ciudad_flotante") else 0.0)
	colonia = comun.fundar_asentamiento(mundo, faccion, region, cuerpo_id, personas, tipo, str(mision.datos.get("nombre", "")), dict(mision.datos.get("carga") or {}))
	colonia.soporte_vital = comun.limitar(ambiente)
	colonia.autonomia = 0.0
	colonia.salud = 0.6
	# Infraestructura inicial: los módulos de colonización y de hábitat se despliegan como edificios.
	inicial = grupo["colonos"] * (1.0 + grupo["kits"] * 0.25) + grupo["habitat"]
	if grupo["kit_biosfera"] and tipo == "colonia":
		colonia.soporte_vital = comun.limitar(colonia.soporte_vital + 0.1)
	for efecto in ("capacidad_soporte", "vivienda"):
		edificio, por_unidad = _edificio_con(mundo, faccion, efecto)
		if edificio and inicial > 0:
			colonia.edificios[edificio] = E.Edificado(cantidad=max(1, math.ceil(inicial / por_unidad)))
	# Los módulos traen su propia planta de energía (los paneles o el reactor de la nave): sin ella
	# el soporte vital recién desplegado no funcionaría ni un turno.
	catalogo = mundo.contenido.de("edificios")
	pedida = sum(float(catalogo[i].get("energia", 0.0)) * e.cantidad for i, e in colonia.edificios.items() if i in catalogo)
	generador, por_generador = _generador_autonomo(mundo, faccion, tipo in EC.TIPOS_ORBITALES)
	if generador and pedida > 0.0:
		colonia.edificios[generador] = E.Edificado(cantidad=max(1, math.ceil(pedida * 1.5 / por_generador)))
	componentes = mundo.contenido.de("componentes")
	for nave in naves:
		diseno = p.disenos.get(nave.diseno)
		lleva_kit = diseno is not None and any(componentes.get(c, {}).get("tipo") in ("colonizacion", "habitat") for c in diseno.componentes)
		if lleva_kit and mision.datos.get("desmontar", True):
			# La nave se convierte en la colonia: parte de sus materiales pasan al inventario.
			for recurso, cantidad in diseno.coste.items():
				comun.meter(colonia.inventario, recurso, cantidad * nave.cantidad * 0.3)
			p.naves.pop(nave.id, None)
		else:
			nave.lugar = colonia.id
			nave.en_orbita = True
	mision.datos["naves_consumidas"] = not any(n in p.naves for n in mision.naves)
	mision.datos["personas"] = 0.0
	mision.datos["carga"] = {}
	mision.datos["colonia"] = colonia.id
	exploracion.revelar(mundo, faccion, cuerpo_id, 3, visita=True)
	if cuerpo_id != p.cuerpo_natal:
		faccion.banderas["colonias_fundadas"] = int(faccion.banderas.get("colonias_fundadas", 0)) + 1
	mundo.contar("colonizacion", "{faccion} funda {lugar} en {mundo}: {n} colonos y una dependencia total de los suministros de casa.", faccion.id, colonia.id, E.IMPORTANTE, "colonizacion", "fundacion",
		faccion=faccion.nombre, lugar=colonia.nombre, mundo=real.get("nombre", cuerpo_id), n=round(personas))
	return colonia


def _generador_autonomo(mundo: Mundo, faccion: E.Faccion, orbital: bool) -> tuple[str, float]:
	"""Central que no necesita combustible ni yacimiento y que la facción sabe hacer, y cuánta energía da.

	Para una estación se prefieren las de medio orbital; para una colonia de superficie, las demás.
	"""
	candidatos = []
	for identificador in sorted(mundo.contenido.de("edificios")):
		ficha = mundo.contenido.de("edificios")[identificador]
		energia = float(ficha.get("salidas", {}).get("energia", 0.0))
		if energia <= 0.0 or ficha.get("requiere_yacimiento") or [r for r in ficha.get("entradas", {}) if r != "herramientas"]:
			continue
		if not mundo.era_alcanzada(faccion, ficha.get("era_minima", "primitiva")) or not all(mundo.tiene_tec(faccion, t) for t in ficha.get("requiere_tec", [])):
			continue
		es_orbital = mundo.orden_era(ficha.get("era_minima", "primitiva")) >= mundo.orden_era("orbital")
		candidatos.append((es_orbital != orbital, float(ficha.get("trabajadores", 0.0)), -energia, identificador, energia))
	if not candidatos:
		return "", 0.0
	elegido = min(candidatos)
	return elegido[3], elegido[4]


def _edificio_con(mundo: Mundo, faccion: E.Faccion, efecto: str) -> tuple[str, float]:
	"""Edificio espacial más sencillo que da un efecto (soporte vital o vivienda) y cuánto da cada uno.

	Se prefiere uno que la facción sepa construir; si no hay, el de era más temprana, porque
	los módulos llegan prefabricados. Devuelve ``("", 0)`` si el contenido no tiene ninguno.
	"""
	candidatos = []
	for identificador in sorted(mundo.contenido.de("edificios")):
		ficha = mundo.contenido.de("edificios")[identificador]
		valor = float(ficha.get("efectos", {}).get(efecto, 0.0))
		if valor <= 0 or mundo.orden_era(ficha.get("era_minima", "primitiva")) < mundo.orden_era("orbital"):
			continue
		sabe = mundo.era_alcanzada(faccion, ficha.get("era_minima", "primitiva")) and all(mundo.tiene_tec(faccion, t) for t in ficha.get("requiere_tec", []))
		candidatos.append((not sabe, mundo.orden_era(ficha.get("era_minima", "primitiva")), valor, identificador))
	if not candidatos:
		return "", 0.0
	elegido = min(candidatos)
	return elegido[3], elegido[2]


def abandonar(mundo: Mundo, asentamiento: E.Asentamiento, causa: str) -> None:
	"""Cierra una colonia sin gente: quedan restos recuperables y un hecho en la cronología."""
	p = mundo.partida
	if asentamiento.abandonado:
		return
	faccion = p.facciones[asentamiento.faccion]
	fraccion = _aj(mundo, "recuperacion_abandono", 0.3)
	materiales = dict(asentamiento.inventario)
	edificios = mundo.contenido.de("edificios")
	for identificador, hecho in asentamiento.edificios.items():
		for recurso, cantidad in edificios.get(identificador, {}).get("coste", {}).items():
			materiales[recurso] = materiales.get(recurso, 0.0) + cantidad * hecho.cantidad * fraccion
	EC.crear_restos(mundo, asentamiento.cuerpo, materiales, faccion.id, [], asentamiento.nombre)
	asentamiento.inventario = {}
	asentamiento.cohortes = E.Cohortes()
	asentamiento.abandonado = True
	for nave in p.naves.values():
		if nave.lugar == asentamiento.id:
			nave.lugar = asentamiento.cuerpo
	interrumpir = EC.ajeno("logistica", "interrumpir")
	for ruta in p.rutas.values():
		if asentamiento.id in (ruta.origen, ruta.destino) and ruta.activa:
			if interrumpir is not None:
				interrumpir(mundo, ruta, "asentamiento abandonado")
			else:
				ruta.activa = False
				ruta.interrumpida_por = "asentamiento abandonado"
	if faccion.capital == asentamiento.id:
		faccion.capital = ""
		comun.capital_de(mundo, faccion)
	textos = {"evacuada": "{lugar} queda vacía tras la evacuación. Sus instalaciones se pueden recuperar más adelante.",
		"soporte": "{lugar} se ha perdido: el soporte vital falló y no quedó nadie.",
		"despoblada": "{lugar} ha quedado despoblada y se abandona."}
	mundo.contar("colonizacion", textos.get(causa, textos["despoblada"]), faccion.id, asentamiento.id, E.IMPORTANTE, "colonizacion", "aviso_importante", lugar=asentamiento.nombre)


# --- Turno ---------------------------------------------------------------------------------

def turno(mundo: Mundo) -> None:
	"""Soporte vital, autonomía y deriva de las colonias."""
	p = mundo.partida
	for asentamiento_id in sorted(p.asentamientos, key=lambda i: int(i[3:]) if i[3:].isdigit() else 0):
		asentamiento = p.asentamientos[asentamiento_id]
		if asentamiento.abandonado or asentamiento.tipo not in TIPOS_COLONIA:
			continue
		faccion = p.facciones.get(asentamiento.faccion)
		if faccion is None:
			continue
		_soporte(mundo, faccion, asentamiento)
		if asentamiento.abandonado:
			continue
		_autonomia(mundo, faccion, asentamiento)
		_seguir_ambiente(mundo, faccion, asentamiento)


def _soporte(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> None:
	"""Vigila el soporte vital: avisa cuando va justo y cuando ya no alcanza, y cierra la colonia vacía."""
	poblacion = asentamiento.cohortes.total()
	if poblacion < _aj(mundo, "colonos_minimos", 5):
		abandonar(mundo, asentamiento, "soporte" if f"soporte_fallido:{asentamiento.id}" in mundo.partida.banderas else "despoblada")
		return
	necesitan, capacidad = cobertura_soporte(mundo, asentamiento)
	if necesitan <= 0:
		return
	cubierto = capacidad / necesitan
	if cubierto >= 1.15:
		return
	if cubierto >= 1.0:
		if faccion.es_jugador and EC.aviso_espaciado(mundo, f"soporte_justo:{asentamiento.id}", 8):
			mundo.avisar("colonizacion", "El soporte vital de {lugar} va muy justo: mantiene a {capacidad} personas y lo necesitan {necesitan}. Construye más instalaciones antes de que crezca.", E.IMPORTANTE, asentamiento.id, "aviso_importante",
				lugar=asentamiento.nombre, capacidad=round(capacidad), necesitan=round(necesitan))
		return
	mundo.partida.banderas[f"soporte_fallido:{asentamiento.id}"] = mundo.partida.turno
	asentamiento.descontento = comun.limitar(asentamiento.descontento + 0.05)
	if EC.aviso_espaciado(mundo, f"soporte_falla:{asentamiento.id}", 3):
		mundo.contar("colonizacion", "El soporte vital de {lugar} no da abasto: faltan instalaciones para {faltan} personas, que están expuestas. Refuerza la colonia o evacúala.", faccion.id, asentamiento.id, E.CRITICO, "colonizacion", "aviso_critico",
			lugar=asentamiento.nombre, faltan=round(necesitan - capacidad))


def _seguir_ambiente(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> None:
	"""El soporte que da el ambiente sigue, poco a poco, a la habitabilidad real del mundo.

	Así la terraformación (que dirige el sistema ecológico) o un deterioro del clima acaban
	notándose en las colonias de superficie: necesitan menos o más soporte artificial.
	"""
	if asentamiento.tipo != "colonia" or mundo.partida.turno % 5:
		return
	habitabilidad, _factores = EC.uni().habitabilidad(mundo.partida, mundo.contenido, asentamiento.cuerpo, EC.linaje_de(mundo, faccion))
	diferencia = float(habitabilidad) - asentamiento.soporte_vital
	asentamiento.soporte_vital = comun.limitar(asentamiento.soporte_vital + max(-0.05, min(0.05, diferencia)))


def _autonomia(mundo: Mundo, faccion: E.Faccion, asentamiento: E.Asentamiento) -> None:
	"""La autonomía se acerca poco a poco a la parte de su consumo que la colonia produce."""
	produce = consume = 0.0
	for recurso in ("alimento", "agua", "energia", "herramientas", "materiales", "bienes", "medicinas"):
		flujo = asentamiento.flujos.get(recurso, {})
		consumido = flujo.get("consumido", 0.0)
		produce += min(consumido, flujo.get("producido", 0.0))
		consume += consumido
	objetivo = produce / consume if consume > 0 else asentamiento.autonomia
	industria = min(1.0, EC.edificios_categoria(mundo, asentamiento, "industria") / 5.0)
	objetivo = comun.limitar(objetivo * (0.7 + 0.3 * industria) + mundo.mod(faccion, "autonomia"))
	paso = _aj(mundo, "subida_autonomia", 0.03)
	asentamiento.autonomia = comun.limitar(asentamiento.autonomia + max(-paso, min(paso, objetivo - asentamiento.autonomia)))
	# Deriva política: una colonia autosuficiente, lejana y mal atendida se siente menos ligada.
	capital = comun.capital_de(mundo, faccion)
	if capital is None or capital.id == asentamiento.id:
		return
	lejania = {"orbita": 0.0, "sistema": 0.3, "galaxia": 0.8, "universo": 1.0}[EC.ambito(capital.cuerpo, asentamiento.cuerpo)]
	deriva = _aj(mundo, "deriva_descontento", 0.01) * asentamiento.autonomia * lejania * (1.2 - asentamiento.bienestar) - 0.004
	asentamiento.descontento = comun.limitar(asentamiento.descontento + deriva)


# --- Órdenes ------------------------------------------------------------------------------

def _orden_evaluar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``evaluar_destino``: destino. No cambia nada; devuelve el informe en ``datos``."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	informe = evaluar_destino(mundo, faccion, str(orden.get("destino", "")))
	if not informe["evaluable"]:
		primera = informe["notas"][0]
		resultado = mal(primera["texto"], **primera["huecos"])
	else:
		resultado = bien("{nombre}: habitabilidad estimada del {hab} por ciento. Asentamiento recomendado: {tipo}.", nombre=informe["nombre"], hab=round(informe["habitabilidad"] * 100), tipo=NOMBRE_TIPO[informe["tipo_sugerido"]])
	resultado.datos = informe
	return resultado


CARGA_RECOMENDADA = (("alimento", 0.35), ("agua", 0.25), ("componentes", 0.15), ("materiales", 0.15), ("medicinas", 0.05))


def carga_recomendada(mundo: Mundo, naves: list[str], origen: str) -> dict[str, float]:
	"""Carga aconsejada para una expedición: víveres, agua y piezas para los primeros turnos.

	Reparte la bodega de las naves entre lo imprescindible sin sacar del origen más de una quinta
	parte de lo que guarda. Es la misma que usa el gobierno automático.
	"""
	p = mundo.partida
	bodega = 0.0
	for nave in naves:
		diseno = p.disenos.get(p.naves[nave].diseno) if nave in p.naves else None
		bodega += float(diseno.cifras.get("carga", 0.0)) if diseno else 0.0
	base = p.asentamientos.get(origen)
	carga: dict[str, float] = {}
	if base is not None and bodega > 4.0:
		for recurso, parte in CARGA_RECOMENDADA:
			cantidad = min(bodega * parte, base.inventario.get(recurso, 0.0) * 0.2)
			if cantidad >= 1.0:
				carga[recurso] = cantidad
	return carga


def _orden_fundar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``fundar_colonia``: naves, origen, destino, colonos, carga, tipo_colonia, region, nombre. Lanza la misión de colonización."""
	from . import misiones
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No existe esa facción.")
	destino = str(orden.get("destino", ""))
	informe = evaluar_destino(mundo, faccion, destino)
	if not informe["evaluable"]:
		primera = informe["notas"][0]
		return mal(primera["texto"], **primera["huecos"])
	tipo = str(orden.get("tipo_colonia") or informe["tipo_sugerido"])
	necesita = TEC_TIPO.get(tipo)
	if necesita and necesita in mundo.contenido.de("tecnologias") and not mundo.tiene_tec(faccion, necesita):
		return mal("Para fundar ese tipo de asentamiento hace falta la tecnología {tec}.", tec=mundo.contenido.de("tecnologias")[necesita]["nombre"])
	colonos = float(orden.get("colonos", 0.0))
	carga = {str(r): float(c) for r, c in (orden.get("carga") or {}).items()}
	if "alimento" not in carga and orden.get("viveres_automaticos", True):
		# Víveres para arrancar: lo que quepa en las bodegas, sin dejar al origen sin comida.
		origen = mundo.partida.asentamientos.get(str(orden.get("origen", "")))
		deseado = colonos * _aj(mundo, "viveres_iniciales_por_colono", 0.5)
		naves = [mundo.partida.naves[n] for n in (orden.get("naves") or []) if n in mundo.partida.naves]
		libre = max(0.0, misiones.capacidades(mundo, naves)["carga"] - sum(carga.values())) if naves else 0.0
		if origen is not None:
			carga["alimento"] = min(deseado, libre, origen.inventario.get("alimento", 0.0) * 0.5)
	datos = {"colonos": colonos, "carga": {r: c for r, c in carga.items() if c > 0}, "tipo_colonia": tipo, "region": str(orden.get("region", "")), "nombre": str(orden.get("nombre", "")),
		"esperar_ventana": bool(orden.get("esperar_ventana", True))}
	es_orbital = tipo in EC.TIPOS_ORBITALES
	mision, plan = misiones.lanzar(mundo, faccion, "estacion" if es_orbital else "colonizacion", list(orden.get("naves") or []), str(orden.get("origen", "")), destino, datos, str(orden.get("ordenada_por", "jugador")))
	if mision is None:
		primero = plan["motivos"][0]
		resultado = mal(primero["texto"], **primero["huecos"])
		resultado.datos = plan
		return resultado
	resultado = bien("La expedición colonizadora parte hacia {destino} con {n} colonos. Llegará en {turnos} turnos.", destino=informe["nombre"], n=round(float(mision.datos.get("personas", 0.0))), turnos=plan["turnos"] + plan["espera"])
	resultado.datos = {"mision": mision.id, **plan}
	return resultado


def _orden_evacuar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``evacuar_colonia``: asentamiento (colonia), naves, llevar_a (asentamiento de acogida). Las naves van, recogen y vuelven."""
	from . import misiones
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	colonia = p.asentamientos.get(str(orden.get("asentamiento")))
	acogida = p.asentamientos.get(str(orden.get("llevar_a")))
	if faccion is None or colonia is None or colonia.faccion != faccion.id or colonia.abandonado:
		return mal("Esa colonia no es tuya.")
	if acogida is None or acogida.faccion != faccion.id or acogida.abandonado or acogida.id == colonia.id:
		return mal("Indica otro asentamiento tuyo que acoja a los evacuados.")
	naves = list(orden.get("naves") or [])
	if not naves:
		return mal("Hay que elegir las naves que harán la evacuación.")
	origen = p.naves[naves[0]].lugar if naves[0] in p.naves else ""
	tipo = "rescate" if orden.get("rescate") else "evacuacion"
	mision, plan = misiones.lanzar(mundo, faccion, tipo, naves, origen, colonia.id, {"llevar_a": acogida.id}, str(orden.get("ordenada_por", "jugador")))
	if mision is None:
		primero = plan["motivos"][0]
		resultado = mal(primero["texto"], **primero["huecos"])
		resultado.datos = plan
		return resultado
	# El regreso es hacia el asentamiento de acogida, no hacia donde estaban las naves.
	# Se toma la misma duración que la ida: es una estimación prudente del trayecto de vuelta.
	mision.datos["plan"]["turnos_vuelta"] = max(1, plan["turnos"])
	plazas = misiones.capacidades(mundo, [p.naves[n] for n in naves])
	return bien("Evacuación en marcha: las naves llegan a {lugar} en {turnos} turnos y pueden recoger a {plazas} de sus {poblacion} habitantes.", lugar=colonia.nombre, turnos=plan["turnos"],
		plazas=round(plazas["pasajeros"] + plazas["colonos"]), poblacion=round(colonia.cohortes.total()))


def _orden_reforzar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``reforzar_colonia``: asentamiento (colonia), naves, origen, colonos, carga. Envía gente y suministros a una colonia existente."""
	from . import misiones
	faccion = comun.dueno(orden, mundo)
	colonia = mundo.partida.asentamientos.get(str(orden.get("asentamiento")))
	if faccion is None or colonia is None or colonia.faccion != faccion.id or colonia.abandonado:
		return mal("Esa colonia no es tuya.")
	datos = {"pasajeros": float(orden.get("colonos", 0.0)), "carga": dict(orden.get("carga") or {})}
	if datos["pasajeros"] <= 0 and not datos["carga"]:
		return mal("Indica cuántas personas o qué carga quieres enviar.")
	mision, plan = misiones.lanzar(mundo, faccion, "transporte", list(orden.get("naves") or []), str(orden.get("origen", "")), colonia.id, datos, str(orden.get("ordenada_por", "jugador")))
	if mision is None:
		primero = plan["motivos"][0]
		resultado = mal(primero["texto"], **primero["huecos"])
		resultado.datos = plan
		return resultado
	return bien("El refuerzo sale hacia {lugar} y llegará en {turnos} turnos.", lugar=colonia.nombre, turnos=plan["turnos"] + plan["espera"])


def sugerencias_ia(mundo: Mundo, faccion: E.Faccion) -> list[tuple[float, dict[str, Any], str]]:
	"""Propuestas para la IA: fundar una colonia si tiene nave colonizadora libre y un buen destino."""
	from . import misiones
	p = mundo.partida
	sugerencias: list[tuple[float, dict[str, Any], str]] = []
	libres = [n for n in p.naves.values() if n.faccion == faccion.id and not n.mision and n.lugar in p.asentamientos
		and p.disenos.get(n.diseno) is not None and p.disenos[n.diseno].cifras.get("colonos", 0.0) > 0]
	if not libres or p.turno % 4:
		# Evaluar destinos es caro y los mundos no cambian de un turno a otro: se mira uno de cada cuatro.
		return sugerencias
	candidatos = candidatos_colonizacion(mundo, faccion, 5)
	for nave in sorted(libres, key=lambda n: n.id)[:1]:
		origen = p.asentamientos[nave.lugar]
		plazas = p.disenos[nave.diseno].cifras.get("colonos", 0.0) * nave.cantidad
		colonos = min(plazas, origen.cohortes.total() * 0.1)
		for candidato in candidatos:
			if candidato["ocupado_por"] or colonos < _aj(mundo, "colonos_minimos", 5):
				continue
			tipo = "estacion" if candidato["tipo_sugerido"] in EC.TIPOS_ORBITALES else "colonizacion"
			if misiones.planificar(mundo, faccion, tipo, [nave.id], origen.id, candidato["id"], {"colonos": colonos})["viable"]:
				sugerencias.append((0.35 + 0.4 * candidato["puntuacion"], {"tipo": "fundar_colonia", "faccion": faccion.id, "naves": [nave.id], "origen": origen.id,
					"destino": candidato["id"], "colonos": colonos, "ordenada_por": "ia"}, "Hay un mundo prometedor al alcance y una nave colonizadora libre."))
				break
	return sugerencias


ORDENES = {
	"evaluar_destino": _orden_evaluar,
	"fundar_colonia": _orden_fundar,
	"evacuar_colonia": _orden_evacuar,
	"reforzar_colonia": _orden_reforzar,
}
