"""Pruebas de la interfaz hablada con un robot que pulsa teclas.

Sin ventana, sin tarjeta de sonido y con la voz muda: lo dicho queda en ``app.voz.dicho``.
"""

from __future__ import annotations

import pygame
import pytest

from omnigenesis.juego import arranque, interprete, menus
from omnigenesis.presentacion import modelo as M
from omnigenesis.presentacion.sesion import Sesion


@pytest.fixture
def app(tmp_path):
	"""Aplicación hablada de pruebas, ya pasada la pantalla de la primera vez."""
	sesion = Sesion(pruebas=True, carpeta_config=tmp_path)
	sesion.cfg.poner("general.version_vista", "probada")
	aplicacion_hablada = arranque.preparar(sesion, pruebas=True)
	yield aplicacion_hablada
	sesion.cerrar()


def dicho(app) -> str:
	"""Todo lo dicho hasta ahora, en un solo texto."""
	return " | ".join(app.voz.dicho)


def ultimo(app) -> str:
	"""Lo último que se ha dicho."""
	return app.voz.dicho[-1] if app.voz.dicho else ""


def saltar_narraciones(app) -> None:
	"""Cierra con Escape las escenas narradas que hayan quedado arriba (hitos, eras, tutorial)."""
	while isinstance(app.cima(), menus.Dialogo):
		app.inyectar(pygame.K_ESCAPE)


def pulsar(app, *teclas: int) -> None:
	"""Pulsa varias teclas seguidas. Entre una y otra salta las narraciones que aparezcan."""
	for tecla in teclas:
		app.inyectar(tecla)
		saltar_narraciones(app)


def ir_a(app, texto: str) -> None:
	"""Baja por el menú hasta la opción que contiene el texto."""
	menu = app.cima()
	for indice, opcion in enumerate(menu.opciones):
		if texto.lower() in opcion.texto.lower():
			menu.i = indice
			return
	raise AssertionError(f"No hay ninguna opción con «{texto}» en {[o.texto for o in menu.opciones]}")


def test_menu_principal_se_presenta_con_titulo_y_posicion(app):
	assert isinstance(app.cima(), menus.Menu)
	assert "Menú principal" in dicho(app)
	assert "1 de" in dicho(app)
	pulsar(app, pygame.K_DOWN)
	assert "2 de" in ultimo(app)
	pulsar(app, pygame.K_F1)
	assert len(ultimo(app)) > 20


def test_todas_las_opciones_del_menu_principal_tienen_ayuda(app):
	for opcion in app.cima().opciones:
		assert opcion.ayuda, f"La opción «{opcion.texto}» no tiene ayuda para F1"


def test_escape_no_cierra_el_menu_principal(app):
	pulsar(app, pygame.K_ESCAPE)
	assert len(app.pila) == 1


def test_acerca_de_lleva_el_autor_y_el_cafe(app):
	ir_a(app, "Acerca de")
	pulsar(app, pygame.K_RETURN)
	textos = [o.texto for o in app.cima().opciones]
	assert any("Héctor J. Benítez Corredera" in t for t in textos)
	assert any("café" in t for t in textos)
	pulsar(app, pygame.K_ESCAPE)
	assert len(app.pila) == 1


def test_aprender_sonidos_recorre_todo_el_catalogo(app):
	from omnigenesis.audio import catalogo_sonidos

	ir_a(app, "Aprender los sonidos")
	pulsar(app, pygame.K_RETURN)
	grupos = app.cima()
	vistos = 0
	for indice in range(len(catalogo_sonidos.GRUPOS)):
		grupos.i = indice
		pulsar(app, pygame.K_RETURN)
		for posicion, opcion in enumerate(app.cima().opciones[:-1]):
			app.cima().i = posicion
			pulsar(app, pygame.K_RETURN)
			assert opcion.ayuda
			vistos += 1
		pulsar(app, pygame.K_ESCAPE)
	assert vistos >= len(catalogo_sonidos.nombres())


def test_las_opciones_se_aplican_al_momento(app):
	ir_a(app, "Opciones")
	pulsar(app, pygame.K_RETURN)
	ir_a(app, "Sonido")
	pulsar(app, pygame.K_RETURN)
	formulario = app.cima()
	assert isinstance(formulario, menus.Formulario)
	indice = next(i for i, c in enumerate(formulario.campos) if c.clave == "sonido.vol_musica")
	formulario.i = indice
	antes = app.cfg.get("sonido.vol_musica")
	pulsar(app, pygame.K_LEFT)
	assert app.cfg.get("sonido.vol_musica") < antes


def crear_partida(app, inicio: str = "cosmogenesis") -> None:
	"""Rellena el formulario de partida nueva y entra en la partida, saltando la narración."""
	ir_a(app, "Partida nueva")
	pulsar(app, pygame.K_RETURN)
	formulario = app.cima()
	formulario.valores["inicio"] = inicio
	formulario.valores["semilla"] = "12345"
	formulario.i = len(formulario.opciones) - 2
	assert "Empezar" in formulario.opciones[formulario.i].texto
	pulsar(app, pygame.K_RETURN)
	while isinstance(app.cima(), menus.Dialogo):
		pulsar(app, pygame.K_ESCAPE)


def test_partida_nueva_llega_al_centro_de_mando_y_pasa_turnos(app):
	crear_partida(app)
	assert app.sesion.partida is not None
	assert "Turno 0" in app.cima().titulo
	pulsar(app, pygame.K_F5)
	assert app.sesion.partida.turno == 1
	assert "Turno 1" in dicho(app)
	pulsar(app, pygame.K_F6)
	assert "guardada" in dicho(app).lower()


def test_todas_las_secciones_del_centro_de_mando_se_abren(app):
	crear_partida(app)
	centro = app.cima()
	for indice, opcion in enumerate(centro.opciones):
		if "Pasar al turno" in opcion.texto or "Menú de la partida" in opcion.texto:
			continue
		centro.i = indice
		antes = len(app.pila)
		pulsar(app, pygame.K_RETURN)
		assert opcion.ayuda, f"«{opcion.texto}» no tiene ayuda"
		pulsar(app, pygame.K_F1)
		while len(app.pila) > antes:
			pulsar(app, pygame.K_ESCAPE)


def test_inicio_avanzado_abre_las_secciones_sociales(app):
	crear_partida(app, "antigua")
	assert app.sesion.partida.fase == "social"
	titulos = " ".join(o.texto for o in app.cima().opciones)
	assert "Asentamientos" in titulos
	for _ in range(3):
		pulsar(app, pygame.K_F5)
	assert app.sesion.partida.turno == 3


def test_guardar_salir_y_continuar(app):
	crear_partida(app)
	pulsar(app, pygame.K_F5, pygame.K_F6, pygame.K_ESCAPE)
	ir_a(app, "Volver al menú principal")
	pulsar(app, pygame.K_RETURN)
	assert app.sesion.partida is None
	assert "Continuar" in app.cima().opciones[0].texto
	pulsar(app, pygame.K_HOME, pygame.K_RETURN)
	assert app.sesion.partida is not None and app.sesion.partida.turno == 1


def test_formulario_hablado_valida_y_devuelve_valores(app):
	recibido = {}
	formulario = M.Formulario("Prueba", [
		M.Campo("cuantos", "Cuántos", "entero", defecto=2, minimo=0, maximo=5),
		M.Campo("que", "Qué", "opcion", [("a", "Alfa"), ("b", "Beta")], "a"),
		M.Campo("si", "Seguro", "si_no", defecto=False),
	], lambda valores: recibido.update(valores))
	interprete.mostrar(app, formulario)
	pulsar(app, pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RIGHT)
	pulsar(app, pygame.K_DOWN, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_RETURN)
	app.cima().i = len(app.cima().opciones) - 2
	pulsar(app, pygame.K_RETURN)
	assert recibido == {"cuantos": 5, "que": "b", "si": True}


def test_tabla_hablada_lee_filas_y_columnas(app):
	vista = M.Vista("p", "Cosas", ["Nombre", "Valor"], lambda: [("uno", ["Uno", "10"]), ("dos", ["Dos", "20"])], lambda i: f"Detalle de {i}")
	interprete.mostrar(app, vista)
	assert "2 elementos" in ultimo(app)
	pulsar(app, pygame.K_DOWN)
	assert "Dos" in ultimo(app)
	pulsar(app, pygame.K_RIGHT)
	assert ultimo(app) == "Valor: 20"
	pulsar(app, pygame.K_SPACE)
	assert "Valor: 20" in ultimo(app) and "Dos" in ultimo(app)
	pulsar(app, pygame.K_TAB)
	assert "Detalle de dos" in ultimo(app)


def test_un_error_en_una_pantalla_no_cierra_el_juego(app):
	class Rota(menus.Pantalla):
		def tecla(self, ev):
			raise RuntimeError("fallo de prueba")

	app.abrir(Rota(app))
	pulsar(app, pygame.K_RETURN)
	assert app.activo
	assert "error" in ultimo(app).lower()
