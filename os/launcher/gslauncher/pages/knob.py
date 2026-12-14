"""The big round knob of Sound Volume and Brightness. Left and Right turn it."""
from gslauncher.page import ICONS, Page

POINTER = (82, 63)


class Knob(Page):
    hints = {"nav": "Nav", "b": "Back"}
    low, high, command = 1, 9, ""

    def __init__(self):
        self.value = None                           # until the helper has said it

    def enter(self):
        self.app.do(self.command, self._is)

    def _is(self, value):
        self.value = value

    def key(self, name):
        if name in ("left", "right"):
            if self.value is not None:
                new = max(self.low, min(self.high, self.value + (1 if name == "right" else -1)))
                if new != self.value:
                    self.app.do(self.command, self._is, to=new)
        else:
            super().key(name)

    def draw_knob(self, c, picture, y):
        c.surface.fill(c.theme.color("White"))
        c.icon(ICONS % picture, (160, y), center=True)
        c.icon(ICONS % "scale", (160, 97), max(0, (self.value or 1) - 1), POINTER, center=True)
