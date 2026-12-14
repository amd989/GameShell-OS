# Stage 3: Launcher Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved by the owner on 2026-12-14. Built inline, with one independent review before the owner's last session.

**Goal:** The GameShell starts with its logo into a launcher that looks and behaves like 0.5's: Home, Retro Games with favourites, every Settings page, skins and ten languages.

**Architecture:** Two programs in one package, `gs-launcher`. The launcher (`gslauncher`, user `cpi`, Python 3 and pygame 2) only draws, reads the keypad and starts games through stage 2's `gsgames`. A small background helper (`gshelper`, root) does everything that needs rights or must also work inside a game: brightness, volume keys, power light, Wi-Fi, Bluetooth, updates. They talk over a local socket with a fixed list of commands.

**Tech Stack:** Debian 13 armhf, Python 3.13, pygame 2.6.1 on SDL 2 KMS, `python3-dbus-fast`, NetworkManager, BlueZ 5.82, ALSA, systemd, Docker, pytest, `python3-dbusmock`.

**Spec:** `docs/superpowers/specs/2026-12-12-gameshell-os-design.md`, stage 3 under "Order of work", and "Feature list, part 1": Home, Retro Games, Settings, Everywhere.

**Also read:** `docs/os/classic-launcher.md` (how 0.5's launcher looks and behaves, with every number; this plan does not repeat it), `docs/os/stage-1-findings.md`, `docs/os/stage-2-findings.md`.

## Global Constraints

- Work in `X:\src\GameShell-OS` on branch `feat/launcher`. Nothing is pushed until the owner says it is ready. Commits follow Conventional Commits and are signed; if 1Password is locked, ask the owner, never bypass it.
- No em dashes in any text. What the owner or a player reads is plain language.
- The build needs only Docker. Containers run with `--platform linux/amd64`.
- **What may be downloaded:** Debian packages. The old launchers are already in `.superpowers/reference/` (git-ignored). Anything else: ask the owner first.
- Code and pictures may come from `clockworkpi/launcher` and `clockworkpi/launcher_deot` (both GPL-3), with credit in `docs/os/licenses.md`. Nothing from `LauncherGoDev`, `launchergo` or `clockworkpi/Menu` (no license). Not taken over: ClockworkPi's company logo and the CE, FCC and RoHS marks in `about_bg.png`, and the Eurostile fonts.
- No games, BIOS files or passwords in the image, the packages or the repository. `.superpowers/` is read, never cleaned.
- Screen pages are 320x240. Geometry, colours, fonts, texts and buttons are those of `classic-launcher.md` unless "Decisions" says otherwise.
- The launcher never opens the sound device: it can only be used by one program at a time, and that is the game.
- The launcher and the pages it runs never use `sudo`.
- A frame rate does not prove that a picture is visible. "Works" in the findings needs the owner's eyes, or a picture read from the display with `os/probes/grab.py`.
- The owner's checks are marked **OWNER**. There are two sessions (Tasks 5 and 13). Ask only for what was not tested on their device yet.
- Later stages, not this one: Music Player, TinyCloud, Warehouse, Indie Games, Utils, the paid and ported games in Home, Bluetooth and HDMI sound (4); public package source (5); D.E.O.T. look, sleep, speed (6).

## Review Focus

1. The launcher, or one of its pages, crashes or hangs: the player gets back to a menu without a PC, and a running game is not lost. (Tasks 2, 4)
2. The power button, or the idle timer, switches off while a game runs or an update installs: the save is written, the system still starts. (Tasks 4, 6, 10)
3. A card with thousands of games, long names, Japanese names, `[b1]`, `%`, or a games part that is missing, full or still being checked: lists open quickly and say what is wrong. (Task 5)
4. Wrong Wi-Fi password, hidden or open network, network gone while connecting, no Wi-Fi chip: the page always ends in a state the player understands. (Task 8)
5. A damaged or incomplete skin, language file or settings file, or one from a 0.5 card: the launcher starts with the default instead of not at all. (Tasks 1, 7)

## Decisions

Where the new launcher differs from 0.5, or where the design left a choice.

1. **Home shows only what works.** In this stage: Settings, Retro Games, RetroArch, Reload UI, PowerOFF, and whatever the user put into `/home/cpi/apps/Menu`. The other entries of 0.5's list arrive with their programs in stage 4, in 0.5's order.
2. **The launcher stays loaded while a game runs** and only gives up the screen. 0.5 ended itself and started again after every game, which took seconds.
3. **If the launcher cannot run, stage 2's plain list appears.** Three crashes within a minute are enough. So games can be played and updates fetched whatever happens.
4. **With the screen off, the first button only wakes it.** On 0.5 that button also did something in the menu. While the screen is only dimmed, buttons work as before.
5. **Idle timers are 0.5's, four profiles, same seconds.** They run in the menu only, as on 0.5: a game is never dimmed. "Performance" stays the default. The shutdown countdown is visible, which a fault on 0.5 prevented.
6. **Volume keys (Shift+START, Shift+SELECT) work everywhere** through the helper, with 0.5's nine steps, and the level survives a restart. RetroArch's own volume keys are switched off so that they do not count twice.
7. **Sound page: A switches "Headphones only"** for plugs with a microphone, which the board cannot notice.
8. **One setting for the buttons layout.** It is the one stage 2 made; RetroArch gets it at every start. 0.5's extra step "UpdateRetroArch" is not needed.
9. **Favourites work as on 0.5** (Select adds, the game moves to the list on the right, Y takes it out), but are kept in a file, because the games part cannot hold 0.5's file groups.
10. **Game pictures:** `<game>.png` or `.jpg` beside a game is shown at the right of the list while that game is chosen. Subfolders are listed, which 0.5's code meant to do and did not. `<game>.alias` still gives a game another name.
11. **Wi-Fi:** known networks connect without asking for the password again, open ones without a keyboard; a wrong password is said as such; Y on the info page forgets a network, after a question. The saved password is not shown.
12. **Bluetooth:** pairing, reconnecting and forgetting work for headsets, keyboards and controllers, with a question before forgetting. **Sound still comes from the speaker only.** Bluetooth sound is stage 4, together with HDMI sound and the music player, because all three need the same work.
13. **Time zone** marks the current one. **Languages:** 0.5's ten translations are taken over; sentences that are new are translated by us and marked in the file for someone who speaks the language. What is missing appears in English.
14. **Update** covers the whole system: Debian's updates now, ours from a public address in stage 5. It only starts with USB power or a battery above 20 %, and switching off waits for it.
15. **RetroArch cores** shows our emulators and the ones the user copied to `~/apps/emulators`. Y removes, A brings one of ours back.
16. **Network over USB** is needed by "Network gateway switch": the GameShell shows up on a PC as a network card (`192.168.10.1`). It uses the kind Windows 11 knows without a driver (NCM).
17. **Logo:** 0.5's loading screen, the drawing of the GameShell with "LOADING..." below it (Owner, 2026-12-14), drawn by the kernel as soon as the screen works. ClockworkPi's own splash is not brought back. Texts go to the serial port; `extra=console=tty1` in `gs.txt` brings them back.
18. **Skins** are looked for in `/home/cpi/skins`, as on 0.5, and in `skins` on the GAMES drive, where Windows can copy them. An old skin's pictures and colours load as they are.
19. **Not carried over:** the socket `/tmp/gameshell` for remote commands (nothing used it), notification scripts in the launcher's own folder (the page stays, with "Low Battery"), the keys `q` and `t`. Dropped earlier with the owner's knowledge: GPU switch, LauncherGo.
20. **Fonts:** Varela Round (free, in the repository), Bitstream Vera Mono and Noto Sans CJK from Debian. Only the one Noto file of four that we use is installed (19 MB).

## Limits to keep

Measured on the device. If one is missed, stop and fix it before the next task; if it cannot be met, ask the owner.

| What | Limit | Why |
| --- | --- | --- |
| Menu on the screen after the kernel starts | 12 s (the plain list: 19 s; 0.5: 11.6 s) | "not slower than 0.5" |
| Button to the changed picture, in lists | 50 ms | feels immediate |
| Sliding icons | 50 pictures a second or more | as smooth as 0.5 |
| Memory of launcher and helper together | 90 MB | games need the rest of 1 GB |
| Back in the menu after a game ends | 1 s | 0.5: several seconds |
| A list of 3,000 games | opens in 1 s | |

## File Structure

| Path | Job |
| --- | --- |
| `os/launcher/build.sh`, `postinst` | Makes `gs-launcher_*.deb` |
| `os/launcher/gslauncher/theme.py` | Skins: colours, fonts, pictures, with the way back to the default |
| `os/launcher/gslauncher/lang.py` | Translations |
| `os/launcher/gslauncher/canvas.py` | The 320x240 picture, the display, text, rounded boxes |
| `os/launcher/gslauncher/bars.py` | Title bar and footer |
| `os/launcher/gslauncher/page.py` | `Page`, the stack of pages, `IconPage`, `ListPage` |
| `os/launcher/gslauncher/dialogs.py` | Message, question, keyboard, countdown |
| `os/launcher/gslauncher/app.py` | The loop: keys, time, pages, games |
| `os/launcher/gslauncher/menu.py` | Home from folders, `action.config` |
| `os/launcher/gslauncher/idle.py` | The idle timers, without a screen |
| `os/launcher/gslauncher/client.py` | Talks to the helper without ever blocking the picture |
| `os/launcher/gslauncher/pages/*.py` | One file per page |
| `os/launcher/gshelper/` | `server.py` (socket), `screen.py`, `volume.py`, `power.py`, `wifi.py`, `bluetooth.py`, `system.py` (time zone, updates, emulators), `gateway.py` |
| `os/launcher/files/` | Units, default skin, languages, menu folders |
| `os/games/gsgames/` | `favourites.py` new; `play.py` also runs programs; `scan.py` finds pictures and aliases |
| `os/kernel/`, `os/uboot/boot.cmd` | Speaker switch (kernel gs10), logo, NCM, quiet start (gs11) |
| `os/tests/test_launcher_*.py`, `test_helper_*.py` | Tests; `os/tests/pictures/` holds the approved pictures |
| `os/probes/launcher_speed.py` | Measures the limits above on the device |

---

### Task 1: Drawing, skins and languages

**Files:** Create `theme.py`, `lang.py`, `canvas.py`, `os/launcher/files/usr/share/gameshell/{skins/default,langs}`, `os/tests/test_launcher_theme.py`, `LICENSES/OFL-1.1.txt`. Modify `os/tools/Dockerfile` (`python3-pygame python3-dbus-fast python3-dbusmock dbus fonts-noto-cjk ttf-bitstream-vera`), `docs/os/licenses.md`.

**Interfaces, produces:**
- `Theme(folder: Path | None, default: Path)` with `color(name) -> tuple`, `icon(name) -> Surface` (`name` as in a skin: `"sys.py/gameshell/icons/sys.png"`), `font(kind: "varela"|"veramono"|"cjk", size) -> Font`, `trouble: str`
- `skins(homes: list[Path]) -> list[tuple[str, Path | None]]`, "Default" first
- `Lang(folder: Path, name: str)` with `tr(text) -> str`; `languages(folder) -> list[tuple[file, shown]]`
- `Canvas()` with `surface`, `text(pos, text, kind, size, color, align="left", width=None) -> Rect`, `box(rect, color, radius)`, `show()`, `close()`, `open()`

- [ ] **Step 1: Copy the default skin's pictures** used by `classic-launcher.md` and the ten language files. Cut the company logo and marks out of `about_bg.png` and save only the GameShell and the two open source signs. Write down every file's origin in `docs/os/licenses.md`.
- [ ] **Step 2: Write the failing tests:**

```python
def test_colours_of_the_classic_skin(default):
    assert default.color("Front") == (131, 199, 219) and default.color("High") == (51, 166, 255) and default.color("TitleBg") == (228, 228, 228)

def test_a_skin_replaces_only_what_it_has(skin):          # config.ini of D.E.O.T., with its spaces and tabs
    t = Theme(skin("[Colors]\nHigh \t\t= #33A6FF \nFront \t\t= #15463C\n"), DEFAULT)
    assert t.color("Front") == (0x15, 0x46, 0x3C) and t.color("Line") == (169, 169, 169) and t.icon("sys.py/gameshell/icons/sys.png").get_size() == (18, 36)

@pytest.mark.parametrize("ini", ["", "garbage", "[Colors]\nFront=#zz\n", "[Colors]\nFront=\n", b"\xff\xfe\x00"])
def test_a_damaged_skin_is_the_default(skin, ini):
    assert Theme(skin(ini), DEFAULT).color("Front") == (131, 199, 219)

def test_a_picture_that_cannot_be_read_comes_from_the_default(skin): ...
def test_skin_folder_that_is_gone(): assert Theme(Path("/nowhere"), DEFAULT).trouble

def test_untranslated_text_stays_english(langs): assert Lang(langs, "07_Deutsch.ini").tr("No such sentence") == "No such sentence"
def test_percent_signs(langs): assert Lang(langs, "00_English.ini").tr("BATOver5Pct") == "Battery must over 5%"
@pytest.mark.parametrize("name", ["", "99_None.ini", "../../etc/passwd"])
def test_unknown_language_is_english(langs, name): assert Lang(langs, name).tr("Nav") == "Nav"
def test_all_ten_languages_can_be_read_and_drawn(): ...    # every value renders without an empty box glyph

@pytest.mark.parametrize("text", ["ライト兄弟", "Café [b1] 100%", "\x00\n\t", "x" * 5000, "🎮"])
def test_any_name_can_be_drawn_within_its_width(canvas, text):
    assert canvas.text((0, 0), text, "varela", 15, "Text", width=200).width <= 200
```

- [ ] **Step 3: Run them:** `bash os/build.sh test /src/tests/test_launcher_theme.py`. Expected: FAIL, no module `gslauncher`.
- [ ] **Step 4: Implement.** Skin files are read with `configparser` (case kept, interpolation off). A text uses its own font as long as every letter is in it, else Noto Sans CJK in the form of the chosen language (Japanese, Korean, simplified, traditional: the four faces of the one `.ttc`, through `pygame.freetype`). Noto is loaded only when it is needed, because it takes long. Rendered texts are kept in a cache of 500. `Canvas.open()` uses `pygame.SCALED`, so a TV gets whole multiples.
- [ ] **Step 5: Run them.** Expected: PASS.
- [ ] **Step 6: Commit** `feat(launcher): draw with 0.5's skins, fonts and languages`

### Task 2: Pages, bars, dialogs

**Files:** Create `bars.py`, `page.py`, `dialogs.py`, `app.py`, `os/tests/test_launcher_pages.py`, `os/tests/pictures/`.

**Interfaces, produces:**
- `class Page`: `title: str`, `hints: dict[str, str]` (keys `nav y x b a select`), `enter(app)`, `leave()`, `key(name: str)`, `tick(now: float)`, `draw(canvas)`
- `IconPage(title, entries)`, `ListPage(title, rows)`; `Row(label, value="", icon=None, active=False, readonly=False, do=None)`; `ListPage(row_height=30, label_x=10, scrollbar="right")`
- `App(canvas, theme, lang, helper, home, data, clock=time.monotonic)`: `push(page)`, `back(levels=1)`, `say(text, seconds=None)`, `ask(text, yes, no="Cancel", do=...)`, `keyboard(title, do, text="")`, `run_once(events, now)`; `status: Status(clock, battery, wifi, volume, bluetooth, airplane)`
- Key names: `up down left right a b x y menu select start lk1 lk5`, already turned around for the snes layout

- [ ] **Step 1: Write the failing tests.** Behaviour first, each against a page without a screen:

```python
def test_choice_wraps_and_starts_on_the_second_icon(home): ...
def test_row_slides_100_pixels_in_20_steps_along_a_sine(home): ...
def test_list_scrolls_one_row_when_the_choice_would_leave(listpage): ...       # 6.5 rows of 30 px in 195 px
def test_holding_down_gets_faster_up_to_five_rows(listpage): ...               # presses less than 0.3 s apart
def test_no_press_is_lost(app): app.run_once([DOWN] * 5, 0); assert app.page.at == 5
def test_keys_follow_the_layout(app): ...                                      # k is "a" with snes
def test_a_page_that_breaks_is_left_with_a_sentence(app):
    app.push(Broken()); app.run_once([A], 0)
    assert app.page is app.home and "did not work" in app.message
@pytest.mark.parametrize("where", ["enter", "draw", "tick", "key", "leave"])
def test_broken_anywhere(app, where): ...
def test_keyboard_reaches_every_printable_character(keyboard): ...             # sections and rows of classic-launcher.md, 6
def test_keyboard_backspace_deletes_before_the_cursor(keyboard): ...           # 0.5 deleted after it at the start
def test_question_goes_back_one_level(app): ...                                # 0.5 went back two
```

- [ ] **Step 2: Write the picture tests.** `picture(name, app)` draws a page with a fixed clock (12:14), compares it with `os/tests/pictures/<name>.png` and fails when more than 0.5 % of the dots differ by more than 24 in a colour; the new picture is written to `os/out/pictures/`. Names for this task: `home`, `home-sliding`, `list`, `list-scrolled`, `message`, `question`, `keyboard`, `keyboard-signs`.
- [ ] **Step 3: Run them.** Expected: FAIL.
- [ ] **Step 4: Implement** with the geometry of `classic-launcher.md` sections 0, 6, 7 and 10. Only draw when something changed. A page's error is logged with its traceback and shown as "<title> did not work."
- [ ] **Step 5: Look at every picture** next to `.superpowers/reference` and the original's screenshots, correct, then take them over into `os/tests/pictures/`. Run all tests. Expected: PASS.
- [ ] **Step 6: Commit** `feat(launcher): pages, lists, dialogs and the keyboard`

### Task 3: The helper

**Files:** Create `gshelper/{__init__,server,screen,volume,power}.py`, `gslauncher/client.py`, `os/launcher/files/usr/lib/systemd/system/gs-helper.service`, `os/tests/test_helper_server.py`, `test_helper_hardware.py`. Modify `os/games/files/usr/share/gameshell/retroarch.cfg` (volume keys `nul`, also in the owner's existing copy), `os/kernel/dts/*.dts`, `os/versions.env` (`KERNEL_REVISION=gs10`).

**Interfaces, produces:**
- Socket `/run/gs-helper/socket`, owner root, group `cpi`, mode 0660. One JSON object per line. Request `{"id": 1, "do": "brightness", "to": 5}`, answer `{"id": 1, "ok": true, "value": 5}` or `{"id": 1, "ok": false, "error": "<sentence for the player>"}`. Events to everyone: `{"event": "volume", "value": 4}`
- `@command("name", arg=type)` registers one; unknown names and wrong types are refused, nothing is ever passed to a shell
- Commands of this task: `brightness [to 1..9]`, `screen to on|dim|off`, `volume [to 0..9 | step +1|-1]`, `headphones [to bool]`, `light to on|off|blink`, `airplane [to bool]`, `battery`, `power to off|reboot`
- `Client(path)`: `ask(do, then=callback, **args)`, `events() -> list`, never waits; without a helper every call answers `ok: false`

- [ ] **Step 1: Write the failing tests** against folders that stand for `/sys` and a fake `amixer`:

```python
@pytest.mark.parametrize("line", [b"\n", b"{}", b"[1]", b'{"do":"rm"}', b'{"do":"brightness","to":"5; reboot"}', b'{"do":"brightness","to":99}', b"\xff" * 70000])
def test_nonsense_is_refused_and_the_next_request_works(helper, line): ...
def test_a_client_that_goes_away_or_never_reads_does_not_stop_the_others(helper): ...
def test_nine_volume_steps(volume): assert [volume.middle(n) for n in range(1, 10)] == [10, 30, 45, 55, 65, 78, 88, 93, 98]
def test_step_below_one_is_silence(volume): ...
def test_volume_keys_work_while_a_game_has_the_keypad(helper): ...            # events from a fake input device, keypad plus and minus
def test_level_is_restored_at_the_start(helper, tmp_path): ...                # volume, brightness, headphones; damaged file: defaults
def test_waking_restores_the_brightness_that_was_set(screen): ...             # dim, off, on; also after the helper was restarted
def test_dimming_never_makes_it_brighter(screen): ...                         # set to 1, dim stays 1
def test_no_battery_is_not_an_empty_battery(power): ...                       # PRESENT=0 -> None, as on the owner's unit
def test_battery_at_2_percent_without_a_charger_switches_off(power): ...      # and not at 2 % while charging, or 3 %
def test_client_never_blocks(dead_socket): ...
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** `asyncio`, one process. Volume is the ALSA control `Headphone Playback Volume` (0 to 63), which `gsbase/sound.py` sets on a new card; the digital ones stay at full. "Headphones only" needs a switch the kernel does not offer yet: `simple-audio-card,pin-switches = "Speaker";` in both device trees gives `Speaker Switch` (kernel gs10). Check on the device that plugging in and out does not switch it back on. `headphones`, level and brightness are kept in `/var/lib/gameshell/helper.json`, written whole or not at all. The power light is on; with the screen off it blinks 0.4 s every 2 s. Below 10 and below 5 percent: event `battery-low`, and the light blinks fast, so that it is seen in a game too.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(helper): brightness, volume keys, power light and battery`

### Task 4: On the device: start, games, coming back

**Files:** Create `menu.py`, `pages/{home,power}.py`, `files/usr/bin/gs-launcher`, `files/usr/lib/systemd/system/gs-launcher.service`, `files/usr/share/gameshell/menu/…`, `os/launcher/{build.sh,postinst}`, `os/probes/launcher_speed.py`, `os/tests/test_launcher_menu.py`, `test_launcher_games.py`. Modify `os/build.sh`, `os/versions.env` (`LAUNCHER_VERSION=0.1.0`), `os/image/build.sh`, `os/base/build.sh`, `os/games/files/usr/lib/systemd/system/gs-list.service` (no longer enabled; started by `OnFailure=` of the launcher), `gs-warm.service`, `os/games/gsgames/play.py`, `os/tests/test_image.py`.

**Interfaces:**
- Consumes: `gsgames.play.play(entry, game) -> Outcome`, `gsgames.systems.ENTRIES`
- Produces: `play.run_program(path: Path, name: str) -> Outcome` (a program of the menu; same watching of MENU for three seconds as for games); `menu.read(folders: list[Path], skin) -> list[MenuEntry]` with `MenuEntry(order, name, kind: "page"|"emulator"|"program"|"folder", path, icon)`; `App.play(do: Callable[[], Outcome])`

- [ ] **Step 1: Write the failing tests:**

```python
def test_order_and_names(menu): ...                        # "20_Retro Games" -> "Retro Games"; no number: before PowerOFF
def test_the_users_folder_is_merged(menu): ...             # their 20_Retro Games goes into ours; built-in entries win
def test_0_5_action_config(menu): ...                      # ROM_SO and LAUNCHER of 0.5 point at our core; SO_URL ignored
@pytest.mark.parametrize("bad", ["empty folder", "no read permission", "link to itself", "not utf-8", "action.config without ROM"])
def test_a_strange_entry_does_not_stop_the_menu(menu, bad): ...
def test_letters_when_there_is_no_picture(menu): ...
def test_the_screen_is_given_up_before_the_game_and_taken_back_after(app): ...
def test_keys_pressed_in_the_game_do_nothing_in_the_menu(app): ...
def test_the_message_of_a_failed_game_is_shown(app): ...
def test_told_to_end_during_a_game(app): ...               # TERM: the game is waited for, not told again (stage 2, decision 3)
def test_unit_files(root): ...                             # list is the fallback, 3 starts in 60 s, runs as cpi, no PAMName
```

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS). The unit starts after `/home` and the display are there and waits neither for the network nor for the games part.
- [ ] **Step 3: Install on the device** with `os/deploy.sh`, then measure with `launcher_speed.py` and read the picture with `grab.py`. Expected: every line of "Limits to keep" except the start time, which Task 12 finishes.
- [ ] **Step 4: Try the ways it can fail,** over SSH: 20 games started and ended in a row with `press.py`, one of every kind (RetroArch, SDL 1.2, SDL 2); `kill -9` of the launcher during a game and in the menu; a page that always crashes; switching off during a game (the save is there). Expected: a menu on the screen each time, and after three crashes the plain list.
- [ ] **Step 5: Commit** `feat(launcher): start into the launcher and play from it`

### Task 5: Retro Games

**Files:** Create `pages/{retro,games}.py`, `os/games/gsgames/favourites.py`, `os/tests/test_launcher_retro.py`, `test_games_favourites.py`. Modify `os/games/gsgames/scan.py`.

**Interfaces, produces:** `Favourites(path)`: `has(entry, rel)`, `add`, `remove`, `list(entry)`; `scan.extras(folder) -> dict[str, Extra(alias, picture)]`; `scan.trash(entry, game) -> Path`

- [ ] **Step 1: Write the failing tests:**

```python
def test_select_moves_a_game_to_the_favourites_and_y_back(page): ...
def test_favourites_survive_a_power_cut_while_saving(tmp_path): ...            # whole or not at all
def test_a_favourite_that_is_gone_from_the_card_is_not_shown_and_not_forgotten(page): ...
def test_delete_asks_and_moves_to_trash(page): ...
def test_delete_twice_the_same_name(page): ...                                 # the second gets a number, nothing is overwritten
def test_the_save_of_a_deleted_game_stays(page): ...
def test_three_thousand_games_open_within_a_second(page): ...                  # budget on the PC: 0.1 s; measured on the device in step 4
def test_place_is_kept_after_a_game_and_after_deleting(page): ...
def test_picture_beside_the_game(page): ...                                    # shown after 0.2 s on it; damaged: none
def test_games_part_not_ready(page): ...                                       # "The card is being checked." until it is there
def test_empty_system_names_folder_and_endings(page): ...
```

Pictures: `retro`, `games`, `games-picture`, `games-japanese`, `games-empty`, `favourites`, `delete`.

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS).
- [ ] **Step 3: Commit** `feat(launcher): Retro Games with favourites, delete and pictures`
- [ ] **Step 4: Measure on the device:** button to picture, a folder with 3,000 empty files, memory.
- [ ] **Step 5: OWNER, session 1** (10 minutes): does it look and feel like 0.5; play a game and come back; favourites; volume keys in the menu and in a game. Anything that bothers them is changed here, before ten more pages are built on it.

### Task 6: Screen, idle timers, switching off

**Files:** Create `idle.py`, `pages/power_options.py`, `os/tests/test_launcher_idle.py`. Modify `app.py`, `dialogs.py`, `pages/power.py`.

**Interfaces, produces:** `Idle(profile, now)`: `key(now) -> "use"|"swallow"`, `tick(now) -> "dim"|"off"|"countdown"|"power off"|None`, `busy: bool`; `PROFILES = {"supersaving": (10, 30, 120), "powersaving": (40, 120, 300), "server": (40, 120, 0), "balance_saving": (40, 0, 0)}`

- [ ] **Step 1: Write the failing tests:**

```python
@pytest.mark.parametrize("profile, dim, off, countdown", [("supersaving", 10, 40, 160), ("powersaving", 40, 160, 460),
                                                          ("server", 40, 160, None), ("balance_saving", 40, None, None)])
def test_times_without_a_key(profile, dim, off, countdown): ...
def test_key_with_the_screen_off_only_wakes(): ...
def test_any_key_stops_the_countdown(): ...
def test_coming_back_from_a_long_game_does_not_dim_at_once(): ...
def test_nothing_is_switched_off_during_an_update(): ...                       # busy
def test_clock_set_by_the_network_changes_nothing(): ...                       # monotonic time
def test_unknown_profile_in_the_file(): ...                                    # default, as a fresh card
```

Pictures: `power-options`, `power-options-detail`, `countdown`, `power-off`, `see-you`, `game-over`.

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS). "GAME OVER" below 20 percent, "SEE YOU" otherwise and without a battery. The power button shows "SEE YOU" too.
- [ ] **Step 3: On the device** with the times divided by ten: dim, off, light blinks, wake, countdown to the end. The four real profiles are covered by the tests.
- [ ] **Step 4: Commit** `feat(launcher): power options and idle timers`

### Task 7: The simple settings

**Files:** Create `pages/{settings,airplane,sound,brightness,storage,timezone,languages,notification,buttons,skins,about}.py`, `gshelper/system.py` (`timezone [to]`, `about`), `os/tests/test_launcher_settings.py`.

- [ ] **Step 1: Write the failing tests.** For each page: rows and texts of `classic-launcher.md` section 2, the footer, what each button does, what it stores, and its picture. Plus:

```python
def test_settings_list_is_0_5s(page):
    assert [r.label for r in page.rows] == ["Airplane Mode", "Power Options", "Wi-Fi", "Bluetooth", "Sound Volume", "BackLight Brightness",
        "Storage", "Timezone", "Languages", "Notification", "Update", "Retroarch cores manager", "About", "Power OFF", "Buttons Layout",
        "Theme Manager", "Network gateway switch"]
def test_pages_are_loaded_when_they_are_opened(page): ...                      # a broken one costs nothing at the start
def test_knob_moves_with_the_volume_keys(page): ...                            # 0.5's did not
def test_changing_the_language_or_the_skin_redraws_everything(app): ...        # at once, no restart, same place
def test_a_skin_that_breaks_the_launcher_is_taken_back(app): ...
def test_timezone_current_one_is_marked_and_folders_open(page): ...
def test_storage_shows_system_and_games(page): ...                             # 0.5 had only one part
def test_every_text_in_the_code_is_in_the_english_file(): ...                  # finds forgotten ones; lists what other languages miss
```

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS). Airplane's speech bubbles are drawn with translated text, not taken from the picture ("Wi-Fi device is ON", without "Master").
- [ ] **Step 3: Translate the new sentences** into the nine languages, below a line `; new, please check`.
- [ ] **Step 4: On the device:** brightness 1 to 9, airplane mode on and off over a serial session or with a timer that undoes it (SSH goes away), time zone, language and skin, each read back after a restart.
- [ ] **Step 5: Commit** `feat(launcher): the simple settings pages`

### Task 8: Wi-Fi

**Files:** Create `gshelper/wifi.py`, `pages/wifi.py`, `os/tests/test_helper_wifi.py`, `test_launcher_wifi.py`.

**Interfaces, produces:** commands `wifi-list`, `wifi-scan`, `wifi-connect ssid password?`, `wifi-cancel`, `wifi-info`, `wifi-disconnect`, `wifi-forget ssid`, `wifi-saving to bool`; events `wifi {state, ssid, strength, address}`, `wifi-failed {ssid, why: "password"|"gone"|"address"|"other"}`

- [ ] **Step 1: Write the failing tests** against `python-dbusmock`'s NetworkManager:

```python
def test_list_joins_access_points_of_one_network_and_sorts_by_strength(nm): ...
def test_names_that_are_not_text(nm): ...                                      # any bytes, also empty (hidden): shown, usable or left out, no error
@pytest.mark.parametrize("kind", ["open", "wpa2", "wpa3", "wpa2+wpa3"])
def test_connect(nm, kind): ...
@pytest.mark.parametrize("reason, why", [(7, "password"), (8, "password"), (53, "gone"), (5, "address")])
def test_why_it_failed(nm, reason, why): ...
def test_a_failed_new_network_is_not_kept(nm): ...                             # and the old one is connected again
def test_password_shorter_than_eight_is_not_tried(page): ...
def test_the_password_is_not_in_the_log_or_in_an_event(nm, caplog): ...
def test_the_network_from_wifi_txt_is_known(nm): ...                           # profile "card" of stage 1
def test_no_wifi_chip_and_airplane_mode_say_so(page): ...
def test_leaving_while_connecting(page): ...
```

Pictures: `wifi`, `wifi-scanning`, `wifi-connecting`, `wifi-wrong-password`, `wifi-info`.

- [ ] **Step 2: Run them** (FAIL), implement with `dbus-fast`, run them (PASS).
- [ ] **Step 3: On the device,** with a timer that brings the known network back after five minutes: scan, wrong password, right password, forget the copy made for this.
- [ ] **Step 4: Commit** `feat(launcher): Wi-Fi`

### Task 9: Bluetooth

**Files:** Create `gshelper/bluetooth.py`, `pages/bluetooth.py`, `os/tests/test_helper_bluetooth.py`, `test_launcher_bluetooth.py`.

**Interfaces, produces:** commands `bt-list`, `bt-scan to bool`, `bt-connect address`, `bt-disconnect`, `bt-forget`, `bt-info`, `bt-answer code`; events `bt-devices`, `bt-ask {kind: "show"|"confirm"|"enter", code}`, `bt-done {address, ok, why}`

- [ ] **Step 1: Write the failing tests** against `python-dbusmock`'s BlueZ:

```python
def test_a_paired_device_is_connected_not_paired_again(bz): ...                # 0.5 removed it
def test_codes(bz, kind): ...                                                  # shown, confirmed, typed; headset: none
def test_a_new_device_asking_by_itself_is_refused(bz): ...                     # only what the player chose may pair
def test_the_choice_stays_on_its_device_while_the_list_changes(page): ...
def test_scanning_ends_when_the_page_is_left_or_after_a_minute(bz): ...
def test_forget_asks_first(page): ...
def test_offline_says_why(page): ...
```

Pictures: `bluetooth`, `bluetooth-code`, `bluetooth-info`.

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS). The page says under a connected headset: "Sound over Bluetooth comes with a later update."
- [ ] **Step 3: Commit** `feat(launcher): Bluetooth devices`

### Task 10: Updates and emulators

**Files:** Create `pages/{update,cores}.py`, `os/tests/test_launcher_update.py`, `test_helper_system.py`. Modify `gshelper/system.py`, `os/base/gsbase/update.py` (progress line by line), `os/games/build.sh` (emulators from `Depends` to `Recommends`), `os/image/build.sh` (install them by name).

**Interfaces, produces:** commands `updates-check`, `updates-install`, `emulators`, `emulator-remove name`, `emulator-install name`; events `progress {done, of, text}`, `update-done {ok, text, restart: bool}`

- [ ] **Step 1: Write the failing tests** with stage 1's real apt on a small repository:

```python
def test_check_says_how_many_and_how_big(helper): ...
def test_offline_and_untrusted_sources_are_explained(helper): ...
def test_needs_power(page): ...                                                # USB, or a battery above 20 %
def test_switching_off_waits_for_the_update(helper): ...                       # systemd inhibitor, and Idle.busy
def test_the_helper_can_update_itself(helper): ...                             # runs in its own unit, the result is read afterwards
def test_launcher_restarts_itself_after_its_own_update(app): ...
def test_kernel_update_offers_a_restart(page): ...
def test_a_removed_emulator_stays_removed_after_an_update(helper): ...
def test_only_our_emulators_and_the_users_files_can_be_removed(helper): ...    # no path, no other package
def test_missing_emulator_in_retro_games(page): ...                            # says where to bring it back
```

Pictures: `update`, `update-found`, `updating`, `cores`.

- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS).
- [ ] **Step 3: On the device:** one update of `gs-launcher` from the page itself; `gs-helper` killed in the middle of one; one emulator removed and brought back.
- [ ] **Step 4: Commit** `feat(launcher): updates and emulators`

### Task 11: Network over USB and the gateway page

**Files:** Create `gshelper/gateway.py`, `pages/gateway.py`, `files/usr/lib/systemd/system/gs-usb-network.service`, `os/tests/test_helper_gateway.py`. Modify `os/kernel/config` (`CONFIG_USB_CONFIGFS_NCM=y`), `os/tests/test_kernel_package.py`.

**Interfaces, produces:** commands `gateway [to "usb"|"wifi"]`, `gateway-clear`

- [ ] **Step 1: Write the failing tests:** the gadget's folders are made and taken down again whole, also when half of one is left from before; `192.168.10.1/24` with addresses handed to the PC (`dnsmasq-base`, NetworkManager "shared" is not used because it would route); the route is only changed when the other side answers, and the old one stays otherwise (0.5 deleted it first); nothing is stored, as on 0.5; a missing cable is said.
- [ ] **Step 2: Run them** (FAIL), implement, run them (PASS).
- [ ] **Step 3: Commit** `feat(launcher): network over USB and the gateway switch`. It is tried on the device with Task 12's kernel, and with Windows in the owner's session.

### Task 12: The logo, and a faster start

**Files:** Create `os/kernel/logo.py` (makes the picture from the skin's `loading.png`: 320x240, at most 224 colours), `os/tests/test_logo.py`. Modify `os/kernel/{config,build.sh}` (`CONFIG_LOGO`, our picture), `os/uboot/boot.cmd` (no `console=tty1`, `quiet loglevel=3 vt.global_cursor_default=0 fbcon=logo-pos:center,logo-count:1`), `os/versions.env` (`KERNEL_REVISION=gs11`), units of `gs-base`.

- [ ] **Step 1: Write the failing tests:** the kernel carries the picture and the options; the command line has no `console=tty1`, and has it again with `extra=console=tty1`; `gs-launcher` is not ordered after `network.target`, `gs-card` or `gs-setup`.
- [ ] **Step 2: Measure where the 19 seconds go** with `systemd-analyze plot` and `bootchart`-like timestamps from `launcher_speed.py`, and write the table into the findings before changing anything. Known candidates: the launcher waits for NetworkManager (13 to 15 s), `systemd-random-seed` 2.8 s, `systemd-journal-flush` 1.9 s, `e2scrub_reap` 2 s, `dpkg-db-backup` 1.4 s.
- [ ] **Step 3: Change one thing at a time,** keep what helps. Nothing that protects the card is removed: the checks of both parts, the journal, `gs-boot-ok`.
- [ ] **Step 4: On the device:** menu within 12 s of the kernel's start, three starts in a row; logo from the first picture until the menu, read with `grab.py`, also on HDMI if the owner has the TV at hand; the fallback to the previous kernel still works (repeat stage 1's broken kernel test).
- [ ] **Step 5: Commit** `feat: show the logo while starting, and start faster`

### Task 13: Image, documents, the owner's session

**Files:** Create `docs/os/stage-3-findings.md`, `stage-3-decisions.md`, `stage-3-checklist.md`. Modify `README.md`, `os/README.md`, `os/image/README-CARD.txt` (skins, pictures, favourites), the design where a finding changes it, with a note.

- [ ] **Step 1: Build from nothing** (`os/out` moved aside, the signing key kept), run everything. Expected: all pass, 0 skipped, system part below 70 % full.
- [ ] **Step 2: Independent review** of the whole branch by a fresh reviewer on the most capable model, before the owner's session. Critical and important findings are fixed test first.
- [ ] **Step 3: OWNER, session 2** (20 minutes), as an update of their card, so nothing is lost: the logo, every Settings page opened once, Wi-Fi with a wrong and the right password, the headset paired and forgotten, USB network with Windows 11, the screen going dark and waking, one language with other letters, switching off.
- [ ] **Step 4: Commit** `docs: finish stage 3`, then superpowers:finishing-a-development-branch. No push.

## What the design asks for, and where it is

| Design | Here |
| --- | --- |
| Home, icon row, title bar, footer | Tasks 2, 4; missing entries with stage 4 (Decision 1) |
| Retro Games: favourites, rescan, delete, subfolders, pictures | Task 5 |
| Airplane, Sound, Brightness, Storage, Time zone, Languages, Notifications, Buttons, Skins, About | Task 7 |
| Power options, Power off | Task 6 |
| Wi-Fi, Bluetooth | Tasks 8, 9 |
| Update, RetroArch cores | Task 10 |
| Gateway, network over USB | Task 11 |
| Ten languages, on-screen keyboard, status bar | Tasks 1, 2, 7 |
| Volume keys everywhere, low battery, power light | Tasks 3, 6 |
| Konami code screen | Task 2 (`app.py`), shows who made the old and the new launcher |
| Logo from power-on until the menu | Task 12 (from the moment the screen works; before that it is dark, as the bootloader cannot drive it) |
| Themes with the same folders and `config.ini` | Tasks 1, 7 |
| Menu entries the user added, old paths pointed at ours | Task 4 |
| Programs built for 0.5, one-window compositor | Stage 4, with Indie Games |
| Hold MENU for three seconds ends anything | Stays in the starter (Task 4), which knows the program it has to end |
| Automatic tests with pictures of each page | Tasks 2 to 10 |
| Battery features on a real battery | Tests only: the owner's unit has none. Listed as untested |
