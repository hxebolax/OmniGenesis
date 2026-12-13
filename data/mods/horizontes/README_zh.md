# 地平线：大扩张

“地平线”既是可供长时间游玩的大型扩展，也是学习制作万象创世模组的**参考模组**。它用到了游戏支持的全部内容分区。和所有模组一样，它只是数据，不包含也不执行任何代码。

在游戏的**模组**菜单中启用或停用。它与两个示例模组兼容。

## 增加了什么

| 分区 | 元素数 |
|---|---|
| anomalias（异常） | 61 |
| componentes（组件） | 60 |
| crisis（危机） | 31 |
| edificios（建筑） | 102 |
| escenarios（场景） | 14 |
| especies（物种） | 8 |
| eventos（事件） | 155 |
| gobiernos（政体） | 10 |
| grupos（利益集团） | 6 |
| habitats（栖息地） | 8 |
| leyes（法律） | 43 |
| megaestructuras（巨型结构） | 22 |
| narracion（旁白） | 82 |
| nombres（姓名） | 4 |
| perfiles_ia（AI 性格） | 6 |
| rasgos（特性） | 32 |
| recursos（资源） | 12 |
| tecnologias（科技） | 126 |
| tutorial（教程） | 1 |
| unidades（单位） | 30 |
| victorias（胜利） | 20 |

- **新的产业链**，含十二种资源：盐、香料、玻璃、纸张、染料、烈酒、橡胶、肥料、生物材料、超导体、数据晶体和简并物质。
- **十二段长篇故事**（事件链），跨越多个时代：你在一个事件中的选择，决定下一个事件如何到来。
- **新危机**，其中三场为时代末期危机，都有预警、准备阶段和多种应对方式。
- **可玩物种**用于高级开局，以及挑战各异的**场景**。
- **新政体、法律和利益集团**，各有优势，也各有矛盾。

## 它是怎么做的

这个模组不是手写的：由 `herramientas/generar_supermod.py` 根据 `herramientas/supermod/` 中的表格生成。想扩充内容，就往表格里加行，再运行生成器。若想通过阅读成品来学习，直接打开 `contenido/` 下的 JSON：那正是游戏读取的内容。

| 文件 | 能学到什么 |
|---|---|
| `mod.json` | 清单：标识、版本、最低游戏版本和加载顺序（`cargar_despues_de`）。 |
| `contenido/recursos.json` | 新资源，及其类别和替代哪种资源。 |
| `contenido/tecnologias.json` | 与游戏科技衔接的科技、互斥路线和推测性科技。 |
| `contenido/edificios.json` | 带配方的建筑（投入与产出）、效果、维护费和淘汰关系。 |
| `contenido/rasgos.json`、`habitats.json`、`especies.json` | 生命：有代价与补偿的特性、栖息地和物种。 |
| `contenido/gobiernos.json`、`leyes.json`、`grupos.json` | 社会：效果、矛盾、支持者和互斥法律。 |
| `contenido/eventos_sueltos.json` | 带条件的事件，以及有后果的选项。 |
| `contenido/eventos_cadenas.json` | 用标记串联的事件。 |
| `contenido/crisis.json` | 带预警、准备、每回合冲击、恢复和应对的危机。 |
| `contenido/componentes.json`、`megaestructuras.json`、`anomalias.json`、`unidades.json` | 太空与防御。 |
| `contenido/escenarios.json`、`victorias.json`、`narracion.json` | 场景、可选目标和旁白文本。 |
| `contenido/sustituye_*.json` | 如何整体替换游戏中的一个元素（相同 `id`）。 |
| `contenido/parche_*.json` | 如何用补丁只改一部分：例如给古代加一条路线，或改一个设置键。 |
| `contenido/nombres.json`、`tutorial.json`、`perfiles_ia.json` | 姓名库、数据化教程和 AI 性格。 |
| `idiomas/en/textos.json` | 英文译文：每条西班牙语原文对应一条译文。 |

## 怎样添加一项科技

新元素要有一个游戏中不存在的 `id`。按惯例，本模组的元素以 `hz_` 开头，避免与其他模组冲突：

```json
{"id": "hz_vidrio_soplado", "nombre": "Vidrio soplado", "descripcion": "...", "era": "antigua", "rama": "industria",
 "tipo": "aplicada", "coste": 130, "requiere": ["alfareria", "albanileria"], "efectos": {"produccion_industria": 0.03}}
```

`requiere` 指向游戏或本模组中的科技。如果写了不存在的科技，游戏会拒绝整个模组，并指出错误位置。

## 怎样替换游戏中的一个元素

与游戏元素**相同 `id`** 的元素会将其整体替换。请看 `contenido/sustituye_ley.json`：它是在游戏“好客法”的基础上多一个效果。必须复制完整元素，再修改想改的部分；不能只改单个字段。因此生成器每次都从当时游戏元素的副本出发。

## 怎样串联事件

一个事件用一项操作留下标记，下一个事件在条件中要求该标记：

```json
"efectos": [{"op": "bandera", "clave": "hz_c7_1", "valor": true}]
"condiciones": [{"tipo": "bandera", "clave": "hz_c7_1"}]
```

在条件中加 `"no": true` 则表示相反：要求该标记**不存在**。

## 更多信息

- 模组完整格式：`docs/desarrollo/MODS_FORMATO.md`。
- 模组制作指南（编辑器与手写两种方式）：`data/docs/zh/mods.html`。


## 模组内的音效、音乐与语音

“地平线”把用到的全部音频都放在自己的文件夹中；只有模组启用时，游戏才会加载。

| 文件夹或文件 | 内容 |
|---|---|
| `sonidos/sonidos.json` | 每个音效的说明：`id`、`nombre`、`descripcion`、`bus`（`avisos`、`interfaz` 或 `ambiente`）和 `bucle`。它们会出现在“学习音效”的“模组音效”组中。 |
| `sonidos/recetas.json` | 每个音效的合成配方（音符层、和弦、扫频、噪声……）。不需要录制任何东西。 |
| `sonidos/hz_*.ogg` | 已合成的音效。也可以使用你自己录制的 `.wav` 和 `.flac`。 |
| `musica/estilos.json` | 每个自定义音乐时机的风格（速度、音阶、层次……）和曲目数量。 |
| `musica/<时机>/*.ogg` | 曲目。放进该文件夹的任何音频都会加入对应时机的轮换。 |
| `voces/<语言>/<id>.ogg` | `contenido/narracion.json` 中每句旁白在每种语言下的语音。 |
| `voces/reparto_<语言>.json` | 分配给游戏已有语音的新角色（`papeles`），以及其显示名称（`nombres`）。 |

在内容中的用法：

- 事件、危机、异常、巨型结构或场景带有 `sonido` 字段，值为其提示音应使用的音效 `id`。
- 危机或场景带有 `musica` 字段，值为音乐时机名称（`musica/` 下的一个文件夹）。
- 栖息地带有 `ambiente` 字段，值为循环播放的音效。
- 旁白句子带有 `voz`（角色）和 `hito`（触发时机）：例如事件链某一步留下的标记、某场危机，或某座建成的巨型结构。

模组只能**添加**音效，不能替换游戏自带音效（那要用音效包），也不能替换导航提示。

如何全部重新生成：

```
python herramientas/generar_supermod.py            （内容、说明、配方、音效和音乐）
python herramientas/audio_de_mod.py horizontes voces   （西班牙语和英语语音；需要几分钟）
```
