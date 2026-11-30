"""Rasgos, hábitats y especies de Horizontes.

**Rasgos**: ``(id, grupo, etapa, nivel máximo, coste de variación, coste de energía, (nombre),
(descripción), efectos, requiere, incompatible, requiere_alguna)``. Los efectos usan las mismas
claves que los rasgos del juego (``tol_frio``, ``movilidad``, ``soc_investigacion``...): cada
ventaja lleva su coste de energía, que es la compensación.

**Hábitats**: ``(id, medio, condición, terreno, temperatura, luz, química, humedad, nutrientes,
capacidad, estabilidad, escudo, (nombre), (descripción), yacimientos)``.

**Especies**: ``(id, medio, tipo, (nombre), (descripción), rasgos)`` para los inicios avanzados.
"""

from __future__ import annotations

RASGOS = [
	# Etapa 0: química prebiótica y primeras células
	("catalisis_mineral", "metabolismo", 0, 2, 4, 0.03, ("Catálisis mineral", "Mineral catalysis"), ("Usar la superficie de los minerales como taller químico. Rinde donde hay roca reactiva.", "Using mineral surfaces as a chemical workshop. It pays where the rock is reactive."), {"energia_quimica": 0.15, "eficiencia": 0.05}, {"membrana": 1}, [], []),
	("hipertermofilia", "tolerancia", 0, 2, 6, 0.05, ("Hipertermofilia", "Hyperthermophily"), ("Proteínas que no se deshacen ni en agua hirviendo. A cambio, el frío paraliza.", "Proteins that hold together even in boiling water. In exchange, cold paralyses."), {"tol_calor": 0.3, "energia_calor": 0.1, "tol_frio": -0.1}, {"termofilia": 1}, ["psicrofilia"], []),
	("anticongelantes", "tolerancia", 0, 2, 6, 0.05, ("Anticongelantes", "Antifreeze compounds"), ("Moléculas que impiden que el hielo rompa la célula.", "Molecules that keep ice from tearing the cell."), {"tol_frio": 0.3}, {"psicrofilia": 1}, ["termofilia"], []),
	# Etapa 1: células complejas
	("capsula", "defensa", 1, 2, 6, 0.04, ("Cápsula protectora", "Protective capsule"), ("Una capa viscosa que retiene agua y despista a los depredadores.", "A slimy coat that holds water and fools predators."), {"defensa": 0.2, "tol_sequia": 0.1}, {"pared_celular": 1}, [], []),
	("percepcion_de_quorum", "social", 1, 2, 7, 0.03, ("Percepción de quórum", "Quorum sensing"), ("Contar cuántos somos antes de actuar todos a una.", "Counting how many we are before acting as one."), {"socialidad": 0.1, "comunicacion": 0.1}, {"biopelicula": 1}, [], []),
	("magnetotaxis", "sentidos", 1, 1, 6, 0.02, ("Magnetotaxis", "Magnetotaxis"), ("Una brújula interna para no perder la profundidad adecuada.", "An inner compass for keeping to the right depth."), {"sentidos": 0.15, "dispersion": 0.1}, {"flagelo": 1}, [], []),
	("halofilia", "tolerancia", 1, 2, 6, 0.04, ("Halofilia", "Halophily"), ("Prosperar en salmuera donde casi nada vive.", "Thriving in brine where almost nothing lives."), {"tol_sequia": 0.2, "tol_toxinas": 0.1}, {"osmorregulacion": 1}, [], []),
	("reparacion_del_adn", "genetica", 1, 2, 8, 0.05, ("Reparación del material genético", "Genetic repair"), ("Corregir los daños cuesta energía, pero permite vivir bajo la radiación.", "Fixing damage costs energy but allows life under radiation."), {"fidelidad": 0.2, "tol_radiacion": 0.2, "mutacion": -0.03}, {"fidelidad_copia": 1}, [], []),
	# Etapa 2: núcleo y simbiosis
	("simbiosis_obligada", "metabolismo", 2, 2, 10, 0.03, ("Simbiosis obligada", "Obligate symbiosis"), ("Dos vidas que ya no saben vivir separadas: más eficientes y más frágiles.", "Two lives that no longer know how to live apart: more efficient, more fragile."), {"simbiosis": 0.3, "eficiencia": 0.1, "dispersion": -0.05}, {"endosimbiosis": 1}, [], []),
	("ciclo_alternante", "genetica", 2, 1, 9, 0.04, ("Ciclo de vida alternante", "Alternating life cycle"), ("Una generación se queda y la siguiente viaja.", "One generation stays and the next travels."), {"replicacion": 0.1, "dispersion": 0.15}, {"reproduccion_sexual": 1}, [], []),
	# Etapa 3: cuerpos
	("bolsas_de_gas", "movimiento", 3, 3, 10, 0.05, ("Bolsas de gas", "Gas bladders"), ("Flotar en el aire como otros flotan en el agua. Imposible con un cuerpo pesado.", "Floating in air as others float in water. Impossible with a heavy body."), {"medio_aereo": 0.4, "movilidad": 0.1, "defensa": -0.1}, {"vejiga_flotacion": 1}, ["armadura", "gigantismo"], []),
	("piel_fotosintetica", "metabolismo", 3, 2, 10, 0.02, ("Piel fotosintética", "Photosynthetic skin"), ("Alimentarse del sol a través de la piel. Obliga a una vida tranquila.", "Feeding on sunlight through the skin. It forces a quiet life."), {"energia_luz": 0.2, "nutrientes_propios": 0.1, "movilidad": -0.1}, {"tejidos": 1, "fotosintesis": 1}, ["carnivoria"], []),
	("excavacion", "movimiento", 3, 2, 8, 0.05, ("Excavación", "Burrowing"), ("Garras y músculos para hacer de la roca un refugio.", "Claws and muscle to make a shelter of the rock."), {"medio_subterraneo": 0.4, "defensa": 0.1}, {"musculatura": 1}, [], []),
	("organos_electricos", "defensa", 3, 2, 9, 0.07, ("Órganos eléctricos", "Electric organs"), ("Una descarga que aturde a la presa y al enemigo. Gasta mucho.", "A shock that stuns prey and foe alike. It burns a lot."), {"defensa": 0.2, "depredacion": 0.2}, {"electrorrecepcion": 1}, [], []),
	("vision_termica", "sentidos", 3, 2, 8, 0.04, ("Visión térmica", "Thermal vision"), ("Ver el calor de los cuerpos en la oscuridad total.", "Seeing the warmth of bodies in total darkness."), {"sentidos": 0.3, "depredacion": 0.1}, {"vision": 1}, [], []),
	("propulsion_a_chorro", "movimiento", 3, 2, 8, 0.06, ("Propulsión a chorro", "Jet propulsion"), ("Expulsar agua con fuerza para huir o atacar.", "Squirting water hard to flee or to strike."), {"movilidad": 0.3, "medio_acuatico": 0.2}, {"tentaculos": 1}, [], []),
	("caparazon_mineral", "defensa", 3, 2, 10, 0.04, ("Caparazón mineral", "Mineral shell"), ("Una concha gruesa que aguanta la presión y los dientes. Pesa.", "A thick shell that withstands pressure and teeth. It is heavy."), {"defensa": 0.4, "tol_presion": 0.2, "movilidad": -0.1}, {"exoesqueleto": 1}, [], []),
	("planeo", "movimiento", 3, 2, 8, 0.03, ("Planeo", "Gliding"), ("Membranas para saltar de rama en rama o de risco en risco.", "Membranes for leaping from branch to branch or crag to crag."), {"dispersion": 0.25, "medio_aereo": 0.2}, {"patas": 1}, ["gigantismo"], []),
	("omnivoria", "metabolismo", 3, 2, 8, 0.03, ("Omnivoría", "Omnivory"), ("Comer de todo: nunca lo mejor, pero siempre algo.", "Eating everything: never the best, but always something."), {"heterotrofia": 0.15, "herbivoria": 0.1, "eficiencia": 0.05}, {"sistema_digestivo": 1}, [], []),
	("crianza_comunal", "social", 3, 2, 9, 0.04, ("Crianza comunal", "Communal rearing"), ("Las crías son de todo el grupo.", "The young belong to the whole group."), {"socialidad": 0.15, "longevidad": 0.05}, {"cuidado_parental": 1}, [], []),
	("cromatoforos", "defensa", 3, 2, 9, 0.04, ("Cromatóforos", "Chromatophores"), ("Piel que cambia de color para esconderse o para hablar.", "Skin that changes color to hide or to speak."), {"defensa": 0.2, "comunicacion": 0.15}, {"camuflaje": 1}, [], []),
	# Etapa 4: mente y sociedad
	("canto_complejo", "social", 4, 2, 10, 0.04, ("Canto complejo", "Complex song"), ("Frases largas que viajan lejos y se aprenden, no se heredan.", "Long phrases that carry far and are learned, not inherited."), {"comunicacion": 0.2}, {"comunicacion": 1}, [], []),
	("memoria_espacial", "mente", 4, 2, 10, 0.05, ("Memoria espacial", "Spatial memory"), ("Recordar mil escondites y el camino a cada uno.", "Remembering a thousand caches and the way to each."), {"cognicion": 0.1, "sentidos": 0.1, "dispersion": 0.1}, {"cerebro": 1}, [], []),
	("juego", "mente", 4, 2, 9, 0.04, ("Juego", "Play"), ("Ensayar la vida sin riesgo: la escuela más antigua.", "Rehearsing life without risk: the oldest school."), {"cognicion": 0.1, "socialidad": 0.1}, {"aprendizaje": 1}, [], []),
	("castas_especializadas", "social", 4, 2, 12, 0.05, ("Castas especializadas", "Specialized castes"), ("Cuerpos distintos para trabajos distintos dentro de la misma colonia.", "Different bodies for different jobs within the same colony."), {"eficiencia": 0.15, "soc_produccion_industria": 0.03, "soc_desigualdad": 0.02}, {"eusocialidad": 1}, [], []),
	("enjambre_coordinado", "social", 4, 2, 11, 0.05, ("Enjambre coordinado", "Coordinated swarm"), ("Miles moviéndose como uno, sin jefe.", "Thousands moving as one, with no leader."), {"movilidad": 0.1, "defensa": 0.2, "comunicacion": 0.1}, {"socialidad": 2}, [], ["alas", "aletas"]),
	# Etapa 5: cognición
	("manos_multiples", "mente", 5, 2, 12, 0.05, ("Manos múltiples", "Many hands"), ("Más de dos apéndices hábiles: construir es más fácil.", "More than two deft appendages: building comes easier."), {"manipulacion": 0.2, "soc_construccion": 0.03}, {"manipulacion": 1}, [], []),
	("lenguaje_gestual", "mente", 5, 2, 11, 0.04, ("Lenguaje gestual", "Sign language"), ("Hablar con el cuerpo: silencioso, preciso y fácil de enseñar.", "Speaking with the body: silent, precise and easy to teach."), {"comunicacion": 0.15, "soc_educacion": 0.02}, {"comunicacion": 2, "manipulacion": 1}, [], []),
	("mente_distribuida", "mente", 5, 2, 14, 0.07, ("Mente distribuida", "Distributed mind"), ("Pensamientos que ningún individuo tiene entero.", "Thoughts that no single individual holds in full."), {"cognicion": 0.15, "soc_investigacion": 0.03, "soc_estabilidad": 0.02}, {"mente_colonial": 2}, [], []),
	("empatia", "mente", 5, 2, 12, 0.05, ("Empatía", "Empathy"), ("Sentir lo que siente el otro, aunque no sea de los tuyos.", "Feeling what another feels, even one who is not your own."), {"socialidad": 0.1, "soc_diplomacia": 0.04, "soc_bienestar": 0.02}, {"cognicion": 2, "socialidad": 2}, [], []),
	("curiosidad", "mente", 5, 2, 12, 0.06, ("Curiosidad", "Curiosity"), ("Tocar lo que no se debe. A veces mata; a menudo enseña.", "Touching what one should not. Sometimes it kills; often it teaches."), {"cognicion": 0.1, "soc_investigacion": 0.03, "soc_adopcion": 0.03}, {"aprendizaje": 1, "cognicion": 1}, [], []),
	("paciencia_longeva", "mente", 5, 2, 12, 0.04, ("Paciencia longeva", "Long-lived patience"), ("Planear a cien años vista como quien planea la cena.", "Planning a hundred years ahead as one plans supper."), {"soc_estabilidad": 0.03, "soc_longevidad": 0.03}, {"longevidad": 1, "cognicion": 1}, [], []),
]

HABITATS = [
	("bosque_de_algas", "acuatico", "agua", "mar", 12, 0.7, 0.2, 1.0, 190, 1200, 0.7, 0.5, ("Bosque de algas", "Kelp forest"), ("Columnas de algas gigantes que dan sombra, refugio y comida.", "Columns of giant kelp giving shade, shelter and food."), {"alimento": 800, "fibras": 500, "agua": 1000, "sal": 300}),
	("manglar", "terrestre", "agua", "costa", 26, 0.8, 0.3, 0.95, 170, 900, 0.6, 0.3, ("Manglar", "Mangrove"), ("Árboles con las raíces en agua salada, criadero de medio océano.", "Trees rooted in salt water, nursery to half the ocean."), {"alimento": 600, "madera": 700, "agua": 900, "fibras": 400, "sal": 400}),
	("sabana", "terrestre", "tierra", "llano", 24, 0.95, 0.1, 0.4, 120, 1100, 0.65, 0.1, ("Sabana", "Savannah"), ("Hierba alta, árboles sueltos y una estación seca que manda.", "Tall grass, scattered trees and a dry season that rules."), {"alimento": 700, "fibras": 500, "madera": 200, "agua": 400, "arcilla": 400}),
	("taiga", "terrestre", "frio", "bosque", -4, 0.6, 0.1, 0.6, 90, 700, 0.8, 0.15, ("Taiga", "Taiga"), ("Bosque interminable de coníferas bajo inviernos largos.", "Endless conifer forest under long winters."), {"madera": 1500, "alimento": 300, "agua": 700, "mineral": 400, "carbon": 500}),
	("altiplano", "terrestre", "tierra", "montana", 6, 1.0, 0.15, 0.3, 60, 450, 0.85, 0.05, ("Altiplano", "High plateau"), ("Llanura fría y luminosa a gran altura, con el aire delgado.", "A cold bright plain at great height, where the air is thin."), {"mineral": 900, "piedra": 900, "alimento": 200, "agua": 300, "sal": 500, "tierras_raras": 100}),
	("campo_de_geiseres", "terrestre", "calido", "arido", 38, 0.8, 0.8, 0.5, 110, 400, 0.5, 0.2, ("Campo de géiseres", "Geyser field"), ("Agua hirviente, lodos de colores y minerales recién salidos de la tierra.", "Boiling water, colored mud and minerals fresh from the earth."), {"mineral": 600, "agua": 600, "tierras_raras": 150, "piedra": 400, "alimento": 80}),
	("mar_de_nubes", "aereo", "gaseoso", "aire", 5, 0.9, 0.3, 0.8, 100, 600, 0.6, 0.3, ("Mar de nubes", "Sea of clouds"), ("Una capa de nubes densa y estable donde se puede vivir flotando.", "A dense, steady cloud layer where one can live afloat."), {"agua": 900, "gas": 700, "volatiles": 300, "alimento": 150}),
	("cavernas_de_cristal", "subterraneo", "cualquiera", "subsuelo", 30, 0.0, 0.6, 0.7, 80, 350, 0.95, 0.98, ("Cavernas de cristal", "Crystal caverns"), ("Salas inmensas forradas de cristales, calientes, húmedas y a oscuras.", "Vast halls lined with crystals, hot, damp and dark."), {"mineral": 800, "tierras_raras": 250, "silicatos": 700, "agua": 400, "sal": 300}),
]

# Rasgos que comparten todas las especies animales del mod (cuerpo complejo y mente).
CUERPO = {"replicacion": 2, "membrana": 3, "heterotrofia": 2, "respiracion_aerobia": 2, "nucleo": 1, "multicelularidad": 2, "tejidos": 2,
	"sistema_digestivo": 1, "sistema_circulatorio": 2, "sistema_nervioso": 3, "musculatura": 2, "cerebro": 2, "aprendizaje": 2}
MENTE = {"socialidad": 3, "comunicacion": 3, "cognicion": 3, "manipulacion": 3}

ESPECIES = [
	("nadadores_de_arrecife", "acuatico", "biologica", ("Nadadores de arrecife", "Reef swimmers"), ("Veloces, curiosos y de piel cambiante, hablan con colores y construyen con coral.", "Swift, curious and shifting of skin, they speak in colors and build with coral."),
		{**CUERPO, **MENTE, "branquias": 2, "aletas": 2, "tentaculos": 2, "vision": 2, "camuflaje": 1, "hz_cromatoforos": 2, "hz_propulsion_a_chorro": 1, "hz_curiosidad": 1}),
	("tejedores_de_manglar", "terrestre", "biologica", ("Tejedores de manglar", "Mangrove weavers"), ("Anfibios pacientes que tejen ciudades entre raíces y crían a sus hijos en común.", "Patient amphibians who weave cities among the roots and raise their young in common."),
		{**CUERPO, **MENTE, "pulmones": 1, "patas": 2, "vision": 2, "endoesqueleto": 2, "cuidado_parental": 2, "hz_crianza_comunal": 2, "hz_omnivoria": 1, "hz_empatia": 1, "uso_herramientas": 1}),
	("planeadores_de_altiplano", "aereo", "biologica", ("Planeadores del altiplano", "Plateau gliders"), ("Ligeros y de vista larga, viven en riscos y se orientan por una memoria prodigiosa.", "Light and far-sighted, they live on crags and steer by a prodigious memory."),
		{**CUERPO, **MENTE, "pulmones": 2, "patas": 2, "alas": 1, "vision": 3, "endoesqueleto": 1, "endotermia": 1, "hz_planeo": 2, "hz_memoria_espacial": 2, "hz_canto_complejo": 1}),
	("excavadores_ciegos", "subterraneo", "biologica", ("Excavadores ciegos", "Blind burrowers"), ("No ven, pero oyen la roca. Sus galerías llegan a donde nadie más puede vivir.", "They do not see, but they hear the rock. Their galleries reach where no one else can live."),
		{**CUERPO, **MENTE, "pulmones": 1, "patas": 2, "olfato": 2, "ecolocalizacion": 2, "exoesqueleto": 1, "hz_excavacion": 2, "hz_vision_termica": 1, "hz_manos_multiples": 1, "hz_paciencia_longeva": 1}),
	("coral_pensante", "acuatico", "biologica", ("Coral pensante", "Thinking coral"), ("Ningún pólipo piensa; el arrecife entero, sí. Lento, vasto y casi imposible de engañar.", "No polyp thinks; the whole reef does. Slow, vast and almost impossible to deceive."),
		{"replicacion": 3, "membrana": 3, "heterotrofia": 2, "fotosintesis": 1, "nucleo": 1, "multicelularidad": 2, "tejidos": 2, "sistema_nervioso": 2, "branquias": 1, "tentaculos": 2,
		"socialidad": 4, "comunicacion": 3, "eusocialidad": 2, "mente_colonial": 3, "cognicion": 3, "manipulacion": 2, "hz_mente_distribuida": 2, "hz_caparazon_mineral": 1, "hz_percepcion_de_quorum": 2}),
	("jardineros_del_sol", "terrestre", "biologica", ("Jardineros del sol", "Sun gardeners"), ("Medio animales, medio plantas: comen poco, viven mucho y no entienden la prisa.", "Half animal, half plant: they eat little, live long and do not understand hurry."),
		{**CUERPO, **MENTE, "fotosintesis": 2, "pulmones": 1, "patas": 2, "vision": 2, "piel_impermeable": 1, "longevidad": 2, "herbivoria": 1, "hz_piel_fotosintetica": 2, "hz_paciencia_longeva": 2, "hz_lenguaje_gestual": 1}),
	("automatas_herederos", "terrestre", "sintetica", ("Autómatas herederos", "Heir automata"), ("Máquinas que sobrevivieron a quienes las hicieron y decidieron seguir adelante.", "Machines that outlived their makers and chose to carry on."),
		{"replicacion": 1, "fidelidad_copia": 3, "radiorresistencia": 3, "socialidad": 3, "comunicacion": 4, "cognicion": 4, "manipulacion": 3, "hz_reparacion_del_adn": 2, "hz_mente_distribuida": 1, "hz_manos_multiples": 2}),
	("cantores_de_las_nubes", "aereo", "exotica", ("Cantores de las nubes", "Cloud singers"), ("Seres flotantes de un gigante gaseoso que se hablan con cantos que cruzan tormentas.", "Floating beings of a gas giant who speak in songs that cross storms."),
		{"replicacion": 2, "membrana": 3, "fotosintesis": 2, "heterotrofia": 1, "nucleo": 1, "multicelularidad": 3, "tejidos": 2, "sistema_nervioso": 3, "vejiga_flotacion": 2, "cerebro": 2, "aprendizaje": 2,
		"socialidad": 3, "comunicacion": 4, "cognicion": 3, "manipulacion": 2, "hz_bolsas_de_gas": 3, "hz_canto_complejo": 2, "hz_enjambre_coordinado": 1}),
]
