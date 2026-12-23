"""Home, from folders, as in ClockworkOS 0.5: "20_Retro Games" is the entry "Retro Games", the number is its place.

Ours are in /usr/share/gameshell/menu, the user's in /home/cpi/apps/Menu. An entry is a page of the launcher (only ours:
<name>.page with the name of a module), a program (<name>.sh, or <name>/<name>.sh), an emulator (a folder with an
action.config), or a folder with more entries."""
import os
from dataclasses import dataclass
from pathlib import Path

from gsgames import extras
from gsgames.systems import ENTRIES, Entry

GAMES = ("/home/cpi/games/", "/data/games/")
# programs of 0.5 that we have ourselves, by the name of their file
OURS = {"PocketSNES": "pocketsnes", "gpsp": "gpsp", "pcsx": "pcsx", "mupen64plus": "mupen64plus", "uae4arm": "uae4arm"}
RETRO = "20_Retro Games"


@dataclass(frozen=True)
class MenuEntry:
    order: str                          # the file's name, by which entries are sorted
    name: str
    kind: str                           # "page", "app", "program", "emulator", "folder"
    path: Path
    icon: str                           # a place in a skin, or a file
    ours: bool = False                  # in our menu folder: may hold pages and apps


def shown(file):
    """The name of an entry, or "" when this is none."""
    if not file.isprintable() or file.startswith("."):
        return ""
    parts = file.split("_")
    return (parts[1] if len(parts) > 1 else parts[0]).strip()


def _icon(folder, name, inner=""):
    """The entry's own picture, or the skin's. Entries of a folder have theirs in that folder of the skin, as on 0.5
    ("Menu/GameShell/21_Indie Games/2048.png")."""
    own = folder / (name + ".png")
    return str(own) if own.is_file() else "Menu/GameShell/%s%s.png" % (inner, name)


def _entry(p, ours, inner=""):
    if p.is_dir():
        name = shown(p.name)
        if not name:
            return None
        if (p / "action.config").is_file():
            return MenuEntry(p.name, name, "emulator", p, _icon(p, name, inner)) if emulator(p) else None
        program = p / (name + ".sh")
        if program.is_file():
            return MenuEntry(p.name, name, "program", program, _icon(p, name, inner))
        return MenuEntry(p.name, name, "folder", p, _icon(p, name, inner), ours)
    name = shown(p.stem)
    kind = {".sh": "program", ".page": "page" if ours else None, ".app": "app" if ours else None}.get(p.suffix.lower())
    return MenuEntry(p.name, name, kind, p, _icon(p.parent, name, inner)) if name and kind and p.is_file() else None


def inside(e, users):
    """The folders a folder entry shows: one of ours holds pages and apps, and takes the player's folder of the same
    name too (their 0.5 "21_Indie Games"); one of the player's holds only programs, lists and folders."""
    return [e.path, Path(users) / e.path.name] if e.ours else [Path("/nowhere"), e.path]


def _place(e):
    number = "_" in e.order
    return (e.order if number else "98_" + e.order).casefold()


def read(folders, inner=""):
    """All entries in their order. The first folder is ours when it holds pages; its entries win. inner: the folder's
    place in the skin, for example "21_Indie Games/" (see inside)."""
    found = {}
    for n, folder in enumerate(folders):
        try:
            files = sorted(os.listdir(folder))
        except OSError:
            continue
        for f in files:
            try:
                e = _entry(folder / f, ours=n == 0, inner=inner)
            except (OSError, ValueError):
                continue
            if e:
                found.setdefault(e.name.casefold(), e)
    return sorted(found.values(), key=_place)


def emulator(folder):
    """The entry that an action.config describes, or None when it says too little. Old emulators become ours."""
    said = {}
    for line in (folder / "action.config").read_bytes().decode("utf-8", "replace").splitlines():
        key, _, value = line.partition("=")
        said[key.strip()] = value.strip()
    split = lambda key: tuple(x.strip().lstrip(".").lower() for x in said.get(key, "").split(",") if x.strip())
    rom, so, launcher, types = said.get("ROM", "").rstrip("/"), said.get("ROM_SO", ""), said.get("LAUNCHER", ""), split("EXT")
    if not rom or not types or not (so or launcher) or said.get("FILETYPE", "file") != "file":
        return None
    for g in GAMES:
        rom = rom.removeprefix(g)
    program = so.rpartition("/")[2]
    if program.endswith("_libretro.so"):
        run = "core:" + program.removesuffix("_libretro.so")
    elif program in OURS:
        run = "alone:" + OURS[program]
    else:
        run = "own:" + (launcher + " " + so).strip()
    return Entry(shown(folder.name), rom, types, run, hide=tuple(x.strip().lower() for x in said.get("EXCLUDE", "").split(",") if x.strip()))


def systems(users, marks=None):
    """[(entry, icon)]: 0.5's fifteen, the added extras, and what the user added to their own "20_Retro Games"."""
    ours = (*ENTRIES, *extras.entries(marks))
    found = [(e, "Menu/GameShell/20_Retro Games/%s.png" % e.name) for e in ours]
    have = {e.name.casefold() for e in ours}
    for m in read([Path("/nowhere"), users / RETRO]):
        if m.kind == "emulator" and m.name.casefold() not in have:
            found.append((emulator(m.path), m.icon))
    return found
