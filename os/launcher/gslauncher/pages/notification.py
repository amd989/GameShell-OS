"""What the launcher shows by itself: the message about a low battery, and the battery as a number."""
from gslauncher.page import ListPage, Row


class Notification(ListPage):
    title, hints, label_font = "Notify", {"nav": "Nav", "b": "Back", "a": "Toggle"}, ("varela", 13)

    def enter(self):
        self.app.do("notices", self._is)

    def _is(self, on):
        percent = self.app.status.percent

        def switch():
            self.app.status.percent = not percent
            self.app.state.set("percent", not percent)
            self._is(on)
        self.set_rows([Row("Low Battery", active=on, readonly=not on, do=lambda: self.app.do("notices", self._is, to=not on)),
                       Row("Battery percentage", active=percent, readonly=not percent, do=switch)])


def open(app):
    app.push(Notification())
