# Sonidos y música de OmniGénesis

Cómo cambiar los sonidos, hacer un pack propio y poner tu música.

## Cómo están organizados los sonidos

Cada sonido del juego es un archivo con un nombre fijo. Un pack es una carpeta dentro de `data/sonidos` con un archivo por cada sonido. El juego trae dos packs:

- `sintetico`: generado por el propio juego. Es el de serie.
- `grabado`: grabaciones libres con licencia CC0.

Todos los packs tienen exactamente los mismos archivos. Si a un pack le falta uno, el juego usa el sintetizado.

## Elegir pack

1. En el menú principal, entra en «Opciones».
2. Entra en «Sonido y música».
3. Cambia «Pack de sonidos».

El cambio se aplica al momento. También se puede cambiar desde «Aprender los sonidos».

## Las guías de orientación no cambian

Los sonidos del grupo de guías son los que usas para orientarte. Suenan igual en todos los packs, para que no tengas que volver a aprenderlos. Un pack no puede sustituirlos.

## Lista de sonidos

{{SONIDOS}}

## Hacer un pack propio

1. Crea una carpeta nueva dentro de `data/sonidos`, por ejemplo `mi_pack`.
2. Copia dentro los archivos del pack `sintetico`.
3. Sustituye los que quieras por los tuyos, con el mismo nombre. Se admiten OGG, FLAC y WAV.
4. Crea un archivo `pack.json` con el nombre, la descripción, el autor y la licencia.
5. Crea un archivo `CREDITOS.txt` con el origen y la licencia de cada sonido.
6. Elige tu pack en las opciones.

Un ejemplo de `pack.json`:

```
{
	"nombre": "Mi pack",
	"descripcion": "Mis sonidos favoritos.",
	"autor": "Tu nombre",
	"licencia": "CC0",
	"igualar": true,
	"volumenes": {"exito": 0.8}
}
```

- `igualar` lleva cada sonido al volumen del sonido de serie, para que ninguno suene más fuerte de la cuenta.
- `volumenes` sube o baja sonidos concretos.

Los sonidos de ambiente suenan en bucle: el final tiene que empalmar con el principio.

Usa solo sonidos que puedas redistribuir: de dominio público, CC0 o hechos por ti.

## Música

La música se organiza por momentos. Cada momento es una carpeta:

{{MOMENTOS}}

Las pistas de serie empiezan por `gen_` y las genera el propio juego.

### Añadir tu música

1. Abre la carpeta del momento que quieras, dentro de `data/musica`.
2. Copia dentro tus archivos. Se admiten OGG, FLAC, WAV y MP3.
3. No hace falta nada más: la próxima vez que suene ese momento, tus pistas entran en la rotación.

### Qué música suena

En «Opciones», «Sonido y música», «Qué música suena»:

- Solo la generada.
- La generada y la tuya, mezcladas.
- Solo la tuya.
- Ninguna.

Una actualización del juego no toca tu música.

## Volúmenes

En «Opciones», «Sonido y música», hay un volumen para cada cosa: general, interfaz, avisos, ambiente, música, narración y guías. La música y el ambiente bajan solos mientras habla la voz, si no desactivas esa opción.
