"""Retroarch cores manager: our emulators, and those that the player has copied to apps/emulators."""
from gslauncher.page import ListPage, OK, Row


class Cores(ListPage):
    title, hints = "Retroarch cores manager", {"nav": "Nav", "y": "Del", "b": "Back", "a": "Install"}
    label_font, value_font = ("varela", 13), ("varela", 11)
    quiet_updates = True                            # the list itself shows what has changed

    def enter(self):
        self.app.do("emulators", self._list)

    def _list(self, found):
        rows = [Row(e["package"].removeprefix("gs-emu-").removeprefix("libretro-"), ", ".join(e["systems"]), raw=True, active=e["installed"], readonly=not e["installed"],
                    data=e, do=lambda e=e: self._add(e)) for e in found]
        folder = self.app.user / "apps/emulators"
        files = sorted(f for f in folder.glob("*") if f.suffix in (".so", ".bin") and f.is_file()) if folder.is_dir() else []
        self.set_rows(rows + [Row(f.name, raw=True, data=f) for f in files])

    def _add(self, e):
        if not e["installed"]:
            self.app.ask(self.app.tr("Bring %s back?") % self.row.label, "Install", lambda: self.app.do("emulator-add", package=e["package"]))

    def key(self, name):
        if name == "y":
            if self.row and not self.row.readonly:
                self.app.ask(self.app.tr("Remove %s?") % self.row.label, "Remove", lambda what=self.row.data: self._remove(what))
        elif name in OK and self.row and not isinstance(self.row.data, dict):
            pass
        else:
            super().key(name)

    def _remove(self, what):
        if isinstance(what, dict):
            return self.app.do("emulator-remove", package=what["package"])
        try:
            what.unlink()
        except OSError:
            self.app.say("That did not work.")
        self.enter()


def open(app):
    app.push(Cores())
