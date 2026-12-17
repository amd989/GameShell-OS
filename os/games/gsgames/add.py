"""Add games here: a folder in the games share. A file dropped there is put where it belongs: a ROM into the folder of its
console, the PICO-8 zip for Raspberry Pi over PICO-8 (the old one kept), carts and LOVE games into their places. What
cannot be placed stays, with the reason in a note beside it."""
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from gsgames.systems import ENTRIES

DROP = "Add games here"
README = "Read me.txt"
NOT_SORTED = "Not sorted.txt"
# endings that several consoles use, or that are one part of a disc of several files: the player places those
UNSURE = ("bin", "zip", "7z", "iso", "img", "cue", "m3u", "ccd", "toc", "mdf", "cbn")
HOMES = {}
for _e in ENTRIES:
    for _t in _e.types:
        if _t not in UNSURE:
            HOMES.setdefault(_t, _e.folder)       # the first entry that lists it: the folder the menu shows first
PICO8 = re.compile(r"pico-8_(.+?)_raspi\.zip", re.I)
CARTS = ".lexaloffle/pico-8/carts"


@dataclass(frozen=True)
class Place:
    kind: str                           # "rom", "roms-zip", "pico8", "p8", "tic", "love", "no909"
    to: Path                            # the folder it goes into (for pico8: the folder it becomes)
    what: str                           # for the news: "MGBA", "PICO-8 0.2.7"


def ours(name):
    """The drop folder's own files, never sorted."""
    return name in (README, NOT_SORTED)


def _ending(name):
    name = name.lower()
    return "p8.png" if name.endswith(".p8.png") else PurePosixPath(name).suffix[1:]


def _folders(ending):
    return [e.folder for e in ENTRIES if ending in e.types]


def _unique(items):
    return list(dict.fromkeys(items))


def _zip(f, games):
    """A Place for a zip, or the reason it has none."""
    try:
        with zipfile.ZipFile(f) as z:
            names = [m.filename for m in z.infolist() if not m.is_dir()]
    except (zipfile.BadZipFile, OSError):
        return "%s: it is not a zip that can be opened." % f.name
    found = PICO8.fullmatch(f.name)
    if found:
        if "pico-8/pico8_dyn" in names:
            return Place("pico8", games / "PICO-8/pico-8", "PICO-8 " + found.group(1))
        return "%s: there is no PICO-8 for Raspberry Pi in it." % f.name
    homes = {HOMES.get(_ending(n)) for n in names}
    if names and len(homes) == 1 and None not in homes:
        folder = homes.pop()
        return Place("roms-zip", games / folder, folder)
    return "%s: a zip of files the GameShell does not know; unpack it into the folder of its console yourself." % f.name


def place(f, data, home):
    """Where the dropped file f goes: a Place, or the sentence for Not sorted.txt."""
    data, home, games = Path(data), Path(home), Path(data) / "games"
    name, ending = f.name, _ending(f.name)
    if ending == "zip":
        return _zip(f, games)
    if name.lower() == "no-909.love":
        return Place("no909", games / "No.909", "No.909")
    if ending == "love":
        return Place("love", games / "Love2D", "Love2D")
    if ending in ("p8", "p8.png"):
        return Place("p8", home / CARTS, "PICO-8")
    if ending == "tic":
        return Place("tic", games / "TIC-80", "TIC-80")
    if ending in HOMES:
        return Place("rom", games / HOMES[ending], HOMES[ending])
    if ending in UNSURE:
        could = _unique(_folders(ending))
        if could:
            return "%s: it could be for %s; put it into the right one yourself." % (name, ", ".join(could))
    return "%s: the GameShell does not know this kind of file." % name
