"""Ciencia y tecnología: del conocimiento a la adopción social.

Una tecnología recorre cuatro pasos distintos y visibles (``estado.ORDEN_TEC``):

1. **Conocimiento** (``investigando`` -> ``conocida``): se investiga con los puntos que dan los
   edificios de ciencia (flujo ``conocimiento``) y la población educada. El esfuerzo se reparte
   entre ciencia básica y aplicada. La básica alimenta además ``Faccion.conocimiento_basico``,
   un fondo que abarata las aplicadas y que las aplicadas avanzadas exigen.
2. **Prototipo** (``prototipo``): consume los materiales de ``prototipo`` en un asentamiento
   concreto, que debe tener el ``requiere_edificio`` si la tecnología lo pide.
3. **Producción industrial** (``produccion``): exige capacidad industrial (edificios de la
   categoría industria en funcionamiento) igual o mayor que ``industria``.
4. **Adopción social** (``adoptada``): crece poco a poco según educación, desigualdad y leyes.
   Los efectos de la tecnología pesan según su adopción (ver ``modificadores``).

Saber algo no construye nada: conocer una tecnología **no crea** edificios, naves ni unidades;
solo permite que otros sistemas los ofrezcan cuando comprueban ``mundo.tiene_tec``.

Los pasos sin coste (un prototipo sin materiales, una industria de cero) se dan solos: una banda
de cazadores no necesita un polígono industrial para adoptar el fuego. Las ciencias básicas no
tienen prototipo ni industria.

Claves de ``efectos`` que lee este módulo: ninguna; los efectos numéricos los suma
``modificadores`` y los desbloqueos son los ``requiere_tec`` de otras secciones.
"""

from __future__ import annotations

import copy
from typing import Any

from .. import comun
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal

FASES = ("social",)

# Con qué categoría de edificios se relaciona cada rama: lo que una civilización hace orienta lo que descubre.
RAMA_CATEGORIA = {
	"agricultura": "agricultura", "mineria": "extraccion", "materiales": "industria", "industria": "industria",
	"energia": "energia", "ciencia": "ciencia", "medicina": "servicios", "sociedad": "gobierno", "cultura": "servicios",
	"informacion": "ciencia", "comercio": "comercio", "transporte": "transporte", "militar": "militar", "espacio": "espacial",
	"construccion": "vivienda", "ecologia": "soporte",
}


def _defs(mundo: Mundo) -> dict[str, dict[str, Any]]:
	return mundo.contenido.de("tecnologias")


_PUESTO = {estado: puesto for puesto, estado in enumerate(E.ORDEN_TEC)}


def _indice(estado: str) -> int:
	return _PUESTO[estado]


def _conocida(faccion: E.Faccion, tec: str) -> bool:
	"""¿Se sabe ya (aunque no se fabrique)?"""
	situacion = faccion.tecnologias.get(tec)
	return situacion is not None and _indice(situacion.estado) >= _indice(E.TEC_CONOCIDA)


def educacion_media(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Educación media ponderada por población."""
	lugares = mundo.partida.asentamientos_de(faccion.id)
	peso = sum(a.cohortes.total() for a in lugares)
	if peso <= 0:
		return 0.0
	return sum(a.educacion * a.cohortes.total() for a in lugares) / peso


def desigualdad_media(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Desigualdad media ponderada por población."""
	lugares = mundo.partida.asentamientos_de(faccion.id)
	peso = sum(a.cohortes.total() for a in lugares)
	if peso <= 0:
		return 0.0
	return sum(a.desigualdad * a.cohortes.total() for a in lugares) / peso


def puntos_investigacion(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Puntos de investigación del turno: lo que producen los edificios de ciencia más la gente educada."""
	lugares = mundo.partida.asentamientos_de(faccion.id)
	de_edificios = sum(a.flujos.get("conocimiento", {}).get("producido", 0.0) for a in lugares)
	por_mil = float(mundo.ajuste("tecnologia", "puntos_por_mil_adultos", 0.6))
	de_gente = sum(a.cohortes.adultos / 1000.0 * (0.15 + a.educacion) * por_mil for a in lugares)
	# Una sociedad pequeña también piensa: el suelo evita que una banda no descubra nada nunca.
	suelo = float(mundo.ajuste("tecnologia", "puntos_minimos", 0.4)) if lugares else 0.0
	return max(suelo, de_edificios + de_gente) * mundo.factor(faccion, "investigacion")


def capacidad_industrial(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Capacidad para fabricar en serie: edificios de industria activos, por su rendimiento y estado."""
	definiciones = mundo.contenido.de("edificios")
	total = 0.0
	for asentamiento in mundo.partida.asentamientos_de(faccion.id):
		for identificador, edificado in asentamiento.edificios.items():
			if edificado.activo and definiciones.get(identificador, {}).get("categoria") == "industria":
				# Una fábrica moderna vale por varios talleres antiguos: pesa según la era a la que pertenece.
				peso = max(1.0, mundo.orden_era(definiciones[identificador].get("era_minima", "primitiva")) - 2.0)
				# Una fábrica parada porque sus almacenes están llenos sigue siendo capacidad: puede fabricar en cuanto se le pida.
				rendimiento = 1.0 if edificado.causa == "sin_demanda" else edificado.rendimiento
				total += edificado.cantidad * edificado.condicion * rendimiento * peso
	return total


def requisito_basico(mundo: Mundo, tec: dict[str, Any]) -> float:
	"""Ciencia básica acumulada que exige una tecnología aplicada avanzada."""
	if tec.get("tipo") != "aplicada" or mundo.orden_era(tec["era"]) < mundo.orden_era(str(mundo.ajuste("tecnologia", "era_exige_basica", "industrial"))):
		return 0.0
	return float(tec["coste"]) * float(mundo.ajuste("tecnologia", "fraccion_basica_exigida", 0.3))


def coste_efectivo(mundo: Mundo, faccion: E.Faccion, tec: dict[str, Any]) -> float:
	"""Coste de investigar: la ciencia básica acumulada abarata las aplicadas, hasta la mitad."""
	coste = max(0.01, float(tec["coste"]))
	if tec.get("tipo") == "aplicada":
		fondo = faccion.conocimiento_basico
		coste *= 1.0 - 0.5 * fondo / (fondo + 4.0 * coste)
	return coste


def faltan_para_investigar(mundo: Mundo, faccion: E.Faccion, tec: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
	"""Motivos (plantilla y huecos) por los que aún no se puede investigar. Vacío = se puede."""
	definiciones = _defs(mundo)
	motivos: list[tuple[str, dict[str, Any]]] = []
	nombre = lambda i: definiciones.get(i, {}).get("nombre", i)  # noqa: E731
	if mundo.orden_era(tec["era"]) > mundo.orden_era(faccion.era) + int(mundo.ajuste("tecnologia", "eras_de_adelanto", 1)):
		motivos.append(("Pertenece a una era demasiado lejana: {era}.", {"era": mundo.contenido.de("eras").get(tec["era"], {}).get("nombre", tec["era"])}))
	for previo in tec.get("requiere", []):
		if not _conocida(faccion, previo):
			motivos.append(("Falta conocer {tec}.", {"tec": nombre(previo)}))
	alguna = tec.get("requiere_alguna", [])
	if alguna and not any(_conocida(faccion, previo) for previo in alguna):
		motivos.append(("Falta conocer al menos una de: {lista}.", {"lista": ", ".join(nombre(p) for p in alguna)}))
	for otra, situacion in faccion.tecnologias.items():
		excluyentes = definiciones.get(otra, {}).get("excluye", [])
		if _indice(situacion.estado) >= _indice(E.TEC_CONOCIDA) and (tec["id"] in excluyentes or otra in tec.get("excluye", [])):
			motivos.append(("Es incompatible con {tec}, que ya se ha elegido.", {"tec": nombre(otra)}))
	exigido = requisito_basico(mundo, tec)
	if faccion.conocimiento_basico + 1e-9 < exigido:
		motivos.append(("Hace falta más ciencia básica acumulada: {actual} de {objetivo}.", {"actual": round(faccion.conocimiento_basico, 1), "objetivo": round(exigido, 1)}))
	return motivos


def disponibles(mundo: Mundo, faccion: E.Faccion) -> list[str]:
	"""Tecnologías que se pueden empezar a investigar ahora, por era y nombre."""
	lista = []
	for identificador, tec in _defs(mundo).items():
		if not _conocida(faccion, identificador) and not faltan_para_investigar(mundo, faccion, tec):
			lista.append(identificador)
	return sorted(lista, key=lambda i: (mundo.orden_era(_defs(mundo)[i]["era"]), _defs(mundo)[i]["nombre"]))


def _situacion(faccion: E.Faccion, tec: str, origen: str = "propia") -> E.EstadoTec:
	"""Situación de una tecnología en la facción; se crea al empezar a trabajar en ella."""
	if tec not in faccion.tecnologias:
		faccion.tecnologias[tec] = E.EstadoTec(origen=origen)
	return faccion.tecnologias[tec]


def _descubrir(mundo: Mundo, faccion: E.Faccion, identificador: str, origen: str) -> None:
	"""Pasa una tecnología a conocida y lo cuenta."""
	tec = _defs(mundo)[identificador]
	situacion = _situacion(faccion, identificador, origen)
	if _indice(situacion.estado) >= _indice(E.TEC_CONOCIDA):
		return
	situacion.estado = E.TEC_CONOCIDA
	situacion.progreso = float(tec["coste"])
	if situacion.origen == "propia":
		situacion.origen = origen
	if identificador in faccion.investigando:
		faccion.investigando.remove(identificador)
	textos = {
		"difusion": "{pueblo} aprende {tec} de sus vecinos.", "tratado": "{pueblo} recibe {tec} por un acuerdo.",
		"espionaje": "{pueblo} se hace con los secretos de {tec}.", "ingenieria_inversa": "{pueblo} descifra {tec} estudiando restos ajenos.",
		"hallazgo": "{pueblo} da con {tec} casi por casualidad.", "propia": "{pueblo} descubre {tec}.",
	}
	mundo.contar("descubrimiento", textos.get(origen, textos["propia"]), faccion.id, "", E.IMPORTANTE, "ciencia", "tecnologia", pueblo=faccion.nombre, tec=tec["nombre"])
	_avanzar_pasos_gratuitos(mundo, faccion, identificador)


def _avanzar_pasos_gratuitos(mundo: Mundo, faccion: E.Faccion, identificador: str) -> None:
	"""Da solos los pasos que no cuestan nada (ciencia básica, técnicas sin materiales ni fábrica)."""
	tec = _defs(mundo)[identificador]
	situacion = faccion.tecnologias[identificador]
	basica = tec.get("tipo") == "basica"
	if situacion.estado == E.TEC_CONOCIDA and (basica or (not tec.get("prototipo") and not tec.get("requiere_edificio"))):
		situacion.estado = E.TEC_PROTOTIPO
	if situacion.estado == E.TEC_PROTOTIPO and (basica or float(tec.get("industria", 0.0)) <= 0.0):
		situacion.estado = E.TEC_PRODUCCION


def impulsar(mundo: Mundo, faccion: E.Faccion, fraccion: float, tec: str | None = None, rama: str | None = None, origen: str = "hallazgo") -> str:
	"""Suma (o resta) progreso, como fracción del coste, a una tecnología. Devuelve la afectada.

	Sin ``tec``, elige la primera de la cola (de la ``rama`` pedida si se indica) y, si no hay
	cola, la primera disponible de esa rama.
	"""
	definiciones = _defs(mundo)
	if tec is None:
		candidatas = [i for i in faccion.investigando if rama is None or definiciones.get(i, {}).get("rama") == rama]
		if not candidatas:
			candidatas = [i for i in disponibles(mundo, faccion) if rama is None or definiciones[i].get("rama") == rama]
		if not candidatas:
			return ""
		tec = candidatas[0]
	if tec not in definiciones or _conocida(faccion, tec):
		return ""
	situacion = _situacion(faccion, tec, origen)
	coste = coste_efectivo(mundo, faccion, definiciones[tec])
	situacion.progreso = max(0.0, situacion.progreso + fraccion * coste)
	if situacion.progreso + 1e-9 >= coste:
		_descubrir(mundo, faccion, tec, origen)
	return tec


def transferir(mundo: Mundo, de: str, a: str, tec: str, origen: str = "tratado") -> bool:
	"""Una facción enseña una tecnología a otra. Solo se puede enseñar lo que se sabe."""
	p = mundo.partida
	if de not in p.facciones or a not in p.facciones or tec not in _defs(mundo):
		return False
	if not _conocida(p.facciones[de], tec) or _conocida(p.facciones[a], tec):
		return False
	_descubrir(mundo, p.facciones[a], tec, origen)
	return True


def ingenieria_inversa(mundo: Mundo, faccion: E.Faccion, tec: str, calidad: float) -> bool:
	"""Estudiar restos o hallazgos acerca a una tecnología ajena; ``calidad`` 0..1 dice cuánto."""
	if tec not in _defs(mundo) or _conocida(faccion, tec):
		return False
	impulsar(mundo, faccion, 0.6 * comun.limitar(calidad), tec, origen="ingenieria_inversa")
	return True


# --- Turno ---------------------------------------------------------------------------

def _investigar_turno(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Reparte los puntos del turno entre la ciencia básica y la aplicada de la cola."""
	definiciones = _defs(mundo)
	faccion.investigando = [i for i in faccion.investigando if i in definiciones and not _conocida(faccion, i)]
	puntos = puntos_investigacion(mundo, faccion)
	if puntos <= 0:
		return
	reparto = comun.limitar(faccion.reparto_basica)
	a_basica = puntos * reparto * mundo.factor(faccion, "investigacion_basica")
	a_aplicada = puntos * (1.0 - reparto) * mundo.factor(faccion, "investigacion_aplicada")
	faccion.conocimiento_basico += a_basica * float(mundo.ajuste("tecnologia", "fondo_basico", 0.5))
	partes = {"basica": a_basica, "aplicada": a_aplicada}
	for tipo in ("basica", "aplicada"):
		cola = [i for i in faccion.investigando if definiciones[i].get("tipo") == tipo and not faltan_para_investigar(mundo, faccion, definiciones[i])]
		otra = "aplicada" if tipo == "basica" else "basica"
		if not cola:
			# Sin nada que investigar de este tipo, la mitad del esfuerzo se aprovecha en el otro.
			partes[otra] += partes[tipo] * 0.5
			partes[tipo] = 0.0
	for tipo in ("basica", "aplicada"):
		restante = partes[tipo]
		for identificador in list(faccion.investigando):
			if restante <= 1e-9:
				break
			tec = definiciones[identificador]
			if tec.get("tipo") != tipo or faltan_para_investigar(mundo, faccion, tec):
				continue
			situacion = _situacion(faccion, identificador)
			coste = coste_efectivo(mundo, faccion, tec)
			gastado = min(restante, coste - situacion.progreso)
			situacion.progreso += max(0.0, gastado)
			restante -= max(0.0, gastado)
			_experimentar(mundo, faccion, identificador, coste)
			if situacion.progreso + 1e-9 >= coste:
				_descubrir(mundo, faccion, identificador, "propia")


def _experimentar(mundo: Mundo, faccion: E.Faccion, identificador: str, coste: float) -> None:
	"""La investigación no es lineal: a veces un experimento acorta el camino y a veces lo cierra."""
	situacion = faccion.tecnologias[identificador]
	nombre = _defs(mundo)[identificador]["nombre"]
	if mundo.azar.probabilidad(float(mundo.ajuste("tecnologia", "prob_avance", 0.05))):
		situacion.progreso += coste * 0.12
		mundo.contar("ciencia", "Un experimento afortunado acelera la investigación de {tec}.", faccion.id, "", E.DETALLE, "ciencia", "", tec=nombre)
	elif mundo.azar.probabilidad(float(mundo.ajuste("tecnologia", "prob_callejon", 0.03))):
		situacion.progreso = max(0.0, situacion.progreso - coste * 0.06)
		mundo.contar("ciencia", "Una línea de trabajo sobre {tec} resulta un callejón sin salida.", faccion.id, "", E.DETALLE, "ciencia", "", tec=nombre)


def _hallazgos_fortuitos(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Lo que una civilización hace mucho, acaba enseñándole cosas que no buscaba."""
	if not mundo.azar.probabilidad(float(mundo.ajuste("tecnologia", "prob_fortuito", 0.04))):
		return
	definiciones_edificios = mundo.contenido.de("edificios")
	cuenta: dict[str, float] = {}
	for asentamiento in mundo.partida.asentamientos_de(faccion.id):
		for identificador, edificado in asentamiento.edificios.items():
			categoria = definiciones_edificios.get(identificador, {}).get("categoria", "")
			cuenta[categoria] = cuenta.get(categoria, 0.0) + edificado.cantidad
	candidatas = [i for i in disponibles(mundo, faccion) if i not in faccion.investigando and cuenta.get(RAMA_CATEGORIA.get(_defs(mundo)[i]["rama"], ""), 0.0) >= 3]
	if candidatas:
		impulsar(mundo, faccion, 0.25, mundo.azar.elegir(candidatas), origen="hallazgo")


def _difusion(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Las ideas viajan: lo que un vecino ya fabrica se aprende antes, según lo bien que se entiendan."""
	p = mundo.partida
	definiciones = _defs(mundo)
	ritmo = float(mundo.ajuste("tecnologia", "ritmo_difusion", 0.03))
	for otra in sorted(faccion.relaciones):
		relacion = faccion.relaciones[otra]
		vecina = p.facciones.get(otra)
		if vecina is None or not vecina.viva or not relacion.contacto or relacion.en_guerra:
			continue
		apertura = ritmo * (0.2 + relacion.traduccion) * (1.0 + max(0.0, relacion.confianza))
		if comun.tratado_vigente(mundo, faccion.id, otra, "investigacion_conjunta"):
			apertura *= 3.0
		for identificador in sorted(vecina.tecnologias):
			if identificador not in definiciones or _conocida(faccion, identificador):
				continue
			if _indice(vecina.tecnologias[identificador].estado) < _indice(E.TEC_PRODUCCION):
				continue
			if faltan_para_investigar(mundo, faccion, definiciones[identificador]):
				continue
			impulsar(mundo, faccion, apertura, identificador, origen="difusion")


def _adopcion(mundo: Mundo, faccion: E.Faccion) -> None:
	"""La sociedad adopta lo que ya se fabrica, más deprisa cuanto más educada e igualitaria es."""
	p = mundo.partida
	educacion = educacion_media(mundo, faccion)
	desigualdad = desigualdad_media(mundo, faccion)
	base = float(mundo.ajuste("tecnologia", "ritmo_adopcion", 0.08))
	ritmo = base * (0.5 + educacion) * (1.0 - 0.5 * desigualdad) * mundo.factor(faccion, "adopcion")
	fomentadas: dict[str, int] = faccion.banderas.get("adopcion_fomentada", {})
	for identificador in sorted(faccion.tecnologias):
		if identificador not in _defs(mundo):
			continue
		_avanzar_pasos_gratuitos(mundo, faccion, identificador)
		situacion = faccion.tecnologias[identificador]
		if situacion.estado != E.TEC_PRODUCCION:
			continue
		extra = 2.0 if fomentadas.get(identificador, -1) >= p.turno else 1.0
		situacion.adopcion = comun.limitar(situacion.adopcion + ritmo * extra)
		if situacion.adopcion >= 0.999:
			situacion.adopcion = 1.0
			situacion.estado = E.TEC_ADOPTADA
			mundo.contar("ciencia", "{tec} ya forma parte de la vida corriente de {pueblo}.", faccion.id, "", E.NORMAL, "ciencia", "", tec=_defs(mundo)[identificador]["nombre"], pueblo=faccion.nombre)
	for identificador in [i for i, hasta in fomentadas.items() if hasta < p.turno]:
		del fomentadas[identificador]


def _olvido(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Tras un colapso, lo más avanzado se pierde primero: sin escuelas ni talleres, nadie lo mantiene."""
	lugares = mundo.partida.asentamientos_de(faccion.id)
	if not lugares:
		return
	educacion = educacion_media(mundo, faccion)
	umbral = float(mundo.ajuste("tecnologia", "educacion_olvido", 0.12))
	if faccion.estabilidad >= float(mundo.ajuste("tecnologia", "estabilidad_olvido", 0.2)) or educacion >= umbral:
		return
	definiciones = _defs(mundo)
	usadas = [i for i, s in faccion.tecnologias.items() if i in definiciones and _indice(s.estado) >= _indice(E.TEC_PRODUCCION)]
	if not usadas:
		return
	tope = max(mundo.orden_era(definiciones[i]["era"]) for i in usadas)
	if tope <= mundo.orden_era("primitiva"):
		return
	perdida = float(mundo.ajuste("tecnologia", "ritmo_olvido", 0.05))
	for identificador in sorted(usadas):
		if mundo.orden_era(definiciones[identificador]["era"]) != tope:
			continue
		situacion = faccion.tecnologias[identificador]
		situacion.adopcion = max(0.0, situacion.adopcion - perdida)
		if situacion.estado == E.TEC_ADOPTADA:
			situacion.estado = E.TEC_PRODUCCION
		elif situacion.adopcion <= 0.0:
			# Se deja de fabricar; el conocimiento queda en los libros, pero habrá que rehacer el camino.
			situacion.estado = E.TEC_CONOCIDA
			mundo.contar("ciencia", "{pueblo} ya no sabe fabricar {tec}: el saber sobrevive solo en los archivos.", faccion.id, "", E.IMPORTANTE, "ciencia", "aviso_importante",
				pueblo=faccion.nombre, tec=definiciones[identificador]["nombre"])


def turno(mundo: Mundo) -> None:
	"""Investigación, hallazgos, difusión, adopción y olvido de cada facción."""
	for identificador in sorted(mundo.partida.facciones):
		faccion = mundo.partida.facciones[identificador]
		if not faccion.viva:
			continue
		_investigar_turno(mundo, faccion)
		_hallazgos_fortuitos(mundo, faccion)
		_difusion(mundo, faccion)
		_adopcion(mundo, faccion)
		_olvido(mundo, faccion)


# --- Órdenes ---------------------------------------------------------------------------

def _tec_de(mundo: Mundo, orden: dict[str, Any]) -> dict[str, Any] | None:
	return _defs(mundo).get(str(orden.get("tec", "")))


def _investigar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Pone una tecnología en la cola de investigación (al final, o la primera con ``primero``)."""
	faccion = comun.dueno(orden, mundo)
	tec = _tec_de(mundo, orden)
	if faccion is None or tec is None:
		return mal("Esa tecnología no existe.")
	if _conocida(faccion, tec["id"]):
		return mal("{tec} ya se conoce.", tec=tec["nombre"])
	motivos = faltan_para_investigar(mundo, faccion, tec)
	if motivos:
		texto, huecos = motivos[0]
		return mal(texto, **huecos)
	if tec["id"] in faccion.investigando:
		faccion.investigando.remove(tec["id"])
	if orden.get("primero"):
		faccion.investigando.insert(0, tec["id"])
	else:
		faccion.investigando.append(tec["id"])
	_situacion(faccion, tec["id"])
	return bien("{tec} entra en la cola de investigación, en el puesto {puesto}.", tec=tec["nombre"], puesto=faccion.investigando.index(tec["id"]) + 1)


def _dejar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Saca una tecnología de la cola; el progreso hecho no se pierde."""
	faccion = comun.dueno(orden, mundo)
	tec = _tec_de(mundo, orden)
	if faccion is None or tec is None or tec["id"] not in faccion.investigando:
		return mal("Esa tecnología no está en la cola de investigación.")
	faccion.investigando.remove(tec["id"])
	return bien("Se deja de investigar {tec}. Lo avanzado se conserva.", tec=tec["nombre"])


def _fijar_reparto(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Fija qué parte del esfuerzo va a ciencia básica (0 a 1)."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay a quién dar la orden.")
	try:
		valor = float(orden.get("basica"))
	except (TypeError, ValueError):
		return mal("El reparto debe ser un número entre 0 y 1.")
	if not 0.0 <= valor <= 1.0:
		return mal("El reparto debe estar entre 0 y 1.")
	faccion.reparto_basica = valor
	return bien("La ciencia básica recibe el {basica} por ciento del esfuerzo y la aplicada el {aplicada}.", basica=round(valor * 100), aplicada=round((1 - valor) * 100))


def _lugar_de(mundo: Mundo, faccion: E.Faccion, orden: dict[str, Any]) -> E.Asentamiento | None:
	"""Asentamiento indicado en la orden o, si no se dice, la capital."""
	if orden.get("asentamiento"):
		lugar = mundo.partida.asentamientos.get(str(orden["asentamiento"]))
		return lugar if lugar and lugar.faccion == faccion.id and not lugar.abandonado else None
	return comun.capital_de(mundo, faccion)


def _nombres_faltas(mundo: Mundo, faltas: dict[str, float]) -> str:
	recursos = mundo.contenido.de("recursos")
	return ", ".join(f"{recursos.get(r, {}).get('nombre', r)} {round(c, 1)}" for r, c in sorted(faltas.items()))


def _comunicados(mundo: Mundo, faccion: E.Faccion, lugar: E.Asentamiento) -> list[E.Asentamiento]:
	"""Asentamientos propios a los que se llega desde ``lugar`` por rutas activas y sin interrumpir, en orden estable."""
	p = mundo.partida
	vistos = {lugar.id}
	frontera = [lugar.id]
	while frontera:
		actual = frontera.pop()
		for ruta in p.rutas.values():
			if not ruta.activa or ruta.interrumpida_por or actual not in (ruta.origen, ruta.destino):
				continue
			otro = ruta.destino if ruta.origen == actual else ruta.origen
			asentamiento = p.asentamientos.get(otro)
			if otro not in vistos and asentamiento is not None and asentamiento.faccion == faccion.id and not asentamiento.abandonado:
				vistos.add(otro)
				frontera.append(otro)
	return [p.asentamientos[i] for i in sorted(vistos)]


def _construir_prototipo(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Construye el prototipo de una tecnología conocida, con materiales de un asentamiento."""
	faccion = comun.dueno(orden, mundo)
	tec = _tec_de(mundo, orden)
	if faccion is None or tec is None:
		return mal("Esa tecnología no existe.")
	situacion = faccion.tecnologias.get(tec["id"])
	if situacion is None or situacion.estado == E.TEC_INVESTIGANDO:
		return mal("Primero hay que investigar {tec}.", tec=tec["nombre"])
	if situacion.estado != E.TEC_CONOCIDA:
		return mal("{tec} ya tiene prototipo.", tec=tec["nombre"])
	lugar = _lugar_de(mundo, faccion, orden)
	if lugar is None:
		return mal("Hace falta un asentamiento propio donde construir el prototipo.")
	edificio = tec.get("requiere_edificio")
	if edificio and lugar.edificios.get(edificio, E.Edificado()).cantidad < 1:
		nombre = mundo.contenido.de("edificios").get(edificio, {}).get("nombre", edificio)
		return mal("En {lugar} no hay {edificio}, necesario para el prototipo de {tec}.", lugar=lugar.nombre, edificio=nombre, tec=tec["nombre"])
	coste = tec.get("prototipo", {})
	# Los materiales pueden venir del propio taller o de los asentamientos unidos a él por rutas en
	# servicio: un prototipo es poca carga y se reúne lo que haga falta. Nada sale de la nada.
	aportan = [lugar] + [a for a in _comunicados(mundo, faccion, lugar) if a.id != lugar.id]
	reunido: dict[str, float] = {}
	for asentamiento in aportan:
		for recurso in coste:
			reunido[recurso] = reunido.get(recurso, 0.0) + asentamiento.inventario.get(recurso, 0.0)
	faltas = comun.falta_para(reunido, coste)
	if faltas:
		# Lo que no hay en los almacenes se puede encargar a artesanos y mercaderes de fuera, pagando
		# muy por encima de su valor. No entra ningún recurso en los inventarios: solo sale dinero.
		recursos = mundo.contenido.de("recursos")
		sobrecoste = sum(cantidad * float(recursos.get(recurso, {}).get("valor_base", 1.0)) for recurso, cantidad in faltas.items()) * float(mundo.ajuste("tecnologia", "sobrecoste_prototipo", 6.0))
		if not orden.get("pagar_con_tesoro"):
			return mal("Faltan materiales para el prototipo en {lugar} y en los asentamientos comunicados con él: {faltas}. Se pueden encargar fuera pagando {precio} del tesoro.",
				lugar=lugar.nombre, faltas=_nombres_faltas(mundo, faltas), precio=round(sobrecoste))
		if faccion.tesoro < sobrecoste:
			return mal("Encargar fuera lo que falta para el prototipo ({faltas}) cuesta {precio} y en el tesoro hay {tesoro}.", faltas=_nombres_faltas(mundo, faltas), precio=round(sobrecoste), tesoro=round(faccion.tesoro))
		faccion.tesoro -= sobrecoste
		faccion.gastos_ultimo["prototipos"] = faccion.gastos_ultimo.get("prototipos", 0.0) + sobrecoste
		coste = {recurso: cantidad - faltas.get(recurso, 0.0) for recurso, cantidad in coste.items() if cantidad - faltas.get(recurso, 0.0) > 1e-9}
	for recurso, cantidad in sorted(coste.items()):
		pendiente = float(cantidad)
		for asentamiento in aportan:
			sacado = comun.sacar(asentamiento.inventario, recurso, pendiente)
			comun.apuntar_flujo(asentamiento, recurso, "consumido", sacado)
			pendiente -= sacado
			if pendiente <= 1e-9:
				break
	situacion.estado = E.TEC_PROTOTIPO
	mundo.contar("ciencia", "{lugar} termina el primer prototipo de {tec}.", faccion.id, lugar.id, E.NORMAL, "ciencia", "exito", lugar=lugar.nombre, tec=tec["nombre"])
	_avanzar_pasos_gratuitos(mundo, faccion, tec["id"])
	return bien("Prototipo de {tec} construido en {lugar}.", tec=tec["nombre"], lugar=lugar.nombre)


def _industrializar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Lleva un prototipo a producción en serie si la industria da para ello."""
	faccion = comun.dueno(orden, mundo)
	tec = _tec_de(mundo, orden)
	if faccion is None or tec is None:
		return mal("Esa tecnología no existe.")
	situacion = faccion.tecnologias.get(tec["id"])
	if situacion is None or _indice(situacion.estado) < _indice(E.TEC_PROTOTIPO):
		return mal("{tec} necesita antes un prototipo.", tec=tec["nombre"])
	if situacion.estado != E.TEC_PROTOTIPO:
		return mal("{tec} ya se produce en serie.", tec=tec["nombre"])
	exigida = float(tec.get("industria", 0.0))
	capacidad = capacidad_industrial(mundo, faccion)
	if capacidad + 1e-9 < exigida:
		return mal("La industria no basta para fabricar {tec}: capacidad {actual} de {objetivo}. Hacen falta más edificios industriales en funcionamiento.",
			tec=tec["nombre"], actual=round(capacidad, 1), objetivo=round(exigida, 1))
	situacion.estado = E.TEC_PRODUCCION
	mundo.contar("ciencia", "{pueblo} empieza a producir {tec} en serie.", faccion.id, "", E.NORMAL, "ciencia", "exito", pueblo=faccion.nombre, tec=tec["nombre"])
	return bien("{tec} pasa a producción industrial. Su adopción social llevará un tiempo.", tec=tec["nombre"])


def _fomentar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Paga campañas y formación para que una tecnología en producción se adopte al doble de ritmo."""
	faccion = comun.dueno(orden, mundo)
	tec = _tec_de(mundo, orden)
	if faccion is None or tec is None:
		return mal("Esa tecnología no existe.")
	situacion = faccion.tecnologias.get(tec["id"])
	if situacion is None or situacion.estado != E.TEC_PRODUCCION:
		return mal("Solo se puede fomentar la adopción de lo que ya se produce y aún no está extendido.")
	coste = float(tec["coste"]) * float(mundo.ajuste("tecnologia", "coste_fomento", 0.5))
	if faccion.tesoro < coste:
		return mal("Fomentar la adopción de {tec} cuesta {coste} y el tesoro tiene {tesoro}.", tec=tec["nombre"], coste=round(coste, 1), tesoro=round(faccion.tesoro, 1))
	faccion.tesoro -= coste
	turnos = int(mundo.ajuste("tecnologia", "turnos_fomento", 5))
	faccion.banderas.setdefault("adopcion_fomentada", {})[tec["id"]] = mundo.partida.turno + turnos
	return bien("Se fomenta la adopción de {tec} durante {turnos} turnos.", tec=tec["nombre"], turnos=turnos)


def _espiar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Intenta robar conocimiento a otra facción. Puede fallar y puede descubrirse."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	objetivo = p.facciones.get(str(orden.get("objetivo", "")))
	if faccion is None or objetivo is None or objetivo.id == faccion.id or not objetivo.viva:
		return mal("No existe esa facción a la que espiar.")
	if not comun.relacion(mundo, faccion.id, objetivo.id).contacto:
		return mal("Aún no hay contacto con {objetivo}.", objetivo=objetivo.nombre)
	definiciones = _defs(mundo)
	robables = [i for i in sorted(objetivo.tecnologias) if i in definiciones and _conocida(objetivo, i) and not _conocida(faccion, i)
		and not faltan_para_investigar(mundo, faccion, definiciones[i])]
	if orden.get("tec"):
		robables = [i for i in robables if i == orden["tec"]]
	if not robables:
		return mal("{objetivo} no sabe nada que se pueda aprovechar ahora.", objetivo=objetivo.nombre)
	elegida = robables[0] if orden.get("tec") else mundo.azar.elegir(robables)
	coste = float(definiciones[elegida]["coste"]) * float(mundo.ajuste("tecnologia", "coste_espionaje", 0.4))
	if faccion.tesoro < coste:
		return mal("La operación cuesta {coste} y el tesoro tiene {tesoro}.", coste=round(coste, 1), tesoro=round(faccion.tesoro, 1))
	faccion.tesoro -= coste
	ventaja = mundo.mod(faccion, "espionaje") - mundo.mod(objetivo, "espionaje")
	exito = mundo.azar.probabilidad(comun.limitar(0.45 + ventaja, 0.05, 0.9))
	descubierto = mundo.azar.probabilidad(comun.limitar(0.3 - ventaja, 0.05, 0.8))
	if descubierto:
		comun.recordar(mundo, objetivo.id, faccion.id, "espionaje", -0.3)
		relacion = comun.relacion(mundo, objetivo.id, faccion.id)
		relacion.opinion = comun.limitar(relacion.opinion - 0.2, -1.0, 1.0)
		relacion.confianza = comun.limitar(relacion.confianza - 0.25, -1.0, 1.0)
		mundo.hecho("espionaje", "{objetivo} descubre a agentes de {pueblo}.", objetivo.id, "", E.NORMAL, objetivo=objetivo.nombre, pueblo=faccion.nombre)
	if exito:
		impulsar(mundo, faccion, 0.4, elegida, origen="espionaje")
		if descubierto:
			return bien("Los agentes traen avances sobre {tec}, pero {objetivo} los ha descubierto.", tec=definiciones[elegida]["nombre"], objetivo=objetivo.nombre)
		return bien("Los agentes traen avances sobre {tec} sin ser vistos.", tec=definiciones[elegida]["nombre"])
	if descubierto:
		return bien("La operación fracasa y {objetivo} la ha descubierto.", objetivo=objetivo.nombre)
	return bien("La operación no consigue nada, aunque nadie la ha detectado.")


ORDENES = {
	"investigar": _investigar, "dejar_de_investigar": _dejar, "fijar_reparto_ciencia": _fijar_reparto,
	"construir_prototipo": _construir_prototipo, "industrializar": _industrializar, "fomentar_adopcion": _fomentar, "espiar": _espiar,
}


# --- Consultas -------------------------------------------------------------------------

def _estado_de(faccion: E.Faccion, identificador: str) -> str:
	"""Estado de una tecnología en la facción; ``desconocida`` si ni se ha empezado."""
	situacion = faccion.tecnologias.get(identificador)
	return situacion.estado if situacion else "desconocida"


def _resumen(mundo: Mundo, faccion: E.Faccion, tec: dict[str, Any]) -> dict[str, Any]:
	situacion = faccion.tecnologias.get(tec["id"])
	return {
		"id": tec["id"], "nombre": tec["nombre"], "era": tec["era"], "rama": tec["rama"], "tipo": tec["tipo"],
		"estado": _estado_de(faccion, tec["id"]), "progreso": situacion.progreso if situacion else 0.0,
		"coste": coste_efectivo(mundo, faccion, tec), "adopcion": situacion.adopcion if situacion else 0.0,
		"disponible": not _conocida(faccion, tec["id"]) and not faltan_para_investigar(mundo, faccion, tec),
		"en_cola": tec["id"] in faccion.investigando, "especulativa": bool(tec.get("especulativa")),
	}


def arbol(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Árbol textual: una entrada por era, con sus ramas y, dentro, sus tecnologías ordenadas."""
	eras = mundo.contenido.ordenados("eras")
	resultado: list[dict[str, Any]] = []
	for era in eras:
		ramas: dict[str, list[dict[str, Any]]] = {}
		for tec in _defs(mundo).values():
			if tec["era"] == era["id"]:
				ramas.setdefault(tec["rama"], []).append(_resumen(mundo, faccion, tec))
		if ramas:
			resultado.append({"era": era["id"], "nombre": era["nombre"], "ramas": [{"rama": rama, "tecnologias": sorted(ramas[rama], key=lambda t: (t["coste"], t["nombre"]))} for rama in sorted(ramas)]})
	return resultado


def prerrequisitos(mundo: Mundo, tec: str, indirectos: bool = True) -> list[str]:
	"""Prerrequisitos de una tecnología, en orden de dependencia (los más básicos primero)."""
	definiciones = _defs(mundo)
	vistos: list[str] = []

	def visitar(identificador: str, profundidad: int) -> None:
		for previo in definiciones.get(identificador, {}).get("requiere", []):
			if previo in definiciones and previo not in vistos:
				if indirectos:
					visitar(previo, profundidad + 1)
				vistos.append(previo)

	visitar(tec, 0)
	return vistos


def ruta_hasta(mundo: Mundo, faccion: E.Faccion, tec: str) -> list[dict[str, Any]]:
	"""Lo que falta por investigar, en orden, para llegar a una tecnología (ella incluida)."""
	definiciones = _defs(mundo)
	if tec not in definiciones:
		return []
	orden: list[str] = []

	def visitar(identificador: str) -> None:
		if identificador in orden or identificador not in definiciones or _conocida(faccion, identificador):
			return
		definicion = definiciones[identificador]
		for previo in definicion.get("requiere", []):
			visitar(previo)
		alguna = definicion.get("requiere_alguna", [])
		if alguna and not any(_conocida(faccion, a) or a in orden for a in alguna):
			# De las alternativas se sigue la más barata.
			visitar(min((a for a in alguna if a in definiciones), key=lambda a: (definiciones[a]["coste"], a), default=""))
		orden.append(identificador)

	visitar(tec)
	return [_resumen(mundo, faccion, definiciones[i]) for i in orden]


def desbloquea(mundo: Mundo, tec: str) -> dict[str, list[str]]:
	"""Qué nombra a esta tecnología en sus requisitos: sección -> nombres."""
	resultado: dict[str, list[str]] = {}
	for seccion in ("tecnologias", "edificios", "componentes", "leyes", "gobiernos", "unidades", "megaestructuras"):
		nombres_seccion = []
		for elemento in mundo.contenido.de(seccion).values():
			claves = ("requiere", "requiere_alguna") if seccion == "tecnologias" else ("requiere_tec",)
			if any(tec in elemento.get(clave, []) for clave in claves):
				nombres_seccion.append(elemento["nombre"])
		if nombres_seccion:
			resultado[seccion] = sorted(nombres_seccion)
	return resultado


def ficha_tec(mundo: Mundo, faccion: E.Faccion, tec: str) -> dict[str, Any]:
	"""Todo lo que la interfaz cuenta de una tecnología."""
	definiciones = _defs(mundo)
	if tec not in definiciones:
		return {}
	definicion = definiciones[tec]
	ficha = _resumen(mundo, faccion, definicion)
	directos = list(definicion.get("requiere", []))
	ficha.update({
		"descripcion": definicion.get("descripcion", ""),
		"requiere": [{"id": i, "nombre": definiciones.get(i, {}).get("nombre", i), "conocida": _conocida(faccion, i)} for i in directos],
		"requiere_alguna": [{"id": i, "nombre": definiciones.get(i, {}).get("nombre", i), "conocida": _conocida(faccion, i)} for i in definicion.get("requiere_alguna", [])],
		"indirectos": [{"id": i, "nombre": definiciones[i]["nombre"], "conocida": _conocida(faccion, i)} for i in prerrequisitos(mundo, tec) if i not in directos],
		"excluye": [definiciones.get(i, {}).get("nombre", i) for i in definicion.get("excluye", [])],
		"obsoleta": [definiciones.get(i, {}).get("nombre", i) for i in definicion.get("obsoleta", [])],
		"prototipo": dict(definicion.get("prototipo", {})), "requiere_edificio": definicion.get("requiere_edificio", ""),
		"industria": float(definicion.get("industria", 0.0)), "capacidad_industrial": capacidad_industrial(mundo, faccion),
		"basica_exigida": requisito_basico(mundo, definicion), "basica_acumulada": faccion.conocimiento_basico,
		"efectos": copy.deepcopy(definicion.get("efectos", {})), "desbloquea": desbloquea(mundo, tec),
		"faltan": [{"texto": texto, "huecos": huecos} for texto, huecos in faltan_para_investigar(mundo, faccion, definicion)],
		"origen": faccion.tecnologias[tec].origen if tec in faccion.tecnologias else "",
	})
	return ficha


def buscar(mundo: Mundo, faccion: E.Faccion, texto: str) -> list[dict[str, Any]]:
	"""Tecnologías cuyo nombre, rama o descripción contienen el texto (sin distinguir mayúsculas)."""
	aguja = texto.strip().lower()
	if not aguja:
		return []
	encontradas = [t for t in _defs(mundo).values() if aguja in t["nombre"].lower() or aguja in t["rama"].lower() or aguja in t.get("descripcion", "").lower()]
	return [_resumen(mundo, faccion, t) for t in sorted(encontradas, key=lambda t: (mundo.orden_era(t["era"]), t["nombre"]))]


def panorama(mundo: Mundo, faccion: E.Faccion) -> dict[str, Any]:
	"""Resumen de la ciencia de la facción para la pantalla de investigación."""
	definiciones = _defs(mundo)
	return {
		"puntos": puntos_investigacion(mundo, faccion), "reparto_basica": faccion.reparto_basica, "conocimiento_basico": faccion.conocimiento_basico,
		"capacidad_industrial": capacidad_industrial(mundo, faccion), "educacion": educacion_media(mundo, faccion),
		"cola": [_resumen(mundo, faccion, definiciones[i]) for i in faccion.investigando if i in definiciones],
		"pendientes_prototipo": sorted(definiciones[i]["nombre"] for i, s in faccion.tecnologias.items() if i in definiciones and s.estado == E.TEC_CONOCIDA),
		"pendientes_industria": sorted(definiciones[i]["nombre"] for i, s in faccion.tecnologias.items() if i in definiciones and s.estado == E.TEC_PROTOTIPO),
		"en_adopcion": sorted(definiciones[i]["nombre"] for i, s in faccion.tecnologias.items() if i in definiciones and s.estado == E.TEC_PRODUCCION),
	}
