"""Which messages the launcher shows by itself."""
from gslauncher.page import ListPage, Row


class Notification(ListPage):
    title, hints, label_font = "Notify", {"nav": "Nav", "b": "Back", "a": "Toggle"}, ("varela", 13)

    def enter(self):
        self.app.do("notices", self._is)

    def _is(self, on):
        self.set_rows([Row("Low Battery", active=on, readonly=not on, do=lambda: self.app.do("notices", self._is, to=not on))])


def open(app):
    app.push(Notification())
