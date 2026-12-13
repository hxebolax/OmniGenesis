# 内容模式

由 `herramientas/generar_docs.py` 根据 `omnigenesis/nucleo/datos.py` 生成。请勿手工编辑。

每个内容文件都声明其 `seccion` 与一个 `elementos` 列表。以下是各分区的字段。字段与分区名保留西班牙语，因为它们是游戏读取的标识符。

## eras

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `orden` | entero | 是 |
| `fase` | opcion: biologica, social | 是 |
| `anios_por_turno` | entero | 是 |
| `condiciones` | lista | 否 |
| `retroceso` | lista | 否 |
| `narracion` | largo | 否 |

## recursos

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `categoria` | opcion: primario, intermedio, consumo, servicio, energia, conocimiento, logistica, exotico | 是 |
| `valor_base` | decimal | 是 |
| `era_minima` | ref → eras | 否 |
| `perecedero` | decimal | 否 |
| `almacenable` | si_no | 否 |
| `sustituye_a` | refs → recursos | 否 |
| `unidad` | texto | 否 |

## rasgos

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `grupo` | texto | 是 |
| `nivel_max` | entero | 否 |
| `coste_variacion` | decimal | 是 |
| `coste_energia` | decimal | 否 |
| `requiere` | mapa_ref → rasgos | 否 |
| `incompatible` | refs → rasgos | 否 |
| `efectos` | mapa | 否 |
| `etapa` | entero | 否 |
| `requiere_alguna` | mapa_ref → rasgos | 否 |

## habitats

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `medio` | opcion: acuatico, terrestre, aereo, subterraneo | 是 |
| `temperatura` | decimal | 否 |
| `luz` | decimal | 否 |
| `quimica` | decimal | 否 |
| `humedad` | decimal | 否 |
| `nutrientes` | decimal | 否 |
| `capacidad` | decimal | 否 |
| `estabilidad` | decimal | 否 |
| `yacimientos` | mapa_ref → recursos | 否 |
| `terreno` | texto | 否 |
| `ambiente` | texto | 否 |

## edificios

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `categoria` | texto | 是 |
| `era_minima` | ref → eras | 是 |
| `requiere_tec` | refs → tecnologias | 否 |
| `coste` | mapa_ref → recursos | 否 |
| `turnos` | entero | 是 |
| `trabajadores` | decimal | 否 |
| `entradas` | mapa_ref → recursos | 否 |
| `salidas` | mapa_ref → recursos | 否 |
| `mantenimiento` | mapa_ref → recursos | 否 |
| `energia` | decimal | 否 |
| `efectos` | mapa | 否 |
| `requiere_yacimiento` | ref → recursos | 否 |
| `contaminacion` | decimal | 否 |
| `medio` | texto | 否 |
| `unico` | si_no | 否 |
| `obsoleto_por` | ref → edificios | 否 |

## tecnologias

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era` | ref → eras | 是 |
| `rama` | texto | 是 |
| `tipo` | opcion: basica, aplicada | 是 |
| `coste` | decimal | 是 |
| `requiere` | refs → tecnologias | 否 |
| `requiere_alguna` | refs → tecnologias | 否 |
| `requiere_edificio` | ref → edificios | 否 |
| `prototipo` | mapa_ref → recursos | 否 |
| `industria` | decimal | 否 |
| `efectos` | mapa | 否 |
| `excluye` | refs → tecnologias | 否 |
| `especulativa` | si_no | 否 |
| `obsoleta` | refs → tecnologias | 否 |

## gobiernos

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era_minima` | ref → eras | 是 |
| `requiere_tec` | refs → tecnologias | 否 |
| `efectos` | mapa | 否 |
| `sucesion` | opcion: herencia, eleccion, consejo, fuerza, consenso, algoritmo | 否 |
| `tensiones` | mapa | 否 |
| `periodo_electoral` | entero | 否 |

## leyes

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `ambito` | texto | 是 |
| `era_minima` | ref → eras | 是 |
| `requiere_tec` | refs → tecnologias | 否 |
| `efectos` | mapa | 否 |
| `apoyos` | mapa | 否 |
| `excluye` | refs → leyes | 否 |
| `coste_legitimidad` | decimal | 否 |

## grupos

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era_minima` | ref → eras | 是 |
| `intereses` | mapa | 否 |
| `peso_base` | decimal | 否 |

## componentes

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `tipo` | opcion: casco, propulsion, energia, combustible, sensores, comunicaciones, soporte_vital, carga, proteccion, ciencia, armamento, colonizacion, habitat | 是 |
| `requiere_tec` | refs → tecnologias | 否 |
| `masa` | decimal | 是 |
| `volumen` | decimal | 否 |
| `potencia` | decimal | 否 |
| `calor` | decimal | 否 |
| `coste` | mapa_ref → recursos | 否 |
| `tripulacion` | decimal | 否 |
| `atributos` | mapa | 否 |
| `fisica` | opcion: clasica, simplificada, ficcion | 否 |

## unidades

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `dominio` | opcion: tierra, mar, aire, espacio | 是 |
| `era_minima` | ref → eras | 是 |
| `requiere_tec` | refs → tecnologias | 否 |
| `coste` | mapa_ref → recursos | 否 |
| `fuerza` | decimal | 是 |
| `defensa` | decimal | 否 |
| `suministro` | mapa_ref → recursos | 否 |
| `personal` | decimal | 否 |
| `turnos` | entero | 否 |

## megaestructuras

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era_minima` | ref → eras | 是 |
| `requiere_tec` | refs → tecnologias | 否 |
| `fases` | lista | 是 |
| `mantenimiento` | mapa_ref → recursos | 否 |
| `efectos` | mapa | 否 |
| `riesgo` | decimal | 否 |
| `especulativa` | si_no | 否 |
| `ambito` | opcion: cuerpo, sistema, galaxia, universo | 否 |
| `sonido` | texto | 否 |

## crisis

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era_minima` | ref → eras | 是 |
| `era_maxima` | ref → eras | 否 |
| `ambito` | texto | 是 |
| `condiciones` | lista | 否 |
| `probabilidad` | decimal | 否 |
| `avisos` | entero | 否 |
| `duracion` | entero | 否 |
| `efectos` | mapa | 否 |
| `respuestas` | lista | 否 |
| `senal` | largo | 否 |
| `fin_de_era` | si_no | 否 |
| `sonido` | texto | 否 |
| `musica` | texto | 否 |

## eventos

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era_minima` | ref → eras | 否 |
| `era_maxima` | ref → eras | 否 |
| `condiciones` | lista | 否 |
| `peso` | decimal | 否 |
| `opciones` | lista | 否 |
| `unico` | si_no | 否 |
| `ambito` | texto | 否 |
| `sonido` | texto | 否 |

## anomalias

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era_minima` | ref → eras | 否 |
| `donde` | texto | 否 |
| `peso` | decimal | 否 |
| `riesgo` | decimal | 否 |
| `recompensas` | mapa | 否 |
| `falso_positivo` | decimal | 否 |
| `estudio` | decimal | 否 |
| `sonido` | texto | 否 |

## escenarios

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era` | ref → eras | 是 |
| `semilla` | entero | 否 |
| `ajustes` | objeto | 否 |
| `inicio` | objeto | 否 |
| `objetivos` | lista | 否 |
| `prueba` | si_no | 否 |
| `narracion` | ref → narracion | 否 |
| `musica` | texto | 否 |
| `sonido` | texto | 否 |

## especies

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `rasgos` | mapa_ref → rasgos | 是 |
| `medio` | texto | 否 |
| `tipo` | opcion: biologica, sintetica, exotica | 否 |

## perfiles_ia

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `pesos` | mapa | 是 |
| `rasgos` | textos | 否 |

## nombres

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `silabas` | textos | 否 |
| `patrones` | textos | 否 |
| `lista` | textos | 否 |

## ajustes

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `valores` | objeto | 是 |

## tutorial

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `era` | ref → eras | 否 |
| `pasos` | lista | 是 |

## narracion

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `texto` | largo | 是 |
| `voz` | texto | 否 |
| `grupo` | texto | 否 |
| `prioridad` | entero | 否 |
| `una_vez` | si_no | 否 |
| `hito` | objeto | 否 |

## victorias

| 字段 | 类型 | 必填 |
|---|---|---|
| `id` | texto | 是 |
| `nombre` | texto | 是 |
| `descripcion` | largo | 否 |
| `condiciones` | lista | 是 |
