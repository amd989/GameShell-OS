# Stage 4b, part 1: the rest of 0.5's Home menu

Status: the owner approved the choices of what ships ("Approve your picks", 2026-12-15); the document itself is for the owner to read. Builds on `2026-12-12-gameshell-os-design.md` (the spec), which stays the
authority; this document only decides how its Home entries are built.

## Why

The owner's rule for the whole project is "same features at the minimum" as ClockworkOS 0.5. After stage 4a, Home
still lacks most of 0.5's entries: Indie Games, Cave Story, FreeDM, ChocoDM, PICO-8, TIC-80, Love2D and Utils. This
part adds them. Stage 4b has three plans, in this order (owner, 2026-12-15): **this one**, then the TV (sound over HDMI,
a smooth menu on HDMI), then Warehouse.

## Goals

- Home shows 0.5's entries in 0.5's order: Settings, Retro Games, Indie Games, (Warehouse, from its own plan),
  RetroArch, Cave Story, FreeDM, ChocoDM, PICO-8, TIC-80, Love2D, Utils, Reload UI, Music Player, TinyCloud, Power off.
- Every entry either runs, or says in one sentence what file the player must add and where (for example: "Copy the
  folder pico-8 from your 0.5 card into games/PICO-8 on the GAMES drive.").
- Every program started from these entries behaves like a game started from Retro Games: it gets the sound server
  (or the chip when PipeWire is not there), holding MENU for three seconds ends it, and the launcher comes back.
- The folders on the GAMES drive keep 0.5's names (`games/ChocoDM`, `games/Love2D`, `games/TIC-80`, `games/PICO-8`,
  `games/nxengine`), so a player can copy their 0.5 `games` folder over as it is.
- A player's own entries in `~/apps/Menu` keep working as in stage 3 (0.5's `.sh` and `action.config` folders).

## Non-goals

- Warehouse, sound over HDMI, the menu on a TV: their own plans.
- Gamepads (not in any plan yet), D.E.O.T. extras (stage 6).
- Making old 0.5 programs better than they were.

## Anti-goals

- Anything in the image without a license that allows it, code and artwork and music alike (spec, "Programs we may
  not be able to include"). When in doubt, the player adds it from their own card.
- An X11 desktop. Programs draw on the screen directly (SDL2 on KMS); only programs that cannot get a window
  otherwise (SDL 1.2, X11, a browser) run inside `cage`, with Xwayland where they need X.
- Downloads the player did not ask for.

## Approaches considered

- **A. Extend what is there (chosen by the owner).** The launcher already reads menu folders in 0.5's format,
  starts `.sh` programs watched like games, turns `action.config` folders into game lists, and builds emulators from
  pinned sources with a license row each. New entries use those; the missing programs get recipes like the emulators.
  Cost: building a handful of programs.
- B. 0.5's scripts as they were. Quick, but several assume 0.5's X11 desktop (PICO-8's sets `SDL_VIDEODRIVER=x11`),
  and none get our sound, MENU and screen handling: the problems stages 2 and 3 solved would come back.
- C. RetroArch versions where they exist. Fewer builds, but ChocoDM and Love2D would become other programs.

## What each entry becomes

"Ships" means it is in the image. "Player adds" means the entry is there and says what to copy. The research behind
this table (sources, pins, license texts) is in `docs/os/stage-4b-programs.md`, written with the plan.

| Entry | Program | Ships | Data, and from where |
| --- | --- | --- | --- |
| Cave Story | NXEngine-evo (GPL-3, SDL2, has a 320x240 mode), built by us. 0.5 used the libretro core; evo is the same engine without RetroArch | Program | Pixel's freeware data has no permission to redistribute. The entry offers to download it from cavestory.org when Wi-Fi is on (the player presses A to agree), or the player copies 0.5's `games/nxengine/cavestory/data` |
| FreeDM | Debian's `chocolate-doom` with Debian's `freedm` (BSD-3) | Yes | In the image |
| ChocoDM | Debian's `chocolate-doom`, a list of `.wad` files in `games/ChocoDM`, as 0.5's `action.config` | Program | The player's WADs |
| PICO-8 | The player's own `pico8_dyn` (paid), started with `-splore` on KMS; inside `cage` if KMS does not work | No | Player adds `games/PICO-8/pico-8` |
| TIC-80 | TIC-80 Pro (MIT, the README allows building Pro), SDL back end, built by us. 0.5 ran `tic80pro ~/games/TIC-80/ -fullscreen -surf` | Yes | Carts in `games/TIC-80` |
| Love2D | Debian's `love` 11.5, a list of `.love` files in `games/Love2D`, with `LOVE_GRAPHICS_USE_OPENGLES=1` (lima has GLES 2 only) | Yes | The player's games |
| Utils > DinguxCommander | od-contrib/commander (MIT), SDL2, built by us, with FreeSans (its Fiery_Turk font has no license) | Yes | |
| Utils > Bean | Closed, source gone | No | Player adds from their 0.5 card |
| Indie Games > OpenTyrian | OpenTyrian (GPL-2+), built by us (Debian has it only in contrib) | Program | Tyrian 2.1 data is not redistributable (Debian says so). Same offer as Cave Story: download `tyrian21.zip` on A, or copy from the 0.5 card. This changes the spec, which counted OpenTyrian among the free games (owner, 2026-12-15) |
| Indie Games > Planet-Busters | 0.5's program, inside `cage` with Xwayland (works since stage 1) | No | Player adds |
| Indie Games > No.909 | A LÖVE game, run by Debian's `love` | No | Player adds (no license found) |
| Indie Games > 2048 | libretro-2048 (Unlicense), core built by us, run by Debian's RetroArch | Yes | |
| Indie Games > FloppyBird, NyanCat | ChaiLove core (MIT), built by us, so the player's copies run | No | Player adds: NyanCat's song and its cat are not free, so leaving out the sound (the spec's idea) is not enough; FloppyBird's sprites look copied from Flappy Bird (owner, 2026-12-15) |
| Indie Games > Hurrican | Hurrican (MIT code), SDL2 with the GLES2 renderer, built by us | Yes | Its data may be shared free of charge only, the rule MAME 2003-Plus, PicoDrive and PocketSNES already ship under (`sources.tsv`: "free of charge only"). The newer terms replace an older readme that asked for written permission (owner, 2026-12-15) |
| Indie Games > GSPLauncher | 0.5's `games/GSP` (pleft/GSP, MIT code) in `cog` inside `cage` (works since stage 1) | No (the artwork check of 2026-12-15 cleared only GYATM: the Phaser examples' pictures and sounds of Breakout, Defender and Invaders, and the launcher's music and font, come without permission to pass them on) | Player adds 0.5's `games/GSP`; `cog` and `cage` are in the image |

The 0.5 features left out of the image, which the player adds instead, were approved by the owner (2026-12-15):
Bean, Planet-Busters, No.909, FloppyBird, NyanCat, GSP's Mario and Pacman, and the data of Cave Story and OpenTyrian.

**Untested until the files are here.** The copy of the owner's 0.5 card in the project has only Planet-Busters. PICO-8,
Bean, No.909, FloppyBird, NyanCat and 0.5's Cave Story data can only be tried when the owner provides them (asked
2026-12-15, no answer yet). Without them their entries are built from the research and listed as untested. Calls made
for that case (the builder's, from the review):
- PICO-8 starts on KMS; when it ends within two seconds with an error, the entry starts it again inside `cage`.
- No.909 runs with Debian's LÖVE 11.5; when it fails, its sentence says it needs an older LÖVE.
- Bean runs inside `cage` with Xwayland, as Planet-Busters does.
- Cave Story accepts both the downloaded files and 0.5's `games/nxengine/cavestory/data` (a recipe step finds the
  folder NXEngine-evo reads).

## How it is built

- **Entries.** Our entries are files in `/usr/share/gameshell/menu` and its folders (`21_Indie Games/`, `52_Utils/`),
  numbered in 0.5's order. List entries (ChocoDM, Love2D) are `action.config` folders as on 0.5, so they get the
  game list page with favourites, rescan and delete. Single programs are a new kind of our own: `<name>.app` naming a
  row of a table in the games package (like `.page` names a launcher module), with the command, the files it needs,
  the sentence when they are missing, whether it runs in `cage`, its working folder and extra environment. The table
  is code, so it is tested.
- **Starting.** All of them go through the games package's starting code (`play`): the sound environment, the MENU
  watcher, the message when it did not run. A program in `cage` is started as `cage -- <program>`; the MENU watcher
  ends `cage` and with it the program.
- **Keys.** The GameShell's keypad is a keyboard. Each program we ship gets settings for it, written into the player's
  own settings only when there are none yet (so a player's changes stay): A and B as fire and back, Start and Select
  where the program expects Enter and Escape. The keys each program uses are listed in the plan.
- **Building.** The programs we build get recipes and rows in `os/emulators/sources.tsv` (address, pinned commit,
  license, may be shared, license files), built by the same cross-compiling container. They go into a new package
  `gs-apps`, which depends on Debian's `chocolate-doom`, `freedm`, `love`, `cage`, `xwayland` and `cog`. A new card
  gets it; an update brings it.
- **Downloads of data** (Cave Story, Tyrian) happen only when the player presses A on the offer, only from the
  address in the table, with a progress note and a message when it fails; the files are checked against a known
  checksum before they are used.
- **Size.** `cog` and WebKit are about 200 MB (stage 1); the rest is small. The system part had 1.8 GB free.

## Checks

- Tests on the PC for every entry: it is shown in its place, starts the right command with the right environment,
  says the right sentence when files are missing; the table and `sources.tsv` agree; nothing without "may be shared"
  is packed.
- On the device, one round at the end (the owner asked for fewer, larger rounds): each shipped program starts, draws,
  plays sound and ends with MENU; each "player adds" entry shows its sentence. The owner plays what needs eyes and ears.

## Left to the builder

The exact pins (the research has candidates), the order of tasks, recipe details, the keys file format of each
program, the wording of each sentence (in the language file), and the icons (0.5's where we have them, else drawn in
0.5's style).
