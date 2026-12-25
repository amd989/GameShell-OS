"""Starting a game, ending it, and saying what went wrong. Small scripts stand in for the emulators."""
import os
import shutil
import signal
import struct
import subprocess
import sys
import textwrap
import time
from pathlib import Path
import pytest
from conftest import SRC
from gsgames import play as P
from gsgames.systems import entry

TEMPLATE = SRC / "games/files/usr/share/gameshell/retroarch.cfg"


class Device:
    """A card with folders, and a RetroArch made of a few lines of Python."""
    def __init__(self, tmp, monkeypatch):
        self.home, self.data, self.out, self.tmp, self.patch = tmp / "home", tmp / "data", tmp / "out", tmp, monkeypatch
        for d in (self.home, self.data / "games", self.data / "bios", tmp / "cores"):
            d.mkdir(parents=True)
        for c in ("gpsp", "mgba", "bluemsx", "picodrive", "snes9x2005_plus"):
            (tmp / "cores" / (c + "_libretro.so")).touch()
        for k, v in dict(CORES=tmp / "cores", TEMPLATE=TEMPLATE, LOG=tmp / "log", QUICK=0.0, keypads=lambda: []).items():
            monkeypatch.setattr(P, k, v)
        self.retroarch("open(OUT, 'w').write('\\0'.join(sys.argv[1:]))")

    def retroarch(self, code):
        s = self.tmp / "retroarch"
        s.write_text("#!%s\nimport os, signal, sys, time\nOUT = %r\n%s\n" % (sys.executable, str(self.out), textwrap.dedent(code)))
        s.chmod(0o755)
        self.patch.setattr(P, "RETROARCH", str(s))

    def game(self, path):
        g = self.data / "games" / path
        g.parent.mkdir(parents=True, exist_ok=True)
        g.write_bytes(b"game")
        return g

    def play(self, name, path):
        return P.play(entry(name), self.game(path), self.home, self.data)


@pytest.fixture
def dev(tmp_path, monkeypatch):
    return Device(tmp_path, monkeypatch)


@pytest.mark.parametrize("name", ["a b.gba", "it's.gba", "$HOME.gba", "x [b1].gba", "n#1.gba", "é.gba", "-v.gba", "`id`;ls.gba"])
def test_names_arrive_unchanged(dev, name):
    assert dev.play("GPSP", "MGBA/" + name) == P.Outcome(True, "")
    args = dev.out.read_text().split("\0")
    assert args[-1] == str(dev.data / "games/MGBA" / name)
    assert args[args.index("-L") + 1] == str(dev.tmp / "cores/gpsp_libretro.so")


def test_saves_and_layout_reach_retroarch(dev):
    dev.game("MGBA/RPG/a.srm").write_bytes(b"old save")
    dev.play("MGBA", "MGBA/RPG/a.gba")
    args = dev.out.read_text().split("\0")
    one = Path(args[args.index("--appendconfig") + 1]).read_text()
    assert 'savefile_directory = "%s"' % (dev.data / "saves/MGBA/RPG") in one and 'input_player1_a = "j"' in one
    assert (dev.data / "saves/MGBA/RPG/a.srm").read_bytes() == b"old save"
    assert args[args.index("--config") + 1] == str(dev.home / ".config/retroarch/retroarch.cfg")


def test_programs_draw_and_sound_without_a_desktop(dev):
    dev.retroarch("open(OUT, 'w').write(' '.join(os.environ.get(k, '-') for k in ('SDL_VIDEODRIVER', 'SDL_RENDER_DRIVER', 'SDL_AUDIODRIVER', 'AUDIODEV', 'XDG_RUNTIME_DIR')))")
    dev.play("MGBA", "MGBA/a.gba")
    assert dev.out.read_text().startswith("kmsdrm opengles2 alsa plughw:0,0 /")           # no PipeWire here: straight to the chip


def test_retroarch_alone(dev):
    assert P.play(None, None, dev.home, dev.data).ok
    args = dev.out.read_text().split("\0")
    assert "--menu" in args and "-L" not in args


def test_term_reaches_the_emulator_once(dev):
    """The power button: systemd tells everybody in the group. RetroArch saves at the first TERM and gives up at the second."""
    dev.retroarch("""
        n = 0
        def term(*_):
            global n; n += 1
        signal.signal(signal.SIGTERM, term)
        open(OUT, 'w').write('ready')
        while not n: time.sleep(0.01)
        time.sleep(0.7)
        open(OUT, 'w').write('saved after %d' % n)""")
    g = dev.game("MGBA/a.gba")
    code = """if 1:
        import sys; sys.path[:0] = %r
        from pathlib import Path
        from gsgames import play as P
        from gsgames.systems import entry
        P.CORES, P.RETROARCH, P.TEMPLATE, P.LOG = Path(%r), %r, Path(%r), Path(%r)
        P.play(entry("MGBA"), Path(%r), Path(%r), Path(%r))
        print("went on")""" % ([str(SRC / "games")], str(P.CORES), P.RETROARCH, str(TEMPLATE), str(P.LOG), str(g), str(dev.home), str(dev.data))
    starter = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, start_new_session=True)
    for _ in range(500):
        if dev.out.exists() and dev.out.read_text() == "ready":
            break
        time.sleep(0.01)
    os.killpg(starter.pid, signal.SIGTERM)
    out, _ = starter.communicate(timeout=10)
    assert dev.out.read_text() == "saved after 1"
    assert starter.returncode == -signal.SIGTERM and out == b""      # it waited, then ended itself too


# ---- MENU
def menu(down):
    return struct.pack("LLHHi", 0, 0, 1, 1, down)        # EV_KEY, KEY_ESC


@pytest.fixture
def keypad(dev, tmp_path, monkeypatch):
    pipe = tmp_path / "event0"
    os.mkfifo(pipe)
    monkeypatch.setattr(P, "keypads", lambda: [pipe])
    monkeypatch.setattr(P, "HOLD", 0.4)
    fd = os.open(pipe, os.O_RDWR)
    yield lambda down: os.write(fd, menu(down))
    os.close(fd)


def press(keypad, dev, *steps):
    """Presses while the game runs: (wait, down) pairs, counted from when the stand-in is ready."""
    import threading

    def run():
        while not dev.out.exists():
            time.sleep(0.01)
        for wait, down in steps:
            time.sleep(wait)
            keypad(down)
    threading.Thread(target=run, daemon=True).start()


NORMAL = """
    def term(*_):
        open(OUT, 'w').write('told to end'); sys.exit(0)
    signal.signal(signal.SIGTERM, term)
    open(OUT, 'w').write('ready')
    time.sleep(1.2)
    open(OUT, 'w').write('ended by itself')"""


def test_hold_menu_ends_the_game(dev, keypad):
    dev.retroarch(NORMAL)
    press(keypad, dev, (0, 1), (0.1, 2))             # 2: still held, as the kernel repeats it
    assert dev.play("MGBA", "MGBA/a.gba") == P.Outcome(True, "") and dev.out.read_text() == "told to end"


def test_tap_menu_does_nothing_here(dev, keypad):
    dev.retroarch(NORMAL)
    press(keypad, dev, (0, 1), (0.3, 0), (0.1, 1), (0.3, 0))
    assert dev.play("MGBA", "MGBA/a.gba").ok and dev.out.read_text() == "ended by itself"


def test_a_game_that_does_not_react_is_killed(dev, keypad):
    dev.retroarch("signal.signal(signal.SIGTERM, signal.SIG_IGN); open(OUT, 'w').write('ready'); time.sleep(30)")
    press(keypad, dev, (0, 1))
    t = time.time()
    r = dev.play("MGBA", "MGBA/a.gba")
    assert time.time() - t < 5 and r.ok and "saved" in r.message


def test_quitting_at_once_is_not_a_failure(dev, keypad, monkeypatch):
    monkeypatch.setattr(P, "QUICK", 3.0)
    dev.retroarch("open(OUT, 'w').write('ready'); time.sleep(0.5)")
    press(keypad, dev, (0, 1), (0.05, 0))
    assert dev.play("MGBA", "MGBA/a.gba") == P.Outcome(True, "")


class Keypad:
    """One that goes and comes back, as after a sleep: each time as another file."""
    def __init__(self, folder):
        self.folder, self.now, self.number = folder, None, 0

    def there(self):
        return [self.now[0]] if self.now else []

    def plug(self):
        self.number += 1
        pipe = self.folder / ("event%d" % self.number)
        os.mkfifo(pipe)
        self.now = pipe, os.open(pipe, os.O_RDWR)

    def press(self, down):
        os.write(self.now[1], menu(down))

    def unplug(self):
        (pipe, fd), self.now = self.now, None
        os.close(fd), pipe.unlink()


LONGER = NORMAL.replace("1.2", "4")


@pytest.fixture
def usb(dev, tmp_path, monkeypatch):
    k = Keypad(tmp_path)
    monkeypatch.setattr(P, "keypads", k.there), monkeypatch.setattr(P, "HOLD", 0.4), monkeypatch.setattr(P, "AGAIN", 0.2)
    yield k
    if k.now:
        k.unplug()


def while_it_runs(dev, *steps):
    """(wait, what to do), counted from when the stand-in is ready."""
    import threading

    def run():
        while not dev.out.exists():
            time.sleep(0.01)
        for wait, do in steps:
            time.sleep(wait)
            do()
    threading.Thread(target=run, daemon=True).start()


def test_menu_works_after_the_keypad_came_back(dev, usb):
    usb.plug()
    dev.retroarch(LONGER)
    while_it_runs(dev, (0.1, usb.unplug), (1.0, usb.plug), (0.5, lambda: usb.press(1)))
    assert dev.play("MGBA", "MGBA/a.gba") == P.Outcome(True, "") and dev.out.read_text() == "told to end"


def test_a_menu_press_from_before_the_sleep_is_forgotten(dev, usb):
    usb.plug()
    dev.retroarch(NORMAL)
    while_it_runs(dev, (0, lambda: usb.press(1)), (0.1, usb.unplug), (0.3, usb.plug))
    assert dev.play("MGBA", "MGBA/a.gba").ok and dev.out.read_text() == "ended by itself"


def test_no_keypad_at_the_start_is_looked_for_too(dev, usb):
    dev.retroarch(LONGER)
    while_it_runs(dev, (0.3, usb.plug), (0.5, lambda: usb.press(1)))
    assert dev.play("MGBA", "MGBA/a.gba") == P.Outcome(True, "") and dev.out.read_text() == "told to end"


def test_no_file_stays_open(dev, usb):
    usb.plug()
    dev.retroarch(NORMAL)
    before = len(os.listdir("/proc/self/fd"))
    while_it_runs(dev, (0.1, usb.unplug), (0.3, usb.plug))
    assert dev.play("MGBA", "MGBA/a.gba").ok and len(os.listdir("/proc/self/fd")) == before


def test_unplugged_keypad_does_not_end_the_game(dev, monkeypatch, tmp_path):
    monkeypatch.setattr(P, "keypads", lambda: [tmp_path / "gone"])
    assert dev.play("MGBA", "MGBA/a.gba").ok


# ---- what went wrong
def test_crash_is_explained(dev):
    dev.retroarch("print('[INFO] hello'); print('[ERROR] Failed to load content'); print('bye'); sys.exit(1)")
    r = dev.play("MGBA", "MGBA/Some Game.gba")
    assert not r.ok and "Some Game" in r.message and "Failed to load content" in r.message


def test_ending_by_itself_at_once_is_a_failure(dev, monkeypatch):
    monkeypatch.setattr(P, "QUICK", 3.0)
    r = dev.play("MGBA", "MGBA/a.gba")
    assert not r.ok and "a" in r.message


def test_killed_by_a_crash(dev):
    dev.retroarch("os.kill(os.getpid(), signal.SIGSEGV)")
    assert not dev.play("MGBA", "MGBA/a.gba").ok


def test_missing_emulator_is_explained(dev):
    r = dev.play("LYNX", "LYNX/a.lnx")
    assert not r.ok and "not installed" in r.message and not dev.out.exists()


def test_game_removed_meanwhile(dev):
    r = P.play(entry("MGBA"), dev.data / "games/MGBA/gone.gba", dev.home, dev.data)
    assert not r.ok and "gone" in r.message


def test_full_card_is_mentioned(dev, monkeypatch):
    monkeypatch.setattr(P.shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(8e9, 8e9 - 3e6, 3e6))
    r = dev.play("MGBA", "MGBA/a.gba")
    assert r.ok and "full" in r.message and dev.out.exists()


def test_saves_folder_that_cannot_be_made(dev):
    (dev.data / "saves").write_text("a file in the way")
    r = dev.play("MGBA", "MGBA/a.gba")
    assert not r.ok and "save" in r.message


def test_read_only_card_is_said_before_the_game(dev, monkeypatch):
    """After an error on the card Linux only reads from it. The folders are there, and nothing would be saved."""
    (dev.data / "saves/MGBA").mkdir(parents=True)
    real = os.access
    monkeypatch.setattr(P.os, "access", lambda p, mode: False if str(p).startswith(str(dev.data)) else real(p, mode))
    r = dev.play("MGBA", "MGBA/a.gba")
    assert not r.ok and "save" in r.message and not dev.out.exists()


# ---- BIOS files
def test_missing_bios_names_file_and_folder(dev):
    r = dev.play("Coleco", "COLECO/a.col")
    assert not r.ok and "coleco.rom" in r.message and "bios" in r.message and not dev.out.exists()
    (dev.data / "bios/coleco.rom").touch()
    assert P.missing_bios(entry("Coleco"), Path("a.col"), dev.data / "bios") is None


@pytest.mark.parametrize("name, game, files, missing", [
    ("PicoDrive+", "a.bin", [], False), ("PicoDrive+", "a.ISO", [], True), ("PicoDrive+", "a.iso", ["bios_CD_E.bin"], False),
    ("Fuse", "a.tap", [], False), ("Fuse", "a.trd", ["fuse/trdos.rom"], True),
    ("Fuse", "a.scl", ["fuse/trdos.rom", "fuse/128p-0.rom", "fuse/128p-1.rom"], False),
    ("UAE+", "a.adf", [], False),
    ("Pcsx+", "a.cue", [], False), ("gpSP+", "a.gba", [], False), ("LYNX", "a.lnx", [], False),
])
def test_which_games_need_a_bios(tmp_path, name, game, files, missing):
    (tmp_path / "fuse").mkdir()
    for f in files:
        (tmp_path / f).touch()
    assert bool(P.missing_bios(entry(name), Path(game), tmp_path)) == missing


def test_coleco_is_put_together(dev, tmp_path, monkeypatch):
    """blueMSX wants the console's ROM deep in folders of its own; the player only drops it into bios."""
    ours = tmp_path / "bluemsx"
    for f in ("Databases/colecodb.xml", "Machines/COL - ColecoVision/config.ini"):
        (ours / f).parent.mkdir(parents=True, exist_ok=True)
        (ours / f).write_text("ours")
    monkeypatch.setattr(P, "BLUEMSX", ours)
    (dev.data / "bios/COLECO.ROM").write_bytes(b"rom")
    assert dev.play("Coleco", "COLECO/a.col").ok
    there = dev.data / "bios/bluemsx"
    args = dev.out.read_text().split("\0")
    assert 'system_directory = "%s"' % there in Path(args[args.index("--appendconfig") + 1]).read_text()
    assert (there / "Databases/colecodb.xml").read_text() == "ours" == (there / "Machines/COL - ColecoVision/config.ini").read_text()
    assert (there / "Machines/COL - ColecoVision/coleco.rom").read_bytes() == b"rom"
    (dev.data / "bios/COLECO.ROM").write_bytes(b"better rom")          # the player replaces it
    assert dev.play("Coleco", "COLECO/a.col").ok
    assert (there / "Machines/COL - ColecoVision/coleco.rom").read_bytes() == b"better rom"


def test_what_the_launcher_has_around_it_does_not_matter(monkeypatch):
    for name, value in (("SDL_VIDEODRIVER", "dummy"), ("NOTIFY_SOCKET", "/run/x"), ("XDG_RUNTIME_DIR", "/run/gameshell")):
        monkeypatch.setenv(name, value)
    env = P._environment()
    assert env["SDL_VIDEODRIVER"] == "kmsdrm" and "NOTIFY_SOCKET" not in env and env["XDG_RUNTIME_DIR"] == "/run/gameshell"


def test_debians_games_are_found_from_the_launcher(monkeypatch):
    # systemd gives the launcher no /usr/games: FreeDM and the ChocoDM list said "No such file or directory"
    monkeypatch.setenv("PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin")
    assert P._environment()["PATH"].split(":")[-1] == "/usr/games"
    monkeypatch.setenv("PATH", "/usr/bin:/usr/games")
    assert P._environment()["PATH"] == "/usr/bin:/usr/games"


def test_starting_a_game_offers_the_effects(dev, monkeypatch):
    (dev.tmp / "effects").mkdir()
    monkeypatch.setattr(P.settings, "LINKS", {"shaders/GameShell": dev.tmp / "effects"})
    dev.play("MGBA", "MGBA/a.gba")
    assert (dev.home / ".config/retroarch/shaders/GameShell").resolve() == dev.tmp / "effects"


def test_a_keypad_that_goes_away_while_it_is_looked_at(tmp_path):
    """After sleep it is taken out and found again: its folder can be gone between two files. That ended gs-helper once."""
    def there(event, **files):
        for name, text in files.items():
            f = tmp_path / "sys/class/input" / event / "device/id" / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text + "\n")
    there("event1", vendor="4242"), there("event2", vendor="4242", product="e131"), there("event3", vendor="0001", product="0001")
    assert [k.name for k in P.keypads(tmp_path)] == ["event2"]
