# Stage 6, part 1: what D.E.O.T. had. Decisions made while building

Choices made while building the Extras page, each with what it costs if it was wrong. The design is
[2026-12-22-stage-6-extras-design.md](../superpowers/specs/2026-12-22-stage-6-extras-design.md).

## Sizes

Measured with `os/build.sh extras-check` on the finished system with Debian's packages of 2026-12-22. Adding and then
removing leaves exactly the packages that were there before, for each one and for all together.

| Extra | Download | On the card |
| --- | --- | --- |
| ScummVM | 107 MB | 177 MB |
| Heretic, Hexen, Strife | almost nothing: Chocolate Doom is there for ChocoDM | |
| WonderSwan, Virtual Boy, LowRes NX | 0.1 MB each | below 1 MB each |
| PlayStation (RetroArch) | 0.5 MB | 1 MB |
| Nintendo DS | only the entry | |
| Everything | 108 MB | 179 MB |

## Adding and removing

1. **What is to be fetched is asked with `apt-get --print-uris`.** The plan's `--assume-no` does nothing when there is
   nothing to ask about: with a single package apt would have installed it. *None: the sentences read are the same.*
2. **A package whose setup failed gets its newer version first** when the extra is added again. apt alone tries only the
   broken one, for ever, although a repaired one may be out. *None.*
3. **Two hundred megabytes stay free** on the system's part of the card after adding. *On a nearly full card an extra is
   refused that would just have fitted.*
4. **No games folder is made while the games card is missing.** `/data` is then an empty place on the system's part, and
   a folder there would be hidden by the card later. *None: the page makes it the next time it is opened.*
5. **The emergency list on the text screen knows only 0.5's fifteen.** `gs-play` starts the extras too. *With a broken
   launcher they are not in the list.*
6. **A power cut while unpacking is repaired** when the extra is added again, by a system update, or when it is removed,
   without Wi-Fi too. dpkg leaves such a package in a state that apt alone never gets out of. ScummVM unpacks for minutes,
   so this is where a cut would hit. *None.*
7. **"Added" on the page means that the setup finished,** not that the marker file is there: what broke off can be added
   again. The menu goes by the marker. *After a break the entry can be in the menu while the page says "Add".*

## ScummVM

8. **Its buttons are written into its own settings, once per game,** where the player has not set any: ScummVM reads a
   game's keys only from that game's section, and about thirty engines name them in their own way. Read in the source of
   2.9.0, tried with Beneath a Steel Sky. *A slip in the table leaves one engine without that button.*
9. **A key that is not to be used is written as `NONE`.** ScummVM drops empty lines when it saves, and START was the
   game's own again. *None: it ignores names that it does not know.*
10. **A changed folder is told by the number and size of its files,** not by its time, which Windows leaves alone on
   exFAT. *A file swapped for one of the same size is not noticed.*
11. **Some games cannot be clicked with A**: ScummVM gives the engines of Dynamix, Eye of the Beholder and Grim Fandango
   no name for the mouse button. *Those need a mouse or stay on the PC; the guide says so.*
12. **A folder that takes longer than two minutes to look through is left alone** until something in it changes, and the
    player is told which one. *A whole collection in a single folder is not found; each game needs a folder of its own.*

13. **The pointer moves at half of ScummVM's own speed.** At its own a short press moved it 25 pixels, and its buttons are
    13 high; now it is 10, and 2.4 seconds across the screen. *Slower on the way; ScummVM's own options change it.*

## Heretic, Hexen, Strife

14. **Weapons change with Shift+A and Shift+B** (Strife: Shift+A only, Shift+B drops the item). The design's table had no
    button for it. *None: those did nothing.*

15. **The free demo of Strife is refused with a sentence.** Chocolate Strife plays only the full game, version 1.2 or
    later, and ends with a missing picture. So Strife itself is not tried: the names of its keys were compared with the
    program's source. *A slip there shows only with the full game.*

## Looks

16. **D.E.O.T.'s icons are drawn into the default skin's grey ring.** *None; a skin may bring its own.*
17. **The other folders of D.E.O.T.** (`GBA`, `GB`, `GBC`, `MegaDrive`) show on the text screen's list too: both read the
    same. *None.*

## Measured on the GameShell

2026-12-23, kernel gs16, over Wi-Fi, started from the menu. The free games were on the card only.

| | Pictures a second | Needed | Hottest |
| --- | --- | --- | --- |
| PlayStation, 240p Test Suite | 59.5 | 60 | 48 °C after 8 hours |
| WonderSwan, WonderCell | 75.5 | 75.5 | 46 °C |
| Virtual Boy, Capitan Sevilla 3D, in a level | 40 to 42 (once 36) | 50.3 | 49 °C |
| Heretic, its own timed demo, without sound | 56 | 35 | 49 °C |

- ScummVM with Beneath a Steel Sky: half of one core, 47 °C; about 15 seconds to the list the first time, with one new
  game.
- Adding everything took 260 seconds, taking ScummVM away and then the other six less than a minute each. After that the
  installed packages and what apt counts as automatic were the same as before.
- The installation of ScummVM was killed while it unpacked. "Add everything" on the page repaired it.
- Always running in Hexen, by the position in its save files: 281 units back in half a second, 151 with it off.
- Not tried: Strife (full game only), DraStic (nobody here has it), PlayStation with a heavy 3D game.
