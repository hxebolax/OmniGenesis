"""Pruebas de las pantallas de ciencia, política y relaciones, sin interfaz.

Recorren todas las secciones, vistas, filas, detalles, campos y opciones sobre partidas reales,
dan órdenes representativas a través de la sesión y comprueban que ninguna orden del núcleo de
estas áreas se queda sin pantalla.
"""

from __future__ import annotations

from typing import Any

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import automatizacion, conflictos, crisis, diplomacia, eventos, politica, tecnologia, victoria
from omnigenesis.presentacion import vistas_ciencia, vistas_politica, vistas_relaciones
from omnigenesis.presentacion.modelo import Accion, Documento, Eleccion, Formulario, Vista
from omnigenesis.presentacion.sesion import Sesion

MODULOS = (vistas_ciencia, vistas_politica, vistas_relaciones)


def crear(tmp_path, era: str, semilla: int = 4242) -> Sesion:
	"""Sesión con una partida en la era pedida y contacto con los rivales."""
	s = Sesion(pruebas=True, carpeta_config=tmp_path)
	s.nueva_partida("prueba", E.ConfigPartida(num_rivales=2), semilla, era_inicio=era)
	for _ in range(2):
		s.pasar_turnos(1)
	for otra in list(s.partida.facciones.values()):
		if otra.id != s.jugador.id:
			diplomacia.establecer_contacto(s.mundo, s.jugador.id, otra.id, "prueba")
	return s


def rival(s: Sesion) -> E.Faccion:
	return next(f for f in s.partida.facciones.values() if f.id != s.jugador.id and f.viva)


def accion_de(vista: Vista, clave: str) -> Accion:
	return next(a for a in vista.acciones if a.clave == clave)


def vista_de(s: Sesion, modulo: Any, clave: str) -> Vista:
	abierto = next(sec for sec in modulo.secciones(s) if sec.clave == clave).abrir()
	assert isinstance(abierto, Vista)
	return abierto


def valores_de_serie(campos: Any) -> dict[str, Any]:
	"""Valores que pondría un formulario sin tocar nada: el de serie o la primera opción."""
	valores: dict[str, Any] = {}
	for campo in campos:
		opciones = campo.opciones(valores) if callable(campo.opciones) else campo.opciones
		if campo.tipo == "opcion":
			ids = [valor for valor, _texto in opciones]
			valores[campo.clave] = campo.defecto if campo.defecto in ids else (ids[0] if ids else None)
		elif campo.tipo == "multiple":
			valores[campo.clave] = list(campo.defecto or [])
		elif campo.tipo == "si_no":
			valores[campo.clave] = bool(campo.defecto)
		elif campo.tipo in ("entero", "decimal"):
			valores[campo.clave] = campo.defecto if campo.defecto is not None else (campo.minimo or 0)
		else:
			valores[campo.clave] = campo.defecto or ""
	return valores


def recorrer(abierto: Any, profundidad: int = 0) -> int:
	"""Recorre todo lo alcanzable desde un elemento de pantalla. Devuelve cuántas cosas ha visitado."""
	visitados = 1
	if profundidad > 3:
		return visitados
	if isinstance(abierto, Documento):
		assert abierto.titulo and isinstance(abierto.texto, str) and abierto.texto
	elif isinstance(abierto, Eleccion):
		opciones = abierto.opciones() if callable(abierto.opciones) else abierto.opciones
		assert abierto.titulo and abierto.ayuda
		for opcion in opciones:
			assert opcion.texto and opcion.ayuda
			if opcion.accion is not None:
				visitados += recorrer(opcion.accion(), profundidad + 1)
	elif isinstance(abierto, Formulario):
		assert abierto.titulo
		for campo in abierto.campos:
			assert campo.etiqueta and campo.ayuda
	elif isinstance(abierto, Vista):
		assert abierto.titulo and abierto.ayuda and abierto.columnas
		filas = abierto.filas()
		if abierto.resumen is not None:
			assert isinstance(abierto.resumen(), str)
		for _id, celdas in filas:
			assert len(celdas) == len(abierto.columnas), abierto.clave
			assert all(isinstance(celda, str) for celda in celdas), abierto.clave
		muestra = [identificador for identificador, _celdas in filas[:6]]
		for identificador in muestra:
			texto = abierto.detalle(identificador)
			assert isinstance(texto, str) and texto.strip(), (abierto.clave, identificador)
		for accion in abierto.acciones:
			assert accion.etiqueta and accion.ayuda, accion.clave
			assert accion.orden is not None or accion.abrir is not None, accion.clave
			objetivos = [None] if not accion.necesita_fila else muestra[:3]
			for identificador in objetivos:
				if accion.disponible is not None:
					assert isinstance(accion.disponible(identificador), str)
				valores: dict[str, Any] = {}
				if accion.campos is not None:
					campos = list(accion.campos(identificador))
					valores = valores_de_serie(campos)
					for campo in campos:
						assert campo.etiqueta and campo.ayuda, (accion.clave, campo.clave)
						opciones = campo.opciones(valores) if callable(campo.opciones) else campo.opciones
						for valor, texto in opciones:
							assert isinstance(texto, str) and texto
							if campo.detalle is not None and valor:
								assert isinstance(campo.detalle(valor, valores), str)
				if accion.previa is not None:
					assert isinstance(accion.previa(identificador, valores), str)
				if accion.confirmar is not None:
					assert accion.confirmar(identificador, valores)
				if accion.orden is not None:
					orden = accion.orden(identificador, valores)
					assert isinstance(orden, dict) and orden.get("tipo"), accion.clave
				if accion.abrir is not None:
					visitados += recorrer(accion.abrir(identificador), profundidad + 1)
	else:
		raise AssertionError(f"Tipo de pantalla inesperado: {type(abierto).__name__}")
	return visitados


def preparar_de_todo(s: Sesion) -> None:
	"""Llena la partida de cosas que enseñar: ejército, política, crisis, decisión, propuesta y guerra."""
	jugador, otro = s.jugador, rival(s)
	unidades = conflictos.unidades_disponibles(s.mundo, jugador)
	if unidades:
		s.ordenar({"tipo": "reclutar", "asentamiento": jugador.capital, "unidad": unidades[-1]["id"], "cantidad": 1})
	s.ordenar({"tipo": "crear_politica", "nombre": "Gobernadora", "ambito": "asentamiento", "objetivos": ["crecimiento"], "permisos": {"construir": True}, "presupuesto": 40})
	if jugador.politicas:
		s.ordenar({"tipo": "asignar_gobernador", "politica": next(iter(jugador.politicas)), "asentamiento": jugador.capital})
	for tipo in sorted(s.contenido.de("crisis")):
		if crisis.desencadenar(s.mundo, tipo, jugador, jugador.capital) is not None:
			break
	evento = next(e for e in s.contenido.ordenados("eventos", "id") if len(e.get("opciones", [])) > 1)
	eventos.lanzar(s.mundo, jugador, evento, s.partida.asentamientos[jugador.capital])
	s.ordenar({"tipo": "proponer", "faccion": otro.id, "para": jugador.id, "tratado": "comercio"})
	s.pasar_turnos(2)


@pytest.mark.parametrize("era", ["antigua", "contemporanea"])
def test_todas_las_pantallas_se_recorren_sin_fallos(tmp_path, era):
	s = crear(tmp_path, era)
	preparar_de_todo(s)
	total = 0
	claves: set[str] = set()
	for modulo in MODULOS:
		secciones = modulo.secciones(s)
		assert secciones
		for seccion in secciones:
			assert seccion.titulo and seccion.ayuda and seccion.era_minima and tuple(seccion.fases) == ("social",)
			assert seccion.clave not in claves, f"Sección repetida: {seccion.clave}"
			claves.add(seccion.clave)
			if seccion.estado is not None:
				assert isinstance(seccion.estado(), str)
			total += recorrer(seccion.abrir())
	assert total > 30


def test_pantallas_en_plena_guerra(tmp_path):
	s = crear(tmp_path, "antigua")
	preparar_de_todo(s)
	otro = rival(s)
	guerra = vista_de(s, vistas_relaciones, "diplomacia")
	ok, texto, _r = s.ordenar(accion_de(guerra, "guerra").orden(otro.id, {"objetivo": "tributo"}))
	assert ok, texto
	assert conflictos.guerras_de(s.mundo, s.jugador.id)
	for clave in ("diplomacia", "militar", "guerras", "tratados"):
		assert recorrer(vista_de(s, vistas_relaciones, clave)) >= 1
	guerras = vista_de(s, vistas_relaciones, "guerras")
	identificador = guerras.filas()[0][0]
	assert "Objetivo" in guerras.detalle(identificador) or guerras.detalle(identificador)
	assert accion_de(guerra, "proponer").disponible(otro.id)
	assert accion_de(guerra, "paz").disponible(otro.id) == ""
	ok, texto, _r = s.ordenar(accion_de(guerras, "rendirse").orden(identificador, {}))
	assert ok, texto
	assert not conflictos.guerras_de(s.mundo, s.jugador.id)


def test_investigar_y_reparto(tmp_path):
	s = crear(tmp_path, "antigua")
	vista = vista_de(s, vistas_ciencia, "ciencia")
	tec = tecnologia.disponibles(s.mundo, s.jugador)[0]
	investigar = accion_de(vista, "investigar")
	assert investigar.disponible(tec) == ""
	ok, texto, _r = s.ordenar(investigar.orden(tec, {"primero": True}))
	assert ok, texto
	assert s.jugador.investigando[0] == tec
	assert investigar.disponible(tec)
	assert any(identificador == tec for identificador, _celdas in vista.filas())
	ok, _texto, _r = s.ordenar(accion_de(vista, "reparto").orden(None, {"basica": 80}))
	assert ok and s.jugador.reparto_basica == pytest.approx(0.8)
	ok, _texto, _r = s.ordenar(accion_de(vista, "dejar").orden(tec, {}))
	assert ok and tec not in s.jugador.investigando
	ruta = accion_de(vista, "ruta").abrir(tec)
	assert isinstance(ruta, Documento) and ruta.texto
	busqueda = accion_de(vista, "buscar").abrir(None)
	assert isinstance(busqueda, Formulario)
	assert isinstance(busqueda.al_aceptar({"texto": ""}), str)
	nombre = s.contenido.uno("tecnologias", tec)["nombre"]
	encontrada = busqueda.al_aceptar({"texto": nombre[:5]})
	assert isinstance(encontrada, Vista) and any(i == tec for i, _c in encontrada.filas())


def test_promulgar_y_derogar_una_ley(tmp_path):
	s = crear(tmp_path, "antigua")
	vista = vista_de(s, vistas_politica, "leyes")
	posibles = [ley["id"] for ley in politica.leyes_disponibles(s.mundo, s.jugador) if ley["puede"] and not ley["vigente"]]
	assert posibles, "Debe haber alguna ley que se pueda promulgar en la era antigua"
	ley = posibles[0]
	promulgar = accion_de(vista, "promulgar")
	assert promulgar.disponible(ley) == ""
	ok, texto, _r = s.ordenar(promulgar.orden(ley, {}))
	assert ok, texto
	assert ley in s.jugador.leyes
	assert promulgar.disponible(ley)
	derogar = accion_de(vista, "derogar")
	assert derogar.disponible(ley) == ""
	ok, texto, _r = s.ordenar(derogar.orden(ley, {"forzar": False}))
	assert ok, texto
	assert ley not in s.jugador.leyes


def test_proponer_tratado_y_la_ia_responde(tmp_path):
	s = crear(tmp_path, "antigua")
	otro = rival(s)
	vista = vista_de(s, vistas_relaciones, "diplomacia")
	proponer = accion_de(vista, "proponer")
	campos = list(proponer.campos(otro.id))
	valores = valores_de_serie(campos)
	aceptables = [p["tipo"] for p in diplomacia.que_aceptaria(s.mundo, s.jugador.id, otro.id) if p["aceptaria"]]
	valores["tratado"] = aceptables[0] if aceptables else "comercio"
	previa = proponer.previa(otro.id, valores)
	assert otro.nombre in previa
	antes = len(s.partida.propuestas)
	ok, texto, _r = s.ordenar(proponer.orden(otro.id, valores))
	assert ok, texto
	nuevas = [p for p in s.partida.propuestas.values()][antes:]
	assert nuevas and nuevas[0].estado != "pendiente", "La IA debe contestar en el acto"
	if aceptables:
		assert any(t.vigente and t.tipo == valores["tratado"] for t in s.partida.tratados.values())
		assert vista_de(s, vistas_relaciones, "tratados").filas()


def test_responder_a_una_propuesta_recibida(tmp_path):
	s = crear(tmp_path, "antigua")
	otro = rival(s)
	s.ordenar({"tipo": "proponer", "faccion": otro.id, "para": s.jugador.id, "tratado": "comercio"})
	vista = vista_de(s, vistas_relaciones, "propuestas")
	filas = vista.filas()
	assert filas
	# Puede haber otras propuestas de la IA en la lista: se localiza la de esta prueba por quien la hace.
	identificador = next(i for i, _celdas in filas if s.partida.propuestas[i].de == otro.id)
	assert otro.nombre in vista.detalle(identificador)
	ok, texto, _r = s.ordenar(accion_de(vista, "aceptar").orden(identificador, {}))
	assert ok, texto
	assert s.partida.propuestas[identificador].estado == "aceptada"
	assert not any(i == identificador for i, _c in vista.filas())


def test_reclutar_y_licenciar(tmp_path):
	s = crear(tmp_path, "antigua")
	vista = vista_de(s, vistas_relaciones, "militar")
	reclutar = accion_de(vista, "reclutar")
	valores = valores_de_serie(reclutar.campos(None))
	valores["unidad"] = conflictos.unidades_disponibles(s.mundo, s.jugador)[-1]["id"]
	ok, texto, _r = s.ordenar(reclutar.orden(None, valores))
	assert ok, texto
	filas = vista.filas()
	assert len(filas) == 1
	ejercito = filas[0][0]
	assert vista.detalle(ejercito)
	postura = accion_de(vista, "postura")
	assert "atacar" not in [valor for valor, _t in postura.campos(ejercito)[0].opciones], "Sin objetivo no se ofrece la postura de ataque"
	ok, texto, _r = s.ordenar(postura.orden(ejercito, {"postura": "defender"}))
	assert ok and s.partida.ejercitos[ejercito].postura == "defender"
	ok, texto, _r = s.ordenar(accion_de(vista, "licenciar").orden(ejercito, {"unidad": "", "cantidad": 0}))
	assert ok, texto
	assert not conflictos.fuerzas_de(s.mundo, s.jugador.id)


def test_politica_automatica_con_gobernador(tmp_path):
	s = crear(tmp_path, "antigua")
	vista = vista_de(s, vistas_relaciones, "automatizacion")
	crear_politica = accion_de(vista, "crear")
	valores = valores_de_serie(crear_politica.campos(None))
	valores.update({"nombre": "Intendente", "permisos": ["construir"], "presupuesto": 60})
	ok, texto, _r = s.ordenar(crear_politica.orden(None, valores))
	assert ok, texto
	identificador = vista.filas()[0][0]
	asignar = accion_de(vista, "asignar")
	destino = valores_de_serie(asignar.campos(identificador))["destino"]
	ok, texto, _r = s.ordenar(asignar.orden(identificador, {"destino": destino}))
	assert ok, texto
	assert s.partida.asentamientos[s.jugador.capital].gobernador == identificador
	assert isinstance(accion_de(vista, "previa").abrir(identificador), Documento)
	assert isinstance(accion_de(vista, "historial").abrir(identificador), Documento)
	editar = accion_de(vista, "editar")
	valores = valores_de_serie(editar.campos(identificador))
	valores["presupuesto"] = 5
	ok, texto, _r = s.ordenar(editar.orden(identificador, valores))
	assert ok and s.jugador.politicas[identificador].presupuesto == pytest.approx(5)
	assert s.jugador.politicas[identificador].permisos.get("construir") is True
	ok, texto, _r = s.ordenar(accion_de(vista, "retirar").orden(None, {"asentamiento": s.jugador.capital}))
	assert ok and not s.partida.asentamientos[s.jugador.capital].gobernador


def test_decidir_un_evento(tmp_path):
	s = crear(tmp_path, "antigua")
	evento = next(e for e in s.contenido.ordenados("eventos", "id") if len(e.get("opciones", [])) > 1)
	decision = eventos.lanzar(s.mundo, s.jugador, evento, s.partida.asentamientos[s.jugador.capital])
	assert decision
	vista = vista_de(s, vistas_politica, "decisiones")
	assert any(i == decision for i, _c in vista.filas())
	assert "Opciones" in vista.detalle(decision) or vista.detalle(decision)
	decidir = accion_de(vista, "decidir")
	valores = valores_de_serie(decidir.campos(decision))
	assert valores["opcion"]
	ok, texto, _r = s.ordenar(decidir.orden(decision, valores))
	assert ok, texto
	assert decision not in s.partida.decisiones_pendientes


def test_responder_a_una_crisis(tmp_path):
	s = crear(tmp_path, "antigua")
	activa = None
	for tipo in sorted(s.contenido.de("crisis")):
		activa = crisis.desencadenar(s.mundo, tipo, s.jugador, s.jugador.capital)
		if activa is not None:
			break
	assert activa is not None
	vista = vista_de(s, vistas_politica, "crisis")
	assert any(i == activa.id for i, _c in vista.filas())
	responder = accion_de(vista, "responder")
	campo = responder.campos(activa.id)[0]
	posibles = [r["id"] for r in crisis.crisis_activas(s.mundo, s.jugador)[0]["respuestas"] if r.get("puede", True)]
	assert posibles and all(campo.detalle(valor, {}) for valor, _t in campo.opciones)
	ok, texto, _r = s.ordenar(responder.orden(activa.id, {"respuesta": posibles[-1]}))
	assert ok, texto
	assert responder.disponible(activa.id)


def test_derrota_ofrece_continuar_con_un_heredero(tmp_path):
	s = crear(tmp_path, "antigua")
	heredero = rival(s)
	s.partida.decisiones_pendientes["derrota"] = {"tipo": "derrota", "opciones": [heredero.id], "faccion": s.jugador.id, "lugar": "", "turno": s.partida.turno}
	vista = vista_de(s, vistas_politica, "decisiones")
	assert any(i == "derrota" for i, _c in vista.filas())
	decidir = accion_de(vista, "decidir")
	orden = decidir.orden("derrota", valores_de_serie(decidir.campos("derrota")))
	assert orden == {"tipo": "continuar_como", "faccion_nueva": heredero.id}
	ok, texto, _r = s.ordenar(orden)
	assert ok, texto
	assert s.jugador.id == heredero.id


def test_fijar_objetivos_de_victoria(tmp_path):
	s = crear(tmp_path, "antigua")
	vista = vista_de(s, vistas_politica, "decisiones")
	ok, _texto, _r = s.ordenar(accion_de(vista, "fijar_objetivos").orden(None, {"victorias": ["cientifica", "ecologica"]}))
	assert ok and s.partida.config.victorias == ["cientifica", "ecologica"]
	documento = accion_de(vista, "objetivos").abrir(None)
	assert isinstance(documento, Documento) and documento.texto.count("\n") >= 2


def test_ninguna_orden_del_nucleo_se_queda_sin_pantalla(tmp_path):
	s = crear(tmp_path, "antigua")
	preparar_de_todo(s)
	reales: set[str] = set()
	for sistema in (tecnologia, politica, crisis, eventos, diplomacia, conflictos, automatizacion, victoria):
		reales |= set(sistema.ORDENES)
	declaradas = {orden for modulo in MODULOS for orden in modulo.ORDENES_CUBIERTAS}
	assert reales <= declaradas, f"Órdenes sin pantalla: {sorted(reales - declaradas)}"
	# Y lo declarado es verdad: cada orden sale de alguna acción real de las vistas.
	emitidas: set[str] = set()
	s.partida.decisiones_pendientes["derrota"] = {"tipo": "derrota", "opciones": [rival(s).id], "faccion": s.jugador.id, "lugar": "", "turno": 0}
	s.partida.decisiones_pendientes["extincion"] = {"tipo": "extincion", "opciones": [s.jugador.linaje], "linaje": s.jugador.linaje}

	def recoger(abierto: Any, nivel: int = 0) -> None:
		if isinstance(abierto, Eleccion) and nivel < 3:
			for opcion in abierto.opciones() if callable(abierto.opciones) else abierto.opciones:
				if opcion.accion is not None:
					recoger(opcion.accion(), nivel + 1)
		if not isinstance(abierto, Vista):
			return
		ids = [i for i, _c in abierto.filas()] or [None]
		for accion in abierto.acciones:
			if accion.orden is None:
				continue
			for identificador in ([None] if not accion.necesita_fila else ids):
				valores = valores_de_serie(accion.campos(identificador)) if accion.campos else {}
				emitidas.add(accion.orden(identificador, valores)["tipo"])

	for modulo in MODULOS:
		for seccion in modulo.secciones(s):
			recoger(seccion.abrir())
	assert declaradas <= emitidas, f"Órdenes declaradas que ninguna acción emite: {sorted(declaradas - emitidas)}"


def test_batalla_dirigida_completa_por_pantallas(tmp_path):
	"""Atacar pidiendo dirigir la batalla, decidir cada ronda desde su pantalla y llegar al final."""
	from omnigenesis.presentacion import aplicacion

	s = crear(tmp_path, "antigua")
	otro = rival(s)
	relaciones = vista_de(s, vistas_relaciones, "diplomacia")
	ok, texto, _r = s.ordenar(accion_de(relaciones, "guerra").orden(otro.id, {"objetivo": "tributo"}))
	assert ok, texto
	militar = vista_de(s, vistas_relaciones, "militar")
	reclutar = accion_de(militar, "reclutar")
	valores = valores_de_serie(reclutar.campos(None))
	valores["unidad"] = conflictos.unidades_disponibles(s.mundo, s.jugador)[-1]["id"]
	valores["cantidad"] = 3
	ok, texto, _r = s.ordenar(reclutar.orden(None, valores))
	assert ok, texto
	ejercito = militar.filas()[0][0]
	atacar = accion_de(militar, "atacar")
	# Solo se puede atacar lo que se conoce: se da por explorado un asentamiento enemigo.
	objetivo = s.partida.asentamientos_de(otro.id)[0]
	s.jugador.conocido[objetivo.id] = 2
	assert atacar.disponible(ejercito) == "", "Debe conocerse algún asentamiento enemigo"
	campos = atacar.campos(ejercito)
	assert [c.clave for c in campos] == ["objetivo", "tactica"] and campos[1].tipo == "si_no" and campos[1].ayuda
	valores = valores_de_serie(campos)
	valores["tactica"] = True
	orden = atacar.orden(ejercito, valores)
	assert orden["tactica"] is True
	ok, texto, _r = s.ordenar(orden)
	assert ok, texto
	batallas = vista_de(s, vistas_relaciones, "batallas")
	assert batallas.filas() == [] and batallas.vacia
	for _ in range(60):
		if vistas_relaciones.batallas_pendientes(s):
			break
		s.pasar_turnos(1)
	pendientes = vistas_relaciones.batallas_pendientes(s)
	assert pendientes, "La batalla dirigida debe abrirse al llegar el ejército"
	# El centro de mando la cuenta como decisión pendiente y F4 lleva a ella.
	centro = aplicacion.centro_de_mando(s)
	assert any("Decisiones pendientes" in o.texto for o in centro.opciones())
	abierto = aplicacion.decisiones(s)
	if isinstance(abierto, Eleccion):
		# Con sucesos pendientes a la vez, se elige qué atender: una de las opciones lleva a las batallas.
		abierto = next(o for o in abierto.opciones if "Batallas" in o.texto).accion()
	if isinstance(abierto, list):
		abierto = next(c for c in abierto if isinstance(c, Vista))
	assert isinstance(abierto, Vista) and abierto.clave == "batallas"
	batalla = pendientes[0]["id"]
	decidir = accion_de(batallas, "decidir_ronda")
	campo = decidir.campos(batalla)[0]
	assert [valor for valor, _t in campo.opciones] == list(conflictos.POSTURAS_RONDA)
	for postura in conflictos.POSTURAS_RONDA:
		assert campo.detalle(postura, {})
		assert decidir.previa(batalla, {"postura": postura})
	assert "espera tu decisión" in batallas.filas()[0][1][3].lower()
	rondas = 0
	for _ in range(conflictos.MAX_RONDAS_DIRIGIDAS + 2):
		estado = conflictos.estado_batalla(s.mundo, batalla)
		if not estado.get("abierta"):
			break
		assert decidir.disponible(batalla) == ""
		ok, texto, _r = s.ordenar(decidir.orden(batalla, {"postura": "cargar" if rondas == 0 else "seguir"}))
		assert ok, texto
		rondas += 1
		detalle = batallas.detalle(batalla)
		assert "Ronda 1" in detalle
		if conflictos.estado_batalla(s.mundo, batalla).get("abierta"):
			assert decidir.disponible(batalla), "No se combaten dos rondas en el mismo turno"
			s.pasar_turnos(1)
	final = conflictos.estado_batalla(s.mundo, batalla)
	assert final and not final["abierta"] and rondas >= 1
	assert "Ha terminado" in batallas.detalle(batalla)
	assert not vistas_relaciones.batallas_pendientes(s)
	assert recorrer(batallas) >= 1
