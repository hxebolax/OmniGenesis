"""Pruebas del mod «Horizontes»: que carga, que es coherente y que se puede jugar.

Leen el mod real de ``data/mods/horizontes`` (solo lectura). Si falta, se genera con
``python herramientas/generar_supermod.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from omnigenesis.nucleo import condiciones, creacion, datos
from omnigenesis.nucleo import estado as E
from omnigenesis.nucleo.simulacion import Motor
from omnigenesis.servicios import gestor_mods

RAIZ = Path(__file__).resolve().parent.parent
MODS = RAIZ / "data" / "mods"
MOD = MODS / "horizontes"
CAMPOS_DE_TEXTO = ("nombre", "descripcion", "texto", "senal", "origen", "unidad", "ruta")

pytestmark = pytest.mark.skipif(not (MOD / "mod.json").is_file(), reason="El mod Horizontes no está generado")


@pytest.fixture(scope="module")
def base() -> datos.Contenido:
	return datos.cargar(con_mods=False)


@pytest.fixture(scope="module")
def con_mod() -> datos.Contenido:
	"""Contenido con Horizontes y los dos mods de ejemplo activos a la vez."""
	return datos.cargar(con_mods=True, carpeta_mods=MODS)


def del_mod(contenido: datos.Contenido, seccion: str) -> list[dict[str, Any]]:
	"""Elementos de una sección que vienen de Horizontes (nuevos, sustituidos o parcheados)."""
	return [e for i, e in contenido.de(seccion).items()
		if contenido.origen.get(f"{seccion}/{i}") == "horizontes" or "horizontes" in contenido.parches.get(f"{seccion}/{i}", [])]


def test_carga_sin_ningun_diagnostico_junto_a_los_mods_de_ejemplo(con_mod):
	assert con_mod.diagnostico == []
	activos = {m.split("@")[0] for m in con_mod.mods_activos()}
	assert "horizontes" in activos
	assert {"ejemplo_leyes", "ejemplo_escenario"} <= activos


def test_el_validador_del_gestor_de_mods_no_encuentra_errores():
	_ficha, errores = gestor_mods.validar_carpeta(MOD)
	assert errores == []


def test_usa_todas_las_secciones_del_esquema(con_mod):
	sin_usar = [seccion for seccion in datos.SECCIONES if not del_mod(con_mod, seccion)]
	assert sin_usar == []


def test_cantidades_minimas_prometidas(con_mod):
	minimos = {"tecnologias": 120, "edificios": 90, "recursos": 10, "rasgos": 30, "habitats": 8, "especies": 8, "gobiernos": 10, "leyes": 40, "grupos": 6,
		"eventos": 150, "crisis": 30, "componentes": 60, "megaestructuras": 20, "anomalias": 60, "unidades": 30, "perfiles_ia": 6, "escenarios": 12, "victorias": 6}
	reales = {seccion: len(del_mod(con_mod, seccion)) for seccion in minimos}
	assert {s: n for s, n in reales.items() if n < minimos[s]} == {}


def test_el_grafo_de_tecnologias_no_tiene_ciclos_y_todo_es_alcanzable(con_mod):
	tecnologias = con_mod.de("tecnologias")
	orden_eras = {e["id"]: e["orden"] for e in con_mod.de("eras").values()}
	alcanzables: set[str] = set()
	pendientes = dict(tecnologias)
	while pendientes:
		nuevas = [i for i, x in pendientes.items() if all(r in alcanzables for r in x.get("requiere", []))]
		assert nuevas, f"Ciclo o requisito imposible entre: {sorted(pendientes)[:10]}"
		for identificador in nuevas:
			alcanzables.add(identificador)
			del pendientes[identificador]
	for tec in del_mod(con_mod, "tecnologias"):
		for requisito in tec.get("requiere", []):
			# Nada exige una tecnología de una era posterior a la suya.
			assert orden_eras[tecnologias[requisito]["era"]] <= orden_eras[tec["era"]], f"{tec['id']} pide {requisito}, que es de una era posterior"
		for excluida in tec.get("excluye", []):
			assert tec["id"] in tecnologias[excluida].get("excluye", []), f"La exclusión entre {tec['id']} y {excluida} no es mutua"


def test_los_costes_de_tecnologia_estan_en_la_escala_de_su_era(base, con_mod):
	por_era: dict[str, list[float]] = {}
	for tec in base.de("tecnologias").values():
		por_era.setdefault(tec["era"], []).append(tec["coste"])
	for tec in del_mod(con_mod, "tecnologias"):
		costes = por_era[tec["era"]]
		assert min(costes) * 0.5 <= tec["coste"] <= max(costes) * 2.0, f"{tec['id']} cuesta {tec['coste']} y su era va de {min(costes)} a {max(costes)}"


def test_todo_lo_nuevo_se_puede_desbloquear(con_mod):
	tecnologias = con_mod.de("tecnologias")
	for seccion in ("edificios", "componentes", "unidades", "megaestructuras", "leyes", "gobiernos"):
		for elemento in del_mod(con_mod, seccion):
			for tec in elemento.get("requiere_tec", []):
				assert tec in tecnologias, f"{seccion}/{elemento['id']} pide una tecnología que no existe: {tec}"
	usadas = {tec for seccion in ("edificios", "componentes", "unidades", "megaestructuras", "leyes", "gobiernos") for e in con_mod.de(seccion).values() for tec in e.get("requiere_tec", [])}
	sin_uso = [x["id"] for x in del_mod(con_mod, "tecnologias") if x["tipo"] == "aplicada" and x["id"] not in usadas and not x.get("efectos")]
	assert sin_uso == [], "Tecnologías aplicadas que no desbloquean nada ni tienen efecto"


def test_toda_receta_usa_recursos_que_alguien_produce(con_mod):
	producidos: set[str] = set()
	for edificio in con_mod.de("edificios").values():
		producidos.update(edificio.get("salidas", {}))
	for habitat in con_mod.de("habitats").values():
		producidos.update(habitat.get("yacimientos", {}))
	nuevos = {r["id"] for r in del_mod(con_mod, "recursos")}
	assert nuevos <= producidos, f"Recursos nuevos que nadie produce: {sorted(nuevos - producidos)}"
	usados: set[str] = set()
	for seccion, campos in (("edificios", ("entradas", "coste", "mantenimiento")), ("componentes", ("coste",)), ("megaestructuras", ("mantenimiento",)), ("unidades", ("coste", "suministro"))):
		for elemento in del_mod(con_mod, seccion):
			for campo in campos:
				usados.update(elemento.get(campo, {}))
			for fase in elemento.get("fases", []):
				usados.update(fase.get("coste", {}))
	assert usados <= producidos, f"Recursos usados que nadie produce: {sorted(usados - producidos)}"
	consumidos = {r for e in con_mod.de("edificios").values() for campo in ("entradas", "coste", "mantenimiento") for r in e.get(campo, {})}
	consumidos |= {r for seccion in ("componentes", "megaestructuras") for e in con_mod.de(seccion).values() for r in {**e.get("coste", {}), **e.get("mantenimiento", {})}}
	consumidos |= {r for e in con_mod.de("megaestructuras").values() for fase in e.get("fases", []) for r in fase.get("coste", {})}
	consumo_directo = {r["id"] for r in del_mod(con_mod, "recursos") if r["categoria"] == "consumo"}
	assert nuevos <= consumidos | consumo_directo, f"Recursos nuevos que no sirven para nada: {sorted(nuevos - consumidos - consumo_directo)}"


def test_las_condiciones_usan_tipos_que_el_juego_sabe_evaluar(con_mod):
	for seccion in ("eventos", "crisis", "victorias"):
		for elemento in del_mod(con_mod, seccion):
			for condicion in elemento.get("condiciones", []):
				assert condicion["tipo"] in condiciones.EVALUADORES, f"{seccion}/{elemento['id']}: condición desconocida {condicion['tipo']}"
	for opcion in (o for e in del_mod(con_mod, "eventos") for o in e["opciones"]):
		for condicion in opcion.get("requiere", []):
			assert condicion["tipo"] in condiciones.EVALUADORES


def partida(contenido: datos.Contenido, **argumentos: Any) -> Motor:
	"""Partida de prueba con semilla fija."""
	return creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=2), argumentos.pop("semilla", 4242), "Prueba", **argumentos)


def errores_de(motor: Motor) -> list[str]:
	"""Avisos de error que el motor deja cuando un sistema falla en un turno."""
	return [aviso.texto for aviso in motor.partida.avisos if aviso.categoria == "error"]


def test_todas_las_operaciones_de_sucesos_y_crisis_se_ejecutan_de_verdad(con_mod):
	from omnigenesis.nucleo.sistemas import eventos

	motor = partida(con_mod, era_inicio="industrial")
	mundo = motor.mundo
	faccion = mundo.partida.faccion_jugador()
	asentamiento = mundo.partida.asentamientos_de(faccion.id)[0]
	aplicadas = 0
	for suceso in del_mod(con_mod, "eventos"):
		assert any(opcion.get("defecto") for opcion in suceso["opciones"]), f"{suceso['id']} no tiene opción por defecto"
		for opcion in suceso["opciones"]:
			eventos.aplicar_efectos(mundo, faccion, asentamiento, opcion["efectos"])
			aplicadas += len(opcion["efectos"])
	for crisis in del_mod(con_mod, "crisis"):
		assert crisis["senal"] and crisis["avisos"] >= 1, f"{crisis['id']} no avisa antes de llegar"
		assert len(crisis["respuestas"]) >= 3, f"{crisis['id']} necesita varias respuestas además de aguantar"
		for bloque in (crisis["impacto"], crisis["recuperacion"], *[r["efectos"] for r in crisis["respuestas"]]):
			eventos.aplicar_efectos(mundo, faccion, asentamiento, bloque)
			aplicadas += len(bloque)
	assert aplicadas > 500
	assert all(a.cohortes.total() >= 0 for a in mundo.partida.asentamientos.values())


def test_las_cadenas_se_encadenan_con_banderas(con_mod):
	sucesos = {e["id"]: e for e in del_mod(con_mod, "eventos")}
	cadenas: dict[str, list[int]] = {}
	for identificador in sucesos:
		coincidencia = re.fullmatch(r"hz_(c\d+)_(\d+)", identificador)
		if coincidencia:
			cadenas.setdefault(coincidencia.group(1), []).append(int(coincidencia.group(2)))
	assert len(cadenas) >= 12
	orden_eras = {e["id"]: e["orden"] for e in con_mod.de("eras").values()}
	for prefijo, pasos in cadenas.items():
		assert sorted(pasos) == list(range(1, len(pasos) + 1)) and len(pasos) >= 6
		primera, ultima = sucesos[f"hz_{prefijo}_1"], sucesos[f"hz_{prefijo}_{len(pasos)}"]
		assert orden_eras[ultima["era_minima"]] - orden_eras[primera["era_minima"]] >= 2, f"La cadena {prefijo} no cruza varias eras"
		for paso in sorted(pasos):
			suceso = sucesos[f"hz_{prefijo}_{paso}"]
			assert suceso["unico"]
			for opcion in suceso["opciones"]:
				assert {"op": "bandera", "clave": f"hz_{prefijo}_{paso}", "valor": True} in opcion["efectos"]
			if paso > 1:
				assert {"tipo": "bandera", "clave": f"hz_{prefijo}_{paso - 1}"} in suceso["condiciones"]


def test_una_cadena_avanza_de_verdad_en_una_partida(con_mod):
	from omnigenesis.nucleo.sistemas import eventos

	motor = partida(con_mod, era_inicio="antigua")
	mundo = motor.mundo
	faccion = mundo.partida.faccion_jugador()
	segundo = con_mod.uno("eventos", "hz_c8_2")
	assert not condiciones.cumple(mundo, faccion, [c for c in segundo["condiciones"] if c["tipo"] == "bandera"])
	primero = con_mod.uno("eventos", "hz_c8_1")
	eventos.aplicar_efectos(mundo, faccion, mundo.partida.asentamientos_de(faccion.id)[0], primero["opciones"][0]["efectos"])
	assert condiciones.cumple(mundo, faccion, [c for c in segundo["condiciones"] if c["tipo"] == "bandera"])


def test_las_sustituciones_cambian_el_juego_sin_romperlo(base, con_mod):
	assert con_mod.origen["leyes/costumbre_hospitalidad"] == "horizontes"
	assert con_mod.uno("leyes", "costumbre_hospitalidad")["efectos"].get("comercio_capacidad")
	assert len(con_mod.uno("eventos", "ev_gran_caza")["opciones"]) == len(base.uno("eventos", "ev_gran_caza")["opciones"]) + 1
	assert "recurso:hz_vidrio" in con_mod.uno("anomalias", "ruinas_antiguas")["recompensas"]
	rutas_base = len(base.uno("eras", "antigua")["condiciones"])
	assert len(con_mod.uno("eras", "antigua")["condiciones"]) == rutas_base + 1
	# El resto de las rutas del juego siguen exactamente igual.
	assert con_mod.uno("eras", "antigua")["condiciones"][:rutas_base] == base.uno("eras", "antigua")["condiciones"]


def test_cada_escenario_crea_partida_y_avanza_treinta_turnos(con_mod):
	escenarios = del_mod(con_mod, "escenarios")
	assert sum(1 for e in escenarios if e.get("prueba")) == 1
	for escenario in escenarios:
		motor = creacion.crear_partida(con_mod, E.ConfigPartida(), 777, escenario["nombre"], escenario=escenario["id"])
		especie = escenario["inicio"].get("especie")
		if especie:
			linaje = motor.partida.biosfera_natal().linajes[motor.partida.linaje_jugador]
			assert set(con_mod.uno("especies", especie)["rasgos"]) <= set(linaje.rasgos), f"{escenario['id']} no ha sembrado su especie"
		for clave, valor in escenario["ajustes"].items():
			assert getattr(motor.partida.config, clave) == valor
		# Cada escenario trae su propia meta como victoria opcional.
		assert escenario["objetivos"] and all(o in con_mod.de("victorias") for o in escenario["objetivos"])
		assert set(escenario["objetivos"]) <= set(motor.partida.config.victorias)
		for _ in range(30):
			motor.avanzar_turno()
		assert errores_de(motor) == [], f"El escenario {escenario['id']} ha dado errores"
		assert motor.partida.turno == 30


def textos_de(dato: Any, clave: str = "") -> list[str]:
	"""Todos los textos visibles de un elemento, recorriéndolo entero."""
	if isinstance(dato, dict):
		return [texto for k, v in dato.items() for texto in textos_de(v, k)]
	if isinstance(dato, list):
		return [texto for v in dato for texto in textos_de(v, clave)]
	if isinstance(dato, str) and clave in CAMPOS_DE_TEXTO and dato:
		return [dato]
	return []


def test_la_traduccion_inglesa_esta_completa_y_respeta_los_huecos(base, con_mod):
	ingles = json.loads((MOD / "idiomas" / "en" / "textos.json").read_text(encoding="utf-8"))["textos"]
	del_juego = {texto for seccion in base.secciones.values() for elemento in seccion.values() for texto in textos_de(elemento)}
	faltan = []
	for seccion in datos.SECCIONES:
		for elemento in del_mod(con_mod, seccion):
			textos = textos_de(elemento) + [r for r in elemento.get("rasgos", []) if isinstance(r, str)] if seccion == "perfiles_ia" else textos_de(elemento)
			faltan += [texto for texto in textos if texto not in ingles and texto not in del_juego]
	assert faltan == [], f"Textos sin traducir: {faltan[:10]}"
	manifiesto = json.loads((MOD / "mod.json").read_text(encoding="utf-8"))
	assert manifiesto["nombre"] in ingles and manifiesto["descripcion"] in ingles
	hueco = re.compile(r"\{[a-z_]*\}")
	for espanol, traducido in ingles.items():
		assert traducido.strip(), f"Traducción vacía de «{espanol}»"
		assert sorted(hueco.findall(espanol)) == sorted(hueco.findall(traducido)), f"Huecos distintos en «{espanol}»"
		assert "[" not in traducido or "[" in espanol


def test_el_mod_no_contiene_nada_que_no_sean_datos():
	extensiones = {archivo.suffix for archivo in MOD.rglob("*") if archivo.is_file()}
	# Datos, guías y el audio que el mod lleva en su carpeta (sonidos, música y voces): nada ejecutable.
	assert extensiones <= {".json", ".md", ".ogg"}
	for carpeta in ("sonidos", "musica", "voces"):
		assert (MOD / carpeta).is_dir(), f"Horizontes debe llevar su carpeta {carpeta}"
	for archivo in (MOD / "contenido").glob("*.json"):
		documento = json.loads(archivo.read_text(encoding="utf-8"))
		ids = [e["id"] for e in documento.get("elementos", []) + documento.get("parches", [])]
		assert len(ids) == len(set(ids)), f"Identificadores repetidos en {archivo.name}"


def test_partida_de_trescientos_turnos_con_el_mod_activo(con_mod):
	motor = partida(con_mod, era_inicio="antigua", semilla=20261129)
	for _ in range(300):
		motor.avanzar_turno()
		if motor.partida.terminada:
			break
		for decision, datos_decision in list(motor.partida.decisiones_pendientes.items()):
			opciones = datos_decision.get("opciones", [])
			if datos_decision.get("tipo") == "derrota" and opciones:
				motor.ordenar({"tipo": "continuar_como", "faccion_nueva": opciones[0]})
			elif opciones:
				motor.ordenar({"tipo": "decidir", "decision": decision, "opcion": opciones[0]})
	assert errores_de(motor) == []
	partida_final = motor.partida
	for asentamiento in partida_final.asentamientos.values():
		assert all(cantidad >= 0 and cantidad == cantidad for cantidad in asentamiento.inventario.values())
		assert asentamiento.cohortes.total() >= 0
	vistos = [h for h in partida_final.eventos_vistos if h.startswith("hz_")]
	hechos_del_mod = [h for h in partida_final.historia if "hz_" in str(h.huecos) or h.tipo in ("evento", "crisis")]
	assert vistos or hechos_del_mod, "En 300 turnos no ha ocurrido nada del mod ni ningún suceso"
