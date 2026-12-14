# GameShell OS

Debian 13 and Linux 6.18 for the ClockworkPi GameShell. Design: `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`.

## Build

Needs only Docker, on Linux or on Windows with Git Bash.

    os/build.sh all       # everything; the card image ends up in os/out/
    os/build.sh test      # the checks; those that need a build that is not there are skipped

| Folder | What |
| --- | --- |
| `kernel/` | Linux: settings, patches, drivers for the screen and backlight, device tree |
| `uboot/` | bootloader, and the script that picks a kernel |
| `base/` | what runs on the device, as the package `gs-base` |
| `games/` | the list of games and the starter, as the package `gs-games` |
| `emulators/` | builds the emulators Debian does not have, each as a package `gs-emu-<name>`; who made them: `docs/os/licenses.md` |
| `image/` | puts it all on a card |
| `probes/` | experiments and measurements run on the device by hand |
| `tests/` | run in a container, without a GameShell |

What was measured on a real device is in `docs/os/stage-1-findings.md` and `docs/os/stage-2-findings.md`. To test an
image by hand, follow `docs/os/stage-1-checklist.md` and `docs/os/stage-2-checklist.md`.

One emulator: `os/build.sh emulators <name>`. Its source is pinned in `emulators/sources.tsv`, how it is built is in
`emulators/recipes/`, what we changed is in `emulators/patches/`.

Versions and checksums of everything that is downloaded are in `versions.env`.

## Credits

Device tree base, U-Boot settings and Wi-Fi settings: [PSPExp](https://github.com/pleft/PSPExp) (MIT, `LICENSES/PSPExp-MIT.txt`).
Panel registers, timings and backlight protocol: ClockworkPi's 5.15 patches ([`Code/Kernel/v0.6`](https://github.com/clockworkpi/GameShell/tree/main/Code/Kernel/v0.6) in their GameShell repository).
Flicker fix: javelinface's D.E.O.T. kernel.
