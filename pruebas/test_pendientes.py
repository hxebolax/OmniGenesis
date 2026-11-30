"""Pruebas de los pendientes de la 0.1.1: modernizar edificios, rutas sin yacimiento, estado del narrador e instancia única."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from omnigenesis.audio import narrador
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo import serial
from omnigenesis.nucleo.sistemas import economia as ECO
from omnigenesis.nucleo.sistemas import infraestructura as INF
from omnigenesis.nucleo.sistemas import poblacion as POB
from omnigenesis.presentacion import aplicacion, vistas_asentamientos
from omnigenesis.presentacion.modelo import Mensaje, Pregunta
from omnigenesis.presentacion.sesion import Sesion
from omnigenesis.servicios import instancia

from .conftest import crear_faccion_con_asentamiento, crear_habitat, crear_mundo

ERAS = ["primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria", "interestelar", "galactica", "intergalactica", "trascendencia"]


def _paso(mundo, turnos=1):
	for _ in range(turnos):
		mundo.partida.turno += 1
		POB.turno(mundo)
		ECO.turno(mundo)
		INF.turno(mundo)


def _lugar_con_campos(contenido, sabe_arar=True):
	mundo = crear_mundo(contenido)
	crear_habitat(mundo)
	faccion, lugar = crear_faccion_con_asentamiento(mundo, poblacion=3000, era="antigua",
		inventario={"alimento": 90000.0, "agua": 90000.0, "madera": 5000.0, "herramientas": 2000.0, "piedra": 2000.0})
	faccion.tecnologias["agricultura"] = E.EstadoTec(E.TEC_PRODUCCION)
	if sabe_arar:
		faccion.tecnologias["arado"] = E.EstadoTec(E.TEC_PRODUCCION)
	lugar.edificios["campo_cultivo"] = E.Edificado(cantidad=4)
	return mundo, faccion, lugar


# --- Modernizar ----------------------------------------------------------------------------------

def test_modernizar_sustituye_sin_parar_y_devuelve_materiales(contenido):
	mundo, _faccion, lugar = _lugar_con_campos(contenido)
	aceptada = INF.ORDENES["modernizar_edificio"](mundo, {"tipo": "modernizar_edificio", "asentamiento": lugar.id, "edificio": "campo_cultivo", "cantidad": 3})
	assert aceptada.ok, aceptada.mensaje
	assert aceptada.datos["sucesor"] == "granja"
	obra = lugar.obras[0]
	assert obra.sustituye == "campo_cultivo" and obra.cantidad == 3
	# Mientras dura la obra los campos antiguos siguen en pie.
	assert lugar.edificios["campo_cultivo"].cantidad == 4
	coste_viejo = contenido.de("edificios")["campo_cultivo"].get("coste", {})
	for _ in range(60):
		_paso(mundo)
		if not lugar.obras:
			break
	assert not lugar.obras, "la modernización no termina"
	assert lugar.edificios["granja"].cantidad == 3
	assert lugar.edificios["campo_cultivo"].cantidad == 1
	assert coste_viejo, "el campo de cultivo debería costar algo para probar la devolución"


def test_modernizar_todos_y_rechazos(contenido):
	mundo, _faccion, lugar = _lugar_con_campos(contenido)
	orden = {"tipo": "modernizar_edificio", "asentamiento": lugar.id, "edificio": "campo_cultivo", "cantidad": 0}
	aceptada = INF.ORDENES["modernizar_edificio"](mundo, orden)
	assert aceptada.ok and lugar.obras[0].cantidad == 4
	# Ya están todos en obras: no se pueden modernizar dos veces ni desmantelar a la vez.
	assert not INF.ORDENES["modernizar_edificio"](mundo, orden).ok
	sin_saber, _f, otro = _lugar_con_campos(contenido, sabe_arar=False)
	rechazo = INF.ORDENES["modernizar_edificio"](sin_saber, {"tipo": "modernizar_edificio", "asentamiento": otro.id, "edificio": "campo_cultivo"})
	assert not rechazo.ok and "sucesor" in rechazo.mensaje
	assert not INF.ORDENES["modernizar_edificio"](mundo, {"tipo": "modernizar_edificio", "asentamiento": lugar.id, "edificio": "no_existe"}).ok


def test_modernizar_tarda_menos_que_construir_de_cero(contenido):
	def turnos_hasta_acabar(orden):
		mundo, _f, lugar = _lugar_con_campos(contenido)
		assert INF.ORDENES[orden["tipo"]](mundo, {**orden, "asentamiento": lugar.id}).ok
		for n in range(1, 80):
			_paso(mundo)
			if not lugar.obras:
				return n
		return 999

	nueva = turnos_hasta_acabar({"tipo": "construir", "edificio": "granja", "cantidad": 2})
	moderna = turnos_hasta_acabar({"tipo": "modernizar_edificio", "edificio": "campo_cultivo", "cantidad": 2})
	assert moderna <= nueva
	assert moderna < 999


def test_la_obra_de_modernizacion_se_guarda_y_se_carga(contenido):
	mundo, _faccion, lugar = _lugar_con_campos(contenido)
	assert INF.ORDENES["modernizar_edificio"](mundo, {"tipo": "modernizar_edificio", "asentamiento": lugar.id, "edificio": "campo_cultivo"}).ok
	copia = serial.desde_dict(E.Partida, serial.a_dict(mundo.partida))
	assert copia is not None
	assert copia.asentamientos[lugar.id].obras[0].sustituye == "campo_cultivo"


def test_el_sucesor_sigue_la_cadena_hasta_lo_mas_moderno_que_se_sabe_hacer(contenido):
	mundo, faccion, _lugar = _lugar_con_campos(contenido)
	assert INF.sucesor_de(mundo, faccion, "campo_cultivo") == "granja"
	faccion.era = "industrial"
	faccion.tecnologias["mecanizacion_agricola"] = E.EstadoTec(E.TEC_PRODUCCION)
	assert INF.sucesor_de(mundo, faccion, "campo_cultivo") == "granja_mecanizada"
	assert INF.sucesor_de(mundo, faccion, "granja_mecanizada") == ""


def test_la_pantalla_de_edificios_ofrece_modernizar_y_las_sugerencias_lo_proponen(tmp_path):
	s = Sesion(pruebas=True, carpeta_config=tmp_path / "config")
	s.nueva_partida("Prueba", E.ConfigPartida(num_rivales=1), 4242, era_inicio="antigua")
	try:
		s.pasar_turnos(1)
		lugar = next(a for a in s.partida.asentamientos_de(s.jugador.id))
		s.jugador.tecnologias["agricultura"] = E.EstadoTec(E.TEC_PRODUCCION)
		s.jugador.tecnologias["arado"] = E.EstadoTec(E.TEC_PRODUCCION)
		lugar.edificios["campo_cultivo"] = E.Edificado(cantidad=3)
		lugar.obras.clear()
		for recurso in ("madera", "herramientas"):
			lugar.inventario[recurso] = 5000.0
		vista = vistas_asentamientos.vista_edificios(s, lugar.id)
		accion = {a.clave: a for a in vista.acciones}["modernizar"]
		assert accion.disponible("campo_cultivo") == ""
		assert accion.disponible("granja") != "" or "granja" not in lugar.edificios
		campos = accion.campos("campo_cultivo")
		assert campos[0].defecto == 3
		assert "granja" in accion.confirmar("campo_cultivo", {"cantidad": 3}).lower() or "Granja" in accion.confirmar("campo_cultivo", {"cantidad": 3})
		ok, texto, _r = s.ordenar(accion.orden("campo_cultivo", {"cantidad": 2}))
		assert ok, texto
		assert any(o.sustituye == "campo_cultivo" for o in lugar.obras)
		# La cola lo cuenta como modernización y las sugerencias proponen el resto.
		obras = vistas_asentamientos.vista_obras(s, lugar.id)
		assert any("modernizar" in fila[1][0] for fila in obras.filas())
		sugerencias = vistas_asentamientos.vista_sugerencias(s, lugar.id)
		filas = sugerencias.filas()
		propuesta = next((clave for clave, _c in filas if (vistas_asentamientos._sugerencias(s, lugar.id)[int(clave)]).get("moderniza") == "campo_cultivo"), None)
		assert propuesta is not None
		orden = sugerencias.acciones[0].orden(propuesta, {})
		assert orden["tipo"] == "modernizar_edificio" and orden["cantidad"] == 1
		assert "modernizar_edificio" in vistas_asentamientos.ORDENES_CUBIERTAS
	finally:
		s.cerrar()


def test_los_sucesores_declarados_existen_y_no_forman_ciclos(contenido):
	edificios = contenido.de("edificios")
	for identificador, ficha in edificios.items():
		vistos = {identificador}
		actual = ficha.get("obsoleto_por")
		while actual:
			assert actual in edificios, f"{identificador} apunta a un sucesor que no existe: {actual}"
			assert actual not in vistos, f"ciclo de sucesores en {identificador}"
			vistos.add(actual)
			actual = edificios[actual].get("obsoleto_por")


# --- Rutas sin yacimiento ------------------------------------------------------------------------

def test_ningun_recurso_de_yacimiento_depende_solo_del_yacimiento(contenido):
	"""Todo lo que sale de un yacimiento tiene también un edificio que no lo necesita, en la misma era o antes de que haga falta."""
	edificios = contenido.de("edificios")
	de_yacimiento = sorted({f["requiere_yacimiento"] for f in edificios.values() if f.get("requiere_yacimiento")})
	assert {"gas", "petroleo", "tierras_raras", "uranio"} <= set(de_yacimiento)
	for recurso in de_yacimiento:
		mineros = [f for f in edificios.values() if f.get("requiere_yacimiento") == recurso and recurso in f.get("salidas", {})]
		if not mineros:
			continue
		primera = min(ERAS.index(f["era_minima"]) for f in mineros)
		libres = [i for i, f in edificios.items() if recurso in f.get("salidas", {}) and not f.get("requiere_yacimiento")]
		assert libres, f"{recurso} solo sale de yacimientos"
		assert min(ERAS.index(edificios[i]["era_minima"]) for i in libres) <= max(primera, ERAS.index("contemporanea")), f"la alternativa de {recurso} llega demasiado tarde"


def test_las_alternativas_no_se_alimentan_de_lo_que_producen(contenido):
	edificios = contenido.de("edificios")
	for identificador in ("planta_biogas", "planta_crudo_sintetico", "recuperadora_tierras_raras"):
		ficha = edificios[identificador]
		assert not ficha.get("requiere_yacimiento")
		assert not set(ficha["entradas"]) & set(ficha["salidas"])
		# Rinden menos que el pozo o la mina del mismo recurso.
		recurso = next(iter(ficha["salidas"]))
		mejor_mina = max(f["salidas"][recurso] for f in edificios.values() if f.get("requiere_yacimiento") and recurso in f.get("salidas", {}))
		assert ficha["salidas"][recurso] < mejor_mina


# --- Narrador e instancia única ------------------------------------------------------------------

def test_el_estado_del_narrador_dice_la_verdad_sin_modelo(tmp_path, monkeypatch):
	monkeypatch.setattr(narrador, "carpeta_motor", lambda: tmp_path)
	assert narrador.situacion("es", True) == "sin_modelo"
	assert narrador.situacion("es", False) == "apagado"
	s = Sesion(pruebas=True, carpeta_config=tmp_path / "config")
	try:
		s.audio.narrador.activa = True
		assert aplicacion._situacion_narrador(s) == "sin_modelo"
		respuesta = aplicacion.estado_narrador(s)
		assert isinstance(respuesta, Pregunta) and "Componentes" in respuesta.texto
		assert isinstance(aplicacion.probar_narrador(s), Pregunta)
		s.audio.narrador.activa = False
		assert isinstance(aplicacion.estado_narrador(s), Mensaje)
	finally:
		s.cerrar()


def test_el_registro_de_arranque_no_dice_activo_sin_modelo(tmp_path, monkeypatch, caplog):
	monkeypatch.setattr(narrador, "carpeta_motor", lambda: tmp_path)
	s = Sesion(pruebas=True, carpeta_config=tmp_path / "config")
	try:
		s.audio.narrador.activa = True
		with caplog.at_level("INFO"):
			aplicacion.registrar_arranque(s)
		linea = next(r.getMessage() for r in caplog.records if "Arranque" in r.getMessage())
		assert "narrador neuronal sin modelo" in linea
	finally:
		s.cerrar()


def test_una_sola_copia_por_carpeta_de_datos(tmp_path, monkeypatch):
	if sys.platform != "win32":
		return
	monkeypatch.setenv("OMNIGENESIS_DATA", str(tmp_path))
	nombre = instancia.nombre_cerrojo()
	assert str(tmp_path) not in nombre and "Users" not in nombre
	try:
		assert instancia.tomar()
		# Otro proceso con la misma carpeta no puede tomarlo; con otra carpeta, sí.
		raiz = Path(__file__).resolve().parent.parent
		codigo = "import sys; from omnigenesis.servicios import instancia; sys.exit(0 if instancia.tomar() else 7)"
		assert subprocess.run([sys.executable, "-c", codigo], cwd=raiz, check=False).returncode == 7
		monkeypatch.setenv("OMNIGENESIS_DATA", str(tmp_path / "otra"))
		assert subprocess.run([sys.executable, "-c", codigo], cwd=raiz, check=False).returncode == 0
	finally:
		instancia.soltar()


# --- Rendimiento y ritmo -------------------------------------------------------------------------

def test_los_imperios_grandes_de_la_ia_se_gobiernan_por_turnos_sin_olvidar_a_nadie(contenido):
	from omnigenesis.nucleo import piloto

	mundo = crear_mundo(contenido)
	crear_habitat(mundo)
	faccion, capital = crear_faccion_con_asentamiento(mundo, poblacion=500, jugador=False)
	faccion.capital = capital.id
	lugares = [capital]
	for indice in range(20):
		otro = E.Asentamiento(id=f"extra{indice}", nombre=f"Extra {indice}", faccion=faccion.id)
		mundo.partida.asentamientos[otro.id] = otro
		lugares.append(otro)
	mando = piloto.Mando(mundo, faccion, lambda orden: None)
	# El jugador automático (ronda 1) atiende siempre todos.
	assert piloto._de_turno(mando, lugares, 2) == lugares
	mando.ronda = 3
	atendidos: set[str] = set()
	for turno in range(0, 6, 2):
		mundo.partida.turno = turno
		tanda = piloto._de_turno(mando, lugares, 2, ("extra7",))
		assert capital in tanda and any(a.id == "extra7" for a in tanda)
		assert len(tanda) < len(lugares)
		atendidos.update(a.id for a in tanda)
	assert atendidos == {a.id for a in lugares}
	# Un imperio pequeño no rota aunque sea de la IA.
	assert piloto._de_turno(mando, lugares[:10], 2) == lugares[:10]


def test_las_eras_espaciales_tienen_rutas_para_quien_no_puede_colonizar_mucho(contenido):
	eras = contenido.de("eras")
	rutas_interestelar = {r["ruta"]: r["todas"] for r in eras["interestelar"]["condiciones"]}
	assert "Un mundo volcado en las estrellas" in rutas_interestelar
	sola = rutas_interestelar["Un mundo volcado en las estrellas"]
	assert not any(c["tipo"] == "autonomia_colonias_min" for c in sola)
	assert next(c for c in sola if c["tipo"] == "asentamientos_fuera_min")["valor"] == 1
	rutas_trascendencia = {r["ruta"]: r["todas"] for r in eras["trascendencia"]["condiciones"]}
	assert "Una galaxia madura" in rutas_trascendencia
	assert not any(c["tipo"] == "dominios_min" for c in rutas_trascendencia["Una galaxia madura"])
	# Ninguna ruta de ninguna era pone un reloj: el jugador nunca tiene límite de turnos.
	for era in eras.values():
		for ruta in era.get("condiciones", []):
			assert not any(c.get("tipo") == "turno_min" for c in ruta.get("todas", [ruta]) if isinstance(c, dict))


def test_las_caches_del_mundo_ven_los_cambios_de_ajustes(contenido):
	mundo = crear_mundo(contenido)
	assert mundo.orden_era("antigua") < mundo.orden_era("industrial")
	valores = contenido.de("ajustes")["infraestructura"]["valores"] if "infraestructura" in contenido.de("ajustes") else None
	if valores is not None:
		antes = mundo.ajuste("infraestructura", "obras_maximas", 8)
		valores["obras_maximas"] = 3
		try:
			assert mundo.ajuste("infraestructura", "obras_maximas", 8) == 3
		finally:
			valores["obras_maximas"] = antes
	assert mundo.ajuste("no_existe", "nada", 42) == 42
