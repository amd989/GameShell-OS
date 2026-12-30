"""Puts the launcher together and starts it."""
import importlib
import logging
import re
import signal
from pathlib import Path

from gsgames import add, apps, play
from gshelper.state import State
from gslauncher import menu
from gslauncher.alive import Alive
from gslauncher.app import App
from gslauncher.canvas import Canvas
from gslauncher.client import Client
from gslauncher.display import Display
from gslauncher.lang import Lang
from gslauncher.page import Entry, IconPage
from gslauncher.pages import skins
from gslauncher.theme import Theme

SHARE, SOCKET = Path("/usr/share/gameshell"), Path("/run/gs-helper/socket")
DATA = Path("/data")


def page(name):
    """A module of gslauncher.pages. Loaded when it is opened: a broken one costs nothing until then."""
    if not re.fullmatch(r"[a-z_]+", name):
        raise ValueError(name)
    return importlib.import_module("gslauncher.pages." + name)


class Menu(IconPage):
    """Home, and the folders in it."""
    def __init__(self, title, folders, inner=""):
        self.folders, self.inner = folders, inner
        super().__init__(title, self._read())

    def _read(self):
        return [Entry(e.name, e.icon, lambda e=e: self._open(e)) for e in menu.read(self.folders, self.inner)]

    def refresh(self):
        """Programs may have come or gone. The chosen entry stays chosen, or its place when it is gone."""
        name = self.entries[self.at].name if self.entries else ""
        self.entries = self._read()
        at = next((i for i, e in enumerate(self.entries) if e.name == name), min(self.at, max(0, len(self.entries) - 1)))
        self.at, self.old, self.since = at, at, None

    def _open(self, e):
        if e.kind == "page":
            page(e.path.read_text().strip()).open(self.app)
        elif e.kind == "folder":
            self.app.push(Menu(e.name, menu.inside(e, self.app.users_menu), e.path.name + "/"))
        elif e.kind == "app":
            row, data = apps.APPS.get(e.path.read_text().strip()), DATA
            # /data is there even without the games part (an empty mount point): ask the card, as the game lists do
            wrong = row and apps.uses_games(row) and self.app.card()
            lacking = row and apps.missing(row, data)
            if row is None:
                self.app.say("%s is not there any more." % e.name)
            elif wrong:
                self.app.say(wrong)
            elif lacking and row.fetch:
                page("fetch").open(self.app, row, data)
            elif lacking and row.drop:                  # gs-add can place it: say where to drop it
                say = lambda cloud: self.app.say(add.hint(row.name, row.drop, cloud))
                self.app.do("tinycloud", say, refused=lambda error: say(None))
            elif lacking:
                self.app.say(lacking)
            else:
                self.app.play(lambda: play.run_app(row, data), apps.opening(row, data))
        elif e.kind == "emulator":
            page("games").open(self.app, menu.emulator(e.path))
        else:
            self.app.play(lambda: play.run_program(e.path, e.name))


def home(users):
    return Menu("GameShell", [SHARE / "menu", *users])


def listen(app):
    signal.signal(signal.SIGTERM, lambda *_: setattr(app, "ending", True))


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    user = Path.home()
    state = State(user / ".config/gameshell/launcher.json")
    theme = Theme(skins.place(user, DATA, state.get("skin", "")), SHARE / "skins/default")
    lang = Lang(SHARE / "langs", state.get("language", ""))
    app = App(Canvas(theme, lang, Display()), theme, lang, Client(SOCKET), user, DATA)
    app.alive, app.langs, app.default_skin = Alive(), SHARE / "langs", SHARE / "skins/default"
    listen(app)
    app.push(home([app.users_menu]))
    app.run()
