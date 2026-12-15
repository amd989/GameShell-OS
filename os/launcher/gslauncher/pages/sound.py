"""Sound Volume, in nine steps; below the first one it is silent."""
from gslauncher.pages.knob import Knob


class Sound(Knob):
    title, command, low = "Sound Volume", "volume", 0
    hints = {"nav": "Nav", "b": "Back", "a": "Headphones"}
    only = False                                    # the speaker stays off, whatever is plugged in
    note = ""
    own_volume = True                               # the app draws no bars over this page

    def enter(self):
        super().enter()
        self.app.do("headphones", self._only)
        self.app.do("bluetooth-list", self._bluetooth, lambda error: None)

    def _bluetooth(self, found):
        heads = any(d.get("sound") and d.get("paired") for d in (found or {}).get("devices", []))
        self.note = "Sound over Bluetooth comes with a later update." if heads else ""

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
            c.text((8, 6), c.lang.tr("Wired headphones only"), "varela", 12, "High", width=150)
        if self.note:
            for i, l in enumerate(c.wrapped(c.lang.tr(self.note), "varela", 11, 120)[:4]):
                c.text((314, 6 + 13 * i), l, "varela", 11, "ReadOnlyText", align="right")


def open(app):
    app.push(Sound())
