# Stage 4b part 3, Warehouse and Add games here: what was found

Owner's GameShell on the owner's monitor (`gs.video=hdmi`), 16 and 17 December 2026. Kernel gs15; gs-games 0.2.16,
then 0.2.17; launcher 0.3.18, then 0.3.19. Choices made on the way are in the
[decisions](stage-4b-warehouse-decisions.md).

## Add games here

Files were copied into `/data/games/Add games here` the way a Samba copy arrives.

| Dropped | What happened |
| --- | --- |
| A `.gba` and a `.sfc` | Moved to `MGBA` and `SFC9X`; the menu said so for 4 seconds |
| A `.bin` | Stayed; `Not sorted.txt` said why. The note went away once the file was taken out |
| 25 MB written over 25 seconds | Left alone until it stopped growing, then moved whole (26214400 bytes) |
| The owner's `pico-8_0.2.7_raspi.zip` (PICO-8 0.2.7 already there) | "PICO-8 0.2.7 is already here"; the zip removed, PICO-8 unchanged (same `pico8_dyn`), `pico-8-0.2.4c-old` untouched |

- The first build made the folder only at the first change: installing started the path unit but not the service. Fixed
  in 0.2.16: the package starts the service once, without waiting.
- Real PICO-8 zips carry `pico-8_manual.txt`, not `pico-8.txt`; the version is read from it since 0.2.16.

## Warehouse: the 18 games of clockworkpi/warehouse

Each was installed and started with no hands, pictured at 15 seconds, and ended by holding MENU. "Running at 15 s" was
not enough: the pictures showed four of those were error screens.

| Game | Kind | Result |
| --- | --- | --- |
| AGENT OF SHINIGAMI | GB ROM with its own cores | Runs |
| DCDOR, Road Invaders, SpaceShifter, Two Dimensions | LOVE | Run |
| Metal Fighter, Petoo's purpose, Robo | LOVE, packed on a Mac | LOVE's error screen: the hidden `._X.love` was started. Run since 0.2.17/0.3.19 |
| Diner Mafia | Python (pygame) | `python: command not found`. Runs since 0.2.17 (python-is-python3) |
| Robosses | Python (pygame), packed on a Mac | "not there any more": the archive's folder sits one folder deeper next to a `._` file. Runs since 0.2.17; its title looks cut at the right edge |
| du-pk | PICO-8 cart | Runs |
| Cat at home | TIC-80 cart | Runs |
| Infected System | PICO-8 cart | PICO-8 0.2.7 stops it: runtime error, a `for` start value not a number |
| Omamori | LOVE | LOVE's error screen: its pixel shader does not compile on the GameShell's GLES 2 chip |
| Ancient Abyss | NW.js | Did not run: no NW.js |
| ShiftQuest | Native, X11 | "Display failed": it needs an X11 desktop |
| Robots vs The World, Scratch | Native, Raspberry Pi | `libwiringPi.so` missing: built for a Raspberry Pi |

12 of 18 run. The other six are in `warehouse-known.json`, so the page says why instead of starting them.

## Warehouse's other parts, on the device

- Remove: the game's folder went to `Warehouse/.Trash`, and the game showed as not installed.
- Update: with its recorded ETag edited, Petoo's purpose showed as changed; after installing again it did not.
- Adding `github.com/clockworkpi/warehouse` said "Warehouse existed!"; `gitlab.com/x` said "Warehouse url error!".
  A well-formed address with nothing behind it is added, as in 0.5, and opening it fails.
- A game download that fails says "Is Wi-Fi connected?" even when the network is up and the file is missing.

## PICO-8 keys

With `button_keys` set to zeros, starting a cart wrote `0 0 0 0 13 14 ...` (A and B) before PICO-8 read it, and PICO-8
kept it at exit. The owner's own non-zero line is left as it is.
