"""Airplane Mode: all radio off. The GameShell on the left pulls its antenna in."""
import pygame

from gslauncher.page import ICONS, OK, Page


class Airplane(Page):
    title = "Airplane Mode"
    hints = {"nav": "Nav", "x": "Rescue", "b": "Back", "a": "Toggle"}

    def __init__(self):
        self.on, self.antenna = None, 1.0               # 1: out, 0: in

    def enter(self):
        self.app.do("airplane", self._first)

    def _first(self, value):
        self.on, self.antenna = value, 0.0 if value else 1.0

    def _is(self, value):
        self.on = value

    def key(self, name):
        if name in OK and self.on is not None:
            self.app.do("airplane", self._is, to=not self.on)
        elif name == "x":                               # whatever it says: everything on
            self.app.do("airplane", self._is, to=False)
        else:
            super().key(name)

    @property
    def moving(self):
        return self.on is not None and self.antenna != (0.0 if self.on else 1.0)

    def tick(self, now):
        if not self.moving:
            self.before = now
            return False
        step, self.before = (now - getattr(self, "before", now)) / 0.6, now
        self.antenna = max(0.0, self.antenna - step) if self.on else min(1.0, self.antenna + step)
        return True

    def draw(self, c):
        c.paper()
        c.icon(ICONS % "airwire", (80, 93 - 43 * self.antenna), center=True)
        c.icon(ICONS % "GS", (98, 118), center=True)
        paper = (242, 242, 242)
        c.box((145, 23, 150, 93), paper, 8)
        c.box((145, 23, 150, 93), "Text", 8, border=1)
        pygame.draw.polygon(c.surface, paper, ((146, 70), (137, 78), (146, 86)))
        pygame.draw.lines(c.surface, c.theme.color("Text"), False, ((145, 70), (137, 78), (145, 86)))
        ink = c.theme.seen("Text", paper, (83, 83, 83), 150)                # this bubble is light in every skin
        if self.on is not None:
            lines = c.wrapped(c.lang.tr("All radio is off" if self.on else "Wi-Fi and Bluetooth may be used"), "varela", 15, 130)
            for i, l in enumerate(lines[:4]):
                c.text((220, 70 - 10 * len(lines) + 20 * i), l, "varela", 15, ink, align="center")


def open(app):
    app.push(Airplane())
