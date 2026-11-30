# Editor de mods de OmniGénesis

El editor sirve para crear y modificar mods y escenarios sin escribir archivos a mano. Es un programa aparte del juego, con ventanas de Windows que lee tu lector de pantalla.

## Abrir el editor

- Desde el juego: en «Mods», abre las acciones generales y elige «Abrir el editor de mods».
- Desde la carpeta del juego: ejecuta `EditorOmniGenesis.exe`.
- Desde el código fuente: ejecuta `editor.bat`.

## La ventana

La ventana tiene tres partes, que se recorren con Tabulador:

1. La lista de secciones: leyes, tecnologías, edificios, eventos y las demás.
2. La lista de elementos de la sección elegida.
3. El formulario del elemento elegido, con un campo por cada dato.

Cada campo tiene su etiqueta y una letra de acceso. Ctrl+H dice para qué sirve el campo enfocado.

## Crear un mod

1. En el menú «Archivo», elige «Nuevo mod», o pulsa Ctrl+Mayús+N.
2. Escribe su identificador, con minúsculas, cifras y guion bajo, y su nombre.
3. Pulsa Ctrl+D para completar los datos del mod: versión, autor, descripción y de qué otros mods depende.
4. Elige una sección en la lista de secciones.
5. Pulsa Ctrl+N para crear un elemento y rellena su formulario.
6. Pulsa Ctrl+S para guardar.

## Los campos

| Clase de campo | Cómo se rellena |
|---|---|
| Texto | Se escribe |
| Número | Se escribe; el editor avisa si no es un número |
| Sí o no | Casilla |
| Opción | Lista desplegable |
| Referencia | Lista desplegable con todo lo que existe: del juego, de otros mods y del tuyo |
| Varias referencias | Lista de casillas |
| Tabla de nombre y número | Una línea por entrada, con la forma `clave = número`; F4 añade una entrada eligiéndola de una lista |
| Lista de textos | Uno por línea |
| Listas de objetos | Un botón abre su propio editor; donde no hay formulario específico, un cuadro de texto en JSON con mensajes de error claros |

Los datos que el formulario no conoce se conservan en «Otros campos, en JSON».

## Copiar del juego original

Para cambiar algo del juego, tráelo a tu mod:

1. En el menú «Elemento», elige «Copiar del juego original», o pulsa Ctrl+J.
2. Elige el elemento.
3. Si conservas su identificador, tu versión sustituye a la del juego. Si le pones otro, se añade como elemento nuevo.

## Comprobar el mod

F5 revisa todo el mod: campos obligatorios, tipos, identificadores repetidos y referencias a cosas que no existen. Los problemas salen en una lista; Intro sobre uno lleva al elemento que falla.

## Traducciones

Ctrl+T abre las traducciones del mod. El editor reúne los textos traducibles, que son los nombres, las descripciones y los textos de eventos, y te deja escribir su traducción para cada idioma.

## Voces y sonidos

- Ctrl+G exporta el guion de las frases narradas del mod, para generar sus voces.
- Ctrl+Mayús+A añade un sonido al mod.

## Probar en el juego

F9 guarda el mod, lo comprueba y abre el juego con él.

## Guardar y formato protegido

El editor guarda siempre en el formato protegido que usa el juego compilado. Puedes pedir además una copia legible para depurar. Si abres un mod escrito a mano, al guardarlo se convierte y el original se aparta con la extensión `.json.original`.

El guardado es atómico: si algo falla a medias, el mod anterior queda intacto. Si el mod tiene errores graves, el editor pregunta antes de guardar.

## Editar el contenido del juego

El editor puede abrir también el contenido de serie del juego, en el modo «Editar el juego base», y avisa con claridad de que estás cambiando el juego y no un mod. Lo recomendable es no usarlo: un mod que sustituye elementos consigue lo mismo y se puede desactivar.

## Activar y desactivar mods

Ctrl+M abre la lista de mods instalados para activarlos o desactivarlos sin borrar nada.

## Exportar

En el menú «Archivo», «Exportar a ZIP», o Ctrl+E, crea un archivo para compartir el mod.

## Parches de elementos del juego

Un parche cambia solo unos campos de un elemento del juego, sin copiarlo entero: el resto sigue siendo el del juego aunque cambie en una versión nueva.

1. Elige la sección y, en el menú «Elemento», «Crear parche de un elemento del juego», o pulsa Ctrl+P.
2. Elige el elemento. Se abre el editor de parches de la sección, en JSON.
3. Rellena las operaciones que necesites: `poner`, `anadir`, `fusionar` y `quitar`. Las que dejes vacías no se guardan.
4. Acepta. Si un parche no se puede aplicar, el editor dice por qué y no lo guarda.

«Editar los parches de esta sección», o Ctrl+Mayús+P, vuelve a abrirlos. «Comprobar» (F5) revisa también los parches y las claves de efectos que el juego no conoce.
