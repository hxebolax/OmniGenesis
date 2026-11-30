# Cómo contribuir a OmniGénesis

**Español** | [English](CONTRIBUTING_en.md)

Gracias por querer ayudar. Se agradece sobre todo: avisar de fallos, probar con lector de pantalla, mejorar sonidos, traducir y crear mods.

## Avisar de un fallo

1. Jugando, pulsa F12 cuando notes el fallo.
2. En «Opciones», «Registro para informar de fallos», comprime el registro de la sesión.
3. Abre una incidencia con la plantilla de fallo y adjunta el ZIP.

Di qué lector de pantalla usas y su versión, y qué interfaz: hablada o nativa.

## Probar la accesibilidad

El protocolo de prueba manual con NVDA y JAWS está en `docs/desarrollo/PROTOCOLO_ACCESIBILIDAD.md`. Rellenar su hoja de resultados es una de las ayudas más valiosas.

## Traducir

- Los textos del juego están en `data/idiomas/<código>/textos`. La clave es el texto en español.
- Respeta los huecos entre llaves, como `{nombre}`, y las marcas de género, como `[o|a]`.
- Los manuales están en `docs/usuario/<código>`. Deben tener los mismos encabezados, en el mismo orden, que los de español.

## Sonidos y música

- Solo sonidos con licencia CC0 o de dominio público, apuntados en el `CREDITOS.txt` del pack.
- Todos los packs tienen los mismos archivos: compruébalo con `python herramientas/comprobar_packs.py`.
- Las guías de orientación no se sustituyen.

## Código

1. Lee `docs/desarrollo/CONTRATOS.md` y `docs/desarrollo/ARQUITECTURA.md`.
2. Prepara el entorno con `entorno.bat`.
3. Escribe el cambio con sus pruebas.
4. Pasa `probar.bat` y `python -m ruff check`.
5. Actualiza la documentación que toque: manual, teclas, novedades.

Reglas:

- Identificadores, comentarios y docstrings en español; sangría con tabulaciones.
- El núcleo no importa interfaz, audio ni red.
- Todo el azar sale de `mundo.azar` o de `azar.derivar`.
- Ningún recurso aparece de la nada.
- Todo texto visible pasa por `tr()`.
- Toda función nueva debe poder usarse sin ver la pantalla y solo con el teclado.
- No se cambian pruebas para tapar un fallo.

## Mods

Los mods no necesitan pasar por aquí: se comparten como ZIP. Si quieres que uno se publique como componente del juego, abre una incidencia de sugerencia.
