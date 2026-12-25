"""Starts one game, waits for its end and says what went wrong.

Switching off: systemd tells this program and the emulator at the same time. RetroArch saves and ends when it is told
once, and gives up without saving when it is told twice. So nothing is ever passed on from here, only waited for.
"""
import dataclasses
import fcntl
import os
import socket
import re
import select
import shlex
import shutil
import signal
import struct
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from gsgames import add, apps, extra_start, extras, saves, scummvm, settings, standalone
from gsgames.standalone import CannotStart
from gsgames.systems import ENTRIES, emulator, ending

CORES = Path("/usr/lib/arm-linux-gnueabihf/libretro")
RETROARCH = "retroarch"
TEMPLATE = Path("/usr/share/gameshell/retroarch.cfg")
BLUEMSX = Path("/usr/share/gameshell/bluemsx")      # what that emulator knows about a ColecoVision
LOG = Path("/tmp/gs-play.log")
QUICK = 3.0                             # a game that ends by itself before this many seconds did not really start
HOLD = 3.0                              # seconds MENU is held to end a game, and the time it then has to react
LITTLE = 10_000_000                     # bytes free below which saves are in danger

NO_SAVES = "Nothing could be saved: the GAMES part of the card cannot be written. Start the GameShell again, it checks the card then."

AGAIN = 1.0                             # seconds between two looks for a keypad that is not there
EVENT = "LLHHi"                         # struct input_event: time, type, code, value
KEY_ESC = 1


@dataclass(frozen=True)
class Command:
    argv: list
    cwd: Path
    env: dict
    temp: Path | None = None            # to be removed after the game
    group: bool = False                 # in a process group of its own, ended as a whole (cage and its program)
    fallback: str = ""                  # as standalone.Start's


@dataclass(frozen=True)
class Outcome:
    ok: bool
    message: str


# ---- before
def _there(bios, *names):
    """The folder is on exFAT, which does not care about capitals; tests and other cards may."""
    have = {str(p.relative_to(bios)).lower() for p in bios.rglob("*")} if bios.is_dir() else set()
    return [n for n in names if n.lower() in have]


def missing_bios(e, game, bios):
    kind, needs, folder = ending(game), "", "bios"
    if e.name == "Coleco" and not _there(bios, "coleco.rom"):
        needs = "ColecoVision games need the file coleco.rom."
    elif e.name == "PicoDrive+" and kind == "iso" and not _there(bios, "bios_CD_U.bin", "bios_CD_E.bin", "bios_CD_J.bin"):
        needs = "Mega CD games need one of the files bios_CD_U.bin, bios_CD_E.bin or bios_CD_J.bin."
    elif e.name == "Fuse" and kind in ("scl", "trd") and len(_there(bios, "fuse/trdos.rom", "fuse/128p-0.rom", "fuse/128p-1.rom")) < 3:
        needs, folder = "Spectrum disks need the files trdos.rom, 128p-0.rom and 128p-1.rom.", "bios/fuse"
    return "%s Copy it to the folder %s on the GAMES drive." % (needs, folder) if needs else None


def _coleco(bios):
    """blueMSX looks for everything in folders of its own. The player only copies coleco.rom into bios. Returns its place."""
    machine = bios / "bluemsx/Machines/COL - ColecoVision"
    for f in BLUEMSX.rglob("*"):
        new = bios / "bluemsx" / f.relative_to(BLUEMSX)
        if f.is_file() and not (new.exists() and new.stat().st_size == f.stat().st_size):
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, new)
    machine.mkdir(parents=True, exist_ok=True)
    for rom in (p for p in bios.iterdir() if p.name.lower() == "coleco.rom"):
        shutil.copyfile(rom, machine / "coleco.rom")
    return bios / "bluemsx"


def _pipewire_works(runtime):
    """PipeWire and WirePlumber answer, and there is an output. systemd holds the socket also while PipeWire hangs."""
    try:
        r = subprocess.run(["wpctl", "inspect", "@DEFAULT_AUDIO_SINK@"], env=dict(os.environ, PIPEWIRE_RUNTIME_DIR=str(runtime)),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.0)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def sound_env(runtime=Path("/run/user/1000"), works=_pipewire_works):
    """Where a game's sound goes: PipeWire, if it is there and answers, else straight to the chip. The launcher has a
    runtime folder of its own, so PipeWire's has to be named."""
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(0.2)
    try:
        s.connect(str(runtime / "pipewire-0"))
        there = True
    except OSError:
        there = False
    finally:
        s.close()
    if there and works(runtime):
        return {"PIPEWIRE_RUNTIME_DIR": str(runtime), "AUDIODEV": "default", "SDL_AUDIODRIVER": "alsa"}
    return {"AUDIODEV": "plughw:0,0", "SDL_AUDIODRIVER": "alsa"}


def _environment():
    env = {"XDG_RUNTIME_DIR": "/run/user/%d" % os.getuid(), **os.environ,
           # SDL's own choice is the 3D chip's "opengl", which stays black on the bare screen while it counts 60 frames
           "SDL_VIDEODRIVER": "kmsdrm", "SDL_RENDER_DRIVER": "opengles2", **sound_env()}
    path = env.get("PATH", "/usr/bin:/bin").split(":")
    env["PATH"] = ":".join(path + ["/usr/games"] * ("/usr/games" not in path))   # systemd's PATH has none: Chocolate Doom
    return {k: v for k, v in env.items() if k not in ("NOTIFY_SOCKET", "WATCHDOG_USEC", "WATCHDOG_PID")}     # between the launcher and systemd


def _saves_folder(target):
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise CannotStart(NO_SAVES)
    if not os.access(target, os.W_OK):  # after an error on the card Linux only reads from it
        raise CannotStart(NO_SAVES)


def command(e, game, home, data):
    """Everything that is needed to start this game; makes its saves folder. Without a game: RetroArch itself."""
    target = saves.save_dir(e, game, data / "games", data / "saves") if e else data / "saves/RetroArch"
    _saves_folder(target)
    kind, name = emulator(e, game).split(":", 1) if e else ("core", None)
    if kind == "alone":
        s = standalone.start(name, game, home, data, target)
        return Command(s.argv, s.cwd, dict(_environment(), **s.env), s.temp)
    if kind == "extra":
        s = extra_start.start(name, game, home, data, target)
        return Command(s.argv, s.cwd, dict(_environment(), **s.env), s.temp, fallback=s.fallback)
    if kind == "own":                   # a program the player added, with its own idea of where saves go
        return own_command(name, game, home)
    c = retroarch_command(name, game if e else None, home, data, target, menu=not e)     # refuses a missing core first
    if e:
        saves.bring_over(game, target)
    return c


def on_tv():
    """Started on a TV: U-Boot chose the TV's device tree (gs.video=hdmi)."""
    try:
        return "gs.video=hdmi" in Path(os.environ.get("GS_CMDLINE", "/proc/cmdline")).read_text().split()
    except OSError:
        return False


def _caged(argv, env):
    """The program inside cage, through gs-fit (on a TV a 320x240 fills the screen)."""
    env = dict(env)
    # The launcher has no login session: cage's libseat waits for one, then gives up. cpi may use the screen and the
    # keypad as they are (groups video, render and input), which is what noop does.
    env["LIBSEAT_BACKEND"] = "noop"
    # inside cage SDL draws through X11 or Wayland: kmsdrm there is "video system not initialized"
    for name in ("SDL_VIDEODRIVER", "SDL_RENDER_DRIVER"):
        env.pop(name, None)
    return ["cage", "--", "gs-fit", *argv], env


def own_command(name, game, home):
    """A program named in a folder's action.config (LAUNCHER=), with the game as its last word."""
    argv = shlex.split(name) + [str(game)]
    env = _environment()
    if Path(argv[0]).name == "love":
        env["LOVE_GRAPHICS_USE_OPENGLES"] = "1"         # no desktop OpenGL here
        if on_tv():                                     # its 320x240 took a corner of a 640x480 mode
            argv, env = _caged(argv, env)
            return Command(argv, home, env, group=True)
    if Path(argv[0]).name == "chocolate-doom":          # the keypad's Doom keys, as FreeDM has them, before it writes its own
        apps.first_settings(apps.APPS["freedm"], home)
    return Command(argv, home, env)


def retroarch_command(name, game, home, data, target, menu=False):
    """RetroArch with the player's settings and this game's run config: the core <name> (ours, else the player's own)
    with the game, or without one (a core that needs none); its menu when menu is set."""
    core = CORES / (name + "_libretro.so") if name else None
    if core and not core.exists():
        core = home / "apps/emulators" / core.name          # the player's own
    if core and not core.exists():
        raise CannotStart("The emulator for this game is not installed (%s). %s" % (name,
            extra_start.AGAIN if "core:" + name in extras.RUNS else "It can be brought back in Settings, Retroarch cores manager."))
    bios = _coleco(data / "bios") if name == "bluemsx" else data / "bios"
    mine = settings.user_config(home, TEMPLATE)
    settings.offer(home)
    one = home / ".config/gameshell/run.cfg"
    one.parent.mkdir(parents=True, exist_ok=True)
    env = _environment()
    one.write_text(settings.run_config(target, target, bios, settings.layout(home), env["AUDIODEV"]))
    argv = [RETROARCH, "--verbose", "--config", str(mine), "--appendconfig", str(one)]
    if menu:
        return Command(argv + ["--menu"], home, env)
    return Command(argv + ["-L", str(core)] + ([str(game)] if game else []), home, env)


# ---- during
def keypads(root=Path("/")):
    """The GameShell's keypad is a USB keyboard. Reading along does not take the keys away from the game."""
    found = []
    for d in (root / "sys/class/input").glob("event*/device/id"):
        try:
            if [(d / f).read_text().strip() for f in ("vendor", "product")] == ["4242", "e131"]:
                found.append(root / "dev/input" / d.parent.parent.name)
        except OSError:                             # it goes away at this very moment, as after sleep
            pass
    return found


def held():
    """Is any button of the keypad down?"""
    for k in keypads():
        try:
            fd = os.open(k, os.O_RDONLY)
        except OSError:
            continue
        try:
            if any(fcntl.ioctl(fd, 0x80604518, bytes(96))):     # EVIOCGKEY: one bit for each key that is down
                return True
        except OSError:
            pass
        finally:
            os.close(fd)
    return False


class Menu(threading.Thread):
    """Ends a game when MENU is held: asks once, and does not ask again. The keypad goes and comes back when the GameShell
    sleeps, and may come back as another file."""
    def __init__(self, process, group=False):
        super().__init__(daemon=True)
        self.process, self.pressed, self.asked, self.killed, self.over = process, False, False, False, threading.Event()
        self.group = group
        self.fds, self.looked = [], 0.0
        self._look()

    def _look(self):
        self.looked = time.monotonic()
        for k in keypads():
            try:
                self.fds.append(os.open(k, os.O_RDONLY | os.O_NONBLOCK))
            except OSError as e:
                print("keypad: %s" % e)

    def run(self):
        size, since = struct.calcsize(EVENT), None
        while not self.over.is_set():
            if not self.fds and time.monotonic() - self.looked >= AGAIN:
                self._look()
            for fd in select.select(self.fds, [], [], 0.05)[0]:
                try:
                    raw = os.read(fd, size * 64)
                except OSError:
                    raw = b""
                if not raw:                     # unplugged, and nobody will say that MENU was let go
                    self.fds.remove(fd)
                    os.close(fd)
                    since = None
                    continue
                for _, _, kind, code, value in struct.iter_unpack(EVENT, raw[:len(raw) // size * size]):
                    if (kind, code) == (1, KEY_ESC) and value < 2:
                        self.pressed, since = True, time.monotonic() if value else None
            if since and not self.asked and time.monotonic() - since >= HOLD:
                self.asked = time.monotonic()
                self._signal(signal.SIGTERM)
            if self.asked and not self.killed and time.monotonic() - self.asked >= HOLD:
                self.killed = True
                self._signal(signal.SIGKILL)

    def _signal(self, number):
        try:
            if self.group:
                os.killpg(self.process.pid, number)
            else:
                self.process.send_signal(number)
        except ProcessLookupError:
            pass

    def end(self):
        self.over.set()
        self.join()
        for fd in self.fds:
            os.close(fd)


# ---- after
def _reason():
    try:
        lines = LOG.read_text(errors="replace").splitlines()
    except OSError:
        return ""
    bad = [l.strip() for l in lines if re.search(r"error|fail|cannot|could not|not found|unable", l, re.I) and "MIDI" not in l]
    return re.sub(r"^\[\w+\]:? *", "", bad[-1])[:120] if bad else ""


def _run(c):
    """(exit code, seconds, the Menu watcher). When this program itself was told to end, it does so after the game."""
    told = []
    before = signal.signal(signal.SIGTERM, lambda *_: told.append(1))
    try:
        with open(LOG, "wb") as log:
            t = time.monotonic()
            p = subprocess.Popen(c.argv, cwd=c.cwd, env=c.env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=c.group)
            menu = Menu(p, c.group)
            menu.start()
            p.wait()
            seconds = time.monotonic() - t
            if c.group and menu.asked:          # what the program started (in cage) goes with it
                menu._signal(signal.SIGKILL)
            menu.end()
    finally:
        signal.signal(signal.SIGTERM, before)
        if c.temp:
            shutil.rmtree(c.temp, ignore_errors=True)
    if told:
        os.kill(os.getpid(), signal.SIGTERM)
    return p.returncode, seconds, menu


def play(e, game, home=None, data=Path("/data")):
    home, title = home or Path.home(), game.stem if game else "RetroArch"
    if game and not game.is_file():
        return Outcome(False, "%s is not there any more." % title)
    needs = e and missing_bios(e, game, data / "bios")
    if needs:
        return Outcome(False, needs)
    try:
        c = command(e, game, home, data)
        full = shutil.disk_usage(data).free < LITTLE
        code, seconds, menu = _run(c)
        if c.fallback == "cage" and code and seconds < QUICK and not menu.asked:       # its SDL found no screen it can use
            argv, env = _caged(c.argv, c.env)
            code, seconds, menu = _run(Command(argv, c.cwd, env, group=True))
    except CannotStart as x:
        return Outcome(False, str(x))
    except OSError as x:
        return Outcome(False, "%s could not be started: %s" % (title, x.strerror))
    if menu.killed:
        return Outcome(True, "The game did not react and was stopped. What was not saved is lost.")
    if not menu.asked and not (menu.pressed and code >= 0) and (code or seconds < QUICK):
        return Outcome(False, ("%s did not run. %s" % (title, _reason())).strip())
    return Outcome(True, "The card is almost full: the game may not have been able to save." if full else "")


def run_program(path, name):
    """A program of the menu, watched like a game: holding MENU ends it."""
    if not path.is_file():
        return Outcome(False, "%s is not there any more." % name)
    return _watched(name, Command(["/bin/bash", str(path)], path.parent, _environment()))


def run_love(love, name):
    """A LOVE game of Warehouse, by our love (into cage on a TV), not by its own script."""
    if not love.is_file():
        return Outcome(False, "%s is not there any more." % name)
    return _watched(name, own_command("love", love, love.parent))


def run_cart(kind, cart, data=Path("/data"), home=None):
    """A cart of Warehouse in PICO-8 ("pico8") or TIC-80 ("tic80"), started like their entries of Home."""
    row = apps.APPS[kind]
    if kind == "pico8":
        if not apps.where(row, data):
            return Outcome(False, add.hint(row.name, row.drop, None))
        row = dataclasses.replace(row, run=(row.run[0], "-run", str(cart)))
    else:
        row = dataclasses.replace(row, run=(row.run[0], "--fullscreen", "--skip", "--fs={games}/TIC-80", str(cart)))
    return run_app(row, data, home)


def _watched(name, command):
    try:
        code, seconds, menu = _run(command)
    except OSError as x:
        return Outcome(False, "%s could not be started: %s" % (name, x.strerror))
    if menu.killed:
        return Outcome(True, "%s did not react and was stopped." % name)
    if code and not menu.asked and not menu.pressed:
        return Outcome(False, ("%s did not run. %s" % (name, _reason())).strip())
    return Outcome(True, "")


def _fill(text, found, data, home):
    return text.format(found=found, games=data / "games", data=data, home=home)


def app_command(app, data, home, cage=None):
    """The Command of a row of gsgames.apps, its files already found. cage: in cage or not, else as the row says."""
    found = apps.where(app, data) if app.needs else None
    argv = [_fill(a, found, data, home) for a in app.run]
    if app.core:
        target = data / "saves" / app.name
        target.mkdir(parents=True, exist_ok=True)
        c = retroarch_command(app.core, argv[0] if argv else None, home, data, target)
        return Command(c.argv, c.cwd, {**c.env, **app.env}, group=True)
    env = _environment()
    if (app.cage or (app.tv_cage and on_tv())) if cage is None else cage:
        argv, env = _caged(argv, env)
    cwd = Path(_fill(app.home, found, data, home)) if app.home else (found or home)
    cwd.mkdir(parents=True, exist_ok=True)
    return Command(argv, cwd, {**env, **app.env}, group=True)


def run_app(app, data=Path("/data"), home=None):
    """A program of Home, watched like a game: holding MENU ends it and all it started."""
    home = home or Path.home()
    lacking = apps.missing(app, data)
    if lacking:
        return Outcome(False, lacking)
    try:
        apps.first_settings(app, home)
        if app.id == "pico8":
            apps.pico8_keys(home)
        code, seconds, menu = _run(app_command(app, data, home))
        if app.fallback == "cage" and code and seconds < QUICK and not menu.asked:     # its SDL found no screen it can use
            code, seconds, menu = _run(app_command(app, data, home, cage=True))
    except CannotStart as x:
        return Outcome(False, str(x))
    except OSError as x:
        return Outcome(False, "%s could not be started: %s" % (app.name, x.strerror))
    if menu.killed:
        return Outcome(True, "%s did not react and was stopped." % app.name)
    if code and not menu.asked and not menu.pressed:
        return Outcome(False, ("%s did not run. %s" % (app.name, _reason())).strip())
    return Outcome(True, "")


def run_extra(x, data=Path("/data"), home=None):
    """An extra whose entry opens a program in place of a list of games: ScummVM."""
    home = home or Path.home()
    if not Path(scummvm.PROGRAM).exists():
        return Outcome(False, "%s is not installed. %s" % (x.app.name, extra_start.AGAIN))
    try:
        _saves_folder(data / "saves/SCUMMVM")
        slow = scummvm.ready(home, data)
    except CannotStart as e:
        return Outcome(False, str(e))
    except OSError as e:
        return Outcome(False, "%s could not be started: %s" % (x.app.name, e.strerror))
    r = run_app(x.app, data, home)
    if slow and not r.message:
        return Outcome(r.ok, "Looking through %s took too long. Give each game a folder of its own." % ", ".join(slow))
    return r


def main(argv):
    if argv == ["retroarch"]:
        r = play(None, None)
    elif len(argv) == 2:
        try:
            known = {e.name: e for e in (*extras.entries(), *ENTRIES)}
            r = play(known[argv[0]], Path(argv[1]).absolute())
        except KeyError:
            r = Outcome(False, "There is no entry called %s." % argv[0])
    else:
        r = Outcome(False, "usage: gs-play <entry> <game> | gs-play retroarch")
    if r.message:
        print(r.message)
    return 0 if r.ok else 1
