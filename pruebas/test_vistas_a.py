"""Pruebas de las pantallas de vida, asentamientos y economía (sin interfaz).

Recorren todas las secciones, vistas, filas, detalles, campos y opciones para comprobar que
nada falla, dan órdenes reales a través de la sesión y verifican que ninguna orden de estos
sistemas se queda sin pantalla.
"""

from __future__ import annotations

from typing import Any

import pytest

from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.sistemas import biologia, ecologia, economia, infraestructura, logistica, poblacion
from omnigenesis.presentacion import vistas_asentamientos, vistas_economia, vistas_vida
from omnigenesis.presentacion.modelo import Accion, Campo, Documento, Eleccion, Vista
from omnigenesis.presentacion.sesion import Sesion

MODULOS = (vistas_vida, vistas_asentamientos, vistas_economia)


@pytest.fixture
def s_bio(tmp_path) -> Sesion:
	"""Sesión con una partida recién empezada en la cosmogénesis."""
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	sesion.nueva_partida("Prueba bio", E.ConfigPartida(num_rivales=2), semilla=4242)
	return sesion


@pytest.fixture
def s_social(tmp_path) -> Sesion:
	"""Sesión con una civilización ya en la era antigua y unos turnos jugados."""
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	sesion.nueva_partida("Prueba social", E.ConfigPartida(num_rivales=2), semilla=4242, era_inicio="antigua")
	for _ in range(3):
		sesion.motor.avanzar_turno()
	return sesion


def _valor_de_prueba(campo: Campo, valores: dict[str, Any]) -> Any:
	"""Un valor válido para un campo, mirando también todas sus opciones y sus detalles."""
	if campo.tipo in ("opcion", "multiple"):
		opciones = list(campo.opciones(valores) if callable(campo.opciones) else campo.opciones)
		for valor, texto in opciones:
			assert isinstance(texto, str) and texto
			if campo.detalle is not None:
				assert isinstance(campo.detalle(valor, valores), str)
		if campo.tipo == "multiple":
			return [valor for valor, _texto in opciones[:1]]
		utiles = [valor for valor, _texto in opciones if valor not in ("", None)]
		return utiles[0] if utiles else (opciones[0][0] if opciones else None)
	if campo.tipo == "si_no":
		return bool(campo.defecto)
	if campo.tipo in ("entero", "decimal"):
		return campo.defecto if campo.defecto is not None else (campo.minimo if campo.minimo is not None else 1)
	return campo.defecto or "Prueba"


def _recorrer(s: Sesion, abrible: Any, vistos: set[str], tipos: set[str], profundidad: int = 0) -> None:
	"""Abre todo lo que cuelga de una vista y recoge los tipos de orden que produce."""
	if isinstance(abrible, Documento):
		assert abrible.titulo and isinstance(abrible.texto, str) and abrible.texto.strip()
		return
	if isinstance(abrible, Eleccion):
		assert abrible.titulo
		return
	assert isinstance(abrible, Vista)
	assert abrible.titulo and abrible.ayuda and abrible.columnas
	filas = abrible.filas()
	if abrible.resumen is not None:
		assert isinstance(abrible.resumen(), str)
	for identificador, celdas in filas:
		assert len(celdas) == len(abrible.columnas), abrible.clave
		assert all(isinstance(celda, str) for celda in celdas), abrible.clave
		assert celdas[0]
		if abrible.detalle is not None:
			texto = abrible.detalle(identificador)
			assert isinstance(texto, str) and texto.strip(), (abrible.clave, identificador)
	ids = [identificador for identificador, _celdas in filas[:4]] or [None]
	for accion in abrible.acciones:
		assert isinstance(accion, Accion) and accion.etiqueta and accion.ayuda, accion.clave
		for identificador in ids if accion.necesita_fila else [None]:
			if accion.necesita_fila and identificador is None:
				continue
			motivo = accion.disponible(identificador) if accion.disponible else ""
			assert isinstance(motivo, str)
			if motivo:
				continue
			valores: dict[str, Any] = {}
			if accion.campos is not None:
				for campo in accion.campos(identificador):
					assert campo.etiqueta and campo.ayuda, (accion.clave, campo.clave)
					valores[campo.clave] = _valor_de_prueba(campo, valores)
			if accion.previa is not None:
				assert isinstance(accion.previa(identificador, valores), str)
			if accion.orden is not None:
				if any(v is None for v in valores.values()):
					continue
				orden = accion.orden(identificador, valores)
				assert isinstance(orden, dict) and orden.get("tipo") in s.motor.ordenes, (accion.clave, orden)
				tipos.add(orden["tipo"])
				if accion.confirmar is not None:
					assert isinstance(accion.confirmar(identificador, valores), str)
			if accion.abrir is not None and profundidad < 2:
				clave = f"{abrible.clave}/{accion.clave}/{identificador}"
				if clave not in vistos:
					vistos.add(clave)
					_recorrer(s, accion.abrir(identificador), vistos, tipos, profundidad + 1)


def _recorrer_todo(s: Sesion) -> set[str]:
	tipos: set[str] = set()
	vistos: set[str] = set()
	for modulo in MODULOS:
		for seccion in modulo.secciones(s):
			assert seccion.titulo and seccion.ayuda
			if seccion.estado is not None:
				assert isinstance(seccion.estado(), str)
			if s.partida.fase in seccion.fases:
				_recorrer(s, seccion.abrir(), vistos, tipos)
	return tipos


def test_todas_las_ordenes_tienen_pantalla():
	reales = set()
	for sistema in (biologia, ecologia, poblacion, economia, infraestructura, logistica):
		reales |= set(sistema.ORDENES)
	cubiertas = set()
	for modulo in MODULOS:
		cubiertas |= set(modulo.ORDENES_CUBIERTAS)
	assert reales - cubiertas == set(), f"Órdenes sin pantalla: {sorted(reales - cubiertas)}"
	assert cubiertas - reales == set(), f"Pantallas para órdenes que no existen: {sorted(cubiertas - reales)}"


def test_recorrido_fase_biologica_sin_vida(s_bio):
	tipos = _recorrer_todo(s_bio)
	assert "elegir_cuna" in tipos


def test_elegir_cuna_y_evolucionar_desde_las_pantallas(s_bio):
	s = s_bio
	vista = vistas_vida.vista_habitats(s)
	cuna = next(a for a in vista.acciones if a.clave == "cuna")
	elegido = False
	for region, _celdas in vista.filas():
		for energia in ("quimica", "luz", "calor"):
			ok, _texto, _r = s.ordenar(cuna.orden(region, {"energia": energia}))
			if ok:
				elegido = True
				break
		if elegido:
			break
	assert elegido and s.partida.banderas.get("cuna")
	for _ in range(60):
		s.motor.avanzar_turno()
		if s.partida.linaje_jugador:
			break
	assert s.partida.linaje_jugador, "La vida debería haber aparecido"
	assert cuna.disponible(None)
	rasgos = vistas_vida.vista_rasgos(s)
	adoptar = next(a for a in rasgos.acciones if a.clave == "adoptar")
	hecho = False
	for _ in range(40):
		for identificador, _celdas in rasgos.filas():
			if not adoptar.disponible(identificador):
				antes = s.partida.biosfera_natal().linajes[s.partida.linaje_jugador].rasgos.get(identificador, 0)
				ok, texto, _r = s.ordenar(adoptar.orden(identificador, {}))
				assert ok, texto
				assert s.partida.biosfera_natal().linajes[s.partida.linaje_jugador].rasgos[identificador] == antes + 1
				hecho = True
				break
		if hecho:
			break
		s.motor.avanzar_turno()
	assert hecho, "Debería poder adoptarse algún rasgo en 40 turnos"
	tipos = _recorrer_todo(s)
	# Tras gastar la variación ya no queda rasgo adoptable; el recorrido debe seguir viendo el resto de órdenes.
	assert {"especializar", "migrar"} & tipos


def test_recorrido_fase_social(s_social):
	tipos = _recorrer_todo(s_social)
	esperadas = {"construir", "fijar_impuestos", "fijar_gasto", "fijar_prioridad", "renombrar_asentamiento", "abandonar_asentamiento", "proteger_habitat"}
	assert esperadas <= tipos, sorted(esperadas - tipos)


def test_ordenes_reales_en_la_fase_social(s_social):
	s = s_social
	jugador = s.jugador
	capital = s.partida.asentamientos[jugador.capital]
	lista = vistas_asentamientos.vista_asentamientos(s)
	acciones = {a.clave: a for a in lista.acciones}
	# Renombrar.
	ok, texto, _r = s.ordenar(acciones["renombrar"].orden(capital.id, {"nombre": "Villa Prueba"}))
	assert ok, texto
	assert capital.nombre == "Villa Prueba"
	assert any(celdas[0].startswith("Villa Prueba") for _i, celdas in lista.filas())
	# Construir lo primero que se pueda.
	campos = {c.clave: c for c in acciones["construir"].campos(capital.id)}
	posibles = [e["id"] for e in infraestructura.edificios_disponibles(s.mundo, capital.id) if e["puede"]]
	assert posibles, "En la era antigua debería poder construirse algo"
	assert campos["edificio"].opciones[0][0] in posibles
	obras_antes = len(capital.obras)
	ok, texto, _r = s.ordenar(acciones["construir"].orden(capital.id, {"edificio": posibles[0], "cantidad": 1}))
	assert ok, texto
	assert len(capital.obras) == obras_antes + 1
	obras = acciones["obras"].abrir(capital.id)
	assert len(obras.filas()) == obras_antes + 1
	cancelar = next(a for a in obras.acciones if a.clave == "cancelar")
	ok, texto, _r = s.ordenar(cancelar.orden(capital.obras[-1].id, {}))
	assert ok, texto
	assert len(capital.obras) == obras_antes
	# Prioridad de trabajo.
	trabajo = acciones["trabajo"].abrir(capital.id)
	general = next(a for a in trabajo.acciones if a.clave == "general")
	ok, texto, _r = s.ordenar(general.orden(None, {"clave": "construccion", "valor": 9}))
	assert ok, texto
	assert capital.prioridades["construccion"] == 9
	# Impuestos y gasto.
	economia_v = vistas_economia.vista_economia(s)
	eco = {a.clave: a for a in economia_v.acciones}
	ok, texto, _r = s.ordenar(eco["impuestos"].orden(None, {"valor": 25}))
	assert ok, texto
	assert jugador.impuestos == pytest.approx(0.25)
	ok, texto, _r = s.ordenar(eco["gasto"].orden(None, {"partida": "educacion", "valor": 12}))
	assert ok, texto
	assert jugador.gasto["educacion"] == pytest.approx(12.0)
	# Proteger una región.
	eco_v = vistas_vida.vista_ecologia(s)
	proteger = next(a for a in eco_v.acciones if a.clave == "proteger")
	ok, texto, _r = s.ordenar(proteger.orden(capital.region, {}))
	assert ok, texto
	assert ecologia.esta_protegido(s.partida, capital.region)
	assert proteger.disponible(capital.region)


def test_fundar_y_ruta_desde_las_pantallas(s_social):
	s = s_social
	jugador = s.jugador
	capital = s.partida.asentamientos[jugador.capital]
	lista = vistas_asentamientos.vista_asentamientos(s)
	fundar = next(a for a in lista.acciones if a.clave == "fundar")
	if fundar.disponible(capital.id):
		pytest.skip("El mundo generado no deja regiones libres junto a la capital")
	valores: dict[str, Any] = {}
	for campo in fundar.campos(capital.id):
		valores[campo.clave] = _valor_de_prueba(campo, valores)
	valores["nombre"] = "Nueva Prueba"
	antes = len(s.partida.asentamientos_de(jugador.id))
	poblacion_antes = sum(a.cohortes.total() for a in s.partida.asentamientos_de(jugador.id))
	ok, texto, _r = s.ordenar(fundar.orden(capital.id, valores))
	assert ok, texto
	propios = s.partida.asentamientos_de(jugador.id)
	assert len(propios) == antes + 1
	assert sum(a.cohortes.total() for a in propios) == pytest.approx(poblacion_antes)
	nuevo = next(a for a in propios if a.nombre == "Nueva Prueba")
	rutas = vistas_economia.vista_rutas(s)
	crear = next(a for a in rutas.acciones if a.clave == "crear")
	assert not crear.disponible(None)
	ok, texto, resultado = s.ordenar(crear.orden(None, {"origen": capital.id, "destino": nuevo.id, "tipo_ruta": "", "automatica": True, "recurso": "", "cantidad": 0}))
	if not ok:
		pytest.skip(f"No se puede abrir la ruta en este mundo: {texto}")
	filas = rutas.filas()
	assert len(filas) >= 1
	id_ruta = filas[0][0]
	assert rutas.detalle(id_ruta).strip()
	acciones = {a.clave: a for a in rutas.acciones}
	ok, texto, _r = s.ordenar(acciones["interrumpir"].orden(id_ruta, {}))
	assert ok, texto
	assert acciones["interrumpir"].disponible(id_ruta)
	assert not acciones["restablecer"].disponible(id_ruta)
	ok, texto, _r = s.ordenar(acciones["restablecer"].orden(id_ruta, {}))
	assert ok, texto
	ok, texto, _r = s.ordenar(acciones["carga"].orden(id_ruta, {"recurso": "alimento", "cantidad": 5, "automatica": True}))
	assert ok, texto
	assert s.partida.rutas[id_ruta].carga.get("alimento") == pytest.approx(5.0)
	ok, texto, _r = s.ordenar(acciones["cerrar"].orden(id_ruta, {}))
	assert ok, texto
	assert acciones["cerrar"].disponible(id_ruta)


def test_explicacion_de_deficit_dice_origen_y_remedios(s_social):
	s = s_social
	capital = s.partida.asentamientos[s.jugador.capital]
	capital.inventario.pop("alimento", None)
	capital.carencias["alimento"] = 40.0
	capital.causas["alimento"] = "sin_existencias"
	texto = vistas_asentamientos.texto_deficit(s, capital.id, "alimento")
	assert "40" in texto and capital.nombre in texto
	detalle = vistas_asentamientos.vista_asentamientos(s).detalle(capital.id)
	assert "Faltan" in detalle
	estado = vistas_asentamientos.secciones(s)[0].estado()
	assert "carencias" in estado


def test_sugerencias_de_obras_y_yacimiento_explicado(s_social):
	"""El consejero propone obras con su motivo y se pueden encargar; las minas dicen de qué yacimiento viven."""
	s = s_social
	capital = s.partida.asentamientos[s.jugador.capital]
	vista = vistas_asentamientos.vista_asentamientos(s)
	accion = next(a for a in vista.acciones if a.clave == "sugerencias")
	assert accion.ayuda
	sugerencias = accion.abrir(capital.id)
	assert isinstance(sugerencias, Vista) and sugerencias.ayuda and sugerencias.vacia
	# Se provoca una carencia clara para que haya algo que proponer.
	capital.energia_pedida = max(capital.energia_pedida, capital.energia_generada * 3 + 50)
	for recurso in ("alimento", "agua"):
		capital.inventario.pop(recurso, None)
		capital.carencias[recurso] = 1.0
		capital.flujos.pop(recurso, None)
	filas = sugerencias.filas()
	if filas:
		fila = filas[0][0]
		assert sugerencias.detalle(fila)
		assert all(len(celdas) == 3 and celdas[2] for _i, celdas in filas)
		encargar = next(a for a in sugerencias.acciones if a.clave == "encargar")
		orden = encargar.orden(fila, {})
		assert orden["tipo"] == "construir" and orden["asentamiento"] == capital.id and orden["edificio"] and "motivo" not in orden
		obras_antes = len(capital.obras)
		ok, texto, _r = s.ordenar(orden)
		assert ok, texto
		assert len(capital.obras) == obras_antes + 1
	# Las minas explican su yacimiento, propio o de la región vecina.
	con_yacimiento = [e for e in infraestructura.edificios_disponibles(s.mundo, capital.id, todos=True) if e.get("yacimiento", {}).get("region")]
	assert con_yacimiento, "Debe haber algún edificio extractivo con yacimiento a su alcance"
	for ficha in con_yacimiento:
		texto = vistas_asentamientos._detalle_edificio_catalogo(s, capital.id, ficha["id"])
		assert "yacimiento" in texto.lower()
		if ficha["yacimiento"].get("vecina"):
			assert "vecina" in texto
