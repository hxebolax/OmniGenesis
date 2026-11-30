# Manual de OmniGénesis

OmniGénesis es un juego de estrategia y simulación por turnos para Windows. Empiezas con la química de un mundo joven y, si todo va bien, acabas dirigiendo una civilización que cruza galaxias. Está pensado desde el principio para jugarse sin ver la pantalla: con lector de pantalla o con la voz de Windows, y solo con el teclado o con un mando.

Este manual se recorre por encabezados. Cada capítulo es independiente: no hace falta leerlo en orden.

## Qué vas a encontrar

- Una sola partida continua, sin reinicios al cambiar de era. Tu especie, tus asentamientos, tu historia y tus tratados siguen contigo de la primera era a la última.
- Doce eras: cosmogénesis, evolución, sociedades primitivas, civilizaciones antiguas y medievales, industrialización, era contemporánea, orbital, interplanetaria, interestelar, galáctica, intergaláctica y trascendencia.
- Ninguna partida es igual a otra: el universo, los nombres, los sucesos y los rivales salen de una semilla al azar.
- Sin final obligatorio. Las victorias son objetivos que eliges tú, y una derrota no termina la partida si queda alguien que recoja el legado.
- La guerra nunca es necesaria para progresar.
- Dos interfaces que ofrecen exactamente lo mismo: una hablada, como un audiojuego, y una nativa, con ventanas de Windows.
- Español e inglés, con voces de narrador en los dos idiomas, y preparado para añadir más idiomas.
- Mods, un editor accesible para crearlos, y componentes descargables: idiomas, voces, sonidos, música y mods.
- Funciona entero sin conexión a internet.

## Requisitos

- Windows 10 u 11 de 64 bits.
- Un lector de pantalla abierto (NVDA o JAWS) o, si no lo hay, la voz de Windows.
- Auriculares o altavoces. El juego se puede jugar con el sonido apagado: todo lo que suena también se dice.
- Para las voces neuronales del narrador, un procesador con AVX2. Si el tuyo no lo tiene, las frases las dice tu lector de pantalla y no pierdes nada del juego.

## Instalar y abrir el juego

El juego es portable: no se instala.

1. Descomprime el archivo ZIP en una carpeta donde puedas escribir, por ejemplo en Documentos.
2. Abre la carpeta y ejecuta `OmniGenesis.exe`.
3. Espera a oír «OmniGénesis. Menú principal».

Todo lo tuyo se guarda dentro de la carpeta del juego, en `data`: partidas, opciones, mods y registros. Para llevarte el juego a otro equipo, copia la carpeta entera.

## Las dos interfaces

El juego tiene dos formas de presentarse. Las dos tienen las mismas pantallas, las mismas acciones y los mismos textos.

### Interfaz hablada

Una ventana que enseña en letras grandes lo último que se ha dicho. El juego habla por tu lector de pantalla, cada cosa tiene su sonido y todo se maneja con menús: flechas, Intro y Escape. Es la interfaz de serie.

### Interfaz nativa

Una ventana de Windows con listas, cuadros de texto, botones y una barra de menús. Lo que hay en la ventana lo lee tu lector de pantalla por sí mismo; la voz del juego solo dice lo que el lector no puede saber, como el resultado de una orden o los avisos del turno.

### Cambiar de interfaz

1. En el menú principal, entra en «Opciones».
2. Entra en «General».
3. Cambia «Interfaz del juego».
4. Cierra el juego y vuelve a abrirlo.

También puedes forzar una interfaz al abrir el juego añadiendo `--hablada` o `--nativa` a la línea de órdenes.

## Primer arranque

La primera vez, el juego hace tres preguntas:

1. Tu nombre. El narrador lo usará para dirigirse a ti. Puedes dejarlo vacío.
2. Cómo quieres que te trate: en masculino, en femenino o en neutro.
3. Qué interfaz prefieres.

Todo se puede cambiar después en «Opciones».

## Cómo se juega

### El tiempo va por turnos

Tú decides y el tiempo solo avanza cuando pasas el turno. No hay prisa ni límites de tiempo. Lo que dura un turno depende de la era: millones de años al principio y un año en las eras modernas.

### El menú principal

- «Continuar»: sigue con tu última partida.
- «Partida nueva».
- «Cargar partida».
- «Cómo se juega»: ayuda rápida, teclas y este manual.
- «Aprender los sonidos».
- «Opciones».
- «Mods».
- «Componentes y actualizaciones».
- «Acerca de».
- «Salir».

### El centro de mando

Durante la partida todo sale del centro de mando. Es un menú cuyo título dice el turno, la fecha y la era. Contiene:

- «Pasar al turno siguiente».
- «Decisiones pendientes», cuando hay alguna.
- «Situación», «Avisos» y «Qué hacer ahora».
- Las secciones del juego. Cuando hay muchas, se agrupan por áreas: «Asentamientos y economía», «Vida y ecología», «Ciencia y tecnología», «Gobierno y sociedad», «Diplomacia, defensa y automatización», «Universo y espacio» e «Historia, progreso y objetivos».
- «Avanzar varios turnos», «Avance automático», «Guardar la partida» y «Menú de la partida».

Con el avance automático (F10) el tiempo pasa solo, un turno cada pocos segundos. Se detiene con cualquier tecla, y también solo, igual que el avance de varios turnos (F9): cuando empieza algo grave en tu pueblo, cuando una crisis te pide decidir o cuando llega una narración. Lo que ya venía pasando (una escasez que continúa, por ejemplo) no lo detiene otra vez, y las desgracias de otros pueblos tampoco. Al detenerse dice en qué turno y por qué; si completa los turnos pedidos, resume lo ocurrido. En «Opciones», «Juego», «Qué detiene el avance de varios turnos» eliges entre cinco niveles: cualquier aviso; lo importante que empieza, las decisiones y lo crítico; solo lo crítico que empieza y las crisis que piden decidir (de serie); solo las decisiones; o nada. La velocidad del avance automático se cambia en el mismo sitio.

Las secciones aparecen cuando tienen sentido. Al principio solo verás las de la vida; las naves no aparecen hasta que tu civilización se acerca al espacio.

### Las tablas

Casi todas las secciones son una tabla: una fila por cosa (un asentamiento, una tecnología, un tratado) y varias columnas. En cada fila puedes:

- Oír la fila entera.
- Recorrer sus columnas una a una.
- Abrir la explicación completa, que dice también el porqué de cada cifra.
- Abrir sus acciones: lo que puedes hacer con ella.

Algunas acciones no dependen de una fila, como «Fundar un asentamiento». Son las acciones generales de la tabla.

### Los formularios

Cuando una orden necesita datos, se abre un formulario: un campo por línea y, al final, «Aceptar». Cada campo tiene su ayuda. Muchos formularios ofrecen «Oír qué pasará», que dice el resultado previsto antes de confirmar.

Si una acción no se puede hacer, el juego dice por qué y qué falta.

### Avisos

Al terminar cada turno el juego dice lo más importante, con un tope para no inundarte. Todo queda en la sección «Avisos», donde puedes repasarlo, filtrarlo por importancia y marcarlo como leído. Los avisos iguales del mismo turno se agrupan.

### Decisiones

A veces el juego te pide una decisión: un suceso, una crisis, una propuesta. Están en «Decisiones pendientes». Una decisión nueva detiene el avance de varios turnos según el nivel que hayas elegido en las opciones; una que ya conocías no lo vuelve a detener. Si no decides en un plazo, se aplica la opción de serie que el suceso declara. Solo dos decisiones detienen siempre el tiempo hasta que respondes: la extinción de tu linaje y la derrota.

### La ayuda siempre a mano

- La ayuda de cada opción, cada acción y cada campo se oye con una tecla. Consulta el documento de teclas.
- «Progreso de era» dice qué falta exactamente para la era siguiente.
- «Qué hacer ahora» propone los pasos más útiles según tu situación.

## Tutorial: tus primeros turnos

### Crear la partida

1. En el menú principal, elige «Partida nueva».
2. Deja «Dónde empieza» en «Campaña completa: desde el origen de la vida».
3. En «Mundo natal» elige «Mundo oceánico templado»: es el más amable.
4. Deja lo demás como está y baja hasta «Empezar la partida».
5. Escucha la introducción. Puedes saltarla.

### Elegir la cuna de la vida

1. En el centro de mando, entra en «Hábitats».
2. Recorre los hábitats. La explicación de cada uno dice cuánta energía química, luz y calor ofrece.
3. En uno con buena energía, abre sus acciones y elige la de elegir la cuna.
4. Elige la fuente de energía. Si un hábitat apenas tiene energía de esa clase, el juego lo dirá y no te dejará.
5. Pasa turnos hasta que aparezcan los primeros replicadores. El juego te avisa.

### Adoptar rasgos

Tu linaje acumula variación genética cada turno, más cuanta más población tiene. Esa variación se gasta en rasgos.

1. Entra en «Linaje y rasgos».
2. Recorre los rasgos. La explicación de cada uno dice su coste, lo que aporta, lo que cuesta mantenerlo y, si no se puede adoptar, qué falta.
3. Adopta primero lo básico: replicación, membrana y un metabolismo.
4. Pasa turnos y repite.

Cada rasgo tiene un coste de energía permanente. Un linaje con muchos rasgos que no usa vive peor. Puedes perder un rasgo que ya no te sirve.

### Extenderse a otros hábitats

1. En «Hábitats», abre la explicación de un hábitat vecino: dice tu aptitud allí, factor a factor.
2. Si es buena, usa la acción de migrar y elige qué parte de tu población va.

Vivir en varios hábitats te protege de las catástrofes. «Clima y amenazas naturales» avisa con tiempo de impactos, glaciaciones y erupciones.

### Llegar a tener mente

Para que nazcan los primeros clanes tu linaje necesita cognición, socialidad, manipulación y comunicación. Hay más de un camino: una mente individual o una mente colonial. «Progreso de era» te dice en cada momento qué niveles te faltan.

Si tu linaje se extingue pero quedan parientes, el juego te deja continuar con un descendiente.

### Tus primeros clanes

Cuando tu especie cruza el umbral, sus poblaciones más numerosas se convierten en clanes. El centro de mando gana secciones nuevas.

1. Entra en «Asentamientos» y abre la explicación de tu primer campamento: población, necesidades y carencias con su causa.
2. Abre «Construir». Cada edificio dice su coste, lo que produce y lo que falta para poder encargarlo.
3. Entra en «Investigación» y elige qué estudiar.
4. Cuando tengas gente de sobra, funda un segundo asentamiento desde el primero: los colonos y sus provisiones salen de él.
5. Entra en «Gobierno» y «Leyes» cuando «Progreso de era» te lo pida.

## Las eras

Cada era declara condiciones materiales, sociales y tecnológicas para entrar en ella, a menudo con varias rutas alternativas. Nunca es una fecha ni un contador. Las cifras exactas se consultan en «Progreso de era», que marca cada condición como cumplida o dice cuánto falta.

Una civilización también puede retroceder si pierde lo que la sostiene, y recuperarse después. Cada pueblo lleva su propia era: conviven niveles distintos.

### Cosmogénesis y abiogénesis

Eliges el mundo y la cuna de la vida, y acompañas la química prebiótica hasta los primeros replicadores. Para pasar a la evolución hace falta un ecosistema que se sostenga solo: tu linaje con replicación, membrana y un metabolismo, población suficiente y al menos otro linaje vivo.

### Evolución biológica

Genomas abstractos, metabolismo, simbiosis, depredación, enfermedades, extinciones, multicelularidad y cognición. Orientas los rasgos con sus costes y compites por los hábitats. Para pasar a las sociedades hace falta una especie con capacidad social y cognitiva suficiente, por la ruta de la mente individual o por la de la mente colonial.

### Sociedades primitivas

Clanes, fuego, lenguaje, herramientas, migración, agricultura y domesticación. Asignas trabajo, exploras, almacenas y negocias. Para pasar a la era antigua hacen falta asentamientos estables, un gobierno y una base de conocimientos. Hay rutas de pueblos agricultores, de pastores y navegantes, y de ciudad única.

### Civilizaciones antiguas y medievales

Ciudades, estados, leyes, religiones, escritura, moneda, rutas y fortificaciones. Para industrializarte hacen falta capacidad institucional y productiva: por la ruta del estado manufacturero o por la de la potencia comercial.

### Industrialización

Máquinas, minería, ferrocarril, electricidad, urbanización, clases sociales, sindicatos y contaminación. Para pasar a la era contemporánea hacen falta energía, educación y población capaces de sostener tecnología avanzada.

### Era contemporánea y digital

Computación, comunicaciones, medicina, automatización, energía nuclear y política global. Para pasar a la era orbital hacen falta cohetes, una plataforma de lanzamiento y lanzamientos con éxito.

### Era orbital

Cohetes, satélites, estaciones, soporte vital y basura orbital. Para pasar a la era interplanetaria hace falta una presencia permanente: estaciones habitadas con una logística fiable, o un primer asentamiento en otro mundo.

### Era interplanetaria

Colonias, asteroides, hábitats, minería, terraformación y ascensores espaciales. Para pasar a la era interestelar hacen falta colonias pobladas y autónomas y una misión más allá de tu sistema.

### Era interestelar

Sondas, naves generacionales, primer contacto y fronteras. Para pasar a la era galáctica hace falta una red de varios sistemas con rutas estables, o una federación de mundos.

### Era galáctica

Federaciones, sectores, crisis mayores y megaestructuras. Para pasar a la era intergaláctica hacen falta muchos sistemas, una megaestructura terminada y energía a gran escala.

### Era intergaláctica

Otras galaxias, viajes inmensos, órdenes que tardan en llegar y regiones que se vuelven autónomas. Para pasar a la trascendencia hace falta un dominio en otra galaxia o el dominio de lo posbiológico.

### Era de trascendencia

Mentes digitales, civilizaciones de máquinas e ingeniería estelar. Eliges un camino: continuidad biológica, integración, transformación o expansión. No hay final obligatorio.

## Los sistemas del juego

### Vida y ecología

Cada hábitat tiene temperatura, luz, energía química, humedad, nutrientes y una capacidad de carga. La aptitud de un linaje en un hábitat sale de comparar sus rasgos con esas condiciones, y el juego la explica factor a factor.

En las eras sociales la sección «Ecología» enseña la salud de cada región: contaminación, degradación y biodiversidad. La industria contamina; la contaminación daña la salud de la gente y reduce lo que la tierra regenera. Puedes restaurar y proteger hábitats, y más adelante terraformar mundos, despacio y con riesgo.

### Población

La población se cuenta por edades: jóvenes, adultos y mayores. Crece o mengua según el alimento, el agua, la salud, el bienestar y el soporte vital. Cada carencia tiene una consecuencia explicada. La gente migra entre tus asentamientos y los asentamientos crecen de campamento a aldea, pueblo, ciudad y metrópolis.

### Economía y déficits

Los edificios transforman entradas en salidas con el trabajo de la gente. Nada aparece de la nada: todo sale de un yacimiento, de una receta o de un intercambio. Los yacimientos se agotan; los renovables se regeneran si el hábitat está sano.

Cuando algo falta, «Economía» enseña los déficits arriba y la acción de explicar el déficit dice de dónde viene y qué herramientas tienes para corregirlo. En la hacienda fijas impuestos, repartes el gasto público y gestionas crédito y deuda. Gastar sin respaldo trae inflación.

### Infraestructura

Construir lleva turnos, materiales y gente. Los materiales se pagan según avanza la obra. Las obras se paran, con su motivo, si falta algo. Los edificios se desgastan, se reparan y se desmantelan recuperando parte. Desbloquear una tecnología no crea edificios: hay que construirlos.

Cada asentamiento tiene redes de energía, agua, comunicaciones y transporte. Si la energía no alcanza, los edificios rinden menos y el juego dice cuál es el cuello de botella.

Si no sabes por dónde empezar, en cada asentamiento hay una acción «Qué conviene construir aquí»: un consejero propone las obras que cubrirían lo que falta (energía, lo que la gente necesita, vivienda), con el motivo de cada una, y puedes encargarlas desde ahí. Las minas y los pozos dicen en su explicación de qué yacimiento viven: el de su región o, con menos rendimiento, el de una región vecina libre.

Con el tiempo aprendes a construir edificios mejores que hacen el mismo trabajo: la granja sustituye al campo de cultivo, el alto horno a la fundición. Desde ese momento los antiguos rinden menos. En la lista de edificios de un asentamiento, la acción «Modernizar» sustituye los de un tipo por su sucesor más moderno, todos a la vez o los que digas. Los antiguos siguen trabajando hasta que el nuevo está listo, la obra tarda menos que una nueva y, al terminar, recuperas parte de los materiales de los antiguos. «Qué conviene construir aquí» también propone estas modernizaciones.

Ningún recurso depende solo de un yacimiento. Para cada cosa que sale de una mina o de un pozo hay otro edificio que la obtiene en cualquier región: da menos y gasta más, pero no se agota. Por ejemplo, la planta de crudo sintético hace petróleo con carbón y agua, la planta de biogás hace gas con restos de cosecha, y la planta de recuperación saca tierras raras de roca corriente. Si tu mundo no tiene un yacimiento, o lo has agotado, búscalos en la lista de edificios.

### Rutas

Las rutas llevan recursos entre asentamientos: por tierra, mar, aire, órbita, entre planetas y entre estrellas. Tienen capacidad y tiempo de viaje, y la mercancía en tránsito existe de verdad. Una ruta se puede interrumpir por una guerra, una crisis o un tratado roto. Una colonia que depende de una ruta sufre cuando se corta y se recupera cuando se restablece.

### Ciencia en cuatro pasos

Una tecnología pasa por cuatro pasos visibles:

1. Conocimiento: se investiga con los puntos que producen los edificios de ciencia y la gente educada.
2. Prototipo: consume materiales y puede exigir un edificio.
3. Producción industrial: exige capacidad de industria.
4. Adopción social: avanza poco a poco según la educación, las leyes y la desigualdad.

El árbol tecnológico es una lista por eras y ramas. La ficha de cada tecnología dice sus prerrequisitos directos e indirectos y lo que desbloquea. Hay búsqueda por texto y una acción que dice la ruta hasta una tecnología. Algunas tecnologías se excluyen entre sí, y un colapso puede hacer que se olviden.

### Política

Eliges gobierno entre muchos, cada uno con ventajas, costes y tensiones según el contexto: ninguno es la solución universal. Promulgas leyes, que gustan a unos grupos de interés y molestan a otros. La legitimidad, la corrupción y la estabilidad cambian con lo que haces. Hay protestas, reformas, elecciones, sucesiones, golpes, secesiones y guerras civiles. «Efectos sobre tu civilización» dice de dónde sale cada modificador.

### Diplomacia

Antes de negociar hace falta contacto y, con otras especies, aprender a entenderse. Propones tratados con una cesta de lo que ofreces y lo que pides, y el juego te dice honestamente qué aceptaría el otro. Hay tratados de comercio, fronteras, no agresión, defensa, alianza, federación, vasallaje y más. Romper un tratado deja memoria: lo recuerdan el otro y quienes lo vieron. Las demás civilizaciones negocian y pelean entre ellas sin ti.

### Conflictos, siempre opcionales

Reclutas fuerzas de tierra, mar, aire y espacio con gente real de tu población. Cuentan la moral, la preparación, los suministros, el terreno y la sorpresa. El informe de cada batalla explica el resultado factor a factor. Perder la capital no te elimina si conservas algo. Puedes rendirte, pedir la paz o no entrar nunca en guerra.

Las demás civilizaciones también pueden declarar guerras, entre ellas y contra ti, pero nunca sin motivo ni por sorpresa. Las más belicosas atacan a quien ven débil, a quien les disputa una tierra, a quien rompió una promesa o a la rival que les quita el primer puesto. Antes concentran tropas, y te llega un aviso: si refuerzas tus defensas o mejoras la relación, desisten. Quien empieza una guerra busca una parte del vecino, no borrarlo: cuando la tiene, deja de avanzar y ofrece la paz a cambio de quedarse con lo tomado. Si prefieres no preocuparte de esto, al crear la partida elige «Mundo en paz» en «Guerras de las demás civilizaciones»: entonces solo hay guerra si la declaras tú.

Al dar la orden de atacar puedes marcar «Dirigir yo la batalla, ronda a ronda». Entonces, cuando el ejército llega, la batalla no se resuelve de golpe: cada turno se combate una ronda y tú eliges en «Batallas que diriges» si sigues combatiendo, cargas, resistes o te retiras. Cargar hace la ronda más sangrienta para los dos bandos; resistir, menos. Si pasas el turno sin elegir, decide tu comandante. Una batalla que espera tu decisión cuenta como decisión pendiente y se abre con F4.

### Exploración y niebla

Lo que tu pueblo sabe no es lo que hay. El «Explorador del universo» solo enseña lo conocido, con su incertidumbre: los valores estimados se afinan al estudiar. Va por niveles: universo, galaxia, sistema, cuerpo, región y asentamientos. Cada lugar dice su distancia y su dirección en palabras. No hay ningún mapa gráfico que haga falta.

Las anomalías y las señales pueden ser falsos positivos. Estudiarlas tiene riesgo y recompensa.

### Diseño de naves y misiones

Diseñas naves por componentes: casco, propulsión, energía, combustible, sensores, comunicaciones, soporte vital, carga y más. El juego valida el diseño y explica cada problema, por ejemplo cuánta potencia falta. Hay plantillas para no empezar de cero.

Una misión se planifica antes de lanzarla: el juego dice si es viable, cuánto tarda, qué consume y, si no es viable, por qué. Una nave sin combustible, potencia o soporte vital suficientes no sale.

La física del viaje se elige al crear la partida: simplificada, clásica (con combustible, ventanas de lanzamiento y retardos) o de ciencia ficción.

### Colonización

Colonizar no es pulsar un botón. Eliges destino con su evaluación explicada, envías una expedición con colonos reales y suministros, y la colonia nace dependiendo de lo que le mandes. En mundos hostiles necesita soporte vital. Una colonia puede fallar; se puede reforzar, evacuar y rescatar.

Al fundar una colonia o enviar refuerzos, la casilla «Llevar la carga recomendada» reparte la bodega de las naves entre víveres, agua, componentes, materiales y medicinas sin vaciar el asentamiento de origen; F1 sobre la casilla lee las cantidades. Debajo tienes tres cargas a mano para añadir otros recursos o cambiar una cantidad.

### Megaestructuras

Proyectos por fases con recursos reales, mantenimiento y riesgo: anillos orbitales, ascensores espaciales, enjambres de Dyson y otros. El juego marca cuáles son físicamente plausibles y cuáles especulativos.

### Dominios y escala intergaláctica

Cuando tu civilización es muy grande, agrupas asentamientos lejanos en dominios que se gobiernan en conjunto, sin perder ni duplicar gente. A los dominios les das una política general. Con la distancia, las órdenes tardan en llegar y los dominios divergen: pueden pedir autonomía o independizarse.

### Trascendencia

En la última era eliges un camino entre varios, cada uno con requisitos, costes y efectos distintos. Ninguno es una victoria obligatoria.

### Crisis

Sequías, epidemias, crisis financieras, colapsos ecológicos y amenazas mayores. Siempre avisan antes. Puedes prepararte gastando recursos y, cuando llegan, elegir entre varias respuestas. «Crisis y riesgos» dice qué se está gestando y por qué. Al crear la partida eliges su frecuencia.

### Automatización y gobernadores

Puedes delegar asentamientos, sectores, investigación, comercio, exploración, logística, flotas y diplomacia. Cada política de automatización tiene:

- Un presupuesto por turno que no puede superar.
- Permisos por acción, todos apagados al crearla.
- Prioridades y excepciones.
- Una vista previa de lo que haría, sin hacerlo.
- Un historial de lo que ha hecho y por qué.

Lo que ordenas a mano prevalece: un gobernador no deshace tus decisiones.

### Objetivos y victorias

Las victorias son opcionales: científica, cultural, diplomática, económica, ecológica, militar y de supervivencia. Las eliges al crear la partida y las puedes cambiar. Al lograr una, el juego lo anota y sigues jugando.

Cada victoria, y el camino que elijas en la era de trascendencia, tiene su cierre: una voz lo cuenta y se abre un menú con tres opciones. «Leer la crónica de tu civilización» resume en una página las eras que has cruzado con su turno, lo logrado y los momentos que marcaron tu historia. «Seguir jugando» vuelve a la partida. «Guardar y volver al menú principal» la guarda y sale. Nada termina la partida por ti.

### Derrota y continuación

Si tu pueblo lo pierde todo pero existe un pueblo heredero, de tu misma especie o escindido del tuyo, puedes continuar con él. La historia solo termina cuando no queda nadie.

## Guardar y cargar

- La partida se guarda sola cada pocos turnos, en la ranura «autoguardado».
- Guardas a mano desde el centro de mando o desde el «Menú de la partida».
- «Guardar con otro nombre» crea una ranura nueva.
- Cada guardado conserva copias de seguridad de los anteriores. Si un archivo se daña, el juego carga la copia y te lo dice.
- Las partidas apuntan con qué mods se guardaron. Si al cargar son distintos, el juego te avisa.

## Opciones

Las opciones se abren desde el menú principal y desde el «Menú de la partida». Cada cambio se aplica y se guarda al momento.

{{OPCIONES}}

Todas las opciones tienen efecto. «Cifras grandes» decide si se dice «3 millones» o el número completo; «Número de autoguardados» conserva varios guardados automáticos seguidos (autoguardado, autoguardado_2...); «Bajar la música y el ambiente mientras habla la voz» se puede quitar; y «Detalle del registro» sirve para buscar un fallo.

## Sonidos y música

### Aprender los sonidos

En el menú principal y en el «Menú de la partida» está «Aprender los sonidos»: todos los sonidos del juego por grupos, con su nombre y lo que significa.

### Packs de sonidos

El juego trae dos packs con exactamente los mismos sonidos: el sintetizado y el grabado. Se cambia en «Opciones», «Sonido y música», o en «Aprender los sonidos». Las guías de orientación suenan igual en todos los packs.

### Tu propia música

La música se organiza por momentos. Cada momento es una carpeta dentro de `data/musica`. Cualquier archivo de audio que pongas en una de esas carpetas entra en la rotación. En «Qué música suena» eliges solo la generada, solo la tuya o las dos mezcladas.

El documento «Sonidos y música» tiene la lista completa de archivos y carpetas.

## El narrador y tu nombre

Las introducciones de cada era y otras frases las dice un narrador con voz neuronal, en español o en inglés. Las frases que llevan tu nombre o el de tu pueblo se generan en tu equipo la primera vez y después se reutilizan.

- En «Opciones», «Narración», puedes apagar la narración.
- «Cómo se pronuncia tu nombre» sirve para escribirlo como suena si la voz lo dice mal.
- «Probar la voz del narrador» genera una frase de prueba.
- «Estado de la voz neuronal del narrador», en «Opciones», dice si el motor de voz está instalado y funcionando. El motor no viene con el juego porque ocupa unos 95 megas: se instala desde «Componentes y actualizaciones», «Componentes», sección «Voces». Mientras no esté, el narrador usa las frases ya grabadas y tu lector de pantalla dice las demás; si pruebas la voz sin tenerlo, el juego te ofrece ir a instalarlo.
- Además de las introducciones, las voces cuentan los hitos de tu historia, dan consejo (la consejera científica, el consejero militar, la diplomática) y explican cada sección la primera vez que la abres. Como mucho suena una por turno. Se regulan con «Hitos narrados», «Consejeros» y «Frecuencia de la narración», y el tutorial hablado con «Tutorial activo».
- En «Cómo se juega» están «Voces del juego», para oír todas las frases, «Volver a oír las explicaciones» y «Tutoriales», con guías paso a paso que recuerdan por dónde ibas.

Si el motor de voz no está instalado o tu procesador no lo admite, las frases las dice tu lector de pantalla.

## Mods y componentes

- «Mods» lista los mods instalados. Puedes activar y desactivar sin borrar nada, cambiar el orden en que se cargan («Cargar antes» y «Cargar después»), instalar desde un archivo ZIP, exportar, desinstalar y abrir el editor.
- El juego trae incluida una gran expansión, «Horizontes», que empieza desactivada: actívala en «Mods» si quieres mucho más contenido (tecnologías, edificios, especies, sucesos encadenados, escenarios).
- «Avisos de contenido» lista las claves de efectos de los mods que ningún sistema del juego conoce.
- Los mods son solo datos: el juego nunca ejecuta código de un mod.
- Un mod con errores se rechaza entero, con una explicación, y el juego sigue sin él.
- «Componentes y actualizaciones» descarga, solo cuando tú lo pides, idiomas, voces, guías, packs de sonidos, música, mods y escenarios. Cada componente se puede instalar, actualizar y desinstalar.

La guía «Crear mods» explica el formato y el editor.

## Actualizaciones

El juego puede mirar al arrancar si hay una versión nueva. Nunca instala nada sin preguntarte.

1. En el menú principal, entra en «Componentes y actualizaciones».
2. Elige «Buscar una versión nueva del juego».
3. Si hay una, el juego dice sus novedades y pregunta.
4. Si aceptas, la descarga, comprueba su firma y su huella, se cierra, la instala y se vuelve a abrir.

Tus partidas, opciones, mods y música no se tocan. Si algo falla, se deja todo como estaba.

## Datos protegidos

En el juego compilado, el contenido, las opciones, los mods y las partidas se guardan en un formato protegido que detecta cualquier cambio hecho a mano. Para modificar contenido se usa el editor de mods, que lee y escribe ese formato.

## Avisar de un fallo

1. Cuando notes algo raro, pulsa F12. Deja una marca en el registro en ese momento.
2. Entra en «Opciones», «Registro para informar de fallos».
3. Elige «Comprimir el registro de esta sesión».
4. Envía el archivo ZIP, que queda en `data/exportaciones`, por la página de incidencias del proyecto, contando qué hacías.

El registro no contiene datos personales ni rutas de tu equipo.

## Preguntas frecuentes

### El juego no habla

Comprueba que tu lector de pantalla está abierto. Si no usas lector, en «Opciones», «Voz y lector de pantalla», pon «Quién habla» en la voz de Windows.

### No oigo sonidos

En «Opciones», «Sonido y música», comprueba «Sonido activado» y «Volumen general». El juego funciona también sin tarjeta de sonido.

### Mi población no crece

Abre la explicación del asentamiento: dice qué carencia lo frena y su causa.

### No sé qué hacer

Abre «Qué hacer ahora» y «Progreso de era».

### He perdido una partida

Carga la ranura «autoguardado» o deja que el juego recupere la copia de seguridad.

## Licencias y créditos

- El juego es software libre con licencia MIT. Autor: Héctor J. Benítez Corredera.
- Las voces neuronales usan el motor Phonon, con licencia Creative Commons de uso no comercial.
- Los sonidos grabados son de dominio público (CC0); cada pack lleva su archivo de créditos.
- Los sonidos y la música de serie los genera el propio juego.

Si el juego te gusta, en «Acerca de» está «Invítame a un café».
