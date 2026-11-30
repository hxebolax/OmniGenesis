"""Genera el mod «Horizontes: la gran expansión» en ``data/mods/horizontes``.

La fuente del mod son las tablas del paquete ``herramientas/supermod`` (tecnologías, edificios,
sucesos...). Este script las convierte en los JSON declarativos que entiende el juego, las
**calibra** con el contenido de serie del momento (costes, producciones y cantidades salen de
lo que cuesta y produce el juego en cada era) y escribe además la traducción inglesa y las guías.

Uso: ``python herramientas/generar_supermod.py`` (vuelve a escribirlo todo; es idempotente).

Si el juego cambia sus números de equilibrio, basta con volver a ejecutarlo.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "herramientas"))

from omnigenesis.nucleo import datos  # noqa: E402
from supermod import E as ABREVIATURAS  # noqa: E402
from supermod import ERAS, PREFIJO, TRADUCCIONES, t  # noqa: E402
from supermod import audio, cadenas, crisis, economia, escenarios, espacio, sociedad, sucesos, tecnologias, vida  # noqa: E402

DESTINO = RAIZ / "data" / "mods" / "horizontes"
VERSION_MOD = "1.0"

# Escalas de respaldo por era, por si el juego no tiene todavía ningún elemento del que copiarlas.
TESORO_DE_SERIE = dict(zip(ERAS, (3, 12, 50, 120, 180, 250, 350, 700, 1500, 3000), strict=True))
SALIDA_DE_SERIE = dict(zip(ERAS, (12, 40, 100, 250, 500, 2000, 8000, 30000, 100000, 300000), strict=True))
OBRA_DE_SERIE = dict(zip(ERAS, (40, 200, 1500, 3000, 500, 3000, 20000, 150000, 600000, 2000000), strict=True))
FUERZA_DE_SERIE = dict(zip(ERAS, (1.0, 2.5, 5.0, 15.0, 25.0, 45.0, 80.0, 200.0, 500.0, 900.0), strict=True))
SABER_DE_SERIE = dict(zip(ERAS, (30, 80, 200, 400, 600, 800, 1000, 3000, 8000, 20000), strict=True))
COSTE_UNIDAD = {"primitiva": {"madera": 2}, "antigua": {"metales": 3, "madera": 2}, "industrial": {"metales": 8, "maquinaria": 1},
	"contemporanea": {"aleaciones": 20, "electronica": 6}, "orbital": {"aleaciones": 30, "electronica": 12}, "interplanetaria": {"aleaciones": 60, "componentes": 20},
	"interestelar": {"nanomateriales": 30, "componentes": 60}, "galactica": {"nanomateriales": 150, "componentes": 200}, "intergalactica": {"computronio": 40, "nanomateriales": 400},
	"trascendencia": {"computronio": 100, "nanomateriales": 800}}
EFECTO_DE_SERIE = {"almacenamiento": 200.0, "salud": 0.05, "educacion": 0.05, "bienestar": 0.05, "ingresos": 10.0, "vivienda": 500.0, "comunicaciones": 1.0,
	"capacidad_administrativa": 1.0, "capacidad_soporte": 500.0, "capacidad_astillero": 5.0, "capacidad_lanzamiento": 5.0, "capacidad_militar": 1000.0, "fortificacion": 0.2,
	"terraformacion": 0.05, "transporte_terrestre": 50.0, "transporte_maritima": 50.0, "transporte_aerea": 50.0, "transporte_orbital": 50.0,
	"transporte_interplanetaria": 100.0, "transporte_interestelar": 200.0}


class Generador:
	"""Convierte las tablas en contenido validado contra el juego."""

	def __init__(self) -> None:
		self.base = datos.cargar(con_mods=False)
		self.orden = {era["id"]: era["orden"] for era in self.base.de("eras").values()}
		self.propios: dict[str, set[str]] = {
			"tecnologias": {PREFIJO + f[0] for f in tecnologias.TECNOLOGIAS}, "recursos": {PREFIJO + f[0] for f in economia.RECURSOS},
			"edificios": {PREFIJO + f[0] for f in economia.EDIFICIOS}, "rasgos": {PREFIJO + f[0] for f in vida.RASGOS},
			"grupos": {PREFIJO + f[0] for f in sociedad.GRUPOS}, "leyes": {PREFIJO + f[0] for f in sociedad.LEYES},
			"gobiernos": {PREFIJO + f[0] for f in sociedad.GOBIERNOS}, "especies": {PREFIJO + f[0] for f in vida.ESPECIES},
			"victorias": {PREFIJO + f[0] for f in sociedad.VICTORIAS},
		}
		self.secciones: dict[str, dict[str, list[dict[str, Any]]]] = {}
		# Parches: cambios parciales sobre elementos del juego, sin copiarlos enteros.
		self.parches: dict[str, dict[str, list[dict[str, Any]]]] = {}
		self._medianas: dict[tuple[str, str], float] = {}

	# --- Referencias ------------------------------------------------------------------

	def ref(self, nombre: str, seccion: str) -> str:
		"""Identificador real de una referencia: del mod (con prefijo) o del juego. Falla si no existe."""
		if nombre.startswith(PREFIJO):
			if nombre in self.propios.get(seccion, set()):
				return nombre
			raise SystemExit(f"«{nombre}» no existe en la sección {seccion} del mod")
		if PREFIJO + nombre in self.propios.get(seccion, set()):
			return PREFIJO + nombre
		if nombre in self.base.de(seccion):
			return nombre
		raise SystemExit(f"«{nombre}» no existe en la sección {seccion}, ni en el mod ni en el juego")

	def refs(self, nombres: Any, seccion: str) -> list[str]:
		return [self.ref(n, seccion) for n in (nombres or [])]

	def mapa(self, mapa: dict[str, float] | None, seccion: str, factor: float = 1.0) -> dict[str, float]:
		return {self.ref(k, seccion): redondo(v * factor) for k, v in (mapa or {}).items()}

	def anadir(self, archivo: str, seccion: str, elementos: list[dict[str, Any]]) -> None:
		self.secciones.setdefault(archivo, {}).setdefault(seccion, []).extend(elementos)

	def parchear(self, archivo: str, seccion: str, parches: list[dict[str, Any]]) -> None:
		"""Apunta parches: retoques de un elemento que ya existe (poner, anadir, fusionar, quitar)."""
		self.parches.setdefault(archivo, {}).setdefault(seccion, []).extend(parches)

	# --- Calibración con el juego --------------------------------------------------------

	def era_mas_cercana(self, valores: dict[str, float], era: str) -> float | None:
		"""Valor de la era pedida o, si falta, el de la era con datos más próxima."""
		if not valores:
			return None
		cercana = min(valores, key=lambda e: abs(self.orden.get(e, 0) - self.orden[era]))
		return valores[cercana]

	def mediana(self, clave: str, era: str, de_serie: float, valores_por_era: dict[str, list[float]]) -> float:
		"""Mediana de una magnitud del juego en una era, con respaldo."""
		if (clave, era) not in self._medianas:
			medianas = {e: statistics.median(v) for e, v in valores_por_era.items() if v}
			encontrado = medianas.get(era)
			self._medianas[(clave, era)] = float(encontrado if encontrado is not None else de_serie)
		return self._medianas[(clave, era)]

	def escala_salida(self, era: str) -> float:
		por_era: dict[str, list[float]] = {}
		for edificio in self.base.de("edificios").values():
			salidas = [v for k, v in edificio.get("salidas", {}).items() if k not in ("energia", "conocimiento", "servicios")]
			if salidas:
				por_era.setdefault(edificio["era_minima"], []).append(max(salidas))
		return self.mediana("salida", era, SALIDA_DE_SERIE[era], por_era)

	def escala_de(self, recurso: str, era: str) -> float:
		"""Cuánto produce un edificio corriente de ese recurso en esa era.

		Si el juego ya produce ese recurso (alimento, energía, conocimiento...), manda lo que dan
		sus edificios en la era más próxima; para los recursos nuevos, la producción típica de la era.
		"""
		por_era: dict[str, list[float]] = {}
		for edificio in self.base.de("edificios").values():
			if recurso in edificio.get("salidas", {}):
				por_era.setdefault(edificio["era_minima"], []).append(edificio["salidas"][recurso])
		medianas = {e: statistics.median(v) for e, v in por_era.items()}
		return float(self.era_mas_cercana(medianas, era) or self.escala_salida(era))

	def escala_tesoro(self, era: str) -> float:
		por_era: dict[str, list[float]] = {}
		for suceso in self.base.de("eventos").values():
			for opcion in suceso.get("opciones", []):
				for op in opcion.get("efectos", []):
					if op.get("op") == "tesoro" and op.get("cantidad"):
						por_era.setdefault(suceso.get("era_minima", "primitiva"), []).append(abs(op["cantidad"]))
		return self.mediana("tesoro", era, TESORO_DE_SERIE[era], por_era)

	def escala_efecto(self, clave: str, era: str) -> float:
		por_era: dict[str, list[float]] = {}
		for edificio in self.base.de("edificios").values():
			if clave in edificio.get("efectos", {}):
				por_era.setdefault(edificio["era_minima"], []).append(abs(edificio["efectos"][clave]))
		medianas = {e: statistics.median(v) for e, v in por_era.items()}
		return float(self.era_mas_cercana(medianas, era) or EFECTO_DE_SERIE.get(clave, 1.0))

	def plantilla_edificio(self, era: str, categoria: str) -> dict[str, Any]:
		"""Edificio del juego de la misma era (y, si puede ser, categoría) con el coste más típico."""
		candidatos = [e for e in self.base.de("edificios").values() if e["era_minima"] == era]
		misma = [e for e in candidatos if e["categoria"] == categoria]
		grupo = misma or candidatos or list(self.base.de("edificios").values())
		ordenados = sorted(grupo, key=lambda e: (sum(e.get("coste", {}).values()), e["id"]))
		return ordenados[len(ordenados) // 2]

	def plantilla_tecnologia(self, era: str) -> dict[str, Any] | None:
		"""Tecnología aplicada del juego de esa era (o la más próxima) con coste típico, para copiar prototipo e industria."""
		aplicadas = [x for x in self.base.de("tecnologias").values() if x.get("prototipo")]
		if not aplicadas:
			return None
		distancia = min(abs(self.orden[x["era"]] - self.orden[era]) for x in aplicadas)
		grupo = sorted((x for x in aplicadas if abs(self.orden[x["era"]] - self.orden[era]) == distancia), key=lambda x: (x["coste"], x["id"]))
		return grupo[len(grupo) // 2]

	# --- Tecnologías, recursos y edificios -------------------------------------------------

	def tecnologias(self) -> None:
		por_era: dict[str, list[float]] = {}
		for tec in self.base.de("tecnologias").values():
			por_era.setdefault(tec["era"], []).append(tec["coste"])
		contador: dict[str, int] = {}
		salida = []
		for ident, era_corta, rama, tipo, nombre, descripcion, requisitos, efectos, extra in tecnologias.TECNOLOGIAS:
			era = ABREVIATURAS[era_corta]
			indice = contador.get(era, 0)
			contador[era] = indice + 1
			# Dentro de una era los costes suben poco a poco, como en el juego.
			coste = self.mediana("tec", era, 100.0, por_era) * extra.get("factor", 1.0) * (0.8 + 0.05 * (indice % 9))
			elemento: dict[str, Any] = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "era": era, "rama": rama,
				"tipo": "basica" if tipo == "b" else "aplicada", "coste": redondo(coste), "requiere": self.refs(requisitos, "tecnologias"), "efectos": dict(efectos)}
			if tipo == "a":
				plantilla = self.plantilla_tecnologia(era)
				if plantilla is not None:
					elemento["prototipo"] = dict(plantilla["prototipo"])
					elemento["industria"] = plantilla.get("industria", 0)
			for clave in ("excluye", "requiere_alguna", "obsoleta"):
				if extra.get(clave):
					elemento[clave] = self.refs(extra[clave], "tecnologias")
			if extra.get("especulativa"):
				elemento["especulativa"] = True
			salida.append(elemento)
		self.anadir("tecnologias", "tecnologias", salida)

	def recursos(self) -> None:
		salida = []
		for ident, categoria, valor, era_corta, nombre, descripcion, unidad, extra in economia.RECURSOS:
			elemento = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "categoria": categoria, "valor_base": valor,
				"era_minima": ABREVIATURAS[era_corta], "almacenable": True, "unidad": t(unidad)}
			if extra.get("sustituye_a"):
				elemento["sustituye_a"] = self.refs(extra["sustituye_a"], "recursos")
			salida.append(elemento)
		self.anadir("recursos", "recursos", salida)

	def edificios(self) -> None:
		salida = []
		for ident, era_corta, categoria, nombre, descripcion, tecs, entradas, salidas, efectos, extra in economia.EDIFICIOS:
			era = ABREVIATURAS[era_corta]
			plantilla = self.plantilla_edificio(era, categoria)
			factor = extra.get("f", 1.0)
			elemento: dict[str, Any] = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "categoria": categoria, "era_minima": era,
				"requiere_tec": self.refs(tecs, "tecnologias"), "coste": {k: redondo(v * factor) for k, v in plantilla.get("coste", {}).items()},
				"turnos": int(plantilla.get("turnos", 4)), "trabajadores": plantilla.get("trabajadores", 10)}
			if entradas:
				elemento["entradas"] = {self.ref(k, "recursos"): redondo(v * self.escala_salida(era)) for k, v in entradas.items()}
			if salidas:
				elemento["salidas"] = {self.ref(k, "recursos"): redondo(v * self.escala_de(k, era)) for k, v in salidas.items()}
			if efectos:
				elemento["efectos"] = {k: redondo(v * self.escala_efecto(k, era)) for k, v in efectos.items()}
			if plantilla.get("energia") and "energia" not in salidas:
				elemento["energia"] = plantilla["energia"]
			if extra.get("mantenimiento"):
				elemento["mantenimiento"] = {self.ref(k, "recursos"): redondo(v * self.escala_salida(era)) for k, v in extra["mantenimiento"].items()}
			for clave in ("unico", "medio", "contaminacion"):
				if clave in extra:
					elemento[clave] = extra[clave]
			if extra.get("obsoleto_por"):
				elemento["obsoleto_por"] = self.ref(extra["obsoleto_por"], "edificios")
			salida.append(elemento)
		self.anadir("edificios", "edificios", salida)

	# --- Vida ------------------------------------------------------------------------------

	def vida(self) -> None:
		rasgos = []
		for ident, grupo, etapa, nivel, variacion, energia, nombre, descripcion, efectos, requiere, incompatible, alguna in vida.RASGOS:
			elemento: dict[str, Any] = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "grupo": grupo, "etapa": etapa, "nivel_max": nivel,
				"coste_variacion": variacion, "coste_energia": energia, "efectos": dict(efectos), "requiere": self.mapa(requiere, "rasgos")}
			if incompatible:
				elemento["incompatible"] = self.refs(incompatible, "rasgos")
			if alguna:
				# Mapa rasgo -> nivel mínimo: basta con tener uno de ellos.
				elemento["requiere_alguna"] = {rasgo: 1 for rasgo in self.refs(alguna, "rasgos")}
			rasgos.append(elemento)
		self.anadir("rasgos", "rasgos", rasgos)
		habitats = []
		for ident, medio, condicion, terreno, temp, luz, quimica, humedad, nutrientes, capacidad, estabilidad, escudo, nombre, descripcion, yacimientos in vida.HABITATS:
			habitats.append({"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "medio": medio, "condicion": condicion, "temperatura": temp,
				"luz": luz, "quimica": quimica, "humedad": humedad, "nutrientes": nutrientes, "capacidad": capacidad, "estabilidad": estabilidad, "escudo": escudo,
				"yacimientos": self.mapa(yacimientos, "recursos"), "terreno": terreno,
				# Ambiente sonoro propio: un bucle que el mod trae en su carpeta «sonidos».
				"ambiente": audio.SONIDO_DE_HABITAT[ident]})
		self.anadir("habitats", "habitats", habitats)
		especies = []
		for ident, medio, tipo, nombre, descripcion, rasgos_especie in vida.ESPECIES:
			especies.append({"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "medio": medio, "tipo": tipo, "rasgos": self.mapa(rasgos_especie, "rasgos")})
		self.anadir("especies", "especies", especies)

	# --- Sociedad ----------------------------------------------------------------------------

	def por_grupo(self, mapa: dict[str, float]) -> dict[str, float]:
		"""Mapa grupo -> valor con los ids reales (los del mod llevan prefijo)."""
		return {self.ref(k, "grupos"): v for k, v in mapa.items()}

	def sociedad(self) -> None:
		gobiernos = []
		for ident, era_corta, sucesion, nombre, descripcion, tecs, efectos, tensiones, afinidad, periodo in sociedad.GOBIERNOS:
			elemento: dict[str, Any] = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "era_minima": ABREVIATURAS[era_corta], "sucesion": sucesion,
				"efectos": dict(efectos), "tensiones": dict(tensiones), "afinidad": self.por_grupo(afinidad), "requiere_tec": self.refs(tecs, "tecnologias")}
			if periodo:
				elemento["periodo_electoral"] = periodo
			gobiernos.append(elemento)
		self.anadir("gobiernos", "gobiernos", gobiernos)
		grupos = []
		for ident, era_min, era_max, peso, nombre, descripcion, intereses in sociedad.GRUPOS:
			elemento = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "era_minima": ABREVIATURAS[era_min], "peso_base": peso, "intereses": dict(intereses)}
			if era_max:
				elemento["era_maxima"] = ABREVIATURAS[era_max]
			grupos.append(elemento)
		self.anadir("grupos", "grupos", grupos)
		leyes = []
		for ident, ambito, era_corta, nombre, descripcion, tecs, efectos, apoyos, coste, excluye in sociedad.LEYES:
			elemento = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "ambito": ambito, "era_minima": ABREVIATURAS[era_corta],
				"efectos": dict(efectos), "apoyos": self.por_grupo(apoyos), "coste_legitimidad": coste, "requiere_tec": self.refs(tecs, "tecnologias")}
			if excluye:
				elemento["excluye"] = self.refs(excluye, "leyes")
			leyes.append(elemento)
		self.anadir("leyes", "leyes", leyes)
		self.anadir("perfiles_ia", "perfiles_ia", [{"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "pesos": dict(pesos), "rasgos": [t(r) for r in rasgos]}
			for ident, nombre, descripcion, pesos, rasgos in sociedad.PERFILES_IA])
		self.anadir("victorias", "victorias", [{"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "condiciones": self.condiciones(condiciones)}
			for ident, nombre, descripcion, condiciones in sociedad.VICTORIAS])
		self.anadir("nombres", "nombres", [dict(familia) for familia in sociedad.NOMBRES])
		self.anadir("tutorial", "tutorial", [{"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "era": ABREVIATURAS[era_corta], "pasos": [{"texto": t(paso)} for paso in pasos]}
			for ident, era_corta, nombre, descripcion, pasos in sociedad.TUTORIALES])

	# --- Condiciones y efectos de sucesos ---------------------------------------------------------

	def condiciones(self, lista: list[dict[str, Any]]) -> list[dict[str, Any]]:
		"""Copia las condiciones resolviendo ids de tecnologías y traduciendo sus textos."""
		salida = []
		for condicion in lista:
			nueva = dict(condicion)
			if nueva.get("tipo") == "tec":
				nueva["tec"] = self.ref(nueva["tec"], "tecnologias")
			if isinstance(nueva.get("texto"), (tuple, list)):
				nueva["texto"] = t(tuple(nueva["texto"]))
			salida.append(nueva)
		return salida

	def operaciones(self, efectos: list[tuple[Any, ...]], era: str) -> list[dict[str, Any]]:
		"""Convierte las tuplas compactas en operaciones declarativas del juego, a la escala de la era."""
		tesoro, cantidad = self.escala_tesoro(era), self.escala_salida(era)
		ops: list[dict[str, Any]] = []
		for efecto in efectos:
			clase = efecto[0]
			if clase == "tes":
				ops.append({"op": "tesoro", "cantidad": redondo(efecto[1] * tesoro)})
			elif clase == "rec":
				ops.append({"op": "recurso", "recurso": self.ref(efecto[1], "recursos"), "cantidad": redondo(efecto[2] * cantidad)})
			elif clase == "atr":
				ops.append({"op": "atributo", "atributo": efecto[1], "delta": efecto[2]})
			elif clase in ("ase", "aset"):
				op = {"op": "asentamiento", "atributo": efecto[1], "delta": efecto[2]}
				if clase == "aset":
					op["todos"] = True
				ops.append(op)
			elif clase == "pob":
				ops.append({"op": "poblacion", "factor": efecto[1]})
			elif clase == "tmp":
				ops.append({"op": "temporal", "clave": efecto[1], "valor": efecto[2], "turnos": efecto[3], "origen": t(efecto[4])})
			elif clase == "tec":
				op = {"op": "tec_progreso", "cantidad": efecto[1]}
				if len(efecto) > 2:
					op["rama"] = efecto[2]
				ops.append(op)
			elif clase == "grp":
				ops.append({"op": "opinion_grupo", "grupo": self.ref(efecto[1], "grupos"), "delta": efecto[2]})
			elif clase == "rel":
				ops.append({"op": "relacion", "con": efecto[1], "opinion": efecto[2], "confianza": efecto[3]})
			elif clase == "hab":
				ops.append({"op": "habitat", "atributo": efecto[1], "delta": efecto[2]})
			elif clase == "ban":
				ops.append({"op": "bandera", "clave": PREFIJO + efecto[1], "valor": True})
			elif clase == "edi":
				ops.append({"op": "edificios", "dano": efecto[1]})
			else:
				raise SystemExit(f"Efecto desconocido: {efecto!r}")
		return ops

	def suceso(self, fila: dict[str, Any], alargar: int = 0) -> dict[str, Any]:
		era = ABREVIATURAS[fila["era_min"]]
		era_max = ERAS[min(len(ERAS) - 1, ERAS.index(ABREVIATURAS[fila["era_max"]]) + alargar)]
		opciones = []
		for indice, (texto, efectos) in enumerate(fila["opciones"]):
			opcion: dict[str, Any] = {"id": f"o{indice + 1}", "texto": t(texto), "efectos": self.operaciones(efectos, era), "ia_peso": 1.0}
			if indice == 0:
				opcion["defecto"] = True
			opciones.append(opcion)
		return {"id": PREFIJO + fila["id"], "nombre": t(fila["nombre"]), "descripcion": t(fila["descripcion"]), "era_minima": era, "era_maxima": era_max,
			"ambito": "asentamiento" if fila["ambito"] == "a" else "faccion", "peso": fila["peso"], "unico": fila["unico"],
			"condiciones": self.condiciones(fila["condiciones"]), "opciones": opciones}

	def sucesos(self) -> None:
		# Las cadenas admiten dos eras más de margen para que no se queden a medias por avanzar deprisa.
		encadenados = []
		for fila in cadenas.CADENAS:
			elemento = self.suceso(fila, alargar=2)
			# Cada cadena tiene su señal: al oírla se sabe qué historia continúa.
			elemento["sonido"] = audio.SONIDO_DE_CADENA[fila["id"].split("_")[0]]
			encadenados.append(elemento)
		self.anadir("eventos_cadenas", "eventos", encadenados)
		self.anadir("eventos_sueltos", "eventos", [self.suceso(fila) for fila in sucesos.SUCESOS])

	def crisis(self) -> None:
		salida = []
		for fila in crisis.CRISIS:
			era = ABREVIATURAS[fila["era_min"]]
			tesoro, cantidad = self.escala_tesoro(era), self.escala_salida(era)
			respuestas = [{"id": ident, "nombre": t(nombre), "descripcion": t(descripcion), "coste": {}, "coste_tesoro": redondo(coste * tesoro), "mitigacion": mitigacion,
				"efectos": self.operaciones(efectos, era), "duracion_factor": 1.0, "ia_peso": 1.0} for ident, nombre, descripcion, coste, mitigacion, efectos in fila["respuestas"]]
			respuestas.append({"id": "aguantar", "nombre": t(("Aguantar sin hacer nada", "Sit it out and do nothing")), "descripcion": t(("No se gasta nada y se sufre la crisis entera.", "Nothing is spent and the whole crisis is endured.")),
				"coste": {}, "coste_tesoro": 0, "mitigacion": 0.0, "efectos": [], "duracion_factor": 1.0, "ia_peso": 0.1})
			elemento = {"id": PREFIJO + fila["id"], "nombre": t(fila["nombre"]), "descripcion": t(fila["descripcion"]), "era_minima": era, "era_maxima": ABREVIATURAS[fila["era_max"]],
				"ambito": fila["ambito"], "condiciones": self.condiciones(fila["condiciones"]), "probabilidad": fila["probabilidad"], "avisos": fila["avisos"], "duracion": fila["duracion"],
				"senal": t(fila["senal"]), "efectos": dict(fila["efectos"]), "inicio": [], "impacto": self.operaciones(fila["impacto"], era),
				"recuperacion": self.operaciones(fila["recuperacion"], era), "preparacion": {self.ref(k, "recursos"): redondo(v * cantidad) for k, v in fila["preparacion"].items()},
				"preparacion_tesoro": redondo(tesoro * 0.5), "respuestas": respuestas}
			clase = next(c for c, ids in audio.CLASE_DE_CRISIS.items() if fila["id"] in ids)
			elemento["sonido"] = f"{PREFIJO}crisis_{clase}"
			if fila["fin_de_era"]:
				elemento["fin_de_era"] = True
				# Mientras dura, suena su propia música en lugar de la de crisis del juego.
				elemento["musica"] = audio.MUSICA_DE_CRISIS_FIN_DE_ERA
			salida.append(elemento)
		self.anadir("crisis", "crisis", salida)

	# --- Espacio y defensa --------------------------------------------------------------------------

	def era_de_tecs(self, tecs: list[str]) -> str:
		"""Era más avanzada entre las tecnologías que pide algo (para saber a qué escala pertenece)."""
		eras = ["contemporanea"]
		for tec in tecs:
			if tec in self.propios["tecnologias"]:
				fila = next(f for f in tecnologias.TECNOLOGIAS if PREFIJO + f[0] == tec)
				eras.append(ABREVIATURAS[fila[1]])
			else:
				eras.append(self.base.uno("tecnologias", tec)["era"])
		return max(eras, key=lambda e: self.orden[e])

	def espacio(self) -> None:
		componentes = []
		for ident, tipo, fisica, nombre, descripcion, tecs, masa, volumen, potencia, calor, coste, tripulacion, atributos in espacio.COMPONENTES:
			componentes.append({"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "tipo": tipo, "requiere_tec": self.refs(tecs, "tecnologias"), "masa": masa,
				"volumen": volumen, "potencia": potencia, "calor": calor, "coste": self.mapa(coste, "recursos"), "tripulacion": tripulacion, "atributos": dict(atributos), "fisica": fisica})
		self.anadir("componentes", "componentes", componentes)
		obras: dict[str, list[float]] = {}
		for mega in self.base.de("megaestructuras").values():
			for fase in mega.get("fases", []):
				obras.setdefault(mega["era_minima"], []).append(max(fase.get("coste", {"x": 0}).values()))
		megas = []
		for ident, era_corta, ambito, especulativa, riesgo, nombre, descripcion, tecs, fases, mantenimiento, efectos in espacio.MEGAESTRUCTURAS:
			era = ABREVIATURAS[era_corta]
			escala = self.mediana("obra", era, OBRA_DE_SERIE[era], obras)
			megas.append({"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "era_minima": era, "requiere_tec": self.refs(tecs, "tecnologias"),
				"fases": [{"nombre": t(n), "turnos": turnos, "personal": personal, "riesgo": riesgo_fase, "coste": self.mapa(coste, "recursos", escala)} for n, turnos, personal, riesgo_fase, coste in fases],
				"mantenimiento": self.mapa(mantenimiento, "recursos", escala), "efectos": dict(efectos), "riesgo": riesgo, "especulativa": especulativa, "ambito": ambito,
				"sonido": audio.SONIDO_DE_MEGA_POR_ERA[era]})
		self.anadir("megaestructuras", "megaestructuras", megas)
		saber: dict[str, list[float]] = {}
		estudio: dict[str, list[float]] = {}
		for anomalia in self.base.de("anomalias").values():
			era = anomalia.get("era_minima", "primitiva")
			estudio.setdefault(era, []).append(anomalia.get("estudio", 20))
			if "conocimiento" in anomalia.get("recompensas", {}):
				saber.setdefault(era, []).append(anomalia["recompensas"]["conocimiento"])
		anomalias = []
		for ident, era_corta, donde, peso, riesgo, falso, nombre, descripcion, recompensas in espacio.ANOMALIAS:
			era = ABREVIATURAS[era_corta]
			premios: dict[str, float] = {}
			for clave, valor in recompensas.items():
				if clave == "conocimiento":
					premios[clave] = redondo(valor * self.mediana("saber", era, SABER_DE_SERIE[era], saber))
				elif clave == "tesoro":
					premios[clave] = redondo(valor * self.escala_tesoro(era) * 3)
				elif clave.startswith(("recurso:", "yacimiento:")):
					clase, recurso = clave.split(":", 1)
					premios[f"{clase}:{self.ref(recurso, 'recursos')}"] = redondo(valor * (self.escala_salida(era) if clase == "recurso" else 300.0))
				else:
					premios[clave] = valor
			anomalias.append({"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "era_minima": era, "donde": donde, "peso": peso, "riesgo": riesgo,
				"recompensas": premios, "falso_positivo": falso, "estudio": redondo(self.mediana("estudio", era, 30.0, estudio)), "sonido": PREFIJO + "hallazgo"})
		self.anadir("anomalias", "anomalias", anomalias)
		fuerzas: dict[str, list[float]] = {}
		defensas: dict[str, list[float]] = {}
		for unidad in self.base.de("unidades").values():
			fuerzas.setdefault(unidad["era_minima"], []).append(unidad["fuerza"])
			defensas.setdefault(unidad["era_minima"], []).append(unidad.get("defensa", unidad["fuerza"]))
		unidades = []
		for ident, dominio, era_corta, nombre, descripcion, tecs, fuerza, defensa, personal, turnos in espacio.UNIDADES:
			era = ABREVIATURAS[era_corta]
			del_juego = sorted((u for u in self.base.de("unidades").values() if u["era_minima"] == era), key=lambda u: (u["fuerza"], u["id"]))
			plantilla = del_juego[len(del_juego) // 2] if del_juego else {"coste": COSTE_UNIDAD[era], "suministro": {"alimento": 0.5}}
			unidades.append({"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "dominio": dominio, "era_minima": era, "requiere_tec": self.refs(tecs, "tecnologias"),
				"coste": {k: redondo(v * max(0.5, fuerza)) for k, v in plantilla.get("coste", {}).items()}, "fuerza": redondo(fuerza * self.mediana("fuerza", era, FUERZA_DE_SERIE[era], fuerzas)),
				"defensa": redondo(defensa * self.mediana("defensa", era, FUERZA_DE_SERIE[era], defensas)), "suministro": dict(plantilla.get("suministro", {})), "personal": personal, "turnos": turnos})
		self.anadir("unidades", "unidades", unidades)

	# --- Escenarios, narración, ajustes y sustituciones ------------------------------------------------

	def escenarios(self) -> None:
		lista, narracion, metas = [], [], []
		for ident, era, nombre, descripcion, ajustes, inicio, objetivos, texto, voz in [*escenarios.ESCENARIOS, escenarios.ESCENARIO_DE_PRUEBA]:
			if inicio.get("especie"):
				self.ref(inicio["especie"], "especies")
			for victoria in ajustes.get("victorias", []):
				self.ref(victoria, "victorias")
			# Los objetivos de un escenario son victorias: cada escenario trae la suya, hecha con sus condiciones,
			# y así el juego la enseña en «Objetivos» y avisa cuando se cumple.
			meta = f"{PREFIJO}meta_{ident}"
			metas.append({"id": meta, "nombre": t((f"Meta: {nombre[0]}", f"Goal: {nombre[1]}")), "descripcion": t(descripcion), "condiciones": self.condiciones(objetivos),
				"escenario": PREFIJO + ident})
			reglas = dict(ajustes)
			reglas["victorias"] = [*ajustes.get("victorias", []), meta]
			elemento: dict[str, Any] = {"id": PREFIJO + ident, "nombre": t(nombre), "descripcion": t(descripcion), "era": era, "ajustes": reglas, "inicio": dict(inicio),
				"objetivos": list(reglas["victorias"])}
			if ident in audio.MUSICA_DE_ESCENARIO:
				# Música del planteamiento (carpeta «musica» del mod) y sonido con el que se presenta.
				elemento["musica"] = audio.MUSICA_DE_ESCENARIO[ident]
				elemento["sonido"] = PREFIJO + "escenario"
			if texto is None:
				elemento["prueba"] = True
			else:
				narracion.append({"id": f"{PREFIJO}intro_{ident}", "voz": voz, "grupo": "historia", "texto": t(texto)})
				# El campo «narracion» del escenario dice qué frase lo presenta al empezar la partida.
				elemento["narracion"] = f"{PREFIJO}intro_{ident}"
			lista.append(elemento)
		self.anadir("escenarios", "escenarios", lista)
		self.anadir("victorias_de_escenarios", "victorias", metas)
		# Frases con voz y con su hito (cuándo suenan): cadenas, crisis, megaestructuras, caminos y recursos.
		narracion += [{"id": PREFIJO + ident, "voz": voz, "grupo": grupo, "prioridad": prioridad, "una_vez": True, "hito": hito, "texto": t(texto)}
			for ident, voz, grupo, prioridad, hito, texto in audio.NARRACION]
		self.anadir("narracion", "narracion", narracion)

	def sustituciones(self) -> None:
		"""Ejemplos de «cambiar algo que ya existe», de las dos formas que admite el juego.

		- **Sustitución**: un elemento con el mismo id que uno del juego lo reemplaza entero. Se
		  parte de una copia del elemento del juego en este momento; si el juego lo reequilibra,
		  hay que volver a generar el mod.
		- **Parche**: solo se dice qué cambia (``poner``, ``anadir``, ``fusionar``, ``quitar``) y el
		  resto del elemento sigue siendo el del juego, aunque cambie en una versión posterior.
		  Es lo recomendable siempre que baste.
		"""
		ley = json.loads(json.dumps(self.base.uno("leyes", "costumbre_hospitalidad")))
		ley["efectos"] = {**ley.get("efectos", {}), "comercio_capacidad": 0.03}
		ley["descripcion"] = t(("El forastero recibe techo, comida y un sitio en el trueque.", "The stranger is given shelter, food and a place at the bartering."))
		self.anadir("sustituye_ley", "leyes", [ley])
		caza = json.loads(json.dumps(self.base.uno("eventos", "ev_gran_caza")))
		caza["opciones"].append({"id": "salar", "texto": t(("Cazar mucho y salar la carne", "Hunt plenty and salt the meat")), "ia_peso": 1.0,
			"requiere": [{"tipo": "tec", "tec": PREFIJO + "recoleccion_sal", "estado": "conocida"}],
			"efectos": self.operaciones([("rec", "alimento", 2.5), ("rec", "sal", -0.3), ("pob", 0.995)], "primitiva")})
		self.anadir("sustituye_evento", "eventos", [caza])
		ruinas = json.loads(json.dumps(self.base.uno("anomalias", "ruinas_antiguas")))
		ruinas["recompensas"] = {**ruinas.get("recompensas", {}), f"recurso:{PREFIJO}vidrio": redondo(0.5 * self.escala_salida("antigua"))}
		self.anadir("sustituye_anomalia", "anomalias", [ruinas])
		# Una ruta nueva para llegar a la era antigua: por el comercio de la sal, además de las del juego.
		# Es un PARCHE: solo añade una ruta a la lista de condiciones; las demás siguen siendo las del juego.
		rutas = self.base.uno("eras", "antigua").get("condiciones", [])
		if rutas and all("todas" in ruta for ruta in rutas):
			self.parchear("parche_era", "eras", [{"id": "antigua", "anadir": {"condiciones": [
				{"ruta": t(("Pueblos de la sal y el trueque", "Peoples of salt and barter")), "todas": [
					{"tipo": "tec", "tec": PREFIJO + "recoleccion_sal", "estado": "produccion"}, {"tipo": "tec", "tec": PREFIJO + "rutas_de_trueque", "estado": "produccion"},
					{"tipo": "tecs_era_fraccion_min", "era": "primitiva", "valor": 0.45}, {"tipo": "asentamientos_min", "valor": 2, "poblacion": 80},
					{"tipo": "poblacion_min", "valor": 400}, {"tipo": "gobierno_formado"}]}]}}])
		# Ajustes: como el mod añade muchos sucesos, sube un poco su frecuencia. También es un parche:
		# «fusionar» cambia una sola clave del grupo y deja las demás como estén en el juego.
		grupo = self.base.de("ajustes").get("eventos")
		if grupo and isinstance(grupo["valores"].get("frecuencia"), (int, float)):
			self.parchear("parche_ajustes", "ajustes", [{"id": "eventos", "fusionar": {"valores": {"frecuencia": round(grupo["valores"]["frecuencia"] * 1.15, 4)}}}])

	# --- Escritura -------------------------------------------------------------------------------------

	def generar(self) -> dict[str, int]:
		self.recursos()
		self.tecnologias()
		self.edificios()
		self.vida()
		self.sociedad()
		self.sucesos()
		self.crisis()
		self.espacio()
		self.escenarios()
		self.sustituciones()
		return self.escribir()

	def escribir(self) -> dict[str, int]:
		contenido = DESTINO / "contenido"
		contenido.mkdir(parents=True, exist_ok=True)
		for viejo in contenido.glob("*.json"):
			viejo.unlink()
		cuenta: dict[str, int] = {}
		for archivo, secciones in sorted(self.secciones.items()):
			for seccion, elementos in secciones.items():
				escribir_json(contenido / f"{archivo}.json", {"formato": 1, "seccion": seccion, "elementos": elementos})
				cuenta[seccion] = cuenta.get(seccion, 0) + len(elementos)
		for archivo, secciones in sorted(self.parches.items()):
			for seccion, parches in secciones.items():
				escribir_json(contenido / f"{archivo}.json", {"formato": 1, "seccion": seccion, "parches": parches})
		escribir_json(DESTINO / "mod.json", {
			"id": "horizontes", "nombre": "Horizontes: la gran expansión", "version": VERSION_MOD, "autor": "Héctor J. Benítez Corredera",
			"descripcion": t(("Una gran expansión para todas las eras: más de cien tecnologías y edificios, recursos y cadenas productivas nuevas, especies, gobiernos, leyes, crisis, megaestructuras, escenarios y doce historias largas que cruzan las eras. También es el mod de referencia para aprender a hacer mods.",
				"A great expansion for every era: over a hundred technologies and buildings, new resources and production chains, species, governments, laws, crises, megastructures, scenarios and twelve long stories that cross the eras. It is also the reference mod for learning to make mods.")),
			"requiere_juego": "0.1.0", "dependencias": [], "conflictos": [],
			# Ejemplo real de orden de carga: si el mod de ejemplo de leyes está activo, Horizontes se carga después.
			"cargar_despues_de": ["ejemplo_leyes"]})
		t(("Horizontes: la gran expansión", "Horizons: the great expansion"))
		ingles = DESTINO / "idiomas" / "en"
		ingles.mkdir(parents=True, exist_ok=True)
		escribir_json(ingles / "textos.json", {"textos": dict(sorted(TRADUCCIONES.items()))})
		self.escribir_audio()
		(DESTINO / "LEEME.md").write_text(guia_es(cuenta) + GUIA_AUDIO_ES, encoding="utf-8", newline="\n")
		(DESTINO / "README_en.md").write_text(guia_en(cuenta) + GUIA_AUDIO_EN, encoding="utf-8", newline="\n")
		return cuenta

	def escribir_audio(self) -> None:
		"""Escribe las fichas y las recetas del audio del mod. Los ``.ogg`` los hace después ``audio_de_mod``.

		No borra ningún audio ya generado: sintetizar y, sobre todo, generar voces lleva tiempo, y
		las herramientas solo rehacen lo que falta o ha cambiado.
		"""
		sonidos = DESTINO / "sonidos"
		sonidos.mkdir(parents=True, exist_ok=True)
		escribir_json(sonidos / "sonidos.json", {"sonidos": [
			{"id": s["id"], "nombre": t(s["nombre"]), "descripcion": t(s["descripcion"]), "bus": s["bus"], "bucle": s["bucle"]} for s in audio.SONIDOS]})
		escribir_json(sonidos / "recetas.json", {"recetas": [
			{"id": s["id"], "semilla": s["semilla"], "segundos": s["segundos"], "bucle": s["bucle"], "capas": s["capas"]} for s in audio.SONIDOS]})
		vigentes = {s["id"] for s in audio.SONIDOS}
		for viejo in sonidos.glob("hz_*.ogg"):
			if viejo.stem not in vigentes:
				viejo.unlink()
		musica = DESTINO / "musica"
		musica.mkdir(parents=True, exist_ok=True)
		escribir_json(musica / "estilos.json", {"momentos": audio.MUSICA})
		voces = DESTINO / "voces"
		voces.mkdir(parents=True, exist_ok=True)
		# Papel de voz nuevo: se asigna a una voz que el juego ya tiene, igual en todos los idiomas con voces.
		papel = audio.PAPEL_NUEVO
		for idioma in ("es", "en"):
			escribir_json(voces / f"reparto_{idioma}.json", {"papeles": {papel["id"]: papel["voz"]}, "nombres": {papel["id"]: t(papel["nombre"])}})
		escribir_json(DESTINO / "idiomas" / "en" / "textos.json", {"textos": dict(sorted(TRADUCCIONES.items()))})


def redondo(valor: float) -> float:
	"""Redondea a algo legible sin perder los valores pequeños."""
	if isinstance(valor, bool) or valor == 0:
		return valor
	absoluto = abs(valor)
	if absoluto >= 100:
		return int(round(valor))
	if absoluto >= 10:
		return round(valor, 1)
	if absoluto >= 0.1:
		return round(valor, 2)
	return float(f"{valor:.3g}")


def escribir_json(ruta: Path, dato: Any) -> None:
	"""JSON con tabulaciones y sin escapar los acentos."""
	ruta.write_text(json.dumps(dato, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8", newline="\n")


def tabla(cuenta: dict[str, int], titulos: tuple[str, str]) -> str:
	"""Tabla en Markdown con lo que añade el mod."""
	lineas = [f"| {titulos[0]} | {titulos[1]} |", "|---|---|"]
	lineas += [f"| {seccion} | {numero} |" for seccion, numero in sorted(cuenta.items())]
	return "\n".join(lineas)


def guia_es(cuenta: dict[str, int]) -> str:
	return f"""# Horizontes: la gran expansión

Horizontes es dos cosas a la vez: una expansión grande para jugar muchas horas y el **mod de referencia** para aprender a hacer mods de OmniGénesis. Usa todas las secciones de contenido que admite el juego. Como todos los mods, son solo datos: no contiene ni ejecuta código.

Se activa y se desactiva en el menú **Mods** del juego. Es compatible con los dos mods de ejemplo.

## Qué añade

{tabla(cuenta, ("Sección", "Elementos"))}

- **Cadenas productivas nuevas** con doce recursos: sal, especias, vidrio, papel, tintes, licores, caucho, fertilizantes, biomateriales, superconductores, cristales de datos y materia degenerada.
- **Doce historias largas** (cadenas de sucesos) que cruzan varias eras: lo que decides en un suceso decide cuál llega después.
- **Crisis nuevas**, tres de ellas de fin de era, con señales previas, preparación y varias respuestas.
- **Especies jugables** para los inicios avanzados y **escenarios** con retos distintos.
- **Gobiernos, leyes y grupos de interés** nuevos, cada uno con sus ventajas y sus tensiones.

## Cómo está hecho

El mod no se escribe a mano: lo genera `herramientas/generar_supermod.py` a partir de las tablas de `herramientas/supermod/`. Si quieres ampliarlo, añade filas a una tabla y vuelve a ejecutar el generador. Si prefieres aprender leyendo el resultado, abre los JSON de `contenido/`: son exactamente lo que lee el juego.

| Archivo | Qué enseña |
|---|---|
| `mod.json` | El manifiesto: identificador, versión, versión mínima del juego y orden de carga (`cargar_despues_de`). |
| `contenido/recursos.json` | Recursos nuevos, con su categoría y a qué recurso sustituyen. |
| `contenido/tecnologias.json` | Tecnologías encadenadas con las del juego, caminos que se excluyen y tecnologías especulativas. |
| `contenido/edificios.json` | Edificios con recetas (entradas y salidas), efectos, mantenimiento y obsolescencia. |
| `contenido/rasgos.json`, `habitats.json`, `especies.json` | Vida: rasgos con costes y compensaciones, hábitats y especies. |
| `contenido/gobiernos.json`, `leyes.json`, `grupos.json` | Sociedad: efectos, tensiones, apoyos y leyes que se excluyen. |
| `contenido/eventos_sueltos.json` | Sucesos con condiciones y opciones con consecuencias. |
| `contenido/eventos_cadenas.json` | Sucesos encadenados con banderas. |
| `contenido/crisis.json` | Crisis con señal, preparación, impacto por turno, recuperación y respuestas. |
| `contenido/componentes.json`, `megaestructuras.json`, `anomalias.json`, `unidades.json` | Espacio y defensa. |
| `contenido/escenarios.json`, `victorias.json`, `narracion.json` | Escenarios, objetivos opcionales y textos narrados. |
| `contenido/sustituye_*.json` | Cómo sustituir entero un elemento del juego (mismo `id`). |
| `contenido/parche_*.json` | Cómo retocar solo una parte con un parche: una ruta más para la era antigua y una clave de los ajustes. |
| `contenido/nombres.json`, `tutorial.json`, `perfiles_ia.json` | Familias de nombres, tutorial por datos y personalidades de la IA. |
| `idiomas/en/textos.json` | La traducción inglesa: cada texto en español con su traducción. |

## Así se añade una tecnología

Un elemento nuevo lleva un `id` que no exista en el juego. Por costumbre, los de este mod empiezan por `hz_`, para no chocar con otros mods:

```json
{{"id": "hz_vidrio_soplado", "nombre": "Vidrio soplado", "descripcion": "...", "era": "antigua", "rama": "industria",
 "tipo": "aplicada", "coste": 130, "requiere": ["alfareria", "albanileria"], "efectos": {{"produccion_industria": 0.03}}}}
```

`requiere` nombra tecnologías del juego o del propio mod. Si nombras algo que no existe, el juego rechaza el mod entero y te dice dónde está el error.

## Así se sustituye un elemento del juego

Un elemento con **el mismo `id`** que uno del juego lo sustituye entero. Mira `contenido/sustituye_ley.json`: es la ley de hospitalidad del juego con un efecto más. Hay que copiar el elemento completo y cambiar lo que se quiera; no se pueden cambiar campos sueltos. Por eso el generador parte siempre de una copia del elemento del juego en ese momento.

## Así se encadena un suceso

Un suceso deja una bandera con una operación y el siguiente la exige en sus condiciones:

```json
"efectos": [{{"op": "bandera", "clave": "hz_c7_1", "valor": true}}]
"condiciones": [{{"tipo": "bandera", "clave": "hz_c7_1"}}]
```

Con `"no": true` en la condición se pide lo contrario: que la bandera **no** exista.

## Más información

- Formato completo de los mods: `docs/desarrollo/MODS_FORMATO.md`.
- Guía para crear mods, con el editor y a mano: `data/docs/es/mods.html`.

"""


def guia_en(cuenta: dict[str, int]) -> str:
	return f"""# Horizons: the great expansion

Horizons is two things at once: a large expansion to play for many hours and the **reference mod** for learning to make OmniGénesis mods. It uses every content section the game accepts. Like all mods, it is data only: it contains and runs no code.

It is enabled and disabled in the game's **Mods** menu. It is compatible with the two example mods.

## What it adds

{tabla(cuenta, ("Section", "Elements"))}

- **New production chains** with twelve resources: salt, spices, glass, paper, dyes, spirits, rubber, fertilizers, biomaterials, superconductors, data crystals and degenerate matter.
- **Twelve long stories** (event chains) that cross several eras: what you decide in one event decides which comes next.
- **New crises**, three of them end-of-era, with early signs, preparation and several responses.
- **Playable species** for advanced starts and **scenarios** with different challenges.
- **New governments, laws and interest groups**, each with its advantages and its tensions.

## How it is made

The mod is not written by hand: `herramientas/generar_supermod.py` generates it from the tables in `herramientas/supermod/`. To extend it, add rows to a table and run the generator again. If you would rather learn by reading the result, open the JSON files in `contenido/`: they are exactly what the game reads.

| File | What it shows |
|---|---|
| `mod.json` | The manifest: identifier, version, minimum game version and load order (`cargar_despues_de`). |
| `contenido/recursos.json` | New resources, with their category and which resource they stand in for. |
| `contenido/tecnologias.json` | Technologies chained to the game's own, mutually exclusive paths and speculative technologies. |
| `contenido/edificios.json` | Buildings with recipes (inputs and outputs), effects, upkeep and obsolescence. |
| `contenido/rasgos.json`, `habitats.json`, `especies.json` | Life: traits with costs and trade-offs, habitats and species. |
| `contenido/gobiernos.json`, `leyes.json`, `grupos.json` | Society: effects, tensions, support and mutually exclusive laws. |
| `contenido/eventos_sueltos.json` | Events with conditions and options that have consequences. |
| `contenido/eventos_cadenas.json` | Events chained with flags. |
| `contenido/crisis.json` | Crises with sign, preparation, per-turn impact, recovery and responses. |
| `contenido/componentes.json`, `megaestructuras.json`, `anomalias.json`, `unidades.json` | Space and defense. |
| `contenido/escenarios.json`, `victorias.json`, `narracion.json` | Scenarios, optional goals and narrated texts. |
| `contenido/sustituye_*.json` | How to replace a whole base game item (same `id`). |
| `contenido/parche_*.json` | How to change only a part with a patch: one more route for the ancient era and one settings key. |
| `contenido/nombres.json`, `tutorial.json`, `perfiles_ia.json` | Name families, data-driven tutorial and AI personalities. |
| `idiomas/en/textos.json` | The English translation: each Spanish text with its translation. |

## How to add a technology

A new element carries an `id` that does not exist in the game. By convention, this mod's ids start with `hz_`, so as not to clash with other mods:

```json
{{"id": "hz_vidrio_soplado", "nombre": "Vidrio soplado", "descripcion": "...", "era": "antigua", "rama": "industria",
 "tipo": "aplicada", "coste": 130, "requiere": ["alfareria", "albanileria"], "efectos": {{"produccion_industria": 0.03}}}}
```

`requiere` names technologies from the game or from the mod itself. If you name something that does not exist, the game rejects the whole mod and tells you where the error is. Content text is written in Spanish; the English goes in `idiomas/en/textos.json`.

## How to replace a game element

An element with **the same `id`** as one in the game replaces it entirely. See `contenido/sustituye_ley.json`: it is the game's hospitality law with one more effect. You must copy the whole element and change what you want; single fields cannot be changed. That is why the generator always starts from a copy of the game's element at that moment.

## How to chain an event

One event leaves a flag with an operation and the next demands it in its conditions:

```json
"efectos": [{{"op": "bandera", "clave": "hz_c7_1", "valor": true}}]
"condiciones": [{{"tipo": "bandera", "clave": "hz_c7_1"}}]
```

With `"no": true` in the condition you ask for the opposite: that the flag does **not** exist.

## More information

- Full mod format: `docs/desarrollo/MODS_FORMATO.md`.
- Guide to making mods, with the editor and by hand: `data/docs/en/mods.html`.

"""


GUIA_AUDIO_ES = """
## Sonidos, música y voces dentro del mod

Horizontes lleva en su propia carpeta todo el audio que usa; el juego lo carga solo mientras el mod está activo.

| Carpeta o archivo | Qué es |
|---|---|
| `sonidos/sonidos.json` | Ficha de cada sonido: `id`, `nombre`, `descripcion`, `bus` (`avisos`, `interfaz` o `ambiente`) y `bucle`. Aparecen en «Aprender los sonidos», en el grupo «Sonidos de mods». |
| `sonidos/recetas.json` | Receta de síntesis de cada sonido (capas de notas, acordes, barridos, ruido...). No hace falta grabar nada. |
| `sonidos/hz_*.ogg` | Los sonidos ya sintetizados. También valen `.wav` y `.flac` grabados por ti. |
| `musica/estilos.json` | Estilo de cada momento musical propio (tempo, escala, capas...) y cuántas pistas. |
| `musica/<momento>/*.ogg` | Las pistas. Cualquier archivo de audio que pongas ahí entra en la rotación de ese momento. |
| `voces/<idioma>/<id>.ogg` | La voz de cada frase de `contenido/narracion.json`, en cada idioma. |
| `voces/reparto_<idioma>.json` | Papeles de voz nuevos (`papeles`) asignados a una voz que el juego ya tiene, y su nombre visible (`nombres`). |

Cómo se usan desde el contenido:

- Un suceso, una crisis, una anomalía, una megaestructura o un escenario llevan el campo `sonido` con el `id` del sonido que debe sonar con sus avisos.
- Una crisis o un escenario llevan el campo `musica` con el nombre de un momento musical (una carpeta de `musica/`).
- Un hábitat lleva el campo `ambiente` con un sonido en bucle.
- Una frase de narración lleva `voz` (el papel) y `hito` (cuándo suena): por ejemplo, la bandera que deja un paso de una cadena, una crisis concreta o una megaestructura terminada.

Un mod solo **añade** sonidos: no puede sustituir los del juego (para eso están los packs) ni las guías de orientación.

Cómo regenerarlo todo:

```
python herramientas/generar_supermod.py            (contenido, fichas, recetas, sonidos y música)
python herramientas/audio_de_mod.py horizontes voces   (voces en español e inglés; tarda unos minutos)
```
"""

GUIA_AUDIO_EN = """
## Sounds, music and voices inside the mod

Horizons carries all the audio it uses in its own folder; the game loads it only while the mod is enabled.

| Folder or file | What it is |
|---|---|
| `sonidos/sonidos.json` | Card for each sound: `id`, `nombre`, `descripcion`, `bus` (`avisos`, `interfaz` or `ambiente`) and `bucle`. They show up in "Learn the sounds", in the "Mod sounds" group. |
| `sonidos/recetas.json` | Synthesis recipe for each sound (layers of notes, chords, sweeps, noise...). Nothing needs recording. |
| `sonidos/hz_*.ogg` | The synthesised sounds. Your own recorded `.wav` and `.flac` files work too. |
| `musica/estilos.json` | Style of each of the mod's musical moments (tempo, scale, layers...) and how many tracks. |
| `musica/<moment>/*.ogg` | The tracks. Any audio file you drop there joins that moment's rotation. |
| `voces/<language>/<id>.ogg` | The voice for each line in `contenido/narracion.json`, per language. |
| `voces/reparto_<language>.json` | New voice roles (`papeles`) mapped to a voice the game already has, and their display name (`nombres`). |

How content uses them:

- An event, crisis, anomaly, megastructure or scenario carries a `sonido` field with the `id` of the sound to play with its notices.
- A crisis or a scenario carries a `musica` field naming a musical moment (a folder under `musica/`).
- A habitat carries an `ambiente` field naming a looping sound.
- A narration line carries `voz` (the role) and `hito` (when it plays): for instance the flag a chain step leaves behind, a given crisis or a finished megastructure.

A mod only **adds** sounds: it cannot replace the game's (packs are for that) or the orientation cues.

How to regenerate everything:

```
python herramientas/generar_supermod.py            (content, cards, recipes, sounds and music)
python herramientas/audio_de_mod.py horizontes voces   (Spanish and English voices; takes a few minutes)
```
"""


def principal() -> None:
	"""Genera el mod y lo comprueba cargándolo como lo carga el juego.

	Con ``--sin-audio`` no sintetiza sonidos ni música (solo escribe sus recetas). Las voces no se
	generan aquí porque tardan: ``python herramientas/audio_de_mod.py horizontes voces``.
	"""
	cuenta = Generador().generar()
	if "--sin-audio" not in sys.argv:
		import audio_de_mod

		forzar = "--forzar-audio" in sys.argv
		print(f"Sonidos sintetizados: {audio_de_mod.generar_sonidos(DESTINO, forzar)}. Pistas compuestas: {audio_de_mod.generar_musica(DESTINO, forzar)}.")
	contenido = datos.cargar(con_mods=True, carpeta_mods=DESTINO.parent)
	propios = [linea for linea in contenido.diagnostico if "horizontes" in linea.lower() or "Horizontes" in linea]
	if propios:
		raise SystemExit("El mod generado no carga:\n" + "\n".join(propios[:40]))
	total = sum(cuenta.values())
	print(f"Horizontes generado: {total} elementos en {len(cuenta)} secciones, {len(TRADUCCIONES)} textos traducidos.")
	for seccion, numero in sorted(cuenta.items()):
		print(f"  {seccion}: {numero}")


if __name__ == "__main__":
	principal()
