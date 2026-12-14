"""PowerOFF on the home page."""
from gslauncher.dialogs import Question


class Off(Question):
    title = "Power OFF"

    def __init__(self, app):
        super().__init__("Confirm Power OFF?", "Shutdown", lambda: app.do("power", to="off"), title="Power OFF")
        self.hints = {"nav": "Nav", "x": "Reboot", "b": "Cancel", "a": "Shutdown"}

    def key(self, name):
        if name == "x":
            app = self.app
            app.back()
            app.do("power", to="reboot")
        else:
            super().key(name)


def open(app):
    app.push(Off(app))
