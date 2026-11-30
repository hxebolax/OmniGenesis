# OmniGénesis manual

OmniGénesis is a turn-based strategy and simulation game for Windows. You start with the chemistry of a young world and, if all goes well, end up leading a civilization that crosses galaxies. It was designed from the start to be played without seeing the screen: with a screen reader or the Windows voice, and with the keyboard alone or a gamepad.

This manual is meant to be browsed by headings. Each chapter stands on its own: you do not need to read it in order.

## What you will find

- One continuous game, with no restart when the era changes. Your species, settlements, history and treaties stay with you from the first era to the last.
- Twelve eras: cosmogenesis, evolution, primitive societies, ancient and medieval civilizations, industrialization, contemporary era, orbital, interplanetary, interstellar, galactic, intergalactic and transcendence.
- No two games are alike: the universe, the names, the events and your rivals come from a random seed.
- No mandatory ending. Victories are goals you choose, and a defeat does not end the game if someone is left to carry on the legacy.
- War is never required to make progress.
- Two interfaces offering exactly the same: a spoken one, like an audio game, and a native one, with Windows controls.
- Spanish and English, with narrator voices in both languages, and ready for more languages to be added.
- Mods, an accessible editor to create them, and downloadable components: languages, voices, sounds, music and mods.
- It works entirely offline.

## Requirements

- 64-bit Windows 10 or 11.
- A running screen reader (NVDA or JAWS) or, without one, the Windows voice.
- Headphones or speakers. The game can be played with the sound off: everything that sounds is also spoken.
- For the narrator's neural voices, a processor with AVX2. If yours lacks it, your screen reader speaks those lines and you miss nothing of the game.

## Installing and opening the game

The game is portable: there is nothing to install.

1. Unzip the ZIP file into a folder you can write to, for example inside Documents.
2. Open the folder and run `OmniGenesis.exe`.
3. Wait until you hear "OmniGénesis. Main menu".

Everything that is yours is stored inside the game folder, in `data`: saved games, options, mods and logs. To take the game to another computer, copy the whole folder.

## The two interfaces

The game can present itself in two ways. Both have the same screens, the same actions and the same texts.

### Spoken interface

A window showing, in large letters, the last thing that was said. The game talks through your screen reader, everything has its own sound, and everything is handled through menus: arrows, Enter and Escape. This is the default interface.

### Native interface

A Windows window with lists, text boxes, buttons and a menu bar. Your screen reader reads what is in the window by itself; the game's voice only says what the reader cannot know, such as the result of an order or the turn's notices.

### Switching interfaces

1. In the main menu, open "Options".
2. Open "General".
3. Change "Game interface".
4. Close the game and open it again.

You can also force an interface when starting the game by adding `--hablada` (spoken) or `--nativa` (native) to the command line.

## First start

The first time, the game asks three questions:

1. Your name. The narrator will use it to address you. You may leave it empty.
2. How you want to be addressed: masculine, feminine or neutral forms.
3. Which interface you prefer.

Everything can be changed later in "Options".

## How to play

### Time moves in turns

You decide, and time only moves when you end the turn. There is no hurry and there are no time limits. How long a turn lasts depends on the era: millions of years at the beginning and one year in modern eras.

### The main menu

- "Continue": resume your latest game.
- "New game".
- "Load game".
- "How to play": quick help, keys and this manual.
- "Learn the sounds".
- "Options".
- "Mods".
- "Components and updates".
- "About".
- "Exit".

### The command center

During a game everything starts at the command center. It is a menu whose title tells the turn, the date and the era. It contains:

- "Go to the next turn".
- "Pending decisions", when there are any.
- "Situation", "Notices" and "What to do now".
- The game's sections. When there are many, they are grouped by area: "Settlements and economy", "Life and ecology", "Science and technology", "Government and society", "Diplomacy, defense and automation", "Universe and space" and "History, progress and goals".
- "Advance several turns", "Automatic advance", "Save the game" and "Game menu".

With automatic advance (F10) time passes by itself, one turn every few seconds. Any key stops it, and it also stops by itself, just like advancing several turns (F9): when something serious begins among your people, when a crisis asks you to decide or when a narration arrives. Something that was already going on (a shortage that continues, for example) does not stop it again, and neither do the misfortunes of other peoples. When it stops it says on which turn and why; if it completes the turns you asked for, it sums up what happened. Under "Options", "Game", "What stops advancing several turns" you choose among five levels: any notice; important things that begin, decisions and critical things; only critical things that begin and crises that ask you to decide (the default); only decisions; or nothing. The speed of automatic advance is changed in the same place.

Sections appear when they make sense. At first you will only see the ones about life; ships do not appear until your civilization gets close to space.

### Tables

Almost every section is a table: one row per thing (a settlement, a technology, a treaty) and several columns. On each row you can:

- Hear the whole row.
- Go through its columns one by one.
- Open the full explanation, which also tells the reason behind each figure.
- Open its actions: what you can do with it.

Some actions do not depend on a row, such as "Found a settlement". Those are the table's general actions.

### Forms

When an order needs data, a form opens: one field per line and, at the end, "Accept". Every field has its help. Many forms offer "Hear what will happen", which tells the expected result before you confirm.

If an action cannot be done, the game says why and what is missing.

### Notices

At the end of each turn the game says the most important things, with a cap so that you are not flooded. Everything stays in the "Notices" section, where you can review it, filter it by importance and mark it as read. Identical notices in the same turn are grouped.

### Decisions

Sometimes the game asks you for a decision: an event, a crisis, a proposal. They are under "Pending decisions". A new decision stops advancing several turns according to the level you chose in the options; one you already knew about does not stop it again. If you do not decide within a deadline, the default option declared by the event is applied. Only two decisions always stop time until you answer: the extinction of your lineage and defeat.

### Help always at hand

- The help for every option, action and field can be heard with one key. See the keys document.
- "Era progress" tells exactly what is missing for the next era.
- "What to do now" suggests the most useful steps for your situation.

## Tutorial: your first turns

### Creating the game

1. In the main menu, choose "New game".
2. Leave "Where it starts" on "Full campaign: from the origin of life".
3. Under "Homeworld" choose "Temperate ocean world": it is the kindest.
4. Leave everything else as it is and go down to "Start the game".
5. Listen to the introduction. You can skip it.

### Choosing the cradle of life

1. In the command center, open "Habitats".
2. Go through the habitats. Each one's explanation tells how much chemical energy, light and heat it offers.
3. On one with good energy, open its actions and choose the one that picks the cradle.
4. Choose the energy source. If a habitat has hardly any energy of that kind, the game will say so and will not let you.
5. End turns until the first replicators appear. The game tells you.

### Adopting traits

Your lineage builds up genetic variation every turn, more the larger its population. That variation is spent on traits.

1. Open "Lineage and traits".
2. Go through the traits. Each one's explanation tells its cost, what it gives, what it costs to keep and, if it cannot be adopted, what is missing.
3. Adopt the basics first: replication, membrane and a metabolism.
4. End turns and repeat.

Every trait has a permanent energy cost. A lineage with many traits it does not use lives worse. You can drop a trait that no longer helps you.

### Spreading to other habitats

1. Under "Habitats", open the explanation of a neighboring habitat: it tells your fitness there, factor by factor.
2. If it is good, use the migrate action and choose which share of your population goes.

Living in several habitats protects you from catastrophes. "Climate and natural threats" warns in advance about impacts, ice ages and eruptions.

### Getting a mind

For the first clans to be born your lineage needs cognition, sociality, manipulation and communication. There is more than one way: an individual mind or a colonial mind. "Era progress" tells you at any time which levels you still lack.

If your lineage goes extinct but relatives remain, the game lets you continue with a descendant.

### Your first clans

When your species crosses the threshold, its largest populations become clans. The command center gains new sections.

1. Open "Settlements" and open the explanation of your first camp: population, needs and shortages with their cause.
2. Open "Build". Every building tells its cost, what it produces and what is missing before you can order it.
3. Open "Research" and choose what to study.
4. When you have people to spare, found a second settlement from the first: the settlers and their supplies come out of it.
5. Open "Government" and "Laws" when "Era progress" asks for it.

## The eras

Each era declares material, social and technological conditions to enter it, often with several alternative routes. It is never a date or a counter. The exact figures are found under "Era progress", which marks every condition as met or tells how much is missing.

A civilization can also fall back if it loses what sustains it, and recover later. Each people has its own era: different levels coexist.

### Cosmogenesis and abiogenesis

You choose the world and the cradle of life, and follow prebiotic chemistry up to the first replicators. Moving on to evolution takes a self-sustaining ecosystem: your lineage with replication, membrane and a metabolism, enough population and at least one other living lineage.

### Biological evolution

Abstract genomes, metabolism, symbiosis, predation, disease, extinctions, multicellularity and cognition. You steer traits with their costs and compete for habitats. Moving on to societies takes a species with enough social and cognitive capacity, by the individual-mind route or the colonial-mind route.

### Primitive societies

Clans, fire, language, tools, migration, farming and domestication. You assign work, explore, store and negotiate. Moving on to the ancient era takes stable settlements, a government and a base of knowledge. There are routes for farming peoples, for herders and sailors, and for a single city.

### Ancient and medieval civilizations

Cities, states, laws, religions, writing, money, routes and fortifications. Industrializing takes institutional and productive capacity: by the manufacturing-state route or the trading-power route.

### Industrialization

Machines, mining, railways, electricity, urbanization, social classes, unions and pollution. Moving on to the contemporary era takes energy, education and population able to sustain advanced technology.

### Contemporary and digital era

Computing, communications, medicine, automation, nuclear power and global politics. Moving on to the orbital era takes rockets, a launch pad and successful launches.

### Orbital era

Rockets, satellites, stations, life support and orbital debris. Moving on to the interplanetary era takes a permanent presence: inhabited stations with reliable logistics, or a first settlement on another world.

### Interplanetary era

Colonies, asteroids, habitats, mining, terraforming and space elevators. Moving on to the interstellar era takes populated, autonomous colonies and a mission beyond your system.

### Interstellar era

Probes, generation ships, first contact and borders. Moving on to the galactic era takes a network of several systems with stable routes, or a federation of worlds.

### Galactic era

Federations, sectors, major crises and megastructures. Moving on to the intergalactic era takes many systems, a finished megastructure and energy on a large scale.

### Intergalactic era

Other galaxies, immense journeys, orders that take time to arrive and regions that become autonomous. Moving on to transcendence takes a domain in another galaxy or mastery of the post-biological.

### Era of transcendence

Digital minds, machine civilizations and stellar engineering. You choose a path: biological continuity, integration, transformation or expansion. There is no mandatory ending.

## The game's systems

### Life and ecology

Each habitat has temperature, light, chemical energy, humidity, nutrients and a carrying capacity. A lineage's fitness in a habitat comes from comparing its traits with those conditions, and the game explains it factor by factor.

In the social eras the "Ecology" section shows the health of each region: pollution, degradation and biodiversity. Industry pollutes; pollution harms people's health and reduces what the land regenerates. You can restore and protect habitats, and later terraform worlds, slowly and at a risk.

### Population

Population is counted by age: young, adults and elders. It grows or shrinks depending on food, water, health, well-being and life support. Every shortage has an explained consequence. People migrate between your settlements, and settlements grow from camp to hamlet, town, city and metropolis.

### Economy and deficits

Buildings turn inputs into outputs with people's work. Nothing appears out of nowhere: everything comes from a deposit, a recipe or an exchange. Deposits run out; renewable ones regenerate if the habitat is healthy.

When something is missing, "Economy" shows the deficits at the top and the explain-deficit action tells where it comes from and what tools you have to fix it. In the treasury you set taxes, share out public spending and manage credit and debt. Spending without backing brings inflation.

### Infrastructure

Building takes turns, materials and people. Materials are paid as the work advances. Works stop, with a reason, if something is missing. Buildings wear out, are repaired and are dismantled recovering part of them. Unlocking a technology does not create buildings: they have to be built.

Each settlement has energy, water, communication and transport networks. If energy falls short, buildings yield less and the game tells which one is the bottleneck.

If you do not know where to start, every settlement has an action "What is worth building here": an adviser proposes the constructions that would cover what is lacking (energy, what people need, housing), with the reason for each, and you can order them from there. Mines and wells say in their explanation which deposit they live on: the one in their own region or, at a lower yield, the one in a free neighboring region.

Over time you learn to build better buildings that do the same job: the farm replaces the crop field, the blast furnace replaces the smelter. From then on the old ones yield less. In a settlement's list of buildings, the "Modernize" action replaces those of one type with their most modern successor, all at once or as many as you say. The old ones keep working until the new one is ready, the work takes less time than a new construction and, when it is done, you recover part of the materials of the old ones. "What is worth building here" also proposes these modernizations.

No resource depends on a deposit alone. For everything that comes out of a mine or a well there is another building that obtains it in any region: it gives less and costs more to run, but it never runs out. For example, the synthetic crude plant makes oil from coal and water, the biogas plant makes gas from crop leftovers, and the recovery plant takes rare earths from ordinary rock. If your world lacks a deposit, or you have exhausted it, look for them in the list of buildings.

### Routes

Routes carry resources between settlements: by land, sea, air, orbit, between planets and between stars. They have a capacity and a travel time, and goods in transit really exist. A route can be interrupted by a war, a crisis or a broken treaty. A colony that depends on a route suffers when it is cut and recovers when it is restored.

### Science in four steps

A technology goes through four visible steps:

1. Knowledge: it is researched with the points produced by science buildings and educated people.
2. Prototype: it consumes materials and may require a building.
3. Industrial production: it requires industry capacity.
4. Social adoption: it advances little by little depending on education, laws and inequality.

The technology tree is a list by eras and branches. Each technology's sheet tells its direct and indirect prerequisites and what it unlocks. There is a text search and an action that tells the route up to a technology. Some technologies exclude one another, and a collapse can cause them to be forgotten.

### Politics

You choose a government among many, each with advantages, costs and tensions depending on the context: none is the universal solution. You enact laws, which please some interest groups and upset others. Legitimacy, corruption and stability change with what you do. There are protests, reforms, elections, successions, coups, secessions and civil wars. "Effects on your civilization" tells where every modifier comes from.

### Diplomacy

Before negotiating you need contact and, with other species, to learn to understand each other. You propose treaties with a basket of what you offer and what you ask for, and the game tells you honestly what the other side would accept. There are treaties for trade, borders, non-aggression, defense, alliance, federation, vassalage and more. Breaking a treaty leaves a memory: the other side and those who saw it remember. The other civilizations negotiate and fight among themselves without you.

### Conflicts, always optional

You recruit land, sea, air and space forces with real people from your population. Morale, readiness, supplies, terrain and surprise all count. Each battle report explains the result factor by factor. Losing your capital does not eliminate you if you keep something. You can surrender, ask for peace or never go to war.

The other civilizations can also declare wars, on each other and on you, but never without a reason and never by surprise. The most warlike ones attack those they see as weak, those who dispute a land with them, those who broke a promise or the rival that takes first place from them. First they mass troops, and you get a warning: if you strengthen your defenses or improve the relationship, they back down. Whoever starts a war wants a part of the neighbor, not to erase it: once it has that, it stops advancing and offers peace in exchange for keeping what it took. If you would rather not worry about this, choose "World at peace" under "Wars of the other civilizations" when creating the game: then there is war only if you declare it.

When giving the order to attack you can mark "Direct the battle myself, round by round". Then, when the army arrives, the battle is not resolved at once: one round is fought each turn and you choose in "Battles you direct" whether to carry on, charge, hold or withdraw. Charging makes the round bloodier for both sides; holding, less so. If you end the turn without choosing, your commander decides. A battle waiting for your decision counts as a pending decision and opens with F4.

### Exploration and fog

What your people know is not what there is. The "Universe explorer" only shows what is known, with its uncertainty: estimated values get sharper as you study. It goes by levels: universe, galaxy, system, body, region and settlements. Each place tells its distance and direction in words. No graphic map is ever needed.

Anomalies and signals can be false positives. Studying them has risk and reward.

### Ship design and missions

You design ships by components: hull, propulsion, power, fuel, sensors, communications, life support, cargo and more. The game validates the design and explains every problem, for example how much power is missing. There are templates so you do not start from scratch.

A mission is planned before it is launched: the game tells whether it is feasible, how long it takes, what it consumes and, if it is not feasible, why. A ship without enough fuel, power or life support does not leave.

The physics of travel is chosen when creating the game: simplified, classic (with fuel, launch windows and delays) or science fiction.

### Colonization

Colonizing is not pressing a button. You choose a destination with its explained assessment, send an expedition with real settlers and supplies, and the colony is born depending on what you send it. On hostile worlds it needs life support. A colony can fail; it can be reinforced, evacuated and rescued.

When founding a colony or sending reinforcements, the "Take the recommended cargo" checkbox spreads the hold of the ships among food, water, components, materials and medicines without emptying the settlement of origin; F1 on the checkbox reads the amounts. Below it there are three manual cargo slots to add other resources or change an amount.

### Megastructures

Projects in phases with real resources, upkeep and risk: orbital rings, space elevators, Dyson swarms and others. The game marks which are physically plausible and which are speculative.

### Domains and intergalactic scale

When your civilization is very large, you group distant settlements into domains that are governed as a whole, without losing or duplicating people. You give domains a general policy. With distance, orders take time to arrive and domains diverge: they may ask for autonomy or become independent.

### Transcendence

In the last era you choose one path among several, each with different requirements, costs and effects. None is a mandatory victory.

### Crises

Droughts, epidemics, financial crises, ecological collapses and greater threats. They always give warning. You can prepare by spending resources and, when they arrive, choose among several responses. "Crises and risks" tells what is brewing and why. You choose their frequency when creating the game.

### Automation and governors

You can delegate settlements, sectors, research, trade, exploration, logistics, fleets and diplomacy. Every automation policy has:

- A per-turn budget it cannot exceed.
- Permissions per action, all off when it is created.
- Priorities and exceptions.
- A preview of what it would do, without doing it.
- A history of what it has done and why.

What you order by hand prevails: a governor does not undo your decisions.

### Goals and victories

Victories are optional: scientific, cultural, diplomatic, economic, ecological, military and survival. You choose them when creating the game and can change them. When you achieve one, the game records it and you keep playing.

Each victory, and the path you choose in the transcendence era, has its closing: a voice tells it and a menu opens with three options. "Read the chronicle of your civilization" sums up on one page the eras you have crossed with their turn, what you achieved and the moments that marked your history. "Keep playing" returns to the game. "Save and return to the main menu" saves it and exits. Nothing ends the game for you.

### Defeat and continuation

If your people lose everything but an heir people exists, of your own species or split off from yours, you can continue with it. The story only ends when nobody is left.

## Saving and loading

- The game saves by itself every few turns, in the "autoguardado" (autosave) slot.
- You save by hand from the command center or from the "Game menu".
- "Save under another name" creates a new slot.
- Each save keeps backup copies of the previous ones. If a file is damaged, the game loads the copy and tells you.
- Saved games record which mods they were saved with. If they differ when loading, the game warns you.

## Options

Options are opened from the main menu and from the "Game menu". Every change is applied and saved at once.

{{OPCIONES}}

Every option has an effect. "Large numbers" decides whether you hear "3 million" or the full figure; "Number of autosaves" keeps several consecutive automatic saves (autoguardado, autoguardado_2...); "Lower music and ambience while the voice speaks" can be turned off; and "Log detail" helps to track down a bug.

## Sounds and music

### Learning the sounds

In the main menu and in the "Game menu" you will find "Learn the sounds": every sound in the game by group, with its name and what it means.

### Sound packs

The game ships with two packs containing exactly the same sounds: the synthesized one and the recorded one. You switch under "Options", "Sound and music", or under "Learn the sounds". Orientation cues sound the same in every pack.

### Your own music

Music is organized by moments. Each moment is a folder inside `data/musica`. Any audio file you put in one of those folders joins the rotation. Under "Which music plays" you choose only the generated one, only yours or both mixed.

The "Sounds and music" document has the full list of files and folders.

## The narrator and your name

The introduction to each era and other lines are spoken by a narrator with a neural voice, in Spanish or English. Lines containing your name or your people's name are generated on your computer the first time and reused afterwards.

- Under "Options", "Narration", you can turn narration off.
- "How your name is pronounced" lets you write it the way it sounds if the voice says it wrong.
- "Test the narrator's voice" generates a test line.
- "Status of the narrator's neural voice", under "Options", says whether the voice engine is installed and working. The engine does not ship with the game because it takes about 95 megabytes: it is installed from "Components and updates", "Components", section "Voices". Until then, the narrator uses the prerecorded lines and your screen reader says the rest; if you test the voice without it, the game offers to take you to install it.
- Besides the introductions, the voices tell the milestones of your history, give advice (the science adviser, the military adviser, the diplomat) and explain each section the first time you open it. At most one plays per turn. They are tuned with "Narrated milestones", "Advisers" and "Narration frequency", and the spoken tutorial with "Tutorial on".
- "How to play" holds "Voices of the game", to hear every line, "Hear the explanations again" and "Tutorials", with step-by-step guides that remember where you were.

If the voice engine is not installed or your processor does not support it, your screen reader speaks those lines.

## Mods and components

- "Mods" lists the installed mods. You can enable and disable them without deleting anything, change the order they load in ("Load earlier" and "Load later"), install from a ZIP file, export, uninstall and open the editor.
- The game ships with a large expansion, "Horizontes", which starts disabled: enable it under "Mods" if you want much more content (technologies, buildings, species, chained events, scenarios).
- "Content warnings" lists the effect keys in mods that no system in the game knows.
- Mods are data only: the game never runs code from a mod.
- A mod with errors is rejected as a whole, with an explanation, and the game goes on without it.
- "Components and updates" downloads, only when you ask, languages, voices, guides, sound packs, music, mods and scenarios. Every component can be installed, updated and uninstalled.

The "Creating mods" guide explains the format and the editor.

## Updates

The game can check at startup whether there is a new version. It never installs anything without asking you.

1. In the main menu, open "Components and updates".
2. Choose "Check for a new version of the game".
3. If there is one, the game tells what is new and asks.
4. If you accept, it downloads it, checks its signature and hash, closes, installs it and opens again.

Your saved games, options, mods and music are not touched. If something fails, everything is left as it was.

## Protected data

In the compiled game, content, options, mods and saved games are stored in a protected format that detects any change made by hand. To modify content you use the mod editor, which reads and writes that format.

## Reporting a problem

1. When you notice something odd, press F12. It leaves a mark in the log at that moment.
2. Open "Options", "Log for reporting bugs".
3. Choose "Compress this session's log".
4. Send the ZIP file, which is left in `data/exportaciones`, through the project's issues page, telling what you were doing.

The log contains no personal data and no paths from your computer.

## Frequently asked questions

### The game does not speak

Check that your screen reader is running. If you do not use one, under "Options", "Voice and screen reader", set "Who speaks" to the Windows voice.

### I hear no sounds

Under "Options", "Sound and music", check "Sound on" and "Master volume". The game also works without a sound card.

### My population does not grow

Open the settlement's explanation: it tells which shortage is holding it back and its cause.

### I do not know what to do

Open "What to do now" and "Era progress".

### I have lost a game

Load the "autoguardado" slot or let the game recover the backup copy.

## Licenses and credits

- The game is free software under the MIT license. Author: Héctor J. Benítez Corredera.
- The neural voices use the Phonon engine, under a non-commercial Creative Commons license.
- The recorded sounds are in the public domain (CC0); each pack carries its credits file.
- The default sounds and music are generated by the game itself.

If you like the game, "About" has "Buy me a coffee".
