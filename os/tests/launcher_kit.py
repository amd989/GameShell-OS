"""What the launcher's tests share: an app without a screen, a helper that answers by hand, and pictures to compare."""
from conftest import OUT, SRC
from gslauncher.app import App                      # before pygame: it leaves out what we do not need
import pygame
from gslauncher.canvas import Canvas
from gslauncher.lang import Lang
from gslauncher.theme import Theme

SHARE = SRC / "launcher/files/usr/share/gameshell"
DEFAULT, LANGS, PICTURES = SHARE / "skins/default", SHARE / "langs", SRC / "tests/pictures"
A, B, X, Y = "j", "k", "u", "i"                     # what the keypad types, with the letters printed on the GameShell
UP, DOWN, LEFT, RIGHT, MENU, START, SELECT = "up", "down", "left", "right", "escape", "return", "space"


class Helper:
    """Remembers what it was asked. answers: what it says, by command; a function gets the arguments."""
    def __init__(self):
        self.asked, self.answers, self.waiting = [], {}, []

    def ask(self, do, then=None, **args):
        self.asked.append((do, args))
        a = self.answers.get(do, {"ok": True, "value": None})
        a = a(**args) if callable(a) else a
        if then:
            then(a)

    def files(self):
        return []

    def events(self):
        e, self.waiting = self.waiting, []
        return e


class TestApp(App):
    __test__ = False
    still = True

    def press(self, *keys, wait=0.5):
        """Presses these one after the other, with time in between, and lets every movement end."""
        for k in keys:
            self.run_once([k], self.now + wait)
            self.run_once([], self.now + 0.4)
        return self.page

    def wait(self, seconds):
        self.run_once([], self.now + seconds)


def make(tmp_path, page, language="00_English.ini", skin=None, width=320):
    theme, lang = Theme(skin, DEFAULT), Lang(LANGS, language)
    (tmp_path / "home").mkdir(exist_ok=True), (tmp_path / "data/games").mkdir(parents=True, exist_ok=True)
    app = TestApp(Canvas(theme, lang, width=width), theme, lang, Helper(), tmp_path / "home", tmp_path / "data", clock=lambda: 100.0)
    app.status.clock, app.status.battery, app.status.volume, app.status.wifi, app.status.bluetooth = "12:14", 70, 60, 80, True
    app.card = lambda: ""                               # it is there
    app.push(page)
    return app


def picture(name, app):
    """The screen looks like the approved picture. The new one is always in os/out/pictures."""
    app.dirty = True
    app.run_once([], app.now)
    new = app.canvas.surface
    (OUT / "pictures").mkdir(exist_ok=True)
    pygame.image.save(new, str(OUT / "pictures" / (name + ".png")))
    if (OUT / "pictures/.new").exists():                # to look at them all before approving: touch os/out/pictures/.new
        return
    old = PICTURES / (name + ".png")
    assert old.exists(), "there is no approved picture %s yet" % name
    approved = pygame.image.load(str(old))
    assert approved.get_size() == new.get_size(), "%s is %dx%d, the approved one %dx%d" % (name, *new.get_size(), *approved.get_size())
    wanted = pygame.Surface(new.get_size(), 0, new)
    wanted.blit(approved, (0, 0))
    every = new.get_width() * new.get_height()
    same = pygame.mask.from_threshold(new, (0, 0, 0), (25, 25, 25, 255), wanted).count()
    assert every - same <= every // 200, "%s looks different in %d places" % (name, every - same)    # 0.5 %
