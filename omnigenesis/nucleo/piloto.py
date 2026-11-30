"""Piloto: la forma competente de llevar una civilización, compartida por la IA y el jugador automático.

Aquí está lo que haría un jugador razonable en la fase social: mirar qué falta para la era
siguiente, cubrir necesidades, montar cadenas productivas, investigar hacia las condiciones,
fundar asentamientos, legislar y, en las eras espaciales, diseñar, lanzar, colonizar y crecer.

Lo usan dos clientes con las mismas reglas:

- ``sistemas/ia.py``, para las civilizaciones rivales (dentro de su presupuesto de cómputo);
- ``herramientas/partida_automatica.py``, para las partidas de prueba de ritmo.

El piloto nunca toca el estado: todo lo hace dando órdenes por ``mando.ordenar``, que es el
mismo camino que usa el jugador, y solo consulta lo que la facción puede saber.
"""

from __future__ import annotations

import logging
import math
from typing import Any, Callable

from . import comun
from . import estado as E
from .simulacion import Mundo, Resultado

log = logging.getLogger(__name__)


class Mando:
	"""Lo que el piloto necesita: la partida, el mundo y una forma de dar órdenes como su facción."""

	def __init__(self, mundo: Mundo, faccion: E.Faccion, ordenar: Callable[[dict[str, Any]], Resultado]) -> None:
		self.mundo = mundo
		self.partida = mundo.partida
		self.faccion = faccion
		self._ordenar = ordenar
		self.rechazos: dict[str, int] = {}
		self.hechas = 0
		# Imperios grandes gobernados por turnos: con ``ronda`` mayor que 1 y más asentamientos que ``umbral_ronda``,
		# cada pasada de obras atiende la capital, la ciudad mayor y una parte de los demás, que van rotando.
		# Lo usa la IA para sus rivales; el jugador automático atiende siempre todos.
		self.ronda = 1
		self.umbral_ronda = 12

	def ordenar(self, orden: dict[str, Any]) -> Resultado:
		"""Da una orden en nombre de la facción y lleva la cuenta de las rechazadas, con su motivo."""
		if "faccion" not in orden:
			orden = {**orden, "faccion": self.faccion.id}
		if orden.get("tipo") == "construir":
			orden = _con_cabeza(self, orden)
			if orden is None:
				self.rechazos["construir: (piloto) no conviene"] = self.rechazos.get("construir: (piloto) no conviene", 0) + 1
				return Resultado(False, "")
		resultado = self._ordenar(orden)
		if resultado.ok:
			self.hechas += 1
		else:
			clave = f"{orden.get('tipo')}: {resultado.mensaje}"
			self.rechazos[clave] = self.rechazos.get(clave, 0) + 1
		return resultado


def _de_turno(mando: Mando, lugares: list[E.Asentamiento], cada: int, siempre: tuple[str, ...] = ()) -> list[E.Asentamiento]:
	"""Asentamientos que toca atender en esta pasada (todos, salvo en los imperios grandes gobernados por turnos).

	``cada`` es cada cuántos turnos se ejecuta el paso que pregunta, para que la rotación avance una posición
	por ejecución. Ningún asentamiento queda sin atender: cada uno recibe su visita una de cada ``ronda`` veces.
	"""
	ronda = int(getattr(mando, "ronda", 1))
	if ronda <= 1 or len(lugares) <= int(getattr(mando, "umbral_ronda", 12)):
		return lugares
	fase = mando.partida.turno // max(1, cada)
	fijos = set(siempre) | {mando.faccion.capital}
	return [a for indice, a in enumerate(lugares) if a.id in fijos or (indice + fase) % ronda == 0]


# Fichas de edificios ya consultadas en esta pasada del piloto: la consulta es cara y el piloto la repite en cada paso.
_FICHAS: dict[tuple[int, str], list[dict[str, Any]]] | None = None


def _disponibles(mundo: Mundo, id_asentamiento: str) -> list[dict[str, Any]]:
	"""``infraestructura.edificios_disponibles`` recordada mientras dura una pasada de ``gobernar``.

	Entre un paso y otro del piloto puede quedar algo desfasada (una cola que se llena): no importa,
	porque toda orden vuelve a validarse en el motor y un rechazo solo cuesta ese intento.
	"""
	from .sistemas import infraestructura

	if _FICHAS is None:
		return infraestructura.edificios_disponibles(mundo, id_asentamiento)
	clave = (id(mundo), id_asentamiento)
	if clave not in _FICHAS:
		# Lo que depende solo de la facción (era y técnicas) se resuelve una vez por pasada y vale para todos sus asentamientos.
		lugar = mundo.partida.asentamientos.get(id_asentamiento)
		memo = _FICHAS.setdefault((id(mundo), "faccion", lugar.faccion if lugar is not None else ""), {})  # type: ignore[arg-type]
		_FICHAS[clave] = infraestructura.edificios_disponibles(mundo, id_asentamiento, False, memo)  # type: ignore[arg-type]
	return _FICHAS[clave]


def _con_cabeza(mando: Mando, orden: dict[str, Any], sustituta: bool = False) -> dict[str, Any] | None:
	"""Lo que cualquier jugador mira antes de encargar una obra: que haya manos y energía para ella y que no sea repetir un error.

	- No se levantan más edificios de un tipo que ya está parado por falta de materia prima, de energía o de demanda.
	- En una colonia o una estación no se encarga más plantilla de la que su gente puede atender (salvo, de uno en
	  uno, lo que da de comer o de beber cuando falta): sin esto una colonia de quinientas personas acaba con
	  cientos de edificios vacíos y nadie en los cultivos.
	- No se encarga más consumo eléctrico del que la red puede dar: se recorta la cantidad y, si no cabe ni uno,
	  se encarga en su lugar la central que mejor rinda.
	"""
	from . import planificacion

	lugar = mando.partida.asentamientos.get(str(orden.get("asentamiento", "")))
	definiciones = mando.mundo.contenido.de("edificios")
	ficha = definiciones.get(str(orden.get("edificio", "")))
	if lugar is None or ficha is None:
		return orden
	cantidad = max(1, int(orden.get("cantidad", 1) or 1))
	hecho = lugar.edificios.get(ficha["id"])
	en_obra = sum(o.cantidad for o in lugar.obras if o.edificio == ficha["id"] and not o.desmantelar)
	if hecho is not None and hecho.cantidad >= 2 and hecho.rendimiento < 0.35 and hecho.causa.split(":")[0] in ("entradas", "energia", "sin_demanda", "yacimiento", "trabajadores"):
		return None
	if en_obra >= 12:
		return None
	manos = float(ficha.get("trabajadores", 0.0) or 0.0)
	if manos > 0.0 and (lugar.cuerpo != comun.cuerpo_natal_de(mando.mundo, mando.faccion) or lugar.soporte_vital < 1.0):
		plantilla = sum(float(definiciones.get(i, {}).get("trabajadores", 0.0) or 0.0) * e.cantidad for i, e in lugar.edificios.items() if e.activo)
		plantilla += sum(float(definiciones.get(o.edificio, {}).get("trabajadores", 0.0) or 0.0) * o.cantidad for o in lugar.obras if not o.desmantelar)
		caben_manos = int((lugar.cohortes.adultos * 1.05 - plantilla) // manos)
		if caben_manos < 1:
			vital = any(r in ficha.get("salidas", {}) and r in lugar.carencias for r in ("alimento", "agua")) or bool(ficha.get("efectos", {}).get("vivienda"))
			if not vital or en_obra > 0:
				return None
			caben_manos = 1
		if caben_manos < cantidad:
			cantidad = caben_manos
			orden = {**orden, "cantidad": cantidad}
	gasto = float(ficha.get("energia", 0.0) or 0.0)
	if sustituta or gasto <= 0.0 or "energia" in ficha.get("salidas", {}):
		return orden
	margen = lugar.energia_generada - lugar.energia_pedida
	for obra in lugar.obras:
		if obra.desmantelar:
			continue
		d = definiciones.get(obra.edificio, {})
		margen += (float(d.get("salidas", {}).get("energia", 0.0)) - float(d.get("energia", 0.0) or 0.0)) * obra.cantidad
	caben = int(margen // gasto)
	if caben >= 1:
		return {**orden, "cantidad": min(cantidad, caben)} if caben < cantidad else orden
	central = planificacion._mejor_edificio(lugar, _disponibles(mando.mundo, lugar.id), "energia")
	if central is None or not central.get("salidas", {}).get("energia"):
		return None
	falta = gasto * min(cantidad, 3) - margen
	return _con_cabeza(mando, {"tipo": "construir", "faccion": orden.get("faccion", mando.faccion.id), "asentamiento": lugar.id, "edificio": central["id"],
		"cantidad": max(1, min(12, int(falta // float(central["salidas"]["energia"])) + 1))}, True)


Motor = Mando  # Las funciones de abajo reciben un ``Mando`` (se llama «motor» por historia).

# Peso de cada categoría de edificio cuando no hay una urgencia concreta.
# Parte de la gente que un jugador ordenado dedica a cada función cuando no hay nada urgente.
CUOTAS = {"agricultura": 0.35, "ciencia": 0.12, "industria": 0.14, "extraccion": 0.12, "servicios": 0.08, "energia": 0.05, "comercio": 0.04, "transporte": 0.03, "gobierno": 0.03, "espacial": 0.04}
PESOS_CATEGORIA = {"ciencia": 5.0, "agricultura": 3.0, "industria": 3.0, "extraccion": 2.5, "energia": 2.5, "servicios": 2.0, "comercio": 2.0,
	"transporte": 1.5, "vivienda": 1.0, "gobierno": 1.5, "espacial": 2.0, "soporte": 1.0, "militar": 0.2}



def _objetivos_de_era(motor: Motor, jugador: E.Faccion) -> dict[str, Any]:
	"""Qué pide la ruta elegida hacia la era siguiente: tecnologías, edificios, categorías y cifras."""
	from omnigenesis.nucleo.sistemas import eras

	siguiente = eras.era_siguiente(motor.mundo, jugador.era)
	objetivos: dict[str, Any] = {"tecs": [], "edificios": {}, "categorias": {}, "asentamientos": 1, "rutas": 0, "leyes": 0, "misiones": [], "fraccion_era": ""}
	if siguiente is None:
		return objetivos
	bloque = siguiente.get("condiciones", [])
	rutas = [r["todas"] for r in bloque if "todas" in r] or [bloque]
	indice = int(jugador.banderas.get("bot_ruta", 0)) % max(1, len(rutas))
	for c in rutas[indice]:
		tipo = c.get("tipo")
		if tipo == "tec":
			objetivos["tecs"].append(c["tec"])
		elif tipo == "edificio_min":
			objetivos["edificios"][c["edificio"]] = c.get("valor", 1)
		elif tipo == "categoria_edificios_min":
			objetivos["categorias"][c["categoria"]] = c["valor"]
		elif tipo == "asentamientos_min":
			objetivos["asentamientos"] = c["valor"]
		elif tipo == "rutas_min":
			objetivos["rutas"] = c["valor"]
			objetivos["tipos_ruta"] = c.get("tipos")
		elif tipo == "leyes_min":
			objetivos["leyes"] = c["valor"]
		elif tipo == "misiones_min":
			objetivos["misiones"] = list(c["tipos"])
			objetivos["n_misiones"] = c["valor"]
		elif tipo == "tecs_era_fraccion_min":
			objetivos["fraccion_era"] = c["era"]
		elif tipo == "asentamientos_fuera_min":
			objetivos["fuera"] = c
		elif tipo == "megaestructura":
			objetivos["megas"] = c.get("valor", 1)
		elif tipo == "sistemas_min":
			objetivos["sistemas"] = c["valor"]
			objetivos["sistemas_poblacion"] = c.get("poblacion", 0)
		elif tipo == "dominios_min":
			objetivos["dominios"] = c["valor"]
		elif tipo == "tratados_min":
			objetivos["tratados"] = c
	# Megaestructuras y dominios se persiguen por cualquiera de las rutas: son obras largas y conviene tenerlas en marcha.
	for ruta in rutas:
		for c in ruta:
			if c.get("tipo") == "megaestructura":
				objetivos["megas"] = max(int(objetivos.get("megas", 0)), int(c.get("valor", 1)))
				objetivos["megas_tipos"] = list(c.get("tipos") or [])
			elif c.get("tipo") == "dominios_min":
				objetivos["dominios"] = max(int(objetivos.get("dominios", 0)), int(c["valor"]))
	return objetivos


def _pasos(lista: list[Any]) -> list[str]:
	"""Identificadores de una ruta de tecnologías, venga como textos o como fichas."""
	return [paso["id"] if isinstance(paso, dict) else paso for paso in lista]


def _investigar(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Mantiene la cola de investigación apuntando a lo que pide la era siguiente."""
	from omnigenesis.nucleo.sistemas import tecnologia

	mundo = motor.mundo
	definiciones = mundo.contenido.de("tecnologias")
	for identificador, situacion in list(jugador.tecnologias.items()):
		if situacion.estado == E.TEC_CONOCIDA:
			if not motor.ordenar({"tipo": "construir_prototipo", "tec": identificador}).ok and jugador.tesoro > 300:
				motor.ordenar({"tipo": "construir_prototipo", "tec": identificador, "pagar_con_tesoro": True})
		elif situacion.estado == E.TEC_PROTOTIPO and float(definiciones.get(identificador, {}).get("industria", 0.0)) <= tecnologia.capacidad_industrial(mundo, jugador):
			motor.ordenar({"tipo": "industrializar", "tec": identificador})
	if len(jugador.investigando) >= 2:
		return
	deseadas: list[str] = []
	for tec in objetivos["tecs"]:
		deseadas += _pasos(tecnologia.ruta_hasta(mundo, jugador, tec))
	edificios = mundo.contenido.de("edificios")
	for edificio in list(objetivos["edificios"]) + ["plataforma_lanzamiento", "astillero_orbital"]:
		for tec in edificios.get(edificio, {}).get("requiere_tec", []):
			deseadas += _pasos(tecnologia.ruta_hasta(mundo, jugador, tec))
	disponibles = tecnologia.disponibles(mundo, jugador)
	orden_era = mundo.orden_era(jugador.era)
	resto = sorted(disponibles, key=lambda i: (max(0, mundo.orden_era(definiciones[i]["era"]) - orden_era), bool(definiciones[i].get("especulativa")),
		0 if definiciones[i]["era"] == (objetivos["fraccion_era"] or jugador.era) else 1, definiciones[i]["coste"], i))
	for identificador in [d for d in deseadas if d in disponibles] + resto:
		if len(jugador.investigando) >= 2:
			break
		if identificador not in jugador.investigando:
			motor.ordenar({"tipo": "investigar", "tec": identificador})


def _construir(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Encarga obras repartiendo a la gente entre funciones, como haría un jugador ordenado.

	Cada asentamiento tiene un presupuesto de brazos. Primero va lo urgente (vivienda, lo que falta
	para comer, para las obras, para los talleres o para un prototipo); después lo que pide la era
	siguiente; y, si aún sobra gente, la función que más lejos esté de su cuota.
	"""
	from omnigenesis.nucleo.sistemas import infraestructura

	p = motor.partida
	mundo = motor.mundo
	definiciones = mundo.contenido.de("edificios")
	tecnologias = mundo.contenido.de("tecnologias")
	lugares = p.asentamientos_de(jugador.id)
	capital = p.asentamientos.get(jugador.capital)
	# La industria pesada se concentra en la ciudad mayor: repartida por los pueblos nunca reúne plantilla.
	principal = max(lugares, key=lambda x: (x.cohortes.total(), x.id), default=None)
	total_categoria: dict[str, int] = {}
	total_edificio: dict[str, int] = {}
	for a in lugares:
		for identificador, edificado in a.edificios.items():
			total_edificio[identificador] = total_edificio.get(identificador, 0) + edificado.cantidad
			categoria = definiciones.get(identificador, {}).get("categoria", "")
			total_categoria[categoria] = total_categoria.get(categoria, 0) + edificado.cantidad
	# Lo que escasea en toda la civilizacion: materias que paran talleres u obras en cualquier asentamiento.
	escasos_global: set[str] = set()
	for x in lugares:
		for edificado in x.edificios.values():
			if edificado.causa.startswith("entradas:"):
				escasos_global.add(edificado.causa.split(":", 1)[1])
		for obra in x.obras:
			if obra.parada_por.startswith("materiales:"):
				escasos_global.update(obra.parada_por.split(":", 1)[1].split(","))
		for pedido in p.astilleros.get(x.id, []):
			plano = p.disenos.get(str(pedido.get("diseno")))
			if plano is not None and isinstance(plano.coste, dict):
				escasos_global.update(r for r, cantidad in plano.coste.items() if sum(y.inventario.get(r, 0.0) for y in lugares) < cantidad * 2)
	para_prototipos: set[str] = set()
	for identificador, situacion in jugador.tecnologias.items():
		if situacion.estado == E.TEC_CONOCIDA and capital is not None:
			for recurso, cantidad in tecnologias.get(identificador, {}).get("prototipo", {}).items():
				if capital.inventario.get(recurso, 0.0) < cantidad:
					para_prototipos.add(recurso)
	for a in _de_turno(motor, lugares, 2, (principal.id,) if principal is not None else ()):
		for identificador, edificado in sorted(a.edificios.items()):
			if edificado.condicion < 0.7 and not comun.falta_para(a.inventario, infraestructura.coste_reparacion(mundo, a, identificador)):
				motor.ordenar({"tipo": "reparar", "asentamiento": a.id, "edificio": identificador})
		en_capital = capital is not None and a.id == capital.id
		if en_capital:
			# Los talleres que gastan lo que hace falta para un prototipo se paran hasta que esté hecho.
			for identificador, edificado in sorted(a.edificios.items()):
				gasta = set(definiciones.get(identificador, {}).get("entradas", {})) & para_prototipos
				produce = set(definiciones.get(identificador, {}).get("salidas", {})) & para_prototipos
				# Solo se paran talleres: apagar campos, minas o servicios por ahorrar herramientas mata de hambre al pueblo.
				es_taller = definiciones.get(identificador, {}).get("categoria") == "industria"
				quiere_activo = not gasta or bool(produce) or not es_taller
				if edificado.activo != quiere_activo:
					motor.ordenar({"tipo": "activar_edificio", "asentamiento": a.id, "edificio": identificador, "activo": quiere_activo})
		if en_capital and para_prototipos:
			for obra in list(a.obras):
				d = definiciones.get(obra.edificio, {})
				if obra.progreso <= 0.0 and set(d.get("coste", {})) & para_prototipos and not set(d.get("salidas", {})) & para_prototipos:
					motor.ordenar({"tipo": "cancelar_obra", "asentamiento": a.id, "obra": obra.id})
		# Las obras que llevan esperando materiales sin haber empezado se retiran, salvo las dos primeras:
		# una cola atascada no debe impedir construir casas ni lo que produce lo que falta.
		atascadas = [o for o in a.obras if o.parada_por.startswith("materiales:") and o.progreso <= 0.0]
		for obra in atascadas[2:]:
			motor.ordenar({"tipo": "cancelar_obra", "asentamiento": a.id, "obra": obra.id})
		activas = [o for o in a.obras if not o.parada_por.startswith("materiales:")]
		es_principal = principal is not None and a.id == principal.id
		if len(activas) >= 2 + int(a.cohortes.total() / 4000) + (2 if es_principal else 0) or len(a.obras) >= (9 if es_principal else 6):
			continue
		# Con la cola atascada por falta de materiales solo se encarga lo que produce esos materiales.
		solo_faltas = len(a.obras) - len(activas) >= 2
		con_obsoletos = {e["id"]: e for e in _disponibles(mundo, a.id) if e.get("puede")}
		opciones = {i: e for i, e in con_obsoletos.items() if not e.get("obsoleto")}
		if principal is not None and a.id != principal.id:
			opciones = {i: e for i, e in opciones.items() if not (definiciones[i].get("categoria") in ("industria", "ciencia", "espacial") and float(definiciones[i].get("trabajadores", 0.0)) >= 60)}
		if a.soporte_vital < 1.0 and a.cohortes.total() < 400:
			# Una estación o una colonia recién nacida solo levanta lo que la mantiene viva y le da de comer.
			def de_supervivencia(i: str) -> bool:
				d = definiciones[i]
				return bool(d.get("efectos", {}).get("vivienda") or d.get("efectos", {}).get("capacidad_soporte") or "alimento" in d.get("salidas", {})
					or "energia" in d.get("salidas", {}) or "agua" in d.get("salidas", {}))
			plantilla_actual = sum(float(definiciones.get(i, {}).get("trabajadores", 0.0)) * e.cantidad for i, e in a.edificios.items())
			opciones = {i: e for i, e in opciones.items() if de_supervivencia(i) and plantilla_actual + float(definiciones[i].get("trabajadores", 0.0)) <= a.cohortes.adultos * 0.8}
		if en_capital and para_prototipos:
			opciones = {i: e for i, e in opciones.items() if not (set(e.get("coste", {})) & para_prototipos) or (set(definiciones[i].get("salidas", {})) & para_prototipos)}
		if not opciones:
			continue
		bio = p.biosferas.get(a.cuerpo)
		habitat = bio.habitats.get(a.region) if bio else None
		fuerza = max(1.0, a.cohortes.adultos * 0.85)
		plantilla: dict[str, float] = {}
		cuenta: dict[str, int] = {}
		for identificador, edificado in a.edificios.items():
			d = definiciones.get(identificador, {})
			plantilla[d.get("categoria", "")] = plantilla.get(d.get("categoria", ""), 0.0) + float(d.get("trabajadores", 0.0)) * edificado.cantidad
			cuenta[identificador] = cuenta.get(identificador, 0) + edificado.cantidad
		for obra in a.obras:
			d = definiciones.get(obra.edificio, {})
			plantilla[d.get("categoria", "")] = plantilla.get(d.get("categoria", ""), 0.0) + float(d.get("trabajadores", 0.0))
			cuenta[obra.edificio] = cuenta.get(obra.edificio, 0) + 1
		ocupados = sum(plantilla.values())
		hambre = a.cobertura.get("alimento", 1.0) < 0.97

		def sostenible(identificador: str, habitat: Any = habitat, cuenta: dict[str, int] = cuenta) -> bool:
			yacimiento = definiciones[identificador].get("requiere_yacimiento")
			if yacimiento and habitat is not None and yacimiento in habitat.yacimientos_max:
				return habitat.yacimientos.get(yacimiento, 0.0) >= 0.5 * habitat.yacimientos_max[yacimiento] and cuenta.get(identificador, 0) < 3
			return True

		def por_trabajador(identificador: str, recurso: str) -> float:
			d = definiciones[identificador]
			return float(d.get("salidas", {}).get(recurso, 0.0)) / max(1.0, float(d.get("trabajadores", 0.0)))

		def cabe(identificador: str, fuerza: float = fuerza, ocupados: float = ocupados) -> bool:
			return ocupados + float(definiciones[identificador].get("trabajadores", 0.0)) <= fuerza * 0.92

		# Lo que nadie tiene ni fabrica no se puede gastar en una obra: antes hay que montar quien lo haga.
		existencias: dict[str, float] = {}
		con_fuente: set[str] = set()
		for x in lugares:
			for recurso, cantidad in x.inventario.items():
				existencias[recurso] = existencias.get(recurso, 0.0) + cantidad
			# Solo cuenta como fuente lo que de verdad produce (o esta en obras): una fabrica parada por falta de materia prima no da nada.
			for identificador in [i for i, e in x.edificios.items() if e.rendimiento > 0.05 or e.causa in ("sin_demanda", "trabajadores", "")] + [o.edificio for o in x.obras if not o.parada_por.startswith("materiales:")]:
				con_fuente.update(definiciones.get(identificador, {}).get("salidas", {}))

		def sin_fuente(recurso: str, existencias: dict[str, float] = existencias, con_fuente: set[str] = con_fuente) -> bool:
			return existencias.get(recurso, 0.0) < 1.0 and recurso not in con_fuente

		def viable(identificador: str) -> bool:
			return not any(sin_fuente(r) for r in definiciones[identificador].get("coste", {}))

		# Para romper un atasco vale también un edificio anticuado: una fundición vieja da el metal del primer alto horno.
		todas = con_obsoletos

		def resolver(recurso: str, profundidad: int = 0, vistos: tuple[str, ...] = (), todas: dict[str, Any] = todas, a: Any = a) -> str:
			"""Edificio que hay que levantar para llegar a tener un recurso, bajando por lo que cuesta cada fábrica."""
			# Si ya hay quien lo fabrica aqui pero esta parado por su materia prima, lo que hay que resolver es esa materia.
			for existente, edificado in sorted(a.edificios.items()):
				if recurso in definiciones.get(existente, {}).get("salidas", {}) and edificado.causa.startswith("entradas:") and profundidad < 4:
					materia = edificado.causa.split(":", 1)[1]
					if materia not in vistos and materia != recurso:
						return resolver(materia, profundidad + 1, vistos + (recurso,))
			candidatos = [i for i in todas if recurso in definiciones[i].get("salidas", {}) and sostenible(i)]
			viables = [i for i in candidatos if viable(i)]
			if viables:
				return max(viables, key=lambda i: (por_trabajador(i, recurso), i))
			if profundidad >= 4:
				return ""
			for identificador in sorted(candidatos):
				for necesario in sorted(definiciones[identificador].get("coste", {})):
					if sin_fuente(necesario) and necesario not in vistos:
						encontrado = resolver(necesario, profundidad + 1, vistos + (recurso,))
						if encontrado:
							return encontrado
			return ""

		opciones = {i: e for i, e in opciones.items() if viable(i)}
		elegido = ""
		# 0. Un yacimiento que la civilización necesita y nadie explota aquí: la mina va antes que nada.
		if habitat is not None:
			from omnigenesis.nucleo.sistemas import economia as _eco
			for recurso in ("mineral", "carbon", "petroleo", "tierras_raras", "uranio", "gas", "hielo", "volatiles", "silicatos"):
				zona, _rinde = _eco.habitat_del_yacimiento(mundo, a, recurso)
				if zona is None or zona.yacimientos.get(recurso, 0.0) <= 20.0:
					continue
				extractores = [i for i in opciones if definiciones[i].get("requiere_yacimiento") == recurso and recurso in definiciones[i].get("salidas", {})]
				tiene = sum(cuenta.get(i, 0) for i, d in definiciones.items() if d.get("requiere_yacimiento") == recurso and recurso in d.get("salidas", {}))
				total_fuera = sum(x.inventario.get(recurso, 0.0) for x in lugares)
				en_obra = any(definiciones.get(o.edificio, {}).get("requiere_yacimiento") == recurso for o in a.obras)
				da_escaso = recurso in escasos_global or any(set(definiciones[i].get("salidas", {})) & escasos_global for i in extractores)
				if extractores and not en_obra and da_escaso and tiene < 8 and any(cabe(i) for i in extractores):
					elegido = max((i for i in extractores if cabe(i)), key=lambda i, recurso=recurso: (por_trabajador(i, recurso), i))
					break
				if extractores and tiene == 0 and total_fuera < 400.0:
					elegido = max(extractores, key=lambda i, recurso=recurso: (por_trabajador(i, recurso), i))
					break
		# 2b. En la ciudad principal, lo que pide la era siguiente (y la cadena que haga falta para pagarlo).
		if not elegido and principal is not None and a.id == principal.id:
			deseados = dict(objetivos["edificios"])
			if objetivos.get("misiones") or objetivos.get("fuera") or objetivos.get("sistemas") or objetivos.get("megas"):
				deseados.setdefault("plataforma_lanzamiento", 1)
				deseados.setdefault("centro_control_misiones", 1)
				deseados.setdefault("astillero_orbital", 1)
				deseados.setdefault("puerto_espacial", 1)
			for identificador, cuantos in sorted(deseados.items()):
				if identificador not in todas or total_edificio.get(identificador, 0) + cuenta.get(identificador, 0) - a.edificios.get(identificador, E.Edificado()).cantidad >= cuantos:
					continue
				if cuenta.get(identificador, 0) >= cuantos:
					continue
				if identificador in opciones:
					elegido = identificador
					break
				for necesario in sorted(definiciones[identificador].get("coste", {})):
					if sin_fuente(necesario):
						encontrado = resolver(necesario)
						if encontrado and cuenta.get(encontrado, 0) == 0:
							elegido = encontrado
							break
				if elegido:
					break
		# 1. Vivienda.
		from omnigenesis.nucleo.sistemas import poblacion as _pob
		if not elegido and a.cohortes.total() > 0.85 * _pob.capacidad_vivienda(mundo, a) and not any(definiciones.get(o.edificio, {}).get("efectos", {}).get("vivienda") for o in activas):
			casas = [i for i in opciones if definiciones[i].get("efectos", {}).get("vivienda") and cuenta.get(i, 0) < 80]
			if casas:
				falta_casa = a.cohortes.total() * 1.15 - _pob.capacidad_vivienda(mundo, a)
				bastan = [i for i in casas if float(definiciones[i]["efectos"]["vivienda"]) * 6 >= falta_casa]
				if a.soporte_vital < 1.0:
					bastan = [i for i in (bastan or casas) if definiciones[i]["efectos"].get("capacidad_soporte")] or bastan
				# La casa a la medida: la más pequeña que con pocas unidades cubre lo que falta.
				elegido = min(bastan, key=lambda i: (definiciones[i]["efectos"]["vivienda"], i)) if bastan else max(casas, key=lambda i: (definiciones[i]["efectos"]["vivienda"], i))
		# 2. Hambre: el edificio que más comida da por persona.
		if not elegido and hambre and plantilla.get("agricultura", 0.0) < 0.6 * fuerza:
			comida = [i for i in opciones if "alimento" in definiciones[i].get("salidas", {}) and sostenible(i)]
			if comida:
				elegido = max(comida, key=lambda i: (por_trabajador(i, "alimento"), i))
		# Casas y comida no quitan el turno a lo demas: se encargan y se sigue mirando que mas hace falta.
		if elegido and (definiciones[elegido].get("efectos", {}).get("vivienda") or "alimento" in definiciones[elegido].get("salidas", {})):
			motor.ordenar({"tipo": "construir", "asentamiento": a.id, "edificio": elegido})
			cuenta[elegido] = cuenta.get(elegido, 0) + 1
			elegido = ""
		# 3. Lo que falta: para obras, para talleres parados, para lo que la gente necesita y para prototipos.
		if not elegido:
			faltas: list[str] = []
			for obra in a.obras:
				if obra.parada_por.startswith("materiales:"):
					faltas += obra.parada_por.split(":", 1)[1].split(",")
			for edificado in a.edificios.values():
				if edificado.causa.startswith("entradas:"):
					faltas.append(edificado.causa.split(":", 1)[1])
			if en_capital:
				faltas += sorted(para_prototipos)
			for pedido in p.astilleros.get(a.id, []):
				plano = p.disenos.get(str(pedido.get("diseno")))
				if plano is not None and isinstance(plano.coste, dict):
					faltas += [r for r, cantidad in sorted(plano.coste.items()) if a.inventario.get(r, 0.0) < cantidad]
			faltas += [r for r in sorted(a.carencias) if r not in ("alimento", "agua")]
			if a.energia_pedida > a.energia_generada:
				faltas.insert(0, "energia")
			for recurso in dict.fromkeys(faltas):
				if any(recurso in definiciones.get(o.edificio, {}).get("salidas", {}) for o in a.obras):
					continue
				# Si quien lo produce aqui esta parado por falta de su materia prima, hacer mas no arregla nada.
				if any(recurso in definiciones.get(i, {}).get("salidas", {}) and e.causa.startswith("entradas:") for i, e in a.edificios.items()):
					continue
				productores = [i for i in opciones if recurso in definiciones[i].get("salidas", {}) and sostenible(i) and cuenta.get(i, 0) < 1 + int(fuerza / 250) and (cabe(i) or (cuenta.get(i, 0) == 0 and (en_capital or definiciones[i].get("requiere_yacimiento"))))]
				if productores:
					# Para la energía, mejor una central que no dependa de un combustible.
					elegido = max(productores, key=lambda i, recurso=recurso: (recurso == "energia" and not [r for r in definiciones[i].get("entradas", {}) if r != "herramientas"], por_trabajador(i, recurso), i))
					break
				if sin_fuente(recurso):
					elegido = resolver(recurso)
					if elegido and cuenta.get(elegido, 0) == 0:
						break
					elegido = ""
		if solo_faltas and not elegido:
			continue
		# 4. Lo que pide la era siguiente.
		if not elegido:
			for identificador, cuantos in sorted(objetivos["edificios"].items()):
				if identificador in opciones and total_edificio.get(identificador, 0) < cuantos and cuenta.get(identificador, 0) < cuantos:
					elegido = identificador
					break
		if not elegido:
			for categoria, cuantos in sorted(objetivos["categorias"].items()):
				if total_categoria.get(categoria, 0) < cuantos:
					candidatos = [i for i in opciones if definiciones[i].get("categoria") == categoria and sostenible(i) and cabe(i)]
					if candidatos:
						elegido = min(candidatos, key=lambda i: (cuenta.get(i, 0), i))
						break
		# 5. Infraestructura sin plantilla que solo se hace una vez (caminos, almacenes, murallas).
		if not elegido:
			sueltos = [i for i in opciones if float(definiciones[i].get("trabajadores", 0.0)) <= 2 and cuenta.get(i, 0) == 0 and not definiciones[i].get("efectos", {}).get("vivienda")
				and definiciones[i].get("categoria") in ("transporte", "comercio", "gobierno", "servicios")]
			if sueltos:
				elegido = sorted(sueltos)[0]
		# 6. Si sobra gente, la función que más lejos esté de su cuota.
		if not elegido and ocupados < 0.85 * fuerza:
			mejor_deficit = 0.0
			comida_flujo = a.flujos.get("alimento", {})
			for categoria, cuota in CUOTAS.items():
				deficit = cuota - plantilla.get(categoria, 0.0) / fuerza
				candidatos = [i for i in opciones if definiciones[i].get("categoria") == categoria and sostenible(i) and cabe(i) and float(definiciones[i].get("trabajadores", 0.0)) > 0]
				if categoria == "agricultura" and not hambre and comida_flujo.get("producido", 0.0) > 1.2 * comida_flujo.get("consumido", 1.0):
					continue
				if candidatos and deficit > mejor_deficit:
					mejor_deficit = deficit
					recurso = {"ciencia": "conocimiento", "agricultura": "alimento", "energia": "energia"}.get(categoria)
					if recurso:
						elegido = max(candidatos, key=lambda i, recurso=recurso: (por_trabajador(i, recurso), -cuenta.get(i, 0), i))
					else:
						elegido = min(candidatos, key=lambda i: (cuenta.get(i, 0), i))
		if elegido:
			motor.ordenar({"tipo": "construir", "asentamiento": a.id, "edificio": elegido})


def _expandir(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Funda asentamientos nuevos cuando el de origen tiene gente de sobra."""
	from omnigenesis.nucleo.sistemas import poblacion

	p = motor.partida
	lugares = p.asentamientos_de(jugador.id)
	deseados = max(int(objetivos["asentamientos"]) + 1, 2 + motor.mundo.orden_era(jugador.era))
	if p.turno - int(jugador.banderas.get("bot_fundado", -99)) < 8:
		return
	origen = max(lugares, key=lambda a: (a.cohortes.total(), a.id), default=None)
	if origen is None or origen.cohortes.total() < 160:
		return
	regiones = poblacion.regiones_alcanzables(motor.mundo, jugador, origen.cuerpo)
	bio = p.biosferas.get(origen.cuerpo)
	def riqueza(r: str) -> float:
		h = bio.habitats[r]
		return h.capacidad * 0.2 + h.yacimientos.get("alimento", 0.0) + 2.0 * h.yacimientos.get("madera", 0.0) + h.yacimientos.get("piedra", 0.0) + h.yacimientos.get("mineral", 0.0)

	# Desde la era antigua interesa un puesto minero aunque la región sea pobre: lo abastecen las rutas.
	necesarios = [r for r in ("mineral", "carbon", "petroleo", "uranio", "tierras_raras") if not any(bio.habitats[a.region].yacimientos.get(r, 0.0) > 20 for a in lugares if a.region in bio.habitats)] if bio else []
	mineras = [r for r in regiones if bio and motor.mundo.orden_era(jugador.era) >= 3 and any(bio.habitats[r].yacimientos.get(n, 0.0) > 20 for n in necesarios[:2 if motor.mundo.orden_era(jugador.era) < 5 else 5])]
	# Sin agua ni comida en la región, un asentamiento primitivo no sobrevive.
	regiones = [r for r in regiones if bio and bio.habitats[r].yacimientos.get("agua", 0.0) > 50 and bio.habitats[r].yacimientos.get("alimento", 0.0) > 100]
	regiones.sort(key=lambda r: (-(riqueza(r) if bio else 0), r))
	if mineras:
		mineras.sort(key=lambda r: (-sum(bio.habitats[r].yacimientos.get(n, 0.0) for n in necesarios), r))
		regiones = mineras[:1]
		deseados = len(lugares) + 1
	if len(lugares) >= deseados:
		return
	for region in regiones:
		colonos = max(40.0, min(150.0, origen.cohortes.total() * 0.25))
		ajuar = {r: min(origen.inventario.get(r, 0.0) * 0.4, tope) for r, tope in (("madera", 30.0), ("fibras", 20.0), ("alimento", 60.0), ("herramientas", 5.0), ("piedra", 20.0))}
		ajuar = {r: v for r, v in ajuar.items() if v > 0.5}
		if motor.ordenar({"tipo": "fundar_asentamiento", "origen": origen.id, "region": region, "poblacion": colonos, "inventario": ajuar}).ok:
			jugador.banderas["bot_fundado"] = p.turno
			nuevo = max(p.asentamientos_de(jugador.id), key=lambda x: x.fundado_turno)
			motor.ordenar({"tipo": "crear_ruta", "origen": origen.id, "destino": nuevo.id})
			return


def _gobernar(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Gobierno, leyes, rutas y decisiones."""
	from omnigenesis.nucleo.sistemas import politica

	p = motor.partida
	mundo = motor.mundo
	# Las decisiones pendientes son siempre del jugador: la IA resuelve las suyas en sus propios sistemas.
	for decision, datos_decision in (list(p.decisiones_pendientes.items()) if jugador.es_jugador else []):
		opciones = datos_decision.get("opciones", [])
		if datos_decision.get("tipo") == "derrota" and opciones:
			motor.ordenar({"tipo": "continuar_como", "faccion_nueva": opciones[0]})
		elif opciones:
			motor.ordenar({"tipo": "decidir", "decision": decision, "opcion": opciones[0]})
	if p.turno % 12 == 0:
		actual = mundo.contenido.de("gobiernos").get(jugador.gobierno, {})
		mejores = [g for g in politica.gobiernos_disponibles(mundo, jugador) if g["puede"] and not g["actual"]
			and mundo.orden_era(g["era_minima"]) > mundo.orden_era(actual.get("era_minima", "primitiva"))]
		if mejores and jugador.legitimidad > 0.5 and jugador.estabilidad > 0.55:
			motor.ordenar({"tipo": "adoptar_gobierno", "gobierno": mejores[-1]["id"]})
	if p.turno % 9 == 0 and len(jugador.leyes) < max(int(objetivos["leyes"]), 1 + mundo.orden_era(jugador.era)) and jugador.legitimidad > 0.5:
		leyes = [ley for ley in politica.leyes_disponibles(mundo, jugador) if ley["puede"] and not ley["vigente"]]
		leyes.sort(key=lambda ley: (-sum(ley["apoyos"].get(g, 0.0) * estado.apoyo for g, estado in jugador.grupos.items()), ley["id"]))
		if leyes:
			motor.ordenar({"tipo": "promulgar_ley", "ley": leyes[0]["id"]})
	lugares = p.asentamientos_de(jugador.id)
	propias = [r for r in p.rutas.values() if r.faccion == jugador.id and r.activa]
	capital = p.asentamientos.get(jugador.capital)
	if capital and p.turno % 6 == 0 and len(propias) < max(int(objetivos["rutas"]), len(lugares) - 1):
		unidos = {r.destino for r in propias} | {r.origen for r in propias}
		hecha = False
		for a in lugares:
			if a.id != capital.id and a.id not in unidos and motor.ordenar({"tipo": "crear_ruta", "origen": capital.id, "destino": a.id}).ok:
				hecha = True
				break
		if not hecha:
			pares = {(r.origen, r.destino) for r in propias}
			for a in lugares:
				for b in lugares:
					if a.id != b.id and (a.id, b.id) not in pares and motor.ordenar({"tipo": "crear_ruta", "origen": a.id, "destino": b.id}).ok:
						hecha = True
						break
				if hecha:
					break
	if p.turno % 10 == 1:
		# Gasto público: una parte fija de la producción mientras el tesoro lo aguante.
		pib = float(jugador.banderas.get("pib", 0.0))
		for partida in ("educacion", "salud", "ciencia", "infraestructura", "administracion"):
			valor = min(pib * 0.04, max(0.0, jugador.tesoro) / 60.0)
			motor.ordenar({"tipo": "fijar_gasto", "partida": partida, "valor": round(valor, 2)})
	if jugador.deuda > 0 and jugador.tesoro > jugador.deuda * 2:
		motor.ordenar({"tipo": "devolver_deuda", "cantidad": jugador.deuda})


def _espacio(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Diseña naves con las plantillas, las construye y lanza las misiones que pide la era."""
	from omnigenesis.nucleo.sistemas import ingenieria, misiones

	p = motor.partida
	mundo = motor.mundo
	if mundo.orden_era(jugador.era) < mundo.orden_era("contemporanea") or p.turno % 4:
		return
	tipos = objetivos.get("misiones") or []
	proposito_de = {"lanzamiento_satelite": "satelite", "sonda": "sonda", "abastecimiento": "transporte", "transporte": "transporte", "estacion": "estacion",
		"colonizacion": "colonizadora", "expedicion_interestelar": "exploracion", "nave_generacional": "generacional", "exploracion": "exploracion"}
	lugares = p.asentamientos_de(jugador.id)
	astilleros = [a for a in lugares if ingenieria.capacidad_astillero(mundo, a) > 0]
	if not astilleros:
		return
	base = max(astilleros, key=lambda a: (ingenieria.capacidad_astillero(mundo, a), a.id))
	definiciones = mundo.contenido.de("edificios")
	existencias: dict[str, float] = {}
	con_fuente: set[str] = set()
	for x in lugares:
		for recurso, cantidad in x.inventario.items():
			existencias[recurso] = existencias.get(recurso, 0.0) + cantidad
		for identificador, edificado in x.edificios.items():
			if edificado.rendimiento > 0.05 or edificado.causa in ("sin_demanda", "trabajadores", ""):
				con_fuente.update(definiciones.get(identificador, {}).get("salidas", {}))

	# Lo que aún no se produce pero se podría producir en la base (hay yacimiento, técnica y materias primas) no es un
	# callejón sin salida: basta encargar la fábrica. Lo que ni eso, sí: un diseño que lo pida no se construirá nunca.
	procurable: set[str] = set()
	for ficha in _disponibles(mundo, base.id):
		if ficha.get("puede") and all(base.inventario.get(r, 0.0) > 1.0 for r in ficha.get("entradas", {})):
			procurable.update(ficha.get("salidas", {}))

	def sin_fuente(recurso: str) -> bool:
		return existencias.get(recurso, 0.0) < 1.0 and recurso not in con_fuente and recurso not in procurable

	# Un pedido del astillero parado por un material: se busca quien lo produzca; si pasa el tiempo y sigue igual,
	# se retira ese diseño (lo que cancela el pedido sin empezar) para que se elija otro que sí se pueda construir.
	nombres_recursos = {str(r.get("nombre", i)): i for i, r in mundo.contenido.de("recursos").items()}
	for pedido in list(p.astilleros.get(base.id, [])):
		if not pedido.get("parada_por") or float(pedido.get("progreso", 0.0)) > 0.0:
			jugador.banderas.pop(f"bot_astillero:{pedido.get('id')}", None)
			continue
		desde = int(jugador.banderas.setdefault(f"bot_astillero:{pedido.get('id')}", p.turno))
		for trozo in str(pedido["parada_por"]).split(", "):
			recurso = nombres_recursos.get(trozo.rsplit(" ", 1)[0])
			if recurso:
				_procurar(motor, base, recurso, 2)
		if p.turno - desde >= 60 and motor.ordenar({"tipo": "retirar_diseno", "diseno": pedido.get("diseno")}).ok:
			jugador.banderas.pop(f"bot_astillero:{pedido.get('id')}", None)
	hechas = sum(1 for m in p.misiones.values() if m.faccion == jugador.id and m.estado == "completada" and m.tipo in tipos)
	en_curso = [m for m in p.misiones.values() if m.faccion == jugador.id and m.estado not in ("completada", "fracasada")]
	deseos: list[str] = []
	if tipos and hechas < int(objetivos.get("n_misiones", 1)) + 1:
		deseos.append(tipos[0])
	if objetivos.get("fuera"):
		deseos.append("estacion" if objetivos["fuera"].get("ambito") == "orbita" else "colonizacion")
	if objetivos.get("sistemas"):
		deseos.append("colonizacion")
	if (objetivos.get("fuera") or {}).get("ambito") == "cuerpo" and "estacion" not in deseos and sum(1 for a in lugares if a.tipo in ("estacion", "habitat_orbital")) < 5:
		# Si los mundos vecinos no dan para colonias, los hábitats en órbita son el otro camino a las estrellas: se llevan los dos.
		deseos.append("estacion")
	for tipo in deseos:
		proposito = proposito_de.get(tipo, "sonda")
		diseno = next((d for d in sorted(p.disenos.values(), key=lambda d: d.id) if d.faccion == jugador.id and d.proposito == proposito and d.valido and not d.retirado), None)
		if diseno is not None and proposito == "colonizadora" and objetivos.get("sistemas") and float(diseno.cifras.get("alcance_ambito", 0.0)) < 3.0 and not any(n.diseno == diseno.id and n.mision for n in p.naves.values()):
			# Para llegar a otras estrellas no sirve una nave de cabotaje: se retira y se diseña una interestelar.
			if any(float((pl.get("cifras") or {}).get("alcance_ambito", 0.0)) >= 3.0 for pl in ingenieria.plantillas(mundo, jugador, proposito)):
				motor.ordenar({"tipo": "retirar_diseno", "diseno": diseno.id})
				diseno = None
		if diseno is not None and float(diseno.cifras.get("personas", 0.0)) > 0 and float(diseno.cifras.get("autonomia", 9999.0)) < 2 and not any(n.diseno == diseno.id and n.mision for n in p.naves.values()):
			# Un diseño con gente a bordo y sin víveres no llega a ningún sitio: se retira y se hace otro.
			motor.ordenar({"tipo": "retirar_diseno", "diseno": diseno.id})
			diseno = None
		if diseno is None or p.turno % 24 == 0:
			# Se elige la plantilla a la que menos cosas le faltan por tener fuente y, entre esas, la más capaz.
			clave = {"colonizadora": "colonos", "estacion": "habitat", "transporte": "carga"}.get(proposito, "delta_v")
			if objetivos.get("sistemas") and proposito == "colonizadora":
				clave = "crucero_c"  # entre estrellas manda la velocidad: un viaje de un siglo deja la colonia sin relevo
			variantes = [pl for pl in ingenieria.plantillas(mundo, jugador, proposito) if isinstance(pl, dict) and pl.get("componentes")]
			if objetivos.get("sistemas") and proposito == "colonizadora":
				variantes = [pl for pl in variantes if float((pl.get("cifras") or {}).get("alcance_ambito", 0.0)) >= 3.0] or variantes
			if proposito == "colonizadora" and not objetivos.get("sistemas") and variantes:
				# Dentro del sistema, de nada sirven muchas plazas si la nave no llega a los mundos lejanos: solo
				# valen las variantes con casi todo el delta-v que se puede conseguir.
				tope_dv = max(float((pl.get("cifras") or {}).get("delta_v", 0.0)) for pl in variantes)
				variantes = [pl for pl in variantes if float((pl.get("cifras") or {}).get("delta_v", 0.0)) >= 0.7 * tope_dv] or variantes
			variantes.sort(key=lambda pl: (sum(1 for r in (pl.get("coste") or {}) if sin_fuente(r)), -float((pl.get("cifras") or {}).get(clave, 0.0))))
			mejor = variantes[0] if variantes else None
			if diseno is not None and mejor is not None:
				faltan_actual = sum(1 for r in (diseno.coste if isinstance(diseno.coste, dict) else {}) if sin_fuente(r))
				faltan_mejor = sum(1 for r in (mejor.get("coste") or {}) if sin_fuente(r))
				mucho_mejor = float((mejor.get("cifras") or {}).get(clave, 0.0)) >= 2.0 * max(0.001 if clave == "crucero_c" else 1.0, float(diseno.cifras.get(clave, 0.0))) and faltan_mejor <= faltan_actual
				if (faltan_mejor < faltan_actual or (mucho_mejor and proposito in ("colonizadora", "estacion", "transporte"))) and not any(n.diseno == diseno.id and n.mision for n in p.naves.values()):
					for pedido in list(p.astilleros.get(base.id, [])):
						if pedido.get("diseno") == diseno.id and pedido.get("progreso", 0.0) <= 0.0:
							p.astilleros[base.id].remove(pedido)
					motor.ordenar({"tipo": "retirar_diseno", "diseno": diseno.id})
					diseno = None
			if diseno is None:
				if mejor is not None:
					motor.ordenar({"tipo": "crear_diseno", "nombre": f"{proposito} {p.turno}", "componentes": mejor["componentes"], "proposito": proposito})
				continue
		libres = [n for n in sorted(p.naves.values(), key=lambda n: n.id) if n.faccion == jugador.id and n.diseno == diseno.id and not n.mision and n.cantidad > 0 and n.lugar in p.asentamientos and p.asentamientos[n.lugar].faccion == jugador.id]
		# Las naves que se quedaron en una colonia vuelven a la base: allí están los colonos y los víveres.
		for nave_lejos in [n for n in libres if n.lugar != base.id]:
			if p.turno - int(jugador.banderas.get(f"bot_vuelta:{nave_lejos.id}", -99)) >= 12:
				jugador.banderas[f"bot_vuelta:{nave_lejos.id}"] = p.turno
				vuelve = motor.ordenar({"tipo": "lanzar_mision", "mision": "transporte", "naves": [nave_lejos.id], "origen": nave_lejos.lugar, "destino": base.id, "datos": {}})
				if not vuelve.ok and proposito == "colonizadora":
					# Si la colonia no puede repostarla, la nave se queda: se desguaza allí y sus materiales levantan la colonia.
					motor.ordenar({"tipo": "desguazar_nave", "nave": nave_lejos.id})
		libres = [n for n in libres if n.lugar == base.id and not n.mision]
		if not libres:
			# Antes de construir otra, vale una nave libre de un diseño anterior del mismo propósito que llegue igual de lejos.
			pide_alcance = 3.0 if (objetivos.get("sistemas") and proposito == "colonizadora") else 0.0
			libres = [n for n in sorted(p.naves.values(), key=lambda n: n.id) if n.faccion == jugador.id and not n.mision and n.cantidad > 0 and n.lugar == base.id
				and n.diseno in p.disenos and p.disenos[n.diseno].proposito == proposito and p.disenos[n.diseno].valido and float(p.disenos[n.diseno].cifras.get("alcance_ambito", 0.0)) >= pide_alcance]
			if libres:
				diseno = p.disenos[libres[0].diseno]
		if not libres:
			if len(ingenieria.cola_astillero(mundo, base.id)) < 1:
				motor.ordenar({"tipo": "construir_nave", "diseno": diseno.id, "asentamiento": base.id, "cantidad": 1})
			continue
		if len(en_curso) >= (6 if objetivos.get("sistemas") else 3):
			continue
		nave = libres[0]
		origen = nave.lugar if nave.lugar in p.asentamientos else base.id
		if tipo == "colonizacion":
			_colonizar(motor, jugador, nave, origen, objetivos)
			continue
		destinos = [d for d in misiones.destinos_alcanzables(mundo, jugador, nave.id, tipo) if isinstance(d, dict) and d.get("viable")]
		destinos.sort(key=lambda d: (d.get("turnos", 0), d.get("distancia", 0.0), d["id"]))
		candidatos = [d["id"] for d in destinos[:5]] + [base.cuerpo] + [a.id for a in lugares if a.id != origen]
		for identificador in candidatos:
			datos_mision: dict[str, Any] = {}
			if tipo == "estacion":
				datos_mision = {"colonos": max(4, int(diseno.cifras.get("habitat", 8.0) * 0.8))}
				bodega = float(diseno.cifras.get("carga", 0.0))
				if bodega > 2.0:
					datos_mision["carga"] = {r: min(bodega / 2.0, p.asentamientos[origen].inventario.get(r, 0.0) * 0.1) for r in ("alimento", "agua") if origen in p.asentamientos}
			elif tipo in ("abastecimiento", "transporte") and identificador in p.asentamientos and origen in p.asentamientos:
				# Lleva lo que al destino le falta y al origen le sobra, hasta llenar la bodega.
				bodega = float(diseno.cifras.get("carga", 0.0))
				destino_a = p.asentamientos[identificador]
				carga: dict[str, float] = {}
				for recurso in ("alimento", "agua", "componentes", "materiales", "medicinas", "combustible"):
					disponible = p.asentamientos[origen].inventario.get(recurso, 0.0) * 0.2
					if bodega > 1.0 and disponible > 1.0 and destino_a.inventario.get(recurso, 0.0) < 400.0:
						cantidad = min(bodega, disponible)
						carga[recurso] = cantidad
						bodega -= cantidad
				datos_mision = {"carga": carga}
			if motor.ordenar({"tipo": "lanzar_mision", "mision": tipo, "naves": [nave.id], "origen": origen, "destino": identificador, "datos": datos_mision}).ok:
				break


def _colonizar(motor: Motor, jugador: E.Faccion, nave: E.Nave, origen: str, objetivos: dict[str, Any]) -> None:
	"""Refuerza las colonias pequeñas y, si no hay ninguna que lo pida, funda otra en el mejor destino conocido."""
	from omnigenesis.nucleo.sistemas import colonizacion

	p = motor.partida
	diseno = p.disenos.get(nave.diseno)
	plazas = float(diseno.cifras.get("colonos", 20.0)) if diseno else 20.0
	base = p.asentamientos.get(origen)
	colonos = max(1.0, min(plazas, (base.cohortes.total() if base else 0.0) * 0.02))
	# Víveres y piezas para los primeros turnos, repartidos en la bodega (la misma carga que aconseja la pantalla).
	carga = colonizacion.carga_recomendada(motor.mundo, [nave.id], origen)
	propias = p.asentamientos_de(jugador.id)
	fuera = [a for a in propias if a.cuerpo != comun.cuerpo_natal_de(motor.mundo, jugador) and a.tipo not in ("estacion", "habitat_orbital")]
	minimo = max(float((objetivos.get("fuera") or {}).get("poblacion", 0) or 200), float(objetivos.get("sistemas_poblacion", 0) or 0))
	pequenas = sorted((a for a in fuera if a.cohortes.total() < minimo * 1.3), key=lambda a: (a.cohortes.total(), a.id))
	deseadas = max(int((objetivos.get("fuera") or {}).get("valor", 1)), int(objetivos.get("sistemas", 0) or 0)) + 1
	if objetivos.get("sistemas"):
		# Cuando lo que se pide son sistemas estelares, solo cuentan las colonias de otras estrellas: primero se
		# llega a los sistemas que hacen falta y después se refuerza, por sistema, al que menos gente tiene.
		natal = ":".join(comun.cuerpo_natal_de(motor.mundo, jugador).split(":")[:3])
		por_sistema: dict[str, list[Any]] = {}
		for a in fuera:
			clave = ":".join(a.cuerpo.split(":")[:3])
			if clave != natal:
				por_sistema.setdefault(clave, []).append(a)
		flojos = sorted((sum(a.cohortes.total() for a in grupo), clave) for clave, grupo in por_sistema.items() if sum(a.cohortes.total() for a in grupo) < minimo * 1.3)
		pequenas = [max(por_sistema[clave], key=lambda a: (a.cohortes.total(), a.id)) for _gente, clave in flojos]
		deseadas = int(objetivos.get("sistemas", 0) or 0)  # el natal ya cuenta como uno
		fuera_cuenta = len(por_sistema) + 1
	else:
		fuera_cuenta = len(fuera)
	if pequenas and fuera_cuenta >= deseadas:
		destino_colonia = pequenas[0]
		if motor.ordenar({"tipo": "reforzar_colonia", "asentamiento": destino_colonia.id, "naves": [nave.id], "origen": origen, "colonos": colonos, "carga": carga}).ok:
			return
		if _fundar(motor, {"tipo": "fundar_colonia", "naves": [nave.id], "origen": origen, "destino": destino_colonia.id, "colonos": colonos, "carga": carga}).ok:
			return
	candidatos = colonizacion.candidatos_colonizacion(motor.mundo, jugador, 40)
	ocupados = {a.cuerpo for a in propias}
	sistemas = {":".join(c.split(":")[:3]) for c in ocupados}
	quiere_sistemas = bool(objetivos.get("sistemas"))
	for pasada in (0, 1, 2):
		for candidato in candidatos[:40]:
			destino = candidato.get("id") or candidato.get("destino")
			if not destino or destino in ocupados:
				continue
			if quiere_sistemas and pasada < 2 and ":".join(destino.split(":")[:3]) in sistemas:
				continue
			# Primero los mundos donde se puede vivir casi sin ayuda: una colonia lejana no puede depender de envíos.
			if quiere_sistemas and pasada == 0 and float(candidato.get("habitabilidad", 0.0)) < 0.5:
				continue
			if _fundar(motor, {"tipo": "fundar_colonia", "naves": [nave.id], "origen": origen, "destino": destino, "colonos": colonos, "carga": carga}).ok:
				return
	if not quiere_sistemas and len(fuera) < deseadas:
		# Si la nave no alcanza ningún mundo nuevo, otra región libre de un mundo donde ya hay colonia propia
		# también vale: el viaje es el mismo que ya se hizo.
		from omnigenesis.nucleo.sistemas import poblacion
		for colonia in sorted(fuera, key=lambda a: a.id):
			biosfera = p.biosferas.get(colonia.cuerpo)
			libres = [r for r in sorted(biosfera.habitats) if poblacion.region_libre(motor.mundo, r)] if biosfera else []
			libres.sort(key=lambda r: (-biosfera.habitats[r].capacidad * biosfera.habitats[r].estabilidad, r))
			for region in libres[:3]:
				if _fundar(motor, {"tipo": "fundar_colonia", "naves": [nave.id], "origen": origen, "destino": colonia.cuerpo, "region": region, "colonos": colonos, "carga": carga}).ok:
					return
	if pequenas:
		motor.ordenar({"tipo": "reforzar_colonia", "asentamiento": pequenas[0].id, "naves": [nave.id], "origen": origen, "colonos": colonos, "carga": carga})


def _repartir_manos(motor: Motor, asentamiento: E.Asentamiento, definiciones: dict[str, Any]) -> None:
	"""En una colonia pequeña, apaga lo que no es vital cuando no hay gente para todo, y lo enciende al crecer.

	Con más puestos que brazos todo rinde a medias; mejor que coman y tengan luz, y el taller ya abrirá.
	"""
	def vital(identificador: str) -> bool:
		d = definiciones.get(identificador, {})
		return bool(set(d.get("salidas", {})) & {"alimento", "agua", "energia"} or d.get("efectos", {}).get("vivienda") or d.get("efectos", {}).get("capacidad_soporte"))

	def plantilla_de(identificador: str, edificado: E.Edificado) -> float:
		return float(definiciones.get(identificador, {}).get("trabajadores", 0.0) or 0.0) * edificado.cantidad

	brazos = asentamiento.cohortes.adultos
	ocupados = sum(plantilla_de(i, e) for i, e in asentamiento.edificios.items() if e.activo)
	if ocupados > brazos:
		for identificador, edificado in sorted(asentamiento.edificios.items(), key=lambda par: (-plantilla_de(*par), par[0])):
			if ocupados <= brazos:
				break
			if edificado.activo and not vital(identificador) and plantilla_de(identificador, edificado) > 0:
				if motor.ordenar({"tipo": "activar_edificio", "asentamiento": asentamiento.id, "edificio": identificador, "activo": False}).ok:
					ocupados -= plantilla_de(identificador, edificado)
	else:
		for identificador, edificado in sorted(asentamiento.edificios.items(), key=lambda par: (plantilla_de(*par), par[0])):
			if not edificado.activo and ocupados + plantilla_de(identificador, edificado) <= brazos * 0.9:
				if motor.ordenar({"tipo": "activar_edificio", "asentamiento": asentamiento.id, "edificio": identificador, "activo": True}).ok:
					ocupados += plantilla_de(identificador, edificado)


def _necesidades(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Encarga de una vez los edificios que cubren lo que falta a la gente.

	Antes de la era orbital solo lo vital (comida, agua, energía y techo): el reparto por funciones de
	``_construir`` ya atiende lo demás y duplicar pedidos de bienes frena el camino a la era siguiente.
	Desde la orbital, las colonias y las grandes ciudades se planifican enteras.
	"""
	from omnigenesis.nucleo import planificacion

	p = motor.partida
	mundo = motor.mundo
	era = mundo.orden_era(jugador.era)
	if p.turno % 3 or era < mundo.orden_era("industrial"):
		return
	definiciones = mundo.contenido.de("edificios")
	vitales = {"alimento", "agua", "energia"}
	for asentamiento in _de_turno(motor, p.asentamientos_de(jugador.id), 3):
		habitantes = asentamiento.cohortes.total()
		colonia = asentamiento.cuerpo != comun.cuerpo_natal_de(mundo, jugador) and habitantes >= 20 and era >= mundo.orden_era("orbital")
		gran_ciudad = habitantes >= 2000 and era >= mundo.orden_era("interestelar")
		solo_vital = not colonia and not gran_ciudad
		if colonia and habitantes < 5000:
			_repartir_manos(motor, asentamiento, definiciones)
		if solo_vital and habitantes < 300:
			continue
		for orden in planificacion.obras_para_necesidades(mundo, jugador, asentamiento, 12 if gran_ciudad else 3, lambda lugar=asentamiento: _disponibles(mundo, lugar.id)):
			ficha = definiciones.get(orden["edificio"], {})
			if solo_vital and not (set(ficha.get("salidas", {})) & vitales or ficha.get("efectos", {}).get("vivienda")):
				continue
			motor.ordenar({k: v for k, v in orden.items() if k != "motivo"})


def _industria(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Si una tecnología espera capacidad industrial para fabricarse en serie, amplía la industria de la capital."""
	from omnigenesis.nucleo.sistemas import tecnologia

	p = motor.partida
	mundo = motor.mundo
	if p.turno % 6:
		return
	definiciones = mundo.contenido.de("tecnologias")
	pide = max((float(definiciones.get(i, {}).get("industria", 0.0)) for i, t in jugador.tecnologias.items() if t.estado == E.TEC_PROTOTIPO), default=0.0)
	edificios = mundo.contenido.de("edificios")
	if pide <= tecnologia.capacidad_industrial(mundo, jugador):
		return
	# La capital primero y, si hace falta mucho, también las dos ciudades siguientes: una sola cola de obras no basta
	# para la industria que piden las últimas técnicas.
	lugares = sorted(p.asentamientos_de(jugador.id), key=lambda a: (a.id != jugador.capital, -a.cohortes.total(), a.id))[:3]
	for lugar in lugares:
		if lugar.cohortes.total() < 5000 and lugar.id != jugador.capital:
			continue
		if any(edificios.get(o.edificio, {}).get("categoria") == "industria" for o in lugar.obras):
			continue
		fichas = [f for f in _disponibles(mundo, lugar.id) if f.get("puede") and f.get("categoria") == "industria" and not f.get("obsoleto")]
		# El más moderno cuyas materias primas ya llegan.
		fichas = [f for f in fichas if all(lugar.inventario.get(r, 0.0) > 1.0 for r in f.get("entradas", {}))]
		if fichas:
			mejor = max(fichas, key=lambda f: (mundo.orden_era(edificios[f["id"]].get("era_minima", "primitiva")), f["id"]))
			peso = max(1.0, mundo.orden_era(edificios[mejor["id"]].get("era_minima", "primitiva")) - 2.0)
			faltan = int((pide - tecnologia.capacidad_industrial(mundo, jugador)) / peso) + 1
			motor.ordenar({"tipo": "construir", "asentamiento": lugar.id, "edificio": mejor["id"], "cantidad": max(3, min(25, faltan))})


def _modernizar(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Sustituye poco a poco los edificios anticuados por su sucesor, cuando hay materiales y materias primas para él."""
	from omnigenesis.nucleo.sistemas import infraestructura

	p = motor.partida
	mundo = motor.mundo
	if (p.turno + 3) % 8:
		return
	edificios = mundo.contenido.de("edificios")
	for lugar in p.asentamientos_de(jugador.id):
		if len(lugar.obras) >= 3 or any(o.sustituye for o in lugar.obras):
			continue
		for ficha in infraestructura.modernizables(mundo, lugar.id):
			if ficha["libres"] <= 0 or not ficha["puede"]:
				continue
			nuevo = edificios.get(ficha["sucesor"], {})
			lote = min(ficha["libres"], 4)
			if comun.falta_para(lugar.inventario, nuevo.get("coste", {}), lote):
				continue
			# Solo si lo que el edificio moderno consume ya llega aquí: no se cambia una fábrica que trabaja por otra parada.
			if any(lugar.inventario.get(r, 0.0) <= 1.0 for r in nuevo.get("entradas", {})):
				continue
			if motor.ordenar({"tipo": "modernizar_edificio", "asentamiento": lugar.id, "edificio": ficha["id"], "cantidad": lote}).ok:
				break


def _abastecer_proyectos(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Monta la industria que piden las obras colosales y las naves en grada, para que no tarden siglos."""
	import math

	from omnigenesis.nucleo import planificacion
	from omnigenesis.nucleo.sistemas import ingenieria, megaestructuras

	p = motor.partida
	mundo = motor.mundo
	if p.turno % 5 or mundo.orden_era(jugador.era) < mundo.orden_era("interplanetaria"):
		return
	edificios = mundo.contenido.de("edificios")
	pedidos: dict[str, dict[str, float]] = {}
	for proyecto in p.megaproyectos.values():
		if proyecto.faccion == jugador.id and not proyecto.terminado and proyecto.origen_recursos in p.asentamientos:
			estado = megaestructuras.estado_megaproyecto(mundo, proyecto.id)
			for recurso, cantidad in (estado.get("coste_fase") or {}).items():
				falta = float(cantidad) - float((estado.get("pagado") or {}).get(recurso, 0.0))
				if falta > 0:
					pedidos.setdefault(proyecto.origen_recursos, {})[recurso] = pedidos.get(proyecto.origen_recursos, {}).get(recurso, 0.0) + falta / 40.0
	for asentamiento_id, cola in p.astilleros.items():
		lugar = p.asentamientos.get(asentamiento_id)
		if lugar is None or lugar.faccion != jugador.id:
			continue
		for pedido in cola:
			diseno = p.disenos.get(str(pedido.get("diseno", "")))
			if diseno is None:
				continue
			resto = max(0.0, 1.0 - float(pedido.get("progreso", 0.0)))
			for recurso, cantidad in (diseno.coste if isinstance(diseno.coste, dict) else {}).items():
				pedidos.setdefault(asentamiento_id, {})[recurso] = pedidos.get(asentamiento_id, {}).get(recurso, 0.0) + float(cantidad) * resto / 30.0
			# Si la grada es pequeña para la nave, se amplía el astillero.
			masa = float(diseno.cifras.get("masa_total", 0.0)) * resto
			capacidad = ingenieria.capacidad_astillero(mundo, lugar)
			if capacidad > 0 and masa / capacidad > 10 and not any(edificios.get(o.edificio, {}).get("efectos", {}).get("capacidad_astillero") for o in lugar.obras):
				gradas = [f for f in _disponibles(mundo, lugar.id) if f.get("puede") and edificios.get(f["id"], {}).get("efectos", {}).get("capacidad_astillero")]
				if gradas:
					mejor = max(gradas, key=lambda f: (float(edificios[f["id"]]["efectos"]["capacidad_astillero"]), f["id"]))
					motor.ordenar({"tipo": "construir", "asentamiento": lugar.id, "edificio": mejor["id"], "cantidad": 4})
	for asentamiento_id, recursos in pedidos.items():
		lugar = p.asentamientos[asentamiento_id]
		fichas = _disponibles(mundo, lugar.id)
		en_cola: set[str] = set()
		for obra in lugar.obras:
			en_cola.update(edificios.get(obra.edificio, {}).get("salidas", {}))
		for recurso, por_turno in sorted(recursos.items()):
			flujo = lugar.flujos.get(recurso, {})
			llega = flujo.get("producido", 0.0) + flujo.get("importado", 0.0)
			if recurso in en_cola or llega >= por_turno or lugar.inventario.get(recurso, 0.0) > por_turno * 40:
				continue
			ficha = planificacion._mejor_edificio(lugar, fichas, recurso)
			if ficha is None:
				continue
			salida = float(ficha["salidas"].get(recurso, 0.0))
			cuantos = math.ceil((por_turno - llega) / salida) if salida > 0 else 3
			motor.ordenar({"tipo": "construir", "asentamiento": lugar.id, "edificio": ficha["id"], "cantidad": max(1, min(25, cuantos))})
			en_cola.update(ficha["salidas"])


def _explorar_cielo(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Apunta los observatorios al sistema cercano peor conocido, para poder evaluar sus mundos como destino."""
	from omnigenesis.nucleo import universo

	p = motor.partida
	mundo = motor.mundo
	if mundo.orden_era(jugador.era) < mundo.orden_era("interplanetaria") or jugador.banderas.get("observar"):
		return
	natal = p.sistema_natal
	conocidos = [k for k in jugador.conocido if k.startswith("sis:") and k != natal]
	conocidos.sort(key=lambda k: (universo.distancia(p, natal, k), k))
	for sistema_id in conocidos[:10]:
		cuerpos = universo.sistema(p.semilla, sistema_id).get("cuerpos", [])
		if jugador.conocido.get(sistema_id, 0) < 2 or any(jugador.conocido.get(c, 0) < 2 for c in cuerpos):
			motor.ordenar({"tipo": "observar", "objetivo": sistema_id})
			return


def _rutas_espaciales(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Une cada colonia de fuera con la capital por una ruta de abastecimiento, y devuelve a casa las naves ociosas."""
	p = motor.partida
	if p.turno % 6 or motor.mundo.orden_era(jugador.era) < motor.mundo.orden_era("orbital"):
		return
	capital = p.asentamientos.get(jugador.capital)
	if capital is None:
		return

	lejanas = [a for a in p.asentamientos_de(jugador.id) if ":".join(a.cuerpo.split(":")[:3]) != ":".join(capital.cuerpo.split(":")[:3])]
	if lejanas or objetivos.get("sistemas"):
		# Las rutas entre estrellas salen de una baliza, y la baliza gasta antimateria: se montan las dos cosas en la capital.
		fichas = {f["id"]: f for f in _disponibles(motor.mundo, capital.id)}
		en_obra = {o.edificio for o in capital.obras}
		for edificio, cuantos in (("fabrica_antimateria", 1), ("baliza_interestelar", 1 + len(lejanas) // 3)):
			tiene = capital.edificios[edificio].cantidad if edificio in capital.edificios else 0
			if tiene < cuantos and edificio not in en_obra and fichas.get(edificio, {}).get("puede"):
				motor.ordenar({"tipo": "construir", "asentamiento": capital.id, "edificio": edificio, "cantidad": 1})
	for colonia in p.asentamientos_de(jugador.id):
		if colonia.cuerpo == capital.cuerpo and colonia.tipo not in ("estacion", "habitat_orbital"):
			continue
		if colonia.id == capital.id:
			continue
		unida = any(r.faccion == jugador.id and not r.interrumpida_por and r.activa and colonia.id in (r.origen, r.destino) for r in p.rutas.values())
		if not unida:
			motor.ordenar({"tipo": "crear_ruta", "origen": capital.id, "destino": colonia.id})


def _dominios(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Eras tardías: agrupa colonias lejanas en dominios, envía la expedición intergaláctica y elige un camino de ascensión."""
	from omnigenesis.nucleo import universo
	from omnigenesis.nucleo.sistemas import dominios

	p = motor.partida
	mundo = motor.mundo
	if p.turno % 10 or mundo.orden_era(jugador.era) < mundo.orden_era("galactica"):
		return
	if mundo.orden_era(jugador.era) >= mundo.orden_era("intergalactica"):
		if not jugador.ascension and mundo.orden_era(jugador.era) >= mundo.orden_era("trascendencia"):
			# Cada pueblo tiende a un camino según su carácter; si tarda demasiado en estar a su alcance, toma otro.
			preferido = camino_preferido(mundo, jugador)
			desde = int(jugador.banderas.setdefault("piloto_trascendencia_desde", p.turno))
			caminos = sorted(dominios.caminos_ascension(mundo, jugador), key=lambda c: (c["id"] != preferido, c["id"]))
			for camino in caminos:
				if camino["id"] != preferido and p.turno - desde < 120:
					continue
				if camino.get("disponible") and motor.ordenar({"tipo": "elegir_ascension", "camino": camino["id"]}).ok:
					break
		propios = [d for d in p.dominios.values() if d.faccion == jugador.id and not d.independiente and d.galaxia != universo.id_galaxia_de(p.sistema_natal)]
		en_camino = any(m.faccion == jugador.id and m.tipo == "expedicion_intergalactica" and m.estado not in ("completada", "fracasada") for m in p.misiones.values())
		if len(propios) < max(1, int(objetivos.get("dominios", 0))) and not en_camino:
			galaxias = sorted((g for g in universo.galaxias(p.semilla) if g["id"] != universo.id_galaxia_de(p.sistema_natal) and jugador.conocido.get(g["id"], 0) >= 1), key=lambda g: (universo.distancia(p, universo.id_galaxia_de(p.sistema_natal), g["id"]), g["id"]))
			naves = [n for n in sorted(p.naves.values(), key=lambda n: n.id) if n.faccion == jugador.id and not n.mision and n.cantidad > 0 and float(p.disenos[n.diseno].cifras.get("intergalactico", 0.0)) > 0 and n.lugar in p.asentamientos]
			if naves and galaxias:
				nave = naves[0]
				plazas = float(p.disenos[nave.diseno].cifras.get("colonos", 0.0)) or 100.0
				resultado = motor.ordenar({"tipo": "enviar_expedicion_intergalactica", "naves": [nave.id], "origen": nave.lugar, "galaxia": galaxias[0]["id"], "colonos": plazas, "carga": {}})
				jugador.banderas["bot_expedicion"] = resultado.mensaje if not resultado.ok else "enviada"
			elif not naves:
				# Hace falta una nave capaz de cruzar entre galaxias: se diseña con la mejor plantilla que lo permita y se construye.
				from omnigenesis.nucleo.sistemas import ingenieria
				jugador.banderas["bot_expedicion"] = "sin nave intergaláctica"
				diseno = next((d for d in sorted(p.disenos.values(), key=lambda d: d.id) if d.faccion == jugador.id and d.valido and not d.retirado and float(d.cifras.get("intergalactico", 0.0)) > 0), None)
				if diseno is None:
					for proposito in ("generacional", "colonizadora", "exploracion"):
						aptas = [pl for pl in ingenieria.plantillas(mundo, jugador, proposito) if float((pl.get("cifras") or {}).get("intergalactico", 0.0)) > 0 and pl.get("componentes")]
						if aptas:
							mejor = max(aptas, key=lambda pl: float(pl["cifras"].get("colonos", 0.0)))
							motor.ordenar({"tipo": "crear_diseno", "nombre": f"arca {p.turno}", "componentes": mejor["componentes"], "proposito": proposito})
							break
				else:
					astilleros = [a for a in p.asentamientos_de(jugador.id) if ingenieria.capacidad_astillero(mundo, a) > 0]
					if astilleros:
						base = max(astilleros, key=lambda a: (ingenieria.capacidad_astillero(mundo, a), a.id))
						if not ingenieria.cola_astillero(mundo, base.id):
							motor.ordenar({"tipo": "construir_nave", "diseno": diseno.id, "asentamiento": base.id, "cantidad": 1})


def _megas(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Empieza megaproyectos cuando la era los pide, prefiriendo las obras que cuentan para la era siguiente."""
	from omnigenesis.nucleo.sistemas import megaestructuras

	p = motor.partida
	mundo = motor.mundo
	if p.turno % 10 or mundo.orden_era(jugador.era) < mundo.orden_era("interplanetaria"):
		return
	propios = [m for m in p.megaproyectos.values() if m.faccion == jugador.id]
	tipos = set(objetivos.get("megas_tipos") or [])
	validos = [m for m in propios if not tipos or m.tipo in tipos]
	if len([m for m in propios if not m.terminado]) >= 1 or len(validos) >= int(objetivos.get("megas", 1)) + 1:
		return
	capital = p.asentamientos.get(jugador.capital)
	tengo = {m.tipo for m in propios}
	opciones = [o for o in megaestructuras.megaproyectos_disponibles(mundo, jugador) if o.get("disponible") and o["id"] not in tengo]
	opciones.sort(key=lambda o: (0 if o["id"] in tipos else 1, mundo.orden_era(o["era_minima"]), o["id"]))
	for opcion in opciones:
		if capital and motor.ordenar({"tipo": "iniciar_megaproyecto", "megaestructura": opcion["id"], "asentamiento": capital.id}).ok:
			break


def _fundar(motor: Motor, orden: dict[str, Any]) -> Resultado:
	"""Da la orden de fundar una colonia y, si falla por falta de pertrechos en el origen, encarga quien los fabrique.

	Sin esto una civilización sin refinerías se queda mirando su nave colonizadora para siempre:
	la misión pide combustible (o víveres) que nadie produce en el puerto de salida.
	"""
	resultado = motor.ordenar(orden)
	p = motor.partida
	origen = p.asentamientos.get(str(orden.get("origen", "")))
	coste = (resultado.datos or {}).get("coste") if not resultado.ok else None
	if origen is None or not coste or p.turno % 4:
		return resultado
	definiciones = motor.mundo.contenido.de("edificios")
	en_cola = {recurso for obra in origen.obras for recurso in definiciones.get(obra.edificio, {}).get("salidas", {})}
	pedido = dict(coste)
	for recurso, cantidad in (orden.get("carga") or {}).items():
		pedido[recurso] = pedido.get(recurso, 0.0) + float(cantidad)
	faltan = [r for r, c in sorted(pedido.items()) if origen.inventario.get(r, 0.0) < float(c) and r not in en_cola]
	if not faltan:
		return resultado
	for recurso in faltan[:2]:
		_procurar(motor, origen, recurso)
	return resultado


def _procurar(motor: Motor, lugar: E.Asentamiento, recurso: str, cantidad: int = 4) -> bool:
	"""Encarga en un asentamiento quien fabrique o extraiga un recurso que falta, y lo pone el primero de la cola."""
	from omnigenesis.nucleo import planificacion

	definiciones = motor.mundo.contenido.de("edificios")
	if any(recurso in definiciones.get(obra.edificio, {}).get("salidas", {}) for obra in lugar.obras):
		return False
	# Solo sirve una fábrica cuyas materias primas ya llegan y que no viva de un yacimiento agotado.
	parados = {i for i, e in lugar.edificios.items() if e.cantidad > 0 and e.rendimiento < 0.5 and e.causa.startswith(("entradas:", "yacimiento:"))}
	validas = [f for f in _disponibles(motor.mundo, lugar.id) if recurso not in f.get("coste", {}) and f["id"] not in parados and all(lugar.inventario.get(r, 0.0) > 1.0 for r in f.get("entradas", {}))]
	ficha = planificacion._mejor_edificio(lugar, validas, recurso)
	if ficha is None or not motor.ordenar({"tipo": "construir", "asentamiento": lugar.id, "edificio": ficha["id"], "cantidad": cantidad}).ok:
		return False
	nueva = next((o for o in reversed(lugar.obras) if o.edificio == ficha["id"]), None)
	if nueva is not None:
		motor.ordenar({"tipo": "priorizar_obra", "asentamiento": lugar.id, "obra": nueva.id, "posicion": 0})
	return True


def _desbloquear(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Rompe los atascos: obras paradas por un material que nadie fabrica, y ciudades sin energía.

	Es el error más caro de una civilización industrial: todo lo nuevo pide maquinaria (o
	electrónica, o componentes) y nadie ha levantado la fábrica que la hace. Aquí se busca qué
	material tiene paradas las obras, se encarga su fábrica en el propio asentamiento (o el paso
	anterior de la cadena si a la fábrica le faltaría materia prima) y se pone la primera de la cola.
	"""
	from omnigenesis.nucleo import planificacion

	p = motor.partida
	if p.turno % 3 != 1:
		return
	propios = p.asentamientos_de(jugador.id)
	definiciones = motor.mundo.contenido.de("edificios")
	producido: dict[str, float] = {}
	for asentamiento in propios:
		for recurso, flujo in asentamiento.flujos.items():
			producido[recurso] = producido.get(recurso, 0.0) + flujo.get("producido", 0.0)
	for asentamiento in _de_turno(motor, propios, 3):
		if asentamiento.cohortes.total() < 150:
			continue
		en_cola = {recurso for obra in asentamiento.obras for recurso in definiciones.get(obra.edificio, {}).get("salidas", {})}
		faltan: list[str] = []
		for obra in asentamiento.obras:
			if obra.parada_por.startswith("materiales:"):
				for recurso in obra.parada_por.split(":", 1)[1].split(","):
					# Falta de verdad si no queda nada en el almacén: o nadie lo fabrica o se fabrica menos de lo que se gasta.
					if recurso and recurso not in faltan and asentamiento.inventario.get(recurso, 0.0) < 1.0 and recurso not in en_cola:
						faltan.append(recurso)
		# Lo mismo con las fábricas paradas por falta de una entrada: si son varias, esa entrada es un cuello de botella.
		paradas_por: dict[str, int] = {}
		for edificado in asentamiento.edificios.values():
			if edificado.cantidad > 0 and edificado.rendimiento < 0.5 and edificado.causa.startswith("entradas:"):
				recurso = edificado.causa.split(":", 1)[1]
				paradas_por[recurso] = paradas_por.get(recurso, 0) + edificado.cantidad
		for recurso, cuantas in sorted(paradas_por.items(), key=lambda par: (-par[1], par[0])):
			if cuantas >= 3 and recurso not in faltan and recurso not in en_cola and asentamiento.inventario.get(recurso, 0.0) < 1.0:
				faltan.append(recurso)
		sin_energia = asentamiento.energia_pedida > 20 and asentamiento.energia_generada < asentamiento.energia_pedida * 0.85 and "energia" not in en_cola
		if not faltan and not sin_energia:
			continue
		fichas = _disponibles(motor.mundo, asentamiento.id)
		pedidos: list[tuple[dict[str, Any], int]] = []
		for recurso in faltan[:3]:
			# No sirve una fábrica que para construirse pida justo lo que falta.
			validas = [f for f in fichas if not any(r in faltan for r in f.get("coste", {}))]
			ficha = planificacion._mejor_edificio(asentamiento, validas, recurso)
			if ficha is not None:
				pedidos.append((ficha, 1))
		if sin_energia:
			validas = [f for f in fichas if not any(r in faltan for r in f.get("coste", {}))]
			ficha = planificacion._mejor_edificio(asentamiento, validas, "energia")
			if ficha is not None:
				falta = asentamiento.energia_pedida * 1.1 - asentamiento.energia_generada
				pedidos.append((ficha, max(1, min(6, int(falta // max(1.0, float(ficha["salidas"].get("energia", 1.0))) + 1)))))
		for ficha, cantidad in pedidos:
			orden = {"tipo": "construir", "asentamiento": asentamiento.id, "edificio": ficha["id"], "cantidad": cantidad}
			resultado = motor.ordenar(orden)
			if not resultado.ok and asentamiento.obras:
				# Cola llena de obras atascadas: se retira la última parada para hacer sitio a lo que las desatasca.
				paradas = [o for o in asentamiento.obras if o.parada_por.startswith("materiales:")]
				if paradas:
					motor.ordenar({"tipo": "cancelar_obra", "asentamiento": asentamiento.id, "obra": paradas[-1].id})
					resultado = motor.ordenar(orden)
			if resultado.ok:
				nueva = next((o for o in reversed(asentamiento.obras) if o.edificio == ficha["id"]), None)
				if nueva is not None:
					motor.ordenar({"tipo": "priorizar_obra", "asentamiento": asentamiento.id, "obra": nueva.id, "posicion": 0})


def _comerciar(motor: Motor, jugador: E.Faccion, objetivos: dict[str, Any]) -> None:
	"""Tratados de comercio con los pueblos conocidos y una ruta hacia cada socio.

	Ninguna región tiene de todo: lo que falta en casa (piedra, mineral, petróleo...) llega por las
	rutas con los vecinos. Sin esto, un pueblo que nace sobre una región pobre se queda atrás para siempre.
	"""
	from omnigenesis.nucleo import comun

	p = motor.partida
	if p.turno % 10 != 3:
		return
	capital = comun.capital_de(motor.mundo, jugador)
	if capital is None:
		return
	for otra_id, relacion in sorted(jugador.relaciones.items()):
		otra = p.facciones.get(otra_id)
		if otra is None or not otra.viva or not relacion.contacto or relacion.en_guerra:
			continue
		tratado = comun.tratado_vigente(motor.mundo, jugador.id, otra_id, "comercio")
		if tratado is None:
			if p.turno - relacion.ultimo_trato_turno >= 20:
				motor.ordenar({"tipo": "proponer", "para": otra_id, "tratado": "comercio", "ofrece": {}, "pide": {}})
			continue
		destino = p.asentamientos.get(otra.capital)
		if destino is None or destino.abandonado:
			continue
		unidos = any(r.activa and {r.origen, r.destino} & {a.id for a in p.asentamientos_de(jugador.id)} and {r.origen, r.destino} & {a.id for a in p.asentamientos_de(otra_id)} for r in p.rutas.values())
		if not unidos:
			motor.ordenar({"tipo": "crear_ruta", "origen": capital.id, "destino": destino.id, "tratado": tratado.id})


CAMINO_POR_PERFIL = {
	"cientifico": "mentes_digitales", "tecnocrata": "integracion_ciborg", "expansionista": "expansion", "militarista": "civilizacion_maquinas",
	"ecologista": "continuidad_biologica", "espiritual": "arquitectos_del_cosmos", "diplomatico": "continuidad_biologica", "comerciante": "integracion_ciborg",
	"aislacionista": "mentes_digitales", "oportunista": "expansion",
}


def camino_preferido(mundo: Mundo, faccion: E.Faccion) -> str:
	"""Camino de trascendencia al que tiende una facción: por su perfil o, si no tiene, uno fijo según la semilla."""
	from .azar import derivar
	from .sistemas import dominios
	preferido = CAMINO_POR_PERFIL.get(faccion.perfil_ia, "")
	if preferido in dominios.CAMINOS:
		return preferido
	return derivar(mundo.partida.semilla, "camino_de_ascension", faccion.id).elegir(sorted(dominios.CAMINOS))


def _defender(motor: Mando, jugador: E.Faccion) -> None:
	"""Mantiene una defensa proporcionada a la amenaza: recluta en la capital y la fortifica si alguien la ronda.

	Un gobernante pacífico también se defiende: no ataca a nadie, pero no deja la capital abierta.
	"""
	from .sistemas import conflictos
	p = motor.partida
	propios = p.asentamientos_de(jugador.id)
	capital = comun.capital_de(motor.mundo, jugador) if propios else None
	if capital is None:
		return
	relaciones = [r for i, r in jugador.relaciones.items() if r.contacto and i in p.facciones and p.facciones[i].viva]
	if not relaciones:
		return
	amenaza = max((r.amenaza for r in relaciones), default=0.0)
	en_guerra = any(r.en_guerra for r in relaciones)
	adultos = sum(a.cohortes.adultos for a in propios)
	ejercitos = conflictos.ejercitos_de(motor.mundo, jugador.id)
	en_armas = sum(conflictos.personal_de(motor.mundo, e.unidades) for e in ejercitos)
	objetivo = adultos * 0.04 * (1.0 + 2.0 * amenaza + (1.0 if en_guerra else 0.0))
	if en_armas < objetivo:
		for ficha in conflictos.unidades_disponibles(motor.mundo, jugador)[:6]:
			personal = max(1.0, float(ficha.get("personal", 1.0)))
			cantidad = math.floor(min(10.0, (objetivo - en_armas) / personal))
			coste = {r: float(c) for r, c in ficha.get("coste", {}).items()}
			while cantidad >= 1 and comun.falta_para(capital.inventario, coste, cantidad):
				cantidad = math.floor(cantidad / 2)
			if cantidad >= 1:
				destino = next((e.id for e in ejercitos if e.lugar == capital.id and e.turnos_marcha == 0 and e.postura == "defender"), "")
				motor.ordenar({"tipo": "reclutar", "asentamiento": capital.id, "unidad": ficha["id"], "cantidad": cantidad, "ejercito": destino})
				break
	if amenaza > 0.4 and capital.fortificacion < 0.6 and not comun.falta_para(capital.inventario, conflictos.coste_fortificar(motor.mundo, jugador)):
		motor.ordenar({"tipo": "fortificar", "asentamiento": capital.id})


def gobernar(motor: Mando, pacifica: bool = True) -> None:
	"""Un turno de órdenes de un gobernante razonable en la fase social."""
	global _FICHAS
	jugador = motor.faccion
	if jugador is None or not jugador.viva:
		return
	_FICHAS = {}
	try:
		_pasada(motor, pacifica)
	finally:
		_FICHAS = None


def _pasada(motor: Mando, pacifica: bool) -> None:
	"""Los pasos de un turno de gobierno, en orden."""
	p = motor.partida
	jugador = motor.faccion
	objetivos = _objetivos_de_era(motor, jugador)
	_gobernar(motor, jugador, objetivos)
	_investigar(motor, jugador, objetivos)
	_expandir(motor, jugador, objetivos)
	if p.turno % 2 == 0:
		_construir(motor, jugador, objetivos)
	for paso in (_comerciar, _desbloquear, _necesidades, _industria, _abastecer_proyectos, _explorar_cielo, _espacio, _rutas_espaciales, _megas, _dominios, _modernizar):
		try:
			paso(motor, jugador, objetivos)
		except Exception:
			log.exception("Fallo del jugador automático en %s", paso.__name__)
	if jugador.es_jugador and p.turno % 3 == 0:
		try:
			_defender(motor, jugador)
		except Exception:
			log.exception("Fallo del jugador automático en _defender")
	if jugador.es_jugador:
		# Una paz que le ofrecen la acepta: quien gobierna con cabeza no alarga una guerra que no empezó.
		for propuesta in list(p.propuestas.values()):
			if propuesta.para == jugador.id and propuesta.estado == "pendiente" and propuesta.tipo == "paz":
				motor.ordenar({"tipo": "responder_propuesta", "propuesta": propuesta.id, "respuesta": "aceptar"})
	if p.turno % 5 == 0:
		from .sistemas import conflictos
		for otra, relacion in list(jugador.relaciones.items()):
			if not relacion.en_guerra:
				continue
			guerra = conflictos.conflicto_entre(motor.mundo, jugador.id, otra)
			perdidos = sorted(lugar for lugar, original in (guerra.ocupados.items() if guerra else ()) if original == jugador.id and lugar in p.asentamientos and p.asentamientos[lugar].faccion != jugador.id)
			if perdidos and jugador.es_jugador and len(p.asentamientos_de(jugador.id)) >= 1:
				# Va perdiendo: cede lo que ya no tiene a cambio de conservar el resto.
				motor.ordenar({"tipo": "proponer_paz", "a": otra, "ofrece": {"asentamientos": perdidos}, "pide": {}})
			elif pacifica:
				motor.ordenar({"tipo": "proponer_paz", "a": otra, "ofrece": {}, "pide": {}})
