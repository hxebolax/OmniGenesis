"""Genera ``data/contenido/base/eras.json`` y ``ajustes_eras.json``.

Las condiciones de entrada y de retroceso de las eras se escriben aquí, una vez, con ayudas
para no repetir estructuras; el resultado es el JSON que lee el juego (y el que se edita en un mod).
Uso: ``python herramientas/generar_eras.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "data" / "contenido" / "base"


def tec(identificador: str, estado: str = "produccion") -> dict:
	"""Condición: tener una tecnología al menos en ese estado."""
	return {"tipo": "tec", "tec": identificador, "estado": estado}


def frac(era: str, valor: float) -> dict:
	"""Condición: dominar esa parte de las tecnologías de una era."""
	return {"tipo": "tecs_era_fraccion_min", "era": era, "valor": valor}


def perdida(era: str) -> list[dict]:
	"""Retroceso: haber olvidado casi todo lo de la era anterior."""
	return [{"tipo": "tecs_era_fraccion_min", "era": era, "valor": 0.15, "no": True}]


def rasgo(identificador: str, valor: int) -> dict:
	"""Condición: rasgo del linaje con ese nivel."""
	return {"tipo": "rasgo_min", "rasgo": identificador, "valor": valor}


# Las obras pequeñas de las primeras eras espaciales no cuentan para cruzar entre galaxias ni para trascender.
MEGAS_GALACTICAS = ["acelerador_galactico", "cerebro_matrioshka", "enjambre_dyson", "levantador_estelar", "motor_estelar", "esfera_dyson", "generador_penrose",
	"red_portales", "arca_intergalactica", "baliza_cosmologica", "cosechador_intergalactico", "enjambre_galactico"]
MEGAS_ESTELARES = ["baterias_laser", "ciudad_anillo"] + MEGAS_GALACTICAS

ERAS = [
	{"id": "cosmogenesis", "nombre": "Cosmogénesis y abiogénesis", "orden": 0, "fase": "biologica", "anios_por_turno": 20000000,
		"descripcion": "Un mundo joven, química prebiótica y los primeros replicadores.", "narracion": "intro_cosmogenesis"},
	{"id": "evolucion", "nombre": "Evolución biológica", "orden": 1, "fase": "biologica", "anios_por_turno": 2000000,
		"descripcion": "Linajes que mutan, compiten, cooperan y se extinguen.", "narracion": "intro_evolucion",
		"condiciones": [{"ruta": "Ecosistema autosostenido", "todas": [
			{"tipo": "etapa_prebiotica_min", "valor": 1.0}, rasgo("replicacion", 1), rasgo("membrana", 1),
			{"tipo": "suma_rasgos_min", "rasgos": ["quimiosintesis", "fotosintesis", "fermentacion", "heterotrofia"], "valor": 1, "texto": "Un metabolismo propio"},
			{"tipo": "poblacion_linaje_min", "valor": 150}, {"tipo": "linajes_vivos_min", "valor": 2}]}]},
	{"id": "primitiva", "nombre": "Sociedades primitivas", "orden": 2, "fase": "social", "anios_por_turno": 200,
		"descripcion": "Clanes, fuego, lenguaje, herramientas y los primeros cultivos.", "narracion": "intro_primitiva",
		"condiciones": [
			{"ruta": "Mente individual", "todas": [rasgo("cognicion", 3), rasgo("socialidad", 2), rasgo("manipulacion", 2), rasgo("comunicacion", 2), {"tipo": "poblacion_linaje_min", "valor": 40}]},
			{"ruta": "Mente colonial", "todas": [rasgo("mente_colonial", 1), rasgo("socialidad", 4), rasgo("cognicion", 2), rasgo("comunicacion", 3), rasgo("manipulacion", 1), {"tipo": "poblacion_linaje_min", "valor": 100}]}]},
	{"id": "antigua", "nombre": "Civilizaciones antiguas y medievales", "orden": 3, "fase": "social", "anios_por_turno": 20,
		"descripcion": "Ciudades, estados, leyes, escritura, moneda y rutas.", "narracion": "intro_antigua",
		"condiciones": [
			{"ruta": "Pueblos agricultores", "todas": [tec("agricultura"), frac("primitiva", 0.45), {"tipo": "asentamientos_min", "valor": 2, "poblacion": 80}, {"tipo": "poblacion_min", "valor": 350}, {"tipo": "gobierno_formado"}, {"tipo": "edificio_min", "edificio": "granero", "valor": 1}]},
			{"ruta": "Pueblos pastores y navegantes", "todas": [tec("domesticacion"), frac("primitiva", 0.5), {"tipo": "asentamientos_min", "valor": 3, "poblacion": 80}, {"tipo": "poblacion_min", "valor": 350}, {"tipo": "gobierno_formado"}, {"tipo": "rutas_min", "valor": 1}]},
			{"ruta": "Ciudad única", "todas": [tec("agricultura"), frac("primitiva", 0.6), {"tipo": "poblacion_min", "valor": 500}, {"tipo": "gobierno_formado"}, {"tipo": "edificio_min", "edificio": "granero", "valor": 1}, {"tipo": "edificio_min", "edificio": "casa_consejo", "valor": 1}]}],
		"retroceso": [{"tipo": "poblacion_min", "valor": 120, "no": True}]},
	{"id": "industrial", "nombre": "Industrialización", "orden": 4, "fase": "social", "anios_por_turno": 2,
		"descripcion": "Máquinas, ferrocarril, electricidad, clases sociales y contaminación.", "narracion": "intro_industrial",
		"condiciones": [
			{"ruta": "Estado manufacturero", "todas": [tec("metalurgia"), frac("antigua", 0.5), {"tipo": "poblacion_min", "valor": 1800}, {"tipo": "educacion_min", "valor": 0.2}, {"tipo": "categoria_edificios_min", "categoria": "industria", "valor": 4, "texto": "Talleres e industrias en marcha"}, {"tipo": "leyes_min", "valor": 2}]},
			{"ruta": "Potencia comercial", "todas": [tec("moneda"), frac("antigua", 0.5), {"tipo": "poblacion_min", "valor": 1600}, {"tipo": "rutas_min", "valor": 3}, {"tipo": "educacion_min", "valor": 0.25}, {"tipo": "categoria_edificios_min", "categoria": "comercio", "valor": 3, "texto": "Mercados y casas de comercio"}]}],
		"retroceso": perdida("antigua")},
	{"id": "contemporanea", "nombre": "Era contemporánea y digital", "orden": 5, "fase": "social", "anios_por_turno": 1,
		"descripcion": "Computación, comunicaciones, automatización, energía nuclear y política global.", "narracion": "intro_contemporanea",
		"condiciones": [{"ruta": "Sociedad electrificada", "todas": [tec("electricidad"), tec("maquina_vapor"), frac("industrial", 0.5), {"tipo": "energia_min", "valor": 30}, {"tipo": "educacion_min", "valor": 0.35}, {"tipo": "poblacion_min", "valor": 5000}]}],
		"retroceso": perdida("industrial")},
	{"id": "orbital", "nombre": "Era orbital", "orden": 6, "fase": "social", "anios_por_turno": 1,
		"descripcion": "Cohetes, satélites, estaciones y soporte vital.", "narracion": "intro_orbital",
		"condiciones": [{"ruta": "Acceso al espacio", "todas": [tec("computacion"), tec("coheteria"), frac("contemporanea", 0.45), {"tipo": "edificio_min", "edificio": "plataforma_lanzamiento", "valor": 1},
			{"tipo": "misiones_min", "tipos": ["lanzamiento_satelite", "sonda"], "valor": 2, "texto": "Lanzamientos orbitales con éxito"}]}],
		"retroceso": perdida("contemporanea")},
	{"id": "interplanetaria", "nombre": "Era interplanetaria", "orden": 7, "fase": "social", "anios_por_turno": 1,
		"descripcion": "Colonias, asteroides, hábitats, terraformación y economía solar.", "narracion": "intro_interplanetaria",
		"condiciones": [
			{"ruta": "Presencia orbital permanente", "todas": [frac("orbital", 0.5), {"tipo": "asentamientos_fuera_min", "ambito": "orbita", "valor": 1, "poblacion": 40, "texto": "Estaciones habitadas en órbita"}, {"tipo": "misiones_min", "tipos": ["abastecimiento", "transporte", "estacion"], "valor": 7, "texto": "Logística orbital fiable"}]},
			{"ruta": "Primer mundo vecino", "todas": [frac("orbital", 0.5), {"tipo": "asentamientos_fuera_min", "ambito": "cuerpo", "valor": 1, "poblacion": 60, "texto": "Un asentamiento arraigado en otro mundo"}, {"tipo": "misiones_min", "tipos": ["abastecimiento", "transporte", "colonizacion"], "valor": 4, "texto": "Viajes con carga completados"}]}],
		"retroceso": perdida("orbital")},
	{"id": "interestelar", "nombre": "Era interestelar", "orden": 8, "fase": "social", "anios_por_turno": 5,
		"descripcion": "Sondas, naves generacionales, primer contacto y fronteras.", "narracion": "intro_interestelar",
		"condiciones": [{"ruta": "Capacidad de alcanzar otras estrellas", "todas": [frac("interplanetaria", 0.5), {"tipo": "asentamientos_fuera_min", "ambito": "cuerpo", "valor": 2, "poblacion": 200, "texto": "Colonias pobladas en otros mundos"},
			{"tipo": "autonomia_colonias_min", "valor": 0.5}, {"tipo": "megaestructura", "valor": 1, "texto": "Una gran obra espacial terminada"}, {"tipo": "misiones_min", "tipos": ["sonda", "expedicion_interestelar", "nave_generacional"], "valor": 1, "texto": "Misiones de sonda o interestelares completadas"}]},
			{"ruta": "Civilización de hábitats orbitales", "todas": [frac("interplanetaria", 0.6), {"tipo": "asentamientos_fuera_min", "ambito": "orbita", "valor": 4, "poblacion": 150, "texto": "Grandes hábitats habitados en órbita"},
			{"tipo": "megaestructura", "valor": 1, "texto": "Una gran obra espacial terminada"}, {"tipo": "misiones_min", "tipos": ["sonda", "expedicion_interestelar", "nave_generacional"], "valor": 1, "texto": "Misiones de sonda o interestelares completadas"}]},
			# Para los sistemas donde casi no hay dónde vivir (una luna sola, mundos lejanos u hostiles): una sola colonia
			# arraigada basta si la civilización lo compensa con más obra espacial y más exploración de las estrellas.
			{"ruta": "Un mundo volcado en las estrellas", "todas": [frac("interplanetaria", 0.7), {"tipo": "asentamientos_fuera_min", "ambito": "cuerpo", "valor": 1, "poblacion": 200, "texto": "Una colonia poblada en otro mundo"},
			{"tipo": "megaestructura", "valor": 2, "texto": "Dos grandes obras espaciales terminadas"}, {"tipo": "misiones_min", "tipos": ["sonda", "expedicion_interestelar", "nave_generacional"], "valor": 2, "texto": "Misiones de sonda o interestelares completadas"}]}],
		"retroceso": perdida("interplanetaria")},
	{"id": "galactica", "nombre": "Era galáctica", "orden": 9, "fase": "social", "anios_por_turno": 10,
		"descripcion": "Federaciones, sectores, crisis y proyectos colosales.", "narracion": "intro_galactica",
		"condiciones": [
			{"ruta": "Red interestelar estable", "todas": [frac("interestelar", 0.5), {"tipo": "sistemas_min", "valor": 4, "poblacion": 500}, {"tipo": "rutas_min", "tipos": ["interestelar"], "valor": 2, "texto": "Rutas interestelares activas"}, {"tipo": "estabilidad_min", "valor": 0.45}]},
			{"ruta": "Federación de mundos", "todas": [frac("interestelar", 0.5), {"tipo": "sistemas_min", "valor": 3, "poblacion": 500}, {"tipo": "tratados_min", "tipos": ["federacion", "alianza"], "valor": 1, "texto": "Una federación o alianza en vigor"}, {"tipo": "estabilidad_min", "valor": 0.5}]}],
		"retroceso": perdida("interestelar")},
	{"id": "intergalactica", "nombre": "Era intergaláctica", "orden": 10, "fase": "social", "anios_por_turno": 100,
		"descripcion": "Galaxias múltiples, viajes inmensos y autonomía regional.", "narracion": "intro_intergalactica",
		"condiciones": [{"ruta": "Cruzar el vacío entre galaxias", "todas": [frac("galactica", 0.5), {"tipo": "sistemas_min", "valor": 8, "poblacion": 500}, {"tipo": "megaestructura", "tipos": MEGAS_ESTELARES, "valor": 1, "texto": "Una megaestructura de escala estelar terminada"}, {"tipo": "energia_min", "valor": 20000}]}],
		"retroceso": perdida("galactica")},
	{"id": "trascendencia", "nombre": "Era de trascendencia", "orden": 11, "fase": "social", "anios_por_turno": 100,
		"descripcion": "Mentes digitales, ingeniería estelar y destinos abiertos.", "narracion": "intro_trascendencia",
		"condiciones": [
			{"ruta": "Civilización de muchas galaxias", "todas": [frac("intergalactica", 0.5), {"tipo": "dominios_min", "valor": 1}]},
			{"ruta": "Dominio de lo posbiológico", "todas": [frac("intergalactica", 0.6), {"tipo": "megaestructura", "tipos": MEGAS_GALACTICAS, "valor": 2, "texto": "Dos megaestructuras de escala galáctica terminadas"}]},
			# Para quien crece hacia dentro: una galaxia poblada, estable y con una gran obra galáctica ya es una
			# civilización madura, aunque no haya cruzado a otra galaxia ni terminado la segunda megaestructura.
			{"ruta": "Una galaxia madura", "todas": [frac("intergalactica", 0.6), {"tipo": "megaestructura", "tipos": MEGAS_GALACTICAS, "valor": 1, "texto": "Una megaestructura de escala galáctica terminada"},
				{"tipo": "sistemas_min", "valor": 8, "poblacion": 2000}, {"tipo": "poblacion_min", "valor": 3000000}, {"tipo": "estabilidad_min", "valor": 0.6}]}],
		"retroceso": perdida("intergalactica")},
]

AJUSTES = [{"id": "eras", "valores": {
	"personas_por_unidad": 6.0, "clan_inicial_max": 400.0, "clan_inicial_min": 50.0, "turnos_estables": 3, "turnos_para_retroceder": 8,
	"reservas_iniciales": {"alimento": 3.0, "agua": 3.0, "madera": 0.6, "piedra": 0.3, "fibras": 0.3}}}]


def escribir(nombre: str, seccion: str, elementos: list[dict]) -> None:
	"""Escribe un archivo de sección con tabulaciones."""
	documento = {"formato": 1, "seccion": seccion, "elementos": elementos}
	(BASE / nombre).write_text(json.dumps(documento, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")


if __name__ == "__main__":
	escribir("eras.json", "eras", ERAS)
	escribir("ajustes_eras.json", "ajustes", AJUSTES)
	print(f"Escritas {len(ERAS)} eras.")
