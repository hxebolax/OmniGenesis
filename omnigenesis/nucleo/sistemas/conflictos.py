"""Conflictos: ejércitos, campañas, batallas explicadas y guerras con principio y final.

Las fuerzas son ficticias y de estrategia: un ``Ejercito`` agrupa unidades de ``unidades.json``
(tierra, mar, aire y fuerzas espaciales abstractas). Las flotas de naves diseñadas por
componentes son del bloque Espacio; aquí solo se resuelve su combate con
``resolver_combate_espacial``.

Ideas que sostienen el diseño:

- **La gente es real.** Reclutar saca adultos del asentamiento y licenciar los devuelve; las
  bajas mueren de verdad. No hay soldados salidos de la nada.
- **Un ejército come y cobra.** Sin suministros pierde moral y efectivos; sin tesoro, moral.
- **Toda batalla se explica.** El informe lista factor a factor por qué ganó quien ganó, y se
  guarda en ``Conflicto.informes`` para poder aprender de él.
- **Una derrota local no es el final.** Perder la capital la traslada; una facción solo
  desaparece si no le queda ni un asentamiento, ni un ejército, ni naves, ni dominios, ni
  asentamientos ocupados que puedan volver a ella.
- **La guerra es opcional.** Ninguna condición de progreso la exige.

Claves de modificador propias que lee este módulo: ``asedio`` (derribar fortificaciones),
``capacidad_fortificacion`` (rendimiento de las defensas) y ``deteccion`` (evitar la sorpresa).
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from .. import comun
from .. import estado as E
from ..azar import derivar
from ..simulacion import Mundo, Resultado, bien, mal

log = logging.getLogger(__name__)

FASES = ("social",)

OBJETIVOS = ("conquista", "tributo", "cambio_regimen", "liberacion", "humillacion")
POSTURAS = ("defender", "atacar", "retirarse")
# Lo que rinde cada dominio según el medio donde se combate.
_TERRENO_DEFENSA = (("mont", 1.3), ("selv", 1.25), ("bosq", 1.2), ("pant", 1.2), ("urb", 1.2), ("cuev", 1.25), ("hiel", 1.1))
Decisor = Callable[[str, dict[str, Any]], str]


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	"""Número de equilibrio de este sistema."""
	return float(mundo.ajuste("conflictos", clave, de_serie))


def _unidad(mundo: Mundo, identificador: str) -> dict[str, Any]:
	"""Ficha de una unidad; vacía si un mod la quitó, para no romper partidas guardadas."""
	return mundo.contenido.de("unidades").get(identificador, {})


def _habitat(mundo: Mundo, asentamiento: E.Asentamiento | None) -> E.Habitat | None:
	"""Región donde está un asentamiento, si su biosfera existe."""
	if asentamiento is None:
		return None
	biosfera = mundo.partida.biosferas.get(asentamiento.cuerpo)
	return biosfera.habitats.get(asentamiento.region) if biosfera else None


def personal_de(mundo: Mundo, unidades: dict[str, float]) -> float:
	"""Personas que forman un conjunto de unidades."""
	return sum(cantidad * float(_unidad(mundo, u).get("personal", 0.0)) for u, cantidad in unidades.items())


def ejercitos_en(mundo: Mundo, lugar: str, faccion: str = "") -> list[E.Ejercito]:
	"""Ejércitos presentes (no en marcha) en un asentamiento, en orden estable."""
	return [e for e in mundo.partida.ejercitos.values() if e.lugar == lugar and e.turnos_marcha == 0 and (not faccion or e.faccion == faccion)]


def ejercitos_de(mundo: Mundo, faccion: str) -> list[E.Ejercito]:
	"""Todos los ejércitos de una facción."""
	return [e for e in mundo.partida.ejercitos.values() if e.faccion == faccion]


# --- Fuerza ----------------------------------------------------------------------

def _eficacia_dominio(dominio: str, habitat: E.Habitat | None) -> float:
	"""Cuánto rinde un dominio en un medio: una flota no combate tierra adentro."""
	if dominio == "mar":
		if habitat is None:
			return 0.6
		costero = habitat.medio == "acuatico" or "cost" in habitat.tipo or "mar" in habitat.tipo or "isla" in habitat.tipo
		return 1.0 if costero else 0.15
	if dominio == "tierra" and habitat is not None and habitat.medio == "acuatico":
		return 0.4
	return 1.0


def _factor_terreno(mundo: Mundo, habitat: E.Habitat | None) -> float:
	"""Ventaja que el terreno da a quien defiende."""
	if habitat is None:
		return 1.0
	ficha = mundo.contenido.de("habitats").get(habitat.tipo, {})
	texto = f"{habitat.tipo} {ficha.get('terreno', '')}".lower()
	for trozo, valor in _TERRENO_DEFENSA:
		if trozo in texto:
			return valor
	return 1.0


def fuerza_bruta(mundo: Mundo, unidades: dict[str, float], defendiendo: bool, habitat: E.Habitat | None = None) -> float:
	"""Suma de fuerza (o defensa) de unas unidades en un medio, sin moral ni suministro."""
	total = 0.0
	clave = "defensa" if defendiendo else "fuerza"
	for identificador in sorted(unidades):
		ficha = _unidad(mundo, identificador)
		valor = float(ficha.get(clave, ficha.get("fuerza", 0.0)))
		total += unidades[identificador] * valor * _eficacia_dominio(str(ficha.get("dominio", "tierra")), habitat)
	return total


def fuerza_ejercito(mundo: Mundo, ejercito: E.Ejercito, defendiendo: bool = False, habitat: E.Habitat | None = None) -> tuple[float, list[tuple[str, float]]]:
	"""Fuerza efectiva de un ejército y los factores que la componen, para explicarla."""
	faccion = mundo.partida.facciones.get(ejercito.faccion)
	bruta = fuerza_bruta(mundo, ejercito.unidades, defendiendo, habitat)
	factores: list[tuple[str, float]] = [("Unidades y armamento", bruta)]
	multiplicadores = [
		("Moral", 0.5 + ejercito.moral),
		("Preparación", 0.6 + 0.8 * ejercito.preparacion),
		("Suministros", 0.4 + 0.6 * ejercito.suministro),
		("Experiencia", 1.0 + 0.3 * ejercito.experiencia),
		("Doctrina y tecnología", mundo.factor(faccion, "militar_fuerza")),
	]
	valor = bruta
	for nombre, multiplicador in multiplicadores:
		valor *= multiplicador
		factores.append((nombre, multiplicador))
	return valor, factores


def fuerza_total(mundo: Mundo, faccion: str) -> float:
	"""Fuerza militar real de una facción (ejércitos y guarniciones). Uso interno y de su dueño."""
	total = 0.0
	for ejercito in ejercitos_de(mundo, faccion):
		ataque, _ = fuerza_ejercito(mundo, ejercito, False)
		defensa, _ = fuerza_ejercito(mundo, ejercito, True)
		total += (ataque + defensa) / 2.0
	for asentamiento in mundo.partida.asentamientos_de(faccion):
		total += fuerza_bruta(mundo, asentamiento.guarnicion, True) * (1.0 + asentamiento.fortificacion)
	return total


def comparar_fuerzas(mundo: Mundo, observador: str, objetivo: str) -> dict[str, Any]:
	"""Estimación de la fuerza ajena con la información que el observador tiene de verdad.

	Sin contacto no se sabe nada. Con contacto, la estimación lleva un error que se reduce con
	alianzas, traducción, espionaje y asentamientos ajenos cartografiados. El error sale de un
	azar derivado (no consume el de la partida), así que consultar no altera la simulación.
	"""
	p = mundo.partida
	yo = p.facciones.get(observador)
	otro = p.facciones.get(objetivo)
	if yo is None or otro is None:
		return {"conocido": False}
	rel = yo.relaciones.get(objetivo)
	if observador != objetivo and (rel is None or not rel.contacto):
		return {"conocido": False}
	propia = fuerza_total(mundo, observador)
	if observador == objetivo:
		return {"conocido": True, "propia": propia, "estimada": propia, "certeza": 1.0, "razon": 1.0}
	certeza = 0.3 + 0.2 * min(1.0, rel.traduccion) + max(0.0, mundo.mod(yo, "espionaje"))
	if comun.tratado_vigente(mundo, observador, objetivo, "alianza") or comun.tratado_vigente(mundo, observador, objetivo, "federacion"):
		certeza += 0.4
	ajenos = p.asentamientos_de(objetivo)
	if ajenos:
		certeza += 0.3 * sum(1 for a in ajenos if yo.conocido.get(a.id, 0) >= 2) / len(ajenos)
	certeza = comun.limitar(certeza, 0.1, 1.0)
	ruido = derivar(p.semilla, "estimacion", observador, objetivo, p.turno // 5).uniforme(-1.0, 1.0) * (1.0 - certeza) * 0.6
	estimada = max(0.0, fuerza_total(mundo, objetivo) * (1.0 + ruido))
	return {"conocido": True, "propia": propia, "estimada": estimada, "certeza": certeza, "razon": estimada / propia if propia > 0 else (99.0 if estimada > 0 else 1.0)}


# --- Guerras ----------------------------------------------------------------------

def bando_de(conflicto: E.Conflicto, faccion: str) -> str:
	"""«agresor», «defensor» o vacío si la facción no participa."""
	if faccion == conflicto.agresor or faccion in conflicto.aliados_agresor:
		return "agresor"
	if faccion == conflicto.defensor or faccion in conflicto.aliados_defensor:
		return "defensor"
	return ""


def miembros(conflicto: E.Conflicto, bando: str) -> list[str]:
	"""Facciones de un bando."""
	if bando == "agresor":
		return [conflicto.agresor] + list(conflicto.aliados_agresor)
	return [conflicto.defensor] + list(conflicto.aliados_defensor)


def conflicto_entre(mundo: Mundo, a: str, b: str) -> E.Conflicto | None:
	"""Guerra en curso que enfrenta a dos facciones."""
	for conflicto in mundo.partida.conflictos.values():
		if conflicto.fin_turno >= 0:
			continue
		bando_a = bando_de(conflicto, a)
		bando_b = bando_de(conflicto, b)
		if bando_a and bando_b and bando_a != bando_b:
			return conflicto
	return None


def _cortar_rutas(mundo: Mundo, a: str, b: str, motivo: str) -> None:
	"""Interrumpe las rutas que unen asentamientos de dos facciones."""
	p = mundo.partida
	for ruta in p.rutas.values():
		origen = p.asentamientos.get(ruta.origen)
		destino = p.asentamientos.get(ruta.destino)
		if origen is None or destino is None or not ruta.activa:
			continue
		if {origen.faccion, destino.faccion} == {a, b}:
			ruta.activa = False
			ruta.interrumpida_por = motivo


def _reabrir_rutas(mundo: Mundo, a: str, b: str, motivo: str) -> None:
	"""Reactiva las rutas que se cortaron por un motivo concreto."""
	p = mundo.partida
	for ruta in p.rutas.values():
		origen = p.asentamientos.get(ruta.origen)
		destino = p.asentamientos.get(ruta.destino)
		if origen is None or destino is None or ruta.interrumpida_por != motivo:
			continue
		if {origen.faccion, destino.faccion} == {a, b}:
			ruta.activa = True
			ruta.interrumpida_por = ""


def iniciar_guerra(mundo: Mundo, agresor: str, defensor: str, objetivo: str = "conquista", civil: bool = False,
		aliados_agresor: list[str] | None = None, aliados_defensor: list[str] | None = None) -> E.Conflicto:
	"""Abre una guerra: marca las relaciones, corta las rutas y la apunta en la cronología."""
	p = mundo.partida
	existente = conflicto_entre(mundo, agresor, defensor)
	if existente is not None:
		return existente
	fa = p.facciones[agresor]
	fd = p.facciones[defensor]
	conflicto = E.Conflicto(id=p.nuevo_id("con"), agresor=agresor, defensor=defensor, objetivo=objetivo if objetivo in OBJETIVOS else "conquista",
		inicio_turno=p.turno, civil=civil, aliados_agresor=list(aliados_agresor or []), aliados_defensor=list(aliados_defensor or []))
	conflicto.nombre = f"{fa.nombre} - {fd.nombre}"
	p.conflictos[conflicto.id] = conflicto
	for uno in miembros(conflicto, "agresor"):
		for otro in miembros(conflicto, "defensor"):
			comun.relacion(mundo, uno, otro).en_guerra = True
			comun.relacion(mundo, otro, uno).en_guerra = True
			_cortar_rutas(mundo, uno, otro, "guerra")
	for participante in miembros(conflicto, "agresor") + miembros(conflicto, "defensor"):
		conflicto.cansancio[participante] = 0.0
		conflicto.bajas[participante] = 0.0
		conflicto.victorias[participante] = 0.0
	afecta_jugador = p.jugador in (miembros(conflicto, "agresor") + miembros(conflicto, "defensor"))
	texto = "Estalla una guerra civil en {defensor}: {agresor} se alza en armas." if civil else "{agresor} entra en guerra con {defensor}."
	mundo.hecho("guerra", texto, agresor, "", E.CRITICO if afecta_jugador else E.IMPORTANTE, agresor=fa.nombre, defensor=fd.nombre)
	if afecta_jugador:
		mundo.avisar("guerra", texto, E.CRITICO, "", "guerra", "", agresor=fa.nombre, defensor=fd.nombre)
	return conflicto


def puntuacion_guerra(mundo: Mundo, conflicto: E.Conflicto) -> float:
	"""Marcha de la guerra vista por el agresor, de -1 (la pierde) a 1 (la gana)."""
	p = mundo.partida
	agresores = set(miembros(conflicto, "agresor"))
	defensores = set(miembros(conflicto, "defensor"))
	puntos = 0.0
	for identificador, original in conflicto.ocupados.items():
		asentamiento = p.asentamientos.get(identificador)
		if asentamiento is None:
			continue
		peso = 0.25 if identificador == p.facciones[original].capital else 0.15
		if original in defensores and asentamiento.faccion in agresores:
			puntos += peso
		elif original in agresores and asentamiento.faccion in defensores:
			puntos -= peso
	victorias_a = sum(conflicto.victorias.get(f, 0.0) for f in agresores)
	victorias_d = sum(conflicto.victorias.get(f, 0.0) for f in defensores)
	puntos += 0.08 * (victorias_a - victorias_d)
	cansancio_a = max((conflicto.cansancio.get(f, 0.0) for f in agresores), default=0.0)
	cansancio_d = max((conflicto.cansancio.get(f, 0.0) for f in defensores), default=0.0)
	puntos += 0.3 * (cansancio_d - cansancio_a)
	return comun.limitar(puntos, -1.0, 1.0)


def terminar_guerra(mundo: Mundo, conflicto: E.Conflicto, resultado: str, ceder: list[str] | None = None) -> None:
	"""Cierra una guerra. Lo ocupado vuelve a su dueño salvo lo que se cede expresamente."""
	p = mundo.partida
	if conflicto.fin_turno >= 0:
		return
	cedidos = set(ceder or [])
	for identificador in sorted(conflicto.ocupados):
		original = conflicto.ocupados[identificador]
		asentamiento = p.asentamientos.get(identificador)
		if asentamiento is None or identificador in cedidos or asentamiento.faccion == original:
			continue
		dueno = p.facciones.get(original)
		if dueno is None or (not dueno.viva and not dueno.exiliada):
			continue
		_cambiar_dueno(mundo, asentamiento, dueno, "Devuelto a {faccion} por la paz: {lugar}.")
		dueno.exiliada = False
		dueno.viva = True
	conflicto.fin_turno = p.turno
	conflicto.resultado = resultado
	for uno in miembros(conflicto, "agresor"):
		for otro in miembros(conflicto, "defensor"):
			# Solo se firma la paz entre quienes no sigan enfrentados por otra guerra.
			if conflicto_entre(mundo, uno, otro) is None:
				comun.relacion(mundo, uno, otro).en_guerra = False
				comun.relacion(mundo, otro, uno).en_guerra = False
				_reabrir_rutas(mundo, uno, otro, "guerra")
	participantes = set(miembros(conflicto, "agresor") + miembros(conflicto, "defensor"))
	for ejercito in p.ejercitos.values():
		if ejercito.faccion in participantes and ejercito.postura == "atacar":
			_volver_a_base(mundo, ejercito)
	critico = p.jugador in participantes
	mundo.hecho("paz", "Termina la guerra entre {agresor} y {defensor}.", conflicto.agresor, "", E.IMPORTANTE,
		agresor=p.facciones[conflicto.agresor].nombre, defensor=p.facciones[conflicto.defensor].nombre)
	if critico:
		mundo.avisar("paz", "Termina la guerra entre {agresor} y {defensor}.", E.IMPORTANTE, "", "paz", "",
			agresor=p.facciones[conflicto.agresor].nombre, defensor=p.facciones[conflicto.defensor].nombre)


def aplicar_objetivo(mundo: Mundo, conflicto: E.Conflicto, ganador: str, perdedor: str) -> list[str]:
	"""Impone al perdedor el objetivo de guerra. Devuelve los asentamientos que se ceden."""
	p = mundo.partida
	fg = p.facciones[ganador]
	fp = p.facciones[perdedor]
	ocupados_por_ganador = [i for i, original in conflicto.ocupados.items() if original == perdedor and i in p.asentamientos and p.asentamientos[i].faccion == ganador]
	objetivo = conflicto.objetivo if bando_de(conflicto, ganador) == "agresor" else "humillacion"
	ceder: list[str] = []
	if objetivo == "conquista":
		ceder = ocupados_por_ganador
	elif objetivo == "liberacion":
		ceder = list(ocupados_por_ganador)
		for asentamiento in p.asentamientos_de(perdedor):
			if asentamiento.cultura == fg.cultura and asentamiento.id != fp.capital:
				conflicto.ocupados.setdefault(asentamiento.id, perdedor)
				_cambiar_dueno(mundo, asentamiento, fg, "{lugar} se une a {faccion} tras su liberación.")
				ceder.append(asentamiento.id)
	elif objetivo == "tributo":
		try:
			from . import diplomacia
			diplomacia.crear_tratado(mundo, "tributo", [ganador, perdedor], 30, {"tributo": {"de": perdedor, "a": ganador, "fraccion": 0.1}})
		except (ImportError, AttributeError):
			log.debug("Diplomacia no disponible para el tributo", exc_info=True)
	elif objetivo == "cambio_regimen":
		if fg.gobierno:
			fp.gobierno = fg.gobierno
		fp.legitimidad = comun.limitar(fp.legitimidad - 0.2)
		mundo.hecho("politica", "{ganador} impone un nuevo gobierno a {perdedor}.", perdedor, "", E.IMPORTANTE, ganador=fg.nombre, perdedor=fp.nombre)
	if objetivo == "humillacion" or objetivo == "cambio_regimen":
		reparacion = max(0.0, fp.tesoro) * 0.2
		fp.tesoro -= reparacion
		fg.tesoro += reparacion
		fp.reputacion = comun.limitar(fp.reputacion - 0.1, -1.0, 1.0)
		fp.legitimidad = comun.limitar(fp.legitimidad - 0.1)
	return ceder


def _cambiar_dueno(mundo: Mundo, asentamiento: E.Asentamiento, nueva: E.Faccion, texto: str) -> None:
	"""Pasa un asentamiento de una facción a otra sin crear ni duplicar nada."""
	p = mundo.partida
	anterior = p.facciones.get(asentamiento.faccion)
	asentamiento.faccion = nueva.id
	asentamiento.gobernador = ""
	asentamiento.sector = ""
	for ruta in p.rutas.values():
		if asentamiento.id in (ruta.origen, ruta.destino) and ruta.faccion != nueva.id and ruta.activa:
			ruta.activa = False
			ruta.interrumpida_por = "ocupacion"
	if not nueva.capital or nueva.capital not in p.asentamientos or p.asentamientos[nueva.capital].faccion != nueva.id:
		nueva.capital = asentamiento.id
	if anterior is not None:
		comun.capital_de(mundo, anterior)
	mundo.hecho("ocupacion", texto, nueva.id, asentamiento.id, E.IMPORTANTE, faccion=nueva.nombre, lugar=asentamiento.nombre)


def ocupar(mundo: Mundo, asentamiento: E.Asentamiento, nueva: E.Faccion, conflicto: E.Conflicto | None) -> None:
	"""Ocupa un asentamiento: cambia de dueño, sufre saqueo y daños, y queda descontento."""
	p = mundo.partida
	anterior = p.facciones.get(asentamiento.faccion)
	if anterior is None or anterior.id == nueva.id:
		return
	if conflicto is not None:
		if conflicto.ocupados.get(asentamiento.id) == nueva.id:
			# Lo recupera su dueño original: deja de estar ocupado.
			del conflicto.ocupados[asentamiento.id]
		else:
			conflicto.ocupados.setdefault(asentamiento.id, anterior.id)
	# Consecuencias civiles: muertes, daños y saqueo que va de verdad a la capital del ocupante.
	civiles = _aj(mundo, "bajas_civiles", 0.01)
	asentamiento.cohortes.jovenes *= 1.0 - civiles
	asentamiento.cohortes.adultos *= 1.0 - civiles
	asentamiento.cohortes.mayores *= 1.0 - civiles
	dano = _aj(mundo, "dano_edificios", 0.05)
	for edificado in asentamiento.edificios.values():
		edificado.condicion = comun.limitar(edificado.condicion - dano)
	destino = comun.capital_de(mundo, nueva)
	if destino is not None and destino.id != asentamiento.id:
		for recurso in sorted(asentamiento.inventario):
			botin = comun.sacar(asentamiento.inventario, recurso, asentamiento.inventario[recurso] * _aj(mundo, "saqueo", 0.3))
			comun.meter(destino.inventario, recurso, botin)
			comun.apuntar_flujo(asentamiento, recurso, "perdido", botin)
			comun.apuntar_flujo(destino, recurso, "importado", botin)
	asentamiento.descontento = max(asentamiento.descontento, 0.6)
	asentamiento.bienestar = comun.limitar(asentamiento.bienestar - 0.15)
	asentamiento.fortificacion = comun.limitar(asentamiento.fortificacion * 0.5)
	nombre_anterior = anterior.nombre
	_cambiar_dueno(mundo, asentamiento, nueva, "{faccion} ocupa {lugar}.")
	if p.jugador in (anterior.id, nueva.id):
		mundo.avisar("guerra", "{faccion} ocupa {lugar}, que era de {anterior}.", E.CRITICO, asentamiento.id, "guerra", "",
			faccion=nueva.nombre, lugar=asentamiento.nombre, anterior=nombre_anterior)
	_revisar_supervivencia(mundo, anterior)


def _revisar_supervivencia(mundo: Mundo, faccion: E.Faccion) -> None:
	"""Decide si una facción sigue en su tierra, está en el exilio o ha desaparecido."""
	p = mundo.partida
	if p.asentamientos_de(faccion.id):
		if faccion.exiliada:
			faccion.exiliada = False
			mundo.contar("politica", "{faccion} vuelve del exilio.", faccion.id, "", E.IMPORTANTE, "politica", "exito", faccion=faccion.nombre)
		faccion.viva = True
		return
	tiene_fuerzas = bool(ejercitos_de(mundo, faccion.id)) or any(n.faccion == faccion.id for n in p.naves.values())
	tiene_dominios = any(d.faccion == faccion.id and not d.independiente for d in p.dominios.values())
	recuperable = any(original == faccion.id for c in p.conflictos.values() if c.fin_turno < 0 for original in c.ocupados.values())
	if tiene_fuerzas or tiene_dominios or recuperable:
		if not faccion.exiliada:
			faccion.exiliada = True
			mundo.contar("politica", "{faccion} pierde su último asentamiento y su gobierno pasa al exilio.", faccion.id, "", E.CRITICO, "politica", "aviso_critico", faccion=faccion.nombre)
		return
	if faccion.viva:
		faccion.viva = False
		faccion.exiliada = False
		mundo.contar("politica", "{faccion} deja de existir como potencia independiente.", faccion.id, "", E.IMPORTANTE, "politica", "extincion", faccion=faccion.nombre)


# --- Batallas ----------------------------------------------------------------------

def _decisor_de_serie(bando: str, estado: dict[str, Any]) -> str:
	"""Comandante automático: se retira si va perdiendo claramente y la moral flaquea."""
	propia = estado["fuerza_atacante"] if bando == "atacante" else estado["fuerza_defensor"]
	ajena = estado["fuerza_defensor"] if bando == "atacante" else estado["fuerza_atacante"]
	moral = estado["moral_atacante"] if bando == "atacante" else estado["moral_defensor"]
	if ajena > 0 and propia / ajena < 0.5 and moral < 0.45:
		return "retirarse"
	return "seguir"


def _aplicar_bajas(mundo: Mundo, ejercitos: list[E.Ejercito], fraccion: float) -> float:
	"""Quita a cada ejército una fracción de sus unidades. Devuelve las personas perdidas."""
	perdidas = 0.0
	fraccion = comun.limitar(fraccion, 0.0, 0.95)
	for ejercito in ejercitos:
		for identificador in sorted(ejercito.unidades):
			antes = ejercito.unidades[identificador]
			despues = antes * (1.0 - fraccion)
			perdidas += (antes - despues) * float(_unidad(mundo, identificador).get("personal", 0.0))
			if despues < 0.01:
				del ejercito.unidades[identificador]
			else:
				ejercito.unidades[identificador] = despues
	return perdidas


def batalla_por_rondas(mundo: Mundo, atacantes: list[E.Ejercito], defensores: list[E.Ejercito], asentamiento: E.Asentamiento | None = None,
		decidir: Decisor | None = None, max_rondas: int = 4, conflicto: E.Conflicto | None = None, cierre: bool = True,
		sorpresa_previa: bool | None = None) -> dict[str, Any]:
	"""Resuelve una batalla ronda a ronda y devuelve un informe que explica el resultado.

	``decidir(bando, estado)`` se llama antes de cada ronda para cada bando y devuelve
	``seguir``, ``cargar`` (más daño hecho y recibido), ``resistir`` (menos de ambos) o
	``retirarse``. Sin decisor manda el comandante automático: es la resolución estratégica.
	"""
	p = mundo.partida
	decidir = decidir or _decisor_de_serie
	habitat = _habitat(mundo, asentamiento)
	faccion_a = p.facciones.get(atacantes[0].faccion) if atacantes else None
	faccion_d = p.facciones.get(defensores[0].faccion if defensores else (asentamiento.faccion if asentamiento else ""))
	factores_a: list[tuple[str, float]] = []
	factores_d: list[tuple[str, float]] = []
	# Sorpresa: quien defiende puede no haber visto venir el ataque.
	deteccion = 0.6 + mundo.mod(faccion_d, "deteccion") - 0.5 * mundo.mod(faccion_a, "deteccion")
	if any(str(_unidad(mundo, u).get("dominio")) in ("aire", "espacio") for e in defensores for u in e.unidades):
		deteccion += 0.2
	# En una batalla dirigida ronda a ronda la sorpresa se decide una sola vez, al empezar.
	sorpresa = (not mundo.azar.probabilidad(deteccion)) if sorpresa_previa is None else sorpresa_previa
	fortificacion = 0.0
	if asentamiento is not None:
		asedio = max(0.0, mundo.mod(faccion_a, "asedio"))
		fortificacion = asentamiento.fortificacion * (1.0 + mundo.mod(faccion_d, "capacidad_fortificacion")) * max(0.0, 1.0 - asedio)
	terreno = _factor_terreno(mundo, habitat)
	ventaja = _aj(mundo, "ventaja_defensor", 1.15)
	azar_maximo = _aj(mundo, "azar_batalla", 0.15)
	bajas_base = _aj(mundo, "bajas_base", 0.18)
	ruptura = _aj(mundo, "moral_ruptura", 0.25)
	personal_a0 = sum(personal_de(mundo, e.unidades) for e in atacantes)
	personal_d0 = sum(personal_de(mundo, e.unidades) for e in defensores)
	guarnicion = dict(asentamiento.guarnicion) if asentamiento is not None else {}
	rondas: list[dict[str, Any]] = []
	resultado = "indeciso"
	fuerza_a = fuerza_d = 0.0
	for numero in range(1, max(1, max_rondas) + 1):
		fuerza_a = 0.0
		for ejercito in atacantes:
			valor, factores = fuerza_ejercito(mundo, ejercito, False, habitat)
			fuerza_a += valor
			if numero == 1 and not factores_a:
				factores_a = factores
		if sorpresa and numero == 1:
			fuerza_a *= 1.0 + _aj(mundo, "bonus_sorpresa", 0.25)
		fuerza_d = fuerza_bruta(mundo, guarnicion, True, habitat)
		for ejercito in defensores:
			valor, factores = fuerza_ejercito(mundo, ejercito, True, habitat)
			fuerza_d += valor
			if numero == 1 and not factores_d:
				factores_d = factores
		fuerza_d *= ventaja * terreno * (1.0 + fortificacion)
		moral_a = min((e.moral for e in atacantes), default=0.0)
		moral_d = min((e.moral for e in defensores), default=0.5)
		estado = {"ronda": numero, "fuerza_atacante": fuerza_a, "fuerza_defensor": fuerza_d, "moral_atacante": moral_a, "moral_defensor": moral_d}
		if fuerza_a <= 0.0:
			resultado = "atacante_rechazado"
			break
		if fuerza_d <= 0.0:
			resultado = "victoria_atacante"
			break
		orden_a = decidir("atacante", estado)
		orden_d = decidir("defensor", estado) if defensores else "seguir"
		if orden_a == "retirarse":
			resultado = "atacante_se_retira"
			rondas.append({**estado, "atacante": orden_a, "defensor": orden_d})
			break
		if orden_d == "retirarse":
			resultado = "defensor_se_retira"
			rondas.append({**estado, "atacante": orden_a, "defensor": orden_d})
			break
		empuje_a = {"cargar": 1.25, "resistir": 0.8}.get(orden_a, 1.0)
		empuje_d = {"cargar": 1.25, "resistir": 0.8}.get(orden_d, 1.0)
		suerte_a = 1.0 + mundo.azar.uniforme(-azar_maximo, azar_maximo)
		suerte_d = 1.0 + mundo.azar.uniforme(-azar_maximo, azar_maximo)
		total = fuerza_a * suerte_a + fuerza_d * suerte_d
		dano_a_defensor = bajas_base * (fuerza_a * suerte_a / total) * 2.0 * empuje_a * empuje_d
		dano_a_atacante = bajas_base * (fuerza_d * suerte_d / total) * 2.0 * empuje_a * empuje_d
		_aplicar_bajas(mundo, atacantes, dano_a_atacante)
		_aplicar_bajas(mundo, defensores, dano_a_defensor)
		for identificador in sorted(guarnicion):
			guarnicion[identificador] *= 1.0 - comun.limitar(dano_a_defensor, 0.0, 0.95)
		for ejercito in atacantes:
			ejercito.moral = comun.limitar(ejercito.moral - dano_a_atacante * 0.9 + dano_a_defensor * 0.3)
		for ejercito in defensores:
			ejercito.moral = comun.limitar(ejercito.moral - dano_a_defensor * 0.9 + dano_a_atacante * 0.3)
		rondas.append({**estado, "atacante": orden_a, "defensor": orden_d, "bajas_atacante": dano_a_atacante, "bajas_defensor": dano_a_defensor})
		if not any(e.unidades for e in atacantes) or min((e.moral for e in atacantes), default=0.0) < ruptura:
			resultado = "atacante_rechazado"
			break
		sin_defensa = not any(e.unidades for e in defensores) and sum(guarnicion.values()) < 0.01
		if sin_defensa or (defensores and min(e.moral for e in defensores) < ruptura):
			resultado = "victoria_atacante"
			break
	if resultado == "indeciso" and rondas and cierre:
		resultado = "victoria_atacante" if fuerza_a > fuerza_d * 1.5 else "atacante_rechazado" if fuerza_d > fuerza_a * 1.2 else "indeciso"
	if asentamiento is not None:
		asentamiento.guarnicion = {u: c for u, c in guarnicion.items() if c >= 0.01}
	bajas_a = personal_a0 - sum(personal_de(mundo, e.unidades) for e in atacantes)
	bajas_d = personal_d0 - sum(personal_de(mundo, e.unidades) for e in defensores)
	gana_atacante = resultado in ("victoria_atacante", "defensor_se_retira")
	for ejercito in atacantes + defensores:
		ejercito.experiencia = comun.limitar(ejercito.experiencia + 0.05 * len(rondas))
	factores_d = factores_d + [("Ventaja de defender", ventaja), ("Terreno", terreno), ("Fortificación", 1.0 + fortificacion)]
	if sorpresa:
		factores_a = factores_a + [("Sorpresa", 1.0 + _aj(mundo, "bonus_sorpresa", 0.25))]
	informe = {
		"turno": p.turno, "lugar": asentamiento.id if asentamiento else (defensores[0].lugar if defensores else ""),
		"atacante": faccion_a.id if faccion_a else "", "defensor": faccion_d.id if faccion_d else "",
		"fuerza_atacante": fuerza_a, "fuerza_defensor": fuerza_d, "factores_atacante": factores_a, "factores_defensor": factores_d,
		"bajas_atacante": bajas_a, "bajas_defensor": bajas_d, "rondas": rondas, "resultado": resultado, "sorpresa": sorpresa,
		"gana": "atacante" if gana_atacante else ("defensor" if resultado != "indeciso" else ""),
		"explicacion": _explicar(factores_a, factores_d, resultado, sorpresa),
	}
	if conflicto is not None:
		if faccion_a is not None:
			conflicto.bajas[faccion_a.id] = conflicto.bajas.get(faccion_a.id, 0.0) + bajas_a
		if faccion_d is not None:
			conflicto.bajas[faccion_d.id] = conflicto.bajas.get(faccion_d.id, 0.0) + bajas_d
		ganador = faccion_a if gana_atacante else (faccion_d if resultado != "indeciso" else None)
		if ganador is not None:
			conflicto.victorias[ganador.id] = conflicto.victorias.get(ganador.id, 0.0) + 1.0
		conflicto.informes.append(informe)
		conflicto.informes = conflicto.informes[-40:]
	return informe


def _explicar(factores_a: list[tuple[str, float]], factores_d: list[tuple[str, float]], resultado: str, sorpresa: bool) -> list[dict[str, Any]]:
	"""Frases (plantilla y huecos) con lo que más pesó en el resultado."""
	frases: list[dict[str, Any]] = []
	textos = {
		"victoria_atacante": "El atacante rompe la defensa.", "defensor_se_retira": "El defensor se retira para conservar sus fuerzas.",
		"atacante_rechazado": "El ataque es rechazado.", "atacante_se_retira": "El atacante se retira antes de sufrir más bajas.",
		"indeciso": "La batalla termina sin un vencedor claro.",
	}
	frases.append({"texto": textos.get(resultado, resultado), "huecos": {}})
	for bando, factores in (("atacante", factores_a), ("defensor", factores_d)):
		multiplicadores = [(n, v) for n, v in factores[1:]]
		if not multiplicadores:
			continue
		mejor = max(multiplicadores, key=lambda f: f[1])
		peor = min(multiplicadores, key=lambda f: f[1])
		if bando == "atacante":
			frases.append({"texto": "Al atacante le favoreció sobre todo: {factor}, que multiplicó su fuerza por {valor}.", "huecos": {"factor": mejor[0], "valor": round(mejor[1], 2)}})
			if peor[1] < 0.95:
				frases.append({"texto": "Al atacante le perjudicó: {factor}, que redujo su fuerza a {valor} veces.", "huecos": {"factor": peor[0], "valor": round(peor[1], 2)}})
		else:
			frases.append({"texto": "Al defensor le favoreció sobre todo: {factor}, que multiplicó su fuerza por {valor}.", "huecos": {"factor": mejor[0], "valor": round(mejor[1], 2)}})
			if peor[1] < 0.95:
				frases.append({"texto": "Al defensor le perjudicó: {factor}, que redujo su fuerza a {valor} veces.", "huecos": {"factor": peor[0], "valor": round(peor[1], 2)}})
	if sorpresa:
		frases.append({"texto": "El ataque llegó por sorpresa: mejorar la detección lo habría evitado.", "huecos": {}})
	return frases


def resolver_combate_espacial(mundo: Mundo, naves_a: list[str], naves_b: list[str], contexto: dict[str, Any] | None = None) -> dict[str, Any]:
	"""Combate entre dos grupos de naves diseñadas por componentes.

	Lee de ``Diseno.cifras`` las claves ``ataque``, ``defensa``, ``sensores`` y ``velocidad``
	(las que falten valen cero). Daña ``Nave.estado`` y reduce ``Nave.cantidad``; las naves
	destruidas quedan con cantidad cero y se listan en ``destruidas`` para que quien llama las
	retire. Quien ve antes dispara antes; quien corre más puede retirarse.
	"""
	p = mundo.partida

	def perfil(ids: list[str]) -> dict[str, float]:
		suma = {"ataque": 0.0, "defensa": 0.0, "sensores": 0.0, "velocidad": 0.0}
		for identificador in ids:
			nave = p.naves.get(identificador)
			if nave is None or nave.cantidad <= 0:
				continue
			cifras = p.disenos[nave.diseno].cifras if nave.diseno in p.disenos else {}
			calidad = nave.cantidad * max(0.0, nave.estado) * (0.5 + nave.moral) * (1.0 + 0.3 * nave.experiencia)
			suma["ataque"] += float(cifras.get("ataque", 0.0)) * calidad
			suma["defensa"] += float(cifras.get("defensa", 0.0)) * calidad
			suma["sensores"] = max(suma["sensores"], float(cifras.get("sensores", 0.0)))
			suma["velocidad"] = max(suma["velocidad"], float(cifras.get("velocidad", 0.0)))
		return suma

	a = perfil(naves_a)
	b = perfil(naves_b)
	factores_a: list[tuple[str, float]] = [("Potencia de fuego", a["ataque"]), ("Protección", a["defensa"])]
	factores_b: list[tuple[str, float]] = [("Potencia de fuego", b["ataque"]), ("Protección", b["defensa"])]
	if a["sensores"] > b["sensores"]:
		a["ataque"] *= 1.15
		factores_a.append(("Mejores sensores: dispara primero", 1.15))
	elif b["sensores"] > a["sensores"]:
		b["ataque"] *= 1.15
		factores_b.append(("Mejores sensores: dispara primero", 1.15))
	azar_maximo = _aj(mundo, "azar_batalla", 0.15)
	base = _aj(mundo, "bajas_base", 0.18) * 2.0
	dano_a = base * b["ataque"] / (b["ataque"] + a["defensa"] + 1e-9) * (1.0 + mundo.azar.uniforme(-azar_maximo, azar_maximo)) if b["ataque"] > 0 else 0.0
	dano_b = base * a["ataque"] / (a["ataque"] + b["defensa"] + 1e-9) * (1.0 + mundo.azar.uniforme(-azar_maximo, azar_maximo)) if a["ataque"] > 0 else 0.0
	destruidas: list[str] = []
	for ids, dano in ((naves_a, dano_a), (naves_b, dano_b)):
		for identificador in ids:
			nave = p.naves.get(identificador)
			if nave is None or nave.cantidad <= 0:
				continue
			nave.estado = max(0.0, nave.estado - dano)
			nave.moral = comun.limitar(nave.moral - dano * 0.5)
			nave.experiencia = comun.limitar(nave.experiencia + 0.05)
			if nave.estado < 0.3:
				supervivientes = int(nave.cantidad * max(0.0, 1.0 - dano))
				if nave.estado <= 0.0 or supervivientes <= 0:
					nave.cantidad = 0
					destruidas.append(identificador)
				else:
					nave.cantidad = supervivientes
	if dano_b > dano_a * 1.2:
		resultado = "victoria_a"
	elif dano_a > dano_b * 1.2:
		resultado = "victoria_b"
	else:
		resultado = "indeciso"
	return {
		"turno": p.turno, "contexto": dict(contexto or {}), "factores_a": factores_a, "factores_b": factores_b, "dano_a": dano_a, "dano_b": dano_b,
		"destruidas": destruidas, "resultado": resultado,
		"puede_retirarse": "a" if a["velocidad"] > b["velocidad"] else ("b" if b["velocidad"] > a["velocidad"] else ""),
	}


# --- Movimiento ----------------------------------------------------------------------

def turnos_de_marcha(mundo: Mundo, origen: E.Asentamiento | None, destino: E.Asentamiento) -> int | None:
	"""Turnos para ir de un asentamiento a otro por medios propios; ``None`` si hace falta transporte espacial."""
	if origen is None or origen.id == destino.id:
		return 0 if origen is not None else 1
	if origen.cuerpo != destino.cuerpo:
		return None
	if origen.region == destino.region:
		return 1
	habitat = _habitat(mundo, origen)
	if habitat is not None and destino.region in habitat.vecinos:
		return 1
	return 2


def transportar_ejercito(mundo: Mundo, ejercito: E.Ejercito, destino: str, turnos: int = 0) -> None:
	"""Para el bloque Espacio: deja un ejército en un asentamiento de otro mundo tras un viaje."""
	ejercito.objetivo = destino
	ejercito.turnos_marcha = max(0, turnos)
	if turnos <= 0:
		ejercito.lugar = destino


def _volver_a_base(mundo: Mundo, ejercito: E.Ejercito) -> None:
	"""Ordena la vuelta a la base, o al asentamiento propio más poblado si la base se perdió."""
	p = mundo.partida
	base = p.asentamientos.get(ejercito.base)
	if base is None or base.faccion != ejercito.faccion or base.abandonado:
		propios = p.asentamientos_de(ejercito.faccion)
		base = max(propios, key=lambda a: (a.cohortes.total(), a.id)) if propios else None
	ejercito.postura = "defender"
	if base is None:
		ejercito.objetivo = ""
		return
	ejercito.base = base.id
	if ejercito.lugar != base.id:
		ejercito.objetivo = base.id
		ejercito.turnos_marcha = max(1, turnos_de_marcha(mundo, p.asentamientos.get(ejercito.lugar), base) or 2)
	else:
		ejercito.objetivo = ""


def _disolver(mundo: Mundo, ejercito: E.Ejercito, donde: E.Asentamiento | None, fraccion_superviviente: float = 1.0) -> None:
	"""Elimina un ejército; sus supervivientes vuelven a ser población del lugar indicado."""
	if donde is not None:
		donde.cohortes.adultos += personal_de(mundo, ejercito.unidades) * fraccion_superviviente
	mundo.partida.ejercitos.pop(ejercito.id, None)


# --- Turno ----------------------------------------------------------------------

def _mantener(mundo: Mundo, ejercito: E.Ejercito) -> None:
	"""Suministros, sueldos, preparación y desgaste de un ejército."""
	p = mundo.partida
	faccion = p.facciones.get(ejercito.faccion)
	if faccion is None:
		return
	aqui = p.asentamientos.get(ejercito.lugar)
	en_casa = aqui is not None and aqui.faccion == ejercito.faccion and ejercito.turnos_marcha == 0
	almacen = aqui if en_casa else p.asentamientos.get(ejercito.base)
	if almacen is not None and (almacen.faccion != ejercito.faccion or almacen.abandonado):
		almacen = None
	necesidad: dict[str, float] = {}
	for identificador, cantidad in ejercito.unidades.items():
		for recurso, por_unidad in _unidad(mundo, identificador).get("suministro", {}).items():
			necesidad[recurso] = necesidad.get(recurso, 0.0) + cantidad * float(por_unidad)
	if not necesidad:
		fraccion = 1.0
	elif almacen is None:
		fraccion = 0.0
	else:
		alcance = 1.0 if en_casa else min(1.0, 0.7 * mundo.factor(faccion, "militar_suministro"))
		fraccion = comun.fraccion_pagable(almacen.inventario, necesidad) * alcance
		for recurso in sorted(necesidad):
			gastado = comun.sacar(almacen.inventario, recurso, necesidad[recurso] * fraccion)
			comun.apuntar_flujo(almacen, recurso, "consumido", gastado)
	ejercito.suministro = fraccion
	personal = personal_de(mundo, ejercito.unidades)
	sueldo = personal * _aj(mundo, "sueldo_por_persona", 0.02)
	pagado = min(max(0.0, faccion.tesoro), sueldo)
	faccion.tesoro -= pagado
	faccion.gastos_ultimo["ejercitos"] = faccion.gastos_ultimo.get("ejercitos", 0.0) + pagado
	moral_base = comun.limitar(0.6 + mundo.mod(faccion, "militar_moral"))
	ejercito.moral += (moral_base - ejercito.moral) * 0.15
	if sueldo > 0 and pagado < sueldo * 0.99:
		ejercito.moral -= 0.05
	if fraccion < 0.5:
		ejercito.moral -= 0.05
		# Sin comida ni munición hay deserciones: vuelven a casa si hay casa a la que volver.
		desgaste = _aj(mundo, "desgaste_sin_suministro", 0.05) * (1.0 - fraccion)
		perdidas = _aplicar_bajas(mundo, [ejercito], desgaste)
		if almacen is not None:
			almacen.cohortes.adultos += perdidas
	ejercito.moral = comun.limitar(ejercito.moral)
	if en_casa and ejercito.postura == "defender":
		ejercito.preparacion = comun.limitar(ejercito.preparacion + _aj(mundo, "preparacion_por_turno", 0.05))


def _retirada_del_defensor(mundo: Mundo, ejercito: E.Ejercito, asentamiento: E.Asentamiento) -> None:
	"""El defensor vencido se repliega a otro asentamiento propio del mismo mundo, o se rinde."""
	refugios = [a for a in mundo.partida.asentamientos_de(ejercito.faccion) if a.cuerpo == asentamiento.cuerpo and a.id != asentamiento.id]
	if refugios and ejercito.unidades:
		refugio = max(refugios, key=lambda a: (a.cohortes.total(), a.id))
		ejercito.objetivo = refugio.id
		ejercito.base = refugio.id
		ejercito.turnos_marcha = max(1, turnos_de_marcha(mundo, asentamiento, refugio) or 2)
		ejercito.postura = "defender"
		return
	# Sin refugio: se rinde. La mitad de los supervivientes se queda como población del lugar.
	_disolver(mundo, ejercito, asentamiento, 0.5)


def _combatir(mundo: Mundo, ejercito: E.Ejercito) -> None:
	"""Resuelve lo que hace este turno un ejército en postura de ataque que ya está en su objetivo."""
	p = mundo.partida
	objetivo = p.asentamientos.get(ejercito.lugar)
	if objetivo is None:
		ejercito.postura = "defender"
		return
	if objetivo.faccion == ejercito.faccion:
		ejercito.postura = "defender"
		ejercito.objetivo = ""
		return
	conflicto = conflicto_entre(mundo, ejercito.faccion, objetivo.faccion)
	if conflicto is None:
		_volver_a_base(mundo, ejercito)
		return
	atacante = p.facciones[ejercito.faccion]
	enemigos = set(miembros(conflicto, "defensor" if bando_de(conflicto, ejercito.faccion) == "agresor" else "agresor"))
	defensores = [e for e in ejercitos_en(mundo, objetivo.id) if e.faccion in enemigos]
	atacantes = [e for e in ejercitos_en(mundo, objetivo.id) if e.postura == "atacar" and conflicto_entre(mundo, e.faccion, objetivo.faccion) is conflicto and bando_de(conflicto, e.faccion) == bando_de(conflicto, ejercito.faccion)]
	hay_defensa = bool(defensores) or sum(objetivo.guarnicion.values()) >= 0.01
	if hay_defensa:
		if ejercito.id in p.banderas.get("ataques_tacticos", {}) and atacante.es_jugador:
			_batalla_dirigida(mundo, ejercito, objetivo, conflicto)
			return
		informe = batalla_por_rondas(mundo, atacantes, defensores, objetivo, None, 4, conflicto)
		_desenlace(mundo, atacante, objetivo, atacantes, defensores, informe)
		return
	if objetivo.fortificacion > 0.05:
		# Asedio: sin defensores, las murallas caen poco a poco.
		objetivo.fortificacion = max(0.0, objetivo.fortificacion - _aj(mundo, "asedio_por_turno", 0.12) * (1.0 + max(0.0, mundo.mod(atacante, "asedio"))))
		objetivo.bienestar = comun.limitar(objetivo.bienestar - 0.02)
		if p.jugador in (atacante.id, objetivo.faccion):
			mundo.avisar("guerra", "{atacante} asedia {lugar}. Fortificación restante: {resto} por ciento.", E.NORMAL, objetivo.id, "guerra", "",
				atacante=atacante.nombre, lugar=objetivo.nombre, resto=round(objetivo.fortificacion * 100))
		return
	ocupar(mundo, objetivo, atacante, conflicto)
	for implicado in atacantes:
		p.banderas.get("ataques_tacticos", {}).pop(implicado.id, None)
		implicado.postura = "defender"
		implicado.objetivo = ""
		implicado.base = objetivo.id


def _desenlace(mundo: Mundo, atacante: E.Faccion, objetivo: E.Asentamiento, atacantes: list[E.Ejercito], defensores: list[E.Ejercito], informe: dict[str, Any]) -> None:
	"""Lo que pasa al acabar una batalla por un asentamiento: crónica, daños civiles, retiradas."""
	p = mundo.partida
	nombres = {"atacante": atacante.nombre, "defensor": p.facciones[objetivo.faccion].nombre, "lugar": objetivo.nombre}
	texto = {
		"atacante": "{atacante} vence a {defensor} en la batalla de {lugar}.",
		"defensor": "{defensor} rechaza a {atacante} en la batalla de {lugar}.",
	}.get(informe["gana"], "La batalla de {lugar} entre {atacante} y {defensor} queda indecisa.")
	mundo.hecho("batalla", texto, atacante.id, objetivo.id, E.IMPORTANTE, **nombres)
	if p.jugador in (atacante.id, objetivo.faccion):
		mundo.avisar("guerra", texto, E.IMPORTANTE, objetivo.id, "guerra", "", **nombres)
	# Los civiles también sufren la batalla.
	civiles = _aj(mundo, "bajas_civiles", 0.01) * 0.5
	objetivo.cohortes.adultos *= 1.0 - civiles
	objetivo.bienestar = comun.limitar(objetivo.bienestar - 0.03)
	for implicado in atacantes + defensores:
		if not implicado.unidades:
			p.ejercitos.pop(implicado.id, None)
	if informe["gana"] == "atacante":
		for defensor in defensores:
			if defensor.id in p.ejercitos:
				_retirada_del_defensor(mundo, defensor, objetivo)
	elif informe["gana"] == "defensor":
		for implicado in atacantes:
			if implicado.id in p.ejercitos:
				_volver_a_base(mundo, implicado)


# --- Batallas dirigidas ronda a ronda --------------------------------------------------------
#
# El jugador puede dirigir sus ataques: con ``atacar`` y ``tactica: true`` la batalla no se
# resuelve de golpe, sino una ronda cada vez. Antes de cada ronda elige con ``decidir_ronda``
# si sigue, carga, resiste o se retira; si pasa el turno sin decidir, manda el comandante
# automático. El estado vive en ``partida.banderas["batallas"]`` y se guarda con la partida.

POSTURAS_RONDA = ("seguir", "cargar", "resistir", "retirarse")
MAX_RONDAS_DIRIGIDAS = 4


def _bandos_en(mundo: Mundo, ejercito: E.Ejercito, objetivo: E.Asentamiento, conflicto: E.Conflicto) -> tuple[list[E.Ejercito], list[E.Ejercito]]:
	"""Ejércitos atacantes y defensores presentes en el asentamiento disputado."""
	enemigos = set(miembros(conflicto, "defensor" if bando_de(conflicto, ejercito.faccion) == "agresor" else "agresor"))
	defensores = [e for e in ejercitos_en(mundo, objetivo.id) if e.faccion in enemigos]
	atacantes = [e for e in ejercitos_en(mundo, objetivo.id) if e.postura == "atacar" and conflicto_entre(mundo, e.faccion, objetivo.faccion) is conflicto
		and bando_de(conflicto, e.faccion) == bando_de(conflicto, ejercito.faccion)]
	return atacantes, defensores


def _batalla_dirigida(mundo: Mundo, ejercito: E.Ejercito, objetivo: E.Asentamiento, conflicto: E.Conflicto) -> None:
	"""Abre la batalla dirigida al llegar o, si el jugador no ha decidido la ronda de este turno, la resuelve sola."""
	p = mundo.partida
	batallas: dict[str, dict[str, Any]] = p.banderas.setdefault("batallas", {})
	abierta = next((b for b in batallas.values() if b["ejercito"] == ejercito.id and b["abierta"]), None)
	if abierta is None:
		identificador = p.nuevo_id("bat")
		batallas[identificador] = {"id": identificador, "ejercito": ejercito.id, "lugar": objetivo.id, "conflicto": conflicto.id, "faccion": ejercito.faccion,
			"ronda": 0, "max": MAX_RONDAS_DIRIGIDAS, "rondas": [], "abierta": True, "turno_inicio": p.turno, "turno_ultima": p.turno, "sorpresa": None,
			"resultado": "", "gana": "", "explicacion": []}
		mundo.avisar("guerra", "Empieza la batalla de {lugar}. Tú la diriges: elige cómo combatir cada ronda.", E.CRITICO, objetivo.id, "guerra", "", lugar=objetivo.nombre)
		return
	if abierta["turno_ultima"] >= p.turno:
		return  # ya se combatió una ronda este turno por orden del jugador
	_ronda_dirigida(mundo, abierta, "")


def _ronda_dirigida(mundo: Mundo, batalla: dict[str, Any], postura: str) -> dict[str, Any] | None:
	"""Combate una ronda de una batalla dirigida. Sin ``postura`` decide el comandante automático."""
	p = mundo.partida
	ejercito = p.ejercitos.get(batalla["ejercito"])
	objetivo = p.asentamientos.get(batalla["lugar"])
	conflicto = p.conflictos.get(batalla["conflicto"])
	if ejercito is None or objetivo is None or conflicto is None or conflicto.fin_turno >= 0 or objetivo.faccion == ejercito.faccion or ejercito.lugar != objetivo.id:
		batalla["abierta"] = False
		batalla["resultado"] = batalla["resultado"] or "interrumpida"
		p.banderas.get("ataques_tacticos", {}).pop(batalla["ejercito"], None)
		return None
	atacantes, defensores = _bandos_en(mundo, ejercito, objetivo, conflicto)
	if ejercito not in atacantes:
		atacantes.append(ejercito)
	ultima = batalla["ronda"] + 1 >= batalla["max"]

	def decidir(bando: str, estado: dict[str, Any]) -> str:
		if bando == "atacante" and postura:
			return postura
		return _decisor_de_serie(bando, estado)

	informe = batalla_por_rondas(mundo, atacantes, defensores, objetivo, decidir, 1, conflicto, cierre=ultima, sorpresa_previa=batalla["sorpresa"])
	batalla["sorpresa"] = False if batalla["sorpresa"] is None and not informe["sorpresa"] else (batalla["sorpresa"] if batalla["sorpresa"] is not None else False)
	batalla["ronda"] += 1
	batalla["turno_ultima"] = p.turno
	for ronda in informe["rondas"]:
		batalla["rondas"].append({**{k: (round(v, 3) if isinstance(v, float) else v) for k, v in ronda.items()}, "ronda": batalla["ronda"], "decidida_por": "jugador" if postura else "automatico"})
	batalla["explicacion"] = informe["explicacion"]
	if informe["resultado"] != "indeciso" or ultima:
		batalla["abierta"] = False
		batalla["resultado"] = informe["resultado"]
		batalla["gana"] = informe["gana"]
		p.banderas.get("ataques_tacticos", {}).pop(batalla["ejercito"], None)
		_desenlace(mundo, p.facciones[ejercito.faccion], objetivo, atacantes, defensores, informe)
	# Solo se recuerdan las últimas batallas cerradas.
	cerradas = sorted((b for b in p.banderas["batallas"].values() if not b["abierta"]), key=lambda b: b["turno_ultima"])
	for vieja in cerradas[:-10]:
		p.banderas["batallas"].pop(vieja["id"], None)
	return informe


def batalla_en_curso(mundo: Mundo, faccion: str) -> list[dict[str, Any]]:
	"""Batallas dirigidas abiertas de una facción, con su estado."""
	return [estado_batalla(mundo, b["id"]) for b in sorted(mundo.partida.banderas.get("batallas", {}).values(), key=lambda b: b["id"]) if b["faccion"] == faccion and b["abierta"]]


def estado_batalla(mundo: Mundo, batalla_id: str) -> dict[str, Any]:
	"""Situación de una batalla dirigida: fuerzas y moral de ahora, cada ronda combatida y qué se puede decidir."""
	p = mundo.partida
	batalla = p.banderas.get("batallas", {}).get(batalla_id)
	if batalla is None:
		return {}
	ejercito = p.ejercitos.get(batalla["ejercito"])
	objetivo = p.asentamientos.get(batalla["lugar"])
	conflicto = p.conflictos.get(batalla["conflicto"])
	estado: dict[str, Any] = {"id": batalla_id, "abierta": batalla["abierta"], "ronda": batalla["ronda"], "max": batalla["max"], "rondas": list(batalla["rondas"]),
		"resultado": batalla["resultado"], "gana": batalla["gana"], "explicacion": list(batalla["explicacion"]), "lugar": batalla["lugar"],
		"nombre_lugar": objetivo.nombre if objetivo else "", "ejercito": batalla["ejercito"], "nombre_ejercito": ejercito.nombre if ejercito else "",
		"opciones": list(POSTURAS_RONDA) if batalla["abierta"] else [], "ya_decidida_este_turno": batalla["turno_ultima"] >= p.turno and batalla["ronda"] > 0}
	if batalla["abierta"] and ejercito is not None and objetivo is not None and conflicto is not None:
		atacantes, defensores = _bandos_en(mundo, ejercito, objetivo, conflicto)
		habitat = _habitat(mundo, objetivo)
		estado["fuerza_propia"] = sum(fuerza_ejercito(mundo, e, False, habitat)[0] for e in atacantes)
		estado["moral_propia"] = min((e.moral for e in atacantes), default=0.0)
		estado["suministro_propio"] = min((e.suministro for e in atacantes), default=0.0)
		# Del enemigo solo se dice lo que se ve en el campo: una estimación redondeada, no sus cifras exactas.
		real = sum(fuerza_ejercito(mundo, e, True, habitat)[0] for e in defensores) + fuerza_bruta(mundo, objetivo.guarnicion, True, habitat)
		estado["fuerza_enemiga_estimada"] = float(f"{real:.1g}") if real > 0 else 0.0
		estado["fortificacion"] = objetivo.fortificacion
	return estado


def _decidir_ronda(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""``decidir_ronda``: batalla, postura (seguir, cargar, resistir o retirarse). Combate una ronda con esa decisión."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	batalla = p.banderas.get("batallas", {}).get(str(orden.get("batalla", "")))
	postura = str(orden.get("postura", "seguir"))
	if faccion is None or batalla is None or batalla["faccion"] != faccion.id:
		return mal("Esa batalla no es tuya.")
	if not batalla["abierta"]:
		return mal("Esa batalla ya ha terminado.")
	if postura not in POSTURAS_RONDA:
		return mal("La decisión debe ser seguir, cargar, resistir o retirarse.")
	if batalla["turno_ultima"] >= p.turno and batalla["ronda"] > 0:
		return mal("Ya se ha combatido una ronda este turno. La siguiente será el turno que viene.")
	informe = _ronda_dirigida(mundo, batalla, postura)
	if informe is None:
		return mal("La batalla se ha interrumpido: el ejército ya no está frente a su objetivo.")
	ronda = batalla["rondas"][-1] if batalla["rondas"] else {}
	resultado = bien("Ronda {n}: pierdes un {propias} por ciento de tus fuerzas y el enemigo un {ajenas} por ciento.", n=batalla["ronda"],
		propias=round(float(ronda.get("bajas_atacante", 0.0)) * 100), ajenas=round(float(ronda.get("bajas_defensor", 0.0)) * 100))
	if not batalla["abierta"]:
		textos = {"atacante": "La batalla termina: has vencido.", "defensor": "La batalla termina: te han rechazado."}
		resultado = bien(textos.get(batalla["gana"], "La batalla termina sin vencedor claro."))
	resultado.datos = {"batalla": batalla["id"], "abierta": batalla["abierta"], "informe": informe}
	return resultado


def _guerras_civiles(mundo: Mundo) -> None:
	"""Un estado sin estabilidad ni legitimidad puede partirse en una guerra civil."""
	p = mundo.partida
	# La decisión de romper un estado la toma un solo sistema, Política, que mira estabilidad, grupos y
	# descontento a la vez; este sistema solo ejecuta. El disparador propio queda para mods que quiten Política.
	if not mundo.ajuste("conflictos", "disparador_propio", False):
		return
	for faccion in comun.facciones_vivas(mundo):
		if faccion.banderas.get("guerra_civil_turno", -999) > p.turno - 40:
			continue
		if faccion.estabilidad >= _aj(mundo, "umbral_guerra_civil_estabilidad", 0.15) or faccion.legitimidad >= _aj(mundo, "umbral_guerra_civil_legitimidad", 0.2):
			continue
		propios = p.asentamientos_de(faccion.id)
		if len(propios) < 3 or not mundo.azar.probabilidad(_aj(mundo, "probabilidad_guerra_civil", 0.15)):
			continue
		rebeldes = sorted((a for a in propios if a.id != faccion.capital), key=lambda a: (-a.descontento, a.id))[: max(1, len(propios) // 3)]
		iniciar_guerra_civil(mundo, faccion, [a.id for a in rebeldes])


def iniciar_guerra_civil(mundo: Mundo, faccion: E.Faccion, asentamientos: list[str]) -> E.Conflicto | None:
	"""Parte una facción: los asentamientos rebeldes forman otra y empieza una guerra civil."""
	p = mundo.partida
	try:
		from . import diplomacia
		rebelde = diplomacia.secesion(mundo, faccion, asentamientos, pacifica=False)
	except (ImportError, AttributeError):
		log.debug("Diplomacia no disponible para la secesión", exc_info=True)
		return None
	if rebelde is None:
		return None
	faccion.banderas["guerra_civil_turno"] = p.turno
	for ejercito in ejercitos_de(mundo, faccion.id):
		# Las tropas acantonadas en territorio rebelde se pasan a los rebeldes.
		if ejercito.lugar in asentamientos and ejercito.turnos_marcha == 0:
			ejercito.faccion = rebelde.id
			ejercito.base = ejercito.lugar
	return iniciar_guerra(mundo, rebelde.id, faccion.id, "cambio_regimen", True)


def turno(mundo: Mundo) -> None:
	"""Avanza un turno: mantenimiento, marchas, batallas, cansancio y finales de guerra."""
	p = mundo.partida
	for faccion in p.facciones.values():
		faccion.gastos_ultimo.pop("ejercitos", None)
	_guerras_civiles(mundo)
	for identificador in sorted(p.ejercitos):
		ejercito = p.ejercitos.get(identificador)
		if ejercito is None:
			continue
		if not ejercito.unidades or ejercito.faccion not in p.facciones:
			p.ejercitos.pop(identificador, None)
			continue
		_mantener(mundo, ejercito)
		if not ejercito.unidades:
			p.ejercitos.pop(identificador, None)
	for identificador in sorted(p.ejercitos):
		ejercito = p.ejercitos[identificador]
		if ejercito.turnos_marcha > 0:
			ejercito.turnos_marcha -= 1
			if ejercito.turnos_marcha == 0 and ejercito.objetivo in p.asentamientos:
				ejercito.lugar = ejercito.objetivo
				if ejercito.postura != "atacar":
					ejercito.objetivo = ""
	# Una sola batalla por lugar y atacante en cada turno, aunque acudan varios ejércitos.
	resueltos: set[tuple[str, str]] = set()
	for identificador in sorted(p.ejercitos):
		ejercito = p.ejercitos.get(identificador)
		if ejercito is None or ejercito.postura != "atacar" or ejercito.turnos_marcha > 0:
			continue
		aqui = p.asentamientos.get(ejercito.lugar)
		if aqui is not None and aqui.faccion != ejercito.faccion and (aqui.id, ejercito.faccion) not in resueltos:
			resueltos.add((aqui.id, ejercito.faccion))
			_combatir(mundo, ejercito)
	for conflicto in list(p.conflictos.values()):
		if conflicto.fin_turno >= 0:
			continue
		for participante in miembros(conflicto, "agresor") + miembros(conflicto, "defensor"):
			faccion = p.facciones.get(participante)
			if faccion is None:
				continue
			poblacion = max(1.0, comun.poblacion_de(mundo, participante))
			objetivo = _aj(mundo, "cansancio_por_turno", 0.01) * (p.turno - conflicto.inicio_turno) + _aj(mundo, "cansancio_por_bajas", 0.4) * min(1.0, conflicto.bajas.get(participante, 0.0) / (poblacion * 0.05))
			conflicto.cansancio[participante] = comun.limitar(objetivo)
			faccion.estabilidad = comun.limitar(faccion.estabilidad - 0.01 * conflicto.cansancio[participante])
		for principal, rival, resultado in ((conflicto.defensor, conflicto.agresor, "victoria_agresor"), (conflicto.agresor, conflicto.defensor, "victoria_defensor")):
			faccion = p.facciones.get(principal)
			if faccion is None:
				continue
			_revisar_supervivencia(mundo, faccion)
			if not p.asentamientos_de(principal) and not ejercitos_de(mundo, principal) and conflicto.fin_turno < 0:
				ceder = aplicar_objetivo(mundo, conflicto, rival, principal) if conflicto.objetivo == "conquista" or bando_de(conflicto, rival) == "defensor" else []
				terminar_guerra(mundo, conflicto, resultado, ceder or [i for i, o in conflicto.ocupados.items() if o == principal])
				_revisar_supervivencia(mundo, faccion)


# --- Órdenes ----------------------------------------------------------------------

def _mi_ejercito(mundo: Mundo, orden: dict[str, Any]) -> tuple[E.Faccion | None, E.Ejercito | None]:
	"""Facción que ordena y su ejército, o ``None`` si no es suyo."""
	faccion = comun.dueno(orden, mundo)
	ejercito = mundo.partida.ejercitos.get(str(orden.get("ejercito", "")))
	if faccion is None or ejercito is None or ejercito.faccion != faccion.id:
		return faccion, None
	return faccion, ejercito


def puede_reclutar(mundo: Mundo, faccion: E.Faccion, unidad: str) -> tuple[bool, str, dict[str, Any]]:
	"""¿Puede la facción reclutar esa unidad? Si no, devuelve el motivo."""
	ficha = _unidad(mundo, unidad)
	if not ficha:
		return False, "Esa unidad no existe.", {}
	if not mundo.era_alcanzada(faccion, str(ficha.get("era_minima", "primitiva"))):
		era = mundo.contenido.de("eras").get(ficha["era_minima"], {}).get("nombre", ficha["era_minima"])
		return False, "{unidad} pertenece a una era posterior: {era}.", {"unidad": ficha["nombre"], "era": era}
	for tecnologia in ficha.get("requiere_tec", []):
		if not mundo.tiene_tec(faccion, tecnologia):
			nombre = mundo.contenido.de("tecnologias").get(tecnologia, {}).get("nombre", tecnologia)
			return False, "Para reclutar {unidad} hace falta producir la tecnología {tec}.", {"unidad": ficha["nombre"], "tec": nombre}
	return True, "", {}


def unidades_disponibles(mundo: Mundo, faccion: E.Faccion) -> list[dict[str, Any]]:
	"""Unidades que la facción puede reclutar ahora, de la más fuerte a la más débil."""
	fichas = [f for i, f in sorted(mundo.contenido.de("unidades").items()) if puede_reclutar(mundo, faccion, i)[0]]
	return sorted(fichas, key=lambda f: (-(float(f.get("fuerza", 0)) + float(f.get("defensa", 0))), f["id"]))


def _reclutar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Recluta unidades en un asentamiento propio: paga el coste y saca a la gente de su población."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	asentamiento = p.asentamientos.get(str(orden.get("asentamiento", "")))
	if faccion is None or asentamiento is None or asentamiento.faccion != faccion.id or asentamiento.abandonado:
		return mal("Solo puedes reclutar en un asentamiento tuyo.")
	unidad = str(orden.get("unidad", ""))
	try:
		cantidad = float(orden.get("cantidad", 1))
	except (TypeError, ValueError):
		return mal("La cantidad debe ser un número.")
	if cantidad <= 0:
		return mal("La cantidad debe ser mayor que cero.")
	puede, motivo, huecos = puede_reclutar(mundo, faccion, unidad)
	if not puede:
		return mal(motivo, **huecos)
	ficha = _unidad(mundo, unidad)
	personal = cantidad * float(ficha.get("personal", 0.0))
	en_armas = sum(personal_de(mundo, e.unidades) for e in ejercitos_de(mundo, faccion.id) if e.base == asentamiento.id)
	tope = (asentamiento.cohortes.adultos + en_armas) * _aj(mundo, "max_fraccion_adultos", 0.3) - en_armas
	if personal > tope + 1e-9:
		return mal("{lugar} no puede poner en armas a tanta gente: hacen falta {pide} personas y solo puede aportar {hay}.", lugar=asentamiento.nombre, pide=round(personal), hay=max(0, int(tope)))
	coste = {r: float(c) for r, c in ficha.get("coste", {}).items()}
	faltas = comun.falta_para(asentamiento.inventario, coste, cantidad)
	if faltas:
		recurso, falta = sorted(faltas.items())[0]
		nombre = mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)
		return mal("Faltan materiales en {lugar} para reclutar: {cantidad} de {recurso}.", lugar=asentamiento.nombre, cantidad=round(falta, 1), recurso=nombre)
	destino = p.ejercitos.get(str(orden.get("ejercito", "")))
	if destino is not None and (destino.faccion != faccion.id or destino.lugar != asentamiento.id or destino.turnos_marcha > 0):
		return mal("Ese ejército no está en {lugar}.", lugar=asentamiento.nombre)
	comun.pagar(asentamiento.inventario, coste, cantidad)
	for recurso, por_unidad in coste.items():
		comun.apuntar_flujo(asentamiento, recurso, "consumido", por_unidad * cantidad)
	asentamiento.cohortes.adultos -= personal
	if destino is None:
		identificador = p.nuevo_id("eje")
		destino = E.Ejercito(id=identificador, nombre=f"{asentamiento.nombre} {identificador[3:]}", faccion=faccion.id, lugar=asentamiento.id, base=asentamiento.id,
			moral=comun.limitar(0.6 + mundo.mod(faccion, "militar_moral")), preparacion=0.2)
		p.ejercitos[identificador] = destino
	else:
		# Los reclutas nuevos bajan la preparación media en proporción a su peso.
		previo = fuerza_bruta(mundo, destino.unidades, False)
		nuevo = cantidad * float(ficha.get("fuerza", 0.0))
		if previo + nuevo > 0:
			destino.preparacion = (destino.preparacion * previo + 0.2 * nuevo) / (previo + nuevo)
	destino.unidades[unidad] = destino.unidades.get(unidad, 0.0) + cantidad
	resultado = bien("Reclutas {cantidad} de {unidad} en {lugar}.", cantidad=round(cantidad, 1), unidad=ficha["nombre"], lugar=asentamiento.nombre)
	resultado.datos["ejercito"] = destino.id
	return resultado


def _licenciar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Licencia unidades: su gente vuelve a la población del asentamiento donde está el ejército."""
	p = mundo.partida
	faccion, ejercito = _mi_ejercito(mundo, orden)
	if ejercito is None or faccion is None:
		return mal("Ese ejército no es tuyo.")
	aqui = p.asentamientos.get(ejercito.lugar)
	if aqui is None or aqui.faccion != faccion.id or ejercito.turnos_marcha > 0:
		return mal("Solo puedes licenciar tropas en un asentamiento tuyo, no en campaña.")
	unidad = str(orden.get("unidad", ""))
	if unidad:
		if unidad not in ejercito.unidades:
			return mal("Ese ejército no tiene esa unidad.")
		cantidad = min(float(orden.get("cantidad", ejercito.unidades[unidad])), ejercito.unidades[unidad])
		if cantidad <= 0:
			return mal("La cantidad debe ser mayor que cero.")
		aqui.cohortes.adultos += cantidad * float(_unidad(mundo, unidad).get("personal", 0.0))
		ejercito.unidades[unidad] -= cantidad
		if ejercito.unidades[unidad] < 1e-9:
			del ejercito.unidades[unidad]
	else:
		aqui.cohortes.adultos += personal_de(mundo, ejercito.unidades)
		ejercito.unidades.clear()
	if not ejercito.unidades:
		p.ejercitos.pop(ejercito.id, None)
	return bien("Tropas licenciadas en {lugar}: su gente vuelve al trabajo.", lugar=aqui.nombre)


def _marchar(mundo: Mundo, faccion: E.Faccion, ejercito: E.Ejercito, destino: E.Asentamiento) -> Resultado | None:
	"""Pone en marcha un ejército hacia un asentamiento. Devuelve un rechazo si no puede ir."""
	p = mundo.partida
	if ejercito.turnos_marcha > 0:
		return mal("{ejercito} ya está en marcha; llegará en {turnos} turnos.", ejercito=ejercito.nombre, turnos=ejercito.turnos_marcha)
	turnos = turnos_de_marcha(mundo, p.asentamientos.get(ejercito.lugar), destino)
	if turnos is None:
		return mal("{destino} está en otro mundo: hace falta transporte espacial.", destino=destino.nombre)
	ejercito.objetivo = destino.id
	ejercito.turnos_marcha = turnos
	if turnos == 0:
		ejercito.lugar = destino.id
	return None


def _mover_ejercito(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Mueve un ejército a un asentamiento propio o de un aliado que dé acceso."""
	p = mundo.partida
	faccion, ejercito = _mi_ejercito(mundo, orden)
	destino = p.asentamientos.get(str(orden.get("destino", "")))
	if ejercito is None or faccion is None:
		return mal("Ese ejército no es tuyo.")
	if destino is None or destino.abandonado:
		return mal("Ese destino no existe.")
	if destino.faccion != faccion.id:
		acceso = any(comun.tratado_vigente(mundo, faccion.id, destino.faccion, t) for t in ("acceso_militar", "alianza", "federacion"))
		if not acceso:
			return mal("No tienes acceso militar al territorio de {faccion}. Para entrar por la fuerza usa la orden de atacar.", faccion=p.facciones[destino.faccion].nombre)
	rechazo = _marchar(mundo, faccion, ejercito, destino)
	if rechazo is not None:
		return rechazo
	ejercito.postura = "defender"
	if destino.faccion == faccion.id:
		ejercito.base = destino.id
	return bien("{ejercito} marcha hacia {destino}. Llegará en {turnos} turnos.", ejercito=ejercito.nombre, destino=destino.nombre, turnos=ejercito.turnos_marcha)


def _atacar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Lanza un ejército contra un asentamiento enemigo o contra el lugar donde está un ejército enemigo."""
	p = mundo.partida
	faccion, ejercito = _mi_ejercito(mundo, orden)
	if ejercito is None or faccion is None:
		return mal("Ese ejército no es tuyo.")
	objetivo = str(orden.get("objetivo", ""))
	destino = p.asentamientos.get(objetivo)
	if destino is None and objetivo in p.ejercitos:
		destino = p.asentamientos.get(p.ejercitos[objetivo].lugar)
	if destino is None or destino.abandonado:
		return mal("Ese objetivo no existe.")
	if destino.faccion == faccion.id:
		return mal("{lugar} es tuyo.", lugar=destino.nombre)
	if not comun.en_guerra(mundo, faccion.id, destino.faccion):
		return mal("No estás en guerra con {faccion}. Antes de atacar hay que declarar la guerra.", faccion=p.facciones[destino.faccion].nombre)
	rechazo = _marchar(mundo, faccion, ejercito, destino)
	if rechazo is not None:
		return rechazo
	ejercito.postura = "atacar"
	tacticos: dict[str, bool] = p.banderas.setdefault("ataques_tacticos", {})
	if orden.get("tactica"):
		# El jugador quiere dirigir la batalla ronda a ronda cuando el ejército llegue.
		tacticos[ejercito.id] = True
	else:
		tacticos.pop(ejercito.id, None)
	return bien("{ejercito} avanza contra {destino}. Llegará en {turnos} turnos.", ejercito=ejercito.nombre, destino=destino.nombre, turnos=ejercito.turnos_marcha)


def _fijar_postura(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Cambia la postura de un ejército."""
	faccion, ejercito = _mi_ejercito(mundo, orden)
	postura = str(orden.get("postura", ""))
	if ejercito is None:
		return mal("Ese ejército no es tuyo.")
	if postura not in POSTURAS:
		return mal("Postura desconocida: {postura}.", postura=postura)
	if postura == "retirarse":
		return _retirarse(mundo, orden)
	if postura == "atacar" and not ejercito.objetivo:
		return mal("Para atacar hay que indicar un objetivo con la orden de atacar.")
	ejercito.postura = postura
	return bien("{ejercito} pasa a la postura indicada.", ejercito=ejercito.nombre)


def _retirarse(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Ordena a un ejército volver a su base."""
	faccion, ejercito = _mi_ejercito(mundo, orden)
	if ejercito is None:
		return mal("Ese ejército no es tuyo.")
	_volver_a_base(mundo, ejercito)
	if ejercito.turnos_marcha > 0:
		return bien("{ejercito} se retira a su base. Llegará en {turnos} turnos.", ejercito=ejercito.nombre, turnos=ejercito.turnos_marcha)
	return bien("{ejercito} queda a la defensiva en su base.", ejercito=ejercito.nombre)


def coste_fortificar(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Materiales de una mejora de fortificación según la era."""
	if mundo.era_alcanzada(faccion, "industrial"):
		return {"materiales": 30.0}
	if mundo.era_alcanzada(faccion, "antigua"):
		return {"piedra": 30.0}
	return {"madera": 20.0}


def _fortificar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Mejora las defensas de un asentamiento propio pagando materiales."""
	faccion = comun.dueno(orden, mundo)
	asentamiento = mundo.partida.asentamientos.get(str(orden.get("asentamiento", "")))
	if faccion is None or asentamiento is None or asentamiento.faccion != faccion.id:
		return mal("Solo puedes fortificar un asentamiento tuyo.")
	if asentamiento.fortificacion >= 0.999:
		return mal("{lugar} ya tiene las mejores defensas posibles.", lugar=asentamiento.nombre)
	coste = coste_fortificar(mundo, faccion)
	faltas = comun.falta_para(asentamiento.inventario, coste)
	if faltas:
		recurso, falta = sorted(faltas.items())[0]
		nombre = mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)
		return mal("Para fortificar {lugar} faltan {cantidad} de {recurso}.", lugar=asentamiento.nombre, cantidad=round(falta, 1), recurso=nombre)
	comun.pagar(asentamiento.inventario, coste)
	for recurso, cantidad in coste.items():
		comun.apuntar_flujo(asentamiento, recurso, "consumido", cantidad)
	asentamiento.fortificacion = comun.limitar(asentamiento.fortificacion + _aj(mundo, "fortificacion_paso", 0.1))
	return bien("Defensas de {lugar} mejoradas: {valor} por ciento.", lugar=asentamiento.nombre, valor=round(asentamiento.fortificacion * 100))


def _rendirse(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Capitula en una guerra: el vencedor impone su objetivo y la guerra termina."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay quien se rinda.")
	conflicto = p.conflictos.get(str(orden.get("conflicto", "")))
	if conflicto is None and orden.get("ante"):
		conflicto = conflicto_entre(mundo, faccion.id, str(orden["ante"]))
	if conflicto is None or conflicto.fin_turno >= 0 or faccion.id not in (conflicto.agresor, conflicto.defensor):
		return mal("No diriges ninguna guerra en curso con ese rival.")
	ganador = conflicto.defensor if faccion.id == conflicto.agresor else conflicto.agresor
	ceder = aplicar_objetivo(mundo, conflicto, ganador, faccion.id)
	terminar_guerra(mundo, conflicto, "victoria_agresor" if ganador == conflicto.agresor else "victoria_defensor", ceder)
	faccion.legitimidad = comun.limitar(faccion.legitimidad - 0.1)
	comun.recordar(mundo, ganador, faccion.id, "se_rindio", 0.1)
	_revisar_supervivencia(mundo, faccion)
	return bien("Te rindes ante {faccion}. La guerra ha terminado.", faccion=p.facciones[ganador].nombre)


ORDENES = {
	"reclutar": _reclutar,
	"licenciar": _licenciar,
	"mover_ejercito": _mover_ejercito,
	"fijar_postura": _fijar_postura,
	"atacar": _atacar,
	"fortificar": _fortificar,
	"retirarse": _retirarse,
	"rendirse": _rendirse,
	"decidir_ronda": _decidir_ronda,
}


# --- Consultas ----------------------------------------------------------------------

def fuerzas_de(mundo: Mundo, faccion: str) -> list[dict[str, Any]]:
	"""Ejércitos de una facción con sus cifras, para listas y tablas."""
	p = mundo.partida
	filas: list[dict[str, Any]] = []
	for ejercito in sorted(ejercitos_de(mundo, faccion), key=lambda e: e.id):
		ataque, _ = fuerza_ejercito(mundo, ejercito, False)
		defensa, _ = fuerza_ejercito(mundo, ejercito, True)
		lugar = p.asentamientos.get(ejercito.lugar)
		destino = p.asentamientos.get(ejercito.objetivo)
		filas.append({
			"id": ejercito.id, "nombre": ejercito.nombre, "lugar": lugar.nombre if lugar else "", "lugar_id": ejercito.lugar,
			"destino": destino.nombre if destino else "", "turnos_marcha": ejercito.turnos_marcha, "postura": ejercito.postura,
			"unidades": {mundo.contenido.de("unidades").get(u, {}).get("nombre", u): c for u, c in sorted(ejercito.unidades.items())},
			"personal": personal_de(mundo, ejercito.unidades), "ataque": ataque, "defensa": defensa, "moral": ejercito.moral,
			"preparacion": ejercito.preparacion, "suministro": ejercito.suministro, "experiencia": ejercito.experiencia,
		})
	return filas


def informe_conflicto(mundo: Mundo, conflicto: str) -> dict[str, Any]:
	"""Resumen de una guerra: bandos, objetivo, marcha, cansancio, bajas, ocupaciones y batallas."""
	p = mundo.partida
	c = p.conflictos.get(conflicto)
	if c is None:
		return {}
	nombre = lambda i: p.facciones[i].nombre if i in p.facciones else i  # noqa: E731
	return {
		"id": c.id, "nombre": c.nombre, "agresores": [nombre(i) for i in miembros(c, "agresor")], "defensores": [nombre(i) for i in miembros(c, "defensor")],
		"objetivo": c.objetivo, "civil": c.civil, "inicio_turno": c.inicio_turno, "fin_turno": c.fin_turno, "resultado": c.resultado,
		"puntuacion": puntuacion_guerra(mundo, c), "cansancio": {nombre(i): v for i, v in c.cansancio.items()}, "bajas": {nombre(i): v for i, v in c.bajas.items()},
		"ocupados": [{"lugar": p.asentamientos[i].nombre, "de": nombre(o), "ahora": nombre(p.asentamientos[i].faccion)} for i, o in sorted(c.ocupados.items()) if i in p.asentamientos],
		"batallas": list(c.informes),
	}


def guerras_de(mundo: Mundo, faccion: str) -> list[E.Conflicto]:
	"""Guerras en curso en las que participa una facción."""
	return [c for c in mundo.partida.conflictos.values() if c.fin_turno < 0 and bando_de(c, faccion)]
