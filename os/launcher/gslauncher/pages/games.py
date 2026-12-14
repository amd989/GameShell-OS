"""The games of one system."""
from gsgames import play
from gsgames.scan import listing
from gslauncher.page import ListPage, Row

SYS = "sys.py/gameshell/icons/sys.png"


class Games(ListPage):
    row_height, label_x = 32, 23
    hints = {"nav": "Nav", "b": "Back", "a": "Run"}

    def __init__(self, entry, sub=""):
        super().__init__(title=sub.rpartition("/")[2] or entry.name)
        self.entry, self.sub = entry, sub

    def enter(self):
        here = self.app.data / "games"
        folders, games = listing(self.entry, here, self.sub)
        self.set_rows([Row(f, icon=(SYS, 0), raw=True, do=lambda f=f: self.app.push(Games(self.entry, (self.sub + "/" + f).strip("/")))) for f in folders]
                      + [Row(g, icon=(SYS, 1), raw=True, do=lambda g=g: self._play(here / self.entry.folder / self.sub / g)) for g in games])

    def _play(self, game):
        self.app.play(lambda: play.play(self.entry, game, self.app.user, self.app.data))


def open(app, entry):
    app.push(Games(entry))
