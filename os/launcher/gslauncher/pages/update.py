"""Update, and the picture while something is being installed."""
from gslauncher.page import OK, Page, Row
from gslauncher.pages import about
from gslauncher.pages.wifi import Busy

DONE = "Everything is up to date."
WHY = {"offline": "CheckWifiConnection", "untrusted": "The source of the updates cannot be trusted. Nothing was installed.", "list": "Checking update failed",
       "space": "There is not enough room on the card for this.", "half": "This did not finish. Please try again."}
PHASES = {"looking": "Looking for it...", "loading": "Loading...", "installing": "Installing. Please do not switch off."}


class Update(Busy):
    title, hints = "Update", {"nav": "Nav", "x": "Check Update", "b": "Back"}

    def enter(self):
        self.set_rows([Row("Version", about.version(), raw=False)])

    def key(self, name):
        if self.busy and name not in ("b", "menu"):
            return
        if name == "x" or name in OK:
            self.do("updates-check", self._found, busy="Checking update...")
        else:
            super().key(name)

    def _found(self, found):
        if found["why"]:
            self.app.say(WHY.get(found["why"], WHY["list"]))
        elif not found["count"]:
            self.app.say(DONE)
        else:
            self.app.ask(self.app.tr("Updates: %s (%s MB). Install them now?") % (found["count"], "%.1f" % (found["bytes"] / 1e6)), "Update", lambda: self.do("updates-install"),
                         title="Update")


class Updating(Page):
    """Over everything until it is done; no button does anything."""
    title, full, hints = "Update", True, {}

    def __init__(self, state):
        self.phase, self.percent = state["phase"], state["percent"]

    def key(self, name):
        pass

    def event(self, event):
        if event.get("event") == "update" and event["phase"] != "done":
            self.phase, self.percent, self.app.dirty = event["phase"], event["percent"], True

    def draw(self, c):
        c.icon("wallpaper/updating.png", (0, 0))
        c.box((75, 190, 170, 17), "TitleBg", 5)
        c.box((75, 190, 170, 17), "Line", 5, border=1)
        c.box((75, 190, max(17, 170 * self.percent / 100), 17), "Front", 5)
        c.text((160, 213), c.lang.tr(PHASES.get(self.phase, "")), "varela", 12, "Text", align="center", width=300)


def report(app, state):
    """What the helper says about an update, whoever started it, also before this launcher was there."""
    app.idle.busy = state["phase"] != "done"
    there = next((p for p in app.pages if isinstance(p, Updating)), None)
    if app.idle.busy:
        if not there:
            app.push(Updating(state))
        return
    if there:
        app.back(len(app.pages) - app.pages.index(there))
    for page in app.pages:                          # Home, with what is new or gone
        if hasattr(page, "refresh"):
            app._call(page, "refresh")
    app.helper.ask("update-seen")
    if state.get("why"):
        app.say(WHY.get(state["why"], WHY["half"]))
    elif state.get("restart"):
        app.ask("The GameShell has to start again to use the update. Do it now?", "Yes", lambda: app.switch("reboot"), no="Later", title="Update")
    elif not getattr(app.page, "quiet_updates", False):
        app.say(DONE)


def open(app):
    app.push(Update())
