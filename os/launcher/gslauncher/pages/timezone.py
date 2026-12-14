"""Choosing the time zone, continent by continent."""
import os
import re
import time
from pathlib import Path

from gslauncher.page import BACK, ListPage, Row

ZONES, NOW = Path("/usr/share/zoneinfo"), Path("/etc/localtime")
SYS = "sys.py/gameshell/icons/sys.png"


def current():
    """Such as "Europe/Berlin", or nothing."""
    try:
        return os.readlink(NOW).rpartition("zoneinfo/")[2]
    except OSError:
        return ""


class Timezone(ListPage):
    title, hints, label_x, step = "Timezone Selection", {"nav": "Nav", "b": "Back", "a": "Select"}, 23, 5
    empty = "No timezones found on system!"

    def __init__(self):
        super().__init__()
        self.folder = ""

    def enter(self):
        self._look(current())

    def _look(self, choose):
        now = current()
        try:
            found = sorted((ZONES / self.folder).iterdir())
        except OSError:
            found = []
        names = [f for f in found if re.fullmatch(r"[A-Z][A-Za-z0-9_+-]*", f.name) and (f.is_dir() or self.folder or f.name == "UTC")]
        inside = self.folder + "/" if self.folder else ""
        rows = [Row("[..]", raw=True, do=self._up)] if self.folder else []
        for f in names:
            whole = inside + f.name
            rows.append(Row(f.name.replace("_", " ") if f.is_dir() else f.name, icon=(SYS, 0 if f.is_dir() else 1), raw=True, data=whole, active=whole == now,
                            do=lambda w=whole, d=f.is_dir(): self._into(w) if d else self._choose(w)))
        self.set_rows(rows, same=lambda r: r.data and (choose == r.data or choose.startswith(r.data + "/")))
        if not any(r.data and (choose == r.data or choose.startswith(r.data + "/")) for r in rows):
            self.choose(0)

    def _into(self, folder):
        self.folder = folder
        self._look(current())

    def _up(self):
        left, self.folder = self.folder, self.folder.rpartition("/")[0]
        self._look(left)

    def _choose(self, zone):
        def done(_):
            time.tzset()
            self.app.say("Applying", 0.7)
            self._look(zone)
        self.app.do("timezone", done, to=zone)

    def key(self, name):
        if name in BACK and self.folder:
            self._up()
        else:
            super().key(name)


def open(app):
    app.push(Timezone())
