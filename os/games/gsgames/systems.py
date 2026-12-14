"""The entries of Retro Games, with the names, folders and file types of ClockworkOS 0.5, in its order.

An emulator is written "core:<name>" when it runs inside RetroArch, and "alone:<name>" when it is a program of its own.
"""
from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True)
class Entry:
    name: str
    folder: str                         # in games/ and in saves/
    types: tuple                        # file name endings, lower case
    run: str
    run_for: Mapping = field(default_factory=dict)      # another emulator for some endings
    hide: tuple = ()                    # files in the folder that are not games


def _e(name, folder, types, run, hide=(), **run_for):
    return Entry(name, folder, tuple(types.split()), run, run_for, hide)


ENTRIES = (
    _e("MAME", "MAME", "zip", "core:mame2003_plus", hide=("neogeo.zip",)),
    _e("NESTOPIA", "NESTOPIA", "zip nes", "core:nestopia"),
    _e("SFC9X", "SFC9X", "sfc zip", "core:snes9x2005_plus"),
    _e("PocketSNES+", "PocketSNES", "sfc zip", "alone:pocketsnes"),
    _e("MGBA", "MGBA", "gb gbc gba gbx", "core:mgba"),
    # gpSP plays only Game Boy Advance, though 0.5 offered it the others too
    _e("GPSP", "MGBA", "gb gbc gba gbx", "core:gpsp", gb="core:gambatte", gbc="core:gambatte", gbx="core:mgba"),
    _e("gpSP+", "MGBA", "gba bin zip", "alone:gpsp"),
    _e("PicoDrive+", "PicoDrive", "bin zip gen 32x smd iso", "core:picodrive"),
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


def emulator(e, game):
    return e.run_for.get(ending(game), e.run)
