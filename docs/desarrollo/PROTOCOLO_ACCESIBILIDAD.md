# Protocolo de prueba manual de accesibilidad

Pasos para comprobar, con un lector de pantalla real, que el juego se puede jugar sin ver la pantalla. Las pruebas automáticas no sustituyen a esta prueba.

**Estado: sin ejecutar.** Hasta que la hoja de resultados del final esté rellena, no se puede afirmar que el juego sea compatible con NVDA ni con JAWS.

## Antes de empezar

- Windows 10 u 11.
- NVDA en su última versión estable y, en otra pasada, JAWS.
- Auriculares.
- El juego en una carpeta nueva, sin partidas ni opciones anteriores.
- Apunta la versión del juego, la del lector y la de Windows.

Haz el protocolo entero una vez por cada combinación: NVDA con interfaz hablada, NVDA con interfaz nativa, JAWS con interfaz hablada y JAWS con interfaz nativa. El editor se prueba aparte.

En cada paso apunta: «bien», «mal» o «con reparos», y qué has oído cuando no sea lo esperado.

## Qué se considera un fallo

- Algo que no se oye, se oye dos veces o se oye cortado.
- Un control sin nombre o con un nombre que no dice qué es.
- Perder el foco o no saber dónde estás.
- Una acción que no se puede hacer con el teclado.
- Una tecla del lector de pantalla que deja de funcionar.
- Tanta voz seguida que no da tiempo a entenderla.

## Interfaz hablada

### Arranque y menú principal

1. Abre el juego. Esperado: se oye el nombre del juego y, la primera vez, las tres preguntas.
2. Contesta las preguntas. Esperado: cada campo dice su nombre y su valor; izquierda y derecha lo cambian.
3. En el menú principal, baja por todas las opciones. Esperado: cada una dice su texto y su posición.
4. Pulsa F1 en cada opción. Esperado: una explicación distinta en cada una.
5. Llega al final y sigue bajando. Esperado: sonido de borde y vuelta a la primera.
6. Pulsa Re Pág varias veces. Esperado: se repasa lo último dicho.
7. Pulsa Control mientras habla. Esperado: calla.

### Partida nueva

1. Entra en «Partida nueva». Esperado: se oye el título y el primer campo.
2. Recorre los campos y cambia tres con izquierda y derecha.
3. Abre con Intro la lista de «Mundo natal» y pulsa F1 en cada mundo. Esperado: su descripción.
4. Elige «Empezar la partida». Esperado: narración de bienvenida, con voz grabada o por el lector.
5. Salta la narración con Escape. Esperado: se oye el centro de mando con el turno y la era.

### Fase biológica

1. Abre «Hábitats». Esperado: número de elementos y la primera fila.
2. Recorre filas y columnas. Esperado: al cambiar de columna se oye el nombre de la columna y su valor.
3. Pulsa Espacio. Esperado: la fila entera.
4. Pulsa Tabulador. Esperado: la explicación por párrafos.
5. Elige la cuna de la vida. Esperado: sonido de éxito y frase de resultado.
6. Intenta una cuna imposible. Esperado: sonido de error y el motivo.
7. Pasa diez turnos con F5. Esperado: cada turno dice el número y, si hay avisos, los más importantes, sin atropellarse.
8. Adopta un rasgo y pierde otro, con su confirmación.
9. Pulsa F7 y F8. Esperado: qué falta para la era siguiente y consejos.

### Fase social

Empieza otra partida con un inicio avanzado en la era antigua.

1. Abre «Asentamientos y economía» y recorre las secciones.
2. Encarga un edificio. Esperado: el formulario dice cada opción con su coste y «Oír qué pasará» funciona.
3. Abre «Investigación» y pon una tecnología en la cola.
4. Busca una tecnología por texto.
5. Promulga una ley.
6. Propón un tratado a otro pueblo y escucha la respuesta.
7. Abre «Avisos», fíltralos y marca uno como leído.
8. Responde a una decisión pendiente, si aparece.
9. Abre el «Explorador del universo» y baja tres niveles. Esperado: cada lugar dice distancia y dirección en palabras.
10. Avanza veinticinco turnos con F9. Esperado: se detiene ante un aviso importante y no inunda de voz.

### Guardar, cargar y opciones

1. Guarda con F6. Esperado: sonido y frase.
2. Abre el menú de la partida con Escape y vuelve al menú principal.
3. Elige «Continuar». Esperado: la partida en el mismo turno.
4. En «Opciones», baja el volumen de la música. Esperado: se nota al momento.
5. Cambia de pack de sonidos y recorre «Aprender los sonidos». Esperado: cada sonido suena y se dice qué significa; las guías suenan igual en los dos packs.
6. Prueba la voz del narrador con tu nombre.
7. Abre «Acerca de» y recorre sus opciones.

## Interfaz nativa

Repite las mismas tareas. Además comprueba:

1. Con Tabulador se llega a todos los controles, en un orden lógico.
2. Cada lista, cuadro de texto y botón dice su nombre al recibir el foco.
3. Las letras de acceso con Alt llevan al control que anuncian y no se repiten en una misma pantalla.
4. En las tablas, flecha derecha e izquierda leen las columnas, y Control más un número lee la columna pedida.
5. Al moverse por una lista, la fila se oye una sola vez.
6. El cuadro de detalles cambia al cambiar de fila y se puede leer línea a línea.
7. Ctrl+H dice la ayuda del control enfocado.
8. La tecla Aplicaciones abre el menú de acciones.
9. Al cerrar un diálogo, el foco vuelve a donde estaba.
10. Escape cierra una lista desplegable abierta antes que el diálogo.
11. La barra de menús se abre con Alt y cada elemento dice su atajo.
12. Los resultados de las órdenes se oyen y quedan en el historial de mensajes.
13. Durante una descarga, el progreso se puede consultar y cancelar.
14. Con el modo de alto contraste de Windows, el texto se sigue leyendo.
15. Ninguna tecla del lector deja de funcionar: modo exploración, lista de elementos, lectura continua.

## Editor de mods

1. Abre el editor. Esperado: el foco cae en la lista de secciones.
2. Crea un mod nuevo y rellena sus datos.
3. Crea una ley. Esperado: cada campo dice su etiqueta; Ctrl+H explica el campo.
4. Rellena un campo de referencia desde su lista desplegable.
5. Añade una entrada a una tabla con F4.
6. Pulsa F5 con un error a propósito, por ejemplo una referencia a algo que no existe. Esperado: el problema aparece en una lista e Intro lleva al elemento.
7. Guarda con Ctrl+S y vuelve a abrir el mod. Esperado: está todo igual.
8. Copia un elemento del juego original y cámbialo.
9. Escribe una traducción con Ctrl+T.
10. Prueba el mod en el juego con F9.

## Hoja de resultados

Copia esta tabla una vez por combinación.

| Dato | Valor |
|---|---|
| Fecha | |
| Quién prueba | |
| Versión del juego | |
| Lector de pantalla y versión | |
| Windows | |
| Interfaz | |

| Bloque | Resultado | Notas |
|---|---|---|
| Arranque y menú principal | | |
| Partida nueva | | |
| Fase biológica | | |
| Fase social | | |
| Guardar, cargar y opciones | | |
| Comprobaciones de la interfaz nativa | | |
| Editor de mods | | |

Fallos encontrados, uno por línea, con el paso, lo que se esperaba y lo que se oyó:

- 
