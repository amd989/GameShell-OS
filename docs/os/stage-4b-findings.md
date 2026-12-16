# Stage 4b part 1: what was found and measured

Owner's GameShell, 15 and 16 December 2026. Kernel gs13, gs-base 0.3.7, gs-games 0.2.9, launcher 0.3.12, gs-apps 0.1.1.

Each entry was started from Home with the keypad (`press.py` as a keypad of its own), from a freshly started launcher.
The picture is what the display showed (`grab.py`, or `grim` inside cage); sound is the program's stream in `pw-top`.
"Ends" is the time from pressing MENU until the program and all it started were gone. MENU is held 3 s on purpose,
so a program that reacts at once ends a little over 3 s; RetroArch, LÖVE and Chocolate Doom end on their own Escape
first.

## Each entry of Home

| Entry | Before its files are there | Picture | Sound | Ends | Back in Home |
| --- | --- | --- | --- | --- | --- |
| Cave Story | Offers the download (cavestory.org, about 1 MB); the bar; the game starts | Intro (at twice its size then; fixed afterwards) | Yes | 3.9 to 4.1 s | Yes, no message |
| FreeDM | (ships) | Title | Yes | 3.2 s | Yes |
| ChocoDM | "No games here yet", names the folder and `.wad` | FreeDM's WAD copied there for the test: the game | Yes | 3.3 s | Yes, the list |
| PICO-8 | Its copy sentence | Not run: no PICO-8 here | | | |
| TIC-80 | (ships; makes `games/TIC-80`) | Surf | Yes | 3.6 s | Yes |
| Love2D | "No games here yet", names the folder and `.love` | | | | |
| DinguxCommander | (ships) | `/data` and `/home/cpi` side by side | (none) | 3.7 s | Yes |
| Bean | Left out by the owner, see below | | | | |
| Planet-Busters | Its copy sentence | Its start screen, then the first scene | Straight to the chip, not through PipeWire (as on stage 4a); for the owner's ears | 3.5 s | Yes |
| OpenTyrian | Offers the download (camanis.net, about 5 MB); the bar | In December: "Activate Christmas?", A answers; then the intro; A and B work its menus | Yes, after the question | 3.5 to 3.7 s | Yes |
| No.909 | Its copy sentence | "Press Start" | Yes | 0.3 s | Yes |
| FloppyBird | Its copy sentence | Title | Yes | 0.9 s | Yes |
| NyanCat | Its copy sentence; found also as 0.5's folder one level down | The cat | Yes | 0.5 s | Yes |
| 2048 | (ships) | Title | Yes | 2.4 s | Yes |
| Hurrican | (ships) | Intro | Yes | Under 1 s by hand; 6.4 s with the "did not react" sentence while its loading screen is up | Yes |
| GSPLauncher | Its copy sentence | Not run: no 0.5 GSP folder here | | | |

Nothing was written under `/usr` while the five programs we build ran (Task 5's check, `home_programs.sh`).

## What the device showed

| What | Why | Now |
| --- | --- | --- |
| The update stopped at `love` and "Run it again" never helped | Debian's love names its man page in its setup. The old dpkg settings left the page out; the new gs-base lets it in, but that file waited as `.dpkg-new` until gs-base was set up, and gs-base waited for love | The setting ships as a plain file, so it counts as soon as gs-base is unpacked; gs-update unpacks again a package whose own setup failed. On the device: the first update (old updater) ends "Run it again", the second ends "Up to date" |
| TIC-80: "`/data/games/TIC-80` is not a folder" | It stops when its cartridge folder is missing, as on a new card | It runs in that folder, which is made first |
| FreeDM and the ChocoDM list: "No such file or directory" | Chocolate Doom is in `/usr/games`, which systemd leaves out of the launcher's PATH | gs-play adds `/usr/games` to the PATH of what it starts |
| DinguxCommander did not end while its menu was open; stopped after 6 s | Every window has its own loop; the end closed only the menu | The end is passed on to the window below |
| DinguxCommander's disk information named `/dev/mmcblk0p3` | This card is `mmcblk1` | It asks about `/data` |
| OpenTyrian stayed black and silent | Its default is a window of 640x400, which nothing shows on the bare screen; its sound starts only after the Christmas question nobody saw | First settings: the whole screen, no scaler. The question shows |
| OpenTyrian's menus answered only SELECT and START (the owner) | Its menus know only Enter and Escape; and the device still had the first build, as the key change came without a new package revision | A, B, X, Y become Enter, Escape and its sidekick keys where it reads them; its playing keys are in its first settings. On the device: A answers, chooses, B goes back |
| Planet-Busters and Bean: black, then stopped after 6 s | The launcher has no login session, so cage's libseat waited 10 s for one, ignored the end, and gave up | cage takes the screen without a session (`LIBSEAT_BACKEND=noop`) |
| Then Planet-Busters: "video system not initialized" | The launcher's `SDL_VIDEODRIVER=kmsdrm` reached the program inside cage, where it has to use X11 | Inside cage SDL chooses for itself |
| Hurrican: "did not react and was stopped" | It reads no input during its loading screen (about 18 s after the intro, or after Escape skips the intro) | Unchanged: the stop after 6 s is the safety net for this |
| Cave Story, its very first start after the download: black, stopped after 6 s | Not found: five later starts, the same path included, were all right | Unchanged; on the owner's checklist |
| Bean: its scripts are refused ("errnum 4" at `super`), then `libcurl.so.4` and `libdbus-1.so` are missing | 0.5's Menu repository stores Bean's scripts with Windows line endings, which this Bean binary rejects; with them converted it asks for libraries by the names only `-dev` packages give | The owner left Bean out of Home (2026-12-16) |

## The test itself

Restarting the launcher for each entry hit its limit of four starts in five minutes, so the plain list took over, and
the next key presses of the test chose Power off in that list. The round's script now clears the count before each
restart. The owner switched the GameShell on again.

## What the final review found, and the fixes

| What | Now |
| --- | --- |
| "The games part is not there" could never be said: `/data` is always there, as the empty mount point | Home's programs that use the games part ask the card first, as the game lists do, and say its own reason |
| A WAD started from ChocoDM before FreeDM left Doom with no fire key, for good | Chocolate Doom from a list gets the keypad's Doom settings too |
| Hurrican and TIC-80 on the owner's GameShell kept the keys saved by their first builds | Those settings moved aside (`.bak`); TIC-80 saved the keypad's keys at its next start |
| Nothing checked that a changed recipe gets a new revision (it cost two rounds here) | A test does: `emulators/revisions.tsv` |

## What the owner found afterwards

| What | Why | Now |
| --- | --- | --- |
| Cave Story was too big for the screen (the owner) | Without saved settings NXEngine-evo takes "640x480 Windowed", twice the screen: the GameShell showed a quarter of it. The round's pictures showed it too, unnoticed | Its default is 320x240, the game's own size; the whole scene and the title menu fit |
| OpenTyrian's menus answered only SELECT and START (the owner) | See above | A, B, X, Y work its menus |
