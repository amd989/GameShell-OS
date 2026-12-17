"""TinyCloud: how to reach this GameShell from a computer, as on ClockworkOS 0.5 (docs/os/classic-apps.md, section 2).
Here it has a switch, off on a new card, and a key of this GameShell where 0.5 showed "cpi"."""
from gsgames.add import DROP
from gslauncher.page import ICONS, OK, Page

TEXT = ("varela", 13)


class TinyCloud(Page):
    title = "Tiny cloud"

    def __init__(self):
        self.cloud, self.note = None, ""

    def enter(self):
        self.app.do("tinycloud", self._is)

    def _is(self, cloud):
        self.cloud, self.note = cloud, ""
        self.hints = {"nav": "Nav", **({"x": "New key"} if cloud["on"] else {}), "b": "Back", "a": "Turn off" if cloud["on"] else "Turn on"}

    def key(self, name):
        if self.cloud is None:
            return super().key(name)
        if self.note:                               # the GameShell is still at it
            return super().key(name)
        if name in OK:
            if self.cloud["on"]:
                self._switch(False)
            else:
                self.app.ask("Others on this network can then log in and change files, with the key shown here. Turn on?", "Turn on",
                             lambda: self._switch(True), title="Tiny cloud")
        elif name == "x" and self.cloud["on"]:
            self.app.do("tinycloud-new-key", self._is)
        else:
            super().key(name)

    def _switch(self, on):
        """Some seconds on the GameShell (services stopped or started): said until it is done, or refused."""
        self.note, self.app.dirty = "Turning on..." if on else "Turning off...", True
        self.app.do("tinycloud", self._is, refused=self._refused, to=on)

    def _refused(self, error):
        self.note = ""
        self.app.say(error)

    def draw(self, c):
        c.surface.fill(c.theme.color("White"))
        if self.cloud is None:
            return
        if self.note:
            from gslauncher import dialogs
            self._draw(c)
            dialogs.message(c, c.lang.tr(self.note), ("veramono", 12), padding=10)
            return
        self._draw(c)

    def _draw(self, c):
        tr = c.lang.tr
        if not self.cloud["on"]:
            for i, l in enumerate(c.wrapped(tr("TinyCloud is off. Turned on, a computer on the same network can log in over SSH, "
                                               "open the drives games and music, and play sound here over AirPlay."), *TEXT, 290)[:6]):
                c.text((15, 15 + 19 * i), l, *TEXT, "Text")
            c.text((15, 163), tr("USB-Ethernet:"), *TEXT, "Text")
            c.text((112, 163), self.cloud["usb"], *TEXT, "URL")
            return
        ip = self.cloud["address"]
        if ip is None:
            c.icon(ICONS % "needwifi_bg", (160, 97.5), center=True)
            c.text((70, 163), tr("USB-Ethernet:"), *TEXT, "Text")
            c.text((167, 163), self.cloud["usb"], *TEXT, "URL")
            return
        for (x, y), text, color in (((15, 11), "ID:", "Text"), ((36, 11), "cpi", "URL"), ((71, 11), tr("Key:"), "Text"), ((103, 11), self.cloud["key"], "URL"),
                                    ((15, 36), tr("For ssh and scp:"), "Text"), ((15, 54), "ssh cpi@%s" % ip, "URL"),
                                    ((15, 80), tr("For Windows network:"), "Text"), ((15, 97), "\\\\%s\\games\\%s" % (ip, DROP), "URL"), ((15, 115), "\\\\%s\\music" % ip, "URL"),
                                    ((15, 140), tr("Airplay:"), "Text"), ((68, 140), self.cloud["name"], "URL"),
                                    ((15, 163), tr("USB-Ethernet:"), "Text"), ((112, 163), self.cloud["usb"], "URL")):
            long = y == 97                              # the games share with Add games here: smaller, to fit beside the cloud
            c.text((x, y + 1 if long else y), text, *(("varela", 10) if long else TEXT), color, width=226 if long else 210)
        c.icon(ICONS % "online", (266, 99), center=True)


def open(app):
    app.push(TinyCloud())
