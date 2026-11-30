"""Catálogo único de sonidos del juego.

De aquí salen el pack sintetizado, la pantalla «Aprender los sonidos», la guía para quien hace
packs y las pruebas. Un sonido nuevo se añade aquí (y su receta en ``sintesis``); todos los
packs deben tener exactamente estos nombres de archivo.

Los nombres y las descripciones van en español y se traducen por texto de origen con ``tr``.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..nucleo.i18n import es


@dataclass(frozen=True)
class Sonido:
	"""Ficha de un sonido: su archivo es ``<id>.ogg``."""

	id: str
	grupo: str
	nombre: str
	descripcion: str
	bucle: bool = False
	segundos: float = 0.5
	# Bus del mezclador. Vacío = el de su grupo. Lo usan los sonidos que aportan los mods.
	bus: str = ""


# Grupos en el orden en que se aprenden: primero lo que orienta.
GRUPOS: dict[str, str] = {
	"guia": es("Guías de orientación"),
	"aviso": es("Avisos del juego"),
	"interfaz": es("Sonidos de la interfaz"),
	"ambiente_era": es("Ambientes de cada era"),
	"ambiente_lugar": es("Ambientes de lugares"),
}

# Bus del mezclador por grupo.
BUS_DE_GRUPO: dict[str, str] = {
	"guia": "guia", "aviso": "avisos", "interfaz": "interfaz", "ambiente_era": "ambiente", "ambiente_lugar": "ambiente",
}

_LISTA: list[Sonido] = [
	# --- Guías de orientación (sagradas: no cambian entre versiones ni en los packs) ---
	Sonido("guia_cerca", "guia", es("Objeto cercano"), es("Lo que tienes seleccionado en el explorador está cerca. Dos toques agudos y rápidos."), False, 0.25),
	Sonido("guia_lejos", "guia", es("Objeto lejano"), es("Lo seleccionado está lejos. Un toque grave y largo."), False, 0.45),
	Sonido("guia_destino", "guia", es("Destino marcado"), es("Has llegado al destino marcado o lo tienes seleccionado. Tres notas que suben."), False, 0.5),
	Sonido("guia_habitable", "guia", es("Mundo habitable"), es("El cuerpo seleccionado es habitable para tu especie. Acorde cálido."), False, 0.6),
	Sonido("guia_hostil", "guia", es("Mundo hostil"), es("El cuerpo seleccionado es hostil para tu especie. Intervalo áspero y grave."), False, 0.6),
	Sonido("guia_desconocido", "guia", es("Sin explorar"), es("Aún no conoces lo que hay ahí. Un soplo hueco."), False, 0.5),
	Sonido("nivel_subir", "guia", es("Subir de nivel"), es("Pasas a una escala mayor: de planeta a sistema, de sistema a galaxia. Barrido que sube."), False, 0.35),
	Sonido("nivel_bajar", "guia", es("Bajar de nivel"), es("Entras en una escala menor: de galaxia a sistema, de sistema a planeta. Barrido que baja."), False, 0.35),
	# --- Avisos ---
	Sonido("aviso_normal", "aviso", es("Aviso normal"), es("Ha ocurrido algo que conviene saber. Una nota suave."), False, 0.3),
	Sonido("aviso_importante", "aviso", es("Aviso importante"), es("Ha ocurrido algo importante. Dos notas claras."), False, 0.45),
	Sonido("aviso_critico", "aviso", es("Aviso crítico"), es("Algo exige tu atención ahora. Tres golpes graves e insistentes."), False, 0.8),
	Sonido("exito", "aviso", es("Éxito"), es("La orden se ha cumplido. Arpegio breve que sube."), False, 0.4),
	Sonido("error", "aviso", es("Error"), es("La orden no se puede cumplir. Zumbido grave que baja."), False, 0.4),
	Sonido("construccion_terminada", "aviso", es("Construcción terminada"), es("Una obra ha terminado. Dos martillazos y una nota."), False, 0.7),
	Sonido("tecnologia", "aviso", es("Avance tecnológico"), es("Una tecnología da un paso. Destello cristalino que sube."), False, 0.8),
	Sonido("descubrimiento", "aviso", es("Descubrimiento"), es("Se ha descubierto algo nuevo. Campanas abiertas."), False, 0.9),
	Sonido("crisis", "aviso", es("Crisis"), es("Se anuncia o estalla una crisis. Sirena lenta y grave."), False, 1.2),
	Sonido("guerra", "aviso", es("Guerra"), es("Estalla una guerra o hay un combate. Tambores y un cuerno."), False, 1.2),
	Sonido("paz", "aviso", es("Paz"), es("Se firma la paz. Acorde sereno que se abre."), False, 1.2),
	Sonido("tratado", "aviso", es("Tratado"), es("Se firma o cambia un tratado. Dos notas que se responden."), False, 0.7),
	Sonido("fundacion", "aviso", es("Fundación"), es("Nace un asentamiento o una colonia. Nota grave y acorde que crece."), False, 0.9),
	Sonido("extincion", "aviso", es("Extinción"), es("Un linaje o una población desaparece. Notas que caen y se apagan."), False, 1.2),
	Sonido("mutacion", "aviso", es("Mutación"), es("Un linaje cambia. Burbujeo que se retuerce."), False, 0.6),
	Sonido("era_nueva", "aviso", es("Nueva era"), es("Tu civilización entra en una era nueva. Fanfarria amplia."), False, 2.2),
	Sonido("lanzamiento", "aviso", es("Lanzamiento"), es("Despega una nave o una misión. Rugido que sube."), False, 1.5),
	Sonido("llegada", "aviso", es("Llegada"), es("Una nave o una misión llega a su destino. Barrido que baja y una nota."), False, 1.0),
	Sonido("comercio", "aviso", es("Comercio"), es("Se abre o cambia una ruta comercial. Tintineo de monedas."), False, 0.5),
	Sonido("dinero", "aviso", es("Dinero"), es("Cambia el tesoro de forma notable. Una moneda."), False, 0.3),
	Sonido("protesta", "aviso", es("Protesta"), es("Hay descontento, huelgas o disturbios. Murmullo agitado."), False, 1.0),
	Sonido("eleccion", "aviso", es("Elección"), es("Hay elecciones o una sucesión. Mazo y tres notas."), False, 0.8),
	Sonido("megaestructura", "aviso", es("Megaestructura"), es("Avanza o termina un proyecto colosal. Acorde enorme y grave."), False, 1.8),
	Sonido("contacto", "aviso", es("Contacto"), es("Primer contacto con otra civilización. Señal extraña de cinco notas."), False, 1.4),
	Sonido("hambre", "aviso", es("Hambre"), es("Falta alimento en algún lugar. Dos notas huecas que bajan."), False, 0.7),
	Sonido("epidemia", "aviso", es("Epidemia"), es("Se extiende una enfermedad. Pulso irregular y turbio."), False, 0.9),
	Sonido("victoria", "aviso", es("Victoria"), es("Has alcanzado un objetivo de victoria. Fanfarria brillante."), False, 2.5),
	# --- Interfaz ---
	Sonido("menu_mover", "interfaz", es("Mover"), es("Cambias de opción en una lista o un menú."), False, 0.05),
	Sonido("menu_borde", "interfaz", es("Borde"), es("Has llegado al principio o al final de una lista."), False, 0.1),
	Sonido("menu_ok", "interfaz", es("Aceptar"), es("Aceptas o entras. Dos notas que suben."), False, 0.15),
	Sonido("menu_atras", "interfaz", es("Volver"), es("Vuelves o cancelas. Dos notas que bajan."), False, 0.15),
	Sonido("menu_ajuste", "interfaz", es("Ajuste"), es("Cambias un valor."), False, 0.06),
	Sonido("pestana", "interfaz", es("Cambio de pestaña"), es("Pasas a otra sección de la ventana."), False, 0.12),
	Sonido("abrir_dialogo", "interfaz", es("Abrir diálogo"), es("Se abre una ventana o un diálogo."), False, 0.2),
	Sonido("cerrar_dialogo", "interfaz", es("Cerrar diálogo"), es("Se cierra una ventana o un diálogo."), False, 0.2),
	Sonido("turno_inicio", "interfaz", es("Empieza el turno"), es("El tiempo empieza a avanzar."), False, 0.3),
	Sonido("turno_fin", "interfaz", es("Termina el turno"), es("El turno ha terminado y puedes dar órdenes."), False, 0.3),
	Sonido("guardado", "interfaz", es("Partida guardada"), es("La partida se ha guardado."), False, 0.4),
	Sonido("cargado", "interfaz", es("Partida cargada"), es("La partida se ha cargado."), False, 0.4),
	Sonido("marca", "interfaz", es("Marca en el registro"), es("Has dejado una marca en el registro para avisar de un fallo."), False, 0.2),
	Sonido("progreso", "interfaz", es("Progreso"), es("Una tarea larga sigue avanzando."), False, 0.08),
	Sonido("busqueda_sin_resultados", "interfaz", es("Búsqueda sin resultados"), es("La búsqueda no ha encontrado nada."), False, 0.3),
	Sonido("casilla_si", "interfaz", es("Casilla marcada"), es("Has marcado una casilla."), False, 0.08),
	Sonido("casilla_no", "interfaz", es("Casilla desmarcada"), es("Has desmarcado una casilla."), False, 0.08),
	Sonido("arbol_expandir", "interfaz", es("Expandir"), es("Despliegas una rama de un árbol."), False, 0.12),
	Sonido("arbol_contraer", "interfaz", es("Contraer"), es("Pliegas una rama de un árbol."), False, 0.12),
	Sonido("texto_tecla", "interfaz", es("Tecla al escribir"), es("Has escrito un carácter en un campo de texto."), False, 0.03),
	Sonido("texto_borrar", "interfaz", es("Borrar al escribir"), es("Has borrado un carácter en un campo de texto."), False, 0.05),
	Sonido("lista_columna", "interfaz", es("Cambio de columna"), es("Pasas a otra columna de una tabla."), False, 0.06),
	# --- Ambientes por era (bucles) ---
	Sonido("amb_cosmogenesis", "ambiente_era", es("Ambiente: cosmogénesis"), es("Mar primitivo, burbujas y un rumor volcánico."), True, 16.0),
	Sonido("amb_evolucion", "ambiente_era", es("Ambiente: evolución"), es("Agua viva, chapoteos y zumbidos de vida temprana."), True, 16.0),
	Sonido("amb_primitiva", "ambiente_era", es("Ambiente: sociedades primitivas"), es("Fuego que crepita, viento y un tambor lejano."), True, 16.0),
	Sonido("amb_antigua", "ambiente_era", es("Ambiente: civilizaciones antiguas"), es("Mercado lejano, campanas y viento."), True, 16.0),
	Sonido("amb_industrial", "ambiente_era", es("Ambiente: industrialización"), es("Máquinas de vapor, martillos y resoplidos."), True, 16.0),
	Sonido("amb_contemporanea", "ambiente_era", es("Ambiente: era contemporánea"), es("Zumbido eléctrico de ciudad y pitidos de datos."), True, 16.0),
	Sonido("amb_orbital", "ambiente_era", es("Ambiente: era orbital"), es("Sala de control: ventilación y telemetría."), True, 16.0),
	Sonido("amb_interplanetaria", "ambiente_era", es("Ambiente: era interplanetaria"), es("Interior de nave: reactor grave y señales."), True, 16.0),
	Sonido("amb_interestelar", "ambiente_era", es("Ambiente: era interestelar"), es("Vacío profundo con ecos lentos."), True, 16.0),
	Sonido("amb_galactica", "ambiente_era", es("Ambiente: era galáctica"), es("Coro lejano de señales y un pulso amplio."), True, 16.0),
	Sonido("amb_intergalactica", "ambiente_era", es("Ambiente: era intergaláctica"), es("Inmensidad: notas muy graves y brillos dispersos."), True, 16.0),
	Sonido("amb_trascendencia", "ambiente_era", es("Ambiente: trascendencia"), es("Armónicos cristalinos que flotan."), True, 16.0),
	# --- Ambientes por lugar (bucles) ---
	Sonido("amb_oceano", "ambiente_lugar", es("Ambiente: océano"), es("Olas que van y vienen."), True, 14.0),
	Sonido("amb_bosque", "ambiente_lugar", es("Ambiente: bosque"), es("Hojas al viento y trinos."), True, 14.0),
	Sonido("amb_desierto", "ambiente_lugar", es("Ambiente: desierto"), es("Viento seco y arena."), True, 14.0),
	Sonido("amb_hielo", "ambiente_lugar", es("Ambiente: hielo"), es("Viento helado y crujidos."), True, 14.0),
	Sonido("amb_ciudad", "ambiente_lugar", es("Ambiente: ciudad"), es("Rumor de gente y actividad."), True, 14.0),
	Sonido("amb_estacion", "ambiente_lugar", es("Ambiente: estación espacial"), es("Ventilación constante y pitidos tranquilos."), True, 14.0),
	Sonido("amb_vacio", "ambiente_lugar", es("Ambiente: vacío"), es("Casi silencio, con un tono muy grave."), True, 14.0),
]

SONIDOS: dict[str, Sonido] = {s.id: s for s in _LISTA}
# Los del juego, sin los que añadan los mods: un mod nunca puede pisar ninguno de estos.
SONIDOS_BASE: frozenset[str] = frozenset(SONIDOS)
# Sonidos añadidos por los mods activos (los gestiona ``mods_audio``). No forman parte de los packs.
_EXTRA: list[Sonido] = []
_GRUPOS_EXTRA: set[str] = set()

# Señales de orientación: ningún pack las sustituye, no sufren ducking ni se les roba el canal.
ORIENTACION: frozenset[str] = frozenset(s.id for s in _LISTA if s.grupo == "guia")

EXTENSION = ".ogg"
EXTENSIONES_ADMITIDAS = (".ogg", ".flac", ".wav", ".mp3")


def nombres() -> list[str]:
	"""Identificadores de todos los sonidos, en el orden del catálogo."""
	return [s.id for s in _LISTA]


def de_grupo(grupo: str) -> list[Sonido]:
	"""Sonidos de un grupo, en orden (los del juego y, en su grupo, los de los mods)."""
	return [s for s in _LISTA + _EXTRA if s.grupo == grupo]


def registrar_extra(sonidos: list[Sonido], grupos: dict[str, str]) -> None:
	"""Sustituye los sonidos aportados por mods. No toca los del juego ni afecta a los packs."""
	for anterior in _EXTRA:
		SONIDOS.pop(anterior.id, None)
	for grupo in _GRUPOS_EXTRA:
		GRUPOS.pop(grupo, None)
	_EXTRA[:] = [s for s in sonidos if s.id not in SONIDOS_BASE]
	_GRUPOS_EXTRA.clear()
	for sonido in _EXTRA:
		SONIDOS[sonido.id] = sonido
	for grupo, titulo in grupos.items():
		if grupo not in GRUPOS:
			GRUPOS[grupo] = titulo
			_GRUPOS_EXTRA.add(grupo)


def extra() -> list[Sonido]:
	"""Sonidos aportados por los mods activos."""
	return list(_EXTRA)


def es_bucle(nombre: str) -> bool:
	"""¿Es un sonido que se repite sin corte?"""
	sonido = SONIDOS.get(nombre)
	return bool(sonido and sonido.bucle)


def bus(nombre: str) -> str:
	"""Bus del mezclador por el que sale un sonido."""
	sonido = SONIDOS.get(nombre)
	if sonido and sonido.bus:
		return sonido.bus
	return BUS_DE_GRUPO.get(sonido.grupo, "interfaz") if sonido else "interfaz"
