# Stage 6 part 1: the Extras page, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Settings gets an Extras page where each of D.E.O.T. V2's seven extras is added and removed with the buttons,
and a D.E.O.T. `games` folder copied over as it is shows all its games.

**Architecture:** One table, `gsgames/extras.py`, says what each extra is. Each extra is a Debian package
`gs-extra-<id>` that carries a marker file; the marker is what "added" means to the menu. `gs-update` gets three commands
(size, add, remove) that also check the room and remember which Debian packages came with an extra; the helper lets
through only the table's ids. Nothing named `gs-extra-*` is ever copied onto the image.

**Tech Stack:** Python 3 (pytest in the tools container), Debian packaging, apt, bash, cross-building for armhf,
RetroArch cores, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-22-stage-6-extras-design.md` (approved 2026-12-22, without FinalBurn Neo).

## Global Constraints

- The extras, in this order, with these ids and labels: `scummvm` "ScummVM"; `id` "Heretic, Hexen, Strife"; `wswan`
  "WonderSwan"; `vb` "Virtual Boy (slow)"; `pcsx-rearmed` "PlayStation (RetroArch)"; `drastic` "Nintendo DS";
  `lowres-nx` "LowRes NX". No FinalBurn Neo (owner, 2026-12-22).
- No extra on the card image, and none installed by an update nobody asked for.
- Removing never touches games or saves, nor a package that anything else needs.
- A menu entry never does nothing: it starts, or says what is missing.
- A card where nothing was added looks and works as build 5 does, apart from the new row in Settings.
- Debian 13 armhf; downloads only from Debian and packages.alejandro.md; our builds pinned by commit, with license.
- Versions: `GAMES_VERSION=0.3.0`, `LAUNCHER_VERSION=0.4.0`, `BASE_VERSION=0.4.0`, new `EXTRAS_VERSION=0.1.0`.
- DraStic: never shipped, linked or searched for. Never commit games, BIOS files or `.superpowers/`.
- Tests first, conventional commits, signed. No em dashes anywhere. No push without the owner's word.

## Review Focus

1. The power goes, or the download breaks, in the middle of adding: adding again works, and removing still finds what
   came along. Task 6 `test_what_came_with_it_is_known_even_when_adding_broke`.
2. A library came with ScummVM and a later update makes the system need it: removing ScummVM leaves it. Task 6
   `test_what_something_else_needs_by_now_stays`.
3. The same game name in `MGBA` and in `GBA`: two rows, two saves, two favourites, and deleting one leaves the other.
   Task 2 `test_the_same_name_in_two_folders_is_two_games`.
4. A folder in `games/SCUMMVM` that ScummVM does not know must not slow every start by being searched again, and one
   that the player has changed since is searched again. Task 4 `test_a_folder_it_does_not_know_is_searched_once`.
5. The marker is there but the program is not (a damaged installation): a sentence that names Settings, Extras.
   Task 3 `test_a_missing_program_names_the_extras_page`.

## Files

| File | What it is for |
| --- | --- |
| `os/games/gsgames/extras.py` (new) | the table, and what is added |
| `os/games/gsgames/extra_start.py` (new) | how id, Drastic+ and ScummVM start |
| `os/extras/build.sh` (new) | makes the five small packages from the table |
| `os/extras/check.sh` (new) | adds and removes every extra on a copy of the real image |
| `os/emulators/extras.tsv` (new) | the pinned sources of the two extras we build |
| `os/emulators/recipes/pcsx-rearmed.sh`, `lowres-nx.sh` (new) | how they are built |
| `os/games/gsgames/systems.py`, `scan.py`, `saves.py`, `play.py`, `add.py` | more folders for an entry; the new kinds of start |
| `os/base/gsbase/update.py`, `os/launcher/gshelper/updates.py` | size, add, remove |
| `os/launcher/gslauncher/pages/extras.py` (new), `settings.py`, `retro.py`, `games.py`, `../menu.py`, `../main.py` | the page and the entries |

---

### Task 1: The table and the small packages

**Files:**
- Create: `os/games/gsgames/extras.py`, `os/extras/build.sh`, `os/tests/test_extras.py`
- Modify: `os/build.sh` (target `packages` also runs `sh /src/extras/build.sh`), `os/versions.env` (all four versions of the constraints), `os/release/plan.py`, `.github/workflows/build.yml`
- Test: `os/tests/test_extras.py`, `os/tests/test_release.py`, `os/tests/test_image.py`

**Interfaces:**
- Consumes: `systems.Entry`, `apps.App`.
- Produces, in `gsgames/extras.py`:
  - `MARKS = Path("/usr/share/gameshell/extras")`
  - `Extra(id: str, label: str, depends: tuple = (), entries: tuple[Entry, ...] = (), app: App | None = None, folders: tuple = (), drops: Mapping (empty), note: str = "", built: bool = False)`, frozen; property `package` = `"gs-extra-" + id`
  - `EXTRAS: tuple[Extra, ...]`, `BY_ID: dict[str, Extra]`
  - `added(marks: Path = MARKS) -> tuple[Extra, ...]`: those whose marker file `marks/<id>` is there, in table order
- The table:

  | id | depends | entry: name, folder, types, run | folders | drops | note |
  | --- | --- | --- | --- | --- | --- |
  | scummvm | scummvm | `SCUMMVM`, `SCUMMVM`, none, `app` | SCUMMVM | | |
  | id | chocolate-doom | `id`, `id`, wad, `extra:id`, hides `voices.wad` | id | | |
  | wswan | libretro-beetle-wswan | `Wswan`, `WSWAN`, ws wsc zip 7z, `core:mednafen_wswan` | WSWAN | ws, wsc | |
  | vb | libretro-beetle-vb | `Virtual Boy`, `VB`, vb vboy zip 7z, `core:mednafen_vb` | VB | vb, vboy | |
  | pcsx-rearmed | (built) | `PCSX`, `PCSX`, bin cue img mdf pbp toc cbn m3u chd, `core:pcsx_rearmed` | PCSX | chd | |
  | drastic | | `Drastic+`, `NDS`, nds zip 7z, `extra:drastic` | NDS | nds | not tested |
  | lowres-nx | (built) | none: its package brings the entry of Home | LowResNX | nx | |

  (`ccd` is not in the PCSX row: the core does not know it. Pcsx+ still plays those.) `drops` maps an ending to the
  folder. The row `scummvm` has an `app` whose command Task 4 fills in; here it is `App("scummvm", "ScummVM", ("scummvm",), home="{home}")`.

- [ ] **Step 1: Failing tests** in `test_extras.py`:

```python
def test_the_table():
    assert [(x.id, x.label) for x in extras.EXTRAS] == [("scummvm", "ScummVM"), ("id", "Heretic, Hexen, Strife"), ("wswan", "WonderSwan"),
        ("vb", "Virtual Boy (slow)"), ("pcsx-rearmed", "PlayStation (RetroArch)"), ("drastic", "Nintendo DS"), ("lowres-nx", "LowRes NX")]
    ours = {e.name.casefold() for e in ENTRIES}
    assert not ours & {e.name.casefold() for x in extras.EXTRAS for e in x.entries}

def test_added_means_the_marker_is_there(tmp_path):
    assert extras.added(tmp_path) == ()
    (tmp_path / "vb").touch(), (tmp_path / "id").touch(), (tmp_path / "unknown").touch()
    assert [x.id for x in extras.added(tmp_path)] == ["id", "vb"]
    assert extras.added(tmp_path / "nowhere") == ()

def test_the_small_packages(tmp_path):      # runs os/extras/build.sh with GS_OUT=tmp_path
    # five packages, gs-extra-<id>_<EXTRAS_VERSION>_all.deb, none for a built row; each holds
    # /usr/share/gameshell/extras/<id> and depends on gs-games and the row's depends, and on nothing else
```

  In `test_release.py`: `test_every_emulator_app_and_package_is_a_part` also expects `gs-extras` and the names of
  `extras.tsv`; `test_a_new_extras_version_rebuilds_them` (only `gs-extras` changes); `test_the_manifest_names_each_parts_files`
  also expects all `gs-extra-*_all.deb` under `gs-extras`; `test_the_extras_are_published`: the workflow's artifact list
  has `os/out/packages/gs-extra-${{ matrix.name }}_*.deb`, and its `fresh/` line has `os/out/packages/gs-extra-*_all.deb`.
  In `test_image.py`: `test_no_extra_is_on_the_card(root)`: `/var/lib/dpkg/status` has no `Package: gs-extra-`, and
  `/usr/share/gameshell` has no `extras`.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_extras.py /src/tests/test_release.py`. Expected: FAIL, no module `gsgames.extras`.
- [ ] **Step 3:** Write the table. `extras/build.sh` gets the rows from the table itself (`python3 -c` printing `id`, label and depends of rows that are not `built`), in the manner of `apps/build.sh`; `GS_OUT` defaults to `/out/packages`.
- [ ] **Step 4:** `plan.py`: the table list becomes `("sources.tsv", "apps.tsv", "extras.tsv")` (a missing file is an empty one), the assets pattern `gs-(emu|app|extra)-`, and `PACKAGES["gs-extras"] = "EXTRAS_VERSION"`, whose files are `gs-extra-*_all.deb`. The two we build are `_armhf`, so the patterns do not meet. Change the workflow as tested.
- [ ] **Step 5:** Same command as Step 2, then `bash os/build.sh packages`. Expected: PASS; five `gs-extra-*_all.deb` in `os/out/packages`.
- [ ] **Step 6: Commit** `feat(extras): the table of extras and their packages`.

### Task 2: D.E.O.T.'s game folders

**Files:**
- Modify: `os/games/gsgames/systems.py`, `scan.py`, `saves.py`, `os/launcher/gslauncher/pages/games.py`
- Test: `os/tests/test_games_scan.py`, `test_games_saves.py`, `test_launcher_retro.py`

**Interfaces:**
- Produces: `Entry.also: tuple = ()`. MGBA and GPSP: `("GBA", "GB", "GBC", "GPSP")`; gpSP+: `("GBA", "GPSP")`; PicoDrive+: `("MegaDrive",)`.
- A name below an entry may begin with `:<folder>`, one of its `also`: `:GBA/RPG/a.gba` is `games/GBA/RPG/a.gba`. A colon cannot be in a file name on exFAT, so it never meets a real folder. Favourites keep this name as it is.
- `systems.locate(e, games: Path, name: str = "") -> Path`: where that name is; `ValueError` for `..`, a leading `/`, or a `:` folder that is not in `e.also`.
- `systems.belongs(e, game: Path, games: Path) -> tuple[str, Path]`: (top folder, path below it to the game's folder), both resolved as `save_dir` does today; `(e.folder, Path())` for a game from elsewhere.
- `scan.listing` puts `":" + folder` first for each `also` folder that is there, only when `sub` is empty. `scan.trash` uses the `.Trash` of the game's own top folder. `saves.save_dir` gives `saves/<top folder>/<below>`.

- [ ] **Step 1: Failing tests:**

```python
def test_the_other_folders_are_listed_first(tmp_path):
    for f in ("MGBA/a.gba", "MGBA/RPG/b.gba", "GBA/c.gba", "GB/d.gb"): make(tmp_path / f)
    assert listing(entry("MGBA"), tmp_path) == ([":GBA", ":GB", "RPG"], ["a.gba"])
    assert listing(entry("MGBA"), tmp_path, ":GBA") == ([], ["c.gba"]) and count(entry("MGBA"), tmp_path) == 4

def test_without_them_nothing_changes(tmp_path):
    make(tmp_path / "MGBA/a.gba")
    assert listing(entry("MGBA"), tmp_path) == ([], ["a.gba"])

@pytest.mark.parametrize("sub", [":SFC9X", ":..", ":GBA/../..", ":/etc"])
def test_no_way_out_through_them(tmp_path, sub):
    with pytest.raises(ValueError): listing(entry("MGBA"), tmp_path, sub)

def test_the_same_name_in_two_folders_is_two_games(...):   # test_launcher_retro.py, page open on MGBA
    # MGBA/a.gba and GBA/a.gba: saves/MGBA and saves/GBA; a favourite of one leaves the other in its list;
    # deleting :GBA/a.gba moves it to GBA/.Trash and MGBA/a.gba stays
```

  Also: `test_saves_follow_the_other_folders` (`GBA/RPG/a.gba` gives `saves/GBA/RPG`, also through a link to the games
  folder, as `test_0_5s_own_path_leads_to_the_same_place` does); `test_deots_save_beside_the_game_is_brought_over`
  (`GBA/a.srm`); `test_the_row_is_called_as_the_folder` (label and page title are `GBA`, without the colon).
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_games_scan.py /src/tests/test_games_saves.py /src/tests/test_launcher_retro.py`. Expected: FAIL.
- [ ] **Step 3:** Write it. Every `self.folder / name` in `pages/games.py` becomes `systems.locate(self.entry, self.app.data / "games", name)`.
- [ ] **Step 4:** Same command. Expected: PASS, with every earlier test of these files unchanged.
- [ ] **Step 5: Commit** `feat(games): D.E.O.T.'s game folders are found`.

### Task 3: The new entries in Retro Games, and id and Drastic+

**Files:**
- Create: `os/games/gsgames/extra_start.py`; settings files in `os/games/files/usr/share/gameshell/apps/id/.local/share/chocolate-doom/`; seven icons in the default skin
- Modify: `os/games/gsgames/play.py`, `standalone.py` (`Start.fallback`), `add.py`, `os/launcher/gslauncher/menu.py`, `pages/retro.py`
- Test: `os/tests/test_extras.py`, `test_games_play.py`, `test_games_add.py`, `test_launcher_menu.py`

**Interfaces:**
- Consumes: `extras.added`, `standalone.Start`, `standalone.CannotStart`.
- Produces:
  - `extra_start.start(name: str, game: Path, home: Path, data: Path, save_dir: Path) -> Start` for `extra:id` and `extra:drastic`
  - `Start.fallback: str = ""`; with `"cage"`, `play()` starts it again through `_caged` when it ends with an error before `QUICK`, as `run_app` does
  - `menu.systems(users, marks=extras.MARKS)`: 0.5's fifteen, then the added extras' entries, then the player's; an added extra's name hides the player's entry of that name
  - `add.homes(marks=extras.MARKS) -> dict[str, str]`: today's `HOMES` and the added extras' `drops`

- [ ] **Step 1: Failing tests** for the entries:

```python
def test_added_extras_come_after_0_5s(tmp_path):
    marks = marked(tmp_path, "wswan", "id")
    assert [e.name for e, _ in menu.systems(tmp_path / "Menu", marks)] == [e.name for e in ENTRIES] + ["id", "Wswan"]

def test_the_players_own_entry_comes_back(tmp_path):    # a "PCSX" in their 20_Retro Games: ours while added, theirs after

def test_dropped_files_of_an_added_extra_are_sorted(tmp_path):
    assert add.homes(marked(tmp_path))["gba"] == "MGBA" and "ws" not in add.homes(marked(tmp_path))
    assert add.homes(marked(tmp_path, "wswan"))["ws"] == "WSWAN"

def test_a_missing_program_names_the_extras_page(dev):
    # Wswan without its core, and id without chocolate-heretic: the message ends with "It can be added again in Settings, Extras."
```

- [ ] **Step 2: Failing tests** for id. `P = "/usr/games/chocolate-"`, `S` = the save folder; the command is `[program, "-iwad", file, "-savedir", S]`:
  - `heretic.wad`, `HERETIC1.WAD` start `P + "heretic"`; `hexen.wad` `P + "hexen"`; `strife1.wad`, `strife0.wad` `P + "strife"`.
  - `hexdd.wad` with `hexen.wad` beside it (any capitals): `-iwad <hexen.wad> -file <hexdd.wad>`; without it: "hexdd.wad needs hexen.wad beside it."
  - `doom2.wad`: "This entry plays Heretic, Hexen and Strife. The file's name has to begin with heretic, hexen or strife."
  - The settings files get into the home on the first start and never over the player's own.
- [ ] **Step 3: Failing tests** for Drastic+:
  - Found in `home/apps/emulators/drastic/drastic` first, then `data/games/NDS/drastic/drastic`; the command is `[<found>, <game>]`, `cwd` its folder, `fallback == "cage"`. The folder `drastic` is not listed as a folder of games.
  - Neither there: "DraStic cannot be included. Copy your own drastic folder, all of it, to games/NDS/drastic on the GAMES drive."
  - A program that ends at once with an error is started a second time inside cage; one that ran longer is not.
- [ ] **Step 4:** `bash os/build.sh test /src/tests/test_extras.py /src/tests/test_games_play.py /src/tests/test_games_add.py /src/tests/test_launcher_menu.py`. Expected: FAIL.
- [ ] **Step 5: The key files.** Numbers are Chocolate Doom's: J 36, K 37, U 22, I 23, Enter 28, Space 57, Y 21, O 24, L 38. (Shift+X types Y, Shift+Y types O, Shift+B types L.) `joyb_speed 29` is Chocolate Doom's own way to always run: all three games take 20 or more as "on".

  | File | Lines |
  | --- | --- |
  | `heretic.cfg` | `key_fire 36`, `key_use 37`, `key_strafe 22`, `key_speed 23`, `key_useartifact 28`, `key_invleft 21`, `key_invright 24` |
  | `hexen.cfg` | `key_fire 36`, `key_use 37`, `key_strafe 22`, `key_jump 23`, `joyb_speed 29`, `key_useartifact 28`, `key_invleft 21`, `key_invright 24` |
  | `strife.cfg` | `key_fire 36`, `key_use 37`, `key_strafe 22`, `key_jump 23`, `joyb_speed 29`, `key_invUse 28`, `key_invLeft 21`, `key_invRight 24`, `key_invDrop 38` |
  | `chocolate-heretic.cfg`, `chocolate-hexen.cfg`, `chocolate-strife.cfg` | `key_map_toggle 57` |

- [ ] **Step 6:** Write the code. Icons from `launcher_deot` (GPL-3; add its address to the launcher's copyright text): `SCUMMVM`, `id`, `Wswan`, `PCSX`, `Drastic+` under their names, `BeetleVB.png` as `Virtual Boy.png`, and `LowResNX.png` beside `TIC-80.png`.
- [ ] **Step 7:** Same command. Expected: PASS.
- [ ] **Step 8: Commit** `feat(extras): WonderSwan, Virtual Boy, PlayStation, id and DS entries`.

### Task 4: ScummVM

**Files:**
- Modify: `os/games/gsgames/extra_start.py`, `play.py`, `extras.py` (the row's `app`), `os/launcher/gslauncher/pages/retro.py` (an extra with an `app` starts it; the card is asked first, as for Home's entries)
- Create: `os/games/files/usr/share/gameshell/apps/scummvm/.config/scummvm/scummvm.ini`
- Test: `os/tests/test_extras.py`

**Interfaces:**
- Produces: `extra_start.scummvm_ready(home: Path, data: Path, run=subprocess.run) -> None`: our settings if there are none, the saves folder, new games, their keys. It does not import `play`, which imports this file.
- `play.run_extra(extra: Extra, data: Path, home: Path) -> Outcome`: `scummvm_ready`, then `run_app(extra.app, data, home)`. The row's command becomes `("scummvm", "--savepath={data}/saves/SCUMMVM")`.
- `extra_start.unknown_folders(folder: Path, ini: Path, looked: Path) -> list[Path]`: the folders directly in `games/SCUMMVM` that no `path=` of `scummvm.ini` lies in, and that are not in `looked` (`~/.local/share/gameshell/scummvm/looked.json`, `{name: modification time}`) with the same time.

ScummVM keeps two kinds of keys (read in its 2.9.0 source): those of `[keymapper]` count everywhere, but **a game's own
keys are read only from that game's section**. So they are written into each section after adding.

- `[scummvm]`: `fullscreen=true`
- `[keymapper]`: `keymap_global_VMOUSEUP=UP`, `keymap_global_VMOUSEDOWN=DOWN`, `keymap_global_VMOUSELEFT=LEFT`, `keymap_global_VMOUSERIGHT=RIGHT`, `keymap_global_MENU=RETURN`, `keymap_gui_INTRCT=j`, `keymap_gui_CLOS=ESCAPE k`
- each game: `keymap_engine-default_LCLK=MOUSE_LEFT j`, `keymap_engine-default_RCLK=MOUSE_RIGHT k`, `keymap_engine-default_RETURN=`

- [ ] **Step 1: Failing tests** (a stand-in `run` that adds a section to the ini, as ScummVM does):
  - `test_new_folders_are_added`: `scummvm --add --recursive --path=<folder>` runs once for each new folder, not for one the ini has.
  - `test_a_folder_it_does_not_know_is_searched_once`: the second start runs no `--add`; after the folder changed, one.
  - `test_each_game_gets_the_keys`: every section with `gameid=` has the three lines; a line the player changed stays.
  - `test_the_players_settings_stay`: an ini that was there before keeps all its lines.
  - `test_no_games_yet_still_opens_it`; `test_the_saves_folder_is_ours`.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_extras.py`. Expected: FAIL.
- [ ] **Step 3:** Write it. The ini is changed line by line, not with `configparser`: that would drop ScummVM's comments and the case of its keys. While folders are being added, the screen shows what `play` shows while a game starts.
- [ ] **Step 4:** Same command. Expected: PASS.
- [ ] **Step 5: Against the real program.** In a throwaway `debian:trixie` container with Debian's `scummvm` and `beneath-a-steel-sky`: run the same steps with `SDL_VIDEODRIVER=dummy`. Expected: the game is added once, a second run adds nothing, and `scummvm.ini` keeps our lines after ScummVM has written it.
- [ ] **Step 6: Commit** `feat(extras): ScummVM with the pointer on the D-pad`.

### Task 5: The two we build: the PlayStation core and LowRes NX

**Files:**
- Create: `os/emulators/extras.tsv`, `os/emulators/recipes/pcsx-rearmed.sh`, `os/emulators/recipes/lowres-nx.sh`
- Modify: `os/emulators/build.sh`, `fetch.sh`, `revisions.tsv`, `docs/os/licenses.md`
- Test: `os/tests/test_emulators.py` (`ROWS` also reads `extras.tsv` as `gs-extra`), `test_recipes.py`

**Interfaces:**
- Produces: `gs-extra-pcsx-rearmed_*_armhf.deb` with `pcsx_rearmed_libretro.so`, and `gs-extra-lowres-nx_*_armhf.deb` with `/usr/lib/gameshell/lowres-nx/LowResNX` and `/usr/share/gameshell/menu/52_LowResNX/action.config`. Both hold their marker `/usr/share/gameshell/extras/<id>` and depend on `gs-games`.
- `extras.tsv`, same columns as `sources.tsv`:
  - `pcsx-rearmed`, `https://github.com/notaz/pcsx_rearmed`, `56fef013c5f06ee231ebefafb5897abd047a54ee` (the commit Pcsx+ has), GPL-2.0, freely, COPYING
  - `lowres-nx`, `https://github.com/timoinutilis/lowres-nx`, `63d5988f74e1eea2ecd6ea0445a8ce260b0a9822`, zlib, freely, LICENSE; left out: its example games in `platform/GameShell/home/cpi/games`

- [ ] **Step 1: Failing tests** in `test_emulators.py`: the two rows run through all existing tests; `test_extras_bring_their_marker`; `test_lowres_brings_its_entry_of_home`, which reads the file with `menu.emulator` and expects folder `LowResNX`, types `("nx",)`, and this start:

```
ROM=/home/cpi/games/LowResNX
EXT=nx
LAUNCHER=/usr/lib/gameshell/lowres-nx/LowResNX -disabledev yes -fullscreen yes -zoom 1 -mapping 1 -disabledelay yes
TITLE=LowRes NX Games
```

  `-mapping 1` is its own keypad table for the GameShell. `-zoom 1` shows the whole picture at 300x240; D.E.O.T.'s
  `-zoom 3` pulled it out of shape.
- [ ] **Step 2:** Recipes, each `REVISION=1` with its line in `revisions.tsv`. PlayStation: `make -f Makefile.libretro $CROSS platform=classic_armv7_a7`. LowRes NX: compile `core/*.c core/*/*.c sdl/*.c` with `$CPU -O2 -D__LINUX__`, the include folders of `platform/Linux/makefile`, and `$PKG_CONFIG --cflags --libs sdl2`. `build.sh` takes `KIND=gs-extra` for names in `extras.tsv`, and adds the marker and `gs-games` for them.
- [ ] **Step 3:** At the same time: `bash os/build.sh emulators pcsx-rearmed` and `bash os/build.sh emulators lowres-nx`. Expected: two packages.
- [ ] **Step 4:** `bash os/build.sh test-emulators`. Expected: PASS, also for all earlier packages.
- [ ] **Step 5: Commit** `feat(extras): build the PlayStation core and LowRes NX`.

### Task 6: `gs-update` adds and removes extras

**Files:**
- Modify: `os/base/gsbase/update.py`, `os/launcher/gshelper/updates.py`
- Test: `os/tests/test_update.py`, `os/tests/test_helper_updates.py`

**Interfaces:**
- Produces in `gsbase/update.py`:
  - `extra_size(names: list[str]) -> dict`: `{"why": "", "bytes": <download>, "room": True}`; command `gs-update extra-size <package>...` prints it as JSON
  - `extra_add(names, tell=silent) -> int`, `extra_remove(names, tell=silent) -> int`; commands `extra-add` and `extra-remove`, exit codes as `add`
  - `CAME = Path("/var/lib/gameshell/extras-came")`: one package a line, those that extras brought along
  - `SPARE = 200_000_000`: bytes that must stay free on `/` after adding
  - all three accept only names that begin with `gs-extra-`
- Produces in the helper: `extras` gives `[{"id", "label", "note", "added"}]`; `extra-size(extra)`, `extra-add(extra)` take an id or `"all"` (those not added yet); `extra-remove(extra)` takes an id. Anything else: `Refused("That is not possible.")`. Adding and removing go through `_start`, with its battery check.

How:
- Size and room come from `apt-get --assume-no install <names>`: "Need to get 113 MB of archives." (also "Need to get 1 MB/113 MB of archives.": what is still to come is the first number) and "After this operation, 300 MB of additional disk space will be used.". No room when `free < download + additional + SPARE`. `extra_add` checks it again itself and ends with `why="space"` before anything is installed.
- Adding: the packages that `apt-get -s install <names>` would newly install, without the extras themselves, go into `CAME` **before** apt starts.
- Removing: `apt-get -s --auto-remove remove <names>`, with `APT::AutoRemove::RecommendsImportant` and `SuggestsImportant` off, names what nobody needs any more. Of those only the ones in `CAME` go, in one `remove` with the extra. If a trial run shows that this would take anything else along, only the extra itself is removed. Afterwards `CAME` keeps the packages that are still installed.

- [ ] **Step 1: Failing tests** in `test_update.py`, with real apt and the `repo` fixture (`package()` gets `depends=""`; `gs-extra-a` needs `lib-a`, `lib-ab`; `gs-extra-b` needs `lib-ab`, `gs-thing`; `gs-thing` was there before):

```python
def test_adding_and_removing_every_extra_leaves_the_same_packages(repo, told):
    before = all_installed()
    assert update.main(["--tell", "extra-add", "gs-extra-a", "gs-extra-b"]) == 0 and told[-1]["why"] == ""
    assert all_installed() == before | {"gs-extra-a", "gs-extra-b", "lib-a", "lib-ab"}
    assert update.extra_remove(["gs-extra-a"]) == 0 and all_installed() == before | {"gs-extra-b", "lib-ab"}
    assert update.extra_remove(["gs-extra-b"]) == 0 and all_installed() == before
```

  - `test_what_something_else_needs_by_now_stays`: `gs-other` 1.1, which needs `lib-a`, comes with an update after `gs-extra-a` was added; removing `gs-extra-a` keeps `lib-a`.
  - `test_what_came_with_it_is_known_even_when_adding_broke`: the postinst of `lib-a` fails; `extra_add` gives 1; with a repaired `lib-a` 1.1 published, `extra_add` gives 0, and removing leaves what was there before.
  - `test_an_automatic_package_of_ours_is_not_swept_away`: an unneeded, automatically installed package that is not in `CAME` stays.
  - `test_the_size_is_told`: `bytes` equals the size of the `.deb` files within 1 percent; offline gives `why == "offline"`.
  - `test_no_room_changes_nothing`: with `shutil.disk_usage` giving 1 MB free: `room` is False, `extra_add` ends with `why="space"`, nothing is installed, and `CAME` is as before.
  - `test_reading_apts_sizes`: the two forms above, `kB`, `B`, "disk space will be freed" and "0 B".
  - `test_only_extras`: `extra-add gs-emu-pcsx`, `extra-add -o=x`, `extra-add` alone give 2.

  In `test_helper_updates.py`: `test_extras_are_listed`, `test_only_the_tables_ids` (`"gs-extra-id"`, `"../id"`, `""`), `test_all_means_those_not_added_yet`, `test_all_cannot_be_removed`, `test_an_extra_needs_power_too`.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_update.py` and `bash os/build.sh test /src/tests/test_helper_updates.py`, at the same time. Expected: FAIL.
- [ ] **Step 3:** Write it on top of `_work`: its repair of a half-finished installation and its progress stay as they are; it gets a `before` function that may give a reason to stop.
- [ ] **Step 4:** Same commands. Expected: PASS.
- [ ] **Step 5: Commit** `feat(update): add and remove extras with what came along`.

### Task 7: The page

**Files:**
- Create: `os/launcher/gslauncher/pages/extras.py`, `os/tests/test_launcher_extras.py`
- Modify: `pages/settings.py` (`("Extras", "extras")` after `("Retroarch cores manager", "cores")`), `main.py`, `pages/update.py`, `os/launcher/files/usr/share/gameshell/langs/00_English.ini` (with `sync_words.py`)
- Test: `os/tests/test_launcher_extras.py`, pictures in `os/tests/pictures/`

**Interfaces:**
- Consumes: the helper's `extras`, `extra-size`, `extra-add`, `extra-remove`.
- Produces: `Extras(Busy)` with `quiet_updates = True`, hints `{"nav": "Nav", "y": "Remove", "b": "Back", "a": "Add"}`. `Menu.refresh()` in `main.py` reads its folders again and keeps the chosen entry; `update.report` calls it for each `Menu` page when something is done.
- Texts, exactly:
  - first row "Add everything from D.E.O.T.", there while at least one is missing
  - value of a row: "Add" or "Added"; a row with a note: "Add, not tested" and "Added, not tested"
  - while the size is looked up: "Looking for it..."
  - "Add %s? Download: %s MB" (one decimal below 10, none from there, at least 0.1) and "Add everything? Download: %s MB"
  - "Remove %s? Your games and saves stay."
  - no room, offline and the others: `update.WHY`; the battery's sentence comes from the helper

- [ ] **Step 1: Failing tests** with the pretended helper of `test_launcher_update.py`:
  - `test_the_page`: rows and values as in the design's drawing, without FinalBurn Neo.
  - `test_adding_asks_with_the_size_first`: A asks `extra-size`, then shows the question; B leaves and nothing was added; A, A asks `extra-add`.
  - `test_everything_at_once`: `extra="all"`; the row is gone when all are added.
  - `test_removing_says_that_games_stay`; `test_a_on_an_added_row_and_y_on_a_missing_one_do_nothing`.
  - `test_no_room_and_no_wifi_ask_nothing`: the sentence, no question.
  - `test_the_folder_is_made_once_added`: `games/WSWAN` is there after the page has seen it added; no folder for what is not; no error on a card that can only be read.
  - `test_the_new_entry_is_there_without_a_restart`: LowResNX in Home and Wswan in Retro Games after the event `done`, and gone after removing; the chosen entry of Home stays chosen.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_launcher_extras.py`. Expected: FAIL.
- [ ] **Step 3:** Write the page in the manner of `cores.py`. `cores.py` itself stays as it is.
- [ ] **Step 4:** Same command. Expected: PASS. Then make the pictures `extras`, `extras-question` and Settings again, look at each at 320x240, and copy them.
- [ ] **Step 5:** The fast full suite, its four parts at the same time. Expected: no failures (1212 passed before this plan, more now).
- [ ] **Step 6: Commit** `feat(launcher): the Extras page in Settings`.

### Task 8: All of it on a copy of the real system, and the documents

**Files:**
- Create: `os/extras/check.sh`, `docs/os/stage-6-extras-checklist.md`, `docs/os/stage-6-extras-decisions.md`
- Modify: `os/build.sh` (target `extras-check`, privileged as `image`), `docs/guide.md`, `docs/os/licenses.md`, `os/README.md`
- Test: `os/tests/test_release.py` (`GUIDE` gets "Coming from D.E.O.T." after "Add games")

- [ ] **Step 1:** `bash os/build.sh packages`, then `bash os/build.sh image`. Then `bash os/build.sh test /src/tests/test_image.py`. Expected: PASS, `test_no_extra_is_on_the_card` among them.
- [ ] **Step 2:** `check.sh`: an overlay over `/work/os/rootfs` for each extra and one for "all", so the image's own files are never written; our packages as a local source; in each `gs-update extra-size`, `extra-add`, the list of packages, `extra-remove`, the list again. Three at a time. It prints for each: megabytes to download, megabytes on the card, how long, and `same` or what differs; and fails when a list differs, or when a program or core of the table is not there in between.
- [ ] **Step 3:** `bash os/build.sh extras-check`. Expected: eight times `same`. Write the sizes into the decisions document; where ScummVM is not about 115 MB, correct the design.
- [ ] **Step 4:** The guide's section: copy the old `games` folder as it is, saves included; add what is missed in Settings, Extras; where DraStic goes; ScummVM's buttons; id's button table; what is left out and why, FinalBurn Neo among it; LowRes NX ends with MENU at once. The license page gets the two builds and Debian's three programs.
- [ ] **Step 5:** The checklist, one line for each thing to try on the GameShell (Task 9), and the decisions, in the form of `stage-5-decisions.md`.
- [ ] **Step 6:** `bash os/build.sh test /src/tests/test_release.py` and `git ls-files | sh os/release/check-public.sh`. Expected: PASS and exit 0.
- [ ] **Step 7: Commit** `docs(extras): coming from D.E.O.T., checklist and decisions`.

### Task 9: On the owner's GameShell, then out

- [ ] **Step 1: Ask before fetching the test games**, each with its address and size: ScummVM's free games as Debian packages (`beneath-a-steel-sky`, `flight-of-the-amazon-queen`); the free demo files of Heretic, Hexen and Strife; one homebrew each for WonderSwan, Virtual Boy, PlayStation and LowRes NX. They go onto the card only, never into the repository.
- [ ] **Step 2:** With the GameShell connected and the owner told: `bash os/deploy.sh 192.168.10.1`. Look first at `df /`, and note the installed packages.
- [ ] **Step 3: What I can do alone,** over SSH: add and remove each extra with `gs-update`, compare the packages, take pictures of the screen, measure the frame rate and temperature of Virtual Boy and the PlayStation core.
- [ ] **Step 4: One round for the owner,** all of it at once: the page with the buttons; ScummVM's pointer, both mouse buttons, START, holding MENU, saving; the three id games with the whole button table, always running included; each entry with a game; a copied `GBA` folder. If always running does not work in Hexen or Strife: jump goes to Shift+A (`key_jump 35`) and Y stays run (`key_speed 23`), as the design says. If ScummVM's picture is not right on the bare screen, its `app` gets `cage="wayland"`.
- [ ] **Step 5:** Repair what was found, with a test for each; write findings and measured speeds into the guide and the decisions.
- [ ] **Step 6:** The whole suite again, then superpowers:requesting-code-review for the branch, then superpowers:finishing-a-development-branch.
- [ ] **Step 7: Ask the owner to say "merge" and "push".** Compare `main` with `origin/main` first. The push makes a public pre-release; it becomes public when the owner unticks pre-release.
- [ ] **Step 8:** After GitHub has published it, and not before (Cloudflare keeps a "not found" for hours): take the local source of `deploy.sh` off the GameShell (`/etc/apt/sources.list.d/gameshell.sources`), restart it so that it gets the online one back, and add one extra from packages.alejandro.md with the buttons.
