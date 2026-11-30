"""Nombres procedurales reproducibles.

Un nombre depende solo de la semilla de la partida, de la clase de cosa y de su
identificador: la misma partida da siempre los mismos nombres, se genere en el orden que sea.
Los nombres son inventados (sílabas), así que no hay que traducirlos.

El contenido (y los mods) puede aportar **familias de nombres** en la sección ``nombres``:
sílabas propias, patrones («SS», «SSS», «SS-S»: cada S es una sílaba; o la forma larga
«{s}{s} del Delta», donde cada ``{s}`` es una sílaba y el resto es texto fijo) y una lista de nombres
hechos. Cada cultura queda ligada a una familia (o a la de serie) de forma reproducible, y
solo afectan a los nombres de pueblos, lugares, culturas y personas: los del universo
(estrellas, mundos, galaxias) no cambian con los mods, para que una semilla dé siempre el
mismo universo.
"""

from __future__ import annotations

from .azar import derivar

_INICIOS = ["a", "be", "ca", "do", "e", "fa", "ga", "ha", "i", "ja", "ka", "lo", "ma", "ne", "o", "pa", "qui", "ra", "sa", "te", "u", "va", "xe", "ya", "zo", "tha", "sho", "bri", "dra", "ely", "mor", "nar", "vel", "zan", "kor", "lun", "sil", "tar", "ul", "yen"]
_MEDIOS = ["ra", "li", "no", "te", "mi", "su", "ka", "de", "vo", "ri", "lan", "dor", "men", "tis", "var", "len", "nu", "sha", "the", "ron", "bel", "gar", "zu", "ye", "qua", "phi"]
_FINALES = ["n", "r", "s", "l", "th", "ia", "os", "ar", "en", "um", "ix", "ae", "or", "is", "a", "e", "o", "el", "an", "ur"]
_SUFIJOS_CLASE = {
	"faccion": ["", "", " Unida", " Mayor", ""],
	"lugar": ["", "", "", " Alta", " Nueva", " del Paso", ""],
	"estrella": ["", "", "", " Prima", " Australis", " Borealis"],
	"galaxia": [" Mayor", " Menor", "", "", " Espiral", " del Velo"],
}


# Familias aportadas por el contenido cargado. Lo rellena ``registrar`` cada vez que se crea un
# mundo de juego; no depende de ninguna partida.
_FAMILIAS: list[dict] = []
CLASES_CON_FAMILIA = ("faccion", "lugar", "cultura", "persona_nombre")


def registrar(familias) -> None:
	"""Fija las familias de nombres del contenido (un diccionario id -> elemento, o una lista)."""
	elementos = list(familias.values()) if isinstance(familias, dict) else list(familias or [])
	validas = [f for f in elementos if f.get("silabas") or f.get("lista")]
	_FAMILIAS[:] = sorted(validas, key=lambda f: f["id"])


def _de_familia(rng, familia: dict) -> str:
	"""Un nombre con las sílabas, los patrones o la lista de una familia."""
	lista = familia.get("lista") or []
	silabas = familia.get("silabas") or []
	if lista and (not silabas or rng.probabilidad(0.25)):
		return str(rng.elegir(lista))
	patron = str(rng.elegir(familia.get("patrones") or ["SS", "SSS"]))
	if "{s}" in patron:
		# Forma larga del patrón: «{s}{s} del Delta». Permite texto fijo con cualquier letra.
		trozos = patron.split("{s}")
		texto = trozos[0] + "".join(str(rng.elegir(silabas)) + resto for resto in trozos[1:])
	else:
		texto = "".join(rng.elegir(silabas) if signo == "S" else signo for signo in patron)
	return texto[:1].upper() + texto[1:]


def palabra(rng, silabas_min: int = 2, silabas_max: int = 3) -> str:
	"""Una palabra pronunciable hecha de sílabas."""
	cantidad = rng.entero(silabas_min, silabas_max)
	trozos = [rng.elegir(_INICIOS)]
	for _ in range(max(0, cantidad - 2)):
		trozos.append(rng.elegir(_MEDIOS))
	if cantidad > 1:
		trozos.append(rng.elegir(_MEDIOS if rng.probabilidad(0.3) else _FINALES))
	texto = "".join(trozos)
	return texto[0].upper() + texto[1:]


def generar(semilla: int, clase: str, identificador: str, familia: str = "") -> str:
	"""Nombre para una cosa de la clase dada. ``familia`` hace que los nombres de una cultura se parezcan."""
	rng = derivar(semilla, "nombre", clase, identificador)
	if _FAMILIAS and clase in CLASES_CON_FAMILIA:
		# Cada cultura (o, si no hay, cada cosa) elige una familia; la de serie es una opción más.
		eleccion = derivar(semilla, "familia_de_nombres", familia or identificador).entero(0, len(_FAMILIAS))
		if eleccion < len(_FAMILIAS):
			return _de_familia(rng, _FAMILIAS[eleccion])
	if familia:
		# Los nombres de una misma cultura comparten una raíz con cierta frecuencia.
		raiz_rng = derivar(semilla, "raiz", familia)
		if rng.probabilidad(0.4):
			raiz = raiz_rng.elegir(_INICIOS)
			return (raiz + palabra(rng, 1, 2).lower()).capitalize()
	base = palabra(rng)
	sufijo = rng.elegir(_SUFIJOS_CLASE.get(clase, [""]))
	return base + sufijo


def gentilicio(nombre: str) -> str:
	"""Gentilicio sencillo, igual en todos los idiomas: «Narun» -> «naruni»."""
	raiz = nombre.split(" ")[0].lower()
	if raiz.endswith(("a", "e", "o", "i", "u")):
		raiz = raiz[:-1]
	return raiz + "i"


def persona(semilla: int, identificador: str, familia: str = "") -> str:
	"""Nombre de un gobernante o personaje histórico."""
	rng = derivar(semilla, "persona", identificador)
	return f"{generar(semilla, 'persona_nombre', identificador, familia)} {palabra(rng)}"
