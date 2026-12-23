"""How the extras start that are not cores of RetroArch: Heretic, Hexen and Strife in Debian's Chocolate Doom, and the
player's own DraStic."""
from pathlib import Path

from gsgames import apps
from gsgames.standalone import CannotStart, Start

GAMES = Path("/usr/games")
AGAIN = "It can be added again in Settings, Extras."
# the beginning of the file's name: the program. hexdd.wad is Hexen's second part, played on top of the first.
WADS = {"heretic": "heretic", "hexen": "hexen", "hexdd": "hexen", "strife": "strife"}


def _wad(folder, name):
    """A file by its name; capitals do not matter."""
    return next((f for f in sorted(folder.iterdir()) if f.name.lower() == name), None)


def _id(game, home, save_dir):
    name = game.name.lower()
    program = next((p for start, p in WADS.items() if name.startswith(start)), None)
    if not program:
        raise CannotStart("This entry plays Heretic, Hexen and Strife. The file's name has to begin with heretic, hexen or strife.")
    if name.startswith("strife0"):                              # it ends with a missing picture; its makers do not support it
        raise CannotStart("The demo of Strife does not run in this program. It plays the full game, strife1.wad, version 1.2 or later.")
    if not (GAMES / ("chocolate-" + program)).exists():
        raise CannotStart("The program for this game is not installed (chocolate-%s). %s" % (program, AGAIN))
    files = ["-iwad", str(game)]
    if name.startswith("hexdd"):
        first = _wad(game.parent, "hexen.wad")
        if not first:
            raise CannotStart("hexdd.wad needs hexen.wad beside it.")
        files = ["-iwad", str(first), "-file", str(game)]
    apps.first_settings(apps.App("id", "id", ()), home)         # the keypad's keys, before it writes its own
    return Start([str(GAMES / ("chocolate-" + program)), *files, "-savedir", str(save_dir)], home)


def _drastic(game, home, data):
    """A closed program that we may not pass on. It wants to run in its own folder, where it keeps its saves too."""
    for folder in (home / "apps/emulators/drastic", data / "games/NDS/drastic"):       # D.E.O.T.'s place; one for Windows
        if (folder / "drastic").is_file():
            return Start([str(folder / "drastic"), str(game)], folder, fallback="cage")
    raise CannotStart("DraStic cannot be included. Copy your own drastic folder, all of it, to games/NDS/drastic on the GAMES drive.")


def start(name, game, home, data, save_dir):
    return _id(game, home, save_dir) if name == "id" else _drastic(game, home, data)
