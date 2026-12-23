# GameShell OS

Debian 13 and Linux 6.18 for the ClockworkPi GameShell. Design: `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`.

## Build

Needs only Docker, on Linux or on Windows with Git Bash.

    os/build.sh all       # everything; the card image ends up in os/out/
    os/build.sh test      # the checks; those that need a build that is not there are skipped
    os/build.sh extras-check   # after "image": adds and removes every extra (Settings, Extras) on a copy of that system

`os/build.sh image` keeps what comes from Debian in the Docker volume, with the packages it downloaded, and makes it again only
when Debian's lists, that part of `image/build.sh` or what our packages need from Debian change: then a card takes about a
minute instead of six. `GS_VOLUME=<name> os/build.sh ...` works in another volume than `gs-work`, to keep a second build apart.

| Folder | What |
| --- | --- |
| `kernel/` | Linux: settings, patches, drivers for the screen and backlight, device tree |
| `uboot/` | bootloader, and the script that picks a kernel |
| `base/` | what runs on the device, as the package `gs-base` |
| `games/` | finds, starts and ends games, as the package `gs-games`; its plain list appears when the launcher cannot run |
| `launcher/` | the menu (`gslauncher`) and its helper with the rights of root (`gshelper`), as the package `gs-launcher` |
| `emulators/` | builds the emulators Debian does not have, each as a package `gs-emu-<name>`; who made them: `docs/os/licenses.md` |
| `extras/` | the small packages of Settings, Extras (what D.E.O.T. had; the table is `games/gsgames/extras.py`), and `check.sh`, which tries them all |
| `image/` | puts it all on a card |
| `probes/` | experiments and measurements run on the device by hand |
| `tests/` | run in a container, without a GameShell |

What was measured on a real device is in `docs/os/stage-*-findings.md`. To test an image by hand, follow
`docs/os/stage-*-checklist.md`. How the launcher of ClockworkOS 0.5 behaved is in `docs/os/classic-launcher.md`.

The launcher's pages are compared with approved pictures in `tests/pictures/`. After a change that is meant to be seen:
`touch os/out/pictures/.new`, run the tests, look at the new ones in `os/out/pictures/`, copy them over, remove `.new`.
New sentences go into `00_English.ini` with `tests/sync_words.py`.

One emulator: `os/build.sh emulators <name>`. Its source is pinned in `emulators/sources.tsv` (the two extras we build: `extras.tsv`), how it is built is in
`emulators/recipes/`, what we changed is in `emulators/patches/`.

Versions and checksums of everything that is downloaded are in `versions.env`.

## Releases

GitHub builds every push to `main` (`.github/workflows/build.yml`): tests, then the kernel and each emulator whose
inputs changed since the last release (`release/plan.py`; the rest is taken from that release), then the image. It
publishes a pre-release `b<number>` with every package, the image, the sources (`release/sources.sh`, and each
emulator's from `emulators/fetch.sh`), the list of Debian's packages in the image, the licenses and notes made from the
commit subjects (`release/notes.sh`). packages.alejandro.md puts a pre-release into the suite `gameshell-testing`.

To promote a build, untick "Set as a pre-release" on GitHub. `promote.yml` rewrites its notes to cover everything since
the last promoted build, and packages.alejandro.md puts it into `gameshell`, where GameShells update from. A GameShell
with `testing.txt` on its card's first part updates from `gameshell-testing` instead. A build is never promoted
untried, a kernel never without running it on a GameShell.

`os/deploy.sh` keeps working as before: a GameShell it feeds updates only from this PC.

## Credits

Device tree base, U-Boot settings and Wi-Fi settings: [PSPExp](https://github.com/pleft/PSPExp) (MIT, `LICENSES/PSPExp-MIT.txt`).
Panel registers, timings and backlight protocol: ClockworkPi's 5.15 patches ([`Code/Kernel/v0.6`](https://github.com/clockworkpi/GameShell/tree/main/Code/Kernel/v0.6) in their GameShell repository).
Flicker fix: javelinface's D.E.O.T. kernel.
