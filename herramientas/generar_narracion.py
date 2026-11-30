"""Genera ``data/contenido/base/narracion_hitos.json``: las frases que las voces dicen durante la partida.

Cada frase declara **cuándo** suena con su campo ``hito`` (lo interpreta
``omnigenesis/presentacion/hitos.py``), **quién** la dice (``voz``: narrador, cronista,
cientifico, militar, diplomatico o tutorial) y a qué ``grupo`` pertenece (lo que permite
apagar por separado el tutorial, los consejeros o los hitos de la historia).

Las frases están pensadas para oírse: cortas, sin siglas ni símbolos. Las que llevan huecos
(``{jugador}``, ``{pueblo}``, ``{mundo}``) son personalizadas: no se pregeneran, las genera el
motor de voz en el equipo del jugador y se guardan en caché.

Uso: ``python herramientas/generar_narracion.py`` y después ``python herramientas/generar_voces.py es``.
"""

from __future__ import annotations

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "data" / "contenido" / "base"
FRASES: list[dict] = []


def frase(identificador: str, voz: str, grupo: str, prioridad: int, hito: dict, texto: str, una_vez: bool = True) -> None:
	"""Apunta una frase narrada."""
	FRASES.append({"id": identificador, "texto": texto, "voz": voz, "grupo": grupo, "prioridad": prioridad, "una_vez": una_vez, "hito": hito})


def cond(*condiciones: dict, fase: str = "") -> dict:
	"""Hito que salta cuando se cumplen unas condiciones del evaluador común."""
	hito: dict = {"condicion": list(condiciones)}
	if fase:
		hito["fase"] = fase
	return hito


def rasgo(identificador: str, valor: int = 1) -> dict:
	"""Condición de rasgo del linaje."""
	return {"tipo": "rasgo_min", "rasgo": identificador, "valor": valor}


# --- Saludos -------------------------------------------------------------------------------

frase("saludo_menu", "narrador", "saludo", 9, {"momento": "menu"}, "Hola, {jugador}. El universo te estaba esperando.", una_vez=False)
frase("saludo_continuar", "narrador", "saludo", 9, {"momento": "continuar"}, "Bienvenid[o|a|e] de nuevo, {jugador}. {pueblo} sigue adelante, y su historia continúa donde la dejaste.", una_vez=False)
frase("despedida", "narrador", "saludo", 9, {"momento": "salir"}, "Hasta pronto, {jugador}. La historia quedará aquí, esperando a que vuelvas.", una_vez=False)

# --- Tutorial guiado -------------------------------------------------------------------------

T = "tutorial"
frase("tut_cuna", T, "tutorial", 9, cond({"tipo": "linajes_vivos_min", "valor": 1, "no": True}, {"tipo": "turno_min", "valor": 1}, fase="biologica"),
	"Lo primero es elegir la cuna de la vida. Entra en Hábitats, escoge uno con buena energía química o con mucha luz, y elige con qué energía empieza todo.")
frase("tut_prebiotica", T, "tutorial", 7, cond({"tipo": "etapa_prebiotica_min", "valor": 0.3}, {"tipo": "linajes_vivos_min", "valor": 1, "no": True}, fase="biologica"),
	"La química ya está en marcha. Pasa turnos y verás cómo las moléculas se complican hasta que algo aprenda a copiarse a sí mismo.")
frase("tut_vida", T, "tutorial", 9, cond({"tipo": "poblacion_linaje_min", "valor": 1}, fase="biologica"),
	"Ha nacido la vida, y este linaje es el tuyo. Cada turno acumula variación genética. Entra en Linaje y rasgos y gástala en adoptar un rasgo nuevo.")
frase("tut_variacion", T, "tutorial", 7, {"orden": "adoptar_rasgo"},
	"Cada rasgo tiene un precio. Cuesta variación al adoptarlo y energía para mantenerlo, así que un linaje con demasiados rasgos pasa hambre. Elige los que encajen con el lugar donde vives.")
frase("tut_habitats", T, "tutorial", 6, cond({"tipo": "poblacion_linaje_min", "valor": 120}, fase="biologica"),
	"Tu linaje crece. En Hábitats puedes ver lo bien que se adapta a cada lugar, factor por factor, y enviarlo a colonizar los hábitats vecinos.")
frase("tut_migrar", T, "tutorial", 5, {"orden": "migrar"},
	"Vivir en varios hábitats es un seguro. Si una catástrofe arrasa uno, los demás mantienen vivo el linaje.")
frase("tut_amenaza", T, "tutorial", 8, {"amenaza_natural": True, "fase": "biologica"},
	"Se acerca una catástrofe natural. Siempre avisan con tiempo. Prepárate adoptando rasgos que la resistan o repartiendo a tu linaje por más hábitats.")
frase("tut_otros_linajes", T, "tutorial", 5, cond({"tipo": "linajes_vivos_min", "valor": 4}, fase="biologica"),
	"Ya no estás a solas. Otros linajes compiten contigo por la comida, y algunos querrán comerte. En Ecosistema puedes conocerlos y hasta aliarte con uno en simbiosis.")
frase("tut_evolucion", T, "tutorial", 8, cond({"tipo": "era_min", "era": "evolucion"}, fase="biologica"),
	"Tu ecosistema se sostiene solo. Ahora empieza la evolución de verdad. Pulsa efe siete cuando quieras saber qué le falta a tu linaje para dar el siguiente gran paso.")
frase("tut_multicelular", T, "tutorial", 7, cond(rasgo("multicelularidad"), fase="biologica"),
	"Tu linaje ya está hecho de muchas células que trabajan juntas. Se abren rasgos nuevos: tejidos, órganos, sentidos y formas de moverse.")
frase("tut_nervioso", T, "tutorial", 7, cond(rasgo("sistema_nervioso"), fase="biologica"),
	"Con un sistema nervioso, tu linaje empieza a sentir y a reaccionar. Es el primer paso hacia una mente.")
frase("tut_mente", T, "tutorial", 8, cond(rasgo("cognicion"), fase="biologica"),
	"Hay alguien ahí dentro. Para fundar una sociedad harán falta cuatro cosas: pensar, cooperar, manipular el mundo y comunicarse. Sube esos cuatro rasgos.")
frase("tut_clanes", T, "tutorial", 10, cond({"tipo": "asentamientos_min", "valor": 1}, {"tipo": "era_min", "era": "primitiva"}, fase="social"),
	"Tu especie ya es un pueblo. El centro de mando tiene ahora secciones nuevas, agrupadas por temas. Empieza por Asentamientos y economía.")
frase("tut_primer_turno_social", T, "tutorial", 8, cond({"tipo": "turno_min", "valor": 1}, {"tipo": "asentamientos_min", "valor": 1}, fase="social"),
	"Cada turno tu gente come, trabaja y crece sola. Tu papel es decidir a qué se dedica. Mira primero qué le falta a tu asentamiento.")
frase("tut_prioridades", T, "tutorial", 6, {"orden": "fijar_prioridad"},
	"Las prioridades deciden qué trabajos se cubren antes cuando no hay manos para todo. Sube la comida si hay hambre, y baja lo que pueda esperar.")
frase("tut_primera_obra", T, "tutorial", 7, {"orden": "construir"},
	"Has encargado tu primera obra. Los materiales se van pagando mientras avanza, y si falta alguno la obra se detiene y te dice cuál.")
frase("tut_cola_obras", T, "tutorial", 5, {"cuenta": "obras", "valor": 2},
	"Tienes varias obras a la vez. En la cola de obras puedes cambiar el orden o cancelar una, y recuperarás parte de lo gastado.")
frase("tut_deficit", T, "tutorial", 8, {"hecho": "carencia"},
	"Hay escasez grave de algo. En Economía, elige ese recurso y pide que te expliquen el déficit: te dirá de dónde viene y qué puedes hacer para corregirlo.")
frase("tut_primera_tec", T, "tutorial", 8, {"orden": "investigar"},
	"Una tecnología pasa por cuatro pasos. Primero se investiga, luego se construye un prototipo, después se fabrica en serie y, por último, la sociedad la adopta poco a poco.")
frase("tut_prototipo", T, "tutorial", 6, {"tec_estado": "conocida", "valor": 1},
	"Ya conoces tu primera tecnología, pero saber no es tener. Algunas piden un prototipo y capacidad industrial antes de servir para algo. Míralo en Ciencia.")
frase("tut_segundo_asentamiento", T, "tutorial", 7, {"orden": "fundar_asentamiento"},
	"Has fundado otro asentamiento. Los colonos y las provisiones han salido del primero, no de la nada. Une los dos con una ruta para que se ayuden.")
frase("tut_ruta", T, "tutorial", 6, {"orden": "crear_ruta"},
	"Una ruta lleva lo que sobra en un sitio a donde falta. Si se interrumpe, el destino lo notará, y el juego te dirá por qué.")
frase("tut_gobierno", T, "tutorial", 6, {"orden": "adoptar_gobierno"},
	"Cada forma de gobierno tiene ventajas, costes y tensiones propias. Ninguna es la mejor en todas las situaciones.")
frase("tut_ley", T, "tutorial", 6, {"orden": "promulgar_ley"},
	"Toda ley contenta a unos grupos y molesta a otros. Antes de promulgar la siguiente, mira en Grupos de interés quién te apoya.")
frase("tut_contacto", T, "tutorial", 7, {"hecho": "contacto"},
	"Has conocido a otro pueblo. En Diplomacia puedes ver qué piensan de ti y por qué, y proponerles tratados. No hace falta pelear para prosperar.")
frase("tut_crisis", T, "tutorial", 9, {"hecho": "crisis_aviso"},
	"Se anuncia una crisis. Tienes tiempo. En Crisis puedes prepararte gastando recursos y, cuando estalle, elegir entre varias respuestas, cada una con su precio.")
frase("tut_gobernador", T, "tutorial", 6, {"orden": "crear_politica"},
	"Has creado una automatización. Solo hará lo que le permitas y nunca gastará más de su presupuesto. Puedes ver por adelantado lo que haría, y lo que tú ordenes a mano siempre manda.")
frase("tut_muchos_asentamientos", T, "tutorial", 5, cond({"tipo": "asentamientos_min", "valor": 4}, fase="social"),
	"Tu territorio crece. Cuando no quieras ocuparte de cada lugar, asigna gobernadores automáticos en la sección de automatización.")
frase("tut_diseno", T, "tutorial", 7, {"orden": "crear_diseno"},
	"Has diseñado tu primera nave. El juego comprueba masa, potencia, combustible y soporte vital, y te explica cada problema. Las plantillas te dan diseños que ya funcionan.")
frase("tut_lanzamiento", T, "tutorial", 7, {"orden": "lanzar_mision"},
	"Misión en marcha. Antes de lanzar, el plan te dice cuánto tardará y si la nave puede completarla. Si algo no llega, sabrás exactamente qué falta.")
frase("tut_colonia", T, "tutorial", 7, {"orden": "fundar_colonia"},
	"Una colonia no se sostiene sola. Al principio depende de los suministros que le lleguen. Vigila cuántos turnos aguantaría sin ellos y hazla cada vez más autónoma.")
frase("tut_megaproyecto", T, "tutorial", 6, {"orden": "iniciar_megaproyecto"},
	"Un megaproyecto se construye por fases y tarda generaciones. Cada fase pide materiales reales y tiene sus riesgos. Si falta algo, se detiene, pero no se pierde.")
frase("tut_dominio", T, "tutorial", 6, {"cuenta": "dominios", "valor": 1},
	"Has creado un dominio. Ya no lo gobiernas ciudad por ciudad: le das una política general, y las órdenes tardan en llegar tanto más cuanto más lejos esté.")
frase("tut_guardar", T, "tutorial", 4, {"momento": "guardar"},
	"Partida guardada. El juego también guarda solo cada pocos turnos, y conserva copias de seguridad por si algo se estropea.")
frase("tut_progreso", T, "tutorial", 5, cond({"tipo": "turno_min", "valor": 12}),
	"Recuerda dos teclas. Efe siete te dice qué falta para la era siguiente, condición por condición. Efe ocho te aconseja qué hacer ahora.")
frase("tut_avisos", T, "tutorial", 5, cond({"tipo": "turno_min", "valor": 5}),
	"Tras cada turno oirás solo lo más importante. Todo lo demás queda en la bandeja de avisos, que se abre con efe tres. Y con Re Pág repasas lo último que se ha dicho.")
frase("tut_decision", T, "tutorial", 8, {"decision": "evento"},
	"Algo espera tu decisión. Pulsa efe cuatro para ver las opciones y lo que traerá cada una. Si no decides, al cabo de unos turnos se tomará la opción más prudente.")
frase("tut_retroceso", T, "tutorial", 7, {"aviso": "era", "contiene": "perdiendo"},
	"Tu civilización está perdiendo lo que la mantiene en esta era. Aún puedes evitarlo. Efe siete te dirá qué es lo que falla.")

SECCIONES = {
	"situacion": "Aquí tienes el resumen de todo: en qué momento estás, qué es lo más importante y qué pide tu atención.",
	"avisos": "Esta es la bandeja de avisos. Aquí queda todo lo que ha pasado, con su importancia. Puedes filtrarlos y marcarlos como leídos.",
	"guia": "Aquí encontrarás consejos según el momento de tu partida: los tres pasos que más te convienen ahora.",
	"rasgos": "Aquí decides cómo es tu linaje. Cada rasgo dice lo que cuesta y lo que hace falta para adoptarlo. Con Tabulador oyes la explicación completa.",
	"habitats": "Estos son los lugares de tu mundo. De cada uno sabrás si tu linaje puede vivir allí y por qué, y desde aquí lo envías a colonizarlos.",
	"ecosistema": "Aquí están todos los seres vivos de tu mundo: quién compite contigo, quién te come y con quién podrías cooperar.",
	"clima": "Aquí se cuenta el estado del clima y las catástrofes naturales que se acercan, con el tiempo que falta.",
	"ecologia": "Aquí ves la salud de cada región: contaminación, degradación y vida. Puedes restaurar y proteger regiones, y más adelante transformar mundos enteros.",
	"asentamientos": "Estos son tus asentamientos. Entra en uno para construir, repartir el trabajo, ver sus carencias o fundar otro desde él.",
	"economia": "Aquí está tu economía, recurso por recurso, con los que faltan arriba del todo. También los impuestos, el gasto y la deuda.",
	"rutas": "Aquí gestionas las rutas que llevan mercancías de un lugar a otro. Puedes crearlas, fijar qué llevan y ver por qué se interrumpen.",
	"ciencia": "Aquí diriges la investigación: lo que estudias ahora, lo que espera un prototipo y lo que puedes empezar.",
	"ciencia_arbol": "Este es el árbol de tecnologías, era por era. De cada una sabrás qué requiere, qué desbloquea y el camino para llegar a ella.",
	"ciencia_panorama": "Aquí se explica cuánta ciencia produces, de dónde sale y cómo se reparte entre la ciencia básica y la aplicada.",
	"decisiones": "Aquí están las decisiones que esperan respuesta. Cada opción explica sus consecuencias antes de elegirla.",
	"crisis": "Aquí se siguen las crisis: las que se anuncian, las que ya han estallado y los riesgos que se están gestando.",
	"gobierno": "Aquí ves cómo se gobierna tu pueblo y qué otras formas de gobierno podrías adoptar, con sus ventajas y sus costes.",
	"leyes": "Estas son las leyes, por ámbitos. De cada una sabrás a quién contenta, a quién molesta y qué cambia.",
	"grupos": "Estos son los grupos de interés de tu sociedad: cuánto pesan, si están satisfechos y qué reclaman.",
	"territorio": "Aquí decides cuánta autonomía tiene cada asentamiento y cómo respondes al descontento.",
	"modificadores": "Aquí se suman todos los efectos que actúan sobre tu civilización, cada uno con su origen: gobierno, leyes, tecnologías y especie.",
	"diplomacia": "Estos son los pueblos que conoces. De cada uno sabrás qué opina de ti y por qué, y qué aceptaría si se lo propones.",
	"propuestas": "Aquí llegan las propuestas de otros pueblos. Puedes aceptarlas, rechazarlas o hacer una contraoferta.",
	"tratados": "Estos son tus tratados en vigor. Romper uno se puede, pero todos lo recordarán.",
	"militar": "Aquí están tus fuerzas. Puedes reclutar, mover y fortificar. Recuerda que la gente que recluta deja de trabajar, y que la guerra nunca es obligatoria.",
	"batallas": "Aquí están las batallas que has pedido dirigir en persona. Cada turno se combate una ronda: eliges si sigues, cargas, resistes o te retiras. Si no eliges, decide tu comandante.",
	"guerras": "Aquí se siguen las guerras en curso. Cada batalla tiene un informe que explica por qué se ganó o se perdió.",
	"automatizacion": "Aquí delegas. Cada automatización tiene permisos, presupuesto y prioridades, y guarda un historial de todo lo que decide.",
	"explorador": "Este es el explorador del universo. Baja nivel a nivel, de la galaxia a cada región, y verás solo lo que tu pueblo ha descubierto, con distancias y direcciones.",
	"hallazgos": "Aquí están las señales y anomalías encontradas. No todas son lo que parecen: estudiarlas despeja la duda.",
	"candidatos_colonizacion": "Aquí se comparan los mundos donde podrías fundar una colonia, con lo habitables que son y por qué.",
	"disenos": "Aquí diseñas naves pieza a pieza. El juego valida cada diseño y te explica cualquier problema.",
	"naves": "Estas son tus naves y tus astilleros: lo que está en servicio, lo que se construye y los restos que se pueden recuperar.",
	"misiones": "Aquí planificas y sigues las misiones. Cada una termina con un informe que explica lo que pasó.",
	"colonias": "Estas son tus colonias. De cada una sabrás de qué depende y cuántos turnos aguantaría sin suministros.",
	"megaproyectos": "Aquí están las grandes obras. Las que son físicamente posibles y las especulativas van marcadas con claridad.",
	"dominios": "Aquí gobiernas las regiones lejanas como un todo. Cada dominio tiene su lealtad, su autonomía y su retraso en recibir órdenes.",
	"ascension": "Aquí se abren los caminos de la trascendencia. Ninguno es obligatorio, y cada uno cambia para siempre lo que es tu pueblo.",
	"cronologia": "Esta es la crónica de tu historia, desde el primer día. Puedes filtrarla y exportarla a un documento.",
	"progreso_era": "Aquí se explica qué falta para la era siguiente, por cada camino posible y condición por condición.",
	"objetivos": "Aquí están tus objetivos de victoria. Son opcionales, y lograr uno no termina la partida.",
	"estadisticas": "Aquí se cuenta en palabras cómo has cambiado con el tiempo y cómo te comparas con los pueblos que conoces.",
	"pueblos": "Estas son las civilizaciones conocidas, con lo que sabes de cada una.",
}
for clave, texto in SECCIONES.items():
	frase(f"sec_{clave}", T, "seccion", 6, {"seccion": clave}, texto)

# --- Cronista ----------------------------------------------------------------------------------

C = "cronista"
frase("cro_primer_asentamiento", C, "historia", 8, {"hecho": "fundacion"}, "Así lo recordarán las crónicas: {pueblo} encendió su primer fuego y decidió quedarse. Todo lo demás empieza aquí.")
frase("cro_segundo_asentamiento", C, "historia", 5, cond({"tipo": "asentamientos_min", "valor": 2}, fase="social"), "Donde había un solo hogar, ahora hay dos. Con ellos nacen los caminos, y con los caminos, las noticias.")
frase("cro_primera_ciudad", C, "historia", 8, {"asentamiento_tipo": ["ciudad", "metropolis"]}, "Queda escrito que {pueblo} levantó su primera ciudad. Miles de vidas bajo los mismos tejados, y nadie conoce ya a todos sus vecinos.")
frase("cro_primera_ley", C, "historia", 7, cond({"tipo": "leyes_min", "valor": 1}, fase="social"), "Por primera vez, la costumbre se convierte en ley. Lo que antes dependía de la memoria de los ancianos, ahora obliga a todos por igual.")
frase("cro_primer_gobierno", C, "historia", 7, {"hecho": "gobierno", "contiene": "primer gobierno"}, "Tu pueblo se ha dado un gobierno. A partir de hoy, alguien responde de las decisiones.")
frase("cro_cambio_gobierno", C, "historia", 7, {"hecho": "gobierno", "contiene": "cambia de régimen"}, "Cambia el régimen. Los viejos símbolos se guardan, y durante un tiempo nadie sabrá del todo a quién obedecer.")
frase("cro_sucesion", C, "historia", 5, {"hecho": "sucesion"}, "Un gobernante se va y otro llega. Las crónicas anotan el relevo, y esperan a ver qué hace con el poder.")
frase("cro_sucesion_disputada", C, "historia", 6, {"hecho": "sucesion", "contiene": "se disputa"}, "La herencia se ha disputado entre intrigas. El trono tiene dueño, pero la legitimidad tardará en volver.")
frase("cro_eleccion", C, "historia", 5, {"hecho": "eleccion"}, "El pueblo ha votado. Unos celebran y otros protestan, pero el recuento se respeta.")
frase("cro_secesion", C, "historia", 9, {"hecho": "secesion"}, "Una parte de {pueblo} ha decidido seguir su propio camino. Se llevan sus casas, su gente y una parte de la historia común.")
frase("cro_reunificacion", C, "historia", 8, cond({"tipo": "tratados_min", "tipos": ["reunificacion", "unificacion"], "valor": 1}, fase="social"), "Lo que se había separado vuelve a unirse. Las crónicas de dos pueblos se cosen de nuevo en una sola.")
frase("cro_retroceso", C, "historia", 9, {"hecho": "era", "contiene": "retrocede"}, "Queda anotado un tiempo oscuro. {pueblo} ha perdido saberes que creía suyos. Lo construido sigue en pie, y lo aprendido se puede recuperar.")
frase("cro_recuperacion", C, "historia", 8, {"hecho": "era", "contiene": "recupera"}, "{pueblo} vuelve a levantarse. Lo que se había olvidado se aprende otra vez, y esta vez nadie lo dará por seguro.")
frase("cro_caida_rival", C, "historia", 6, {"hecho": "caida", "de": "otros"}, "Un pueblo vecino desaparece de la historia. Quedarán sus ruinas, y lo que otros quieran recordar de él.")
frase("cro_extincion_linaje", C, "historia", 6, {"hecho": "extincion", "de": "otros"}, "Un linaje se ha extinguido. Tardó millones de años en llegar hasta aquí, y ya no volverá.")
frase("cro_exilio", C, "historia", 9, {"hecho": "exilio"}, "{pueblo} ha perdido su último hogar. Pero mientras queden supervivientes, queda pueblo. Empieza el exilio.")
frase("cro_derrota", C, "historia", 10, {"decision": "derrota"}, "{pueblo} lo ha perdido todo. Pero su gente no ha desaparecido: hay pueblos herederos que pueden recoger el legado. La historia no termina si tú no quieres.")
frase("cro_legado", C, "historia", 9, {"hecho": "legado"}, "La crónica cambia de manos, pero no se interrumpe. Los herederos continúan lo que otros empezaron.")
frase("cro_final", C, "historia", 10, {"hecho": "final"}, "Aquí termina esta crónica. Fue una historia entre millones, y mereció ser contada.")
frase("cro_revuelta", C, "historia", 7, {"hecho": "revuelta"}, "El descontento ha salido a la calle. Las revueltas no nacen de un día para otro: alguien llevaba tiempo sin ser escuchado.")
frase("cro_golpe", C, "historia", 8, {"hecho": "golpe"}, "El poder ha cambiado de manos por la fuerza. Las crónicas lo anotan sin aplaudir.")
frase("cro_constitucion", C, "historia", 6, {"hecho": "constitucion"}, "Una ley queda blindada. Los que vengan después tendrán que respetarla, les guste o no.")
frase("cro_epidemia", C, "historia", 6, {"hecho": "epidemia"}, "La enfermedad recorre los caminos. Las crónicas de estos años hablan poco de reyes y mucho de quienes cuidaron a los enfermos.")
frase("cro_migracion", C, "historia", 4, {"hecho": "poblacion"}, "La gente se mueve. Unos buscan pan y otros buscan paz, y los lugares que los reciben ya no serán los mismos.")
frase("cro_primera_colonia", C, "historia", 8, {"hecho": "colonizacion"}, "Por primera vez, hay gente de {pueblo} que nacerá, vivirá y morirá bajo otro cielo.")
frase("cro_dominio_independiente", C, "historia", 8, {"hecho": "dominio", "contiene": "independencia"}, "La distancia ha hecho su trabajo. Quienes se fueron tan lejos ya no se sienten parte de lo mismo, y se gobiernan solos.")
frase("cro_mil_turnos", C, "historia", 3, cond({"tipo": "turno_min", "valor": 400}), "La crónica ya es larga. Si la repasas desde el principio, verás que casi nada salió como estaba previsto.")

# --- Consejera científica ------------------------------------------------------------------------

S = "cientifico"
frase("cie_primera_tec", S, "consejero", 7, {"tec_estado": "conocida", "valor": 1}, "Lo hemos entendido. Es nuestro primer descubrimiento, y cambiará nuestra forma de vivir. Ahora hay que ponerlo en práctica.")
frase("cie_primer_prototipo", S, "consejero", 6, {"hecho": "ciencia", "contiene": "primer prototipo"}, "El prototipo funciona. No es bonito ni barato, pero demuestra que se puede hacer.")
frase("cie_primera_industria", S, "consejero", 6, {"hecho": "ciencia", "contiene": "en serie"}, "Ya lo fabricamos en serie. Lo que era una curiosidad de taller se convierte en algo corriente.")
frase("cie_adopcion", S, "consejero", 4, {"hecho": "ciencia", "contiene": "vida corriente"}, "La gente ya lo usa sin pensar en ello. Así es como se sabe que una invención ha triunfado.")
frase("cie_fortuito", S, "consejero", 5, {"hecho": "ciencia", "contiene": "afortunado"}, "A veces la suerte ayuda. Un experimento ha salido mejor de lo esperado y nos ahorra años de trabajo.")
frase("cie_olvido", S, "consejero", 8, {"hecho": "ciencia", "contiene": "ya no sabe"}, "Estamos olvidando cosas que sabíamos hacer. Sin escuelas ni talleres, el saber se queda en los archivos y nadie lo entiende.")
frase("cie_diez_tecs", S, "consejero", 4, {"tec_estado": "conocida", "valor": 10}, "Ya dominamos diez tecnologías. Cada una abre puertas a otras, y el árbol se ramifica más deprisa de lo que podemos recorrerlo.")
frase("cie_ciencia_basica", S, "consejero", 5, {"orden": "fijar_reparto_ciencia"}, "La ciencia básica no da frutos inmediatos, pero abarata todo lo que viene después. La aplicada resuelve los problemas de hoy. Hace falta de las dos.")
frase("cie_escritura", S, "consejero", 5, cond({"tipo": "tec", "tec": "escritura", "estado": "conocida"}, fase="social"), "Con la escritura, lo que aprendemos ya no muere con quien lo aprendió.")
frase("cie_electricidad", S, "consejero", 5, cond({"tipo": "tec", "tec": "electricidad", "estado": "produccion"}, fase="social"), "La electricidad lo cambia todo. A partir de ahora, la energía que tengamos decidirá hasta dónde llegamos.")
frase("cie_contaminacion", S, "consejero", 7, cond({"tipo": "contaminacion_max", "valor": 0.3, "no": True}, fase="social"), "La contaminación empieza a hacer daño. Baja las cosechas, enferma a la gente y calienta el clima. Todavía se puede corregir.")
frase("cie_primer_satelite", S, "consejero", 8, cond({"tipo": "misiones_min", "tipos": ["lanzamiento_satelite"], "valor": 1}, fase="social"), "Tenemos un satélite en órbita. Por primera vez, algo hecho por nosotros da vueltas a nuestro mundo sin caer.")
frase("cie_primera_estacion", S, "consejero", 8, cond({"tipo": "asentamientos_fuera_min", "ambito": "orbita", "valor": 1}, fase="social"), "Ya hay gente viviendo en órbita. Cada bocanada de aire que respiran allí arriba la hemos subido nosotros.")
frase("cie_basura_orbital", S, "consejero", 6, {"basura": 0.3}, "La órbita se está llenando de restos. Cada lanzamiento añade riesgo al siguiente. Conviene limpiar antes de que sea tarde.")
frase("cie_otro_mundo", S, "consejero", 8, cond({"tipo": "asentamientos_fuera_min", "ambito": "cuerpo", "valor": 1}, fase="social"), "Hemos puesto el pie en otro mundo. Allí nada nos lo va a regalar: ni el aire, ni el agua, ni el suelo.")
frase("cie_sonda_interestelar", S, "consejero", 8, cond({"tipo": "bandera", "clave": "viaje_interestelar"}, fase="social"), "Nuestra primera misión ha cruzado el vacío entre las estrellas. Lo que encuentre tardará en llegarnos, pero ya nunca estaremos encerrados en un solo sol.")
frase("cie_terraformacion", S, "consejero", 7, {"orden": "terraformar"}, "Empezamos a transformar un mundo entero. Tardará generaciones, costará mucho, y el planeta no siempre responderá como esperamos.")
frase("cie_primera_mega", S, "consejero", 9, cond({"tipo": "megaestructura", "valor": 1}, fase="social"), "La gran obra está terminada. Generaciones enteras trabajaron en algo que no llegaron a ver acabado.")
frase("cie_hallazgo", S, "consejero", 5, {"hecho": "hallazgo"}, "Hemos encontrado algo que no sabemos explicar. Puede ser un tesoro o un error de los instrumentos. Solo estudiándolo saldremos de dudas.")
frase("cie_falso_positivo", S, "consejero", 4, {"hecho": "exploracion", "contiene": "falso positivo"}, "Era una falsa alarma. No pasa nada: descartar lo que no es también es ciencia.")
frase("cie_fisica_clasica", S, "consejero", 5, {"orden": "planificar_mision"}, "Antes de lanzar, hago las cuentas. Si la nave no puede completar el viaje, te diré exactamente qué le falta.")
frase("asc_continuidad_biologica", S, "consejero", 9, {"ascension": "continuidad_biologica"}, "Hemos elegido seguir siendo lo que somos. Mejoraremos el cuerpo, pero no lo dejaremos atrás.")
frase("asc_integracion_ciborg", S, "consejero", 9, {"ascension": "integracion_ciborg"}, "Hemos elegido unir carne y máquina. Dentro de poco será difícil decir dónde termina una y empieza la otra.")
frase("asc_mentes_digitales", S, "consejero", 9, {"ascension": "mentes_digitales"}, "Hemos elegido vivir como pensamiento puro. Nuestras mentes ya no necesitan un cuerpo, solo energía y un lugar donde correr.")
frase("asc_civilizacion_maquinas", S, "consejero", 9, {"ascension": "civilizacion_maquinas"}, "Hemos elegido ceder el testigo. Las máquinas que construimos continuarán la historia en nuestro nombre.")
frase("asc_expansion", S, "consejero", 9, {"ascension": "expansion"}, "Hemos elegido no cambiar, sino crecer. Habrá gente nuestra en cada rincón que se pueda alcanzar.")
frase("asc_arquitectos_del_cosmos", S, "consejero", 9, {"ascension": "arquitectos_del_cosmos"}, "Hemos elegido el camino más incierto: rehacer las reglas mismas del universo. Nadie sabe si es posible. Lo averiguaremos.")

# --- Consejero militar --------------------------------------------------------------------------

M = "militar"
frase("mil_primer_ejercito", M, "consejero", 6, {"orden": "reclutar"}, "A sus órdenes. Tenga presente que cada soldado es un par de manos menos en el campo, y que un ejército sin suministros se deshace solo.")
frase("mil_fortificar", M, "consejero", 5, {"orden": "fortificar"}, "Buenas murallas evitan más guerras de las que ganan. Quien nos vea preparados se lo pensará dos veces.")
frase("mil_guerra_declarada", M, "consejero", 10, {"guerra": "declarada"}, "La guerra está declarada. Fije un objetivo claro, cuide los suministros y recuerde que cuanto más dure, más cansado estará el pueblo.")
frase("mil_guerra_sufrida", M, "consejero", 10, {"guerra": "sufrida"}, "Nos han declarado la guerra. No la hemos buscado. Defendamos lo nuestro y busquemos una paz en cuanto sea posible.")
frase("mil_batalla_ganada", M, "consejero", 7, {"batalla": "ganada"}, "Hemos vencido. Lea el informe de la batalla: explica qué decidió el resultado, y la próxima vez puede no repetirse.")
frase("mil_batalla_perdida", M, "consejero", 8, {"batalla": "perdida"}, "Hemos perdido esta batalla. No es el fin. El informe dice por qué, y de las derrotas se aprende más que de las victorias.")
frase("mil_asedio", M, "consejero", 6, {"aviso": "guerra", "contiene": "asedia"}, "Empieza un asedio. Aquí no gana el más fuerte, sino el que aguanta más tiempo con la despensa llena.")
frase("mil_ocupacion", M, "consejero", 8, {"hecho": "ocupacion"}, "Una plaza ha cambiado de manos. Ocupar es más fácil que gobernar: quienes viven allí no olvidarán de quién eran.")
frase("mil_plaza_perdida", M, "consejero", 9, {"plaza_perdida": True}, "Hemos perdido un asentamiento. Mientras conservemos algo, podemos recuperarnos. Perder una plaza no es perder la historia.")
frase("mil_cansancio", M, "consejero", 8, {"cansancio": 0.6}, "El pueblo está agotado de guerra. Si esto sigue, el peligro vendrá de dentro y no del enemigo. Le aconsejo negociar.")
frase("mil_paz", M, "consejero", 9, {"guerra": "terminada"}, "Se ha firmado la paz. Es la mejor noticia que puede dar un soldado. Ahora toca reconstruir.")
frase("mil_guerra_civil", M, "consejero", 9, {"guerra": "civil"}, "Esto es lo peor que puede pasar: los nuestros contra los nuestros. Gane quien gane, habrá que volver a convivir.")
frase("mil_sin_suministro", M, "consejero", 6, {"sin_suministro": 0.4}, "Las tropas se están quedando sin suministros. Un ejército hambriento no combate: se retira o se rinde.")
frase("mil_batalla_dirigida", M, "consejero", 7, {"orden": "decidir_ronda"},
	"Ha dado su primera orden en mitad de una batalla. Cargar acorta el combate y lo hace más sangriento; resistir lo alarga y guarda fuerzas. Y retirarse a tiempo también es mandar.")
frase("mil_opcional", M, "consejero", 5, {"seccion": "militar", "veces": 3}, "Le recuerdo una cosa. Ningún progreso de este pueblo exige una guerra. Mi trabajo es que no nos la impongan.")
frase("mil_defensa_orbital", M, "consejero", 5, cond({"tipo": "tec", "tec": "defensa_orbital", "estado": "produccion"}, fase="social"), "Ya podemos defender la órbita. Desde ahí arriba se protege todo lo demás.")
frase("mil_rendicion", M, "consejero", 7, {"orden": "rendirse"}, "Rendirse a tiempo salva vidas. Hemos perdido esta guerra, pero no el futuro.")
frase("mil_retirada", M, "consejero", 5, {"orden": "retirarse"}, "Retirada ordenada. Un ejército que se retira entero puede volver a combatir.")
frase("mil_amenaza", M, "consejero", 6, {"amenaza": 0.6}, "Uno de nuestros vecinos se está armando y nos mira mal. No digo que haya que atacar. Digo que conviene estar preparados y hablar con ellos.")

# --- Diplomática -----------------------------------------------------------------------------------

D = "diplomatico"
frase("dip_primer_contacto", D, "consejero", 9, {"contacto": "mundo"}, "No estamos solos en este mundo. Hemos encontrado a otro pueblo. Todavía no entendemos su lengua, pero un gesto amable se entiende en todas.")
frase("dip_contacto_estrellas", D, "consejero", 10, {"contacto": "estrellas"}, "Hemos encontrado a alguien entre las estrellas. No se parecen a nada que conozcamos. Tendremos que aprender a entendernos desde cero, y con paciencia.")
frase("dip_traduccion", D, "consejero", 5, {"traduccion": 0.6}, "Ya nos entendemos lo bastante como para negociar de verdad. Hasta ahora solo podíamos intercambiar gestos.")
frase("dip_primer_tratado", D, "consejero", 8, cond({"tipo": "tratados_min", "valor": 1}, fase="social"), "Tenemos nuestro primer tratado. Cumplirlo nos dará reputación, y la reputación abre más puertas que cualquier ejército.")
frase("dip_comercio", D, "consejero", 6, cond({"tipo": "tratados_min", "tipos": ["comercio"], "valor": 1}, fase="social"), "El acuerdo de comercio está en vigor. Ya puedes abrir rutas hacia sus ciudades, y los dos saldremos ganando.")
frase("dip_alianza", D, "consejero", 7, cond({"tipo": "tratados_min", "tipos": ["alianza", "pacto_defensivo"], "valor": 1}, fase="social"), "Tenemos aliados. Recuerda lo que eso significa: si los atacan, iremos, y si nos atacan, vendrán.")
frase("dip_tratado_roto_propio", D, "consejero", 9, {"tratado_roto": "propio"}, "Hemos roto nuestra palabra. Puede que hubiera razones, pero todos los pueblos que nos conocen lo han anotado.")
frase("dip_tratado_roto_ajeno", D, "consejero", 9, {"tratado_roto": "ajeno"}, "Han roto el tratado que teníamos. No lo olvidaremos, y los demás pueblos tampoco. Su palabra vale ahora menos.")
frase("dip_federacion", D, "consejero", 9, cond({"tipo": "tratados_min", "tipos": ["federacion"], "valor": 1}, fase="social"), "Somos parte de una federación. Muchos pueblos y una sola mesa. Costará ponerse de acuerdo, pero nadie se sentará solo.")
frase("dip_sanciones", D, "consejero", 7, cond({"tipo": "tratados_min", "tipos": ["sanciones"], "valor": 1}, fase="social"), "Hay sanciones en vigor. Cierran rutas y enfrían relaciones. Son una forma de presionar sin disparar, pero también tienen un precio.")
frase("dip_propuesta", D, "consejero", 7, {"propuesta": True}, "Nos ha llegado una propuesta. Antes de responder, mira lo que piden y lo que ofrecen. Siempre puedes hacer una contraoferta.")
frase("dip_rechazo", D, "consejero", 4, {"propuesta_rechazada": True}, "Han dicho que no. No lo tomes a mal: pregunta qué aceptarían, y sabrás qué ofrecer la próxima vez.")
frase("dip_vasallo", D, "consejero", 6, cond({"tipo": "tratados_min", "tipos": ["vasallaje", "tributo"], "valor": 1}, fase="social"), "Hay un pueblo ligado a otro por tributo. Esos lazos duran mientras el fuerte sea justo y el débil no tenga alternativa.")
frase("dip_ayuda", D, "consejero", 5, {"orden": "enviar_ayuda"}, "Hemos enviado ayuda. Los pueblos tienen buena memoria para quien les tendió la mano cuando hacía falta.")
frase("dip_mapas", D, "consejero", 4, {"orden": "compartir_mapas"}, "Hemos compartido nuestros mapas. Es un gesto de confianza, y la confianza se devuelve.")
frase("dip_mejorar", D, "consejero", 4, {"orden": "mejorar_relaciones"}, "Las embajadas y los regalos cuestan dinero, pero una buena relación cuesta mucho menos que una mala.")
frase("dip_guerra_evitable", D, "consejero", 6, {"amenaza": 0.75}, "La tensión con un vecino es muy alta. Todavía hay margen: un tratado de no agresión o un acuerdo de fronteras podría calmar las cosas.")
frase("dip_primera_guerra_ajena", D, "consejero", 5, {"guerra": "ajena"}, "Dos pueblos que conocemos han entrado en guerra. No es la nuestra. Podemos mediar, ayudar a uno, o mantenernos al margen.")
frase("dip_reputacion_alta", D, "consejero", 5, cond({"tipo": "atributo_faccion_min", "atributo": "reputacion", "valor": 0.5}, fase="social"), "Nuestra palabra tiene peso. Los demás pueblos nos escuchan, porque hasta ahora hemos cumplido.")

# --- Crisis ----------------------------------------------------------------------------------------

N = "narrador"
CRISIS = {
	"natural": (["sequia", "inundacion", "terremoto", "erupcion", "incendio_urbano"], "La naturaleza avisa. No se puede detener lo que viene, pero sí decidir cómo nos encuentra."),
	"sanitaria": (["epidemia", "pandemia", "plaga_cosechas"], "Algo se extiende de un lugar a otro, sin hacer ruido. Las próximas semanas dependerán de lo que se haga ahora."),
	"economica": (["hambruna", "crisis_financiera", "hiperinflacion", "fallo_logistico", "agotamiento_minas", "agotamiento_suelos", "apagon_general"], "Las cuentas no salen. Lo que parecía sólido empieza a temblar, y la confianza se pierde más deprisa de lo que se gana."),
	"social": (["guerra_civil_latente", "secesion_sectorial", "decadencia_cultural", "aislamiento_colonial", "deriva_intergalactica"], "Algo se está rompiendo por dentro. Ningún enemigo de fuera hace tanto daño como un pueblo que deja de creer en sí mismo."),
	"ecologica": (["colapso_ecologico", "cambio_climatico", "accidente_industrial", "accidente_nuclear", "invierno_nuclear"], "El mundo que nos sostiene da señales de agotamiento. Lo que se le ha hecho durante generaciones, ahora lo devuelve."),
	"orbital": (["basura_orbital", "tormenta_solar", "fallo_soporte_vital", "ia_desalineada"], "Allí arriba, un fallo pequeño se convierte en una catástrofe en minutos. Las alarmas ya están sonando."),
	"cosmica": (["impacto_asteroide", "estallido_gamma", "plaga_replicadores", "primer_contacto_hostil", "anomalia_agujero_negro", "invasion_extragalactica", "colapso_vacio"],
		"Hay amenazas que no entienden de fronteras ni de pueblos. Esta viene de muy lejos, y pone a prueba a todos por igual."),
}
for ambito, (tipos, texto) in CRISIS.items():
	frase(f"crisis_{ambito}", N, "crisis", 9, {"crisis": tipos}, texto)
frase("crisis_estalla", N, "crisis", 8, {"hecho": "crisis"}, "La crisis ha estallado. Ya no es momento de prevenir, sino de responder. Cada respuesta tiene su precio, y no hacer nada también.")
frase("crisis_superada", N, "crisis", 8, {"hecho": "crisis_fin"}, "Lo peor ha pasado. Queda reconstruir, y recordar lo aprendido para la próxima vez.")
frase("crisis_preparada", N, "crisis", 5, {"orden": "preparar_crisis"}, "Prepararse cuesta, y puede que parezca un gasto inútil. Hasta el día en que deja de serlo.")
frase("crisis_respuesta", N, "crisis", 5, {"orden": "responder_crisis"}, "La decisión está tomada. Ahora toca sostenerla hasta que pase la tormenta.")

# --- Victorias y hitos generales del narrador ---------------------------------------------------------

VICTORIAS = {
	"cientifica": "Lo habéis comprendido casi todo. Vuestro saber abarca galaxias. Y aun así, cada respuesta os ha dejado una pregunta nueva.",
	"cultural": "Un pueblo culto, estable y en paz consigo mismo, extendido entre las estrellas. Otros querrán parecerse a vosotros.",
	"diplomatica": "Muchos pueblos y una sola mesa, y vosotros la presidís. Habéis demostrado que se puede llegar lejos sin dejar a nadie atrás.",
	"economica": "Vuestras rutas cruzan el vacío y vuestras arcas están llenas. La prosperidad, bien repartida, es otra forma de grandeza.",
	"ecologica": "Habéis llegado a las estrellas sin destruir el mundo que os vio nacer. Pocos pueblos pueden decir lo mismo.",
	"militar": "Nadie os disputa ya este rincón del espacio. Que tanta fuerza sirva, a partir de hoy, para que no haga falta usarla.",
	"supervivencia": "Pasó de todo, y seguís aquí. Sobrevivir a la propia historia es la más difícil de las victorias.",
}
for identificador, texto in VICTORIAS.items():
	frase(f"victoria_{identificador}", N, "victoria", 10, {"victoria": identificador}, texto)
frase("victoria_sigue", N, "victoria", 9, {"victoria_cualquiera": True}, "Has alcanzado tu objetivo, {jugador}. Pero la historia no se detiene por una victoria. Puedes seguir jugando cuanto quieras.")

frase("nar_primera_extincion_masiva", N, "historia", 7, {"hecho": "catastrofe"}, "El mundo cambia de golpe. Muchos linajes no lo resistirán. Los que queden heredarán un planeta vacío y lleno de oportunidades.")
frase("nar_especiacion", N, "historia", 4, {"hecho": "especiacion", "veces": 3}, "La vida no deja de probar formas nuevas. De un mismo tronco salen ramas que ya no se reconocen entre sí.")
frase("nar_simbiosis", N, "historia", 6, {"hecho": "simbiosis"}, "Dos linajes han aprendido a vivir juntos. Lo que ninguno podía hacer solo, lo hacen entre los dos.")
frase("nar_oxigeno", N, "historia", 6, cond({"tipo": "oxigeno_min", "valor": 0.1}, fase="biologica"), "El aire está cambiando. Un gas nuevo lo llena todo: veneno para unos, y para otros la promesa de una vida más intensa.")
frase("nar_extincion_propia", N, "historia", 10, {"decision": "extincion"}, "Tu linaje se ha extinguido. Pero dejó descendientes. Elige uno, y la historia seguirá por otra rama.")
frase("nar_mundo_poblado", N, "historia", 5, cond({"tipo": "habitats_ocupados_min", "valor": 4}, fase="biologica"), "Tu linaje vive ya en muchos lugares de {mundo}. Ninguna catástrofe podría alcanzarlos a todos a la vez.")
frase("nar_poblacion_mil", N, "historia", 4, cond({"tipo": "poblacion_min", "valor": 1000}, fase="social"), "Mil vidas. Ya no os conocéis todos por el nombre, y hacen falta normas donde antes bastaba la palabra.")
frase("nar_poblacion_cien_mil", N, "historia", 4, cond({"tipo": "poblacion_min", "valor": 100000}, fase="social"), "Cien mil vidas dependen ya de vuestras decisiones. La mayoría nunca sabrá que alguien las tomó.")
frase("nar_poblacion_millones", N, "historia", 4, cond({"tipo": "poblacion_min", "valor": 10000000}, fase="social"), "Sois millones. Lo que empezó junto a un fuego llena ahora un mundo entero.")
frase("nar_varios_sistemas", N, "historia", 6, cond({"tipo": "sistemas_min", "valor": 3}, fase="social"), "Vuestra gente vive bajo tres soles distintos. Las noticias tardan años en ir de uno a otro, y cada mundo empieza a tener su propio acento.")
frase("nar_megaproyecto_iniciado", N, "historia", 6, {"hecho": "megaestructura"}, "Empieza una obra que durará más que quienes la han soñado. Así se mide la confianza de un pueblo en su futuro.")
frase("nar_otra_galaxia", N, "historia", 9, cond({"tipo": "dominios_min", "valor": 1}, fase="social"), "Hay un trozo de {pueblo} en otra galaxia. Está tan lejos que, cuando os llegue su primera noticia, quienes la enviaron llevarán siglos muertos.")
frase("nar_ruina", N, "historia", 5, {"hecho": "ruina"}, "Un lugar habitado queda vacío. Las casas siguen en pie un tiempo. Después, solo los cimientos.")
frase("nar_reconstruccion", N, "historia", 5, {"hecho": "reconstruccion"}, "Donde hubo ruinas vuelve a haber obras. Reconstruir es una forma de decir que se piensa seguir aquí.")


def escenarios() -> None:
	"""Añade la introducción de cada escenario que exista en el contenido de serie."""
	archivo = BASE / "escenarios.json"
	if not archivo.is_file():
		return
	for escenario in json.loads(archivo.read_text(encoding="utf-8")).get("elementos", []):
		if escenario.get("prueba"):
			continue
		texto = escenario.get("descripcion") or f"Comienza el escenario {escenario['nombre']}."
		frase(f"intro_escenario_{escenario['id']}", N, "escenario", 9, {"escenario": escenario["id"]}, texto)


if __name__ == "__main__":
	escenarios()
	ids = [f["id"] for f in FRASES]
	repetidos = {i for i in ids if ids.count(i) > 1}
	if repetidos:
		raise SystemExit(f"Identificadores repetidos: {sorted(repetidos)}")
	documento = {"formato": 1, "seccion": "narracion", "elementos": FRASES}
	(BASE / "narracion_hitos.json").write_text(json.dumps(documento, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")
	print(f"Escritas {len(FRASES)} frases de narración.")
