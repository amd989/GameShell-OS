"""Stage 4b: programs of Home that are not games of a list (os/games/gsgames/apps.py), started like games."""
import os
import signal
import struct
import time

import pytest

from gsgames import apps, play as P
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


@pytest.mark.parametrize("cage", ["wayland", "x11"])
def test_run_app_in_cage_wraps_the_command(tmp_path, ran, cage):
    put(tmp_path / "games/Bean/bean")
    row = App("bean", "Bean", ("{found}/bean",), needs=("bean",), folder="Bean", cage=cage)
    P.run_app(row, tmp_path, tmp_path)
    argv = ran[0].argv
    assert argv[0] == "cage" and argv[argv.index("--") + 1:] == [str(tmp_path / "games/Bean/bean")]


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
    for program in ("chocolate-doom", "freedm", "love", "retroarch", "cage", "xwayland", "cog"):
        assert program in depends
    assert "gs-app-%s" in build and "emulators/apps.tsv" in build
    image = (SRC / "image/build.sh").read_text()
    assert "gs-apps_${APPS_VERSION}_all.deb" in image and "gs-app-*.deb" in image
