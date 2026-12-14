"""The folders and games of one entry."""
from pathlib import PurePosixPath

from gsgames.systems import ending

NOT_GAMES = ("mame2003-plus",)          # MAME's own notes, which 0.5 kept next to its games


def listing(e, games, sub=""):
    """(folders, games), by name. A missing folder is an empty one."""
    if ".." in PurePosixPath(sub).parts or sub.startswith("/"):
        raise ValueError(sub)
    top = games / e.folder / sub
    found = [p for p in top.iterdir() if not p.name.startswith(".")] if top.is_dir() else []
    by_name = lambda p: p.name.casefold()
    folders = [p.name for p in sorted(found, key=by_name) if p.is_dir() and p.name not in NOT_GAMES]
    return folders, [p.name for p in sorted(found, key=by_name)
                     if ending(p) in e.types and p.name.lower() not in e.hide and p.is_file()]
