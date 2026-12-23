"""The folders and games of one entry. With os.scandir, because a card may hold thousands and the processor is slow."""
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from gsgames.systems import belongs, locate

NOT_GAMES = ("mame2003-plus",)          # MAME's own notes, which 0.5 kept next to its games


def listing(e, games, sub=""):
    """(folders, games), by name. A missing folder is an empty one. The entry's other folders come first, as ":GBA"."""
    where, folders, found = locate(e, games, sub), [], []
    others = [":" + f for f in e.also if (games / f).is_dir()] if not sub else []
    try:
        with os.scandir(where) as all_of_them:
            for p in all_of_them:
                if p.name.startswith("."):
                    continue
                if p.name.rpartition(".")[2].lower() in e.types and "." in p.name:
                    if p.name.lower() not in e.hide and p.is_file():
                        found.append(p.name)
                        continue
                if p.name not in NOT_GAMES and p.name.lower() not in e.hide and p.is_dir():
                    folders.append(p.name)
    except OSError as x:                # not there, or damaged: the other systems are still shown
        if not isinstance(x, FileNotFoundError):
            print("%s: %s" % (e.folder, x), file=sys.stderr)
    return others + sorted(folders, key=str.casefold), sorted(found, key=str.casefold)


def count(e, games, sub=""):
    folders, found = listing(e, games, sub)
    return len(found) + sum(count(e, games, f if not sub else sub + "/" + f) for f in folders)


@dataclass
class Extra:
    """What the player put beside a game of the same name."""
    alias: str = ""                     # <game>.alias: another name to show
    picture: Path | None = None         # <game>.png or .jpg


def extras(folder):
    """{name of the game without its ending, lower case: Extra}"""
    found = {}
    try:
        with os.scandir(folder) as all_of_them:
            names = [p.name for p in all_of_them if p.name.lower().endswith((".alias", ".png", ".jpg"))]
    except OSError:
        return found
    for n in names:
        stem, _, kind = n.rpartition(".")
        x = found.setdefault(stem.lower(), Extra())
        if kind.lower() != "alias":
            x.picture = Path(folder) / n
            continue
        try:
            x.alias = (Path(folder) / n).read_bytes()[:400].decode("utf-8", "ignore").strip()
        except OSError:
            pass
    return found


def trash(e, game, games):
    """Moves a game into .Trash in its system's folder, where a PC can bring it back. Returns its new place."""
    folder = games / belongs(e, game, games)[0] / ".Trash"
    folder.mkdir(exist_ok=True)
    new, n = folder / game.name, 1
    while new.exists():
        n += 1
        new = folder / ("%s (%d)%s" % (game.stem, n, game.suffix))
    game.rename(new)
    return new
