"""Pruebas de las pantallas generales, del universo y del espacio (sin interfaz).

Recorren todas las secciones, vistas, filas, detalles, campos y opciones como lo haría una
interfaz, y dan órdenes reales a través de la sesión.
"""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any

import pytest

from omnigenesis.nucleo import comun, universo
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import colonizacion, dominios, eras, exploracion, ingenieria, megaestructuras, misiones, victoria
from omnigenesis.presentacion import vistas_espacio, vistas_general, vistas_universo
from omnigenesis.presentacion.modelo import Accion, Campo, Documento, Eleccion, Mensaje, Vista
from omnigenesis.presentacion.sesion import Sesion

MODULOS = (vistas_general, vistas_universo, vistas_espacio)
ERAS_PROBADAS = ("cosmogenesis", "antigua", "orbital", "interestelar")


def crear_sesion(tmp_path: Path, era: str, turnos: int = 3, semilla: int = 4242) -> Sesion:
	"""Sesión de pruebas con una partida en la era pedida y unos turnos jugados."""
	s = Sesion(pruebas=True, carpeta_config=tmp_path / "config")
	s.nueva_partida("Prueba", E.ConfigPartida(num_rivales=2), semilla, era_inicio=era)
	if turnos:
		s.pasar_turnos(turnos)
	return s


def valores_de_serie(campos: list[Campo]) -> dict[str, Any]:
	"""Valores que tendría un formulario recién abierto, evaluando las opciones que dependen de otros campos."""
	valores: dict[str, Any] = {}
	for campo in campos:
		assert campo.etiqueta and campo.clave
		if campo.tipo in ("opcion", "multiple"):
			opciones = list(campo.opciones(valores) if callable(campo.opciones) else campo.opciones)
			for _valor, texto in opciones:
				assert isinstance(texto, str) and texto
			if campo.detalle is not None:
				for valor, _texto in opciones[:3]:
					assert isinstance(campo.detalle(valor, valores), str)
			if campo.tipo == "multiple":
				valores[campo.clave] = list(campo.defecto or [])
			else:
				posibles = [valor for valor, _texto in opciones]
				valores[campo.clave] = campo.defecto if campo.defecto in posibles else (posibles[0] if posibles else None)
		elif campo.tipo == "si_no":
			valores[campo.clave] = bool(campo.defecto)
		elif campo.tipo in ("entero", "decimal"):
			valores[campo.clave] = campo.defecto if campo.defecto is not None else (campo.minimo or 0)
		else:
			valores[campo.clave] = str(campo.defecto or "")
	return valores


def probar_accion(accion: Accion, identificador: str | None, visitadas: set[str], profundidad: int) -> None:
	"""Ejercita una acción sobre una fila: disponibilidad, campos, vista previa, confirmación y lo que abre."""
	assert accion.etiqueta and accion.ayuda, f"La acción {accion.clave} no tiene etiqueta o ayuda"
	assert accion.orden is not None or accion.abrir is not None, f"La acción {accion.clave} no hace nada"
	if accion.necesita_fila and identificador is None:
		return
	if accion.disponible is not None:
		assert isinstance(accion.disponible(identificador), str)
	valores: dict[str, Any] = {}
	if accion.campos is not None:
		campos = list(accion.campos(identificador))
		for campo in campos:
			assert campo.ayuda, f"El campo {campo.clave} de {accion.clave} no tiene ayuda"
		valores = valores_de_serie(campos)
	if accion.previa is not None:
		assert isinstance(accion.previa(identificador, valores), str)
	if accion.confirmar is not None:
		assert accion.confirmar(identificador, valores)
	if accion.orden is not None:
		orden = accion.orden(identificador, valores)
		assert isinstance(orden, dict) and orden.get("tipo")
	if accion.abrir is not None:
		recorrer(accion.abrir(identificador), visitadas, profundidad + 1)


def recorrer(abrible: Any, visitadas: set[str], profundidad: int = 0) -> None:
	"""Recorre una pantalla y todo lo que cuelga de ella sin que nada falle."""
	if abrible is None or isinstance(abrible, Mensaje):
		return
	if isinstance(abrible, Documento):
		assert abrible.titulo and isinstance(abrible.texto, str) and abrible.texto.strip()
		return
	if isinstance(abrible, Eleccion):
		assert abrible.titulo
		opciones = abrible.opciones() if callable(abrible.opciones) else abrible.opciones
		for opcion in opciones:
			assert opcion.texto and opcion.ayuda
			if opcion.accion is not None and profundidad < 5:
				recorrer(opcion.accion(), visitadas, profundidad + 1)
		return
	assert isinstance(abrible, Vista), f"Clase inesperada: {type(abrible).__name__}"
	assert abrible.titulo and abrible.ayuda and abrible.vacia and abrible.columnas
	filas = abrible.filas()
	for identificador, celdas in filas:
		assert isinstance(identificador, str)
		assert len(celdas) == len(abrible.columnas), f"{abrible.clave}: la fila {identificador} tiene {len(celdas)} celdas y hay {len(abrible.columnas)} columnas"
		assert all(isinstance(celda, str) for celda in celdas)
		assert celdas[0], f"{abrible.clave}: fila sin nombre"
		if abrible.detalle is not None:
			assert isinstance(abrible.detalle(identificador), str)
	if abrible.resumen is not None:
		assert isinstance(abrible.resumen(), str)
	if abrible.clave in visitadas or profundidad > 5:
		return
	visitadas.add(abrible.clave)
	ids: list[str | None] = [None] + [identificador for identificador, _celdas in filas[:3]]
	for accion in abrible.acciones:
		for identificador in ids:
			probar_accion(accion, identificador, visitadas, profundidad)


def secciones_de(s: Sesion) -> list[Any]:
	return [seccion for modulo in MODULOS for seccion in modulo.secciones(s)]


@pytest.mark.parametrize("era", ERAS_PROBADAS)
def test_todas_las_pantallas_se_recorren_sin_fallos(tmp_path, era):
	s = crear_sesion(tmp_path, era)
	fase = s.partida.fase
	visitadas: set[str] = set()
	claves = set()
	for seccion in secciones_de(s):
		assert seccion.titulo and seccion.ayuda
		assert seccion.clave not in claves, f"Sección repetida: {seccion.clave}"
		claves.add(seccion.clave)
		if seccion.era_minima:
			assert seccion.era_minima in s.contenido.de("eras")
		if seccion.estado is not None and fase in seccion.fases:
			assert isinstance(seccion.estado(), str)
		if fase in seccion.fases:
			recorrer(seccion.abrir(), visitadas)
	assert "avisos" in visitadas and "cronologia" in visitadas
	assert any(clave.startswith("explorador:") for clave in visitadas)
	if fase == "social":
		assert {"disenos", "naves", "misiones", "colonias", "megaproyectos", "dominios", "ascension", "hallazgos"} <= visitadas


def test_cada_orden_del_nucleo_tiene_pantalla(tmp_path):
	s = crear_sesion(tmp_path, "antigua", turnos=0)
	cubiertas = {orden for modulo in MODULOS for orden in modulo.ORDENES_CUBIERTAS}
	for sistema in (ingenieria, misiones, exploracion, colonizacion, megaestructuras, dominios, eras, victoria):
		faltan = set(sistema.ORDENES) - cubiertas
		assert not faltan, f"Órdenes de {sistema.__name__} sin pantalla: {sorted(faltan)}"
	# Lo que se declara cubierto existe de verdad en el motor y aparece escrito en el módulo que lo declara.
	for modulo in MODULOS:
		fuente = inspect.getsource(modulo)
		for orden in modulo.ORDENES_CUBIERTAS:
			assert orden in s.motor.ordenes, f"{orden} no es una orden del motor"
			assert f'"{orden}"' in fuente


def test_el_explorador_no_ensena_lo_que_no_se_conoce(tmp_path):
	s = crear_sesion(tmp_path, "antigua")
	jugador = s.jugador
	p = s.partida
	vistos: set[str] = set()

	def bajar(identificador: str, profundidad: int = 0) -> None:
		for hijo, _celdas in vistas_universo.vista_nodo(s, identificador).filas():
			vistos.add(hijo)
			if profundidad < 5 and hijo not in p.asentamientos:
				bajar(hijo, profundidad + 1)

	bajar(vistas_universo.RAIZ)
	siempre = {p.cuerpo_natal, p.sistema_natal, universo.id_galaxia_de(p.sistema_natal)}
	for identificador in vistos:
		if identificador in p.asentamientos:
			dueno = p.asentamientos[identificador].faccion
			assert dueno == jugador.id or jugador.relaciones[dueno].contacto
		else:
			assert identificador in siempre or exploracion.nivel(jugador, identificador) > 0, f"El explorador enseña {identificador}, que el jugador no conoce"
	ocultos = [c for c in universo.sistema(p.semilla, p.sistema_natal)["cuerpos"] if c != p.cuerpo_natal and exploracion.nivel(jugador, c) <= 0]
	assert ocultos, "La prueba necesita cuerpos sin descubrir en el sistema natal"
	assert not vistos & set(ocultos)
	assert vistas_universo.describir(s, ocultos[0]) != vistas_universo.describir(s, p.cuerpo_natal)
	# Al descubrir uno, aparece.
	exploracion.revelar(s.mundo, jugador, ocultos[0], 2)
	assert ocultos[0] in [hijo for hijo, _c in vistas_universo.vista_nodo(s, p.sistema_natal).filas()]


def test_avisos_se_marcan_y_la_cronica_se_exporta(tmp_path):
	s = crear_sesion(tmp_path, "antigua", turnos=5)
	s.mundo.avisar("prueba", "Aviso de prueba número {n}.", E.IMPORTANTE, "", "", "", n=1)
	vista = vistas_general.vista_avisos(s)
	acciones = {a.clave: a for a in vista.acciones}
	filas = vista.filas()
	assert filas and s.sin_leer() > 0
	antes = s.sin_leer()
	assert isinstance(acciones["marcar_leido"].abrir(filas[0][0]), Mensaje)
	assert s.sin_leer() == antes - 1
	acciones["marcar_todos"].abrir(None)
	assert s.sin_leer() == 0
	cronologia = vistas_general.vista_cronologia(s)
	documento = {a.clave: a for a in cronologia.acciones}["exportar"].abrir(None)
	ruta = Path(documento.texto.splitlines()[-1])
	assert ruta.is_file()
	contenido = ruta.read_text(encoding="utf-8")
	assert "<h1>" in contenido and "<h2>" in contenido and contenido.count("<li>") == len(s.partida.historia)


def test_decision_pendiente_se_responde_desde_el_aviso(tmp_path):
	s = crear_sesion(tmp_path, "antigua", turnos=1)
	p = s.partida
	jugador = s.jugador
	rival = comun.crear_faccion(s.mundo, "Herederos", jugador.linaje, "antigua")
	region = next(h for h in sorted(p.biosferas[p.cuerpo_natal].habitats) if not any(a.region == h for a in p.asentamientos.values()))
	comun.fundar_asentamiento(s.mundo, rival, region, p.cuerpo_natal, 300.0)
	p.decisiones_pendientes["derrota"] = {"tipo": "derrota", "opciones": [rival.id], "faccion": jugador.id, "lugar": "", "turno": p.turno}
	aviso = s.mundo.avisar("derrota", "Has perdido todo.", E.CRITICO, "", "", "derrota")
	vista = vistas_general.vista_avisos(s)
	decidir = {a.clave: a for a in vista.acciones}["decidir"]
	assert decidir.disponible(str(aviso.id)) == ""
	valores = valores_de_serie(list(decidir.campos(str(aviso.id))))
	assert valores["opcion"] == rival.id
	ok, _texto, _resultado = s.ordenar(decidir.orden(str(aviso.id), valores))
	assert ok and p.jugador == rival.id and "derrota" not in p.decisiones_pendientes


def test_objetivos_y_nombre_del_pueblo(tmp_path):
	s = crear_sesion(tmp_path, "antigua", turnos=1)
	objetivos = {a.clave: a for a in vistas_general.vista_objetivos(s).acciones}
	ok, _t, _r = s.ordenar(objetivos["alternar_objetivo"].orden("cientifica", {}))
	assert ok and s.partida.config.victorias == ["cientifica"]
	ok, _t, _r = s.ordenar(objetivos["fijar_objetivos"].orden(None, {"victorias": []}))
	assert ok and s.partida.config.victorias == []
	nombrar = {a.clave: a for a in vistas_general.vista_pueblos(s).acciones}["nombrar_pueblo"]
	ok, _t, _r = s.ordenar(nombrar.orden(None, {"nombre": "Los del Río"}))
	assert ok and s.jugador.nombre == "Los del Río"
	assert "Los del Río" in vistas_general.resumen(s).texto
	assert vistas_general.guia(s).texto and vistas_general.progreso_era(s).texto


def preparar_puerto_espacial(s: Sesion) -> E.Asentamiento:
	"""Da a la capital instalaciones espaciales y materiales de sobra para diseñar, construir y lanzar."""
	capital = comun.capital_de(s.mundo, s.jugador)
	# El inicio de una era no trae sus tecnologías: aquí se dan por dominadas las de la era en curso.
	for identificador, tec in s.contenido.de("tecnologias").items():
		if tec.get("era") == s.jugador.era and not tec.get("especulativa") and not any(otra in s.jugador.tecnologias for otra in tec.get("excluye", [])):
			s.jugador.tecnologias[identificador] = E.EstadoTec(E.TEC_ADOPTADA, float(tec.get("coste", 0.0)), 1.0)
	for edificio in ("plataforma_lanzamiento", "astillero_orbital", "centro_control_misiones"):
		if edificio in s.contenido.de("edificios"):
			capital.edificios[edificio] = E.Edificado(cantidad=3)
	for recurso in s.contenido.de("recursos"):
		if s.contenido.de("recursos")[recurso].get("almacenable", True):
			capital.inventario[recurso] = 5_000_000.0
	return capital


def test_disenar_construir_y_lanzar_una_mision(tmp_path):
	s = crear_sesion(tmp_path, "orbital", turnos=1)
	capital = preparar_puerto_espacial(s)
	jugador = s.jugador
	disenos = {a.clave: a for a in vistas_espacio.vista_disenos(s).acciones}
	plantilla = disenos["crear_diseno_plantilla"]
	valores = valores_de_serie(list(plantilla.campos(None)))
	valores["nombre"] = "Centinela"
	assert valores["proposito"] == "satelite" and valores["variante"] == 0, "No hay plantilla de satélite en la era orbital"
	assert "válido" in plantilla.previa(None, valores)
	ok, texto, resultado = s.ordenar(plantilla.orden(None, valores))
	assert ok, texto
	diseno = s.partida.disenos[resultado.datos["diseno"]]
	assert diseno.valido and "Centinela" in [celdas[0] for _i, celdas in vistas_espacio.vista_disenos(s).filas()]
	# Un diseño a medida sin energía ni casco se guarda con problemas y la previa los explica.
	medida = disenos["crear_diseno"]
	valores_medida = valores_de_serie(list(medida.campos(None)))
	valores_medida["nombre"] = "Chapuza"
	valores_medida["comp_sensores"] = vistas_espacio._opciones_componente(s, "sensores")[0][0]
	assert "problemas" in medida.previa(None, valores_medida)
	# Construir en el astillero.
	construir = disenos["construir_nave"]
	assert construir.disponible(diseno.id) == ""
	valores_construir = valores_de_serie(list(construir.campos(diseno.id)))
	assert valores_construir["asentamiento"] == capital.id
	ok, texto, _r = s.ordenar(construir.orden(diseno.id, valores_construir))
	assert ok, texto
	assert vistas_espacio.vista_colas(s).filas(), "El pedido no aparece en la cola del astillero"
	for _ in range(60):
		if any(n.diseno == diseno.id for n in s.partida.naves.values()):
			break
		s.motor.avanzar_turno()
	naves = [n for n in s.partida.naves.values() if n.diseno == diseno.id and n.faccion == jugador.id]
	assert naves, "El astillero no ha terminado el satélite en 60 turnos"
	nave = naves[0]
	# El inicio avanzado sin escenario apenas tiene gente ni energía, y las plataformas se han quedado sin rendimiento
	# mientras se construía: se dejan otra vez en servicio para probar el lanzamiento en sí.
	preparar_puerto_espacial(s)
	# Lanzar el satélite a la órbita del propio mundo.
	acciones = {a.clave: a for a in vistas_espacio.vista_naves(s).acciones}
	lanzar = acciones["lanzar_mision"]
	assert lanzar.disponible(nave.id) == ""
	valores_mision = valores_de_serie(list(lanzar.campos(nave.id)))
	valores_mision["mision"] = "lanzamiento_satelite"
	destinos = vistas_espacio._destinos(s, nave.id, "lanzamiento_satelite")
	assert destinos and destinos[0].get("orbita")
	valores_mision["destino"] = destinos[0]["id"]
	previa = lanzar.previa(nave.id, valores_mision)
	plan = s.ordenar(acciones["planificar_mision"].orden(nave.id, valores_mision))
	assert plan[2].datos.get("viable") == plan[0]
	ok, texto, resultado = s.ordenar(lanzar.orden(nave.id, valores_mision))
	assert ok, f"{texto}\n{previa}"
	assert resultado.datos["mision"] in s.partida.misiones
	assert vistas_espacio.vista_misiones(s).filas() or vistas_espacio.vista_misiones(s, False).filas()
	assert lanzar.disponible(nave.id) != "" or s.partida.naves.get(nave.id) is None or not s.partida.naves[nave.id].mision
	assert vistas_espacio.estado_orbita(s, s.partida.cuerpo_natal).texto


def test_megaproyecto_dominio_y_ascension_desde_sus_pantallas(tmp_path):
	s = crear_sesion(tmp_path, "interestelar", turnos=1)
	capital = preparar_puerto_espacial(s)
	jugador = s.jugador
	catalogo = vistas_espacio.vista_catalogo_megaestructuras(s)
	iniciar = {a.clave: a for a in catalogo.acciones}["iniciar_megaproyecto"]
	disponibles = [i for i, celdas in catalogo.filas() if iniciar.disponible(i) == ""]
	assert disponibles, "Ninguna megaestructura está disponible en la era interestelar"
	no_disponibles = [i for i, _c in catalogo.filas() if iniciar.disponible(i) != ""]
	assert no_disponibles and "plausible" in catalogo.detalle(disponibles[0]) or "especulativa" in catalogo.detalle(disponibles[0])
	valores = valores_de_serie(list(iniciar.campos(disponibles[0])))
	valores["asentamiento"] = capital.id
	ok, texto, _r = s.ordenar(iniciar.orden(disponibles[0], valores))
	assert ok, texto
	obras = vistas_espacio.vista_megaproyectos(s)
	fila = obras.filas()[0][0]
	acciones = {a.clave: a for a in obras.acciones}
	ok, texto, _r = s.ordenar(acciones["pausar_megaproyecto"].orden(fila, {}))
	assert ok and s.partida.megaproyectos[fila].parado_por, texto
	ok, texto, _r = s.ordenar(acciones["reanudar_megaproyecto"].orden(fila, {"asentamiento": ""}))
	assert ok, texto
	# Dominio: se agrupa una colonia de otro sistema estelar y se le cambia la política.
	agregar = {a.clave: a for a in vistas_espacio.vista_dominios(s).acciones}["agregar_dominio"]
	assert agregar.disponible(None), "Sin colonias en otros sistemas la pantalla debe decir por qué no se puede"
	cuerpo_lejano = universo.sistema(s.partida.semilla, "sis:0:1")["cuerpos"][0]
	region_lejana = sorted(universo.asegurar_biosfera(s.mundo, cuerpo_lejano).habitats)[0]
	otros = [comun.fundar_asentamiento(s.mundo, jugador, region_lejana, cuerpo_lejano, 500.0, "colonia")]
	vista = vistas_espacio.vista_dominios(s)
	acciones = {a.clave: a for a in vista.acciones}
	poblacion_antes = comun.poblacion_de(s.mundo, jugador.id)
	assert acciones["agregar_dominio"].disponible(None) == ""
	assert [valor for valor, _t in list(acciones["agregar_dominio"].campos(None))[0].opciones] == [otros[0].id]
	ok, texto, _r = s.ordenar(acciones["agregar_dominio"].orden(None, {"asentamientos": [otros[0].id], "nombre": "Marca Exterior"}))
	assert ok, texto
	assert comun.poblacion_de(s.mundo, jugador.id) == pytest.approx(poblacion_antes, rel=1e-6)
	dominio = vista.filas()[0][0]
	assert "Marca Exterior" in vista.detalle(dominio)
	ok, texto, _r = s.ordenar(acciones["ordenar_dominio"].orden(dominio, {"politica": "ciencia"}))
	assert ok, texto
	# Ascensión: en la era interestelar ningún camino está disponible y la pantalla dice por qué.
	ascension = vistas_espacio.vista_ascension(s)
	elegir = ascension.acciones[0]
	for camino, _celdas in ascension.filas():
		assert elegir.disponible(camino)
		assert "trascendencia" in ascension.detalle(camino).lower()


def test_fase_biologica_explora_el_sistema_natal(tmp_path):
	s = crear_sesion(tmp_path, "cosmogenesis", turnos=2)
	p = s.partida
	cuerpos = [hijo for hijo, _c in vistas_universo.vista_nodo(s, p.sistema_natal).filas()]
	assert p.cuerpo_natal in cuerpos or universo.cuerpo(p, p.cuerpo_natal).get("padre")
	regiones = [hijo for hijo, _c in vistas_universo.vista_nodo(s, p.cuerpo_natal).filas() if hijo.startswith("reg:")]
	assert len(regiones) >= 6
	assert vistas_universo.describir(s, regiones[0])
	assert "cuna" in vistas_general.guia(s).texto.lower()
	assert vistas_general.resumen(s).texto


def test_la_ficha_de_una_nave_dice_si_esta_en_orbita(tmp_path):
	s = crear_sesion(tmp_path, "orbital")
	puerto = preparar_puerto_espacial(s)
	plantilla = ingenieria.plantillas(s.mundo, s.jugador, "satelite")[0]
	ok, _t, r = s.ordenar({"tipo": "crear_diseno", "nombre": "Vigía", "componentes": plantilla["componentes"], "proposito": "satelite"})
	assert ok
	diseno = next(iter(s.partida.disenos))
	nave = ingenieria.crear_nave(s.mundo, s.jugador, s.partida.disenos[diseno], puerto.id)
	naves = next(sec for sec in vistas_espacio.secciones(s) if sec.clave == "naves").abrir()
	assert "órbita" not in naves.detalle(nave.id)
	nave.en_orbita = True
	assert "órbita" in naves.detalle(nave.id)
