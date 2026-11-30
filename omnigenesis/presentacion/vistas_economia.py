"""Pantallas de la economía: la tabla de recursos, la hacienda y las rutas.

La tabla económica es navegable recurso a recurso (existencias, lo que se produce y se
consume, el saldo, lo que falta y el precio). Las existencias son lo acumulado; todo lo demás
son flujos del último turno. Cada déficit se explica con su origen y con lo que se puede
hacer para corregirlo. La hacienda (impuestos, gasto, crédito y deuda) y las rutas de
suministro y de comercio tienen sus propias pantallas.
"""

from __future__ import annotations

from typing import Any

from ..nucleo import estado as E
from ..nucleo import universo
from ..nucleo.i18n import numero, tr
from ..nucleo.sistemas import economia, logistica
from . import textos
from .modelo import Accion, Campo, Documento, Seccion, Vista
from .sesion import Sesion
from .vistas_asentamientos import texto_deficit

# Órdenes del núcleo que estas pantallas permiten dar (lo comprueban las pruebas).
ORDENES_CUBIERTAS = ("fijar_impuestos", "fijar_gasto", "pedir_credito", "devolver_deuda", "comerciar_interno", "crear_ruta", "cerrar_ruta", "fijar_carga_ruta",
	"interrumpir_ruta", "restablecer_ruta")

PARTIDAS = {"educacion": "educación", "salud": "salud", "ciencia": "ciencia", "militar": "ejército", "infraestructura": "infraestructura", "administracion": "administración"}
TIPOS_RUTA = {"terrestre": "terrestre", "maritima": "marítima", "aerea": "aérea", "orbital": "orbital", "interplanetaria": "interplanetaria", "interestelar": "interestelar"}
CONCEPTOS = {"impuestos": "impuestos", "comercio": "comercio", "tributo": "tributos", "edificios": "ingresos de edificios", "mantenimiento": "mantenimiento",
	"intereses": "intereses de la deuda", "emitido": "dinero creado sin respaldo", "militar": "ejército", "educacion": "educación", "salud": "salud", "ciencia": "ciencia",
	"infraestructura": "infraestructura", "administracion": "administración", "ejercitos": "paga de los ejércitos", "dominios": "tributos de los dominios",
	"bonificacion_dificultad": "bonificación por la dificultad", "importaciones": "importaciones", "exportaciones": "exportaciones", "logistica": "transporte",
	"prototipos": "sobrecoste de los prototipos"}


def _concepto(clave: str) -> str:
	"""Nombre legible de un concepto de ingreso o de gasto de la hacienda (las partidas de gasto llegan como ``gasto_<partida>``)."""
	corta = clave[6:] if clave.startswith("gasto_") else clave
	return tr(CONCEPTOS[corta]) if corta in CONCEPTOS else textos.clave_legible(corta).lower()


def _pct(valor: float) -> str:
	return textos.fraccion(valor)


def _propios(s: Sesion) -> list[E.Asentamiento]:
	jugador = s.jugador
	return s.partida.asentamientos_de(jugador.id) if jugador else []


def _opciones_propios(s: Sesion, salvo: str = "") -> list[tuple[str, str]]:
	return [(a.id, a.nombre) for a in _propios(s) if a.id != salvo]


def _sin_civilizacion(s: Sesion) -> str:
	return "" if s.jugador is not None else tr("Todavía no hay una civilización.")


# --- Tabla económica -------------------------------------------------------------------------

def _fila_recurso(s: Sesion, recurso: str) -> dict[str, Any] | None:
	for fila in economia.tabla_economica(s.mundo, s.jugador.id) if s.jugador else []:
		if fila["recurso"] == recurso:
			return fila
	return None


def _reserva(fila: dict[str, Any]) -> str:
	if fila["turnos_de_reserva"] < 0:
		return tr("no se consume")
	return tr("{n} turnos", n=numero(round(fila["turnos_de_reserva"])))


def _detalle_recurso(s: Sesion, recurso: str) -> str:
	fila = _fila_recurso(s, recurso)
	if fila is None:
		return tr("Ese recurso ya no aparece en tu economía.")
	partes = [tr("{recurso}. {descripcion}", recurso=tr(fila["nombre"]), descripcion=textos.descripcion(s.contenido, "recursos", recurso)).strip()]
	partes.append(tr("En toda tu civilización hay {hay} acumulado. En el último turno se produjo {p}, se consumió {c}, llegó de fuera {i}, se envió {x} y se perdió {m}. El saldo es de {saldo} por turno.",
		hay=textos.cantidad(fila["existencias"]), p=textos.cantidad(fila["producido"]), c=textos.cantidad(fila["consumido"]), i=textos.cantidad(fila["importado"]),
		x=textos.cantidad(fila["exportado"]), m=textos.cantidad(fila["perdido"]), saldo=textos.cantidad(fila["saldo"])))
	if fila["turnos_de_reserva"] >= 0:
		partes.append(tr("Con lo acumulado hay para {n} turnos de consumo.", n=numero(round(fila["turnos_de_reserva"]))))
	partes.append(tr("Precio medio: {n}.", n=textos.cantidad(fila["precio"])))
	lugares = []
	for asentamiento in _propios(s):
		flujo = asentamiento.flujos.get(recurso, {})
		if recurso in asentamiento.inventario or flujo or recurso in asentamiento.carencias:
			saldo = flujo.get("producido", 0.0) + flujo.get("importado", 0.0) - flujo.get("consumido", 0.0) - flujo.get("exportado", 0.0) - flujo.get("perdido", 0.0)
			falta = asentamiento.carencias.get(recurso, 0.0)
			lugares.append(tr("{lugar}: tiene {hay}, saldo {saldo}{falta}.", lugar=asentamiento.nombre, hay=textos.cantidad(asentamiento.inventario.get(recurso, 0.0)),
				saldo=textos.cantidad(saldo), falta=tr(", le faltan {n}", n=textos.cantidad(falta)) if falta > 0 else ""))
	if lugares:
		partes.append(tr("Por asentamiento:"))
		partes.extend(lugares)
	if fila["carencia"] > 0:
		partes.append(tr("Faltan {n} por turno. Origen y remedios en cada lugar afectado:", n=textos.cantidad(fila["carencia"])))
		for asentamiento in _propios(s):
			if asentamiento.carencias.get(recurso, 0.0) > 0:
				partes.append(texto_deficit(s, asentamiento.id, recurso))
	return "\n".join(partes)


def _texto_finanzas(s: Sesion) -> str:
	if s.jugador is None:
		return tr("Todavía no hay una civilización con hacienda.")
	f = economia.finanzas(s.mundo, s.jugador.id)
	partes = [tr("En el tesoro hay {tesoro}. Debes {deuda}. Podrías pedir prestado hasta {limite} más.", tesoro=numero(round(f["tesoro"])), deuda=numero(round(f["deuda"])),
		limite=numero(round(f["limite_credito"])))]
	partes.append(tr("Los impuestos están en el {n}. La inflación es del {i}.", n=_pct(f["impuestos"]), i=_pct(f["inflacion"])))
	if f["inflacion"] > 0.05:
		partes.append(tr("La inflación es alta: se está gastando más de lo que entra, y eso encarece todo y resta legitimidad."))
	ingresos = ", ".join(tr("{concepto} {n}", concepto=_concepto(c), n=numero(round(v))) for c, v in sorted(f["ingresos"].items()) if abs(v) >= 0.5)
	gastos = ", ".join(tr("{concepto} {n}", concepto=_concepto(c), n=numero(round(v))) for c, v in sorted(f["gastos"].items()) if abs(v) >= 0.5)
	partes.append(tr("Ingresos del último turno: {lista}.", lista=ingresos or tr("ninguno")))
	partes.append(tr("Gastos del último turno: {lista}.", lista=gastos or tr("ninguno")))
	partes.append(tr("Saldo del turno: {saldo}. Valor de lo producido: {pib}.", saldo=numero(round(f["saldo"])), pib=numero(round(f["produccion"]))))
	for partida in economia.PARTIDAS:
		partes.append(tr("Gasto en {partida}: {n} por turno, que cubre el {nivel} de lo que haría falta.", partida=tr(PARTIDAS.get(partida, partida)),
			n=numero(round(f["gasto"][partida])), nivel=_pct(f["nivel_gasto"][partida])))
	if f["capital_privado"] or f["capital_cooperativo"]:
		partes.append(tr("Capital del sector privado: {p}. Capital de las cooperativas: {c}. Invierten por su cuenta según tus leyes.", p=numero(round(f["capital_privado"])),
			c=numero(round(f["capital_cooperativo"]))))
	for inversion in f["inversiones"][-5:]:
		if isinstance(inversion, dict) and inversion.get("texto"):
			partes.append(textos.rellenar(str(inversion["texto"]), inversion.get("huecos", {})))
	return "\n".join(partes)


def _texto_balance(s: Sesion) -> str:
	"""Auditoría de todo el mundo, recurso a recurso."""
	balance = economia.balance_global(s.mundo)
	if not balance:
		return tr("Todavía no hay ningún recurso que contar.")
	lineas = [tr("Balance de todo el mundo conocido, recurso a recurso. Nada aparece de la nada: lo que hay es lo que había más lo producido, menos lo consumido y lo perdido.")]
	for recurso, fila in balance.items():
		lineas.append(tr("{recurso}: existencias {hay}, en camino {transito}, producido {p}, consumido {c}, perdido {m}.", recurso=textos.nombre(s.contenido, "recursos", recurso),
			hay=textos.cantidad(fila["existencias"]), transito=textos.cantidad(fila["en_transito"]), p=textos.cantidad(fila["producido"]), c=textos.cantidad(fila["consumido"]),
			m=textos.cantidad(fila["perdido"])))
	return "\n".join(lineas)


def vista_mercado_regional(s: Sesion) -> Vista:
	"""Precios de cada recurso entre tus asentamientos, mundo a mundo."""
	def filas() -> list[tuple[str, list[str]]]:
		resultado = []
		cuerpos = sorted({a.cuerpo for a in _propios(s)})
		for cuerpo in cuerpos:
			for fila in economia.mercado_regional(s.mundo, s.jugador.id, cuerpo):
				nombre = tr(fila["nombre"]) if len(cuerpos) == 1 else tr("{recurso}, en {mundo}", recurso=tr(fila["nombre"]), mundo=_nombre_cuerpo(s, cuerpo))
				resultado.append((f"{cuerpo}|{fila['recurso']}", [nombre, textos.cantidad(fila["medio"]), tr("{n} en {lugar}", n=textos.cantidad(fila["minimo"]), lugar=fila["donde_minimo"]),
					tr("{n} en {lugar}", n=textos.cantidad(fila["maximo"]), lugar=fila["donde_maximo"]), textos.cantidad(fila["existencias"])]))
		return resultado

	def detalle(clave: str) -> str:
		cuerpo, _sep, recurso = clave.partition("|")
		fila = next((f for f in economia.mercado_regional(s.mundo, s.jugador.id, cuerpo) if f["recurso"] == recurso), None)
		if fila is None:
			return tr("Ese recurso ya no tiene precio en ese mundo.")
		texto = tr("{recurso} en {mundo}: precio medio {medio}. Donde más barato está es en {barato}, a {minimo}; donde más caro, en {caro}, a {maximo}.",
			recurso=tr(fila["nombre"]), mundo=_nombre_cuerpo(s, cuerpo), medio=textos.cantidad(fila["medio"]), barato=fila["donde_minimo"], minimo=textos.cantidad(fila["minimo"]),
			caro=fila["donde_maximo"], maximo=textos.cantidad(fila["maximo"]))
		if fila["maximo"] > fila["minimo"] * 1.5 and fila["donde_maximo"] != fila["donde_minimo"]:
			texto += "\n" + tr("La diferencia es grande: una ruta entre {barato} y {caro} repartiría mejor este recurso.", barato=fila["donde_minimo"], caro=fila["donde_maximo"])
		return texto

	return Vista("mercado_regional", tr("Mercado regional"), [tr("Recurso"), tr("Precio medio"), tr("Más barato"), tr("Más caro"), tr("Existencias")], filas, detalle, (),
		ayuda=tr("Compara el precio de cada recurso entre tus asentamientos de un mismo mundo. Una diferencia grande indica que sobra en un sitio y falta en otro."),
		vacia=tr("Todavía no hay precios que comparar."))


def _nombre_cuerpo(s: Sesion, cuerpo: str) -> str:
	try:
		return universo.cuerpo(s.partida, cuerpo)["nombre"]
	except Exception:
		return cuerpo


def _elegir_deficit(s: Sesion, recurso: str | None):
	"""Explicación del déficit de un recurso: directa si solo afecta a un lugar, o lugar a lugar."""
	nombre = textos.nombre(s.contenido, "recursos", recurso or "")
	afectados = [a for a in _propios(s) if a.carencias.get(recurso or "", 0.0) > 0] or _propios(s)
	texto = "\n".join(tr("En {lugar}:", lugar=a.nombre) + "\n" + texto_deficit(s, a.id, recurso or "") for a in afectados)
	return Documento(tr("Déficit de {recurso}", recurso=nombre), texto or tr("No tienes asentamientos."))


def _recursos_enviables(s: Sesion, origen: Any) -> list[tuple[str, str]]:
	asentamiento = s.partida.asentamientos.get(origen or "")
	if asentamiento is None:
		return []
	return [(r, tr("{recurso} (hay {n})", recurso=textos.nombre(s.contenido, "recursos", r), n=textos.cantidad(asentamiento.inventario[r])))
		for r in sorted(asentamiento.inventario, key=lambda r: textos.nombre(s.contenido, "recursos", r).lower()) if asentamiento.inventario[r] > 0]


def _accion_comercio_interno(s: Sesion) -> Accion:
	return Accion("comercio_interno", tr("Enviar existencias entre asentamientos"), tr("Manda una cantidad de un recurso de un asentamiento tuyo a otro, por una ruta activa entre ambos."), necesita_fila=False,
		disponible=lambda _i: _sin_civilizacion(s) or ("" if len(_propios(s)) >= 2 else tr("Necesitas al menos dos asentamientos.")),
		campos=lambda _i: [
			Campo("origen", tr("Sale de"), "opcion", _opciones_propios(s), ayuda=tr("Asentamiento que envía.")),
			Campo("destino", tr("Va a"), "opcion", lambda v: _opciones_propios(s, v.get("origen") or ""), ayuda=tr("Asentamiento que recibe. Tiene que haber una ruta activa entre los dos.")),
			Campo("recurso", tr("Recurso"), "opcion", lambda v: _recursos_enviables(s, v.get("origen")), ayuda=tr("Solo aparece lo que hay en el almacén de origen.")),
			Campo("cantidad", tr("Cantidad"), "decimal", defecto=10, minimo=0.1, ayuda=tr("Como mucho, lo que hay en el almacén y lo que la ruta puede llevar en un turno.")),
		],
		orden=lambda _i, v: {"tipo": "comerciar_interno", "origen": v["origen"], "destino": v["destino"], "recurso": v["recurso"], "cantidad": float(v["cantidad"])})


def vista_economia(s: Sesion) -> Vista:
	"""Tabla económica de la civilización, recurso a recurso."""
	def filas() -> list[tuple[str, list[str]]]:
		if s.jugador is None:
			return []
		tabla = economia.tabla_economica(s.mundo, s.jugador.id)
		tabla.sort(key=lambda f: (-f["carencia"], tr(f["nombre"]).lower()))
		return [(f["recurso"], [tr(f["nombre"]), textos.cantidad(f["existencias"]), textos.cantidad(f["saldo"]), textos.cantidad(f["producido"]), textos.cantidad(f["consumido"]),
			textos.cantidad(f["carencia"]), textos.cantidad(f["precio"]), _reserva(f)]) for f in tabla]

	def tesoreria(v: dict[str, Any]) -> str:
		return _texto_finanzas(s)

	acciones = [
		Accion("deficit", tr("Explicar el déficit"), tr("De dónde viene la falta de este recurso en cada lugar afectado y qué herramientas tienes para corregirla."),
			abrir=lambda i: _elegir_deficit(s, i)),
		Accion("finanzas", tr("Hacienda"), tr("Tesoro, deuda, inflación, ingresos y gastos del último turno y nivel de cada partida de gasto."), necesita_fila=False,
			abrir=lambda _i: Documento(tr("Hacienda"), _texto_finanzas(s))),
		Accion("impuestos", tr("Fijar los impuestos"), tr("Parte de lo producido que se queda el tesoro. Unos impuestos altos dan dinero y descontento."), necesita_fila=False,
			disponible=lambda _i: _sin_civilizacion(s),
			campos=lambda _i: [Campo("valor", tr("Impuestos, en porcentaje"), "entero", defecto=round(s.jugador.impuestos * 100), minimo=0, maximo=60, paso=1,
				ayuda=tr("Entre 0 y 60 por ciento."))],
			orden=lambda _i, v: {"tipo": "fijar_impuestos", "valor": float(v["valor"]) / 100.0}),
		Accion("gasto", tr("Fijar el gasto de una partida"), tr("Dinero que el tesoro dedica cada turno a educación, salud, ciencia, ejército, infraestructura o administración."), necesita_fila=False,
			disponible=lambda _i: _sin_civilizacion(s),
			campos=lambda _i: [
				Campo("partida", tr("Partida"), "opcion", [(p, tr(PARTIDAS.get(p, p)).capitalize()) for p in economia.PARTIDAS], ayuda=tr("Cada partida mejora una cosa distinta."),
					detalle=lambda valor, _v: tr("Ahora se gastan {n} por turno, que cubre el {nivel} de lo que haría falta.", n=numero(round(s.jugador.gasto.get(valor, 0.0))),
						nivel=_pct(economia.nivel_gasto(s.mundo, s.jugador, valor)))),
				Campo("valor", tr("Gasto por turno"), "decimal", defecto=0, minimo=0, paso=10, ayuda=tr("Si el tesoro no alcanza, se crea dinero sin respaldo y sube la inflación.")),
			],
			orden=lambda _i, v: {"tipo": "fijar_gasto", "partida": v["partida"], "valor": float(v["valor"])}, previa=lambda _i, v: tesoreria(v)),
		Accion("credito", tr("Pedir un crédito"), tr("El dinero entra en el tesoro y se suma a la deuda, que paga intereses cada turno."), necesita_fila=False,
			disponible=lambda _i: _sin_civilizacion(s) or ("" if economia.limite_credito(s.mundo, s.jugador) >= 1 else tr("Nadie te presta más ahora mismo.")),
			campos=lambda _i: [Campo("cantidad", tr("Cantidad"), "decimal", defecto=round(economia.limite_credito(s.mundo, s.jugador) / 2), minimo=1,
				maximo=max(1.0, float(int(economia.limite_credito(s.mundo, s.jugador)))), paso=10,
				ayuda=tr("Puedes pedir como mucho {n}.", n=numero(int(economia.limite_credito(s.mundo, s.jugador)))))],
			orden=lambda _i, v: {"tipo": "pedir_credito", "cantidad": float(v["cantidad"])}),
		Accion("devolver", tr("Devolver deuda"), tr("Paga parte de la deuda con dinero del tesoro para dejar de pagar intereses por ella."), necesita_fila=False,
			disponible=lambda _i: _sin_civilizacion(s) or ("" if s.jugador.deuda > 0 else tr("No tienes deuda.")),
			campos=lambda _i: [Campo("cantidad", tr("Cantidad"), "decimal", defecto=round(min(s.jugador.deuda, max(0.0, s.jugador.tesoro))), minimo=1, paso=10,
				ayuda=tr("Como mucho, lo que debes y lo que hay en el tesoro."))],
			orden=lambda _i, v: {"tipo": "devolver_deuda", "cantidad": float(v["cantidad"])}),
		_accion_comercio_interno(s),
		Accion("mercado_regional", tr("Mercado regional"), tr("Compara precios entre tus asentamientos para ver dónde sobra y dónde falta cada cosa."), necesita_fila=False,
			abrir=lambda _i: vista_mercado_regional(s)),
		Accion("balance", tr("Balance global"), tr("Auditoría de existencias y flujos de todo el mundo, recurso a recurso."), necesita_fila=False,
			abrir=lambda _i: Documento(tr("Balance global"), _texto_balance(s))),
	]
	return Vista("economia", tr("Economía"), [tr("Recurso"), tr("Existencias"), tr("Saldo por turno"), tr("Producido"), tr("Consumido"), tr("Carencia"), tr("Precio"), tr("Reserva")],
		filas, lambda i: _detalle_recurso(s, i), acciones,
		ayuda=tr("Una fila por recurso. Las existencias son lo acumulado; producido, consumido y saldo son por turno. Arriba aparecen los recursos que faltan. La explicación de cada uno dice dónde falta, por qué y cómo corregirlo."),
		vacia=tr("Tu economía todavía no mueve ningún recurso."), resumen=lambda: _texto_finanzas(s))


# --- Rutas ---------------------------------------------------------------------------------------

def _ruta(s: Sesion, identificador: str | None) -> E.Ruta | None:
	return s.partida.rutas.get(identificador or "")


def _fila_ruta(s: Sesion, identificador: str) -> dict[str, Any] | None:
	for fila in logistica.rutas_de(s.mundo, s.jugador.id if s.jugador else "", cerradas=True):
		if fila["id"] == identificador:
			return fila
	return None


def _estado_ruta(fila: dict[str, Any]) -> str:
	if not fila["activa"]:
		return tr("cerrada")
	if fila["interrumpida_por"]:
		return tr("interrumpida")
	return tr("en servicio")


def _detalle_ruta(s: Sesion, identificador: str) -> str:
	fila = _fila_ruta(s, identificador)
	if fila is None:
		return tr("Esa ruta ya no existe.")
	frases = []
	for plantilla, huecos in logistica.explicar_ruta(s.mundo, identificador):
		if "tipo" in huecos:
			huecos = {**huecos, "tipo": tr(TIPOS_RUTA.get(str(huecos["tipo"]), str(huecos["tipo"])))}
		frases.append((plantilla, huecos))
	partes = [textos.frases(frases)]
	if fila["automatica"]:
		partes.append(tr("Es automática: lleva en cada sentido lo que falta en un extremo y sobra en el otro."))
	if fila["carga"]:
		partes.append(tr("Carga fija por turno desde el origen: {lista}.", lista=textos.lista_recursos(fila["carga"], s.contenido)))
	if fila["tratado"]:
		partes.append(tr("Depende de un tratado: si el tratado deja de estar en vigor, la ruta se corta."))
	return "\n".join(p for p in partes if p)


def _tipos_posibles(s: Sesion, v: dict[str, Any]) -> list[tuple[str, str]]:
	p = s.partida
	origen = p.asentamientos.get(v.get("origen") or "")
	destino = p.asentamientos.get(v.get("destino") or "")
	opciones = [("", tr("El natural entre los dos lugares"))]
	if origen is None or destino is None:
		return opciones
	natural = logistica.tipo_natural(s.mundo, origen, destino)
	superficie = ("terrestre", "maritima", "aerea")
	candidatos = superficie if natural in superficie else (natural,)
	for tipo in candidatos:
		turnos = logistica.turnos_de_viaje(s.mundo, s.jugador, origen, destino, tipo)
		opciones.append((tipo, tr("{tipo}: {turnos} turnos de viaje", tipo=tr(TIPOS_RUTA.get(tipo, tipo)).capitalize(), turnos=turnos)))
	return opciones


def _destinos_ruta(s: Sesion, v: dict[str, Any]) -> list[tuple[str, str]]:
	"""Asentamientos propios y, con tratado de comercio, los de otras civilizaciones conocidas."""
	opciones = _opciones_propios(s, v.get("origen") or "")
	jugador = s.jugador
	for tratado in s.partida.tratados.values():
		if tratado.vigente and tratado.tipo == "comercio" and jugador and jugador.id in tratado.partes:
			for otra in tratado.partes:
				if otra == jugador.id or otra not in s.partida.facciones:
					continue
				for asentamiento in s.partida.asentamientos_de(otra):
					opciones.append((asentamiento.id, tr("{lugar}, de {faccion} (por tratado de comercio)", lugar=asentamiento.nombre, faccion=s.partida.facciones[otra].nombre)))
	return opciones


def _tratado_para(s: Sesion, destino: str) -> str:
	asentamiento = s.partida.asentamientos.get(destino)
	jugador = s.jugador
	if asentamiento is None or jugador is None or asentamiento.faccion == jugador.id:
		return ""
	for tratado in sorted(s.partida.tratados.values(), key=lambda t: t.id):
		if tratado.vigente and tratado.tipo == "comercio" and jugador.id in tratado.partes and asentamiento.faccion in tratado.partes:
			return tratado.id
	return ""


def _campo_recurso_carga(s: Sesion, origen: Any) -> list[tuple[str, str]]:
	ids = [r for r, d in s.contenido.de("recursos").items() if d.get("almacenable", True) and d.get("categoria") not in ("energia", "servicio", "conocimiento")]
	return [("", tr("Ninguno: que lleve lo que haga falta"))] + textos.opciones_recursos(s.contenido, ids)


def _orden_crear_ruta(s: Sesion, v: dict[str, Any]) -> dict[str, Any]:
	carga = {v["recurso"]: float(v["cantidad"])} if v.get("recurso") and v.get("cantidad") else {}
	return {"tipo": "crear_ruta", "origen": v["origen"], "destino": v["destino"], "tipo_ruta": v.get("tipo_ruta") or "", "carga": carga,
		"automatica": bool(v.get("automatica", True)), "tratado": _tratado_para(s, v["destino"])}


def _campos_carga(s: Sesion, identificador: str | None) -> list[Campo]:
	ruta = _ruta(s, identificador)
	return [
		Campo("recurso", tr("Recurso"), "opcion", _campo_recurso_carga(s, ruta.origen if ruta else ""), obligatorio=False,
			ayuda=tr("Recurso cuya carga fija se cambia. Elige ninguno para tocar solo si es automática."),
			detalle=lambda valor, _v: tr("Ahora lleva {n} por turno.", n=textos.cantidad(ruta.carga.get(valor, 0.0))) if ruta and valor else ""),
		Campo("cantidad", tr("Cantidad por turno desde el origen"), "decimal", defecto=0, minimo=0, obligatorio=False, ayuda=tr("Con 0 se deja de llevar ese recurso como carga fija.")),
		Campo("automatica", tr("Además, llevar sola lo que falte en cada extremo"), "si_no", defecto=bool(ruta.automatica) if ruta else True,
			ayuda=tr("Una ruta automática reparte lo que sobra en un extremo y falta en el otro.")),
	]


def _orden_carga(s: Sesion, identificador: str | None, v: dict[str, Any]) -> dict[str, Any]:
	ruta = _ruta(s, identificador)
	carga = dict(ruta.carga) if ruta else {}
	if v.get("recurso"):
		cantidad = float(v.get("cantidad") or 0.0)
		if cantidad > 0:
			carga[v["recurso"]] = cantidad
		else:
			carga.pop(v["recurso"], None)
	return {"tipo": "fijar_carga_ruta", "ruta": identificador, "carga": carga, "automatica": bool(v.get("automatica"))}


def vista_rutas(s: Sesion) -> Vista:
	"""Rutas de suministro y de comercio de la civilización."""
	def filas() -> list[tuple[str, list[str]]]:
		if s.jugador is None:
			return []
		resultado = []
		for f in logistica.rutas_de(s.mundo, s.jugador.id, cerradas=False):
			movido = sum(f["movido"].values())
			resultado.append((f["id"], [tr("{origen} con {destino}", origen=f["nombre_origen"], destino=f["nombre_destino"]), tr(TIPOS_RUTA.get(f["tipo"], f["tipo"])), _estado_ruta(f),
				textos.cantidad(f["capacidad"]), textos.cantidad(movido), textos.cantidad(f["en_transito"]), tr("{n} turnos", n=f["turnos_viaje"]),
				tr("automática") if f["automatica"] else tr("carga fija")]))
		return resultado

	def no_ruta_propia(i: str | None) -> str:
		ruta = _ruta(s, i)
		if ruta is None or not ruta.activa:
			return tr("Esa ruta ya está cerrada.")
		return ""

	acciones = [
		Accion("crear", tr("Crear una ruta"), tr("Abre una ruta entre dos asentamientos. Su capacidad depende de los edificios de transporte de los dos extremos."), necesita_fila=False,
			disponible=lambda _i: _sin_civilizacion(s) or ("" if len(_propios(s)) >= 1 and len(_destinos_ruta(s, {"origen": _propios(s)[0].id})) >= 1 else tr("Necesitas dos asentamientos, o un tratado de comercio con otra civilización.")),
			campos=lambda _i: [
				Campo("origen", tr("Origen"), "opcion", _opciones_propios(s), ayuda=tr("Asentamiento tuyo del que parte la ruta.")),
				Campo("destino", tr("Destino"), "opcion", lambda v: _destinos_ruta(s, v), ayuda=tr("Otro asentamiento tuyo, o uno de una civilización con la que tengas un tratado de comercio.")),
				Campo("tipo_ruta", tr("Tipo de vía"), "opcion", lambda v: _tipos_posibles(s, v), obligatorio=False, ayuda=tr("Por tierra, por mar o por aire entre lugares del mismo mundo; entre mundos solo vale la vía que corresponde.")),
				Campo("automatica", tr("Que lleve sola lo que falte en cada extremo"), "si_no", defecto=True, ayuda=tr("Lo normal. Desmárcalo para que solo lleve la carga fija.")),
				Campo("recurso", tr("Carga fija: recurso"), "opcion", lambda v: _campo_recurso_carga(s, v.get("origen")), obligatorio=False, ayuda=tr("Opcional: un recurso que se lleva siempre desde el origen.")),
				Campo("cantidad", tr("Carga fija: cantidad por turno"), "decimal", defecto=0, minimo=0, obligatorio=False, ayuda=tr("Déjalo en 0 si no quieres carga fija.")),
			],
			orden=lambda _i, v: _orden_crear_ruta(s, v)),
		Accion("carga", tr("Cambiar la carga"), tr("Fija qué lleva la ruta en cada turno desde el origen y si además reparte sola lo que falte."),
			disponible=no_ruta_propia, campos=lambda i: _campos_carga(s, i), orden=lambda i, v: _orden_carga(s, i, v)),
		Accion("interrumpir", tr("Interrumpir la ruta"), tr("Deja la ruta parada sin cerrarla. Lo que dependa de ella empezará a notar la falta."),
			disponible=lambda i: no_ruta_propia(i) or (tr("Ya está interrumpida.") if _ruta(s, i).interrumpida_por else ""),
			orden=lambda i, _v: {"tipo": "interrumpir_ruta", "ruta": i, "motivo": "orden"}),
		Accion("restablecer", tr("Restablecer la ruta"), tr("Vuelve a poner en servicio una ruta interrumpida, si la causa ya no existe."),
			disponible=lambda i: no_ruta_propia(i) or ("" if _ruta(s, i).interrumpida_por else tr("La ruta no está interrumpida.")),
			orden=lambda i, _v: {"tipo": "restablecer_ruta", "ruta": i}),
		Accion("cerrar", tr("Cerrar la ruta"), tr("Cierra la ruta para siempre. La mercancía que esté en camino llega a su destino."),
			disponible=no_ruta_propia, orden=lambda i, _v: {"tipo": "cerrar_ruta", "ruta": i},
			confirmar=lambda _i, _v: tr("¿Cerrar esta ruta? Habrá que crear otra para volver a comunicar los dos lugares.")),
		_accion_comercio_interno(s),
	]
	return Vista("rutas", tr("Rutas"), [tr("Ruta"), tr("Vía"), tr("Estado"), tr("Capacidad"), tr("Movido"), tr("En camino"), tr("Viaje"), tr("Modo")],
		filas, lambda i: _detalle_ruta(s, i), acciones,
		ayuda=tr("Las rutas llevan recursos entre asentamientos. Una colonia que depende de una ruta sufre cuando se interrumpe y se recupera cuando se restablece. La explicación de cada ruta dice qué mueve y por qué no mueve más."),
		vacia=tr("No tienes ninguna ruta. Con dos asentamientos puedes crear la primera."))


def _estado_rutas(s: Sesion) -> str:
	if s.jugador is None:
		return ""
	cortadas = sum(1 for f in logistica.rutas_de(s.mundo, s.jugador.id) if f["interrumpida_por"])
	return tr("{n} interrumpidas", n=cortadas) if cortadas else ""


def _estado_economia(s: Sesion) -> str:
	if s.jugador is None:
		return ""
	faltan = sum(1 for f in economia.tabla_economica(s.mundo, s.jugador.id) if f["carencia"] > 0)
	return tr("{n} recursos en déficit", n=faltan) if faltan else tr("tesoro {n}", n=numero(round(s.jugador.tesoro)))


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando para la economía y las rutas."""
	return [
		Seccion("economia", tr("Economía"), lambda: vista_economia(s), tr("Tabla de recursos, hacienda, impuestos, gasto, crédito y la explicación de cada déficit."),
			fases=("social",), estado=lambda: _estado_economia(s)),
		Seccion("rutas", tr("Rutas"), lambda: vista_rutas(s), tr("Rutas de suministro y de comercio: crear, cambiar la carga, interrumpir, restablecer y cerrar."),
			fases=("social",), estado=lambda: _estado_rutas(s)),
	]
