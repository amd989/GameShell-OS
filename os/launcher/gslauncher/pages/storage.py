"""How full the card is: the part with the games, and the system."""
import shutil

from gslauncher.page import ICONS, Page


class Storage(Page):
    title, hints = "Storage", {"nav": "Nav", "b": "Back"}

    def enter(self):
        self.parts = []
        for name, where in (("Games", self.app.data), ("System", "/")):
            if name == "Games" and self.app.card():
                continue
            try:
                total, used, _ = shutil.disk_usage(where)
            except OSError:
                continue
            self.parts.append((name, total, used))

    def draw(self, c):
        c.surface.fill(c.theme.color("White"))
        for i, (name, total, used) in enumerate(self.parts):
            y = 14 + i * 92
            c.icon(ICONS % "icon_sd", (12, y))
            c.text((52, y + 14), "%d%%" % round(100 * (total - used) / total), "varela", 22, "High", align="center")
            c.text((52, y + 44), c.lang.tr("Free"), "varela", 12, "Text", align="center")
            c.text((122, y), c.lang.tr(name), "varela", 15, "Text")
            c.text((122, y + 22), c.lang.tr("%s GB of %s GB used") % ("%.1f" % (used / 1e9), "%.1f" % (total / 1e9)), "varela", 12, "Text", width=190)
            c.box((122, y + 46, 180, 17), "Line", 5)
            c.box((122, y + 46, max(10, 180 * used / total), 17), "Front", 5)


def open(app):
    app.push(Storage())
