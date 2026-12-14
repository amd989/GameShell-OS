"""Which of the four round buttons is called what: as printed on the GameShell, or as on a Super Nintendo. Games get the same."""
from gsgames import settings
from gslauncher.page import ICONS, OK, Page


class Buttons(Page):
    title, hints = "Buttons Layout", {"nav": "Nav", "b": "Back", "a": "Toggle"}

    def key(self, name):
        if name in OK:
            self.app.layout = "xbox" if self.app.layout == "snes" else "snes"
            settings.set_layout(self.app.user, self.app.layout)
        else:
            super().key(name)

    def draw(self, c):
        c.surface.fill(c.theme.color("White"))
        c.icon(ICONS % "buttonslayout", (10, 22), 1 if self.app.layout == "snes" else 0, (300, 150))


def open(app):
    app.push(Buttons())
