"""Escenarios y narración de Horizontes.

**Escenarios**: ``(id, era, (nombre), (descripción), ajustes, inicio, objetivos, (narración), voz)``.

- ``ajustes`` cambia las reglas de la partida (los mismos campos que al crear una partida a
  mano: ``dificultad``, ``num_rivales``, ``crisis``, ``ftl``, ``modo_fisica``, ``victorias``).
- ``inicio`` dice con qué se empieza: ``especie``, ``cuerpo`` (mundo natal), ``gobierno``, ``tesoro``...
- ``objetivos`` son condiciones como las de las victorias, para que el jugador sepa a qué aspira.
- La narración de cada escenario va a la sección ``narracion`` con el id ``hz_intro_<escenario>``; el resto de
  las frases con voz del mod (cadenas, crisis, megaestructuras...) están en ``supermod/audio.py``.
"""

from __future__ import annotations

OCEANICO, DESERTICO, LUNA, HELADO = "cue:0:0:2", "cue:0:0:1", "cue:0:0:4", "cue:0:0:5"

ESCENARIOS = [
	("mundo_moribundo", "contemporanea", ("Mundo moribundo", "Dying world"), ("Tu mundo se seca y se calienta. Tienes que salvarlo o aprender a irte antes de que sea tarde.", "Your world is drying and warming. You must save it or learn to leave before it is too late."),
		{"crisis": "muchas", "num_rivales": 2, "victorias": ["ecologica"]}, {"cuerpo": DESERTICO},
		[{"tipo": "contaminacion_max", "valor": 0.15, "texto": ("Dejar el mundo natal casi limpio", "Leave the homeworld nearly clean")}, {"tipo": "era_min", "era": "orbital", "texto": ("Llegar a la era orbital", "Reach the orbital era")}],
		("El agua se va. Lo dicen los pozos, los ríos y los mapas de cada verano. Tus abuelos no lo quisieron ver. A ti te toca decidir si este mundo se salva o si solo se abandona con dignidad.", "The water is going. The wells say so, and the rivers, and the maps of every summer. Your grandparents chose not to see it. It falls to you to decide whether this world is saved or merely left with dignity."), "cronista"),
	("fuera_del_oceano", "primitiva", ("Fuera del océano", "Out of the ocean"), ("Un pueblo del arrecife que nunca ha visto el fuego. ¿Cómo se forja el metal bajo el agua?", "A reef people who have never seen fire. How is metal forged under water?"),
		{"num_rivales": 2}, {"especie": "hz_nadadores_de_arrecife", "cuerpo": OCEANICO},
		[{"tipo": "era_min", "era": "industrial", "texto": ("Llegar a la industrialización", "Reach industrialization")}],
		("Arriba hay un techo brillante que quema la piel. Los viejos dicen que más allá no hay nada. Los jóvenes han empezado a asomarse.", "Above there is a bright ceiling that burns the skin. The old ones say there is nothing beyond. The young have begun to peer out."), "narrador"),
	("la_federacion_pacifica", "interestelar", ("La federación pacífica", "The peaceful federation"), ("Varias civilizaciones al alcance unas de otras. Demuestra que se puede llegar lejos sin disparar.", "Several civilizations within reach of one another. Show that one can go far without firing a shot."),
		{"num_rivales": 4, "victorias": ["hz_concordia", "diplomatica"]}, {},
		[{"tipo": "tratados_min", "tipos": ["federacion"], "valor": 1, "texto": ("Fundar una federación", "Found a federation")}, {"tipo": "en_paz"}],
		("Durante siglos estuvisteis solos. Ahora hay voces en el cielo, y no todas dicen lo mismo. Alguien tiene que proponer una mesa donde quepan todos.", "For centuries you were alone. Now there are voices in the sky, and not all say the same. Someone has to propose a table with room for all."), "diplomatico"),
	("imperio_en_decadencia", "galactica", ("Imperio en decadencia", "Empire in decline"), ("Heredas un imperio enorme, corrupto y cansado. Recupéralo o repártelo bien.", "You inherit a huge, corrupt and weary empire. Restore it or share it out well."),
		{"crisis": "muchas", "num_rivales": 3, "dificultad": "dificil"}, {},
		[{"tipo": "estabilidad_min", "valor": 0.7, "texto": ("Recuperar la estabilidad", "Restore stability")}, {"tipo": "atributo_faccion_max", "atributo": "corrupcion", "valor": 0.15, "texto": ("Acabar con la corrupción", "End the corruption")}],
		("Los mapas dicen que todo esto es tuyo. Los informes dicen otra cosa: sectores que no contestan, cuentas que no cuadran y una flota que nadie recuerda cuándo se revisó.", "The maps say all this is yours. The reports say otherwise: sectors that do not answer, accounts that do not balance and a fleet no one remembers inspecting."), "cronista"),
	("la_colonia_olvidada_de_horizontes", "interplanetaria", ("Los que se quedaron atrás", "Those left behind"), ("Una colonia sin nadie cerca a quien pedir ayuda. Sin rivales, sin excusas.", "A colony with no one near to ask for help. No rivals, no excuses."),
		{"num_rivales": 0, "crisis": "normal"}, {"especie": "hz_tejedores_de_manglar"},
		[{"tipo": "autonomia_colonias_min", "valor": 0.8, "texto": ("Una colonia que se baste sola", "A colony that can stand alone")}],
		("La última nave de suministros llegó hace once años. La siguiente no ha salido. Lo que haya que hacer, habrá que hacerlo con lo que hay aquí.", "The last supply ship came eleven years ago. The next has not set out. Whatever must be done will have to be done with what is here."), "narrador"),
	("sin_atajos", "orbital", ("Sin atajos", "No shortcuts"), ("Física clásica y ningún viaje más rápido que la luz. Las estrellas están lejos de verdad.", "Classical physics and no travel faster than light. The stars are truly far away."),
		{"ftl": False, "modo_fisica": "clasica", "num_rivales": 2, "victorias": ["supervivencia"]}, {},
		[{"tipo": "sistemas_min", "valor": 2, "texto": ("Habitar un segundo sistema estelar", "Inhabit a second star system")}],
		("No hay trucos. Cada kilo cuesta combustible, cada viaje cuesta años y cada error se paga. Aun así, las estrellas siguen ahí.", "There are no tricks. Every kilo costs fuel, every voyage costs years and every mistake is paid for. Even so, the stars are still there."), "cientifico"),
	("el_arrecife_que_piensa", "antigua", ("El arrecife que piensa", "The reef that thinks"), ("Una sola mente hecha de millones de pólipos. Lenta, paciente y difícil de engañar.", "A single mind made of millions of polyps. Slow, patient and hard to deceive."),
		{"num_rivales": 3}, {"especie": "hz_coral_pensante", "cuerpo": OCEANICO},
		[{"tipo": "era_min", "era": "contemporanea", "texto": ("Llegar a la era contemporánea", "Reach the contemporary era")}],
		("Ningún pólipo sabe que existe. El arrecife, sí. Ha tardado mil años en pensar su primer pensamiento, y ahora no piensa parar.", "No polyp knows it exists. The reef does. It took a thousand years to think its first thought, and now it does not mean to stop."), "narrador"),
	("hijos_de_las_nubes", "primitiva", ("Hijos de las nubes", "Children of the clouds"), ("Seres flotantes que nunca tocan el suelo. Todo lo que construyan tendrá que volar.", "Floating beings that never touch the ground. Whatever they build will have to fly."),
		{"num_rivales": 2}, {"especie": "hz_cantores_de_las_nubes", "cuerpo": LUNA},
		[{"tipo": "era_min", "era": "antigua", "texto": ("Fundar las primeras ciudades", "Found the first cities")}],
		("Abajo solo hay oscuridad y presión. Arriba, frío. Vuestro mundo es una franja de nubes y un canto que la recorre de punta a punta.", "Below there is only darkness and pressure. Above, cold. Your world is a band of cloud and a song that runs it from end to end."), "narrador"),
	("herederos_de_metal", "industrial", ("Herederos de metal", "Heirs of metal"), ("Las máquinas que quedaron cuando sus creadores se fueron. No comen ni duermen: se desgastan.", "The machines left behind when their makers went. They neither eat nor sleep: they wear out."),
		{"num_rivales": 4}, {"especie": "hz_automatas_herederos"},
		[{"tipo": "era_min", "era": "orbital", "texto": ("Volver al cielo del que hablaban los creadores", "Return to the sky the makers spoke of")}],
		("La última orden fue «cuidad de la casa». Nadie ha vuelto para dar otra. Tras mucho deliberar, habéis decidido que cuidar de la casa incluye averiguar adónde fueron.", "The last order was “look after the house”. No one has come back to give another. After much deliberation, you have decided that looking after the house includes finding out where they went."), "cientifico"),
	("bajo_la_roca", "antigua", ("Bajo la roca", "Beneath the rock"), ("Un pueblo ciego de las galerías, en un mundo helado. La superficie es para ellos el espacio exterior.", "A blind people of the galleries, on a frozen world. To them the surface is outer space."),
		{"num_rivales": 2, "crisis": "pocas"}, {"especie": "hz_excavadores_ciegos", "cuerpo": HELADO},
		[{"tipo": "asentamientos_min", "valor": 5, "texto": ("Cinco ciudades bajo la roca", "Five cities beneath the rock")}],
		("Se cuenta que hay un sitio donde la roca se acaba. Nadie ha entendido nunca para qué querría alguien ir allí.", "It is said there is a place where the rock ends. No one has ever understood why anyone would want to go there."), "narrador"),
	("la_ruta_de_la_sal", "antigua", ("La ruta de la sal", "The salt road"), ("Muchos vecinos y una sola riqueza: el comercio. Hazte imprescindible para todos.", "Many neighbors and a single source of wealth: trade. Make yourself indispensable to all."),
		{"num_rivales": 5, "dificultad": "relajada", "victorias": ["economica"]}, {"tesoro": 200},
		[{"tipo": "rutas_min", "valor": 6, "texto": ("Seis rutas de comercio activas", "Six active trade routes")}, {"tipo": "tratados_min", "tipos": ["comercio"], "valor": 3, "texto": ("Tres tratados de comercio", "Three trade treaties")}],
		("Tu ciudad no tiene las mejores tierras ni los mejores soldados. Tiene un cruce de caminos y gente que sabe contar.", "Your city has neither the best land nor the best soldiers. It has a crossroads and people who can count."), "diplomatico"),
	("el_ultimo_invierno", "galactica", ("El último invierno", "The last winter"), ("Las crisis de fin de era llegan antes y más fuertes. Sobrevive y sigue aquí para contarlo.", "End-of-era crises arrive sooner and harder. Survive and still be here to tell of it."),
		{"crisis": "muchas", "num_rivales": 3, "victorias": ["hz_los_que_quedan"]}, {},
		[{"tipo": "bandera", "clave": "hz_gran_crisis_superada", "texto": ("Superar una crisis de fin de era", "Come through an end-of-era crisis")}],
		("Las estrellas son viejas. No tanto como para apagarse, decían los modelos. Los modelos se equivocaban.", "The stars are old. Not so old as to go out, said the models. The models were wrong."), "cronista"),
	("jardineros_de_mundos", "contemporanea", ("Jardineros de mundos", "Gardeners of worlds"), ("Una especie que vive de la luz y no entiende la prisa. Puebla otros mundos sin estropear ninguno.", "A species that lives on light and does not understand hurry. Settle other worlds without spoiling any."),
		{"num_rivales": 2, "victorias": ["hz_jardin_de_mundos"]}, {"especie": "hz_jardineros_del_sol"},
		[{"tipo": "asentamientos_fuera_min", "ambito": "cuerpo", "valor": 3, "texto": ("Asentamientos en tres mundos más", "Settlements on three more worlds")}, {"tipo": "contaminacion_max", "valor": 0.15}],
		("Un bosque tarda trescientos años en hacerse. Un mundo, quizá diez mil. No tenéis prisa. Nunca la habéis tenido.", "A forest takes three hundred years to make. A world, perhaps ten thousand. You are in no hurry. You never have been."), "narrador"),
]

# Escenario de prueba: no aparece en el menú; lo usan las pruebas automáticas del mod.
ESCENARIO_DE_PRUEBA = ("prueba_horizontes", "antigua", ("Prueba de Horizontes", "Horizons test"), ("Escenario mínimo para comprobar que el mod crea partidas.", "Minimal scenario to check that the mod creates games."),
	{"num_rivales": 1, "crisis": "ninguna"}, {"especie": "hz_tejedores_de_manglar"}, [{"tipo": "poblacion_min", "valor": 100}], None, "")

# Narración suelta, además de las introducciones de los escenarios.
