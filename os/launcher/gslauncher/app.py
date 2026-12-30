"""The loop: keys in, picture out. Knows the pages on top of each other, and survives any of them breaking."""
import logging
import time

from gsgames import add, settings
from gsgames.play import held
from gsgames.favourites import Favourites
from gshelper.state import State
from gslauncher import bars, card, dialogs
from gslauncher.downloads import Downloads
from gslauncher.alive import Alive
from gslauncher.idle import Idle
from gslauncher.page import Page

log = logging.getLogger("launcher")
# What the keypad types, besides the four letters that depend on the buttons layout
FIXED = {"return": "start", "escape": "menu", "space": "select", "h": "lk1", "y": "lk2", "o": "lk4", "l": "lk5"}
CODE = ["up", "up", "down", "down", "left", "left", "right", "right", "a", "b"]


class Credits(Page):
    title, hints = "GameShell", {"b": "Back"}
    lines = ("GameShell OS", "", "Look, icons and manners: ClockworkPi's launcher", "by the people of clockworkpi.com", "",
             "Free software, GPL-3.0", "Made by its users, for its users")

    def key(self, name):
        self.app.back()

    def draw(self, c):
        c.paper()
        c.icon("sys.py/gameshell/icons/GS.png", (160, 55), center=True)
        for i, l in enumerate(self.lines):
            c.text((160, 106 + 12 * i), l, "varela", 15 if i == 0 else 11, "Text", align="center")


class App:
    def __init__(self, canvas, theme, lang, helper, user, data, clock=time.monotonic):
        self.canvas, self.theme, self.lang, self.helper, self.user, self.data, self.clock = canvas, theme, lang, helper, user, data, clock
        self.now, self.pages, self.status = clock(), [], bars.Status()
        self.message, self.message_ends, self.closed = "", None, None       # None: until a button is pressed. Then closed()
        self.loud = None                                # (level, until when its bars are shown)
        self.dirty, self.ending, self.typed, self.holding = True, False, [], False
        self.layout = settings.layout(user)
        self.alive, self.users_menu, self.state = Alive({}), user / "apps/Menu", State(user / ".config/gameshell/launcher.json")
        self.status.percent = self.state.get("percent", False)
        self.idle, self.farewell = Idle(self.state.get("power", ""), self.now), ""
        self.favourites = Favourites(user / ".config/gameshell/favourites.json")
        self.card_note, self.card_said = card.NOTE, False
        self.langs = self.default_skin = None           # folders, for the pages that offer others
        self.news = add.NEWS                            # what gs-add placed, said once
        self.speed = None                               # what the helper has to say about the speed, until Home is seen
        self.sleep = ""                                 # and about sleep
        self.downloads = Downloads()                    # Warehouse's: they outlive its page

    def use(self, theme=None, lang=None):
        """Another skin or language, at once. False: this skin breaks the launcher, so nothing was changed."""
        old = self.theme, self.lang
        self.theme, self.lang = theme or self.theme, lang or self.lang
        self.canvas.use(self.theme, self.lang)
        try:
            with self.canvas.part(self.canvas.area):
                for page in (self.home, self.page):
                    with self.canvas.fitting(page):
                        page.draw(self.canvas)
            self._bars()
        except Exception:
            log.exception("skin")
            self.theme, self.lang = old
            self.canvas.use(*old)
            return False
        finally:
            self.dirty = True
        return True

    def tr(self, text):
        return self.lang.tr(text)

    # ---- pages
    @property
    def page(self):
        return self.pages[-1]

    @property
    def home(self):
        return self.pages[0]

    def below(self, page):
        return self.pages[self.pages.index(page) - 1]

    def push(self, page):
        page.app = self
        self.pages.append(page)
        self.dirty = True
        self._call(page, "enter")

    def back(self, levels=1):
        for _ in range(levels):
            if len(self.pages) > 1:
                page = self.pages.pop()
                self._call(page, "leave")
        self.dirty = True
        self._call(self.page, "enter")

    def _call(self, page, what, *args):
        """A page that breaks is closed, with a sentence. Only Home has to work: without it the plain list takes over."""
        return self._guarded(page, lambda *a: getattr(page, what)(*a), *args)

    def _guarded(self, page, f, *args):
        try:
            return f(*args)
        except Exception:
            if page is self.home:
                raise
            log.exception("%s", type(page).__name__)
            if page in self.pages:
                del self.pages[self.pages.index(page):]
            self.dirty = True
            self.say("%s did not work." % self.tr(page.title))

    def card(self):
        """Why the games part of the card cannot be used at the moment, or nothing."""
        return card.trouble(self.data, self.card_note)

    # ---- talking to the player
    def say(self, text, seconds=None, closed=None):
        self.message, self.message_ends, self.closed, self.dirty = text, None if seconds is None else self.now + seconds, closed, True

    def ask(self, text, yes, do, no="Cancel", title="ConfirmQ", refuse=None):
        self.push(dialogs.Question(text, yes, do, no, title, refuse))

    def keyboard(self, title, do, text=""):
        self.push(dialogs.Keyboard(title, do, text))

    def show_volume(self, level):
        self.loud, self.dirty = (level, self.now + 1.5), True

    def do(self, name, then=None, refused=None, **args):
        """Asks the helper. then(value) is called when it worked; what went wrong is said, or given to refused(error). All
        only while the page that asked is still there."""
        page = self.page

        def answered(a):
            if page in self.pages:
                self.dirty = True
                if a["ok"]:
                    if then:
                        self._guarded(page, then, a["value"])
                else:
                    self._guarded(page, refused or self.say, a["error"])
        self.helper.ask(name, answered, **args)

    # ---- one round
    def button(self, raw):
        """The button for what the keypad typed, in the chosen layout."""
        for button, key in settings.LAYOUTS[self.layout].items():
            if raw == key:
                return button
        return FIXED.get(raw, raw)

    def _press(self, raw):
        self.holding = raw.endswith("*")
        name = self.button(raw.rstrip("*"))
        if self.holding and name not in ("up", "down", "left", "right") and not isinstance(self.page, dialogs.Keyboard):
            return                                      # holding A or B would run through page after page
        self.typed = (self.typed + [name])[-len(CODE):]
        self.dirty = True
        if self.message:
            waiting = self.message_ends is None
            self.message = ""
            if waiting:
                if self.closed:
                    self.closed()
                return
        if self.typed == CODE:
            self.push(Credits())
        else:
            self._call(self.page, "key", name)

    def run_once(self, events, now):
        """events: what the keypad typed. Returns True when a new picture was drawn."""
        self.now = now
        for e in self.helper.events():
            self.report(e)
        self._news()
        if self.speed and self.page is self.home and not self.message:
            from gslauncher.pages import speed          # only then: it costs time at the start
            said, self.speed = self.speed, None
            speed.news(self, said)
        if self.sleep and self.page is self.home and not self.message:
            from gslauncher.pages import sleep
            said, self.sleep = self.sleep, ""
            sleep.news(self, said)
        self.downloads.settle()                         # never during a game: this round does not run then
        if self.status.downloading != self.downloads.busy:
            self.status.downloading, self.dirty = self.downloads.busy, True
        for raw in events:
            awake = self.idle.state == "on"
            use = self.idle.key(now) == "use"
            if not awake:
                self._wake()
            if use:
                self._press(raw)
        self._rest(self.idle.tick(now))
        if self.message and self.message_ends is not None and now >= self.message_ends:
            self.message, self.dirty = "", True
        if self.loud and now >= self.loud[1]:
            self.loud, self.dirty = None, True
        clock = time.strftime("%H:%M")
        if clock != self.status.clock and not self.still:
            self.status.clock, self.dirty = clock, True
        if self._call(self.page, "tick", now):
            self.dirty = True
        if not self.dirty or self.idle.state == "off" or self.farewell:
            return False
        self.dirty = False
        self.draw()
        return True

    def _news(self):
        """What gs-add placed (Add games here): said for a few seconds, once."""
        try:
            text = self.news.read_text()
            self.news.unlink()
        except OSError:
            return
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if lines:
            self.say(", ".join(lines), seconds=4)

    # ---- nobody there
    def _rest(self, what):
        if what == "dim":
            self.helper.ask("screen", to="dim")
        elif what == "off":
            self.helper.ask("screen", to="off")
            self.helper.ask("light", to="blink")
        elif what == "countdown":
            self._wake()
            self.push(dialogs.Countdown(lambda: self.switch("off")))

    def _wake(self):
        self.helper.ask("screen", to="on")
        self.helper.ask("light", to="on")
        self.dirty = True
        if isinstance(self.page, dialogs.Countdown):
            self.back()

    # ---- switching off
    def switch(self, to):
        """Off or reboot, with a picture until the end."""
        def answered(a):
            if not a["ok"]:
                self.farewell = ""
                self.say(a["error"])
        self.goodbye()
        self.helper.ask("power", answered, to=to)

    def goodbye(self):
        """SEE YOU, or GAME OVER when the battery is nearly empty. Also when the power button was pressed."""
        low = self.status.battery is not None and self.status.battery < 20
        self.farewell = "gameover" if low else "seeyou"
        self.helper.ask("screen", to="on")
        with self.canvas.fitting(None):                 # a picture of 320: in the middle of a TV
            self.canvas.icon("wallpaper/%s.png" % self.farewell, (0, 0))
        self.canvas.show()

    still = False                                       # tests stop the clock

    def report(self, event):
        kind = event.get("event")
        if kind == "connected":
            self.helper.ask("wifi-saving", to=self.idle.profile == "supersaving")
            self.helper.ask("status", lambda a: self.report({"event": "status", **(a["value"] or {})}) if a["ok"] else None)
            self.helper.ask("update-state", lambda a: self.report({"event": "update", **a["value"]}) if a["ok"] and a["value"] else None)
            self.helper.ask("speed-ready", lambda a: setattr(self, "speed", a["value"] if a["ok"] and a["value"] and a["value"]["news"] else None))
            self.helper.ask("sleep-state", lambda a: setattr(self, "sleep", a["value"]["news"] if a["ok"] and a["value"] else ""))
        if kind in ("awake", "sleep-refused"):
            self.idle.back(self.now)
            self._wake()
            why = event.get("error") or event.get("why")
            if why and self.now - event["at"] < 5:      # not after the game in which it happened
                self.say(why)
        if kind == "speed-tested":
            for page in [p for p in self.pages if hasattr(p, "ended")]:     # an update may lie over it
                self._call(page, "ended", event["result"])
        if kind == "update":
            from gslauncher.pages import update         # only then: it costs time at the start
            update.report(self, event)
        if kind == "status":
            for name in ("battery", "charging", "usb", "volume", "wifi", "bluetooth", "airplane"):
                if name in event and getattr(self.status, name) != event[name]:
                    setattr(self.status, name, event[name])
                    self.dirty = True
            self.idle.plugged = self.status.usb
            if self.status.usb and self.idle.state == "countdown":
                self.idle.back(self.now)
                self._wake()
        elif kind == "battery-low":
            self.say(self.tr("The battery is low: %s left") % ("%d %%" % event["value"]))
        elif kind == "volume" and not getattr(self.page, "own_volume", False):
            self.show_volume(event["value"])
        self._call(self.page, "event", event)

    def draw(self):
        c, page = self.canvas, self.page
        if page.full:
            with c.fitting(page):
                self._call(page, "draw", c)
            return c.show()
        with c.part(c.area):
            with c.fitting(page):
                self._call(page, "draw", c)
            if page is not self.page:                   # it broke while drawing
                page = self.page
                with c.fitting(page):
                    self._call(page, "draw", c)
            if self.loud:
                for i in range(self.loud[0]):
                    c.box(((c.width - 320) // 2 + 80 + i * 20, 80, 10, 40), c.theme.seen("Front", "White", least=100), 3)
            if self.message:
                dialogs.message(c, self.tr(self.message))
        self._bars()
        c.show()

    def _bars(self):
        c = self.canvas
        with c.part((0, 0, c.width, c.area.top)):
            bars.title(c, self.tr(self.page.title), self.status)
        with c.part((0, c.area.bottom, c.width, c.surface.get_height() - c.area.bottom)):
            bars.footer(self.canvas, self.page.hints)

    # ---- the real thing
    def play(self, do, saying=""):
        """Gives the screen away, does it (a game, a program), and takes the screen back. do() returns an Outcome.
        saying: what stands there until the program draws, when that takes long."""
        self.say(saying or "Launching")
        self.draw()
        self.canvas.close()
        try:
            with self.alive.during_a_game():
                outcome = do()
                self.released()
        finally:
            self.canvas.open()                          # what was typed before that belonged to the game
        self.message = ""
        self.now = self.clock()
        self.idle.back(self.now)                        # whoever played was there
        if outcome and outcome.message:
            self.say(outcome.message)
        self._call(self.page, "enter")
        self.dirty = True
        return outcome

    @staticmethod
    def released():
        """Waits until nobody holds a button any more, MENU from ending the game for example."""
        end = time.monotonic() + 10
        while held() and time.monotonic() < end:
            time.sleep(0.05)

    @property
    def patience(self):
        """How long to sleep until somebody presses something. While the screen is dark nothing is drawn, whatever has changed."""
        dark = self.idle.state == "off" or self.farewell
        return 0 if (self.page.moving or self.dirty) and not dark else self.page.nap

    def run(self):
        self.canvas.open()
        self.run_once([], self.clock())
        self.alive.ready()
        while not self.ending:
            self.alive.beat()
            # asleep until somebody presses something, the helper says something, or it is time for a look at the clock
            self.run_once(self.canvas.display.keys(self.patience, self.helper.files()), self.clock())
        if not self.farewell:                           # the power button, or an update of the launcher
            self.goodbye()
