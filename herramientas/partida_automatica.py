"""Juega una partida sin interfaz con un jugador automático competente.

Sirve para detectar colapsos artificiales, errores y ritmos imposibles: crea una partida, da
cada turno las órdenes que daría un jugador razonable (las mismas que tiene la interfaz) y
cuenta en qué turno se alcanza cada era.

Uso: ``python herramientas/partida_automatica.py [turnos] [semilla] [era_inicio] [--guerra] [--callada] [--diag] [--rivales] [--horizontes]``

También se usa como módulo desde las pruebas: ``jugar(motor, turnos)`` devuelve el turno en
que se entró en cada era.
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from omnigenesis.nucleo import creacion, datos, piloto  # noqa: E402
from omnigenesis.nucleo import estado as E  # noqa: E402
from omnigenesis.nucleo.simulacion import Motor  # noqa: E402

PREFERIDOS = ["replicacion", "membrana", "quimiosintesis", "fotosintesis", "heterotrofia", "nucleo", "multicelularidad", "tejidos", "sistema_nervioso",
	"cerebro", "cognicion", "socialidad", "manipulacion", "comunicacion"]

UMBRAL_HAMBRE, UMBRAL_JUSTO = 0.0, 0.0
FUENTES = {"energia_quimica", "energia_luz", "energia_calor", "heterotrofia", "herbivoria", "depredacion", "eficiencia", "aerobio"}


def jugar_biologia(motor: Motor) -> None:
	"""Elige cuna y adopta cada turno el rasgo disponible que más acerca a una especie con mente."""
	from omnigenesis.nucleo.sistemas import biologia

	p = motor.partida
	bio = p.biosfera_natal()
	if "extincion" in p.decisiones_pendientes:
		opciones = p.decisiones_pendientes["extincion"].get("opciones", [])
		if opciones:
			# Se sigue con el pariente más evolucionado y numeroso.
			mejor = max(opciones, key=lambda i: (len(bio.linajes[i].rasgos) if i in bio.linajes else 0, sum(bio.linajes[i].poblacion.values()) if i in bio.linajes else 0.0, i))
			motor.ordenar({"tipo": "continuar_con_descendiente", "linaje": mejor})
		return
	if "cuna" not in p.banderas and not p.linaje_jugador:
		for habitat in sorted(bio.habitats.values(), key=lambda h: (-(h.quimica + h.luz), h.id)):
			for energia in ("quimica", "luz", "calor"):
				if motor.ordenar({"tipo": "elegir_cuna", "habitat": habitat.id, "energia": energia}).ok:
					return
		return
	if not p.linaje_jugador:
		return
	fichas = biologia.rasgos_disponibles(motor.mundo)
	posibles = [r for r in fichas if r.get("disponible") and r["nivel"] < r["nivel_max"]]
	# Cada rasgo cuesta energía. Antes de adoptar nada se mira el balance del linaje donde más vive, como haría
	# cualquiera: si va justo, solo lo que da de comer; si va regular, solo lo que lleva a una mente.
	linaje = bio.linajes.get(p.linaje_jugador)
	if linaje is not None and linaje.poblacion:
		principal = max(linaje.poblacion, key=lambda h: (linaje.poblacion[h], h))
		balance = biologia.explicar_aptitud(motor.mundo, None, principal).get("energia", {}).get("balance", 9.0)
		if balance < UMBRAL_HAMBRE:
			posibles = [r for r in posibles if set(r.get("efectos", {})) & FUENTES]
		elif balance < UMBRAL_JUSTO:
			posibles = [r for r in posibles if r["id"] in PREFERIDOS or r["id"] in ("patas", "tentaculos")]
	# Un cuerpo grande pesa más sobre lo que da el hábitat: los linajes pequeños lo desplazan. No se crece por crecer.
	posibles = [r for r in posibles if float(r.get("efectos", {}).get("tamano", 0.0)) <= 0.0 or r["id"] in PREFERIDOS]
	posibles.sort(key=lambda r: (PREFERIDOS.index(r["id"]) if r["id"] in PREFERIDOS else 99, -r.get("etapa", 0), r.get("coste", 0), r["id"]))
	if posibles:
		motor.ordenar({"tipo": "adoptar_rasgo", "rasgo": posibles[0]["id"]})


# Órdenes que se le han rechazado al jugador automático, con su motivo (se enseñan con --diag).
RECHAZOS: dict[str, int] = {}


def jugar_sociedad(motor: Motor, pacifica: bool = True) -> None:
	"""Un turno de órdenes del jugador automático en la fase social (la misma lógica que usa la IA)."""
	jugador = motor.partida.faccion_jugador()
	if jugador is None:
		return
	mando = piloto.Mando(motor.mundo, jugador, motor.ordenar)
	piloto.gobernar(mando, pacifica)
	for motivo, veces in mando.rechazos.items():
		RECHAZOS[motivo] = RECHAZOS.get(motivo, 0) + veces


def jugar(motor: Motor, turnos: int, pacifica: bool = True, informar: Any = None) -> dict[str, int]:
	"""Juega los turnos pedidos y devuelve en qué turno se entró en cada era."""
	p = motor.partida
	entradas: dict[str, int] = {p.era_mundo: p.turno}
	# «Pacífica» es un mundo en paz: las demás civilizaciones tampoco declaran guerras por su cuenta.
	p.config.guerras = "ninguna" if pacifica else "normal"
	for _ in range(turnos):
		if p.terminada:
			break
		if p.fase == "biologica":
			jugar_biologia(motor)
		else:
			jugar_sociedad(motor, pacifica)
		motor.avanzar_turno()
		nueva = p.era_mundo not in entradas
		if nueva:
			entradas[p.era_mundo] = p.turno
		if informar is not None:
			informar(motor, nueva)
	return entradas


def resumen(motor: Motor) -> str:
	"""Una línea con el estado de la partida."""
	p = motor.partida
	jugador = p.faccion_jugador()
	if p.fase == "biologica" or jugador is None:
		bio = p.biosfera_natal()
		linaje = bio.linajes.get(p.linaje_jugador) if bio else None
		mente = [linaje.rasgos.get(r, 0) for r in ("cognicion", "socialidad", "manipulacion", "comunicacion")] if linaje else []
		return (f"Turno {p.turno} era {p.era_mundo}: linajes {len(bio.linajes) if bio else 0}, población {sum(linaje.poblacion.values()) if linaje else 0:.0f}, "
			f"rasgos {len(linaje.rasgos) if linaje else 0}, mente {mente}")
	lugares = p.asentamientos_de(jugador.id)
	rivales = [f"{f.era[:6]}:{len(p.asentamientos_de(f.id))}a/{sum(a.cohortes.total() for a in p.asentamientos_de(f.id)):.0f}" for f in p.facciones.values() if f.viva and not f.es_jugador]
	return (f"Turno {p.turno} era {jugador.era}: asent. {len(lugares)}, pob. {sum(a.cohortes.total() for a in lugares):.0f}, tesoro {jugador.tesoro:.0f}, "
		f"tecs {sum(1 for t in jugador.tecnologias.values() if t.estado != 'investigando')}, estab. {jugador.estabilidad:.2f}, leyes {len(jugador.leyes)}, "
		f"naves {sum(n.cantidad for n in p.naves.values() if n.faccion == jugador.id)}, rivales {rivales}")


def diagnostico(motor: Motor) -> str:
	"""Por qué no se ha pasado aún de era: condiciones que faltan, cuellos de botella y edificios parados."""
	from omnigenesis.nucleo.sistemas import eras, poblacion, tecnologia

	p = motor.partida
	mundo = motor.mundo
	jugador = p.faccion_jugador()
	if jugador is None:
		return ""
	lineas: list[str] = []
	progreso = eras.progreso(mundo, jugador)
	for ruta in progreso.get("rutas", []):
		faltan = [f"{c['texto'].format(**c['huecos']) if c['huecos'] else c['texto']} ({c['actual']:.2f}/{c['objetivo']:.2f})" for c in ruta["condiciones"] if not c["cumple"]]
		lineas.append(f"  ruta «{ruta['ruta']}»: " + ("; ".join(faltan) if faltan else "CUMPLIDA"))
	estados: dict[str, int] = {}
	for situacion in jugador.tecnologias.values():
		estados[situacion.estado] = estados.get(situacion.estado, 0) + 1
	lineas.append(f"  tecs {estados}; investigando {jugador.investigando}; puntos {tecnologia.puntos_investigacion(mundo, jugador):.1f}; industria {tecnologia.capacidad_industrial(mundo, jugador):.1f}; básico {jugador.conocimiento_basico:.0f}")
	atascadas = [i for i, t in jugador.tecnologias.items() if t.estado in (E.TEC_CONOCIDA, E.TEC_PROTOTIPO)]
	if atascadas:
		lineas.append(f"  esperan prototipo o industria: {atascadas[:8]}")
	for a in sorted(p.asentamientos_de(jugador.id), key=lambda x: -x.cohortes.total())[:3]:
		parados: dict[str, int] = {}
		for edificado in a.edificios.values():
			if edificado.rendimiento < 0.6 and edificado.causa:
				parados[edificado.causa] = parados.get(edificado.causa, 0) + edificado.cantidad
		obras = [f"{o.edificio}:{o.parada_por}" for o in a.obras if o.parada_por][:4]
		tasas = poblacion.tasas(mundo, a)
		tasa = {k: round(v, 4) for k, v in tasas.items() if isinstance(v, (int, float))} if isinstance(tasas, dict) else tasas
		tasa = f"{tasa} viv {poblacion.capacidad_vivienda(mundo, a):.0f} salud {a.salud:.2f} bien {a.bienestar:.2f} edu {a.educacion:.2f}"
		lineas.append(f"  {a.nombre} ({a.tipo}, {a.cohortes.total():.0f} hab., energía {a.energia_generada:.0f}/{a.energia_pedida:.0f}, desempleo {a.desempleo:.2f}, crec. {tasa}): "
			f"carencias {dict((k, round(v, 2)) for k, v in sorted(a.carencias.items())[:6])}; parados {dict(sorted(parados.items(), key=lambda kv: -kv[1])[:5])}; obras paradas {obras}")
	misiones = {}
	for m in p.misiones.values():
		if m.faccion == jugador.id:
			misiones[f"{m.tipo}:{m.estado}"] = misiones.get(f"{m.tipo}:{m.estado}", 0) + 1
	if misiones or p.disenos:
		lineas.append(f"  misiones {misiones}; diseños {[(d.proposito, d.valido) for d in p.disenos.values() if d.faccion == jugador.id]}; megas {[(m.tipo, m.fase, m.terminado) for m in p.megaproyectos.values() if m.faccion == jugador.id]}; dominios {sum(1 for d in p.dominios.values() if d.faccion == jugador.id)}")
	return "\n".join(lineas)


def principal() -> None:
	"""Ejecuta la partida y escribe un resumen al cambiar de era y cada cierto número de turnos."""
	argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
	turnos = int(argumentos[0]) if argumentos else 300
	semilla = int(argumentos[1]) if len(argumentos) > 1 else 20261129
	era = argumentos[2] if len(argumentos) > 2 else "cosmogenesis"
	callada = "--callada" in sys.argv
	diag = "--diag" in sys.argv
	cada = next((int(x.split("=")[1]) for x in sys.argv if x.startswith("--cada=")), 50)
	logging.basicConfig(level=logging.ERROR, format="%(levelname)s %(name)s: %(message)s")
	if "--horizontes" in sys.argv:
		# Con la expansión Horizontes activada (y sin los mods de ejemplo), para medir que la campaña también se completa con ella.
		contenido = datos.cargar(con_mods=True, carpeta_mods=Path(__file__).resolve().parent.parent / "data" / "mods", desactivados={"ejemplo_leyes", "ejemplo_escenario"})
	else:
		contenido = datos.cargar(con_mods=False)
	motor = creacion.crear_partida(contenido, E.ConfigPartida(num_rivales=3), semilla, "Automática", era_inicio=era)
	inicio = time.perf_counter()

	def informar(m: Motor, nueva_era: bool) -> None:
		if nueva_era or (not callada and m.partida.turno % cada == 0):
			print(resumen(m))
			if diag and not nueva_era:
				print(diagnostico(m))

	entradas = jugar(motor, turnos, "--guerra" not in sys.argv, informar)
	p = motor.partida
	duracion = time.perf_counter() - inicio
	errores = [a for a in p.avisos if a.categoria == "error"]
	print(resumen(motor))
	if diag:
		print(diagnostico(motor))
	if "--rivales" in sys.argv:
		for f in p.facciones.values():
			if not f.es_jugador:
				rechazos = sorted(f.banderas.get("ia_rechazos", {}).items(), key=lambda par: -par[1])[:10]
				print(f"Rival {f.nombre} ({f.perfil_ia}, {f.era}, viva {f.viva}): tecs {sum(1 for t in f.tecnologias.values() if t.estado != 'investigando')}, leyes {len(f.leyes)}, tratados {sum(1 for t in p.tratados.values() if f.id in t.partes)}; rechazos {rechazos}")
		print(f"Tratados: {len(p.tratados)} (vigentes {sum(1 for t in p.tratados.values() if t.vigente)}); guerras: {len(p.conflictos)} (terminadas {sum(1 for c in p.conflictos.values() if c.fin_turno >= 0)})")
	if diag:
		print("  rechazos del jugador:", sorted(RECHAZOS.items(), key=lambda par: -par[1])[:12])
	print(f"Eras: {entradas}")
	print(f"Hecho: {p.turno} turnos en {duracion:.1f} s ({duracion / max(1, p.turno) * 1000:.1f} ms por turno). Cronología: {len(p.historia)}. Avisos de error: {len(errores)}.")


if __name__ == "__main__":
	principal()
