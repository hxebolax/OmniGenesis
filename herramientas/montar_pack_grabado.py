"""Monta el pack de sonidos «grabado» a partir de grabaciones libres ya descargadas.

Uso::

	python herramientas/montar_pack_grabado.py <carpeta_de_descargas>

La carpeta de descargas tiene una subcarpeta por fuente con sus audios en ``audio/``
(``interface-sounds/audio/click_001.ogg``, ``oga/audio/fire.wav``...). Las fuentes, sus autores
y sus licencias están en ``FUENTES``; qué grabación hace de cada sonido, en ``RECETAS``.

Todas las fuentes son CC0 o dominio público. Las señales de orientación no se sustituyen: se
copian del pack sintético. Lo que no tiene una grabación adecuada se deja sin poner y después se
rellena con ``herramientas/comprobar_packs.py --completar grabado``.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from omnigenesis.audio import catalogo_sonidos  # noqa: E402

SR = 44100
DESTINO = RAIZ / "data" / "sonidos" / "grabado"
SINTETICO = RAIZ / "data" / "sonidos" / "sintetico"

KENNEY = "Kenney (www.kenney.nl)"
CC0 = "CC0 1.0"
# fuente -> (autor, dirección de la página, licencia)
FUENTES: dict[str, tuple[str, str, str]] = {
	"interface-sounds": (KENNEY, "https://kenney.nl/assets/interface-sounds", CC0),
	"ui-audio": (KENNEY, "https://kenney.nl/assets/ui-audio", CC0),
	"digital-audio": (KENNEY, "https://kenney.nl/assets/digital-audio", CC0),
	"music-jingles": (KENNEY, "https://kenney.nl/assets/music-jingles", CC0),
	"rpg-audio": (KENNEY, "https://kenney.nl/assets/rpg-audio", CC0),
	"sci-fi-sounds": (KENNEY, "https://kenney.nl/assets/sci-fi-sounds", CC0),
	"impact-sounds": (KENNEY, "https://kenney.nl/assets/impact-sounds", CC0),
}
# Archivos sueltos de OpenGameArt: archivo -> (autor, página, licencia)
OGA: dict[str, tuple[str, str, str]] = {
	"wave_01_cc0-18363__jasinski__alkaibeach.flac": ("jasinski", "https://opengameart.org/content/beach-ocean-waves", CC0),
	"wave_02_cc0-18363__jasinski__alkaibeach.flac": ("jasinski", "https://opengameart.org/content/beach-ocean-waves", CC0),
	"wave_03_cc0-18363__jasinski__alkaibeach.flac": ("jasinski", "https://opengameart.org/content/beach-ocean-waves", CC0),
	"wave_04_cc0-18363__jasinski__alkaibeach.flac": ("jasinski", "https://opengameart.org/content/beach-ocean-waves", CC0),
	"park_ambience_birds.wav": ("Thimras", "https://opengameart.org/content/park-ambiences", CC0),
	"wind1.wav": ("Luke.RUSTLTD", "https://opengameart.org/content/wind1", CC0),
	"storm_arwen_2022.flac": ("Tsorthan Grove", "https://opengameart.org/content/storm-arwen-2022", CC0),
	"gatve_Varniu_2.ogg": ("IgnasD", "https://opengameart.org/content/high-traffic-road-sounds", CC0),
	"qubodup-edev.flac": ("qubodup", "https://opengameart.org/content/electronic-device-loop", CC0),
	"deep_rumble.ogg": ("gmason", "https://opengameart.org/content/underwater-or-space-engine-rumble", CC0),
	"underwater_or_space_engine_0.ogg": ("gmason", "https://opengameart.org/content/underwater-or-space-engine-rumble", CC0),
	"bubbles-loop1-amp.wav": ("BMacZero", "https://opengameart.org/content/bubble-sound-effects", CC0),
	"swamp.ogg": ("LokiF", "https://opengameart.org/content/swamp-environment-audio", CC0),
	"fire.wav": ("PagDev", "https://opengameart.org/content/fireplace-sound-loop", CC0),
	"crowd_shouting_0.ogg": ("StarNinjas", "https://opengameart.org/content/crowd-shoutingspeaking-ambience", CC0),
	"steamboat_engine.wav": ("Spring Spring", "https://opengameart.org/content/steamboat-engine-sound", CC0),
	"busy_cyberworld.ogg": ("TinyWorlds", "https://opengameart.org/content/scifi-city-ambient-loop", CC0),
	"dungeon_ambient_1_0.ogg": ("JaggedStone", "https://opengameart.org/content/loopable-dungeon-ambience", CC0),
}

# Receta de cada sonido: lista de trozos (fuente, archivo, opciones). Varios trozos se ponen uno
# detrás de otro (``solapar`` segundos montados sobre el anterior) o mezclados (``mezclar``).
# Opciones de un trozo: desde, hasta (segundos), vol, grave (corte de paso bajo en hercios),
# repetir (veces que se repite un bucle corto), entrada y salida (fundidos en segundos).
T = tuple[str, str, dict]
RECETAS: dict[str, list[T]] = {
	# --- Interfaz ---
	"menu_mover": [("interface-sounds", "tick_001.ogg", {})],
	"menu_borde": [("interface-sounds", "error_004.ogg", {})],
	"menu_ok": [("interface-sounds", "confirmation_001.ogg", {})],
	"menu_atras": [("interface-sounds", "minimize_006.ogg", {})],
	"menu_ajuste": [("interface-sounds", "toggle_001.ogg", {})],
	"pestana": [("interface-sounds", "switch_002.ogg", {})],
	"abrir_dialogo": [("interface-sounds", "open_002.ogg", {})],
	"cerrar_dialogo": [("interface-sounds", "close_002.ogg", {})],
	"turno_inicio": [("interface-sounds", "maximize_005.ogg", {})],
	"turno_fin": [("interface-sounds", "minimize_005.ogg", {})],
	"guardado": [("interface-sounds", "confirmation_002.ogg", {})],
	"cargado": [("interface-sounds", "confirmation_004.ogg", {})],
	"marca": [("interface-sounds", "glass_001.ogg", {})],
	"progreso": [("interface-sounds", "pluck_001.ogg", {})],
	"busqueda_sin_resultados": [("interface-sounds", "question_004.ogg", {})],
	"casilla_si": [("interface-sounds", "toggle_002.ogg", {})],
	"casilla_no": [("interface-sounds", "toggle_003.ogg", {})],
	"arbol_expandir": [("interface-sounds", "maximize_008.ogg", {})],
	"arbol_contraer": [("interface-sounds", "minimize_008.ogg", {})],
	"texto_tecla": [("ui-audio", "click1.ogg", {})],
	"texto_borrar": [("ui-audio", "rollover2.ogg", {})],
	"lista_columna": [("interface-sounds", "select_007.ogg", {})],
	# --- Avisos ---
	"aviso_normal": [("music-jingles", "jingles_PIZZI08.ogg", {})],
	"aviso_importante": [("digital-audio", "twoTone2.ogg", {})],
	"aviso_critico": [("digital-audio", "lowThreeTone.ogg", {})],
	"exito": [("music-jingles", "jingles_PIZZI16.ogg", {})],
	"error": [("interface-sounds", "error_003.ogg", {})],
	"construccion_terminada": [("impact-sounds", "impactMetal_medium_000.ogg", {}), ("impact-sounds", "impactMetal_medium_001.ogg", {"solapar": 0.05}), ("music-jingles", "jingles_PIZZI04.ogg", {"solapar": 0.05})],
	"tecnologia": [("digital-audio", "zapThreeToneUp.ogg", {})],
	"descubrimiento": [("impact-sounds", "impactBell_heavy_000.ogg", {}), ("impact-sounds", "impactBell_heavy_003.ogg", {"solapar": 0.45})],
	"crisis": [("digital-audio", "zapThreeToneDown.ogg", {})],
	"guerra": [("impact-sounds", "impactPunch_heavy_000.ogg", {}), ("impact-sounds", "impactPunch_heavy_001.ogg", {"solapar": 0.08}), ("impact-sounds", "impactPunch_heavy_002.ogg", {"solapar": 0.08}), ("music-jingles", "jingles_SAX01.ogg", {"solapar": 0.05})],
	"paz": [("music-jingles", "jingles_STEEL12.ogg", {})],
	"tratado": [("music-jingles", "jingles_PIZZI10.ogg", {})],
	"fundacion": [("music-jingles", "jingles_STEEL02.ogg", {})],
	"extincion": [("music-jingles", "jingles_STEEL01.ogg", {})],
	"mutacion": [("sci-fi-sounds", "slime_000.ogg", {})],
	"era_nueva": [("music-jingles", "jingles_SAX07.ogg", {})],
	"lanzamiento": [("sci-fi-sounds", "thrusterFire_000.ogg", {"hasta": 1.6, "entrada": 0.5, "salida": 0.5})],
	"llegada": [("digital-audio", "zapTwoTone2.ogg", {})],
	"comercio": [("rpg-audio", "handleCoins.ogg", {})],
	"dinero": [("rpg-audio", "handleCoins2.ogg", {})],
	"protesta": [("oga", "crowd_shouting_0.ogg", {"desde": 2.0, "hasta": 3.1, "entrada": 0.15, "salida": 0.3})],
	"eleccion": [("impact-sounds", "impactWood_heavy_000.ogg", {}), ("digital-audio", "threeTone1.ogg", {"solapar": 0.05})],
	"megaestructura": [("sci-fi-sounds", "spaceEngineLarge_000.ogg", {"hasta": 1.9, "entrada": 0.3, "salida": 0.8})],
	"contacto": [("digital-audio", "spaceTrash1.ogg", {})],
	"hambre": [("music-jingles", "jingles_PIZZI01.ogg", {})],
	"epidemia": [("sci-fi-sounds", "slime_001.ogg", {"desde": 0.2, "hasta": 1.1, "entrada": 0.05, "salida": 0.25})],
	"victoria": [("music-jingles", "jingles_NES00.ogg", {})],
	# --- Ambientes por lugar (bucles) ---
	"amb_oceano": [("oga", "wave_01_cc0-18363__jasinski__alkaibeach.flac", {}), ("oga", "wave_02_cc0-18363__jasinski__alkaibeach.flac", {"solapar": 0.8}),
		("oga", "wave_03_cc0-18363__jasinski__alkaibeach.flac", {"solapar": 0.8}), ("oga", "wave_04_cc0-18363__jasinski__alkaibeach.flac", {"solapar": 0.8}),
		("oga", "wave_02_cc0-18363__jasinski__alkaibeach.flac", {"solapar": 0.8}), ("oga", "wave_01_cc0-18363__jasinski__alkaibeach.flac", {"solapar": 0.8})],
	"amb_bosque": [("oga", "park_ambience_birds.wav", {"desde": 20.0})],
	"amb_desierto": [("oga", "wind1.wav", {})],
	"amb_hielo": [("oga", "storm_arwen_2022.flac", {"desde": 5.0})],
	"amb_ciudad": [("oga", "gatve_Varniu_2.ogg", {"desde": 3.0})],
	"amb_estacion": [("oga", "qubodup-edev.flac", {"repetir": 12})],
	"amb_vacio": [("oga", "deep_rumble.ogg", {})],
	# --- Ambientes por era (bucles) ---
	"amb_cosmogenesis": [("oga", "underwater_or_space_engine_0.ogg", {}), ("oga", "bubbles-loop1-amp.wav", {"mezclar": True, "vol": 0.5})],
	"amb_evolucion": [("oga", "swamp.ogg", {"desde": 2.0})],
	"amb_primitiva": [("oga", "fire.wav", {})],
	"amb_antigua": [("oga", "crowd_shouting_0.ogg", {"desde": 4.0, "grave": 900.0})],
	"amb_industrial": [("oga", "steamboat_engine.wav", {"repetir": 4})],
	"amb_contemporanea": [("oga", "busy_cyberworld.ogg", {"desde": 2.0})],
	"amb_orbital": [("sci-fi-sounds", "computerNoise_000.ogg", {}), ("sci-fi-sounds", "computerNoise_001.ogg", {"solapar": 0.6}), ("sci-fi-sounds", "computerNoise_002.ogg", {"solapar": 0.6}), ("sci-fi-sounds", "computerNoise_003.ogg", {"solapar": 0.6})],
	"amb_interplanetaria": [("sci-fi-sounds", "spaceEngineLow_001.ogg", {}), ("sci-fi-sounds", "spaceEngine_000.ogg", {"solapar": 1.0}), ("sci-fi-sounds", "spaceEngineLow_002.ogg", {"solapar": 1.0}), ("sci-fi-sounds", "spaceEngine_001.ogg", {"solapar": 1.0})],
	"amb_interestelar": [("oga", "dungeon_ambient_1_0.ogg", {"desde": 1.0})],
}


def leer(ruta: Path, desde: float = 0.0, hasta: float | None = None) -> np.ndarray:
	"""Lee un audio (o solo un tramo, en segundos) como float32 de dos dimensiones a 44100 Hz."""
	frecuencia = sf.info(ruta).samplerate
	cuadros = -1 if hasta is None else max(1, int((hasta - desde) * frecuencia))
	datos, frecuencia = sf.read(ruta, dtype="float32", always_2d=True, start=int(desde * frecuencia), frames=cuadros)
	if frecuencia != SR:
		largo = int(round(len(datos) * SR / frecuencia))
		posiciones = np.linspace(0, len(datos) - 1, largo)
		datos = np.stack([np.interp(posiciones, np.arange(len(datos)), datos[:, canal]) for canal in range(datos.shape[1])], axis=1).astype(np.float32)
	return datos


def recortar_silencio(datos: np.ndarray, umbral: float = 0.015) -> np.ndarray:
	"""Quita el silencio del principio y del final."""
	nivel = np.abs(datos).max(axis=1)
	pico = float(nivel.max()) if len(nivel) else 0.0
	if pico <= 0:
		return datos
	indices = np.nonzero(nivel > umbral * pico)[0]
	return datos[indices[0]: indices[-1] + 1]


def paso_bajo(datos: np.ndarray, corte: float) -> np.ndarray:
	"""Atenúa lo que queda por encima de ``corte`` hercios, para alejar un sonido (un mercado «lejano»)."""
	espectro = np.fft.rfft(datos, axis=0)
	frecuencias = np.fft.rfftfreq(len(datos), 1.0 / SR)
	espectro *= (1.0 / (1.0 + (frecuencias / corte) ** 2))[:, None]
	return np.fft.irfft(espectro, n=len(datos), axis=0).astype(np.float32)


def fundidos(datos: np.ndarray, entrada: float, salida: float) -> np.ndarray:
	"""Fundido de entrada y de salida, en segundos."""
	datos = datos.copy()
	n_entrada = min(len(datos) // 2, int(entrada * SR))
	n_salida = min(len(datos) // 2, int(salida * SR))
	if n_entrada > 0:
		datos[:n_entrada] *= np.linspace(0, 1, n_entrada, dtype=np.float32)[:, None]
	if n_salida > 0:
		datos[-n_salida:] *= np.linspace(1, 0, n_salida, dtype=np.float32)[:, None]
	return datos


def canales(datos: np.ndarray, cuantos: int) -> np.ndarray:
	"""Convierte a mono o a estéreo."""
	if datos.shape[1] == cuantos:
		return datos
	if cuantos == 1:
		return datos.mean(axis=1, keepdims=True)
	return np.repeat(datos[:, :1], 2, axis=1)


def trozo(descargas: Path, fuente: str, archivo: str, opciones: dict, bucle: bool) -> np.ndarray:
	"""Prepara un trozo de una receta."""
	# En los bucles nunca hace falta más de medio minuto: no se lee entero un archivo de siete minutos.
	hasta = opciones.get("hasta", float(opciones.get("desde", 0.0)) + 30.0 if bucle else None)
	datos = leer(descargas / fuente / "audio" / archivo, float(opciones.get("desde", 0.0)), hasta)
	if opciones.get("repetir"):
		# El original ya es un bucle corto: se repite tal cual, que empalma solo.
		datos = np.tile(datos, (int(opciones["repetir"]), 1))
	if not bucle:
		datos = recortar_silencio(datos)
	if "grave" in opciones:
		datos = paso_bajo(datos, float(opciones["grave"]))
	if not bucle:
		datos = fundidos(datos, float(opciones.get("entrada", 0.002)), float(opciones.get("salida", 0.012)))
	return datos * float(opciones.get("vol", 1.0))


def cerrar_bucle(datos: np.ndarray, segundos: float, cruce: float = 1.5) -> np.ndarray:
	"""Deja un bucle sin corte: funde el final sobre el principio."""
	largo = min(len(datos), int((segundos + cruce) * SR))
	datos = datos[:largo]
	n = min(int(cruce * SR), len(datos) // 4)
	if n <= 0:
		return datos
	cuerpo = datos[: len(datos) - n].copy()
	cola = datos[len(datos) - n:]
	# Potencia constante: el nivel no baja en el empalme.
	rampa = np.linspace(0, np.pi / 2, n, dtype=np.float32)[:, None]
	cuerpo[:n] = cuerpo[:n] * np.sin(rampa) + cola * np.cos(rampa)
	return cuerpo


def montar(descargas: Path, nombre: str) -> np.ndarray:
	"""Monta un sonido completo a partir de su receta."""
	ficha = catalogo_sonidos.SONIDOS[nombre]
	bucle = bool(ficha.bucle)
	trozos = [(trozo(descargas, fuente, archivo, opciones, bucle), opciones) for fuente, archivo, opciones in RECETAS[nombre]]
	num_canales = 2 if bucle and any(t.shape[1] == 2 for t, _o in trozos) else 1
	resultado = canales(trozos[0][0], num_canales)
	for datos, opciones in trozos[1:]:
		datos = canales(datos, num_canales)
		if opciones.get("mezclar"):
			largo = max(len(resultado), len(datos)) if not bucle else len(resultado)
			mezcla = np.zeros((largo, num_canales), dtype=np.float32)
			mezcla[: len(resultado)] += resultado
			repetido = np.tile(datos, (int(np.ceil(largo / len(datos))), 1))[:largo]
			mezcla += repetido
			resultado = mezcla
			continue
		solape = min(int(float(opciones.get("solapar", 0.0)) * SR), len(resultado), len(datos))
		union = np.zeros((len(resultado) + len(datos) - solape, num_canales), dtype=np.float32)
		union[: len(resultado)] += resultado if not bucle else resultado * 1.0
		if bucle and solape > 0:
			rampa = np.linspace(0, np.pi / 2, solape, dtype=np.float32)[:, None]
			union[len(resultado) - solape: len(resultado)] *= np.cos(rampa)
			datos = datos.copy()
			datos[:solape] *= np.sin(rampa)
		union[len(resultado) - solape:] += datos
		resultado = union
	if bucle:
		resultado = cerrar_bucle(resultado, float(ficha.segundos) + 4.0)
	pico = float(np.abs(resultado).max())
	objetivo = 0.6 if bucle else 0.89
	if pico > 0:
		resultado = resultado * (objetivo / pico)
	return resultado.astype(np.float32)


def escribir_ogg(ruta: Path, datos: np.ndarray) -> None:
	"""Escribe OGG Vorbis por trozos (un bloque enorme de una vez puede tumbar el codificador)."""
	with sf.SoundFile(ruta, "w", samplerate=SR, channels=datos.shape[1], format="OGG", subtype="VORBIS") as archivo:
		for inicio in range(0, len(datos), 8192):
			archivo.write(datos[inicio: inicio + 8192])


def credito(nombre: str) -> str:
	"""Línea de créditos de un sonido."""
	partes: list[str] = []
	for fuente, archivo, _opciones in dict.fromkeys((f, a, None) for f, a, _o in RECETAS[nombre]):
		autor, pagina, licencia = OGA[archivo] if fuente == "oga" else FUENTES[fuente]
		origen = archivo if fuente == "oga" else f"{fuente}/{archivo}"
		partes.append(f"{origen}, de {autor}, {pagina}, licencia {licencia}")
	return f"{nombre}.ogg: " + " + ".join(partes) + ". Recortado, igualado y convertido a OGG."


def main() -> int:
	"""Monta el pack entero."""
	if len(sys.argv) < 2:
		print(__doc__)
		return 2
	descargas = Path(sys.argv[1])
	DESTINO.mkdir(parents=True, exist_ok=True)
	for viejo in DESTINO.glob("*.ogg"):
		viejo.unlink()
	lineas = [
		"Pack «grabado» de OmniGénesis.",
		"Grabaciones libres, todas con licencia CC0 1.0 o de dominio público: se pueden usar, cambiar y repartir sin condiciones.",
		"Cada línea dice el sonido, el archivo o los archivos de origen, su autor, la página de donde salió y la licencia.",
		"",
		"GRABACIONES",
	]
	hechos = 0
	for nombre in catalogo_sonidos.SONIDOS:
		if nombre in catalogo_sonidos.ORIENTACION or nombre not in RECETAS:
			continue
		escribir_ogg(DESTINO / f"{nombre}.ogg", montar(descargas, nombre))
		lineas.append(credito(nombre))
		hechos += 1
	lineas += ["", "SEÑALES DE ORIENTACIÓN", "Las señales de orientación no cambian nunca entre packs: son las mismas del pack sintético (OmniGénesis, CC0 1.0)."]
	for nombre in sorted(catalogo_sonidos.ORIENTACION):
		shutil.copyfile(SINTETICO / f"{nombre}.ogg", DESTINO / f"{nombre}.ogg")
		lineas.append(f"{nombre}.ogg: copia exacta del pack sintético de OmniGénesis, licencia CC0 1.0.")
	pendientes = [n for n in catalogo_sonidos.SONIDOS if n not in RECETAS and n not in catalogo_sonidos.ORIENTACION]
	lineas += ["", "SINTETIZADOS DE RELLENO", "Sin una grabación libre adecuada; se usa el sonido sintetizado de OmniGénesis (CC0 1.0):"]
	lineas += [f"{nombre}.ogg: sintetizado por OmniGénesis, licencia CC0 1.0." for nombre in pendientes]
	(DESTINO / "CREDITOS.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")
	(DESTINO / "pack.json").write_text(json.dumps({
		"nombre": "Grabado",
		"descripcion": "Grabaciones reales y efectos de estudio libres: clics, campanas, monedas, olas, viento, fuego y máquinas. Las señales de orientación son las de siempre.",
		"autor": "Kenney y autores de OpenGameArt; montaje de OmniGénesis",
		"licencia": "CC0 y dominio público",
		"igualar": True,
		"volumenes": {},
	}, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")
	print(f"Grabaciones montadas: {hechos}. Orientación copiada: {len(catalogo_sonidos.ORIENTACION)}. Por rellenar con el sintetizado: {len(pendientes)} ({', '.join(pendientes)})")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
