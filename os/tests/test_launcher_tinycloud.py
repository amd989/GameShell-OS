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


def written(app, monkeypatch):
    """What the page writes, as it is drawn."""
    seen, text = [], app.canvas.text
    monkeypatch.setattr(app.canvas, "text", lambda pos, t, *a, **k: seen.append(t) or text(pos, t, *a, **k))
    app.page.draw(app.canvas)
    return seen


def test_windows_gets_the_address_alone(app, monkeypatch):
    """Opened in Windows it shows every shared folder (owner, 2026-12-22)."""
    app.cloud.update(on=True, key="k7m2-p9xq")
    tinycloud.open(app)
    seen = written(app, monkeypatch)
    assert "\\\\192.168.1.117" in seen and not any(t.startswith("\\\\192.168.1.117\\") for t in seen)


def test_off_does_not_name_two_folders_only(app, monkeypatch):
    tinycloud.open(app)
    text = " ".join(written(app, monkeypatch))
    assert "games and music" not in text and "folders" in text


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


def test_no_wifi_shows_the_key_for_the_usb_cable(app, monkeypatch):
    """The cable needs the same name and key, and no other page shows them."""
    app.cloud.update(on=True, key="k7m2-p9xq", address=None)
    tinycloud.open(app)
    seen = written(app, monkeypatch)
    assert {"cpi", "k7m2-p9xq", "192.168.10.1"} <= set(seen) and not any("None" in t for t in seen)
    picture("tinycloud-no-wifi", app)


def test_b_goes_back(app):
    tinycloud.open(app)
    app.press(B)
    assert app.page is app.home


def held_answers(app):
    """The helper answers later, as on the GameShell: turning off takes it some seconds."""
    held = []
    app.helper.ask = lambda do, then=None, **args: held.append((do, then, args))
    return held


def test_turning_off_says_so_until_it_is_done(app):
    """Nothing changed on the screen for the seconds the GameShell needed (owner, 2026-12-15)."""
    app.cloud.update(on=True, key="k7m2-p9xq")
    tinycloud.open(app)
    held = held_answers(app)
    app.press(A)
    assert held[-1][0] == "tinycloud" and held[-1][2] == {"to": False} and app.page.note == "Turning off..."
    picture("tinycloud-turning-off", app)
    held[-1][1]({"ok": True, "value": dict(app.cloud, on=False, key=None)})
    app.wait(0.1)
    assert app.page.note == "" and app.page.hints["a"] == "Turn on"


def test_turning_on_says_so_and_a_refusal_ends_it(app):
    tinycloud.open(app)
    held = held_answers(app)
    app.press(A)                                                # the question
    app.press(A)
    assert held[-1][2] == {"to": True} and app.page.note == "Turning on..."
    held[-1][1]({"ok": False, "error": "TinyCloud could not be turned on."})
    app.wait(0.1)
    assert app.page.note == "" and app.message == "TinyCloud could not be turned on."
