# A current GameShell OS: design

Status: approved by the owner on 2026-12-12. Stages 1 and 2 are built; what they found is in `docs/os/`.

In this document **Owner** marks what the owner decided. **Call** marks a choice made for them, open to change.

**Repository:** this is GameShell-OS, separate from ClockworkPi's hardware and documentation repository. Files named
`Code/...` and `clockwork_*.pdf` are in [clockworkpi/GameShell](https://github.com/clockworkpi/GameShell). License: GPL-3.0. (Owner)

## Why

The GameShell is a good little machine with an abandoned system: ClockworkOS 0.5 dates from January 2020, and the
community images after it have stopped too. The owner wants the same device, on current software: "a retro handheld
that can do stuff", "same as it is now", and "same features at the minimum".

Success: the owner swaps their 0.5 card for this one, keeps using the GameShell the way they do now, misses nothing,
and gets security updates again. Someone coming from D.E.O.T. V2 misses nothing either.

## Goals

1. Everything in the feature list below works on the owner's GameShell. (Owner)
2. It looks and feels like the original launcher. (Owner)
3. Debian 13 and Linux 6.18 LTS underneath, updated through normal packages.
4. Anyone can rebuild the whole image from this repository; GitHub builds it automatically. (Owner agreed)
5. D.E.O.T. V2's additions on top: its look, programs and conveniences, so its users miss nothing. (Owner)

## Not goals

- Other ClockworkPi devices.
- Running 0.5's old Python 2 launcher pages.
- ROMs, console BIOS files or PICO-8 in the image. (Free games that came with 0.5, such as OpenTyrian, do belong in it.)

## What would make it a failure even if it works

- A 0.5 feature quietly missing. If one turns out impossible, the owner hears about it and decides.
- The menu or games feel slower than on 0.5.
- The screen flicker that plagued the newer community kernels comes back.
- An image that ships with a known password, or carries files we have no right to share.

## Feature list, part 1: ClockworkOS 0.5 (the minimum)

This is the acceptance list for the first release. The release is ready when every line is checked on the real device, with two
exceptions that do not hold it up but are listed in it as untested: anything that needs a working battery until
the owner has one, and the older AP6212 (A0) Wi-Fi module, which the owner's unit does not have.

**Home**, in 0.5's order: Settings, Retro Games, Indie Games, Warehouse, RetroArch, Cave Story, FreeDM, ChocoDM,
PICO-8, TIC-80, Love2D, Utils, Reload UI, Music Player, TinyCloud, Power off.

**Retro Games** (names, folders and file types as in 0.5's `action.config` files):

| Entry | System | 0.5 used | File types |
| --- | --- | --- | --- |
| MAME | Arcade | mame2003_plus | zip (hide neogeo.zip) |
| NESTOPIA | NES | nestopia | zip nes |
| SFC9X | Super Nintendo | snes9x2005_plus | sfc zip |
| PocketSNES+ | Super Nintendo | PocketSNES, standalone | sfc zip |
| MGBA | GB, GBC, GBA | mgba | gb gbc gba gbx |
| GPSP | GBA | gpsp | gb gbc gba gbx |
| gpSP+ | GBA | gpSP, standalone | gba bin zip |
| PicoDrive+ | Mega Drive, 32X, Mega CD | picodrive, tuned build | bin zip gen 32x smd iso |
| GGEAR | Game Gear | gearsystem | md gg |
| Coleco | ColecoVision | bluemsx | col |
| LYNX | Atari Lynx | handy | lnx |
| mupen64+ | Nintendo 64 | mupen64plus with rice video | z64 n64 zip 7z v64 |
| Fuse | ZX Spectrum | fuse | tzx tap z80 rzx scl trd |
| UAE+ | Amiga | uae4arm | uae adf |
| Pcsx+ | PlayStation | pcsx_rearmed, standalone | bin cue img mdf pbp toc cbn m3u ccd |

In each list: favourites, rescan, delete (to a trash folder), subfolders, and game pictures if the user adds them.

**Indie Games:** Planet-Busters, OpenTyrian, No.909, FloppyBird, NyanCat, 2048, Hurrican, GSPLauncher.
**Utils:** DinguxCommander (file manager), Bean.
**Music Player:** library, playlist, spectrum display. Playback continues while browsing menus.
**TinyCloud:** shows the address, name and key for SSH, Windows file sharing (games and music) and AirPlay audio.
**Warehouse:** browse, preview, install, update and remove programs; add another warehouse by its address.

**Settings:** Airplane mode, Power options (0.5's four profiles: dim, screen off, power off timers), Wi-Fi, Bluetooth,
Sound volume, Brightness, Storage, Time zone, Languages, Notifications, RetroArch cores, Update, Buttons layout
(xbox/snes), Skins, Gateway (Wi-Fi or USB), About, Power off.
Dropped with the owner's knowledge: GPU driver switch (one good driver now), Switch to LauncherGo (no license).

**Everywhere:** English, Japanese, Korean, Simplified and Traditional Chinese, Spanish, French, German, Bulgarian and
Russian; on-screen keyboard; Shift+Start and Shift+Select for volume; status bar with sound, Wi-Fi, battery and clock;
low battery warnings; power light blinking while the screen is off; the Konami code screen.
A logo on screen from power-on until the menu appears, instead of kernel text. (Owner)

**Hardware:** screen, backlight, keypad, speaker, headphones (which mute the speaker), Wi-Fi, Bluetooth, HDMI with
sound, network over USB, battery level and charging, power button, power light. The board cannot see plugs with a
microphone contact (3 rings), so Sound has a "Headphones" switch that turns the speaker off by hand.

## Feature list, part 2: D.E.O.T. V2 (on top)

From build 200903, its last, and the release notes in its forum thread. "Extras" below means everything in this part.

**More in Retro Games**

| Entry | System | Plan |
| --- | --- | --- |
| SCUMMVM | Point-and-click adventures | Debian's ScummVM. Needs a pointer: the D-pad moves it |
| id | Heretic, Hexen, Strife | Chocolate Doom's other games; the user adds the game files |
| FBNeo | Arcade | Left out for now (owner, 2026-12-22): its license would rule out donations for good |
| Wswan | WonderSwan | beetle-wswan |
| Virtual Boy | Virtual Boy | D.E.O.T. called its own "TERRIBLE": kept, marked slow |
| PCSX | PlayStation | RetroArch's version, next to 0.5's standalone one |
| Fceux+, Ohboy+ | NES, Game Boy | Left out (2026-12-22, see the stage 6 design). D.E.O.T.'s author found RetroArch runs these better. Kept only if they build today; Nestopia and mGBA cover the same games |
| Drastic+ | Nintendo DS | Closed program, no right to share found. Like PICO-8: the menu entry stays, the user adds their own copy |

**More programs:** LowRes NX (free license, current), SamplerBox (share-alike license), BatMon, and the Abbaye des Morts
game it had an icon for (GPL). The three "D.E.O.T. Extra" apps (mail, manual, operation) are in Chinese and come from the
original D.E.O.T. edition: included only if we find a license, otherwise the user copies them.

**Conveniences**
- **Sleep:** an entry in Home and in Power off. A setting chooses what the power button does: shut down (the default, as
  on 0.5) or sleep. Sleep may use noticeable power, since this kernel offers only light sleep on this board; how long
  a battery lasts asleep can only be measured once there is one. (Corrected 2026-12-24: deep sleep works with a boot
  loader of our own, and the button sleeps unless the player chooses otherwise. See `2026-12-24-stage-6-sleep-design.md`.)
- **Speed:** normal (1008 MHz), 1200 and 1400 MHz. Off by default, with a warning and a test before it is used.
  Temperature control always stays on, and every start is at normal speed. (Corrected 2026-12-23: the kernel does list
  1200 MHz, for other boards with this chip. See `2026-12-23-stage-6-speed-design.md`.)
- **Game buttons:** left as they are, as on 0.5: MENU quits, Shift+MENU opens RetroArch's menu (owner, 2026-12-24).
- **RetroArch:** nicer menu, shaders, filters and on-screen assets installed; "Restore RetroArch settings" when a change
  broke it.
- **Small things:** battery percentage in the title bar, Left/Right to jump a page in long lists, Wi-Fi address in the
  network details, forgetting a Bluetooth device, optional boot sound, quiet or detailed boot messages.
- **The look:** D.E.O.T. theme, its light version, its boot picture, and its own words for the menu (PLAY, CONNECT,
  TOOLS). One choice in Skins switches all of it. (Built 2026-12-28 without the boot picture, which is part of the
  kernel and has no known license, and with a light version of our own. See `docs/os/stage-6-look-decisions.md`.)

**Not needed any more:** these solved problems this system does not have. Resize (happens by itself), Empty Mail (no mail
is created), Swap File (compressed memory does that), RetroArch and Debian updaters (Settings > Update), kernel chooser
(one current kernel, plus the previous one as a fallback).

BatMon drew the battery on top of any game. Without a desktop that works inside RetroArch, but perhaps not over
standalone emulators. If not, those get the low battery warning through the power light instead, and the owner is told.

## Approaches considered

| Approach | For | Against |
| --- | --- | --- |
| **New launcher, classic look** (chosen by the owner) | Feels like a GameShell, modern code, small | Most new code |
| RetroArch as the whole interface | Quickest | Games only; cramped at 320x240 |
| Port the original launcher | Every page comes along | About 20,000 lines of Python 2 tied to a removed Wi-Fi tool and a desktop underneath |

ClockworkPi's Go launcher was ruled out: it has no license, so it cannot be shared.

## How it is built

### Base system

- Debian 13 (armhf), Linux 6.18 LTS, U-Boot 2026.07. The spike's kernel drivers, device tree and U-Boot settings are
  the starting point. They are known to work on the owner's unit. Nothing else from the spike is kept as is.
- Add what the spike left out: CPU temperature with slowing down when hot (`CONFIG_SUN4I_GPADC`), **before any
  emulator runs on the device**; headphone detection; HDMI; USB network; exFAT.
- The screen clock divider stays at 6 (D.E.O.T.'s flicker fix; no flicker on the owner's unit).
- Both Wi-Fi/Bluetooth modules are supported: AP6212 (A0) and AP6212A (A1, the owner's).
  On A1 Bluetooth pairs and plays without a patch file, with cuts while Wi-Fi is on. The 26 MHz patch file from 0.5's
  card makes them clearly fewer (stage 1 findings); it is only added if its license allows.
- Bluetooth covers controllers, keyboards and sound. Sound from menus, music and games can go to Bluetooth headphones;
  games may lag there. (Call)
- Power button: a short press shuts down, and the next press boots. (Owner) That is the default; sleep can be chosen
  instead, see part 2. (Corrected 2026-12-24: with stage 6 part 2c it sleeps by default, and shutting down is in the
  menu. See `2026-12-24-stage-6-sleep-design.md`.) When it shuts down, a running game is told to close first, so
  its in-game save is written. No confirmation is asked.
- A failed kernel update must not leave the device dead: the previous kernel stays on the card and can be chosen.

### The card (Call)

| Part | Format | For |
| --- | --- | --- |
| 1 | FAT, 256 MB | kernel, settings, logs readable on a PC |
| 2 | ext4, 4 GB | the system |
| 3 | exFAT, the rest | `games` and `music`, opens directly in Windows |

The third part grows to fill the card on first boot. It is checked at each boot, since handhelds lose power suddenly.
Minimum card: 8 GB, as today. Windows offers to format part 2 when the card is inserted; the guide says not to.

### Names and folders (Call)

Keep 0.5's: user `cpi`, `/home/cpi/games/<system>`, `/home/cpi/music`, `/home/cpi/apps/Menu`, and the
`action.config` format.

What carries over from a 0.5 card:
- **Games and music:** copy the folders as they are.
- **In-game saves:** yes, for emulators whose save format is the same. The guide says which. Save states: not promised,
  they rarely survive a new emulator version.
- **Menu entries the user added:** yes. Old emulator paths in `action.config` are pointed at ours. Built-in entries win
  over a copied folder of the same name. Old download links (`SO_URL`) are ignored.
- **Favourites:** no. 0.5 stored them as a file group, which the games part cannot hold. They are kept in a list now.
- **Programs built for 0.5** that the user copies (Planet-Busters is one): best effort, through the same one-window
  compositor plus the old libraries Debian still has. Planet-Busters is tried in stage 1. If it cannot run, the owner
  decides what happens to its entry.

Saves and save states live in `saves/<system>` on the games part, so they can be backed up from Windows. Normal updates
never touch that part. Writing a full image to the card erases it, so the guide says to copy it off first.

### Launcher

- Python 3 and pygame 2, drawing straight to the screen. No desktop underneath.
- Free to reuse, with credit: code and artwork from ClockworkPi's `launcher` and `launcher_deot`, both GPL-3. So this
  launcher is GPL-3 too. Nothing from `LauncherGoDev` or `launchergo`.
- A menu entry is a folder or file, as in 0.5: a script to run, an `action.config`, or a page written for this
  launcher. Pages live apart from each other, so one broken page does not take down the menu.
- Starting a game: the launcher gives up the screen, waits, and comes back where it was.
- Buttons in a game are 0.5's by default: MENU quits, Shift+MENU opens RetroArch's menu. (Owner: same as now) Standalone emulators
  and indie games keep their own keys. Holding MENU for three seconds ends anything that does not react. (Call)
- A small background helper handles what must work everywhere, games included: volume keys, hold-MENU, power light,
  low battery warnings. (Call)
- Programs that need a desktop start inside a one-window compositor that runs only as long as they do.
- Settings talk to the standard services: NetworkManager, BlueZ, the sound system, systemd.

Layout, unchanged from the original at 320x240:

```
 GameShell                    ♪ ))) ▮ 12:14     title bar, 24 px
 ------------------------------------------
      ( )         (( ))         ( )
   Settings    Retro Games   Indie Games        icons, the chosen one ringed
 ------------------------------------------
 ✚ Nav.                            A Enter      footer: what the buttons do here
```

**Themes:** the same folder layout and `config.ini` as 0.5's skins, so the classic and D.E.O.T. skins both load.
The classic one is the default. Skins may replace images, colours and fonts, not code. D.E.O.T. needs an
adapted copy: its `config.ini` sets only colours (its font is chosen in its launcher code), and that font, Eurostile, is
a commercial typeface we may not ship. Ours uses a free lookalike; users may add their own font file. (Call)

### Games

- Debian's RetroArch (1.20), which Debian keeps secure, and our own builds of each emulator Debian does not have, from
  pinned sources. RetroArch's ready-made builds for this chip stopped in November 2020. (Owner, 2026-12-13; the first
  version of this text had our own RetroArch)
- Each entry in the table keeps its name and file types. The emulator behind it may be a newer relative when the old
  one is dead, as long as it runs the same games at least as well. Both Super Nintendo and both GBA pairs stay.
- Settings > RetroArch cores lists emulators, installs or removes ours, and deletes ones the user added by hand. (Call)
- Games that need a console BIOS say which file is missing and where to put it.
- Target: full speed for everything 0.5 ran at full speed. N64 is best effort, as on 0.5.

### Programs we may not be able to include

Every program in the image is built from source we may share, and its artwork and music are checked too, not only its
code. This applies to every indie game and to each skin. Where that fails, the menu entry still exists and says
how to add it.

| Program | State |
| --- | --- |
| Planet-Busters, No.909 | No source or license found: the user copies them from their own 0.5 card |
| PICO-8 | Paid: the user adds their own copy, as on 0.5 |
| NyanCat | Code is free; its music is probably not: replace or leave out the sound if so |
| Drastic | Closed, and its makers' site is gone: the user adds their own copy |
| D.E.O.T. boot sound and Extra apps | Origin unknown: include only with a license |
| Hurrican, Bean | License not settled: include only if it allows; otherwise the user copies them from their own card |
| Cave Story | Freeware data: include only if its terms allow |
| GSPLauncher | Games are MIT, but need a web browser. Found in stage 1: `cog` inside `cage`, about 200 MB, played by the owner |
| Warehouse's game jam games | From 2019, many for Python 2. The store works; games known not to run are marked |

### Remote access (Call, differs from 0.5)

0.5's TinyCloud page has no off switch and shows the same name and key, `cpi`, on every device. Here TinyCloud has one switch, **off** on a new card.
Turning it on creates a key unique to that device and shows it on the page, where 0.5 shows `cpi`. SSH can also be turned on by putting a public key
file on the card's first part, as in the spike. That stays in the release and is how test images are reached before
TinyCloud exists.

### Updates

Our parts (kernel, emulators, launcher) are Debian packages in a signed repository on this project's GitHub Pages.
Settings > Update installs them together with Debian's own security updates. A full image is only needed for a new card.

Two channels (Call): GitHub builds new packages into **testing** by itself; nothing reaches **stable**, which devices use
by default, until the owner has tried it and promoted it. A kernel is never promoted untested.

The owner has to: create the signing key and store it as a GitHub secret (with a backup), switch on GitHub Pages, and
promote updates. Debian keeps its part secure by itself, but **our kernel and emulators only stay current as long as
someone promotes new builds.**

### Building and releasing

- Everything lives in this repository, under `os/`. One command builds the image with Docker on Windows or Linux.
- GitHub Actions builds the same thing, runs the checks and attaches the image to a release.
- Every source is pinned to a version and a checksum. No ROMs, BIOS files or passwords in the image: a check in the
  build fails if a set password or a known BIOS file is found.
- Each release carries the license texts and says where the source is. MAME 2003-Plus may only be shared free of
  charge, so the image must never be sold. FinalBurn Neo's license also rules out asking for donations for a project
  that uses it; it is left out for now (owner, 2026-12-22).

## Checking it

- Launcher: automatic tests without a device, including pictures of each page at 320x240 compared to approved ones.
- Image: checked for the right files and services. An emulator is not used for a full boot; it proved slow and has none
  of the hardware.
- Device: a script run over SSH covers what a program can measure (temperature, frame rate, memory, services, network).
  A short checklist covers what needs the owner's eyes, ears and hands.
- Only the owner can test on hardware, so each stage ends in one image and one checklist, not many small ones.
- Speed is compared to 0.5 on the same device: time from power to menu, and frame rate in one game per system. The 0.5
  numbers are taken from the owner's old card in stage 1, with games the owner already has. A system they have no game
  for is checked with a freely shared homebrew game.

## Order of work

Each stage gives the owner something to try. Each gets its own plan.

1. **Base.** Temperature control, the card layout, power button, headphones. Updates proven with a local package
   repository. 0.5's speed measured. Also early answers to what could change this design: HDMI, Bluetooth pairing and
   sound, sleep and waking up, pygame and RetroArch drawing without a desktop, Planet-Busters, and a browser for
   GSPLauncher.
2. **Games.** RetroArch and all 15 entries, startable from a plain list. Saves.
3. **Launcher.** Home, Retro Games, every Settings page, themes, languages. The boot logo.
4. **Apps.** Music, TinyCloud, Warehouse, Indie Games, Utils, the rest of Home, HDMI finished.
5. **First release.** GitHub builds, the public package repository and its key, a guide, the full part 1 checklist.
6. **D.E.O.T. extras.** Everything in part 2. It reaches devices as a normal update, so nobody has to write a new card.

The first release does not wait for stage 6 (Call): people get a working 0.5 replacement sooner, and the update path gets
its first real use. The launcher is built with stage 6 in mind from the start: themes can change words and fonts, and game
buttons are a setting.

## Risks

| Risk | What we do |
| --- | --- |
| HDMI shares its pins with the screen, so only one works at a time, and it is untested on this kernel | Tried in stage 1: works up to 1280x720, switching needs a restart, sound comes in stage 4 |
| The owner's battery appears dead | Battery features wait for a new one; everything else runs on USB power |
| 1 GB of memory | No desktop; the launcher frees what it can while a game runs |
| Updates depend on one person promoting them | The guide says so; testing builds keep coming, so others could take over |
| One tester, one device | Measure over SSH; invite others on the forum once stage 5 is out |
| Sleep may not wake up, or may use too much power, on this kernel | Light sleep woke every time in stage 1, deep sleep 29 of 29 times in the trial of 2026-12-24, at about 0.26 W. If waking fails it restarts by itself |
| Raised speeds can crash or damage a device | Off by default, a warning, temperature control, automatic way back |

## Left to the builder

File layout inside `os/`, module structure, the exact emulator versions and build flags, the compositor, the browser for
GSPLauncher, how the image tests compare pictures, the sound system (it must do
speaker, headphones, Bluetooth and HDMI), and how the previous kernel is chosen after a failed update.
