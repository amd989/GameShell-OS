"""The language of the launcher. It changes at once."""
from gslauncher.lang import Lang, languages
from gslauncher.page import ListPage, Row


class Languages(ListPage):
    title, hints = "Languages", {"nav": "Nav", "b": "Back", "a": "Select"}

    def enter(self):
        self.set_rows([Row(shown, active=file == self.app.lang.file, raw=True, data=file, do=lambda f=file: self._choose(f)) for file, shown in languages(self.app.langs)])

    def _choose(self, file):
        if file != self.app.lang.file:
            self.app.use(lang=Lang(self.app.langs, file))
            self.app.state.set("language", file)
            self.enter()


def open(app):
    page = Languages()
    app.push(page)
    page.choose(next((i for i, r in enumerate(page.rows) if r.active), 0))
