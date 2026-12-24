"""Wi-Fi: the networks around, connecting, and what is known about one of them."""
from gslauncher import bars, dialogs
from gslauncher.page import BACK, ICONS, ListPage, OK, Row

WRONG = "The password is wrong."
WHY = {"gone": "This network is not there any more.", "address": "The network gave no address.", "other": "Connecting did not work."}


class Busy(ListPage):
    """A list that sometimes waits for the helper, with a box over it that says for what. Only Back works meanwhile."""
    busy = ""

    def draw(self, c):
        super().draw(c)
        if self.busy:
            dialogs.message(c, c.lang.tr(self.busy), ("veramono", 12), padding=10)

    def do(self, name, then=None, busy="", **args):
        self.busy = busy or self.busy

        def worked(value):
            self.busy = "" if busy else self.busy
            if then:
                then(value)

        def refused(error):
            self.busy = "" if busy else self.busy
            self.refused(error)
        self.app.do(name, worked, refused, **args)

    def refused(self, error):
        self.app.say(error)


class Wifi(Busy):
    title, scrollbar, label_x = "Scan wifi", "left", 36
    hints = {"nav": "Nav", "y": "Info", "x": "Scan", "b": "Back", "a": "Enter", "select": "Hidden"}
    looked = connecting = False

    def enter(self):
        self.do("wifi-list", self._first if not self.looked else self._list)

    def leave(self):
        if self.connecting:
            self.app.helper.ask("wifi-cancel")

    def event(self, event):
        if event.get("event") == "wifi" and not self.busy:
            self.do("wifi-list", self._list)

    def refused(self, error):
        if self.looked:
            return self.app.say(error)
        self.empty = error                          # airplane mode, no Wi-Fi: the page itself says it

    def _first(self, found):
        self.looked, self.empty = True, "No networks found"
        self._list(found)
        if not self.rows:
            self._scan()

    def _scan(self):
        self.do("wifi-scan", self._list, busy="Wifi scanning...")

    def _list(self, found):
        here = self.row.data["network"] if self.row else None
        self.set_rows([Row(n["name"], raw=True, active=n["connected"], data=n, do=lambda n=n: self._chosen(n)) for n in found["networks"]],
                      same=lambda r: r.data["network"] == here)

    def key(self, name):
        if self.busy and name not in BACK:
            return
        if name == "x":
            self._scan() if self.looked else self.enter()
        elif name == "select":
            self._name() if self.looked else self.enter()
        elif name == "y":
            if self.row:
                self.do("wifi-info", lambda i: self.app.push(Info(i)), network=self.row.data["network"])
        else:
            super().key(name)

    # ---- a network that does not say its name
    def _name(self, text=""):
        self.app.keyboard("Enter the network name", self._find, text)

    def _find(self, name):
        def found(n):
            if n:
                return self._chosen(n)
            self.app.say("No network answers to this name.")
            self._name(name)
        if name:
            self.do("wifi-find", found, busy=self.app.tr("Looking for") + " " + name, called=name)

    # ---- connecting
    def _chosen(self, n):
        if n["connected"]:
            self.do("wifi-info", lambda i: self.app.say(i["address"] or "Not Connected"), network=n["network"])
        elif n["kind"] == "other":
            self.app.say("This kind of network is not supported.")
        elif n["known"] or n["kind"] == "open":
            self._connect(n)
        else:
            self._ask(n)

    def _ask(self, n, text=""):
        self.app.keyboard("Enter wifi password", lambda typed: self._typed(n, typed), text)

    def _typed(self, n, text):
        if len(text) < 8:
            self.app.say("A Wi-Fi password has at least 8 letters.")
            return self._ask(n, text)
        self._connect(n, text)

    def _connect(self, n, password=None):
        def over(why):
            self.connecting = False
            if why == "password":
                self.app.say(WRONG)
                return self._ask(n, password or "")
            if why in WHY:
                self.app.say(WHY[why])
            self.enter()
        self.connecting = True
        args = {"password": password} if password is not None else {}
        self.do("wifi-connect", over, busy=self.app.tr("Connecting") + " " + n["name"], network=n["network"], **args)

    # ---- drawing
    def draw_row(self, c, r, y):
        n, middle = r.data, y + self.row_height / 2
        if r.active:
            c.icon(ICONS % "done", (14, middle - 9), 0, (18, 18))
        c.icon(bars.ICONS % "wifi", (c.width - 14, middle), bars.wifi_frame(n["strength"]), bars.SMALL, center=True)
        high = lambda text, font: y + (self.row_height - 1 - c.measure(text, *font)[1]) / 2
        text = "%d%%" % n["strength"]
        left = c.text((c.width - 25, high(text, ("varela", 11))), text, "varela", 11, "Text", align="right").left
        if n["kind"] != "open":
            c.icon(ICONS % "lock", (left - 20, middle - 9))
            left -= 20
        color = "ReadOnlyText" if n["kind"] == "other" else "Text"
        c.text((self.label_x, high(r.label, self.label_font)), r.label, *self.label_font, color, width=left - 6 - self.label_x, strong=r.active)


class Info(ListPage):
    title = "Wifi info"

    def __init__(self, i):
        super().__init__(rows=[Row("Name", i["name"]), Row("IP", i["address"] or "Not Connected"), Row("Signal", "%d%%" % i["strength"]),
                               Row("MAC ADDR", i["mac"] or "?"), Row("BSSID", i["router"] or "?")])
        self.i, self.hints = i, {"nav": "Nav", "b": "Back"}
        if i["known"]:
            self.hints["y"] = "Forget"
        if i["connected"]:
            self.hints["x"] = "Disconnect"

    def key(self, name):
        if name in self.hints and name == "x":
            self.app.ask("ConfirmDisconnectQ", "Disconnect", lambda: self._do("wifi-disconnect"))
        elif name in self.hints and name == "y":
            self.app.ask("Confirm Forget?", "Forget", lambda: self._do("wifi-forget", network=self.i["network"]))
        elif name not in OK:
            super().key(name)

    def _do(self, what, **args):
        def over(again):
            self.app.back()
            if again:
                self.app.say("This network is in wifi.txt on the BOOT drive, so it is back after the next start.")
        self.app.do(what, over if what == "wifi-forget" else lambda _: self.app.back(), **args)


def open(app):
    app.push(Wifi())
