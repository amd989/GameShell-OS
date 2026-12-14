# Stage 2: what was found and measured

## On the PC, before the device

The emulators are ARM programs. They were first run on the PC in an ARM processor simulator, without screen and sound,
with the free test games and the owner's five games. That showed faults which would have looked like a dead game on the
device:

| Emulator | What was wrong | Now |
| --- | --- | --- |
| Gearsystem 3.9.27 | Refused a game with a few bytes too many at its end. 0.5's old version played it | Plays it (patch, test) |
| PocketSNES | Endless loop at the first picture: two functions never returned a value, which today's compilers punish | Runs (patch, test) |
| PocketSNES | Did not notice that the system switches off | Writes the save and ends (patch, test) |
| gpSP standalone | Crashed at once: it jumps into code it has just written, which Linux since 5.8 forbids unless asked | Asks (patch, test) |
| gpSP standalone | Waited for a key before every game because of the free BIOS | No warning (patch, test) |
| snes9x2005_plus | Its build rules did not recognise the GameShell's processor: built without its fast instructions | Recognised (patch, test) |
| mupen64plus 2.6.0 | Does not compile for ARM | One line added (patch) |
| uae4arm | Has a free replacement for the Amiga's ROM (AROS) built in | Used when there is no Kickstart file |

## On the device

Owner's GameShell, card written on 2026-12-13, updated over SSH with `os/deploy.sh`. Owner, after trying the systems on
2026-12-14: "All good". Two could not be judged with a game: ColecoVision needs the owner's own `coleco.rom`, and for the
Amiga there was only an empty disk (the free system ROM starts and waits for one).

### What the device showed

| What | Why | Now |
| --- | --- | --- |
| The first game froze, and nothing could end it | On a freshly written card all switches of the sound chip are off. It then stops, and every program that plays sound waits for it. Stage 1 never saw this: its speaker test had switched them on | Switched on at every start (gs-base 0.2.2) |
| PocketSNES+, gpSP+, UAE+ and Pcsx+ ran at 60 pictures a second on a black screen | SDL picks the 3D chip's desktop OpenGL, which stays black without a desktop | OpenGL ES is chosen for them. Found with `grab.py`, which takes a picture of what the display gets |
| gpSP+ at 42 pictures a second, sound broken | It changes two bytes of Nintendo's BIOS. In the free one those places hold the way to a game's interrupts | Only done with the original |
| gpSP+ saved beside the game | It looks there when there is no save yet, and stays there. 0.5's did the same | Saves in `saves`; old ones are found and copied |
| UAE+ did not end, about one time in ten | Stuck while the 3D driver was being closed | Ends directly once everything is written: 30 of 30 |
| MENU had to be pressed twice | New default in RetroArch. Found by comparing all its settings with 0.5's | Once, as on 0.5 |
| The first game after a start took 16 s | 150 MB of libraries are read from the card | Read in the background once the list is there |
| Every start of a game waited 0.7 s more | The sound driver slept that long after switching the amplifier on | Kernel gs9 waits 0.03 s; the amplifier comes up while the first samples play |

### Speed

Frames a second. "Flat out" draws no picture on the new system, so it only shows spare speed. Warmest 49 °C.

| Game | Emulator | 0.5, normal | New, normal | 0.5, flat out | New, flat out |
| --- | --- | --- | --- | --- | --- |
| A, Super Nintendo | snes9x2005_plus | 63.0 | 61.4 | 81.4 | 209.5 |
| B, Super Nintendo, Super FX 2 | snes9x2005_plus | 59.5 | 59.7 | 71.7 | 166.4 |
| C, Game Boy Advance | mGBA | 43.9 | 58.2 | 46.6 | 90.0 |
| D, Game Boy Advance | mGBA | 47.4 | 61.5 | 47.4 | 87.6 |
| E, Game Gear | Gearsystem | 78.4 (too fast) | 59.4 | 79.0 | 263.8 |

A console makes 60. Values a little above or below come from how the start of a game is taken out of the measurement.

| System | Game | New, normal | New, flat out |
| --- | --- | --- | --- |
| Arcade | Robby Roto, Gridlee | 62.4, 60.6 | 246, 376 |
| NES | Nova the Squirrel | 60.5 | 170 |
| Game Boy Advance, gpSP | C, D | 59.0, 59.2 | 341, 229 |
| Game Boy, Gambatte | 2048 | 59.6 | 752 |
| Mega Drive | Firebrawl | 59.9 | 380 |
| Lynx | Space Invaders | 60.0 | 357 |
| ZX Spectrum | No Future | 50.0 (a Spectrum makes 50) | 539 |

The standalone emulators, new pictures on the screen a second (`frames.py`): PocketSNES+ 58.2 (A), gpSP+ 59.5 (C and D),
Pcsx+ 59.8 (240p Test Suite), UAE+ 59.7, mupen64+ 40 (Kumi-Daiko Beatoff).

### From the button to the sound

| | 0.5 | New system |
| --- | --- | --- |
| First game after switching on | 3.0 s | 2.6 s (NES), 3.0 s (Game Boy Advance) |
| The same again | 1.4 s | 2.1 to 2.7 s |

0.5 was timed from starting the program (mGBA), the new system from pressing the button in the list, about a minute after
switching on. Starting again is about a second slower than on 0.5; most of what is left is loading the 3D driver.

### What the old card showed

- 0.5 fetched most emulators when they were first used. On the owner's card only mGBA, snes9x2005_plus, Gearsystem and
  PocketSNES were there, so the speed of Nintendo 64, PlayStation and the others could not be compared.
- The buttons of mupen64plus and pcsx were read from it and taken over. C left and C right were on keys the keypad does
  not have; they are on LK4 and Shift+LK4 now.
- No BIOS files.
- RetroArch kept saves next to the games. PocketSNES, pcsx and mupen64plus kept them in hidden folders; the guide on the
  card says where, and where to put them.

### Heat

Processor and 3D chip busy together for ten minutes (`heat.py --3d`): 42 °C to 63 °C, at 1008 MHz all the time.

### Saves

Tiny games made for this (`save_games.py`) write into their save memory as soon as they start.

| Ended by | NES | SFC9X | PocketSNES+ | MGBA | GPSP | gpSP+ | PicoDrive+ | GGEAR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Switching off while the game runs | kept | kept | kept | kept | kept | kept | kept | kept |
| A hard reset after 26 s, nothing written out first (stands for a power cut) | kept | kept | kept | kept | kept | kept | kept | kept |

RetroArch writes a changed save at most 10 seconds later, and Linux now puts it on the card within about 8 more.

**Wi-Fi after a power cut:** one start stayed offline. The router still remembered the old connection and said no for a
minute; after three tries the system gave up until the next start. Since gs-base 0.2.3 it never gives up: five more such
starts were back on the network after 33 to 49 s.

The saves of mGBA, gpSP and Gambatte are read by each other, with the battery memory these games use. Games with other
kinds of save memory (flash, EEPROM) were not tried across emulators.

Tried with these eight only. mupen64+, Pcsx+ and UAE+ were ended 10, 10 and 30 times without hanging, but whether a save
made inside a game survives was not tried for them, nor for MAME, Coleco, LYNX and Fuse.

### Sound

Ten minutes each of game A and game D, with picture and sound as a player has them: no dropout in either. Stage 1 had
counted two in five minutes. Nothing had to be changed for it.

### A card in trouble

| What | What the player sees |
| --- | --- |
| The games part can only be read (Linux does that after an error) | The game does not start; the list says that nothing could be saved, and to start again |
| The games part is full | The game starts; afterwards the list says that it may not have been able to save. The old save stays whole |
| The check at the start found errors | A line on every page of the list |

### Size

The image is 417 MB packed. The system part holds 1.2 GB of 4 GB. Built from nothing in 14 minutes on the owner's PC.
