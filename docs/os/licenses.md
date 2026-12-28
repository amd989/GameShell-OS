# Who made the emulators, and what may be done with them

GameShell OS itself is GPL-3.0. The emulators have licenses of their own. **Several may only be passed on free of charge,
so a card or an image with GameShell OS on it must never be sold.**

Each emulator is a package (`gs-emu-<name>`) that carries its license texts, our changes and the address of its source in
`/usr/share/doc/gs-emu-<name>/`. With every release we publish the exact source each one was built from. Console BIOS
files found in a source are taken out of it first: we have no right to pass them on.

Debian's own packages are used for RetroArch, mGBA, Nestopia and Gambatte.

| Package | Source | Commit | License | May be passed on |
| --- | --- | --- | --- | --- |
| gearsystem | https://github.com/drhelius/Gearsystem | `7babc530c30b5bfd06f300a899e44074f8cadcbc` (3.9.27) | GPL-3.0 | freely |
| snes9x2005-plus | https://github.com/libretro/snes9x2005 | `a79dfe9047e7fec58808aefe48ad2bf499c7af11` | GPL-2.0, from Snes9x (non-commercial) | free of charge only |
| mame2003-plus | https://github.com/libretro/mame2003-plus-libretro | `5c844d2af1915f44ea988efa12ddce434a8a38d6` | MAME (non-commercial) | free of charge only |
| gpsp | https://github.com/libretro/gpsp | `0cc75527568f843f2723ba7543a119bae70dceb8` | GPL-2.0 | freely |
| picodrive | https://github.com/irixxxx/picodrive | `19d41087f51fb65078bce0ff8c791ba717e9e9ee` (2.05) | PicoDrive (non-commercial) | free of charge only |
| bluemsx | https://github.com/libretro/blueMSX-libretro | `75de53a3c851e1e951f09add6b59314cdf06b46b` | BSD and GPL-2.0 | freely, without the console ROMs in its source |
| handy | https://github.com/libretro/libretro-handy | `bc55d462f0b2d6b073ea93dc552ebd73cec60fd1` | zlib | freely |
| fuse | https://github.com/libretro/fuse-libretro | `17dc5532aa29448a764a922a1b99f57d5e308dde` | GPL-3.0; its Spectrum ROMs by Amstrad's permission, not to be sold | free of charge only |
| pocketsnes | https://github.com/zfteam/PocketSNES-gameshell | `f1f4f0a21a08396e3a787cf21c46273f1f0db60e` | Snes9x (non-commercial); pictures CC BY-SA 3.0 | free of charge only |
| gpsp-standalone | https://github.com/zfteam/gpsp | `20f464bba5c5030e45f1265023045bf29498b981` | GPL-2.0, one file GPL-3.0 | freely, without the console BIOS in its source |
| | https://github.com/libretro/gpsp | `0cc75527568f843f2723ba7543a119bae70dceb8` | GPL-2.0 (only its free replacement BIOS is used) | freely |
| pcsx | https://github.com/notaz/pcsx_rearmed | `56fef013c5f06ee231ebefafb5897abd047a54ee` (r26) | GPL-2.0 | freely |
| mupen64plus 2.6.0 | https://github.com/mupen64plus/mupen64plus-core | `b0d68c20f49b8f833afa21450e0e8874c87c13c4` | GPL-2.0 | freely |
| | https://github.com/mupen64plus/mupen64plus-ui-console | `1a68327fddda71f1acbad8a63ef04288b1887d19` | GPL-2.0 | freely |
| | https://github.com/mupen64plus/mupen64plus-video-rice | `fcf00779f08a9503ef30d26422f6b0350684820d` | GPL-2.0 | freely |
| | https://github.com/mupen64plus/mupen64plus-rsp-hle | `2798e65d6fc89d89aace0b0d779af6406809b940` | GPL-2.0 | freely |
| | https://github.com/mupen64plus/mupen64plus-audio-sdl | `6c2c3f8ae10b7f0f6dfe06f45ca7ca598a6b659a` | GPL-2.0 | freely |
| | https://github.com/mupen64plus/mupen64plus-input-sdl | `f2ca3839415d45a547f79d21177dfe15a0ce6d8c` | GPL-2.0 | freely |
| uae4arm | https://github.com/Chips-fr/uae4arm-rpi | `fc1cb90afd6b5c6d9bb933d111c4c99c90f37688` | GPL-2.0 (UAE) | freely, without `capsimg`, which is not free |

## Programs of Home

The programs of Home that are not emulators are packages `gs-app-<name>`, made the same way, with the same rules.
Debian's own packages are used for Chocolate Doom, FreeDM, LÖVE, cage and cog. Game data that may not be passed on
(Cave Story's, Tyrian's) is not on the card: the player downloads it from its own site, or copies it.

| Package | Source | Commit | License | May be passed on |
| --- | --- | --- | --- | --- |
| 2048 | https://github.com/libretro/libretro-2048 | `39333f7b13dc4daea7c151d9c38d22b961246343` | Unlicense | freely |
| nxengine-evo (Cave Story's program) | https://github.com/nxengine/nxengine-evo | `decfe2406e5b640153d0b77d34fc2d5c486ea433` | GPL-3.0 | freely |
| opentyrian | https://github.com/opentyrian/opentyrian | `26e40a2012903812f16aae5dd6af2be50b96b5cb` | GPL-2.0-or-later | freely |
| tic80 (TIC-80 Pro, built from source as its README allows) | https://github.com/nesbox/TIC-80 | `b3dbd597eecfe6742f64001c2fe5ba6c1afe55d9` | MIT | freely |
| commander (DinguxCommander) | https://github.com/od-contrib/commander | `a6ef30eb3bd6ef80a031744aae0f5b9cd974c182` | MIT; icons GPL (Humanity). `res/Fiery_Turk.ttf` left out, FreeSans used | freely |
| hurrican | https://github.com/HurricanGame/Hurrican | `0d91d1f2d40f38d21e7f41afc01369ee55649fb6` | MIT code; game data by Eiswuxe, free of charge | free of charge only |
| chailove | https://github.com/libretro/libretro-chailove | `16b533f1af5b19a9c03ef7c492587018d69d4a6f` | MIT | freely |

## The extras

What Settings, Extras can add. The three that we build are packages `gs-extra-<name>`, never on a card unasked. ScummVM,
Chocolate Doom and the WonderSwan and Virtual Boy emulators are Debian's own packages. DraStic is a closed program: it is
not in GameShell OS, not in a package and not linked. The player copies their own.

| Package | Source | Commit | License | May be passed on |
| --- | --- | --- | --- | --- |
| pcsx-rearmed (PCSX) | https://github.com/notaz/pcsx_rearmed | `56fef013c5f06ee231ebefafb5897abd047a54ee` (r26) | GPL-2.0 | freely |
| lowres-nx (LowRes NX) | https://github.com/timoinutilis/lowres-nx | `63d5988f74e1eea2ecd6ea0445a8ce260b0a9822` | zlib. Its example games are left out | freely |
| devilutionx (DevilutionX 1.5.5) | https://github.com/diasurgical/DevilutionX | `7223eeac9e8274fbf665b4de86fda26d3b22c52f` | Sustainable Use License 1.0 (non-commercial) | free of charge only |
| | https://github.com/fmtlib/fmt | `a0b8a92e3d1532361c2f7feb63babc5c18d00ef2` (10.0.0) | MIT | freely |
| | https://github.com/realnc/SDL_audiolib | `cc1bb6af8d4cf5e200259072bde1edd1c8c5137e` | LGPL-3.0, built into the game: its whole source is here to build it again | freely |
| | https://github.com/diasurgical/libsmackerdec | `91e732bb6953489077430572f43fc802bf2c75b2` | LGPL-2.1, as SDL_audiolib | freely |
| | https://github.com/brofield/simpleini | `56499b5af5d2195c6acfc58c4630b70e0c9c4c21` | MIT | freely |
| | https://github.com/diasurgical/devilutionx-mpq-tools | `8310ffc78a9ed923a0d3d69637acf50c3dd2582d` | Unlicense: the unpacking tool, a program of its own | freely |
| | https://github.com/diasurgical/clx-conversion-tools | `ae39773dc2932b82328507bb51f79fa13b561ec0` | Unlicense | freely |
| | https://github.com/diasurgical/libmpq | `6a9fbdc7ed3032ff00eb069590da4629bd95da5f` | GPL-2.0-or-later, in the unpacking tool only | freely |
| | https://github.com/madler/zlib | `09155eaa2f9270dc4ed1fa13e2b4b2613e6e4851` (1.3) | Zlib | freely |
| | https://sourceware.org/git/bzip2.git | `6a8690fc8d26c815e798c588f796eabe9d684cf0` (1.0.8) | bzip2-1.0.6 | freely |

DevilutionX is built without libmpq: libmpq is GPL, and the GPL allows no limit on selling, which DevilutionX's
license has. Its own unpacking tool, a separate program, uses libmpq and turns the player's `.mpq` files into plain
files once; the game reads those. Diablo's game files are never in GameShell OS: the player brings `DIABDAT.MPQ`.

# What wakes the GameShell

In the package `gs-sleep`. The kernel and the boot loader that every start begins with are Linux 6.18 (GPL-2.0-only) and the
same U-Boot without these changes.

| What | Source | Commit or version | License | May be passed on |
| --- | --- | --- | --- | --- |
| Crust, which runs on the chip's small second processor while everything else is off | https://github.com/crust-firmware/crust | `499a362645e6ce6ac1fd8ea8d0f25d4df6690688` | BSD-3-Clause or GPL-2.0-only | freely |
| The second boot loader | https://github.com/u-boot/u-boot | `v2026.07` | GPL-2.0-or-later | freely |

Our changes to both are in `os/sleep`. Two of those to U-Boot, the ones that let Linux talk to Crust, are by Samuel Holland, as
Armbian keeps them for newer U-Boots (GPL-2.0-or-later). The others are ours, under the license of the program they change.

# RetroArch's picture effects

In `gs-games`, unchanged but for the line ends, from https://github.com/libretro/glsl-shaders, commit `69d34290a8bb300764b7fcf4171c820874c6e09a`. The presets (`.glslp`)
are ours.

| Name in the menu | File | By | License |
| --- | --- | --- | --- |
| Sharp | `interpolation/shaders/sharp-bilinear-simple.glsl` | rsn8887, based on TheMaister | public domain |
| Game Boy Advance colors | `handheld/shaders/color/gba-color.glsl` | hunterk, Pokefan531 | public domain |
| Game Boy Color colors | `handheld/shaders/color/gbc-color.glsl` | hunterk, Pokefan531 | public domain |
| LCD grid | `handheld/shaders/zfast_lcd.glsl` | Greg Hogan | GPL-2.0-or-later |

# The launcher's pictures, fonts and translations

| What | From | License |
| --- | --- | --- |
| `skins/default/Menu`, `sys.py`, `wallpaper` | [clockworkpi/launcher](https://github.com/clockworkpi/launcher), commit `e15f615`, `skin/default` and `sys.py/gameshell/wallpaper`. From `about_bg.png` only the drawing at the right; the company logo and test marks are left out | GPL-3.0 |
| `skins/default/Menu/GameShell/21_Indie Games/{OpenTyrian,FloppyBird,GSPLauncher}.png`, `60_Utils/*.png`, `Sleep.png` | ours, drawn in the style of 0.5's icons (its ring) | GPL-3.0 |
| `skins/default/Menu/GameShell/20_Retro Games/{SCUMMVM,id,Wswan,Virtual Boy,PCSX,Drastic+}.png`, `LowResNX.png` | [clockworkpi/launcher_deot](https://github.com/clockworkpi/launcher_deot), commit `0d20568`, `skin/DEOT` and `skin/default`. The first six drawn into 0.5's ring | GPL-3.0 |
| `skins/deot` | [clockworkpi/launcher_deot](https://github.com/clockworkpi/launcher_deot), commit `0d20568`, `skin/DEOT`, and its words from `sys.py/langs/99_DEOT_English.ini`. Its font Eurostile is left out. Ours, in its style: `DevilutionX.png`, `FloppyBird.png`, `add.png`, `app.png`, `appdling.png`, `ware.png`, `download.png`, `about_bg.png`, drawn from the pictures of the default skin | GPL-3.0 |
| `skins/deot-light` | the row above in light colours, ours. It is not the light theme that D.E.O.T. V2 had | GPL-3.0 |
| `skins/deot*/truetype/Play-Bold.ttf` | [Play](https://github.com/google/fonts/tree/main/ofl/play), by Jonas Hecksher, Playtypes, e-types AS, from Debian's `fonts-play` | SIL Open Font License 1.1, `LICENSES/OFL-1.1.txt` |
| `langs/*.ini` | the first row's source, `sys.py/langs`. Sentences below "new, please check" are ours | GPL-3.0 |
| `skins/default/truetype/VarelaRound-Regular.ttf` | [Varela Round](https://github.com/alefalefalef/Varela-Round-Hebrew/), by Joe Prince and Avraham Cornfeld | SIL Open Font License 1.1, `LICENSES/OFL-1.1.txt` |
| Bitstream Vera Mono, Noto Sans CJK | Debian's packages `ttf-bitstream-vera`, `fonts-noto-cjk` | Bitstream Vera license, SIL Open Font License 1.1 |

How the launcher looks and behaves follows ClockworkPi's. Its code is new.
