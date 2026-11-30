"""Modelo del editor de mods: todo lo que no necesita ventanas.

Un mod abierto es un ``Mod``: su manifiesto, sus elementos por sección y sus traducciones. El
editor lee los dos formatos (JSON claro y ``.omd`` protegido) y guarda protegido por defecto,
de modo que el mod vale tal cual en el juego compilado. El contenido de serie del juego se
abre con las mismas clases en modo «juego base» y se guarda en el formato que tenía.

Los esquemas de ``nucleo.datos.ESQUEMAS`` dicen qué campos tiene cada sección y de qué tipo;
aquí se les añade lo que el editor necesita para ser cómodo: nombre legible de cada sección,
etiqueta y ayuda de cada campo, y **subesquemas** para los campos que son listas de objetos
(condiciones, opciones de evento, fases de megaestructura...).
"""

from __future__ import annotations

import copy
import json
import logging
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from ..nucleo import cifrado, datos, rutas
from ..nucleo.i18n import es
from ..nucleo.version import VERSION, VERSION_FORMATO_CONTENIDO

log = logging.getLogger(__name__)

ID_MOD = re.compile(r"^[a-z0-9_]+$")
CARPETAS_DE_UN_MOD = ("contenido", "idiomas", "sonidos", "voces")
EXTENSIONES_ZIP = (".json", ".omd", ".ogg", ".wav", ".flac", ".mp3", ".txt", ".md", ".safetensors")
EXTENSIONES_SONIDO = (".ogg", ".wav", ".flac", ".mp3")

TITULOS_SECCION: dict[str, str] = {
	"eras": es("Eras"), "recursos": es("Recursos"), "rasgos": es("Rasgos biológicos"), "habitats": es("Hábitats y regiones"),
	"edificios": es("Edificios"), "tecnologias": es("Tecnologías"), "gobiernos": es("Gobiernos"), "leyes": es("Leyes"),
	"grupos": es("Grupos de interés"), "componentes": es("Componentes de naves"), "unidades": es("Unidades militares"),
	"megaestructuras": es("Megaestructuras"), "crisis": es("Crisis"), "eventos": es("Eventos"), "anomalias": es("Anomalías y hallazgos"),
	"escenarios": es("Escenarios"), "especies": es("Especies"), "perfiles_ia": es("Perfiles de la IA"), "nombres": es("Generadores de nombres"),
	"ajustes": es("Ajustes de equilibrio"), "tutorial": es("Tutoriales"), "narracion": es("Narración"), "victorias": es("Victorias"),
}

# Claves de modificador del contrato: se proponen al editar un campo «efectos».
CLAVES_MODIFICADOR = (
	"produccion_agricultura", "produccion_extraccion", "produccion_industria", "produccion_energia", "produccion_ciencia",
	"produccion_servicios", "produccion_comercio", "crecimiento", "mortalidad", "salud", "educacion", "bienestar", "desigualdad",
	"investigacion", "investigacion_basica", "investigacion_aplicada", "adopcion", "impuestos_eficiencia", "corrupcion", "legitimidad",
	"estabilidad", "capacidad_administrativa", "comercio_capacidad", "logistica", "construccion", "mantenimiento", "contaminacion",
	"militar_fuerza", "militar_moral", "militar_suministro", "diplomacia", "influencia", "espionaje", "exploracion", "autonomia",
	"soporte_vital", "habitabilidad", "terraformacion", "velocidad_naves", "alcance_naves", "capacidad_lanzamiento", "consumo_alimento",
	"consumo_bienes", "almacenamiento", "natalidad", "longevidad", "migracion", "restauracion",
)

# Etiqueta y ayuda de cada campo, por su clave. Lo que no esté aquí usa la clave con espacios.
CAMPOS: dict[str, tuple[str, str]] = {
	"sonido": (es("Sonido"), es("Sonido que suena con sus avisos: el identificador de un sonido del juego o de uno que el mod traiga en su carpeta sonidos (Herramientas, Añadir sonido). Vacío usa el de serie.")),
	"musica": (es("Música"), es("Momento musical propio: el nombre de una carpeta de música del juego o de la carpeta musica del mod. En un escenario suena durante su planteamiento; en una crisis, mientras dura.")),
	"ambiente": (es("Ambiente sonoro"), es("Sonido en bucle que se oye de fondo cuando el jugador vive en este hábitat: uno del juego o uno del mod marcado como bucle.")),
	"id": (es("Identificador"), es("Nombre interno, único en su sección: minúsculas, números y guion bajo. En un mod conviene el prefijo del mod y un punto, como mi_mod.granja. Si coincide con uno del juego, lo sustituye.")),
	"nombre": (es("Nombre"), es("Nombre que verá y oirá quien juega, en español. Se traduce en Herramientas, Traducciones del mod.")),
	"descripcion": (es("Descripción"), es("Explicación para quien juega. Puede ocupar varias frases.")),
	"orden": (es("Orden"), es("Posición en la sucesión de eras: 0 es la primera.")),
	"fase": (es("Fase"), es("Biológica para las eras de la vida sin sociedades; social para las demás.")),
	"anios_por_turno": (es("Años por turno"), es("Cuántos años del calendario avanza cada turno en esta era.")),
	"condiciones": (es("Condiciones"), es("Lo que debe cumplirse. Cada condición tiene un tipo y sus valores. Varias rutas alternativas se escriben como objetos con «ruta» y «todas».")),
	"retroceso": (es("Condiciones de retroceso"), es("Si se cumplen durante varios turnos, la civilización vuelve a la era anterior.")),
	"narracion": (es("Narración"), es("Identificador de la frase narrada que suena al entrar.")),
	"categoria": (es("Categoría"), es("Clase a la que pertenece. Decide con qué modificadores y prioridades se trata.")),
	"valor_base": (es("Valor base"), es("Precio de referencia de una unidad.")),
	"era_minima": (es("Era mínima"), es("Era a partir de la cual existe.")),
	"era_maxima": (es("Era máxima"), es("Última era en la que puede aparecer. Vacío es sin límite.")),
	"era": (es("Era"), es("Era a la que pertenece.")),
	"perecedero": (es("Fracción que se estropea por turno"), es("Entre 0 y 1. Cero es que no se estropea.")),
	"almacenable": (es("Se puede almacenar"), es("Si no, es un flujo que se gasta en el turno, como la energía.")),
	"sustituye_a": (es("Puede sustituir a"), es("Recursos a los que reemplaza cuando faltan.")),
	"unidad": (es("Unidad"), es("Nombre de la unidad de medida, si tiene.")),
	"grupo": (es("Grupo"), es("Familia a la que pertenece, para ordenar las listas.")),
	"nivel_max": (es("Nivel máximo"), es("Hasta qué nivel se puede desarrollar.")),
	"coste_variacion": (es("Coste en variación genética"), es("Variación que gasta el linaje al adoptarlo.")),
	"coste_energia": (es("Coste de energía"), es("Energía que cuesta mantenerlo cada turno, por nivel.")),
	"requiere": (es("Requiere"), es("Lo que hay que tener antes.")),
	"requiere_alguna": (es("Requiere alguna de"), es("Basta con tener una de estas.")),
	"incompatible": (es("Incompatible con"), es("No puede tenerse a la vez que estos.")),
	"excluye": (es("Excluye"), es("Al adoptarlo, estos quedan cerrados: son caminos alternativos.")),
	"efectos": (es("Efectos"), es("Una línea por efecto, con la forma clave = número. El botón de al lado propone las claves que entiende el juego.")),
	"etapa": (es("Etapa"), es("De 0, prebiótica, a 5, cognitiva.")),
	"medio": (es("Medio"), es("Dónde vive o dónde se construye: acuático, terrestre, aéreo o subterráneo.")),
	"temperatura": (es("Temperatura media"), es("En grados.")),
	"luz": (es("Luz"), es("De 0 a 1.")),
	"quimica": (es("Energía química"), es("De 0 a 1.")),
	"humedad": (es("Humedad"), es("De 0 a 1.")),
	"nutrientes": (es("Nutrientes"), es("Cantidad de nutrientes disponibles.")),
	"capacidad": (es("Capacidad de carga"), es("Población que puede sostener.")),
	"estabilidad": (es("Estabilidad"), es("De 0 a 1: lo poco que cambia el ambiente.")),
	"yacimientos": (es("Yacimientos"), es("Una línea por recurso, con la forma recurso = cantidad.")),
	"terreno": (es("Terreno"), es("Clase de terreno, para el combate y el movimiento.")),
	"requiere_tec": (es("Tecnologías necesarias"), es("Tecnologías que hay que dominar.")),
	"coste": (es("Coste"), es("Una línea por recurso, con la forma recurso = cantidad. En las tecnologías es un número: los puntos de investigación.")),
	"turnos": (es("Turnos"), es("Cuántos turnos tarda.")),
	"trabajadores": (es("Trabajadores"), es("Personas que necesita para rendir al completo.")),
	"entradas": (es("Entradas por turno"), es("Lo que consume cada turno: recurso = cantidad.")),
	"salidas": (es("Salidas por turno"), es("Lo que produce cada turno: recurso = cantidad.")),
	"mantenimiento": (es("Mantenimiento por turno"), es("Lo que gasta cada turno solo por existir.")),
	"energia": (es("Energía"), es("Energía que pide cada turno; en negativo, la que da.")),
	"requiere_yacimiento": (es("Yacimiento necesario"), es("Recurso que debe haber en la región.")),
	"contaminacion": (es("Contaminación"), es("La que añade a la región cada turno.")),
	"unico": (es("Único"), es("Solo puede haber uno, o solo ocurre una vez.")),
	"obsoleto_por": (es("Lo deja obsoleto"), es("Edificio más moderno que lo sustituye. Cuando el jugador sabe construirlo, este rinde menos y la orden «Modernizar» lo convierte en él.")),
	"rama": (es("Rama"), es("Rama del árbol tecnológico.")),
	"tipo": (es("Tipo"), es("Clase a la que pertenece.")),
	"requiere_edificio": (es("Edificio necesario"), es("Instalación que hace falta para el prototipo.")),
	"prototipo": (es("Materiales del prototipo"), es("Lo que se gasta al construir el prototipo: recurso = cantidad.")),
	"industria": (es("Capacidad industrial necesaria"), es("Industria que hace falta para producirla en serie.")),
	"especulativa": (es("Especulativa"), es("No es física conocida; el juego lo dice al jugador.")),
	"obsoleta": (es("Deja obsoletas"), es("Tecnologías que pierden su efecto al tener esta.")),
	"sucesion": (es("Sucesión"), es("Cómo se elige a quien gobierna.")),
	"tensiones": (es("Tensiones"), es("Lo que desgasta a este gobierno: clave = número.")),
	"periodo_electoral": (es("Turnos entre elecciones"), es("Cero si no hay elecciones.")),
	"ambito": (es("Ámbito"), es("A qué afecta.")),
	"apoyos": (es("Apoyos y rechazos"), es("Qué opina cada grupo: grupo = número, positivo si la apoya.")),
	"coste_legitimidad": (es("Coste de legitimidad"), es("Lo que cuesta promulgarla.")),
	"intereses": (es("Intereses"), es("Lo que quiere el grupo: clave = número.")),
	"peso_base": (es("Peso base"), es("Tamaño de partida del grupo.")),
	"masa": (es("Masa"), es("En toneladas.")),
	"volumen": (es("Volumen"), es("Volumen que ocupa; en un casco, el que ofrece.")),
	"potencia": (es("Potencia"), es("La que pide; en negativo, la que genera.")),
	"calor": (es("Calor"), es("El que genera; en negativo, el que disipa.")),
	"tripulacion": (es("Tripulación"), es("Personas que necesita.")),
	"atributos": (es("Atributos"), es("Cifras propias del componente: clave = número.")),
	"fisica": (es("Modo de física"), es("En qué modos de física está disponible.")),
	"dominio": (es("Dominio"), es("Tierra, mar, aire o espacio.")),
	"fuerza": (es("Fuerza"), es("Fuerza de ataque.")),
	"defensa": (es("Defensa"), es("Fuerza al defender.")),
	"suministro": (es("Suministro por turno"), es("Lo que consume en campaña: recurso = cantidad.")),
	"personal": (es("Personal"), es("Personas que forman la unidad.")),
	"fases": (es("Fases"), es("Etapas de la obra, en orden. Cada una con su plazo, su personal, su riesgo y su coste.")),
	"riesgo": (es("Riesgo"), es("Probabilidad de incidente, de 0 a 1.")),
	"probabilidad": (es("Probabilidad por turno"), es("De 0 a 1, cuando se cumplen las condiciones.")),
	"avisos": (es("Turnos de aviso"), es("Con cuántos turnos de antelación se anuncia.")),
	"duracion": (es("Duración en turnos"), es("Cuánto dura una vez empieza.")),
	"respuestas": (es("Respuestas"), es("Formas alternativas de afrontarla, cada una con su coste y su efecto.")),
	"senal": (es("Señal previa"), es("Frase que avisa de que se acerca. Admite el hueco {lugar}.")),
	"fin_de_era": (es("Crisis de fin de era"), es("Amenaza mayor, propia del final de una era.")),
	"peso": (es("Peso"), es("Cuánto más probable es frente a los demás.")),
	"opciones": (es("Opciones"), es("Lo que puede decidir quien juega, cada una con sus consecuencias.")),
	"donde": (es("Dónde aparece"), es("Clase de lugar en el que se puede encontrar.")),
	"recompensas": (es("Recompensas"), es("Lo que da al estudiarla: clave = número.")),
	"falso_positivo": (es("Probabilidad de falso positivo"), es("De 0 a 1.")),
	"estudio": (es("Esfuerzo de estudio"), es("Cuánto cuesta estudiarla del todo.")),
	"semilla": (es("Semilla"), es("Fija el universo del escenario. Cero o vacío es al azar.")),
	"ajustes": (es("Reglas de la partida"), es("Dificultad, rivales, crisis y física con las que empieza.")),
	"inicio": (es("Situación inicial"), es("Especie, mundo, población, edificios y reservas con los que se empieza.")),
	"objetivos": (es("Objetivos"), es("Condiciones que el escenario propone alcanzar.")),
	"prueba": (es("Escenario de prueba"), es("No se enseña en el juego; lo usan las pruebas automáticas.")),
	"rasgos": (es("Rasgos"), es("Una línea por rasgo, con la forma rasgo = nivel.")),
	"pesos": (es("Pesos"), es("Lo que valora esta personalidad: clave = número.")),
	"silabas": (es("Sílabas"), es("Una por línea.")),
	"patrones": (es("Patrones"), es("Uno por línea.")),
	"lista": (es("Lista de nombres"), es("Uno por línea.")),
	"valores": (es("Valores"), es("Números de equilibrio, en formato JSON.")),
	"pasos": (es("Pasos"), es("Los pasos del tutorial, en orden.")),
	"texto": (es("Texto"), es("Lo que se dice, en español.")),
	"voz": (es("Voz"), es("Papel del reparto que lo dice: narrador, cronista, cientifico, militar, diplomatico o tutorial.")),
}

# Subesquemas de los campos que son listas de objetos u objetos: (sección, clave) -> nombre del subesquema.
SUBESQUEMA_DE: dict[tuple[str, str], str] = {
	("eras", "condiciones"): "condicion", ("eras", "retroceso"): "condicion", ("crisis", "condiciones"): "condicion",
	("eventos", "condiciones"): "condicion", ("victorias", "condiciones"): "condicion", ("escenarios", "objetivos"): "condicion",
	("eventos", "opciones"): "opcion_evento", ("megaestructuras", "fases"): "fase", ("crisis", "respuestas"): "respuesta",
	("tutorial", "pasos"): "paso", ("escenarios", "inicio"): "inicio", ("escenarios", "ajustes"): "ajustes_partida",
	("opcion_evento", "efectos"): "operacion", ("respuesta", "efectos"): "operacion", ("ruta", "todas"): "condicion",
}

TIPOS_CONDICION = (
	"poblacion_min", "asentamientos_min", "tec", "tecs_era_min", "tecs_era_fraccion_min", "edificio_min", "categoria_edificios_min", "flujo_min",
	"existencias_min", "energia_min", "educacion_min", "estabilidad_min", "atributo_faccion_min", "atributo_faccion_max", "gobierno_formado",
	"leyes_min", "rutas_min", "misiones_min", "asentamientos_fuera_min", "autonomia_colonias_min", "megaestructura", "dominios_min",
	"sistemas_min", "naves_min", "modificador_min", "tratados_min", "en_paz", "contaminacion_max", "tesoro_min", "bandera", "era_min",
	"turno_min", "azar", "etapa_prebiotica_min", "rasgo_min", "suma_rasgos_min", "poblacion_linaje_min", "habitats_ocupados_min",
	"linajes_vivos_min", "biodiversidad_min", "oxigeno_min",
)
OPERACIONES = ("recurso", "tesoro", "poblacion", "atributo", "asentamiento", "edificios", "habitat", "bandera", "tec_progreso", "opinion_grupo",
	"relacion", "temporal", "ruta", "crisis", "hecho")

# Cada subesquema usa la misma forma que los esquemas de ``datos``: (clave, tipo, obligatorio, extra).
SUBESQUEMAS: dict[str, list[datos.Campo]] = {
	"condicion": [("tipo", "opcion", True, list(TIPOS_CONDICION)), ("valor", "decimal", False, None), ("tec", "ref", False, "tecnologias"),
		("edificio", "ref", False, "edificios"), ("recurso", "ref", False, "recursos"), ("rasgo", "ref", False, "rasgos"), ("era", "ref", False, "eras"),
		("texto", "texto", False, None), ("no", "si_no", False, None)],
	"opcion_evento": [("id", "texto", True, None), ("texto", "largo", True, None), ("efectos", "lista", False, None), ("defecto", "si_no", False, None),
		("ia_peso", "decimal", False, None)],
	"operacion": [("op", "opcion", True, list(OPERACIONES)), ("recurso", "ref", False, "recursos"), ("cantidad", "decimal", False, None),
		("factor", "decimal", False, None), ("atributo", "texto", False, None), ("delta", "decimal", False, None), ("texto", "largo", False, None)],
	"fase": [("nombre", "texto", True, None), ("turnos", "entero", True, None), ("personal", "decimal", False, None), ("riesgo", "decimal", False, None),
		("coste", "mapa_ref", False, "recursos")],
	"respuesta": [("id", "texto", True, None), ("nombre", "texto", True, None), ("descripcion", "largo", False, None), ("coste", "mapa_ref", False, "recursos"),
		("coste_tesoro", "decimal", False, None), ("requiere_tec", "refs", False, "tecnologias"), ("mitigacion", "decimal", False, None),
		("duracion_factor", "decimal", False, None), ("efectos", "lista", False, None), ("ia_peso", "decimal", False, None)],
	"ruta": [("ruta", "texto", True, None), ("todas", "lista", True, None)],
	"paso": [("texto", "largo", True, None), ("voz", "texto", False, None), ("espera", "texto", False, None)],
	"inicio": [("especie", "ref", False, "especies"), ("cuerpo", "opcion", False, ["", "cue:0:0:1", "cue:0:0:2", "cue:0:0:4", "cue:0:0:5"]),
		("poblacion", "decimal", False, None), ("asentamientos", "entero", False, None), ("tesoro", "decimal", False, None), ("gobierno", "ref", False, "gobiernos"),
		("educacion", "decimal", False, None), ("tipo_capital", "texto", False, None), ("edificios", "mapa_ref", False, "edificios"),
		("edificios_secundarios", "mapa_ref", False, "edificios"), ("inventario", "mapa_ref", False, "recursos"), ("colonias", "lista", False, None)],
	"ajustes_partida": [("dificultad", "opcion", False, ["", "relajada", "normal", "dificil", "extrema"]), ("num_rivales", "entero", False, None),
		("crisis", "opcion", False, ["", "ninguna", "pocas", "normal", "muchas"]), ("modo_fisica", "opcion", False, ["", "clasica", "simplificada", "ficcion"]),
		("ftl", "si_no", False, None), ("victorias", "refs", False, "victorias")],
}

CAMPOS_SUB: dict[str, tuple[str, str]] = {
	"ruta": (es("Nombre de la ruta"), es("Nombre del camino alternativo, como «Pueblos agricultores». Basta con cumplir una ruta.")),
	"todas": (es("Condiciones de la ruta"), es("Deben cumplirse todas las de esta ruta.")),
	"valor": (es("Valor"), es("Umbral numérico de la condición.")),
	"tec": (es("Tecnología"), es("Para las condiciones que nombran una tecnología.")),
	"edificio": (es("Edificio"), es("Para las condiciones que nombran un edificio.")),
	"recurso": (es("Recurso"), es("Recurso al que se refiere.")),
	"rasgo": (es("Rasgo"), es("Para las condiciones que nombran un rasgo del linaje.")),
	"no": (es("Negada"), es("La condición se cumple cuando NO se da.")),
	"defecto": (es("Opción por defecto"), es("La que se aplica si quien juega no decide a tiempo.")),
	"ia_peso": (es("Preferencia de la IA"), es("Cuánto le gusta esta opción a la IA.")),
	"op": (es("Operación"), es("Qué clase de consecuencia es.")),
	"cantidad": (es("Cantidad"), es("En negativo, quita.")),
	"factor": (es("Factor"), es("Multiplicador: 0,97 es perder un tres por ciento.")),
	"atributo": (es("Atributo"), es("Legitimidad, corrupción, estabilidad, salud, bienestar...")),
	"delta": (es("Cambio"), es("Lo que sube o baja el atributo.")),
	"coste_tesoro": (es("Coste en dinero"), es("Lo que cuesta al tesoro.")),
	"mitigacion": (es("Mitigación"), es("De 0 a 1: cuánto reduce el daño.")),
	"duracion_factor": (es("Factor de duración"), es("Menos de 1 la acorta.")),
	"espera": (es("Qué espera"), es("Acción que da el paso por cumplido.")),
	"especie": (es("Especie"), es("Vacío: el juego elige una adecuada al mundo.")),
	"cuerpo": (es("Mundo natal"), es("Vacío es al azar. 1 desértico, 2 oceánico, 4 luna de gigante, 5 helado con océano interior.")),
	"poblacion": (es("Población"), es("Habitantes de la capital al empezar.")),
	"asentamientos": (es("Asentamientos"), es("Con cuántos se empieza.")),
	"tesoro": (es("Tesoro"), es("Dinero inicial.")),
	"gobierno": (es("Gobierno"), es("Forma de gobierno inicial.")),
	"educacion": (es("Educación"), es("De 0 a 1.")),
	"tipo_capital": (es("Tipo de la capital"), es("Aldea, pueblo, ciudad...")),
	"edificios": (es("Edificios de la capital"), es("Una línea por edificio: edificio = cantidad.")),
	"edificios_secundarios": (es("Edificios de los demás asentamientos"), es("Una línea por edificio: edificio = cantidad.")),
	"inventario": (es("Reservas"), es("Una línea por recurso: recurso = cantidad.")),
	"colonias": (es("Colonias"), es("Asentamientos en otros mundos, para las eras espaciales.")),
	"dificultad": (es("Dificultad"), es("Vacío deja la que elija quien juega.")),
	"num_rivales": (es("Otros pueblos"), es("Civilizaciones rivales en el mundo natal.")),
	"modo_fisica": (es("Física del viaje espacial"), es("Vacío deja la que elija quien juega.")),
	"ftl": (es("Viajes más rápidos que la luz"), es("Si el escenario los permite.")),
	"victorias": (es("Victorias propuestas"), es("Objetivos de victoria del escenario.")),
}


def titulo_seccion(seccion: str) -> str:
	"""Nombre legible (en español, sin traducir) de una sección."""
	return TITULOS_SECCION.get(seccion, seccion.replace("_", " ").capitalize())


def etiqueta_campo(clave: str, sub: bool = False) -> str:
	"""Etiqueta en español de un campo."""
	if sub and clave in CAMPOS_SUB:
		return CAMPOS_SUB[clave][0]
	if clave in CAMPOS:
		return CAMPOS[clave][0]
	if clave in CAMPOS_SUB:
		return CAMPOS_SUB[clave][0]
	return clave.replace("_", " ").capitalize()


def ayuda_campo(clave: str, sub: bool = False) -> str:
	"""Ayuda en español de un campo (se oye con Control H)."""
	if sub and clave in CAMPOS_SUB:
		return CAMPOS_SUB[clave][1]
	if clave in CAMPOS:
		return CAMPOS[clave][1]
	return CAMPOS_SUB.get(clave, ("", ""))[1]


def esquema_de(nombre: str) -> list[datos.Campo]:
	"""Esquema de una sección o de un subesquema."""
	return datos.ESQUEMAS.get(nombre) or SUBESQUEMAS.get(nombre, [])


def subesquema(esquema: str, clave: str) -> str:
	"""Nombre del subesquema de un campo de lista u objeto, o cadena vacía si no tiene."""
	return SUBESQUEMA_DE.get((esquema, clave), "")


def tipo_real(seccion: str, clave: str, tipo: str, valor: Any = None) -> str:
	"""Tipo con el que el editor trata un campo.

	El coste de una tecnología es un número y el de un edificio un mapa: el esquema ya lo dice,
	pero un valor guardado con otra forma se respeta para no perder nada.
	"""
	if tipo == "mapa_ref" and isinstance(valor, (int, float)) and not isinstance(valor, bool):
		return "decimal"
	return tipo


def valor_vacio(tipo: str, extra: Any = None) -> Any:
	"""Valor de serie de un campo obligatorio recién creado."""
	if tipo in ("texto", "largo", "ref"):
		return ""
	if tipo == "entero":
		return 0
	if tipo == "decimal":
		return 0.0
	if tipo == "si_no":
		return False
	if tipo == "opcion":
		return extra[0] if extra else ""
	if tipo in ("refs", "textos", "lista"):
		return []
	return {}


def resumen_subelemento(elemento: Any) -> str:
	"""Una línea que identifica un elemento de una lista (para la lista del diálogo)."""
	if not isinstance(elemento, dict):
		return json.dumps(elemento, ensure_ascii=False)
	if "todas" in elemento:
		return f"{elemento.get('ruta', '')}: {len(elemento['todas'])}"
	principal = next((str(elemento[c]) for c in ("nombre", "texto", "id", "tipo", "op", "ruta") if elemento.get(c) not in (None, "")), "")
	resto = ", ".join(f"{clave} {valor}" for clave, valor in elemento.items() if clave not in ("nombre", "texto", "descripcion") and not isinstance(valor, (dict, list)) and str(valor) != principal)
	return f"{principal} ({resto})" if resto and principal else (principal or resto or "{}")


@dataclass
class Problema:
	"""Un fallo o aviso encontrado al comprobar el mod, con el elemento donde está."""

	seccion: str
	id: str
	texto: str
	grave: bool = True

	def frase(self) -> str:
		"""Texto para la lista de problemas."""
		donde = f"{titulo_seccion(self.seccion)}, {self.id}: " if self.seccion else ""
		return donde + self.texto


class ErrorEditor(Exception):
	"""Algo que el editor no puede hacer; el mensaje es para quien lo usa."""


@dataclass
class Mod:
	"""Un mod abierto en el editor (o el contenido de serie, con ``es_base``)."""

	carpeta: Path
	manifiesto: dict[str, Any] = field(default_factory=dict)
	secciones: dict[str, dict[str, dict[str, Any]]] = field(default_factory=dict)
	idiomas: dict[str, dict[str, str]] = field(default_factory=dict)
	# (sección, id) -> nombre del archivo (sin extensión) del que salió, para conservar el reparto en archivos.
	archivo_de: dict[tuple[str, str], str] = field(default_factory=dict)
	# Nombre de archivo -> si estaba protegido al abrirlo.
	protegido_al_abrir: dict[str, bool] = field(default_factory=dict)
	es_base: bool = False
	sucio: bool = False
	avisos_de_lectura: list[str] = field(default_factory=list)
	# Parches por sección: retoques parciales de elementos que ya existen (ver ``datos.aplicar_parche``).
	parches: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
	# (sección, id) -> archivo del que salió el parche, para conservar el reparto en archivos.
	archivo_de_parche: dict[tuple[str, str], str] = field(default_factory=dict)

	# --- Creación y lectura ----------------------------------------------------------

	@classmethod
	def nuevo(cls, identificador: str, nombre: str, carpeta_mods: Path | None = None, autor: str = "") -> "Mod":
		"""Crea un mod vacío en memoria. No escribe nada hasta guardar."""
		if not ID_MOD.match(identificador):
			raise ErrorEditor("El identificador del mod solo puede llevar minúsculas, números y guion bajo.")
		carpeta = (carpeta_mods or rutas.mods()) / identificador
		if carpeta.exists():
			raise ErrorEditor("Ya existe un mod con ese identificador.")
		mod = cls(carpeta=carpeta)
		mod.manifiesto = {"id": identificador, "nombre": nombre or identificador, "version": "1.0", "autor": autor, "descripcion": "",
			"requiere_juego": VERSION, "dependencias": [], "conflictos": [], "cargar_despues_de": []}
		mod.sucio = True
		return mod

	@classmethod
	def abrir(cls, carpeta: Path) -> "Mod":
		"""Abre un mod de una carpeta, en cualquiera de los dos formatos."""
		carpeta = Path(carpeta)
		if cifrado.variante(carpeta / "mod.json") is None:
			raise ErrorEditor("En esa carpeta no hay un mod: falta mod.json.")
		mod = cls(carpeta=carpeta)
		try:
			manifiesto = cifrado.leer_json(carpeta / "mod.json")
		except (ValueError, OSError, cifrado.ErrorProteccion) as error:
			raise ErrorEditor(f"No se puede leer mod.json: {error}") from error
		if not isinstance(manifiesto, dict):
			raise ErrorEditor("mod.json debe ser un objeto.")
		mod.manifiesto = manifiesto
		mod.manifiesto.setdefault("id", carpeta.name)
		mod.manifiesto.setdefault("nombre", carpeta.name)
		mod._leer_contenido(carpeta / "contenido")
		idiomas = carpeta / "idiomas"
		if idiomas.is_dir():
			for sub in sorted(idiomas.iterdir()):
				if not sub.is_dir():
					continue
				textos: dict[str, str] = {}
				for archivo in cifrado.archivos_de_datos(sub):
					try:
						textos.update(cifrado.leer_json(archivo).get("textos", {}))
					except (ValueError, OSError, cifrado.ErrorProteccion, AttributeError) as error:
						mod.avisos_de_lectura.append(f"{sub.name}/{archivo.name}: {error}")
				mod.idiomas[sub.name] = textos
		return mod

	@classmethod
	def abrir_base(cls, carpeta_base: Path | None = None) -> "Mod":
		"""Abre el contenido de serie del juego para editarlo directamente."""
		carpeta = carpeta_base or rutas.contenido_base()
		mod = cls(carpeta=carpeta, es_base=True)
		mod.manifiesto = {"id": "base", "nombre": "Contenido de serie del juego", "version": VERSION}
		mod._leer_contenido(carpeta)
		return mod

	def _leer_contenido(self, carpeta: Path) -> None:
		"""Lee los archivos de sección de una carpeta. Lo ilegible se apunta y no impide abrir el resto."""
		for archivo in cifrado.archivos_de_datos(carpeta):
			try:
				crudo = archivo.read_bytes()
				documento = cifrado.leer_json(archivo)
			except (ValueError, OSError, cifrado.ErrorProteccion) as error:
				self.avisos_de_lectura.append(f"{archivo.name}: {error}")
				continue
			seccion = documento.get("seccion") if isinstance(documento, dict) else None
			if seccion not in datos.ESQUEMAS:
				self.avisos_de_lectura.append(f"{archivo.name}: sección desconocida «{seccion}»")
				continue
			self.protegido_al_abrir[archivo.stem] = cifrado.esta_protegido(crudo)
			for elemento in documento.get("elementos", []):
				if not isinstance(elemento, dict) or not isinstance(elemento.get("id"), str):
					self.avisos_de_lectura.append(f"{archivo.name}: hay un elemento sin identificador y se ha omitido")
					continue
				self.secciones.setdefault(seccion, {})[elemento["id"]] = elemento
				self.archivo_de[(seccion, elemento["id"])] = archivo.stem
			for parche in documento.get("parches", []) if isinstance(documento.get("parches", []), list) else []:
				if not isinstance(parche, dict) or not isinstance(parche.get("id"), str):
					self.avisos_de_lectura.append(f"{archivo.name}: hay un parche sin identificador y se ha omitido")
					continue
				self.parches.setdefault(seccion, []).append(parche)
				self.archivo_de_parche[(seccion, parche["id"])] = archivo.stem

	# --- Datos básicos -----------------------------------------------------------------

	@property
	def id(self) -> str:
		"""Identificador del mod."""
		return str(self.manifiesto.get("id", self.carpeta.name))

	@property
	def nombre(self) -> str:
		"""Nombre visible del mod."""
		return str(self.manifiesto.get("nombre", self.id))

	def elementos(self, seccion: str) -> dict[str, dict[str, Any]]:
		"""Elementos de una sección, por identificador."""
		return self.secciones.get(seccion, {})

	def cuenta(self) -> int:
		"""Número total de elementos."""
		return sum(len(elementos) for elementos in self.secciones.values())

	def prefijo(self) -> str:
		"""Prefijo recomendado para los identificadores nuevos («mi_mod.»). El juego base no lleva."""
		return "" if self.es_base else f"{self.id}."

	# --- Edición -------------------------------------------------------------------------

	def id_libre(self, seccion: str, base: str = "nuevo") -> str:
		"""Un identificador que todavía no existe en la sección."""
		candidato = f"{self.prefijo()}{base}"
		numero = 2
		while candidato in self.elementos(seccion):
			candidato = f"{self.prefijo()}{base}_{numero}"
			numero += 1
		return candidato

	def crear(self, seccion: str, identificador: str = "") -> dict[str, Any]:
		"""Añade un elemento nuevo con sus campos obligatorios rellenos de serie."""
		if seccion not in datos.ESQUEMAS:
			raise ErrorEditor("Esa sección no existe.")
		identificador = identificador or self.id_libre(seccion)
		if identificador in self.elementos(seccion):
			raise ErrorEditor("Ya hay un elemento con ese identificador en esta sección.")
		elemento: dict[str, Any] = {}
		for clave, tipo, obligatorio, extra in datos.ESQUEMAS[seccion]:
			if obligatorio:
				elemento[clave] = valor_vacio(tipo, extra)
		elemento["id"] = identificador
		if "nombre" in elemento:
			elemento["nombre"] = "Sin nombre"
		self.secciones.setdefault(seccion, {})[identificador] = elemento
		self.sucio = True
		return elemento

	def poner(self, seccion: str, identificador: str, elemento: dict[str, Any]) -> str:
		"""Sustituye un elemento por su versión editada. Si cambia de id, se mueve. Devuelve el id final."""
		nuevo_id = str(elemento.get("id", identificador))
		actuales = self.secciones.setdefault(seccion, {})
		if nuevo_id != identificador:
			if nuevo_id in actuales:
				raise ErrorEditor("Ya hay otro elemento con ese identificador en esta sección.")
			# Se conserva la posición en la lista.
			self.secciones[seccion] = {(nuevo_id if clave == identificador else clave): (elemento if clave == identificador else valor) for clave, valor in actuales.items()}
			if (seccion, identificador) in self.archivo_de:
				self.archivo_de[(seccion, nuevo_id)] = self.archivo_de.pop((seccion, identificador))
			self.sucio = True
		elif actuales.get(identificador) != elemento:
			actuales[identificador] = elemento
			self.sucio = True
		return nuevo_id

	def eliminar(self, seccion: str, identificador: str) -> None:
		"""Quita un elemento."""
		if self.secciones.get(seccion, {}).pop(identificador, None) is not None:
			self.archivo_de.pop((seccion, identificador), None)
			self.sucio = True

	def duplicar(self, seccion: str, identificador: str) -> str:
		"""Copia un elemento con un identificador nuevo. Devuelve ese identificador."""
		original = self.elementos(seccion).get(identificador)
		if original is None:
			raise ErrorEditor("Ese elemento no existe.")
		base = identificador.split(".")[-1] + "_copia"
		nuevo = self.id_libre(seccion, base)
		copia = copy.deepcopy(original)
		copia["id"] = nuevo
		self.secciones[seccion][nuevo] = copia
		self.sucio = True
		return nuevo

	def copiar_de(self, catalogo: "Catalogo", seccion: str, identificador: str, nuevo_id: str = "") -> str:
		"""Trae un elemento del juego (o de otro mod). Con el mismo id lo sustituye; con otro, se añade."""
		origen = catalogo.elemento(seccion, identificador)
		if origen is None:
			raise ErrorEditor("Ese elemento no existe en el juego.")
		destino = nuevo_id or identificador
		copia = copy.deepcopy(origen)
		copia["id"] = destino
		self.secciones.setdefault(seccion, {})[destino] = copia
		self.sucio = True
		return destino

	def renombrar(self, seccion: str, viejo: str, nuevo: str) -> int:
		"""Cambia el identificador de un elemento y todas las referencias a él. Devuelve cuántas referencias cambió."""
		if viejo not in self.elementos(seccion):
			raise ErrorEditor("Ese elemento no existe.")
		if not datos.ID_VALIDO.match(nuevo):
			raise ErrorEditor("El identificador solo puede llevar minúsculas, números y guion bajo, con un prefijo opcional y un punto.")
		if nuevo in self.elementos(seccion):
			raise ErrorEditor("Ya hay un elemento con ese identificador.")
		elemento = self.elementos(seccion)[viejo]
		elemento["id"] = nuevo
		self.poner(seccion, viejo, elemento)
		cambiadas = 0
		for otra, elementos in self.secciones.items():
			for otro in elementos.values():
				cambiadas += _renombrar_referencias(otro, datos.ESQUEMAS[otra], otra, seccion, viejo, nuevo)
		self.sucio = True
		return cambiadas

	# --- Traducciones ----------------------------------------------------------------------

	def textos_traducibles(self) -> list[str]:
		"""Textos en español que verá quien juega, sin repetir y en orden de aparición."""
		vistos: dict[str, None] = {}
		for clave in ("nombre", "descripcion"):
			valor = self.manifiesto.get(clave)
			if isinstance(valor, str) and valor.strip():
				vistos[valor] = None
		for elementos in self.secciones.values():
			for elemento in elementos.values():
				_recoger_textos(elemento, vistos)
		return list(vistos)

	def traduccion(self, idioma: str, texto: str) -> str:
		"""Traducción guardada de un texto, o cadena vacía."""
		return self.idiomas.get(idioma, {}).get(texto, "")

	def traducir(self, idioma: str, texto: str, traduccion: str) -> None:
		"""Guarda (o borra, si va vacía) la traducción de un texto."""
		catalogo = self.idiomas.setdefault(idioma, {})
		if traduccion.strip():
			if catalogo.get(texto) != traduccion:
				catalogo[texto] = traduccion
				self.sucio = True
		elif texto in catalogo:
			del catalogo[texto]
			self.sucio = True

	def pendientes_de_traducir(self, idioma: str) -> list[str]:
		"""Textos que aún no tienen traducción en un idioma."""
		return [texto for texto in self.textos_traducibles() if not self.traduccion(idioma, texto)]

	# --- Parches ------------------------------------------------------------------------------

	def parches_de(self, seccion: str) -> list[dict[str, Any]]:
		"""Parches de una sección."""
		return self.parches.get(seccion, [])

	def crear_parche(self, catalogo: "Catalogo", seccion: str, identificador: str) -> dict[str, Any]:
		"""Añade un parche vacío sobre un elemento del juego o de otro mod, listo para rellenar."""
		if self.es_base:
			raise ErrorEditor("El contenido de serie se edita directamente; los parches son para los mods.")
		if catalogo.elemento(seccion, identificador) is None:
			raise ErrorEditor("Ese elemento no existe en el juego ni en otro mod: no hay nada que parchear.")
		for parche in self.parches_de(seccion):
			if parche.get("id") == identificador:
				return parche
		parche = {"id": identificador, "poner": {}, "anadir": {}, "fusionar": {}, "quitar": {}}
		self.parches.setdefault(seccion, []).append(parche)
		self.sucio = True
		return parche

	def poner_parches(self, catalogo: "Catalogo", seccion: str, parches: Any) -> None:
		"""Sustituye los parches de una sección, tras comprobar que se pueden aplicar. Lanza ``ErrorEditor`` si no."""
		if not isinstance(parches, list):
			raise ErrorEditor("Los parches deben ser una lista.")
		problemas = problemas_de_parches(self, catalogo, seccion, parches)
		if problemas:
			raise ErrorEditor("\n".join(problemas))
		limpios = [{clave: valor for clave, valor in parche.items() if clave == "id" or valor} for parche in parches]
		if limpios:
			self.parches[seccion] = limpios
		else:
			self.parches.pop(seccion, None)
		self.sucio = True

	# --- Guardado ----------------------------------------------------------------------------

	def _archivos_de_parches(self) -> dict[str, tuple[str, list[dict[str, Any]]]]:
		"""Reparto de los parches en archivos: nombre -> (sección, parches)."""
		archivos: dict[str, tuple[str, list[dict[str, Any]]]] = {}
		for seccion, parches in self.parches.items():
			for parche in parches:
				nombre = self.archivo_de_parche.get((seccion, parche["id"]), f"parches_{seccion}")
				if nombre in archivos and archivos[nombre][0] != seccion:
					nombre = f"parches_{seccion}"
				archivos.setdefault(nombre, (seccion, []))[1].append({clave: valor for clave, valor in parche.items() if clave == "id" or valor})
				self.archivo_de_parche[(seccion, parche["id"])] = nombre
		return archivos

	def _archivos(self) -> dict[str, tuple[str, list[dict[str, Any]]]]:
		"""Reparto de los elementos en archivos: nombre -> (sección, elementos)."""
		archivos: dict[str, tuple[str, list[dict[str, Any]]]] = {}
		for seccion in datos.ESQUEMAS:
			elementos = self.secciones.get(seccion, {})
			# Los elementos nuevos van al archivo que ya tenga esa sección, o a uno con su nombre.
			de_serie = next((nombre for (s, _i), nombre in self.archivo_de.items() if s == seccion), seccion)
			for identificador, elemento in elementos.items():
				nombre = self.archivo_de.get((seccion, identificador), de_serie)
				if nombre in archivos and archivos[nombre][0] != seccion:
					nombre = seccion
				archivos.setdefault(nombre, (seccion, []))[1].append(elemento)
				self.archivo_de[(seccion, identificador)] = nombre
		return archivos

	def guardar(self, protegido: bool = True, copia_legible: bool = False) -> list[Path]:
		"""Escribe el mod en disco de forma atómica. Devuelve los archivos escritos.

		Los mods se guardan protegidos (``.omd``) salvo que se pida lo contrario; un ``.json``
		escrito a mano se aparta como ``.json.original``. El contenido de serie se guarda en el
		formato que tenía cada archivo.
		"""
		escritos: list[Path] = []
		carpeta_contenido = self.carpeta if self.es_base else self.carpeta / "contenido"
		carpeta_contenido.mkdir(parents=True, exist_ok=True)
		if not self.es_base:
			self._apartar_original(self.carpeta / "mod.json", protegido)
			escritos.append(cifrado.escribir_json(self.carpeta / "mod.json", self.manifiesto, protegido))
		archivos = self._archivos()
		de_parches = self._archivos_de_parches()
		for nombre in list(de_parches):
			# Un archivo puede llevar elementos y parches de la misma sección; si son de otra, los parches van aparte.
			if nombre in archivos and archivos[nombre][0] != de_parches[nombre][0]:
				de_parches[f"parches_{de_parches[nombre][0]}"] = de_parches.pop(nombre)
		for nombre in sorted(set(archivos) | set(de_parches)):
			seccion = (archivos.get(nombre) or de_parches[nombre])[0]
			como = self.protegido_al_abrir.get(nombre, cifrado.COMPILADO) if self.es_base else protegido
			ruta = carpeta_contenido / f"{nombre}.json"
			if not self.es_base:
				self._apartar_original(ruta, como)
			documento: dict[str, Any] = {"formato": VERSION_FORMATO_CONTENIDO, "seccion": seccion}
			if nombre in archivos:
				documento["elementos"] = archivos[nombre][1]
			if nombre in de_parches:
				documento["parches"] = de_parches[nombre][1]
			escritos.append(cifrado.escribir_json(ruta, documento, como))
			self.protegido_al_abrir[nombre] = como
		archivos = {**{nombre: valor for nombre, valor in de_parches.items()}, **archivos}
		# Los archivos que se han quedado sin elementos se quitan: si no, el juego seguiría cargando lo borrado.
		for sobrante in cifrado.archivos_de_datos(carpeta_contenido):
			if sobrante.stem not in archivos and (not self.es_base or sobrante.stem in self.protegido_al_abrir):
				sobrante.unlink()
				self.protegido_al_abrir.pop(sobrante.stem, None)
		if not self.es_base:
			for idioma, textos in self.idiomas.items():
				ruta = self.carpeta / "idiomas" / idioma / "textos.json"
				if textos:
					self._apartar_original(ruta, protegido)
					escritos.append(cifrado.escribir_json(ruta, {"textos": textos}, protegido))
				elif cifrado.variante(ruta) is not None:
					cifrado.variante(ruta).unlink()
			legible = self.carpeta / "copia_legible"
			if copia_legible:
				self._escribir_legible(legible, archivos)
			elif legible.is_dir():
				shutil.rmtree(legible, ignore_errors=True)
		self.sucio = False
		return escritos

	@staticmethod
	def _apartar_original(ruta_json: Path, protegido: bool) -> None:
		"""Antes de proteger un ``.json`` escrito a mano, guarda una copia como ``.json.original``."""
		if protegido and ruta_json.with_suffix(".json").is_file():
			original = ruta_json.with_suffix(".json")
			destino = original.with_name(original.name + ".original")
			if not destino.exists():
				shutil.copy2(original, destino)

	def _escribir_legible(self, carpeta: Path, archivos: dict[str, tuple[str, list[dict[str, Any]]]]) -> None:
		"""Copia en JSON claro para depurar. El juego no la lee: solo carga la carpeta ``contenido``."""
		if carpeta.is_dir():
			shutil.rmtree(carpeta, ignore_errors=True)
		(carpeta / "contenido").mkdir(parents=True, exist_ok=True)
		cifrado.escribir_json(carpeta / "mod.json", self.manifiesto, False)
		for nombre, (seccion, elementos) in archivos.items():
			cifrado.escribir_json(carpeta / "contenido" / f"{nombre}.json", {"formato": VERSION_FORMATO_CONTENIDO, "seccion": seccion, "elementos": elementos}, False)
		for idioma, textos in self.idiomas.items():
			if textos:
				cifrado.escribir_json(carpeta / "idiomas" / idioma / "textos.json", {"textos": textos}, False)

	def exportar_zip(self, destino: Path) -> Path:
		"""Empaqueta el mod guardado en ``<destino>/<id>_<versión>.zip`` con solo lo que el juego admite."""
		if self.es_base:
			raise ErrorEditor("El contenido de serie no se exporta como mod.")
		if not self.carpeta.is_dir():
			raise ErrorEditor("Guarda el mod antes de exportarlo.")
		version = "".join(c for c in str(self.manifiesto.get("version", "1")) if c.isalnum() or c in "._-") or "1"
		destino.mkdir(parents=True, exist_ok=True)
		salida = destino / f"{self.id}_{version}.zip"
		with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as paquete:
			for archivo in sorted(self.carpeta.rglob("*")):
				relativa = archivo.relative_to(self.carpeta)
				dentro = len(relativa.parts) == 1 or relativa.parts[0] in CARPETAS_DE_UN_MOD
				if archivo.is_file() and dentro and archivo.suffix.lower() in EXTENSIONES_ZIP:
					paquete.write(archivo, (PurePosixPath(self.id) / relativa.as_posix()).as_posix())
		return salida

	# --- Sonidos y voces ------------------------------------------------------------------------

	def anadir_sonido(self, origen: Path) -> Path:
		"""Copia un archivo de audio a la carpeta ``sonidos`` del mod."""
		origen = Path(origen)
		if origen.suffix.lower() not in EXTENSIONES_SONIDO:
			raise ErrorEditor("El sonido debe ser un archivo ogg, wav, flac o mp3.")
		if not origen.is_file():
			raise ErrorEditor("Ese archivo no existe.")
		from ..audio import catalogo_sonidos

		carpeta = self.carpeta / "sonidos"
		carpeta.mkdir(parents=True, exist_ok=True)
		nombre = re.sub(r"[^a-z0-9_]+", "_", origen.stem.lower()).strip("_") or "sonido"
		if nombre in catalogo_sonidos.SONIDOS_BASE:
			# Un mod añade sonidos; los del juego solo se cambian con un pack.
			raise ErrorEditor("Ese nombre ya lo usa un sonido del juego. Cambia el nombre del archivo: un mod añade sonidos, no sustituye los del juego.")
		destino = carpeta / f"{nombre}{origen.suffix.lower()}"
		shutil.copy2(origen, destino)
		self._alta_de_sonido(nombre)
		return destino

	def _alta_de_sonido(self, nombre: str) -> None:
		"""Apunta el sonido en ``sonidos/sonidos.json`` para que salga en «Aprender los sonidos» con su nombre."""
		archivo = self.carpeta / "sonidos" / "sonidos.json"
		documento: dict[str, Any] = {"sonidos": []}
		if cifrado.variante(archivo) is not None:
			try:
				leido = cifrado.leer_json(archivo)
				if isinstance(leido, dict) and isinstance(leido.get("sonidos"), list):
					documento = leido
			except (OSError, ValueError, cifrado.ErrorProteccion):
				log.warning("sonidos.json ilegible; se rehace", exc_info=True)
		if not any(isinstance(s, dict) and s.get("id") == nombre for s in documento["sonidos"]):
			documento["sonidos"].append({"id": nombre, "nombre": nombre.replace("_", " ").capitalize(), "descripcion": "", "bus": "avisos", "bucle": False})
			# La ficha es un dato más del mod: se guarda en el mismo formato que el resto (protegido en el juego compilado).
			cifrado.escribir_json(archivo, documento)

	def sonidos(self) -> list[str]:
		"""Nombres de los sonidos propios del mod."""
		carpeta = self.carpeta / "sonidos"
		return sorted(a.name for a in carpeta.iterdir() if a.suffix.lower() in EXTENSIONES_SONIDO) if carpeta.is_dir() else []

	def guion_de_voces(self) -> str:
		"""Texto con las frases de la sección «narracion», para grabarlas o generarlas."""
		lineas = [f"Guion de voces de {self.nombre}", ""]
		for identificador, frase in self.elementos("narracion").items():
			lineas += [f"[{identificador}] voz: {frase.get('voz', 'narrador')}", str(frase.get("texto", "")), ""]
		return "\n".join(lineas)


def _recoger_textos(dato: Any, vistos: dict[str, None]) -> None:
	"""Reúne los textos visibles de un elemento, también los de sus listas y objetos."""
	if isinstance(dato, dict):
		for clave, valor in dato.items():
			if clave in ("nombre", "descripcion", "texto", "senal", "titulo", "ruta") and isinstance(valor, str) and valor.strip() and not re.fullmatch(r"[a-z0-9_.]+", valor):
				vistos[valor] = None
			elif isinstance(valor, (dict, list)):
				_recoger_textos(valor, vistos)
	elif isinstance(dato, list):
		for valor in dato:
			_recoger_textos(valor, vistos)


# Claves de los subelementos (condiciones, operaciones...) que nombran un elemento de otra sección.
CLAVES_QUE_REFIEREN = {"tec": "tecnologias", "edificio": "edificios", "recurso": "recursos", "rasgo": "rasgos", "era": "eras", "especie": "especies",
	"gobierno": "gobiernos", "requiere_tec": "tecnologias", "megaestructura": "megaestructuras"}


def _renombrar_en_arbol(dato: Any, seccion: str, viejo: str, nuevo: str) -> int:
	"""Cambia las referencias de los subelementos (claves conocidas) dentro de listas y objetos."""
	cambiadas = 0
	if isinstance(dato, dict):
		for clave, valor in list(dato.items()):
			if CLAVES_QUE_REFIEREN.get(clave) == seccion and valor == viejo:
				dato[clave] = nuevo
				cambiadas += 1
			elif isinstance(valor, (dict, list)):
				cambiadas += _renombrar_en_arbol(valor, seccion, viejo, nuevo)
	elif isinstance(dato, list):
		for valor in dato:
			cambiadas += _renombrar_en_arbol(valor, seccion, viejo, nuevo)
	return cambiadas


def _renombrar_referencias(elemento: dict[str, Any], esquema: list[datos.Campo], esta: str, seccion: str, viejo: str, nuevo: str) -> int:
	"""Cambia en un elemento las referencias a ``viejo`` de la sección dada."""
	cambiadas = 0
	for clave, tipo, _obligatorio, extra in esquema:
		if clave not in elemento:
			continue
		valor = elemento[clave]
		if extra == seccion and tipo == "ref" and valor == viejo:
			elemento[clave] = nuevo
			cambiadas += 1
		elif extra == seccion and tipo == "refs" and isinstance(valor, list) and viejo in valor:
			elemento[clave] = [nuevo if v == viejo else v for v in valor]
			cambiadas += 1
		elif extra == seccion and tipo == "mapa_ref" and isinstance(valor, dict) and viejo in valor:
			elemento[clave] = {(nuevo if k == viejo else k): v for k, v in valor.items()}
			cambiadas += 1
		elif tipo in ("lista", "objeto") and isinstance(valor, (dict, list)):
			cambiadas += _renombrar_en_arbol(valor, seccion, viejo, nuevo)
	return cambiadas


class Catalogo:
	"""Todo lo que existe fuera del mod abierto: el juego y los demás mods. Sirve para elegir referencias y para comprobarlas."""

	def __init__(self, propio: str = "", carpeta_base: Path | None = None, carpeta_mods: Path | None = None) -> None:
		self.diagnostico: list[str] = []
		desactivados = {propio} if propio else set()
		try:
			self.contenido = datos.cargar(True, carpeta_base, carpeta_mods, desactivados)
		except datos.ErrorContenido as error:
			log.warning("El catálogo se carga sin mods: %s", error)
			self.diagnostico.append(str(error))
			try:
				self.contenido = datos.cargar(False, carpeta_base)
			except datos.ErrorContenido as error_base:
				self.diagnostico.append(str(error_base))
				self.contenido = datos.Contenido()

	def elemento(self, seccion: str, identificador: str) -> dict[str, Any] | None:
		"""Elemento del juego o de otro mod."""
		return self.contenido.de(seccion).get(identificador)

	def origen(self, seccion: str, identificador: str) -> str:
		"""De dónde sale un elemento: «base» o el id de un mod."""
		return self.contenido.origen.get(f"{seccion}/{identificador}", "")

	def existe(self, seccion: str, identificador: str, mod: Mod | None = None) -> bool:
		"""¿Existe ese identificador en el juego, en otro mod o en el mod abierto?"""
		return identificador in self.contenido.de(seccion) or bool(mod and identificador in mod.elementos(seccion))

	def opciones(self, seccion: str, mod: Mod | None = None) -> list[tuple[str, str]]:
		"""Opciones ``(id, texto)`` para elegir una referencia: lo del mod primero y luego lo demás, por nombre."""
		propias: list[tuple[str, str]] = []
		if mod is not None:
			for identificador, elemento in mod.elementos(seccion).items():
				propias.append((identificador, f"{elemento.get('nombre', identificador)} ({identificador})"))
		ya = {i for i, _t in propias}
		ajenas = [(i, f"{e.get('nombre', i)} ({i})") for i, e in self.contenido.de(seccion).items() if i not in ya]
		return sorted(propias, key=lambda par: par[1].lower()) + sorted(ajenas, key=lambda par: par[1].lower())


def problemas_de_parches(mod: Mod, catalogo: Catalogo, seccion: str, parches: list[Any]) -> list[str]:
	"""Fallos de una lista de parches: sin id, elemento inexistente o cambios que no encajan en el esquema."""
	fallos: list[str] = []
	vistos: set[str] = set()
	for parche in parches:
		if not isinstance(parche, dict) or not isinstance(parche.get("id"), str):
			fallos.append("Cada parche debe ser un objeto con su «id».")
			continue
		identificador = parche["id"]
		if identificador in vistos:
			fallos.append(f"{identificador}: hay dos parches para el mismo elemento; júntalos en uno.")
		vistos.add(identificador)
		original = mod.elementos(seccion).get(identificador) or catalogo.elemento(seccion, identificador)
		if original is None:
			fallos.append(f"{identificador}: no existe en «{titulo_seccion(seccion)}»; no hay nada que parchear.")
			continue
		for fallo in datos.aplicar_parche(seccion, copy.deepcopy(original), parche):
			fallos.append(f"{identificador}: {fallo}")
	return fallos


def claves_conocidas(seccion: str, campo: str) -> list[str]:
	"""Claves que algún sistema del juego entiende en un campo de tipo mapa (para ofrecerlas al editar)."""
	from ..nucleo import vocabulario

	claves = sorted(clave for clave in vocabulario.conocidas(seccion, campo) if not clave.endswith(":*"))
	return claves or list(CLAVES_MODIFICADOR)


def comprobar(mod: Mod, catalogo: Catalogo) -> list[Problema]:
	"""Revisa el mod en memoria: manifiesto, forma de cada elemento, referencias, parches y traducciones."""
	problemas: list[Problema] = []
	from ..nucleo import vocabulario
	for seccion, parches in mod.parches.items():
		for fallo in problemas_de_parches(mod, catalogo, seccion, parches):
			problemas.append(Problema(seccion, fallo.split(":", 1)[0], "Parche: " + fallo.split(":", 1)[-1].strip()))
	for seccion, elementos in mod.secciones.items():
		for identificador, elemento in elementos.items():
			for campo, clave in vocabulario.desconocidas(seccion, elemento):
				problemas.append(Problema(seccion, identificador, f"La clave «{clave}» de «{etiqueta_campo(campo)}» no la usa ningún sistema del juego; revisa si está bien escrita.", False))
	if not mod.es_base:
		if not ID_MOD.match(mod.id):
			problemas.append(Problema("", "", "El identificador del mod solo puede llevar minúsculas, números y guion bajo."))
		if mod.id != mod.carpeta.name:
			problemas.append(Problema("", "", f"La carpeta del mod se llama «{mod.carpeta.name}» y su identificador es «{mod.id}»: deben coincidir.", False))
		if not str(mod.manifiesto.get("nombre", "")).strip():
			problemas.append(Problema("", "", "El mod no tiene nombre."))
		for clave in ("dependencias", "conflictos", "cargar_despues_de"):
			if not isinstance(mod.manifiesto.get(clave, []), list):
				problemas.append(Problema("", "", f"«{clave}» debe ser una lista de identificadores de mods."))
		for aviso in mod.avisos_de_lectura:
			problemas.append(Problema("", "", f"Al abrir: {aviso}", False))
	for seccion, elementos in mod.secciones.items():
		esquema = datos.ESQUEMAS[seccion]
		for identificador, elemento in elementos.items():
			if elemento.get("id") != identificador:
				problemas.append(Problema(seccion, identificador, "El identificador guardado no coincide con el del elemento."))
			for fallo in datos.validar_elemento(seccion, elemento):
				problemas.append(Problema(seccion, identificador, fallo))
			for clave, tipo, _obligatorio, extra in esquema:
				if clave not in elemento or tipo not in ("ref", "refs", "mapa_ref"):
					continue
				valor = elemento[clave]
				if tipo == "mapa_ref" and not isinstance(valor, dict):
					continue
				referidos = [valor] if tipo == "ref" else list(valor)
				for referido in referidos:
					if isinstance(referido, str) and referido and not catalogo.existe(extra, referido, mod):
						problemas.append(Problema(seccion, identificador, f"«{etiqueta_campo(clave)}» nombra «{referido}», que no existe en «{titulo_seccion(extra)}»."))
			if not mod.es_base and "." not in identificador and not catalogo.existe(seccion, identificador):
				problemas.append(Problema(seccion, identificador, f"Conviene que el identificador empiece por «{mod.id}.» para no chocar con otros mods.", False))
			if not mod.es_base and catalogo.elemento(seccion, identificador) is not None:
				problemas.append(Problema(seccion, identificador, f"Sustituye a un elemento de «{catalogo.origen(seccion, identificador) or 'el juego'}».", False))
	for idioma in mod.idiomas:
		faltan = len(mod.pendientes_de_traducir(idioma))
		if faltan:
			problemas.append(Problema("", "", f"Faltan {faltan} textos por traducir al idioma «{idioma}».", False))
	return problemas


def comprobar_guardado(mod: Mod, carpeta_base: Path | None = None) -> list[Problema]:
	"""Comprobación completa del mod ya guardado, cargándolo como lo hará el juego (dependencias y conflictos incluidos)."""
	if mod.es_base:
		try:
			datos.cargar(False, mod.carpeta, estricto=True)
		except datos.ErrorContenido as error:
			return [Problema("", "", linea) for linea in str(error).splitlines() if linea.strip()]
		return []
	from ..servicios import gestor_mods

	try:
		_ficha, errores = gestor_mods.validar_carpeta(mod.carpeta, mod.carpeta.parent, carpeta_base=carpeta_base)
	except Exception as error:
		log.exception("No se pudo validar el mod guardado")
		return [Problema("", "", f"No se ha podido validar el mod guardado: {error}")]
	return [Problema("", "", error) for error in errores]


def listar_carpetas_de_mods(carpeta_mods: Path | None = None) -> list[tuple[str, str, Path]]:
	"""Mods que se pueden abrir: (id, nombre, carpeta)."""
	carpeta = carpeta_mods or rutas.mods()
	lista: list[tuple[str, str, Path]] = []
	if not carpeta.is_dir():
		return lista
	for sub in sorted(carpeta.iterdir()):
		if sub.is_dir() and cifrado.variante(sub / "mod.json") is not None:
			try:
				ficha = cifrado.leer_json(sub / "mod.json")
				nombre = str(ficha.get("nombre", sub.name)) if isinstance(ficha, dict) else sub.name
			except (ValueError, OSError, cifrado.ErrorProteccion):
				nombre = sub.name
			lista.append((sub.name, nombre, sub))
	return lista


def texto_de_mapa(mapa: Any) -> str:
	"""Un mapa como texto editable: una línea «clave = valor» por entrada."""
	if not isinstance(mapa, dict):
		return ""
	lineas = []
	for clave, valor in mapa.items():
		if isinstance(valor, bool) or not isinstance(valor, (int, float)):
			lineas.append(f"{clave} = {json.dumps(valor, ensure_ascii=False)}")
		else:
			lineas.append(f"{clave} = {valor:g}")
	return "\n".join(lineas)


def mapa_de_texto(texto: str, solo_numeros: bool = True) -> dict[str, Any]:
	"""Convierte líneas «clave = valor» en un mapa. Lanza ``ErrorEditor`` diciendo la línea que está mal."""
	mapa: dict[str, Any] = {}
	for numero, linea in enumerate(texto.splitlines(), 1):
		linea = linea.strip()
		if not linea:
			continue
		if "=" not in linea:
			raise ErrorEditor(f"Línea {numero}: falta el signo igual. La forma es clave = número.")
		clave, valor = (parte.strip() for parte in linea.split("=", 1))
		if not clave:
			raise ErrorEditor(f"Línea {numero}: falta la clave antes del signo igual.")
		try:
			numero_valor = float(valor.replace(",", "."))
			mapa[clave] = int(numero_valor) if numero_valor.is_integer() and "." not in valor and "," not in valor else numero_valor
		except ValueError:
			if solo_numeros:
				raise ErrorEditor(f"Línea {numero}: «{valor}» no es un número.") from None
			try:
				mapa[clave] = json.loads(valor)
			except ValueError:
				mapa[clave] = valor
	return mapa


def numero_de_texto(texto: str, entero: bool, etiqueta: str) -> int | float:
	"""Convierte lo escrito en un número, admitiendo la coma decimal."""
	limpio = texto.strip().replace(",", ".")
	try:
		valor = float(limpio)
	except ValueError:
		raise ErrorEditor(f"«{etiqueta}» debe ser un número.") from None
	if entero:
		if not valor.is_integer():
			raise ErrorEditor(f"«{etiqueta}» debe ser un número entero.")
		return int(valor)
	return int(valor) if valor.is_integer() and "." not in limpio else valor


def json_de_texto(texto: str, etiqueta: str, tipo: type) -> Any:
	"""Lee un JSON escrito a mano con un mensaje que dice la línea y la columna del fallo."""
	if not texto.strip():
		return tipo()
	try:
		valor = json.loads(texto)
	except ValueError as error:
		linea = getattr(error, "lineno", 0)
		columna = getattr(error, "colno", 0)
		raise ErrorEditor(f"«{etiqueta}» no es un JSON válido: línea {linea}, columna {columna}. {getattr(error, 'msg', error)}.") from None
	if not isinstance(valor, tipo):
		raise ErrorEditor(f"«{etiqueta}» debe ser {'una lista entre corchetes' if tipo is list else 'un objeto entre llaves'}.")
	return valor
