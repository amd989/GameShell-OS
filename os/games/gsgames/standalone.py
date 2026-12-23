"""The emulators that are programs of their own. Each gets a working folder on the system part with its settings, and
links from there to the games part, which is in a format that cannot hold links itself."""
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

PROGRAMS = Path("/usr/lib/gameshell")
SHARE = Path("/usr/share/gameshell")
WHERE = {"pocketsnes": "pocketsnes/PocketSNES", "gpsp": "gpsp-standalone/gpsp", "pcsx": "pcsx/pcsx",
         "mupen64plus": "mupen64plus/mupen64plus", "uae4arm": "uae4arm/uae4arm"}
N64 = (".z64", ".n64", ".v64")


class CannotStart(Exception):
    """With a sentence for the player."""


@dataclass(frozen=True)
class Start:
    argv: list
    cwd: Path
    env: dict = field(default_factory=dict)
    temp: Path | None = None            # to be removed after the game
    fallback: str = ""                  # "cage": started again inside cage when it ends at once with an error


def _link(link, target):
    """Whatever was there before; a folder with files in it is put aside, not deleted."""
    target.mkdir(parents=True, exist_ok=True)
    _point(link, target)


def _point(link, target):
    if link.is_symlink():
        if os.readlink(link) == str(target):
            return
        link.unlink()
    elif link.exists():
        n = 0
        while link.with_name("%s.old%s" % (link.name, n or "")).exists():
            n += 1
        link.rename(link.with_name("%s.old%s" % (link.name, n or "")))
    link.symlink_to(target)


def _in(folder, *beginnings):
    """The first file whose name begins like this, in this order. Capitals do not matter."""
    files = sorted(folder.iterdir()) if folder.is_dir() else []
    return next((f for b in beginnings for f in files if f.name.lower().startswith(b)), None)


def _unpack(game):
    """(the game in it, the temporary folder). mupen64plus cannot read zip and 7z itself."""
    temp = Path(tempfile.mkdtemp(prefix="gs-n64-"))
    r = subprocess.run(["bsdtar", "-xf", str(game), "-C", str(temp)], capture_output=True)
    found = sorted(p for p in temp.rglob("*") if p.suffix.lower() in N64 and p.is_file())
    if r.returncode == 0 and found:
        return found[0], temp
    shutil.rmtree(temp, ignore_errors=True)
    raise CannotStart("%s could not be unpacked: the file is damaged." % game.stem if r.returncode else
                      "There is no Nintendo 64 game in %s." % game.name)


def start(name, game, home, data, save_dir):
    program, work, bios = PROGRAMS / WHERE[name], home / ".local/share/gameshell" / name, data / "bios"
    if not program.exists():
        raise CannotStart("The emulator for this game is not installed (%s). It can be brought back in Settings, Retroarch cores manager." % name)
    work.mkdir(parents=True, exist_ok=True)
    if name == "pocketsnes":
        return Start([str(program), str(game)], work, dict(HOME=str(work), GS_SAVE_DIR=str(save_dir)))
    if name == "gpsp":                  # looks for everything in the folder it was started from
        _point(work / "gpsp", program)
        _point(work / "game_config.txt", SHARE / "gpsp/game_config.txt")
        _point(work / "gba_bios.bin", _in(bios, "gba_bios.bin") or SHARE / "gpsp/open_gba_bios.bin")
        return Start([str(work / "gpsp"), str(game)], work, dict(GS_SAVE_DIR=str(save_dir)))
    if name == "pcsx":                  # a PlayStation's memory cards are for all games
        (work / ".pcsx").mkdir(exist_ok=True)
        for folder in ("memcards", "sstates"):
            _link(work / ".pcsx" / folder, data / "saves/PCSX" / folder)
        _link(work / ".pcsx/bios", bios)
        return Start([str(program), "-cdfile", str(game)], work, dict(HOME=str(work)))
    if name == "mupen64plus":
        game, temp = _unpack(game) if game.suffix.lower() in (".zip", ".7z") else (game, None)
        lib = program.parent
        return Start([str(program), "--corelib", str(lib / "libmupen64plus.so.2"), "--plugindir", str(lib), "--datadir", str(SHARE / "mupen64plus"),
                      "--configdir", str(work), "--gfx", "mupen64plus-video-rice", "--fullscreen", "--resolution", "320x240",
                      "--set", "Core[SaveSRAMPath]=%s/" % save_dir, "--set", "Core[SaveStatePath]=%s/" % save_dir, str(game)], work, temp=temp)
    # uae4arm. Its first page opens with MENU (key 27). A .uae file is the player's own and says everything else itself
    _point(work / "data", SHARE / "uae4arm/data")
    _link(work / "kickstarts", bios)
    _link(work / "savestates", data / "saves/UAE")
    (work / "conf").mkdir(exist_ok=True)
    if game.suffix.lower() == ".uae":
        return Start([str(program), "-config=%s" % game, "-s", "key_for_menu=27"], work)
    rom = _in(bios, "kick13", "kick12", "kick20", "kick", "amiga-os")
    return Start([str(program), "-s", "use_gui=no", "-s", "key_for_menu=27", "-s", "kickstart_rom_file=%s" % (rom or ":AROS"), "-0", str(game)], work)
