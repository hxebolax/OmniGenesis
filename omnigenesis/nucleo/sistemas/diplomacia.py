"""Diplomacia: contacto, traducción, confianza, tratados y negociación por intereses.

Cada facción guarda lo que piensa de cada una de las otras en ``Faccion.relaciones`` (no es
simétrico). La opinión no es un número mágico: se recalcula cada turno a partir de componentes
que se pueden explicar (memoria de lo que el otro hizo, tratados, reputación, amenaza,
afinidad) y ``explicar_opinion`` los devuelve tal cual.

**Formato de una propuesta** (``estado.Propuesta``). ``tipo`` es un tipo de tratado de ``TIPOS``
o ``intercambio`` (trueque sin tratado). ``ofrece`` es lo que da quien propone y ``pide`` lo
que quiere a cambio; ambos son cestas con estas claves opcionales:

- ``tesoro``: dinero de una vez.
- ``recursos``: ``{recurso: cantidad}``, de capital a capital.
- ``tecnologias``: lista de identificadores.
- ``mapas``: verdadero para compartir lo cartografiado.
- ``asentamientos``: lista de asentamientos que cambian de manos.
- ``tributo``: dinero por turno mientras dure el tratado.

Los términos del tratado van en ``ofrece["terminos"]``: ``duracion`` (turnos; 0 = indefinido),
``objetivo`` (facción sancionada) y ``vasallo`` (quién queda sometido en un vasallaje).

**Formato de ``Tratado.terminos``**: ``rutas`` (rutas comerciales abiertas por el tratado),
``tributo`` (``{"de", "a", "cantidad"}`` o ``{"de", "a", "fraccion"}``), ``objetivo``,
``vasallo``, ``integracion`` (0..1, en federaciones) y ``origen`` (propuesta que lo creó).

Quien rompe un tratado lo paga: la víctima lo recuerda durante mucho tiempo, los testigos
también, baja su reputación y se cortan las rutas que el tratado abrió.
"""

from __future__ import annotations

import copy
import logging
from typing import Any

from .. import comun
from .. import estado as E
from ..azar import derivar
from ..simulacion import Mundo, Resultado, bien, mal
from . import conflictos

log = logging.getLogger(__name__)

FASES = ("social",)

# tipo -> (nombre, nivel de traducción: 0 gestos, 1 tratos, 2 alianzas; confianza mínima; duración de serie)
TIPOS: dict[str, tuple[str, int, float, int]] = {
	"paz": ("Tratado de paz", 0, 0.0, 20),
	"comercio": ("Tratado de comercio", 1, 0.0, 0),
	"fronteras": ("Acuerdo de fronteras", 1, 0.0, 0),
	"no_agresion": ("Pacto de no agresión", 1, 0.0, 30),
	"tributo": ("Tributo", 1, 0.0, 30),
	"sanciones": ("Sanciones conjuntas", 1, 0.1, 0),
	"acceso_militar": ("Acceso militar", 1, 0.3, 20),
	"arbitraje": ("Acuerdo de arbitraje", 2, 0.2, 0),
	"investigacion_conjunta": ("Investigación conjunta", 2, 0.2, 30),
	"pacto_defensivo": ("Pacto defensivo", 2, 0.3, 0),
	"alianza": ("Alianza", 2, 0.5, 0),
	"vasallaje": ("Vasallaje", 2, 0.0, 0),
	"federacion": ("Federación", 2, 0.7, 0),
	"reunificacion": ("Reunificación", 2, 0.6, 0),
	"unificacion": ("Unificación de la federación", 2, 0.8, 0),
}
# Tratados que una declaración de guerra entre sus partes rompe.
_INCOMPATIBLES_CON_GUERRA = ("paz", "no_agresion", "fronteras", "pacto_defensivo", "alianza", "federacion", "comercio", "investigacion_conjunta", "acceso_militar", "arbitraje", "vasallaje")
_PESO_ROTURA = {"alianza": 0.6, "federacion": 0.7, "pacto_defensivo": 0.5, "paz": 0.6, "no_agresion": 0.5, "vasallaje": 0.4}
_RECUERDOS_LARGOS = ("promesa_rota", "traicion", "guerra_declarada")


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	"""Número de equilibrio de este sistema."""
	return float(mundo.ajuste("diplomacia", clave, de_serie))


def _pesos(mundo: Mundo, faccion: E.Faccion) -> dict[str, float]:
	"""Pesos del perfil de una facción; neutros para el jugador o si no tiene perfil."""
	return mundo.contenido.de("perfiles_ia").get(faccion.perfil_ia, {}).get("pesos", {})


def _referencia(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Cantidad de dinero que para esta facción vale «una unidad de utilidad»."""
	return max(100.0, comun.poblacion_de(mundo, faccion.id) * 0.05 + abs(faccion.tesoro) * 0.2)


# --- Contacto y traducción -----------------------------------------------------

def establecer_contacto(mundo: Mundo, a: str, b: str, motivo: str = "") -> bool:
	"""Pone en contacto a dos facciones. Devuelve si el contacto es nuevo.

	La traducción inicial depende de lo que comparten: la misma especie se entiende pronto,
	dos especies del mismo mundo se han observado, y una especie alienígena empieza de cero.
	"""
	p = mundo.partida
	if a == b or a not in p.facciones or b not in p.facciones:
		return False
	ra = comun.relacion(mundo, a, b)
	rb = comun.relacion(mundo, b, a)
	if ra.contacto and rb.contacto:
		return False
	fa = p.facciones[a]
	fb = p.facciones[b]
	if fa.linaje and fa.linaje == fb.linaje:
		inicial = _aj(mundo, "traduccion_misma_especie", 0.6)
	elif _mundos_de(mundo, a) & _mundos_de(mundo, b):
		inicial = _aj(mundo, "traduccion_mismo_mundo", 0.2)
	else:
		inicial = 0.0
	if fa.origen_faccion == b or fb.origen_faccion == a:
		inicial = 1.0
	for rel in (ra, rb):
		rel.contacto = True
		rel.traduccion = max(rel.traduccion, inicial)
	texto = "Primer contacto entre {a} y {b}."
	mundo.hecho("contacto", texto, a, "", E.IMPORTANTE, a=fa.nombre, b=fb.nombre, motivo=motivo)
	if p.jugador in (a, b):
		mundo.avisar("diplomacia", texto, E.IMPORTANTE, "", "contacto", "", a=fa.nombre, b=fb.nombre)
	return True


def _mundos_de(mundo: Mundo, faccion: str) -> set[str]:
	"""Cuerpos celestes donde una facción tiene asentamientos."""
	return {a.cuerpo for a in mundo.partida.asentamientos_de(faccion)}


def _detectar_contactos(mundo: Mundo) -> None:
	"""Contacto por vecindad: regiones iguales o contiguas, alcance global o rutas compartidas."""
	p = mundo.partida
	vivas = comun.facciones_vivas(mundo)
	presencia: dict[str, dict[str, set[str]]] = {}
	for faccion in vivas:
		por_cuerpo: dict[str, set[str]] = {}
		for asentamiento in p.asentamientos_de(faccion.id):
			por_cuerpo.setdefault(asentamiento.cuerpo, set()).add(asentamiento.region)
		presencia[faccion.id] = por_cuerpo
	for indice, fa in enumerate(vivas):
		for fb in vivas[indice + 1:]:
			rel = fa.relaciones.get(fb.id)
			if rel is not None and rel.contacto:
				continue
			motivo = ""
			for cuerpo in sorted(set(presencia[fa.id]) & set(presencia[fb.id])):
				regiones_a = presencia[fa.id][cuerpo]
				regiones_b = presencia[fb.id][cuerpo]
				if regiones_a & regiones_b:
					motivo = "vecindad"
				elif mundo.orden_era(fa.era) >= 4 or mundo.orden_era(fb.era) >= 4:
					# Desde la industrialización un mundo entero queda al alcance.
					motivo = "alcance"
				else:
					biosfera = p.biosferas.get(cuerpo)
					if biosfera is not None and any(r in biosfera.habitats and set(biosfera.habitats[r].vecinos) & regiones_b for r in regiones_a):
						motivo = "vecindad"
				if motivo:
					break
			if not motivo and mundo.orden_era(fa.era) >= 7 and mundo.orden_era(fb.era) >= 7:
				sistemas_a = {":".join(c.split(":")[:3]) for c in presencia[fa.id]}
				sistemas_b = {":".join(c.split(":")[:3]) for c in presencia[fb.id]}
				if sistemas_a & sistemas_b:
					motivo = "sistema"
			if motivo:
				establecer_contacto(mundo, fa.id, fb.id, motivo)


# --- Memoria y opinión ----------------------------------------------------------

def _valor_recuerdo(mundo: Mundo, recuerdo: dict[str, Any]) -> float:
	"""Peso actual de un recuerdo: se apaga con el tiempo, las traiciones más despacio."""
	edad = max(0, mundo.partida.turno - int(recuerdo.get("turno", 0)))
	base = _aj(mundo, "decaimiento_promesa_rota", 0.992) if recuerdo.get("tipo") in _RECUERDOS_LARGOS else _aj(mundo, "decaimiento_memoria", 0.97)
	return float(recuerdo.get("peso", 0.0)) * base ** edad


def memoria_total(mundo: Mundo, de: str, hacia: str) -> float:
	"""Suma de lo que ``de`` recuerda de ``hacia``, ya decaído."""
	rel = mundo.partida.facciones[de].relaciones.get(hacia)
	return sum(_valor_recuerdo(mundo, r) for r in rel.memoria) if rel else 0.0


def _tratados_entre(mundo: Mundo, a: str, b: str) -> list[E.Tratado]:
	"""Tratados en vigor que incluyen a las dos facciones."""
	return [t for t in mundo.partida.tratados.values() if t.vigente and a in t.partes and b in t.partes]


def explicar_opinion(mundo: Mundo, de: str, hacia: str) -> list[tuple[str, float]]:
	"""Componentes de la opinión que ``de`` tiene de ``hacia``; su suma recortada es la opinión."""
	p = mundo.partida
	yo = p.facciones[de]
	otro = p.facciones[hacia]
	rel = comun.relacion(mundo, de, hacia)
	pesos = _pesos(mundo, yo)
	componentes: list[tuple[str, float]] = []
	positivos = sum(v for v in (_valor_recuerdo(mundo, r) for r in rel.memoria) if v > 0)
	negativos = sum(v for v in (_valor_recuerdo(mundo, r) for r in rel.memoria) if v < 0)
	if positivos:
		componentes.append(("Buenos recuerdos: ayudas, tratos y gestos", positivos))
	if negativos:
		componentes.append(("Agravios y promesas rotas", negativos))
	tratados = _tratados_entre(mundo, de, hacia)
	if tratados:
		componentes.append(("Tratados en vigor", min(0.4, 0.1 * len(tratados))))
	if otro.reputacion:
		componentes.append(("Reputación general", 0.3 * otro.reputacion))
	if rel.amenaza > 0.05:
		componentes.append(("Amenaza que percibe", -0.4 * rel.amenaza))
	if yo.linaje and yo.linaje == otro.linaje:
		componentes.append(("Misma especie", 0.08))
	if yo.cultura and yo.cultura == otro.cultura:
		componentes.append(("Cultura compartida", 0.1))
	if rel.en_guerra:
		componentes.append(("Están en guerra", -0.6))
	caracter = 0.1 * float(pesos.get("diplomacia", 0.5)) - 0.15 * float(pesos.get("aislamiento", 0.0)) - 0.03
	if abs(caracter) > 0.005:
		componentes.append(("Carácter de su gobierno", caracter))
	if yo.gobierno and yo.gobierno == otro.gobierno:
		componentes.append(("Forma de gobierno parecida", 0.05))
	return componentes


def _actualizar_relacion(mundo: Mundo, yo: E.Faccion, otro: E.Faccion) -> None:
	"""Traducción, amenaza, confianza y opinión de una facción hacia otra."""
	p = mundo.partida
	rel = comun.relacion(mundo, yo.id, otro.id)
	tratados = _tratados_entre(mundo, yo.id, otro.id)
	avance = _aj(mundo, "traduccion_por_turno", 0.04) * mundo.factor(yo, "diplomacia") * (1.0 + 0.5 * len(tratados))
	rel.traduccion = comun.limitar(rel.traduccion + avance)
	rel.memoria = [r for r in rel.memoria if abs(_valor_recuerdo(mundo, r)) >= 0.005]
	comparacion = conflictos.comparar_fuerzas(mundo, yo.id, otro.id)
	fuerza_relativa = 0.0
	if comparacion.get("conocido"):
		total = comparacion["propia"] + comparacion["estimada"]
		fuerza_relativa = comparacion["estimada"] / total if total > 0 else 0.0
	mundos_comunes = _mundos_de(mundo, yo.id) & _mundos_de(mundo, otro.id)
	cercania = 1.0 if mundos_comunes else 0.4
	hostilidad = 0.4 + 0.6 * comun.limitar(-otro.reputacion + (0.5 if rel.en_guerra else 0.0) - (0.4 if tratados else 0.0), 0.0, 1.0)
	objetivo_amenaza = comun.limitar(fuerza_relativa * 1.6 * cercania * hostilidad)
	rel.amenaza += (objetivo_amenaza - rel.amenaza) * 0.3
	antiguedad = max((p.turno - t.inicio_turno for t in tratados), default=0)
	traiciones = sum(-_valor_recuerdo(mundo, r) for r in rel.memoria if r.get("tipo") in _RECUERDOS_LARGOS)
	buenos = sum(v for v in (_valor_recuerdo(mundo, r) for r in rel.memoria) if v > 0)
	objetivo_confianza = comun.limitar(0.15 + min(0.4, antiguedad / 100.0) + min(0.3, buenos) + 0.1 * len(tratados) - traiciones - (0.3 if rel.en_guerra else 0.0))
	rel.confianza += (objetivo_confianza - rel.confianza) * 0.1
	rel.opinion = comun.limitar(sum(v for _t, v in explicar_opinion(mundo, yo.id, otro.id)), -1.0, 1.0)


# --- Tratados ----------------------------------------------------------------------

def _tipo_de_ruta(a: E.Asentamiento, b: E.Asentamiento) -> str:
	"""Clase de ruta según lo lejos que estén dos asentamientos."""
	if a.cuerpo == b.cuerpo:
		return "terrestre"
	if a.cuerpo.split(":")[:3] == b.cuerpo.split(":")[:3]:
		return "interplanetaria"
	return "interestelar"


def _abrir_rutas_comerciales(mundo: Mundo, tratado: E.Tratado) -> None:
	"""Un tratado de comercio abre una ruta en cada sentido entre las capitales."""
	p = mundo.partida
	if len(tratado.partes) < 2:
		return
	fa = p.facciones[tratado.partes[0]]
	fb = p.facciones[tratado.partes[1]]
	ca = comun.capital_de(mundo, fa)
	cb = comun.capital_de(mundo, fb)
	if ca is None or cb is None:
		return
	rutas: list[str] = []
	for dueno, origen, destino in ((fa, ca, cb), (fb, cb, ca)):
		identificador = p.nuevo_id("rut")
		capacidad = _aj(mundo, "capacidad_ruta_tratado", 40.0) * mundo.factor(dueno, "comercio_capacidad")
		tipo = _tipo_de_ruta(origen, destino)
		p.rutas[identificador] = E.Ruta(id=identificador, origen=origen.id, destino=destino.id, faccion=dueno.id, tipo=tipo, capacidad=capacidad,
			tratado=tratado.id, turnos_viaje=1 if tipo == "terrestre" else 2)
		rutas.append(identificador)
	tratado.terminos["rutas"] = rutas


def crear_tratado(mundo: Mundo, tipo: str, partes: list[str], duracion: int = 0, terminos: dict[str, Any] | None = None) -> E.Tratado:
	"""Firma un tratado y aplica lo que cambia desde ese momento."""
	p = mundo.partida
	for anterior in p.tratados.values():
		if anterior.vigente and anterior.tipo == tipo and sorted(anterior.partes) == sorted(partes) and tipo != "sanciones":
			_cerrar_tratado(mundo, anterior, "tratado_renovado")
	tratado = E.Tratado(id=p.nuevo_id("tra"), tipo=tipo, partes=list(partes), inicio_turno=p.turno, duracion=int(duracion), terminos=dict(terminos or {}))
	p.tratados[tratado.id] = tratado
	if tipo == "comercio":
		_abrir_rutas_comerciales(mundo, tratado)
	if tipo == "federacion":
		tratado.terminos.setdefault("integracion", 0.0)
	if tipo == "sanciones":
		objetivo = str(tratado.terminos.get("objetivo", ""))
		for parte in partes:
			_cortar_rutas(mundo, parte, objetivo, "sanciones")
	nombres = ", ".join(p.facciones[i].nombre for i in partes if i in p.facciones)
	nombre_tipo = TIPOS.get(tipo, (tipo, 0, 0.0, 0))[0]
	importante = p.jugador in partes
	mundo.hecho("tratado", "Se firma: {tratado}. Partes: {partes}.", partes[0] if partes else "", "", E.IMPORTANTE if importante else E.NORMAL, tratado=nombre_tipo, partes=nombres)
	if importante:
		mundo.avisar("diplomacia", "Se firma: {tratado}. Partes: {partes}.", E.IMPORTANTE, "", "tratado", "", tratado=nombre_tipo, partes=nombres)
	return tratado


def _cortar_rutas(mundo: Mundo, a: str, b: str, motivo: str) -> None:
	"""Interrumpe las rutas entre dos facciones."""
	p = mundo.partida
	for ruta in p.rutas.values():
		origen = p.asentamientos.get(ruta.origen)
		destino = p.asentamientos.get(ruta.destino)
		if origen and destino and ruta.activa and {origen.faccion, destino.faccion} == {a, b}:
			ruta.activa = False
			ruta.interrumpida_por = motivo


def _cerrar_tratado(mundo: Mundo, tratado: E.Tratado, motivo: str) -> None:
	"""Deja de estar en vigor y cierra las rutas que abrió. Sin castigo: eso lo pone ``romper``."""
	p = mundo.partida
	tratado.vigente = False
	tratado.fin_turno = p.turno
	for identificador in tratado.terminos.get("rutas", []):
		ruta = p.rutas.get(identificador)
		if ruta is not None:
			ruta.activa = False
			ruta.interrumpida_por = motivo
	if tratado.tipo == "sanciones":
		objetivo = str(tratado.terminos.get("objetivo", ""))
		for ruta in p.rutas.values():
			if ruta.interrumpida_por != "sanciones":
				continue
			origen = p.asentamientos.get(ruta.origen)
			destino = p.asentamientos.get(ruta.destino)
			if origen and destino and objetivo in (origen.faccion, destino.faccion) and not sancionado(mundo, origen.faccion, destino.faccion):
				ruta.activa = True
				ruta.interrumpida_por = ""


def sancionado(mundo: Mundo, a: str, b: str) -> bool:
	"""¿Hay sanciones en vigor de una de estas facciones contra la otra?"""
	for tratado in mundo.partida.tratados.values():
		if tratado.vigente and tratado.tipo == "sanciones":
			objetivo = tratado.terminos.get("objetivo")
			if (objetivo == a and b in tratado.partes) or (objetivo == b and a in tratado.partes):
				return True
	return False


def romper(mundo: Mundo, tratado: E.Tratado, quien: str, por_guerra: bool = False) -> None:
	"""Rompe un tratado con todas sus consecuencias: memoria, testigos, reputación y rutas."""
	p = mundo.partida
	if not tratado.vigente:
		return
	culpable = p.facciones[quien]
	_cerrar_tratado(mundo, tratado, "tratado_roto")
	tratado.roto_por = quien
	nombre_tipo = TIPOS.get(tratado.tipo, (tratado.tipo, 0, 0.0, 0))[0]
	if tratado.tipo == "sanciones":
		# Levantar unas sanciones propias no es faltar a la palabra.
		mundo.hecho("tratado", "{faccion} levanta sus sanciones.", quien, "", E.NORMAL, faccion=culpable.nombre)
		return
	peso = _PESO_ROTURA.get(tratado.tipo, 0.3)
	victimas = [i for i in tratado.partes if i != quien and i in p.facciones]
	for victima in victimas:
		comun.recordar(mundo, victima, quien, "promesa_rota", -peso)
		rel = comun.relacion(mundo, victima, quien)
		rel.confianza = comun.limitar(rel.confianza - 0.3)
	for testigo in comun.facciones_vivas(mundo):
		if testigo.id == quien or testigo.id in victimas:
			continue
		rel = testigo.relaciones.get(quien)
		if rel is not None and rel.contacto:
			comun.recordar(mundo, testigo.id, quien, "rompio_un_tratado", -0.12)
	culpable.reputacion = comun.limitar(culpable.reputacion - _aj(mundo, "coste_reputacion_romper", 0.25) * (0.5 + peso), -1.0, 1.0)
	culpable.legitimidad = comun.limitar(culpable.legitimidad - _aj(mundo, "coste_legitimidad_romper", 0.05))
	otros = ", ".join(p.facciones[i].nombre for i in victimas)
	texto = "{faccion} rompe su tratado con {otros}: {tratado}."
	importante = p.jugador in tratado.partes
	mundo.hecho("tratado_roto", texto, quien, "", E.IMPORTANTE, faccion=culpable.nombre, otros=otros, tratado=nombre_tipo)
	if importante:
		mundo.avisar("diplomacia", texto, E.IMPORTANTE, "", "aviso_importante", "", faccion=culpable.nombre, otros=otros, tratado=nombre_tipo)


def _mantener_tratados(mundo: Mundo) -> None:
	"""Vencimientos, tributos, sanciones, investigación conjunta e integración de federaciones."""
	p = mundo.partida
	for faccion in p.facciones.values():
		faccion.banderas.pop("socios_investigacion", None)
	for identificador in sorted(p.tratados):
		tratado = p.tratados[identificador]
		if not tratado.vigente:
			continue
		partes = [i for i in tratado.partes if i in p.facciones and (p.facciones[i].viva or p.facciones[i].exiliada)]
		if len(partes) < (1 if tratado.tipo == "sanciones" else 2):
			_cerrar_tratado(mundo, tratado, "parte_desaparecida")
			continue
		if tratado.duracion > 0 and p.turno - tratado.inicio_turno >= tratado.duracion:
			_cerrar_tratado(mundo, tratado, "tratado_vencido")
			if p.jugador in tratado.partes:
				mundo.avisar("diplomacia", "Ha vencido un tratado: {tratado}.", E.NORMAL, "", "aviso_normal", "", tratado=TIPOS.get(tratado.tipo, (tratado.tipo,))[0])
			continue
		tributo = tratado.terminos.get("tributo")
		if isinstance(tributo, dict) and tributo.get("de") in p.facciones and tributo.get("a") in p.facciones:
			paga = p.facciones[tributo["de"]]
			cobra = p.facciones[tributo["a"]]
			if "cantidad" in tributo:
				debido = float(tributo["cantidad"])
			else:
				ingresos = sum(v for v in paga.ingresos_ultimo.values() if v > 0)
				debido = float(tributo.get("fraccion", 0.1)) * (ingresos if ingresos > 0 else max(0.0, paga.tesoro) * 0.1)
			pagado = min(max(0.0, paga.tesoro), max(0.0, debido))
			paga.tesoro -= pagado
			cobra.tesoro += pagado
			paga.gastos_ultimo["tributo"] = pagado
			cobra.ingresos_ultimo["tributo"] = pagado
			if debido > 1.0 and pagado < debido * 0.5:
				# No pagar el tributo es faltar a lo pactado.
				comun.recordar(mundo, cobra.id, paga.id, "tributo_impagado", -0.05)
		if tratado.tipo == "investigacion_conjunta":
			for parte in partes:
				p.facciones[parte].banderas["socios_investigacion"] = int(p.facciones[parte].banderas.get("socios_investigacion", 0)) + len(partes) - 1
			_compartir_ciencia(mundo, tratado, partes)
		if tratado.tipo == "federacion":
			tratado.terminos["integracion"] = comun.limitar(float(tratado.terminos.get("integracion", 0.0)) + _aj(mundo, "integracion_federacion_por_turno", 0.01))


def _compartir_ciencia(mundo: Mundo, tratado: E.Tratado, partes: list[str]) -> None:
	"""Cada cierto tiempo, cada socio aprende de otro una tecnología que le falta."""
	p = mundo.partida
	if (p.turno - tratado.inicio_turno) % 8 != 7:
		return
	for receptor in partes:
		for emisor in partes:
			if emisor == receptor:
				continue
			conocidas = sorted(t for t in p.facciones[emisor].tecnologias if mundo.tiene_tec(p.facciones[emisor], t, E.TEC_CONOCIDA) and not mundo.tiene_tec(p.facciones[receptor], t, E.TEC_CONOCIDA))
			if conocidas:
				_transferir_tecnologia(mundo, emisor, receptor, mundo.azar.elegir(conocidas), "tratado")
				break


def _transferir_tecnologia(mundo: Mundo, de: str, a: str, tecnologia: str, origen: str) -> None:
	"""Entrega el conocimiento de una tecnología; producirla sigue costando a quien la recibe."""
	try:
		from . import tecnologia as modulo_tec
		modulo_tec.transferir(mundo, de, a, tecnologia, origen)
		return
	except (ImportError, AttributeError):
		log.debug("El sistema de tecnología no ofrece «transferir»; se aplica la regla mínima", exc_info=True)
	except Exception:
		log.exception("Fallo al transferir la tecnología %s", tecnologia)
		return
	receptor = mundo.partida.facciones[a]
	if not mundo.tiene_tec(receptor, tecnologia, E.TEC_CONOCIDA):
		receptor.tecnologias[tecnologia] = E.EstadoTec(E.TEC_CONOCIDA, 0.0, 0.0, origen)


# --- Cestas y propuestas -----------------------------------------------------------

def _valor_cesta(mundo: Mundo, quien: E.Faccion, cesta: dict[str, Any], recibe: bool) -> tuple[float, list[tuple[str, float]]]:
	"""Lo que vale una cesta para ``quien``, según la reciba o la entregue."""
	p = mundo.partida
	referencia = _referencia(mundo, quien)
	signo = 1.0 if recibe else -1.0
	razones: list[tuple[str, float]] = []
	total = 0.0
	dinero = float(cesta.get("tesoro", 0.0) or 0.0)
	if dinero:
		valor = signo * dinero / referencia
		total += valor
		razones.append(("Dinero que recibe" if recibe else "Dinero que entrega", valor))
	recursos = cesta.get("recursos") or {}
	if recursos:
		carencias: dict[str, float] = {}
		for asentamiento in p.asentamientos_de(quien.id):
			for recurso, falta in asentamiento.carencias.items():
				carencias[recurso] = carencias.get(recurso, 0.0) + falta
		valor = 0.0
		for recurso in sorted(recursos):
			base = float(mundo.contenido.de("recursos").get(recurso, {}).get("valor_base", 1.0))
			urgencia = 2.0 if carencias.get(recurso, 0.0) > 0 else 1.0
			valor += float(recursos[recurso]) * base * urgencia
		valor = signo * valor / referencia
		total += valor
		razones.append(("Recursos que recibe" if recibe else "Recursos que entrega", valor))
	tecnologias = cesta.get("tecnologias") or []
	if tecnologias:
		coste = sum(float(mundo.contenido.de("tecnologias").get(t, {}).get("coste", 100.0)) for t in tecnologias)
		# Dar conocimiento no lo quita, pero iguala al rival: por eso entregarlo cuesta menos que lo que vale recibirlo.
		valor = signo * coste * (0.5 if recibe else 0.25) / referencia * (0.5 + float(_pesos(mundo, quien).get("ciencia", 0.5)))
		total += valor
		razones.append(("Conocimiento que recibe" if recibe else "Conocimiento que comparte", valor))
	if cesta.get("mapas"):
		valor = signo * (0.06 if recibe else 0.03)
		total += valor
		razones.append(("Mapas", valor))
	lugares = [i for i in (cesta.get("asentamientos") or []) if i in p.asentamientos]
	if lugares:
		valor = signo * sum(0.6 if recibe else 2.5 for _ in lugares)
		total += valor
		razones.append(("Asentamientos que recibe" if recibe else "Asentamientos que entrega", valor))
	tributo = float(cesta.get("tributo", 0.0) or 0.0)
	if tributo:
		valor = signo * tributo * 10.0 / referencia
		total += valor
		razones.append(("Tributo periódico", valor))
	return total, razones


def _valor_tratado(mundo: Mundo, quien: E.Faccion, otro: E.Faccion, tipo: str, terminos: dict[str, Any]) -> list[tuple[str, float]]:
	"""Lo que vale el tratado en sí para ``quien``: su interés real, no una tabla fija."""
	p = mundo.partida
	pesos = _pesos(mundo, quien)
	rel = comun.relacion(mundo, quien.id, otro.id)
	peso = lambda clave, de_serie=0.5: float(pesos.get(clave, de_serie))  # noqa: E731
	terceros = max((r.amenaza for i, r in quien.relaciones.items() if i != otro.id and r.contacto), default=0.0)
	tiene_carencias = any(a.carencias for a in p.asentamientos_de(quien.id))
	razones: list[tuple[str, float]] = []
	if tipo == "comercio":
		razones.append(("Interés por comerciar", 0.1 + 0.3 * peso("comercio") - 0.35 * peso("aislamiento", 0.0)))
		if tiene_carencias:
			razones.append(("Le faltan recursos que podría importar", 0.15))
	elif tipo == "fronteras":
		razones.append(("Fronteras claras evitan roces", 0.1 + 0.1 * (1.0 - peso("agresividad", 0.3))))
	elif tipo == "no_agresion":
		razones.append(("Seguridad frente a quien firma", 0.05 + 0.6 * rel.amenaza))
		razones.append(("Renuncia a atacar", -0.25 * peso("agresividad", 0.3)))
	elif tipo == "pacto_defensivo":
		razones.append(("Protección frente a terceros", -0.05 + 0.6 * terceros))
		razones.append(("Compromiso de defender a otro", -0.1 * (1.0 - peso("lealtad"))))
	elif tipo == "alianza":
		razones.append(("Protección frente a terceros", -0.1 + 0.6 * terceros))
		razones.append(("Vocación de alianzas", 0.25 * peso("diplomacia") - 0.3 * peso("aislamiento", 0.0)))
	elif tipo == "investigacion_conjunta":
		razones.append(("Interés por la ciencia compartida", 0.05 + 0.35 * peso("ciencia")))
	elif tipo == "arbitraje":
		razones.append(("Resolver disputas sin guerra", 0.05 + 0.2 * peso("diplomacia") - 0.15 * peso("agresividad", 0.3)))
	elif tipo == "acceso_militar":
		razones.append(("Dejar pasar tropas ajenas", -0.1 - 0.5 * rel.amenaza + 0.2 * rel.opinion))
	elif tipo in ("federacion", "unificacion"):
		razones.append(("Ceder soberanía a instituciones comunes", -0.45 + 0.5 * peso("diplomacia") - 0.5 * peso("aislamiento", 0.0)))
		razones.append(("Afinidad con el socio", 0.5 * rel.opinion))
		if tipo == "unificacion":
			razones.append(("Perder la independencia", -0.3 + 0.4 * rel.confianza))
	elif tipo == "reunificacion":
		razones.append(("Volver a ser un solo pueblo", -0.4 + rel.opinion + 0.5 * rel.confianza))
		if quien.estabilidad < 0.4:
			razones.append(("Su propia inestabilidad", 0.3))
	elif tipo == "sanciones":
		objetivo = str(terminos.get("objetivo", ""))
		opinion_objetivo = quien.relaciones[objetivo].opinion if objetivo in quien.relaciones else 0.0
		razones.append(("Lo que opina del sancionado", -0.1 - 0.6 * opinion_objetivo))
		if comun.tratado_vigente(mundo, quien.id, objetivo, "comercio"):
			razones.append(("Perdería su comercio con el sancionado", -0.3 * (0.5 + peso("comercio"))))
	elif tipo == "vasallaje":
		if terminos.get("vasallo") == quien.id:
			razones.append(("Perder la independencia", -1.0))
			razones.append(("Miedo a quien lo exige", 1.4 * rel.amenaza))
		else:
			razones.append(("Ganar un vasallo", 0.5))
	elif tipo == "paz":
		guerra = conflictos.conflicto_entre(mundo, quien.id, otro.id)
		if guerra is not None:
			marcha = conflictos.puntuacion_guerra(mundo, guerra)
			if conflictos.bando_de(guerra, quien.id) == "defensor":
				marcha = -marcha
			razones.append(("Cansancio de guerra", 1.5 * guerra.cansancio.get(quien.id, 0.0)))
			razones.append(("Marcha de la guerra", -0.8 * marcha))
			razones.append(("Belicosidad", -0.25 * peso("agresividad", 0.3)))
			razones.append(("Deseo general de paz", 0.1))
			if guerra.agresor == quien.id and p.turno - guerra.inicio_turno < 8 and not guerra.ocupados:
				razones.append(("La guerra acaba de empezar", -0.8))
			if not p.asentamientos_de(quien.id):
				razones.append(("Ya no tiene territorio que defender", 0.8))
	return [(texto, valor) for texto, valor in razones if abs(valor) > 0.001]


def valora(mundo: Mundo, quien: str, propuesta: E.Propuesta) -> tuple[float, list[tuple[str, float]]]:
	"""Utilidad de una propuesta para una de sus dos partes, con las razones que la componen.

	Solo usa lo que ``quien`` sabe: su propio estado, su relación con el otro y la propuesta.
	"""
	p = mundo.partida
	yo = p.facciones[quien]
	es_destinatario = quien == propuesta.para
	otro = p.facciones[propuesta.de if es_destinatario else propuesta.para]
	rel = comun.relacion(mundo, quien, otro.id)
	recibe = propuesta.ofrece if es_destinatario else propuesta.pide
	entrega = propuesta.pide if es_destinatario else propuesta.ofrece
	terminos = propuesta.ofrece.get("terminos", {}) if isinstance(propuesta.ofrece.get("terminos"), dict) else {}
	razones: list[tuple[str, float]] = []
	_total, parte = _valor_cesta(mundo, yo, recibe, True)
	razones.extend(parte)
	_total, parte = _valor_cesta(mundo, yo, entrega, False)
	razones.extend(parte)
	razones.extend(_valor_tratado(mundo, yo, otro, propuesta.tipo, terminos))
	nivel, confianza_minima = TIPOS.get(propuesta.tipo, ("", 0, 0.0, 0))[1:3]
	minimo = 0.0 if nivel == 0 else _aj(mundo, "traduccion_minima_tratos", 0.25) if nivel == 1 else _aj(mundo, "traduccion_minima_alianzas", 0.6)
	if propuesta.tipo == "intercambio":
		minimo = _aj(mundo, "traduccion_minima_tratos", 0.25) * 0.5
	if rel.traduccion + 1e-9 < minimo:
		razones.append(("No se entienden lo bastante para un acuerdo así", -5.0))
	if propuesta.tipo == "paz" and rel.en_guerra:
		guerra = conflictos.conflicto_entre(mundo, quien, otro.id)
		suyos = [i for i in (recibe.get("asentamientos") or []) if guerra is not None and i in guerra.ocupados and i in p.asentamientos and p.asentamientos[i].faccion == quien]
		if suyos:
			razones.append(("Conserva lo que ya ha conquistado", 0.5 + 0.2 * len(suyos)))
	if propuesta.tipo not in ("paz", "intercambio"):
		razones.append(("Opinión sobre quien propone", 0.3 * rel.opinion))
	if rel.confianza < confianza_minima:
		razones.append(("No confía lo suficiente", -1.5 * (confianza_minima - rel.confianza)))
	traiciones = sum(-_valor_recuerdo(mundo, r) for r in rel.memoria if r.get("tipo") in _RECUERDOS_LARGOS)
	if traiciones > 0.01 and propuesta.tipo != "intercambio":
		razones.append(("Recuerda promesas rotas", -0.8 * traiciones))
	if rel.en_guerra and propuesta.tipo != "paz":
		razones.append(("Están en guerra", -3.0))
	razones = [(texto, valor) for texto, valor in razones if abs(valor) > 0.001]
	return sum(valor for _t, valor in razones), razones


def _puede_entregar(mundo: Mundo, faccion: E.Faccion, cesta: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
	"""Motivo por el que una facción no puede entregar una cesta, o ``None`` si puede."""
	p = mundo.partida
	dinero = float(cesta.get("tesoro", 0.0) or 0.0)
	if dinero < 0 or float(cesta.get("tributo", 0.0) or 0.0) < 0:
		return "Las cantidades no pueden ser negativas.", {}
	if dinero > faccion.tesoro + 1e-9:
		return "{faccion} no tiene {cantidad} en su tesoro.", {"faccion": faccion.nombre, "cantidad": round(dinero)}
	recursos = cesta.get("recursos") or {}
	if recursos:
		capital = comun.capital_de(mundo, faccion)
		if capital is None:
			return "{faccion} no tiene capital desde la que enviar recursos.", {"faccion": faccion.nombre}
		faltas = comun.falta_para(capital.inventario, {r: float(c) for r, c in recursos.items()})
		if any(float(c) < 0 for c in recursos.values()):
			return "Las cantidades no pueden ser negativas.", {}
		if faltas:
			recurso, falta = sorted(faltas.items())[0]
			nombre = mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)
			return "A {faccion} le faltan {cantidad} de {recurso} en su capital.", {"faccion": faccion.nombre, "cantidad": round(falta, 1), "recurso": nombre}
	for tecnologia in cesta.get("tecnologias") or []:
		if not mundo.tiene_tec(faccion, tecnologia, E.TEC_CONOCIDA):
			nombre = mundo.contenido.de("tecnologias").get(tecnologia, {}).get("nombre", tecnologia)
			return "{faccion} no conoce la tecnología {tec}.", {"faccion": faccion.nombre, "tec": nombre}
	for lugar in cesta.get("asentamientos") or []:
		asentamiento = p.asentamientos.get(lugar)
		if asentamiento is None or asentamiento.faccion != faccion.id:
			return "{faccion} no controla ese asentamiento.", {"faccion": faccion.nombre}
	return None


def _entregar(mundo: Mundo, de: E.Faccion, a: E.Faccion, cesta: dict[str, Any]) -> None:
	"""Mueve de verdad lo pactado: nada se crea ni se pierde."""
	p = mundo.partida
	dinero = float(cesta.get("tesoro", 0.0) or 0.0)
	if dinero > 0:
		de.tesoro -= dinero
		a.tesoro += dinero
	recursos = cesta.get("recursos") or {}
	origen = comun.capital_de(mundo, de)
	destino = comun.capital_de(mundo, a)
	if recursos and origen is not None and destino is not None:
		for recurso in sorted(recursos):
			movido = comun.sacar(origen.inventario, recurso, float(recursos[recurso]))
			comun.meter(destino.inventario, recurso, movido)
			comun.apuntar_flujo(origen, recurso, "exportado", movido)
			comun.apuntar_flujo(destino, recurso, "importado", movido)
	for tecnologia in cesta.get("tecnologias") or []:
		_transferir_tecnologia(mundo, de.id, a.id, tecnologia, "tratado")
	if cesta.get("mapas"):
		for identificador, nivel in de.conocido.items():
			a.conocido[identificador] = max(a.conocido.get(identificador, 0), min(nivel, 2))
	for lugar in cesta.get("asentamientos") or []:
		asentamiento = p.asentamientos.get(lugar)
		if asentamiento is not None and asentamiento.faccion == de.id:
			conflictos._cambiar_dueno(mundo, asentamiento, a, "{lugar} pasa a {faccion} por un acuerdo.")


def _aceptar(mundo: Mundo, propuesta: E.Propuesta) -> Resultado:
	"""Ejecuta una propuesta aceptada: entregas, tratado y recuerdos."""
	p = mundo.partida
	de = p.facciones[propuesta.de]
	para = p.facciones[propuesta.para]
	for quien, cesta in ((de, propuesta.ofrece), (para, propuesta.pide)):
		impedimento = _puede_entregar(mundo, quien, cesta)
		if impedimento is not None:
			propuesta.estado = "rechazada"
			propuesta.motivo = impedimento[0]
			return mal(impedimento[0], **impedimento[1])
	terminos = dict(propuesta.ofrece.get("terminos", {})) if isinstance(propuesta.ofrece.get("terminos"), dict) else {}
	terminos["origen"] = propuesta.id
	duracion = int(terminos.pop("duracion", TIPOS.get(propuesta.tipo, ("", 0, 0.0, 0))[3]))
	if propuesta.tipo == "paz":
		guerra = conflictos.conflicto_entre(mundo, de.id, para.id)
		if guerra is not None:
			ceder = list(propuesta.ofrece.get("asentamientos") or []) + list(propuesta.pide.get("asentamientos") or [])
			# Lo ya ocupado que se cede no vuelve; lo demás se devuelve al firmar.
			ocupados_cedidos = [i for i in ceder if i in guerra.ocupados]
			conflictos.terminar_guerra(mundo, guerra, "paz_negociada", ocupados_cedidos)
	_entregar(mundo, de, para, propuesta.ofrece)
	_entregar(mundo, para, de, propuesta.pide)
	for paga, cobra, cesta in ((de, para, propuesta.ofrece), (para, de, propuesta.pide)):
		if float(cesta.get("tributo", 0.0) or 0.0) > 0:
			terminos["tributo"] = {"de": paga.id, "a": cobra.id, "cantidad": float(cesta["tributo"])}
	propuesta.estado = "aceptada"
	for a, b in ((de, para), (para, de)):
		comun.recordar(mundo, a.id, b.id, "acuerdo", 0.08)
		comun.relacion(mundo, a.id, b.id).ultimo_trato_turno = p.turno
	if propuesta.tipo in ("reunificacion", "unificacion"):
		absorbente, absorbida = (de, para) if _tamano(mundo, de) >= _tamano(mundo, para) else (para, de)
		if para.es_jugador or de.es_jugador:
			# La facción del jugador nunca desaparece por un acuerdo: siempre es la que absorbe.
			absorbente, absorbida = (de, para) if de.es_jugador else (para, de)
		unificar(mundo, absorbente, absorbida)
	elif propuesta.tipo != "intercambio":
		if propuesta.tipo == "sanciones" and terminos.get("objetivo"):
			comun.recordar(mundo, str(terminos["objetivo"]), de.id, "sanciones", -0.2)
			comun.recordar(mundo, str(terminos["objetivo"]), para.id, "sanciones", -0.2)
		crear_tratado(mundo, propuesta.tipo, [de.id, para.id], duracion, terminos)
	return bien("{faccion} acepta la propuesta.", faccion=para.nombre)


def _tamano(mundo: Mundo, faccion: E.Faccion) -> float:
	"""Peso de una facción para decidir quién absorbe a quién."""
	return comun.poblacion_de(mundo, faccion.id)


def decidir_respuesta(mundo: Mundo, propuesta: E.Propuesta) -> tuple[str, list[tuple[str, float]], dict[str, Any] | None]:
	"""Respuesta de una facción de la IA a una propuesta: aceptar, rechazar o contraofertar."""
	p = mundo.partida
	utilidad, razones = valora(mundo, propuesta.para, propuesta)
	if utilidad >= _aj(mundo, "umbral_aceptar", 0.0):
		return "aceptar", razones, None
	margen = _aj(mundo, "margen_contraoferta", 0.35)
	insalvable = any(valor <= -3.0 for _t, valor in razones)
	if utilidad >= -margen and not propuesta.respuesta_a and not insalvable and propuesta.tipo != "vasallaje":
		para = p.facciones[propuesta.para]
		de = p.facciones[propuesta.de]
		compensacion = round((-utilidad + 0.05) * _referencia(mundo, para), 1)
		if compensacion <= de.tesoro - float(propuesta.ofrece.get("tesoro", 0.0) or 0.0):
			# La contraoferta invierte los papeles: quien responde ofrece lo que se le pedía y pide lo ofrecido más una compensación.
			ofrece = {k: copy.deepcopy(v) for k, v in propuesta.pide.items()}
			pide = {k: copy.deepcopy(v) for k, v in propuesta.ofrece.items() if k != "terminos"}
			pide["tesoro"] = float(pide.get("tesoro", 0.0) or 0.0) + compensacion
			if isinstance(propuesta.ofrece.get("terminos"), dict):
				ofrece["terminos"] = copy.deepcopy(propuesta.ofrece["terminos"])
			return "contraoferta", razones, {"ofrece": ofrece, "pide": pide}
	return "rechazar", razones, None


def _nueva_propuesta(mundo: Mundo, de: str, para: str, tipo: str, ofrece: dict[str, Any], pide: dict[str, Any], respuesta_a: str = "") -> E.Propuesta:
	"""Crea y registra una propuesta pendiente."""
	p = mundo.partida
	propuesta = E.Propuesta(id=p.nuevo_id("pro"), de=de, para=para, tipo=tipo, ofrece=copy.deepcopy(ofrece), pide=copy.deepcopy(pide), turno=p.turno, respuesta_a=respuesta_a)
	p.propuestas[propuesta.id] = propuesta
	return propuesta


def responder(mundo: Mundo, propuesta: E.Propuesta, respuesta: str, contra: dict[str, Any] | None = None, razones: list[tuple[str, float]] | None = None) -> Resultado:
	"""Aplica la respuesta a una propuesta pendiente."""
	p = mundo.partida
	if propuesta.estado != "pendiente":
		return mal("Esa propuesta ya no está pendiente.")
	de = p.facciones[propuesta.de]
	para = p.facciones[propuesta.para]
	if razones:
		peor = min(razones, key=lambda r: r[1])
		mejor = max(razones, key=lambda r: r[1])
		propuesta.motivo = mejor[0] if respuesta == "aceptar" else peor[0]
	if respuesta == "aceptar":
		resultado = _aceptar(mundo, propuesta)
	elif respuesta == "contraoferta" and contra is not None:
		propuesta.estado = "contraoferta"
		nueva = _nueva_propuesta(mundo, para.id, de.id, propuesta.tipo, contra.get("ofrece", {}), contra.get("pide", {}), propuesta.id)
		resultado = bien("{faccion} responde con una contraoferta.", faccion=para.nombre)
		resultado.datos["contraoferta"] = nueva.id
		if not de.es_jugador:
			# Entre IA la contraoferta se resuelve en el acto: una sola ronda, sin regateos eternos.
			decision, motivos, _ = decidir_respuesta(mundo, nueva)
			responder(mundo, nueva, "aceptar" if decision == "aceptar" else "rechazar", None, motivos)
		else:
			mundo.avisar("diplomacia", "{faccion} te hace una contraoferta. Está en las propuestas pendientes.", E.IMPORTANTE, "", "aviso_importante", "", faccion=para.nombre)
	else:
		propuesta.estado = "rechazada"
		comun.recordar(mundo, de.id, para.id, "rechazo", -0.02)
		resultado = mal("{faccion} rechaza la propuesta. Motivo principal: {motivo}", faccion=para.nombre, motivo=propuesta.motivo or "no le conviene")
	resultado.datos["propuesta"] = propuesta.id
	resultado.datos["estado"] = propuesta.estado
	resultado.datos["razones"] = list(razones or [])
	if de.es_jugador and respuesta != "contraoferta" and not para.es_jugador:
		texto = "{faccion} acepta tu propuesta." if propuesta.estado == "aceptada" else "{faccion} rechaza tu propuesta."
		mundo.avisar("diplomacia", texto, E.NORMAL, "", "tratado" if propuesta.estado == "aceptada" else "aviso_normal", "", faccion=para.nombre)
	return resultado


def _resolver_propuestas(mundo: Mundo) -> None:
	"""Las IA contestan lo que tengan pendiente y lo viejo caduca."""
	p = mundo.partida
	caducidad = int(_aj(mundo, "turnos_caducidad_propuesta", 4))
	for identificador in sorted(p.propuestas):
		propuesta = p.propuestas[identificador]
		if propuesta.estado != "pendiente":
			continue
		if propuesta.de not in p.facciones or propuesta.para not in p.facciones or not p.facciones[propuesta.de].viva and not p.facciones[propuesta.de].exiliada:
			propuesta.estado = "caducada"
			continue
		if not p.facciones[propuesta.para].es_jugador:
			decision, razones, contra = decidir_respuesta(mundo, propuesta)
			responder(mundo, propuesta, decision, contra, razones)
		elif p.turno - propuesta.turno >= caducidad:
			propuesta.estado = "caducada"
	# Se conserva lo reciente y lo pendiente; el resto ya está en la cronología.
	viejas = [i for i, pr in p.propuestas.items() if pr.estado != "pendiente" and p.turno - pr.turno > 40]
	for identificador in viejas:
		del p.propuestas[identificador]


# --- Unificación y secesión -------------------------------------------------------

def unificar(mundo: Mundo, absorbente: E.Faccion, absorbida: E.Faccion) -> None:
	"""Funde dos facciones en una. Todo lo de la absorbida pasa a la absorbente; nada se duplica."""
	p = mundo.partida
	for coleccion in (p.asentamientos, p.rutas, p.disenos, p.naves, p.misiones, p.ejercitos, p.megaproyectos, p.crisis, p.dominios):
		for entidad in coleccion.values():
			if getattr(entidad, "faccion", None) == absorbida.id:
				entidad.faccion = absorbente.id
	absorbente.tesoro += absorbida.tesoro
	absorbente.deuda += absorbida.deuda
	absorbida.tesoro = 0.0
	absorbida.deuda = 0.0
	for tecnologia, situacion in absorbida.tecnologias.items():
		propia = absorbente.tecnologias.get(tecnologia)
		if propia is None or E.ORDEN_TEC.index(situacion.estado) > E.ORDEN_TEC.index(propia.estado):
			absorbente.tecnologias[tecnologia] = copy.deepcopy(situacion)
	for identificador, nivel in absorbida.conocido.items():
		absorbente.conocido[identificador] = max(absorbente.conocido.get(identificador, 0), nivel)
	for tratado in p.tratados.values():
		if tratado.vigente and absorbida.id in tratado.partes:
			_cerrar_tratado(mundo, tratado, "unificacion")
	for guerra in p.conflictos.values():
		if guerra.fin_turno < 0 and absorbida.id in (guerra.agresor, guerra.defensor):
			conflictos.terminar_guerra(mundo, guerra, "unificacion")
	absorbida.viva = False
	absorbida.exiliada = False
	absorbida.capital = ""
	absorbida.banderas["unificada_en"] = absorbente.id
	mundo.contar("politica", "{a} y {b} se unen en un solo estado: {a}.", absorbente.id, "", E.IMPORTANTE, "diplomacia", "tratado", a=absorbente.nombre, b=absorbida.nombre)


def secesion(mundo: Mundo, faccion: E.Faccion, asentamientos: list[str], pacifica: bool = True) -> E.Faccion | None:
	"""Separa unos asentamientos en una facción nueva que hereda saber, leyes y parte del tesoro.

	Devuelve ``None`` si no se puede (asentamientos ajenos o no quedaría nada a la original).
	Otros sistemas pueden llamarla (protestas, guerras civiles); aquí solo está la mecánica.
	"""
	p = mundo.partida
	propios = p.asentamientos_de(faccion.id)
	rebeldes = [a for a in propios if a.id in set(asentamientos)]
	if not rebeldes or len(rebeldes) >= len(propios):
		return None
	perfiles = sorted(mundo.contenido.de("perfiles_ia"))
	perfil = derivar(p.semilla, "perfil", faccion.id, p.turno).elegir(perfiles) if perfiles else ""
	nueva = comun.crear_faccion(mundo, linaje=faccion.linaje, era=faccion.era, perfil_ia=perfil, origen=faccion.id)
	nueva.cultura = faccion.cultura
	nueva.era_maxima = faccion.era_maxima
	nueva.gobierno = faccion.gobierno
	nueva.leyes = list(faccion.leyes)
	nueva.tecnologias = copy.deepcopy(faccion.tecnologias)
	nueva.conocido = dict(faccion.conocido)
	nueva.grupos = copy.deepcopy(faccion.grupos)
	nueva.impuestos = faccion.impuestos
	total = max(1.0, comun.poblacion_de(mundo, faccion.id))
	parte = sum(a.cohortes.total() for a in rebeldes) / total
	traspaso = max(0.0, faccion.tesoro) * parte
	faccion.tesoro -= traspaso
	nueva.tesoro = traspaso
	for asentamiento in rebeldes:
		asentamiento.faccion = nueva.id
		asentamiento.gobernador = ""
		asentamiento.sector = ""
		asentamiento.descontento *= 0.5
	nueva.capital = max(rebeldes, key=lambda a: (a.cohortes.total(), a.id)).id
	for ruta in p.rutas.values():
		origen = p.asentamientos.get(ruta.origen)
		if ruta.faccion == faccion.id and origen is not None and origen.faccion == nueva.id:
			ruta.faccion = nueva.id
	comun.capital_de(mundo, faccion)
	for a, b in ((faccion.id, nueva.id), (nueva.id, faccion.id)):
		rel = comun.relacion(mundo, a, b)
		rel.contacto = True
		rel.traduccion = 1.0
	for otra, rel in faccion.relaciones.items():
		if otra != nueva.id and rel.contacto and otra in p.facciones:
			for a, b in ((nueva.id, otra), (otra, nueva.id)):
				heredada = comun.relacion(mundo, a, b)
				heredada.contacto = True
				heredada.traduccion = max(heredada.traduccion, rel.traduccion)
	if pacifica:
		comun.recordar(mundo, nueva.id, faccion.id, "independencia_pactada", 0.2)
		crear_tratado(mundo, "no_agresion", [faccion.id, nueva.id], 30, {})
	else:
		comun.recordar(mundo, faccion.id, nueva.id, "rebelion", -0.5)
		comun.recordar(mundo, nueva.id, faccion.id, "opresion", -0.4)
	faccion.legitimidad = comun.limitar(faccion.legitimidad - 0.05)
	mundo.contar("secesion", "{lugares} se separan de {faccion} y forman {nueva}.", faccion.id, nueva.capital, E.CRITICO if faccion.es_jugador else E.IMPORTANTE, "politica", "aviso_critico",
		lugares=", ".join(a.nombre for a in rebeldes), faccion=faccion.nombre, nueva=nueva.nombre)
	return nueva


def _secesiones(mundo: Mundo) -> None:
	"""Asentamientos muy descontentos y autónomos de un estado inestable se independizan."""
	p = mundo.partida
	# La decisión de romper un estado la toma un solo sistema, Política, que mira estabilidad, grupos y
	# descontento a la vez; este sistema solo ejecuta. El disparador propio queda para mods que quiten Política.
	if not mundo.ajuste("diplomacia", "disparador_propio", False):
		return
	for faccion in comun.facciones_vivas(mundo):
		if faccion.estabilidad >= _aj(mundo, "umbral_secesion_estabilidad", 0.25) or faccion.banderas.get("secesion_turno", -999) > p.turno - 30:
			continue
		propios = p.asentamientos_de(faccion.id)
		if len(propios) < 3:
			continue
		umbral = _aj(mundo, "umbral_secesion_descontento", 0.85)
		candidatos = [a.id for a in propios if a.id != faccion.capital and a.descontento >= umbral and a.autonomia >= 0.6]
		if candidatos and secesion(mundo, faccion, candidatos[: max(1, len(propios) // 2)], pacifica=True) is not None:
			faccion.banderas["secesion_turno"] = p.turno


# --- Guerra y paz ----------------------------------------------------------------

def casus_belli(mundo: Mundo, de: str, contra: str) -> list[str]:
	"""Motivos de guerra que los demás considerarían legítimos."""
	p = mundo.partida
	yo = p.facciones[de]
	rel = comun.relacion(mundo, de, contra)
	motivos: list[str] = []
	if any(r.get("tipo") in _RECUERDOS_LARGOS and _valor_recuerdo(mundo, r) < -0.05 for r in rel.memoria):
		motivos.append("promesa_rota")
	if memoria_total(mundo, de, contra) <= -0.3:
		motivos.append("agravios")
	if rel.amenaza > 0.6:
		motivos.append("amenaza")
	if any(a.cultura == yo.cultura for a in p.asentamientos_de(contra)) and yo.cultura != p.facciones[contra].cultura:
		motivos.append("liberacion")
	if any(original == de and p.asentamientos.get(lugar) is not None and p.asentamientos[lugar].faccion == contra for c in p.conflictos.values() for lugar, original in c.ocupados.items()):
		motivos.append("recuperar_territorio")
	for aliado in _aliados(mundo, de, ("alianza", "pacto_defensivo", "federacion")):
		if comun.en_guerra(mundo, aliado, contra):
			motivos.append("defensa_de_aliado")
			break
	return motivos


def _aliados(mundo: Mundo, faccion: str, tipos: tuple[str, ...]) -> list[str]:
	"""Facciones ligadas a esta por tratados de los tipos dados, en orden estable."""
	aliados: set[str] = set()
	for tratado in mundo.partida.tratados.values():
		if tratado.vigente and tratado.tipo in tipos and faccion in tratado.partes:
			aliados.update(i for i in tratado.partes if i != faccion)
		if tratado.vigente and tratado.tipo == "vasallaje" and "vasallaje" in tipos and tratado.terminos.get("vasallo") == faccion:
			aliados.update(i for i in tratado.partes if i != faccion)
	return sorted(a for a in aliados if a in mundo.partida.facciones and mundo.partida.facciones[a].viva)


def declarar_guerra(mundo: Mundo, agresor: E.Faccion, defensor: E.Faccion, objetivo: str = "conquista") -> E.Conflicto:
	"""Declara una guerra: rompe lo firmado, cobra la reputación y llama a los aliados."""
	p = mundo.partida
	motivos = casus_belli(mundo, agresor.id, defensor.id)
	for tratado in list(p.tratados.values()):
		if tratado.vigente and tratado.tipo in _INCOMPATIBLES_CON_GUERRA and agresor.id in tratado.partes and defensor.id in tratado.partes:
			romper(mundo, tratado, agresor.id, True)
	if motivos:
		agresor.reputacion = comun.limitar(agresor.reputacion - 0.05, -1.0, 1.0)
	else:
		agresor.reputacion = comun.limitar(agresor.reputacion - _aj(mundo, "coste_reputacion_guerra_sin_motivo", 0.3), -1.0, 1.0)
		for testigo in comun.facciones_vivas(mundo):
			rel = testigo.relaciones.get(agresor.id)
			if testigo.id not in (agresor.id, defensor.id) and rel is not None and rel.contacto:
				comun.recordar(mundo, testigo.id, agresor.id, "guerra_sin_motivo", -0.1)
	comun.recordar(mundo, defensor.id, agresor.id, "guerra_declarada", -0.6)
	aliados_defensor: list[str] = []
	for aliado in _aliados(mundo, defensor.id, ("alianza", "pacto_defensivo", "federacion", "vasallaje")):
		if aliado == agresor.id:
			continue
		fa = p.facciones[aliado]
		if fa.es_jugador or float(_pesos(mundo, fa).get("lealtad", 0.5)) >= 0.5:
			aliados_defensor.append(aliado)
			comun.recordar(mundo, defensor.id, aliado, "acudio_en_su_defensa", 0.3)
		else:
			# Un aliado desleal no acude: es él quien rompe la alianza, con todas sus consecuencias.
			for tratado in _tratados_entre(mundo, aliado, defensor.id):
				if tratado.tipo in ("alianza", "pacto_defensivo"):
					romper(mundo, tratado, aliado)
	aliados_agresor: list[str] = []
	for aliado in _aliados(mundo, agresor.id, ("alianza",)):
		fa = p.facciones[aliado]
		pesos = _pesos(mundo, fa)
		if aliado != defensor.id and aliado not in aliados_defensor and not fa.es_jugador and float(pesos.get("lealtad", 0.5)) >= 0.5 and float(pesos.get("agresividad", 0.3)) >= 0.3:
			aliados_agresor.append(aliado)
	return conflictos.iniciar_guerra(mundo, agresor.id, defensor.id, objetivo, False, aliados_agresor, aliados_defensor)


# --- Turno ----------------------------------------------------------------------

def turno(mundo: Mundo) -> None:
	"""Avanza la diplomacia: contactos, relaciones, tratados, propuestas, secesiones y reputación."""
	p = mundo.partida
	_detectar_contactos(mundo)
	_mantener_tratados(mundo)
	vivas = comun.facciones_vivas(mundo)
	for yo in vivas:
		for otro in vivas:
			if yo.id == otro.id:
				continue
			rel = yo.relaciones.get(otro.id)
			if rel is not None and rel.contacto:
				_actualizar_relacion(mundo, yo, otro)
	_resolver_propuestas(mundo)
	_secesiones(mundo)
	decaimiento = _aj(mundo, "decaimiento_reputacion", 0.98)
	for faccion in p.facciones.values():
		faccion.reputacion *= decaimiento
		faccion.puntuacion["influencia"] = influencia_global(mundo, faccion.id) if faccion.viva else 0.0


# --- Órdenes ----------------------------------------------------------------------

def _pareja(mundo: Mundo, orden: dict[str, Any], clave: str) -> tuple[E.Faccion | None, E.Faccion | None, Resultado | None]:
	"""Facción que ordena y la otra, con el rechazo común si no se conocen."""
	p = mundo.partida
	yo = comun.dueno(orden, mundo)
	otro = p.facciones.get(str(orden.get(clave, "")))
	if yo is None or otro is None or yo.id == otro.id:
		return yo, otro, mal("Hay que indicar otra facción.")
	if not otro.viva and not otro.exiliada:
		return yo, otro, mal("{faccion} ya no existe.", faccion=otro.nombre)
	rel = yo.relaciones.get(otro.id)
	if rel is None or not rel.contacto:
		return yo, otro, mal("Todavía no has establecido contacto con esa civilización.")
	return yo, otro, None


def _proponer(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Hace una propuesta. Una IA contesta en el acto; el jugador, cuando quiera."""
	p = mundo.partida
	yo, otro, rechazo = _pareja(mundo, orden, "para")
	if rechazo is not None or yo is None or otro is None:
		return rechazo or mal("Hay que indicar otra facción.")
	tipo = str(orden.get("tratado") or orden.get("clase") or "")
	if tipo not in TIPOS and tipo != "intercambio":
		return mal("Clase de acuerdo desconocida: {tipo}.", tipo=tipo)
	ofrece = dict(orden.get("ofrece") or {})
	pide = dict(orden.get("pide") or {})
	rel = comun.relacion(mundo, yo.id, otro.id)
	nivel = TIPOS.get(tipo, ("", 1, 0.0, 0))[1]
	minimo = 0.0 if nivel == 0 else _aj(mundo, "traduccion_minima_tratos", 0.25) if nivel == 1 else _aj(mundo, "traduccion_minima_alianzas", 0.6)
	if tipo == "intercambio":
		minimo = _aj(mundo, "traduccion_minima_tratos", 0.25) * 0.5
	if rel.traduccion + 1e-9 < minimo:
		return mal("Aún no os entendéis lo bastante para un acuerdo así: la traducción está al {hay} por ciento y hace falta el {pide} por ciento.", hay=round(rel.traduccion * 100), pide=round(minimo * 100))
	if tipo == "paz" and not rel.en_guerra:
		return mal("No estás en guerra con {faccion}.", faccion=otro.nombre)
	if tipo != "paz" and rel.en_guerra:
		return mal("Estás en guerra con {faccion}: antes hay que firmar la paz.", faccion=otro.nombre)
	terminos = ofrece.get("terminos") if isinstance(ofrece.get("terminos"), dict) else {}
	if tipo == "sanciones" and terminos.get("objetivo") not in p.facciones:
		return mal("Hay que indicar contra quién son las sanciones.")
	if tipo == "vasallaje" and terminos.get("vasallo") not in (yo.id, otro.id):
		return mal("Hay que indicar quién sería el vasallo.")
	if tipo == "reunificacion" and yo.origen_faccion != otro.id and otro.origen_faccion != yo.id:
		return mal("La reunificación solo cabe entre un estado y el que se separó de él.")
	if tipo == "unificacion":
		federacion = comun.tratado_vigente(mundo, yo.id, otro.id, "federacion")
		if federacion is None or float(federacion.terminos.get("integracion", 0.0)) < 1.0:
			return mal("La unificación exige una federación plenamente integrada con {faccion}.", faccion=otro.nombre)
	if tipo not in ("intercambio", "paz", "sanciones", "tributo") and comun.tratado_vigente(mundo, yo.id, otro.id, tipo) is not None:
		return mal("Ya tienes ese tratado en vigor con {faccion}.", faccion=otro.nombre)
	impedimento = _puede_entregar(mundo, yo, ofrece)
	if impedimento is not None:
		return mal(impedimento[0], **impedimento[1])
	propuesta = _nueva_propuesta(mundo, yo.id, otro.id, tipo, ofrece, pide)
	if otro.es_jugador:
		mundo.avisar("diplomacia", "{faccion} te hace una propuesta: {tratado}. Está en las propuestas pendientes.", E.IMPORTANTE, "", "aviso_importante", "",
			faccion=yo.nombre, tratado=TIPOS.get(tipo, ("Intercambio",))[0])
		resultado = bien("Propuesta enviada a {faccion}.", faccion=otro.nombre)
		resultado.datos["propuesta"] = propuesta.id
		return resultado
	decision, razones, contra = decidir_respuesta(mundo, propuesta)
	return responder(mundo, propuesta, decision, contra, razones)


def _responder_propuesta(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Contesta una propuesta recibida: aceptar, rechazar o contraoferta."""
	yo = comun.dueno(orden, mundo)
	propuesta = mundo.partida.propuestas.get(str(orden.get("propuesta", "")))
	if yo is None or propuesta is None or propuesta.para != yo.id:
		return mal("Esa propuesta no es para ti.")
	respuesta = str(orden.get("respuesta", ""))
	if respuesta not in ("aceptar", "rechazar", "contraoferta"):
		return mal("La respuesta debe ser aceptar, rechazar o contraoferta.")
	contra = None
	if respuesta == "contraoferta":
		contra = {"ofrece": dict(orden.get("ofrece") or {}), "pide": dict(orden.get("pide") or {})}
		impedimento = _puede_entregar(mundo, yo, contra["ofrece"])
		if impedimento is not None:
			return mal(impedimento[0], **impedimento[1])
	if respuesta == "aceptar":
		resultado = responder(mundo, propuesta, "aceptar")
		if resultado.ok:
			return bien("Aceptas la propuesta de {faccion}.", faccion=mundo.partida.facciones[propuesta.de].nombre)
		return resultado
	resultado = responder(mundo, propuesta, respuesta, contra)
	if respuesta == "rechazar":
		return bien("Rechazas la propuesta de {faccion}.", faccion=mundo.partida.facciones[propuesta.de].nombre)
	return bien("Envías una contraoferta a {faccion}.", faccion=mundo.partida.facciones[propuesta.de].nombre)


def _romper_tratado(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Rompe un tratado propio. Queda registrado y tiene consecuencias."""
	yo = comun.dueno(orden, mundo)
	tratado = mundo.partida.tratados.get(str(orden.get("tratado", "")))
	if yo is None or tratado is None or not tratado.vigente or yo.id not in tratado.partes:
		return mal("No tienes ese tratado en vigor.")
	if tratado.tipo == "vasallaje" and tratado.terminos.get("vasallo") == yo.id:
		otro = next((i for i in tratado.partes if i != yo.id), "")
		comun.recordar(mundo, otro, yo.id, "vasallo_rebelde", -0.3)
	romper(mundo, tratado, yo.id)
	if tratado.tipo == "sanciones":
		return bien("Levantas las sanciones.")
	return bien("Rompes el tratado. Los demás lo recordarán: tu reputación baja a {reputacion}.", reputacion=round(yo.reputacion, 2))


def _declarar_guerra(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Declara la guerra a otra facción con un objetivo."""
	yo, otro, rechazo = _pareja(mundo, orden, "contra")
	if rechazo is not None or yo is None or otro is None:
		return rechazo or mal("Hay que indicar otra facción.")
	if comun.en_guerra(mundo, yo.id, otro.id):
		return mal("Ya estás en guerra con {faccion}.", faccion=otro.nombre)
	objetivo = str(orden.get("objetivo", "conquista"))
	if objetivo not in conflictos.OBJETIVOS:
		return mal("Objetivo de guerra desconocido: {objetivo}.", objetivo=objetivo)
	motivos = casus_belli(mundo, yo.id, otro.id)
	conflicto = declarar_guerra(mundo, yo, otro, objetivo)
	texto = "Declaras la guerra a {faccion}." if motivos else "Declaras la guerra a {faccion} sin un motivo que los demás acepten: tu reputación se resiente."
	resultado = bien(texto, faccion=otro.nombre)
	resultado.datos["conflicto"] = conflicto.id
	resultado.datos["casus_belli"] = motivos
	return resultado


def _proponer_paz(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Propone la paz, con o sin condiciones."""
	return _proponer(mundo, {**orden, "tratado": "paz", "para": orden.get("a") or orden.get("para")})


def _mejorar_relaciones(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Gesto diplomático: un regalo en dinero que el otro agradece, con rendimiento decreciente."""
	p = mundo.partida
	yo, otro, rechazo = _pareja(mundo, orden, "con")
	if rechazo is not None or yo is None or otro is None:
		return rechazo or mal("Hay que indicar otra facción.")
	try:
		gasto = float(orden.get("gasto", 0))
	except (TypeError, ValueError):
		return mal("El gasto debe ser un número.")
	if gasto <= 0:
		return mal("El gasto debe ser mayor que cero.")
	if gasto > yo.tesoro:
		return mal("No tienes {cantidad} en el tesoro: hay {hay}.", cantidad=round(gasto), hay=round(yo.tesoro))
	rel = comun.relacion(mundo, yo.id, otro.id)
	espera = int(_aj(mundo, "enfriamiento_mejorar", 3))
	if p.turno - rel.ultimo_trato_turno < espera and rel.ultimo_trato_turno >= 0:
		return mal("Acabas de tener un gesto con {faccion}; otro tan pronto no tendría efecto. Espera {turnos} turnos.", faccion=otro.nombre, turnos=espera - (p.turno - rel.ultimo_trato_turno))
	yo.tesoro -= gasto
	otro.tesoro += gasto
	efecto = min(0.15, 0.3 * gasto / _referencia(mundo, otro)) * mundo.factor(yo, "diplomacia")
	comun.recordar(mundo, otro.id, yo.id, "gesto_diplomatico", efecto)
	rel.ultimo_trato_turno = p.turno
	return bien("Envías un obsequio a {faccion}. Su opinión de ti mejora en {puntos} puntos.", faccion=otro.nombre, puntos=round(efecto * 100))


def _enviar_ayuda(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Envía recursos de tu capital a la de otra facción; lo agradece más si los necesitaba."""
	yo, otro, rechazo = _pareja(mundo, orden, "a")
	if rechazo is not None or yo is None or otro is None:
		return rechazo or mal("Hay que indicar otra facción.")
	recursos = {str(r): float(c) for r, c in (orden.get("recursos") or {}).items()}
	if not recursos or any(c <= 0 for c in recursos.values()):
		return mal("Hay que indicar qué recursos enviar, en cantidades mayores que cero.")
	impedimento = _puede_entregar(mundo, yo, {"recursos": recursos})
	if impedimento is not None:
		return mal(impedimento[0], **impedimento[1])
	if comun.capital_de(mundo, otro) is None:
		return mal("{faccion} no tiene dónde recibir la ayuda.", faccion=otro.nombre)
	valor, _razones = _valor_cesta(mundo, otro, {"recursos": recursos}, True)
	_entregar(mundo, yo, otro, {"recursos": recursos})
	efecto = min(0.3, 0.4 * valor)
	comun.recordar(mundo, otro.id, yo.id, "ayuda", efecto)
	yo.reputacion = comun.limitar(yo.reputacion + 0.02, -1.0, 1.0)
	mundo.hecho("ayuda", "{de} envía ayuda a {a}.", yo.id, "", E.NORMAL, de=yo.nombre, a=otro.nombre)
	return bien("La ayuda llega a {faccion}. Su opinión de ti mejora en {puntos} puntos.", faccion=otro.nombre, puntos=round(efecto * 100))


def _imponer_sanciones(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Corta el comercio con otra facción. Se levantan rompiendo el tratado de sanciones."""
	yo, otro, rechazo = _pareja(mundo, orden, "contra")
	if rechazo is not None or yo is None or otro is None:
		return rechazo or mal("Hay que indicar otra facción.")
	for tratado in mundo.partida.tratados.values():
		if tratado.vigente and tratado.tipo == "sanciones" and yo.id in tratado.partes and tratado.terminos.get("objetivo") == otro.id:
			return mal("Ya tienes sanciones en vigor contra {faccion}.", faccion=otro.nombre)
	comercio = comun.tratado_vigente(mundo, yo.id, otro.id, "comercio")
	if comercio is not None:
		romper(mundo, comercio, yo.id)
	crear_tratado(mundo, "sanciones", [yo.id], 0, {"objetivo": otro.id})
	comun.recordar(mundo, otro.id, yo.id, "sanciones", -0.2)
	return bien("Impones sanciones a {faccion}: se corta el comercio entre vosotros.", faccion=otro.nombre)


def _compartir_mapas(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Regala tu cartografía a otra facción."""
	yo, otro, rechazo = _pareja(mundo, orden, "con")
	if rechazo is not None or yo is None or otro is None:
		return rechazo or mal("Hay que indicar otra facción.")
	nuevos = sum(1 for i, nivel in yo.conocido.items() if otro.conocido.get(i, 0) < min(nivel, 2))
	if nuevos == 0:
		return mal("{faccion} ya conoce todo lo que tienes cartografiado.", faccion=otro.nombre)
	_entregar(mundo, yo, otro, {"mapas": True})
	comun.recordar(mundo, otro.id, yo.id, "mapas_compartidos", min(0.1, 0.01 * nuevos))
	return bien("Compartes tus mapas con {faccion}: {cantidad} lugares nuevos para ellos.", faccion=otro.nombre, cantidad=nuevos)


ORDENES = {
	"proponer": _proponer,
	"responder_propuesta": _responder_propuesta,
	"romper_tratado": _romper_tratado,
	"declarar_guerra": _declarar_guerra,
	"proponer_paz": _proponer_paz,
	"mejorar_relaciones": _mejorar_relaciones,
	"enviar_ayuda": _enviar_ayuda,
	"imponer_sanciones": _imponer_sanciones,
	"compartir_mapas": _compartir_mapas,
}


# --- Consultas ----------------------------------------------------------------------

def relaciones_de(mundo: Mundo, faccion: str) -> list[dict[str, Any]]:
	"""Tabla de relaciones con las civilizaciones conocidas."""
	p = mundo.partida
	yo = p.facciones.get(faccion)
	if yo is None:
		return []
	filas: list[dict[str, Any]] = []
	for otra in sorted(yo.relaciones):
		rel = yo.relaciones[otra]
		otro = p.facciones.get(otra)
		if otro is None or not rel.contacto:
			continue
		suya = otro.relaciones.get(faccion)
		filas.append({
			"id": otra, "nombre": otro.nombre, "viva": otro.viva, "exiliada": otro.exiliada, "era": otro.era, "traduccion": rel.traduccion,
			"mi_opinion": rel.opinion, "su_opinion": suya.opinion if suya else 0.0, "su_confianza": suya.confianza if suya else 0.0,
			"amenaza": rel.amenaza, "en_guerra": rel.en_guerra, "reputacion": otro.reputacion,
			"tratados": [TIPOS.get(t.tipo, (t.tipo,))[0] for t in _tratados_entre(mundo, faccion, otra)],
		})
	return filas


def tratados_de(mundo: Mundo, faccion: str, solo_vigentes: bool = True) -> list[dict[str, Any]]:
	"""Tratados de una facción, los más recientes primero."""
	p = mundo.partida
	filas: list[dict[str, Any]] = []
	for tratado in sorted(p.tratados.values(), key=lambda t: (-t.inicio_turno, t.id)):
		if faccion not in tratado.partes or (solo_vigentes and not tratado.vigente):
			continue
		filas.append({
			"id": tratado.id, "tipo": tratado.tipo, "nombre": TIPOS.get(tratado.tipo, (tratado.tipo,))[0],
			"con": [p.facciones[i].nombre for i in tratado.partes if i != faccion and i in p.facciones], "inicio_turno": tratado.inicio_turno,
			"turnos_restantes": max(0, tratado.duracion - (p.turno - tratado.inicio_turno)) if tratado.duracion > 0 else None,
			"vigente": tratado.vigente, "roto_por": p.facciones[tratado.roto_por].nombre if tratado.roto_por in p.facciones else "", "terminos": dict(tratado.terminos),
		})
	return filas


def propuestas_pendientes(mundo: Mundo, faccion: str) -> list[E.Propuesta]:
	"""Propuestas que esperan la respuesta de una facción."""
	return [pr for i, pr in sorted(mundo.partida.propuestas.items()) if pr.para == faccion and pr.estado == "pendiente"]


def que_aceptaria(mundo: Mundo, de: str, para: str) -> list[dict[str, Any]]:
	"""Pistas honestas: qué tratados aceptaría ``para`` si ``de`` se los propusiera sin nada a cambio."""
	p = mundo.partida
	if de not in p.facciones or para not in p.facciones:
		return []
	rel = p.facciones[de].relaciones.get(para)
	if rel is None or not rel.contacto:
		return []
	pistas: list[dict[str, Any]] = []
	for tipo, (nombre, _nivel, _confianza, _duracion) in TIPOS.items():
		if tipo in ("sanciones", "vasallaje", "tributo", "unificacion"):
			continue
		if (tipo == "paz") != rel.en_guerra:
			continue
		if tipo == "reunificacion" and p.facciones[de].origen_faccion != para and p.facciones[para].origen_faccion != de:
			continue
		if tipo != "paz" and comun.tratado_vigente(mundo, de, para, tipo) is not None:
			continue
		prueba = E.Propuesta(de=de, para=para, tipo=tipo)
		utilidad, razones = valora(mundo, para, prueba)
		pistas.append({"tipo": tipo, "nombre": nombre, "aceptaria": utilidad >= _aj(mundo, "umbral_aceptar", 0.0), "utilidad": utilidad, "razones": razones})
	return pistas


def influencia_global(mundo: Mundo, faccion: str) -> float:
	"""Influencia diplomática de 0 a 1: cuánto la aprecian y cuánto la siguen los demás."""
	p = mundo.partida
	yo = p.facciones.get(faccion)
	if yo is None:
		return 0.0
	otras = [f for f in comun.facciones_vivas(mundo) if f.id != faccion]
	if not otras:
		return 0.0
	total = 0.0
	for otra in otras:
		rel = otra.relaciones.get(faccion)
		if rel is None or not rel.contacto:
			continue
		total += 0.5 * max(0.0, rel.opinion) + 0.1 * min(4, len(_tratados_entre(mundo, faccion, otra.id)))
		vasallaje = comun.tratado_vigente(mundo, faccion, otra.id, "vasallaje")
		if vasallaje is not None and vasallaje.terminos.get("vasallo") == otra.id:
			total += 0.3
		if comun.tratado_vigente(mundo, faccion, otra.id, "federacion") is not None:
			total += 0.3
	return comun.limitar(total / len(otras) + 0.2 * yo.reputacion + mundo.mod(yo, "influencia"))
