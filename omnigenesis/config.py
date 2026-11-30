"""Opciones del jugador.

Viven en ``data/config/opciones.json`` (``opciones.omd``, protegido, en el juego compilado: no se
editan a mano). Cada opción se **declara** una sola vez en ``OPCIONES``
con su clave ``seccion.clave``, su tipo, sus límites, su valor de serie, su etiqueta y su ayuda:
de esa declaración salen la validación, el diálogo de opciones y la ayuda contextual.

Garantías:

- **Carga tolerante**: una clave que falta toma su valor de serie; un valor de tipo erróneo o
  fuera de rango se sustituye por el de serie; un archivo corrupto se aparta
  (``.roto``) y se recupera la copia ``opciones.bak``.
- **Escritura atómica**: ``cifrado.escribir_json`` escribe en un temporal y sustituye; antes se
  guarda la copia.
- **Hilos**: todo acceso pasa por un candado; los oyentes se llaman fuera de él.
- **Migraciones**: ``MIGRACIONES`` renombra claves de versiones anteriores.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .nucleo import cifrado, rutas
from .nucleo.i18n import es

log = logging.getLogger(__name__)

VERSION_CONFIG = 1
ARCHIVO = "opciones.json"

SI_NO = "si_no"
ENTERO = "entero"
DECIMAL = "decimal"
OPCION = "opcion"
TEXTO = "texto"
LISTA = "lista"
MAPA = "mapa"


@dataclass(frozen=True)
class Opcion:
	"""Declaración de una opción."""

	clave: str
	tipo: str
	de_serie: Any
	etiqueta: str
	ayuda: str = ""
	minimo: float | None = None
	maximo: float | None = None
	paso: float = 1.0
	# Para ``opcion``: pares (valor, etiqueta). Vacío = cualquier texto (lista que se llena en ejecución).
	opciones: tuple[tuple[str, str], ...] = ()
	reinicio: bool = False
	# Las opciones ocultas no salen en el diálogo (las gestiona otra pantalla).
	oculta: bool = False

	@property
	def seccion(self) -> str:
		"""Sección a la que pertenece («sonido», «voz»...)."""
		return self.clave.split(".", 1)[0]


SECCIONES: dict[str, str] = {
	"general": es("General"),
	"voz": es("Voz y lector de pantalla"),
	"sonido": es("Sonido y música"),
	"narracion": es("Narración"),
	"juego": es("Juego"),
	"accesibilidad": es("Accesibilidad"),
	"actualizaciones": es("Actualizaciones y componentes"),
	"teclado": es("Teclado"),
	"registro": es("Registro para informar de fallos"),
	"mods": es("Mods"),
}

# Acciones con atajo configurable: acción -> (etiqueta, atajo de serie). La interfaz añade las
# suyas con ``registrar_atajo`` antes de cargar las opciones.
ATAJOS: dict[str, tuple[str, str]] = {
	"turno_siguiente": (es("Pasar al turno siguiente"), "Ctrl+Intro"),
	"avance_automatico": (es("Activar o detener el avance automático"), "Ctrl+Espacio"),
	"guardar": (es("Guardar la partida"), "Ctrl+S"),
	"guardado_rapido": (es("Guardado rápido"), "F6"),
	"cargar": (es("Cargar una partida"), "Ctrl+O"),
	"avisos": (es("Ir a la bandeja de avisos"), "Ctrl+B"),
	"resumen": (es("Decir el resumen de la situación"), "Ctrl+R"),
	"cronologia": (es("Abrir la cronología"), "Ctrl+K"),
	"buscar": (es("Buscar"), "Ctrl+F"),
	"ayuda_contextual": (es("Ayuda del control enfocado"), "Ctrl+F1"),
	"manual": (es("Abrir el manual"), "F1"),
	"repetir": (es("Repetir lo último que se ha dicho"), "Ctrl+Mayús+R"),
	"historial_anterior": (es("Mensaje anterior del historial de voz"), "Ctrl+RePág"),
	"historial_siguiente": (es("Mensaje siguiente del historial de voz"), "Ctrl+AvPág"),
	"callar": (es("Callar la voz"), "Ctrl+Mayús+S"),
	"marca_registro": (es("Poner una marca en el registro"), "F12"),
	"opciones": (es("Abrir las opciones"), "Ctrl+,"),
	"decir_fecha": (es("Decir el año, el turno y la era"), "Ctrl+T"),
	"decir_tesoro": (es("Decir el tesoro y el balance"), "Ctrl+D"),
	"donde_estoy": (es("Decir dónde estoy en el explorador del universo"), "Ctrl+L"),
}


def registrar_atajo(accion: str, etiqueta: str, de_serie: str) -> None:
	"""Añade una acción con atajo configurable. Debe llamarse antes de crear la ``Config``."""
	ATAJOS[accion] = (etiqueta, de_serie)


_VOLUMEN = {"minimo": 0.0, "maximo": 1.0, "paso": 0.05}

OPCIONES: list[Opcion] = [
	# --- General ---------------------------------------------------------------
	Opcion("general.idioma", OPCION, "auto", es("Idioma"), es("Idioma del juego. «Automático» usa el de Windows si está instalado. El cambio se aplica al reiniciar."), reinicio=True),
	Opcion("general.interfaz", OPCION, "preguntar", es("Interfaz del juego"), es("Hablada: una ventana con menús que el juego dice por tu lector, con sonidos, como un audiojuego. Nativa: ventanas de Windows con listas, árboles y tablas que lee tu lector de pantalla. Las dos sirven para jugar entero. Con «Preguntar» se elige al arrancar. El cambio se aplica al reiniciar."), opciones=(("preguntar", es("Preguntar al arrancar")), ("hablada", es("Hablada, con menús de audiojuego")), ("nativa", es("Nativa, con ventanas de Windows"))), reinicio=True),
	Opcion("general.comprobar_actualizaciones", SI_NO, True, es("Buscar actualizaciones al arrancar"), es("Al abrir el juego mira si hay una versión nueva y te avisa. Nunca instala nada sin preguntarte.")),
	Opcion("general.buscar_componentes", SI_NO, True, es("Buscar componentes nuevos al arrancar"), es("Mira si hay idiomas, voces, guías, packs de sonidos, música o mods nuevos y te avisa.")),
	Opcion("general.instalar_componentes_solos", SI_NO, False, es("Actualizar solos los componentes instalados"), es("Si lo activas, los componentes que ya tienes instalados se ponen al día sin preguntar. Los que no tienes nunca se instalan solos.")),
	Opcion("general.categorias_componentes", LISTA, ["idioma", "voces", "documentacion", "sonidos", "musica", "mod", "escenario"], es("Categorías de componentes que te interesan"), es("Solo se te avisa de las novedades de estas categorías."), oculta=True),
	Opcion("general.autoguardado_cada", ENTERO, 5, es("Autoguardado cada cuántos turnos"), es("Cero desactiva el autoguardado."), minimo=0, maximo=100),
	Opcion("general.num_autoguardados", ENTERO, 3, es("Número de autoguardados que se conservan"), es("Se van rotando: el más antiguo se sustituye."), minimo=1, maximo=20),
	Opcion("general.ultima_partida", TEXTO, "", es("Última partida jugada"), oculta=True),
	Opcion("general.version_vista", TEXTO, "", es("Última versión cuyas novedades se han enseñado"), oculta=True),
	Opcion("general.nombre_jugador", TEXTO, "", es("Tu nombre"), es("El narrador y algunos textos se dirigen a ti por este nombre. Puedes dejarlo vacío.")),
	Opcion("general.genero_jugador", OPCION, "0", es("Cómo quieres que el juego se dirija a ti"), es("Cambia las terminaciones de los textos: bienvenido, bienvenida o una forma neutra."), opciones=(("0", es("En masculino")), ("1", es("En femenino")), ("2", es("En neutro")))),
	# --- Voz ---------------------------------------------------------------------
	Opcion("voz.motor", OPCION, "lector", es("Quién habla"), es("Tu lector de pantalla (NVDA, JAWS...) o la voz de Windows (SAPI). Si no hay lector abierto se usa la voz de Windows."), opciones=(("lector", es("El lector de pantalla")), ("sapi", es("La voz de Windows")))),
	Opcion("voz.velocidad", ENTERO, 5, es("Velocidad de la voz de Windows"), es("Solo afecta a la voz de Windows; la del lector se cambia en el lector."), minimo=-10, maximo=10),
	Opcion("voz.tono", ENTERO, 0, es("Tono de la voz de Windows"), es("Más agudo hacia la derecha y más grave hacia la izquierda. Solo afecta a la voz de Windows, no a tu lector de pantalla."), minimo=-10, maximo=10),
	Opcion("voz.volumen", ENTERO, 100, es("Volumen de la voz de Windows"), es("Volumen de la voz de Windows. El de tu lector de pantalla se cambia en el propio lector."), minimo=0, maximo=100, paso=5),
	Opcion("voz.detalle", OPCION, "normal", es("Cuánto detalle se dice"), es("Con poco detalle se quitan las instrucciones y las posiciones; con mucho se añaden explicaciones."), opciones=(("poco", es("Poco")), ("normal", es("Normal")), ("mucho", es("Mucho")))),
	Opcion("voz.hablar_sin_foco", SI_NO, False, es("Seguir hablando cuando la ventana no está en primer plano"), es("Si lo activas, el juego sigue hablando aunque estés en otra ventana. Desactivado, calla y guarda lo dicho en el historial.")),
	Opcion("voz.braille", SI_NO, True, es("Enviar los mensajes también a la línea braille"), es("Manda cada mensaje a la línea braille además de decirlo, si tu lector de pantalla lo admite.")),
	Opcion("voz.posicion_menus", SI_NO, True, es("Decir la posición en menús y tablas"), es("Por ejemplo, «3 de 7» al moverte por un menú o por una tabla.")),
	Opcion("voz.historial_menus", SI_NO, False, es("Guardar en el historial lo que se dice al moverse por los menús"), es("El historial de voz se repasa con Control más Re Pág y Av Pág.")),
	Opcion("voz.anunciar_avisos", SI_NO, True, es("Decir los avisos nuevos al terminar cada turno"), es("Si lo quitas, los avisos solo suenan y se quedan en la bandeja.")),
	Opcion("voz.max_avisos_dichos", ENTERO, 5, es("Máximo de avisos que se dicen por turno"), es("El resto se resume en una frase y se pueden leer en la bandeja."), minimo=1, maximo=30),
	# --- Sonido ------------------------------------------------------------------
	Opcion("sonido.activado", SI_NO, True, es("Sonido activado"), es("Apaga o enciende todos los sonidos y la música de una vez. La voz no se ve afectada.")),
	Opcion("sonido.vol_maestro", DECIMAL, 0.8, es("Volumen general"), es("Volumen de todo lo que suena. Los demás volúmenes se aplican sobre este."), **_VOLUMEN),
	Opcion("sonido.vol_interfaz", DECIMAL, 0.7, es("Volumen de los sonidos de la interfaz"), es("Moverse por listas, aceptar, volver, bordes."), **_VOLUMEN),
	Opcion("sonido.vol_avisos", DECIMAL, 0.9, es("Volumen de los avisos"), es("Los sonidos que anuncian lo que pasa en la partida."), **_VOLUMEN),
	Opcion("sonido.vol_ambiente", DECIMAL, 0.4, es("Volumen del ambiente"), es("El fondo sonoro de cada era."), **_VOLUMEN),
	Opcion("sonido.vol_musica", DECIMAL, 0.35, es("Volumen de la música"), es("Volumen de la música de fondo de cada momento de la partida."), **_VOLUMEN),
	Opcion("sonido.vol_narracion", DECIMAL, 1.0, es("Volumen de la narración"), es("Las voces grabadas que cuentan la historia."), **_VOLUMEN),
	Opcion("sonido.vol_guia", DECIMAL, 0.9, es("Volumen de los sonidos de guía"), es("Señales de orientación del explorador y de las listas. No bajan cuando habla la voz."), **_VOLUMEN),
	Opcion("sonido.pack", OPCION, "", es("Pack de sonidos"), es("Vacío es el pack generado de serie. Los packs están en la carpeta data, sonidos, y se descargan en Componentes.")),
	Opcion("sonido.mono", SI_NO, False, es("Sonido mono"), es("Mezcla los dos canales en uno, para quien oye por un solo oído.")),
	Opcion("sonido.musica", OPCION, "mezclar", es("Qué música suena"), es("La generada de serie, la que tú pongas en las carpetas de data, musica, o las dos mezcladas."), opciones=(("generada", es("Solo la generada")), ("mezclar", es("La generada y la mía")), ("mia", es("Solo la mía")), ("ninguna", es("Ninguna")))),
	Opcion("sonido.ambiente", SI_NO, True, es("Ambiente sonoro de cada era"), es("Sonido de fondo continuo que cambia con la era y con el lugar donde vive tu pueblo.")),
	Opcion("sonido.bajar_al_hablar", SI_NO, True, es("Bajar la música y el ambiente mientras habla la voz"), es("Baja la música y el ambiente mientras suena la voz del narrador, para que se entienda mejor.")),
	Opcion("sonido.volumenes", MAPA, {}, es("Volumen de cada sonido"), es("Se cambia en Aprender los sonidos."), oculta=True),
	# --- Narración ---------------------------------------------------------------
	Opcion("narracion.activada", SI_NO, True, es("Narración con voces grabadas"), es("Si falta una grabación, la frase la dice tu lector de pantalla.")),
	Opcion("narracion.voces_neuronales", SI_NO, True, es("Generar en tu equipo las frases personalizadas"), es("Las frases que dicen tu nombre se generan con el motor de voz neuronal, sin internet. Necesita un procesador moderno; si no puede, las dice el lector.")),
	Opcion("narracion.hitos", SI_NO, True, es("Narrar los momentos importantes de la historia"), es("El narrador y la cronista cuentan los grandes momentos: la primera ciudad, una crisis, una victoria.")),
	Opcion("narracion.consejeros", SI_NO, True, es("Consejeros con voz"), es("La consejera científica, el consejero militar y la diplomática comentan lo que ocurre en su terreno.")),
	Opcion("narracion.frecuencia", OPCION, "normal", es("Cuánto hablan las voces"), es("Pocas: solo lo esencial. Normal: lo importante. Todas: también los detalles. Nunca más de una frase por turno."),
		opciones=(("pocas", es("Pocas")), ("normal", es("Normal")), ("todas", es("Todas")))),
	Opcion("narracion.pronunciacion_nombre", TEXTO, "", es("Cómo se pronuncia tu nombre"), es("Escríbelo como suena si la voz lo dice mal. Vacío usa el nombre tal cual.")),
	Opcion("narracion.hilos", ENTERO, 2, es("Núcleos del procesador para generar voces"), es("Cuántos núcleos usa el juego para generar las frases con tu nombre. Con más núcleos tarda menos, pero el equipo va más cargado mientras tanto."), minimo=1, maximo=16),
	# --- Juego -------------------------------------------------------------------
	Opcion("juego.velocidad_auto", DECIMAL, 2.0, es("Segundos entre turnos en el avance automático"), es("Cuánto espera el avance automático entre un turno y el siguiente. Con menos segundos el tiempo corre más deprisa."), minimo=0.2, maximo=30.0, paso=0.2),
	Opcion("juego.interrumpir_desde", OPCION, "3", es("Qué detiene el avance de varios turnos"), es("Qué hace que se detengan el avance automático y el avance de varios turnos. Lo que ya venía pasando no detiene: solo lo que empieza. Las decisiones de sucesos que dejes pasar se resuelven según la costumbre al vencer su plazo."),
		opciones=(("1", es("Cualquier aviso")), ("2", es("Lo importante que empieza, las decisiones y lo crítico")), ("3", es("Solo lo crítico que empieza y las crisis que piden decidir")), ("4", es("Solo las decisiones")), ("5", es("Nada: solo el final de la partida")))),
	Opcion("juego.agrupar_avisos", SI_NO, True, es("Agrupar los avisos repetidos"), es("Cuando llegan muchos avisos en un turno, dice cuántos hay de cada clase en vez de leerlos todos. Siguen enteros en la bandeja de avisos.")),
	Opcion("juego.numeros", OPCION, "palabras", es("Cifras grandes"), es("Con palabras se dice «tres millones»; con cifras, el número completo."), opciones=(("palabras", es("Con palabras")), ("cifras", es("Con todas las cifras")))),
	Opcion("juego.mostrar_bonificaciones_ia", SI_NO, True, es("Enseñar las bonificaciones de dificultad de la IA"), es("Enseña en las reglas de la partida la ayuda declarada que reciben los demás pueblos por la dificultad elegida.")),
	Opcion("juego.confirmar_irreversibles", SI_NO, True, es("Confirmar las acciones que no se pueden deshacer"), es("Declarar una guerra, abandonar un asentamiento, desmantelar, romper un tratado.")),
	Opcion("juego.tutorial", SI_NO, True, es("Tutorial activo"), es("La voz del tutorial explica cada sección la primera vez que la abres y cada cosa nueva que aparece.")),
	Opcion("juego.consejos", SI_NO, True, es("Consejos durante la partida"), es("De vez en cuando, tras un turno tranquilo, sugiere algo que conviene hacer.")),
	Opcion("juego.decir_resumen_turno", SI_NO, True, es("Decir un resumen breve al empezar cada turno"), es("Al pasar el turno dice «sin novedades» cuando no ha ocurrido nada que contar.")),
	# --- Accesibilidad -----------------------------------------------------------
	Opcion("accesibilidad.alto_contraste", SI_NO, False, es("Alto contraste"), es("En la interfaz nativa, usa colores de alto contraste, para quien tiene resto visual."), reinicio=True),
	Opcion("accesibilidad.tamano_fuente", ENTERO, 12, es("Tamaño de la letra"), es("Tamaño de la letra en la interfaz nativa."), minimo=8, maximo=36, reinicio=True),
	Opcion("accesibilidad.anunciar_posicion", SI_NO, True, es("Decir la posición en las listas"), es("Por ejemplo, «3 de 12».")),
	Opcion("accesibilidad.lectura_columnas", OPCION, "todas", es("Qué se lee de cada fila de una tabla"), es("En la interfaz nativa, qué se lee de cada fila al moverte por una tabla: todas las columnas con su nombre, solo los valores o solo la primera columna."), opciones=(("todas", es("Todas las columnas con su nombre")), ("valores", es("Solo los valores")), ("primera", es("Solo la primera columna")))),
	Opcion("accesibilidad.audio_espacial", SI_NO, True, es("Sonidos de guía con posición"), es("En el explorador del universo, la dirección de cada objeto se oye además de decirse. Todo lo que suena se dice también.")),
	Opcion("accesibilidad.sonido_bordes", SI_NO, True, es("Sonido al llegar al principio o al final de una lista"), es("Un sonido distinto avisa de que has dado la vuelta a la lista al pasar del último elemento al primero o al revés.")),
	# --- Actualizaciones ---------------------------------------------------------
	Opcion("actualizaciones.fuente", OPCION, "github", es("De dónde se actualiza el juego"), es("De dónde descarga el juego sus versiones nuevas y sus componentes. Lo normal es GitHub; la dirección personalizada es para copias privadas."), opciones=(("github", "GitHub"), ("personalizada", es("Una dirección personalizada")))),
	Opcion("actualizaciones.url", TEXTO, "", es("Dirección personalizada"), es("Dirección https del archivo version.json. Solo se usa con la fuente personalizada.")),
	Opcion("actualizaciones.canal", OPCION, "estable", es("Canal"), es("Las versiones estables están probadas. Las de prueba llegan antes, pero pueden tener fallos."), opciones=(("estable", es("Versiones estables")), ("pruebas", es("Versiones de prueba")))),
	Opcion("actualizaciones.ultima_comprobacion", TEXTO, "", es("Última comprobación"), oculta=True),
	# --- Registro ----------------------------------------------------------------
	Opcion("registro.nivel", OPCION, "info", es("Detalle del registro"), es("El registro no contiene datos personales ni rutas de tu equipo."), opciones=(("info", es("Normal")), ("debug", es("Detallado, para buscar un fallo")))),
	# --- Mods --------------------------------------------------------------------
	# La gran expansión viaja con el juego pero empieza desactivada: se activa en el menú Mods.
	Opcion("mods.desactivados", LISTA, ["horizontes"], es("Mods desactivados"), oculta=True),
	Opcion("mods.orden", LISTA, [], es("Orden de carga de los mods"), oculta=True),
	Opcion("mods.aviso_expansion_visto", SI_NO, False, es("Aviso de la expansión incluida ya visto"), oculta=True),
	# --- Teclado -----------------------------------------------------------------
	Opcion("teclado.atajos", MAPA, {}, es("Atajos de teclado"), es("Solo se guardan los que cambias; el resto usa su atajo de serie."), oculta=True),
]

# Claves que cambiaron de nombre: vieja -> nueva.
MIGRACIONES: dict[str, str] = {}


class ErrorConfig(Exception):
	"""Valor no admitido; el mensaje es para el jugador."""


def _validar(opcion: Opcion, valor: Any) -> Any:
	"""Devuelve el valor normalizado o lanza ``ErrorConfig``."""
	if opcion.tipo == SI_NO:
		if isinstance(valor, bool):
			return valor
		raise ErrorConfig("debe ser sí o no")
	if opcion.tipo in (ENTERO, DECIMAL):
		if isinstance(valor, bool) or not isinstance(valor, (int, float)):
			raise ErrorConfig("debe ser un número")
		numero: float = float(valor) if opcion.tipo == DECIMAL else int(round(valor))
		if opcion.minimo is not None and numero < opcion.minimo:
			raise ErrorConfig(f"no puede ser menor que {opcion.minimo:g}")
		if opcion.maximo is not None and numero > opcion.maximo:
			raise ErrorConfig(f"no puede ser mayor que {opcion.maximo:g}")
		return numero
	if opcion.tipo == OPCION:
		if not isinstance(valor, str):
			raise ErrorConfig("debe ser un texto")
		if opcion.opciones and valor not in [v for v, _etiqueta in opcion.opciones]:
			raise ErrorConfig("no es una de las opciones posibles")
		return valor
	if opcion.tipo == TEXTO:
		if not isinstance(valor, str):
			raise ErrorConfig("debe ser un texto")
		return valor[:2000]
	if opcion.tipo == LISTA:
		if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
			raise ErrorConfig("debe ser una lista de textos")
		return list(valor)
	if opcion.tipo == MAPA:
		if not isinstance(valor, dict) or not all(isinstance(k, str) for k in valor):
			raise ErrorConfig("debe ser un objeto de clave y valor")
		return dict(valor)
	raise ErrorConfig("tipo de opción desconocido")


def _copia(valor: Any) -> Any:
	"""Copia de listas y mapas para que nadie cambie el valor guardado sin pasar por ``poner``."""
	if isinstance(valor, list):
		return list(valor)
	if isinstance(valor, dict):
		return dict(valor)
	return valor


Oyente = Callable[[str, Any], None]


class Config:
	"""Opciones cargadas, con acceso seguro entre hilos y avisos de cambio."""

	def __init__(self, carpeta: Path | None = None, guardar_sola: bool = True) -> None:
		self._carpeta = carpeta or rutas.config()
		self._candado = threading.RLock()
		self._declaradas: dict[str, Opcion] = {o.clave: o for o in OPCIONES}
		self._valores: dict[str, Any] = {clave: _copia(o.de_serie) for clave, o in self._declaradas.items()}
		self._oyentes: list[tuple[str, Oyente]] = []
		self._guardar_sola = guardar_sola
		self._lote = 0
		self._sucio = False
		self.avisos: list[str] = []
		self.cargar()

	# --- Archivo ---------------------------------------------------------------

	@property
	def ruta(self) -> Path:
		"""Archivo de opciones."""
		return self._carpeta / ARCHIVO

	@property
	def _copia_seguridad(self) -> Path:
		"""Copia de la última versión buena (en el mismo formato en que se guardó)."""
		return self._carpeta / "opciones.bak"

	def _leer(self, ruta: Path) -> dict[str, Any] | None:
		"""Lee un archivo de opciones, claro o protegido; ``None`` si no vale."""
		try:
			datos = ruta.read_bytes()
			if cifrado.esta_protegido(datos):
				datos = cifrado.abrir(datos)
			elif cifrado.COMPILADO:
				# En el juego compilado las opciones no se editan a mano.
				return None
			documento = json.loads(datos.decode("utf-8-sig"))
		except (OSError, ValueError, cifrado.ErrorProteccion):
			return None
		return documento if isinstance(documento, dict) else None

	def cargar(self) -> None:
		"""Carga las opciones. Nunca falla: lo que no valga queda con su valor de serie."""
		with self._candado:
			self.avisos = []
			datos: dict[str, Any] | None = None
			real = cifrado.variante(self.ruta)
			if real is not None:
				datos = self._leer(real)
				if datos is None:
					try:
						os.replace(real, real.with_name(real.name + ".roto"))
					except OSError:
						log.warning("No se ha podido apartar el archivo de opciones dañado", exc_info=True)
					self.avisos.append("El archivo de opciones estaba dañado y se ha apartado.")
					datos = self._leer(self._copia_seguridad) if self._copia_seguridad.exists() else None
					if datos is not None:
						self.avisos.append("Se han recuperado las opciones de la copia de seguridad.")
						self._sucio = True
			if datos is None:
				return
			valores = datos.get("opciones", {})
			if not isinstance(valores, dict):
				return
			for vieja, nueva in MIGRACIONES.items():
				if vieja in valores and nueva not in valores:
					valores[nueva] = valores.pop(vieja)
					self._sucio = True
			for clave, valor in valores.items():
				opcion = self._declaradas.get(clave)
				if opcion is None:
					continue
				try:
					self._valores[clave] = _validar(opcion, valor)
				except ErrorConfig as error:
					self.avisos.append(f"La opción «{clave}» tenía un valor no válido ({error}) y se ha restablecido.")
					self._sucio = True
			for aviso in self.avisos:
				log.warning(aviso)

	def guardar(self) -> bool:
		"""Escribe las opciones de forma atómica (protegidas en el juego compilado). Devuelve si se ha podido."""
		with self._candado:
			# Solo se guarda lo que difiere de serie: así un valor de serie nuevo llega a todos.
			distintas = {c: v for c, v in sorted(self._valores.items()) if v != self._declaradas[c].de_serie}
			documento = {"version": VERSION_CONFIG, "opciones": distintas}
			try:
				self._carpeta.mkdir(parents=True, exist_ok=True)
				real = cifrado.variante(self.ruta)
				if real is not None and self._leer(real) is not None:
					self._copia_seguridad.write_bytes(real.read_bytes())
				cifrado.escribir_json(self.ruta, documento)
			except OSError:
				log.exception("No se han podido guardar las opciones")
				return False
			self._sucio = False
			return True

	# --- Acceso ----------------------------------------------------------------

	def declaracion(self, clave: str) -> Opcion:
		"""Declaración de una opción."""
		try:
			return self._declaradas[clave]
		except KeyError:
			raise ErrorConfig(f"No existe la opción «{clave}»") from None

	def get(self, clave: str) -> Any:
		"""Valor de una opción."""
		with self._candado:
			if clave not in self._valores:
				raise ErrorConfig(f"No existe la opción «{clave}»")
			return _copia(self._valores[clave])

	def __getitem__(self, clave: str) -> Any:
		return self.get(clave)

	def poner(self, clave: str, valor: Any) -> bool:
		"""Cambia una opción, la valida, la guarda y avisa a los oyentes. Devuelve si ha cambiado."""
		opcion = self.declaracion(clave)
		nuevo = _validar(opcion, valor)
		with self._candado:
			if self._valores[clave] == nuevo:
				return False
			self._valores[clave] = nuevo
			self._sucio = True
			guardar = self._guardar_sola and self._lote == 0
			oyentes = [o for prefijo, o in self._oyentes if clave.startswith(prefijo)]
		if guardar:
			self.guardar()
		for oyente in oyentes:
			try:
				oyente(clave, _copia(nuevo))
			except Exception:
				log.exception("Un oyente de las opciones ha fallado con «%s»", clave)
		return True

	def poner_varios(self, cambios: dict[str, Any]) -> list[str]:
		"""Cambia varias opciones y guarda una sola vez. Todas se validan antes de tocar nada."""
		for clave, valor in cambios.items():
			_validar(self.declaracion(clave), valor)
		with self._candado:
			self._lote += 1
		try:
			cambiadas = [clave for clave, valor in cambios.items() if self.poner(clave, valor)]
		finally:
			with self._candado:
				self._lote -= 1
		if cambiadas and self._guardar_sola:
			self.guardar()
		return cambiadas

	def restablecer(self, ambito: str = "") -> list[str]:
		"""Vuelve a los valores de fábrica una opción, una sección o todo (ámbito vacío)."""
		cambios = {c: _copia(o.de_serie) for c, o in self._declaradas.items() if not ambito or c == ambito or o.seccion == ambito}
		return self.poner_varios(cambios)

	def escuchar(self, oyente: Oyente, prefijo: str = "") -> None:
		"""Avisa a ``oyente(clave, valor)`` cuando cambie una opción que empiece por ``prefijo``."""
		with self._candado:
			self._oyentes.append((prefijo, oyente))

	def dejar_de_escuchar(self, oyente: Oyente) -> None:
		"""Quita un oyente (al cerrar una ventana)."""
		with self._candado:
			self._oyentes = [(p, o) for p, o in self._oyentes if o is not oyente]

	def de_seccion(self, seccion: str, con_ocultas: bool = False) -> list[Opcion]:
		"""Opciones de una sección, en el orden en que se declararon."""
		return [o for o in OPCIONES if o.seccion == seccion and (con_ocultas or not o.oculta)]

	def todo(self) -> dict[str, Any]:
		"""Copia de todos los valores."""
		with self._candado:
			return {c: _copia(v) for c, v in self._valores.items()}

	# --- Atajos ------------------------------------------------------------------

	def atajo(self, accion: str) -> str:
		"""Atajo de una acción: el del jugador o el de serie."""
		propios = self.get("teclado.atajos")
		if accion in propios:
			return str(propios[accion])
		return ATAJOS.get(accion, ("", ""))[1]

	def poner_atajo(self, accion: str, atajo: str) -> str:
		"""Cambia un atajo. Devuelve la acción que ya lo usaba (y no cambia nada) o cadena vacía."""
		if accion not in ATAJOS:
			raise ErrorConfig(f"No existe la acción «{accion}»")
		normal = atajo.strip()
		if normal:
			for otra in ATAJOS:
				if otra != accion and self.atajo(otra).lower() == normal.lower():
					return otra
		propios = self.get("teclado.atajos")
		if normal == ATAJOS[accion][1]:
			propios.pop(accion, None)
		else:
			propios[accion] = normal
		self.poner("teclado.atajos", propios)
		return ""

	def atajos(self) -> list[tuple[str, str, str]]:
		"""Lista (acción, etiqueta, atajo actual) para la pantalla de teclado y el manual."""
		return [(accion, etiqueta, self.atajo(accion)) for accion, (etiqueta, _serie) in ATAJOS.items()]


_global: dict[str, Config | None] = {"cfg": None}
_candado_global = threading.Lock()


def cfg() -> Config:
	"""Opciones de la aplicación (una sola instancia, creada al primer uso)."""
	with _candado_global:
		if _global["cfg"] is None:
			_global["cfg"] = Config()
		return _global["cfg"]


def reiniciar_global() -> None:
	"""Olvida la instancia global (pruebas, o tras cambiar la carpeta de datos)."""
	with _candado_global:
		_global["cfg"] = None
