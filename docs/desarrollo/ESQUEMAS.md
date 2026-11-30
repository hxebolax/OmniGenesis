# Esquemas del contenido

Generado por `herramientas/generar_docs.py` a partir de `omnigenesis/nucleo/datos.py`. No lo edites a mano.

Cada archivo de contenido declara su `seccion` y una lista de `elementos`. Estos son los campos de cada sección.

## eras

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `orden` | entero | sí |
| `fase` | opcion: biologica, social | sí |
| `anios_por_turno` | entero | sí |
| `condiciones` | lista | no |
| `retroceso` | lista | no |
| `narracion` | largo | no |

## recursos

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `categoria` | opcion: primario, intermedio, consumo, servicio, energia, conocimiento, logistica, exotico | sí |
| `valor_base` | decimal | sí |
| `era_minima` | ref → eras | no |
| `perecedero` | decimal | no |
| `almacenable` | si_no | no |
| `sustituye_a` | refs → recursos | no |
| `unidad` | texto | no |

## rasgos

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `grupo` | texto | sí |
| `nivel_max` | entero | no |
| `coste_variacion` | decimal | sí |
| `coste_energia` | decimal | no |
| `requiere` | mapa_ref → rasgos | no |
| `incompatible` | refs → rasgos | no |
| `efectos` | mapa | no |
| `etapa` | entero | no |
| `requiere_alguna` | mapa_ref → rasgos | no |

## habitats

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `medio` | opcion: acuatico, terrestre, aereo, subterraneo | sí |
| `temperatura` | decimal | no |
| `luz` | decimal | no |
| `quimica` | decimal | no |
| `humedad` | decimal | no |
| `nutrientes` | decimal | no |
| `capacidad` | decimal | no |
| `estabilidad` | decimal | no |
| `yacimientos` | mapa_ref → recursos | no |
| `terreno` | texto | no |
| `ambiente` | texto | no |

## edificios

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `categoria` | texto | sí |
| `era_minima` | ref → eras | sí |
| `requiere_tec` | refs → tecnologias | no |
| `coste` | mapa_ref → recursos | no |
| `turnos` | entero | sí |
| `trabajadores` | decimal | no |
| `entradas` | mapa_ref → recursos | no |
| `salidas` | mapa_ref → recursos | no |
| `mantenimiento` | mapa_ref → recursos | no |
| `energia` | decimal | no |
| `efectos` | mapa | no |
| `requiere_yacimiento` | ref → recursos | no |
| `contaminacion` | decimal | no |
| `medio` | texto | no |
| `unico` | si_no | no |
| `obsoleto_por` | ref → edificios | no |

## tecnologias

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era` | ref → eras | sí |
| `rama` | texto | sí |
| `tipo` | opcion: basica, aplicada | sí |
| `coste` | decimal | sí |
| `requiere` | refs → tecnologias | no |
| `requiere_alguna` | refs → tecnologias | no |
| `requiere_edificio` | ref → edificios | no |
| `prototipo` | mapa_ref → recursos | no |
| `industria` | decimal | no |
| `efectos` | mapa | no |
| `excluye` | refs → tecnologias | no |
| `especulativa` | si_no | no |
| `obsoleta` | refs → tecnologias | no |

## gobiernos

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era_minima` | ref → eras | sí |
| `requiere_tec` | refs → tecnologias | no |
| `efectos` | mapa | no |
| `sucesion` | opcion: herencia, eleccion, consejo, fuerza, consenso, algoritmo | no |
| `tensiones` | mapa | no |
| `periodo_electoral` | entero | no |

## leyes

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `ambito` | texto | sí |
| `era_minima` | ref → eras | sí |
| `requiere_tec` | refs → tecnologias | no |
| `efectos` | mapa | no |
| `apoyos` | mapa | no |
| `excluye` | refs → leyes | no |
| `coste_legitimidad` | decimal | no |

## grupos

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era_minima` | ref → eras | sí |
| `intereses` | mapa | no |
| `peso_base` | decimal | no |

## componentes

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `tipo` | opcion: casco, propulsion, energia, combustible, sensores, comunicaciones, soporte_vital, carga, proteccion, ciencia, armamento, colonizacion, habitat | sí |
| `requiere_tec` | refs → tecnologias | no |
| `masa` | decimal | sí |
| `volumen` | decimal | no |
| `potencia` | decimal | no |
| `calor` | decimal | no |
| `coste` | mapa_ref → recursos | no |
| `tripulacion` | decimal | no |
| `atributos` | mapa | no |
| `fisica` | opcion: clasica, simplificada, ficcion | no |

## unidades

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `dominio` | opcion: tierra, mar, aire, espacio | sí |
| `era_minima` | ref → eras | sí |
| `requiere_tec` | refs → tecnologias | no |
| `coste` | mapa_ref → recursos | no |
| `fuerza` | decimal | sí |
| `defensa` | decimal | no |
| `suministro` | mapa_ref → recursos | no |
| `personal` | decimal | no |
| `turnos` | entero | no |

## megaestructuras

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era_minima` | ref → eras | sí |
| `requiere_tec` | refs → tecnologias | no |
| `fases` | lista | sí |
| `mantenimiento` | mapa_ref → recursos | no |
| `efectos` | mapa | no |
| `riesgo` | decimal | no |
| `especulativa` | si_no | no |
| `ambito` | opcion: cuerpo, sistema, galaxia, universo | no |
| `sonido` | texto | no |

## crisis

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era_minima` | ref → eras | sí |
| `era_maxima` | ref → eras | no |
| `ambito` | texto | sí |
| `condiciones` | lista | no |
| `probabilidad` | decimal | no |
| `avisos` | entero | no |
| `duracion` | entero | no |
| `efectos` | mapa | no |
| `respuestas` | lista | no |
| `senal` | largo | no |
| `fin_de_era` | si_no | no |
| `sonido` | texto | no |
| `musica` | texto | no |

## eventos

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era_minima` | ref → eras | no |
| `era_maxima` | ref → eras | no |
| `condiciones` | lista | no |
| `peso` | decimal | no |
| `opciones` | lista | no |
| `unico` | si_no | no |
| `ambito` | texto | no |
| `sonido` | texto | no |

## anomalias

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era_minima` | ref → eras | no |
| `donde` | texto | no |
| `peso` | decimal | no |
| `riesgo` | decimal | no |
| `recompensas` | mapa | no |
| `falso_positivo` | decimal | no |
| `estudio` | decimal | no |
| `sonido` | texto | no |

## escenarios

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era` | ref → eras | sí |
| `semilla` | entero | no |
| `ajustes` | objeto | no |
| `inicio` | objeto | no |
| `objetivos` | lista | no |
| `prueba` | si_no | no |
| `narracion` | ref → narracion | no |
| `musica` | texto | no |
| `sonido` | texto | no |

## especies

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `rasgos` | mapa_ref → rasgos | sí |
| `medio` | texto | no |
| `tipo` | opcion: biologica, sintetica, exotica | no |

## perfiles_ia

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `pesos` | mapa | sí |
| `rasgos` | textos | no |

## nombres

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `silabas` | textos | no |
| `patrones` | textos | no |
| `lista` | textos | no |

## ajustes

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `valores` | objeto | sí |

## tutorial

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `era` | ref → eras | no |
| `pasos` | lista | sí |

## narracion

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `texto` | largo | sí |
| `voz` | texto | no |
| `grupo` | texto | no |
| `prioridad` | entero | no |
| `una_vez` | si_no | no |
| `hito` | objeto | no |

## victorias

| Campo | Tipo | Obligatorio |
|---|---|---|
| `id` | texto | sí |
| `nombre` | texto | sí |
| `descripcion` | largo | no |
| `condiciones` | lista | sí |
