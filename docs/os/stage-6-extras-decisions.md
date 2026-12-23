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

## ScummVM

6. **Its buttons are written into its own settings, once per game,** where the player has not set any: ScummVM reads a
   game's keys only from that game's section, and about thirty engines name them in their own way. Read in the source of
   2.9.0, tried with Beneath a Steel Sky. *A slip in the table leaves one engine without that button.*
7. **A key that is not to be used is written as `NONE`.** ScummVM drops empty lines when it saves, and START was the
   game's own again. *None: it ignores names that it does not know.*
8. **A changed folder is told by the number and size of its files,** not by its time, which Windows leaves alone on
   exFAT. *A file swapped for one of the same size is not noticed.*
9. **Some games cannot be clicked with A**: ScummVM gives the engines of Dynamix, Eye of the Beholder and Grim Fandango
   no name for the mouse button. *Those need a mouse or stay on the PC; the guide says so.*

## Heretic, Hexen, Strife

10. **Weapons change with Shift+A and Shift+B** (Strife: Shift+A only, Shift+B drops the item). The design's table had no
    button for it. *None: those did nothing.*

## Looks

11. **D.E.O.T.'s icons are drawn into the default skin's grey ring.** *None; a skin may bring its own.*
12. **The other folders of D.E.O.T.** (`GBA`, `GB`, `GBC`, `MegaDrive`) show on the text screen's list too: both read the
    same. *None.*
