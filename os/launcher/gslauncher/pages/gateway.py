"""Network gateway switch. Nothing of it is kept: after a start it is Wi-Fi again, as on ClockworkOS 0.5."""
from gslauncher.page import Row
from gslauncher.pages.wifi import Busy


class Gateway(Busy):
    title, hints = "Gateway switch", {"nav": "Nav", "y": "Clear All", "b": "Back", "a": "Select"}

    def enter(self):
        self.do("gateway", self._is)

    def _is(self, now):
        self.set_rows([Row(label, active=now["active"] == way, data=now["address"], do=lambda w=way: self._choose(w)) for way, label in (("usb", "USB Ethernet"), ("wifi", "Wi-Fi"))])

    def _choose(self, way):
        if self.row.active:
            self.app.say(self.row.data)
        else:
            self.do("gateway", self._is, busy="Applying", to=way)

    def key(self, name):
        if self.busy and name not in ("b", "menu"):
            return
        if name == "y":
            self.do("gateway-clear", self._is, busy="Cleaning up")
        else:
            super().key(name)


def open(app):
    app.push(Gateway())
