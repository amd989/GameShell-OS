# Stage 4b part 3: "Add games here" and Warehouse Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A file dropped into `games/Add games here` lands where it belongs, and Warehouse lets the player browse, install, update, remove and play the online game lists as 0.5 did.

**Architecture:** Sorting is a small program in `gsgames` (`add.py`, command `gs-add`) that a systemd path unit starts as `cpi` when the folder changes; it leaves one-line news in `/run/gs-add/news` that the launcher shows. Warehouse's knowledge (warehouses, lists, installs, updates) is `gsgames/warehouse.py`, without a screen; the launcher gets a downloader of its own (`gslauncher/downloads.py`, threads that outlive pages, unpacking only while no game runs) and a page (`gslauncher/pages/warehouse.py`) with 0.5's look.

**Tech Stack:** Python 3.13 (Debian 13), pygame, urllib, tarfile/zipfile, systemd path units, pytest in the tools container (`bash os/build.sh test [/src/tests/...]`).

**Spec:** `docs/superpowers/specs/2026-12-16-stage-4b-warehouse-design.md` (approved 2026-12-16). 0.5's Warehouse: `docs/os/classic-apps.md` section 3. Project: `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`.

## Global Constraints

- GPL-3; Debian 13 armhf; nothing from the owner's card, no game jam game and no 0.5 picture in the repo.
- The data drive is exFAT at `/data`, mounted for `cpi`; games under `/data/games`; the drop folder is exactly `/data/games/Add games here`.
- Never overwrite or delete a player's file: a replaced file goes to `.Trash` of its folder (`gsgames.scan.trash` style naming, `name (2).ext` on a clash); old PICO-8 becomes `pico-8-<old version>-old`; Warehouse game folders go to `/data/games/Warehouse/.Trash`.
- A file is touched only when its modification time is at least 5 s old (Samba writes in parts).
- Raise `GAMES_VERSION` and `LAUNCHER_VERSION` in `os/versions.env` in the last build task.
- Tests first; signed Conventional Commits, no attribution lines; no em dashes in any text; nothing pushed.
- Launcher text goes through `tr` like all other text; new sentences are English only (other languages fall back).
- 0.5's warehouse: `https://raw.githubusercontent.com/clockworkpi/warehouse/master/index.json`, prefilled keyboard text `github.com/clockworkpi/warehouse`.

## Review Focus

1. A file still being copied over Samba (big PICO-8 zip, several minutes) must not be moved or unpacked half-written: Task 2 `test_a_file_still_arriving_is_left_alone` and Task 3 `test_gs_add_waits_for_files_still_arriving`.
2. Two files with the same name (a ROM dropped again, a game updated): the older one ends in `.Trash`, nothing is lost: Task 2 `test_a_changed_rom_puts_the_old_one_in_the_trash`, Task 5 `test_update_keeps_the_players_files`.
3. A broken or hostile archive (a tar or zip with `..` or absolute paths, a truncated download): nothing outside the target, the old copy intact: Task 2 `test_a_bad_pico8_zip_leaves_pico8_as_it_was`, Task 5 `test_a_bad_archive_installs_nothing`.
4. No network, or GitHub answering a redirect or an error, in the middle of the Warehouse page: a box, no crash: Task 5 `test_lists_follow_redirects`, Task 7 `test_a_list_that_cannot_be_fetched_says_so`.
5. A download that finishes while a game runs: unpacked only when Home is back: Task 6 `test_unpacking_waits_until_no_game_runs`.

---

## Part 1: "Add games here"

### Task 1: What a dropped file is and where it goes

**Files:**
- Create: `os/games/gsgames/add.py`
- Test: `os/tests/test_games_add.py`

**Interfaces:**
- Produces:
  - `DROP = "Add games here"`; `README = "Read me.txt"`; `NOT_SORTED = "Not sorted.txt"`
  - `UNSURE = ("bin", "zip", "7z", "iso", "img", "cue", "m3u", "ccd", "toc", "mdf", "cbn")` (endings of several consoles or of disc sets)
  - `HOMES: dict[str, str]`: ending to folder, the first entry of `gsgames.systems.ENTRIES` that lists it, `UNSURE` left out
  - `@dataclass(frozen=True) class Place: kind: str; to: Path; what: str` with kind in `"rom", "roms-zip", "pico8", "p8", "tic", "love", "no909"`; `what` is the name used in the news ("GBA", "PICO-8 0.2.7")
  - `place(f: Path, data: Path, home: Path) -> Place | str`: a Place, or the sentence for `Not sorted.txt`

- [ ] **Step 1: Write the failing tests**

```python
def test_endings_of_one_console_have_one_home():
    assert add.HOMES["gba"] == "MGBA" and add.HOMES["sfc"] == "SFC9X" and add.HOMES["nes"] == "NESTOPIA"
    assert add.HOMES["md"] == "GGEAR" and add.HOMES["pbp"] == "PCSX"
    assert not set(add.UNSURE) & set(add.HOMES)

@pytest.mark.parametrize("name, kind, to", [
    ("Chrono Trigger.sfc", "rom", "games/SFC9X"), ("pokemon.GBA", "rom", "games/MGBA"),
    ("pico-8_0.2.7_raspi.zip", "pico8", "games/PICO-8/pico-8"), ("jelpi.p8.png", "p8", "home/.lexaloffle/pico-8/carts"),
    ("jelpi.p8", "p8", "home/.lexaloffle/pico-8/carts"), ("cat.tic", "tic", "games/TIC-80"),
    ("Robo.love", "love", "games/Love2D"), ("no-909.love", "no909", "games/No.909")])
def test_files_are_known_by_their_names(tmp_path, name, kind, to): ...   # place() returns Place(kind, tmp_path / to, ...)

def test_a_zip_of_roms_of_one_console_goes_to_its_folder(tmp_path): ...  # zip with a.gba, b.gb -> Place("roms-zip", games/MGBA)

@pytest.mark.parametrize("name", ["game.bin", "disc.iso", "set.7z", "readme.pdf", "mame.zip"])
def test_unsure_and_unknown_files_get_a_reason(tmp_path, name): ...      # place() returns a str naming the file;
    # for game.bin it names MGBA, PicoDrive and PCSX; mame.zip (a zip of .rom files) says it is not sorted

def test_the_drop_folders_own_files_are_ours(): ...                       # add.ours(README) and add.ours(NOT_SORTED) are True; add.ours("x.gba") is False
```

- [ ] **Step 2: Run them**: `bash os/build.sh test /src/tests/test_games_add.py`. Expected: FAIL, `ModuleNotFoundError: gsgames.add`.
- [ ] **Step 3: Implement** `HOMES`, `Place`, `ours(name: str) -> bool` and `place()` in `os/games/gsgames/add.py`. A PICO-8 zip is `pico-8_<version>_raspi.zip` (any case) holding `pico-8/pico8_dyn`; its `what` is `"PICO-8 <version>"`. A zip of ROMs: every member's ending maps to the same folder in `HOMES`. `.p8.png` is checked before `.png`.
- [ ] **Step 4: Run them**: same command. Expected: all PASS.
- [ ] **Step 5: Commit**: `feat(games): know where a dropped file belongs`.

### Task 2: Sorting the folder

**Files:**
- Modify: `os/games/gsgames/add.py`
- Test: `os/tests/test_games_add.py`

**Interfaces:**
- Consumes: Task 1's `place`, `Place`, `ours`.
- Produces:
  - `prepare(drop: Path) -> None`: makes the folder; writes `Read me.txt` (CRLF, text below) when missing or different
  - `steady(f: Path, now: float) -> bool`: `now - mtime >= 5`
  - `sort(drop: Path, data: Path, home: Path, now: float) -> tuple[list[str], int]`: (news sentences, files still arriving)

Read me text (exact, CRLF):
```
Put games here and the GameShell puts them where they belong:
- PICO-8: the zip for Raspberry Pi (pico-8_..._raspi.zip). The old PICO-8 is kept next to it.
- ROMs: .gba .gb .gbc .nes .sfc .md .gg .gen .smd .32x .col .lnx .n64 .z64 .v64 .pbp and the other endings of
  Retro Games, alone or in a zip of one console.
- PICO-8 carts (.p8 .p8.png), TIC-80 carts (.tic), LOVE games (.love).
A file leaves this folder once it is sorted. A file that replaces another moves the old one into .Trash of that folder.
Files the GameShell cannot place stay here, with the reason in "Not sorted.txt".
```

- [ ] **Step 1: Write the failing tests**

```python
def test_prepare_makes_the_folder_and_its_read_me(tmp_path): ...          # README exists, contains "pico-8_..._raspi.zip", b"\r\n"
def test_a_rom_moves_to_its_folder(tmp_path): ...                         # news == ["1 game added to SFC9X"], drop empty but README
def test_several_roms_make_one_sentence(tmp_path): ...                    # 3 .gba -> ["3 games added to MGBA"]
def test_a_file_still_arriving_is_left_alone(tmp_path): ...               # mtime = now - 1 -> stays; result count 1
def test_the_same_rom_again_is_just_removed(tmp_path): ...                # same bytes at the target -> drop copy gone, no .Trash
def test_a_changed_rom_puts_the_old_one_in_the_trash(tmp_path): ...       # old bytes in games/MGBA/.Trash/x.gba
def test_pico8_is_replaced_and_the_old_one_kept(tmp_path): ...            # old folder with readme_pico-8.txt "PICO-8 v0.2.4c" -> games/PICO-8/pico-8-0.2.4c-old; new pico-8/pico8_dyn; news ["PICO-8 0.2.7 added"]
def test_an_old_pico8_without_a_version_is_kept_as_pico_8_old(tmp_path): ...
def test_a_bad_pico8_zip_leaves_pico8_as_it_was(tmp_path): ...           # member "../x" -> old pico-8 untouched, zip stays, reason in NOT_SORTED
def test_a_zip_of_roms_is_unpacked_and_removed(tmp_path): ...
def test_carts_go_to_their_places(tmp_path): ...                          # .p8.png into home/.lexaloffle/pico-8/carts, .tic into games/TIC-80
def test_what_cannot_be_placed_stays_with_its_reason(tmp_path): ...       # game.bin stays; NOT_SORTED lists "game.bin: ..."; sorted again: listed once
def test_not_sorted_is_removed_when_nothing_is_left(tmp_path): ...
```

- [ ] **Step 2: Run them**. Expected: FAIL (`prepare` not defined).
- [ ] **Step 3: Implement** `prepare`, `steady`, `sort` and `_trash(f: Path) -> Path` in `add.py`. Moves are `os.replace` within `/data`; to the home folder (another drive) `shutil.move`. A zip is unpacked into a new `.<name>.new` folder beside the target (refusing `..` and absolute members, as `fetch._unpack` does) and renamed into place only when whole. The old PICO-8's version is read from the first `v<version>` in `pico-8/readme_pico-8.txt` or `pico-8/pico-8.txt`; without one it is `pico-8-old`. `NOT_SORTED` is rewritten on every run from the files that stay, and removed when none do.
- [ ] **Step 4: Run them**. Expected: all PASS.
- [ ] **Step 5: Commit**: `feat(games): sort what is dropped into Add games here`.

### Task 3: gs-add runs by itself

**Files:**
- Create: `os/games/files/usr/bin/gs-add`, `os/games/files/usr/lib/systemd/system/gs-add.path`, `os/games/files/usr/lib/systemd/system/gs-add.service`
- Modify: `os/games/gsgames/add.py` (`main`), `os/games/postinst` (enable), `os/tests/test_games_package.py`
- Test: `os/tests/test_games_add.py`, `os/tests/test_games_package.py`

**Interfaces:**
- Consumes: `prepare`, `sort`.
- Produces: `NEWS = Path("/run/gs-add/news")` (one sentence a line, appended); `main(argv, data=Path("/data"), home=Path.home(), news=NEWS, sleep=time.sleep, clock=time.time) -> int`

- [ ] **Step 1: Write the failing tests**

```python
def test_gs_add_writes_the_news(tmp_path): ...                  # main([]) with a .gba dropped long ago -> news file "1 game added to MGBA\n"
def test_gs_add_waits_for_files_still_arriving(tmp_path): ...   # a fake clock: first pass leaves one, sleep(5) is called, second pass sorts it
def test_gs_add_gives_up_after_ten_minutes(tmp_path): ...       # a file whose mtime keeps moving: returns 0 after 600 s of fake time
def test_gs_add_without_the_games_part_does_nothing(tmp_path): ...   # data/games missing -> 0, nothing made
# test_games_package.py
def test_gs_add_watches_the_drop_folder(): ...                  # gs-add.path: PathChanged=/data/games/Add games here and DirectoryNotEmpty= the same (escaped as systemd wants), WantedBy=multi-user.target
def test_gs_add_runs_as_cpi_after_the_card(): ...               # gs-add.service: User=cpi, After=gs-card.service, RuntimeDirectory=gs-add, RuntimeDirectoryPreserve=yes, ExecStart=/usr/bin/gs-add
def test_the_games_package_turns_gs_add_on(): ...               # postinst enables gs-add.path and gs-add.service
```

- [ ] **Step 2: Run them**. Expected: FAIL.
- [ ] **Step 3: Implement** `main` (prepare, then sort; while files are still arriving, sleep 5 s and sort again, at most 10 minutes; append news), the `gs-add` script (`python3 -c` style like `gs-play`), both units (the service also runs once at boot, so a file copied with the card in a PC is sorted), and `systemctl enable gs-add.path gs-add.service` in postinst beside gs-warm.
- [ ] **Step 4: Run them**. Expected: PASS.
- [ ] **Step 5: Commit**: `feat(games): gs-add sorts the drop folder when it changes`.

### Task 4: The GameShell tells where to drop

**Files:**
- Modify: `os/games/gsgames/apps.py` (field `drop`), `os/games/gsgames/add.py` (`hint`), `os/launcher/gslauncher/main.py` (missing entry), `os/launcher/gslauncher/app.py` (news), `os/launcher/gslauncher/pages/tinycloud.py` (games line)
- Test: `os/tests/test_games_add.py`, `os/tests/test_launcher_apps.py`, `os/tests/test_launcher_tinycloud.py`, picture `tinycloud-on`

**Interfaces:**
- Consumes: `add.DROP`, `add.NEWS`.
- Produces:
  - `App.drop: str = ""`: the file to drop, `"pico-8_..._raspi.zip"` for pico8 and `"no-909.love"` for no909
  - `add.hint(name: str, drop: str, cloud: dict | None) -> str`
  - `App.news: Path` (launcher), read every `run_once`, shown with `say(text, seconds=4)`, then deleted

Hint texts (exact):
- TinyCloud on with an address: `"%s is not here yet. Drop %s into \\\\%s\\games\\Add games here"` (name, drop, address)
- Otherwise: `"%s is not here yet. Turn on TinyCloud and drop %s into games\\Add games here, or put the card in a PC and drop it there."`

- [ ] **Step 1: Write the failing tests**

```python
def test_the_hint_names_the_address_when_tinycloud_is_on(): ...      # hint("PICO-8", "pico-8_..._raspi.zip", {"on": True, "address": "192.168.1.117"})
def test_the_hint_says_how_when_tinycloud_is_off(): ...              # {"on": False, ...} and None
# test_launcher_apps.py
def test_pico8_without_its_files_says_where_to_drop_them(tmp_path): ...   # helper answers tinycloud {"on": True, "address": "10.0.0.2", ...}; app.message has "\\\\10.0.0.2\\games\\Add games here"
def test_an_entry_without_a_drop_keeps_its_copy_sentence(tmp_path): ...   # planet-busters: COPY sentence as before
def test_news_of_gs_add_is_shown_once(tmp_path): ...                      # news file with "PICO-8 0.2.7 added" -> message; file gone; next run_once no message
# test_launcher_tinycloud.py
def test_the_games_line_leads_to_add_games_here(tmp_path): ...            # picture("tinycloud-on", app): "\\\\<ip>\\games\\Add games here" at (15, 97), width 230
```

- [ ] **Step 2: Run them**. Expected: FAIL.
- [ ] **Step 3: Implement.** In `main.py`, when `lacking and row.drop`, ask the helper `"tinycloud"` and `say(add.hint(row.name, row.drop, answer))`; a refused answer counts as off. The TinyCloud games line is the share with `\Add games here` after it. Approve the new picture after looking at it (`touch os/out/pictures/.new`, run, look, copy into `os/tests/pictures`).
- [ ] **Step 4: Run** `bash os/build.sh test`. Expected: all PASS (the old `tinycloud-on` picture is replaced by the approved new one).
- [ ] **Step 5: Commit**: `feat(launcher): say where to drop missing files, and what was added`.

---

## Part 2: Warehouse

### Task 5: Warehouses, lists and installs (no screen)

**Files:**
- Create: `os/games/gsgames/warehouse.py`, `os/games/files/usr/share/gameshell/warehouse-known.json` (`{}` for now)
- Test: `os/tests/test_games_warehouse.py` (a local HTTP server as in `test_fetch.py`, with a 307 answer for a doubled slash)

**Interfaces:**
- Produces:
  - `DEFAULT = Item("github.com/clockworkpi/warehouse", "https://raw.githubusercontent.com/clockworkpi/warehouse/master/index.json", "source")`
  - `@dataclass(frozen=True) class Item: title: str; file: str; type: str; shots: str = ""` (types `source`, `dir`, `launcher`, `pico8`, `tic80`)
  - `class Store(data: Path, home: Path)` with:
    - `houses() -> list[Item]`: DEFAULT, then `~/.config/gameshell/warehouses.json` in order
    - `add_house(text: str) -> str`: "" when added, else `"Warehouse existed!"` or `"Warehouse url error!"` (0.5's rules, classic-apps.md 3.4)
    - `remove_house(item: Item) -> None` (DEFAULT is never removed)
    - `cached(url: str) -> Path`: `/data/games/Warehouse/.lists/<path after raw.githubusercontent.com, unquoted>`
    - `read(item: Item) -> list[Item] | None`: the cached list, None when not cached; raises `ValueError` on a broken one
    - `forget(item: Item) -> None`: Y Update at the top level: the house's cached lists go
    - `folder(item: Item) -> Path`: `/data/games/Warehouse/<title>`; `installed(item) -> bool`: that folder (launcher) or the cart (pico8, tic80) exists
    - `install(item: Item, archive: Path, headers: dict) -> None`: unpack into `.<title>.new`, carry over files of an old folder the archive lacks, old folder to `.Trash`, rename; records `{"etag", "size"}` in `.lists/installed.json`; deletes the archive; carts are copied as 0.5 did
    - `remove(item: Item) -> None`: folder to `/data/games/Warehouse/.Trash`, record dropped
    - `changed(item: Item, headers: dict) -> bool`: recorded etag or size differs
    - `known(item: Item) -> str`: the reason from `warehouse-known.json`, "" when it runs
  - `get(url: str, to: Path, progress, stop) -> dict`: downloads (redirects followed), returns `{"etag": ..., "size": ...}`; raises `fetch.Failed(NO_NET)` on errors; `head(url) -> dict` the same without a body

- [ ] **Step 1: Write the failing tests**

```python
def test_the_first_warehouse_is_clockworkpis(tmp_path): ...
def test_a_warehouse_is_added_by_its_github_address(tmp_path): ...       # "https://github.com/a/b.git/" -> file .../a/b/master/index.json
def test_a_wrong_or_known_address_is_refused(tmp_path): ...              # "gitlab.com/a/b" -> url error; DEFAULT text -> existed
def test_lists_follow_redirects(tmp_path, served): ...                   # server answers 307 to the single-slash path; JSON arrives
def test_a_list_is_read_from_its_cache(tmp_path): ...
def test_update_forgets_the_lists_of_a_house(tmp_path): ...
def test_installed_means_the_folder_is_there(tmp_path): ...              # cached archive alone: not installed
def test_a_game_is_installed_from_its_archive(tmp_path): ...             # tar.gz with "Robo/Robo.love", "Robo/Robo.sh" -> folder, record, archive gone
def test_a_bad_archive_installs_nothing(tmp_path): ...                   # member "../evil" -> ValueError, no folder, old folder kept
def test_update_keeps_the_players_files(tmp_path): ...                   # old folder has save.dat -> new folder has it; old in .Trash
def test_remove_puts_the_game_in_the_trash(tmp_path): ...
def test_a_changed_archive_is_seen(tmp_path): ...                        # etag differs -> changed True; same -> False
def test_pico8_and_tic80_carts_go_where_0_5_put_them(tmp_path): ...
def test_known_games_say_why_they_do_not_run(tmp_path): ...              # a known.json with {"Robo": "Needs Python 2"}
```

- [ ] **Step 2: Run them**. Expected: FAIL.
- [ ] **Step 3: Implement** `warehouse.py`. Tar members are checked like zip members (no `..`, no absolute, no links out); use `tarfile` with `filter="data"`.
- [ ] **Step 4: Run them**. Expected: PASS.
- [ ] **Step 5: Commit**: `feat(games): warehouses, their lists and their games`.

### Task 6: Downloads that outlive the page

**Files:**
- Create: `os/launcher/gslauncher/downloads.py`
- Modify: `os/launcher/gslauncher/app.py` (own one `Downloads`, call `settle()` in `run_once`), `os/launcher/gslauncher/bars.py` (download symbol), skin icon `sys.py/gameshell/titlebar_icons/download.png` (drawn new, 18x18, 2 frames)
- Test: `os/tests/test_launcher_downloads.py`

**Interfaces:**
- Consumes: `warehouse.get`, `Store.install`.
- Produces:
  - `class Downloads(get=warehouse.get)` with `start(key: str, url: str, to: Path, done: Callable[[Path, dict], None])`, `percent(key) -> int | None`, `waiting(key) -> bool`, `busy -> bool`, `failed(key) -> str`, `cancel(key)`, `settle()` (runs the `done` of finished downloads in a thread; called only by `App.run_once`, so never while a game runs)
  - `Status.downloading: bool`; the title bar draws `download.png` left of the Bluetooth symbol while true

- [ ] **Step 1: Write the failing tests**

```python
def test_a_download_reports_its_percent(tmp_path): ...       # fake get calling progress(50, 100) -> percent 50
def test_unpacking_waits_until_no_game_runs(tmp_path): ...   # finished during app.play(...): done not called; after play, next run_once calls it
def test_a_failed_download_says_why(tmp_path): ...
def test_the_title_bar_shows_a_download(tmp_path): ...       # picture("title-downloading", app)
```

- [ ] **Step 2: Run**. Expected: FAIL. **Step 3: Implement.** **Step 4: Run**, PASS. **Step 5: Commit**: `feat(launcher): downloads that go on while the player plays`.

### Task 7: The Warehouse page

**Files:**
- Create: `os/launcher/gslauncher/pages/warehouse.py`, `os/launcher/files/usr/share/gameshell/menu/22_Warehouse.page` (text `warehouse`), Home icon `Menu/GameShell/Warehouse.png` and row icons `ware`, `app`, `appdling`, `add` (drawn new in the style of part 1's icons)
- Modify: `os/games/gsgames/play.py` (`run_love(love: Path, name: str) -> Outcome`, `run_cart(kind: str, cart: Path, data: Path) -> Outcome`)
- Test: `os/tests/test_launcher_warehouse.py`, `os/tests/test_games_play.py`; pictures `warehouse-top`, `warehouse-games`, `warehouse-loading`, `warehouse-remove`, `wide-warehouse`

**Interfaces:**
- Consumes: `Store`, `Item`, `Downloads`, `App.keyboard`, `App.ask`, `App.play`.
- Produces: `open(app)`; `class Warehouse(ListPage)` with a stack of levels.

Keys and footers (0.5, with the design's fixes):

| Where | Footer | A | B | Y | X |
| --- | --- | --- | --- | --- | --- |
| Top | Nav, Y Update, X Remove, B Back, A Select | open / "Add new warehouse..." keyboard | Home | forget lists, box "Done" | "Remove <title>?" (not on row 0) |
| Folder level | Nav, B Back, A Select | open folder or game | up a level | nothing | nothing |
| Games | Nav, Y Preview, X Remove, B Back, A Select | not installed: download; installed: play; "New": "Update?"; known: the reason | up | preview (when `shots`) | "Remove <title>?" when installed |

- [ ] **Step 1: Write the failing tests**

```python
def test_home_has_warehouse_after_indie_games(): ...           # menu.read order: ... "Indie Games", "Warehouse", "RetroArch" ...
def test_the_top_level_lists_houses_and_add(tmp_path): ...     # rows: DEFAULT title, added, "Add new warehouse..."
def test_opening_an_uncached_house_shows_loading(tmp_path): ...
def test_a_list_that_cannot_be_fetched_says_so(tmp_path): ...  # "Fetch house failed"
def test_a_game_row_is_grey_until_installed_and_shows_percent(tmp_path): ...
def test_a_changing_level_starts_at_the_top(tmp_path): ...     # bugs 19/20: at == 0 after B and after A
def test_remove_asks_with_the_games_name(tmp_path): ...        # "Remove Robo?"
def test_add_warehouse_opens_the_keyboard_prefilled(tmp_path): ...
def test_a_known_game_says_why_instead_of_starting(tmp_path): ...
def test_a_love_game_runs_through_love(tmp_path): ...          # play.run_love -> own_command("love", ...)
# test_games_play.py
def test_a_pico8_cart_runs_in_pico8(tmp_path): ...             # argv [.../pico8_dyn, "-run", cart]; without PICO-8: the Task 4 hint
def test_a_tic80_cart_runs_in_tic80(tmp_path): ...
def test_warehouse_pictures(tmp_path): ...                     # the five pictures
```

- [ ] **Step 2: Run**. Expected: FAIL. **Step 3: Implement** the page (rows as 0.5's `GameStoreListItem`: icon at x=4, label at 27, percent right; list wide on a TV), the Loading and Preview pages (0.5's "Loading" text and picture centred), and the two `play` functions. **Step 4: Run** the full suite; approve the new pictures after looking at them. **Step 5: Commit**: `feat(launcher): Warehouse`.

### Task 7b: PICO-8 answers the keypad's A and B

The owner's wish (2026-12-16, relayed from a side chat): PICO-8 listens only to Z and X out of the box, and the keypad's A and B type J and K, so A and B do nothing in a fresh PICO-8. The owner's 0.5 `config.txt` had `button_keys 0 0 0 0 13 14 0 0 0 0 0 0 0` (SDL scancodes: J = 13 for O, K = 14 for X); set by hand on the owner's GameShell, it works. PICO-8 rewrites `config.txt` when it ends, so the line is set before every start.

**Files:**
- Modify: `os/games/gsgames/apps.py` (`pico8_keys`), `os/games/gsgames/play.py` (call it before PICO-8 starts, from `run_app` and `run_cart`)
- Test: `os/tests/test_apps.py`

**Interfaces:**
- Produces: `KEYS = "button_keys 0 0 0 0 13 14 0 0 0 0 0 0 0"`; `pico8_keys(home: Path) -> None`: in `home/.lexaloffle/pico-8/config.txt`, writes `KEYS` when the `button_keys` line is missing or all zeros (making the file when there is none); a line with any non-zero number is the player's and stays; every other line stays as it was.

- [ ] **Step 1: Write the failing tests**

```python
def test_pico8_gets_the_keypads_a_and_b(tmp_path): ...             # no config.txt -> file with KEYS
def test_pico8_keys_replace_only_all_zeros(tmp_path): ...           # "button_keys 0 0 0 0 0 0 0 0 0 0 0 0 0" -> KEYS; other lines kept in order
def test_pico8_keeps_the_players_own_keys(tmp_path): ...            # "button_keys 0 0 0 0 29 27 0 0 0 0 0 0 0" -> unchanged
def test_pico8_keys_are_set_before_it_starts(tmp_path): ...         # run_app(APPS["pico8"]) with a fake pico8_dyn that prints config.txt -> it shows KEYS
```

- [ ] **Step 2: Run** `bash os/build.sh test /src/tests/test_apps.py`. Expected: FAIL. **Step 3: Implement.** **Step 4: Run**, PASS. **Step 5: Commit**: `fix(games): PICO-8 answers the keypad's A and B`.
- [ ] **Device check (in Task 8):** with the owner's hand-set line left as it is (it is non-zero, so it stays); and once with the line set to zeros (from `config.txt.before-keys` kept by the side chat), A and B work after a start.

### Task 8: Build, the owner's GameShell, and the record

**Files:**
- Modify: `os/versions.env` (`GAMES_VERSION=0.2.15`, `LAUNCHER_VERSION=0.3.18`), `os/games/files/usr/share/gameshell/warehouse-known.json`
- Create: `docs/os/stage-4b-warehouse-findings.md`, `docs/os/stage-4b-warehouse-decisions.md`

- [ ] **Step 1:** `bash os/build.sh test` (Expected: all pass), `bash os/build.sh packages`, `bash os/deploy.sh 192.168.10.1`. Tell the owner before running anything on the GameShell.
- [ ] **Step 2: Drops, on the device:** a `.gba` and a `.sfc` copied over Samba (from this PC with TinyCloud on), the owner's `pico-8_0.2.7_raspi.zip` (the owner's PICO-8 is already 0.2.7: drop it to see "same" handling, keep `pico-8-0.2.4c-old` untouched), a `.bin` (stays, reason written). Check news on screen, `Not sorted.txt`, and that a 300 MB file copied slowly is not touched early.
- [ ] **Step 3: Warehouse, on the device:** install and start every one of the 18 games of today's warehouse, hold MENU to end each, note which do not run and why; write them into `warehouse-known.json`; test Remove, Update (after editing a record's etag), add `github.com/clockworkpi/warehouse` (refused) and a wrong address.
- [ ] **Step 4:** Rebuild and deploy with the known list; write the findings and decisions docs (rulings with their cost); commit `build: gs-games 0.2.15, launcher 0.3.18` and `docs: what was found with Warehouse and Add games here`.
