# Registro de cambios

Todos los cambios visibles de OmniGénesis, por versión. Las novedades en lenguaje de usuario están en `data/docs/<idioma>/novedades.html`.

*English: this file lists every visible change per version. User-facing notes are in `data/docs/en/novedades.html`.*

## Versión 0.1.1 (sin publicar)

### Novedades

- Orden `modernizar_edificio` y acción «Modernizar» en la lista de edificios de cada asentamiento: sustituye los edificios de un tipo por su sucesor más moderno (campo `obsoleto_por`), todos o los que se digan. Los antiguos siguen trabajando hasta que el nuevo está listo, la obra tarda el 60 % de una nueva y al terminar se recupera el 60 % de los materiales de los antiguos. «Qué conviene construir aquí», el gobernador automático, el jugador automático y la IA rival la usan.
- Ningún recurso depende ya solo de un yacimiento. Edificios nuevos que funcionan en cualquier región, con menos rendimiento: cuadrilla de canteros de superficie (piedra) y balsa de decantación (arcilla) en la era antigua; planta de crudo sintético (petróleo) en la industrial; planta de biogás (gas) y planta de recuperación de tierras raras en la contemporánea; destilería de volátiles (volátiles y hielo) en la interplanetaria; colisionador de materia exótica en la interestelar.
- Dos rutas nuevas de cambio de era para las civilizaciones que no pueden colonizar mucho: «Un mundo volcado en las estrellas» hacia la era interestelar (una sola colonia poblada, dos grandes obras espaciales y dos misiones de sonda o interestelares) y «Una galaxia madura» hacia la trascendencia (una megaestructura galáctica, ocho sistemas con 2.000 habitantes, tres millones de habitantes y estabilidad). Ninguna pone plazos.
- «Estado de la voz neuronal del narrador» en Opciones: dice si el motor de voz está instalado, apagado, sin voces para el idioma o sin soporte del procesador y, si falta, lleva a instalarlo desde Componentes. «Probar la voz del narrador» hace lo mismo cuando no hay motor.
- Una sola copia del juego por carpeta de datos: al abrir una segunda se trae al frente la que ya está abierta y se avisa, en lugar de dejar que las dos se pisen las partidas.

### Correcciones

- El registro de la sesión decía «narrador neuronal activo» aunque faltara el modelo de voz. Ahora dice el estado real («sin modelo», «sin voces», «sin procesador», «fallo», «apagado» o «activo»).

### Rendimiento

- Turnos tardíos a la mitad de tiempo (medidas en `docs/desarrollo/RENDIMIENTO.md`). Sin cambiar ningún resultado: índice de rutas por asentamiento en la logística (antes se recorrían todas las rutas para cada ruta), orden de las eras, grupos de ajustes y estados de tecnología consultados sin búsquedas, lista de edificios disponibles con lo que depende solo de la facción resuelto una vez por pasada, y lo que no cambia dentro de un sistema calculado una vez por turno.
- Con cambio de comportamiento, solo para la IA rival: un rival con más de doce asentamientos atiende en cada pasada de obras la capital, la ciudad mayor y un tercio de los demás, que van rotando (ajustes `ia.piloto_ronda` e `ia.piloto_umbral_ronda`). Las partidas guardadas siguen valiendo; lo que hagan los rivales grandes a partir de ahí puede diferir de lo que habrían hecho con la versión anterior.

### Para quien hace mods

- `obsoleto_por` en un edificio es ahora también el destino de «Modernizar» (documentado en `MODS_FORMATO.md`). Ajustes nuevos en `infraestructura`: `recuperacion_modernizar` y `tiempo_modernizar`.
- Herramientas nuevas: `herramientas/perfil_tardio.py` y `herramientas/huellas_referencia.py`.

## Versión 0.1.0 - 2026-11-29

Primera versión.

### Novedades

- Núcleo determinista con 24 sistemas, órdenes, cronología y avisos.
- Campaña de doce eras con transiciones declaradas en datos, rutas alternativas y retroceso.
- Universo procedural bajo demanda y niebla de exploración.
- Capa de presentación común e interfaces hablada (pygame) y nativa (wxPython).
- Audio propio: voz por el lector, mezclador, pack sintetizado, pack grabado CC0, música por momentos y narrador con voces neuronales.
- Mods declarativos, gestor de mods, editor accesible y formato protegido de datos.
- Actualizador y componentes con manifiestos firmados con Ed25519.
- Guardado en SQLite con copias de seguridad, comprobación de integridad y migraciones.
- Registro de sesión sin rutas del equipo.
- Documentación de usuario y de desarrollo en español y en inglés.
- Avance automático en las dos interfaces (F10 en la hablada; atajo configurable en la nativa).
- Narración por hitos, consejeros y tutoriales paso a paso (sección de contenido `tutorial`).
- Expansión «Horizontes» incluida y desactivada de serie.
- Parches de mods (`poner`, `anadir`, `fusionar`, `quitar`) y aviso de claves de efectos desconocidas (`nucleo/vocabulario.py`).
- Familias de nombres y hábitats aportados por mods; megaproyectos disponibles desde la era de la primera megaestructura del contenido.
- Atajos de serie de la interfaz nativa: avisos Ctrl+B, cronología Ctrl+K, guardado rápido F6; entradas de menú para avance automático, guardado rápido, buscar, historial, tesoro y «dónde estoy».
- Opciones retiradas por no tener efecto: confirmaciones generales, dispositivo de salida, voz del narrador y unidades. El resto se han conectado.
- Varios autoguardados rotatorios (`general.num_autoguardados`).
- Una sola partida puede ir de la cosmogénesis a la trascendencia y ganar: se deshace el círculo cerrado de los nanomateriales y se añaden cuatro edificios que no dependen de yacimientos (mina de baja ley, horno de arco eléctrico, planta de reciclaje de agua y plantación forestal).
- Sin límite de tiempo: los yacimientos agotados conservan una veta pobre que rinde poco para siempre.
- Ruta nueva hacia la era interestelar para sistemas sin más mundos habitables («Civilización de hábitats orbitales»); los sistemas estelares cuentan cuando su colonia tiene 500 habitantes.
- Las crisis propias dependen de lo bien llevada que esté la civilización y dejan un respiro entre una y otra.
- El inicio en la era de evolución empieza con el antepasado de la especie.
- Las civilizaciones rivales se gobiernan con la misma lógica que un jugador competente y siguen su ritmo; ya no tienen ventaja al medir la salida del mundo natal.
- Las civilizaciones belicosas declaran guerras con motivo (vecino débil, tierra disputada, promesa rota, rivalidad), entre ellas y contra el jugador. Antes concentran tropas y avisan; toman una parte del vecino y firman la paz. Opción de partida «Guerras de las demás civilizaciones» con «Mundo en paz».
- El gobierno automático mantiene una defensa proporcionada a la amenaza, acepta la paz que le ofrecen y cede lo perdido para conservar el resto.
- Cierre de cada victoria y de la ascensión: frase narrada, crónica resumida de la civilización y elección entre seguir jugando o guardar y volver al menú.
- Cada perfil de civilización tiende a un camino de trascendencia distinto.
- Fundar colonia y enviar refuerzos: casilla «Llevar la carga recomendada» y tres cargas a mano.
- Mundos sin petróleo ni uranio: destilería de biocombustible, planta de bioplásticos y extractor de uranio del agua.
- Avance de varios turnos y automático: un aviso solo detiene cuando empieza; cinco niveles de interrupción; lo ajeno y lo informativo no detienen.
- Batallas dirigidas ronda a ronda; «Qué conviene construir aquí» en cada asentamiento.
- Gestor de mods: orden de carga («Cargar antes», «Cargar después»). Las doce eras se pueden elegir como inicio.
- El editor de mods deja idéntico un elemento que se abre y se guarda sin cambios.
- «Continuar» carga el guardado más reciente, también si es un autoguardado.
- Corregidos: capacidad industrial de las fábricas con el almacén lleno, pedidos de astillero que no se podían cancelar, pueblos que morían de sed por el orden de los pozos, crisis de soporte vital en la capital natal, linajes grandes que perdían siempre frente a los microbios, claves internas a la vista en varias pantallas y frases que quedaban en español en la versión inglesa.
- Verificación: tres partidas completas de la cosmogénesis a la ascensión jugadas por las pantallas (hablada pacífica, hablada con guerras y nativa con Horizontes). Informe en `docs/desarrollo/VERIFICACION.md`.
- Actualización y componentes probados de verdad con el juego compilado y contra GitHub (`docs/desarrollo/PRUEBA_ACTUALIZACION.md`). De esa prueba: el registro del instalador ya no nombra carpetas del equipo; los mods que vienen con el juego se ponen al día con él si se conservan; un componente de serie desinstalado queda como «no instalado»; el título de la ventana nativa cambia con cada turno; dos mods con el mismo identificador ya no se cargan los dos.

### Limitaciones conocidas

- Ritmo desigual entre eras según la semilla, y turnos lentos en las eras tardías.
- Sin orden para modernizar edificios; gas, petróleo y tierras raras sin alternativa al yacimiento.
- Prueba manual con NVDA y JAWS pendiente.
