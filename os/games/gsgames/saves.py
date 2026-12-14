"""Saves live in saves/<system> on the games part, in the same subfolders as the games. 0.5 kept them next to the games."""
import os
import shutil

PART = ".gs-part"                       # a copy that is not finished


def save_dir(e, game, games, saves):
    try:                                # /home/cpi/games, as on 0.5, is a link to the games part
        sub = game.parent.resolve().relative_to((games / e.folder).resolve())
    except ValueError:                  # a game from somewhere else
        sub = ""
    return saves / e.folder / sub


def _copy(old, new):
    new.parent.mkdir(parents=True, exist_ok=True)
    part = new.with_name(new.name + PART)
    with open(old, "rb") as src, open(part, "wb") as dst:
        shutil.copyfileobj(src, dst)
        dst.flush()
        os.fsync(dst.fileno())
    os.replace(part, new)


def bring_over(game, target):
    """Copies 0.5's saves of this game, where there is no newer one. Returns the new files."""
    old = [(p, target / p.name) for p in (game.with_suffix(s) for s in (".srm", ".rtc", ".sav"))]
    sav, srm = old[2][0], old[0][0]
    if game.suffix.lower() == ".gba" and not srm.exists():      # gpSP's, under the name RetroArch looks for today
        old.append((sav, target / srm.name))
    mame = game.parent / "mame2003-plus"
    if mame.is_dir():
        old += [(p, target / p.relative_to(game.parent)) for p in sorted(mame.rglob("*"))]
    done = []
    for src, dst in old:
        if src.is_file() and not dst.exists():
            try:
                _copy(src, dst)
                done.append(dst)
            except OSError as e:
                print("could not bring over %s: %s" % (src, e))
    return done
