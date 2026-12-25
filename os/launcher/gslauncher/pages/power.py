"""PowerOFF on the home page and in the settings."""
from gslauncher.dialogs import Question


class Off(Question):
    title = "Power OFF"

    def __init__(self, app):
        super().__init__("Confirm Power OFF?", "Shutdown", lambda: app.switch("off"), title="Power OFF")
        self.hints = {"nav": "Nav", "y": "Sleep", "x": "Reboot", "b": "Cancel", "a": "Shutdown"}

    def key(self, name):
        if name == "x":
            app = self.app
            app.back()
            app.switch("reboot")
        elif name == "y":
            app = self.app
            app.back()
            app.do("sleep")
        else:
            super().key(name)


def open(app):
    app.push(Off(app))
