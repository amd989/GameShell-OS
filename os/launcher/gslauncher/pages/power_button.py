"""What the power button does: sleep, or shut down as before."""
from gslauncher.page import ListPage, Row


class PowerButton(ListPage):
    title, hints = "Power Button", {"nav": "Nav", "b": "Back", "a": "Select"}

    def enter(self):
        self.app.do("sleep-state", self._list)

    def _list(self, now):
        chosen = now["button"]
        self.set_rows([Row("Sleep", active=chosen == "sleep", do=None if chosen == "sleep" else lambda: self._choose("sleep")) if now["can"] else
                       Row("Sleep (needs a restart)", active=chosen == "sleep", do=lambda: self._choose("sleep")),
                       Row("Shut down", active=chosen == "off", do=None if chosen == "off" else lambda: self._choose("off"))])

    def _choose(self, to):
        def chosen(answer):
            self.enter()
            if answer["restart"]:
                self.app.ask("Restart now?", "Reboot", lambda: self.app.switch("reboot"))
        self.app.do("power-button", chosen, to=to)


def open(app):
    app.push(PowerButton())
