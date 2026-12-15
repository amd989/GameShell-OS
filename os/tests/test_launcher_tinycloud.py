"""The TinyCloud page: 0.5's layout (docs/os/classic-apps.md, section 2), with a switch."""
import pytest

from launcher_kit import A, B, X, make, picture
from gslauncher import dialogs
from gslauncher.page import Entry, IconPage
from gslauncher.pages import tinycloud


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.cloud = {"on": False, "key": None, "address": "192.168.1.117", "usb": "192.168.10.1", "name": "gameshell"}

    def answer(to=None):
        if to is not None:
            a.cloud = dict(a.cloud, on=to, key=a.cloud["key"] or "k7m2-p9xq")
        return {"ok": True, "value": a.cloud}
    a.helper.answers.update({"tinycloud": answer, "tinycloud-new-key": lambda: {"ok": True, "value": dict(a.cloud, key="h4tw-3nzr")}})
    return a


def asked(app, do):
    return [args for d, args in app.helper.asked if d == do]


def test_off(app):
    tinycloud.open(app)
    assert app.page.title == "Tiny cloud" and app.page.hints["a"] == "Turn on" and "x" not in app.page.hints
    picture("tinycloud-off", app)


def test_on_after_a_question(app):
    tinycloud.open(app)
    app.press(A)
    assert isinstance(app.page, dialogs.Question)
    app.press(A)
    assert asked(app, "tinycloud")[-1] == {"to": True} and app.page.cloud["key"] == "k7m2-p9xq" and app.page.hints["a"] == "Turn off"
    picture("tinycloud-on", app)
    app.press(X)
    assert asked(app, "tinycloud-new-key") == [{}] and app.page.cloud["key"] == "h4tw-3nzr"
    app.press(A)
    assert asked(app, "tinycloud")[-1] == {"to": False}              # off needs no question


def test_no_wifi_shows_the_usb_address_only(app):
    app.cloud.update(on=True, key="k7m2-p9xq", address=None)
    tinycloud.open(app)
    picture("tinycloud-no-wifi", app)
    assert app.page.cloud["address"] is None


def test_b_goes_back(app):
    tinycloud.open(app)
    app.press(B)
    assert app.page is app.home
