"""Pantallas del espacio: diseños, naves y astilleros, misiones, colonias, megaproyectos, dominios y ascensión.

Todo se hace con listas y formularios: un diseño de nave es una lista de componentes con sus
cantidades, y antes de aceptar cualquier cosa se puede oír qué pasará («Falta potencia: los
componentes piden 120 y el reactor da 80»). Nada depende de ver un dibujo.
"""

from __future__ import annotations

from typing import Any

from ..nucleo import espacio_comun as EC
from ..nucleo import estado as E
from ..nucleo import universo
from ..nucleo.i18n import es, numero, tr
from ..nucleo.sistemas import colonizacion, dominios, ingenieria, megaestructuras, misiones
from . import textos
from .modelo import Accion, Campo, Documento, Seccion, Vista
from .sesion import Sesion
from .vistas_general import notas
from .vistas_universo import distancia_texto, informe_colonizacion, nivel, nombre_lugar

# Órdenes del núcleo que tienen pantalla en este módulo (lo comprueba una prueba).
ORDENES_CUBIERTAS = (
	"crear_diseno", "modificar_diseno", "retirar_diseno", "construir_nave", "reconvertir_nave", "desguazar_nave", "recuperar_restos",
	"planificar_mision", "lanzar_mision", "abortar_mision", "limpiar_orbita",
	"fundar_colonia", "evacuar_colonia", "reforzar_colonia",
	"iniciar_megaproyecto", "pausar_megaproyecto", "reanudar_megaproyecto", "desmantelar_megaestructura",
	"agregar_dominio", "crear_sector", "desagregar_dominio", "ordenar_dominio", "enviar_expedicion_intergalactica", "conceder_independencia", "elegir_ascension",
)

NINGUNO = ""
TIPOS_COMPONENTE = ("casco", "propulsion", "energia", "combustible", "sensores", "comunicaciones", "soporte_vital", "carga", "proteccion", "ciencia", "armamento", "colonizacion", "habitat")
NOMBRE_COMPONENTE = {"casco": es("Casco"), "propulsion": es("Propulsión"), "energia": es("Energía"), "combustible": es("Depósitos de combustible"), "sensores": es("Sensores"),
	"comunicaciones": es("Comunicaciones"), "soporte_vital": es("Soporte vital"), "carga": es("Bodega de carga"), "proteccion": es("Protección"), "ciencia": es("Módulos científicos"),
	"armamento": es("Armamento"), "colonizacion": es("Módulos de colonización"), "habitat": es("Módulos habitables")}
NOMBRE_PROPOSITO = {"satelite": es("Satélite"), "sonda": es("Sonda"), "tripulada": es("Nave tripulada"), "transporte": es("Transporte"), "colonizadora": es("Nave colonizadora"), "minera": es("Nave minera"),
	"militar": es("Nave militar"), "estacion": es("Estación"), "generacional": es("Nave generacional"), "exploracion": es("Nave de exploración")}
NOMBRE_ESTADO_MISION = {"preparando": es("preparándose"), "en_camino": es("en camino"), "en_destino": es("en el destino"), "regresando": es("regresando"), "completada": es("completada"), "fracasada": es("fracasada")}
# Cifras de un diseño que se leen en su ficha: clave, frase y decimales.
CIFRAS_FICHA = (
	("masa_total", es("Masa total con combustible: {n} toneladas"), 0), ("masa_seca", es("Masa en seco: {n} toneladas"), 0), ("volumen_usado", es("Volumen ocupado: {n}"), 0),
	("volumen_casco", es("Volumen del casco: {n}"), 0), ("potencia_generada", es("Potencia generada: {n}"), 0), ("potencia_pedida", es("Potencia que piden los componentes: {n}"), 0),
	("calor_generado", es("Calor generado: {n}"), 0), ("disipacion", es("Calor que se disipa: {n}"), 0), ("delta_v", es("Delta-v: {n} kilómetros por segundo"), 1),
	("aceleracion", es("Aceleración: {n}"), 2), ("crucero_c", es("Velocidad de crucero: {n} veces la de la luz"), 3), ("ftl", es("Velocidad superlumínica: {n} años luz por año"), 1),
	("autonomia", es("Autonomía del soporte vital: {n} turnos"), 0), ("tripulacion", es("Tripulación: {n}"), 0), ("carga", es("Capacidad de carga: {n}"), 0),
	("pasajeros", es("Plazas de pasaje: {n}"), 0), ("colonos", es("Colonos que puede llevar: {n}"), 0), ("sensores", es("Sensores: {n}"), 0), ("comunicaciones", es("Comunicaciones: {n}"), 0),
	("ciencia", es("Ciencia: {n}"), 0), ("ataque", es("Ataque: {n}"), 0), ("defensa", es("Defensa: {n}"), 0), ("coste_valor", es("Valor de construcción: {n}"), 0), ("mantenimiento", es("Mantenimiento por turno: {n}"), 1),
)
ALCANCES = {0: es("ninguno"), 1: es("órbita del propio mundo"), 2: es("otros mundos del sistema"), 3: es("otras estrellas"), 4: es("otras galaxias")}


# --- Ayudas ---------------------------------------------------------------------------------

def _sin_pueblo(s: Sesion) -> str:
	return "" if s.jugador is not None else tr("Hace falta una civilización para eso.")


def _propios(s: Sesion) -> list[E.Asentamiento]:
	jugador = s.jugador
	return s.partida.asentamientos_de(jugador.id) if jugador is not None else []


def _opciones_propios(s: Sesion, excepto: str = "") -> list[tuple[str, str]]:
	return [(a.id, tr("{lugar}, en {mundo}", lugar=a.nombre, mundo=nombre_lugar(s, a.cuerpo))) for a in _propios(s) if a.id != excepto]


def _astilleros(s: Sesion) -> list[tuple[str, str]]:
	return [(a.id, tr("{lugar}: {n} toneladas por turno", lugar=a.nombre, n=textos.cantidad(ingenieria.capacidad_astillero(s.mundo, a)))) for a in _propios(s) if ingenieria.capacidad_astillero(s.mundo, a) > 0]


def _naves(s: Sesion) -> list[dict[str, Any]]:
	jugador = s.jugador
	return sorted(ingenieria.naves_de(s.mundo, jugador.id), key=lambda n: n["id"]) if jugador is not None else []


def _naves_libres(s: Sesion) -> list[tuple[str, str]]:
	return [(n["id"], tr("{nave}, {diseno}, en {lugar}", nave=n["nombre"], diseno=n["diseno"], lugar=nombre_lugar(s, n["lugar"]))) for n in _naves(s) if not n["mision"] and n["cantidad"] > 0]


def _lugar_de_naves(s: Sesion, ids: Any) -> str:
	"""Lugar de la primera nave elegida: de ahí sale una misión."""
	for identificador in ids or []:
		nave = s.partida.naves.get(identificador)
		if nave is not None:
			return nave.lugar
	return ""


def _nombre_componente(s: Sesion, identificador: str) -> str:
	return textos.nombre(s.contenido, "componentes", identificador)


def _plausibilidad(especulativa: Any) -> str:
	return tr("especulativa") if especulativa else tr("físicamente plausible")


def _texto_cifras(cifras: dict[str, Any], todas: bool = False) -> list[str]:
	"""Las cifras de un diseño en frases; sin ``todas`` solo las que no valen cero."""
	lineas = []
	for clave, frase, decimales in CIFRAS_FICHA:
		valor = float(cifras.get(clave, 0.0) or 0.0)
		if todas or abs(valor) > 1e-9:
			lineas.append(tr(frase, n=numero(round(valor, decimales), decimales)) + ".")
	lineas.append(tr("Alcance: {alcance}.", alcance=tr(ALCANCES.get(int(float(cifras.get("alcance_ambito", 0.0) or 0.0)), "ninguno"))))
	marcas = [textos.clave_legible(m) for m in ingenieria.MARCAS if cifras.get(m)]
	if marcas:
		lineas.append(tr("Capacidades especiales: {lista}.", lista=", ".join(marcas)))
	return lineas


def _texto_evaluacion(s: Sesion, informe: dict[str, Any]) -> str:
	"""Resultado de evaluar un diseño: si vale, qué problemas tiene y sus cifras principales."""
	lineas = []
	if informe.get("valido"):
		lineas.append(tr("El diseño es válido."))
	else:
		lineas.append(tr("El diseño tiene {n} problemas y no se puede construir así:", n=len(informe.get("problemas", []))))
		lineas.append(notas(informe.get("problemas")))
	if informe.get("avisos"):
		lineas.append(tr("Avisos:"))
		lineas.append(notas(informe["avisos"]))
	lineas.extend(_texto_cifras(informe.get("cifras", {})))
	if informe.get("coste"):
		lineas.append(tr("Materiales por unidad: {lista}.", lista=textos.lista_recursos(informe["coste"], s.contenido)))
	return "\n".join(t for t in lineas if t)


def _texto_plan(s: Sesion, plan: dict[str, Any]) -> str:
	"""Un plan de misión en palabras: si es viable, cuánto tarda, qué gasta y qué riesgos tiene."""
	lineas = []
	if plan.get("viable"):
		lineas.append(tr("La misión es viable."))
	else:
		lineas.append(tr("La misión no es viable:"))
		lineas.append(notas(plan.get("motivos")))
	if plan.get("turnos"):
		lineas.append(tr("Viaje de ida: {turnos} turnos. Vuelta: {vuelta} turnos. Espera de la ventana de lanzamiento: {espera} turnos.", turnos=plan["turnos"], vuelta=plan.get("turnos_vuelta", 0), espera=plan.get("espera", 0)))
	if plan.get("unidad"):
		lineas.append(tr("Distancia: {distancia}.", distancia=distancia_texto(float(plan.get("distancia", 0.0)), plan["unidad"])))
	if plan.get("dv_pedido"):
		lineas.append(tr("El viaje pide {pedido} de delta-v y las naves tienen {tienen}.", pedido=numero(round(plan["dv_pedido"], 1), 1), tienen=numero(round(plan.get("dv_disponible", 0.0), 1), 1)))
	if plan.get("combustible"):
		lineas.append(tr("Gastará el {n} de los depósitos.", n=textos.fraccion(min(1.0, float(plan["combustible"])))))
	if plan.get("coste"):
		lineas.append(tr("Se cargará en el origen: {lista}.", lista=textos.lista_recursos(plan["coste"], s.contenido)))
	if plan.get("retardo"):
		lineas.append(tr("Las noticias tardarán {n} turnos en llegar.", n=plan["retardo"]))
	if plan.get("riesgos"):
		lineas.append(tr("Riesgos:"))
		lineas.append(notas(plan["riesgos"]))
	return "\n".join(t for t in lineas if t)


# --- Diseños ---------------------------------------------------------------------------------

def _disenos(s: Sesion, con_retirados: bool = True) -> list[E.Diseno]:
	jugador = s.jugador
	if jugador is None:
		return []
	return sorted((d for d in s.partida.disenos.values() if d.faccion == jugador.id and (con_retirados or not d.retirado)), key=lambda d: d.id)


def _ficha_diseno(s: Sesion, identificador: str) -> str:
	if identificador not in s.partida.disenos:
		return ""
	ficha = ingenieria.ficha_diseno(s.mundo, identificador)
	lineas = [tr("{nombre}. Propósito: {proposito}.", nombre=ficha["nombre"], proposito=tr(NOMBRE_PROPOSITO.get(ficha["proposito"], ficha["proposito"] or "sin definir")))]
	if ficha["retirado"]:
		lineas.append(tr("Diseño retirado: ya no se construye."))
	lineas.append(tr("Válido.") if ficha["valido"] else tr("Tiene problemas y no se puede construir:"))
	for nota in ficha["detalle"]:
		prefijo = tr("Problema") if nota.get("clase") == "problema" else tr("Aviso")
		lineas.append(f"{prefijo}: {textos.rellenar(str(nota.get('texto', '')), nota.get('huecos'))}")
	lineas.append(tr("Componentes: {lista}.", lista=", ".join(f"{c['cantidad']} × {tr(c['nombre'])}" for c in ficha["componentes"]) or tr("ninguno")))
	lineas.extend(_texto_cifras(ficha["cifras"]))
	if ficha["coste"]:
		lineas.append(tr("Materiales por unidad: {lista}.", lista=textos.lista_recursos(ficha["coste"], s.contenido)))
	lineas.append(tr("Prototipo construido: {hecho}. Unidades en servicio: {n}.", hecho=textos.si_no(ficha["prototipo_hecho"]), n=ficha["unidades"]))
	return "\n".join(lineas)


def _opciones_componente(s: Sesion, tipo: str = "") -> list[tuple[str, str]]:
	jugador = s.jugador
	if jugador is None:
		return []
	lista = [(c["id"], tr(c["nombre"]) + (tr(" (especulativo)") if c["especulativo"] else "")) for c in ingenieria.componentes_disponibles(s.mundo, jugador, tipo) if c["disponible"]]
	return sorted(lista, key=lambda par: par[1].lower())


def _detalle_componente(s: Sesion, identificador: Any) -> str:
	datos = s.contenido.de("componentes").get(str(identificador))
	if not datos:
		return tr("No se añade ningún componente de esta clase.")
	lineas = [tr(datos.get("descripcion", "")) if datos.get("descripcion") else "",
		tr("Masa {masa}, volumen {volumen}, potencia {potencia}, calor {calor}.", masa=numero(datos.get("masa", 0.0), 1), volumen=numero(datos.get("volumen", 0.0), 1),
			potencia=numero(datos.get("potencia", 0.0), 1), calor=numero(datos.get("calor", 0.0), 1))]
	if datos.get("atributos"):
		lineas.append(tr("Aporta: {lista}.", lista=textos.efectos(datos["atributos"])))
	if datos.get("coste"):
		lineas.append(tr("Cuesta: {lista}.", lista=textos.lista_recursos(datos["coste"], s.contenido)))
	lineas.append(tr("Física: {clase}.", clase=_plausibilidad(datos.get("fisica") == "ficcion")))
	return "\n".join(t for t in lineas if t)


def _componentes_a_medida(valores: dict[str, Any]) -> dict[str, int]:
	componentes: dict[str, int] = {}
	for tipo in TIPOS_COMPONENTE:
		elegido = valores.get(f"comp_{tipo}")
		if elegido:
			componentes[str(elegido)] = componentes.get(str(elegido), 0) + max(1, int(valores.get(f"n_{tipo}", 1) or 1))
	return componentes


def _componentes_modificados(valores: dict[str, Any]) -> dict[str, int]:
	componentes: dict[str, int] = {}
	for clave, valor in valores.items():
		if clave.startswith("c:") and int(valor or 0) > 0:
			componentes[clave[2:]] = int(valor)
	nuevo = valores.get("nuevo")
	if nuevo:
		componentes[str(nuevo)] = componentes.get(str(nuevo), 0) + max(1, int(valores.get("nuevo_n", 1) or 1))
	return componentes


def _opciones_proposito() -> list[tuple[str, str]]:
	return [(p, tr(NOMBRE_PROPOSITO[p])) for p in ingenieria.PROPOSITOS]


def _plantillas(s: Sesion, proposito: Any) -> list[dict[str, Any]]:
	jugador = s.jugador
	return ingenieria.plantillas(s.mundo, jugador, str(proposito or "")) if jugador is not None else []


def vista_componentes(s: Sesion) -> Vista:
	"""Catálogo de componentes de nave, con lo que falta para los que aún no se pueden usar."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		return ingenieria.componentes_disponibles(s.mundo, jugador) if jugador is not None else []

	def filas() -> list[tuple[str, list[str]]]:
		return [(c["id"], [tr(c["nombre"]), tr(NOMBRE_COMPONENTE.get(c["tipo"], c["tipo"])), tr("disponible") if c["disponible"] else tr("no disponible"), numero(c["masa"], 1), _plausibilidad(c["especulativo"])])
			for c in sorted(lista(), key=lambda c: (c["tipo"], not c["disponible"], c["id"]))]

	def detalle(identificador: str) -> str:
		for c in lista():
			if c["id"] == identificador:
				texto = _detalle_componente(s, identificador)
				if not c["disponible"]:
					texto += "\n" + tr("Todavía no puedes usarlo:") + "\n" + notas(c["motivos"])
				return texto
		return ""

	return Vista("componentes_nave", tr("Componentes de nave"), [tr("Componente"), tr("Clase"), tr("Estado"), tr("Masa"), tr("Física")], filas, detalle,
		ayuda=tr("Todas las piezas con las que se montan naves, sondas y estaciones. Las que no están disponibles dicen qué tecnología falta. F3 filtra por nombre o por clase."),
		vacia=tr("No hay componentes."))


def vista_disenos(s: Sesion) -> Vista:
	"""Diseños de naves, sondas y estaciones."""

	def filas() -> list[tuple[str, list[str]]]:
		lista = []
		for d in _disenos(s):
			estado = tr("retirado") if d.retirado else (tr("válido") if d.valido else tr("{n} problemas", n=len(d.problemas)))
			unidades = sum(n.cantidad for n in s.partida.naves.values() if n.diseno == d.id)
			lista.append((d.id, [d.nombre, tr(NOMBRE_PROPOSITO.get(d.proposito, d.proposito or "sin definir")), estado, str(unidades), numero(round(float(d.cifras.get("masa_total", 0.0)))),
				numero(round(float(d.cifras.get("delta_v", 0.0)), 1), 1), tr(ALCANCES.get(int(float(d.cifras.get("alcance_ambito", 0.0) or 0.0)), "ninguno"))]))
		return lista

	def puede_construir(identificador: str | None) -> str:
		diseno = s.partida.disenos.get(str(identificador))
		if diseno is None:
			return tr("Elige un diseño.")
		if diseno.retirado:
			return tr("El diseño {nombre} está retirado.", nombre=diseno.nombre)
		if not diseno.valido:
			return tr("El diseño {nombre} tiene problemas: mira su ficha y modifícalo.", nombre=diseno.nombre)
		if not _astilleros(s):
			return tr("Ningún asentamiento tuyo tiene astillero ni instalaciones espaciales para montar naves.")
		return ""

	def campos_modificar(identificador: str | None) -> list[Campo]:
		diseno = s.partida.disenos.get(str(identificador))
		campos = []
		for componente, cantidad in sorted(diseno.componentes.items()) if diseno else []:
			campos.append(Campo(f"c:{componente}", tr("Cantidad de {componente}", componente=_nombre_componente(s, componente)), "entero", defecto=cantidad, minimo=0, maximo=200,
				ayuda=tr("Cuántos lleva el diseño. Con cero se quita.")))
		campos.append(Campo("nuevo", tr("Añadir otro componente"), "opcion", [(NINGUNO, tr("No añadir nada"))] + _opciones_componente(s), NINGUNO, obligatorio=False,
			ayuda=tr("Elige una pieza más para el diseño, de cualquier clase."), detalle=lambda valor, _v: _detalle_componente(s, valor)))
		campos.append(Campo("nuevo_n", tr("Cuántos añadir"), "entero", defecto=1, minimo=1, maximo=200, ayuda=tr("Unidades del componente nuevo.")))
		return campos

	def previa_modificar(identificador: str | None, valores: dict[str, Any]) -> str:
		diseno = s.partida.disenos.get(str(identificador))
		if diseno is None or s.jugador is None:
			return ""
		return _texto_evaluacion(s, ingenieria.evaluar(s.mundo, s.jugador, _componentes_modificados(valores), diseno.proposito))

	def comparar(identificador: str | None) -> Documento:
		ids = [d.id for d in _disenos(s, False)]
		if identificador in ids:
			ids.remove(str(identificador))
			ids.insert(0, str(identificador))
		tabla = ingenieria.comparar_disenos(s.mundo, ids[:6])
		lineas = [tr("Se comparan: {lista}.", lista=", ".join(tabla["columnas"]))]
		frases = {clave: frase for clave, frase, _d in CIFRAS_FICHA}
		for fila in tabla["filas"]:
			nombre = tr(frases.get(fila["clave"], fila["clave"]), n="").split(":")[0]
			lineas.append(f"{nombre}: " + "; ".join(f"{columna} {numero(round(float(valor), 1), 1)}" for columna, valor in zip(tabla["columnas"], fila["valores"], strict=False)) + ".")
		return Documento(tr("Comparación de diseños"), "\n".join(lineas))

	def campos_plantilla(_identificador: str | None) -> list[Campo]:
		def variantes(valores: dict[str, Any]) -> list[tuple[int, str]]:
			return [(i, tr("Variante {n}: masa {masa}, delta-v {dv}, valor {valor}", n=i + 1, masa=numero(round(float(p["cifras"].get("masa_total", 0.0)))),
				dv=numero(round(float(p["cifras"].get("delta_v", 0.0)), 1), 1), valor=numero(round(float(p["cifras"].get("coste_valor", 0.0))))))
				for i, p in enumerate(_plantillas(s, valores.get("proposito")))]

		def detalle_variante(valor: Any, valores: dict[str, Any]) -> str:
			lista = _plantillas(s, valores.get("proposito"))
			if valor is None or int(valor) >= len(lista):
				return ""
			plantilla = lista[int(valor)]
			return tr("Componentes: {lista}.", lista=", ".join(f"{n} × {_nombre_componente(s, c)}" for c, n in sorted(plantilla["componentes"].items()))) + "\n" + "\n".join(_texto_cifras(plantilla["cifras"]))

		return [
			Campo("nombre", tr("Nombre del diseño"), "texto", ayuda=tr("Un nombre que no tengas ya en otro diseño.")),
			Campo("proposito", tr("Para qué es"), "opcion", _opciones_proposito(), "satelite", ayuda=tr("El propósito decide qué piezas lleva la plantilla.")),
			Campo("variante", tr("Variante sugerida"), "opcion", variantes, 0, ayuda=tr("Hasta tres propuestas válidas con lo que tienes, de la más avanzada a la más modesta. Si no sale ninguna, te falta alguna tecnología o pieza."),
				detalle=detalle_variante),
		]

	def orden_plantilla(_identificador: str | None, valores: dict[str, Any]) -> dict[str, Any]:
		lista = _plantillas(s, valores.get("proposito"))
		indice = valores.get("variante")
		componentes = lista[int(indice)]["componentes"] if indice is not None and int(indice) < len(lista) else {}
		return {"tipo": "crear_diseno", "nombre": valores.get("nombre", ""), "componentes": dict(componentes), "proposito": valores.get("proposito", "")}

	def previa_plantilla(_identificador: str | None, valores: dict[str, Any]) -> str:
		lista = _plantillas(s, valores.get("proposito"))
		indice = valores.get("variante")
		if indice is None or int(indice) >= len(lista) or s.jugador is None:
			return tr("No hay ninguna plantilla válida para ese propósito con las tecnologías y piezas que tienes.")
		return _texto_evaluacion(s, ingenieria.evaluar(s.mundo, s.jugador, lista[int(indice)]["componentes"], str(valores.get("proposito", ""))))

	def campos_medida(_identificador: str | None) -> list[Campo]:
		campos = [Campo("nombre", tr("Nombre del diseño"), "texto", ayuda=tr("Un nombre que no tengas ya en otro diseño.")),
			Campo("proposito", tr("Para qué es"), "opcion", _opciones_proposito(), "satelite", ayuda=tr("Sirve para avisarte de lo que le falte para ese uso."))]
		for tipo in TIPOS_COMPONENTE:
			nombre = tr(NOMBRE_COMPONENTE[tipo])
			campos.append(Campo(f"comp_{tipo}", nombre, "opcion", [(NINGUNO, tr("Ninguno"))] + _opciones_componente(s, tipo), NINGUNO, obligatorio=False,
				ayuda=tr("Pieza de esta clase que llevará el diseño. Después podrás añadir más con «Modificar»."), detalle=lambda valor, _v: _detalle_componente(s, valor)))
			campos.append(Campo(f"n_{tipo}", tr("Cantidad de {clase}", clase=nombre.lower()), "entero", defecto=1, minimo=1, maximo=200, ayuda=tr("Cuántas piezas de esa clase.")))
		return campos

	def previa_medida(_identificador: str | None, valores: dict[str, Any]) -> str:
		if s.jugador is None:
			return ""
		componentes = _componentes_a_medida(valores)
		if not componentes:
			return tr("Todavía no has elegido ningún componente.")
		return _texto_evaluacion(s, ingenieria.evaluar(s.mundo, s.jugador, componentes, str(valores.get("proposito", ""))))

	sin_pueblo = lambda _i: _sin_pueblo(s)  # noqa: E731
	return Vista("disenos", tr("Diseños de naves"), [tr("Diseño"), tr("Propósito"), tr("Estado"), tr("Unidades"), tr("Masa"), tr("Delta-v"), tr("Alcance")], filas, lambda i: _ficha_diseno(s, i), [
		Accion("construir_nave", tr("Construir"), tr("Encarga unidades de este diseño en un astillero. La primera es siempre un prototipo, más caro y lento."), disponible=puede_construir,
			campos=lambda _i: [Campo("asentamiento", tr("Astillero"), "opcion", _astilleros(s), ayuda=tr("Asentamiento que montará las naves con sus materiales.")),
				Campo("cantidad", tr("Unidades"), "entero", defecto=1, minimo=1, maximo=100, ayuda=tr("Cuántas construir."))],
			orden=lambda i, v: {"tipo": "construir_nave", "diseno": i, "asentamiento": v.get("asentamiento"), "cantidad": v.get("cantidad", 1)}, titulo=tr("Construir naves")),
		Accion("modificar_diseno", tr("Modificar"), tr("Cambia las cantidades de los componentes o añade uno nuevo. Antes de aceptar puedes oír cómo queda."), campos=campos_modificar, previa=previa_modificar,
			orden=lambda i, v: {"tipo": "modificar_diseno", "diseno": i, "componentes": _componentes_modificados(v)}, titulo=tr("Modificar diseño")),
		Accion("comparar_disenos", tr("Comparar con los demás"), tr("Lee las cifras de este diseño junto a las de tus otros diseños en uso."), abrir=comparar),
		Accion("retirar_diseno", tr("Retirar"), tr("Deja de construirse. Las naves que ya existen siguen en servicio."), orden=lambda i, _v: {"tipo": "retirar_diseno", "diseno": i},
			confirmar=lambda i, _v: tr("¿Retirar el diseño {nombre}? No se podrán construir más unidades.", nombre=s.partida.disenos[str(i)].nombre if str(i) in s.partida.disenos else "")),
		Accion("crear_diseno_plantilla", tr("Nuevo diseño sugerido"), tr("Crea un diseño válido a partir de una plantilla para un propósito: satélite, sonda, transporte, colonizadora..."), necesita_fila=False,
			disponible=sin_pueblo, campos=campos_plantilla, previa=previa_plantilla, orden=orden_plantilla, titulo=tr("Diseño sugerido")),
		Accion("crear_diseno", tr("Nuevo diseño a medida"), tr("Elige tú cada pieza: casco, propulsión, energía, depósitos y lo demás. Puedes oír la validación antes de aceptar."), necesita_fila=False,
			disponible=sin_pueblo, campos=campos_medida, previa=previa_medida,
			orden=lambda _i, v: {"tipo": "crear_diseno", "nombre": v.get("nombre", ""), "componentes": _componentes_a_medida(v), "proposito": v.get("proposito", "")}, titulo=tr("Diseño a medida")),
		Accion("ver_componentes", tr("Catálogo de componentes"), tr("Todas las piezas, las que puedes usar y las que no, con lo que falta."), necesita_fila=False, abrir=lambda _i: vista_componentes(s)),
	], ayuda=tr("Tus diseños de naves, sondas y estaciones. Un diseño es una lista de componentes; el juego calcula masa, potencia, calor, delta-v y alcance, y explica qué falla. Tener la tecnología no crea naves: hay que diseñarlas y construirlas."),
		vacia=tr("No tienes ningún diseño. Crea uno con «Nuevo diseño sugerido»."))


# --- Naves, astilleros y restos ----------------------------------------------------------------

def _tipos_mision() -> list[tuple[str, str]]:
	return [(t, tr(misiones.NOMBRE_TIPO.get(t, t))) for t in misiones.TIPOS if t != "expedicion_intergalactica"]


def _destinos(s: Sesion, nave_id: str, tipo: Any) -> list[dict[str, Any]]:
	"""Destinos posibles de una nave para un tipo de misión, con el propio mundo si la misión es orbital."""
	jugador = s.jugador
	nave = s.partida.naves.get(nave_id)
	if jugador is None or nave is None or not tipo:
		return []
	lista = []
	definicion = misiones.TIPOS.get(str(tipo))
	propio = EC.id_cuerpo(EC.lugar_universal(s.mundo, nave.lugar))
	if definicion and "orbita" in definicion[1] and propio:
		plan = misiones.planificar(s.mundo, jugador, str(tipo), [nave_id], nave.lugar, propio)
		lista.append({"id": propio, "viable": plan["viable"], "turnos": plan["turnos"], "motivos": plan["motivos"], "orbita": True})
	if str(tipo) in ("transporte", "abastecimiento", "rescate", "evacuacion"):
		# Estas misiones van a un asentamiento, no a un mundo: se ofrecen los propios (y solo ellos; un mundo sin
		# asentamiento el motor lo rechazaría siempre).
		lista = []
		for destino in sorted(s.partida.asentamientos_de(jugador.id), key=lambda a: a.id):
			if destino.id == nave.lugar:
				continue
			plan = misiones.planificar(s.mundo, jugador, str(tipo), [nave_id], nave.lugar, destino.id)
			lista.append({"id": destino.id, "viable": plan["viable"], "turnos": plan["turnos"], "motivos": plan["motivos"]})
		lista.sort(key=lambda d: (not d["viable"], d["turnos"], d["id"]))
		return lista
	lista.extend(misiones.destinos_alcanzables(s.mundo, jugador, nave_id, str(tipo)))
	return lista


def _campos_mision(s: Sesion, nave_id: str) -> list[Campo]:
	nave = s.partida.naves.get(nave_id)
	origen = s.partida.asentamientos.get(nave.lugar) if nave else None

	def opciones_destino(valores: dict[str, Any]) -> list[tuple[str, str]]:
		opciones = []
		for d in _destinos(s, nave_id, valores.get("mision")):
			nombre = tr("Órbita de {mundo}", mundo=nombre_lugar(s, d["id"])) if d.get("orbita") else nombre_lugar(s, d["id"])
			estado = tr("{n} turnos", n=d["turnos"]) if d["viable"] else tr("no viable")
			opciones.append((d["id"], f"{nombre}: {estado}"))
		return opciones

	def detalle_destino(valor: Any, valores: dict[str, Any]) -> str:
		for d in _destinos(s, nave_id, valores.get("mision")):
			if d["id"] == valor:
				return tr("Se puede llegar.") if d["viable"] else notas(d["motivos"])
		return ""

	recursos = [(NINGUNO, tr("Nada"))] + (textos.opciones_recursos(s.contenido, sorted(origen.inventario)) if origen else [])
	return [
		Campo("mision", tr("Clase de misión"), "opcion", _tipos_mision(), "exploracion", ayuda=tr("Qué va a hacer la nave. Cada clase pide unas capacidades: una colonizadora necesita módulos de colonización, una sonda sensores...")),
		Campo("destino", tr("Destino"), "opcion", opciones_destino, ayuda=tr("Lugares conocidos, con los turnos de viaje o el aviso de que no se llega. F1 dice por qué."), detalle=detalle_destino),
		Campo("pasajeros", tr("Pasajeros"), "entero", defecto=0, minimo=0, maximo=10_000_000, obligatorio=False, ayuda=tr("Personas que viajan, si la nave tiene plazas.")),
		Campo("colonos", tr("Colonos"), "entero", defecto=0, minimo=0, maximo=10_000_000, obligatorio=False, ayuda=tr("Colonos para fundar un asentamiento, en misiones de colonización.")),
		Campo("recurso", tr("Carga"), "opcion", recursos, NINGUNO, obligatorio=False, ayuda=tr("Recurso que se carga en el origen para llevarlo al destino.")),
		Campo("cantidad", tr("Cantidad de carga"), "decimal", defecto=0, minimo=0, obligatorio=False, ayuda=tr("Unidades del recurso elegido.")),
		Campo("llevar_a", tr("Llevar a"), "opcion", [(NINGUNO, tr("No procede"))] + _opciones_propios(s), NINGUNO, obligatorio=False, ayuda=tr("En rescates y evacuaciones, el asentamiento que acoge a la gente.")),
		Campo("estancia", tr("Turnos de estancia en el destino"), "entero", defecto=0, minimo=0, maximo=500, obligatorio=False, ayuda=tr("Cuánto se queda antes de volver, en misiones de ida y vuelta.")),
		Campo("esperar_ventana", tr("Esperar la mejor ventana de lanzamiento"), "si_no", defecto=True, ayuda=tr("En el modo de física clásica, esperar la ventana ahorra combustible; no esperar cuesta más delta-v.")),
	]


def _datos_mision(valores: dict[str, Any]) -> dict[str, Any]:
	datos: dict[str, Any] = {"esperar_ventana": bool(valores.get("esperar_ventana", True))}
	for clave in ("pasajeros", "colonos", "estancia"):
		if valores.get(clave):
			datos[clave] = float(valores[clave]) if clave != "estancia" else int(valores[clave])
	if valores.get("recurso") and valores.get("cantidad"):
		datos["carga"] = {str(valores["recurso"]): float(valores["cantidad"])}
	if valores.get("llevar_a"):
		datos["llevar_a"] = valores["llevar_a"]
	return datos


def _orden_mision(s: Sesion, tipo_orden: str, nave_id: str | None, valores: dict[str, Any]) -> dict[str, Any]:
	nave = s.partida.naves.get(str(nave_id))
	return {"tipo": tipo_orden, "mision": valores.get("mision", ""), "naves": [nave_id] if nave_id else [], "origen": nave.lugar if nave else "", "destino": valores.get("destino") or "", "datos": _datos_mision(valores)}


def _previa_mision(s: Sesion, nave_id: str | None, valores: dict[str, Any]) -> str:
	jugador = s.jugador
	nave = s.partida.naves.get(str(nave_id))
	if jugador is None or nave is None or not valores.get("destino"):
		return tr("Elige una clase de misión y un destino.")
	return _texto_plan(s, misiones.planificar(s.mundo, jugador, str(valores.get("mision", "")), [nave.id], nave.lugar, str(valores["destino"]), _datos_mision(valores)))


def vista_colas(s: Sesion) -> Vista:
	"""Pedidos en los astilleros, con su avance y lo que los tiene parados."""

	def filas() -> list[tuple[str, list[str]]]:
		lista = []
		for asentamiento in _propios(s):
			for pedido in ingenieria.cola_astillero(s.mundo, asentamiento.id):
				clase = tr("reconversión") if pedido.get("reconvertir") else (tr("prototipo") if pedido.get("prototipo") else tr("serie"))
				parada = _motivo_de_parada(str(pedido.get("parada_por"))) if pedido.get("parada_por") else tr("en marcha")
				lista.append((pedido["id"], [pedido["nombre"], asentamiento.nombre, clase, tr("{hechas} de {total}", hechas=pedido.get("hechas", 0), total=pedido.get("cantidad", 1)),
					textos.fraccion(min(1.0, float(pedido.get("progreso", 0.0)))), parada]))
		return lista

	def detalle(identificador: str) -> str:
		for fila_id, celdas in filas():
			if fila_id == identificador:
				return tr("{diseno} en el astillero de {lugar}: {clase}. Hechas {hechas}. Avance de la unidad en curso: {avance}. Estado: {estado}.", diseno=celdas[0], lugar=celdas[1], clase=celdas[2], hechas=celdas[3], avance=celdas[4], estado=celdas[5])
		return ""

	return Vista("colas_astillero", tr("Colas de los astilleros"), [tr("Diseño"), tr("Astillero"), tr("Clase"), tr("Unidades"), tr("Avance"), tr("Estado")], filas, detalle,
		ayuda=tr("Lo que están montando tus astilleros. La construcción gasta materiales reales del asentamiento cada turno; si faltan, el pedido se para y dice por qué."),
		vacia=tr("No hay nada en construcción en ningún astillero."))


def vista_restos(s: Sesion) -> Vista:
	"""Restos de naves que se pueden recuperar."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		if jugador is None:
			return []
		return [dict(r, id=identificador) for identificador, r in sorted(s.partida.restos.items()) if r.get("origen") == jugador.id or nivel(s, EC.lugar_universal(s.mundo, str(r.get("lugar", "")))) > 0]

	def filas() -> list[tuple[str, list[str]]]:
		return [(r["id"], [tr(str(r.get("nombre") or "Restos")), nombre_lugar(s, EC.lugar_universal(s.mundo, str(r.get("lugar", "")))), textos.cantidad(sum(r.get("materiales", {}).values())),
			tr("propios") if r.get("origen") == s.jugador.id else tr("ajenos")]) for r in lista()]

	def detalle(identificador: str) -> str:
		restos = s.partida.restos.get(identificador)
		if restos is None:
			return ""
		lineas = [tr("Restos en {lugar}. Materiales recuperables: {lista}.", lugar=nombre_lugar(s, EC.lugar_universal(s.mundo, str(restos.get("lugar", "")))), lista=textos.lista_recursos(restos.get("materiales", {}), s.contenido))]
		if restos.get("origen") != s.jugador.id and restos.get("tecnologias"):
			lineas.append(tr("Son de otra civilización: estudiarlos puede revelar algo de su tecnología."))
		lineas.append(tr("Para recuperarlos hace falta un asentamiento tuyo en el mismo mundo o una nave libre con bodega en el lugar."))
		return "\n".join(lineas)

	return Vista("restos", tr("Restos recuperables"), [tr("Restos"), tr("Lugar"), tr("Materiales"), tr("Origen")], filas, detalle, [
		Accion("recuperar_restos", tr("Recuperar"), tr("Recupera parte de los materiales y, si son ajenos, quizá pistas de su tecnología."),
			campos=lambda _i: [Campo("asentamiento", tr("Asentamiento que recibe lo recuperado"), "opcion", _opciones_propios(s), ayuda=tr("Adónde van los materiales."))],
			orden=lambda i, v: {"tipo": "recuperar_restos", "restos": i, "asentamiento": v.get("asentamiento")}, titulo=tr("Recuperar restos")),
	], ayuda=tr("Naves perdidas, propias o ajenas, cuyos materiales se pueden salvar."), vacia=tr("No hay restos conocidos."))


def vista_naves(s: Sesion) -> Vista:
	"""Naves en servicio."""

	def filas() -> list[tuple[str, list[str]]]:
		return [(n["id"], [n["nombre"], n["diseno"], str(n["cantidad"]), nombre_lugar(s, n["lugar"]), textos.fraccion(n["estado"]), textos.fraccion(n["combustible"]),
			tr("en el astillero") if n["mision"] == "astillero" else (tr("en misión") if n["mision"] else tr("libre"))]) for n in _naves(s)]

	def detalle(identificador: str) -> str:
		nave = s.partida.naves.get(identificador)
		if nave is None:
			return ""
		diseno = s.partida.disenos.get(nave.diseno)
		lineas = [tr("{nave}: {cantidad} unidades del diseño {diseno}, en {lugar}.", nave=nave.nombre, cantidad=nave.cantidad, diseno=diseno.nombre if diseno else tr("desconocido"), lugar=nombre_lugar(s, nave.lugar)),
			tr("Estado {estado}, combustible {combustible}, suministros {suministros}, moral {moral}.", estado=textos.fraccion(nave.estado), combustible=textos.fraccion(nave.combustible),
				suministros=textos.fraccion(nave.suministros), moral=textos.fraccion(nave.moral))]
		if nave.pasajeros:
			lineas.append(tr("Lleva {n} personas a bordo.", n=textos.cantidad(nave.pasajeros)))
		if getattr(nave, "en_orbita", False):
			lineas.append(tr("Está en órbita: su próxima misión no gasta capacidad de lanzamiento."))
		if nave.carga:
			lineas.append(tr("Carga: {lista}.", lista=textos.lista_recursos(nave.carga, s.contenido)))
		mision = s.partida.misiones.get(nave.mision)
		if mision is not None:
			lineas.append(tr("Está en una misión de {tipo} hacia {destino}; faltan {turnos} turnos.", tipo=tr(misiones.NOMBRE_TIPO.get(mision.tipo, mision.tipo)).lower(), destino=nombre_lugar(s, mision.destino),
				turnos=max(0, mision.turnos_total - mision.turnos_hechos)))
		if diseno is not None:
			lineas.extend(_texto_cifras(diseno.cifras))
		return "\n".join(lineas)

	def libre(identificador: str | None) -> str:
		nave = s.partida.naves.get(str(identificador))
		if nave is None:
			return tr("Elige una nave.")
		if nave.mision:
			return tr("{nave} está ocupada.", nave=nave.nombre)
		return ""

	def disenos_validos(identificador: str | None) -> list[tuple[str, str]]:
		nave = s.partida.naves.get(str(identificador))
		return [(d.id, d.nombre) for d in _disenos(s, False) if d.valido and (nave is None or d.id != nave.diseno)]

	return Vista("naves", tr("Naves"), [tr("Nave"), tr("Diseño"), tr("Unidades"), tr("Lugar"), tr("Estado"), tr("Combustible"), tr("Ocupación")], filas, detalle, [
		Accion("lanzar_mision", tr("Lanzar una misión"), tr("Envía esta nave a una misión. Antes de aceptar puedes oír si es viable, cuánto tarda y qué gasta."), disponible=libre,
			campos=lambda i: _campos_mision(s, str(i)), previa=lambda i, v: _previa_mision(s, i, v), orden=lambda i, v: _orden_mision(s, "lanzar_mision", i, v), titulo=tr("Nueva misión")),
		Accion("planificar_mision", tr("Calcular una misión sin lanzarla"), tr("Hace el cálculo completo y te lo cuenta, sin gastar nada ni mover la nave."), disponible=libre,
			campos=lambda i: _campos_mision(s, str(i)), previa=lambda i, v: _previa_mision(s, i, v), orden=lambda i, v: _orden_mision(s, "planificar_mision", i, v), titulo=tr("Planificar misión")),
		Accion("reconvertir_nave", tr("Reconvertir a otro diseño"), tr("Lleva la nave al astillero donde está para rehacerla según otro diseño que ya tenga prototipo."), disponible=libre,
			campos=lambda i: [Campo("diseno", tr("Diseño nuevo"), "opcion", disenos_validos(i), ayuda=tr("El diseño al que se convertirá."), detalle=lambda valor, _v: _ficha_diseno(s, str(valor)))],
			orden=lambda i, v: {"tipo": "reconvertir_nave", "nave": i, "diseno": v.get("diseno")}, titulo=tr("Reconvertir nave")),
		Accion("desguazar_nave", tr("Desguazar"), tr("Retira la nave y recupera parte de sus materiales. Tiene que estar en un asentamiento tuyo."), disponible=libre,
			campos=lambda i: [Campo("cantidad", tr("Unidades a desguazar"), "entero", defecto=1, minimo=1, maximo=max(1, s.partida.naves[str(i)].cantidad if str(i) in s.partida.naves else 1), ayuda=tr("Cuántas unidades del grupo se retiran."))],
			orden=lambda i, v: {"tipo": "desguazar_nave", "nave": i, "cantidad": v.get("cantidad", 1)},
			confirmar=lambda i, v: tr("¿Desguazar {n} unidades de {nave}? No se puede deshacer.", n=v.get("cantidad", 1), nave=s.partida.naves[str(i)].nombre if str(i) in s.partida.naves else ""), titulo=tr("Desguazar")),
		Accion("ver_colas", tr("Colas de los astilleros"), tr("Lo que se está construyendo y lo que lo tiene parado."), necesita_fila=False, abrir=lambda _i: vista_colas(s)),
		Accion("ver_restos", tr("Restos recuperables"), tr("Naves perdidas cuyos materiales se pueden salvar."), necesita_fila=False, abrir=lambda _i: vista_restos(s)),
	], ayuda=tr("Tus naves, sondas y estaciones móviles: dónde están, cómo están y si están libres. Desde aquí se lanzan las misiones."),
		vacia=tr("No tienes naves. Diseña una y constrúyela en un astillero."))


# --- Misiones ------------------------------------------------------------------------------------

def estado_orbita(s: Sesion, cuerpo: str) -> Documento:
	"""Qué hay en la órbita de un mundo: basura, satélites, naves y estaciones."""
	dato = misiones.estado_orbita(s.mundo, cuerpo)
	p = s.partida
	lineas = [tr("Órbita de {mundo}.", mundo=nombre_lugar(s, cuerpo)),
		tr("Basura orbital: {basura}. Riesgo que añade a cada lanzamiento: {riesgo}.", basura=textos.fraccion(min(1.0, dato["basura"])), riesgo=textos.fraccion(min(1.0, dato["riesgo_por_lanzamiento"])))]
	for faccion_id, satelites in sorted(dato["satelites"].items()):
		faccion = p.facciones.get(faccion_id)
		if faccion is not None and (faccion.es_jugador or (s.jugador and s.jugador.relaciones.get(faccion_id) and s.jugador.relaciones[faccion_id].contacto)):
			lineas.append(tr("Satélites de {pueblo}: {lista}.", pueblo=faccion.nombre, lista=textos.efectos(satelites) if isinstance(satelites, dict) else str(satelites)))
	propias = [p.naves[n].nombre for n in dato["naves"] if s.jugador and p.naves[n].faccion == s.jugador.id]
	if propias:
		lineas.append(tr("Naves tuyas en órbita: {lista}.", lista=", ".join(propias)))
	estaciones = [p.asentamientos[a].nombre for a in dato["estaciones"]]
	if estaciones:
		lineas.append(tr("Estaciones: {lista}.", lista=", ".join(estaciones)))
	lineas.append(tr("La basura crece con los lanzamientos y las colisiones, y se puede limpiar con naves equipadas para ello."))
	return Documento(tr("Estado de la órbita"), "\n".join(lineas))


def vista_misiones(s: Sesion, activas: bool = True) -> Vista:
	"""Misiones en curso o terminadas, con su informe."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		if jugador is None:
			return []
		todas = misiones.misiones_de(s.mundo, jugador.id, activas)
		if not activas:
			todas = [m for m in todas if m["estado"] in ("completada", "fracasada")]
		return sorted(todas, key=lambda m: m["id"], reverse=not activas)

	def filas() -> list[tuple[str, list[str]]]:
		return [(m["id"], [tr(m["nombre_tipo"]), tr(NOMBRE_ESTADO_MISION.get(m["estado"], m["estado"])), nombre_lugar(s, m["origen"]), nombre_lugar(s, m["destino"]), str(m["faltan"]), str(len(m["naves"]))]) for m in lista()]

	def detalle(identificador: str) -> str:
		mision = s.partida.misiones.get(identificador)
		if mision is None:
			return ""
		lineas = [tr("Misión de {tipo}, de {origen} a {destino}. Estado: {estado}. Turnos hechos: {hechos} de {total}.", tipo=tr(misiones.NOMBRE_TIPO.get(mision.tipo, mision.tipo)).lower(),
			origen=nombre_lugar(s, mision.origen), destino=nombre_lugar(s, mision.destino), estado=tr(NOMBRE_ESTADO_MISION.get(mision.estado, mision.estado)), hechos=mision.turnos_hechos, total=mision.turnos_total)]
		naves = [s.partida.naves[n].nombre for n in mision.naves if n in s.partida.naves]
		if naves:
			lineas.append(tr("Naves: {lista}.", lista=", ".join(naves)))
		informe = notas(mision.datos.get("informe_detalle"))
		if informe:
			lineas.append(tr("Informe de la misión:"))
			lineas.append(informe)
		else:
			lineas.append(tr("Todavía no hay novedades en el informe."))
		return "\n".join(lineas)

	def cuerpo_de(identificador: str | None) -> str:
		mision = s.partida.misiones.get(str(identificador))
		destino = EC.id_cuerpo(EC.lugar_universal(s.mundo, mision.destino)) if mision else ""
		return destino or s.partida.cuerpo_natal

	acciones = [Accion("estado_orbita", tr("Estado de la órbita"), tr("Basura orbital, satélites, naves y estaciones alrededor del mundo de destino, o del mundo natal si no hay misión elegida."), necesita_fila=False,
		abrir=lambda i: estado_orbita(s, cuerpo_de(i)))]
	if activas:
		acciones = [
			Accion("abortar_mision", tr("Abortar"), tr("Ordena a la misión que vuelva. Si está muy lejos, la orden tarda en llegar."), orden=lambda i, _v: {"tipo": "abortar_mision", "mision": i},
				confirmar=lambda _i, _v: tr("¿Abortar esta misión? Lo gastado no se recupera.")),
		] + acciones + [
			Accion("limpiar_orbita", tr("Limpiar la órbita"), tr("Usa naves con equipo de limpieza para retirar basura orbital del mundo de un asentamiento."), necesita_fila=False,
				campos=lambda _i: [Campo("asentamiento", tr("Asentamiento del mundo que hay que limpiar"), "opcion", _opciones_propios(s), ayuda=tr("Se limpia la órbita de su mundo.")),
					Campo("naves", tr("Naves que limpian"), "multiple", _naves_libres(s), ayuda=tr("Naves libres. Solo sirven las que llevan equipo de limpieza."))],
				orden=lambda _i, v: {"tipo": "limpiar_orbita", "asentamiento": v.get("asentamiento"), "naves": list(v.get("naves") or [])}, titulo=tr("Limpiar la órbita")),
			Accion("ver_terminadas", tr("Misiones terminadas"), tr("Las misiones completadas y fracasadas, con sus informes."), necesita_fila=False, abrir=lambda _i: vista_misiones(s, False)),
		]
	return Vista("misiones" if activas else "misiones_terminadas", tr("Misiones en curso") if activas else tr("Misiones terminadas"),
		[tr("Misión"), tr("Estado"), tr("Origen"), tr("Destino"), tr("Turnos que faltan"), tr("Naves")], filas, detalle, acciones,
		ayuda=tr("Tus misiones espaciales y expediciones. El informe de cada una explica qué ha pasado y por qué. Las misiones nuevas se lanzan desde la pantalla de naves."),
		vacia=tr("No hay misiones en esta lista."))


# --- Colonias --------------------------------------------------------------------------------------

def _colonias(s: Sesion) -> list[E.Asentamiento]:
	natal = s.partida.cuerpo_natal
	return [a for a in _propios(s) if a.cuerpo != natal or a.soporte_vital < 0.999 or a.tipo in colonizacion.TIPOS_COLONIA]


def _texto_colonia(s: Sesion, identificador: str) -> str:
	if identificador not in s.partida.asentamientos:
		return ""
	dato = colonizacion.estado_colonia(s.mundo, identificador)
	lineas = [tr("{nombre}: {tipo} con {poblacion} habitantes, en {mundo}.", nombre=dato["nombre"], tipo=tr(colonizacion.NOMBRE_TIPO.get(dato["tipo"], dato["tipo"].replace("_", " "))).lower(),
		poblacion=textos.cantidad(dato["poblacion"]), mundo=nombre_lugar(s, s.partida.asentamientos[identificador].cuerpo)),
		tr("El ambiente permite vivir sin ayuda a un {ambiente} de la gente. Necesitan soporte vital {necesitan} personas y las instalaciones mantienen a {capacidad}: cubierto al {cubierto}.",
			ambiente=textos.fraccion(dato["soporte_vital"]), necesitan=textos.cantidad(dato["necesitan_soporte"]), capacidad=textos.cantidad(dato["capacidad_soporte"]), cubierto=textos.fraccion(dato["soporte_cubierto"])),
		tr("Autonomía: {autonomia}. Descontento: {descontento}.", autonomia=textos.fraccion(dato["autonomia"]), descontento=textos.fraccion(dato["descontento"]))]
	if dato["dependencias"]:
		lineas.append(tr("Depende de que le lleguen de fuera:"))
		for d in dato["dependencias"]:
			lineas.append(tr("{recurso}: le faltan {deficit} por turno; con lo almacenado aguanta {turnos} turnos.", recurso=tr(d["nombre"]), deficit=textos.cantidad(d["deficit"]), turnos=numero(round(min(d["turnos"], 9999)))))
		if dato["turnos_sin_suministro"] < 9999:
			lineas.append(tr("Si se cortaran los suministros, aguantaría unos {n} turnos antes de pasar hambre o sed.", n=numero(round(dato["turnos_sin_suministro"]))))
	else:
		lineas.append(tr("Produce todo lo que consume: no depende de suministros."))
	lineas.append(tr("Rutas de entrada activas: {n}.", n=len(dato["rutas_de_entrada"])))
	return "\n".join(lineas)


def vista_colonias(s: Sesion) -> Vista:
	"""Colonias, estaciones y hábitats: de qué dependen y cuánto aguantan."""

	def filas() -> list[tuple[str, list[str]]]:
		lista = []
		for a in _colonias(s):
			dato = colonizacion.estado_colonia(s.mundo, a.id)
			aguante = tr("no depende de nadie") if dato["turnos_sin_suministro"] >= 9999 else tr("{n} turnos", n=numero(round(dato["turnos_sin_suministro"])))
			lista.append((a.id, [a.nombre, tr(colonizacion.NOMBRE_TIPO.get(a.tipo, a.tipo.replace("_", " "))), nombre_lugar(s, a.cuerpo), textos.cantidad(dato["poblacion"]),
				textos.fraccion(dato["soporte_cubierto"]), textos.fraccion(dato["autonomia"]), aguante]))
		return lista

	def destinos() -> list[tuple[str, str]]:
		jugador = s.jugador
		if jugador is None:
			return []
		opciones = [(c["id"], tr("{mundo}: puntuación {puntos}, habitabilidad {habitabilidad}", mundo=c["nombre"], puntos=textos.fraccion(c["puntuacion"]), habitabilidad=textos.fraccion(c["habitabilidad"])))
			for c in colonizacion.candidatos_colonizacion(s.mundo, jugador)]
		ya = {identificador for identificador, _texto in opciones}
		for conocido in sorted(jugador.conocido):
			if conocido.startswith("cue:") and conocido not in ya:
				opciones.append((conocido, tr("{mundo}: sin evaluar", mundo=nombre_lugar(s, conocido))))
		return opciones

	def campos_fundar(_identificador: str | None) -> list[Campo]:
		return [
			Campo("naves", tr("Naves de la expedición"), "multiple", _naves_libres(s), ayuda=tr("Naves libres. Hace falta al menos una con módulos de colonización. Salen de donde esté la primera.")),
			Campo("destino", tr("Mundo de destino"), "opcion", destinos(), ayuda=tr("Los mundos que conoces, primero los mejor evaluados. F1 lee su informe de colonización."), detalle=lambda valor, _v: informe_colonizacion(s, str(valor))),
			Campo("colonos", tr("Colonos"), "entero", defecto=100, minimo=1, maximo=10_000_000, ayuda=tr("Personas que dejan el asentamiento de origen para fundar la colonia.")),
			Campo("tipo_colonia", tr("Clase de asentamiento"), "opcion", [(NINGUNO, tr("La aconsejada para ese mundo"))] + [(t, tr(colonizacion.NOMBRE_TIPO.get(t, t))) for t in colonizacion.TIPOS_COLONIA], NINGUNO,
				obligatorio=False, ayuda=tr("Colonia de superficie, estación, hábitat orbital, hábitat en asteroide, ciudad submarina o ciudad flotante.")),
			*_campos_de_carga(),
			Campo("nombre", tr("Nombre de la colonia"), "texto", obligatorio=False, ayuda=tr("Si lo dejas vacío, el juego le pone uno.")),
		]

	def _campos_de_carga() -> list[Campo]:
		recursos = [(NINGUNO, tr("Nada"))] + textos.opciones_recursos(s.contenido, sorted(s.contenido.de("recursos")))
		campos = [Campo("carga_recomendada", tr("Llevar la carga recomendada"), "si_no", defecto=True,
			detalle=lambda _valor, valores: _texto_carga(colonizacion.carga_recomendada(s.mundo, list(valores.get("naves") or []), _lugar_de_naves(s, list(valores.get("naves") or [])))),
			ayuda=tr("Víveres, agua, componentes, materiales y medicinas para los primeros turnos, repartidos en la bodega de las naves elegidas sin vaciar el origen. F1 lee las cantidades."))]
		for sufijo in ("", "2", "3"):
			campos.append(Campo("recurso" + sufijo, tr("Carga a mano {n}", n=sufijo or "1"), "opcion", recursos, NINGUNO, obligatorio=False, ayuda=tr("Otro recurso que quieres enviar desde el origen. Si ya está en la carga recomendada, esta cantidad la sustituye.")))
			campos.append(Campo("cantidad" + sufijo, tr("Cantidad de la carga a mano {n}", n=sufijo or "1"), "decimal", defecto=0, minimo=0, obligatorio=False, ayuda=tr("Unidades del recurso elegido.")))
		return campos

	def _texto_carga(carga: dict[str, float]) -> str:
		if not carga:
			return tr("Con estas naves no hay bodega para carga, o el origen no tiene de sobra.")
		return tr("Carga recomendada: {lista}.", lista=textos.lista_recursos(carga, s.contenido))

	def _carga_de(valores: dict[str, Any], naves: list[str]) -> dict[str, float]:
		carga = dict(colonizacion.carga_recomendada(s.mundo, naves, _lugar_de_naves(s, naves))) if valores.get("carga_recomendada") else {}
		for sufijo in ("", "2", "3"):
			if valores.get("recurso" + sufijo) and valores.get("cantidad" + sufijo):
				carga[str(valores["recurso" + sufijo])] = float(valores["cantidad" + sufijo])
		return carga

	def orden_fundar(_identificador: str | None, valores: dict[str, Any]) -> dict[str, Any]:
		naves = list(valores.get("naves") or [])
		orden = {"tipo": "fundar_colonia", "naves": naves, "origen": _lugar_de_naves(s, naves), "destino": valores.get("destino") or "", "colonos": valores.get("colonos", 0), "nombre": valores.get("nombre", "")}
		if valores.get("tipo_colonia"):
			orden["tipo_colonia"] = valores["tipo_colonia"]
		carga = _carga_de(valores, naves)
		if carga:
			orden["carga"] = carga
		return orden

	def previa_fundar(_identificador: str | None, valores: dict[str, Any]) -> str:
		jugador = s.jugador
		naves = list(valores.get("naves") or [])
		if jugador is None or not naves or not valores.get("destino"):
			return tr("Elige las naves y el destino.")
		plan = misiones.planificar(s.mundo, jugador, "colonizacion", naves, _lugar_de_naves(s, naves), str(valores["destino"]), {"colonos": float(valores.get("colonos", 0) or 0)})
		return _texto_plan(s, plan) + "\n" + informe_colonizacion(s, str(valores["destino"]))

	def campos_reforzar(_identificador: str | None) -> list[Campo]:
		return [
			Campo("naves", tr("Naves del envío"), "multiple", _naves_libres(s), ayuda=tr("Naves libres con bodega o plazas. Salen de donde esté la primera.")),
			Campo("colonos", tr("Personas que se envían"), "entero", defecto=0, minimo=0, maximo=10_000_000, obligatorio=False, ayuda=tr("Refuerzo de población.")),
			*_campos_de_carga(),
		]

	def orden_reforzar(identificador: str | None, valores: dict[str, Any]) -> dict[str, Any]:
		naves = list(valores.get("naves") or [])
		carga = _carga_de(valores, naves)
		return {"tipo": "reforzar_colonia", "asentamiento": identificador, "naves": naves, "origen": _lugar_de_naves(s, naves), "colonos": valores.get("colonos", 0) or 0, "carga": carga}

	return Vista("colonias", tr("Colonias y hábitats"), [tr("Colonia"), tr("Clase"), tr("Mundo"), tr("Población"), tr("Soporte vital cubierto"), tr("Autonomía"), tr("Aguante sin suministros")],
		filas, lambda i: _texto_colonia(s, i), [
		Accion("reforzar_colonia", tr("Enviar refuerzos"), tr("Manda gente y suministros a esta colonia con naves de transporte."), campos=campos_reforzar, orden=orden_reforzar, titulo=tr("Refuerzos")),
		Accion("evacuar_colonia", tr("Evacuar"), tr("Saca a la gente de la colonia con naves y la lleva a otro asentamiento. Úsalo cuando la colonia no se pueda salvar."),
			campos=lambda i: [Campo("naves", tr("Naves de la evacuación"), "multiple", _naves_libres(s), ayuda=tr("Naves libres con plazas de pasaje.")),
				Campo("llevar_a", tr("Asentamiento de acogida"), "opcion", _opciones_propios(s, str(i)), ayuda=tr("Adónde se lleva a la gente.")),
				Campo("rescate", tr("Es un rescate de emergencia"), "si_no", defecto=False, ayuda=tr("Un rescate sale ya, sin esperar la mejor ventana, y asume más riesgo."))],
			orden=lambda i, v: {"tipo": "evacuar_colonia", "asentamiento": i, "naves": list(v.get("naves") or []), "llevar_a": v.get("llevar_a"), "rescate": bool(v.get("rescate"))},
			confirmar=lambda i, _v: tr("¿Evacuar {lugar}? La colonia quedará vacía.", lugar=nombre_lugar(s, str(i))), titulo=tr("Evacuar colonia")),
		Accion("fundar_colonia", tr("Fundar una colonia"), tr("Organiza una expedición de colonización: naves, colonos, víveres y destino. La colonia nace cuando la expedición llega."), necesita_fila=False,
			disponible=lambda _i: _sin_pueblo(s) or ("" if _naves_libres(s) else tr("No tienes naves libres. Construye una nave colonizadora.")), campos=campos_fundar, previa=previa_fundar, orden=orden_fundar, titulo=tr("Nueva colonia")),
	], ayuda=tr("Tus asentamientos fuera del mundo natal o en ambientes hostiles. Cada uno dice cuánta gente depende del soporte vital, de qué suministros depende y cuántos turnos aguantaría sin ellos."),
		vacia=tr("No tienes colonias. Funda la primera con «Fundar una colonia»."))


# --- Megaproyectos ----------------------------------------------------------------------------------

def _texto_megaestructura(s: Sesion, ficha: dict[str, Any]) -> str:
	lineas = [tr(ficha["nombre"]), tr(ficha["descripcion"]) if ficha.get("descripcion") else "",
		tr("Obra {clase}. Alcance: {ambito}. Era mínima: {era}.", clase=_plausibilidad(ficha["especulativa"]), ambito=textos.clave_legible(str(ficha["ambito"])).lower(), era=textos.nombre(s.contenido, "eras", ficha["era_minima"])),
		tr("{fases} fases y {turnos} turnos de obra como mínimo. Riesgo de incidentes: {riesgo}.", fases=ficha["fases"], turnos=ficha["turnos"], riesgo=textos.fraccion(float(ficha.get("riesgo", 0.0)))),
		tr("Coste total: {lista}.", lista=textos.lista_recursos(ficha["coste_total"], s.contenido)),
		tr("Mantenimiento por turno: {lista}.", lista=textos.lista_recursos(ficha["mantenimiento"], s.contenido)),
		tr("Efectos al terminarla: {lista}.", lista=textos.efectos(ficha["efectos"]))]
	if ficha["disponible"]:
		lineas.append(tr("Puedes empezarla."))
	else:
		lineas.append(tr("Todavía no puedes empezarla:"))
		lineas.append(notas(ficha["faltas"]))
	return "\n".join(t for t in lineas if t)


def vista_catalogo_megaestructuras(s: Sesion) -> Vista:
	"""Megaestructuras posibles, con lo que falta para cada una."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		return megaestructuras.megaproyectos_disponibles(s.mundo, jugador) if jugador is not None else []

	def filas() -> list[tuple[str, list[str]]]:
		return [(m["id"], [tr(m["nombre"]), tr("disponible") if m["disponible"] else tr("faltan requisitos"), _plausibilidad(m["especulativa"]), textos.nombre(s.contenido, "eras", m["era_minima"]),
			str(m["fases"]), str(m["turnos"])]) for m in lista()]

	def detalle(identificador: str) -> str:
		for m in lista():
			if m["id"] == identificador:
				return _texto_megaestructura(s, m)
		return ""

	def puede(identificador: str | None) -> str:
		for m in lista():
			if m["id"] == identificador:
				return "" if m["disponible"] else notas(m["faltas"])
		return tr("Elige una megaestructura.")

	return Vista("catalogo_megaestructuras", tr("Catálogo de megaestructuras"), [tr("Megaestructura"), tr("Estado"), tr("Física"), tr("Era"), tr("Fases"), tr("Turnos")], filas, detalle, [
		Accion("iniciar_megaproyecto", tr("Iniciar la obra"), tr("Empieza la megaestructura. Un asentamiento tuyo aporta los materiales y el personal, fase a fase."), disponible=puede,
			campos=lambda _i: [Campo("asentamiento", tr("Asentamiento que aporta los recursos"), "opcion", _opciones_propios(s), ayuda=tr("De sus almacenes y de sus rutas sale todo lo que la obra consume.")),
				Campo("nombre", tr("Nombre de la obra"), "texto", obligatorio=False, ayuda=tr("Si lo dejas vacío, lleva el nombre de la megaestructura."))],
			orden=lambda i, v: {"tipo": "iniciar_megaproyecto", "megaestructura": i, "asentamiento": v.get("asentamiento"), "nombre": v.get("nombre", "")}, titulo=tr("Nueva megaestructura")),
	], ayuda=tr("Todas las megaestructuras, de las estaciones gigantes a las obras a escala cosmológica. Cada una dice si es físicamente plausible o especulativa; las especulativas solo existen en el modo de ciencia ficción."),
		vacia=tr("No hay megaestructuras definidas."))


def _era_primer_megaproyecto(s: Sesion) -> str:
	"""Era más temprana en la que existe alguna megaestructura (los mods pueden traerlas antes de la era orbital)."""
	eras = [m.get("era_minima", "orbital") for m in s.contenido.de("megaestructuras").values()]
	return min(eras, key=s.mundo.orden_era) if eras else "orbital"


def vista_megaproyectos(s: Sesion) -> Vista:
	"""Megaestructuras en obra o terminadas."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		if jugador is None:
			return []
		return [megaestructuras.estado_megaproyecto(s.mundo, m.id) for m in sorted(s.partida.megaproyectos.values(), key=lambda m: m.id) if m.faccion == jugador.id]

	def estado(m: dict[str, Any]) -> str:
		if m["terminado"]:
			return tr("terminada, rinde al {n}", n=textos.fraccion(m["rendimiento"]))
		if m["parado_por"]:
			return tr("parada: {motivo}", motivo=_motivo_de_parada(str(m["parado_por"])))
		return tr("en obra")

	def filas() -> list[tuple[str, list[str]]]:
		return [(m["id"], [tr(m["nombre"]), textos.nombre(s.contenido, "megaestructuras", m["tipo"]), tr("{fase} de {fases}", fase=min(m["fase"] + 1, m["fases"]), fases=m["fases"]),
			textos.fraccion(min(1.0, float(m["progreso"]))), estado(m), _plausibilidad(m["especulativa"])]) for m in lista()]

	def detalle(identificador: str) -> str:
		if identificador not in s.partida.megaproyectos:
			return ""
		m = megaestructuras.estado_megaproyecto(s.mundo, identificador)
		lineas = [tr("{nombre}: {tipo}, en {lugar}. Obra {clase}.", nombre=tr(m["nombre"]), tipo=textos.nombre(s.contenido, "megaestructuras", m["tipo"]).lower(), lugar=nombre_lugar(s, m["lugar"]), clase=_plausibilidad(m["especulativa"])),
			tr("Estado: {estado}. Condición {condicion}. Incidentes sufridos: {incidentes}.", estado=estado(m), condicion=textos.fraccion(m["condicion"]), incidentes=m["incidentes"])]
		if not m["terminado"]:
			lineas.append(tr("Fase {fase} de {fases}: {nombre}. Avance {avance}. Personal necesario: {personal}.", fase=m["fase"] + 1, fases=m["fases"], nombre=tr(m["nombre_fase"]) if m["nombre_fase"] else "",
				avance=textos.fraccion(min(1.0, float(m["progreso"]))), personal=textos.cantidad(float(m["personal"]))))
			lineas.append(tr("Esta fase pide: {coste}. Ya aportado: {pagado}.", coste=textos.lista_recursos(m["coste_fase"], s.contenido), pagado=textos.lista_recursos(m["pagado"], s.contenido)))
		lineas.append(tr("Aporta los recursos: {origen}. Mantenimiento por turno: {lista}.", origen=m["origen"] or tr("nadie"), lista=textos.lista_recursos(m["mantenimiento"], s.contenido)))
		return "\n".join(lineas)

	return Vista("megaproyectos", tr("Megaproyectos"), [tr("Obra"), tr("Megaestructura"), tr("Fase"), tr("Avance"), tr("Estado"), tr("Física")], filas, detalle, [
		Accion("pausar_megaproyecto", tr("Pausar"), tr("Detiene la obra: deja de consumir materiales y no avanza."), orden=lambda i, _v: {"tipo": "pausar_megaproyecto", "megaproyecto": i}),
		Accion("reanudar_megaproyecto", tr("Reanudar"), tr("Vuelve a poner en marcha la obra; puedes cambiar el asentamiento que la abastece."),
			campos=lambda _i: [Campo("asentamiento", tr("Asentamiento que aporta los recursos"), "opcion", [(NINGUNO, tr("El mismo de antes"))] + _opciones_propios(s), NINGUNO, obligatorio=False, ayuda=tr("Deja el mismo o elige otro."))],
			orden=lambda i, v: {"tipo": "reanudar_megaproyecto", "megaproyecto": i, "asentamiento": v.get("asentamiento") or ""}, titulo=tr("Reanudar obra")),
		Accion("desmantelar_megaestructura", tr("Desmantelar"), tr("Deshace la megaestructura o abandona la obra. Se recupera solo una parte de los materiales."),
			orden=lambda i, _v: {"tipo": "desmantelar_megaestructura", "megaproyecto": i},
			confirmar=lambda i, _v: tr("¿Desmantelar {nombre}? Se pierde casi todo lo invertido.", nombre=s.partida.megaproyectos[str(i)].nombre if str(i) in s.partida.megaproyectos else "")),
		Accion("ver_catalogo", tr("Catálogo de megaestructuras"), tr("Lo que se puede construir, con lo que falta, y desde donde se inician las obras."), necesita_fila=False, abrir=lambda _i: vista_catalogo_megaestructuras(s)),
	], ayuda=tr("Tus megaestructuras, en obra o terminadas. Se construyen por fases con recursos reales, necesitan mantenimiento y pueden sufrir incidentes. Las nuevas se inician desde el catálogo."),
		vacia=tr("No tienes megaproyectos. Abre el catálogo para iniciar uno."))


# --- Dominios y ascensión -----------------------------------------------------------------------------

def _galaxias_destino(s: Sesion) -> list[tuple[str, str]]:
	p = s.partida
	natal = EC.id_galaxia(p.sistema_natal)
	todas = [g for g in universo.galaxias(p.semilla) if g["id"] != natal]
	# Solo las que los observatorios ya han catalogado: el motor rechaza una expedición a una galaxia sin detectar.
	elegidas = sorted((g for g in todas if nivel(s, g["id"]) > 0), key=lambda g: (universo.distancia(p, natal, g["id"]), g["id"]))
	return [(g["id"], tr("{nombre}, a {distancia}", nombre=g["nombre"], distancia=distancia_texto(universo.distancia(p, natal, g["id"]), "millones de años luz"))) for g in elegidas]


def vista_dominios(s: Sesion) -> Vista:
	"""Sectores y regiones lejanas que se gobiernan como un todo."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		return sorted(dominios.dominios_de(s.mundo, jugador.id), key=lambda d: d["id"]) if jugador is not None else []

	def filas() -> list[tuple[str, list[str]]]:
		return [(d["id"], [d["nombre"], nombre_lugar(s, d["galaxia"]) if d["galaxia"] else "", textos.cantidad(d["poblacion"]), textos.cantidad(d["industria"]), textos.cantidad(d["ciencia"]),
			textos.fraccion(d["lealtad"]), tr(d["nombre_politica"]), tr("{n} turnos", n=d["retardo"])]) for d in lista()]

	def detalle(identificador: str) -> str:
		if identificador not in s.partida.dominios:
			return ""
		d = dominios.estado_dominio(s.mundo, identificador)
		lineas = [tr("{nombre}: dominio de {sistemas} sistemas en {galaxia}. Reúne {n} asentamientos que ya no se gobiernan uno a uno.", nombre=d["nombre"], sistemas=d["sistemas"], galaxia=nombre_lugar(s, d["galaxia"]) if d["galaxia"] else tr("tu galaxia"), n=d["asentamientos_agregados"]),
			tr("Población {poblacion}. Industria {industria}. Ciencia {ciencia}. Energía {energia}.", poblacion=textos.cantidad(d["poblacion"]), industria=textos.cantidad(d["industria"]), ciencia=textos.cantidad(d["ciencia"]), energia=textos.cantidad(d["energia"])),
			tr("Lealtad {lealtad}, autonomía {autonomia}, divergencia cultural {divergencia}. Riesgo de independencia: {riesgo}.", lealtad=textos.fraccion(d["lealtad"]), autonomia=textos.fraccion(d["autonomia"]),
				divergencia=textos.fraccion(d["divergencia"]), riesgo=tr(d["riesgo_independencia"])),
			tr("Política actual: {politica}. Las órdenes y las noticias tardan {n} turnos en cruzar la distancia: lo que lees es lo último que se supo.", politica=tr(d["nombre_politica"]), n=d["retardo"])]
		if d["ordenes_en_camino"]:
			lineas.append(tr("Órdenes tuyas que aún están de camino: {n}.", n=len(d["ordenes_en_camino"])))
		if d["existencias"]:
			lineas.append(tr("Existencias: {lista}.", lista=textos.lista_recursos(d["existencias"], s.contenido)))
		return "\n".join(lineas)

	def lejanos() -> list[tuple[str, str]]:
		"""Solo se agrupan asentamientos de sistemas distintos al de la capital."""
		jugador = s.jugador
		capital = s.partida.asentamientos.get(jugador.capital) if jugador is not None else None
		sistema_capital = EC.id_sistema(capital.cuerpo) if capital is not None else ""
		return [(i, texto) for i, texto in _opciones_propios(s) if EC.id_sistema(s.partida.asentamientos[i].cuerpo) != sistema_capital]

	def puede_agregar(_identificador: str | None) -> str:
		return _sin_pueblo(s) or ("" if lejanos() else tr("Solo se agrupan asentamientos de otros sistemas estelares, y todavía no tienes ninguno fuera del sistema de tu capital."))

	def campos_agregar(_identificador: str | None) -> list[Campo]:
		return [Campo("asentamientos", tr("Asentamientos que se agrupan"), "multiple", lejanos(), ayuda=tr("Dejarán de gobernarse uno a uno: su población y sus existencias pasan al dominio, sin perderse ni duplicarse.")),
			Campo("nombre", tr("Nombre"), "texto", obligatorio=False, ayuda=tr("Si lo dejas vacío, el juego le pone uno."))]

	def politicas() -> list[tuple[str, str]]:
		return [(p, tr(dominios.NOMBRE_POLITICA[p])) for p in dominios.POLITICAS]

	def detalle_politica(valor: Any, _valores: dict[str, Any]) -> str:
		efectos = dominios.POLITICAS.get(str(valor), {})
		return tr("Multiplica la industria por {industria}, la ciencia por {ciencia} y el crecimiento por {poblacion}. Cambio de lealtad por turno: {lealtad}.", industria=numero(efectos.get("industria", 1.0), 1),
			ciencia=numero(efectos.get("ciencia", 1.0), 1), poblacion=numero(efectos.get("poblacion", 1.0), 1), lealtad=numero(efectos.get("lealtad", 0.0) * 100, 1))

	def orden_agregar(tipo: str, valores: dict[str, Any]) -> dict[str, Any]:
		return {"tipo": tipo, "asentamientos": list(valores.get("asentamientos") or []), "nombre": valores.get("nombre", "")}

	def campos_expedicion(_identificador: str | None) -> list[Campo]:
		return [Campo("naves", tr("Naves de la expedición"), "multiple", _naves_libres(s), ayuda=tr("Naves libres capaces de cruzar el vacío entre galaxias. Salen de donde esté la primera.")),
			Campo("galaxia", tr("Galaxia de destino"), "opcion", _galaxias_destino(s), ayuda=tr("Adónde va la expedición. El viaje dura muchísimos turnos.")),
			Campo("colonos", tr("Colonos"), "entero", defecto=1000, minimo=1, maximo=1_000_000_000, ayuda=tr("Gente que funda el dominio al llegar.")),
			Campo("nombre", tr("Nombre del dominio que se fundará"), "texto", obligatorio=False, ayuda=tr("Si lo dejas vacío, el juego le pone uno."))]

	def orden_expedicion(_identificador: str | None, valores: dict[str, Any]) -> dict[str, Any]:
		naves = list(valores.get("naves") or [])
		return {"tipo": "enviar_expedicion_intergalactica", "naves": naves, "origen": _lugar_de_naves(s, naves), "galaxia": valores.get("galaxia") or "", "colonos": valores.get("colonos", 0), "nombre": valores.get("nombre", "")}

	def previa_expedicion(_identificador: str | None, valores: dict[str, Any]) -> str:
		jugador = s.jugador
		naves = list(valores.get("naves") or [])
		if jugador is None or not naves or not valores.get("galaxia"):
			return tr("Elige las naves y la galaxia.")
		return _texto_plan(s, misiones.planificar(s.mundo, jugador, "expedicion_intergalactica", naves, _lugar_de_naves(s, naves), str(valores["galaxia"]), {"colonos": float(valores.get("colonos", 0) or 0)}))

	return Vista("dominios", tr("Dominios y sectores"), [tr("Dominio"), tr("Galaxia"), tr("Población"), tr("Industria"), tr("Ciencia"), tr("Lealtad"), tr("Política"), tr("Retardo")], filas, detalle, [
		Accion("ordenar_dominio", tr("Cambiar su política"), tr("Dile al dominio en qué volcarse. La orden viaja: tarda en llegar tantos turnos como marque su retardo."),
			campos=lambda _i: [Campo("politica", tr("Política"), "opcion", politicas(), ayuda=tr("Equilibrio, industria, ciencia, expansión o cohesión."), detalle=detalle_politica)],
			orden=lambda i, v: {"tipo": "ordenar_dominio", "dominio": i, "politica": v.get("politica")}, titulo=tr("Política del dominio")),
		Accion("desagregar_dominio", tr("Volver a gobernarlo asentamiento a asentamiento"), tr("Deshace la agrupación: reaparecen sus asentamientos, con un reparto aproximado de lo que tiene el dominio."),
			orden=lambda i, _v: {"tipo": "desagregar_dominio", "dominio": i}, confirmar=lambda _i, _v: tr("¿Deshacer este dominio y volver a gobernar sus asentamientos uno a uno?")),
		Accion("conceder_independencia", tr("Conceder la independencia"), tr("El dominio pasa a ser una civilización propia, en buenos términos contigo. No se puede deshacer."),
			orden=lambda i, _v: {"tipo": "conceder_independencia", "dominio": i},
			confirmar=lambda i, _v: tr("¿Conceder la independencia a {nombre}? Dejará de ser tuyo para siempre.", nombre=s.partida.dominios[str(i)].nombre if str(i) in s.partida.dominios else "")),
		Accion("agregar_dominio", tr("Crear un dominio"), tr("Agrupa asentamientos lejanos en un dominio que se gobierna como un todo, para no llevarlos uno a uno."), necesita_fila=False, disponible=puede_agregar,
			campos=campos_agregar, orden=lambda _i, v: orden_agregar("agregar_dominio", v), confirmar=lambda _i, _v: tr("¿Agrupar esos asentamientos en un dominio? Dejarás de dirigirlos uno a uno."), titulo=tr("Nuevo dominio")),
		Accion("crear_sector", tr("Crear un sector"), tr("Lo mismo que un dominio, para una región de tu propia galaxia: varios sistemas bajo un solo gobierno regional."), necesita_fila=False, disponible=puede_agregar,
			campos=campos_agregar, orden=lambda _i, v: orden_agregar("crear_sector", v), confirmar=lambda _i, _v: tr("¿Agrupar esos asentamientos en un sector? Dejarás de dirigirlos uno a uno."), titulo=tr("Nuevo sector")),
		Accion("enviar_expedicion_intergalactica", tr("Enviar una expedición a otra galaxia"), tr("Lanza una expedición que cruzará el vacío intergaláctico y fundará allí un dominio."), necesita_fila=False,
			disponible=lambda _i: _sin_pueblo(s) or ("" if _naves_libres(s) else tr("No tienes naves libres.")) or ("" if _galaxias_destino(s) else tr("Tus observatorios todavía no han catalogado ninguna galaxia vecina. Lo hacen solos, poco a poco, desde la era galáctica.")), campos=campos_expedicion, previa=previa_expedicion, orden=orden_expedicion, titulo=tr("Expedición intergaláctica")),
	], ayuda=tr("A escala galáctica no se gobierna ciudad a ciudad: los dominios reúnen muchos asentamientos en cifras agregadas. Cuanto más lejos, más tardan las órdenes y más divergen su cultura y su lealtad."),
		vacia=tr("No tienes dominios. Crea uno agrupando asentamientos lejanos."))


def vista_ascension(s: Sesion) -> Vista:
	"""Caminos de trascendencia: qué pide cada uno y qué cambia."""

	def lista() -> list[dict[str, Any]]:
		jugador = s.jugador
		return dominios.caminos_ascension(s.mundo, jugador) if jugador is not None else []

	def filas() -> list[tuple[str, list[str]]]:
		return [(c["id"], [tr(c["nombre"]), tr("elegido") if c["elegido"] else (tr("disponible") if c["disponible"] else tr("faltan requisitos")), _plausibilidad(c["especulativa"]),
			tr("irreversible") if c["irreversible"] else tr("reversible")]) for c in lista()]

	def detalle(identificador: str) -> str:
		for c in lista():
			if c["id"] == identificador:
				lineas = [tr(c["nombre"]), tr(c["descripcion"]), tr("Camino {clase} y {vuelta}.", clase=_plausibilidad(c["especulativa"]), vuelta=tr("irreversible") if c["irreversible"] else tr("reversible")),
					tr("Cuesta: {lista}.", lista=textos.lista_recursos(c["coste"], s.contenido)), tr("Efectos: {lista}.", lista=textos.efectos(c["efectos"]))]
				if c["elegido"]:
					lineas.append(tr("Es el camino que ha tomado tu civilización."))
				elif c["disponible"]:
					lineas.append(tr("Puedes elegirlo."))
				else:
					lineas.append(tr("Todavía no puedes elegirlo:"))
					lineas.append(notas(c["faltas"]))
				lineas.append(tr("Ningún camino es una victoria obligada: son formas distintas de seguir existiendo."))
				return "\n".join(lineas)
		return ""

	def puede(identificador: str | None) -> str:
		for c in lista():
			if c["id"] == identificador:
				if c["elegido"]:
					return tr("Ese ya es tu camino.")
				return "" if c["disponible"] else notas(c["faltas"])
		return tr("Elige un camino.")

	return Vista("ascension", tr("Caminos de trascendencia"), [tr("Camino"), tr("Estado"), tr("Física"), tr("Vuelta atrás")], filas, detalle, [
		Accion("elegir_ascension", tr("Elegir este camino"), tr("Tu civilización toma este camino. Gasta su coste y cambia para siempre cómo es."), disponible=puede,
			orden=lambda i, _v: {"tipo": "elegir_ascension", "camino": i},
			confirmar=lambda i, _v: tr("¿Tomar el camino {nombre}? Es una decisión que marca a toda tu civilización.", nombre=tr(dominios.CAMINOS.get(str(i), {}).get("nombre", "")))),
	], ayuda=tr("Continuidad biológica, integración con las máquinas, mentes digitales, civilización de máquinas o expansión sin fin. Cada camino dice si es plausible o especulativo, qué pide y si tiene vuelta atrás."),
		vacia=tr("No hay caminos definidos."))


def _motivo_de_parada(motivo: str) -> str:
	"""Por qué está parada una obra: una clave («pausa», «personal») o los materiales que faltan («Antimateria 1, Acero 20»)."""
	if not any(signo.isdigit() for signo in motivo):
		return textos.clave_legible(motivo)
	partes = []
	for parte in motivo.split(", "):
		nombre, _espacio, cifra = parte.rpartition(" ")
		partes.append(f"{tr(nombre)} {cifra}" if nombre else parte)
	return ", ".join(partes)


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando de esta área."""
	def cuenta(n: int, texto: str) -> str:
		return tr(texto, n=n) if n else ""

	social = ("social",)
	return [
		Seccion("disenos", tr("Diseños de naves"), lambda: vista_disenos(s), tr("Diseña naves, sondas y estaciones por componentes, con validación explicada."), social, "contemporanea",
			lambda: cuenta(len(_disenos(s, False)), es("{n} diseños"))),
		Seccion("naves", tr("Naves y astilleros"), lambda: vista_naves(s), tr("Tus naves, las colas de los astilleros, los restos recuperables y el lanzamiento de misiones."), social, "contemporanea",
			lambda: cuenta(sum(n["cantidad"] for n in _naves(s)), es("{n} naves"))),
		Seccion("misiones", tr("Misiones"), lambda: vista_misiones(s), tr("Misiones en curso y terminadas, con sus informes, y el estado de la órbita."), social, "contemporanea",
			lambda: cuenta(len(misiones.misiones_de(s.mundo, s.jugador.id)) if s.jugador else 0, es("{n} en curso"))),
		Seccion("colonias", tr("Colonias y hábitats"), lambda: vista_colonias(s), tr("Funda colonias y cuida las que tienes: soporte vital, autonomía y dependencia de suministros."), social, "orbital",
			lambda: cuenta(len(_colonias(s)), es("{n} colonias"))),
		Seccion("megaproyectos", tr("Megaproyectos"), lambda: vista_megaproyectos(s), tr("Megaestructuras por fases: estaciones gigantes, anillos, enjambres de Dyson y más."), social, _era_primer_megaproyecto(s),
			lambda: cuenta(sum(1 for m in s.partida.megaproyectos.values() if s.jugador and m.faccion == s.jugador.id), "{n} obras")),
		Seccion("dominios", tr("Dominios y sectores"), lambda: vista_dominios(s), tr("Gobierna regiones enteras como un todo y envía expediciones a otras galaxias."), social, "interestelar",
			lambda: cuenta(len(dominios.dominios_de(s.mundo, s.jugador.id)) if s.jugador else 0, es("{n} dominios"))),
		Seccion("ascension", tr("Caminos de trascendencia"), lambda: vista_ascension(s), tr("Los destinos posibles de una civilización que lo puede casi todo."), social, "intergalactica"),
	]
