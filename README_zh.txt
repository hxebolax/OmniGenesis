万象创世
进化与文明模拟器：从生命的起源，一直到星系时代。
支持西班牙语、英语和简体中文，专为不看屏幕也能游玩而设计。版本 0.1.1。
用键盘或手柄操作，回合制，不必赶时间。

开始游玩
  运行 OmniGenesis.exe，无需安装。
  请先打开你的读屏软件（NVDA 或 JAWS）。
  如果没有读屏软件，游戏会用 Windows 自带的语音朗读。
  进入游戏后，按 F1 可听取当前界面的帮助。

两种界面
  朗读界面：由游戏朗读菜单并配上音效，像一部有声游戏，这是默认界面。
  原生界面：Windows 窗口，用列表和表格显示，由你的读屏软件朗读。
  两种界面功能相同。首次启动时选择，之后可在“选项－常规”中切换。

手册
  手册位于 data\docs\zh 文件夹，也可在游戏内“怎么玩”中打开：
    manual.html      完整手册，可按标题导航。
    teclas.html      两种界面和编辑器的全部按键。
    sonidos.html     如何更换音效、添加自己的音乐。
    mods.html        如何制作模组。
    editor.html      模组编辑器手册。
    novedades.html   各版本的变化。
  西班牙语和英语手册分别位于 data\docs\es 和 data\docs\en。

语言
  游戏会优先使用 Windows 的语言；如果没有对应语言，则使用英语。
  可在“选项－常规－语言”中选择。简体中文请选“简体中文”。

你自己的音乐
  把音频文件复制到 data\musica 下对应时机的文件夹，游戏会自动将其加入轮换。
  详见 sonidos.html。

模组与组件
  主菜单的“模组”可启用、停用、安装模组，或打开编辑器。
  制作模组请运行 EditorOmniGenesis.exe，它支持读屏软件。
  “组件与更新”可下载语言、语音、音效、音乐和模组，只有你主动操作时才会下载。

更新
  在主菜单打开“组件与更新”，选择“查找游戏新版本”。
  你的存档、选项、音乐和模组不会被改动。

遇到问题时
  游玩中若发现异常，按 F12 会在日志中打上时间标记。
  在“选项－故障报告日志”中可压缩本次会话的日志。
  请把该 ZIP 发给我们，并说明你当时在做什么：
    https://github.com/hxebolax/OmniGenesis/issues
    或通过 Mastodon：https://comunidad.nvda.es/@HXeBoLaX
  日志不包含个人信息，也不含你电脑上的路径。

你的文件
  data\partidas        存档。
  data\config          选项。
  data\mods            模组。
  data\musica          音乐，包括你自己添加的。
  data\exportaciones   导出的编年史和日志。
  如果把游戏转给别人，请不要附带 data\partidas 和 data\config。

运行要求
  64 位 Windows 10 或 Windows 11。

作者与许可
  Héctor J. Benítez Corredera。自由软件，MIT 许可证。
  神经语音库有其独立许可证，仅限非商业使用。
  如果你喜欢这款游戏，可在“关于”中请作者喝杯咖啡。
