"""Automatización: delegar en gobernadores y encargados sin perder el control.

El jugador crea **políticas** (``estado.Politica``) y las asigna. Cada política es
independiente y tiene un ámbito:

- ``asentamiento`` y ``sector``: un gobernador para los asentamientos que se le asignen.
- ``investigacion``, ``comercio``, ``logistica``, ``exploracion``, ``flotas`` y ``diplomacia``:
  un encargado para toda la civilización.

Cada política declara **objetivos** (``OBJETIVOS``), **permisos** revocables acción por acción
(``PERMISOS``), un **presupuesto** por turno, **prioridades** (por categoría, edificio, rama o
tecnología) y **excepciones** (identificadores que no toca nunca: asentamientos, edificios,
facciones, tipos de tratado).

Reglas explícitas:

1. Una automatización nunca hace nada para lo que no tenga permiso, ni gasta por encima de su
   presupuesto del turno, ni toca una excepción.
2. **La intervención manual prevalece.** Un gobernador no deshace ni cancela nada que el
   jugador haya ordenado a mano, y en el turno en que el jugador da una orden a mano sobre un
   asentamiento, su gobernador no actúa en él.
3. Todo lo que hace queda en ``Politica.historial`` con su motivo, y ``prever`` enseña lo que
   haría **sin ejecutarlo**, incluidas las acciones bloqueadas y por qué lo están.

El coste de una acción se mide como el valor de sus materiales (``valor_base`` de cada recurso).
Otros sistemas pueden aportar acciones con
``sugerencias_automatizacion(mundo, faccion, politica) -> list[dict]`` (mismo formato que ``prever``).
"""

from __future__ import annotations

import logging
from typing import Any

from .. import comun
from .. import estado as E
from ..simulacion import Mundo, Resultado, bien, mal
from . import conflictos, diplomacia, ia
from . import infraestructura as INF

log = logging.getLogger(__name__)

FASES = ("social",)

AMBITOS = ("asentamiento", "sector", "investigacion", "comercio", "logistica", "exploracion", "flotas", "diplomacia")
OBJETIVOS = ("crecimiento", "industria", "ciencia", "defensa", "bienestar", "ecologia", "comercio")
PERMISOS = ("construir", "desmantelar", "comerciar", "gestionar_rutas", "reclutar", "fortificar", "mover", "investigar", "explorar", "colonizar", "aceptar_tratados", "rechazar_tratados")
# Lo que cada objetivo valora en un edificio: categoría -> peso.
_OBJETIVO_CATEGORIAS = {
	"crecimiento": {"agricultura": 1.0, "vivienda": 0.9, "soporte": 0.6}, "industria": {"extraccion": 0.9, "industria": 1.0, "energia": 0.8},
	"ciencia": {"ciencia": 1.2}, "defensa": {"militar": 1.0}, "bienestar": {"servicios": 1.0, "soporte": 0.7, "agricultura": 0.4},
	"ecologia": {"soporte": 0.5, "servicios": 0.3}, "comercio": {"comercio": 1.0, "transporte": 0.8},
}
_ORDENES_MANUALES = ("construir", "desmantelar", "cancelar_obra", "fijar_prioridad", "reclutar", "fortificar")


def _ordenar(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Da una orden por el mismo camino que el jugador."""
	return ia._ordenar(mundo, orden)


def _aj(mundo: Mundo, clave: str, de_serie: float) -> float:
	"""Número de equilibrio de este sistema."""
	return float(mundo.ajuste("automatizacion", clave, de_serie))


def valor_de(mundo: Mundo, coste: dict[str, float], veces: float = 1.0) -> float:
	"""Valor de unos materiales, para compararlo con un presupuesto."""
	recursos = mundo.contenido.de("recursos")
	return sum(float(cantidad) * veces * float(recursos.get(recurso, {}).get("valor_base", 1.0)) for recurso, cantidad in coste.items())


def _tocado_a_mano(mundo: Mundo, asentamiento: str) -> bool:
	"""¿Dio el jugador una orden a mano sobre este asentamiento justo antes de este turno?"""
	p = mundo.partida
	for orden in reversed(p.registro_ordenes):
		if int(orden.get("turno", -1)) < p.turno - 1:
			break
		if orden.get("asentamiento") == asentamiento and orden.get("tipo") in _ORDENES_MANUALES and not str(orden.get("ordenada_por", "jugador")).startswith("gobernador"):
			return True
	return False


def _accion(orden: dict[str, Any], motivo: str, permiso: str, coste: float = 0.0, **huecos: Any) -> dict[str, Any]:
	"""Una acción prevista, todavía sin decidir si está bloqueada."""
	return {"orden": orden, "motivo": motivo, "huecos": huecos, "permiso": permiso, "coste": coste, "bloqueo": ""}


def _pesos_de_politica(politica: E.Politica) -> dict[str, float]:
	"""Convierte los objetivos de una política en pesos por categoría de edificio."""
	pesos: dict[str, float] = {}
	for objetivo in politica.objetivos:
		for categoria, valor in _OBJETIVO_CATEGORIAS.get(objetivo, {}).items():
			pesos[categoria] = pesos.get(categoria, 0.0) + valor
	return pesos


def _plan_gobernador(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Lo que haría el gobernador en cada asentamiento que tiene asignado."""
	p = mundo.partida
	acciones: list[dict[str, Any]] = []
	pesos = _pesos_de_politica(politica)
	maximo_obras = int(_aj(mundo, "max_obras_por_asentamiento", 2))
	fichas = mundo.contenido.de("edificios")
	for asentamiento in sorted(p.asentamientos_de(faccion.id), key=lambda a: a.id):
		if asentamiento.gobernador != politica.id:
			continue
		a_mano = _tocado_a_mano(mundo, asentamiento.id)
		propias: list[dict[str, Any]] = []
		if len(asentamiento.obras) < maximo_obras:
			puntuados = []
			for ficha in ia.edificios_disponibles(mundo, faccion, asentamiento):
				base = pesos.get(str(ficha.get("categoria", "")), 0.0)
				utilidad, motivo = ia.puntuar_edificio(mundo, asentamiento, ficha, {}, politica.prioridades)
				utilidad += base
				if "ecologia" in politica.objetivos:
					utilidad -= float(ficha.get("contaminacion", 0.0)) * 1.5
				puntuados.append((utilidad, ficha["id"], motivo, ficha))
			for utilidad, edificio, motivo, ficha in sorted(puntuados, key=lambda c: (-c[0], c[1]))[:1]:
				if utilidad > 0.3:
					coste = valor_de(mundo, ficha.get("coste", {}))
					propias.append(_accion({"tipo": "construir", "faccion": faccion.id, "asentamiento": asentamiento.id, "edificio": edificio, "ordenada_por": f"gobernador:{politica.id}"},
						motivo + " Edificio: {edificio}.", "construir", coste, lugar=asentamiento.nombre, edificio=ficha.get("nombre", edificio)))
		for identificador in sorted(asentamiento.edificios):
			sucesor = fichas.get(identificador, {}).get("obsoleto_por")
			edificado = asentamiento.edificios[identificador]
			moderno = INF.sucesor_de(mundo, faccion, identificador) if edificado.cantidad > 0 else ""
			if moderno and not any(o.sustituye == identificador for o in asentamiento.obras) and len(asentamiento.obras) < 4:
				lote = min(edificado.cantidad, 3)
				if not comun.falta_para(asentamiento.inventario, fichas.get(moderno, {}).get("coste", {}), lote):
					propias.append(_accion({"tipo": "modernizar_edificio", "faccion": faccion.id, "asentamiento": asentamiento.id, "edificio": identificador, "cantidad": lote, "ordenada_por": f"gobernador:{politica.id}"},
						"{edificio} ha quedado anticuado en {lugar}: conviene modernizarlo.", "construir", valor_de(mundo, fichas.get(moderno, {}).get("coste", {})) * lote, lugar=asentamiento.nombre, edificio=fichas[identificador].get("nombre", identificador)))
					continue
			if sucesor and sucesor in asentamiento.edificios and edificado.cantidad > 0 and asentamiento.edificios[sucesor].cantidad >= edificado.cantidad:
				propias.append(_accion({"tipo": "desmantelar", "faccion": faccion.id, "asentamiento": asentamiento.id, "edificio": identificador, "ordenada_por": f"gobernador:{politica.id}"},
					"{edificio} ha quedado obsoleto en {lugar}.", "desmantelar", 0.0, lugar=asentamiento.nombre, edificio=fichas[identificador].get("nombre", identificador)))
		if "defensa" in politica.objetivos:
			propias.extend(_plan_defensa(mundo, faccion, politica, asentamiento))
		for accion in propias:
			if a_mano:
				accion["bloqueo"] = "manual"
			elif asentamiento.id in politica.excepciones or str(accion["orden"].get("edificio", "")) in politica.excepciones:
				accion["bloqueo"] = "excepcion"
		acciones.extend(propias)
	return acciones


def _plan_defensa(mundo: Mundo, faccion: E.Faccion, politica: E.Politica, asentamiento: E.Asentamiento) -> list[dict[str, Any]]:
	"""Guarnición y murallas mínimas de un asentamiento."""
	acciones: list[dict[str, Any]] = []
	presentes = conflictos.ejercitos_en(mundo, asentamiento.id, faccion.id)
	en_armas = sum(conflictos.personal_de(mundo, e.unidades) for e in presentes)
	objetivo = asentamiento.cohortes.adultos * _aj(mundo, "guarnicion_objetivo", 0.02)
	if en_armas < objetivo:
		for ficha in conflictos.unidades_disponibles(mundo, faccion)[:6]:
			coste = {r: float(c) for r, c in ficha.get("coste", {}).items()}
			personal = max(1.0, float(ficha.get("personal", 1.0)))
			cantidad = max(1, int(min(5.0, (objetivo - en_armas) / personal)))
			if not comun.falta_para(asentamiento.inventario, coste, cantidad):
				acciones.append(_accion({"tipo": "reclutar", "faccion": faccion.id, "asentamiento": asentamiento.id, "unidad": ficha["id"], "cantidad": cantidad,
					"ejercito": presentes[0].id if presentes else "", "ordenada_por": f"gobernador:{politica.id}"},
					"La guarnición de {lugar} está por debajo de lo previsto.", "reclutar", valor_de(mundo, coste, cantidad), lugar=asentamiento.nombre))
				break
	coste = conflictos.coste_fortificar(mundo, faccion)
	if asentamiento.fortificacion < 0.3 and not comun.falta_para(asentamiento.inventario, coste):
		acciones.append(_accion({"tipo": "fortificar", "faccion": faccion.id, "asentamiento": asentamiento.id, "ordenada_por": f"gobernador:{politica.id}"},
			"Las defensas de {lugar} son débiles.", "fortificar", valor_de(mundo, coste), lugar=asentamiento.nombre))
	return acciones


def _plan_investigacion(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Elige la siguiente tecnología cuando no hay ninguna en marcha."""
	acciones: list[dict[str, Any]] = []
	fichas = mundo.contenido.de("tecnologias")
	for identificador in sorted(faccion.tecnologias):
		if identificador in politica.excepciones:
			continue
		situacion = faccion.tecnologias[identificador]
		nombre = fichas.get(identificador, {}).get("nombre", identificador)
		if situacion.estado == E.TEC_CONOCIDA:
			coste = valor_de(mundo, fichas.get(identificador, {}).get("prototipo", {}))
			acciones.append(_accion({"tipo": "construir_prototipo", "faccion": faccion.id, "tec": identificador}, "{tec} ya se conoce: toca construir su prototipo.", "investigar", coste, tec=nombre))
		elif situacion.estado == E.TEC_PROTOTIPO:
			acciones.append(_accion({"tipo": "industrializar", "faccion": faccion.id, "tec": identificador}, "{tec} ya tiene prototipo: toca producirla en serie.", "investigar", 0.0, tec=nombre))
	acciones = acciones[:2]
	if faccion.investigando:
		return acciones
	pesos = {"ciencia": 0.5, "economia": 0.5}
	opciones = [(ia.puntuar_tecnologia(mundo, faccion, ficha, pesos, politica.prioridades), ficha) for ficha in ia.tecnologias_disponibles(mundo, faccion) if ficha["id"] not in politica.excepciones]
	if not opciones:
		return acciones
	_utilidad, ficha = sorted(opciones, key=lambda o: (-o[0], o[1]["id"]))[0]
	return acciones + [_accion({"tipo": "investigar", "faccion": faccion.id, "tec": ficha["id"]}, "No había ninguna investigación en marcha; elige {tec} según tus prioridades.", "investigar", 0.0, tec=ficha.get("nombre", ficha["id"]))]


def _plan_comercio(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Abre rutas internas desde donde sobra hacia donde falta."""
	p = mundo.partida
	propios = sorted(p.asentamientos_de(faccion.id), key=lambda a: a.id)
	acciones: list[dict[str, Any]] = []
	for destino in propios:
		if not destino.carencias or destino.id in politica.excepciones:
			continue
		recurso = max(sorted(destino.carencias), key=lambda r: destino.carencias[r])
		donantes = [a for a in propios if a.id != destino.id and a.id not in politica.excepciones and a.inventario.get(recurso, 0.0) > destino.carencias[recurso] * 2 and not a.carencias.get(recurso)]
		if not donantes:
			continue
		origen = max(donantes, key=lambda a: (a.inventario.get(recurso, 0.0), a.id))
		if any(r.origen == origen.id and r.destino == destino.id and r.activa for r in p.rutas.values()):
			continue
		nombre = mundo.contenido.de("recursos").get(recurso, {}).get("nombre", recurso)
		acciones.append(_accion({"tipo": "crear_ruta", "faccion": faccion.id, "origen": origen.id, "destino": destino.id, "ordenada_por": f"gobernador:{politica.id}"},
			"En {destino} falta {recurso} y en {origen} sobra.", "comerciar", 0.0, destino=destino.nombre, origen=origen.nombre, recurso=nombre))
	return acciones


def _plan_logistica(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Reabre las rutas propias que quedaron paradas sin una causa que lo impida."""
	p = mundo.partida
	acciones: list[dict[str, Any]] = []
	for identificador in sorted(p.rutas):
		ruta = p.rutas[identificador]
		if ruta.faccion != faccion.id or ruta.activa or ruta.interrumpida_por or identificador in politica.excepciones:
			continue
		origen = p.asentamientos.get(ruta.origen)
		destino = p.asentamientos.get(ruta.destino)
		if origen is None or destino is None:
			continue
		acciones.append(_accion({"tipo": "restablecer_ruta", "faccion": faccion.id, "ruta": identificador}, "La ruta entre {origen} y {destino} estaba parada sin motivo.", "gestionar_rutas", 0.0,
			origen=origen.nombre, destino=destino.nombre))
	return acciones


def _plan_flotas(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Lleva los ejércitos ociosos al asentamiento propio peor defendido."""
	p = mundo.partida
	propios = p.asentamientos_de(faccion.id)
	if len(propios) < 2:
		return []
	defensa = {a.id: sum(conflictos.fuerza_ejercito(mundo, e, True)[0] for e in conflictos.ejercitos_en(mundo, a.id, faccion.id)) / max(1.0, a.cohortes.total()) for a in propios}
	debil = min(sorted(defensa), key=lambda i: defensa[i])
	fuerte = max(sorted(defensa), key=lambda i: defensa[i])
	acciones: list[dict[str, Any]] = []
	if defensa[fuerte] > 0 and defensa[fuerte] > defensa[debil] * 3:
		candidatos = [e for e in conflictos.ejercitos_en(mundo, fuerte, faccion.id) if e.postura == "defender" and e.id not in politica.excepciones]
		if len(candidatos) >= 2:
			ejercito = sorted(candidatos, key=lambda e: e.id)[-1]
			acciones.append(_accion({"tipo": "mover_ejercito", "faccion": faccion.id, "ejercito": ejercito.id, "destino": debil}, "{destino} está mucho peor defendido que {origen}.", "mover", 0.0,
				destino=p.asentamientos[debil].nombre, origen=p.asentamientos[fuerte].nombre))
	return acciones


def _plan_diplomacia(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Contesta las propuestas recibidas cuando son claramente buenas o claramente malas."""
	p = mundo.partida
	acciones: list[dict[str, Any]] = []
	umbral = 0.1 * politica.prioridades.get("exigencia", 2)
	for propuesta in diplomacia.propuestas_pendientes(mundo, faccion.id):
		if propuesta.de in politica.excepciones or propuesta.tipo in politica.excepciones:
			continue
		utilidad, razones = diplomacia.valora(mundo, faccion.id, propuesta)
		nombre = p.facciones[propuesta.de].nombre if propuesta.de in p.facciones else propuesta.de
		tratado = diplomacia.TIPOS.get(propuesta.tipo, ("Intercambio",))[0]
		entrega_mas_que_dinero = any(propuesta.pide.get(c) for c in ("asentamientos", "tecnologias", "tributo"))
		if utilidad >= umbral and not entrega_mas_que_dinero:
			coste = float(propuesta.pide.get("tesoro", 0.0) or 0.0) + valor_de(mundo, propuesta.pide.get("recursos") or {})
			acciones.append(_accion({"tipo": "responder_propuesta", "faccion": faccion.id, "propuesta": propuesta.id, "respuesta": "aceptar"},
				"La propuesta de {faccion} ({tratado}) conviene: {razon}.", "aceptar_tratados", coste, faccion=nombre, tratado=tratado, razon=max(razones, key=lambda r: r[1])[0] if razones else ""))
		elif utilidad < -0.3:
			acciones.append(_accion({"tipo": "responder_propuesta", "faccion": faccion.id, "propuesta": propuesta.id, "respuesta": "rechazar"},
				"La propuesta de {faccion} ({tratado}) no conviene: {razon}.", "rechazar_tratados", 0.0, faccion=nombre, tratado=tratado, razon=min(razones, key=lambda r: r[1])[0] if razones else ""))
	return acciones


def _plan_ajeno(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Acciones que aportan otros sistemas para este ámbito (exploración, flotas espaciales...)."""
	ia.registro_ordenes()
	acciones: list[dict[str, Any]] = []
	for modulo in ia._MODULOS:
		sugerir = getattr(modulo, "sugerencias_automatizacion", None)
		if sugerir is None:
			continue
		try:
			for sugerida in sugerir(mundo, faccion, politica):
				acciones.append({"orden": dict(sugerida["orden"]), "motivo": str(sugerida.get("motivo", "")), "huecos": dict(sugerida.get("huecos", {})),
					"permiso": str(sugerida.get("permiso", "")), "coste": float(sugerida.get("coste", 0.0)), "bloqueo": ""})
		except Exception:
			log.debug("Las sugerencias de automatización de %s han fallado", modulo.__name__, exc_info=True)
	return acciones


_PLANES = {
	"asentamiento": _plan_gobernador, "sector": _plan_gobernador, "investigacion": _plan_investigacion, "comercio": _plan_comercio,
	"logistica": _plan_logistica, "flotas": _plan_flotas, "diplomacia": _plan_diplomacia,
}


def prever(mundo: Mundo, politica: E.Politica, faccion: E.Faccion | None = None) -> list[dict[str, Any]]:
	"""Vista previa: lo que la política haría ahora, sin ejecutar nada.

	Cada acción lleva ``orden``, ``motivo`` y ``huecos`` (para decirlo), ``permiso``, ``coste`` y
	``bloqueo``: vacío si se haría, o ``permiso``, ``presupuesto``, ``excepcion``, ``manual`` o
	``inactiva`` si no, para que el jugador sepa qué límite la detiene.
	"""
	p = mundo.partida
	faccion = faccion or next((f for f in p.facciones.values() if politica.id in f.politicas and f.politicas[politica.id] is politica), None)
	if faccion is None:
		return []
	acciones = list(_PLANES.get(politica.ambito, lambda *_a: [])(mundo, faccion, politica))
	acciones.extend(_plan_ajeno(mundo, faccion, politica))
	registro = ia.registro_ordenes()
	acciones = [a for a in acciones if a["orden"].get("tipo") in registro][: max(1, int(_aj(mundo, "max_acciones_por_politica", 4))) * 3]
	disponible = max(0.0, politica.presupuesto - politica.gastado)
	hechas = 0
	for accion in acciones:
		if accion["bloqueo"]:
			continue
		if not politica.activa:
			accion["bloqueo"] = "inactiva"
		elif not politica.permisos.get(accion["permiso"], False):
			accion["bloqueo"] = "permiso"
		elif accion["coste"] > disponible + 1e-9:
			accion["bloqueo"] = "presupuesto"
		elif hechas >= int(_aj(mundo, "max_acciones_por_politica", 4)):
			accion["bloqueo"] = "limite"
		else:
			disponible -= accion["coste"]
			hechas += 1
	return acciones


def ejecutar(mundo: Mundo, faccion: E.Faccion, politica: E.Politica) -> list[dict[str, Any]]:
	"""Ejecuta lo previsto que no esté bloqueado y lo apunta en el historial con su motivo."""
	p = mundo.partida
	apuntes: list[dict[str, Any]] = []
	for accion in prever(mundo, politica, faccion):
		if accion["bloqueo"]:
			continue
		resultado = _ordenar(mundo, accion["orden"])
		if resultado.ok:
			politica.gastado += accion["coste"]
		apunte = {"turno": p.turno, "orden": {k: v for k, v in accion["orden"].items() if k != "faccion"}, "motivo": accion["motivo"], "huecos": accion["huecos"],
			"coste": accion["coste"], "ok": resultado.ok, "respuesta": resultado.mensaje, "respuesta_huecos": resultado.huecos}
		politica.historial.append(apunte)
		apuntes.append(apunte)
	politica.historial = politica.historial[-int(_aj(mundo, "historial_maximo", 50)):]
	return apuntes


def turno(mundo: Mundo) -> None:
	"""Hace trabajar a las políticas activas del jugador (y de cualquier facción que las tenga)."""
	p = mundo.partida
	for faccion in comun.facciones_vivas(mundo):
		for identificador in sorted(faccion.politicas):
			politica = faccion.politicas[identificador]
			politica.gastado = 0.0
			if not politica.activa:
				continue
			try:
				hechas = [a for a in ejecutar(mundo, faccion, politica) if a["ok"]]
			except Exception:
				log.exception("La política %s ha fallado en el turno %s", identificador, p.turno)
				continue
			if hechas and faccion.es_jugador:
				mundo.avisar("automatizacion", "{politica} ha tomado {n} decisiones este turno. Están en su historial.", E.DETALLE, "", "", "", politica=politica.nombre, n=len(hechas))


# --- Órdenes ----------------------------------------------------------------------

def _leer_campos(politica: E.Politica, orden: dict[str, Any]) -> Resultado | None:
	"""Aplica a una política los campos que traiga la orden, validándolos antes de cambiar nada."""
	if "ambito" in orden and orden["ambito"] not in AMBITOS:
		return mal("Ámbito desconocido: {ambito}.", ambito=orden["ambito"])
	objetivos = orden.get("objetivos")
	if objetivos is not None and (not isinstance(objetivos, list) or any(o not in OBJETIVOS for o in objetivos)):
		return mal("Objetivos válidos: {lista}.", lista=", ".join(OBJETIVOS))
	permisos = orden.get("permisos")
	if permisos is not None and (not isinstance(permisos, dict) or any(c not in PERMISOS for c in permisos)):
		return mal("Permisos válidos: {lista}.", lista=", ".join(PERMISOS))
	presupuesto = orden.get("presupuesto")
	if presupuesto is not None:
		try:
			presupuesto = float(presupuesto)
		except (TypeError, ValueError):
			return mal("El presupuesto debe ser un número.")
		if presupuesto < 0:
			return mal("El presupuesto no puede ser negativo.")
	prioridades = orden.get("prioridades")
	if prioridades is not None and not isinstance(prioridades, dict):
		return mal("Las prioridades deben ser una tabla de nombre y número.")
	excepciones = orden.get("excepciones")
	if excepciones is not None and not isinstance(excepciones, list):
		return mal("Las excepciones deben ser una lista.")
	if "nombre" in orden:
		politica.nombre = str(orden["nombre"])[:60]
	if "ambito" in orden:
		politica.ambito = str(orden["ambito"])
	if objetivos is not None:
		politica.objetivos = list(objetivos)
	if permisos is not None:
		politica.permisos = {str(c): bool(v) for c, v in permisos.items()}
	if presupuesto is not None:
		politica.presupuesto = presupuesto
	if prioridades is not None:
		politica.prioridades = {str(c): int(v) for c, v in prioridades.items()}
	if excepciones is not None:
		politica.excepciones = [str(e) for e in excepciones]
	if "activa" in orden:
		politica.activa = bool(orden["activa"])
	return None


def _crear_politica(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Crea una política. Nace sin permisos: hay que concederlos expresamente."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay facción a la que asignar la política.")
	politica = E.Politica(id="", nombre=str(orden.get("nombre", "")), ambito="asentamiento")
	rechazo = _leer_campos(politica, orden)
	if rechazo is not None:
		return rechazo
	if not politica.nombre.strip():
		return mal("La política necesita un nombre.")
	politica.id = mundo.partida.nuevo_id("pol")
	faccion.politicas[politica.id] = politica
	resultado = bien("Política creada: {nombre}.", nombre=politica.nombre)
	resultado.datos["politica"] = politica.id
	return resultado


def _mia(mundo: Mundo, orden: dict[str, Any]) -> tuple[E.Faccion | None, E.Politica | None]:
	"""Facción que ordena y la política indicada, si es suya."""
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return None, None
	return faccion, faccion.politicas.get(str(orden.get("politica", "")))


def _editar_politica(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Cambia objetivos, permisos, presupuesto, prioridades, excepciones o el interruptor de una política."""
	faccion, politica = _mia(mundo, orden)
	if politica is None:
		return mal("Esa política no existe.")
	copia = E.Politica(**{campo: getattr(politica, campo) for campo in ("id", "nombre", "ambito", "presupuesto", "gastado", "activa")})
	if "ambito" in orden and orden["ambito"] != politica.ambito and any(a.gobernador == politica.id for a in mundo.partida.asentamientos.values()):
		return mal("No se puede cambiar el ámbito de una política que tiene asentamientos asignados.")
	rechazo = _leer_campos(copia, orden)
	if rechazo is not None:
		return rechazo
	_leer_campos(politica, orden)
	return bien("Política actualizada: {nombre}.", nombre=politica.nombre)


def _asignar_gobernador(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Asigna (o retira, con política vacía) un gobernador a un asentamiento o a todo un sector."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	if faccion is None:
		return mal("No hay facción.")
	identificador = str(orden.get("politica", ""))
	politica = faccion.politicas.get(identificador)
	if identificador and politica is None:
		return mal("Esa política no existe.")
	if politica is not None and politica.ambito not in ("asentamiento", "sector"):
		return mal("Solo las políticas de asentamiento o de sector pueden gobernar asentamientos.")
	if orden.get("sector"):
		destinos = [a for a in p.asentamientos_de(faccion.id) if a.sector == str(orden["sector"])]
		if not destinos:
			return mal("Ese sector no tiene asentamientos.")
	else:
		asentamiento = p.asentamientos.get(str(orden.get("asentamiento", "")))
		if asentamiento is None or asentamiento.faccion != faccion.id:
			return mal("Ese asentamiento no es tuyo.")
		destinos = [asentamiento]
	for asentamiento in destinos:
		asentamiento.gobernador = identificador
	if politica is None:
		return bien("Gobernador retirado de {n} asentamientos: vuelves a dirigirlos a mano.", n=len(destinos))
	return bien("{politica} gobierna ahora {n} asentamientos.", politica=politica.nombre, n=len(destinos))


def _revocar_politica(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Desactiva una política y la retira de sus asentamientos. Con ``borrar`` se elimina del todo."""
	faccion, politica = _mia(mundo, orden)
	if politica is None or faccion is None:
		return mal("Esa política no existe.")
	politica.activa = False
	for asentamiento in mundo.partida.asentamientos.values():
		if asentamiento.gobernador == politica.id:
			asentamiento.gobernador = ""
	if orden.get("borrar"):
		del faccion.politicas[politica.id]
	return bien("Política revocada: {nombre}. Ya no tomará ninguna decisión.", nombre=politica.nombre)


def _fijar_sector(mundo: Mundo, orden: dict[str, Any]) -> Resultado:
	"""Agrupa asentamientos propios en un sector con nombre (vacío para sacarlos de su sector)."""
	p = mundo.partida
	faccion = comun.dueno(orden, mundo)
	lugares = orden.get("asentamientos")
	if faccion is None or not isinstance(lugares, list) or not lugares:
		return mal("Hay que indicar los asentamientos del sector.")
	asentamientos = [p.asentamientos.get(str(i)) for i in lugares]
	if any(a is None or a.faccion != faccion.id for a in asentamientos):
		return mal("Todos los asentamientos del sector deben ser tuyos.")
	sector = str(orden.get("sector", ""))[:40]
	for asentamiento in asentamientos:
		asentamiento.sector = sector
	if not sector:
		return bien("{n} asentamientos quedan fuera de todo sector.", n=len(asentamientos))
	return bien("Sector {sector}: {n} asentamientos.", sector=sector, n=len(asentamientos))


ORDENES = {
	"crear_politica": _crear_politica,
	"editar_politica": _editar_politica,
	"asignar_gobernador": _asignar_gobernador,
	"revocar_politica": _revocar_politica,
	"fijar_sector": _fijar_sector,
}


# --- Consultas ----------------------------------------------------------------------

def politicas_de(mundo: Mundo, faccion: str) -> list[dict[str, Any]]:
	"""Políticas de una facción con lo que gobiernan y lo que llevan gastado."""
	p = mundo.partida
	f = p.facciones.get(faccion)
	if f is None:
		return []
	filas = []
	for identificador in sorted(f.politicas):
		politica = f.politicas[identificador]
		filas.append({
			"id": identificador, "nombre": politica.nombre, "ambito": politica.ambito, "activa": politica.activa, "objetivos": list(politica.objetivos),
			"permisos": sorted(c for c, v in politica.permisos.items() if v), "presupuesto": politica.presupuesto, "gastado": politica.gastado,
			"asentamientos": [a.nombre for a in p.asentamientos_de(faccion) if a.gobernador == identificador], "excepciones": list(politica.excepciones),
			"prioridades": dict(politica.prioridades),
		})
	return filas


def historial_politica(mundo: Mundo, faccion: str, politica: str) -> list[dict[str, Any]]:
	"""Decisiones tomadas por una política, la más reciente primero."""
	f = mundo.partida.facciones.get(faccion)
	if f is None or politica not in f.politicas:
		return []
	return list(reversed(f.politicas[politica].historial))


def sectores_de(mundo: Mundo, faccion: str) -> dict[str, list[str]]:
	"""Sectores de una facción con los nombres de sus asentamientos."""
	sectores: dict[str, list[str]] = {}
	for asentamiento in mundo.partida.asentamientos_de(faccion):
		if asentamiento.sector:
			sectores.setdefault(asentamiento.sector, []).append(asentamiento.nombre)
	return sectores
