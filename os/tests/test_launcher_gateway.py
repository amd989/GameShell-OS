"""The page Network gateway switch."""
import pytest

from launcher_kit import A, B, DOWN, Y, make, picture
from gslauncher.page import Entry, IconPage
from gslauncher.pages import gateway


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.now_used = {"active": "wifi", "address": "192.168.1.1"}

    def answer(to=None):
        if to == "usb" and a.trouble:
            return {"ok": False, "error": a.trouble}
        if to:
            a.now_used = {"active": to, "address": "192.168.10.2" if to == "usb" else "192.168.1.1"}
        return {"ok": True, "value": a.now_used}
    a.trouble = ""
    a.helper.answers.update({"gateway": answer, "gateway-clear": lambda: answer("wifi")})
    return a


def ticks(app):
    return [(r.label, r.active) for r in app.page.rows]


def test_gateway(app):
    gateway.open(app)
    assert app.page.title == "Gateway switch" and ticks(app) == [("USB Ethernet", False), ("Wi-Fi", True)]
    app.press(A)
    assert ticks(app) == [("USB Ethernet", True), ("Wi-Fi", False)]
    app.press(A)
    assert app.message == "192.168.10.2"
    picture("gateway", app)
    app.press(B, Y)
    assert ticks(app) == [("USB Ethernet", False), ("Wi-Fi", True)]


def test_why_it_does_not_work(app):
    app.trouble = "There is no computer at the USB cable."
    gateway.open(app)
    app.press(A)
    assert app.message == app.trouble and ticks(app) == [("USB Ethernet", False), ("Wi-Fi", True)]
