# Stage 4b part 3: Warehouse and "Add games here"

Status: approved by the owner, 2026-12-16 ("Yes, that's right, go ahead").

## Intent

Two ways to get games onto the GameShell without SSH:

1. **"Add games here"** (the owner's wish, 2026-12-16): drop a file into one folder over TinyCloud's Windows sharing and
   the GameShell puts it where it belongs. It came from updating PICO-8 to 0.2.7, which took unpacking a zip by hand over
   SSH. The owner's condition: "something has to let the user know this is what it is for", or nobody finds it.
2. **Warehouse**, as 0.5 has it (part of the "same features at the minimum" rule): browse the online game lists, preview,
   install, update and remove a game, add another warehouse by its address.

They do not depend on each other. "Add games here" is built first: it is smaller and the owner will use it more.

## Goals

- A player who has never heard of the folder finds it: from the folder's name, from a read-me inside it, from the
  GameShell's message when a Home entry lacks its files, and from the TinyCloud page.
- Dropping the PICO-8 zip updates PICO-8 with no other step; the old copy is kept.
- ROMs and carts land in the folder the menu reads them from.
- Warehouse does everything 0.5's does (docs/os/classic-apps.md section 3), with 0.5's look and keys, and with the bugs
  that section marks "worth fixing" (17, 18, 19, 20, 22) fixed.
- Warehouse works with the warehouse as it is online today: `github.com/clockworkpi/warehouse`, two folders, 18 games
  (15 "launcher" games, 2 PICO-8 carts, 1 TIC-80 cart). Its file links now answer with a redirect, which must be followed.

## Non-goals

- An upload page in a browser (option C) and sorting files dropped anywhere else than the one folder (option B).
- Downloads that go on after the launcher stops; aria2 and SQLite as 0.5 used them.
- Warehouses anywhere else than GitHub (0.5's rule: `github.com/<user>/<repo>`, `master/index.json`).

## Anti-goals (a failure even if it works)

- Overwriting or deleting a player's file without keeping the old one, or touching anything outside the folders named here.
- A file half-way through its copy being moved or unpacked.
- Game jam games or the owner's files in the repo or on the image: Warehouse downloads them on the player's request only.
- A dropped file disappearing with no word: what is not recognised stays in the folder, and the player is told.

## Constraints

- Everything in this project's rules: GPL-3, Debian 13 armhf, packages raised in `os/versions.env` (and recipe
  REVISIONs), tests first, no em dashes in text, signed commits, nothing pushed.
- Games live on the data drive, `/data/games` (the Samba share `games`, owned by `cpi`).
- The GameShell's screen is 320x240; on a TV the wide menu (426x240) is used by list pages (`ListPage.wide`).
- The launcher is single-threaded with pages; long work (downloads) runs in a thread, as `pages/fetch.py` does.

## Approaches

For "Add games here" (the owner chose **A**, 2026-12-16):

- **A. One "Add games here" folder in the games share** (chosen): anything dropped there is recognised from its name,
  moved or unpacked into the right folder, the old copy kept, and a note shown. The player never needs to know folders.
- B. Drop the file in the program's own folder (`games/PICO-8`) and it is unpacked there: less to build, but the player
  must know each folder.
- C. An upload page in a browser at TinyCloud's address: no Windows sharing needed, the most work.

For Warehouse's downloads (my call): `gsgames.fetch` in a thread of the launcher, as Cave Story's download does, rather
than aria2 as in 0.5. It is already in the tree and tested, shows progress, and needs no extra service. *Cost: a download
stops when the launcher stops (a restart, a power off), where 0.5's aria2 went on.*

## Part 1: "Add games here"

### Where the player sees it (owner's condition; details are my proposal, owner said "That covers it")

1. The folder `/data/games/Add games here`, made by the games package if missing, so it is the first thing seen in
   `\\<address>\games`.
2. `Read me.txt` inside it (written by the package, kept up to date by it, Windows line endings): what it accepts (the
   PICO-8 zip for Raspberry Pi, ROMs with the endings the menu knows, `.p8.png` and `.p8` carts, `.tic` carts, `.love`
   games), that a sorted file leaves the folder, and that an unknown file stays with a note.
3. A Home entry the sorter can fill (PICO-8, No.909; see the table) says, when it lacks its files, where to drop them, with the address when Wi-Fi is on:
   ```
   PICO-8 is not here yet.
   Drop pico-8_..._raspi.zip into
   \\192.168.1.117\games\Add games here
   ```
   The address shows only when TinyCloud is on (owner, 2026-12-16). When TinyCloud is off, or without Wi-Fi, it says to
   turn on TinyCloud, or to put the card in a PC and use the `games` drive's `Add games here` folder; the read-me says
   both ways too. Entries that need a whole folder (Planet-Busters,
   OpenTyrian, NyanCat, GSPLauncher, FloppyBird, Cave Story) keep today's message (my call: the sorter takes files, not folders).
4. Not on the TinyCloud page (owner, 2026-12-16: "it should not be part of the screen we already made"): the folder is
   only a folder in the games share; the TinyCloud page stays as it was.
5. After files are sorted, a note on the GameShell for a few seconds (the launcher's notification), for example
   "PICO-8 0.2.7 added" or "3 games added to GBA". During a game it waits until Home is back.

### What it recognises

| Dropped | Goes to | Old copy |
| --- | --- | --- |
| `pico-8_<version>_raspi.zip` (the one with `pico-8/pico8_dyn` or `pico8` for ARM) | unpacked to `/data/games/PICO-8/pico-8` | the old folder becomes `pico-8-<old version>-old` (as done by hand for 0.2.4c) |
| `no-909.love` | `/data/games/No.909` | as for a ROM |
| A ROM, by its ending, through a new list in the games package naming one home folder per ending (my call: the folder the menu shows first for it, for example `.sfc` to SFC9X, `.gba` to MGBA) | that folder under `/data/games` | a file of the same name and different content goes to that folder's `.Trash` (`scan.trash`), where Retro Games does not list it and a PC can bring it back |
| An ending that means different consoles (`.bin`, `.7z`, `.iso`, `.cue`, `.chd`; the list says which) | stays, with a note naming the folders it could go to | none |
| `.zip` holding only ROMs of one system | unpacked into that system's folder (RetroArch reads zips for some systems: keep the zip there if the system's folder already holds zips, builder's call) | as for a ROM |
| `.p8.png`, `.p8` | `~/.lexaloffle/pico-8/carts` | as for a ROM |
| `.tic` | `/data/games/TIC-80` | as for a ROM |
| `.love` | `/data/games/Love2D` | as for a ROM |
| Anything else | stays, listed in `Not sorted.txt` next to it with the reason | none |

A file of the same name and the same content is simply removed from the drop folder (nothing to do).

### How it works (my calls)

- A systemd path unit watches the folder (`gs-add.path`, `PathChanged`, and `DirectoryNotEmpty`) and starts
  `gs-add.service` (user `cpi`), which runs a sorter in `gsgames` (new module `add.py`, a command `gs-add`).
- The sorter takes a file only when its size and time have not changed for 5 seconds (Samba writes in parts); otherwise
  it waits and looks again, up to a few minutes.
- It moves within `/data` (one drive): no copy. Unpacking goes to a new folder next to the target, then renames, so a
  failed unpack leaves the old copy as it was.
- It writes what it did to a small file the launcher reads (or tells the helper; builder's call), which gives the note.
- `Read me.txt` and `Not sorted.txt` are never sorted.

## Part 2: Warehouse

### What the player sees (0.5's, classic-apps.md section 3)

- Home entry "Warehouse" in 0.5's place (after Indie Games), with 0.5's look of list rows, icons, footers and boxes.
- Top level: the predefined warehouse, the added ones, "Add new warehouse...". Inside: folders and games.
- A game row is grey until installed; while downloading, "NN%" at the right; the title bar's download symbol while any
  download runs.
- Keys and footers as 0.5: A open/download/play, B back, Y Update (top) or Preview (game), X Remove (with "Are you
  sure?"), the keyboard for "Add new warehouse..." prefilled with `github.com/clockworkpi/warehouse`.
- On a TV, the list is wide (as other lists).

### Downloads (my calls, after the builder check)

- One downloader for the whole launcher, not owned by the page: downloads go on when the player leaves Warehouse and
  during a game (the launcher stays alive under a game); the title bar's download symbol shows while any runs.
- Unpacking waits until no game runs, so it does not take the processor from a game; the row says "Waiting" until then.

### Changes from 0.5 (fixes; my calls)

1. **Installed means the game's folder is there** (0.5: the archive was cached), so a failed unpack does not look
   installed (bug 17). The archive is deleted after a good unpack.
2. **Update reaches games** (bug 18): Y at the top level fetches the lists again; a game whose archive changed on the
   server (size or ETag differs from what was recorded at install) shows "New" at the right; A on it asks "Update?" and
   reinstalls: the new archive is unpacked next to the old folder; files in the old folder that the new archive does not
   hold (saves, scores) are copied in; then the old folder goes to `/data/games/Warehouse/.Trash`.
7. X Remove moves the game's folder to `/data/games/Warehouse/.Trash` rather than deleting it (anti-goal: a player's
   saves are never deleted).
3. Scroll position and selection reset when changing level (bugs 19, 20); the folder level's footer is blank for Y/X.
4. The confirm page asks "Remove <title>?" (bug 22).
5. Lists, previews and the record of installed games are JSON files, no SQLite; added warehouses in one JSON file.
6. Redirects are followed (today's links answer 307), and the double slash in the links is kept as written.

### Where things live (my calls)

- Games: `/data/games/Warehouse/<title>/` (unpacked as the archive holds it: a folder named like the title).
- Lists, pictures and the record: `/data/games/Warehouse/.lists/`, so they travel with the data drive and show in the
  share only as a hidden folder.
- Added warehouses: `~/.config/gameshell/warehouses.json`.
- PICO-8 carts from Warehouse go to `~/.lexaloffle/pico-8/carts`, TIC-80 carts to `/data/games/TIC-80`, as 0.5.

### Running a game (my calls)

- A "launcher" game with a `.love` file and a `.sh` that only runs `love <file>`: run by our LÖVE command (so it goes
  into cage on a TV and MENU held ends it), not by its script.
- Any other "launcher" game: its `<title>.sh` with bash, in its folder, watched like any program (MENU held ends it).
- `pico8`: PICO-8 with that cart, or "PICO-8 is not here yet" with the "Add games here" message if PICO-8 is missing.
- `tic80`: TIC-80 with that cart.

### Games that do not run

Every game of today's warehouse is installed and started on the owner's GameShell during the build. A list in the games
package marks those that do not run (by title and warehouse), with a short reason; such a row shows "Does not run" when
selected, and A says why instead of starting it. Games in other warehouses are not marked.

## What is left to the builder

- Wording of the read-me, the notes and the boxes (plain, short, in 0.5's tone; translatable like other launcher text).
- How the sorter tells the launcher (file or helper).
- Zip handling for systems whose emulator reads zips.
- Exact place of the "Add games here" address on the TinyCloud page.
- Icons: 0.5's Warehouse icons have no license (classic-apps.md 1); draw new ones in the style of the others, as in part 1.
