"""Speed: 1008 MHz, or more at the player's own risk. The warning comes before every test, the test before every use.
What it does, and what happens after a freeze, is the helper's (gshelper/speed.py)."""
from gslauncher.page import ListPage, Page, Row

NORMAL = 1008
WARNING = "Overclocking, at your own risk. %s MHz is warmer and uses more battery. It can crash games, lose a save or wear the chip out sooner. " \
          "The GameShell tests itself first, for %s, and may freeze and restart. Go on?"
WARNING_1400 = "Overclocking, at your own risk. %s MHz is warmer and uses more battery. It can crash games, lose a save or wear the chip out sooner. " \
               "The GameShell tests itself first, for %s, and may freeze and restart. Not every GameShell can do this. Go on?"
ENDS = {"failed": "This GameShell makes mistakes at %s MHz. It stays at the speed it had.",
        "warm": "Too warm to finish the test at %s MHz. Let it cool down and try again, or use a lower speed."}
STOPPED = "The GameShell stopped during the test at %s MHz. That speed is not used."
POWER = "At 1400 MHz the GameShell needs more power than USB alone gives. Put a battery in first."
WAIT = "If it freezes, it starts again by itself within a minute. If it is off, press the power button."
AGAIN = "The GameShell was not switched off properly while it ran at %s MHz. It is at normal speed now. Use %s MHz again?"


class Speed(ListPage):
    title, hints = "Speed", {"nav": "Nav", "b": "Back", "a": "Select"}

    def enter(self):
        self.app.do("speed", self._list)

    def _list(self, now):
        tr = self.app.tr
        rows = []
        for x in now["speeds"]:
            mhz, state = x["mhz"], x["state"]
            label = tr("%s MHz (normal)") % mhz if mhz == NORMAL else "%d MHz" % mhz
            value = {"new": tr("Not tested"), "failed": tr("Failed"), "battery": tr("Needs a battery")}.get(state, "")
            active = mhz == now["chosen"]
            rows.append(Row(label, value, active=active, raw=True, data=mhz, do=None if active else lambda m=mhz, s=state: self._choose(m, s)))
        if len(rows) == 1:
            rows.append(Row("This kernel has no other speeds.", readonly=True))
        self.set_rows(rows)

    def _choose(self, mhz, state):
        if state == "passed":
            self.app.do("speed-set", self._list, refused=self._refused, mhz=mhz)
        elif state == "battery":
            self.app.say(POWER)
        elif self.app.downloads.busy:               # a freeze would spoil what is written
            self.app.say("Please wait until the download is done.")
        else:
            tr = self.app.tr
            most = mhz == 1400
            text = tr(WARNING_1400 if most else WARNING) % (mhz, "3 " + tr("minutes") if most else "1 " + tr("minute"))
            self.app.ask(text, "Yes", lambda: self.app.push(Test(mhz)))

    def _refused(self, why):
        self.app.say(why)
        self.enter()                                # which one is in use now?


class Test(Page):
    """While the GameShell tests itself. Only B does anything."""
    __test__ = False                                # not one of pytest's
    title, hints = "Speed", {"b": "Stop"}

    def __init__(self, mhz):
        self.mhz, self.left, self.celsius, self.begun, self.stopping = mhz, {1200: 60, 1400: 180}[mhz], None, False, False

    def enter(self):
        if not self.begun:
            self.begun = True
            self.app.idle.busy = True               # nobody presses anything for minutes: it must not switch itself off
            self.app.do("speed-test", refused=self._end, mhz=self.mhz)

    def leave(self):
        self.app.idle.busy = False

    def key(self, name):
        if name != "b":
            return
        if self.stopping:                           # the helper does not answer: out all the same
            return self._end()
        self.stopping = True
        self.app.do("speed-test-stop", refused=self._end)

    def event(self, event):
        if event.get("event") == "speed-test":
            self.left, self.celsius, self.app.dirty = event["left"], event["celsius"], True
        elif event.get("event") == "connected":     # the helper was started again, and its test is over
            self._end()

    def ended(self, result):
        """Also when another page lies over this one (app.report)."""
        self._end(self.app.tr(ENDS[result]) % self.mhz if result in ENDS else "")

    def _end(self, words=""):
        app = self.app
        if app.page is self:
            app.back()
        elif self in app.pages:                     # under an update, which keeps the GameShell awake itself, or the credits
            from gslauncher.pages.update import Updating
            app.pages.remove(self)
            app.idle.busy = any(isinstance(p, Updating) for p in app.pages)
        if words:
            app.say(words)

    def lines(self):
        return "%d:%02d" % divmod(self.left, 60), "" if self.celsius is None else "%d °C" % self.celsius

    def draw(self, c):
        c.surface.fill(c.theme.color("White"))
        tr, (left, warm) = c.lang.tr, self.lines()
        c.text((160, 16), tr("Testing %s MHz") % self.mhz, "varela", 18, "Text", align="center")
        c.text((160, 44), left, "varela", 60, "Text", align="center")
        c.text((160, 118), warm, "varela", 18, "Text", align="center")
        for i, line in enumerate(c.wrapped(tr("Stopping...") if self.stopping else tr(WAIT), "varela", 12, 290)):
            c.text((160, 150 + 17 * i), line, "varela", 12, "Text", align="center")


def news(app, now):
    """What happened before this start. True: it was said. Only from Home."""
    what, mhz = now["news"]["what"], now["news"]["mhz"]
    if what == "failed":
        app.say(app.tr(STOPPED) % mhz)
        app.helper.ask("speed-seen")
    elif any(x["mhz"] == mhz for x in now["speeds"]):           # the older kernel lacks it: the question waits for the newer one
        def use(m):
            return lambda: app.do("speed-set", mhz=m)
        app.ask(app.tr(AGAIN) % (mhz, mhz), "Yes", use(mhz), no="No", title="Speed", refuse=use(NORMAL))


def open(app):
    app.push(Speed())
