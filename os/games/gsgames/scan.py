"""The folders and games of one entry. With os.scandir, because a card may hold thousands and the processor is slow."""
import os
import sys

NOT_GAMES = ("mame2003-plus",)          # MAME's own notes, which 0.5 kept next to its games


def listing(e, games, sub=""):
    """(folders, games), by name. A missing folder is an empty one."""
    if ".." in sub.split("/") or sub.startswith("/"):
        raise ValueError(sub)
    folders, found = [], []
    try:
        with os.scandir(games / e.folder / sub) as all_of_them:
            for p in all_of_them:
                if p.name.startswith("."):
                    continue
                if p.name.rpartition(".")[2].lower() in e.types and "." in p.name:
                    if p.name.lower() not in e.hide and p.is_file():
                        found.append(p.name)
                        continue
                if p.name not in NOT_GAMES and p.is_dir():
                    folders.append(p.name)
    except OSError as x:                # not there, or damaged: the other systems are still shown
        if not isinstance(x, FileNotFoundError):
            print("%s: %s" % (e.folder, x), file=sys.stderr)
    return sorted(folders, key=str.casefold), sorted(found, key=str.casefold)


def count(e, games, sub=""):
    folders, found = listing(e, games, sub)
    return len(found) + sum(count(e, games, f if not sub else sub + "/" + f) for f in folders)
