# Stage 4b: the programs behind 0.5's Home entries

Research of 2026-12-15, for `docs/superpowers/specs/2026-12-15-stage-4b-home-entries-design.md`. What 0.5 ran comes
from github.com/clockworkpi/Menu at `db8d06d` (its `.sh` and `action.config` files). Pins are candidates for the plan.

| Program | What 0.5 ran | Source and candidate pin | Code license | Data license | Build and display | Debian 13 armhf |
| --- | --- | --- | --- | --- | --- | --- |
| Cave Story | `retroarch -L nxengine_libretro.so ~/games/nxengine/cavestory/data` | nxengine/nxengine-evo `decfe24` (tag v2.6.5-1); libretro/nxengine-libretro `fd1c068` | GPL-3.0 | Pixel's freeware: the Readme says only "(C) Studio Pixel 2004" and "This program is freeware"; no permission to redistribute. RetroPie, Batocera, doukutsu-rs have players download it from cavestory.org | evo: cmake, SDL2, SDL2_mixer, SDL2_image, png, jpeg; draws on KMS; has a 320x240 mode | No |
| FreeDM, ChocoDM | Chocolate Doom with a WAD | Debian | GPL-2+ | Freedoom: BSD-3-Clause | SDL2. `fullscreen=1` with width and height 0 takes the KMS mode; `aspect_ratio_correct=1` gives 320x240; `force_software_renderer=1` if lima's GLES2 misbehaves. FreeDM: `-iwad freedm.wad` | chocolate-doom 3.1.0, freedm 0.13.0 |
| PICO-8 | `SDL_VIDEODRIVER=x11 ./pico8_dyn -splore -draw_rect 32,0,256,240` | Paid; current 0.2.7, `pico-8_0.2.7_raspi.zip` | Proprietary | Proprietary | `pico8_dyn` uses the system SDL2: try `SDL_VIDEODRIVER=kmsdrm` (reports mixed) | No |
| TIC-80 | `./tic80pro ~/games/TIC-80/ -fullscreen -surf` | nesbox/TIC-80 tag v1.4.1 | MIT | Demo carts MIT | Releases default to sokol (needs X11): build with `-DBUILD_SDL=On -DBUILD_SOKOL=Off`; `-DBUILD_PRO=On` is allowed by the README. Surf browses local folders offline | No |
| Love2D | `love <file>.love` | Debian | zlib | | 11.5 prefers desktop GL on KMSDRM (partial GL 2.1 on lima): set `LOVE_GRAPHICS_USE_OPENGLES=1` | love 11.5-2 |
| DinguxCommander | Its own SDL 1.2 build | od-contrib/commander `a6ef30e` | MIT | Humanity icons (GPL); the Fiery_Turk.ttf font has no license; FreeSans and DroidSans also included | cmake, `USE_SDL2=ON` | No |
| Bean (left out by the owner, 2026-12-16) | `./bean`, a closed interpreter ("bean 0.382") running `.bean` scripts | github.com/nmodnation/BeanShell is gone (404) | None given | | | No |
| Planet-Busters | A one-file PyInstaller build with old pygame | mad-ned.itch.io/planet-busters; no source | None | None | Runs inside `cage` with Xwayland (stage 1) | No |
| OpenTyrian | `./opentyrian .`, SDL 1.2 | opentyrian/opentyrian tag v2.1.20260913 (`26e40a2`) | GPL-2.0+ | Tyrian 2.1 data: Epic's `license.doc` forbids copying; Jason Emery's note allows playing and "share it with friends"; Debian calls it not redistributable | make, SDL2 | Only in contrib (`opentyrian 2.1.20221123-2`) |
| No.909 | `love no-909.love` | initory.itch.io/no-909; no source | None | None | LÖVE | No |
| FloppyBird | RetroArch with the ChaiLove core | RobLoach/ChaiLove-FloppyBird `04f2f85`; core libretro/libretro-chailove `16b533f` (MIT) | GPL-3.0 | No credits; sprites look like Flappy Bird's | ChaiLove core | No |
| NyanCat | RetroArch with the ChaiLove core | RobLoach/ChaiLove-NyanCat (0.5: fork `508cb81`) | GPL-3.0 | `nyan.wav` is the Nyan Cat song; the cat is Chris Torres's | ChaiLove core | No |
| 2048 | `retroarch -L 2048_libretro.so` | libretro/libretro-2048 `39333f7` | Unlicense | None needed | make; RetroArch | No |
| Hurrican | `./hurrican -L`, SDL 1.2 + GLES2 | HurricanGame/Hurrican `0d91d1f` | MIT (original files) | Eiswuxe: "do with it whatever you find appropriate (as long as you don't charge any money for it)"; the older readme asks for written permission to put it on any medium | cmake, SDL2, SDL2_image, SDL2_mixer, libepoxy, `-DRENDERER=GLES2` | No |
| GSPLauncher | nwjs 0.27.6 on `~/games/GSP` | pleft/GSP `beb880a` | MIT | Checked 2026-12-15: Breakout, Defender, Invaders use the Phaser 2 examples' graphics and sounds, which "this license does not cover", "None of them are to be used in commercial games" (samme/phaser-examples-mirror README); GYATM: CC BY-NC-SA 4.0 (its README); the launcher's `elysium.mod` and `assets/fonts/070.png`: no license given; Infinite Mario: Nintendo's; Pacman: Namco's. Not shipped: the player copies 0.5's `games/GSP` | `cog` inside `cage` (stage 1) | No (cog 0.18.4 and cage 0.2.0 are) |

Sources: github.com/clockworkpi/Menu; libretro/nxengine-libretro `datafiles/Readme.txt`; nxengine/nxengine-evo and its
wiki; doukutsu-rs; chocolate-doom `src/i_video.c`; nesbox/TIC-80 README and CMakeLists; love2d/love 11.5
`src/modules/window/sdl/Window.cpp`; od-contrib/commander; forum.clockworkpi.com/t/beanshell-just-another-launcher-for-gameshell/3549;
opentyrian/opentyrian; Debian's opentyrian copyright file; HurricanGame/Hurrican readmes; pleft/GSP; RobLoach's ChaiLove
games; libretro/libretro-2048; mad-ned.itch.io; the clockworkpi.com post on No.909; lexaloffle's PICO-8 0.2.7 devlog;
qa.debian.org/madison.php.

## 0.5's menu folders and start commands

From github.com/clockworkpi/Menu at `db8d06d` (a copy for testing only, never committed: `.superpowers/reference/menu-0.5`,
294 MB). On 0.5 these folders were copied to `/home/cpi/apps/Menu`; the start scripts run in their own folder.

| Folder | Start command |
| --- | --- |
| `21_Indie Games/02_Planet-Busters` | `./planet_busters` |
| `21_Indie Games/34_OpenTyrian` | `cd OpenTyrian; ./opentyrian .` |
| `21_Indie Games/35_No.909` | `love no-909.love` |
| `21_Indie Games/39_FloppyBird` | `retroarch -L /home/cpi/apps/emulators/chailove_libretro.so FloppyBird.chailove` |
| `21_Indie Games/40_NyanCat` | `retroarch -L /home/cpi/apps/emulators/chailove_libretro.so ChaiLove-NyanCat/main.chai` |
| `21_Indie Games/41_2048` | `retroarch -L 2048_libretro.so` |
| `21_Indie Games/45_Hurrican` | `./hurrican -L` (data in `data/`, `lang/`) |
| `21_Indie Games/GSPLauncher` | nwjs 0.27.6 on `/home/cpi/games/GSP` |
| `51_TIC-80` | `./tic80pro ~/games/TIC-80/ -fullscreen -surf` |
| `53_Love2D` | `action.config`: `ROM=/home/cpi/games/Love2D`, `EXT=love`, `LAUNCHER=love` |
| `60_Utils/01_DinguxCommander` | `./DinguxCommander` (with `res/`) |
| `60_Utils/02_Bean` | `./bean` (with `bean.cfg`, `bean.db`, `beans/`, `fonts/`, `icons/`, `skins/`) |

From the launcher's own `Menu/GameShell`: `31_CaveStory.sh`, `32_ChocoDM` (`action.config`: `ROM=/home/cpi/games/ChocoDM`,
`EXT=wad`, `LAUNCHER=chocolate-doom -iwad`), `50_PICO-8` (`PICO-8.sh` runs `games/PICO-8/pico-8/pico8_dyn`). FreeDM is
not in either; the spec places it between Cave Story and ChocoDM.

## Game data downloaded on the player's A

Fetched once on the PC on 2026-12-15 to fix the checksums (not committed).

| For | Address | Size | SHA-256 | Inside | Unpacked into |
| --- | --- | --- | --- | --- | --- |
| Cave Story | `https://www.cavestory.org/downloads/cavestoryen.zip` (forwards to cavestory.one) | 1136575 | `aa87fa30bee9b4980640c7e104791354e0f1f6411ee0d45a70af70046aa0685f` | `CaveStory/` with `Doukutsu.exe`, `Config.dat`, `data/` | `games/nxengine/cavestory` (first folder dropped) |
| OpenTyrian | `https://camanis.net/tyrian/tyrian21.zip` (forwards to www.camanis.net) | 4754048 | `7790d09a2a3addcd33c66ef063d5900eb81cc9c342f4807eb8356364dd1d9277` | `tyrian21/` with `tyrian1.lvl` and the rest | `games/OpenTyrian` (first folder dropped) |

## What each build needed

Built for armhf in the emulators container (cmake, ninja and SDL2's -dev packages added), pins in `os/emulators/apps.tsv`.
Checked on the GameShell with `os/probes/home_programs.sh`: each runs 12 s in cage as cpi with an empty HOME and no game files.

| Program | What it needed | On the device |
| --- | --- | --- |
| NXEngine-evo | `PORTABLE=ON`, or it looks for its own data in `/usr/local/share/nxengine`. The player's files come first, from `$XDG_DATA_HOME/nxengine/data` | starts; without Cave Story's files it stops at `data/npc.tbl is missing` |
| OpenTyrian | `WITH_NETWORK=false` | stops at "The Tyrian data files were not found", as it should |
| TIC-80 | the SDL build with `BUILD_PRO=On`, GLES2, without MRuby | its console, version 1.4.0 Pro |
| DinguxCommander | its `image_viewer.cpp` names the wrong class at this commit (patched in the recipe); its panes are set to `/data` and `/home/cpi`, since it reads `PWD`, which nothing sets under the launcher, and a missing PWD ended it at once; `res` by full path | both panes, fits 320x240 |
| Hurrican | `RENDERER=GLES2`; `data/textures/pvr` left out (PowerVR's x86-64 texture tool). It writes `Game_Log.txt` in the folder it starts in, so it starts in the player's home with `--pathdata /usr/lib/gameshell/hurrican` | its intro plays |
| ChaiLove, 2048 | libretro cores, `make platform=unix` and `Makefile.libretro` | loaded by RetroArch's loader in the tests |

None of them wrote under `/usr` while running.
