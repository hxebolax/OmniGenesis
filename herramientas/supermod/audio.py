"""Audio de Horizontes: sonidos, música y narración con voz, todo dentro de la carpeta del mod.

Es también el ejemplo de cómo un mod lleva consigo lo que necesita:

- ``SONIDOS``: recetas de síntesis (ver ``omnigenesis/audio/recetas.py``). El generador escribe
  ``sonidos/recetas.json`` y ``sonidos/sonidos.json`` y sintetiza los ``.ogg``.
- ``MUSICA``: estilos de los momentos musicales propios. El generador escribe
  ``musica/estilos.json`` y compone las pistas.
- ``NARRACION``: frases con voz y con su ``hito`` (cuándo suenan). Las voces se generan con
  ``herramientas/audio_de_mod.py horizontes voces`` en ``voces/es`` y ``voces/en``.
- Los diccionarios de abajo dicen qué sonido lleva cada cadena, crisis, megaestructura,
  hábitat y escenario; el generador los pone en el campo ``sonido``, ``musica`` o ``ambiente``.

Todo texto visible va como par ``("español", "English")``.
"""

from __future__ import annotations

from typing import Any


def n(midi: float) -> float:
	"""Frecuencia en hercios de una nota MIDI (69 = la de 440)."""
	return round(440.0 * 2.0 ** ((midi - 69) / 12.0), 2)


def _s(ident: str, semilla: int, segundos: float, nombre: tuple[str, str], descripcion: tuple[str, str], capas: list[dict[str, Any]], bus: str = "avisos", bucle: bool = False) -> dict[str, Any]:
	"""Ficha y receta de un sonido del mod."""
	return {"id": "hz_" + ident, "semilla": semilla, "segundos": segundos, "nombre": nombre, "descripcion": descripcion, "capas": capas, "bus": bus, "bucle": bucle}


SONIDOS: list[dict[str, Any]] = [
	# --- Una señal por cadena narrativa: al oírla se sabe qué historia continúa ---
	_s("cadena_sal", 9101, 1.1, ("Historia: la sal y el camino", "Story: salt and the road"), ("Continúa la historia de la sal. Campanillas que suben sobre un rumor de granos.", "The salt story continues. Small bells rising over a hiss of grains."),
		[{"tipo": "notas", "frecuencias": [n(72), n(76), n(79), n(84)], "paso": 0.11, "duracion": 0.35, "timbre": "campana"}, {"tipo": "ruido", "segundos": 0.7, "bajo": 3000, "alto": 9000, "ritmo": 5, "vol": 0.25, "inicio": 0.1}]),
	_s("cadena_cronistas", 9102, 1.3, ("Historia: los cronistas", "Story: the chroniclers"), ("Continúa la historia de los cronistas. Tres notas lentas, como pasos en una sala vacía.", "The chroniclers' story continues. Three slow notes, like steps in an empty hall."),
		[{"tipo": "notas", "frecuencias": [n(62), n(65), n(69)], "paso": 0.32, "duracion": 0.6, "timbre": "suave", "ritmo": 3.5}, {"tipo": "barrido", "desde": 110, "hasta": 70, "segundos": 0.4, "timbre": "seno", "vol": 0.5}]),
	_s("cadena_aguas", 9103, 1.2, ("Historia: el mal de las aguas", "Story: the sickness of the waters"), ("Continúa la historia del mal de las aguas. Un tono que cae entre gotas.", "The story of the sick waters continues. A falling tone among drips."),
		[{"tipo": "barrido", "desde": 520, "hasta": 180, "segundos": 0.9, "timbre": "suave", "ritmo": 2.5}, {"tipo": "salpicado", "cantidad": 7, "desde": 900, "hasta": 2400, "duracion": 0.09, "timbre": "seno", "ritmo": 18, "vol": 0.6}]),
	_s("cadena_mar", 9104, 1.4, ("Historia: los hijos del mar", "Story: the children of the sea"), ("Continúa la historia de los hijos del mar. Una ola grave y dos campanas de boya.", "The story of the children of the sea continues. A deep swell and two buoy bells."),
		[{"tipo": "ruido", "segundos": 1.3, "bajo": 120, "alto": 900, "periodo": 1.3, "vol": 0.6}, {"tipo": "notas", "frecuencias": [n(67), n(74)], "paso": 0.45, "duracion": 0.7, "timbre": "campana", "ritmo": 3, "inicio": 0.2}]),
	_s("cadena_tierra", 9105, 1.3, ("Historia: la deuda con la tierra", "Story: the debt to the land"), ("Continúa la historia de la deuda con la tierra. Un acorde menor, grave y áspero.", "The story of the debt to the land continues. A low, rough minor chord."),
		[{"tipo": "acorde", "frecuencias": [n(45), n(52), n(57), n(60)], "segundos": 1.2, "timbre": "metal", "ataque": 0.02, "caida": 0.7}]),
	_s("cadena_maquinas", 9106, 0.9, ("Historia: la voz de las máquinas", "Story: the voice of the machines"), ("Continúa la historia de la voz de las máquinas. Pitidos cuadrados y rápidos.", "The story of the voice of the machines continues. Quick square beeps."),
		[{"tipo": "notas", "frecuencias": [n(81), n(76), n(81), n(88), n(76)], "paso": 0.08, "duracion": 0.09, "timbre": "cuadrada", "ritmo": 14, "vol": 0.7}, {"tipo": "barrido", "desde": 200, "hasta": 400, "segundos": 0.5, "timbre": "sierra", "vol": 0.25, "inicio": 0.35}]),
	_s("cadena_senal", 9107, 1.2, ("Historia: la señal", "Story: the signal"), ("Continúa la historia de la señal. Un patrón de pitidos puros: dos, uno, dos.", "The story of the signal continues. A pattern of pure pips: two, one, two."),
		[{"tipo": "notas", "frecuencias": [n(88), n(88)], "paso": 0.1, "duracion": 0.08, "timbre": "seno", "ritmo": 20}, {"tipo": "notas", "frecuencias": [n(88)], "paso": 0.1, "duracion": 0.08, "timbre": "seno", "ritmo": 20, "inicio": 0.42},
			{"tipo": "notas", "frecuencias": [n(88), n(88)], "paso": 0.1, "duracion": 0.08, "timbre": "seno", "ritmo": 20, "inicio": 0.74}]),
	_s("cadena_casa", 9108, 1.1, ("Historia: la casa dividida", "Story: the divided house"), ("Continúa la historia de la casa dividida. Dos notas que no se ponen de acuerdo.", "The story of the divided house continues. Two notes that will not agree."),
		[{"tipo": "acorde", "frecuencias": [n(62), n(63)], "segundos": 1.0, "timbre": "metal", "ataque": 0.01, "caida": 0.6}, {"tipo": "barrido", "desde": 90, "hasta": 60, "segundos": 0.3, "timbre": "seno", "vol": 0.6}]),
	_s("cadena_ausentes", 9109, 1.5, ("Historia: los que se fueron", "Story: those who left"), ("Continúa la historia de los que se fueron. Un tono que sube despacio y una nota lejana.", "The story of those who left continues. A slowly rising tone and a distant note."),
		[{"tipo": "barrido", "desde": 220, "hasta": 440, "segundos": 1.2, "timbre": "suave", "ritmo": 1.5, "vol": 0.7}, {"tipo": "notas", "frecuencias": [n(86)], "paso": 0.1, "duracion": 0.6, "timbre": "campana", "ritmo": 3, "inicio": 0.8, "vol": 0.5}]),
	_s("cadena_teatro", 9110, 1.2, ("Historia: el gran teatro del mundo", "Story: the great theater of the world"), ("Continúa la historia del gran teatro. Un arpegio brillante y un rumor de aplausos.", "The story of the great theater continues. A bright arpeggio and a murmur of applause."),
		[{"tipo": "notas", "frecuencias": [n(60), n(64), n(67), n(72), n(76)], "paso": 0.09, "duracion": 0.25, "timbre": "sierra", "ritmo": 7, "vol": 0.6}, {"tipo": "ruido", "segundos": 0.8, "bajo": 1500, "alto": 6000, "ritmo": 3, "vol": 0.35, "inicio": 0.4}]),
	_s("cadena_grano", 9111, 1.0, ("Historia: el grano y la espada", "Story: grain and sword"), ("Continúa la historia del grano y la espada. Un golpe de metal y dos notas mansas.", "The story of grain and sword continues. A strike of metal and two gentle notes."),
		[{"tipo": "acorde", "frecuencias": [n(74), n(81.3), n(87.6)], "segundos": 0.5, "timbre": "metal", "ataque": 0.002, "caida": 0.4}, {"tipo": "notas", "frecuencias": [n(60), n(64)], "paso": 0.22, "duracion": 0.4, "timbre": "suave", "inicio": 0.35}]),
	_s("cadena_invierno", 9112, 1.6, ("Historia: el último invierno", "Story: the last winter"), ("Continúa la historia del último invierno. Viento helado y una campana grave.", "The story of the last winter continues. An icy wind and a deep bell."),
		[{"tipo": "ruido", "segundos": 1.5, "bajo": 500, "alto": 3500, "periodo": 1.6, "vol": 0.5}, {"tipo": "notas", "frecuencias": [n(50)], "paso": 0.1, "duracion": 1.2, "timbre": "campana", "ritmo": 2, "inicio": 0.3}]),
	# --- Crisis nuevas, por clases: cada clase suena distinto ---
	_s("crisis_plaga", 9201, 1.2, ("Crisis: plaga", "Crisis: plague"), ("Una plaga o una enfermedad amenaza. Zumbido áspero que vibra.", "A plague or sickness threatens. A rough, quivering buzz."),
		[{"tipo": "acorde", "frecuencias": [196, 199, 207], "segundos": 1.1, "timbre": "sierra", "ataque": 0.05, "caida": 0.3}, {"tipo": "salpicado", "cantidad": 14, "desde": 2500, "hasta": 4500, "duracion": 0.04, "timbre": "cuadrada", "ritmo": 30, "vol": 0.35}]),
	_s("crisis_clima", 9202, 1.5, ("Crisis: clima y elementos", "Crisis: weather and the elements"), ("El tiempo, el fuego o el mar se vuelven contra ti. Ráfaga de viento y un trueno sordo.", "Weather, fire or sea turn against you. A gust of wind and a dull thunder."),
		[{"tipo": "ruido", "segundos": 1.4, "bajo": 300, "alto": 2500, "periodo": 0.9, "vol": 0.7}, {"tipo": "barrido", "desde": 90, "hasta": 40, "segundos": 0.9, "timbre": "seno", "ritmo": 3, "inicio": 0.4}]),
	_s("crisis_economica", 9203, 1.1, ("Crisis: economía", "Crisis: economy"), ("Falta dinero, energía o materias. Monedas que caen escalera abajo.", "Money, energy or materials run short. Coins tumbling down a stair."),
		[{"tipo": "notas", "frecuencias": [n(84), n(81), n(77), n(74), n(70), n(67)], "paso": 0.1, "duracion": 0.14, "timbre": "cuadrada", "ritmo": 12, "vol": 0.6}, {"tipo": "barrido", "desde": 160, "hasta": 80, "segundos": 0.5, "timbre": "sierra", "vol": 0.4, "inicio": 0.6}]),
	_s("crisis_social", 9204, 1.3, ("Crisis: sociedad", "Crisis: society"), ("La gente se divide, protesta o se cansa. Rumor de multitud y tres golpes.", "People split, protest or grow weary. A crowd's murmur and three knocks."),
		[{"tipo": "ruido", "segundos": 1.2, "bajo": 250, "alto": 1800, "periodo": 0.5, "vol": 0.55}, {"tipo": "notas", "frecuencias": [110, 110, 110], "paso": 0.22, "duracion": 0.15, "timbre": "seno", "ritmo": 14, "inicio": 0.2}]),
	_s("crisis_orbital", 9205, 1.2, ("Crisis: órbita y colonias", "Crisis: orbit and colonies"), ("Algo falla lejos del suelo. Pitidos de alarma entre estática.", "Something fails far from the ground. Alarm pips through static."),
		[{"tipo": "notas", "frecuencias": [n(86), n(81), n(86), n(81)], "paso": 0.18, "duracion": 0.14, "timbre": "seno", "ritmo": 9}, {"tipo": "ruido", "segundos": 1.1, "bajo": 4000, "alto": 11000, "periodo": 0.25, "vol": 0.3}]),
	_s("crisis_cosmica", 9206, 1.8, ("Crisis: lo desconocido", "Crisis: the unknown"), ("Algo que no se entiende se acerca. Un tono muy grave que desciende sobre un coro frío.", "Something not understood draws near. A very deep falling tone over a cold choir."),
		[{"tipo": "barrido", "desde": 140, "hasta": 45, "segundos": 1.7, "timbre": "suave", "ritmo": 1.2}, {"tipo": "colchon", "frecuencias": [n(57), n(63), n(66)], "segundos": 1.7, "timbre": "seno", "vol": 0.5}]),
	_s("crisis_fin_de_era", 9207, 2.2, ("Crisis de fin de era", "End-of-era crisis"), ("Una amenaza capaz de cerrar una era. Tres golpes hondos y un acorde que no se resuelve.", "A threat able to close an era. Three deep strikes and a chord that never resolves."),
		[{"tipo": "notas", "frecuencias": [55, 55, 55], "paso": 0.4, "duracion": 0.5, "timbre": "seno", "ritmo": 5}, {"tipo": "acorde", "frecuencias": [n(45), n(51), n(54), n(58)], "segundos": 1.4, "timbre": "metal", "ataque": 0.3, "caida": 0.6, "inicio": 0.8, "vol": 0.8}]),
	# --- Megaestructuras, por escala ---
	_s("mega_planetaria", 9301, 1.3, ("Gran obra planetaria", "Great planetary work"), ("Avanza o termina una gran obra en tu mundo. Fanfarria corta de metal.", "A great work on your world advances or is finished. A short brass-like fanfare."),
		[{"tipo": "notas", "frecuencias": [n(55), n(62), n(67)], "paso": 0.18, "duracion": 0.5, "timbre": "metal", "ritmo": 4}, {"tipo": "acorde", "frecuencias": [n(55), n(62), n(67), n(71)], "segundos": 0.7, "timbre": "suave", "inicio": 0.55}]),
	_s("mega_estelar", 9302, 1.5, ("Gran obra entre las estrellas", "Great work among the stars"), ("Avanza o termina una obra a escala de sistemas. Fanfarria más alta, con campanas.", "A work on the scale of star systems advances or is finished. A higher fanfare with bells."),
		[{"tipo": "notas", "frecuencias": [n(62), n(69), n(74), n(81)], "paso": 0.16, "duracion": 0.5, "timbre": "metal", "ritmo": 4}, {"tipo": "notas", "frecuencias": [n(86), n(93)], "paso": 0.2, "duracion": 0.6, "timbre": "campana", "ritmo": 3, "inicio": 0.7}]),
	_s("mega_cosmica", 9303, 1.9, ("Gran obra cosmológica", "Great cosmological work"), ("Avanza o termina una obra a escala de galaxias. Acorde enorme que se abre despacio.", "A work on the scale of galaxies advances or is finished. A vast chord opening slowly."),
		[{"tipo": "colchon", "frecuencias": [n(38), n(50), n(57), n(62), n(66)], "segundos": 1.8, "timbre": "suave"}, {"tipo": "notas", "frecuencias": [n(74), n(81), n(86), n(93)], "paso": 0.22, "duracion": 0.7, "timbre": "campana", "ritmo": 2.5, "inicio": 0.5, "vol": 0.6}]),
	# --- Hallazgos y escenarios ---
	_s("hallazgo", 9401, 1.0, ("Hallazgo de Horizontes", "Horizons finding"), ("Has encontrado algo de la expansión. Dos notas de cristal y un eco.", "You have found something from the expansion. Two glassy notes and an echo."),
		[{"tipo": "notas", "frecuencias": [n(79), n(91)], "paso": 0.14, "duracion": 0.4, "timbre": "campana", "ritmo": 5}, {"tipo": "notas", "frecuencias": [n(91)], "paso": 0.1, "duracion": 0.3, "timbre": "seno", "ritmo": 6, "inicio": 0.55, "vol": 0.35}]),
	_s("escenario", 9402, 1.6, ("Empieza un escenario", "A scenario begins"), ("Empieza un escenario de Horizontes. Un telón que se abre: barrido suave y acorde.", "A Horizons scenario begins. A curtain opening: a soft sweep and a chord."),
		[{"tipo": "ruido", "segundos": 0.9, "bajo": 400, "alto": 5000, "ritmo": 2.5, "vol": 0.3}, {"tipo": "acorde", "frecuencias": [n(57), n(64), n(69), n(73)], "segundos": 1.1, "timbre": "suave", "ataque": 0.25, "caida": 0.5, "inicio": 0.4}]),
	# --- Ambientes de los hábitats nuevos (bucles) ---
	_s("amb_algas", 9501, 12.0, ("Ambiente: bosque de algas", "Ambience: kelp forest"), ("Agua que se mece entre algas y burbujas que suben.", "Water swaying through kelp and rising bubbles."),
		[{"tipo": "ruido", "segundos": 12, "bajo": 120, "alto": 800, "periodo": 5.0}, {"tipo": "salpicado", "cantidad": 26, "desde": 500, "hasta": 1500, "duracion": 0.12, "timbre": "seno", "ritmo": 16, "vol": 0.35}], "ambiente", True),
	_s("amb_manglar", 9502, 12.0, ("Ambiente: manglar", "Ambience: mangrove"), ("Agua quieta, gotas y pájaros lejanos.", "Still water, drips and distant birds."),
		[{"tipo": "ruido", "segundos": 12, "bajo": 200, "alto": 1200, "periodo": 7.0, "vol": 0.6}, {"tipo": "salpicado", "cantidad": 18, "desde": 2200, "hasta": 4200, "duracion": 0.14, "timbre": "seno", "ritmo": 12, "vol": 0.3},
			{"tipo": "salpicado", "cantidad": 14, "desde": 700, "hasta": 1300, "duracion": 0.08, "timbre": "suave", "ritmo": 22, "vol": 0.3}], "ambiente", True),
	_s("amb_sabana", 9503, 12.0, ("Ambiente: sabana", "Ambience: savannah"), ("Viento sobre la hierba alta e insectos al sol.", "Wind over tall grass and insects in the sun."),
		[{"tipo": "ruido", "segundos": 12, "bajo": 400, "alto": 2200, "periodo": 6.0, "vol": 0.7}, {"tipo": "salpicado", "cantidad": 60, "desde": 3500, "hasta": 5500, "duracion": 0.05, "timbre": "cuadrada", "ritmo": 28, "vol": 0.12}], "ambiente", True),
	_s("amb_taiga", 9504, 12.0, ("Ambiente: taiga", "Ambience: taiga"), ("Viento entre coníferas y crujidos de ramas heladas.", "Wind through conifers and the creak of frozen boughs."),
		[{"tipo": "ruido", "segundos": 12, "bajo": 150, "alto": 900, "periodo": 8.0}, {"tipo": "salpicado", "cantidad": 9, "desde": 180, "hasta": 420, "duracion": 0.1, "timbre": "sierra", "ritmo": 25, "vol": 0.3}], "ambiente", True),
	_s("amb_altiplano", 9505, 12.0, ("Ambiente: altiplano", "Ambience: high plateau"), ("Viento delgado y agudo en una llanura alta.", "A thin, sharp wind across a high plain."),
		[{"tipo": "ruido", "segundos": 12, "bajo": 900, "alto": 4000, "periodo": 7.0, "vol": 0.8}, {"tipo": "ruido", "segundos": 12, "bajo": 150, "alto": 500, "periodo": 11.0, "vol": 0.3}], "ambiente", True),
	_s("amb_geiseres", 9506, 12.0, ("Ambiente: campo de géiseres", "Ambience: geyser field"), ("Lodo que borbotea y vapor que silba.", "Bubbling mud and whistling steam."),
		[{"tipo": "ruido", "segundos": 12, "bajo": 80, "alto": 500, "periodo": 3.0, "vol": 0.7}, {"tipo": "salpicado", "cantidad": 40, "desde": 120, "hasta": 380, "duracion": 0.16, "timbre": "seno", "ritmo": 14, "vol": 0.45},
			{"tipo": "ruido", "segundos": 12, "bajo": 3500, "alto": 9000, "periodo": 4.0, "vol": 0.18}], "ambiente", True),
	_s("amb_nubes", 9507, 12.0, ("Ambiente: mar de nubes", "Ambience: sea of clouds"), ("Aire amplio y lento, con un coro suave de fondo.", "Wide, slow air with a soft choir beneath."),
		[{"tipo": "colchon", "frecuencias": [n(57), n(64), n(69)], "segundos": 12, "timbre": "seno", "vol": 0.5}, {"tipo": "ruido", "segundos": 12, "bajo": 300, "alto": 1500, "periodo": 9.0, "vol": 0.5}], "ambiente", True),
	_s("amb_cristal", 9508, 12.0, ("Ambiente: cavernas de cristal", "Ambience: crystal caverns"), ("Silencio de roca con tintineos de cristal y un zumbido cálido.", "Rock-bound silence with crystal chimes and a warm hum."),
		[{"tipo": "colchon", "frecuencias": [n(45), n(52)], "segundos": 12, "timbre": "campana", "vol": 0.4}, {"tipo": "salpicado", "cantidad": 22, "desde": 1800, "hasta": 4800, "duracion": 0.5, "timbre": "campana", "ritmo": 5, "vol": 0.3}], "ambiente", True),
]

# Qué sonido lleva cada cosa del mod.
SONIDO_DE_CADENA = {"c1": "hz_cadena_sal", "c2": "hz_cadena_cronistas", "c3": "hz_cadena_aguas", "c4": "hz_cadena_mar", "c5": "hz_cadena_tierra", "c6": "hz_cadena_maquinas",
	"c7": "hz_cadena_senal", "c8": "hz_cadena_casa", "c9": "hz_cadena_ausentes", "c10": "hz_cadena_teatro", "c11": "hz_cadena_grano", "c12": "hz_cadena_invierno"}
CLASE_DE_CRISIS = {
	"plaga": ("plaga_de_langosta", "plaga_de_ratas", "colera", "tizon_de_cupula", "mal_del_sueno_largo", "xenoplaga"),
	"clima": ("invierno_largo", "fuego_en_el_campamento", "marea_negra", "tormenta_geomagnetica"),
	"economica": ("crisis_de_la_moneda", "burbuja_ferroviaria", "hambre_de_carbon", "crisis_energetica", "huelga_de_cargadores", "hambruna_de_materia"),
	"social": ("piratas", "cisma", "desinformacion", "deriva_de_las_colonias", "cisma_de_los_sectores", "hastio", "fractura_de_la_comunion"),
	"orbital": ("motin_orbital", "caida_de_la_red_orbital", "silencio_de_las_balizas"),
	"cosmica": ("gran_silencio", "extraneza"),
	"fin_de_era": ("enjambre_desbocado", "marea_oscura", "invierno_de_las_estrellas"),
}
SONIDO_DE_HABITAT = {"bosque_de_algas": "hz_amb_algas", "manglar": "hz_amb_manglar", "sabana": "hz_amb_sabana", "taiga": "hz_amb_taiga", "altiplano": "hz_amb_altiplano",
	"campo_de_geiseres": "hz_amb_geiseres", "mar_de_nubes": "hz_amb_nubes", "cavernas_de_cristal": "hz_amb_cristal"}
# Las megaestructuras, por la era en que se abren.
SONIDO_DE_MEGA_POR_ERA = {"industrial": "hz_mega_planetaria", "contemporanea": "hz_mega_planetaria", "orbital": "hz_mega_planetaria", "interplanetaria": "hz_mega_planetaria",
	"interestelar": "hz_mega_estelar", "galactica": "hz_mega_estelar", "intergalactica": "hz_mega_cosmica", "trascendencia": "hz_mega_cosmica"}
MUSICA_DE_CRISIS_FIN_DE_ERA = "hz_fin_de_era"
MUSICA_DE_ESCENARIO = {
	"mundo_moribundo": "hz_mundo_herido", "el_ultimo_invierno": "hz_mundo_herido",
	"fuera_del_oceano": "hz_mares", "el_arrecife_que_piensa": "hz_mares",
	"hijos_de_las_nubes": "hz_cielos", "jardineros_de_mundos": "hz_cielos",
	"bajo_la_roca": "hz_profundidades", "herederos_de_metal": "hz_profundidades",
	"la_ruta_de_la_sal": "hz_caminos", "la_colonia_olvidada_de_horizontes": "hz_caminos", "sin_atajos": "hz_caminos",
	"la_federacion_pacifica": "hz_concordia", "imperio_en_decadencia": "hz_concordia",
}

# Estilos de los momentos musicales propios (mismos campos que los del juego) y cuántas pistas de cada uno.
MUSICA: dict[str, dict[str, Any]] = {
	"hz_mundo_herido": {"bpm": 56, "escala": "menor", "raiz": 45, "progresion": [0, 5, 3, 4], "capas": {"zumbido": 0.5, "colchon": 0.9, "melodia": 0.45, "campanas": 0.25}, "percusion": "latido",
		"timbre_melodia": "caramillo", "timbre_arpegio": "laud", "segundos": 84, "densidad": 0.4, "eco": 0.5, "pistas": 1},
	"hz_mares": {"bpm": 70, "escala": "pentatonica", "raiz": 50, "progresion": [0, 3, 2, 1], "capas": {"colchon": 0.8, "arpegio": 0.5, "melodia": 0.45, "bajo": 0.4, "campanas": 0.3}, "percusion": "ligera",
		"timbre_melodia": "flauta", "timbre_arpegio": "marimba", "segundos": 82, "pistas": 1},
	"hz_cielos": {"bpm": 64, "escala": "lidia", "raiz": 55, "progresion": [0, 1, 4, 3], "capas": {"colchon": 1.0, "arpegio": 0.4, "melodia": 0.4, "campanas": 0.45}, "percusion": "ninguna",
		"timbre_melodia": "flauta", "timbre_arpegio": "campana", "segundos": 86, "densidad": 0.45, "eco": 0.5, "pistas": 1},
	"hz_profundidades": {"bpm": 78, "escala": "frigia", "raiz": 41, "progresion": [0, 1, 3, 0], "capas": {"zumbido": 0.7, "colchon": 0.6, "arpegio": 0.45, "bajo": 0.7, "melodia": 0.35}, "percusion": "maquinas",
		"timbre_melodia": "metal", "timbre_arpegio": "pulso", "segundos": 80, "pistas": 1},
	"hz_caminos": {"bpm": 84, "escala": "dorica", "raiz": 48, "progresion": [0, 3, 6, 4], "capas": {"colchon": 0.5, "arpegio": 0.55, "melodia": 0.6, "bajo": 0.55}, "percusion": "tribal",
		"timbre_melodia": "caramillo", "timbre_arpegio": "laud", "segundos": 82, "pistas": 1},
	"hz_concordia": {"bpm": 72, "escala": "mixolidia", "raiz": 50, "progresion": [0, 6, 3, 4], "capas": {"colchon": 0.9, "arpegio": 0.45, "melodia": 0.5, "bajo": 0.55, "campanas": 0.3}, "percusion": "solemne",
		"timbre_melodia": "metal", "timbre_arpegio": "campana", "segundos": 88, "pistas": 1},
	"hz_fin_de_era": {"bpm": 96, "escala": "armonica", "raiz": 41, "progresion": [0, 1, 5, 0], "capas": {"zumbido": 0.8, "colchon": 0.5, "arpegio": 0.55, "bajo": 0.8, "melodia": 0.35}, "percusion": "tension",
		"timbre_melodia": "metal", "timbre_arpegio": "pulso", "segundos": 76, "densidad": 0.45, "pistas": 2},
}

# Papel de voz nuevo, como ejemplo: el mod lo define y lo asigna a una voz que el juego ya tiene.
PAPEL_NUEVO = {"id": "hz_caminante", "voz": "diplomatico", "nombre": ("La caminante", "The wayfarer")}


def _b(clave: str) -> dict[str, Any]:
	"""Hito: se ha dado ya ese paso de una cadena (bandera que deja el suceso)."""
	return {"condicion": [{"tipo": "bandera", "clave": "hz_" + clave}]}


def _m(ident: str) -> dict[str, Any]:
	"""Hito: megaestructura terminada."""
	return {"condicion": [{"tipo": "megaestructura", "tipos": ["hz_" + ident], "valor": 1}]}


def _t(ident: str) -> dict[str, Any]:
	"""Hito: tecnología conocida."""
	return {"condicion": [{"tipo": "tec", "tec": "hz_" + ident, "estado": "conocida"}]}


def _f(recurso: str) -> dict[str, Any]:
	"""Hito: se produce por primera vez un recurso del mod."""
	return {"condicion": [{"tipo": "flujo_min", "recurso": "hz_" + recurso, "valor": 0.01}]}


# (id, voz, grupo, prioridad, hito, (español, inglés))
NARRACION: list[tuple[str, str, str, int, dict[str, Any], tuple[str, str]]] = [
	("bienvenida", "narrador", "historia", 9, {"condicion": []}, ("Juegas con Horizontes. Hay más oficios, más leyes, más mundos y más historias que antes. Algunas tardarán eras enteras en contarse.", "You are playing with Horizons. There are more trades, more laws, more worlds and more stories than before. Some will take whole eras to tell.")),
	("que_trae", "tutorial", "tutorial", 7, {"condicion": [{"tipo": "turno_min", "valor": 3}]}, ("Horizontes añade recursos como la sal, el vidrio o el papel, con sus propios edificios. Búscalos en la lista de construcción y en el árbol de tecnologías: sus nombres te sonarán nuevos.", "Horizons adds resources such as salt, glass and paper, with buildings of their own. Look for them in the building list and the technology tree: their names will sound new.")),
	("sus_historias", "tutorial", "tutorial", 6, {"condicion": [{"tipo": "turno_min", "valor": 12}]}, ("Las historias largas de Horizontes avanzan con tus decisiones. Cada una tiene su propio sonido: cuando lo oigas, sabrás cuál continúa.", "The long stories of Horizons move forward with your decisions. Each has its own sound: when you hear it, you will know which one goes on.")),
	# --- Apertura y cierre de las doce cadenas ---
	("c1_abre", "hz_caminante", "historia", 6, _b("c1_1"), ("Todo camino largo empieza por algo pequeño. Este empieza por una piedra blanca que sabe a mar.", "Every long road starts with something small. This one starts with a white stone that tastes of the sea.")),
	("c1_cierra", "hz_caminante", "historia", 7, _b("c1_7"), ("De un puñado de sal a caravanas que no vuelven a casa en tres generaciones. El camino ya no lleva a ningún sitio: el camino es el sitio.", "From a handful of salt to caravans that have not been home in three generations. The road no longer leads anywhere: the road is the place.")),
	("c2_abre", "cronista", "historia", 6, _b("c2_1"), ("Alguien ha querido que no se le olvide. Ahí empieza mi oficio, aunque todavía no tenga nombre.", "Someone wanted not to be forgotten. There my craft begins, though it has no name yet.")),
	("c2_cierra", "cronista", "historia", 7, _b("c2_7"), ("Un pueblo es lo que decide recordar. Vosotros habéis decidido mucho, y no siempre lo cómodo. Queda escrito.", "A people is what it chooses to remember. You have chosen much, and not always what was comfortable. It stands written.")),
	("c3_abre", "cientifico", "consejero", 6, _b("c3_1"), ("El agua enferma antes que la gente. Conviene mirarla ahora, cuando todavía avisa.", "Water falls ill before people do. It is worth watching now, while it still warns.")),
	("c3_cierra", "cientifico", "consejero", 7, _b("c3_7"), ("Empezó con un pozo que olía raro. Lo que hemos aprendido desde entonces cabe en una frase: cuidar el agua es cuidar a todos.", "It began with a well that smelled wrong. What we have learned since fits in one sentence: to care for the water is to care for everyone.")),
	("c4_abre", "narrador", "historia", 6, _b("c4_1"), ("Hay quien mira el mar y ve un límite. Otros miran y ven una casa. De estos segundos va esta historia.", "Some look at the sea and see a border. Others look and see a home. This story is about the second kind.")),
	("c4_cierra", "narrador", "historia", 7, _b("c4_7"), ("Los hijos del mar ya no necesitan orilla. Lo que empezó como oficio de pescadores es ahora otra manera de ser pueblo.", "The children of the sea no longer need a shore. What began as a fishers' trade is now another way of being a people.")),
	("c5_abre", "cronista", "historia", 6, _b("c5_1"), ("La tierra da sin pedir cuentas, pero las lleva. Hoy ha quedado apuntada la primera.", "The land gives without asking for accounts, yet it keeps them. Today the first one was entered.")),
	("c5_cierra", "cronista", "historia", 7, _b("c5_7"), ("La deuda con la tierra no se paga nunca del todo. Se paga cada año, como quien riega. Habéis aprendido a hacerlo.", "The debt to the land is never fully paid. It is paid every year, like watering. You have learned how.")),
	("c6_abre", "cientifico", "consejero", 6, _b("c6_1"), ("Una máquina ha hecho algo que nadie le pidió. Puede ser un error. Puede ser el principio de una conversación.", "A machine has done something no one asked of it. It may be an error. It may be the start of a conversation.")),
	("c6_cierra", "cientifico", "consejero", 7, _b("c6_7"), ("Durante mucho tiempo hablamos nosotros y ellas obedecían. Ahora hablamos todos. Era lo difícil, y está hecho.", "For a long time we spoke and they obeyed. Now we all speak. That was the hard part, and it is done.")),
	("c7_abre", "cientifico", "consejero", 7, _b("c7_1"), ("Un patrón que se repite no es ruido. Alguien, o algo, quiere que lo encuentren.", "A pattern that repeats is not noise. Someone, or something, wants to be found.")),
	("c7_cierra", "cientifico", "consejero", 8, _b("c7_7"), ("Sabemos ya de dónde venía la señal y por qué. La respuesta no nos ha hecho más pequeños. Nos ha hecho vecinos.", "We now know where the signal came from, and why. The answer has not made us smaller. It has made us neighbors.")),
	("c8_abre", "diplomatico", "consejero", 6, _b("c8_1"), ("Cuando en una casa se deja de discutir en voz alta, no es que haya paz. Es que se discute en otra parte.", "When a house stops arguing out loud, it is not peace. The argument has only moved elsewhere.")),
	("c8_cierra", "diplomatico", "consejero", 7, _b("c8_7"), ("La casa sigue en pie. No porque todos piensen igual, sino porque han decidido seguir viviendo bajo el mismo techo.", "The house still stands. Not because all think alike, but because they have chosen to go on living under one roof.")),
	("c9_abre", "hz_caminante", "historia", 6, _b("c9_1"), ("Se van. No huyen de nada: van hacia algo que aún no saben nombrar. Conviene despedirlos bien.", "They are leaving. They flee nothing: they go towards something they cannot yet name. It is worth seeing them off well.")),
	("c9_cierra", "hz_caminante", "historia", 8, _b("c9_7"), ("Creíamos que los habíamos perdido. Ellos creían que los habíamos olvidado. Las dos cosas eran casi verdad, y ninguna lo es ya.", "We thought we had lost them. They thought we had forgotten them. Both were nearly true, and neither is any more.")),
	("c10_abre", "narrador", "historia", 6, _b("c10_1"), ("Alguien se ha subido a una piedra para contar una historia a los demás. No lo sabe, pero acaba de inventar el mundo entero.", "Someone has climbed on a stone to tell the others a story. They do not know it, but they have just invented the whole world.")),
	("c10_cierra", "narrador", "historia", 7, _b("c10_7"), ("El gran teatro no cierra nunca. Cambian el escenario, el público y hasta las estrellas del fondo. La función sigue.", "The great theater never closes. The stage changes, and the audience, and even the stars behind. The play goes on.")),
	("c11_abre", "militar", "consejero", 6, _b("c11_1"), ("Quien guarda el grano manda sobre quien lleva la espada. Conviene recordarlo antes de repartir ninguno de los dos.", "Whoever keeps the grain commands whoever carries the sword. It is worth remembering before handing out either.")),
	("c11_cierra", "militar", "consejero", 7, _b("c11_7"), ("Habéis decidido muchas veces entre el grano y la espada. La cuenta final no la hago yo. La hacen los que comen.", "You have chosen many times between grain and sword. The final reckoning is not mine. It belongs to those who eat.")),
	("c12_abre", "cronista", "historia", 7, _b("c12_1"), ("En los archivos más viejos hay noticia de otro invierno. Lo que se hizo entonces puede volver a hacerse.", "The oldest archives tell of another winter. What was done then can be done again.")),
	("c12_cierra", "cronista", "historia", 8, _b("c12_7"), ("El invierno ha pasado. No porque el frío fuera pequeño, sino porque nadie se quedó fuera. Que conste así.", "The winter has passed. Not because the cold was slight, but because no one was left outside. Let it be recorded so.")),
	# --- Crisis de fin de era y clases de crisis ---
	("fin_enjambre", "cientifico", "consejero", 9, {"crisis": ["hz_enjambre_desbocado"]}, ("Las máquinas que se copian a sí mismas han dejado de obedecer. No son malvadas: son muchas, y tienen hambre de materia. Hay que cortarles el paso, no la existencia.", "The self-copying machines have stopped obeying. They are not evil: they are many, and hungry for matter. We must cut off their path, not their existence.")),
	("fin_marea", "narrador", "historia", 9, {"crisis": ["hz_marea_oscura"]}, ("Las estrellas del borde se apagan una tras otra, y no por viejas. Algo avanza entre ellas. Lo que construyáis ahora decidirá qué queda encendido.", "The stars at the rim go out one after another, and not from age. Something moves among them. What you build now will decide what stays alight.")),
	("fin_invierno", "cronista", "historia", 9, {"crisis": ["hz_invierno_de_las_estrellas"]}, ("Llega el invierno de las estrellas. No hay enemigo a quien culpar ni puerta que cerrar. Solo queda repartir bien el calor que hay.", "The winter of the stars is here. There is no enemy to blame and no door to shut. All that is left is to share well the warmth there is.")),
	("clase_plaga", "cientifico", "consejero", 6, {"crisis": ["hz_plaga_de_langosta", "hz_plaga_de_ratas", "hz_colera", "hz_tizon_de_cupula", "hz_mal_del_sueno_largo", "hz_xenoplaga"]}, ("Una plaga no se vence con valor. Se vence con limpieza, con reservas y con tiempo. Mira qué respuestas tienes antes de que apriete.", "A plague is not beaten with courage. It is beaten with cleanliness, with reserves and with time. See what responses you have before it bites.")),
	("clase_economica", "diplomatico", "consejero", 6, {"crisis": ["hz_crisis_de_la_moneda", "hz_burbuja_ferroviaria", "hz_hambre_de_carbon", "hz_crisis_energetica", "hz_huelga_de_cargadores", "hz_hambruna_de_materia"]}, ("Cuando falta algo que todos daban por seguro, el miedo corre más que la escasez. Una respuesta clara vale más que una rica.", "When something everyone took for granted runs short, fear travels faster than scarcity. A clear response is worth more than a costly one.")),
	("clase_social", "diplomatico", "consejero", 6, {"crisis": ["hz_cisma", "hz_desinformacion", "hz_deriva_de_las_colonias", "hz_cisma_de_los_sectores", "hz_hastio", "hz_fractura_de_la_comunion"]}, ("Esto no lo arregla un ejército ni una cosecha. Es una grieta entre gente que antes se entendía. Escucha antes de decidir.", "Neither an army nor a harvest will mend this. It is a crack between people who once understood each other. Listen before you decide.")),
	("clase_piratas", "militar", "consejero", 6, {"crisis": ["hz_piratas"]}, ("Piratas. Viven de las rutas que otros abren. Se les puede perseguir, pagar o dar otro oficio; lo tercero suele salir más barato.", "Pirates. They live off the routes others open. They can be hunted, paid off or given another trade; the third is usually cheapest.")),
	("clase_orbital", "cientifico", "consejero", 6, {"crisis": ["hz_motin_orbital", "hz_caida_de_la_red_orbital", "hz_silencio_de_las_balizas"]}, ("Lejos del suelo todo depende de todo. Un fallo pequeño allá arriba se vuelve grande deprisa. Revisa suministros y rutas.", "Far from the ground everything depends on everything. A small failure up there grows large quickly. Check supplies and routes.")),
	("clase_cosmica", "narrador", "historia", 7, {"crisis": ["hz_gran_silencio", "hz_extraneza"]}, ("Hay cosas para las que todavía no tenéis palabra. Eso no las hace hostiles. Las hace nuevas.", "There are things for which you have no word yet. That does not make them hostile. It makes them new.")),
	("clase_clima", "cronista", "historia", 6, {"crisis": ["hz_invierno_largo", "hz_fuego_en_el_campamento", "hz_marea_negra", "hz_tormenta_geomagnetica"]}, ("No es la primera vez que el mundo se pone en contra. Las otras veces se salió adelante guardando, repartiendo y esperando.", "It is not the first time the world has turned against you. The other times you came through by storing, sharing and waiting.")),
	# --- Caminos alternativos de tecnología ---
	("camino_viajero", "hz_caminante", "historia", 6, _t("tradicion_viajera"), ("Habéis elegido el camino. Vuestra casa será lo que llevéis encima y lo que sepáis contar al llegar.", "You have chosen the road. Your home will be what you carry and what you can tell on arrival.")),
	("camino_arraigado", "cronista", "historia", 6, _t("tradicion_arraigada"), ("Habéis elegido la raíz. Conoceréis cada piedra de vuestra tierra, y ella os conocerá a vosotros.", "You have chosen the root. You will know every stone of your land, and it will know you.")),
	("camino_herencia", "cientifico", "consejero", 7, _t("herencia_biologica"), ("Habéis decidido seguir siendo de carne, con todo lo que eso cuesta y todo lo que eso da. Es un camino tan largo como cualquier otro.", "You have decided to remain flesh, with all it costs and all it gives. It is a road as long as any other.")),
	("camino_comunion", "cientifico", "consejero", 7, _t("comunion_de_mentes"), ("Habéis decidido pensar juntos. Nadie volverá a estar solo del todo, ni a callar del todo. Tiene su precio y su consuelo.", "You have decided to think together. No one will be wholly alone again, nor wholly silent. It has its price and its comfort.")),
	# --- Recursos nuevos, la primera vez que se producen ---
	("recurso_sal", "tutorial", "tutorial", 5, _f("sal"), ("Ya tienes sal. Conserva la comida y abre comercio; mira qué edificios la piden.", "You now have salt. It preserves food and opens trade; see which buildings ask for it.")),
	("recurso_vidrio", "tutorial", "tutorial", 5, _f("vidrio"), ("Ya produces vidrio. Lo usan talleres, laboratorios y, más adelante, todo lo que tenga que ver con la luz.", "You now make glass. Workshops and laboratories use it and, later, everything to do with light.")),
	("recurso_papel", "tutorial", "tutorial", 5, _f("papel"), ("Ya produces papel. Con él, lo que se sabe deja de depender de la memoria de unos pocos.", "You now make paper. With it, what is known stops depending on the memory of a few.")),
	("recurso_caucho", "tutorial", "tutorial", 5, _f("caucho"), ("Ya produces caucho. La industria que viene lo va a pedir por todas partes.", "You now make rubber. The industry to come will ask for it everywhere.")),
	("recurso_superconductores", "cientifico", "consejero", 5, _f("superconductores"), ("Primeros superconductores. La energía empieza a moverse sin perderse por el camino.", "The first superconductors. Energy begins to travel without being lost on the way.")),
	("recurso_degenerada", "cientifico", "consejero", 6, _f("materia_degenerada"), ("Materia degenerada en cantidad útil. Con esto se construyen cosas que una estrella no puede romper.", "Degenerate matter in useful amounts. With this, things are built that a star cannot break.")),
	# --- Megaestructuras terminadas ---
	("mega_tunel", "cientifico", "consejero", 6, _m("tunel_bajo_el_mar"), ("El túnel bajo el mar está abierto. Dos orillas que se miraban de lejos son ahora la misma calle.", "The tunnel under the sea is open. Two shores that watched each other from afar are now one street.")),
	("mega_barrera", "cientifico", "consejero", 6, _m("barrera_de_mareas"), ("La gran barrera aguanta su primera marea viva. El mar sigue ahí, pero ahora llama antes de entrar.", "The great barrier holds against its first spring tide. The sea is still there, but now it knocks before coming in.")),
	("mega_observatorios", "cientifico", "consejero", 6, _m("anillo_de_observatorios"), ("El anillo de observatorios mira ya como un solo ojo del tamaño del mundo.", "The ring of observatories now sees as a single eye the size of the world.")),
	("mega_muelle", "cientifico", "consejero", 6, _m("gran_muelle_orbital"), ("El gran muelle orbital recibe su primera nave. Subir al cielo empieza a parecerse a ir al puerto.", "The great orbital dock receives its first ship. Going up to the sky begins to feel like going to the harbor.")),
	("mega_escudo", "cientifico", "consejero", 7, _m("escudo_magnetico"), ("El escudo magnético está encendido. Las tormentas del sol pasan de largo, y abajo nadie nota nada. Esa es la victoria.", "The magnetic shield is on. The sun's storms pass by, and below no one notices anything. That is the victory.")),
	("mega_nubes", "narrador", "historia", 6, _m("ciudad_de_las_nubes"), ("Hay una ciudad donde antes solo había cielo. Sus niños creerán que el suelo es una leyenda.", "There is a city where there was only sky. Its children will think the ground a legend.")),
	("mega_catapultas", "cientifico", "consejero", 6, _m("red_de_catapultas"), ("La red de catapultas lanza su primera carga sin quemar una gota de combustible.", "The catapult network throws its first cargo without burning a drop of fuel.")),
	("mega_arca_vida", "narrador", "historia", 7, _m("arca_de_la_vida"), ("El arca de la vida está sellada. Pase lo que pase aquí, lo que este mundo tardó eras en inventar no se perderá.", "The ark of life is sealed. Whatever happens here, what this world took eras to invent will not be lost.")),
	("mega_faro", "narrador", "historia", 7, _m("faro_interestelar"), ("El faro interestelar se enciende. Quien mire hacia aquí desde otra estrella sabrá que hay alguien en casa.", "The interstellar beacon is lit. Whoever looks this way from another star will know someone is home.")),
	("mega_puerto", "hz_caminante", "historia", 7, _m("puerto_de_las_estrellas"), ("El puerto de las estrellas abre sus muelles. Ningún viaje volverá a empezar desde cero.", "The port of the stars opens its docks. No voyage will ever start from nothing again.")),
	("mega_biblioteca", "cronista", "historia", 7, _m("mundo_biblioteca"), ("Un mundo entero dedicado a guardar lo que se sabe. Nunca había tenido una estantería tan grande.", "A whole world given over to keeping what is known. I have never had so large a shelf.")),
	("mega_cinturon", "narrador", "historia", 6, _m("cinturon_de_habitats"), ("El cinturón de hábitats está completo: un collar de luces alrededor de la estrella, y gente en cada cuenta.", "The belt of habitats is complete: a necklace of lights around the star, and people in every bead.")),
	("mega_telar", "cientifico", "consejero", 8, _m("telar_de_gravedad"), ("El telar de gravedad funciona. Esto ya no es ciencia segura, es ciencia valiente. Vigiladlo de cerca.", "The gravity loom works. This is no longer safe science; it is brave science. Watch it closely.")),
	("mega_jardin", "narrador", "historia", 8, _m("jardin_de_soles"), ("Habéis plantado soles como quien planta árboles. Darán sombra a gente que aún no ha nacido.", "You have planted suns as others plant trees. They will give shade to people not yet born.")),
	("mega_arca_memoria", "cronista", "historia", 8, _m("arca_de_la_memoria"), ("El arca de la memoria guarda ya la voz de cada pueblo que habéis conocido, también la de los que ya no están.", "The ark of memory now holds the voice of every people you have known, including those who are gone.")),
	("mega_fragua", "cientifico", "consejero", 8, _m("fragua_de_mundos"), ("La fragua de mundos entrega su primer planeta. Elegid bien para quién es.", "The world forge delivers its first planet. Choose well whom it is for.")),
	("mega_puente", "hz_caminante", "historia", 9, _m("puente_entre_galaxias"), ("El puente entre galaxias está tendido. El vacío más grande que existe tiene ahora un camino.", "The bridge between galaxies is laid. The greatest emptiness there is now has a road.")),
	("mega_linterna", "narrador", "historia", 8, _m("linterna_de_cuasar"), ("La linterna de cuásar alumbra. Se verá cuando vuestra galaxia sea un recuerdo.", "The quasar lantern shines. It will be seen when your galaxy is a memory.")),
	("mega_cumulo", "cronista", "historia", 8, _m("biblioteca_del_cumulo"), ("La biblioteca del cúmulo abre. Ya no cabe en una vida leer ni el índice. Mejor así.", "The cluster library opens. A lifetime is no longer enough to read even the index. Better that way.")),
	("mega_cuna", "narrador", "historia", 9, _m("cuna_de_universos"), ("La cuna de universos ha dado su primer fruto. En algún lugar que no podéis visitar, algo empieza. Lo empezasteis vosotros.", "The cradle of universes has borne its first fruit. Somewhere you cannot visit, something begins. You began it.")),
	("mega_reloj", "narrador", "historia", 9, _m("reloj_de_la_eternidad"), ("El reloj de la eternidad da su primer golpe. El siguiente lo oirá quien venga muy, muy detrás.", "The clock of eternity strikes once. The next stroke will be heard by whoever comes very, very far behind.")),
	("mega_memorial", "cronista", "historia", 9, _m("memorial_de_los_que_fueron"), ("El memorial está terminado. Lleva el nombre de cada linaje, cada pueblo y cada mundo que no llegó hasta aquí. Llegáis también por ellos.", "The memorial is finished. It bears the name of every lineage, every people and every world that did not reach this far. You arrive for them too.")),
]
