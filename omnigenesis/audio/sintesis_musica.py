"""Música generada: un pequeño compositor procedural con numpy.

Cada «momento» del juego (el menú, cada era, una crisis...) tiene un estilo: tempo, escala,
progresión de acordes y capas de instrumentos. De cada estilo se pueden sacar tantas pistas
como se quiera cambiando el número de pista: cambia la semilla, y con ella la melodía, el
orden de los acordes y la tonalidad.

Todo se escribe en un búfer circular (lo que se sale por el final entra por el principio, y
el eco también da la vuelta), así que cada pista es un **bucle sin corte**.

Estas pistas son un punto de partida digno, no una banda sonora de estudio: quien quiera puede
soltar música real en ``data/musica/<momento>/`` (ver ``musica`` y ``adjuntos/prompts_musica.md``).
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np

SR = 44100

ESCALAS: dict[str, list[int]] = {
	"mayor": [0, 2, 4, 5, 7, 9, 11], "menor": [0, 2, 3, 5, 7, 8, 10], "dorica": [0, 2, 3, 5, 7, 9, 10],
	"frigia": [0, 1, 3, 5, 7, 8, 10], "lidia": [0, 2, 4, 6, 7, 9, 11], "mixolidia": [0, 2, 4, 5, 7, 9, 10],
	"armonica": [0, 2, 3, 5, 7, 8, 11], "pentatonica": [0, 2, 4, 7, 9], "pent_menor": [0, 3, 5, 7, 10],
	"tonos": [0, 2, 4, 6, 8, 10],
}

# Patrones de percusión de 16 pasos por compás: bombo, caja, platillo, tom.
PERCUSIONES: dict[str, dict[str, str]] = {
	"ninguna": {},
	"latido": {"bombo": "x.......x.......", },
	"tribal": {"tom": "x..x..x.x..x.x..", "bombo": "x.......x.......", "sonaja": "..x...x...x...x."},
	"marcha": {"bombo": "x...x...x...x...", "caja": "....x..x....x.xx", "platillo": "x.x.x.x.x.x.x.x."},
	"maquinas": {"bombo": "x..x..x.x..x..x.", "caja": "....x.......x...", "platillo": "xxxxxxxxxxxxxxxx", "metal": "..x.....x.x....."},
	"pop": {"bombo": "x.....x.x.......", "caja": "....x.......x...", "platillo": "x.x.x.x.x.x.x.x."},
	"electro": {"bombo": "x...x...x...x...", "caja": "....x.......x...", "platillo": "..x...x...x...x."},
	"ligera": {"platillo": "..x...x...x...x.", "bombo": "x.........x....."},
	"tension": {"bombo": "x.x.....x.x.....", "tom": "......x.......xx", "platillo": "x...x...x...x..."},
	"solemne": {"tom": "x...........x...", "bombo": "x......."},
}


@dataclass
class Estilo:
	"""Receta de un momento musical."""

	bpm: float
	escala: str
	raiz: int  # nota MIDI de la tónica
	progresion: list[int]
	capas: dict[str, float] = field(default_factory=dict)  # capa -> volumen
	percusion: str = "ninguna"
	timbre_melodia: str = "flauta"
	timbre_arpegio: str = "pulso"
	segundos: float = 84.0
	densidad: float = 0.6  # cuántas notas lleva la melodía
	eco: float = 0.3


ESTILOS: dict[str, Estilo] = {
	"menu": Estilo(72, "lidia", 50, [0, 4, 5, 3], {"colchon": 0.8, "arpegio": 0.35, "melodia": 0.5, "bajo": 0.5, "campanas": 0.3}, "ligera", "flauta", "campana", 96),
	"era_cosmogenesis": Estilo(50, "tonos", 43, [0, 2, 1, 3], {"zumbido": 0.9, "colchon": 0.6, "campanas": 0.35}, "ninguna", "seno", "campana", 96, 0.3, 0.5),
	"era_evolucion": Estilo(66, "pentatonica", 48, [0, 2, 3, 1], {"colchon": 0.7, "arpegio": 0.45, "melodia": 0.45, "bajo": 0.4}, "latido", "flauta", "marimba", 87),
	"era_primitiva": Estilo(84, "pent_menor", 45, [0, 0, 3, 2], {"zumbido": 0.5, "melodia": 0.6, "bajo": 0.5}, "tribal", "flauta", "marimba", 80, 0.5),
	"era_antigua": Estilo(76, "dorica", 50, [0, 3, 6, 4], {"colchon": 0.5, "arpegio": 0.5, "melodia": 0.6, "bajo": 0.5}, "solemne", "caramillo", "laud", 88),
	"era_industrial": Estilo(104, "menor", 45, [0, 5, 3, 4], {"colchon": 0.5, "arpegio": 0.4, "melodia": 0.5, "bajo": 0.7}, "maquinas", "metal", "pulso", 83),
	"era_contemporanea": Estilo(96, "mayor", 48, [0, 4, 5, 3], {"colchon": 0.6, "arpegio": 0.45, "melodia": 0.5, "bajo": 0.6}, "pop", "piano", "piano", 80),
	"era_orbital": Estilo(88, "lidia", 52, [0, 1, 4, 3], {"colchon": 0.8, "arpegio": 0.5, "melodia": 0.4, "bajo": 0.5}, "electro", "seno", "pulso", 87),
	"era_interplanetaria": Estilo(80, "dorica", 47, [0, 3, 4, 6], {"colchon": 0.8, "arpegio": 0.5, "melodia": 0.45, "bajo": 0.55, "campanas": 0.2}, "electro", "flauta", "pulso", 96),
	"era_interestelar": Estilo(60, "menor", 45, [0, 5, 2, 6], {"zumbido": 0.6, "colchon": 0.9, "arpegio": 0.3, "melodia": 0.4, "campanas": 0.3}, "latido", "seno", "campana", 96, 0.4, 0.5),
	"era_galactica": Estilo(70, "mixolidia", 48, [0, 6, 3, 4], {"colchon": 0.9, "arpegio": 0.45, "melodia": 0.5, "bajo": 0.6, "campanas": 0.25}, "solemne", "metal", "pulso", 96),
	"era_intergalactica": Estilo(54, "frigia", 41, [0, 1, 5, 3], {"zumbido": 0.8, "colchon": 0.9, "melodia": 0.35, "campanas": 0.35}, "ninguna", "seno", "campana", 107, 0.3, 0.55),
	"era_trascendencia": Estilo(58, "lidia", 53, [0, 4, 1, 5], {"colchon": 1.0, "arpegio": 0.4, "melodia": 0.4, "campanas": 0.5}, "ninguna", "seno", "campana", 99, 0.4, 0.55),
	"crisis": Estilo(92, "armonica", 43, [0, 5, 4, 0], {"zumbido": 0.6, "colchon": 0.5, "arpegio": 0.5, "bajo": 0.8, "melodia": 0.4}, "tension", "metal", "pulso", 73),
	"guerra": Estilo(112, "frigia", 43, [0, 1, 0, 5], {"colchon": 0.5, "bajo": 0.8, "melodia": 0.6, "arpegio": 0.4}, "marcha", "metal", "pulso", 77),
	"paz": Estilo(64, "mayor", 53, [0, 3, 4, 0], {"colchon": 0.9, "melodia": 0.55, "arpegio": 0.35, "bajo": 0.4}, "ninguna", "flauta", "laud", 90),
	"descubrimiento": Estilo(86, "lidia", 55, [0, 1, 3, 4], {"colchon": 0.7, "arpegio": 0.6, "melodia": 0.5, "campanas": 0.45, "bajo": 0.4}, "ligera", "piano", "campana", 78),
	"victoria": Estilo(108, "mayor", 50, [0, 3, 4, 4, 0, 5, 3, 4], {"colchon": 0.7, "arpegio": 0.5, "melodia": 0.7, "bajo": 0.7}, "marcha", "metal", "piano", 71, 0.75),
	"derrota": Estilo(52, "menor", 45, [0, 3, 5, 4], {"colchon": 0.9, "melodia": 0.5, "bajo": 0.4}, "ninguna", "caramillo", "laud", 92, 0.4, 0.5),
	"transicion_era": Estilo(78, "mixolidia", 50, [0, 6, 3, 4], {"colchon": 0.8, "arpegio": 0.55, "melodia": 0.55, "bajo": 0.6, "campanas": 0.4}, "solemne", "metal", "campana", 74),
	"tutorial": Estilo(90, "mayor", 55, [0, 5, 3, 4], {"colchon": 0.5, "arpegio": 0.5, "melodia": 0.45, "bajo": 0.45}, "ligera", "piano", "marimba", 75),
	"creditos": Estilo(74, "mayor", 48, [0, 4, 5, 2, 3, 0, 3, 4], {"colchon": 0.8, "arpegio": 0.45, "melodia": 0.65, "bajo": 0.55}, "pop", "piano", "piano", 104, 0.7),
	"exploracion_espacial": Estilo(68, "dorica", 52, [0, 6, 4, 3], {"colchon": 0.9, "arpegio": 0.55, "melodia": 0.35, "campanas": 0.3, "bajo": 0.4}, "latido", "seno", "pulso", 99, 0.4, 0.5),
	"diplomacia": Estilo(80, "mixolidia", 53, [0, 3, 6, 4], {"colchon": 0.6, "arpegio": 0.5, "melodia": 0.55, "bajo": 0.5}, "ligera", "caramillo", "laud", 84),
	"calma": Estilo(60, "pentatonica", 53, [0, 2, 3, 1], {"colchon": 0.9, "melodia": 0.45, "campanas": 0.3}, "ninguna", "flauta", "campana", 96, 0.45, 0.5),
	"tension": Estilo(100, "frigia", 45, [0, 1, 0, 3], {"zumbido": 0.7, "arpegio": 0.55, "bajo": 0.7, "melodia": 0.3}, "tension", "metal", "pulso", 77, 0.4),
}

MOMENTOS = tuple(ESTILOS)


def _hz(midi: float) -> float:
	"""Frecuencia de una nota MIDI."""
	return 440.0 * 2.0 ** ((midi - 69) / 12.0)


def _env(n: int, ataque: float, caida: float) -> np.ndarray:
	"""Envolvente con ataque y caída."""
	e = np.ones(n)
	a = min(n // 2, max(1, int(SR * ataque)))
	c = min(n - a, max(1, int(SR * caida)))
	e[:a] = np.linspace(0, 1, a)
	e[n - c:] *= np.linspace(1, 0, c)
	return e


def _instrumento(timbre: str, midi: float, segundos: float) -> np.ndarray:
	"""Una nota de un instrumento sintético, mono."""
	f = _hz(midi)
	n = int(SR * segundos)
	t = np.arange(n) / SR
	fase = 2 * np.pi * f * t
	if timbre == "seno":
		return (np.sin(fase) + 0.15 * np.sin(2 * fase)) * _env(n, 0.08, min(0.5, segundos * 0.5))
	if timbre == "flauta":
		vibrato = 0.004 * np.sin(2 * np.pi * 5 * t) * np.minimum(1, t * 3)
		fase = 2 * np.pi * f * (t + np.cumsum(vibrato) / SR * 40)
		return (np.sin(fase) + 0.35 * np.sin(2 * fase) + 0.1 * np.sin(3 * fase)) * _env(n, 0.06, min(0.25, segundos * 0.4))
	if timbre == "caramillo":
		return (np.sin(fase) + 0.5 * np.sin(3 * fase) + 0.25 * np.sin(5 * fase) + 0.1 * np.sin(7 * fase)) * _env(n, 0.04, min(0.2, segundos * 0.4))
	if timbre == "metal":
		brillo = np.exp(-2.0 * t)
		return (np.sin(fase) + 0.6 * np.sin(2 * fase) + (0.45 * np.sin(3 * fase) + 0.3 * np.sin(4 * fase) + 0.2 * np.sin(5 * fase)) * (0.4 + 0.6 * brillo)) * _env(n, 0.03, min(0.25, segundos * 0.4))
	if timbre == "piano":
		return (np.sin(fase) + 0.5 * np.sin(2 * fase) * np.exp(-3 * t) + 0.3 * np.sin(3 * fase) * np.exp(-5 * t) + 0.15 * np.sin(4.02 * fase) * np.exp(-7 * t)) * np.exp(-2.2 * t) * _env(n, 0.004, 0.05)
	if timbre == "laud":
		return (np.sin(fase) + 0.6 * np.sin(2 * fase) + 0.4 * np.sin(3 * fase) + 0.25 * np.sin(4 * fase)) * np.exp(-4.5 * t) * _env(n, 0.003, 0.04)
	if timbre == "marimba":
		return (np.sin(fase) + 0.4 * np.sin(4 * fase) * np.exp(-12 * t)) * np.exp(-6 * t) * _env(n, 0.003, 0.03)
	if timbre == "campana":
		return (np.sin(fase) + 0.5 * np.sin(2.76 * fase) * np.exp(-2 * t) + 0.3 * np.sin(5.4 * fase) * np.exp(-4 * t)) * np.exp(-1.8 * t) * _env(n, 0.003, 0.05)
	if timbre == "pulso":
		return (np.sin(fase) + 0.33 * np.sin(3 * fase) + 0.2 * np.sin(5 * fase)) * np.exp(-5 * t) * _env(n, 0.004, 0.04)
	if timbre == "bajo":
		return (np.sin(fase) + 0.4 * np.sin(2 * fase) * np.exp(-3 * t)) * np.exp(-1.5 * t) * _env(n, 0.008, 0.06)
	if timbre == "colchon":
		suma = np.zeros(n)
		for desafinado in (-0.07, 0.0, 0.07):
			fd = 2 * np.pi * _hz(midi + desafinado) * t
			suma += np.sin(fd) + 0.4 * np.sin(2 * fd) + 0.18 * np.sin(3 * fd) + 0.08 * np.sin(4 * fd)
		return suma / 3 * _env(n, min(1.2, segundos * 0.3), min(1.5, segundos * 0.35))
	raise ValueError(f"Timbre desconocido: {timbre}")


def _golpe(rng: np.random.Generator, tipo: str) -> np.ndarray:
	"""Un golpe de percusión sintética."""
	if tipo == "bombo":
		n = int(SR * 0.3)
		t = np.arange(n) / SR
		return np.sin(2 * np.pi * (45 * t + 60 * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 12)
	if tipo == "tom":
		n = int(SR * 0.35)
		t = np.arange(n) / SR
		return np.sin(2 * np.pi * (90 * t + 50 * (1 - np.exp(-t * 20)) / 20)) * np.exp(-t * 9)
	duraciones = {"caja": 0.18, "platillo": 0.05, "sonaja": 0.08, "metal": 0.25}
	bandas = {"caja": (180, 5000), "platillo": (6000, 14000), "sonaja": (3500, 11000), "metal": (900, 6000)}
	n = int(SR * duraciones[tipo])
	ruido = rng.standard_normal(n)
	espectro = np.fft.rfft(ruido)
	frec = np.fft.rfftfreq(n, 1 / SR)
	bajo, alto = bandas[tipo]
	espectro[(frec < bajo) | (frec > alto)] = 0
	senal = np.fft.irfft(espectro, n)
	senal /= np.max(np.abs(senal)) + 1e-9
	t = np.arange(n) / SR
	if tipo == "metal":
		senal = senal * 0.5 + np.sin(2 * np.pi * 1180 * t) * 0.4 + np.sin(2 * np.pi * 1730 * t) * 0.3
	return senal * np.exp(-t * {"caja": 22, "platillo": 70, "sonaja": 45, "metal": 14}[tipo])


class _Pista:
	"""Búfer estéreo circular donde se van sumando las notas."""

	def __init__(self, segundos: float) -> None:
		self.n = int(SR * segundos)
		self.buf = np.zeros((self.n, 2))
		self._notas: dict[tuple[str, float, float], np.ndarray] = {}

	def nota(self, timbre: str, midi: float, segundos: float) -> np.ndarray:
		"""Nota con caché: en una pista se repiten muchas."""
		clave = (timbre, midi, round(segundos, 3))
		if clave not in self._notas:
			self._notas[clave] = _instrumento(timbre, midi, segundos)
		return self._notas[clave]

	def poner(self, senal: np.ndarray, segundo: float, vol: float, pan: float = 0.0) -> None:
		"""Suma una señal mono en un instante, con paneo; lo que sobra da la vuelta."""
		inicio = int(SR * segundo) % self.n
		indices = (inicio + np.arange(len(senal))) % self.n
		angulo = (pan + 1) * np.pi / 4
		np.add.at(self.buf[:, 0], indices, senal * vol * np.cos(angulo))
		np.add.at(self.buf[:, 1], indices, senal * vol * np.sin(angulo))


def _grado(estilo: Estilo, raiz: int, grado: int) -> int:
	"""Nota MIDI de un grado de la escala (puede pasar de la octava o ser negativo)."""
	escala = ESCALAS[estilo.escala]
	return raiz + escala[grado % len(escala)] + 12 * (grado // len(escala))


def _motivo(rng: np.random.Generator, pasos: int, densidad: float) -> list[tuple[int, int, int]]:
	"""Motivo melódico: lista de (paso, salto de grado, duración en pasos)."""
	motivo = []
	paso = 0
	while paso < pasos:
		largo = int(rng.choice([1, 2, 2, 3, 4]))
		if rng.random() < densidad:
			motivo.append((paso, int(rng.choice([-2, -1, -1, 0, 1, 1, 2, 3])), largo))
		paso += largo
	return motivo


def componer(momento: str, numero: int = 1, estilo: Estilo | None = None) -> np.ndarray:
	"""Compone una pista del momento dado. Devuelve estéreo float32 a ``SR``, en bucle limpio.

	Con ``estilo`` se compone un momento que no es del juego (la música propia de un mod).
	"""
	estilo = estilo or ESTILOS[momento]
	rng = np.random.default_rng(zlib.crc32(f"{momento}:{numero}".encode()))
	# Cada número de pista cambia tonalidad, tempo y orden de los acordes.
	raiz = estilo.raiz + int(rng.choice([0, 0, 2, -2, 3, 5, -3])) * (0 if numero == 1 else 1)
	bpm = estilo.bpm * (1.0 if numero == 1 else float(rng.uniform(0.92, 1.08)))
	progresion = list(estilo.progresion)
	if numero > 1:
		giro = int(rng.integers(0, len(progresion)))
		progresion = progresion[giro:] + progresion[:giro]
		if rng.random() < 0.5:
			progresion[int(rng.integers(1, len(progresion)))] = int(rng.choice([1, 2, 3, 4, 5]))
	negra = 60.0 / bpm
	compas = 4 * negra
	vueltas = max(2, round(estilo.segundos / (compas * len(progresion))))
	compases = vueltas * len(progresion)
	pista = _Pista(compases * compas)
	semi = compas / 16
	capas = estilo.capas

	# Motivos de la melodía: forma A A' B A para que se reconozca un tema.
	motivo_a = _motivo(rng, 16, estilo.densidad)
	motivo_b = _motivo(rng, 16, estilo.densidad * 0.8)
	variante = [(p, s + int(rng.choice([0, 0, 1, -1])), d) for p, s, d in motivo_a]
	forma = [motivo_a, variante, motivo_b, motivo_a]
	orden_arpegio = [int(x) for x in rng.permutation(4)]
	patron_bajo = str(rng.choice(["x.......x.......", "x.....x.x.......", "x...x...x...x...", "x..x..x.x..x..x."]))
	percusion = PERCUSIONES[estilo.percusion]
	golpes = {tipo: _golpe(rng, tipo) for tipo in percusion}
	grado_melodia = 7

	for c in range(compases):
		t0 = c * compas
		grado = progresion[c % len(progresion)]
		acorde = [_grado(estilo, raiz, grado + salto) for salto in (0, 2, 4, 7)]
		# Los primeros compases entran poco a poco y hay un respiro a mitad: la pista tiene forma.
		seccion = c // len(progresion)
		lleno = vueltas < 3 or 0 < seccion < vueltas - 1 or vueltas == 2
		if "zumbido" in capas and c % 2 == 0:
			for nota, pan in ((raiz - 12, -0.3), (raiz - 5, 0.3)):
				pista.poner(pista.nota("colchon", nota, compas * 2.6), t0, capas["zumbido"] * 0.5, pan)
		if "colchon" in capas:
			for indice, nota in enumerate(acorde[:3]):
				pista.poner(pista.nota("colchon", nota, compas * 1.5), t0, capas["colchon"] * 0.3, (-0.5, 0.0, 0.5)[indice])
		if "bajo" in capas:
			for paso, marca in enumerate(patron_bajo):
				if marca == "x":
					nota = acorde[0] - 24 + (7 if paso >= 8 and rng.random() < 0.25 else 0)
					pista.poner(pista.nota("bajo", nota, negra * 1.5), t0 + paso * semi, capas["bajo"] * 0.55)
		if "arpegio" in capas and (lleno or seccion > 0):
			for paso in range(0, 16, 2):
				nota = acorde[orden_arpegio[(paso // 2) % 4]] + 12
				pista.poner(pista.nota(estilo.timbre_arpegio, nota, negra * 1.2), t0 + paso * semi, capas["arpegio"] * 0.3, 0.45 if (paso // 2) % 2 else -0.45)
		if "melodia" in capas and lleno:
			grado_melodia = max(3, min(13, grado_melodia))
			for paso, salto, largo in forma[c % 4]:
				grado_melodia = max(2, min(14, grado_melodia + salto))
				# En el tiempo fuerte la melodía cae en una nota del acorde.
				if paso % 8 == 0:
					grado_melodia = grado + 7 + int(rng.choice([0, 2, 4]))
				nota = _grado(estilo, raiz, grado_melodia)
				pista.poner(pista.nota(estilo.timbre_melodia, nota, max(0.25, largo * semi * 1.6)), t0 + paso * semi, capas["melodia"] * 0.42, 0.1)
		if "campanas" in capas and rng.random() < 0.6:
			nota = acorde[int(rng.integers(0, 3))] + 24
			pista.poner(pista.nota("campana", nota, 2.5), t0 + int(rng.integers(0, 8)) * 2 * semi, capas["campanas"] * 0.3, float(rng.uniform(-0.7, 0.7)))
		if lleno or seccion > 0:
			for tipo, patron in percusion.items():
				for paso, marca in enumerate((patron * 2)[:16]):
					if marca == "x":
						fuerza = 1.0 if paso % 4 == 0 else 0.7
						vol = {"bombo": 0.6, "tom": 0.45, "caja": 0.3, "platillo": 0.12, "sonaja": 0.14, "metal": 0.2}[tipo]
						pista.poner(golpes[tipo], t0 + paso * semi, vol * fuerza, {"platillo": 0.3, "sonaja": -0.3, "tom": -0.2}.get(tipo, 0.0))

	salida = pista.buf
	# Eco circular: también da la vuelta, así el bucle no se nota.
	if estilo.eco > 0:
		retardo = int(SR * negra * 0.75)
		eco = np.roll(salida, retardo, axis=0)[:, ::-1] * estilo.eco + np.roll(salida, retardo * 2, axis=0) * estilo.eco * 0.5
		salida = salida + eco
		suave = np.roll(salida, int(SR * 0.031), axis=0) * 0.25 + np.roll(salida, int(SR * 0.047), axis=0)[:, ::-1] * 0.2
		salida = salida + suave * estilo.eco
	salida = salida / (np.max(np.abs(salida)) + 1e-9)
	salida = np.tanh(salida * 1.6) / np.tanh(1.6) * 0.75
	return salida.astype(np.float32)
