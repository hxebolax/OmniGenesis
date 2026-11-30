"""Pantallas de ciencia y tecnología.

El árbol tecnológico se enseña como tablas de texto, por era y por rama, con el estado de cada
tecnología en sus cuatro pasos (conocimiento, prototipo, producción y adopción), su ficha
completa con prerrequisitos directos e indirectos y todo lo que desbloquea. No hay ningún
gráfico: la ruta hasta una tecnología es una lista ordenada que se lee de arriba abajo.
"""

from __future__ import annotations

from typing import Any

from ..nucleo import estado as E
from ..nucleo.i18n import tr
from ..nucleo.sistemas import tecnologia
from . import ayudas_b as A
from . import textos
from .modelo import Accion, Campo, Documento, Eleccion, Formulario, OpcionSimple, Seccion, Vista
from .sesion import Sesion

ORDENES_CUBIERTAS = ("investigar", "dejar_de_investigar", "fijar_reparto_ciencia", "construir_prototipo", "industrializar", "fomentar_adopcion", "espiar")

SECCIONES_DESBLOQUEO = {"tecnologias": "Tecnologías", "edificios": "Edificios", "componentes": "Componentes de naves", "leyes": "Leyes",
	"gobiernos": "Gobiernos", "unidades": "Unidades militares", "megaestructuras": "Megaestructuras"}


def texto_estado(resumen: dict[str, Any]) -> str:
	"""Estado de una tecnología dicho con su paso de cuatro."""
	estado = resumen.get("estado", "desconocida")
	coste = max(0.01, float(resumen.get("coste", 1.0)))
	if estado == "desconocida":
		return tr("sin empezar, se puede investigar") if resumen.get("disponible") else tr("sin empezar, faltan requisitos")
	if estado == E.TEC_INVESTIGANDO:
		avance = textos.fraccion(min(1.0, float(resumen.get("progreso", 0.0)) / coste))
		cola = tr(", en la cola") if resumen.get("en_cola") else tr(", parada")
		return tr("paso 1 de 4, investigando, {avance}", avance=avance) + cola
	if estado == E.TEC_CONOCIDA:
		return tr("paso 2 de 4, conocida, falta el prototipo")
	if estado == E.TEC_PROTOTIPO:
		return tr("paso 3 de 4, con prototipo, falta la producción en serie")
	if estado == E.TEC_PRODUCCION:
		return tr("paso 4 de 4, en producción, adoptada al {n}", n=textos.fraccion(float(resumen.get("adopcion", 0.0))))
	return tr("completa: adoptada por la sociedad")


def _fila(s: Sesion, resumen: dict[str, Any]) -> tuple[str, list[str]]:
	"""Fila de la tabla de tecnologías."""
	tipo = tr("básica") if resumen.get("tipo") == "basica" else tr("aplicada")
	nombre = tr(resumen["nombre"]) + (tr(" (especulativa)") if resumen.get("especulativa") else "")
	return resumen["id"], [nombre, texto_estado(resumen), A.era(s, resumen["era"]), textos.clave_legible(resumen["rama"]), tipo, textos.cantidad(float(resumen["coste"]))]


def ficha(s: Sesion, tec: str) -> str:
	"""Ficha completa de una tecnología, en párrafos."""
	jugador = s.jugador
	datos = tecnologia.ficha_tec(s.mundo, jugador, tec) if jugador else {}
	if not datos:
		return tr("No hay datos de esa tecnología.")
	lineas = [f"{tr(datos['nombre'])}. {tr(datos['descripcion']) if datos.get('descripcion') else ''}".strip()]
	lineas.append(tr("Era: {era}. Rama: {rama}. Ciencia {tipo}.", era=A.era(s, datos["era"]), rama=textos.clave_legible(datos["rama"]), tipo=tr("básica") if datos["tipo"] == "basica" else tr("aplicada")))
	if datos.get("especulativa"):
		lineas.append(tr("Es una tecnología especulativa: no hay base física conocida que la respalde."))
	lineas.append(tr("Estado: {estado}.", estado=texto_estado(datos)))
	if datos.get("origen") and datos["origen"] != "propia":
		lineas.append(tr("Llegó por: {origen}.", origen=textos.clave_legible(datos["origen"])))
	coste = tecnologia.coste_efectivo(s.mundo, jugador, s.contenido.uno("tecnologias", tec))
	lineas.append(tr("Coste de investigación: {coste} puntos (tu ciencia básica lo deja en {efectivo}). Produces {puntos} puntos por turno.",
		coste=textos.cantidad(float(datos["coste"])), efectivo=textos.cantidad(coste), puntos=textos.cantidad(tecnologia.puntos_investigacion(s.mundo, jugador))))
	if datos.get("faltan"):
		lineas.append(tr("Para poder investigarla:"))
		lineas.append(A.faltan(datos["faltan"]))
	for clave, titulo in (("requiere", "Requisitos directos"), ("requiere_alguna", "Basta con una de estas"), ("indirectos", "Requisitos indirectos")):
		if datos.get(clave):
			nombres = ", ".join(f"{tr(r['nombre'])} ({tr('conocida') if r['conocida'] else tr('pendiente')})" for r in datos[clave])
			lineas.append(f"{tr(titulo)}: {nombres}.")
	if datos.get("basica_exigida"):
		lineas.append(tr("Exige ciencia básica acumulada: {exigida}; tienes {tienes}.", exigida=textos.cantidad(datos["basica_exigida"]), tienes=textos.cantidad(datos["basica_acumulada"])))
	if datos.get("prototipo"):
		lineas.append(tr("El prototipo consume: {coste}.", coste=A.recursos(s, datos["prototipo"])))
	if datos.get("requiere_edificio"):
		lineas.append(tr("El prototipo se construye en: {edificio}.", edificio=textos.nombre(s.contenido, "edificios", datos["requiere_edificio"])))
	if datos.get("industria"):
		lineas.append(tr("La producción en serie pide una capacidad industrial de {pide}; la tuya es {tienes}.", pide=textos.cantidad(datos["industria"]), tienes=textos.cantidad(datos["capacidad_industrial"])))
	if datos.get("efectos"):
		lineas.append(tr("Efectos una vez adoptada: {efectos}.", efectos=textos.efectos(datos["efectos"])))
	for seccion, nombres in sorted(datos.get("desbloquea", {}).items()):
		lineas.append(f"{tr('Desbloquea')} {tr(SECCIONES_DESBLOQUEO.get(seccion, seccion)).lower()}: {', '.join(tr(n) for n in nombres)}.")
	if datos.get("excluye"):
		lineas.append(tr("Es incompatible con: {lista}. Elegir una cierra la otra.", lista=", ".join(tr(n) for n in datos["excluye"])))
	if datos.get("obsoleta"):
		lineas.append(tr("Deja obsoletas: {lista}.", lista=", ".join(tr(n) for n in datos["obsoleta"])))
	return "\n".join(linea for linea in lineas if linea)


def _estado_de(s: Sesion, tec: str | None) -> str:
	situacion = s.jugador.tecnologias.get(tec or "") if s.jugador else None
	return situacion.estado if situacion else "desconocida"


def _ruta(s: Sesion, tec: str | None) -> Documento:
	"""Documento con lo que falta, en orden, para llegar a una tecnología."""
	pasos = tecnologia.ruta_hasta(s.mundo, s.jugador, tec or "")
	nombre = textos.nombre(s.contenido, "tecnologias", tec or "")
	if not pasos:
		return Documento(tr("Ruta hasta {tec}", tec=nombre), tr("Ya conoces esta tecnología: no falta nada por investigar."))
	lineas = [tr("Para llegar a {tec} faltan {n} tecnologías, en este orden:", tec=nombre, n=len(pasos))]
	total = 0.0
	for indice, paso in enumerate(pasos, 1):
		total += float(paso["coste"])
		lineas.append(tr("{n}. {tec}, de la era {era}: {coste} puntos. {estado}.", n=indice, tec=tr(paso["nombre"]), era=A.era(s, paso["era"]), coste=textos.cantidad(float(paso["coste"])), estado=texto_estado(paso)))
	puntos = max(0.01, tecnologia.puntos_investigacion(s.mundo, s.jugador))
	lineas.append(tr("En total, {total} puntos: unos {turnos} turnos al ritmo actual.", total=textos.cantidad(total), turnos=round(total / puntos)))
	return Documento(tr("Ruta hasta {tec}", tec=nombre), "\n".join(lineas))


def _acciones(s: Sesion) -> list[Accion]:
	"""Acciones comunes a todas las tablas de tecnologías."""
	def falta_estado(esperado: str, mensaje: str):
		return lambda tec: "" if _estado_de(s, tec) == esperado else tr(mensaje)

	def puede_investigar(tec: str | None) -> str:
		if _estado_de(s, tec) not in ("desconocida", E.TEC_INVESTIGANDO):
			return tr("Esa tecnología ya la conoces.")
		if tec in s.jugador.investigando:
			return tr("Ya está en la cola de investigación.")
		return A.faltan(tecnologia.faltan_para_investigar(s.mundo, s.jugador, s.contenido.uno("tecnologias", tec)))

	return [
		Accion("investigar", tr("Investigar"), tr("Pone la tecnología en la cola de investigación. Se investiga la primera de la cola; las demás esperan."),
			disponible=puede_investigar,
			campos=lambda tec: [Campo("primero", tr("Ponerla la primera de la cola"), "si_no", defecto=False, ayuda=tr("Si lo marcas, se investiga antes que las que ya esperaban."))],
			orden=lambda tec, v: {"tipo": "investigar", "tec": tec, "primero": bool(v.get("primero"))}),
		Accion("dejar", tr("Quitar de la cola"), tr("Deja de investigarla. El progreso hecho no se pierde."),
			disponible=lambda tec: "" if tec in s.jugador.investigando else tr("No está en la cola de investigación."),
			orden=lambda tec, v: {"tipo": "dejar_de_investigar", "tec": tec}),
		Accion("prototipo", tr("Construir el prototipo"), tr("Segundo paso: fabrica el primer ejemplar con materiales de un asentamiento. Sin prototipo no hay producción."),
			disponible=falta_estado(E.TEC_CONOCIDA, "Solo se hace el prototipo de una tecnología conocida que aún no lo tiene."),
			campos=lambda tec: [Campo("asentamiento", tr("Asentamiento que pone los materiales"), "opcion", A.asentamientos_propios(s), ayuda=tr("Debe tener los materiales y, si la tecnología lo pide, el edificio adecuado.")),
				Campo("pagar_con_tesoro", tr("Comprar con el tesoro los materiales que falten"), "si_no", defecto=False,
					ayuda=tr("Si al asentamiento le falta algún material, se compra con dinero del tesoro. Sale más caro que tenerlo en el almacén."))],
			orden=lambda tec, v: {"tipo": "construir_prototipo", "tec": tec, "asentamiento": v.get("asentamiento", ""), **({"pagar_con_tesoro": True} if v.get("pagar_con_tesoro") else {})}),
		Accion("industrializar", tr("Llevar a producción en serie"), tr("Tercer paso: exige capacidad industrial suficiente. Desde ahí la sociedad empieza a adoptarla."),
			disponible=falta_estado(E.TEC_PROTOTIPO, "Solo se industrializa una tecnología que ya tiene prototipo."),
			orden=lambda tec, v: {"tipo": "industrializar", "tec": tec}),
		Accion("fomentar", tr("Fomentar su adopción"), tr("Paga campañas y formación para que la gente la adopte al doble de ritmo durante unos turnos."),
			disponible=falta_estado(E.TEC_PRODUCCION, "Solo se fomenta una tecnología que ya está en producción y aún no se ha adoptado del todo."),
			orden=lambda tec, v: {"tipo": "fomentar_adopcion", "tec": tec}),
		Accion("ruta", tr("Ruta hasta aquí"), tr("Lista ordenada de lo que falta por investigar para llegar a esta tecnología, con su coste."), abrir=lambda tec: _ruta(s, tec)),
		Accion("buscar", tr("Buscar una tecnología"), tr("Busca por nombre, rama o descripción en todo el árbol."), necesita_fila=False, abrir=lambda tec: _buscar(s)),
		Accion("reparto", tr("Repartir el esfuerzo investigador"), tr("Decide qué parte de la ciencia va a investigación básica. La básica acumula saber que abarata las aplicadas y que las más avanzadas exigen."),
			necesita_fila=False,
			campos=lambda tec: [Campo("basica", tr("Porcentaje para ciencia básica"), "entero", defecto=round(s.jugador.reparto_basica * 100), minimo=0, maximo=100, paso=5,
				ayuda=tr("El resto va a las tecnologías aplicadas de la cola."))],
			orden=lambda tec, v: {"tipo": "fijar_reparto_ciencia", "basica": float(v.get("basica", 50)) / 100.0}),
		Accion("espiar", tr("Espiar a otra civilización"), tr("Intenta robar conocimiento. Cuesta dinero, puede fallar y, si se descubre, daña la relación."),
			necesita_fila=False,
			disponible=lambda tec: "" if A.conocidas(s) else tr("No conoces a ninguna otra civilización."),
			campos=lambda tec: [
				Campo("objetivo", tr("Civilización"), "opcion", [(f.id, f.nombre) for f in A.conocidas(s)], ayuda=tr("A quién se espía.")),
				Campo("tec", tr("Tecnología buscada"), "opcion", lambda v: _robables(s, v.get("objetivo")), obligatorio=False,
					ayuda=tr("Deja «la que se pueda» para que los agentes traigan lo que encuentren.")),
			],
			orden=lambda tec, v: {"tipo": "espiar", "objetivo": v.get("objetivo", ""), "tec": v.get("tec") or ""}),
	]


def _robables(s: Sesion, objetivo: str | None) -> list[tuple[str, str]]:
	"""Tecnologías que el otro tiene y el jugador no (solo se sabe lo que el contacto deja ver: su era)."""
	opciones = [("", tr("La que se pueda"))]
	otra = s.partida.facciones.get(objetivo or "")
	if otra is None:
		return opciones
	for identificador, situacion in sorted(otra.tecnologias.items()):
		if situacion.estado != E.TEC_INVESTIGANDO and _estado_de(s, identificador) in ("desconocida", E.TEC_INVESTIGANDO) and identificador in s.contenido.de("tecnologias"):
			opciones.append((identificador, textos.nombre(s.contenido, "tecnologias", identificador)))
	return opciones


def vista_tecnologias(s: Sesion, clave: str, titulo: str, elegir: Any, vacia: str = "") -> Vista:
	"""Tabla de tecnologías; ``elegir()`` devuelve la lista de resúmenes que se enseña."""
	return Vista(clave, titulo, [tr("Tecnología"), tr("Estado"), tr("Era"), tr("Rama"), tr("Tipo"), tr("Coste")],
		lambda: [_fila(s, r) for r in elegir()], lambda tec: ficha(s, tec), _acciones(s),
		ayuda=tr("Cada tecnología pasa por cuatro pasos: investigarla, construir su prototipo, llevarla a producción y que la sociedad la adopte. Tabulador abre la ficha completa."),
		vacia=vacia or tr("No hay tecnologías en esta lista."), resumen=lambda: _resumen_corto(s))


def _resumen_corto(s: Sesion) -> str:
	jugador = s.jugador
	puntos = tecnologia.puntos_investigacion(s.mundo, jugador)
	cola = ", ".join(textos.nombre(s.contenido, "tecnologias", t) for t in jugador.investigando) or tr("nada")
	return tr("Produces {puntos} puntos de investigación por turno. En la cola: {cola}.", puntos=textos.cantidad(puntos), cola=cola)


def _buscar(s: Sesion) -> Formulario:
	"""Formulario de búsqueda que abre una tabla con lo encontrado."""
	def aceptar(valores: dict[str, Any]) -> Any:
		texto = str(valores.get("texto", "")).strip()
		if not texto:
			return tr("Escribe algo que buscar.")
		return vista_tecnologias(s, "ciencia_busqueda", tr("Tecnologías que contienen «{texto}»", texto=texto), lambda: _buscar_traducido(s, texto),
			tr("Ninguna tecnología contiene ese texto."))

	return Formulario(tr("Buscar una tecnología"), [Campo("texto", tr("Texto que buscar"), "texto", ayuda=tr("Parte del nombre, de la rama o de la descripción."))], aceptar)


def _buscar_traducido(s: Sesion, texto: str) -> list[dict[str, Any]]:
	"""Busca en el texto original y también en los nombres traducidos."""
	jugador = s.jugador
	encontrados = {r["id"]: r for r in tecnologia.buscar(s.mundo, jugador, texto)}
	aguja = texto.lower()
	for era in tecnologia.arbol(s.mundo, jugador):
		for rama in era["ramas"]:
			for resumen in rama["tecnologias"]:
				if aguja in tr(resumen["nombre"]).lower():
					encontrados.setdefault(resumen["id"], resumen)
	return sorted(encontrados.values(), key=lambda r: (s.mundo.orden_era(r["era"]), tr(r["nombre"])))


def _de_era(s: Sesion, era: str) -> list[dict[str, Any]]:
	for entrada in tecnologia.arbol(s.mundo, s.jugador):
		if entrada["era"] == era:
			return [t for rama in entrada["ramas"] for t in rama["tecnologias"]]
	return []


def _en_curso(s: Sesion) -> list[dict[str, Any]]:
	"""La cola, lo que espera prototipo o industria, y lo que se puede empezar ahora."""
	jugador = s.jugador
	definiciones = s.contenido.de("tecnologias")
	orden: list[str] = list(jugador.investigando)
	for estado in (E.TEC_CONOCIDA, E.TEC_PROTOTIPO, E.TEC_PRODUCCION):
		orden += sorted(i for i, sit in jugador.tecnologias.items() if sit.estado == estado and i not in orden)
	orden += [i for i in tecnologia.disponibles(s.mundo, jugador) if i not in orden]
	todas = {t["id"]: t for era in tecnologia.arbol(s.mundo, jugador) for rama in era["ramas"] for t in rama["tecnologias"]}
	return [todas[i] for i in orden if i in todas and i in definiciones]


def _arbol(s: Sesion) -> Eleccion:
	"""Menú de eras del árbol tecnológico."""
	jugador = s.jugador
	opciones = []
	for entrada in tecnologia.arbol(s.mundo, jugador):
		tecs = [t for rama in entrada["ramas"] for t in rama["tecnologias"]]
		hechas = sum(1 for t in tecs if t["estado"] not in ("desconocida", E.TEC_INVESTIGANDO))
		texto = tr("{era}: {hechas} de {total} conocidas", era=tr(entrada["nombre"]), hechas=hechas, total=len(tecs))
		opciones.append(OpcionSimple(texto, lambda e=entrada: vista_tecnologias(s, f"ciencia_{e['era']}", tr("Tecnologías de la era {era}", era=tr(e["nombre"])), lambda: _de_era(s, e["era"])),
			tr("Abre la tabla de tecnologías de esta era, ordenadas por rama y coste.")))
	return Eleccion(tr("Árbol tecnológico por eras"), opciones, ayuda=tr("Elige una era para ver sus tecnologías. Solo se puede investigar hasta una era por delante de la tuya."))


def _panorama(s: Sesion) -> Documento:
	"""Resumen de la ciencia de la civilización."""
	jugador = s.jugador
	datos = tecnologia.panorama(s.mundo, jugador)
	lineas = [
		tr("Tu civilización produce {puntos} puntos de investigación por turno.", puntos=textos.cantidad(datos["puntos"])),
		tr("El {n} del esfuerzo va a ciencia básica. Saber básico acumulado: {saber}.", n=textos.fraccion(datos["reparto_basica"]), saber=textos.cantidad(datos["conocimiento_basico"])),
		tr("Educación media: {n}. Capacidad industrial para producir en serie: {industria}.", n=textos.fraccion(datos["educacion"]), industria=textos.cantidad(datos["capacidad_industrial"])),
		tr("En la cola de investigación: {lista}.", lista=", ".join(tr(t["nombre"]) for t in datos["cola"]) or tr("nada")),
		tr("Conocidas que esperan prototipo: {lista}.", lista=", ".join(tr(n) for n in datos["pendientes_prototipo"]) or tr("ninguna")),
		tr("Con prototipo que esperan producción: {lista}.", lista=", ".join(tr(n) for n in datos["pendientes_industria"]) or tr("ninguna")),
		tr("En producción y adoptándose: {lista}.", lista=", ".join(tr(n) for n in datos["en_adopcion"]) or tr("ninguna")),
	]
	origen = A.sumandos(_explicar(s, "investigacion"))
	lineas.append(tr("Lo que modifica tu investigación:"))
	lineas.append(origen)
	return Documento(tr("Panorama de la ciencia"), "\n".join(lineas))


def _explicar(s: Sesion, clave: str) -> list[tuple[str, float]]:
	from ..nucleo.sistemas import modificadores
	return modificadores.explicar_modificador(s.mundo, s.jugador, clave)


def secciones(s: Sesion) -> list[Seccion]:
	"""Entradas del centro de mando para la ciencia."""
	def estado() -> str:
		jugador = s.jugador
		if jugador is None:
			return ""
		pendientes = sum(1 for sit in jugador.tecnologias.values() if sit.estado in (E.TEC_CONOCIDA, E.TEC_PROTOTIPO))
		if not jugador.investigando:
			return tr("nada en la cola")
		return tr("{n} en la cola, {p} esperan un paso tuyo", n=len(jugador.investigando), p=pendientes)

	return [
		Seccion("ciencia", tr("Investigación"), lambda: vista_tecnologias(s, "ciencia", tr("Investigación en curso y disponible"), lambda: _en_curso(s),
			tr("No hay nada que investigar ahora. Mira el árbol por eras para ver qué falta.")),
			tr("Lo que se investiga, lo que espera un paso tuyo (prototipo o producción) y lo que se puede empezar ahora."), era_minima="primitiva", estado=estado, atajo="i"),
		Seccion("ciencia_arbol", tr("Árbol tecnológico"), lambda: _arbol(s), tr("Todas las tecnologías, era por era, con su estado y sus dependencias."), era_minima="primitiva"),
		Seccion("ciencia_panorama", tr("Panorama de la ciencia"), lambda: _panorama(s), tr("Cuánto investigas, en qué y qué lo favorece o lo frena."), era_minima="primitiva"),
	]
