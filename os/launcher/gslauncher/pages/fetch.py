"""When a program of Home lacks its game data and the row offers a download: the question, then the download with
a bar; B stops it. Without Wi-Fi it says what to copy instead."""
import threading

from gsgames import apps, fetch, play
from gslauncher.page import BACK, OK, Page



def question(row):
    return "%s's game files are not here. Download them from %s (about %d MB)?" % (
        row.name, row.fetch.site, max(1, round(row.fetch.size / 1e6)))

class Fetch(Page):
    title = "Download"

    def __init__(self, row, data):
        self.row, self.data, self.done, self.total = row, data, 0, row.fetch.size
        self.thread, self.stop, self.result = None, threading.Event(), None

    def enter(self):
        self._ask()

    def _ask(self):
        if self.app.status.wifi:
            self.question = question(self.row)
            self.hints = {"b": "Back", "a": "Download"}
        else:
            self.question, self.hints = apps.missing(self.row, self.data), {"b": "Back"}

    @property
    def nap(self):
        return 0.1 if self.thread else 0.5

    def key(self, name):
        if self.thread:
            if name in BACK:
                self.stop.set()
        elif name in BACK:
            self.app.back()
        elif name in OK and "a" in self.hints:
            self.hints, self.app.dirty = {"b": "Stop"}, True
            self.thread = threading.Thread(target=self._get, daemon=True)
            self.thread.start()

    def _get(self):
        try:
            fetch.get(self.row.fetch, self.data, self._progress, self.stop)
            self.result = ""
        except fetch.Failed as e:
            self.result = str(e)

    def _progress(self, done, total):
        self.done, self.total = done, total

    def tick(self, now):
        if not self.thread:
            return False
        if self.thread.is_alive():
            return True
        self.thread, result = None, self.result
        if self.stop.is_set():
            self.app.back()
        elif result:
            self.app.say(result)
            self._ask()
        else:
            row, data = self.row, self.data
            self.app.back()
            self.app.play(lambda: play.run_app(row, data))
        return True

    def draw(self, c):
        c.surface.fill(c.theme.color("White"))
        tr = c.lang.tr
        if not self.thread:
            for i, line in enumerate(c.wrapped(tr(self.question), "varela", 15, 290)[:7]):
                c.text((15, 20 + 22 * i), line, "varela", 15, "Text")
            return
        c.text((15, 60), tr("Downloading..."), "varela", 15, "Text")
        c.box((15, 100, 290, 14), "Line", 1)
        c.box((15, 100, int(290 * min(1.0, self.done / max(1, self.total))), 14), "Front")


def open(app, row, data):
    app.push(Fetch(row, data))
