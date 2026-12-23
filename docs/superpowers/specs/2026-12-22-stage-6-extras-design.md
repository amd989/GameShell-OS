# Stage 6 part 1: the Extras page and the extra games

Status: approved by the owner on 2026-12-22, without FinalBurn Neo (see "Left out"). The owner chose the Extras page.

## Intent

D.E.O.T. V2 (its last build is 200903) had things that ClockworkOS 0.5 did not have. The owner never used it, but wants
"to make sure that people that did have a way to bring them back". So these are extras: whoever misses one adds it from
the menu, and nobody else sees it.

Stage 6 has three parts, each designed, built and released by itself:

1. **This one:** the Extras page, the extra games and programs, and D.E.O.T.'s game folders.
2. Settings for everyone: Sleep, button style, speed, battery percentage, "Restore RetroArch settings", shaders.
3. The D.E.O.T. look, as one more row on the Extras page.

## Goals

- Someone coming from D.E.O.T. V2 copies their old `games` folder over as it is, adds what they miss, and plays.
- An extra is added and removed with the buttons, without SSH, with its download size shown before it starts.
- "Add everything from D.E.O.T." does it in one go.
- A card where nothing was added looks and works exactly as build 5 does, apart from the new row in Settings.

## Non-goals

- Parts 2 and 3 above, gamepads and HDMI sound.
- Extras made by other people. The list is ours and comes with the launcher.
- Quake II: D.E.O.T. took it out itself.
- Finding or linking to a copy of DraStic, or to any game files.

## Anti-goals (a failure even if it works)

- An extra on the card image, or installed by an update that the player did not ask for.
- Removing an extra deletes games or saves, or takes away something that another part of the system needs.
- An entry in the menu that does nothing when it is opened, without saying what is missing.

## Constraints

- The project's rules: GPL-3, Debian 13 armhf, versions raised with every change, tests first, no em dashes, signed
  commits. Nothing is pushed or released without the owner's word.
- Every download comes from Debian or from the project's package site. Our own builds are pinned by commit in
  `os/emulators/sources.tsv` or `apps.tsv`, with their license.
- The system part of the card is 4 GB.

## Approaches

- **A. An Extras page in Settings** (chosen by the owner): each extra is added and removed by itself.
- B. Everything built in for everyone: simpler, and works without Wi-Fi, but a larger download and a longer menu for
  people who never asked for it.
- C. A separate D.E.O.T. edition: dropped, because each release would mean two versions to test.

## What the player sees

**Settings > Extras**, below "Retroarch cores manager":

```
Extras
  Add everything from D.E.O.T.
  ScummVM                     Add
  Heretic, Hexen, Strife      Added
  WonderSwan                  Add
  Virtual Boy (slow)          Add
  PlayStation (RetroArch)     Add
  Nintendo DS                 Add
  LowRes NX                   Add
```

- A on a row that is not added asks "Add ScummVM? Download: 115 MB", then shows the progress screen that updates have.
- Y on an added row asks "Remove ScummVM? Your games and saves stay."
- "Add everything from D.E.O.T." shows the total download. When everything is added, the row is gone.
- Without Wi-Fi, too little battery, or too little room: the messages updates give today, and nothing changes. The room
  is checked before anything is installed (today it only shows when an installation has already failed half-way).
- Once added, the entry is in the menu without a restart.
- The names are translatable like other launcher text; languages without a translation show English.

**Where they appear once added:** the systems, ScummVM and `id` in Retro Games after 0.5's fifteen, under D.E.O.T.'s names
(SCUMMVM, id, Wswan, Virtual Boy, PCSX, Drastic+). LowRes NX is in Home next to TIC-80.

If the player already has an entry of the same name in their own `20_Retro Games` folder, ours is shown once it is added,
and theirs again after it is removed.

## The extras

| Extra | Comes from | Games go in `games/` | Files | Notes |
| --- | --- | --- | --- | --- |
| ScummVM | Debian `scummvm` | `SCUMMVM`, one folder for each game | folders | about 115 MB to download, the largest |
| id | Debian `chocolate-doom`, already on the card | `id` | wad | Heretic, Hexen, Strife |
| Wswan | Debian `libretro-beetle-wswan` | `WSWAN` | ws wsc zip 7z | D.E.O.T. used the same core |
| Virtual Boy | Debian `libretro-beetle-vb` | `VB` | vb vboy zip 7z | D.E.O.T. itself said it "runs TERRIBLY" |
| PCSX | our build of `notaz/pcsx_rearmed` as a core, from the source Pcsx+ has | `PCSX`, shared with Pcsx+ | as Pcsx+, and chd | next to the standalone one |
| Drastic+ | the player's own copy | `NDS` | nds zip 7z | see below |
| LowRes NX | our build of `timoinutilis/lowres-nx` (zlib license) | `LowResNX`, shown as a list | nx | its picture is larger than the screen: it must fit whole |

- **ScummVM** opens its own list of games. Before it opens, folders in `games/SCUMMVM` that it does not know yet are added
  to that list. The D-pad moves the pointer, A is the left button, B the right one, START opens its menu, and holding
  MENU ends it as everywhere else. Its saves go to `saves/SCUMMVM`. (D.E.O.T. needed changed keypad firmware for the
  pointer. We do not.)
- **id** lists the game files. The right program is chosen from the name (`heretic*.wad`, `hexen*.wad`, `strife*.wad`);
  other names get a sentence saying which are expected. `hexdd.wad` starts with `hexen.wad` next to it, and
  `voices.wad` is not listed. Everything can be reached without Lightkeys, because Shift with A, B, X or Y sends keys of its
  own (H, L, Y and O):

  | Button | Heretic | Hexen and Strife |
  | --- | --- | --- |
  | A, B, X, SELECT | fire, open, strafe, map, as in FreeDM | the same |
  | Y | run | jump; the player always runs |
  | START | use the chosen item | the same |
  | Shift+X, Shift+Y | item to the left, to the right | the same |
  | Shift+B | nothing | drop the item (Strife) |

  If always running cannot be set in these two games, jump goes to Shift+A and Y stays run.
- **Drastic+** is a closed program that we may not pass on. Adding it adds the menu entry only. It is started from
  `apps/emulators/drastic/drastic` in the home folder, where D.E.O.T. had it, or from `games/NDS/drastic/drastic`, which
  can be reached from Windows. The whole folder has to be copied, not only the program. Without a copy the entry says so
  and names that second folder. It runs in its own folder, straight on the screen, and is started again inside cage when
  it ends at once with an error, as PICO-8 is. We have no copy to test with, so the row says "not tested" until someone
  reports that it works.

**Left out, with the reason:**

- **FinalBurn Neo** (arcade): its license forbids asking for donations for any project that uses its source. The owner
  keeps that possible and left it out for now (2026-12-22). MAME stays the entry for arcade games. A player's own core
  in `apps/emulators` with their own entry in `20_Retro Games` works as every added emulator does.
- **SamplerBox** plays sounds from a USB music keyboard. It needs a kernel with USB MIDI, an adapter and such a keyboard
  to test with. It can come later when someone asks for it.
- **BatMon** has no source or license that we could find. Part 2's battery display takes its place.
- **Fceux+ and Ohboy+** play the same games as NESTOPIA and MGBA, which are there already. The first design kept them only
  if they build today. For bringing games back they add nothing, so they are not tried.
- **Abbaye des Morts** was only announced for D.E.O.T. and never came, so nobody can miss it.
- **Mail, Manual and Operation** are in Chinese and have no license. A player's own copies in `apps/Menu` are shown, as
  every program there is.

## D.E.O.T.'s game folders (for everyone)

D.E.O.T. sorted some games into other folders than 0.5. Copied over as they are, these would not be listed:

| Entry | Its folder | Also looks in |
| --- | --- | --- |
| MGBA, GPSP | `MGBA` | `GBA`, `GB`, `GBC`, `GPSP` |
| gpSP+ | `MGBA` | `GBA`, `GPSP` |
| PicoDrive+ | `PicoDrive` | `MegaDrive` |

When such a folder is there, it is shown at the top of the entry's list like a folder inside it. Its saves go to
`saves/<that folder>`, so two games with the same name never share a save, and D.E.O.T.'s saves next to the games are
brought over as 0.5's are. Favourites and deleting work there as anywhere else. A card without these folders looks as it
does today. "Add games here" keeps sorting into 0.5's folders.

## How it works (my calls)

- **One table**, `gsgames/extras.py`: for each extra its id, label, package, and the entries it adds. Retro Games,
  Home, the Extras page and "Add games here" all read it.
- **One small package for each extra**, `gs-extra-<id>`, from the project's package site. It depends on what the extra
  needs, for example `gs-extra-scummvm` on Debian's `scummvm`. "Added" means that this package is installed, so
  `id` and Drastic+, which need no download of their own, work like the rest.
- Our two new builds, the PlayStation core and LowRes NX, are such packages themselves: `gs-extra-pcsx-rearmed` and
  `gs-extra-lowres-nx`. They have a list of their own, `os/emulators/extras.tsv`. The image takes only `gs-emu-*` and
  `gs-app-*`, so nothing called `gs-extra-*` can get onto it. (Simpler than the draft's `gs-emu-...` and `gs-app-...`
  names, which would have needed exceptions in four places.)
- **Removing** takes the extra's package and only those packages that came with it and that nothing else needs. What came
  with it is written down when it is added. A test proves that adding and then removing every extra leaves the same list
  of packages as before.
- The helper gets commands to list, add and remove extras, and to ask for the download size. It accepts only the ids of
  the table, as it accepts only our emulators today. The work runs through `gs-update`, with its progress, its battery
  check and its protection against switching off.
- "Retroarch cores manager" does not list the extras, so there is one place for each thing.
- The release chain builds the new packages like the others. The small packages share one version, `EXTRAS_VERSION`, raised when any
  of them changes; the two builds have a recipe with a `REVISION`, as every emulator.

## Checking it

- Tests for the table, the page, the helper's commands, the folders, and adding and removing on a real armhf system in
  the tools container. The image check fails if an extra is on the image.
- On the owner's GameShell: every extra added and removed. One free game or demo for each system that has one, among
  them the Heretic, Hexen and Strife demo files, ScummVM's free games, and homebrew for WonderSwan, Virtual Boy and
  PlayStation. Each download is named to the owner before it is fetched.
- Speed is measured for Virtual Boy and the PlayStation core, and the guide says what to expect.
- The guide gets a section "Coming from D.E.O.T.": what to copy, what to add, what is missing and why.
- It goes out as a normal update: a pre-release first, public when the owner says so.

## What is left to the builder

- Wording of the messages, and icons: D.E.O.T.'s own are GPL-3 and may be used where they fit the default look.
- What is cleaned up when adding an extra fails all the same.
- How ScummVM's pointer is bound to the D-pad, as long as the keys above come out.
- How the size of a download is found, and how the image build leaves the extras out.
