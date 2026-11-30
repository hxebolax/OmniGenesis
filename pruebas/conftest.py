"""Ayudas comunes de las pruebas.

Las pruebas nunca tocan las partidas ni las opciones reales: ``OMNIGENESIS_DATA`` se redirige a
una carpeta temporal antes de importar nada del juego.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
	sys.path.insert(0, str(RAIZ))
os.environ["OMNIGENESIS_DATA"] = tempfile.mkdtemp(prefix="omnigenesis_pruebas_")
os.environ.setdefault("OMNIGENESIS_IDIOMA", "es")

import pytest  # noqa: E402

from omnigenesis.nucleo import comun, datos  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402
from omnigenesis.nucleo.simulacion import Mundo  # noqa: E402

CUERPO = "cue:0:0:2"
REGION = "reg:0:0:2:0"


@pytest.fixture(scope="session")
def contenido() -> datos.Contenido:
	"""Contenido de serie, sin mods."""
	return datos.cargar(con_mods=False)


def crear_mundo(contenido: datos.Contenido, fase: str = "social", semilla: int = 1234) -> Mundo:
	"""Mundo vacío sobre el que cada prueba monta lo que necesita."""
	partida = E.Partida(nombre="prueba", semilla=semilla, fase=fase, cuerpo_natal=CUERPO, sistema_natal="sis:0:0")
	return Mundo(partida, contenido)


def crear_faccion_con_asentamiento(mundo: Mundo, poblacion: float = 1000.0, era: str = "antigua", jugador: bool = True,
		inventario: dict[str, float] | None = None, region: str = REGION) -> tuple[E.Faccion, E.Asentamiento]:
	"""Una facción con un asentamiento, sin depender de ningún sistema."""
	faccion = comun.crear_faccion(mundo, era=era, es_jugador=jugador)
	asentamiento = comun.fundar_asentamiento(mundo, faccion, region, CUERPO, poblacion, "aldea", inventario=inventario or {})
	return faccion, asentamiento


def crear_habitat(mundo: Mundo, region: str = REGION, **campos) -> E.Habitat:
	"""Una región con su biosfera mínima, para pruebas que necesitan yacimientos o clima."""
	biosfera = mundo.partida.biosferas.setdefault(CUERPO, E.Biosfera(cuerpo=CUERPO))
	habitat = E.Habitat(id=region, nombre="Región de prueba", tipo="llanura", **campos)
	biosfera.habitats[region] = habitat
	return habitat


@pytest.fixture
def mundo(contenido: datos.Contenido) -> Mundo:
	"""Mundo social vacío."""
	return crear_mundo(contenido)
