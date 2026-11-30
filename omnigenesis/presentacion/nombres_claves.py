"""Nombres legibles de las claves internas que el juego enseña al jugador.

El núcleo trabaja con claves sin idioma (``produccion_agricultura``, ``en_camino``,
``pacto_defensivo``). Cuando una pantalla tiene que enseñar una, pide aquí su nombre en español
correcto, que después se traduce como cualquier otro texto. El extractor de traducciones
recoge todos los valores de ``NOMBRES``.

``legible`` entiende además las claves compuestas (``recurso:metales``, ``yacimiento:agua``,
``entradas:madera``) y los efectos sociales de una especie (``soc_salud``). Si una clave no
está en la tabla, se devuelve con espacios en vez de guiones bajos: nunca falla.

Para saber qué claves faltan: ``python herramientas/i18n/claves.py``.
"""

from __future__ import annotations

from ..nucleo.i18n import tr

NOMBRES: dict[str, str] = {
	# --- Modificadores y efectos de gobiernos, leyes, tecnologías, rasgos y megaestructuras ---
	"produccion_agricultura": "Producción agrícola", "produccion_extraccion": "Producción de minas y canteras",
	"produccion_industria": "Producción industrial", "produccion_energia": "Producción de energía",
	"produccion_ciencia": "Producción científica", "produccion_servicios": "Producción de servicios",
	"produccion_comercio": "Rendimiento del comercio", "crecimiento": "Crecimiento de la población", "mortalidad": "Mortalidad",
	"natalidad": "Natalidad", "longevidad": "Longevidad", "salud": "Salud", "educacion": "Educación", "bienestar": "Bienestar",
	"desigualdad": "Desigualdad", "igualdad": "Igualdad", "investigacion": "Investigación", "investigacion_basica": "Investigación básica",
	"investigacion_aplicada": "Investigación aplicada", "adopcion": "Adopción de tecnologías", "impuestos_eficiencia": "Eficacia de los impuestos",
	"corrupcion": "Corrupción", "legitimidad": "Legitimidad", "estabilidad": "Estabilidad", "capacidad_administrativa": "Capacidad administrativa",
	"comercio_capacidad": "Capacidad comercial", "logistica": "Logística", "construccion": "Velocidad de construcción",
	"mantenimiento": "Coste de mantenimiento", "contaminacion": "Contaminación", "militar_fuerza": "Fuerza militar",
	"militar_moral": "Moral militar", "militar_suministro": "Suministro militar", "diplomacia": "Diplomacia", "influencia": "Influencia",
	"espionaje": "Espionaje", "exploracion": "Exploración", "autonomia": "Autonomía", "soporte_vital": "Soporte vital",
	"habitabilidad": "Habitabilidad", "terraformacion": "Terraformación", "velocidad_naves": "Velocidad de las naves",
	"alcance_naves": "Alcance de las naves", "capacidad_lanzamiento": "Capacidad de lanzamiento", "capacidad_astillero": "Capacidad de astillero",
	"consumo_alimento": "Consumo de alimento", "consumo_bienes": "Consumo de bienes", "almacenamiento": "Almacenamiento",
	"migracion": "Migración", "restauracion": "Restauración ecológica", "libertad": "Libertad", "asedio": "Capacidad de asedio",
	"capacidad_fortificacion": "Capacidad de fortificación", "deteccion": "Detección", "sector_privado": "Sector privado",
	"sector_cooperativo": "Sector cooperativo", "vivienda": "Vivienda", "capacidad_soporte": "Capacidad de soporte vital",
	"ingresos": "Ingresos", "comunicaciones": "Comunicaciones", "fortificacion": "Fortificación", "capacidad_militar": "Capacidad militar",
	"capacidad_observacion": "Capacidad de observación", "transporte_terrestre": "Transporte terrestre", "transporte_maritima": "Transporte marítimo",
	"transporte_aerea": "Transporte aéreo", "transporte_orbital": "Transporte orbital", "transporte_interplanetaria": "Transporte interplanetario",
	"transporte_interestelar": "Transporte interestelar", "efectos_parciales": "Efectos parciales", "orden": "Orden público",
	"tradicion": "Tradición", "fe": "Fe", "riqueza": "Riqueza", "justicia": "Justicia", "honradez": "Honradez", "trabajo": "Trabajo",
	"cultura": "Cultura", "cuna": "Cuna de la vida", "inversion": "Inversión", "eficiencia": "Eficiencia", "reciclado": "Reciclado", "consumo": "Consumo",
	"riesgo": "Riesgo", "agresividad": "Agresividad", "expansion": "Expansión", "aislamiento": "Aislamiento", "lealtad": "Lealtad",
	"confianza": "Confianza", "opinion": "Opinión", "radicalizacion": "Radicalización", "reputacion": "Reputación", "inflacion": "Inflación",
	"deuda": "Deuda", "tesoro": "Tesoro", "impuestos": "Impuestos", "conocimiento_basico": "Conocimiento básico", "descontento": "Descontento",
	"degradacion": "Degradación", "nutrientes": "Nutrientes", "tamano": "Tamaño", "guerra": "Guerra", "aceptar_tratados": "Disposición a firmar tratados",
	"rechazar_tratados": "Rechazo a los tratados", "colonizar": "Afán colonizador", "explorar": "Afán explorador", "ciencia": "Ciencia",
	"comercio": "Comercio", "ecologia": "Ecología", "militar": "Militar", "religion": "Religión", "defensa": "Defensa", "industria": "Industria",
	# --- Efectos de los rasgos biológicos ---
	"replicacion": "Replicación", "metabolismo": "Metabolismo", "movilidad": "Movilidad", "cognicion": "Cognición", "socialidad": "Socialidad",
	"manipulacion": "Manipulación", "comunicacion": "Comunicación", "sentidos": "Sentidos", "inmunidad": "Inmunidad", "depredacion": "Depredación",
	"herbivoria": "Herbivoría", "heterotrofia": "Heterotrofia", "aerobio": "Respiración con oxígeno", "respiracion": "Respiración",
	"energia_quimica": "Energía química", "energia_luz": "Energía de la luz", "energia_calor": "Energía del calor",
	"nutrientes_propios": "Nutrientes que fabrica", "oxigeno_produce": "Oxígeno que produce", "fidelidad": "Fidelidad de la copia",
	"mutacion": "Mutación", "dispersion": "Dispersión", "tolerancia": "Tolerancia", "tol_calor": "Tolerancia al calor", "tol_frio": "Tolerancia al frío",
	"tol_gravedad": "Tolerancia a la gravedad", "tol_oxigeno": "Tolerancia al oxígeno", "tol_presion": "Tolerancia a la presión",
	"tol_radiacion": "Tolerancia a la radiación", "tol_sequia": "Tolerancia a la sequía", "tol_toxinas": "Tolerancia a las toxinas",
	"medio_acuatico": "Vida en el agua", "medio_aereo": "Vida en el aire", "medio_subterraneo": "Vida bajo tierra", "medio_terrestre": "Vida en tierra firme",
	"simbiosis": "Simbiosis", "fuerza": "Fuerza", "estructura": "Estructura", "genetica": "Genética", "mente": "Mente", "sociedad": "Sociedad",
	# --- Cifras de los diseños de naves ---
	"masa_seca": "Masa en seco", "masa_total": "Masa total", "combustible": "Combustible", "volumen_usado": "Volumen ocupado",
	"volumen_casco": "Volumen del casco", "potencia_generada": "Potencia generada", "potencia_pedida": "Potencia que piden los sistemas",
	"calor_generado": "Calor generado", "disipacion": "Disipación de calor", "empuje": "Empuje", "delta_v": "Delta-v", "aceleracion": "Aceleración",
	"crucero_c": "Velocidad de crucero, en fracción de la luz", "ftl": "Viaje más rápido que la luz", "intergalactico": "Alcance intergaláctico",
	"alcance_ambito": "Ámbito que alcanza", "tripulacion": "Tripulación", "personas": "Personas a bordo", "soporte": "Soporte vital",
	"autonomia_nave": "Autonomía", "carga": "Carga", "capacidad_carga": "Capacidad de carga", "capacidad_combustible": "Capacidad de combustible",
	"pasajeros": "Pasajeros", "colonos": "Colonos", "kits": "Equipos de colonia", "kit_colonia": "Equipo de colonia", "kit_biosfera": "Equipo de biosfera",
	"mineria": "Minería", "limpieza": "Limpieza de órbita", "sensores": "Sensores", "ataque": "Ataque", "integridad": "Integridad del casco",
	"coste_valor": "Valor de construcción", "velocidad": "Velocidad", "habitat": "Hábitat", "viveres": "Víveres", "dv_gratis": "Impulso sin gasto de combustible",
	"estacion": "Estación", "aterriza": "Puede aterrizar", "reentrada": "Aguanta la reentrada", "antibasura": "Protegida contra la basura orbital",
	"antirradiacion": "Protegida contra la radiación", "relativista": "Viaje relativista", "hibernacion": "Hibernación",
	"solo_ligera": "Solo para cargas ligeras", "instantaneo": "Comunicación instantánea", "repetidor": "Repetidor de comunicaciones",
	# --- Tipos de componente, propósitos de diseño y física ---
	"casco": "Casco", "propulsion": "Propulsión", "energia": "Energía", "soporte_vital_componente": "Soporte vital", "proteccion": "Protección",
	"armamento": "Armamento", "colonizacion": "Colonización", "satelite": "Satélite", "sonda": "Sonda", "tripulada": "Nave tripulada",
	"transporte": "Transporte", "colonizadora": "Nave colonizadora", "minera": "Nave minera", "generacional": "Nave generacional",
	"clasica": "Clásica", "simplificada": "Simplificada", "ficcion": "Ciencia ficción",
	# --- Tipos de misión ---
	"lanzamiento_satelite": "Lanzamiento de satélite", "abastecimiento": "Abastecimiento", "rescate": "Rescate", "evacuacion": "Evacuación",
	"mineria_asteroide": "Minería de asteroides", "patrulla": "Patrulla", "expedicion_interestelar": "Expedición interestelar",
	"nave_generacional": "Nave generacional", "expedicion_intergalactica": "Expedición intergaláctica", "expedicion_terrestre": "Expedición por tierra",
	"preparando": "Preparándose", "en_camino": "En camino", "en_destino": "En destino", "regresando": "De regreso", "completada": "Completada",
	"fracasada": "Fracasada",
	# --- Estados de una tecnología y su origen ---
	"investigando": "En investigación", "conocida": "Conocida", "prototipo": "Con prototipo", "produccion": "En producción", "adoptada": "Adoptada",
	"basica": "Básica", "aplicada": "Aplicada", "propia": "Investigación propia", "difusion": "Difusión desde otros pueblos",
	"ingenieria_inversa": "Ingeniería inversa", "hallazgo": "Hallazgo",
	# --- Ramas de la tecnología ---
	"agricultura": "Agricultura", "biologia": "Biología", "medicina": "Medicina", "informacion": "Información", "fisica_nueva": "Física nueva",
	"xeno": "Estudios de otras especies", "economia": "Economía", "politica": "Política", "construccion_rama": "Construcción",
	"materiales": "Materiales", "espacio": "Espacio", "armas": "Armas",
	# --- Tratados y diplomacia ---
	"paz": "Paz", "fronteras": "Fronteras", "no_agresion": "No agresión", "tributo": "Tributo", "sanciones": "Sanciones",
	"acceso_militar": "Acceso militar", "arbitraje": "Arbitraje", "investigacion_conjunta": "Investigación conjunta",
	"pacto_defensivo": "Pacto defensivo", "alianza": "Alianza", "vasallaje": "Vasallaje", "federacion": "Federación",
	"reunificacion": "Reunificación", "unificacion": "Unificación", "intercambio": "Intercambio", "pendiente": "Pendiente", "aceptada": "Aceptada",
	"rechazada": "Rechazada", "contraoferta": "Contraoferta", "caducada": "Caducada",
	# --- Conflictos ---
	"defender": "Defender", "atacar": "Atacar", "retirarse": "Retirarse", "conquista": "Conquista", "cambio_regimen": "Cambio de régimen",
	"liberacion": "Liberación", "humillacion": "Humillación", "victoria_agresor": "Victoria del agresor", "victoria_defensor": "Victoria del defensor",
	"paz_negociada": "Paz negociada", "rendicion": "Rendición", "tablas": "Tablas", "tierra": "Tierra", "mar": "Mar", "aire": "Aire",
	# --- Automatización ---
	"asentamiento": "Asentamiento", "sector": "Sector", "flotas": "Flotas", "construir": "Construir", "desmantelar": "Desmantelar",
	"comerciar": "Comerciar", "gestionar_rutas": "Gestionar rutas", "reclutar": "Reclutar", "fortificar": "Fortificar", "mover": "Mover tropas",
	"investigar": "Investigar", "renombrar": "Cambiar nombres", "interrumpir": "Interrumpir rutas", "restablecer": "Restablecer rutas",
	"permiso": "Falta el permiso", "presupuesto": "Se acabó el presupuesto", "excepcion": "Está en las excepciones",
	"manual": "Lo has ordenado tú a mano", "inactiva": "La política está parada", "limite": "Se alcanzó el límite del turno",
	# --- Dominios y trascendencia ---
	"equilibrio": "Equilibrio", "continuidad_biologica": "Continuidad biológica", "integracion_ciborg": "Integración ciborg",
	"mentes_digitales": "Mentes digitales", "civilizacion_maquinas": "Civilización de máquinas", "arquitectos_del_cosmos": "Arquitectos del cosmos",
	# --- Categorías de edificio y de recurso ---
	"extraccion": "Minas y canteras", "servicios": "Servicios", "gobierno": "Gobierno", "espacial": "Espacial", "primario": "Primario",
	"intermedio": "Intermedio", "servicio": "Servicio", "conocimiento": "Conocimiento", "exotico": "Exótico",
	# --- Medios, terrenos, tipos de especie, de asentamiento y de cuerpo celeste ---
	"maritima": "Marítima", "aerea": "Aérea", "atmosfera": "Atmósfera", "responder_propuesta": "Responder a una propuesta", "industrializar": "Llevar a producción en serie",
	"acuatico": "Acuático", "terrestre": "Terrestre", "aereo": "Aéreo", "subterraneo": "Subterráneo", "biologica": "Biológica",
	"sintetica": "Sintética", "exotica": "Exótica", "costa": "Costa", "bosque": "Bosque", "llano": "Llano", "montana": "Montaña", "arido": "Árido",
	"hielo": "Hielo", "subsuelo": "Subsuelo", "vacio": "Vacío", "artificial": "Artificial", "superficie": "Superficie", "orbita": "Órbita",
	"campamento": "Campamento", "aldea": "Aldea", "pueblo": "Pueblo", "ciudad": "Ciudad", "metropolis": "Metrópolis", "colonia": "Colonia",
	"habitat_orbital": "Hábitat orbital", "habitat_asteroide": "Hábitat en un asteroide", "ciudad_submarina": "Ciudad submarina",
	"ciudad_flotante": "Ciudad flotante", "rocoso": "Planeta rocoso", "gaseoso": "Gigante gaseoso", "helado": "Mundo helado", "luna": "Luna",
	"asteroides": "Cinturón de asteroides", "cometa": "Cometa", "nebulosa": "Nebulosa", "enana_blanca": "Enana blanca", "gigante_roja": "Gigante roja", "puesto": "Puesto avanzado",
	"co2": "Dióxido de carbono", "densa": "Densa", "tenue": "Tenue", "metano": "Metano", "nitrogeno": "Nitrógeno", "oxigeno": "Oxígeno",
	"nitrogeno_oxigeno": "Nitrógeno y oxígeno", "elíptica": "Elíptica", "enana": "Enana", "espiral barrada": "Espiral barrada", "lenticular": "Lenticular",
	"promesa_rota": "Una promesa rota", "agravios": "Agravios acumulados", "amenaza": "Una amenaza a tus fronteras", "recuperar_territorio": "Recuperar territorio perdido",
	"defensa_de_aliado": "La defensa de un aliado", "traicion": "Una traición", "guerra_declarada": "Una guerra declarada",
	"estrella_neutrones": "Estrella de neutrones", "agujero_negro": "Agujero negro", "espiral": "Espiral", "eliptica": "Elíptica", "irregular": "Irregular",
	# --- Ámbitos ---
	"cuerpo": "Un mundo", "sistema": "Un sistema estelar", "galaxia": "Una galaxia", "universo": "El universo", "faccion": "Toda la civilización",
	"mundo": "Todo el mundo", "region": "Una región",
	# --- Sucesión y dificultad ---
	"herencia": "Herencia", "eleccion": "Elección", "consejo": "Consejo", "consenso": "Consenso", "algoritmo": "Algoritmo",
	"relajada": "Relajada", "normal": "Normal", "dificil": "Difícil", "extrema": "Extrema", "ninguna": "Ninguna", "pocas": "Pocas", "muchas": "Muchas",
	# --- Fuentes de energía de la vida y amenazas naturales ---
	"productores": "Lo que come de los productores", "presas": "Lo que caza", "ingreso": "Energía que obtiene", "balance": "Balance entre lo que obtiene y lo que gasta",
	"quimica": "Química", "luz": "Luz", "calor": "Calor", "impacto": "Impacto de un asteroide", "glaciacion": "Glaciación",
	"vulcanismo": "Vulcanismo", "oxigenacion": "Gran oxigenación",
	# --- Categorías de aviso y clases de hecho de la cronología ---
	"abandono": "Abandono", "averia": "Avería", "ayuda": "Ayuda", "batalla": "Batalla", "caida": "Caída de un pueblo", "carencia": "Carencia",
	"catastrofe": "Catástrofe", "civilizacion": "Civilización", "contacto": "Contacto", "credito": "Crédito", "crisis": "Crisis",
	"crisis_aviso": "Aviso de crisis", "crisis_fin": "Fin de una crisis", "crisis_respuesta": "Respuesta a una crisis", "decision": "Decisión",
	"derrota": "Derrota", "desaparicion": "Desaparición", "descubrimiento": "Descubrimiento", "dominio": "Dominio", "edificios": "Edificios",
	"ejercito": "Ejército", "era": "Cambio de era", "error": "Error del juego", "especiacion": "Nueva especie", "evento": "Suceso", "exilio": "Exilio",
	"extincion": "Extinción", "final": "Final", "fundacion": "Fundación", "golpe": "Golpe de Estado", "historia": "Historia", "huelga": "Huelga",
	"lanzamiento": "Lanzamiento", "legado": "Legado", "ley": "Ley", "megaestructura": "Megaestructura", "mision": "Misión", "movimiento": "Movimiento",
	"nombre": "Cambio de nombre", "obra": "Obra", "ocupacion": "Ocupación", "origen": "Origen", "poblacion": "Población", "protesta": "Protesta",
	"reconstruccion": "Reconstrucción", "reforma": "Reforma", "represion": "Represión", "revuelta": "Revuelta", "ruina": "Ruina", "ruta": "Ruta",
	"salvamento": "Salvamento", "secesion": "Secesión", "sucesion": "Sucesión", "suministro": "Suministro", "tecnologia": "Tecnología",
	"construir_prototipo": "Construir un prototipo", "tratado": "Tratado", "tratado_roto": "Tratado roto", "victoria": "Victoria", "ascension": "Trascendencia", "constitucion": "Constitución",
	"derechos": "Derechos", "nave_retirada": "Nave retirada", "mensaje_enviado": "Mensaje enviado", "arcas_lanzadas": "Arcas lanzadas",
	"exodo_cosmico": "Éxodo cósmico", "fragmentos_orbitales": "Fragmentos en órbita", "ia_reconocida": "Inteligencia artificial reconocida",
	"asteroide_reservado": "Asteroide reservado", "mapa": "Mapa", "mapa_regiones": "Mapa de regiones", "archivo": "Archivo", "temporal": "Efecto temporal",
	# --- Causas de un rendimiento bajo o de una parada ---
	"trabajadores": "Faltan trabajadores", "entradas": "Faltan materiales de entrada", "yacimiento": "Yacimiento", "condicion": "Mal estado del edificio",
	"apagado": "Está apagado", "ruta_interrumpida": "Ruta interrumpida", "materiales_obra": "Faltan materiales", "mano_de_obra": "Falta mano de obra",
	"astillero": "Falta capacidad de astillero", "recurso": "Recurso", "bandera": "Hito",
	"fondo": "Fondo del mar", "social": "Social", "solar": "Solar", "ve": "Vista",
	# --- Grupos de rasgos ---
	"metabolismo_grupo": "Metabolismo", "estructura_grupo": "Estructura",
}

# Prefijos de claves compuestas «prefijo:detalle».
PREFIJOS: dict[str, str] = {
	"recurso": "Recurso", "yacimiento": "Yacimiento", "bandera": "Hito", "entradas": "Faltan materiales de entrada", "materiales": "Faltan materiales",
	"ruta_interrumpida": "Ruta interrumpida", "categoria": "Categoría", "tarea": "Tarea",
}


def legible(clave: str) -> str:
	"""Nombre traducido de una clave interna. Nunca falla: lo desconocido se devuelve con espacios."""
	clave = str(clave)
	if not clave:
		return ""
	if clave in NOMBRES:
		return tr(NOMBRES[clave])
	from . import textos
	ausente = textos.nombre_ausente(clave)
	if ausente:
		return ausente
	if ":" in clave:
		prefijo, detalle = clave.split(":", 1)
		detalles = ", ".join(legible(parte) for parte in detalle.split(",") if parte)
		return f"{tr(PREFIJOS[prefijo]) if prefijo in PREFIJOS else legible(prefijo)}: {detalles}"
	if clave.startswith("soc_") and clave[4:] in NOMBRES:
		return tr("{efecto} de la civilización", efecto=tr(NOMBRES[clave[4:]]))
	# Muchas claves son identificadores de contenido («metales»): su nombre con mayúscula suele estar en el catálogo.
	suelta = clave.replace("_", " ")
	con_mayuscula = suelta.capitalize()
	traducida = tr(con_mayuscula)
	return traducida if traducida != con_mayuscula else tr(suelta)
