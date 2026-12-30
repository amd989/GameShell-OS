"""Stage 4b: programs of Home that are not games of a list (os/games/gsgames/apps.py), started like games."""
import os
import re
import subprocess
import signal
import struct
import time

import pytest

from gsgames import apps, extras, play as P
from gsgames.apps import App

BEAN = App("bean", "Bean", ("{found}/bean",), needs=("bean",), folder="Bean", copy="apps/Menu/60_Utils/02_Bean")


def put(path, text="", mode=0o755):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)
    return path


def test_where_finds_the_program_in_its_folder(tmp_path):
    put(tmp_path / "games/Bean/bean")
    assert apps.where(BEAN, tmp_path) == tmp_path / "games/Bean"


def test_where_finds_the_program_one_folder_down(tmp_path):
    """0.5's folder copied as it is: games/Bean/02_Bean/bean."""
    put(tmp_path / "games/Bean/02_Bean/bean")
    assert apps.where(BEAN, tmp_path) == tmp_path / "games/Bean/02_Bean"


def test_where_wants_every_file(tmp_path):
    two = App("x", "X", ("{found}/a",), needs=("a", "b"), folder="X")
    put(tmp_path / "games/X/a")
    assert apps.where(two, tmp_path) is None
    put(tmp_path / "games/X/b")
    assert apps.where(two, tmp_path) == tmp_path / "games/X"


def test_missing_says_what_to_copy_and_where(tmp_path):
    (tmp_path / "games").mkdir()
    assert apps.missing(BEAN, tmp_path) == "Copy %s from your 0.5 card into games/%s on the GAMES drive." % ("apps/Menu/60_Utils/02_Bean", "Bean")
    put(tmp_path / "games/Bean/bean")
    assert apps.missing(BEAN, tmp_path) == ""


def test_a_card_without_its_games_part(tmp_path):
    assert apps.missing(BEAN, tmp_path / "nothing") == "The games part of the card is not there."


def test_a_row_that_needs_nothing_is_never_missing(tmp_path):
    assert apps.missing(App("c", "C", ("commander",)), tmp_path / "nothing") == ""


@pytest.fixture
def ran(monkeypatch, tmp_path):
    seen = []

    def fake(c):
        seen.append(c)
        return 0, 5.0, type("M", (), {"killed": False, "asked": False, "pressed": False})()
    monkeypatch.setattr(P, "_run", fake)
    monkeypatch.setattr(P, "_environment", lambda: {"AUDIODEV": "default"})
    return seen


def test_run_app_starts_the_command_in_its_folder_with_the_sound_environment(tmp_path, ran):
    put(tmp_path / "games/Bean/bean")
    row = App("bean", "Bean", ("{found}/bean", "-x"), needs=("bean",), folder="Bean", env={"A": "1"})
    assert P.run_app(row, tmp_path, tmp_path / "home") == P.Outcome(True, "")
    c = ran[0]
    assert c.argv == [str(tmp_path / "games/Bean/bean"), "-x"] and c.cwd == tmp_path / "games/Bean"
    assert c.env["AUDIODEV"] == "default" and c.env["A"] == "1" and c.group


def test_run_app_fills_in_the_games_folder_and_home(tmp_path, ran):
    row = App("tic80", "TIC-80", ("tic80", "{games}/TIC-80"), home="{home}/.local/share/tic")
    P.run_app(row, tmp_path, tmp_path / "home")
    assert ran[0].argv == ["tic80", str(tmp_path / "games/TIC-80")] and ran[0].cwd == tmp_path / "home/.local/share/tic"
    assert (tmp_path / "home/.local/share/tic").is_dir()


def test_tic80_gets_its_cartridge_folder_on_a_new_card(tmp_path, ran):
    # TIC-80 says "is not a folder" and stops when --fs names nothing (seen on the device)
    assert P.run_app(apps.APPS["tic80"], tmp_path, tmp_path / "home") == P.Outcome(True, "")
    assert "--fs=%s" % (tmp_path / "games/TIC-80") in ran[0].argv
    assert (tmp_path / "games/TIC-80").is_dir()


@pytest.mark.parametrize("cage", ["wayland", "x11"])
def test_run_app_in_cage_wraps_the_command(tmp_path, ran, cage):
    put(tmp_path / "games/Bean/bean")
    row = App("bean", "Bean", ("{found}/bean",), needs=("bean",), folder="Bean", cage=cage)
    P.run_app(row, tmp_path, tmp_path)
    argv = ran[0].argv
    assert argv[0] == "cage" and argv[argv.index("--") + 1:] == ["gs-fit", str(tmp_path / "games/Bean/bean")]


def test_cage_takes_the_screen_without_a_login_session(tmp_path, ran, monkeypatch):
    monkeypatch.setattr(P, "_environment", lambda: {"SDL_VIDEODRIVER": "kmsdrm", "SDL_RENDER_DRIVER": "opengles2"})
    # the launcher has no session: cage's libseat waited 10 s for one, ignored the end, and never drew (seen on the device)
    put(tmp_path / "games/Planet-Busters/planet_busters")
    P.run_app(apps.APPS["planet-busters"], tmp_path, tmp_path)
    assert ran[0].argv[0] == "cage" and ran[0].env["LIBSEAT_BACKEND"] == "noop"
    # inside cage SDL draws through X11 or Wayland, not on the bare screen ("video system not initialized")
    assert "SDL_VIDEODRIVER" not in ran[0].env and "SDL_RENDER_DRIVER" not in ran[0].env
    P.run_app(apps.APPS["tic80"], tmp_path, tmp_path)
    assert "LIBSEAT_BACKEND" not in ran[1].env and ran[1].env["SDL_VIDEODRIVER"] == "kmsdrm"


def test_gsp_pages_may_read_their_own_files(tmp_path, ran):
    """GSPLauncher reads GSPGames/menu.json from its page: WebKit refuses that by default, and the list said EMPTY
    (seen on the device). 0.5's nwjs allowed it."""
    put(tmp_path / "games/GSP/index.html")
    P.run_app(apps.APPS["gsplauncher"], tmp_path, tmp_path)
    argv = ran[0].argv
    assert argv[argv.index("--") + 1:] == ["gs-fit", "cog", "--allow-file-access-from-file-urls=true", "file://%s/index.html" % (tmp_path / "games/GSP")]


def screen(tmp_path, monkeypatch, which):
    put(tmp_path / "cmdline", "console=ttyS0 quiet gs.video=%s\n" % which)
    monkeypatch.setenv("GS_CMDLINE", str(tmp_path / "cmdline"))


@pytest.mark.parametrize("which, caged", [("hdmi", True), ("lcd", False)])
def test_love_goes_into_cage_on_a_tv(tmp_path, ran, monkeypatch, which, caged):
    """On a TV LÖVE's 320x240 took a corner of a 640x480 mode; in cage gs-fit shows it twice as big."""
    screen(tmp_path, monkeypatch, which)
    put(tmp_path / "games/No.909/no-909.love")
    P.run_app(apps.APPS["no909"], tmp_path, tmp_path)
    argv = ran[0].argv
    assert (argv[:3] == ["cage", "--", "gs-fit"]) == caged and argv[-2:] == ["love", str(tmp_path / "games/No.909/no-909.love")]
    assert ran[0].group


@pytest.mark.parametrize("which, caged", [("hdmi", True), ("lcd", False)])
def test_love_games_of_a_list_go_into_cage_on_a_tv(tmp_path, monkeypatch, which, caged):
    screen(tmp_path, monkeypatch, which)
    c = P.own_command("love", tmp_path / "games/Love2D/No.909.love", tmp_path)
    assert (c.argv[:3] == ["cage", "--", "gs-fit"]) == caged and c.argv[-2:] == ["love", str(tmp_path / "games/Love2D/No.909.love")]
    assert c.env["LOVE_GRAPHICS_USE_OPENGLES"] == "1" and c.group == caged
    assert ("LIBSEAT_BACKEND" in c.env) == caged and ("SDL_VIDEODRIVER" in c.env) != caged


@pytest.mark.parametrize("which, asked", [("hdmi", ["--output HDMI-A-1 --mode 640x480 --scale 2"]), ("lcd", [])])
def test_gs_fit_shows_the_gameshell_picture_twice_as_big_on_a_tv(tmp_path, which, asked):
    """Inside cage: on a TV the screen goes to 640x480 shown twice as big, a program's 320x240 fills it."""
    put(tmp_path / "cmdline", "quiet gs.video=%s\n" % which)
    put(tmp_path / "bin/wlr-randr", '#!/bin/sh\n[ $# -eq 0 ] && { echo \'HDMI-A-1 "ASUS (HDMI-A-1)"\'; echo "  Enabled: yes"; exit 0; }\n'
                                   'echo "$*" >> %s\n' % (tmp_path / "asked"))
    env = dict(os.environ, PATH="%s:%s" % (tmp_path / "bin", os.environ["PATH"]), GS_CMDLINE=str(tmp_path / "cmdline"))
    r = subprocess.run([str(SRC / "games/files/usr/bin/gs-fit"), "echo", "ran"], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "ran"
    assert ((tmp_path / "asked").read_text().splitlines() if (tmp_path / "asked").exists() else []) == asked


def test_gs_fit_runs_the_program_also_when_the_screen_cannot_be_changed(tmp_path):
    put(tmp_path / "cmdline", "gs.video=hdmi\n")
    put(tmp_path / "bin/wlr-randr", "#!/bin/sh\necho failed to connect to display >&2\nexit 1\n")
    env = dict(os.environ, PATH="%s:%s" % (tmp_path / "bin", os.environ["PATH"]), GS_CMDLINE=str(tmp_path / "cmdline"))
    r = subprocess.run([str(SRC / "games/files/usr/bin/gs-fit"), "echo", "ran"], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "ran"


def test_run_app_refuses_when_files_are_missing(tmp_path, ran):
    (tmp_path / "games").mkdir()
    assert P.run_app(BEAN, tmp_path, tmp_path) == P.Outcome(False, apps.missing(BEAN, tmp_path)) and not ran


# ---- MENU ends the whole program, also what it started (cage and what runs in it)
@pytest.fixture
def keypad(tmp_path, monkeypatch):
    pipe = tmp_path / "event0"
    os.mkfifo(pipe)
    monkeypatch.setattr(P, "keypads", lambda: [pipe])
    monkeypatch.setattr(P, "HOLD", 0.3)
    monkeypatch.setattr(P, "LOG", tmp_path / "log")
    monkeypatch.setattr(P, "_environment", lambda: dict(os.environ))
    fd = os.open(pipe, os.O_RDWR)
    yield lambda down: os.write(fd, struct.pack("LLHHi", 0, 0, 1, 1, down))
    os.close(fd)


def test_menu_hold_ends_cage_and_what_runs_in_it(tmp_path, keypad, monkeypatch):
    """A stand-in for cage that starts its program and ignores SIGTERM itself, as a compositor waiting for its
    client may: holding MENU must leave nothing of the tree running (Review Focus 4)."""
    pids = tmp_path / "pids"
    put(tmp_path / "bin/cage", '#!/bin/sh\ntrap "" TERM\nshift\n"$@" &\necho $! >> %s\necho $$ >> %s\nwait\nwait\n' % (pids, pids))
    put(tmp_path / "games/X/game", "#!/bin/sh\ntrap '' TERM\nsleep 60\n")
    monkeypatch.setenv("PATH", "%s:%s" % (tmp_path / "bin", os.environ["PATH"]))
    row = App("x", "X", ("{found}/game",), needs=("game",), folder="X", cage="wayland")
    import threading

    def hold():
        while not pids.exists() or len(pids.read_text().split()) < 2:
            time.sleep(0.02)
        keypad(1)
    threading.Thread(target=hold, daemon=True).start()
    t = time.monotonic()
    outcome = P.run_app(row, tmp_path, tmp_path)
    assert time.monotonic() - t < 5 and outcome.ok
    time.sleep(0.2)
    for pid in map(int, pids.read_text().split()):
        assert not running(pid)


def running(pid):
    """A process that ended but was not collected yet (a zombie) counts as gone."""
    try:
        state = open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()[0]
    except OSError:
        return False
    return state != "Z"


# ---- how they are built and packed (Task 4)
from conftest import SRC


def names(list_):
    return {l.split("\t")[0] for l in (SRC / "emulators" / list_).read_text().splitlines() if l and l[0] != "#"}


def test_apps_are_not_emulators():
    """Programs of Home are gs-app- packages: the games package and Settings > RetroArch cores leave them out."""
    assert names("apps.tsv") and not names("apps.tsv") & names("sources.tsv")
    games = (SRC / "games/build.sh").read_text()
    assert "apps.tsv" not in games and "gs-app-" not in games


def test_gs_apps_brings_every_app_and_debians_programs():
    build = (SRC / "apps/build.sh").read_text()
    depends = next(l for l in build.splitlines() if l.startswith("Depends:"))
    for program in ("chocolate-doom", "freedm", "love", "retroarch", "cage", "xwayland", "cog", "wlr-randr"):
        assert program in depends
    assert "gs-app-%s" in build and "emulators/apps.tsv" in build
    image = (SRC / "image/build.sh").read_text()
    assert "gs-apps_${APPS_VERSION}_all.deb" in image and "gs-app-*.deb" in image


# ---- Task 6: the rows of Home
MENU = SRC / "launcher/files/usr/share/gameshell/menu"
SHIPS = ("cavestory", "freedm", "tic80", "dinguxcommander", "opentyrian", "2048", "hurrican")
PLAYER_ADDS = ("planet-busters", "no909", "floppybird", "nyancat", "pico8", "gsplauncher")


def test_every_menu_app_has_a_row():
    ids = {f.read_text().strip() for f in MENU.rglob("*.app")}
    assert ids and ids == {i for i, a in apps.APPS.items() if not a.extra}
    assert all(apps.APPS[i].id == i for i in ids)


def test_an_extras_row_has_its_entry_in_that_package():
    # the package of the extra brings the .app file (its recipe), not the launcher
    for row in (a for a in apps.APPS.values() if a.extra):
        assert row.extra in extras.BY_ID and extras.BY_ID[row.extra].built, row.id
        assert "echo %s > " % row.id in (SRC / "emulators/recipes" / (row.extra + ".sh")).read_text(), row.id


def test_shipped_rows_need_nothing_from_the_player():
    for i in SHIPS:
        row = apps.APPS[i]
        assert not row.needs or row.fetch, i


def test_player_rows_say_what_to_copy(tmp_path):
    (tmp_path / "games").mkdir()
    for i in PLAYER_ADDS:
        row = apps.APPS[i]
        assert row.needs and row.copy and row.folder, i
        assert apps.missing(row, tmp_path) == apps.COPY % (row.copy, row.folder), i


def test_every_shipped_row_writes_where_it_may():
    """Review focus 5: a program runs, and writes, in the player's home or in its own folder on the GAMES drive."""
    for row in apps.APPS.values():
        assert "/usr" not in row.home, row.id
        own = "{games}/%s" % (row.folder or row.name)       # TIC-80's cartridges
        assert row.home.startswith(("{home}", "{found}", own)) or (not row.home and row.needs), row.id


def test_first_settings_keep_the_players_own(tmp_path, monkeypatch):
    monkeypatch.setattr(apps, "SETTINGS", tmp_path / "share")
    put(tmp_path / "share/freedm/.local/share/chocolate-doom/default.cfg", "ours")
    put(tmp_path / "share/freedm/.local/share/chocolate-doom/chocolate-doom.cfg", "ours too")
    put(tmp_path / "home/.local/share/chocolate-doom/default.cfg", "the player's")
    apps.first_settings(apps.APPS["freedm"], tmp_path / "home")
    assert (tmp_path / "home/.local/share/chocolate-doom/default.cfg").read_text() == "the player's"
    assert (tmp_path / "home/.local/share/chocolate-doom/chocolate-doom.cfg").read_text() == "ours too"


def test_first_settings_of_a_row_without_any(tmp_path, monkeypatch):
    monkeypatch.setattr(apps, "SETTINGS", tmp_path / "share")
    apps.first_settings(apps.APPS["tic80"], tmp_path / "home")
    assert not (tmp_path / "home").exists()


def test_love_gets_gles(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "_environment", lambda: {})
    c = P.own_command("love", tmp_path / "game.love", tmp_path)
    assert c.argv == ["love", str(tmp_path / "game.love")] and c.env["LOVE_GRAPHICS_USE_OPENGLES"] == "1"
    assert "LOVE_GRAPHICS_USE_OPENGLES" not in P.own_command("other -x", tmp_path / "g", tmp_path).env
    assert apps.APPS["no909"].env["LOVE_GRAPHICS_USE_OPENGLES"] == "1"


def test_pico8_starts_again_in_cage_when_kms_fails(tmp_path, monkeypatch):
    put(tmp_path / "games/PICO-8/pico8_dyn")
    seen, codes = [], [(1, 0.5), (0, 30.0)]

    def fake(c):
        seen.append(c)
        code, seconds = codes.pop(0)
        return code, seconds, type("M", (), {"killed": False, "asked": False, "pressed": False})()
    monkeypatch.setattr(P, "_run", fake)
    monkeypatch.setattr(P, "_environment", lambda: {})
    assert P.run_app(apps.APPS["pico8"], tmp_path, tmp_path / "home") == P.Outcome(True, "")
    assert seen[0].argv[0] != "cage" and seen[1].argv[0] == "cage"


def test_a_program_that_runs_is_not_started_again(tmp_path, ran):
    put(tmp_path / "games/PICO-8/pico8_dyn")
    P.run_app(apps.APPS["pico8"], tmp_path, tmp_path / "home")
    assert len(ran) == 1


def test_retroarch_rows_start_the_core_with_the_games_run_config(tmp_path, ran, monkeypatch):
    monkeypatch.setattr(P, "CORES", tmp_path / "cores")
    monkeypatch.setattr(P, "TEMPLATE", put(tmp_path / "retroarch.cfg", ""))
    put(tmp_path / "cores/chailove_libretro.so"); put(tmp_path / "cores/2048_libretro.so")
    put(tmp_path / "games/FloppyBird/FloppyBird.chailove")
    assert P.run_app(apps.APPS["floppybird"], tmp_path, tmp_path / "home") == P.Outcome(True, "")
    argv = ran[0].argv
    assert argv[0] == "retroarch" and "--appendconfig" in argv
    assert argv[argv.index("-L") + 1].endswith("/chailove_libretro.so")
    assert argv[-1] == str(tmp_path / "games/FloppyBird/FloppyBird.chailove")
    assert (tmp_path / "saves/FloppyBird").is_dir()
    P.run_app(apps.APPS["2048"], tmp_path, tmp_path / "home")
    assert ran[1].argv[-1].endswith("/2048_libretro.so")


def test_a_retroarch_row_without_its_core(tmp_path, ran, monkeypatch):
    monkeypatch.setattr(P, "CORES", tmp_path / "cores")
    r = P.run_app(apps.APPS["2048"], tmp_path, tmp_path / "home")
    assert not r.ok and "not installed (2048)" in r.message and not ran


def test_hurrican_runs_in_the_players_home(tmp_path, ran):
    """It writes Game_Log.txt where it starts; its data stays in /usr."""
    P.run_app(apps.APPS["hurrican"], tmp_path, tmp_path / "home")
    c = ran[0]
    assert str(c.cwd).startswith(str(tmp_path / "home")) and "--pathdata" in c.argv


def cavestory(tmp_path):
    """gs-cavestory with a pretend NXEngine: nxextract writes data/stage.dat, the game says where its files are."""
    nx = tmp_path / "nx"
    put(nx / "nxextract", "#!/bin/sh\necho once >> extracted\nmkdir -p data; touch data/stage.dat\n")
    put(nx / "nxengine-evo", "#!/bin/sh\nreadlink -f \"$XDG_DATA_HOME/nxengine\"\n")
    env = dict(os.environ, GS_NXENGINE=str(nx), HOME=str(tmp_path / "home"))
    return lambda found: subprocess.run([str(SRC / "games/files/usr/bin/gs-cavestory"), str(found)], env=env, capture_output=True, text=True)


def test_cave_story_is_extracted_once_and_found_by_the_engine(tmp_path):
    game = tmp_path / "games/nxengine/cavestory"
    put(game / "Doukutsu.exe")
    run = cavestory(tmp_path)
    first, second = run(game), run(game)
    assert first.returncode == 0 and second.returncode == 0
    assert (game / "extracted").read_text() == "once\n"
    assert first.stdout.strip() == str(game)


@pytest.mark.parametrize("screen, size", [("gs.video=hdmi", "9"), ("gs.video=lcd", "1"), ("", "1")])
def test_cave_story_starts_at_the_size_of_the_screen(tmp_path, screen, size):
    # On a TV (1280x720) its 320x240 went into a corner of a 640x480 mode; entry 9 is its own "1280x720", 3x
    game = tmp_path / "games/nxengine/cavestory"
    put(game / "Doukutsu.exe"); put(game / "data/stage.dat")
    put(tmp_path / "nx/nxengine-evo", "#!/bin/sh\necho \"$GS_NXENGINE_RESOLUTION\"\n")
    put(tmp_path / "cmdline", "console=ttyS0 quiet %s\n" % screen)
    env = dict(os.environ, GS_NXENGINE=str(tmp_path / "nx"), HOME=str(tmp_path / "home"), GS_CMDLINE=str(tmp_path / "cmdline"))
    r = subprocess.run([str(SRC / "games/files/usr/bin/gs-cavestory"), str(game)], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == size


def test_cave_story_of_05_needs_no_extracting(tmp_path):
    game = tmp_path / "games/nxengine/cavestory"
    put(game / "Doukutsu.exe"); put(game / "data/stage.dat")
    assert cavestory(tmp_path)(game).returncode == 0 and not (game / "extracted").exists()


# ---- DevilutionX (an extra)
def test_diabdat_is_found_in_the_letters_windows_gave_it(tmp_path):
    row = apps.APPS["devilutionx"]
    put(tmp_path / "games/DevilutionX/DIABDAT.MPQ")
    assert apps.missing(row, tmp_path) == "" and apps.where(row, tmp_path) == tmp_path / "games/DevilutionX"


def test_without_diabdat_devilutionx_says_where_it_goes(tmp_path):
    (tmp_path / "games/DevilutionX").mkdir(parents=True)
    row = apps.APPS["devilutionx"]
    assert apps.missing(row, tmp_path) == "Put DIABDAT.MPQ into games/DevilutionX on the GAMES drive."
    assert row.drop and extras.BY_ID["devilutionx"].drops == {"mpq": "DevilutionX"}


def devilutionx(tmp_path):
    """gs-devilutionx with a pretend DevilutionX: the tool says which files it got and makes diabdat/, the game says
    where it looks."""
    dx = tmp_path / "dx"
    put(dx / "unpack_and_minify_mpq", "#!/bin/sh\n[ \"$1\" = --output-dir ] || exit 2\nout=$2; shift 2\n"
        "for f; do basename \"$f\"; done >> \"$HOME/unpacked\"\nmkdir -p \"$out/diabdat\"\n")
    put(dx / "devilutionx", "#!/bin/sh\necho \"$@\"\n")
    env = dict(os.environ, GS_DEVILUTIONX=str(dx), HOME=str(tmp_path))
    return lambda game: subprocess.run([str(SRC / "games/files/usr/bin/gs-devilutionx"), str(game), str(tmp_path / "saves/DevilutionX")],
                                       env=env, capture_output=True, text=True)


def test_devilutionx_unpacks_once_and_again_for_a_new_file(tmp_path):
    game = tmp_path / "games/DevilutionX"
    put(game / "DIABDAT.MPQ", "diablo")
    run = devilutionx(tmp_path)
    first, second = run(game), run(game)
    assert first.returncode == 0 and second.returncode == 0, first.stderr
    assert (tmp_path / "unpacked").read_text() == "diabdat.mpq\n"       # the tool knows lower-case names only
    assert first.stdout.split() == ["--data-dir", str(game / "unpacked"), "--save-dir", str(tmp_path / "saves/DevilutionX")]
    assert (game / "unpacked/diabdat").is_dir() and (tmp_path / "saves/DevilutionX").is_dir()
    put(game / "hellfire.mpq", "hellfire")
    assert run(game).returncode == 0
    assert (tmp_path / "unpacked").read_text() == "diabdat.mpq\ndiabdat.mpq\nhellfire.mpq\n"


def test_devilutionx_unpacks_again_with_a_new_tool(tmp_path):
    # a fixed tool must not leave a player with what an older one unpacked (seen: sounds left out, 2026-12-27)
    game = tmp_path / "games/DevilutionX"
    put(game / "DIABDAT.MPQ", "diablo")
    run = devilutionx(tmp_path)
    assert run(game).returncode == 0 and run(game).returncode == 0
    tool = tmp_path / "dx/unpack_and_minify_mpq"
    put(tool, tool.read_text() + "# a newer one\n")
    assert run(game).returncode == 0
    assert (tmp_path / "unpacked").read_text() == "diabdat.mpq\ndiabdat.mpq\n"


def test_devilutionx_does_not_start_on_a_half_unpack(tmp_path):
    # the old unpacked/ goes first, since the drive seldom holds two (518 MB left beside 912 MB on the owner's device)
    game = tmp_path / "games/DevilutionX"
    put(game / "DIABDAT.MPQ", "diablo")
    run = devilutionx(tmp_path)
    assert run(game).returncode == 0
    put(game / "hellfire.mpq", "broken")
    put(tmp_path / "dx/unpack_and_minify_mpq", "#!/bin/sh\nmkdir -p \"$2/diabdat\"\nexit 1\n")
    r = run(game)
    assert r.returncode != 0 and "--data-dir" not in r.stdout and not (game / "unpacked").exists()
    put(tmp_path / "dx/unpack_and_minify_mpq", "#!/bin/sh\nmkdir -p \"$2/diabdat\"\n")
    assert run(game).returncode == 0 and (game / "unpacked/diabdat").is_dir()


def test_the_launcher_knows_when_diablos_files_must_be_unpacked(tmp_path, monkeypatch):
    # "Launching" stood there for minutes, and the owner took it for a crash (2026-12-29)
    game, row = tmp_path / "games/DevilutionX", apps.APPS["devilutionx"]
    put(game / "DIABDAT.MPQ", "diablo")
    run = devilutionx(tmp_path)
    monkeypatch.setenv("GS_DEVILUTIONX", str(tmp_path / "dx"))
    monkeypatch.setenv("PATH", "%s:%s" % (SRC / "games/files/usr/bin", os.environ["PATH"]))
    said = "Unpacking Diablo's files. This takes a few minutes, only once."
    assert apps.opening(row, tmp_path) == said
    assert not (tmp_path / "unpacked").exists() and not (tmp_path / "saves").exists()       # asking changes nothing
    assert run(game).returncode == 0
    assert apps.opening(row, tmp_path) == ""
    put(game / "hellfire.mpq", "hellfire")
    assert apps.opening(row, tmp_path) == said


def test_other_programs_have_nothing_to_say_before_they_start(tmp_path, monkeypatch):
    assert [a.id for a in apps.APPS.values() if a.opening] == ["devilutionx"]
    assert apps.opening(apps.APPS["2048"], tmp_path) == ""
    monkeypatch.setenv("PATH", str(tmp_path))           # the starter is not there: the start itself says what is wrong
    put(tmp_path / "games/DevilutionX/diabdat.mpq", "diablo")
    assert apps.opening(apps.APPS["devilutionx"], tmp_path) == ""


def test_opentyrian_starts_on_the_whole_screen(tmp_path, monkeypatch):
    # its own default is a 640x400 window, which stays black on the bare screen (seen on the device)
    monkeypatch.setattr(apps, "SETTINGS", SRC / "games/files/usr/share/gameshell/apps")
    apps.first_settings(apps.APPS["opentyrian"], tmp_path)
    cfg = (tmp_path / ".config/opentyrian/opentyrian.cfg").read_text()
    assert "section 'video'\n" in cfg and "\titem 'fullscreen' '0'\n" in cfg and "\titem 'scaler' 'None'\n" in cfg


def test_bean_is_left_out():
    # owner, 2026-12-16: "maybe we keep it out" (closed, gone upstream, and does not start on this Debian)
    assert "bean" not in apps.APPS and not list(MENU.rglob("*Bean*"))


def test_opentyrian_fires_with_a(tmp_path, monkeypatch):
    # The build turns A into Enter, B into Escape, X/Y into the sidekick keys: its menus know only Enter and Escape.
    # Its saved keys win over its defaults, so the keys are in the first settings: A fire, SELECT change fire.
    monkeypatch.setattr(apps, "SETTINGS", SRC / "games/files/usr/share/gameshell/apps")
    apps.first_settings(apps.APPS["opentyrian"], tmp_path)
    cfg = (tmp_path / ".config/opentyrian/opentyrian.cfg").read_text()
    for key, name in (("fire", "Return"), ("change fire", "Space"), ("left sidekick", "Left Ctrl"), ("right sidekick", "Left Alt")):
        assert "\titem '%s' '%s'\n" % (key, name) in cfg.split("section 'keyboard'\n")[1]


def test_a_chocodm_game_gets_the_keypads_doom_keys(tmp_path, monkeypatch):
    # Started before FreeDM, Chocolate Doom wrote its own keys (fire on Ctrl), which FreeDM then kept (the final review)
    import re
    monkeypatch.setattr(apps, "SETTINGS", SRC / "games/files/usr/share/gameshell/apps")
    P.own_command("chocolate-doom -iwad", tmp_path / "games/ChocoDM/mine.wad", tmp_path / "home")
    cfg = (tmp_path / "home/.local/share/chocolate-doom/default.cfg").read_text()
    assert re.search(r"^key_fire\s+36$", cfg, re.M)


def test_cave_story_takes_the_size_of_the_screen_also_after_a_save():
    # nxengine-evo writes its settings, size included, at every save: one save on a TV made it 1280x720 on the GameShell
    recipe = (SRC / "emulators/recipes/nxengine-evo.sh").read_text()
    assert re.search(r"input_set_mappings\(settings->input_mappings\);.*GS_NXENGINE_RESOLUTION", recipe)


# ---- Warehouse's games (stage 4b part 3)
def test_a_pico8_cart_runs_in_pico8(tmp_path, ran):
    put(tmp_path / "games/PICO-8/pico-8/pico8_dyn")
    cart = tmp_path / "home/.lexaloffle/pico-8/carts/du-pk.p8.png"
    assert P.run_cart("pico8", cart, tmp_path, tmp_path / "home") == P.Outcome(True, "")
    assert ran[0].argv == [str(tmp_path / "games/PICO-8/pico-8/pico8_dyn"), "-run", str(cart)]


def test_a_pico8_cart_without_pico8_says_where_to_drop_it(tmp_path, ran):
    o = P.run_cart("pico8", tmp_path / "c.p8.png", tmp_path, tmp_path / "home")
    assert not o.ok and o.message.startswith("PICO-8 is not here yet.") and ran == []


def test_a_tic80_cart_runs_in_tic80(tmp_path, ran):
    cart = tmp_path / "games/TIC-80/robot_finally02.tic"
    assert P.run_cart("tic80", cart, tmp_path, tmp_path / "home") == P.Outcome(True, "")
    assert str(cart) in ran[0].argv and "--fullscreen" in ran[0].argv and not any(a.startswith("--cmd") for a in ran[0].argv)


def test_a_love_game_runs_through_love(tmp_path, ran):
    love = tmp_path / "games/Warehouse/Robo/Robo.love"
    put(love)
    assert P.run_love(love, "Robo") == P.Outcome(True, "")
    assert ran[0].argv[-1] == str(love) and ran[0].env["LOVE_GRAPHICS_USE_OPENGLES"] == "1" and ran[0].cwd == love.parent


# ---- PICO-8's keys (owner, 2026-12-16): A and B of the keypad type J and K; PICO-8 listens to Z and X
def config(home):
    return home / ".lexaloffle/pico-8/config.txt"


def test_pico8_gets_the_keypads_a_and_b(tmp_path):
    apps.pico8_keys(tmp_path)
    assert config(tmp_path).read_text() == apps.KEYS + "\n"


def test_pico8_keys_replace_only_all_zeros(tmp_path):
    put(config(tmp_path), "// :: Video Settings\nwindow_size 0 0\nbutton_keys 0 0 0 0 0 0 0 0 0 0 0 0 0\nvolume 256\n")
    apps.pico8_keys(tmp_path)
    assert config(tmp_path).read_text() == "// :: Video Settings\nwindow_size 0 0\n%s\nvolume 256\n" % apps.KEYS


def test_pico8_keys_are_added_when_the_line_is_missing(tmp_path):
    put(config(tmp_path), "volume 256\n")
    apps.pico8_keys(tmp_path)
    assert config(tmp_path).read_text() == "volume 256\n%s\n" % apps.KEYS


def test_pico8_keeps_the_players_own_keys(tmp_path):
    put(config(tmp_path), "button_keys 0 0 0 0 29 27 0 0 0 0 0 0 0\n")
    apps.pico8_keys(tmp_path)
    assert config(tmp_path).read_text() == "button_keys 0 0 0 0 29 27 0 0 0 0 0 0 0\n"


def test_pico8_keys_are_set_before_it_starts(tmp_path, ran):
    put(tmp_path / "games/PICO-8/pico-8/pico8_dyn")
    P.run_app(apps.APPS["pico8"], tmp_path, tmp_path / "home")
    P.run_cart("pico8", tmp_path / "c.p8", tmp_path, tmp_path / "home")
    assert len(ran) == 2 and apps.KEYS in config(tmp_path / "home").read_text()
