"""Sound Volume, in nine steps; below the first one it is silent."""
from gslauncher.pages.knob import Knob


class Sound(Knob):
    title, command, low = "Sound Volume", "volume", 0
    hints = {"nav": "Nav", "b": "Back", "a": "Headphones"}
    only = False                                    # the speaker stays off, whatever is plugged in
    own_volume = True                               # the app draws no bars over this page

    def enter(self):
        super().enter()
        self.app.do("headphones", self._only)

    def _only(self, value):
        self.only = value

    def event(self, event):
        if event.get("event") == "volume":
            self.value, self.app.dirty = event["value"], True

    def key(self, name):
        if name in ("a", "start"):
            self.app.do("headphones", self._only, to=not self.only)
        else:
            super().key(name)

    def draw(self, c):
        self.draw_knob(c, "vol", 97)
        if self.only:
            c.text((8, 6), c.lang.tr("Headphones only"), "varela", 12, "High", width=110)


def open(app):
    app.push(Sound())
