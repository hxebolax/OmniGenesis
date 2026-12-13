# 为《万象创世》制作模组

模组会为游戏添加或更改内容：法律、事件、技术、建筑、物种、场景、名称、翻译。模组只是数据：游戏永远不会执行模组中的代码。

## 两种制作方式

- 使用模组编辑器：它支持屏幕阅读器，会校验模组并以游戏支持的格式保存。这是推荐方式，也是编译版游戏中唯一可用的方式。它有专门的手册：“模组编辑器”。
- 若你从源码运行游戏，也可以用手工方式，配合文本编辑器。适合学习格式与调试。

## 模组的位置

每个模组都是 `data/mods` 下的一个文件夹，以模组标识符命名。其中包含：

- `mod.json`：清单文件。
- `contenido`：它添加的内容，文件格式与游戏自身相同。
- `idiomas`：它的翻译，每种语言一个文件夹。
- `sonidos` 与 `voces`：可选。

游戏自带两个示例模组：最简单的 `ejemplo_leyes`，以及依赖它的 `ejemplo_escenario`。

## 清单文件

`mod.json` 说明模组的身份：

```
{
	"id": "ejemplo_leyes",
	"nombre": "Leyes de ejemplo",
	"version": "1.0",
	"autor": "Tu nombre",
	"descripcion": "Cuatro leyes nuevas.",
	"requiere_juego": "0.1.0",
	"dependencias": [],
	"conflictos": [],
	"cargar_despues_de": []
}
```

| 字段 | 用途 |
|---|---|
| `id` | 标识符：小写字母、数字与下划线。与文件夹名相同 |
| `nombre`、`autor`、`descripcion` | 在模组界面中读到的内容 |
| `version` | 模组版本 |
| `requiere_juego` | 游戏的最低版本 |
| `dependencias` | 必须启用后才能加载本模组的模组 |
| `conflictos` | 无法与之共存的模组 |
| `cargar_despues_de` | 若存在，必须在本模组之前加载的模组 |

## 内容

`contenido` 文件夹中的每个文件声明一个分区与一个元素列表：

```
{
	"formato": 1,
	"seccion": "leyes",
	"elementos": [
		{
			"id": "ejemplo_leyes.descanso_semanal",
			"nombre": "Descanso semanal",
			"descripcion": "Un día de cada siete no se trabaja.",
			"ambito": "trabajo",
			"era_minima": "antigua",
			"efectos": {"bienestar": 0.06, "produccion_industria": -0.04},
			"apoyos": {"trabajadores": 0.3, "industriales": -0.3},
			"coste_legitimidad": 0.02
		}
	]
}
```

### 替换或添加

- 与游戏元素具有相同 `id` 的元素会替换它。
- 具有新 `id` 的元素会被添加。

请为你的标识符加上模组前缀与一个点，例如 `ejemplo_leyes.descanso_semanal`。这样就不会与游戏或其他模组冲突。

### 补丁：只更改一部分

替换会复制整个元素：若游戏在新版本中更改了它，你的副本仍保留旧内容。若只想改动某个细节，请使用**补丁**。分区文件除 `elementos` 之外或以其替代，可以带一个 `parches` 列表：

```json
{"formato": 1, "seccion": "eras", "parches": [
	{"id": "antigua",
	 "poner": {"anios_por_turno": 25},
	 "anadir": {"condiciones": [{"ruta": "Mi ruta", "todas": [{"tipo": "gobierno_formado"}]}]},
	 "fusionar": {"efectos": {"produccion_agricultura": 0.05}},
	 "quitar": {"requiere": ["algo"]}}
]}
```

- `poner` 替换某个字段。
- `anadir` 在列表字段末尾追加。
- `fusionar` 为映射字段添加或更改键。
- `quitar` 从列表中移除值，或从映射中移除键。

元素必须存在于游戏或之前加载的模组中，结果仍须符合模式；否则模组会被拒绝并附说明。“地平线”模组就用补丁为古代时代添加了一条路径，并提高了事件频率。

### 名称与描述

用西班牙语书写。翻译按原文查找。

### 效果键

政体、法律、技术、特性与巨型结构的 `efectos` 字段会为文明累加修正项。最常用的键是：

- 产出：`produccion_agricultura`、`produccion_extraccion`、`produccion_industria`、`produccion_energia`、`produccion_ciencia`、`produccion_servicios`、`produccion_comercio`。
- 民众：`crecimiento`、`mortalidad`、`salud`、`educacion`、`bienestar`、`desigualdad`、`natalidad`、`longevidad`。
- 科学：`investigacion`、`investigacion_basica`、`investigacion_aplicada`、`adopcion`。
- 政体：`impuestos_eficiencia`、`corrupcion`、`legitimidad`、`estabilidad`、`capacidad_administrativa`、`autonomia`。
- 经济与工程：`comercio_capacidad`、`logistica`、`construccion`、`mantenimiento`、`contaminacion`、`almacenamiento`。
- 防务与关系：`militar_fuerza`、`militar_moral`、`militar_suministro`、`diplomacia`、`influencia`、`espionaje`。
- 太空：`exploracion`、`soporte_vital`、`habitabilidad`、`terraformacion`、`velocidad_naves`、`alcance_naves`、`capacidad_lanzamiento`。

取值 `0.06` 表示高出百分之六；负值表示更低。

若你写了游戏任何系统都不认识的键，模组仍会加载，但该键不起作用。游戏会在“模组”、“内容提示”菜单中提示，编辑器在校验（F5）时也会指出。在编辑器中，对效果字段按 F4 会列出有效键。

## 分区与字段

以下是模组可以填写的所有分区。每张表中，类型 `ref` 是另一分区元素的标识符，`refs` 是标识符列表，`mapa_ref` 是标识符与数字的表格。

{{ESQUEMAS}}

## 加载顺序

1. 首先加载游戏自身的内容。
2. 然后加载已启用的模组：先加载其他模组所依赖的；同等情况下按字母顺序。
3. 若两个模组更改了同一元素，后加载者胜出。
4. 你可以在“模组”界面用“在此之前加载”与“在此之后加载”更改该顺序。模组永远不会排在它所依赖的模组之前；若你尝试，游戏会说明为何不行。

## 模组的翻译

`idiomas/en/textos.json` 中放置你模组文本的英语翻译：

```
{
	"textos": {
		"Descanso semanal": "Weekly rest"
	}
}
```

其他语言请另建以其代码命名的文件夹。模组的翻译永远不会覆盖游戏的翻译。

## 校验

游戏在加载时校验每个模组：

- 每个元素是否具有必填字段，类型是否正确。
- 标识符是否有效且不重复。
- 所有引用是否存在。
- 依赖是否齐备，是否存在冲突。

有任何错误的模组会被整体拒绝，游戏继续在没有它的情况下运行。在“模组”菜单中，每个模组的说明会指出哪里失败。在编辑器中，F5 执行同样的校验，并跳转到出错的元素。

## 安装与分享

1. 在游戏中打开“模组”。
2. 打开通用操作，选择“从 ZIP 文件安装模组”。
3. 输入或粘贴文件路径。

要分享你的模组，请使用“导出为 ZIP”操作。

## 编译版游戏与手工编写的模组

编译版游戏只加载受保护格式的模组，即编辑器所写出的格式。若模组是手工编写的，请用编辑器打开并保存。

保护机制可防止随意编辑并检测损坏文件，并不是强加密。

## 将模组作为组件发布

游戏作者作为组件发布的模组会出现在“组件与更新”中，并从那里安装。若你希望自己的模组也被发布，请通过项目页面提交。技术流程见开发文档 `docs/desarrollo/PUBLICAR.md`。
