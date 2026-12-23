"""The entries of Retro Games, with the names, folders and file types of ClockworkOS 0.5, in its order.

An emulator is written "core:<name>" when it runs inside RetroArch, and "alone:<name>" when it is a program of its own.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True)
class Entry:
    name: str
    folder: str                         # in games/ and in saves/
    types: tuple                        # file name endings, lower case
    run: str
    run_for: Mapping = field(default_factory=dict)      # another emulator for some endings
    hide: tuple = ()                    # files and folders in the folder that are not games
    also: tuple = ()                    # more folders in games/, where D.E.O.T. V2 kept some of these games


def _e(name, folder, types, run, hide=(), also="", **run_for):
    return Entry(name, folder, tuple(types.split()), run, run_for, hide, tuple(also.split()))


ENTRIES = (
    _e("MAME", "MAME", "zip", "core:mame2003_plus", hide=("neogeo.zip",)),
    _e("NESTOPIA", "NESTOPIA", "zip nes", "core:nestopia"),
    _e("SFC9X", "SFC9X", "sfc zip", "core:snes9x2005_plus"),
    _e("PocketSNES+", "PocketSNES", "sfc zip", "alone:pocketsnes"),
    _e("MGBA", "MGBA", "gb gbc gba gbx", "core:mgba", also="GBA GB GBC GPSP"),
    # gpSP plays only Game Boy Advance, though 0.5 offered it the others too
    _e("GPSP", "MGBA", "gb gbc gba gbx", "core:gpsp", also="GBA GB GBC GPSP", gb="core:gambatte", gbc="core:gambatte", gbx="core:mgba"),
    _e("gpSP+", "MGBA", "gba bin zip", "alone:gpsp", also="GBA GPSP"),
    _e("PicoDrive+", "PicoDrive", "bin zip gen 32x smd iso", "core:picodrive", also="MegaDrive"),
    _e("GGEAR", "GGEAR", "md gg", "core:gearsystem", md="core:picodrive"),      # Gearsystem cannot play Mega Drive
    _e("Coleco", "COLECO", "col", "core:bluemsx"),
    _e("LYNX", "LYNX", "lnx", "core:handy"),
    _e("mupen64+", "mupen64", "z64 n64 zip 7z v64", "alone:mupen64plus"),
    _e("Fuse", "Fuse", "tzx tap z80 rzx scl trd", "core:fuse"),
    _e("UAE+", "UAE", "uae adf", "alone:uae4arm"),
    _e("Pcsx+", "PCSX", "bin cue img mdf pbp toc cbn m3u ccd", "alone:pcsx"),
)


DEBIANS = ("nestopia", "mgba", "gambatte")


def package(run):
    """The Debian package an emulator comes in."""
    kind, name = run.split(":", 1)
    if name in DEBIANS:
        return "libretro-" + name
    return "gs-emu-gpsp-standalone" if run == "alone:gpsp" else "gs-emu-" + name.replace("_", "-")


def packages():
    """{package: [names of the entries that need it]}"""
    found = {}
    for e in ENTRIES:
        for run in (e.run, *e.run_for.values()):
            names = found.setdefault(package(run), [])
            if e.name not in names:
                names.append(e.name)
    return found


def ending(game):
    return game.suffix[1:].lower()


def entry(name):
    return {e.name: e for e in ENTRIES}[name]


def locate(e, games, name=""):
    """Where a folder or game of an entry is. The name is below the entry's folder; ":GBA/a.gba" is in games/GBA, one of
    the entry's other folders. (No name on the card's games part can have a colon.)"""
    top, below = e.folder, name
    if name.startswith(":"):
        top, _, below = name[1:].partition("/")
        if top not in e.also:
            raise ValueError(name)
    if ".." in below.split("/") or below.startswith("/"):
        raise ValueError(name)
    return games / top / below


def belongs(e, game, games):
    """(which of the entry's folders a game lies in, the path from there to the game's own folder). The entry's own for a
    game from somewhere else."""
    here = game.parent.resolve()        # /home/cpi/games, as on 0.5, is a link to the games part
    for top in (e.folder, *e.also):
        try:
            return top, here.relative_to((games / top).resolve())
        except ValueError:
            pass
    return e.folder, Path()


def emulator(e, game):
    return e.run_for.get(ending(game), e.run)
