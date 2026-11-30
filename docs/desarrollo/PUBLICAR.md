# Publicar una versión y sus componentes

Guía para quien publica OmniGénesis. Nada de lo que hay aquí sube archivos por su cuenta: las herramientas preparan los archivos y dejan escrito el comando `gh`; subirlo lo decide y lo ejecuta una persona.

## Cómo se actualiza el juego

- El juego lee `https://github.com/<repositorio>/releases/latest/download/version.json` (el repositorio está en `omnigenesis/nucleo/version.py`, `REPOSITORIO`). Con el canal «pruebas» lee el de la release con etiqueta `pruebas`. Con la fuente «personalizada» lee la dirección https que escriba el jugador.
- `version.json` va **firmado con Ed25519**. El juego comprueba la firma antes de leer ningún otro campo y no instala nada que no esté firmado.
- Después descarga el ZIP (se puede retomar), comprueba tamaño y SHA-256, lo extrae de forma segura y un `.bat` sustituye el programa cuando el juego se cierra, con copia de seguridad y vuelta atrás si falla.
- Solo https, también en las redirecciones.
- Los mods que vienen con el juego (los de ejemplo y Horizontes) se ponen al día con él, pero solo si el jugador los conserva: uno que haya desinstalado no vuelve, y los mods propios no se tocan. En la versión extraída viajan aparte, en `data/mods_de_serie`.
- El instalador deja en `data/logs/actualizacion.log` solo los pasos y sus códigos de resultado, nunca nombres de carpetas.
- Lo del jugador no se toca nunca: `data/partidas`, `data/config`, `data/mods`, `data/logs`, `data/cache`, `data/exportaciones`, `data/actualizacion`, `data/componentes.json` y la música que haya añadido (la de serie empieza por `gen_`).

### Formato de `version.json`

```json
{
	"version": "0.2.0",
	"file": "OmniGenesis_v0.2.0.zip",
	"sha256": "…64 caracteres hexadecimales…",
	"size": 123456789,
	"url": "https://github.com/hxebolax/OmniGenesis/releases/download/v0.2.0/OmniGenesis_v0.2.0.zip",
	"espejos": {"otro": "https://…"},
	"fecha": "2026-12-01",
	"novedades": "Texto en español.",
	"novedades_por_idioma": {"en": "English text."},
	"firma_ed25519": "…base64…"
}
```

La firma cubre el JSON sin el campo `firma_ed25519`, con las claves ordenadas y sin espacios (`firma.serializar_canonico`).

## La clave de firma

- La clave privada está en `herramientas/claves/firma_ed25519.key`. Esa carpeta está en `.gitignore`: **no se sube nunca** y conviene tener una copia fuera del equipo.
- La clave pública está en `omnigenesis/servicios/firma.py`, en `CLAVES_PUBLICAS`.
- Para crear una clave nueva (solo si no existe): `python herramientas/publicar.py clave`. Imprime la clave pública, que hay que añadir a `CLAVES_PUBLICAS`.
- Para cambiar de clave sin dejar a nadie atrás: añade la nueva a `CLAVES_PUBLICAS` conservando la antigua, publica una versión firmada con la antigua y, a partir de la siguiente, firma con la nueva.

## Publicar una versión

1. Sube `VERSION` en `omnigenesis/nucleo/version.py` y en `pyproject.toml`.
2. Escribe las novedades en `docs/novedades/<versión>_es.txt` y `docs/novedades/<versión>_en.txt` (un archivo por idioma).
3. Pasa las pruebas: `python -m pytest pruebas -q`.
4. Compila (`compilar.bat`), que deja el juego en `dist/OmniGenesis`.
5. Protege los datos: `python herramientas/cifrar_datos.py`. Convierte cada `.json` del juego en `.omd`.
6. Comprueba que la compilación está limpia: `python herramientas/comprobar_limpio.py`. Falla si hay partidas, opciones, registros, claves o rutas de tu equipo dentro de cualquier archivo.
7. Prepara la publicación: `python herramientas/publicar.py version`. Vuelve a comprobar la limpieza, crea `publicacion/OmniGenesis_v<versión>.zip`, escribe `publicacion/version.json` firmado, lo verifica como lo hará el juego y deja `notas_github.md` y `comando_release.txt`.
8. Prueba la actualización de verdad desde la versión anterior, en una copia, antes de publicar. El método y sus herramientas están en `PRUEBA_ACTUALIZACION.md`.
9. Ejecuta tú el comando de `publicacion/comando_release.txt`.

Para comprobar un manifiesto cualquiera: `python herramientas/publicar.py verificar publicacion/version.json`.

## Componentes

Un componente es algo que se publica sin esperar a una versión nueva. El juego los enseña por secciones en el menú principal, Componentes y actualizaciones.

| Tipo | Sección | Dónde puede escribir | Reinicio |
|---|---|---|---|
| `idioma` | Idiomas | `data/idiomas/`, `data/docs/` | Sí |
| `voces` | Voces | `data/voces/`, `data/phonon/` | Sí |
| `documentacion` | Guías y manuales | `data/docs/` | No |
| `sonidos` | Packs de sonidos | `data/sonidos/` | No |
| `musica` | Música | `data/musica/` | No |
| `mod` | Mods | `data/mods/` | Sí |
| `escenario` | Escenarios | `data/mods/` | Sí |

- El catálogo es `componentes.json`, firmado con la misma clave, en la release fija con etiqueta `componentes`.
- Cada ZIP lleva rutas relativas a la carpeta del juego (`data/sonidos/mi_pack/exito.ogg`). Si un solo archivo cae fuera de las carpetas de su tipo, el juego rechaza el ZIP entero.
- El juego apunta los archivos que instala cada componente (`data/componentes.json`) y por eso puede desinstalarlo.
- Lo que ya viene con el juego se declara en `data/componentes_de_serie.json` (`{"componentes": {"idioma-en": 1}}`) para que no se ofrezca como nuevo.
- En el juego compilado, los `.json` de un componente de tipo mod o escenario se convierten a `.omd` al instalarlo (viene firmado, así que se admite).

### Definir un componente

Una carpeta en `componentes_extra/` con un `componente.json`:

```json
{
	"id": "mod-ejemplo_leyes",
	"tipo": "mod",
	"nombre": "Leyes de ejemplo",
	"nombres": {"en": "Example laws"},
	"descripcion": "Cuatro leyes nuevas.",
	"descripciones": {"en": "Four new laws."},
	"autor": "…",
	"licencia": "MIT",
	"requiere_juego": "0.1.0",
	"archivos": [{"origen": "../../data/mods/ejemplo_leyes", "destino": "data/mods/ejemplo_leyes"}],
	"borra": []
}
```

- `id`: letras, números, guion y guion bajo. Por costumbre, `idioma-<código>`, `voces-<código>`, `docs-<código>`, `sonidos-<pack>`, `musica-<nombre>`, `mod-<id>`, `escenario-<nombre>`.
- `origen`: un archivo o una carpeta, relativo a la carpeta de la definición. `destino`: la ruta dentro del juego.
- `borra`: archivos de versiones anteriores que hay que quitar (solo dentro de las carpetas del tipo).
- `novedades.json`, opcional, junto a la definición: `{"texto": "…", "textos": {"en": "…"}}`. Es lo que el jugador lee antes de instalar la próxima versión.

### Publicar componentes

1. `python herramientas/publicar_componentes.py lista` dice qué componentes han cambiado desde la última publicación.
2. `python herramientas/publicar_componentes.py construir` crea en `publicacion/componentes` el ZIP de cada componente que ha cambiado (subiéndole la versión), `componentes.json` firmado y verificado, y `comando_componentes.txt`.
3. Ejecuta tú los comandos de `comando_componentes.txt`.

La versión de un componente es un número entero que solo sube cuando cambia su contenido. El estado de lo publicado se guarda en `herramientas/componentes_publicados.json`, que sí se sube al repositorio.

## Qué no debe subirse a git

`herramientas/claves/`, `publicacion/`, `dist/`, `build/` y todo lo personal de `data/` (partidas, config, logs, cache, exportaciones, actualizacion, componentes.json).
