"""Pruebas del audio sin tarjeta de sonido ni lector: catálogo, síntesis, mezclador, voz, música y fachada."""

from __future__ import annotations

import numpy as np
import pytest

from omnigenesis.audio import Audio, catalogo_sonidos as C, musica, sintesis, sintesis_musica
from omnigenesis.audio.mezclador import Mezclador, SR
from omnigenesis.audio.voz import Voz

AVISOS_DEL_CONTRATO = [
	"aviso_normal", "aviso_importante", "aviso_critico", "exito", "error", "construccion_terminada", "tecnologia",
	"descubrimiento", "crisis", "guerra", "paz", "tratado", "fundacion", "extincion", "mutacion", "era_nueva",
	"lanzamiento", "llegada", "comercio", "dinero", "protesta", "eleccion", "megaestructura", "contacto", "hambre",
	"epidemia", "victoria",
]
ERAS = ["cosmogenesis", "evolucion", "primitiva", "antigua", "industrial", "contemporanea", "orbital", "interplanetaria",
	"interestelar", "galactica", "intergalactica", "trascendencia"]


def test_catalogo_completo_y_sin_huecos():
	assert set(sintesis.RECETAS) == set(C.nombres())
	assert len(C.nombres()) == len(set(C.nombres()))
	for nombre in AVISOS_DEL_CONTRATO:
		assert C.SONIDOS[nombre].grupo == "aviso"
	for era in ERAS:
		assert C.es_bucle(f"amb_{era}")
	for sonido in C.SONIDOS.values():
		assert sonido.grupo in C.GRUPOS
		assert sonido.nombre and sonido.descripcion
	assert {"guia_cerca", "guia_lejos", "guia_destino", "nivel_subir", "nivel_bajar"} <= C.ORIENTACION
	assert {"menu_mover", "menu_borde", "menu_ok", "menu_atras", "texto_tecla", "texto_borrar", "lista_columna"} <= set(C.nombres())


def test_todos_los_sonidos_se_sintetizan_bien():
	for nombre in C.nombres():
		senal = sintesis.generar(nombre)
		assert senal.dtype == np.float32 and senal.ndim == 1, nombre
		assert np.isfinite(senal).all(), nombre
		assert 0.05 < float(np.abs(senal).max()) <= 1.0, nombre
		assert abs(len(senal) / sintesis.SR - C.SONIDOS[nombre].segundos) < 0.7, nombre


def test_cada_sonido_tiene_su_semilla(monkeypatch):
	antes = {nombre: sintesis.generar(nombre) for nombre in ("protesta", "epidemia", "amb_bosque")}
	assert np.array_equal(antes["protesta"], sintesis.generar("protesta"))
	# Cambiar la receta de un sonido (que además gasta azar) no altera ni una muestra de los demás.
	monkeypatch.setitem(sintesis.RECETAS, "protesta", lambda rng: (rng.standard_normal(1000) * 0.1).astype(np.float32))
	assert not np.array_equal(antes["protesta"][:1000], sintesis.generar("protesta"))
	assert np.array_equal(antes["epidemia"], sintesis.generar("epidemia"))
	assert np.array_equal(antes["amb_bosque"], sintesis.generar("amb_bosque"))
	assert len({sintesis.semilla_de(n) for n in C.nombres()}) == len(C.nombres())


def test_los_bucles_empalman():
	for nombre in ("amb_oceano", "amb_industrial"):
		senal = sintesis.generar(nombre)
		salto = abs(float(senal[0]) - float(senal[-1]))
		tipico = float(np.abs(np.diff(senal)).max())
		assert salto <= tipico * 1.5 + 1e-3, nombre


def test_mezclador_mezcla_buses_y_termina_canales():
	mez = Mezclador(sin_dispositivo=True)
	assert not mez.abrir() and not mez.hay_salida()
	mez.registrar("tono", np.full(SR // 10, 0.5, dtype=np.float32))
	assert mez.sonar("no_existe") is None
	mez.sonar("tono", bus="interfaz", pan=-1.0)
	bloque = mez.mezclar(1024)
	assert bloque.shape == (1024, 2) and bloque.dtype == np.float32
	assert bloque[:, 0].max() > 0.3 and abs(bloque[:, 1]).max() < 1e-6
	mez.mezclar(SR)
	assert mez.sonando() == []
	mez.fijar_volumen("interfaz", 0.0)
	mez.sonar("tono", bus="interfaz")
	assert np.abs(mez.mezclar(512)).max() == 0.0


def test_ducking_baja_musica_pero_no_la_guia():
	mez = Mezclador(sin_dispositivo=True)
	largo = np.full(SR * 3, 0.4, dtype=np.float32)
	mez.sonar(largo, bus="musica", bucle=True)
	antes = float(mez.mezclar(2048)[-1, 0])
	mez.sonar(largo, bus="narracion")
	for _ in range(30):
		mez.mezclar(2048)
	mez.parar_bus("narracion")
	mez.hablar(5.0)
	con_duck = float(mez.mezclar(2048)[-1, 0])
	assert con_duck < antes * 0.6
	mez.parar_todo()
	mez.sonar(largo, bus="guia")
	assert float(mez.mezclar(2048)[-1, 0]) == pytest.approx(antes, rel=0.01)
	mez.hablar(0)


def test_no_se_roba_el_canal_de_guia_y_hay_limite():
	mez = Mezclador(sin_dispositivo=True)
	tono = np.full(SR, 0.01, dtype=np.float32)
	guia = mez.sonar(tono, bus="guia")
	for _ in range(60):
		mez.sonar(tono, bus="avisos")
	mez.mezclar(64)
	assert guia.vivo
	assert len(mez.sonando("avisos")) <= 32


def test_fundido_y_limitador_y_mono():
	mez = Mezclador(sin_dispositivo=True)
	canal = mez.sonar(np.full(SR * 2, 0.5, dtype=np.float32), bus="musica", bucle=True, fundido=0.5)
	primero = mez.mezclar(1024)
	assert primero[0, 0] < primero[-1, 0]
	canal.parar(0.1)
	mez.mezclar(SR)
	assert not canal.vivo
	for _ in range(10):
		mez.sonar(np.full(4096, 0.9, dtype=np.float32), bus="avisos", pan=1.0)
	mez.mono = True
	bloque = mez.mezclar(1024)
	assert np.abs(bloque).max() <= 1.0
	assert np.allclose(bloque[:, 0], bloque[:, 1])


def test_voz_muda_historial_y_repaso():
	voz = Voz(muda=True)
	voz.decir("uno")
	voz.decir("dos", interrumpir=True)
	voz.decir("solo historial", hablar=False)
	voz.decir("no se guarda", guardar=False)
	voz.decir("para curiosos", detalle="mucho")
	assert voz.dicho == ["uno", "dos", "no se guarda"]
	assert list(voz.historial) == ["uno", "dos", "solo historial"]
	assert voz.repasar(-1) == "solo historial"
	assert voz.repasar(-1) == "dos"
	voz.decir("nuevo")
	# En modo repaso un mensaje nuevo no mueve la posición.
	assert voz.repasar(-1) == "uno"
	assert voz.repasar(999) == "nuevo"
	voz.detalle = "poco"
	voz.decir("Granja (pulsa Intro para construir) Ayuda: produce alimento")
	assert voz.dicho[-1] == "Granja"
	voz.activa = False
	voz.decir("callado")
	assert voz.dicho[-1] != "callado" and voz.historial[-1] == "callado"


def test_voz_sin_foco_calla_pero_guarda():
	voz = Voz(muda=True)
	voz.callar_sin_foco = True
	voz.con_foco = False
	voz.decir("aviso")
	assert voz.dicho == [] and list(voz.historial) == ["aviso"]


def test_cola_de_voz_coalesce_interrumpibles():
	class Salida:
		def __init__(self):
			self.dichos = []

		def speak(self, texto, interrupt=False):
			self.dichos.append(texto)

		def braille(self, texto):
			pass

	voz = Voz(muda=False, en_hilo=True)
	voz._salida = Salida()
	avisado = []
	voz.al_hablar = avisado.append
	# Se llena la cola antes de arrancar el hilo: de los interrumpibles seguidos solo sale el último.
	for texto in ("a", "b", "c"):
		voz._cola.put((texto, True))
	voz._encolar("aviso final", False)
	voz.cerrar()
	assert voz._salida.dichos == ["c", "aviso final"]
	assert avisado and all(segundos > 0 for segundos in avisado)


def test_musica_tiene_todos_los_momentos_y_compone():
	esperados = {"menu", "crisis", "guerra", "paz", "descubrimiento", "victoria", "derrota", "transicion_era", "tutorial",
		"creditos", "exploracion_espacial", "diplomacia", "calma", "tension"} | {f"era_{e}" for e in ERAS}
	assert set(musica.MOMENTOS) == esperados
	pista = sintesis_musica.componer("tension", 1)
	assert pista.ndim == 2 and pista.shape[1] == 2 and pista.dtype == np.float32
	assert 55 <= len(pista) / sintesis_musica.SR <= 125
	assert np.isfinite(pista).all() and np.abs(pista).max() <= 1.0
	assert np.array_equal(pista, sintesis_musica.componer("tension", 1))
	assert not np.array_equal(pista[:10000], sintesis_musica.componer("tension", 2)[:10000])


def test_musica_es_ampliable_soltando_archivos(tmp_path):
	carpeta = tmp_path / "paz"
	carpeta.mkdir(parents=True)
	tono = (np.sin(np.arange(SR) / 20) * 0.2).astype(np.float32)
	sintesis.escribir_ogg(carpeta / "gen_paz_01.ogg", tono)
	assert [p.name for p in musica.pistas("paz", base=tmp_path)] == ["gen_paz_01.ogg"]
	sintesis.escribir_ogg(carpeta / "mi_cancion.ogg", tono)
	assert {p.name for p in musica.pistas("paz", "mezclar", tmp_path)} == {"gen_paz_01.ogg", "mi_cancion.ogg"}
	assert [p.name for p in musica.pistas("paz", "solo_mia", tmp_path)] == ["mi_cancion.ogg"]
	assert [p.name for p in musica.pistas("paz", "solo_generada", tmp_path)] == ["gen_paz_01.ogg"]
	mez = Mezclador(sin_dispositivo=True)
	gestor = musica.Musica(mez, base=tmp_path, en_hilo=False)
	gestor.modo = "solo_mia"
	gestor.poner("paz")
	assert gestor.pista.name == "mi_cancion.ogg"
	assert len(mez.sonando("musica")) == 1
	# Al cambiar de pista no repite la última.
	gestor.modo = "mezclar"
	gestor.poner("paz", forzar=True)
	assert gestor.pista.name == "gen_paz_01.ogg"
	gestor.activar(False)
	mez.mezclar(SR * 3)
	assert mez.sonando("musica") == []


def test_fachada_audio_en_modo_pruebas():
	audio = Audio(pruebas=True, config={"vol_musica": 0.2, "voz_detalle": "mucho", "musica": False})
	assert audio.iniciar() is False
	assert audio.mezclador.vols["musica"] == pytest.approx(0.2)
	assert audio.sonar("menu_ok") is not None
	assert audio.sonar("no_existe") is None
	assert audio.sonido_de_aviso({"sonido": "tratado", "prioridad": 1}) == "tratado"
	assert audio.sonido_de_aviso({"sonido": "", "prioridad": 3, "categoria": "economia"}) == "aviso_critico"
	assert audio.sonido_de_aviso({"sonido": "raro", "prioridad": 1, "categoria": "tecnologia"}) == "tecnologia"
	assert audio.sonido_de_aviso({"prioridad": 2}) == "aviso_importante"
	assert audio.ambiente_de("industrial") == "amb_industrial"
	assert len(audio.mezclador.sonando("ambiente")) == 1
	assert audio.ambiente_de("industrial", "oceano") == "amb_oceano"
	audio.aplicar_config({"ambiente": False})
	audio.mezclador.mezclar(SR * 3)
	assert audio.mezclador.sonando("ambiente") == []
	audio.decir("hola")
	assert audio.voz.dicho == ["hola"]
	audio.aplicar_config({"guia_paneo": False})
	assert audio.guia("guia_cerca", pan=1.0).pan == 0.0
	audio.cerrar()
