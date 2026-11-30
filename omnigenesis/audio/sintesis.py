"""Sonidos de serie sintetizados con numpy.

El juego nunca se queda sin un sonido: todos los del catálogo tienen aquí su receta. Cada
sonido usa **su propio generador de azar**, con una semilla que sale de su nombre, así que
añadir o cambiar uno no altera ni una muestra de los demás (hay una prueba que lo comprueba).

Lógica de los earcons: lo bueno sube de tono y lo malo baja; aceptar sube y volver baja; un
error es grave; el borde de una lista es distinto del movimiento normal.

Al cambiar o añadir una receta hay que subir ``VERSION_CACHE``: el pack en disco se regenera.
"""

from __future__ import annotations

import zlib
from pathlib import Path
from typing import Callable

import numpy as np

from . import catalogo_sonidos as C

SR = 44100
VERSION_CACHE = 1

Receta = Callable[[np.random.Generator], np.ndarray]
RECETAS: dict[str, Receta] = {}


def semilla_de(nombre: str) -> int:
	"""Semilla propia y estable de un sonido."""
	return zlib.crc32(nombre.encode("utf-8"))


def receta(nombre: str) -> Callable[[Receta], Receta]:
	"""Registra la receta de un sonido del catálogo."""
	def registrar(funcion: Receta) -> Receta:
		RECETAS[nombre] = funcion
		return funcion
	return registrar


# --- Piezas básicas -----------------------------------------------------------------

def _t(segundos: float) -> np.ndarray:
	"""Eje de tiempo."""
	return np.arange(int(SR * segundos), dtype=np.float64) / SR


def _env(n: int, ataque: float = 0.005, caida: float = 0.05) -> np.ndarray:
	"""Envolvente con ataque y caída lineales, para que nada haga «clic»."""
	envolvente = np.ones(n)
	a = min(n // 2, max(1, int(SR * ataque)))
	c = min(n - a, max(1, int(SR * caida)))
	envolvente[:a] = np.linspace(0.0, 1.0, a)
	envolvente[n - c:] = np.linspace(1.0, 0.0, c)
	return envolvente


def _decae(n: int, ritmo: float = 6.0, ataque: float = 0.004) -> np.ndarray:
	"""Envolvente percusiva: ataque corto y caída exponencial."""
	envolvente = np.exp(-ritmo * np.arange(n) / SR)
	a = min(n, max(1, int(SR * ataque)))
	envolvente[:a] *= np.linspace(0.0, 1.0, a)
	final = min(n, 64)
	envolvente[n - final:] *= np.linspace(1.0, 0.0, final)
	return envolvente


def _onda(frecuencia: float | np.ndarray, segundos: float, timbre: str = "seno") -> np.ndarray:
	"""Oscilador. La frecuencia puede ser un valor o una curva (barridos)."""
	t = _t(segundos)
	if np.isscalar(frecuencia):
		fase = 2 * np.pi * float(frecuencia) * t
	else:
		fase = 2 * np.pi * np.cumsum(np.asarray(frecuencia, dtype=np.float64)) / SR
	if timbre == "seno":
		return np.sin(fase)
	if timbre == "suave":
		return np.sin(fase) + 0.3 * np.sin(2 * fase) + 0.12 * np.sin(3 * fase)
	if timbre == "campana":
		return np.sin(fase) + 0.5 * np.sin(2.76 * fase) + 0.25 * np.sin(5.4 * fase)
	if timbre == "metal":
		return np.sin(fase) + 0.6 * np.sin(1.5 * fase) + 0.4 * np.sin(2.01 * fase) + 0.2 * np.sin(3.98 * fase)
	if timbre == "sierra":
		return sum(np.sin(k * fase) / k for k in range(1, 9))
	if timbre == "cuadrada":
		return sum(np.sin(k * fase) / k for k in range(1, 12, 2))
	raise ValueError(f"Timbre desconocido: {timbre}")


def _curva(desde: float, hasta: float, segundos: float) -> np.ndarray:
	"""Curva de frecuencia exponencial para un barrido."""
	n = int(SR * segundos)
	return desde * (hasta / desde) ** np.linspace(0.0, 1.0, n)


def _nota(frecuencia: float, segundos: float, timbre: str = "suave", ritmo: float = 6.0) -> np.ndarray:
	"""Una nota percusiva."""
	onda = _onda(frecuencia, segundos, timbre)
	return onda * _decae(len(onda), ritmo)


def _sec(frecuencias: list[float], paso: float, duracion: float, timbre: str = "suave", ritmo: float = 6.0) -> np.ndarray:
	"""Notas una tras otra, solapadas."""
	total = int(SR * paso * (len(frecuencias) - 1)) + int(SR * duracion)
	salida = np.zeros(total)
	for indice, frecuencia in enumerate(frecuencias):
		nota = _nota(frecuencia, duracion, timbre, ritmo)
		inicio = int(SR * paso * indice)
		salida[inicio:inicio + len(nota)] += nota
	return salida


def _acorde(frecuencias: list[float], segundos: float, timbre: str = "suave", ataque: float = 0.05, caida: float = 0.4) -> np.ndarray:
	"""Notas a la vez con envolvente suave."""
	suma = sum(_onda(f, segundos, timbre) for f in frecuencias)
	return suma * _env(len(suma), ataque, caida)


def _ruido(rng: np.random.Generator, segundos: float) -> np.ndarray:
	"""Ruido blanco."""
	return rng.standard_normal(int(SR * segundos))


def _filtro(senal: np.ndarray, bajo: float = 0.0, alto: float = SR / 2) -> np.ndarray:
	"""Filtro paso banda por FFT con bordes suaves."""
	espectro = np.fft.rfft(senal)
	frecuencias = np.fft.rfftfreq(len(senal), 1 / SR)
	ganancia = np.ones_like(frecuencias)
	if bajo > 0:
		ganancia *= 1.0 / (1.0 + (bajo / np.maximum(frecuencias, 1e-6)) ** 4)
	if alto < SR / 2:
		ganancia *= 1.0 / (1.0 + (frecuencias / alto) ** 4)
	return np.fft.irfft(espectro * ganancia, len(senal))


def _norm(senal: np.ndarray, pico: float = 0.6) -> np.ndarray:
	"""Normaliza al pico pedido y pasa a float32."""
	maximo = float(np.max(np.abs(senal))) if len(senal) else 0.0
	if maximo > 0:
		senal = senal * (pico / maximo)
	return senal.astype(np.float32)


def _mezclar(*pistas: np.ndarray) -> np.ndarray:
	"""Suma pistas de distinta longitud."""
	salida = np.zeros(max(len(p) for p in pistas))
	for pista in pistas:
		salida[:len(pista)] += pista
	return salida


def _poner(destino: np.ndarray, trozo: np.ndarray, segundo: float, ganancia: float = 1.0) -> None:
	"""Suma un trozo en un instante; lo que se sale por el final da la vuelta (bucles sin corte)."""
	inicio = int(SR * segundo) % len(destino)
	indices = (inicio + np.arange(len(trozo))) % len(destino)
	np.add.at(destino, indices, trozo * ganancia)


def _bucle(senal: np.ndarray, fundido: float = 1.0) -> np.ndarray:
	"""Hace que el final empalme con el principio fundiendo la cola sobre la cabeza."""
	n = int(SR * fundido)
	if len(senal) <= 2 * n:
		return senal
	cuerpo = senal[:-n].copy()
	rampa = np.linspace(0.0, 1.0, n)
	cuerpo[:n] = cuerpo[:n] * rampa + senal[-n:] * (1.0 - rampa)
	return cuerpo


def _lfo(segundos: float, periodo: float, minimo: float = 0.0, maximo: float = 1.0, fase: float = 0.0) -> np.ndarray:
	"""Oscilación lenta con un número entero de ciclos, para que el bucle empalme."""
	ciclos = max(1, round(segundos / periodo))
	onda = 0.5 + 0.5 * np.sin(2 * np.pi * ciclos * _t(segundos) / segundos + fase)
	return minimo + (maximo - minimo) * onda


def _pad(frecuencias: list[float], segundos: float, timbre: str = "suave") -> np.ndarray:
	"""Colchón sostenido con frecuencias ajustadas a ciclos enteros (empalma en bucle)."""
	suma = np.zeros(int(SR * segundos))
	for indice, frecuencia in enumerate(frecuencias):
		exacta = round(frecuencia * segundos) / segundos
		suma += _onda(exacta, segundos, timbre) * _lfo(segundos, 5.0 + indice * 1.7, 0.5, 1.0, indice)
	return suma


N = {  # Notas usadas en las recetas (hercios).
	"do3": 130.81, "re3": 146.83, "mi3": 164.81, "fa3": 174.61, "sol3": 196.0, "la3": 220.0, "si3": 246.94,
	"do4": 261.63, "re4": 293.66, "mi4": 329.63, "fa4": 349.23, "sol4": 392.0, "la4": 440.0, "si4": 493.88,
	"do5": 523.25, "re5": 587.33, "mi5": 659.25, "fa5": 698.46, "sol5": 783.99, "la5": 880.0, "si5": 987.77,
	"do6": 1046.5, "mi6": 1318.5, "sol6": 1568.0,
}


# --- Guías de orientación --------------------------------------------------------------

@receta("guia_cerca")
def _guia_cerca(rng):
	return _norm(_sec([1320.0, 1320.0], 0.09, 0.1, "seno", 30.0), 0.55)


@receta("guia_lejos")
def _guia_lejos(rng):
	return _norm(_nota(330.0, 0.45, "seno", 7.0), 0.55)


@receta("guia_destino")
def _guia_destino(rng):
	return _norm(_sec([N["mi5"], N["sol5"], N["do6"]], 0.1, 0.28, "campana", 9.0), 0.55)


@receta("guia_habitable")
def _guia_habitable(rng):
	return _norm(_acorde([N["do4"], N["mi4"], N["sol4"], N["do5"]], 0.6, "suave", 0.03, 0.35), 0.5)


@receta("guia_hostil")
def _guia_hostil(rng):
	return _norm(_acorde([110.0, 116.5, 155.6], 0.6, "sierra", 0.02, 0.3), 0.45)


@receta("guia_desconocido")
def _guia_desconocido(rng):
	soplo = _filtro(_ruido(rng, 0.5), 500, 1400)
	return _norm(soplo * _env(len(soplo), 0.12, 0.3), 0.4)


@receta("nivel_subir")
def _nivel_subir(rng):
	onda = _onda(_curva(300, 1200, 0.35), 0.35, "suave")
	return _norm(onda * _env(len(onda), 0.02, 0.1), 0.5)


@receta("nivel_bajar")
def _nivel_bajar(rng):
	onda = _onda(_curva(1200, 300, 0.35), 0.35, "suave")
	return _norm(onda * _env(len(onda), 0.02, 0.1), 0.5)


# --- Avisos ------------------------------------------------------------------------------

@receta("aviso_normal")
def _aviso_normal(rng):
	return _norm(_nota(N["la4"], 0.3, "suave", 9.0), 0.45)


@receta("aviso_importante")
def _aviso_importante(rng):
	return _norm(_sec([N["la4"], N["mi5"]], 0.14, 0.3, "campana", 8.0), 0.55)


@receta("aviso_critico")
def _aviso_critico(rng):
	return _norm(_sec([196.0, 196.0, 196.0], 0.22, 0.3, "cuadrada", 9.0) + 0.5 * _sec([98.0, 98.0, 98.0], 0.22, 0.3, "seno", 7.0), 0.65)


@receta("exito")
def _exito(rng):
	return _norm(_sec([N["do5"], N["mi5"], N["sol5"]], 0.07, 0.25, "suave", 10.0), 0.5)


@receta("error")
def _error(rng):
	onda = _onda(_curva(180, 110, 0.4), 0.4, "sierra")
	return _norm(onda * _env(len(onda), 0.01, 0.15), 0.5)


@receta("construccion_terminada")
def _construccion(rng):
	golpe = _filtro(_ruido(rng, 0.12), 300, 3000) * _decae(int(SR * 0.12), 40.0)
	base = np.zeros(int(SR * 0.7))
	_poner(base, golpe, 0.0)
	_poner(base, golpe, 0.16, 0.8)
	return _norm(_mezclar(base, np.concatenate([np.zeros(int(SR * 0.32)), _nota(N["sol4"], 0.38, "campana", 7.0)])), 0.55)


@receta("tecnologia")
def _tecnologia(rng):
	return _norm(_sec([N["mi5"], N["la5"], N["do6"], N["mi6"]], 0.08, 0.5, "campana", 6.0), 0.5)


@receta("descubrimiento")
def _descubrimiento(rng):
	return _norm(_sec([N["sol4"], N["re5"], N["sol5"], N["si5"]], 0.12, 0.55, "campana", 4.5), 0.5)


@receta("crisis")
def _crisis(rng):
	curva = 220 + 70 * np.sin(2 * np.pi * 1.6 * _t(1.2))
	onda = _onda(curva, 1.2, "sierra")
	return _norm(_filtro(onda, 80, 2500) * _env(len(onda), 0.05, 0.3), 0.55)


@receta("guerra")
def _guerra(rng):
	base = np.zeros(int(SR * 1.2))
	tambor = _onda(_curva(140, 60, 0.25), 0.25, "seno") * _decae(int(SR * 0.25), 14.0)
	for instante in (0.0, 0.18, 0.36, 0.62):
		_poner(base, tambor, instante)
	cuerno = _onda(_curva(196, 233, 0.6), 0.6, "sierra")
	_poner(base, _filtro(cuerno, 100, 1500) * _env(len(cuerno), 0.08, 0.2), 0.5, 0.5)
	return _norm(base, 0.6)


@receta("paz")
def _paz(rng):
	return _norm(_acorde([N["fa3"], N["la3"], N["do4"], N["fa4"], N["la4"]], 1.2, "suave", 0.25, 0.6), 0.5)


@receta("tratado")
def _tratado(rng):
	return _norm(_sec([N["re5"], N["la4"], N["re5"]], 0.2, 0.3, "campana", 7.0), 0.5)


@receta("fundacion")
def _fundacion(rng):
	grave = _nota(N["do3"], 0.9, "suave", 3.0)
	return _norm(_mezclar(grave, np.concatenate([np.zeros(int(SR * 0.15)), _acorde([N["do4"], N["sol4"], N["mi5"]], 0.75, "suave", 0.2, 0.4)])), 0.55)


@receta("extincion")
def _extincion(rng):
	notas = _sec([N["la4"], N["fa4"], N["re4"], N["si3"], N["sol3"]], 0.2, 0.4, "suave", 5.0)
	return _norm(notas * np.linspace(1.0, 0.25, len(notas)), 0.5)


@receta("mutacion")
def _mutacion(rng):
	curva = 400 + 300 * np.sin(2 * np.pi * 9 * _t(0.6)) * np.linspace(0.2, 1.0, int(SR * 0.6))
	onda = _onda(curva, 0.6, "suave")
	return _norm(onda * _env(len(onda), 0.02, 0.2), 0.45)


@receta("era_nueva")
def _era_nueva(rng):
	fanfarria = _sec([N["do4"], N["sol4"], N["do5"], N["mi5"], N["sol5"]], 0.22, 0.9, "metal", 2.5)
	final = np.concatenate([np.zeros(int(SR * 1.0)), _acorde([N["do4"], N["mi4"], N["sol4"], N["do5"], N["mi5"]], 1.2, "suave", 0.1, 0.7)])
	return _norm(_mezclar(fanfarria, final)[: int(SR * 2.2)] * _env(int(SR * 2.2), 0.01, 0.4), 0.6)


@receta("lanzamiento")
def _lanzamiento(rng):
	rugido = _filtro(_ruido(rng, 1.5), 40, 900) * np.linspace(0.2, 1.0, int(SR * 1.5)) ** 2
	tono = _onda(_curva(60, 320, 1.5), 1.5, "sierra") * 0.3
	return _norm((rugido / np.max(np.abs(rugido)) + tono) * _env(int(SR * 1.5), 0.05, 0.25), 0.6)


@receta("llegada")
def _llegada(rng):
	barrido = _onda(_curva(900, 220, 0.6), 0.6, "suave") * _env(int(SR * 0.6), 0.02, 0.2)
	return _norm(_mezclar(barrido, np.concatenate([np.zeros(int(SR * 0.55)), _nota(N["la4"], 0.45, "campana", 7.0)])), 0.5)


@receta("comercio")
def _comercio(rng):
	base = np.zeros(int(SR * 0.5))
	for instante, frecuencia in ((0.0, 2400.0), (0.07, 3100.0), (0.15, 2700.0), (0.24, 3500.0)):
		_poner(base, _nota(frecuencia, 0.2, "metal", 25.0), instante)
	return _norm(base[: int(SR * 0.5)], 0.4)


@receta("dinero")
def _dinero(rng):
	return _norm(_sec([2800.0, 3700.0], 0.05, 0.22, "metal", 22.0), 0.4)


@receta("protesta")
def _protesta(rng):
	murmullo = _filtro(_ruido(rng, 1.0), 250, 1800)
	pulso = 0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 3.5 * _t(1.0) + rng.uniform(0, 3)))
	return _norm(murmullo * pulso * _env(len(murmullo), 0.1, 0.3), 0.5)


@receta("eleccion")
def _eleccion(rng):
	mazo = _filtro(_ruido(rng, 0.1), 150, 1500) * _decae(int(SR * 0.1), 45.0)
	return _norm(_mezclar(mazo * 1.5, np.concatenate([np.zeros(int(SR * 0.15)), _sec([N["sol4"], N["si4"], N["re5"]], 0.12, 0.35, "suave", 7.0)])), 0.5)


@receta("megaestructura")
def _megaestructura(rng):
	return _norm(_acorde([55.0, 82.4, 110.0, 164.8, 220.0, 329.6], 1.8, "metal", 0.4, 0.8), 0.6)


@receta("contacto")
def _contacto(rng):
	return _norm(_sec([N["sol4"], N["la4"], N["fa4"], N["fa3"], N["do4"]], 0.24, 0.45, "seno", 4.0), 0.5)


@receta("hambre")
def _hambre(rng):
	return _norm(_sec([N["mi4"], N["do4"]], 0.3, 0.4, "seno", 5.0), 0.45)


@receta("epidemia")
def _epidemia(rng):
	base = np.zeros(int(SR * 0.9))
	instante = 0.0
	while instante < 0.75:
		_poner(base, _nota(float(rng.uniform(150, 210)), 0.15, "sierra", 18.0), instante)
		instante += float(rng.uniform(0.09, 0.2))
	return _norm(_filtro(base, 80, 1400), 0.5)


@receta("victoria")
def _victoria(rng):
	fanfarria = _sec([N["do5"], N["do5"], N["sol5"], N["mi5"], N["sol5"], N["do6"]], 0.2, 0.7, "metal", 3.0)
	final = np.concatenate([np.zeros(int(SR * 1.2)), _acorde([N["do4"], N["sol4"], N["do5"], N["mi5"], N["sol5"], N["do6"]], 1.3, "suave", 0.05, 0.8)])
	return _norm(_mezclar(fanfarria, final)[: int(SR * 2.5)] * _env(int(SR * 2.5), 0.01, 0.4), 0.6)


# --- Interfaz ------------------------------------------------------------------------------

@receta("menu_mover")
def _menu_mover(rng):
	return _norm(_nota(700.0, 0.05, "seno", 60.0), 0.35)


@receta("menu_borde")
def _menu_borde(rng):
	return _norm(_nota(180.0, 0.1, "cuadrada", 35.0), 0.4)


@receta("menu_ok")
def _menu_ok(rng):
	return _norm(_sec([880.0, 1320.0], 0.06, 0.1, "suave", 25.0), 0.45)


@receta("menu_atras")
def _menu_atras(rng):
	return _norm(_sec([880.0, 587.0], 0.06, 0.1, "suave", 25.0), 0.45)


@receta("menu_ajuste")
def _menu_ajuste(rng):
	return _norm(_nota(1100.0, 0.06, "seno", 55.0), 0.3)


@receta("pestana")
def _pestana(rng):
	return _norm(_sec([520.0, 780.0], 0.05, 0.08, "campana", 30.0), 0.4)


@receta("abrir_dialogo")
def _abrir_dialogo(rng):
	onda = _onda(_curva(400, 800, 0.2), 0.2, "suave")
	return _norm(onda * _env(len(onda), 0.01, 0.08), 0.4)


@receta("cerrar_dialogo")
def _cerrar_dialogo(rng):
	onda = _onda(_curva(800, 400, 0.2), 0.2, "suave")
	return _norm(onda * _env(len(onda), 0.01, 0.08), 0.4)


@receta("turno_inicio")
def _turno_inicio(rng):
	return _norm(_sec([N["do4"], N["sol4"]], 0.1, 0.22, "campana", 10.0), 0.45)


@receta("turno_fin")
def _turno_fin(rng):
	return _norm(_sec([N["sol4"], N["do5"]], 0.1, 0.22, "campana", 10.0), 0.45)


@receta("guardado")
def _guardado(rng):
	return _norm(_sec([N["mi5"], N["sol5"], N["mi5"], N["do6"]], 0.07, 0.2, "suave", 14.0), 0.45)


@receta("cargado")
def _cargado(rng):
	return _norm(_sec([N["do6"], N["sol5"], N["mi5"], N["sol5"]], 0.07, 0.2, "suave", 14.0), 0.45)


@receta("marca")
def _marca(rng):
	return _norm(_sec([1500.0, 1500.0], 0.08, 0.1, "cuadrada", 30.0), 0.35)


@receta("progreso")
def _progreso(rng):
	return _norm(_nota(950.0, 0.08, "seno", 40.0), 0.25)


@receta("busqueda_sin_resultados")
def _sin_resultados(rng):
	return _norm(_sec([440.0, 370.0], 0.12, 0.18, "seno", 12.0), 0.4)


@receta("casilla_si")
def _casilla_si(rng):
	return _norm(_nota(1400.0, 0.08, "suave", 40.0), 0.35)


@receta("casilla_no")
def _casilla_no(rng):
	return _norm(_nota(600.0, 0.08, "suave", 40.0), 0.35)


@receta("arbol_expandir")
def _arbol_expandir(rng):
	return _norm(_sec([600.0, 750.0, 900.0], 0.03, 0.06, "seno", 45.0), 0.35)


@receta("arbol_contraer")
def _arbol_contraer(rng):
	return _norm(_sec([900.0, 750.0, 600.0], 0.03, 0.06, "seno", 45.0), 0.35)


@receta("texto_tecla")
def _texto_tecla(rng):
	return _norm(_nota(1800.0, 0.03, "seno", 90.0), 0.22)


@receta("texto_borrar")
def _texto_borrar(rng):
	return _norm(_nota(420.0, 0.05, "seno", 60.0), 0.28)


@receta("lista_columna")
def _lista_columna(rng):
	return _norm(_nota(980.0, 0.06, "campana", 50.0), 0.3)


# --- Ambientes (bucles) ----------------------------------------------------------------------

def _viento(rng: np.random.Generator, segundos: float, bajo: float, alto: float, periodo: float = 6.0) -> np.ndarray:
	"""Ruido filtrado que respira."""
	base = _filtro(_ruido(rng, segundos + 1.0), bajo, alto)
	base = _bucle(base, 1.0)
	return base / (np.max(np.abs(base)) + 1e-9) * _lfo(len(base) / SR, periodo, 0.35, 1.0)


def _salpicar(rng: np.random.Generator, destino: np.ndarray, cantidad: int, fabricar: Callable[[], np.ndarray], ganancia: float = 1.0) -> None:
	"""Reparte sucesos sueltos por el bucle."""
	segundos = len(destino) / SR
	for _ in range(cantidad):
		_poner(destino, fabricar(), float(rng.uniform(0, segundos)), ganancia * float(rng.uniform(0.4, 1.0)))


def _ambiente(nombre: str, segundos: float, construir: Callable[[np.random.Generator, float], np.ndarray]) -> None:
	"""Registra un ambiente: se construye ya con la longitud del bucle."""
	def hacer(rng: np.random.Generator) -> np.ndarray:
		return _norm(construir(rng, segundos), 0.4)
	RECETAS[nombre] = hacer


def _amb_cosmogenesis(rng, s):
	base = _viento(rng, s, 30, 300, 8.0) * 0.8 + _pad([41.2, 61.7], s, "seno") * 0.25
	_salpicar(rng, base, 40, lambda: _onda(_curva(float(rng.uniform(200, 500)), float(rng.uniform(600, 1400)), 0.09), 0.09, "seno") * _decae(int(SR * 0.09), 25.0), 0.35)
	return base


def _amb_evolucion(rng, s):
	base = _viento(rng, s, 200, 2500, 5.0) * 0.6
	_salpicar(rng, base, 55, lambda: _onda(_curva(float(rng.uniform(300, 700)), float(rng.uniform(800, 2000)), 0.07), 0.07, "seno") * _decae(int(SR * 0.07), 30.0), 0.4)
	_salpicar(rng, base, 10, lambda: _onda(float(rng.uniform(180, 260)) + 12 * np.sin(2 * np.pi * 40 * _t(0.4)), 0.4, "sierra") * _env(int(SR * 0.4), 0.1, 0.2) * 0.3, 0.3)
	return base


def _amb_primitiva(rng, s):
	base = _viento(rng, s, 100, 900, 7.0) * 0.5
	_salpicar(rng, base, 260, lambda: _filtro(_ruido(rng, 0.03), 1500, 7000) * _decae(int(SR * 0.03), 80.0), 0.5)
	tambor = _onda(_curva(110, 70, 0.3), 0.3, "seno") * _decae(int(SR * 0.3), 10.0)
	for golpe in range(int(s / 2)):
		_poner(base, tambor, golpe * 2.0, 0.35)
		_poner(base, tambor, golpe * 2.0 + 0.5, 0.2)
	return base


def _amb_antigua(rng, s):
	base = _viento(rng, s, 150, 1200, 6.0) * 0.45
	murmullo = _bucle(_filtro(_ruido(rng, s + 1.0), 300, 1500), 1.0)
	base += murmullo / np.max(np.abs(murmullo)) * _lfo(s, 3.0, 0.1, 0.35)
	_salpicar(rng, base, 6, lambda: _nota(float(rng.choice([N["re4"], N["la4"], N["re5"]])), 1.6, "campana", 2.5), 0.4)
	return base


def _amb_industrial(rng, s):
	base = _pad([55.0, 110.0], s, "sierra") * 0.12
	soplo = _filtro(_ruido(rng, 0.35), 800, 5000) * _env(int(SR * 0.35), 0.02, 0.25)
	golpe = _filtro(_ruido(rng, 0.08), 200, 2500) * _decae(int(SR * 0.08), 45.0)
	for paso in range(int(s / 0.5)):
		_poner(base, soplo, paso * 0.5, 0.35 if paso % 2 == 0 else 0.2)
		if paso % 4 == 2:
			_poner(base, golpe, paso * 0.5 + 0.1, 0.8)
	return base


def _amb_contemporanea(rng, s):
	base = _pad([50.0, 100.0, 150.0], s, "seno") * 0.18 + _viento(rng, s, 100, 2000, 9.0) * 0.4
	_salpicar(rng, base, 24, lambda: _nota(float(rng.choice([1200.0, 1600.0, 2000.0])), 0.06, "seno", 50.0), 0.25)
	return base


def _amb_orbital(rng, s):
	base = _viento(rng, s, 300, 3000, 12.0) * 0.4 + _pad([73.4], s, "seno") * 0.15
	pitido = _nota(1000.0, 0.09, "seno", 35.0)
	for paso in range(int(s / 2)):
		_poner(base, pitido, paso * 2.0, 0.3)
	_salpicar(rng, base, 10, lambda: _sec([1800.0, 2200.0], 0.05, 0.06, "seno", 50.0), 0.2)
	return base


def _amb_interplanetaria(rng, s):
	base = _pad([36.7, 55.0, 73.4], s, "sierra") * 0.18 + _viento(rng, s, 60, 500, 10.0) * 0.4
	_salpicar(rng, base, 8, lambda: _nota(float(rng.choice([660.0, 880.0, 990.0])), 0.8, "seno", 4.0), 0.25)
	return base


def _amb_interestelar(rng, s):
	base = _pad([32.7, 49.0, 98.0], s, "seno") * 0.3 + _viento(rng, s, 30, 250, 14.0) * 0.35
	_salpicar(rng, base, 6, lambda: _nota(float(rng.choice([N["mi5"], N["si5"], N["sol5"]])), 2.5, "seno", 1.5), 0.2)
	return base


def _amb_galactica(rng, s):
	base = _pad([N["do3"], N["sol3"], N["re4"], N["la4"]], s, "suave") * 0.2 + _pad([65.4], s, "seno") * 0.2
	_salpicar(rng, base, 16, lambda: _nota(float(rng.choice([N["mi5"], N["sol5"], N["re5"], N["do6"]])), 1.2, "campana", 3.0), 0.15)
	return base


def _amb_intergalactica(rng, s):
	base = _pad([27.5, 41.2, 55.0], s, "seno") * 0.35 + _viento(rng, s, 20, 150, 16.0) * 0.3
	_salpicar(rng, base, 12, lambda: _nota(float(rng.uniform(1500, 3500)), 1.5, "seno", 3.0), 0.1)
	return base


def _amb_trascendencia(rng, s):
	base = _pad([N["do4"], N["sol4"], N["do5"], N["mi5"], N["si5"]], s, "seno") * 0.2
	_salpicar(rng, base, 22, lambda: _nota(float(rng.choice([N["do6"], N["mi6"], N["sol6"], N["si5"]])), 2.0, "campana", 2.0), 0.12)
	return base


def _amb_oceano(rng, s):
	return _viento(rng, s, 80, 1800, 7.0) + _viento(rng, s, 800, 5000, 3.5) * 0.25


def _amb_bosque(rng, s):
	base = _viento(rng, s, 400, 4000, 6.0) * 0.5
	def trino():
		f = float(rng.uniform(2200, 4200))
		return _onda(f + 400 * np.sin(2 * np.pi * float(rng.uniform(15, 30)) * _t(0.18)), 0.18, "seno") * _env(int(SR * 0.18), 0.02, 0.08)
	_salpicar(rng, base, 26, trino, 0.25)
	return base


def _amb_desierto(rng, s):
	return _viento(rng, s, 300, 2500, 9.0) * 0.8 + _viento(rng, s, 2500, 9000, 4.0) * 0.12


def _amb_hielo(rng, s):
	base = _viento(rng, s, 500, 6000, 8.0) * 0.7
	_salpicar(rng, base, 9, lambda: _filtro(_ruido(rng, 0.05), 2500, 9000) * _decae(int(SR * 0.05), 70.0), 0.5)
	return base


def _amb_ciudad(rng, s):
	murmullo = _bucle(_filtro(_ruido(rng, s + 1.0), 200, 1800), 1.0)
	base = murmullo / np.max(np.abs(murmullo)) * _lfo(s, 4.0, 0.4, 0.9) + _pad([60.0], s, "seno") * 0.1
	_salpicar(rng, base, 12, lambda: _filtro(_ruido(rng, 0.06), 300, 2500) * _decae(int(SR * 0.06), 50.0), 0.4)
	return base


def _amb_estacion(rng, s):
	base = _viento(rng, s, 200, 2600, 15.0) * 0.5 + _pad([120.0], s, "seno") * 0.1
	_salpicar(rng, base, 6, lambda: _nota(1400.0, 0.08, "seno", 40.0), 0.2)
	return base


def _amb_vacio(rng, s):
	return _pad([30.9, 46.2], s, "seno") * 0.6 + _viento(rng, s, 20, 120, 18.0) * 0.15


for _nombre, _funcion in list(globals().items()):
	if _nombre.startswith("_amb_") and callable(_funcion):
		_id = _nombre[1:]
		_ambiente(_id, C.SONIDOS[_id].segundos, _funcion)


# --- Uso -------------------------------------------------------------------------------------

def generar(nombre: str) -> np.ndarray:
	"""Sintetiza un sonido del catálogo: float32 mono a ``SR``."""
	if nombre not in RECETAS:
		raise KeyError(f"No hay receta para el sonido «{nombre}»")
	return RECETAS[nombre](np.random.default_rng(semilla_de(nombre)))


def generar_todos() -> dict[str, np.ndarray]:
	"""Todos los sonidos del catálogo."""
	return {nombre: generar(nombre) for nombre in C.nombres()}


def nivel(senal: np.ndarray) -> float:
	"""Nivel de un sonido: RMS de su tramo de 0,3 s más fuerte (sirve para igualar packs)."""
	mono = senal if senal.ndim == 1 else senal.mean(axis=1)
	ventana = min(len(mono), int(SR * 0.3))
	if ventana == 0:
		return 0.0
	cuadrados = np.concatenate([[0.0], np.cumsum(mono.astype(np.float64) ** 2)])
	paso = max(1, ventana // 4)
	inicios = np.arange(0, len(mono) - ventana + 1, paso)
	energias = cuadrados[inicios + ventana] - cuadrados[inicios]
	return float(np.sqrt(np.max(energias) / ventana))


def escribir_ogg(ruta: Path, senal: np.ndarray, frecuencia: int = SR, calidad: float = 0.4) -> None:
	"""Guarda en OGG Vorbis a trozos y de forma atómica (el codificador gasta mucha pila de una vez)."""
	import os

	import soundfile as sf

	ruta.parent.mkdir(parents=True, exist_ok=True)
	temporal = ruta.with_suffix(ruta.suffix + ".tmp")
	canales = 1 if senal.ndim == 1 else senal.shape[1]
	with sf.SoundFile(str(temporal), "w", samplerate=frecuencia, channels=canales, format="OGG", subtype="VORBIS", compression_level=calidad) as archivo:
		for inicio in range(0, len(senal), 8192):
			archivo.write(senal[inicio:inicio + 8192])
	os.replace(temporal, ruta)


def leer_audio(ruta: Path, frecuencia: int = SR) -> np.ndarray:
	"""Lee un archivo de audio como float32 y lo lleva a la frecuencia del mezclador."""
	import soundfile as sf

	datos, original = sf.read(str(ruta), dtype="float32", always_2d=False)
	if original != frecuencia and len(datos):
		largo = int(round(len(datos) * frecuencia / original))
		ejes = np.linspace(0.0, len(datos) - 1, largo)
		if datos.ndim == 1:
			datos = np.interp(ejes, np.arange(len(datos)), datos).astype(np.float32)
		else:
			datos = np.stack([np.interp(ejes, np.arange(len(datos)), datos[:, c]) for c in range(datos.shape[1])], axis=1).astype(np.float32)
	return datos
