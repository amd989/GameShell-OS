"""Power Options: after how long the screen is dimmed, is switched off, and the GameShell with it."""
from gslauncher.idle import PROFILES
from gslauncher.page import ListPage, Row

NAMES = (("Power saving", "supersaving"), ("Balanced", "powersaving"), ("Server", "server"), ("Performance", "balance_saving"))


def saving(profile):
    """Wi-Fi that saves power answers more slowly, so only the first profile has it, as on 0.5."""
    return profile == "supersaving"


class Detail(ListPage):
    title, hints = "Power option detail", {"nav": "Nav", "b": "Back"}

    def __init__(self, app, profile):
        def said(seconds):
            if not seconds:
                return app.tr("Never")
            return "%d %s" % ((seconds, app.tr("seconds")) if seconds < 60 else (seconds // 60, app.tr("minutes")))
        names = ("Screen dimming", "Screen OFF", "Power OFF")
        super().__init__(rows=[Row(app.tr(n), said(s), raw=True) for n, s in zip(names, PROFILES[profile])])


class PowerOptions(ListPage):
    title, hints = "Power Options", {"nav": "Nav", "y": "Detail", "b": "Back", "a": "Select"}

    def enter(self):
        self.set_rows([Row(label, active=name == self.app.idle.profile, data=name, do=lambda n=name: self._choose(n)) for label, name in NAMES])

    def _choose(self, name):
        if name != self.app.idle.profile:
            self.app.state.set("power", name)
            self.app.idle.profile = name
            self.app.do("wifi-saving", to=saving(name))
            self.app.say("Applying", 1)
            self.enter()

    def key(self, name):
        if name == "y":
            self.app.push(Detail(self.app, self.row.data))
        else:
            super().key(name)


def open(app):
    page = PowerOptions()
    app.push(page)
    page.choose([n for _, n in NAMES].index(app.idle.profile))
