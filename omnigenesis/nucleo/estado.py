"""Estado completo de una partida.

Es el contrato entre todos los sistemas: cada sistema lee y modifica estas clases y nada más.
Todo son ``dataclass`` con tipos que ``serial`` sabe guardar. Reglas:

- Las entidades se guardan en diccionarios por identificador y se refieren entre sí **por id**,
  nunca por objeto, para que guardar y cargar no duplique nada.
- Los identificadores los da ``Partida.nuevo_id`` y no se reutilizan.
- Las cantidades son existencias (lo que hay) salvo que el nombre diga ``flujo``.
- Nada de lo que hay aquí depende del idioma: los nombres propios se generan una vez y los
  textos de los hechos se guardan como plantilla en español más sus huecos.

Identificadores del universo (se generan bajo demanda, ver ``universo``):
``gal:G``, ``sis:G:S``, ``cue:G:S:C`` (cuerpo), ``reg:G:S:C:R`` (región de un cuerpo).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .version import VERSION, VERSION_ESQUEMA_PARTIDA

# Estados de una tecnología en una facción: del conocimiento a la adopción social.
TEC_INVESTIGANDO = "investigando"
TEC_CONOCIDA = "conocida"
TEC_PROTOTIPO = "prototipo"
TEC_PRODUCCION = "produccion"
TEC_ADOPTADA = "adoptada"
ORDEN_TEC = [TEC_INVESTIGANDO, TEC_CONOCIDA, TEC_PROTOTIPO, TEC_PRODUCCION, TEC_ADOPTADA]

# Prioridades de los avisos al jugador.
CRITICO = 3
IMPORTANTE = 2
NORMAL = 1
DETALLE = 0


@dataclass
class ConfigPartida:
	"""Reglas elegidas al crear la partida. No cambian después salvo las interrupciones."""

	dificultad: str = "normal"
	# Bonificaciones declaradas de la IA según la dificultad (1.0 = ninguna). Se enseñan al jugador.
	bonificacion_ia: float = 1.0
	modo_fisica: str = "simplificada"  # clasica | simplificada | ficcion
	ftl: bool = True
	determinista: bool = True
	num_rivales: int = 3
	crisis: str = "normal"  # ninguna | pocas | normal | muchas
	# ¿Pueden las demás civilizaciones declarar guerras por su cuenta? ninguna | normal
	guerras: str = "normal"
	falsos_positivos: float = 0.15
	victorias: list[str] = field(default_factory=list)
	interrumpir_desde: int = IMPORTANTE
	confirmaciones: bool = True
	autoguardado_cada: int = 5
	genero_jugador: int = 0
	nombre_jugador: str = ""


@dataclass
class Hecho:
	"""Un acontecimiento de la cronología. ``texto`` es una plantilla en español."""

	turno: int = 0
	anio: int = 0
	tipo: str = ""
	texto: str = ""
	huecos: dict[str, Any] = field(default_factory=dict)
	faccion: str = ""
	lugar: str = ""
	prioridad: int = NORMAL
	era: str = ""


@dataclass
class Aviso:
	"""Un hecho que se enseña al jugador en la bandeja de avisos."""

	id: int = 0
	turno: int = 0
	anio: int = 0
	categoria: str = ""
	texto: str = ""
	huecos: dict[str, Any] = field(default_factory=dict)
	prioridad: int = NORMAL
	leido: bool = False
	lugar: str = ""
	sonido: str = ""
	# Si pide una decisión: identificador del evento o la crisis y sus opciones.
	decision: str = ""
	repeticiones: int = 1


@dataclass
class Linaje:
	"""Una estirpe de seres vivos en la fase biológica; después, la especie de una facción."""

	id: str = ""
	nombre: str = ""
	rasgos: dict[str, int] = field(default_factory=dict)
	# Biomasa por hábitat (región). Unidad abstracta: «unidades de población».
	poblacion: dict[str, float] = field(default_factory=dict)
	variacion: float = 0.0
	ancestro: str = ""
	nacido_turno: int = 0
	extinto_turno: int = -1
	del_jugador: bool = False
	simbiontes: list[str] = field(default_factory=list)
	# Aptitud por hábitat en el último turno, con su explicación, para poder contarla.
	aptitud: dict[str, float] = field(default_factory=dict)
	tipo: str = "biologica"  # biologica | sintetica | exotica
	generacion: int = 0
	# Tipo de hábitat en el que el linaje se ha especializado (más apto allí, menos fuera).
	especializacion: str = ""


@dataclass
class Habitat:
	"""Una región de un cuerpo celeste. Sirve de hábitat y, más tarde, de región habitada."""

	id: str = ""
	nombre: str = ""
	tipo: str = ""  # id de la sección «habitats»
	medio: str = "terrestre"
	temperatura: float = 15.0
	luz: float = 0.5
	quimica: float = 0.2
	humedad: float = 0.5
	nutrientes: float = 100.0
	nutrientes_max: float = 100.0
	capacidad: float = 1000.0
	estabilidad: float = 0.8
	contaminacion: float = 0.0
	biodiversidad: float = 0.0
	# Yacimientos: recurso -> cantidad que queda. Lo renovable se regenera según la biosfera.
	yacimientos: dict[str, float] = field(default_factory=dict)
	vecinos: list[str] = field(default_factory=list)
	x: float = 0.0
	y: float = 0.0
	degradacion: float = 0.0
	# Tope al que se regeneran los yacimientos renovables (alimento, agua, madera, fibras).
	yacimientos_max: dict[str, float] = field(default_factory=dict)


@dataclass
class Biosfera:
	"""Vida y clima de un cuerpo celeste."""

	cuerpo: str = ""
	habitats: dict[str, Habitat] = field(default_factory=dict)
	linajes: dict[str, Linaje] = field(default_factory=dict)
	temperatura_media: float = 15.0
	oxigeno: float = 0.0
	co2: float = 0.3
	agua: float = 0.7
	# Desviación acumulada del clima causada por la industria o la terraformación.
	forzamiento: float = 0.0
	estacion: int = 0
	etapa_prebiotica: float = 0.0
	extinciones: int = 0
	# Avisos de catástrofes que se acercan: tipo -> turnos que faltan.
	amenazas: dict[str, int] = field(default_factory=dict)
	terraformacion: dict[str, float] = field(default_factory=dict)


@dataclass
class Cohortes:
	"""Población agregada por edades."""

	jovenes: float = 0.0
	adultos: float = 0.0
	mayores: float = 0.0

	def total(self) -> float:
		"""Población total."""
		return self.jovenes + self.adultos + self.mayores


@dataclass
class Obra:
	"""Una construcción en marcha. Los materiales se pagan según avanza, no al encargarla."""

	id: str = ""
	edificio: str = ""
	progreso: float = 0.0
	pagado: dict[str, float] = field(default_factory=dict)
	desmantelar: bool = False
	parada_por: str = ""
	ordenada_por: str = "jugador"
	# Unidades iguales que se levantan a la vez en esta obra.
	cantidad: int = 1
	# Modernización: edificio antiguo al que sustituye esta obra al terminar (vacío en una obra normal).
	sustituye: str = ""


@dataclass
class Edificado:
	"""Edificios de un tipo en un asentamiento."""

	cantidad: int = 0
	condicion: float = 1.0
	trabajadores: float = 0.0
	activo: bool = True
	# Rendimiento del último turno (0..1) y su causa, para explicar los cuellos de botella.
	rendimiento: float = 1.0
	causa: str = ""
	# Productividad del último turno (suelo, modificadores, obsolescencia): lo que rinde de verdad cada unidad de trabajo.
	productividad: float = 1.0


@dataclass
class Asentamiento:
	"""Un lugar habitado: campamento, aldea, ciudad, colonia, estación o hábitat artificial."""

	id: str = ""
	nombre: str = ""
	faccion: str = ""
	region: str = ""  # reg:... o cue:... para estaciones en órbita
	cuerpo: str = ""
	tipo: str = "campamento"
	fundado_turno: int = 0
	cohortes: Cohortes = field(default_factory=Cohortes)
	especies: dict[str, float] = field(default_factory=dict)  # linaje -> fracción de la población
	cultura: str = ""
	salud: float = 0.5
	educacion: float = 0.0
	bienestar: float = 0.5
	desigualdad: float = 0.2
	inventario: dict[str, float] = field(default_factory=dict)
	edificios: dict[str, Edificado] = field(default_factory=dict)
	obras: list[Obra] = field(default_factory=list)
	# Reparto del trabajo: tarea o edificio -> prioridad (más alto, antes se cubre).
	prioridades: dict[str, int] = field(default_factory=dict)
	precios: dict[str, float] = field(default_factory=dict)
	# Flujos del último turno: recurso -> {producido, consumido, importado, exportado, perdido}.
	flujos: dict[str, dict[str, float]] = field(default_factory=dict)
	carencias: dict[str, float] = field(default_factory=dict)
	causas: dict[str, str] = field(default_factory=dict)
	energia_generada: float = 0.0
	energia_pedida: float = 0.0
	autonomia: float = 0.0
	descontento: float = 0.0
	gobernador: str = ""  # id de una política de automatización, o vacío
	soporte_vital: float = 1.0  # 1 = ambiente habitable sin ayuda
	abandonado: bool = False
	desempleo: float = 0.0
	guarnicion: dict[str, float] = field(default_factory=dict)
	fortificacion: float = 0.0
	turnos_sin_suministro: int = 0
	sector: str = ""
	# Trabajadores que la economía ha reservado este turno para las obras.
	mano_obras: float = 0.0
	# Fracción de cada necesidad cubierta en el último turno: recurso -> 0..1.
	cobertura: dict[str, float] = field(default_factory=dict)


@dataclass
class EstadoTec:
	"""Situación de una tecnología en una facción."""

	estado: str = TEC_INVESTIGANDO
	progreso: float = 0.0
	adopcion: float = 0.0
	origen: str = "propia"  # propia | difusion | tratado | espionaje | ingenieria_inversa | hallazgo


@dataclass
class GrupoInteres:
	"""Partido, estamento o facción interna con su peso y su satisfacción."""

	apoyo: float = 0.0
	satisfaccion: float = 0.5
	radicalizacion: float = 0.0


@dataclass
class Politica:
	"""Permisos y límites de una automatización (gobernador, comandante, comerciante...)."""

	id: str = ""
	nombre: str = ""
	ambito: str = "asentamiento"  # asentamiento | sector | investigacion | comercio | exploracion | logistica | flotas | diplomacia
	objetivos: list[str] = field(default_factory=list)
	permisos: dict[str, bool] = field(default_factory=dict)
	presupuesto: float = 0.0
	gastado: float = 0.0
	prioridades: dict[str, int] = field(default_factory=dict)
	excepciones: list[str] = field(default_factory=list)
	activa: bool = True
	historial: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Relacion:
	"""Lo que una facción piensa de otra. No es simétrica."""

	contacto: bool = False
	traduccion: float = 0.0
	confianza: float = 0.0
	opinion: float = 0.0
	amenaza: float = 0.0
	en_guerra: bool = False
	# Memoria: promesas rotas, ayudas, agravios. Cada entrada {turno, tipo, peso}.
	memoria: list[dict[str, Any]] = field(default_factory=list)
	ultimo_trato_turno: int = -999


@dataclass
class Faccion:
	"""Una civilización: la del jugador o una gobernada por la IA."""

	id: str = ""
	nombre: str = ""
	gentilicio: str = ""
	es_jugador: bool = False
	linaje: str = ""
	cultura: str = ""
	era: str = "primitiva"
	era_maxima: str = "primitiva"
	gobierno: str = ""
	gobernante: str = ""
	turno_sucesion: int = 0
	leyes: list[str] = field(default_factory=list)
	tecnologias: dict[str, EstadoTec] = field(default_factory=dict)
	investigando: list[str] = field(default_factory=list)
	# Reparto del esfuerzo investigador entre ciencia básica y aplicada (0..1 a la básica).
	reparto_basica: float = 0.5
	conocimiento_basico: float = 0.0
	tesoro: float = 0.0
	deuda: float = 0.0
	inflacion: float = 0.0
	impuestos: float = 0.15
	gasto: dict[str, float] = field(default_factory=dict)
	legitimidad: float = 0.6
	corrupcion: float = 0.1
	estabilidad: float = 0.7
	grupos: dict[str, GrupoInteres] = field(default_factory=dict)
	relaciones: dict[str, Relacion] = field(default_factory=dict)
	reputacion: float = 0.0
	perfil_ia: str = ""
	# Conocimiento del universo: id -> nivel (1 detectado, 2 cartografiado, 3 estudiado).
	conocido: dict[str, int] = field(default_factory=dict)
	politicas: dict[str, Politica] = field(default_factory=dict)
	capital: str = ""
	viva: bool = True
	exiliada: bool = False
	# Modificadores ya sumados (gobierno, leyes, tecnologías, rasgos...). Se recalculan cada turno.
	modificadores: dict[str, float] = field(default_factory=dict)
	banderas: dict[str, Any] = field(default_factory=dict)
	puntuacion: dict[str, float] = field(default_factory=dict)
	origen_faccion: str = ""  # de qué facción se escindió, para las genealogías
	ascension: str = ""  # camino elegido en la trascendencia
	ingresos_ultimo: dict[str, float] = field(default_factory=dict)
	gastos_ultimo: dict[str, float] = field(default_factory=dict)


@dataclass
class Ruta:
	"""Ruta de suministro o de comercio entre dos asentamientos."""

	id: str = ""
	origen: str = ""
	destino: str = ""
	faccion: str = ""
	tipo: str = "terrestre"  # terrestre | maritima | aerea | orbital | interplanetaria | interestelar
	capacidad: float = 0.0
	# Qué se pide llevar: recurso -> cantidad por turno desde el origen. Vacío = lo que falte en destino.
	carga: dict[str, float] = field(default_factory=dict)
	activa: bool = True
	interrumpida_por: str = ""
	tratado: str = ""
	movido_ultimo: dict[str, float] = field(default_factory=dict)
	turnos_viaje: int = 1
	en_transito: list[dict[str, Any]] = field(default_factory=list)
	automatica: bool = True


@dataclass
class Diseno:
	"""Diseño de nave, sonda o estación hecho por componentes."""

	id: str = ""
	nombre: str = ""
	faccion: str = ""
	componentes: dict[str, int] = field(default_factory=dict)
	proposito: str = ""
	# Cifras calculadas por ``ingenieria.evaluar`` y guardadas para consultarlas rápido.
	cifras: dict[str, float] = field(default_factory=dict)
	valido: bool = False
	problemas: list[str] = field(default_factory=list)
	prototipo_hecho: bool = False
	retirado: bool = False
	# Explicaciones de ``problemas`` y avisos con sus huecos: [{texto, huecos}].
	detalle: list[dict[str, Any]] = field(default_factory=list)
	coste: dict[str, float] = field(default_factory=dict)


@dataclass
class Nave:
	"""Una nave o un grupo de naves iguales."""

	id: str = ""
	nombre: str = ""
	faccion: str = ""
	diseno: str = ""
	cantidad: int = 1
	lugar: str = ""  # asentamiento, cuerpo o sistema donde está
	estado: float = 1.0
	combustible: float = 1.0
	suministros: float = 1.0
	carga: dict[str, float] = field(default_factory=dict)
	pasajeros: float = 0.0
	mision: str = ""
	moral: float = 0.7
	experiencia: float = 0.0
	# La nave espera en órbita (ha llegado de un viaje): para volver a salir no hay que subirla desde la superficie.
	en_orbita: bool = False


@dataclass
class Mision:
	"""Un viaje con un propósito: explorar, colonizar, abastecer, rescatar, atacar..."""

	id: str = ""
	tipo: str = ""
	faccion: str = ""
	naves: list[str] = field(default_factory=list)
	origen: str = ""
	destino: str = ""
	turnos_total: int = 1
	turnos_hechos: int = 0
	estado: str = "en_camino"  # preparando | en_camino | en_destino | regresando | completada | fracasada
	datos: dict[str, Any] = field(default_factory=dict)
	informe: list[str] = field(default_factory=list)
	ordenada_por: str = "jugador"


@dataclass
class Ejercito:
	"""Fuerzas de un dominio (tierra, mar, aire) acantonadas o en campaña."""

	id: str = ""
	nombre: str = ""
	faccion: str = ""
	lugar: str = ""
	unidades: dict[str, float] = field(default_factory=dict)
	moral: float = 0.7
	preparacion: float = 0.5
	suministro: float = 1.0
	experiencia: float = 0.0
	objetivo: str = ""
	postura: str = "defender"  # defender | atacar | retirarse
	turnos_marcha: int = 0
	# Asentamiento propio del que salió y del que se abastece en campaña.
	base: str = ""


@dataclass
class Conflicto:
	"""Una guerra entre facciones, con sus objetivos y su desgaste."""

	id: str = ""
	nombre: str = ""
	agresor: str = ""
	defensor: str = ""
	aliados_agresor: list[str] = field(default_factory=list)
	aliados_defensor: list[str] = field(default_factory=list)
	objetivo: str = ""
	inicio_turno: int = 0
	fin_turno: int = -1
	cansancio: dict[str, float] = field(default_factory=dict)
	bajas: dict[str, float] = field(default_factory=dict)
	informes: list[dict[str, Any]] = field(default_factory=list)
	resultado: str = ""
	civil: bool = False
	# Asentamientos ocupados durante la guerra: id -> facción a la que pertenecían.
	ocupados: dict[str, str] = field(default_factory=dict)
	# Batallas ganadas por cada facción, para la puntuación de guerra.
	victorias: dict[str, float] = field(default_factory=dict)
	# Si el nombre es una plantilla en español («Guerra civil de {faccion}»), aquí van sus huecos.
	nombre_huecos: dict[str, Any] = field(default_factory=dict)


@dataclass
class Tratado:
	"""Un acuerdo entre facciones."""

	id: str = ""
	tipo: str = ""
	partes: list[str] = field(default_factory=list)
	inicio_turno: int = 0
	duracion: int = 0  # 0 = indefinido
	terminos: dict[str, Any] = field(default_factory=dict)
	vigente: bool = True
	roto_por: str = ""
	fin_turno: int = -1


@dataclass
class Propuesta:
	"""Una oferta diplomática pendiente de respuesta."""

	id: str = ""
	de: str = ""
	para: str = ""
	tipo: str = ""
	ofrece: dict[str, Any] = field(default_factory=dict)
	pide: dict[str, Any] = field(default_factory=dict)
	turno: int = 0
	estado: str = "pendiente"  # pendiente | aceptada | rechazada | contraoferta | caducada
	motivo: str = ""
	respuesta_a: str = ""


@dataclass
class Megaproyecto:
	"""Una megaestructura en construcción o ya terminada."""

	id: str = ""
	tipo: str = ""
	nombre: str = ""
	faccion: str = ""
	lugar: str = ""
	fase: int = 0
	progreso: float = 0.0
	pagado: dict[str, float] = field(default_factory=dict)
	terminado: bool = False
	condicion: float = 1.0
	parado_por: str = ""
	origen_recursos: str = ""  # asentamiento que aporta los materiales
	incidentes: int = 0


@dataclass
class CrisisActiva:
	"""Una crisis anunciada o en curso."""

	id: str = ""
	tipo: str = ""
	faccion: str = ""
	lugar: str = ""
	turnos_aviso: int = 0
	turnos_restantes: int = 0
	gravedad: float = 1.0
	preparacion: float = 0.0
	respuesta: str = ""
	activa: bool = False
	resuelta: bool = False
	inicio_turno: int = 0


@dataclass
class Dominio:
	"""Región lejana agregada (otra galaxia, un sector autónomo): no se simula ciudad a ciudad."""

	id: str = ""
	nombre: str = ""
	faccion: str = ""
	galaxia: str = ""
	poblacion: float = 0.0
	industria: float = 0.0
	ciencia: float = 0.0
	energia: float = 0.0
	autonomia: float = 0.2
	divergencia: float = 0.0
	lealtad: float = 0.8
	retardo: int = 1  # turnos que tarda una orden o una noticia en llegar
	ordenes_en_camino: list[dict[str, Any]] = field(default_factory=list)
	politica: str = "equilibrio"
	sistemas: int = 1
	existencias: dict[str, float] = field(default_factory=dict)
	independiente: bool = False
	fundado_turno: int = 0
	cultura: str = ""
	# Resumen de lo agregado (asentamientos y edificios) para poder desagregar sin inventar.
	resumen: dict[str, Any] = field(default_factory=dict)
	turnos_desleal: int = 0


@dataclass
class Hallazgo:
	"""Algo encontrado al explorar: anomalía, ruina, señal. Puede ser un falso positivo."""

	id: str = ""
	tipo: str = ""
	lugar: str = ""
	descubridor: str = ""
	turno: int = 0
	certeza: float = 0.5
	estudiado: float = 0.0
	real: bool = True
	resuelto: bool = False


@dataclass
class Partida:
	"""Todo lo que hay que guardar para continuar exactamente donde se dejó."""

	version_esquema: int = VERSION_ESQUEMA_PARTIDA
	version_juego: str = VERSION
	nombre: str = ""
	semilla: int = 0
	turno: int = 0
	anio: int = 0
	fase: str = "biologica"  # biologica | social
	era_mundo: str = "cosmogenesis"
	escenario: str = ""
	config: ConfigPartida = field(default_factory=ConfigPartida)
	azar_estado: list[Any] = field(default_factory=list)
	mods_activos: list[str] = field(default_factory=list)
	jugador: str = ""  # id de la facción del jugador (fase social)
	linaje_jugador: str = ""
	cuerpo_natal: str = ""
	sistema_natal: str = ""
	biosferas: dict[str, Biosfera] = field(default_factory=dict)
	facciones: dict[str, Faccion] = field(default_factory=dict)
	asentamientos: dict[str, Asentamiento] = field(default_factory=dict)
	rutas: dict[str, Ruta] = field(default_factory=dict)
	disenos: dict[str, Diseno] = field(default_factory=dict)
	naves: dict[str, Nave] = field(default_factory=dict)
	misiones: dict[str, Mision] = field(default_factory=dict)
	ejercitos: dict[str, Ejercito] = field(default_factory=dict)
	conflictos: dict[str, Conflicto] = field(default_factory=dict)
	tratados: dict[str, Tratado] = field(default_factory=dict)
	propuestas: dict[str, Propuesta] = field(default_factory=dict)
	megaproyectos: dict[str, Megaproyecto] = field(default_factory=dict)
	crisis: dict[str, CrisisActiva] = field(default_factory=dict)
	dominios: dict[str, Dominio] = field(default_factory=dict)
	hallazgos: dict[str, Hallazgo] = field(default_factory=dict)
	historia: list[Hecho] = field(default_factory=list)
	avisos: list[Aviso] = field(default_factory=list)
	ordenes_pendientes: list[dict[str, Any]] = field(default_factory=list)
	registro_ordenes: list[dict[str, Any]] = field(default_factory=list)
	contadores: dict[str, int] = field(default_factory=dict)
	estadisticas: list[dict[str, Any]] = field(default_factory=list)
	# Cambios hechos a cuerpos generados (terraformación, agotamiento): id -> campos cambiados.
	cuerpos_cambiados: dict[str, dict[str, Any]] = field(default_factory=dict)
	eventos_vistos: list[str] = field(default_factory=list)
	decisiones_pendientes: dict[str, dict[str, Any]] = field(default_factory=dict)
	tutorial: dict[str, Any] = field(default_factory=dict)
	banderas: dict[str, Any] = field(default_factory=dict)
	terminada: bool = False
	# Colas de astillero: asentamiento -> pedidos de construcción de naves.
	astilleros: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
	# Restos recuperables de naves y colonias perdidas: id -> ficha.
	restos: dict[str, dict[str, Any]] = field(default_factory=dict)

	def nuevo_id(self, prefijo: str) -> str:
		"""Identificador único y estable: ``ase7``, ``fac2``... Nunca se reutiliza."""
		numero = self.contadores.get(prefijo, 0) + 1
		self.contadores[prefijo] = numero
		return f"{prefijo}{numero}"

	def faccion_jugador(self) -> Faccion | None:
		"""Facción del jugador, o ``None`` en la fase biológica."""
		return self.facciones.get(self.jugador)

	def asentamientos_de(self, faccion: str) -> list[Asentamiento]:
		"""Asentamientos vivos de una facción, en orden estable."""
		return [a for a in self.asentamientos.values() if a.faccion == faccion and not a.abandonado]

	def biosfera_natal(self) -> Biosfera | None:
		"""Biosfera del mundo de origen."""
		return self.biosferas.get(self.cuerpo_natal)
