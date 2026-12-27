"""Add games here: a folder in the games share. A file dropped there is put where it belongs: a ROM into the folder of its
console, the PICO-8 zip for Raspberry Pi over PICO-8 (the old one kept), carts and LOVE games into their places. What
cannot be placed stays, with the reason in a note beside it."""
import re
import filecmp
import shutil
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from gsgames import extras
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


def homes(marks=None):
    """{ending: folder}, with those of the extras that are added."""
    found = dict(HOMES)
    for x in extras.added(marks):
        found.update(x.drops)
    return found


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
    return [e.folder for e in (*ENTRIES, *extras.entries()) if ending in e.types]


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
    known = homes()
    into = {known.get(_ending(n)) for n in names}
    if names and len(into) == 1 and None not in into:
        folder = into.pop()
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
    folder = homes().get(ending)
    if folder:
        return Place("rom", games / folder, folder)
    if ending in UNSURE:
        could = _unique(_folders(ending))
        if could:
            return "%s: it could be for %s; put it into the right one yourself." % (name, ", ".join(could))
    return "%s: the GameShell does not know this kind of file." % name


def hint(name, drop, cloud):
    """Where to drop the file a Home entry lacks: with the address while TinyCloud shares the games drive."""
    if cloud and cloud.get("on") and cloud.get("address"):
        return "%s is not here yet. Drop %s into \\\\%s\\games\\%s" % (name, drop, cloud["address"], DROP)
    return ("%s is not here yet. Turn on TinyCloud and drop %s into games\\%s, or put the card in a PC and drop it there."
            % (name, drop, DROP))


# ---- sorting
READ_ME = """Put games here and the GameShell puts them where they belong:
- PICO-8: the zip for Raspberry Pi (pico-8_..._raspi.zip). The old PICO-8 is kept next to it.
- ROMs: .gba .gb .gbc .nes .sfc .md .gg .gen .smd .32x .col .lnx .n64 .z64 .v64 .pbp and the other endings of
  Retro Games, alone or in a zip of one console.
- PICO-8 carts (.p8 .p8.png), TIC-80 carts (.tic), LOVE games (.love).
- Diablo's .mpq files, for DevilutionX (once it is added in Settings, Extras).
A file leaves this folder once it is sorted. A file that replaces another moves the old one into .Trash of that folder.
Files the GameShell cannot place stay here, with the reason in "Not sorted.txt".
"""
STEADY = 5                              # seconds without a change before a file is touched: Samba writes in parts
VERSION = re.compile(rb"v(\d[\w.]*)")


def _crlf(text):
    return text.replace("\n", "\r\n").encode()


def prepare(drop):
    """The folder, and its read-me as it should be."""
    drop = Path(drop)
    drop.mkdir(parents=True, exist_ok=True)
    readme, text = drop / README, _crlf(READ_ME)
    if not readme.is_file() or readme.read_bytes() != text:
        readme.write_bytes(text)


def steady(f, now, seen=None):
    """Not being written any more: its time is STEADY seconds old, or its size and time have stayed the same since a
    look STEADY seconds ago (the clock can be behind a PC's file times: the GameShell has no clock of its own)."""
    st = f.stat()
    if 0 <= now - st.st_mtime and now - st.st_mtime >= STEADY:
        return True
    if seen is None:
        return False
    key, before = (st.st_size, st.st_mtime), seen.get(f.name)
    if before and before[0] == key:
        return now - before[1] >= STEADY
    seen[f.name] = (key, now)
    return False


def _free(folder, name):
    """A name in folder that nothing has yet: name, else "stem (2).ext" and so on."""
    new, n = folder / name, 1
    stem, suffix = (name[:-7], name[-7:]) if name.lower().endswith(".p8.png") else (Path(name).stem, Path(name).suffix)
    while new.exists():
        n += 1
        new = folder / ("%s (%d)%s" % (stem, n, suffix))
    return new


def _trash(f):
    """Moves f into .Trash of its folder, where Retro Games does not list it and a PC can bring it back."""
    folder = f.parent / ".Trash"
    folder.mkdir(exist_ok=True)
    new = _free(folder, f.name)
    f.rename(new)
    return new


def _put(src, folder, name=None):
    """The file src into folder as name. True when something new is there, False when it was there already. Files are
    compared a piece at a time: a disc image can be bigger than the GameShell's memory."""
    folder.mkdir(parents=True, exist_ok=True)
    to = folder / (name or src.name)
    if to.is_file():
        if filecmp.cmp(to, src, shallow=False):
            src.unlink()
            return False
        _trash(to)
    shutil.move(str(src), str(to))
    return True


def _members(z, strip=0):
    """The files of a zip as (parts below the stripped folders, info), refusing names that lead out."""
    for m in z.infolist():
        name = PurePosixPath(m.filename)
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("a file in it leads out of its folder")
        if not m.is_dir() and len(name.parts) > strip:
            yield name.parts[strip:], m


def _version(folder):
    for n in ("pico-8_manual.txt", "pico-8.txt", "readme_pico-8.txt"):
        try:
            found = VERSION.search((folder / n).read_bytes())
        except OSError:
            continue
        if found:
            return found.group(1).decode()
    return ""


def _pico8(f, p):
    """PICO-8 from its zip: unpacked whole beside the old one, which is kept as pico-8-<version>-old."""
    version = p.what.split()[-1]
    if p.to.is_dir() and _version(p.to) == version:
        f.unlink()
        return "%s is already here" % p.what
    new = p.to.parent / ".pico-8.new"
    shutil.rmtree(new, ignore_errors=True)
    try:
        with zipfile.ZipFile(f) as z:
            for parts, m in _members(z, strip=1):
                to = new.joinpath(*parts)
                to.parent.mkdir(parents=True, exist_ok=True)
                with z.open(m) as src, open(to, "wb") as out:
                    shutil.copyfileobj(src, out)
        if p.to.exists():
            old = _version(p.to)
            p.to.rename(_free(p.to.parent, "pico-8-%s-old" % old if old else "pico-8-old"))
        new.rename(p.to)
    finally:
        shutil.rmtree(new, ignore_errors=True)
    f.unlink()
    return "%s added" % p.what


def _roms_zip(f, p):
    added = 0
    p.to.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(f) as z:
        for parts, m in _members(z):
            temp = p.to / (".%s.new" % parts[-1])         # whole before it takes the ROM's name
            try:
                with z.open(m) as src, open(temp, "wb") as out:
                    shutil.copyfileobj(src, out)
                added += _put(temp, p.to, parts[-1])
            finally:
                temp.unlink(missing_ok=True)
    f.unlink()
    return added


def sort(drop, data, home, now, seen=None):
    """Sorts what lies in drop. Returns (sentences for the news, how many files are still arriving). seen: what earlier
    looks of the same run saw, for steady()."""
    drop = Path(drop)
    news, games, waiting, reasons = [], {}, 0, []
    for f in sorted(drop.iterdir()) if drop.is_dir() else ():
        if ours(f.name) or not f.is_file() or f.name.startswith("."):
            continue
        if not steady(f, now, seen):
            waiting += 1
            continue
        p = place(f, data, home)
        if isinstance(p, str):
            reasons.append(p)
            continue
        try:
            if p.kind == "pico8":
                news.append(_pico8(f, p))
            elif p.kind == "roms-zip":
                games[p.what] = games.get(p.what, 0) + _roms_zip(f, p)
            else:
                games[p.what] = games.get(p.what, 0) + _put(f, p.to)
        except (ValueError, zipfile.BadZipFile, OSError) as x:
            reasons.append("%s: it could not be placed (%s)." % (f.name, x))
    news += ["%d game%s added to %s" % (n, "" if n == 1 else "s", what) for what, n in games.items() if n]
    note = drop / NOT_SORTED
    text = _crlf("".join(r + "\n" for r in reasons))
    if reasons and not (note.is_file() and note.read_bytes() == text):     # a write would start gs-add again
        note.write_bytes(text)
    elif not reasons and note.exists():
        note.unlink()
    return news, waiting


# ---- gs-add, started by gs-add.path when the folder changes, and once at start
NEWS = Path("/run/gs-add/news")         # one sentence a line; the launcher shows them and removes the file
PATIENCE = 600                          # seconds a file may go on arriving


def main(argv, data=Path("/data"), home=Path.home(), news=NEWS, sleep=time.sleep, clock=time.time):
    games = Path(data) / "games"
    if not games.is_dir():              # the games part is not there
        return 0
    drop, said, end, seen = games / DROP, [], clock() + PATIENCE, {}
    prepare(drop)
    while True:
        new, waiting = sort(drop, data, home, clock(), seen)
        said += new
        if not waiting or clock() >= end:
            break
        sleep(STEADY)
    if said:
        news.parent.mkdir(parents=True, exist_ok=True)
        with open(news, "a") as out:
            out.write("".join(s + "\n" for s in said))
    return 0
