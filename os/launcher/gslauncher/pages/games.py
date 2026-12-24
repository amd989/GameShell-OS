"""The games of one system, with the buttons of 0.5: Select makes a favourite, Right shows them, Y deletes, X looks again.
On 0.5 a favourite left this list; here it stays and has a heart."""
import threading
from dataclasses import replace

import pygame

from gsgames import play, scan, systems
from gslauncher.page import BACK, HEIGHT, ListPage, Row

SYS = "sys.py/gameshell/icons/sys.png"
BOX = (112, 150)                                    # the most a picture beside the list takes
TOO_BIG = 4_000_000                                 # bytes


def load(path):
    """A picture of the player's, small enough for its place, or None."""
    try:
        if path.stat().st_size > TOO_BIG:
            return None
        s = pygame.image.load(str(path))
        n = min(BOX[0] / s.get_width(), BOX[1] / s.get_height(), 1)
        s32 = pygame.Surface(s.get_size(), pygame.SRCALPHA, 32)
        s32.blit(s, (0, 0))
        return pygame.transform.smoothscale(s32, (max(1, round(s.get_width() * n)), max(1, round(s.get_height() * n))))
    except (OSError, pygame.error, ValueError):
        return None


def heart(color):
    """A small full heart. The skins only have a big one, on white."""
    s = pygame.Surface((64, 60), pygame.SRCALPHA, 32)
    s.fill((*color[:3], 0))
    for x in (17, 46):
        pygame.draw.circle(s, color, (x, 18), 17)
    pygame.draw.polygon(s, color, ((3, 27), (60, 27), (32, 59), (31, 59)))
    pygame.draw.rect(s, color, (17, 16, 30, 12))
    return pygame.transform.smoothscale(s, (16, 15))


class Games(ListPage):
    row_height, label_x = 32, 23
    nap = 0.1                                       # the picture beside the list comes 0.2 s after the choice

    def __init__(self, entry, title=""):
        super().__init__(title=title or entry.name)
        self.entry, self.looked = entry, None
        self.picture, self.resting, self.job = None, (None, 0.0), None
        self.heart = None                           # (its colour, the picture)

    # ---- what is shown
    def where(self, name):
        """The file or folder that a name of this entry stands for."""
        return systems.locate(self.entry, self.app.data / "games", name)

    def enter(self):
        wrong = self.app.card()
        self.looked = self.app.now if wrong else None
        self.empty = wrong
        same = self.row.data[0] if self.row else None
        found = [] if wrong else self.find()
        self.set_rows(found, same=(lambda r: r.data[0] == same) if same else None)

    def game(self, name, extras):
        """A row for a game, by its name below the folder of the entry."""
        stem = name.rpartition("/")[2].rpartition(".")[0].lower()
        x = extras.get(stem, scan.Extra())
        return Row(x.alias or name.rpartition("/")[2], icon=(SYS, 1), raw=True, data=(name, x.picture), do=lambda: self._play(name))

    def favourite(self, row):
        return bool(row.data) and self.app.favourites.has(self.entry.name, row.data[0])

    def _play(self, name):
        self.app.play(lambda: play.play(self.entry, self.where(name), self.app.user, self.app.data))

    @property
    def chosen(self):
        """The name of the chosen game, or None on a folder or nothing."""
        return self.row.data[0] if self.row and self.row.data and self.row.icon[1] == 1 else None

    # ---- the picture beside the list
    def tick(self, now):
        if self.looked is not None and now - self.looked >= 1:
            self.enter()
            return True
        wanted = self.row.data[1] if self.row and self.row.data else None
        if wanted != self.resting[0]:
            self.resting, changed, self.picture = (wanted, now), self.picture is not None, None
            return changed
        if wanted and self.picture is None and self.job is None and now - self.resting[1] >= 0.2:
            self.job = result = [wanted]
            threading.Thread(target=lambda: result.append(load(wanted)), daemon=True).start()
        if self.job and len(self.job) == 2:
            (path, self.picture), self.job = self.job, None
            if path != self.resting[0]:
                self.picture = None
            elif self.picture is None:
                self.resting = (wanted, float("inf"))       # it cannot be read: not again and again
            return True
        return False

    def draw_row(self, c, r, y):
        """A favourite has a heart where the others have a sheet of paper."""
        if not self.favourite(r):
            return super().draw_row(c, r, y)
        super().draw_row(c, replace(r, icon=None), y)
        color = c.theme.color("Text")
        if self.heart is None or self.heart[0] != color:
            self.heart = color, heart(color)
        c.icon(self.heart[1], (12, y + self.row_height / 2), center=True)

    def draw(self, c):
        super().draw(c)
        if self.picture:
            w, h = self.picture.get_size()
            x, y = c.width - (20 if self.long else 12) - w, (HEIGHT - h) // 2
            c.box((x - 4, y - 4, w + 8, h + 8), "White")
            c.box((x - 4, y - 4, w + 8, h + 8), "Line", border=1)
            c.icon(self.picture, (x, y))


class Folder(Games):
    hints = {"nav": "Nav", "y": "Del", "x": "Scan", "b": "Back", "a": "Run", "select": "AddFav"}

    def __init__(self, entry, sub=""):
        super().__init__(entry, sub.rpartition("/")[2].removeprefix(":"))
        self.sub = sub

    def find(self):
        app, sub = self.app, self.sub + "/" if self.sub else ""
        folders, games = scan.listing(self.entry, app.data / "games", self.sub)
        extras = scan.extras(self.where(self.sub))
        if not folders and not games:
            self.empty = app.tr("No games here yet. Copy them to the folder games/%s on the GAMES drive. Their names end in: %s") % (
                self.entry.folder, " ".join(self.entry.types))
        return ([Row(f.removeprefix(":"), icon=(SYS, 0), raw=True, data=(sub + f, None), do=lambda f=f: app.push(Folder(self.entry, sub + f))) for f in folders]
                + [self.game(sub + g, extras) for g in games])

    def key(self, name):
        if name == "x":
            self.enter()
        elif name == "right":
            self.app.push(Favourite(self.entry))
        elif name == "select" and self.chosen:
            self.app.favourites.add(self.entry.name, self.chosen)
            self.app.say(self.app.tr("ADdFavList") + "\n" + self.app.tr("Right opens the list"), 2)
        elif name == "y" and self.chosen:
            game = self.where(self.chosen)
            self.app.ask("ConfirmDeleteQ", "Yes", lambda: self._delete(game), title="DeleteConfirm")
        else:
            super().key(name)

    def _delete(self, game):
        try:
            scan.trash(self.entry, game, self.app.data / "games")
        except OSError:
            return self.app.say("This could not be deleted. Start the GameShell again, it checks the card then.")
        self._gone()

    def _gone(self):
        """The chosen game is not in this list any more: choose the next one."""
        at = self.at
        self.set_rows(self.rows[:at] + self.rows[at + 1:])


class Favourite(Games):
    hints = {"nav": "Nav", "y": "Remove", "x": "Scan", "b": "Back", "a": "Run"}

    def __init__(self, entry):
        super().__init__(entry, "FavouriteGames")

    def find(self):
        rows, extras = [], {}
        for name in self.app.favourites.list(self.entry.name):
            folder = name.rpartition("/")[0]
            if self.where(name).is_file():
                if folder not in extras:
                    extras[folder] = scan.extras(self.where(folder))
                rows.append(self.game(name, extras[folder]))
        if not rows:
            self.empty = "No favourites yet. Choose a game and press Select."
        return rows

    def key(self, name):
        if name == "x":
            self.enter()
        elif name == "left" or name in BACK:
            self.app.back()
        elif name == "y" and self.chosen:
            self.app.favourites.remove(self.entry.name, self.chosen)
            self.app.say("Deleting", 0.6)
            self.enter()
        else:
            super().key(name)


def open(app, entry):
    app.push(Folder(entry))
