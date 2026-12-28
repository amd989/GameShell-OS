"""Theme Manager: the looks we bring, and skins of 0.5 and others, from /home/cpi/skins and from the folder skins on the GAMES drive."""
import shutil
from pathlib import Path

from gslauncher.page import ListPage, Row
from gslauncher.theme import Theme, skins

OURS = (("D.E.O.T.", "deot"), ("D.E.O.T. Light", "deot-light"))       # beside the default one


def place(user, data, chosen):
    """Where the chosen skin is read from. One from the GAMES drive is copied to the system when it is chosen, because
    that drive comes later than the menu at every start."""
    if not chosen:
        return None
    return user / ".local/share/gameshell/skin" if Path(chosen).is_relative_to(data) else Path(chosen)


def wear(app, folder):
    """Shows this skin. True: it works. The copy of the one in use is replaced only after that: a skin that is refused, or
    ends the launcher, must not be there at the next start."""
    new = place(app.user, app.data, str(folder) if folder else "")
    if not new or new == folder:
        return app.use(theme=Theme(new, app.default_skin))
    part = new.with_name("skin.part")
    try:
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(folder, part, ignore=shutil.ignore_patterns("NotoSans*", ".*"), copy_function=shutil.copyfile)
        if not app.use(theme=Theme(part, app.default_skin)):
            return False
        shutil.rmtree(new, ignore_errors=True)
        part.rename(new)
        return app.use(theme=Theme(new, app.default_skin))      # once more: a font is opened again by its path, whenever it is needed
    finally:
        shutil.rmtree(part, ignore_errors=True)


def choose(app, folder):
    """Puts this skin on and remembers it, or says that it cannot be used. None: the default one."""
    path = str(folder) if folder else ""
    if path == app.state.get("skin", ""):
        return
    try:
        works = wear(app, folder)
    except OSError:
        works = False
    if works:
        app.state.set("skin", path)
    else:
        app.say("This skin cannot be used.")


class Skins(ListPage):
    title, hints = "Skin selection", {"nav": "Nav", "x": "Scan", "b": "Back", "a": "Select"}

    def enter(self):
        now = self.app.state.get("skin", "")
        found = skins([self.app.user / "skins", self.app.data / "skins"])
        found[1:1] = [(name, self.app.default_skin.with_name(folder)) for name, folder in OURS]
        self.set_rows([Row(name, active=(str(folder) if folder else "") == now, raw=True, data=folder, do=lambda f=folder: self._choose(f))
                       for name, folder in found])

    def _choose(self, folder):
        choose(self.app, folder)
        self.enter()

    def key(self, name):
        if name == "x":
            self.enter()
        else:
            super().key(name)


def open(app):
    page = Skins()
    app.push(page)
    page.choose(next((i for i, r in enumerate(page.rows) if r.active), 0))
