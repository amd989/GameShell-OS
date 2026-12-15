"""Bluetooth: devices around, pairing with the code that some of them want, and what is known about one of them."""
from gslauncher.dialogs import Keyboard, Question
from gslauncher.page import BACK, ListPage, OK, Row
from gslauncher.pages.wifi import Busy

WHY = {"sound": "The headset cannot play: the sound server is not running. Start the GameShell again.", "gone": "The device does not answer. Is it switched on and near?",
       "refused": "The device refused, or the code was wrong.", "timeout": "The device did not answer in time.",
       "useless": "This device has nothing the GameShell can use.", "other": "Connecting did not work."}


class Confirm(Question):
    """Every way out is an answer: the device is waiting for one."""
    def __init__(self, text, answer):
        super().__init__(text, "Yes", lambda: answer("yes"), no="No", title="Bluetooth")
        self.answer = answer

    def key(self, name):
        super().key(name)
        if name in BACK:
            self.answer("no")


class Code(Keyboard):
    def __init__(self, answer):
        super().__init__("Enter the code", answer)

    def key(self, name):
        super().key(name)
        if name == "menu":
            self.do("")


class Bluetooth(Busy):
    title, hints = "Bluetooth", {"nav": "Nav", "y": "Info", "x": "Scan", "b": "Back", "a": "TryConnect"}
    looked = connecting = scanning = False

    def enter(self):
        self.do("bluetooth-list", self._list if self.looked else self._first)

    def leave(self):
        if self.connecting:
            self.app.helper.ask("bluetooth-cancel")
        if self.scanning:
            self.app.helper.ask("bluetooth-scan", to=False)

    def event(self, event):
        if event.get("event") == "bluetooth":
            self.do("bluetooth-list", self._list)
        elif event.get("event") == "bluetooth-ask" and self.connecting:
            kind, code = event["kind"], event["code"]
            if kind == "show":
                self.busy, self.app.dirty = self.app.tr("Type this code on the device: %s") % code, True
            elif kind == "confirm":
                self.app.push(Confirm(self.app.tr("Does the device show %s?") % code, self._answer))
            else:
                self.app.push(Code(self._answer))

    def _answer(self, code):
        self.app.helper.ask("bluetooth-answer", code=code)

    def refused(self, error):
        if self.looked:
            return self.app.say(error)
        self.empty = error                          # airplane mode, no Bluetooth: the page itself says it

    def _first(self, found):
        self.looked, self.empty = True, "No devices found"
        self._list(found)
        if not self.rows:
            self._scan(True)

    def _scan(self, to):
        self.do("bluetooth-scan", self._scans, to=to)

    def _scans(self, on):
        self.scanning, self.title = on, "Bluetooth scanning..." if on else "Bluetooth"
        self.hints = {**self.hints, "x": "Stop" if on else "Scan"}

    def _list(self, found):
        here = self.row.data["address"] if self.row else None
        self._scans(found["scanning"])
        self.set_rows([Row(d["name"], self.app.tr("Paired") if d["paired"] and not d["connected"] else "", raw=True, active=d["connected"], data=d, do=lambda d=d: self._chosen(d))
                       for d in found["devices"]], same=lambda r: r.data["address"] == here)

    def key(self, name):
        if self.busy and name not in BACK:
            return
        if name == "x":
            self._scan(not self.scanning) if self.looked else self.enter()
        elif name == "y":
            if self.row:
                self._info(self.row.data)
        else:
            super().key(name)

    def _info(self, d):
        self.do("bluetooth-info", lambda i: self.app.push(Info(i)), address=d["address"])

    def _chosen(self, d):
        if d["connected"]:
            return self._info(d)

        def over(why):
            self.connecting = False
            while self.app.page is not self:        # a question that the device did not wait for
                self.app.pages.pop()
            if why in WHY:
                self.app.say(WHY[why])
            self.enter()
        self.connecting = True
        self.do("bluetooth-connect", over, busy=self.app.tr("Connecting") + " " + d["name"], address=d["address"])


class Info(ListPage):
    title = "Bluetooth info"

    def __init__(self, i):
        yes = lambda b: "Yes" if b else "No"
        super().__init__(rows=[Row("Name", i["name"]), Row("Address", i["address"]), Row("Paired", yes(i["paired"])), Row("Connected", yes(i["connected"]))]
                         + ([Row("Battery", "%d%%" % i["battery"])] if i["battery"] is not None else []))
        self.i, self.hints = i, {"nav": "Nav", "b": "Back"}
        if i["paired"]:
            self.hints["y"] = "Forget"
        if i["connected"]:
            self.hints["x"] = "Disconnect"

    def key(self, name):
        if name == "x" and "x" in self.hints:
            self._do("bluetooth-disconnect")
        elif name == "y" and "y" in self.hints:
            self.app.ask("Confirm Forget?", "Forget", lambda: self._do("bluetooth-forget"))
        elif name not in OK:
            super().key(name)

    def _do(self, what):
        self.app.do(what, lambda _: self.app.back(), address=self.i["address"])


def open(app):
    app.push(Bluetooth())
