# Stage 4b, part 1: the rest of 0.5's Home menu. Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Home gets 0.5's missing entries (Indie Games, Cave Story, FreeDM, ChocoDM, PICO-8, TIC-80, Love2D, Utils), each either running like a game or saying exactly what file to add.

**Architecture:** A new entry kind `<name>.app` in the launcher's menu folders names a row of a table in the games package (`gsgames/apps.py`); `play.run_app` starts it with the sound environment and the MENU watcher, inside `cage` when the row says so. List entries (ChocoDM, Love2D) are 0.5-style `action.config` folders. Programs Debian lacks are built by the emulator machinery from a second list, `os/emulators/apps.tsv`, into packages `gs-app-<name>`; a package `gs-apps` depends on them and on Debian's programs. Game data we may not ship is downloaded on the player's A, checked against a SHA-256, or copied from the 0.5 card.

**Tech Stack:** Python 3.13 (launcher, games package), pygame 2, pytest; bash recipes cross-compiled in the existing Docker container; Debian 13 armhf packages `chocolate-doom`, `freedm`, `love`, `retroarch`, `cage`, `xwayland`, `cog`.

**Spec:** `docs/superpowers/specs/2026-12-15-stage-4b-home-entries-design.md` (owner-approved choices), argued from `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`. Research with pins and 0.5's commands: `docs/os/stage-4b-programs.md`.

## Global Constraints

- Home order (spec): Settings, Retro Games, Indie Games, Warehouse, RetroArch, Cave Story, FreeDM, ChocoDM, PICO-8, TIC-80, Love2D, Utils, Reload UI, Music Player, TinyCloud, Power off. Warehouse comes with its own plan; leave its place (21 after Indie Games).
- "Every program in the image is built from source we may share, and its artwork and music are checked too, not only its code." Where that fails, "the menu entry still exists and says how to add it."
- Ships (design): FreeDM, ChocoDM's program, TIC-80 (Pro, SDL back end), Love2D, DinguxCommander (with FreeSans, not Fiery_Turk), 2048, Hurrican (code and data, "free of charge only"), GSPLauncher with Breakout, Defender, Invaders, GYATM after their artwork is checked, the programs of Cave Story (NXEngine-evo) and OpenTyrian, the ChaiLove core.
- Player adds (owner-approved): PICO-8, Bean, Planet-Busters, No.909, FloppyBird, NyanCat, GSP's Mario and Pacman, the data of Cave Story and OpenTyrian.
- Folder names on the GAMES drive as on 0.5: `games/ChocoDM`, `games/Love2D`, `games/TIC-80`, `games/PICO-8`, `games/nxengine`, `games/GSP`; programs the player adds go to `games/<entry name>` (`games/Bean`, `games/Planet-Busters`, `games/No.909`, `games/FloppyBird`, `games/NyanCat`).
- No X11 desktop. SDL2 programs draw on KMS; only programs that cannot (SDL 1.2, X11, a browser) run in `cage`, with Xwayland where they need X.
- No download the player did not ask for; downloads only from the address in the table and only after their SHA-256 matches.
- The GameShell keypad types: A `j`, B `k`, X `u`, Y `i`, arrows, MENU Escape, START Enter, SELECT Space (`os/tests/launcher_kit.py`). Holding MENU three seconds ends any program.
- Never commit anything from `.superpowers/` (0.5's menu copy lives in `.superpowers/reference/menu-0.5`, for tests on the device only).
- Owner: fewer device tests: short device checks per task only where the task cannot be checked on the PC, one larger round at the end (Task 8).
- Sentences shown on screen go through `tr()` and into `os/launcher/files/usr/share/gameshell/langs/00_English.ini` (`os/tests/sync_words.py`; sentences built at run time by hand).
- No em dashes anywhere. Conventional commits.

## Review Focus

1. A player copies a 0.5 folder one level too deep (`games/Bean/02_Bean/bean`): the entry finds the program one folder down instead of claiming it is missing. Test in Task 1.
2. A download that stops halfway (Wi-Fi gone, power cut, B): nothing half-written counts as installed; the next try starts clean. Test in Task 3.
3. A card without its games part (no `/data`): the entries say the games part is missing, not "copy this file". Test in Task 1.
4. A program inside `cage` that ignores MENU: holding MENU ends `cage` and the program with it, and nothing is left running. Test in Task 1.
5. A shipped program that writes next to itself (in `/usr`, read-only for `cpi`): every shipped row names a writable folder for its settings and saves. Test in Task 6.

---

## File Structure

| File | Responsibility |
| --- | --- |
| `os/games/gsgames/apps.py` (new) | `App` rows (`APPS`), finding a row's files, the sentence when they are missing, first-start settings |
| `os/games/gsgames/play.py` | `run_app(app_id, data)`: environment, `cage`, MENU watcher (reuses `_run`, `_environment`) |
| `os/games/gsgames/fetch.py` (new) | Downloading a row's data: temporary file, SHA-256, unpacking, progress |
| `os/launcher/gslauncher/menu.py` | The `app` kind for `<name>.app` |
| `os/launcher/gslauncher/main.py` | Opening an `app` entry: run it, or offer the download, or say what is missing |
| `os/launcher/gslauncher/pages/fetch.py` (new) | The download offer and progress page |
| `os/launcher/files/usr/share/gameshell/menu/...` | Entry files and folders, icons |
| `os/emulators/apps.tsv` (new), `os/emulators/build.sh`, `os/emulators/recipes/*.sh` | Builds of the programs Debian lacks |
| `os/apps/build.sh` (new) | Package `gs-apps` (depends on `gs-app-*` and Debian's programs) |
| `os/image/build.sh`, `os/build.sh`, `os/versions.env` | `gs-apps` and `gs-app-*` into packages and image |
| `os/tests/test_apps.py`, `test_fetch.py`, `test_launcher_apps.py` (new); `test_launcher_menu.py`, `test_emulators.py`, `test_image.py` | Tests |

---

### Task 1: The `.app` entry kind and starting a program

**Files:**
- Create: `os/games/gsgames/apps.py`, `os/tests/test_apps.py`
- Modify: `os/games/gsgames/play.py` (add `run_app`), `os/launcher/gslauncher/menu.py` (`_entry`), `os/launcher/gslauncher/main.py` (opening), `os/tests/test_launcher_menu.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class App: id: str; name: str; run: tuple[str, ...]; needs: tuple[str, ...] = (); folder: str = ""; copy: str = ""; cage: str = ""; env: Mapping[str, str] = field(default_factory=dict); home: str = ""; fetch: object = None; fallback: str = ""` (`fetch` becomes `Fetch | None` in Task 3; `copy` is 0.5's folder for the sentence, for example `"apps/Menu/60_Utils/02_Bean"`) where `run` items may hold `{data}`, `{games}`, `{found}` (the folder where `needs` were found) and `{home}`; `needs` are paths relative to `games/<folder>`; `cage` is `""`, `"wayland"` or `"x11"` (Xwayland); `fallback` is `"cage"` (PICO-8: start again in cage when it ended within 2 s with an error) or `""`.
  - `APPS: dict[str, App]`, filled in Task 6; Task 1 adds two rows for tests only through a fixture, not in `APPS`.
  - `where(app, data: Path) -> Path | None`: the folder holding all `needs`, looking in `data/games/<folder>` and one folder below it (Review Focus 1); `None` when not found.
  - `missing(app, data: Path) -> str`: `""` when everything is there; `"The games part of the card is not there."` when `data` does not exist (Review Focus 3); else the row's sentence, `"Copy %s from your 0.5 card into games/%s on the GAMES drive." % (what, folder)`.
  - `play.run_app(app: App, data: Path = Path("/data"), home: Path | None = None) -> Outcome` (same `Outcome` as `run_program`).
  - Menu: `<name>.app` (only in our menu folder) gives `MenuEntry(kind="app", path=<file>)`; its text is the row id.
- Consumes: `play._run(Command)`, `play._environment()`, `play.Outcome`, `play.Command` as they are.

- [ ] **Step 1: Write the failing tests** in `os/tests/test_apps.py`:

```python
def test_where_finds_the_program_one_folder_down(tmp_path):
    app = App("bean", "Bean", ("{found}/bean",), needs=("bean",), folder="Bean")
    (tmp_path / "games/Bean/02_Bean").mkdir(parents=True); (tmp_path / "games/Bean/02_Bean/bean").write_text("")
    assert apps.where(app, tmp_path) == tmp_path / "games/Bean/02_Bean"

def test_missing_says_what_to_copy_and_where(tmp_path):
    (tmp_path / "games").mkdir()
    app = App("bean", "Bean", ("{found}/bean",), needs=("bean",), folder="Bean", copy="apps/Menu/60_Utils/02_Bean")
    assert apps.missing(app, tmp_path) == "Copy %s from your 0.5 card into games/Bean on the GAMES drive." % "apps/Menu/60_Utils/02_Bean"
    assert apps.missing(app, tmp_path / "nothing") == "The games part of the card is not there."

def test_run_app_starts_the_command_in_its_folder_with_the_sound_environment(tmp_path, monkeypatch): ...
    # monkeypatch play._run to record the Command: argv with {found} filled in, cwd == found folder,
    # env contains play._environment() and the row's env

def test_run_app_in_cage_wraps_the_command(tmp_path, monkeypatch): ...
    # cage="x11": argv == ["cage", "--", "sh", "-c", ...] or ["cage", "-s", "--", <cmd>] with Xwayland; assert argv[0] == "cage" and "--" in argv

def test_menu_hold_ends_cage_and_what_runs_in_it(tmp_path):
    # a real process tree: run_app of a row whose command is `sh -c "sleep 60"` inside a fake "cage" script that
    # starts its argument and waits; play.Menu ends it; afterwards no process of that tree is left (Review Focus 4)
```

In `os/tests/test_launcher_menu.py`:

```python
def test_app_files_are_entries_of_ours_only(tmp_path):
    # "31_Cave Story.app" holding "cavestory" in our folder gives MenuEntry(kind="app", name="Cave Story");
    # the same file in the player's folder is ignored
```

- [ ] **Step 2: Run them to see them fail**

Run: `bash os/build.sh test /src/tests/test_apps.py /src/tests/test_launcher_menu.py`
Expected: FAIL, `ModuleNotFoundError: gsgames.apps` and the new menu test failing.

- [ ] **Step 3: Implement** `App`, `where`, `missing` in `apps.py`; `run_app` in `play.py` (fills the placeholders, `cwd` = found folder or `home`, `env` = `_environment()` plus the row's; `cage`: `["cage", "--", *argv]` for `"wayland"`, and for `"x11"` the same with Xwayland on (cage starts Xwayland when `-s` is not given and the program uses X; check `cage -h` in the container and record what it needs); the MENU watcher ends the process group, which `play._run` already starts with `start_new_session` (check, and add it if not); the `fallback` restart); the `app` kind in `menu.py`; `main.py` opens an `app` entry: `missing()` non-empty means `app.say(missing)` unless the row has `fetch` (Task 3), else `self.app.play(lambda: play.run_app(row))`.

- [ ] **Step 4: Run them to see them pass**

Run: `bash os/build.sh test /src/tests/test_apps.py /src/tests/test_launcher_menu.py /src/tests/test_games_play.py`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add os/games/gsgames/apps.py os/games/gsgames/play.py os/launcher/gslauncher/menu.py os/launcher/gslauncher/main.py os/tests/test_apps.py os/tests/test_launcher_menu.py
git commit -m "feat(launcher): entries that start a program of the games package"
```

### Task 2: Home in 0.5's order

**Files:**
- Create in `os/launcher/files/usr/share/gameshell/menu/`: `21_Indie Games/` with `02_Planet-Busters.app`, `34_OpenTyrian.app`, `35_No.909.app`, `39_FloppyBird.app`, `40_NyanCat.app`, `41_2048.app`, `45_Hurrican.app`, `50_GSPLauncher.app`; `31_Cave Story.app`; `32_FreeDM.app`; `33_ChocoDM/action.config`; `50_PICO-8.app`; `51_TIC-80.app`; `53_Love2D/action.config`; `60_Utils/` with `01_DinguxCommander.app`, `02_Bean.app`
- Create: icons in `os/launcher/files/usr/share/gameshell/skins/default/Menu/GameShell/` for each new entry (0.5's launcher skin in `.superpowers/reference/launcher/skin/default` where it has them, GPL-3 like stage 3's; where it has none, draw one in 0.5's style: 80x80, flat, the skin's colours). Not the pictures in `menu-0.5`, which have no license.
- Modify: `os/tests/test_launcher_menu.py`, `os/tests/pictures/` (new pictures)

**Interfaces:**
- Consumes: Task 1's `app` kind. The rows these files name come in Task 6; until then the menu test uses a fixture table.
- Produces: the entry ids used in Task 6: `opentyrian`, `planet-busters`, `no909`, `floppybird`, `nyancat`, `2048`, `hurrican`, `gsplauncher`, `cavestory`, `freedm`, `pico8`, `tic80`, `dinguxcommander`, `bean`.

- [ ] **Step 1: Write the failing tests**

```python
def test_home_is_in_05s_order():
    names = [e.name for e in menu.read([SHARE / "menu"])]
    assert names == ["Settings", "Retro Games", "Indie Games", "RetroArch", "Cave Story", "FreeDM", "ChocoDM",
                     "PICO-8", "TIC-80", "Love2D", "Utils", "Reload UI", "Music Player", "TinyCloud", "Power off"]

def test_indie_games_and_utils_in_05s_order():
    # Indie Games: Planet-Busters, OpenTyrian, No.909, FloppyBird, NyanCat, 2048, Hurrican, GSPLauncher
    # Utils: DinguxCommander, Bean

def test_chocodm_and_love2d_are_05s_lists():
    # menu.emulator() of each folder: ChocoDM folder "ChocoDM", types ("wad",), run "own:chocolate-doom -iwad";
    # Love2D folder "Love2D", types ("love",), run "own:love"

def test_every_new_entry_has_an_icon():
    # for every entry under menu/, its _icon() path exists in the default skin
```

Check the name shown for `99_PowerOFF.page` first; use what the existing Home shows ("Power off" if so).

- [ ] **Step 2: Run them to see them fail**

Run: `bash os/build.sh test /src/tests/test_launcher_menu.py`
Expected: FAIL, the new entries are not there.

- [ ] **Step 3: Add the entry files, action.config folders (ChocoDM: `ROM=/home/cpi/games/ChocoDM`, `EXT=wad`, `LAUNCHER=chocolate-doom -iwad`, `TITLE=ChocoDM`; Love2D: `ROM=/home/cpi/games/Love2D`, `EXT=love`, `LAUNCHER=love`, `TITLE=Love2D Games`) and icons.** Love2D's GLES setting goes in Task 6 (`own:` commands get the row's environment there).

- [ ] **Step 4: Run them, then make pictures of Home's pages and of Indie Games and Utils** (`touch os/out/pictures/.new`, run, look at them, copy to `os/tests/pictures/`, `rm os/out/pictures/.new`).

Run: `bash os/build.sh test /src/tests/test_launcher_menu.py /src/tests/test_launcher_home.py`
Expected: pass; pictures look like 0.5's Home with the new icons.

- [ ] **Step 5: Commit**

```bash
git add os/launcher/files/usr/share/gameshell/menu os/launcher/files/usr/share/gameshell/skins/default/Menu os/tests/test_launcher_menu.py os/tests/pictures
git commit -m "feat(launcher): Home has all of 0.5's entries"
```

### Task 3: Downloading game data on the player's A

**Files:**
- Create: `os/games/gsgames/fetch.py`, `os/launcher/gslauncher/pages/fetch.py`, `os/tests/test_fetch.py`, `os/tests/test_launcher_apps.py`
- Modify: `os/games/gsgames/apps.py` (the `Fetch` type), `os/launcher/gslauncher/main.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Fetch: url: str; sha256: str; size: int; into: str; strip: int = 0; site: str` (`into` relative to `data`; `strip`: leading folders of the archive to drop; `site`: the host named in the question, for example `"cavestory.org"`).
  - `fetch.get(f: Fetch, data: Path, progress: Callable[[int, int], None], stop: threading.Event) -> None`; raises `fetch.Failed(sentence)`. Writes to `data/.download-<name>.part`, checks the SHA-256, unpacks a zip into a temporary folder next to `into`, then renames it into place; on any failure or `stop`, removes what it wrote (Review Focus 2).
  - Launcher page `Fetch(app, row)`: the question `"%s's game files are not here. Download them from %s (about %d MB)?"`, A "Download", B "Back"; while downloading a progress bar and "Downloading...", B cancels; without Wi-Fi (`app.status.wifi` is falsy) it shows the row's copy sentence instead of the question.
- Consumes: `apps.missing`, `apps.where` (Task 1).

- [ ] **Step 1: Write the failing tests**

```python
def test_get_unpacks_when_the_checksum_matches(tmp_path, served):   # served: a zip on a local http.server
def test_get_refuses_a_wrong_checksum_and_leaves_nothing(tmp_path, served):
    # raises Failed("The download was not what was expected. Nothing was changed.");
    # no .part file, no into folder
def test_stopping_halfway_leaves_nothing(tmp_path, slow_served):    # Review Focus 2
def test_a_part_file_from_before_is_not_used(tmp_path, served):     # an old .part with wrong bytes: started again
def test_the_page_asks_then_downloads_then_starts(app, served):     # launcher kit: A, settle, row started
def test_without_wifi_the_page_says_what_to_copy(app):
```

- [ ] **Step 2: Run them to see them fail**

Run: `bash os/build.sh test /src/tests/test_fetch.py /src/tests/test_launcher_apps.py`
Expected: FAIL, no `gsgames.fetch`.

- [ ] **Step 3: Implement** with `urllib.request` in a thread of the page (64 KB reads, `progress` after each), `hashlib.sha256`, `zipfile`; the page draws like the Music Library's note (`dialogs.message`) plus a bar.

- [ ] **Step 4: Find the two archives and their checksums.** Cave Story: the English freeware archive linked from cavestory.org's download page; OpenTyrian: `tyrian21.zip` from camanis.net (the address OpenTyrian's README gives). Download each once on the PC into `.superpowers/sdd/<plan>/` (they are what the owner approved downloading on the device), record URL, size, SHA-256 and the folder inside the archive where the game files are, in `docs/os/stage-4b-programs.md`. Do not commit the archives.

- [ ] **Step 5: Run the tests to see them pass**

Run: `bash os/build.sh test /src/tests/test_fetch.py /src/tests/test_launcher_apps.py`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add os/games/gsgames/fetch.py os/games/gsgames/apps.py os/launcher/gslauncher/pages/fetch.py os/launcher/gslauncher/main.py os/tests/test_fetch.py os/tests/test_launcher_apps.py docs/os/stage-4b-programs.md
git commit -m "feat(launcher): download game data the player asked for, checked first"
```

### Task 4: Building programs that are not emulators

**Files:**
- Create: `os/emulators/apps.tsv` (same columns as `sources.tsv`), `os/apps/build.sh`
- Modify: `os/emulators/build.sh`, `os/emulators/fetch.sh` (reads both lists), `os/build.sh` (`packages` also runs `os/apps/build.sh`; `emulators` builds both lists), `os/image/build.sh` (installs `gs-apps` and `gs-app-*`, keeps them in `/var/lib/gameshell/packages` like the emulators), `os/versions.env` (`APPS_VERSION=0.1.0`), `os/tests/test_emulators.py`, `os/tests/test_image.py`

**Interfaces:**
- Produces: a name in `apps.tsv` builds `/out/packages/gs-app-<name>_<date>-<REVISION>_armhf.deb` with the same checks and copyright file as an emulator; recipes may use `core` and `alone` as before, plus `data <src> <dest>` (installs files under `/usr/share/gameshell/<name>/`). `gs-apps_<APPS_VERSION>_all.deb` depends on `chocolate-doom, freedm, love, retroarch, cage, xwayland, cog` and every `gs-app-<name>`. `gs-games`' `OURS` stays read from `sources.tsv` only, so the games package and Settings > RetroArch cores are unchanged.
- Consumes: nothing from earlier tasks.

- [ ] **Step 1: Write the failing tests:** in `test_emulators.py`, the `package` and `name` fixtures also cover `apps.tsv` rows (built for this processor, every library in Debian, stripped, license travels along, source pinned, license page complete; "RetroArch can load it" only for `core` files); add

```python
def test_apps_are_not_emulators():
    # no name of apps.tsv is in sources.tsv; gs-games' control has no gs-app-
def test_gs_apps_depends_on_every_app_and_debians_programs():
```

and in `test_image.py`: `gs-apps` is installed, `chocolate-doom`, `love`, `cage`, `cog` are on the card, `/var/lib/gameshell/packages` has every `gs-app-*`.

- [ ] **Step 2: Run them to see them fail.** Run: `bash os/build.sh test /src/tests/test_emulators.py -k apps`. Expected: FAIL.
- [ ] **Step 3: Implement**, with one first row in `apps.tsv` to prove it: `2048` (libretro/libretro-2048 `39333f7`, Unlicense, freely, `LICENSE`), recipe `recipes/2048.sh` building `2048_libretro.so` with `platform=classic_armv7_a7`.
- [ ] **Step 4: Build and test.** Run: `bash os/build.sh emulators 2048 && bash os/build.sh packages && bash os/build.sh test-emulators`. Expected: `gs-app-2048` built, all emulator checks pass for it.
- [ ] **Step 5: Commit**

```bash
git add os/emulators os/apps os/build.sh os/image/build.sh os/versions.env os/tests/test_emulators.py os/tests/test_image.py
git commit -m "build: programs that are not emulators get packages of their own"
```

### Task 5: The programs we build

**Files:**
- Modify: `os/emulators/apps.tsv`; create `os/emulators/recipes/{nxengine-evo,opentyrian,tic80,commander,hurrican,chailove,gsp}.sh` and patches as needed
- Modify: `docs/os/stage-4b-programs.md` (the pins used, what each build needed)

**Interfaces:**
- Produces, as files on the card (Task 6's rows use exactly these):
  - `/usr/lib/gameshell/nxengine-evo/nxengine-evo` and its `data` folder of the engine's own files (not the game's)
  - `/usr/lib/gameshell/opentyrian/opentyrian`
  - `/usr/lib/gameshell/tic80/tic80` (Pro build: `-DBUILD_SDL=On -DBUILD_SOKOL=Off -DBUILD_PRO=On`)
  - `/usr/lib/gameshell/commander/commander` with its `res` folder, the font FreeSans
  - `/usr/lib/gameshell/hurrican/hurrican` (`-DRENDERER=GLES2`) with `data` and `lang` (sources.tsv share column: "free of charge only")
  - `/usr/lib/arm-linux-gnueabihf/libretro/chailove_libretro.so`
  - `/usr/share/gameshell/gsp/` with GSP's launcher and only Breakout, Defender, Invaders, GYATM
- Consumes: Task 4's machinery.

- [ ] **Step 1: Check GSP's four games' artwork and sound** (each file's origin: Phaser examples' assets are MIT with Phaser, GYATM's from its jam page). Record per game in `docs/os/stage-4b-programs.md`. A game whose assets have no free license is left out like Mario and Pacman, and the doc says so.
- [ ] **Step 2: One recipe at a time**, each with its `apps.tsv` row (pin from the research unless a newer tag builds and the doc says why), then `bash os/build.sh emulators <name>`. Expected: `gs-app-<name>` built, no missing library.
- [ ] **Step 3: Run the checks.** Run: `bash os/build.sh test-emulators`. Expected: all pass for every new package (license travels along, Debian libraries only, pinned).
- [ ] **Step 4: Short device check of each program alone** (owner's rule: only what the PC cannot check): install the packages with `bash os/deploy.sh 192.168.10.1`, start each by hand over SSH with `SDL_VIDEODRIVER=kmsdrm` while the launcher is stopped, and look at a screen capture (`~/grab.py`). Expected: each draws its title screen. Record which needed what in the doc.
- [ ] **Step 5: Commit**

```bash
git add os/emulators docs/os/stage-4b-programs.md
git commit -m "build: Cave Story, OpenTyrian, TIC-80, DinguxCommander, Hurrican, ChaiLove and GSP"
```

### Task 6: The rows: commands, keys, settings

**Files:**
- Modify: `os/games/gsgames/apps.py` (`APPS`), `os/tests/test_apps.py`
- Create: settings files the rows write on first start, in `os/games/files/usr/share/gameshell/apps/<id>/` (only for programs whose settings are files)

**Interfaces:**
- Consumes: Task 1's `App`, Task 3's `Fetch`, Task 5's file places, Task 2's ids.
- Produces: `APPS` with one row per id of Task 2, and `apps.first_settings(app, home: Path) -> None` (copies the row's settings files into the player's settings folder only when none are there).

Rows (commands as 0.5 ran them, adapted to our places):

| id | run | cage | needs, folder, copy | fetch | home (writable) |
| --- | --- | --- | --- | --- | --- |
| cavestory | nxengine-evo pointed at `{found}` | | `Doukutsu.exe` or `data/` as the archive has it, `nxengine/cavestory`, `games/nxengine/cavestory` | Cave Story archive | `~/.local/share/nxengine` |
| freedm | `chocolate-doom -iwad /usr/share/games/doom/freedm.wad` | | | | `~/.local/share/chocolate-doom` |
| pico8 | `{found}/pico8_dyn -splore` | (fallback: cage) | `pico8_dyn`, `PICO-8/pico-8`, `the folder pico-8 you got with PICO-8` | | `~/.lexaloffle` |
| tic80 | `tic80 {games}/TIC-80` with full screen and Surf, in TIC-80 1.4's own option names (`tic80 --help`; 0.5's 0.80 used `-fullscreen -surf`) | | | | `~/.local/share/com.nesbox.tic` |
| dinguxcommander | `commander` | | | | `~/.config/commander` |
| bean | `{found}/bean` | x11 | `bean`, `Bean`, `apps/Menu/60_Utils/02_Bean` | | `{found}` (on the GAMES drive) |
| planet-busters | `{found}/planet_busters` | x11 | `planet_busters`, `Planet-Busters`, `apps/Menu/21_Indie Games/02_Planet-Busters` | | `{found}` |
| opentyrian | `opentyrian -t {found}` | | `tyrian1.lvl`, `OpenTyrian`, `apps/Menu/21_Indie Games/34_OpenTyrian/OpenTyrian` | tyrian21.zip | `~/.config/opentyrian` |
| no909 | `love {found}/no-909.love` | | `no-909.love`, `No.909`, `apps/Menu/21_Indie Games/35_No.909` | | `~/.local/share/love` |
| floppybird | `retroarch -L chailove {found}/FloppyBird.chailove` | | as 0.5 | | |
| nyancat | `retroarch -L chailove {found}/ChaiLove-NyanCat/main.chai` | | as 0.5 | | |
| 2048 | `retroarch -L 2048` | | | | |
| hurrican | `hurrican` | | | | `~/.local/share/hurrican` |
| gsplauncher | `cog file:///usr/share/gameshell/gsp/index.html` (or `{games}/GSP/index.html` when the player copied 0.5's) | wayland | | | `~/.local/share/cog` |

Love2D's `action.config` entry gets `LOVE_GRAPHICS_USE_OPENGLES=1` too: give `own:` commands whose program is `love` that environment in `play.command`. RetroArch rows go through the existing RetroArch starting code with its run config (cores by name in `/usr/lib/arm-linux-gnueabihf/libretro/`). Keys: A fire or jump, B back or second action, START Enter (menus), SELECT Escape only where the program has no other way out; record each program's mapping in its row comment.

- [ ] **Step 1: Write the failing tests**

```python
def test_every_menu_app_has_a_row():           # every .app file's id is in APPS
def test_shipped_rows_need_nothing_from_the_player():   # ids of the "Ships" list: needs empty or fetch set
def test_player_rows_say_what_to_copy():       # bean, planet-busters, no909, floppybird, nyancat, pico8: missing() names copy and folder
def test_every_shipped_row_writes_where_it_may(): # Review Focus 5: home is under /home/cpi or {found}; never under /usr
def test_first_settings_keep_the_players_own(tmp_path):   # a settings file already there is not replaced
def test_love_gets_gles(monkeypatch):          # own:love and no909 run with LOVE_GRAPHICS_USE_OPENGLES=1
def test_pico8_starts_again_in_cage_when_kms_fails(monkeypatch):   # first run ends in 1 s with code 1: second run argv[0] == "cage"
```

- [ ] **Step 2: Run them to see them fail.** Run: `bash os/build.sh test /src/tests/test_apps.py`. Expected: FAIL.
- [ ] **Step 3: Fill `APPS` and the settings files.** For each shipped program, find where it keeps its settings and its key names (record in the row's comment); write key settings for the GameShell keypad.
- [ ] **Step 4: Run them to see them pass.** Run: `bash os/build.sh test /src/tests/test_apps.py /src/tests/test_launcher_menu.py`. Expected: pass.
- [ ] **Step 5: Commit**

```bash
git add os/games/gsgames/apps.py os/games/files/usr/share/gameshell/apps os/games/gsgames/play.py os/tests/test_apps.py
git commit -m "feat(games): how each program of Home is started, with keys for the keypad"
```

### Task 7: Sentences, packages, image

**Files:**
- Modify: `os/launcher/files/usr/share/gameshell/langs/00_English.ini`, `os/launcher/build.sh` (Depends: `gs-apps`), `os/versions.env` (raise LAUNCHER, GAMES, APPS), `os/tests/test_image.py`

- [ ] **Step 1: Sentences.** Run `os/tests/sync_words.py` in the tools container; add the sentences built at run time (each row's copy sentence, the fetch question and failures) by hand. Run: `bash os/build.sh test /src/tests/test_launcher_settings.py`. Expected: pass.
- [ ] **Step 2: A test in `test_image.py`** that every `.app` row's program file exists on the card for shipped rows. Run it after `bash os/build.sh packages && bash os/build.sh image`. Expected: pass, with the rest of the image checks.
- [ ] **Step 3: Full suite.** Run: `bash os/build.sh test`. Expected: all pass (no skips: do not build the image at the same time).
- [ ] **Step 4: Commit**

```bash
git add os/launcher os/versions.env os/tests/test_image.py
git commit -m "build: Home's new programs on every card"
```

### Task 8: One round on the GameShell, and the owner's checklist

**Files:**
- Create: `docs/os/stage-4b-checklist.md`, `docs/os/stage-4b-findings.md`, `docs/os/stage-4b-decisions.md`

- [ ] **Step 1: Install** with `bash os/deploy.sh 192.168.10.1`. For the player-added entries, copy from `.superpowers/reference/menu-0.5` onto the GameShell's `/data/games/<folder>` exactly as a player would (Bean, Planet-Busters, No.909, FloppyBird, NyanCat), then delete them again after the round.
- [ ] **Step 2: Each entry, started from Home with the keypad (`press.py -d`):** it draws (screen capture, looked at), sound plays through PipeWire (`pw-top` shows its stream), holding MENU ends it within 4 s, the launcher is back. Each player-added entry before the copy: its sentence. Cave Story and OpenTyrian: the download offer, the download, the game. Record a table in the findings doc; anything that fails gets fixed with a test first, then the round repeats for that entry only.
- [ ] **Step 3: Write the owner's checklist** (what needs eyes, ears and hands: play each shipped game a minute, the keys feel right, PICO-8 if the owner has it) and the decisions doc (every ruling made during the plan).
- [ ] **Step 4: Commit**

```bash
git add docs/os/stage-4b-checklist.md docs/os/stage-4b-findings.md docs/os/stage-4b-decisions.md
git commit -m "docs: what stage 4b part 1 found, decided, and what the owner checks"
```
