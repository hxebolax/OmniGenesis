# OmniGénesis mod editor

The editor lets you create and modify mods and scenarios without writing files by hand. It is a separate program from the game, with Windows controls your screen reader reads.

## Opening the editor

- From the game: under "Mods", open the general actions and choose "Open the mod editor".
- From the game folder: run `EditorOmniGenesis.exe`.
- From source: run `editor.bat`.

## The window

The window has three parts, which you move through with Tab:

1. The list of sections: laws, technologies, buildings, events and the rest.
2. The list of items in the chosen section.
3. The form for the chosen item, with one field per piece of data.

Every field has its label and an access key. Ctrl+H tells what the focused field is for.

## Creating a mod

1. In the "File" menu, choose "New mod", or press Ctrl+Shift+N.
2. Type its identifier, with lowercase letters, digits and underscore, and its name.
3. Press Ctrl+D to complete the mod's data: version, author, description and which other mods it depends on.
4. Choose a section in the list of sections.
5. Press Ctrl+N to create an item and fill in its form.
6. Press Ctrl+S to save.

## The fields

| Kind of field | How it is filled in |
|---|---|
| Text | You type it |
| Number | You type it; the editor warns if it is not a number |
| Yes or no | Check box |
| Option | Drop-down list |
| Reference | Drop-down list with everything that exists: from the game, from other mods and from yours |
| Several references | List of check boxes |
| Table of name and number | One line per entry, in the form `key = number`; F4 adds an entry by choosing it from a list |
| List of texts | One per line |
| Lists of objects | A button opens their own editor; where there is no specific form, a JSON text box with clear error messages |

Data the form does not know about is kept under "Other fields, as JSON".

## Copying from the original game

To change something in the game, bring it into your mod:

1. In the "Item" menu, choose "Copy from the base game", or press Ctrl+J.
2. Choose the item.
3. If you keep its identifier, your version replaces the game's. If you give it another one, it is added as a new item.

## Checking the mod

F5 reviews the whole mod: required fields, types, repeated identifiers and references to things that do not exist. Problems are shown in a list; Enter on one takes you to the failing item.

## Translations

Ctrl+T opens the mod's translations. The editor gathers the translatable texts, which are names, descriptions and event texts, and lets you type their translation for each language.

## Voices and sounds

- Ctrl+G exports the script of the mod's narrated lines, to generate their voices.
- Ctrl+Shift+A adds a sound to the mod.

## Trying it in the game

F9 saves the mod, checks it and opens the game with it.

## Saving and the protected format

The editor always saves in the protected format used by the compiled game. You can also ask for a readable copy for debugging. If you open a hand-written mod, saving converts it and the original is set aside with the `.json.original` extension.

Saving is atomic: if something fails halfway, the previous mod stays intact. If the mod has serious errors, the editor asks before saving.

## Editing the game's content

The editor can also open the game's stock content, in the "Edit the base game" mode, and clearly warns that you are changing the game and not a mod. It is best not to use it: a mod that replaces items achieves the same and can be disabled.

## Enabling and disabling mods

Ctrl+M opens the list of installed mods to enable or disable them without deleting anything.

## Exporting

In the "File" menu, "Export to ZIP", or Ctrl+E, creates a file to share the mod.

## Patches for base game items

A patch changes only some fields of a base game item, without copying it whole: the rest stays as the game has it even if it changes in a new version.

1. Choose the section and, in the "Item" menu, "Create a patch for a base game item", or press Ctrl+P.
2. Choose the item. The patch editor for the section opens, in JSON.
3. Fill in the operations you need: `poner`, `anadir`, `fusionar` and `quitar`. The ones you leave empty are not saved.
4. Accept. If a patch cannot be applied, the editor says why and does not save it.

"Edit the patches of this section", or Ctrl+Shift+P, opens them again. "Check" (F5) also reviews the patches and the effect keys the game does not know.
