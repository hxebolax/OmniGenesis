OMNIGÉNESIS MODS

A mod adds or changes game content: laws, events, technologies, buildings, species, scenarios,
names, translations... A mod is data only. The game never runs code from a mod.

WHERE THEY ARE
  Each mod is a folder inside data\mods. It contains:
    mod.json      Who it is: name, version, author, which other mods it depends on.
    contenido     What it adds, in files with the same format as the game's own.
    idiomas       Its translations, one folder per language (en, pt...).

HOW TO USE THEM
  In the game, Options, Mods: turn them on and off, see the load order and, if a mod has errors,
  read why it is not loaded. Changes take effect when the game restarts.
  To install a mod someone gave you as a ZIP: Options, Mods, Install from a file.
  To download the published ones: main menu, Components and updates, Components, Mods.

HOW TO MAKE THEM
  With the game's editor (EditorOmniGenesis.exe), which works with a screen reader, checks the
  mod and saves it in the format the game accepts.
  In the compiled game mods are not written by hand: they are saved with the editor.

THE EXAMPLES
  ejemplo_leyes        Four new laws. The simplest template.
  ejemplo_escenario    A scenario and a list of names. It depends on the previous one.

IF A MOD FAILS
  It does not break the game or your saves: it is skipped and the reason is given in Options, Mods.
  When you load a game saved with other mods, the game tells you the differences.
