"""Extras: what D.E.O.T. V2 had on top of ClockworkOS 0.5. Each is added and removed by itself; nobody gets one unasked."""
from pathlib import Path

from gsgames import extras
from gslauncher.page import Row
from gslauncher.pages.update import WHY
from gslauncher.pages.wifi import Busy


def megabytes(size):
    mb = max(0.1, round(size / 1e6, 1))
    return "%.1f" % mb if mb < 10 else "%.0f" % (size / 1e6)


class Extras(Busy):
    title, hints = "Extras", {"nav": "Nav", "y": "Remove", "b": "Back", "a": "Add"}
    quiet_updates = True                            # the list itself shows what has changed

    def enter(self):
        self.do("extras", self._list)

    def _list(self, found):
        tr = self.app.tr
        rows = [Row("Add everything from D.E.O.T.", data={"id": "all"}, do=lambda: self._size("all"))] if not all(x["added"] for x in found if x.get("deot", True)) else []
        for x in found:
            if x["note"]:
                value = tr("Added, not tested") if x["added"] else tr("Add, not tested")
            else:
                value = tr("Added") if x["added"] else tr("Add")
            rows.append(Row(tr(x["label"]), value, raw=True, data=x, do=None if x["added"] else lambda x=x: self._size(x["id"], tr(x["label"]))))
        at = self.row.data["id"] if self.row else ""
        self.set_rows(rows, same=lambda r: r.data["id"] == at)
        self._folders([x["id"] for x in found if x["added"]])

    def _folders(self, added):
        """Where the games go, so that they are seen from Windows too. Without the card /data is only an empty place."""
        if self.app.card():
            return
        for x in added:
            for folder in extras.BY_ID[x].folders if x in extras.BY_ID else ():
                try:
                    Path(self.app.data / "games" / folder).mkdir(parents=True, exist_ok=True)
                except OSError:                     # a card that can only be read
                    pass

    def _size(self, extra, label=""):
        self.do("extra-size", lambda found: self._ask(extra, label, found), busy="Looking for it...", extra=extra)

    def _ask(self, extra, label, found):
        tr = self.app.tr
        if found["why"]:
            self.app.say(WHY.get(found["why"], WHY["list"]))
        elif not found["room"]:
            self.app.say(WHY["space"])
        else:
            mb = megabytes(found["bytes"])
            text = tr("Add %s? Download: %s MB") % (label, mb) if label else tr("Add everything? Download: %s MB") % mb
            self.app.ask(text, "Add", lambda: self.do("extra-add", extra=extra))

    def key(self, name):
        if self.busy and name not in ("b", "menu"):
            return
        if name == "y":
            if self.row and self.row.data.get("added"):
                self.app.ask(self.app.tr("Remove %s? Your games and saves stay.") % self.row.label, "Remove",
                             lambda x=self.row.data["id"]: self.do("extra-remove", extra=x))
        else:
            super().key(name)


def open(app):
    app.push(Extras())
