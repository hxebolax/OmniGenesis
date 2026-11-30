# OmniGénesis

**Español** | [English](README_en.md)

OmniGénesis es un juego de estrategia y simulación por turnos para Windows que va del origen de la vida a las civilizaciones intergalácticas, en una sola partida continua. Está pensado desde el principio para jugarse sin ver la pantalla: con lector de pantalla o con la voz de Windows, y solo con el teclado o con un mando.

Es software libre, gratuito y funciona sin conexión.

## Para quien quiere jugar

### Qué tiene el juego

- **Doce eras en una sola partida**: cosmogénesis, evolución, sociedades primitivas, civilizaciones antiguas y medievales, industrialización, era contemporánea, orbital, interplanetaria, interestelar, galáctica, intergaláctica y trascendencia. Tu especie, tus asentamientos, tu historia y tus tratados pasan de una era a la siguiente.
- **Ninguna partida es igual a otra**: el universo, los nombres, los sucesos y los rivales salen de una semilla al azar.
- **Empiezas como química**: eliges un mundo y la cuna de la vida, haces evolucionar un linaje con rasgos que tienen costes, y cuando tiene mente nacen sus primeros clanes.
- **Después, una civilización entera**: población, economía con recursos que no aparecen de la nada, obras, rutas, ciencia en cuatro pasos, gobiernos, leyes, diplomacia, crisis con aviso previo y conflictos siempre opcionales.
- **Y el espacio**: diseño de naves por componentes, misiones que hay que planificar, colonias que dependen de sus suministros, megaestructuras y dominios en otras galaxias.
- **Sin final obligatorio**: las victorias son objetivos que eliges, y una derrota no termina la partida si queda un pueblo heredero.
- **Otras civilizaciones con las mismas reglas**: no ven lo que no han descubierto y su única ventaja, si eliges una dificultad alta, está declarada.
- **Automatización con límites**: gobernadores con presupuesto, permisos, vista previa e historial.
- **Mods** solo de datos, con un editor accesible, y **componentes descargables**: idiomas, voces, sonidos, música y mods.
- **Español e inglés**, con narrador de voz neuronal y preparado para más idiomas.

### Accesibilidad

- Todo el juego se maneja con el teclado. No hace falta ver nada ni interpretar ningún gráfico.
- Dos interfaces con el mismo contenido:
  - **Hablada**: menús que dice el juego por tu lector, con un sonido para cada cosa, como un audiojuego.
  - **Nativa**: ventanas de Windows con listas, tablas y formularios que lee tu lector de pantalla.
- Explorador del universo en texto, por niveles, con distancias y direcciones en palabras.
- Todas las tablas se leen por filas y por columnas, y cada cifra tiene su explicación.
- Historial de mensajes, avisos agrupados y con prioridad, y ayuda en cada opción.
- Dos packs de sonidos con los mismos archivos, y una pantalla para aprenderlos.
- Las pruebas automáticas cubren las dos interfaces. La prueba manual completa con NVDA y JAWS sigue el protocolo de [docs/desarrollo/PROTOCOLO_ACCESIBILIDAD.md](docs/desarrollo/PROTOCOLO_ACCESIBILIDAD.md); si encuentras un problema con tu lector, avísanos.

### Descargar y empezar

1. Descarga la última versión desde la [página de versiones](https://github.com/hxebolax/OmniGenesis/releases).
2. Descomprime el ZIP en una carpeta donde puedas escribir.
3. Ejecuta `OmniGenesis.exe`. No hay que instalar nada.
4. Ten abierto tu lector de pantalla. Si no hay lector, el juego usa la voz de Windows.

Requisitos: Windows 10 u 11 de 64 bits.

El manual completo está dentro del juego, en «Cómo se juega», y en la carpeta `data/docs/es`: manual, teclas, sonidos y música, crear mods, editor y novedades.

### Idiomas

El juego va en el idioma de Windows si lo tiene y, si no, en inglés. Se cambia en «Opciones», «General». Cada idioma es una carpeta dentro de `data/idiomas`, así que se pueden añadir más sin tocar el programa.

### Mods

- Los mods están en `data/mods` y se gestionan desde el menú «Mods».
- El juego nunca ejecuta código de un mod: son solo datos.
- `EditorOmniGenesis.exe` es el editor accesible para crearlos.
- La guía está en `data/docs/es/mods.html`.

### Actualizaciones

El juego puede buscar versiones nuevas y componentes en internet, siempre con tu permiso. Todo lo que descarga va firmado y comprobado. Tus partidas, opciones, mods y música no se tocan.

### Avisar de un fallo

1. Jugando, pulsa F12 cuando notes algo raro.
2. En «Opciones», «Registro para informar de fallos», comprime el registro de la sesión.
3. Abre una [incidencia](https://github.com/hxebolax/OmniGenesis/issues) y adjunta el ZIP.

El registro no contiene datos personales ni rutas de tu equipo.

### Apoyar al autor

El juego es gratis y lo seguirá siendo. Si te ha hecho pasar un buen rato: [Invítame a un café](https://www.paypal.com/paypalme/hjbcdonaciones).

También puedes seguir el proyecto en [Mastodon](https://comunidad.nvda.es/@HXeBoLaX).

### Licencias

- El juego: licencia MIT. Copyright 2026, Héctor J. Benítez Corredera.
- Voces neuronales (motor y modelo Phonon): CC BY-NC 4.0, de uso no comercial. Se distribuyen como componente aparte.
- Pack de sonidos «grabado»: CC0 y dominio público, con los créditos en `data/sonidos/grabado/CREDITOS.txt`.
- Sonidos y música de serie: generados por el propio juego.

## Para quien quiere programar

### Requisitos

- Windows 10 u 11 de 64 bits.
- Python 3.15.
- Git.

### Compilar desde cero

```
git clone https://github.com/hxebolax/OmniGenesis.git
cd OmniGenesis
entorno.bat
```

`entorno.bat` crea el entorno virtual `.venv` con Python 3.15 e instala `requirements.txt` y `requirements-dev.txt`. Después:

| Orden | Qué hace |
|---|---|
| `jugar.bat` | Abre el juego desde el código. Admite `--hablada`, `--nativa` y `--consola` |
| `editor.bat` | Abre el editor de mods |
| `probar.bat` | Pasa las pruebas rápidas; `probar.bat todo` incluye las lentas |
| `compilar.bat` | Compila en `dist/OmniGenesis` |

`compilar.bat` llama a `herramientas/compilar.py`, que pasa las pruebas, compila con cx_Freeze (con los runtimes de Visual C++), copia los datos, los protege y comprueba que en la carpeta no queda nada personal ni ninguna ruta del equipo.

Lo que no está en el repositorio y se genera:

| Qué | Cómo |
|---|---|
| Pack de sonidos sintetizado | `python herramientas/generar_sonidos.py` |
| Música de serie | `python herramientas/generar_musica.py` |
| Voces del narrador | `python herramientas/generar_voces.py es` (necesita el modelo de voz en `data/phonon`) |
| Manuales en HTML | `python herramientas/generar_docs.py --comprobar` |
| Eras y sus condiciones | `python herramientas/generar_eras.py` |

El modelo de voz no se sube al repositorio por su tamaño y su licencia. Sin él, el juego funciona y las frases las dice el lector de pantalla.

### Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| `omnigenesis/nucleo` | Dominio y simulación. Se ejecuta sin interfaz y sin sonido |
| `omnigenesis/nucleo/sistemas` | Un módulo por sistema: biología, economía, política, misiones... |
| `omnigenesis/presentacion` | Pantallas descritas una sola vez, para las dos interfaces |
| `omnigenesis/juego` | Interfaz hablada (pygame) |
| `omnigenesis/wx` | Interfaz nativa (wxPython) y piezas de accesibilidad compartidas |
| `omnigenesis/editor` | Editor de mods (wxPython) |
| `omnigenesis/audio` | Voz, mezclador, síntesis, packs, música y narrador |
| `omnigenesis/servicios` | Actualizador, componentes, gestor de mods y firma |
| `data/contenido/base` | Contenido del juego en JSON |
| `data/idiomas`, `data/docs`, `data/voces` | Una carpeta por idioma |
| `data/sonidos`, `data/musica` | Packs de sonidos y música por momentos |
| `herramientas` | Generadores, compilación y publicación |
| `pruebas` | Pruebas con pytest |
| `docs/desarrollo` | Documentación técnica, con su traducción en `docs/desarrollo/en` |
| `docs/usuario` | Fuentes de los manuales, por idioma |

### Arquitectura en dos párrafos

El núcleo es determinista y no sabe nada de la interfaz. Todo el estado de una partida es un árbol de clases de datos (`nucleo/estado.py`). La interfaz, las pruebas y la IA dan **órdenes** (diccionarios) al motor (`nucleo/simulacion.py`), que las valida, las ejecuta y deja **hechos** en la cronología y **avisos** para el jugador. Cada turno, el motor llama a los sistemas en un orden fijo. El azar sale de una corriente guardada con la partida, y el universo se genera bajo demanda a partir de la semilla.

Las pantallas se describen una vez en `presentacion` con piezas neutras (vista, acción, campo, documento, formulario...). La interfaz hablada y la nativa son dos intérpretes de esas piezas; por eso ofrecen exactamente lo mismo.

Más detalle en [docs/desarrollo/ARQUITECTURA.md](docs/desarrollo/ARQUITECTURA.md) y en [docs/desarrollo/MANUAL_DESARROLLADOR.md](docs/desarrollo/MANUAL_DESARROLLADOR.md).

### Cómo añadir cosas

- **Contenido** (una ley, un edificio, una tecnología): un elemento más en el JSON de su sección, en `data/contenido/base`. Los campos están en [docs/desarrollo/ESQUEMAS.md](docs/desarrollo/ESQUEMAS.md).
- **Un sistema**: un módulo en `omnigenesis/nucleo/sistemas` con `FASES`, `turno(mundo)` y `ORDENES`, y su nombre en `simulacion.SISTEMAS`. El contrato está en [docs/desarrollo/CONTRATOS.md](docs/desarrollo/CONTRATOS.md).
- **Una pantalla**: una función que devuelve una `Vista` y una `Seccion` en un módulo `vistas_*.py`. Aparece sola en las dos interfaces.
- **Un idioma**: una carpeta `data/idiomas/<código>` con `idioma.json` y `textos/*.json`, y los manuales en `docs/usuario/<código>`.
- **Un sonido**: una entrada en `omnigenesis/audio/catalogo_sonidos.py`, su síntesis en `sintesis.py` y `python herramientas/comprobar_packs.py --completar <pack>` para que todos los packs lo tengan.

### Estilo del código

- Identificadores, comentarios y docstrings en español.
- Sangría con tabulaciones y una instrucción por línea.
- `ruff check` sin avisos y pruebas con `pytest`.
- Los textos que ve el jugador pasan siempre por `tr()`.

### Publicar una versión

El procedimiento completo, con la firma Ed25519 del manifiesto y la publicación de componentes, está en [docs/desarrollo/PUBLICAR.md](docs/desarrollo/PUBLICAR.md). La clave privada de firma no está en el repositorio.

### Contribuir

Lee [CONTRIBUTING.md](CONTRIBUTING.md). El estado real de cada requisito está en [docs/desarrollo/REQUISITOS.md](docs/desarrollo/REQUISITOS.md) y lo pendiente en [docs/desarrollo/BACKLOG.md](docs/desarrollo/BACKLOG.md).
