"""Sound Volume, in nine steps; below the first one it is silent."""
from gslauncher.pages.knob import Knob


class Sound(Knob):
    title, command, low = "Sound Volume", "volume", 0
    hints = {"nav": "Nav", "b": "Back", "a": "Headphones"}
    only = False                                    # the speaker stays off, whatever is plugged in
    note = ""
    own_volume = True                               # the app draws no bars over this page
    outputs, at = (), 0                             # where sound can go; Up and Down choose when there are several

    def enter(self):
        super().enter()
        self.app.do("headphones", self._only)
        self.app.do("outputs", self._outputs, lambda error: None)
        self.app.do("bluetooth-list", self._bluetooth, lambda error: None)

    def _bluetooth(self, found):
        heads = any(d.get("sound") and d.get("paired") for d in (found or {}).get("devices", []))
        self.note = "Sound over Bluetooth comes with a later update." if heads else ""

    def _only(self, value):
        self.only = value

    def _outputs(self, found):
        self.outputs = list(found or ())
        self.at = next((i for i, o in enumerate(self.outputs) if o["active"]), 0)
        self._hints()

    def _hints(self):
        chip = not self.outputs or self.outputs[self.at]["kind"] == "chip"
        self.hints = {"nav": "Nav", "b": "Back", **({"a": "Headphones"} if chip else {})}

    def event(self, event):
        if event.get("event") == "volume":
            self.value, self.app.dirty = event["value"], True
        elif event.get("event") == "output":
            self.value = event["level"]
            self.app.do("outputs", self._outputs, lambda error: None)
            self.app.dirty = True

    def key(self, name):
        if name in ("a", "start"):
            if "a" in self.hints:
                self.app.do("headphones", self._only, to=not self.only)
        elif name in ("up", "down") and len(self.outputs) > 1:
            self.at = (self.at + (1 if name == "down" else -1)) % len(self.outputs)
            self.app.do("output", None, to=self.outputs[self.at]["id"])
            self._hints()
        else:
            super().key(name)

    def draw(self, c):
        self.draw_knob(c, "vol", 97)
        if len(self.outputs) > 1:
            for i, o in enumerate(self.outputs[:4]):
                name = c.lang.tr(o["name"]) if o["kind"] != "bluetooth" else o["name"]
                c.text((8, 6 + 15 * i), ("> " if i == self.at else "   ") + name, "varela", 12, "High" if i == self.at else "ReadOnlyText", width=120)
        elif self.only:
            c.text((8, 6), c.lang.tr("Wired headphones only"), "varela", 12, "High", width=150)
        if self.note:
            for i, l in enumerate(c.wrapped(c.lang.tr(self.note), "varela", 11, 120)[:4]):
                c.text((314, 6 + 13 * i), l, "varela", 11, "ReadOnlyText", align="right")


def open(app):
    app.push(Sound())
