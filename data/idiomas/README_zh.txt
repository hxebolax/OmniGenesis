《万象创世》的语言文件

这里的每个文件夹都是一种语言。添加语言只需创建其文件夹：不必改动游戏代码。

语言文件夹里有什么
  idioma.json     该语言的自称与其代码。示例：
                  {"nombre": "简体中文", "codigo": "zh"}
  textos/         一个或多个 JSON 文件，格式如下：
                  {"textos": {"西班牙语原文": "译文"}}
  mods/           可选。各模组提供的翻译，格式相同。

工作原理
  西班牙语是源语言：西语原文就是键。若缺少某项翻译，游戏会显示西语原文。
  花括号中的占位符，如 {nombre} 或 {n}，须原样复制到译文中。
  性别标记，如 Bienvenid[o|a|e]，在不需要该区分的语言中可以去掉。

如何添加语言（从源码运行）
  1. python herramientas/i18n/nuevo_idioma.py fr Français
  2. 翻译 traduccion/fr/pendientes 中的批次，并将结果放入
     traduccion/fr/hechos。
  3. python herramientas/i18n/lotes.py fr juntar
  4. python herramientas/i18n/fusionar.py fr --instalar
  该语言会出现在“选项”、“常规”、“语言”中。

各语言的录制语音位于 data/voces/<代码>，手册位于 data/docs/<代码>。
若某语言没有这些内容，游戏会使用屏幕阅读器的语音，并显示英语或西班牙语手册。

完整指南见 docs/desarrollo/TRADUCCION.md。
