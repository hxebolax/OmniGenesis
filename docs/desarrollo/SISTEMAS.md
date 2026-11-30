# Estado de los sistemas

Qué está implementado, qué a medias, qué falta y qué está bloqueado, a fecha de la versión 0.1.0. Un sistema está implementado cuando tiene lógica real, integración, persistencia, pantalla accesible, documentación y pruebas.

## Sistemas del núcleo

| Sistema | Estado | Qué falta |
|---|---|---|
| Universo procedural | Implementado | Los ajustes del grupo `universo` no se leen: el código usa constantes |
| Biología | Implementado | Afinar el ritmo jugando |
| Ecología | Implementado | Nada conocido |
| Población | Implementado | Equilibrio probado solo en la era antigua |
| Economía | Implementado | Carga de rutas con un solo recurso desde el formulario |
| Infraestructura | Implementado | Nada conocido |
| Logística | Implementado | Bloqueo de rutas por patrullas, en integración |
| Tecnología | Implementado | Alinear los costes entre los cuatro archivos de tecnologías |
| Modificadores | Parcial | Sumar efectos de megaestructuras en curso, satélites y dominios, en integración |
| Política | Implementado | Un solo disparador de secesión y guerra civil, en integración |
| Crisis | Implementado | Ajustar cantidades a la escala real |
| Eventos | Implementado | Ajustar cantidades; alinear un evento con los tipos de misión |
| Diplomacia | Implementado | La cesta del formulario no ofrece ceder asentamientos ni tributo |
| Inteligencia artificial | Parcial | No coloniza, no legisla ni hace megaproyectos todavía; en integración |
| Automatización | Implementado | Nada conocido |
| Conflictos | Parcial | Sin orden ni pantalla para dirigir batallas por rondas |
| Ingeniería | Implementado | Nada conocido |
| Misiones | Implementado | El ataque espacial desde una misión no tiene prueba propia |
| Exploración | Implementado | Ningún edificio declara aún capacidad de observación |
| Colonización | Implementado | Nada conocido |
| Megaestructuras | Implementado | Nada conocido |
| Dominios y trascendencia | Implementado | Una facción nacida de un dominio independiente: por comprobar con IA y política |
| Eras | Parcial | Falta su archivo de pruebas y demostrar que todas son alcanzables |
| Creación de partidas | Parcial | Los inicios avanzados en eras espaciales nacen sin gente ni energía suficientes |
| Victoria y derrota | Parcial | Falta su archivo de pruebas propio |
| Estadísticas | Implementado | Nada conocido |
| Guardado | Implementado | Ninguna migración que probar todavía |
| Contenido y mods | Implementado | Nada conocido |
| Datos protegidos | Implementado | Decidir si los JSON de audio se protegen también |

## Presentación e interfaces

| Parte | Estado | Qué falta |
|---|---|---|
| Capa de presentación común | Implementado | Nombres cuidados para las claves internas de efectos |
| Pantallas de los sistemas | Implementado | Toda orden tiene pantalla; «ver el lugar» de un aviso no salta a la pantalla del asentamiento |
| Menús generales | Implementado | Nada conocido |
| Interfaz hablada | Implementado | Atajos fijos; avance automático con F10 |
| Interfaz nativa | Parcial | En finalización; ver su informe |
| Editor de mods | Parcial | En finalización; ver su informe |
| Tutorial guiado dentro del juego | Parcial | Tutoriales paso a paso con condiciones (dos de serie) e hitos narrados; falta una guía por era |

## Audio y servicios

| Parte | Estado | Qué falta |
|---|---|---|
| Voz por el lector | Implementado | Prueba manual con cada lector |
| Mezclador y packs | Implementado | Que alguien escuche los packs |
| Pack grabado | Implementado | Tres ambientes son sintetizados de relleno; revisión de oído |
| Música por momentos | Implementado | Que alguien la escuche |
| Narrador en español | Implementado | Revisar la pronunciación |
| Narrador en inglés | Pendiente | Depende de la traducción de la narración |
| Opciones | Implementado | Todas las visibles tienen efecto (una prueba lo comprueba); se retiraron cuatro que no se podían cumplir |
| Actualizador | Implementado | Sin probar contra GitHub ni con el juego compilado |
| Componentes | Implementado | Sin probar con un catálogo publicado |
| Gestor de mods | Implementado | Nada conocido |

## Distribución y calidad

| Parte | Estado | Qué falta |
|---|---|---|
| Compilación para Windows | Pendiente | Herramientas escritas; sin compilar todavía |
| Traducción al inglés de los textos del juego | Pendiente | Solo están los manuales y los mods de ejemplo |
| Rendimiento medido | Pendiente | Falta `RENDIMIENTO.md` con medidas reales |
| Accesibilidad con lector real | Bloqueado | Necesita a una persona que ejecute el protocolo manual |
