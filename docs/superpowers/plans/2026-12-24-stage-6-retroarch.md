# RetroArch's Picture Effects and Restoring Its Settings: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** RetroArch's own menu offers a few fast picture effects and its filters, and Settings can put RetroArch's settings back.

**Architecture:** The effects are plain files in `gs-games`. Before RetroArch starts, `gsgames/settings.py` links them (and Debian's filters) into
the player's RetroArch folders; no setting is written. Restore is one function in the same file, moved files only, with a question in the launcher.

**Tech Stack:** Python 3.13, RetroArch 1.20 (`gl` on GLES 2, presets `.glslp`), pytest in Docker, `glslang-tools` from Debian for the tests.

**Spec:** `docs/superpowers/specs/2026-12-24-stage-6-retroarch-design.md`

## Global Constraints

- Branch `feat/retroarch-settings`. No push, no merge into `main` without the owner's word. Signed conventional commits, no attribution lines.
- No em dashes anywhere. New sentences in all ten languages. Never a private name, address or serial number in a file.
- The seven effect files come from `libretro/glsl-shaders` at `69d34290a8bb300764b7fcf4171c820874c6e09a`, unchanged, with their license lines.
- Game buttons are not touched. No effect is on by default. No setting of the player is written.
- `GAMES_VERSION=0.4.0`, `LAUNCHER_VERSION=0.6.0`; `gs-launcher` depends on `gs-games (>= 0.4.0)`.
- Only effects that run at full speed at 1008 MHz stay.
- Tests: `bash os/build.sh test /src/tests/<file>`; the whole suite with its parts at the same time.

## Review Focus

1. The player has a folder or file of their own called `GameShell` or `RetroArch` there: it stays, and the game starts (Task 2).
2. The card is full or read-only when the links are made: the game starts all the same (Task 2).
3. Restore twice within a minute, or with a clock that went back: the first copy is not overwritten (Task 3).
4. Restore when RetroArch was never started: says that it is done, and makes no empty copy (Task 3).
5. A preset saved for one game while an effect is later left out of an update: RetroArch starts the game without it (Task 4, on the device).

---

### Task 1: The effects

**Files:**
- Create: `os/games/files/usr/share/gameshell/shaders/shaders/{sharp-bilinear-simple,gba-color,gbc-color,zfast_lcd,lcd1x,sharp-bilinear-scanlines,zfast_crt}.glsl`
- Create: `os/games/files/usr/share/gameshell/shaders/<name>.glslp`, the seven names below
- Create: `os/tests/test_shaders.py`
- Modify: `os/tools/Dockerfile` (add `glslang-tools`), `docs/os/licenses.md` (section "RetroArch's picture effects": name, source file, commit, author, license), `os/games/build.sh` (`copyright` names them)

**Interfaces:** Produces the folder `/usr/share/gameshell/shaders` with presets directly in it.

- [ ] **Step 1: Write the failing tests**

```python
FOLDER = SRC / "games/files/usr/share/gameshell/shaders"
NAMES = {"Sharp": "sharp-bilinear-simple", "Game Boy Advance colors": "gba-color", "Game Boy Color colors": "gbc-color", "LCD grid": "zfast_lcd",
         "LCD lines": "lcd1x", "Scanlines (TV)": "sharp-bilinear-scanlines", "Old TV (TV)": "zfast_crt"}

def test_the_menu_shows_these_names():        # sorted stems of *.glslp == sorted(NAMES)
def test_a_preset_leads_to_its_effect(name):  # shaders == 1, shader0 == "shaders/<file>.glsl", and that file exists; every .glsl is used
def test_the_chip_can_read_it(file, part):    # part in VERTEX, FRAGMENT: glslangValidator -S vert|frag accepts
                                              # "#version 100\n#define <part>\n#define PARAMETER_UNIFORM\n" + the file
def test_its_license_is_named(file):          # the file has "public domain" or "GNU General Public License"; licenses.md names the file and the commit
```

- [ ] **Step 2: Run them.** `bash os/build.sh test /src/tests/test_shaders.py`. Expected: FAIL, the folder is missing.
- [ ] **Step 3: Get the seven files** with `gh api` at the pinned commit; compare each size with the design's sources (3247, 3560, 3570, 4829, 3113, 4437, 6724 bytes). Write the presets:

| Preset | Lines after `shaders = 1` and `shader0 = ...` |
| --- | --- |
| Sharp, Scanlines (TV), Old TV (TV) | `filter_linear0 = true` |
| both colors | `filter_linear0 = false`, `scale_type0 = source`, `scale0 = 1.0` |
| LCD grid | `filter_linear0 = true`, `scale_type0 = viewport` |
| LCD lines | `filter_linear0 = false`, `scale_type0 = viewport` |

- [ ] **Step 4: Run them again.** Expected: PASS. A file that the checker refuses is looked at first: RetroArch adds lines of its own before compiling.
- [ ] **Step 5: Commit** `feat(games): add picture effects for RetroArch`

### Task 2: RetroArch finds them

**Files:** Modify `os/games/gsgames/settings.py`, `os/games/gsgames/play.py:197`, `os/versions.env`. Test: `os/tests/test_games_settings.py`, `os/tests/test_games_play.py`

**Interfaces:** Produces `LINKS: dict[str, Path]` and `offer(home: Path) -> None` in `gsgames.settings`; `retroarch_command` calls `offer(home)` right after `user_config`.

```python
FILTERS = Path("/usr/lib/arm-linux-gnueabihf/retroarch/filters")
LINKS = {"shaders/GameShell": Path("/usr/share/gameshell/shaders"), "filters/video/RetroArch": FILTERS / "video", "filters/audio/RetroArch": FILTERS / "audio"}
```

- [ ] **Step 1: Write the failing tests** (`LINKS` pointed at folders in `tmp_path`)

```python
def test_effects_and_filters_are_offered(...):       # after offer(home): each link under home/.config/retroarch resolves to its folder; twice is the same
def test_what_is_not_installed_is_not_offered(...):  # a missing target: no link, no error
def test_the_players_own_folder_of_that_name_stays(kind):   # a folder with a file in it, a file, a link elsewhere: unchanged
def test_a_card_that_cannot_be_written(...):         # .config/retroarch/shaders is a file: offer() returns, the other links are made
def test_no_setting_is_written(...):                 # retroarch.cfg has the same bytes before and after offer()
def test_starting_a_game_offers_them(dev):           # test_games_play: after retroarch_command(...) the links are there
```

- [ ] **Step 2: Run them.** Expected: FAIL, `offer` is missing.
- [ ] **Step 3: Implement `offer`.** Each link on its own; an `OSError` is printed, never raised.
- [ ] **Step 4: Run both files.** Expected: PASS. Set `GAMES_VERSION=0.4.0`.
- [ ] **Step 5: Commit** `feat(games): show effects and filters in RetroArch's menu`

### Task 3: Restore RetroArch settings

**Files:**
- Modify: `os/games/gsgames/settings.py`, `os/launcher/gslauncher/pages/settings.py`, `os/launcher/build.sh` (dependency), `os/versions.env`, `os/launcher/files/usr/share/gameshell/langs/*.ini`, `docs/guide.md`
- Create: `os/launcher/gslauncher/pages/retroarch_restore.py`
- Test: `os/tests/test_games_settings.py`, `os/tests/test_launcher_settings.py`

**Interfaces:** Produces `restore(home: Path, now: datetime | None = None) -> Path | None`: the folder with the old settings, `None` when there was nothing; raises `OSError`.

- [ ] **Step 1: Write the failing tests for `restore`**

```python
MOVED = ("retroarch.cfg", "retroarch-core-options.cfg", "config")     # the second: 0.5's place for emulator options

def test_restore_moves_what_can_break_a_picture(tmp_path):
    # result == home/.config/retroarch/before/"2026-12-24 13.10" for that time, holds the three with the same bytes; none is left at its old place
    # everything else under home is unchanged: saves, states, cheats, playlists, shaders/mine.glslp, .config/gameshell/buttons
def test_after_restore_ours_are_written(tmp_path):   # user_config(home, TEMPLATE) has the template's text
def test_twice_in_a_minute_keeps_both(tmp_path):     # second folder ends in " (2)"
def test_nothing_to_restore(tmp_path):               # None, and no folder "before"
```

- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3: Implement `restore`** with `os.rename`, `config` first and `retroarch.cfg` last, so that after a power cut a second Restore finishes it. **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Write the failing tests for the page**: the row "Restore RetroArch settings" directly below "Retroarch cores manager" (`SHOWN` too); A asks, with this title, `ASK`; B changes nothing; A again calls `restore(app.user)` and says `DONE`; an `OSError` says "That did not work."; the question fits on the screen in every language (as `test_the_warning_is_whole_in_every_language` does).

```python
ASK = "Put RetroArch's settings back to how they came? Your games and saves stay."
DONE = "Done. RetroArch starts with our settings next time."
```

- [ ] **Step 6: Run, implement `retroarch_restore.open(app)` with `app.ask(ASK, "Yes", ..., title="Restore RetroArch settings")`, add the three texts to the ten languages (machine translated), run.** Expected: PASS. Look at the new pictures of the list and the question, then copy them to `os/tests/pictures`.
- [ ] **Step 7: The guide**, a section "RetroArch: picture effects and settings": the way to Load Preset and Save Preset, which effect is for what, where the old settings are and how to take them back over TinyCloud or SSH.
- [ ] **Step 8:** `LAUNCHER_VERSION=0.6.0`, the dependency, then the whole suite. Expected: all pass, 0 skipped. **Commit** `feat(launcher): add Restore RetroArch settings`

### Task 4: On the GameShell

**Files:** Create `docs/os/stage-6-retroarch-decisions.md`. Modify the guide, and Task 1's files for an effect that is left out.

- [ ] **Step 1: Ask the owner before using the device.** Then `packages`, `repo`, install as in the last round; normal speed (1008 MHz) for all measurements.
- [ ] **Step 2: The links first.** With `os/probes/press.py` in a game: Shift+MENU, Shaders, "Video Shaders" on, Load Preset, `GameShell`. Expected: seven names. The same for a filter (`RetroArch`, `Scanline2x`). If RetroArch does not follow a link: stop, and use the settings instead, as the design says.
- [ ] **Step 3: Speed.** Each effect with a Super Nintendo, a Game Boy and a Game Boy Advance game, 1800 pictures at the screen's rate with `--set-shader` **and `video_shader_enable = "true"`** (without it the effect is ignored silently), against none. A run counts only if its log names the effect and has no "falling back to stock". Kept: at least 59.5 pictures a second, or no slower than without an effect, and no more sound dropouts. The two for a TV are measured with the TV connected.
- [ ] **Step 4: Look at each** in a picture of the screen (`os/probes/grab.py`): no black screen, right colors, right way up, and even up to the right and bottom edges (this chip calculates with few digits). LCD grid and lines have little room at 320x240: kept, marked "(TV)" or left out by what they look like.
- [ ] **Step 5: Restore for real.** Save a preset for one game, Restore from the menu, start the game: no effect, saves there. Then a saved preset whose effect is gone (Review Focus 5): the game starts.
- [ ] **Step 6: Write down** the numbers and decisions, leave out what is too slow, run the suite, put the device back as it was. **Commit** `docs(games): what the picture effects cost on a GameShell`
- [ ] **Step 7: The owner's round**, about five minutes: load an effect, save it for a game, Restore; the two TV effects on the TV.
