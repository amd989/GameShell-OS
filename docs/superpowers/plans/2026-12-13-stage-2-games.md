# Stage 2: Games Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved by the owner on 2026-12-13, including decision 2 (Debian's RetroArch). Built inline, with one independent review at the end.

**Goal:** All 15 Retro Games entries of ClockworkOS 0.5, and RetroArch itself, start from a plain list on the GameShell, play at least as fast as on 0.5, and keep their saves in `/data/saves/<system>`.

**Architecture:** A small Python package (`gsgames`) knows the 15 entries, finds the games, prepares saves and settings, starts one emulator and waits for it. RetroArch and three emulators come from Debian; eight RetroArch emulators and five standalone programs are cross-built from pinned sources into one Debian package each. `gs-base` pulls everything in, so the owner's device gets it all as a normal update.

**Tech Stack:** Debian 13 armhf, RetroArch 1.20.0, Python 3 (standard library only), SDL 2 on KMS (SDL 1.2 programs through Debian's `libsdl1.2-compat`), ALSA, Docker, pytest.

**Spec:** `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`, stage 2 under "Order of work", and the Retro Games table in "Feature list, part 1".

**Also read:** `docs/os/stage-1-findings.md`, `docs/os/stage-1-decisions.md`.

## Global Constraints

- Work in `X:\src\GameShell-OS` on branch `feat/games`. Nothing is pushed until the owner says it is ready. Commits follow Conventional Commits and are signed; if 1Password is locked, ask the owner.
- No em dashes in any text. Results for the owner are written in plain language.
- The build needs only Docker. Containers run with `--platform linux/amd64`.
- Every source is pinned to a commit. The build stops if a checkout is not exactly that commit.
- **Downloads are limited to what this plan names:** the sources table, Debian packages, and the free test games table. Anything else: ask the owner first.
- No ROMs, console BIOS files or passwords in the image, in our packages or in this repository. The owner's games, their titles and 0.5's programs are never committed. `.superpowers/` is read, never cleaned.
- Nothing is copied from `cuu/emulators`, `cuu/Pcsx`, `clockworkpi/Menu`, `LauncherGoDev` or `launchergo` (no license).
- The CPU limit stays at 1008 MHz.
- **No 3D game and no emulator runs on the device before Task 4's heat check has passed on it.**
- A frame rate does not prove that a picture is visible. "Works" in the findings needs the owner's eyes.
- The owner's checks are marked **OWNER**. There are three sessions (Tasks 5, 7, 11). Ask only for what was not tested on their device yet.
- Later stages, not this one: the launcher with favourites, delete, pictures and its settings pages; volume keys that work everywhere; Bluetooth and HDMI sound; D.E.O.T.'s extra systems.

## Review Focus

1. The power button is pressed in the middle of a game with a fresh save: the save is on the card afterwards. (Tasks 3, 10)
2. A games folder copied from a 0.5 card, with the saves lying next to the games: they are found, never overwritten by older ones, and the originals stay. (Task 2)
3. Game names with spaces, quotes, `$`, `[b1]`, `#`, accents or a leading `-`; two games of the same name in different subfolders: each starts, each has its own save. (Tasks 1, 2, 3)
4. A damaged game, a missing BIOS file or an emulator that crashes at once: the list says what is wrong instead of just reappearing, and the keypad still works. (Tasks 3, 4)
5. Keys pressed during a game, or MENU still held when it ends: the list does not act on them. (Task 4)

## What each entry will use

Names, folders and file types are exactly the design's. Order is 0.5's.

| Entry | Folder | 0.5 used | Here | From |
| --- | --- | --- | --- | --- |
| MAME | MAME | mame2003_plus | the same, current | we build |
| NESTOPIA | NESTOPIA | nestopia | the same | Debian |
| SFC9X | SFC9X | snes9x2005_plus | the same, current | we build |
| PocketSNES+ | PocketSNES | PocketSNES, standalone | the same program from the source of 0.5's version | we build |
| MGBA | MGBA | mgba | the same | Debian |
| GPSP | MGBA | gpsp | the same, current; `gb` and `gbc` go to Gambatte, `gbx` to mGBA, since gpSP plays only GBA | we build, Debian |
| gpSP+ | MGBA | gpSP, standalone | the same program from the source of 0.5's version | we build |
| PicoDrive+ | PicoDrive | picodrive 1.92, tuned | picodrive 2.05 | we build |
| GGEAR | GGEAR | gearsystem | the same, current; `md` goes to PicoDrive, since Gearsystem cannot play it | we build |
| Coleco | COLECO | bluemsx | the same, current | we build |
| LYNX | LYNX | handy | the same, current | we build |
| mupen64+ | mupen64 | mupen64plus, rice video | the same, 2.6.0 | we build |
| Fuse | Fuse | fuse | the same, current | we build |
| UAE+ | UAE | uae4arm | the same, current | we build |
| Pcsx+ | PCSX | pcsx_rearmed, standalone | the same, r26 | we build |

## Decisions

1. **Every entry keeps the program 0.5 used,** in its current version where there is one. PocketSNES and gpSP have not been developed since 2019, so both are built from the source of 0.5's own versions (`zfteam/PocketSNES-gameshell`, `zfteam/gpsp`), with small patches for where saves go and for being switched off.
2. **RetroArch stays Debian's build,** although the design said "our own". It was tried in stage 1, draws without a desktop, and Debian keeps it secure. Cost: about 1.1 GB on the 4 GB system part, mostly libraries. Expected total 1.7 GB, below the 70 % limit the image test enforces. If it goes over, build RetroArch ourselves with only KMS, EGL, ALSA and udev.
3. **The five standalone emulators run without a desktop through SDL 2's KMS driver.** Debian 13's SDL 1.2 is already a layer on top of SDL 2, so old programs get it for free. The black picture from stage 1 is fixed in kernel gs8.
4. **If a standalone emulator cannot be made to draw, sound and save,** it is replaced by its nearest RetroArch relative (`snes9x2002`, `pcsx_rearmed`, `uae4arm`, `mupen64plus_next`) and the owner is told. For gpSP+ that would make it the same as GPSP, so there the owner decides first.
5. **Sound has one path:** every program opens the ALSA device `default`, and `/etc/asound.conf` alone says where that goes. Now: straight to the sound chip. When Bluetooth sound arrives with PipeWire, only that file changes. No sound server is installed in this stage, and SDL is told to use ALSA, so nothing can swallow the sound again.
6. **Buttons in RetroArch are 0.5's:** MENU quits, Shift+MENU opens the menu, Shift+START and Shift+SELECT change the volume, and every other RetroArch shortcut is cleared. Both of 0.5's letter layouts (`xbox`, `snes`) exist. A new card starts with `xbox`, as 0.5 does. The owner's 0.5 card is set to `snes`, so their device gets that. On their card L and R were on no GameShell button; here LK1 and LK5 are L and R, and LK2 and LK4 are L2 and R2, as in ClockworkPi's own settings file.
7. **Standalone emulators keep their own keys and menus,** as the design says. Holding MENU for three seconds ends any game that does not react; this is built into the starter now and moves to the background helper in stage 3.
8. **Saves go to `/data/saves/<system>`,** with the same subfolders as the games. Save states are kept apart per emulator, because one cannot read another's. In-game saves in the shared `MGBA` folder are shared, as on 0.5, if Task 10 shows that the emulators read each other's files; otherwise each gets a subfolder.
9. **RetroArch writes changed in-game saves every 10 seconds,** not only when it quits as on 0.5. Handhelds lose power suddenly.
10. **BIOS files go into `bios` on the games part,** visible in Windows. 0.5 had them in `~/apps/emulators/bios`; that path becomes a link to it.
11. **Cores sit next to Debian's** in `/usr/lib/arm-linux-gnueabihf/libretro/`, so RetroArch's own menu lists them all. Standalone programs go to `/usr/lib/gameshell/<name>/`.

## Sources and licenses

| Package | Source and commit | License | May we share it |
| --- | --- | --- | --- |
| `gs-emu-snes9x2005-plus` | libretro/snes9x2005 `a79dfe9047e7fec58808aefe48ad2bf499c7af11` | GPL-2 port of Snes9x | yes, free of charge only |
| `gs-emu-pocketsnes` | zfteam/PocketSNES-gameshell `f1f4f0a21a08396e3a787cf21c46273f1f0db60e` | Snes9x, non-commercial (its manual says so for all its code); pictures CC BY-SA 3.0 | yes, free of charge only. Ship `data/manual-en.txt`, which holds the license and credits |
| `gs-emu-mame2003-plus` | libretro/mame2003-plus-libretro `5c844d2af1915f44ea988efa12ddce434a8a38d6` | MAME, non-commercial | yes, free of charge only, with a link to the source |
| `gs-emu-gpsp` | libretro/gpsp `0cc75527568f843f2723ba7543a119bae70dceb8` | GPL-2 | yes |
| `gs-emu-picodrive` | irixxxx/picodrive v2.05 `19d41087f51fb65078bce0ff8c791ba717e9e9ee` and its submodules | PicoDrive, non-commercial | yes, free of charge only; full source if we change it |
| `gs-emu-gearsystem` | drhelius/Gearsystem 3.9.27 `7babc530c30b5bfd06f300a899e44074f8cadcbc` | GPL-3 | yes |
| `gs-emu-bluemsx` | libretro/blueMSX-libretro `75de53a3c851e1e951f09add6b59314cdf06b46b` | BSD and GPL-2 | yes, **without** its `system/bluemsx/Machines/**/*.rom` (console BIOS files) |
| `gs-emu-handy` | libretro/libretro-handy `bc55d462f0b2d6b073ea93dc552ebd73cec60fd1` | zlib | yes |
| `gs-emu-fuse` | libretro/fuse-libretro `17dc5532aa29448a764a922a1b99f57d5e308dde` | GPL-3 | yes. Its Spectrum ROMs may be passed on, not sold: ship `fuse/roms/README.copyright` |
| `gs-emu-gpsp-standalone` | zfteam/gpsp `20f464bba5c5030e45f1265023045bf29498b981` | GPL-2, one file GPL-3 | yes, **without** its `raspberrypi/gba_bios.bin`. Ours uses the free one from libretro/gpsp (`bios/open_gba_bios.bin`, GPL-2) |
| `gs-emu-pcsx` | notaz/pcsx_rearmed r26 `56fef013c5f06ee231ebefafb5897abd047a54ee` and its submodules | GPL-2 | yes |
| `gs-emu-mupen64plus` | mupen64plus 2.6.0: core `b0d68c20f49b8f833afa21450e0e8874c87c13c4`, ui-console `1a68327fddda71f1acbad8a63ef04288b1887d19`, video-rice `fcf00779f08a9503ef30d26422f6b0350684820d`, rsp-hle `2798e65d6fc89d89aace0b0d779af6406809b940`, audio-sdl `6c2c3f8ae10b7f0f6dfe06f45ca7ca598a6b659a`, input-sdl `f2ca3839415d45a547f79d21177dfe15a0ce6d8c` | GPL-2 | yes |
| `gs-emu-uae4arm` | Chips-fr/uae4arm-rpi `fc1cb90afd6b5c6d9bb933d111c4c99c90f37688` | GPL-2 (UAE) | yes, **without** its `capsimg/` (not free; only for a file type 0.5 did not list) |
| only if needed (decision 4, Task 9) | mupen64plus-video-glide64mk2 2.6.0 `2e2704194a6a188c8e5127970e9aa320f37e5156`; libretro/mupen64plus-libretro-nx `8623e490a8773fcb6c10f424cebbdb0ac44e88ea`; libretro/snes9x2002 `42779d0fae5da7cb66a5fef21f504a079078d91a` | GPL-2; the last one Snes9x, non-commercial | yes; the last one free of charge only |
| Debian | `retroarch`, `libretro-core-info`, `libretro-mgba` 0.10.5, `libretro-nestopia` 1.53, `libretro-gambatte`, `libarchive-tools` | free | Debian shares them |

"Free of charge only" is what the design already accepts for MAME: the image must never be sold.

## Free test games

For systems the owner has no game for. They go to `os/out/test-games/` and onto the owner's device, never into the repository or the image.

| System | Game | Where from |
| --- | --- | --- |
| Arcade | Robby Roto, Gridlee | mamedev.org/roms (free, from that site only) |
| NES | Nova the Squirrel v1.0.6a (GPL-3) | NovaSquirrel/NovaTheSquirrel |
| Mega Drive | FIREBRAWL (Apache-2), `out/rom.bin` | jerellsworth/FIREBRAWL |
| ColecoVision | Bruce's Controller Tester. Needs the owner's own `coleco.rom` | buildbot.libretro.com/assets |
| Lynx | Space Invaders (MIT), built with Debian's `cc65` | mkukacka/lynx-spaceInvaders |
| Nintendo 64 | Kumi-Daiko Beatoff 64 v1.0 (CC0) | ptimonen/n64-riistahillo |
| ZX Spectrum | No Future (GPL-3), `NoFuture.tap` | EchoBeachUK/NoFuture |
| PlayStation | 240p Test Suite (GPL) | buildbot.libretro.com/assets |
| Amiga | none found: the owner's own game and Kickstart file, else recorded as untested | |

The Nintendo 64 and PlayStation ones are light. A real game of the owner's says more, so Task 7 asks if they have any.

## File Structure

| Path | Job |
| --- | --- |
| `os/games/gsgames/systems.py` | The 15 entries: folder, file types, emulator, BIOS files |
| `os/games/gsgames/scan.py` | Folders and games of one entry |
| `os/games/gsgames/saves.py` | Where a game's saves go; bringing over 0.5's |
| `os/games/gsgames/settings.py` | RetroArch settings, button layouts |
| `os/games/gsgames/standalone.py` | Working folder, command and settings of the five standalone emulators |
| `os/games/gsgames/play.py` | Start one game, wait, report; hold-MENU |
| `os/games/gsgames/screen.py` | Text console: draw, read keys, put it right after a game |
| `os/games/files/` | `gs-play`, `gs-list`, `gs-list.service`, `retroarch.cfg`, `asound.conf`, as laid out on the device |
| `os/games/build.sh` | Makes the `gs-games` package |
| `os/emulators/Dockerfile` | Cross compiler with Debian's armhf libraries |
| `os/emulators/sources.tsv` | The table above: name, address, commit, license, sharing rule |
| `os/emulators/fetch.sh`, `build.sh`, `recipes/<name>.sh`, `patches/<name>/` | Fetch, build, package; one short recipe per emulator |
| `os/probes/{speed.sh,frames.py,press.py,test-games.sh}` | Measure speed in RetroArch and in any program; press keys by program; fetch the free games |
| `os/tests/test_games_*.py`, `test_emulators.py` | pytest |
| `docs/os/stage-2-{findings,checklist}.md`, `docs/os/licenses.md` | Results; the owner's list; who made what |

---

### Task 1: The entries and their games

**Files:**
- Create: `os/games/gsgames/{__init__,systems,scan}.py`, `os/tests/test_games_scan.py`
- Modify: `os/tests/conftest.py` (add `SRC / "games"` to `sys.path`), `os/base/gsbase/card.py` (`prepare_folders` also makes `bios/`), `os/tests/test_card.py`

**Interfaces:**

```python
@dataclass(frozen=True)
class Entry:
    name: str                          # "PicoDrive+"
    folder: str                        # "PicoDrive"
    types: tuple[str, ...]             # lower case, without dot
    run: str                           # "core:picodrive" or "alone:pcsx"
    run_for: Mapping[str, str] = {}    # file type -> other emulator
    hide: tuple[str, ...] = ()         # MAME: ("neogeo.zip",)

ENTRIES: tuple[Entry, ...]             # 15, in 0.5's order
def entry(name: str) -> Entry          # KeyError if unknown
def emulator(e: Entry, game: Path) -> str
def listing(e: Entry, games: Path, sub: str = "") -> tuple[list[str], list[str]]   # folders, games
```

- [ ] **Step 1: Write the failing tests**

```python
def test_the_designs_table():                     # reads the table out of the design document itself
    assert [(e.name, set(e.types)) for e in ENTRIES] == TABLE_IN_DESIGN
def test_every_folder_is_made_on_the_card():
    assert {e.folder for e in ENTRIES} == set(card.SYSTEMS)
def test_other_emulators_for_some_types():
    assert emulator(entry("GPSP"), Path("a.GBC")) == "core:gambatte"
    assert emulator(entry("GPSP"), Path("a.gbx")) == "core:mgba"
    assert emulator(entry("GGEAR"), Path("a.md")) == "core:picodrive"
def test_listing_ignores_case_and_junk(tmp_path): # "B.GBA", "a.gba" -> ["a.gba", "B.GBA"]; "._a.gba", ".hidden", "a.srm", "Thumbs.db" are left out
def test_neogeo_is_hidden(tmp_path): ...
def test_subfolders(tmp_path): ...                # listing(e, games, "RPG") shows only that folder; "../.." raises ValueError
def test_missing_folder_is_empty_not_an_error(tmp_path): ...   # ([], [])
def test_bios_folder_is_made(tmp_path): ...       # prepare_folders
```

- [ ] **Step 2: Run** `os/build.sh test /src/tests/test_games_scan.py`. Expected: FAIL, no module `gsgames`.
- [ ] **Step 3: Implement, run again.** Expected: all pass.
- [ ] **Step 4: Commit** `feat(games): know 0.5's fifteen systems and find their games`

### Task 2: RetroArch settings and saves

**Files:**
- Create: `os/games/gsgames/{settings,saves}.py`, `os/games/files/usr/share/gameshell/retroarch.cfg`, `os/games/files/etc/asound.conf`, `os/tests/test_games_settings.py`, `os/tests/test_games_saves.py`

**Interfaces:**

```python
LAYOUTS = {"xbox": dict(a="j", b="k", x="u", y="i"), "snes": dict(a="k", b="j", x="i", y="u")}   # 0.5's two
def layout(home: Path) -> str                                  # "xbox" unless ~/.config/gameshell/buttons says "snes"
def user_config(home: Path, template: Path) -> Path            # ~/.config/retroarch/retroarch.cfg, copied from ours if missing
def run_config(save_dir: Path, state_dir: Path, bios: Path, layout: str) -> str   # what --appendconfig gets for one game
def save_dir(e: Entry, game: Path, games: Path, saves: Path) -> Path
def bring_over(game: Path, target: Path) -> list[Path]         # what was copied
```

- `retroarch.cfg`: video `gl` on `kms`, fullscreen, `aspect_ratio_index = "0"` (4:3, fills the screen) and `video_smooth = "true"` as on 0.5, `audio_driver = "alsathread"`, `audio_device = "default"`, `audio_out_rate = "48000"`, `audio_latency = "64"`, `audio_resampler = "nearest"` as on 0.5, `input_driver = "udev"`, `menu_driver = "rgui"`, `autosave_interval = "10"`, `savestate_auto_save = "false"`, `sort_savestates_enable = "true"`, `config_save_on_exit = "true"`, `cache_directory = "/tmp"`, no online updater entries.
- Buttons: D-pad, START `enter`, SELECT `space`, L `h`, R `l`, L2 `y`, R2 `o`; `input_exit_emulator = "escape"`, `input_menu_toggle = "backspace"`, `input_volume_up = "add"`, `input_volume_down = "subtract"`. All other shortcuts `"nul"`.
- `asound.conf`: `default` is `plug` on `hw:0,0`; `ctl.default` is card 0. A comment says that Bluetooth sound changes this file only.
- `bring_over` copies `<game>.srm` and `<game>.rtc` from beside the game, and MAME's `mame2003-plus/` folder, only where the target has none. It writes under another name first and renames, so a power cut leaves no half save. Save states are not copied (the design does not promise them).

- [ ] **Step 1: Write the failing tests**

```python
def test_no_letter_is_a_shortcut(debian_cfg):     # fixture: /etc/retroarch.cfg from Debian's package, the list of all shortcuts
    ours = read_cfg(TEMPLATE)
    assert [k for k in shortcuts(debian_cfg) if ours.get(k) != "nul"] == KEPT   # exit, menu, volume up, volume down
def test_layouts(): ...                           # run_config(..., "snes") has input_player1_a = "k"
def test_users_own_settings_are_kept(tmp_path): ...            # an existing retroarch.cfg is not touched
def test_saves_follow_subfolders(tmp_path):
    assert save_dir(SFC9X, G / "SFC9X/RPG/a.zip", G, S) == S / "SFC9X/RPG"
def test_old_save_is_brought_over(tmp_path): ...  # copied, the original is still there, the same bytes
def test_newer_save_is_never_replaced(tmp_path): ...
def test_power_cut_while_copying(tmp_path): ...   # rename never happened -> next call copies again, no .srm cut short
def test_folder_names_with_hash_and_spaces(): ...  # "RPG #1 (best)" arrives whole in the settings RetroArch gets
```

- [ ] **Step 2: Run, see them fail, implement, run again.** The test container gets Debian's `retroarch` package unpacked, not installed. Expected: all pass.
- [ ] **Step 3: Commit** `feat(games): RetroArch settings with 0.5's buttons, saves on the games part`

### Task 3: Starting a game

**Files:**
- Create: `os/games/gsgames/play.py`, `os/games/files/usr/bin/gs-play`, `os/tests/test_games_play.py`

**Interfaces:**

```python
@dataclass(frozen=True)
class Command:
    argv: list[str]; cwd: Path; env: dict[str, str]
@dataclass(frozen=True)
class Outcome:
    ok: bool; message: str             # message is "" when ok; else one or two lines for the player
def missing_bios(e: Entry, game: Path, bios: Path) -> str | None
def command(e: Entry, game: Path, home: Path, data: Path) -> Command
def play(e: Entry, game: Path, home: Path = Path.home(), data: Path = Path("/data")) -> Outcome
```

- `gs-play <entry> <game>` runs one game and prints the message; `gs-play retroarch` opens RetroArch without a game.
- Environment: `SDL_VIDEODRIVER=kmsdrm`, `SDL_AUDIODRIVER=alsa`, `AUDIODEV=default`, `XDG_RUNTIME_DIR` of the user. Everything the emulator prints goes to `/tmp/gs-play.log`.
- An emulator that ends with an error, or by itself within three seconds, is a failure: the message names the game and the last line that looks like an error.
- **Stopping:** systemd sends TERM to the starter and the emulator alike. RetroArch saves on the first TERM and quits without saving on the second, so the starter never passes TERM on; it waits for the emulator. It must install a handler, not ignore the signal, because ignoring is inherited by the emulator. The list (Task 4) waits in the same way.
- **Holding MENU** for three seconds: a thread reads the keypad (USB `4242:e131`) from `/dev/input` without taking it away from the emulator, sends one TERM, and KILL three seconds later.
- BIOS files asked for by name, with the folder: Coleco `coleco.rom`; UAE+ a Kickstart (`kick13.rom` or `kick31.rom`); PicoDrive+ `bios_CD_U.bin`, `bios_CD_E.bin` or `bios_CD_J.bin`, only for `iso`; Fuse `trdos.rom`, `128p-0.rom` and `128p-1.rom`, only for `scl` and `trd`. Others have a free replacement built in and are never refused.

- [ ] **Step 1: Write the failing tests** with small scripts standing in for emulators:

```python
@pytest.mark.parametrize("name", ["a b.gba", "it's.gba", "$HOME.gba", "x [b1].gba", "n#1.gba", "é.gba", "-v.gba"])
def test_names_arrive_unchanged(name): ...        # the stand-in writes its arguments to a file
def test_term_reaches_the_emulator_once(): ...    # stop the whole group; the stand-in counts signals: 1, and play() waited for it
def test_hold_menu(): ...                         # 2.9 s: nothing. 3 s: TERM. Does not react: KILL after 3 s more
def test_tap_menu_does_nothing_here(): ...
def test_crash_is_explained(): ...                # exit 1 -> ok False, message holds the game's name
def test_missing_bios_names_file_and_folder():
    assert "coleco.rom" in missing_bios(entry("Coleco"), G, EMPTY) and "bios" in missing_bios(entry("Coleco"), G, EMPTY)
def test_cartridge_games_need_no_cd_bios(): ...   # PicoDrive+ with a .bin -> None
def test_missing_emulator_is_explained(): ...     # "This emulator is not installed"
def test_full_card_is_mentioned(): ...            # under 10 MB free: the game starts, the message says saves may be lost
```

- [ ] **Step 2: Run, see them fail, implement, run again.** Expected: all pass.
- [ ] **Step 3: Commit** `feat(games): start a game, end it safely, say what went wrong`

### Task 4: The plain list, its package, and the heat check

**Files:**
- Create: `os/games/gsgames/screen.py`, `os/games/files/usr/bin/gs-list`, `os/games/files/usr/lib/systemd/system/gs-list.service`, `os/games/build.sh`, `os/tests/test_games_list.py`, `os/probes/press.py`, `docs/os/stage-2-findings.md`
- Modify: `os/build.sh` (`packages` also builds `gs-games`), `os/versions.env` (`GAMES_VERSION=0.1.0`), `os/base/build.sh` (`Depends: gs-games`), `os/base/files/etc/apt/apt.conf.d/50gameshell`, `gs-test.service` (no longer starts by itself), `os/tests/test_image.py`, `os/probes/heat.py`

**Interfaces:**
- `gs-list`: text on the built-in screen, in `gs-test`'s style. First page: the 15 entries with the number of games, `RetroArch`, `Buttons: xbox/snes`, `Hardware test`, `Switch off`. Second page: folders and games, 10 lines at a time. Up/Down move, Left/Right jump a page, A or START opens, B or MENU goes back. The `Buttons` line switches between 0.5's two layouts at any time, for RetroArch and, as on 0.5, for A and B in the list itself. (Owner)
- `gs-list.service` runs as `cpi` on tty1 with `PAMName=login`, so games belong to a real login and may use screen, sound and keypad. It replaces `gs-test.service` as the program on screen.

```python
class Model:                                       # no screen needed, so it can be tested
    def key(self, name: str) -> Action | None      # Action("play", entry, path), Action("test"), ...
    def lines(self, height: int) -> list[str]
def restore(tty: int) -> None    # after a game: KD_TEXT, keyboard mode K_UNICODE, own terminal mode, waiting input thrown away
def wait_released(event_device) -> None            # until no key is held
```

- [ ] **Step 1: Write the failing tests**

```python
def test_empty_system_says_where_to_put_games(): ...           # names the folder and the file types
def test_place_is_kept_after_a_game(): ...                     # same page, same line
def test_long_names_fit(): ...                                 # 40 characters, accents counted as one
def test_2000_games(): ...                                     # first page in under a second
def test_message_is_shown_until_a_key(): ...
def test_keys_typed_during_the_game_are_gone(): ...            # pty: type "kkk" while the stand-in runs -> no Action afterwards
def test_held_menu_does_not_go_back(): ...
def test_switching_the_layout_swaps_a_and_b(): ...            # "snes": k opens, j goes back; kept after a restart
```

- [ ] **Step 2: Run, see them fail, implement, run again.** Expected: all pass.
- [ ] **Step 3: Package.** `gs-games` depends on `retroarch`, `libretro-core-info`, `libretro-mgba`, `libretro-nestopia`, `libretro-gambatte`, `libarchive-tools`. Installing it also makes `/home/cpi/apps/emulators/bios` a link to `/data/bios`, unless something is there already. Later tasks add each `gs-emu-*` to this line.
- [ ] **Step 4: Two deploys.** Debian's recommended extras would come along, so first send `gs-base` 0.1.7, which only adds `APT::Install-Recommends "false";`. Then `gs-base` 0.2.0 with the games. The second one downloads about 170 Debian packages on the device over Wi-Fi.
  Run: `os/deploy.sh <address>` twice. Expected: `Up to date.`, `gs-check` has nothing `bad`, the list is on screen. Then set this device's buttons to `snes`, like the owner's 0.5 card.
- [ ] **Step 5: Heat, before any emulator.** Give `heat.py` a switch `--3d` that also keeps `kmscube` running. Run `python3 heat.py --3d 600`. **Pass: `PASS` and never above 85 °C. Stop here if not,** and tell the owner.
- [ ] **Step 6: Drive it by program.** `press.py <key>[:<seconds>] ...` makes a virtual keypad. Start the free Game Boy game of stage 1 from the list, press MENU, see the list again at the same line; hold MENU in a stand-in that does not react. Expected: both end as tested, and the log shows KMS, ALSA and no error.
- [ ] **Step 7: Commit** `feat(games): start games from a plain list`

### Task 5: Building emulators, the first two, and the owner's five games

**Files:**
- Create: `os/emulators/{Dockerfile,sources.tsv,fetch.sh,build.sh}`, `os/emulators/recipes/{gearsystem,snes9x2005-plus}.sh`, `os/tests/test_emulators.py`, `os/probes/speed.sh`, `docs/os/licenses.md`
- Modify: `os/build.sh` (target `emulators [name...]`, part of `all` before `packages`), `os/games/build.sh`

**Interfaces:**
- `fetch.sh <name>` checks out the pinned commit with its submodules into the `gs-work` volume, removes the files the license table excludes, and packs the rest as `os/out/sources/<name>-<commit>.tar.xz`. That archive is what stage 5 publishes next to the binaries.
- A recipe is a shell file with two functions, `build` and `install_to <dir>`. Cores are made with `platform=classic_armv7_a7` (libretro's own name for a Cortex-A7 with NEON) and `CC=arm-linux-gnueabihf-gcc`. snes9x2005_plus needs `USE_BLARGG_APU=1`.
- `build.sh` makes `gs-emu-<name>_<date of commit>-<our revision>_armhf.deb` with library dependencies from `dpkg-shlibdeps` and `/usr/share/doc/gs-emu-<name>/copyright`: address, commit, license text, and "may only be passed on free of charge" where that applies.

- [ ] **Step 1: Write the failing tests** (skipped per emulator when its package is not built):

```python
def test_built_for_this_processor(deb): ...       # readelf: ARM, hard float; no library that Debian 13 armhf does not have
def test_no_undefined_symbols(deb): ...           # loaded with qemu-arm in an armhf root: retro_api_version() == 1 for cores
def test_license_travels_along(deb): ...          # copyright file has the address, the commit and the license text
def test_sharing_rule_is_stated(deb): ...
def test_no_bios_inside(deb, source_archive): ... # no .rom/.bin except open_gba_bios.bin and Fuse's listed ones, in package AND source archive
def test_no_owner_path_inside(deb): ...           # no build path in the binary
def test_license_page_is_complete(): ...          # every line of sources.tsv is in docs/os/licenses.md
```

- [ ] **Step 2: Run, see them fail, write the build and the two recipes, run again.** Expected: pass for both.
- [ ] **Step 3: Commit** `feat(emulators): build RetroArch emulators from pinned sources`
- [ ] **Step 4: Bring the measuring script into the repository** as `os/probes/speed.sh`, from `speed-new.sh` in the stage 1 notes, unchanged in how it counts. It reads its list of games from a file on the device, so no title is committed. It also prints the highest temperature and the number of sound dropouts.
- [ ] **Step 5: Deploy and measure the owner's five games.** The five files come from `card-0.5/games/` in the stage 1 notes.

| Game | Emulator | 0.5 normal | Must reach normal | Must reach flat out |
| --- | --- | --- | --- | --- |
| A, Super Nintendo | snes9x2005_plus | 63.0 | 59 | 81.4 |
| B, Super Nintendo, Super FX 2 | snes9x2005_plus | 59.5 | 59 | 71.7 |
| C, Game Boy Advance | mGBA | 43.9 | 57 | 80 |
| D, Game Boy Advance | mGBA | 47.4 | 59 | 80 |
| E, Game Gear | Gearsystem | 78.4 (too fast) | 59 to 61 | 79.0 |

  "Flat out" draws no picture on the new system, so it shows spare speed and is not the same test as on 0.5; the findings say so. If a number is missed: try the processor held at 1008 MHz during games, then `-O3` instead of `-Ofast`, then the emulator's previous release, and note each result.
- [ ] **Step 6: OWNER, session 1** (about 10 minutes, at the device): start A and B in SFC9X, C in MGBA and E in GGEAR from the list. For each: is the picture right, is the sound clean, do the buttons sit where you expect, does MENU come back to the list, does Shift+MENU open RetroArch's menu.
- [ ] **Step 7: Commit** `test: time the owner's games on the new emulators`

### Task 6: The other six RetroArch emulators

**Files:**
- Create: `os/emulators/recipes/{mame2003-plus,gpsp,picodrive,bluemsx,handy,fuse}.sh`, `os/probes/test-games.sh`
- Modify: `os/games/build.sh`, `os/games/gsgames/play.py`, `os/tests/test_games_play.py`

- [ ] **Step 1: Write the recipes one by one,** each until `os/build.sh emulators <name> && os/build.sh test /src/tests/test_emulators.py` passes. gpsp and picodrive must report that their ARM recompiler is built in; without it they are far too slow.
- [ ] **Step 2: blueMSX's folders.** The package ships `Databases/` and only the `COL - ColecoVision` machine, without its ROM. Write the test first: `test_coleco_is_put_together`: with `coleco.rom` in `bios/`, starting a game creates `bios/bluemsx/Machines/COL - ColecoVision/` with `config.ini` and the ROM.
- [ ] **Step 3: Fetch the free test games** with `test-games.sh` (address and checksum of each, recorded at the first download) into `os/out/test-games/`, and copy them to the device.
- [ ] **Step 4: On the device,** each system one minute with `speed.sh`. Expected: 59 or more, no crash, below 85 °C. Zipped games too: NES, Super Nintendo and Mega Drive each once as `.zip`. One game each through GPSP with `gb`, and GGEAR with `md`.
- [ ] **Step 5: Commit** `feat(emulators): arcade, Mega Drive, ColecoVision, Lynx, Spectrum and gpSP`

### Task 7: A second look at the 0.5 card

0.5's standalone emulators were never timed, their keys were not written down, and it is not known which BIOS files that card has. One card swap answers all three.

- [ ] **Step 1: Prepare** one script that reads only: key settings of mupen64plus, pcsx and uae4arm, the settings of PocketSNES, the list (names and checksums) of `~/apps/emulators/bios`, where saves lie, and the speed on 0.5 of the free test games in RetroArch. For the standalone emulators it tries the frame counter of Task 8 (`frames.py`, written here if this task runs first); if 0.5's desktop hides the count, the findings say "not measured" and 59 is the goal. Its own files go to `/tmp`.
- [ ] **Step 2: OWNER, session 2** (swap the card, switch on, then 15 minutes alone, swap back): ask at the same time whether they have a PlayStation, Nintendo 64, Mega Drive or Amiga game, and whether their BIOS files may be copied from the old card to the new one. Their old card is reached with `known_hosts_gameshell05`.
- [ ] **Step 3: Record** speeds in `docs/os/stage-2-findings.md`, the settings files in the stage 1 notes folder (git-ignored). Check Task 2's `bring_over` against where saves really were, and fix it test first if it differs.
- [ ] **Step 4: Commit** `docs: record 0.5's other emulators`

### Task 8: PocketSNES+, gpSP+ and Pcsx+

**Files:**
- Create: `os/games/gsgames/standalone.py`, `os/emulators/recipes/{pocketsnes,gpsp-standalone,pcsx}.sh`, `os/emulators/patches/`, `os/probes/frames.py`, `os/tests/test_games_standalone.py`
- Modify: `os/games/build.sh`, `os/games/gsgames/play.py`

**Interfaces:**

```python
def prepare(name: str, home: Path, data: Path, save_dir: Path) -> Path      # working folder, ready to use
def argv(name: str, game: Path, work: Path) -> list[str]
```

- The working folder is `~/.local/share/gameshell/<name>` on the system part, because the games part (exFAT) cannot hold links. It holds settings, and links to `/data/saves/...` and `/data/bios`.
- **Pcsx+:** `./configure --platform=generic --gpu=neon --sound-drivers=alsa`, run with `HOME` set to the working folder and `-cdfile`. `.pcsx/memcards` and `.pcsx/sstates` link to `saves/PCSX/`. It has its own menu on MENU, with "Exit". Works without a BIOS file, uses one from `bios` if it is there.
- **PocketSNES+:** built with its own `Makefile`, for Cortex-A7 with NEON. It saves below `HOME` in `.snes96_snapshots`, which links to `saves/PocketSNES/`. It has its own menu on MENU, with exit. It does not react to being switched off, so it needs the patch from step 3.
- **gpSP+:** built from 0.5's source with `raspberrypi/Makefile`'s flags. Patch: saves go where `GPSP_SAVE_DIR` says, the BIOS file comes from `GPSP_BIOS`. `GPSP_BIOS` is the owner's `gba_bios.bin` if present, else the free one.
- Keys, unless Task 7 found others on the 0.5 card. As in their sources, PocketSNES+: A `k`, B `j`, X `i`, Y `u`, L `h`, R `l`; gpSP+: A `k`, B `j`, L `u`, R `i`. Pcsx+: triangle `u`, square `i`, circle `j`, cross `k`, L1 `h`, R1 `l`, L2 `y`, R2 `o`. START, SELECT and D-pad as everywhere; MENU opens the emulator's menu.

- [ ] **Step 1: Write the failing tests:** `test_saves_end_up_on_the_games_part`, `test_second_start_keeps_settings`, `test_dangling_link_is_repaired`, `test_free_bios_is_used_when_there_is_none`, `test_own_bios_wins`.
- [ ] **Step 2: Run, see them fail, implement, build the three, run again.** Expected: all pass, including `test_emulators.py` for the three packages.
- [ ] **Step 3: On the device:** picture (the display driver reports the size and layer in use), sound chip running, keys arrive, power off during a game keeps the save, and 59 frames a second or more, with the owner's games A and B in PocketSNES+ and C in gpSP+. `speed.sh` can only count in RetroArch; `frames.py` counts how often the display driver changes its picture (`/sys/kernel/debug/dri/*/state`) and is first checked against RetroArch's known rate. A program that does not react to TERM gets a patch that handles SDL's quit event by saving and leaving.
- [ ] **Step 4:** If one cannot be made to work after its causes were looked for properly, use decision 4.
- [ ] **Step 5: Commit** `feat(emulators): PocketSNES, the standalone gpSP and PlayStation`

### Task 9: mupen64+ and UAE+

**Files:**
- Create: `os/emulators/recipes/{mupen64plus,uae4arm}.sh`
- Modify: `os/games/gsgames/standalone.py`, `os/games/build.sh`, `os/tests/test_games_standalone.py`

- **mupen64+:** all six parts with `USE_GLES=1 NEON=1 VULKAN=0 OSD=0 HOST_CPU=armv7`, started with `--gfx mupen64plus-video-rice --fullscreen`, `--configdir` in the working folder, and `--set Core[SaveSRAMPath]`, `Core[SaveStatePath]` in `saves/mupen64/`. This version cannot open `zip` and `7z`, so the starter unpacks them with `bsdtar` to `/tmp` and removes them afterwards. If rice draws wrongly on this 3D chip, try `mupen64plus-video-glide64mk2` 2.6.0 (table above) before decision 4. Speed is best effort, as on 0.5.
- **UAE+:** `PLATFORM=arm32-neon-sdl`, without `capsimg`. It takes its folders from where it is started: `kickstarts` links to `bios`, `savestates` to `saves/UAE`. `adf` starts with `-0 <game>`, `uae` with `-config=<file>`. In-game saves are written into the `adf` itself, as on 0.5.
- Keys, unless Task 7 found others. mupen64+: stick D-pad, A `j`, B `k`, Z `l`, L `h`, R `end` (Shift+LK5), C-up `u`, C-left `i`, C-down `y`, C-right `o`; MENU quits. UAE+: D-pad joystick, fire `j`, second button `k`, SELECT switches the D-pad between joystick and mouse, MENU opens its menu.

- [ ] **Step 1: Write the failing tests:** `test_zipped_n64_game_is_unpacked_and_removed`, `test_7z`, `test_damaged_archive_is_explained`, `test_uae_settings_file_and_disk_start_differently`, `test_kickstart_is_found_under_its_usual_names`.
- [ ] **Step 2: Run, see them fail, implement, build both, run again.** Expected: all pass.
- [ ] **Step 3: On the device,** as Task 8 step 3, except the frame rate, which is recorded and compared to Task 7's. Watch the temperature: below 85 °C over ten minutes of the Nintendo 64 game, the first thing that keeps processor and 3D chip busy at once.
- [ ] **Step 4: Commit** `feat(emulators): Nintendo 64 and Amiga`

### Task 10: Sound and saves, put to the test

- [ ] **Step 1: Dropouts.** Two of the owner's games with sound, ten minutes each, counting underruns. Goal: at most one in ten minutes. If there are more, change one thing at a time and measure each twice, in turns: processor held at 1008 MHz during games; `audio_latency` 96, then 128. Keep the smallest change that is enough. A held processor speed is set by the starter and taken back when the game ends, also after a crash.
- [ ] **Step 2: Saves survive.** For every entry that can save: make a save by program or with the owner's game, end the game with MENU, with hold-MENU, with `systemctl poweroff`, and (RetroArch only) by cutting power 15 seconds after saving. Start again: the save is there. Write a table, entry by entry.
- [ ] **Step 3: One GBA game in three emulators.** Save in mGBA, load in gpSP and gpSP+, and the other way round, on a copy. If any of them damages or ignores another's file, give each its own subfolder (decision 8), test first, with `bring_over` still finding 0.5's save for whichever is started first.
- [ ] **Step 4: Out of space and out of card:** fill the games part, play, quit: a message, no crash, the old save still whole.
- [ ] **Step 5: Commit** `fix(games): steady sound and safe saves` with the numbers in `docs/os/stage-2-findings.md`

### Task 11: The image and the owner's checklist

**Files:**
- Create: `docs/os/stage-2-checklist.md`
- Modify: `os/image/build.sh`, `os/image/README-CARD.txt`, `os/tests/test_image.py`, `os/README.md`, `docs/os/stage-2-findings.md`, the design (only where a finding or decision changes it, with a note)

- [ ] **Step 1: Write the failing image tests:** `test_all_emulators_are_there` (every `run` and `run_for` of `ENTRIES` has its file), `test_list_starts_by_itself`, `test_no_sound_server`, `test_old_bios_path_is_a_link`, and `test_no_roms_or_bios` now over the whole system part except Fuse's and the free GBA one. `test_root_is_at_most_70_percent_full` stays as it is.
- [ ] **Step 2: Build from nothing:** `os/build.sh all && os/build.sh test`. Expected: all pass, none skipped. Note the size of the image and of the system part.
- [ ] **Step 3: The card's guide** gets: where games, saves and BIOS files go; which saves come along from a 0.5 card; that the image must never be sold, and why.
- [ ] **Step 4: Send the same packages to the owner's device** with `os/deploy.sh`. The card is not written again: an image made of the same packages was shown to work in stage 1.
- [ ] **Step 5: OWNER, session 3** (about 20 minutes), only what they have not seen yet: one game in each entry they have not played so far: picture, sound, buttons, quitting. Entries without a game are listed as untested, with the reason.
- [ ] **Step 6: Anything that cannot meet the design** goes to the owner as a question, and the answer into the design.
- [ ] **Step 7: Commit** `docs: finish stage 2`

## Checked against the design

| The design asks for | Where |
| --- | --- |
| RetroArch and all 15 entries, names, folders, file types | Tasks 1, 5, 6, 8, 9 |
| Startable from a plain list | Task 4 |
| Saves in `saves/<system>`, 0.5's in-game saves come along | Tasks 2, 8, 9, 10 |
| A running game is told to close first, so its save is written | Tasks 3, 10 |
| MENU quits, Shift+MENU opens RetroArch's menu, holding MENU ends anything | Tasks 2, 3 |
| Both Super Nintendo and both GBA pairs stay | Task 8; decisions 1 and 4 |
| A missing BIOS file is named, with its place | Task 3 |
| Nothing slower than 0.5, one game per system timed | Tasks 5, 6, 7, 9 |
| Temperature control proven before emulators; watched with emulators | Tasks 4, 9 |
| Pinned sources, license texts, where the source is, never sold | Tasks 5, 11 |
| No ROMs or BIOS in the image | Tasks 5, 11 |
| **Differs, needs the owner's word:** RetroArch from Debian instead of our own build | Decision 2 |
| **Left for stage 3:** favourites, delete, pictures, rescan button, adding or removing emulators, entries the user added (`action.config`), volume keys outside RetroArch | Global Constraints |
