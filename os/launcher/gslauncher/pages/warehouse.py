"""Warehouse: 0.5's store of games on GitHub (docs/os/classic-apps.md, section 3), with the design's fixes: a game is
installed when its folder is there, Update reaches games, a level starts at its top, Remove asks with the game's name.
Downloads belong to the launcher (app.downloads), so they go on when the player leaves this page or plays. Themes are
listed, downloaded and removed like games; A puts one on."""
import threading
from pathlib import Path

import pygame

from gsgames import play, warehouse
from gsgames.fetch import Failed
from gsgames.warehouse import BUILT_IN, DEFAULT, GAMES, THEMES, Item, Store
from gslauncher.page import BACK, ICONS, OK, ListPage, Page, Row
from gslauncher.pages import skins

ADD = Item("Add new warehouse...", "", "add_house")
TOP_HINTS = {"nav": "Nav", "y": "Update", "x": "Remove", "b": "Back", "a": "Select"}
FOLDER_HINTS = {"nav": "Nav", "b": "Back", "a": "Select"}
THINGS = (*GAMES, "theme")                       # what is downloaded, not opened
GAME_HINTS = {"nav": "Nav", "y": "Preview", "x": "Remove", "b": "Back", "a": "Select"}


class Warehouse(ListPage):
    title, label_x = "Warehouse", 27                # 0.5: the label after its 18x18 icon

    def __init__(self, store, get=warehouse.get, head=warehouse.head):
        super().__init__()
        self.store, self.get, self.head = store, get, head
        self.levels = []                                # the lists opened below the top: (item, its rows)
        self.new = set()                                # files of installed games that changed on GitHub
        self.said = set()                               # failed downloads already said

    # ---- rows
    @property
    def items(self):
        return self.levels[-1][1] if self.levels else [*self.store.houses(), THEMES, ADD]

    def enter(self):
        self.show()

    def show(self, top=False):
        """The rows of the level shown; top: the choice goes to the first row (a new level)."""
        items = self.items
        self.hints = TOP_HINTS if not self.levels else GAME_HINTS if any(i.type in THINGS for i in items) else FOLDER_HINTS
        self.set_rows([self._row(i) for i in items])
        if top:
            self.choose(0)
            self.top = 0

    def _row(self, i):
        if i.type == "add_house":
            return Row(i.title, icon=(ICONS % "add", 0), data=i, do=self._add)
        if i.type == "themes":
            return Row("Theme Manager", icon=(ICONS % "ware", 0), data=i, do=lambda: self._open(i))
        if i.type in ("source", "dir"):
            grey = i.type == "dir" and self.store.read_quietly(i) is None
            return Row(i.title, icon=(ICONS % "ware", 0), raw=True, readonly=grey, data=i, do=lambda: self._open(i))
        here = self.store.installed(i)
        return Row(i.title, icon=(ICONS % ("app" if here else "appdling"), 0), raw=True, readonly=not here,
                   active=i.type == "theme" and self._worn(i), value=self._value(i), data=i, do=lambda: self._game(i))

    def _value(self, i):
        d = self.app.downloads if self.app else None
        percent = d and d.percent(i.file)
        if percent is not None:
            return "Waiting" if d.waiting(i.file) else "%d%%" % percent
        return "New" if i.file in self.new else "by " + i.author if i.type == "theme" and i.author else ""

    # ---- levels
    def _open(self, item):
        try:
            rows = self.store.read(item)
        except ValueError:
            return self.app.say("Open house failed")
        if rows is None:
            return self.app.push(Loading(item, self.store, self.get, lambda: self._open(item)))
        self.levels.append((item, rows))
        self.show(top=True)
        self._look_for_updates(rows)

    def _look_for_updates(self, rows):
        """Installed games whose archive changed on GitHub get "New": asked in a thread, one HEAD each."""
        mine = [i for i in rows if i.type in GAMES and self.store.installed(i)]

        def ask():
            for i in mine:
                try:
                    if self.store.changed(i, self.head(i.file)):
                        self.new.add(i.file)
                except Failed:
                    return
        if mine:
            threading.Thread(target=ask, daemon=True).start()

    def key(self, name):
        item = self.row.data if self.row else None
        if name in BACK and self.levels:
            self.levels.pop()
            self.show(top=True)
        elif name == "y" and item:
            if item.type in ("source", "themes"):
                self.store.forget(item)
                self.app.say("Done")
            elif item.type in THINGS and item.shots:
                self.app.push(Preview(item, self.store, self.get))
        elif name == "x" and item:
            if not self.levels and item.type == "source" and item not in BUILT_IN:
                self.app.ask("Remove %s?" % item.title, "Yes", lambda: (self.store.remove_house(item), self.show()), title="Are you sure?")
            elif item.type in THINGS and self.store.installed(item):
                self.app.ask("Remove %s?" % item.title, "Yes", lambda: self._remove(item), title="Are you sure?")
        else:
            super().key(name)

    # ---- warehouses
    def _add(self):
        def added(text):
            said = self.store.add_house(text)
            if said:
                self.app.say(said)
            self.show()
        self.app.keyboard("Enter warehouse addr", added, DEFAULT.title)

    # ---- games
    def _game(self, item):
        d = self.app.downloads
        if d.percent(item.file) is not None:
            return self.app.say("Getting the %s now" % ("theme" if item.type == "theme" else "game"), 0.8)
        reason = self.store.known(item)
        if reason:
            return self.app.say(reason)
        if not self.store.installed(item):
            return self._download(item)
        if item.type == "theme":
            skins.choose(self.app, self.store.where(item))
            return self.show()
        if item.file in self.new:
            return self.app.ask("Update %s?" % item.title, "Yes", lambda: self._download(item))
        self._play(item)

    def _download(self, item):
        self.new.discard(item.file)
        self.said.discard(item.file)
        self.app.downloads.start(item.file, item.file, self.store.cached(item.file),
                                 lambda archive, headers: self.store.install(item, archive, headers), item.size)
        self.show()

    def _worn(self, item):
        return self.app is not None and self.app.state.get("skin", "") == str(self.store.where(item))

    def _remove(self, item):
        if item.type == "theme" and self._worn(item):
            skins.choose(self.app, None)
        self.store.remove(item)
        self.show()

    def _play(self, item):
        data = self.store.data
        if item.type in ("pico8", "tic80"):
            self.app.play(lambda: play.run_cart(item.type, self.store.where(item), data))
            return
        folder = self.store.folder(item)
        love = sorted(f for f in folder.glob("*.love") if not f.name.startswith("."))      # not a Mac's "._" copy
        if love:
            self.app.play(lambda: play.run_love(love[0], item.title))
        else:
            self.app.play(lambda: play.run_program(folder / (item.title + ".sh"), item.title))

    # ---- while downloads run
    @property
    def nap(self):
        return 0.5 if self.app and self.app.downloads.busy or self.new else 2

    def tick(self, now):
        d, changed = self.app.downloads, False
        for i, r in enumerate(self.rows):
            item = r.data
            if item is None or item.type not in THINGS:
                continue
            failed = d.failed(item.file)
            if failed and item.file not in self.said:
                self.said.add(item.file)
                d.cancel(item.file)
                self.app.say(failed)
            new = self._row(item)
            if (new.value, new.readonly) != (r.value, r.readonly):
                self.rows[i], changed = new, True
        return changed


class Loading(Page):
    """0.5's: "Loading" while a list comes; "Fetch house failed" when it does not. B stops it."""
    title, hints = "Warehouse", {"nav": "Nav.", "b": "Back"}

    def __init__(self, item, store, get, then):
        self.item, self.store, self.get, self.then = item, store, get, then
        self.text, self.result, self.stop = "Loading", None, threading.Event()

    def enter(self):
        if self.result is None:
            threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            self.get(self.item.file, self.store.cached(self.item.file), lambda d, t: None, self.stop)
            self.result = "ok"
        except Exception:                               # Failed, and what nobody foresaw: never "Loading" forever
            self.result = "failed"

    def key(self, name):
        if name in BACK:
            self.stop.set()
            self.app.back()

    def tick(self, now):
        if self.result == "ok" and self.app.page is self:
            self.result = "done"
            self.app.back()
            self.then()
            return True
        if self.result == "failed" and self.text != "Fetch house failed":
            self.text = "Fetch house failed"
            return True
        return False

    nap = 0.4

    def draw(self, c):
        c.paper()
        text = c.lang.tr(self.text)
        c.text(((320 - c.measure(text, "varela", 18)[0]) / 2, 98), text, "varela", 18, "Text")


def _fitting(s, most=(320, 195)):
    """A picture larger than the page, made as large as it."""
    scale = min(m / n for m, n in zip(most, s.get_size()))
    if scale >= 1:
        return s
    whole = pygame.Surface(s.get_size(), pygame.SRCALPHA, 32)
    whole.blit(s, (0, 0))
    return pygame.transform.smoothscale(whole, [max(1, round(n * scale)) for n in s.get_size()])


class Preview(Page):
    """0.5's: the game's picture, as big as it is when it fits, in the middle; "Loading" while it comes."""
    title, hints, nap = "Preview", {"nav": "Nav.", "b": "Back"}, 0.3

    def __init__(self, item, store, get):
        self.item, self.store, self.get = item, store, get
        self.file, self.picture, self.stop = store.cached(item.shots), None, threading.Event()

    def enter(self):
        if not self.file.is_file():
            threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            self.get(self.item.shots, self.file, lambda d, t: None, self.stop)
        except Exception:
            pass

    def key(self, name):
        if name in BACK:
            self.stop.set()
            self.app.back()

    def tick(self, now):
        if self.picture is None and self.file.is_file():
            try:
                self.picture = _fitting(pygame.image.load(str(self.file)))
            except pygame.error:
                return False
            return True
        return False

    def draw(self, c):
        c.paper()
        if self.picture is None and self.file.is_file():
            self.tick(0)
        if self.picture is None:
            text = c.lang.tr("Loading")
            c.text(((320 - c.measure(text, "varela", 13)[0]) / 2, 98), text, "varela", 13, "Text")
        else:
            c.icon(self.picture, (160, 98), center=True)


def open(app, store=None, get=warehouse.get, head=warehouse.head):
    wrong = app.card()                                  # /data without the games part is not ours to write
    if wrong:
        return app.say(wrong)
    app.push(Warehouse(store or Store(app.data, app.user), get, head))
