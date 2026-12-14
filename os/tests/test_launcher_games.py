"""From the menu into a game and back."""
import os
import signal
import socket
import stat

import pytest

from launcher_kit import A, B, RIGHT, make
from conftest import OUT, SRC, run
from gsgames import play
from gsgames.play import Outcome
from gslauncher import main, menu
from gslauncher.alive import Alive
from gslauncher.page import Entry, IconPage


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("one"), Entry("two")]))
    a.did = []
    a.canvas.open = lambda: a.did.append("screen taken")
    a.canvas.close = lambda: a.did.append("screen given up")
    return a


def test_the_screen_is_given_up_before_the_game_and_taken_back_after(app):
    app.play(lambda: app.did.append("game") or Outcome(True, ""))
    assert app.did == ["screen given up", "game", "screen taken"] and not app.message


def test_the_message_of_a_failed_game_is_shown(app):
    app.play(lambda: Outcome(False, "Pong did not run."))
    assert app.message == "Pong did not run."


def test_a_starter_that_breaks_gives_the_screen_back(app):
    app.home.entries[1].do = lambda: app.play(lambda: 1 / 0)
    app.push(IconPage("Retro Games", [Entry("x", do=lambda: app.play(lambda: 1 / 0))]))
    app.press(A)
    assert app.did[-1] == "screen taken" and "did not work" in app.message and app.page is app.home


# ---- programs of the menu
def script(tmp_path, text):
    f = tmp_path / "my folder" / "my game.sh"
    f.parent.mkdir(exist_ok=True)
    f.write_text("#!/bin/bash\n" + text)
    return f


def test_a_program_runs_in_its_folder(tmp_path):
    assert play.run_program(script(tmp_path, 'pwd > where; echo "$SDL_VIDEODRIVER" >> where\n'), "My game") == Outcome(True, "")
    assert (tmp_path / "my folder/where").read_text().split("\n")[:2] == [str(tmp_path / "my folder"), "kmsdrm"]


def test_a_program_that_fails_says_so(tmp_path):
    o = play.run_program(script(tmp_path, "echo 'error: no such library' >&2; exit 3\n"), "My game")
    assert not o.ok and o.message.startswith("My game did not run.") and "no such library" in o.message


def test_a_program_that_is_gone(tmp_path):
    assert not play.run_program(tmp_path / "none.sh", "My game").ok


def test_the_users_own_core_and_program(tmp_path, monkeypatch):
    home, data = tmp_path / "home", tmp_path / "data"
    core = home / "apps/emulators/vecx_libretro.so"
    core.parent.mkdir(parents=True)
    core.touch()
    (data / "games/VECTREX").mkdir(parents=True)
    game = data / "games/VECTREX/a b.vec"
    game.touch()
    monkeypatch.setattr(play, "TEMPLATE", SRC / "games/files/usr/share/gameshell/retroarch.cfg")
    e = menu.Entry("Vectrex", "VECTREX", ("vec",), "core:vecx")
    assert str(core) in play.command(e, game, home, data).argv
    own = menu.Entry("Own", "VECTREX", ("vec",), "own:nice -n 1 /opt/emu")
    assert play.command(own, game, home, data).argv == ["nice", "-n", "1", "/opt/emu", str(game)]


# ---- starting
def test_everything_in_the_menu_can_be_opened(tmp_path):
    """Each .page names a module of ours with an open(app)."""
    pages = list((SRC / "launcher/files/usr/share/gameshell/menu").glob("*.page"))
    assert len(pages) >= 5
    for p in pages:
        assert callable(main.page(p.read_text().strip()).open)


def test_home_opens_folders_and_programs(app, tmp_path, monkeypatch):
    f = tmp_path / "users/21_Indie Games/02_Busters/Busters.sh"
    f.parent.mkdir(parents=True)
    f.write_text("")
    ran = []
    monkeypatch.setattr(play, "run_program", lambda path, name: ran.append((path, name)) or Outcome(True, ""))
    home = main.home([tmp_path / "users"])
    app.pages = []
    app.push(home)
    app.press(A)
    assert app.page.title == "Indie Games"
    app.press(A)
    assert ran == [(f, "Busters")]


def test_alive_tells_systemd(tmp_path, monkeypatch):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    s.bind(str(tmp_path / "n"))
    s.settimeout(2)
    a = Alive({"NOTIFY_SOCKET": str(tmp_path / "n")}, every=0.02)
    a.ready()
    assert s.recv(99) == b"READY=1"
    a.beat(), a.beat()
    assert s.recv(99) == b"WATCHDOG=1"
    with a.during_a_game():                         # the loop stands still, but nothing hangs
        assert s.recv(99) == b"WATCHDOG=1" and s.recv(99) == b"WATCHDOG=1"
    Alive({}).ready()                               # not started by systemd


def test_told_to_end(app):
    """The power button. In a game the starter waits for the game first (stage 2) and passes it on then."""
    old = signal.getsignal(signal.SIGTERM)
    try:
        main.listen(app)
        os.kill(os.getpid(), signal.SIGTERM)
        assert app.ending
    finally:
        signal.signal(signal.SIGTERM, old)


# ---- units
def unit(name):
    return (SRC / "launcher/files/usr/lib/systemd/system" / name).read_text()


def test_units():
    u = unit("gs-launcher.service")
    for line in ("User=cpi", "Restart=always", "StartLimitBurst=4", "RestartMode=direct", "StartLimitIntervalSec=300", "OnFailure=gs-list.service", "Type=notify", "WatchdogSec=20",
                 "DefaultDependencies=no", "WantedBy=sysinit.target", "Conflicts=shutdown.target"):
        assert line in u, line
    assert "PAMName" not in "\n".join(l for l in u.splitlines() if not l.startswith("#"))          # stage 2, decision 3
    after = " ".join(l for l in u.splitlines() if l.startswith(("After", "Wants", "Requires")))
    for slow in ("network", "gs-card", "gs-setup", "gs-sound", "bluetooth"):
        assert slow not in after
    assert "data.mount" in after            # only for the way down: the save of a running game is written before that part goes
    listing = (SRC / "games/files/usr/lib/systemd/system/gs-list.service").read_text()
    assert "[Install]" not in listing and "gs-launcher.service" in listing.split("Conflicts=")[1].splitlines()[0]


@pytest.mark.parametrize("package", ["base", "games", "launcher"])
def test_python_is_translated_once(tmp_path, package):
    """Python may not store it later: the files belong to root. Then every start translates everything again."""
    built = sorted((OUT / "packages").glob("gs-%s_*.deb" % package))
    if not built:
        pytest.skip("no packages yet")
    run("dpkg-deb", "-e", built[0], tmp_path)
    assert "py_compile" in (tmp_path / "postinst").read_text() or "compileall" in (tmp_path / "postinst").read_text()
    assert "__pycache__" in (tmp_path / "prerm").read_text()
