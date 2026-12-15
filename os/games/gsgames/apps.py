"""Programs of Home that are not games of a list: Cave Story, TIC-80, the indie games, the utils. A menu file
<name>.app names a row of APPS, as <name>.page names a page of the launcher. Rows of programs the player adds say what
to copy from their 0.5 card, and where."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from gsgames.fetch import Fetch

NO_GAMES = "The games part of the card is not there."
COPY = "Copy %s from your 0.5 card into games/%s on the GAMES drive."


@dataclass(frozen=True)
class App:
    id: str
    name: str
    run: tuple                          # the command; {found}, {games}, {data} and {home} are filled in
    needs: tuple = ()                   # files in games/<folder>, or one folder below it
    folder: str = ""                    # in games/ on the GAMES drive
    copy: str = ""                      # 0.5's folder, for the sentence when the files are missing
    cage: str = ""                      # "": straight on the screen; "wayland" or "x11" (Xwayland) inside cage
    env: Mapping = field(default_factory=dict)
    home: str = ""                      # where it runs, and may write; empty: the folder its files were found in
    fetch: Fetch | None = None          # a download the player may ask for
    fallback: str = ""                  # "cage": started again inside cage when it ends at once with an error


APPS = {}


def where(app, data):
    """The folder that holds all of the row's files: games/<folder>, or one folder below it (0.5's folder copied as
    it is). None when they are not there."""
    top = Path(data) / "games" / app.folder
    has = lambda d: all((d / n).exists() for n in app.needs)
    if has(top):
        return top
    try:
        below = sorted(d for d in top.iterdir() if d.is_dir())
    except OSError:
        return None
    return next((d for d in below if has(d)), None)


def missing(app, data):
    """What the player must add before the row can run, in one sentence; "" when nothing."""
    if not app.needs:
        return ""
    if not Path(data).is_dir():
        return NO_GAMES
    return "" if where(app, data) else COPY % (app.copy, app.folder)
