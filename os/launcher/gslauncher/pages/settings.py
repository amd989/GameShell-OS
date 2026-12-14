"""The list of settings."""
import importlib.util

from gslauncher.page import ListPage, Row

PAGES = (("Airplane Mode", "airplane"), ("Power Options", "power_options"), ("Wi-Fi", "wifi"), ("Bluetooth", "bluetooth"), ("Sound Volume", "sound"),
         ("BackLight Brightness", "brightness"), ("Storage", "storage"), ("Timezone", "timezone"), ("Languages", "languages"), ("Notification", "notification"),
         ("Update", "update"), ("Retroarch cores manager", "cores"), ("About", "about"), ("Power OFF", "power"), ("Buttons Layout", "buttons"),
         ("Theme Manager", "skins"), ("Network gateway switch", "gateway"))


class Settings(ListPage):
    title, label_x = "Setting List", 16

    def __init__(self):
        super().__init__(rows=[Row(label, do=lambda m=module: self._open(m)) for label, module in PAGES])

    def _open(self, module):
        if importlib.util.find_spec("gslauncher.pages." + module) is None:
            return self.app.say("This page is not built yet.")
        importlib.import_module("gslauncher.pages." + module).open(self.app)


def open(app):
    app.push(Settings())
