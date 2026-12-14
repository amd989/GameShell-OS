"""The light of the screen, 1 to 9."""
from gslauncher.pages.knob import Knob


class Brightness(Knob):
    title, command = "Brightness", "brightness"

    def draw(self, c):
        self.draw_knob(c, "light", 108)


def open(app):
    app.push(Brightness())
