# Manual accessibility test protocol

Steps to check, with a real screen reader, that the game can be played without seeing the screen. Automated tests do not replace this test.

**Status: not executed.** Until the results sheet at the end is filled in, it cannot be stated that the game is compatible with NVDA or with JAWS.

## Before you start

- Windows 10 or 11.
- NVDA in its latest stable version and, in another pass, JAWS.
- Headphones.
- The game in a new folder, with no previous saves or options.
- Note the version of the game, of the reader and of Windows.

Run the whole protocol once per combination: NVDA with the spoken interface, NVDA with the native interface, JAWS with the spoken interface and JAWS with the native interface. The editor is tested separately.

At each step note: "good", "bad" or "with reservations", and what you heard when it was not as expected.

## What counts as a failure

- Something that is not heard, is heard twice or is heard cut off.
- A control with no name or with a name that does not say what it is.
- Losing focus or not knowing where you are.
- An action that cannot be done with the keyboard.
- A screen reader key that stops working.
- So much speech in a row that there is no time to understand it.

## Spoken interface

### Startup and main menu

1. Open the game. Expected: you hear the game's name and, the first time, the three questions.
2. Answer the questions. Expected: each field says its name and value; left and right change it.
3. In the main menu, go down through all the options. Expected: each one says its text and position.
4. Press F1 on each option. Expected: a different explanation on each.
5. Reach the end and keep going down. Expected: edge sound and back to the first.
6. Press Page Up several times. Expected: the last things said are reviewed.
7. Press Control while it speaks. Expected: it goes silent.

### New game

1. Open "New game". Expected: you hear the title and the first field.
2. Go through the fields and change three with left and right.
3. Open the "Home world" list with Enter and press F1 on each world. Expected: its description.
4. Choose "Start the game". Expected: welcome narration, with a recorded voice or through the reader.
5. Skip the narration with Escape. Expected: you hear the command center with the turn and the era.

### Biological phase

1. Open "Habitats". Expected: number of items and the first row.
2. Go through rows and columns. Expected: when changing column you hear the column's name and its value.
3. Press Space. Expected: the whole row.
4. Press Tab. Expected: the explanation by paragraphs.
5. Choose the cradle of life. Expected: success sound and result sentence.
6. Try an impossible cradle. Expected: error sound and the reason.
7. End ten turns with F5. Expected: each turn says its number and, if there are notices, the most important ones, without tripping over itself.
8. Adopt a trait and drop another, with its confirmation.
9. Press F7 and F8. Expected: what is missing for the next era, and tips.

### Social phase

Start another game with an advanced start in the ancient era.

1. Open "Settlements and economy" and go through the sections.
2. Order a building. Expected: the form says each option with its cost and "Hear what will happen" works.
3. Open "Research" and queue a technology.
4. Search for a technology by text.
5. Enact a law.
6. Propose a treaty to another people and listen to the answer.
7. Open "Notices", filter them and mark one as read.
8. Answer a pending decision, if one appears.
9. Open the "Universe explorer" and go down three levels. Expected: each place says distance and direction in words.
10. Advance twenty-five turns with F9. Expected: it stops at an important notice and does not flood you with speech.

### Saving, loading and options

1. Save with F6. Expected: sound and sentence.
2. Open the game menu with Escape and go back to the main menu.
3. Choose "Continue". Expected: the game at the same turn.
4. Under "Options", lower the music volume. Expected: you notice it at once.
5. Switch sound pack and go through "Learn the sounds". Expected: each sound plays and its meaning is said; cues sound the same in both packs.
6. Test the narrator's voice with your name.
7. Open "About" and go through its options.

## Native interface

Repeat the same tasks. Also check:

1. Tab reaches every control, in a logical order.
2. Each list, text box and button says its name when it gets focus.
3. Access keys with Alt lead to the control they announce and are not repeated within one screen.
4. In tables, right and left arrow read the columns, and Control plus a number reads the requested column.
5. When moving through a list, the row is heard only once.
6. The details box changes when the row changes and can be read line by line.
7. Ctrl+H says the help for the focused control.
8. The Applications key opens the actions menu.
9. When a dialog closes, focus returns to where it was.
10. Escape closes an open drop-down list before the dialog.
11. The menu bar opens with Alt and each item says its shortcut.
12. Order results are heard and stay in the message history.
13. During a download, progress can be queried and cancelled.
14. With Windows high contrast mode, text is still readable.
15. No reader key stops working: browse mode, elements list, continuous reading.

## Mod editor

1. Open the editor. Expected: focus lands on the list of sections.
2. Create a new mod and fill in its data.
3. Create a law. Expected: each field says its label; Ctrl+H explains the field.
4. Fill in a reference field from its drop-down list.
5. Add an entry to a table with F4.
6. Press F5 with a deliberate error, for example a reference to something that does not exist. Expected: the problem appears in a list and Enter takes you to the item.
7. Save with Ctrl+S and reopen the mod. Expected: everything is the same.
8. Copy an item from the original game and change it.
9. Type a translation with Ctrl+T.
10. Try the mod in the game with F9.

## Results sheet

Copy this table once per combination.

| Item | Value |
|---|---|
| Date | |
| Tester | |
| Game version | |
| Screen reader and version | |
| Windows | |
| Interface | |

| Block | Result | Notes |
|---|---|---|
| Startup and main menu | | |
| New game | | |
| Biological phase | | |
| Social phase | | |
| Saving, loading and options | | |
| Native interface checks | | |
| Mod editor | | |

Problems found, one per line, with the step, what was expected and what was heard:

- 
