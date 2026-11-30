# Prueba real de actualización y de componentes

Prueba hecha el 30 de noviembre de 2026 con los ejecutables compilados y contra GitHub (`hxebolax/OmniGenesis`): la release `v0.1.0` con su `version.json` firmado y la release `componentes` con el catálogo firmado. No se usó `OMNIGENESIS_DATA`: los datos del jugador estaban junto al ejecutable, como en el uso normal.

Se hizo dos veces. La primera pasada destapó cinco defectos; se corrigieron, se recompiló, se sustituyeron los archivos de la release y se repitió entera. Lo que sigue describe la segunda pasada salvo donde se dice otra cosa.

## Cómo se hizo

- **Versión antigua:** una compilación idéntica a la 0.1.0 pero marcada como 0.0.9 (solo cambia `VERSION`). No se publicó: existe solo para tener desde dónde actualizar.
- **Manejo del juego:** por su interfaz nativa, con UI Automation (`herramientas/manejar_ventana.py`, que usa `pywinauto`): se pulsan botones y se eligen elementos de lista por su nombre accesible, y se lee el árbol de accesibilidad de cada ventana. No se llamó a ninguna función interna del juego.
- **Comprobaciones:** huellas SHA-256 de los archivos del jugador antes y después, el registro de la sesión y el registro del instalador.

## Actualización del juego, de la 0.0.9 a la 0.1.0

Datos del jugador creados en la 0.0.9, todos desde la ventana salvo los dos últimos:

- Primer arranque completado (nombre e interfaz nativa).
- Partida nueva con semilla fija, un turno jugado y guardada. El guardado dejó también su copia de seguridad y el autoguardado.
- Una pista de música propia en `data/musica/menu` (copiada a mano).
- Un mod propio en `data/mods/mi_mod` y archivos de marca en `data/cache` y `data/exportaciones` (a mano).

Resultado:

| Qué se comprobó | Resultado |
|---|---|
| El juego detecta la versión nueva al arrancar y la ofrece con sus novedades en español | Correcto |
| Firma del manifiesto, tamaño y SHA-256 del ZIP (183 MB) | Correcto, apuntado en el registro |
| Al aceptar, descarga, extrae, se cierra, instala y se abre solo | Correcto, unos 30 segundos en total |
| Versión tras reiniciar | 0.1.0 en el registro y en «Acerca de» |
| Partidas (guardado, copia y autoguardado) | Idénticas byte a byte; la partida carga en el turno 1 |
| Música propia, mod propio, caché y exportaciones | Idénticos byte a byte |
| Opciones | Se conservan (nombre, interfaz, última partida); el archivo cambia porque el juego apunta en él la fecha de la comprobación |
| Mods de serie (los dos de ejemplo y Horizontes) | Puestos al día por el instalador |
| Temporales | `data/actualizacion` queda sin la versión extraída, sin la copia de seguridad y sin el instalador |
| No vuelve a ofrecer la actualización | Correcto |
| «Buscar una versión nueva» en la 0.1.0 | «Tienes la última versión, la 0.1.0.» |

Registro de la sesión que actualizó (sin rutas):

```
INFO [actualizaciones] omnigenesis.servicios.actualizador.comprobar: Hay una versión nueva: 0.1.0 (manifiesto con firma válida)
INFO [tarea] omnigenesis.servicios.actualizador.preparar: Versión 0.1.0 descargada: tamaño (183180970 bytes) y SHA-256 comprobados
INFO [tarea] omnigenesis.servicios.actualizador.preparar: Versión 0.1.0 extraída; el instalador queda listo para cuando se cierre el juego
INFO [MainThread] omnigenesis.iniciar: OmniGénesis 0.1.0. Python 3.15.0. Windows 11. Compilado: True
```

Registro del instalador (`data/logs/actualizacion.log`), completo:

```
Instalador de OmniGenesis. Actualizacion a la version 0.1.0.
EMPIEZA
PASO esperar_cierre
PASO esperar_programas
PASO copia_seguridad
RESULTADO copia_seguridad codigo=1
PASO copiar_nueva
RESULTADO copiar_nueva codigo=3
PASO copiar_lib
RESULTADO copiar_lib codigo=2
PASO copiar_contenido
RESULTADO copiar_contenido codigo=1
PASO mod_ejemplo_escenario
RESULTADO mod_ejemplo_escenario codigo=1
PASO mod_ejemplo_leyes
RESULTADO mod_ejemplo_leyes codigo=1
PASO mod_horizontes
RESULTADO mod_horizontes codigo=1
TERMINADA bien
```

Los códigos son los de `robocopy`: por debajo de 8 es éxito.

## Componentes, desde el juego compilado 0.1.0

| Qué se comprobó | Resultado |
|---|---|
| Catálogo firmado descargado y enseñado por secciones | Idiomas 0, Voces 1, Guías 0, Sonidos 0, Música 0, Mods 2, Escenarios 1 |
| Aviso al arrancar de que hay un componente nuevo | Correcto |
| Instalar el motor de voz neuronal (86 MB) | Correcto; `OmniGenesis.exe --probar-motor-voz` devuelve 0 con el modelo y 11 sin él |
| Desinstalarlo | Se borran sus dos archivos y pasa a «no instalado»; reinstalado después |
| Actualización de un componente | Se publicó una versión nueva de «Leyes de ejemplo»; el juego dijo «hay una versión nueva», enseñó sus novedades, la instaló y el mod quedó con la versión nueva, guardado protegido (`.omd`) |
| Desinstalar ese mod | Se borra su carpeta y pasa a «no instalado»; reinstalado después |

En la primera pasada la actualización de componente fue de la versión 1 a la 2; en la segunda, de la 2 (que ya venía con el juego) a la 3. Las dos funcionaron.

## Casos negativos

- **Fallo a media instalación, con vuelta atrás: hecho de verdad.** `herramientas/probar_instalador.py fallo` ejecuta el instalador real (`cmd.exe` y `robocopy`) sobre un árbol de mentira con un archivo que no se puede sobrescribir. La copia falla a medias (código 11), el instalador restaura la versión anterior, todos los archivos vuelven a su contenido antiguo, lo del jugador no se toca y el registro explica el paso que falló. `... bien` comprueba el caso normal, incluidos los mods de serie.
- **Firma mala, ZIP con hash distinto, descarga cortada y retomada, ZIP malicioso:** solo con las pruebas automáticas de `pruebas/test_actualizador.py` y `pruebas/test_componentes.py`, que usan un servidor simulado. No se hicieron con el ejecutable compilado ni contra un servidor real, porque la fuente personalizada solo admite https.

## Defectos encontrados y corregidos

1. **El registro del instalador contenía rutas del equipo.** `robocopy` escribía en `actualizacion.log` las carpetas sobrantes con su ruta entera. Ahora su salida no se guarda: quedan los pasos y sus códigos.
2. **Los mods de serie no se actualizaban nunca con el juego.** La carpeta de mods es del jugador y el instalador no la copia, así que una versión nueva con Horizontes mejorado no lo habría entregado, y el juego además lo daba por instalado. Ahora viajan aparte (`data/mods_de_serie` en la versión extraída) y se ponen al día los que el jugador conserva; los que quitó no vuelven y los suyos no se tocan.
3. **Un componente de serie actualizado y luego desinstalado salía como «hay una versión nueva».** Ahora queda como «no instalado».
4. **El título de la ventana nativa no cambiaba al pasar el turno** (seguía en «Turno 0»).
5. **Dos carpetas de mods con el mismo identificador contaban las dos como cargadas.** Ahora la segunda se rechaza con explicación.
6. Menores: el aviso de componentes empezaba en minúscula y mandaba a un menú que no existe; el registro de la sesión no dejaba constancia de la firma ni de la huella comprobadas.

## Sin comprobar

- **Interfaz hablada:** todo se manejó por la interfaz nativa. En la primera pasada el juego se reabrió tras actualizar en la interfaz hablada y arrancó (consta en el registro), pero no se manejó.
- **El mensaje «Juego actualizado a la versión 0.1.0»:** no se vio; al terminar de arrancar la barra de estado mostraba ya el aviso de componentes, que llega después.
- **Componentes instalados antes de actualizar el juego:** en la 0.0.9 no se pudo instalar ninguno (todos piden la 0.1.0). Que `data/componentes.json` se conserva lo cubren las pruebas automáticas, no esta prueba.
- **Con lector de pantalla:** nada se oyó. El árbol de accesibilidad se leyó por UI Automation.
- **Otros equipos:** un solo ordenador, con Windows 11 y sin antivirus de terceros.
- **Dos copias del juego abiertas a la vez sobre los mismos datos:** se puede (ocurrió por error durante la prueba) y no hay aviso.
- El registro dice «narrador neuronal activo» aunque el modelo de voz no esté instalado: la palabra se refiere a la opción, no al motor.

## 0.1.0 a 0.1.1

Prueba hecha el 30 de noviembre de 2026, ya con dos versiones publicadas de verdad: se partió del ZIP oficial de la release `v0.1.0` (no de una compilación marcada a mano) y se actualizó a la release `v0.1.1`, la «latest». Sin `OMNIGENESIS_DATA`. Manejo por la interfaz nativa con `herramientas/manejar_ventana.py`.

Datos del jugador creados en la 0.1.0: primer arranque (nombre), partida nueva con semilla fija, un turno y guardada (queda también el autoguardado), una pista de música propia en `data/musica/menu` y un mod propio escrito a mano en `data/mods` (estos dos, a mano). Huellas SHA-256 tomadas con el juego cerrado.

| Qué se comprobó | Resultado |
|---|---|
| La 0.1.0 ofrece la 0.1.1 al arrancar, con sus novedades | Correcto (tras el saludo del narrador) |
| Firma, tamaño (183.207.309 bytes) y SHA-256 | Correcto, apuntado en el registro |
| Instala al cerrarse y se reabre solo | Correcto: unos 19 segundos de descarga y 6 entre la extracción y el arranque de la 0.1.1 |
| Versión tras reiniciar | 0.1.1 en el registro y en «Acerca de» |
| Partida y autoguardado | Idénticos byte a byte; «Continuar» la abre en el turno 1 |
| Música propia y mod propio | Idénticos byte a byte |
| Opciones | Conservadas (nombre, interfaz, última partida); el archivo cambia por la fecha de comprobación |
| Horizontes y mods de ejemplo | Puestos al día por el instalador: los edificios de Horizontes quedan iguales a los del repositorio |
| Temporales | `data/actualizacion` vacía |
| «Buscar una versión nueva» en la 0.1.1 | «Tienes la última versión, la 0.1.1.» |
| Registros | Sin rutas del equipo ni datos personales; sin errores |
| Estado de la voz neuronal (sin modelo) | «El motor de voz neuronal no está instalado…» y ofrece abrir los componentes; el registro dice «narrador neuronal sin modelo» (la 0.1.0 decía «activo») |
| Segunda copia sobre los mismos datos | Avisa «El juego ya está abierto. Te llevo a esa ventana.», se cierra y la primera queda delante; el registro lo anota |
| Componentes | Listados por secciones (Voces 1, Mods 2, Escenarios 1); Horizontes 2 instalado desde el juego |

Registro de la sesión que actualizó:

```
INFO [MainThread] omnigenesis.iniciar: OmniGénesis 0.1.0. Python 3.15.0. Windows 11. Compilado: True
INFO [actualizaciones] omnigenesis.servicios.actualizador.comprobar: Hay una versión nueva: 0.1.1 (manifiesto con firma válida)
INFO [tarea] omnigenesis.servicios.actualizador.preparar: Versión 0.1.1 descargada: tamaño (183207309 bytes) y SHA-256 comprobados
INFO [tarea] omnigenesis.servicios.actualizador.preparar: Versión 0.1.1 extraída; el instalador queda listo para cuando se cierre el juego
INFO [MainThread] omnigenesis.iniciar: OmniGénesis 0.1.1. Python 3.15.0. Windows 11. Compilado: True
INFO [MainThread] omnigenesis.presentacion.aplicacion.registrar_arranque: Arranque: interfaz hablada, idioma es, voz NVDA, sonido con dispositivo, pack , mods cargados 2 de 4, narrador neuronal sin modelo
```

El registro del instalador terminó en `TERMINADA bien`, con los mismos pasos que en la prueba anterior (todos los códigos por debajo de 8).

### Defecto encontrado

- **La 0.1.1 ofrecía descargar Horizontes aunque ya lo traía al día.** El juego compilado declara en `data/componentes_de_serie.json` la versión de cada componente que lleva dentro. La compilación lo escribe antes de publicar los componentes, y `de_serie` usaba la última versión publicada (la 1), mientras que `construir` publicó después el mismo contenido como versión 2. Resultado: «Un componente instalado tiene versión nueva» y 18 MB de descarga para nada. Corregido en `herramientas/publicar_componentes.py`: si el contenido ha cambiado desde lo publicado, `de_serie` apunta ya la versión siguiente, la misma que asignará `construir`. Prueba nueva en `pruebas/test_gestor_mods.py`. Afecta solo a la 0.1.1 ya publicada; se arregla en la próxima compilación.

### Observaciones sin arreglar

- Tras actualizar, el juego se reabre con la interfaz guardada en las opciones, no con la de la línea de órdenes (`--nativa`). Aquí la de las opciones era la hablada.
- El aviso «Juego actualizado a la versión 0.1.1» se da en la sesión que abre el instalador; como fue en la interfaz hablada y se cerró sin manejarla, no se vio. Las novedades no se vuelven a ofrecer en el siguiente arranque.
- Al instalar Horizontes 2, el detalle del componente enseñaba las novedades de la versión 1.
- El mod propio escrito a mano lo rechaza el juego compilado («Está escrito a mano…»), como está previsto; se conservó intacto.

### Sin comprobar en esta pasada

- Interfaz hablada tras actualizar (arrancó, no se manejó).
- Lector de pantalla: nada se oyó.
- Casos negativos con el ejecutable (firma mala, hash distinto, descarga cortada): siguen cubiertos solo por las pruebas automáticas.

## Cómo repetirla

1. Compila una copia antigua: pon `VERSION = "0.0.9"` en `omnigenesis/nucleo/version.py`, ejecuta `python herramientas/compilar.py --sin-pruebas`, copia `dist/OmniGenesis` a otra carpeta y restaura `VERSION`.
2. Abre esa copia. Debe ofrecer la última versión publicada.
3. Para manejarla sin manos: `python herramientas/manejar_ventana.py <carpeta> abrir --nativa`, y después órdenes como `boton "Sí, actualizar"`.
4. El instalador: `python herramientas/probar_instalador.py bien` y `python herramientas/probar_instalador.py fallo`.
