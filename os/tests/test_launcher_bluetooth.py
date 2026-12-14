"""The Bluetooth page. The helper's side is in test_helper_bluetooth.py."""
import pytest

from launcher_kit import A, B, DOWN, MENU, UP, X, Y, make, picture
from gslauncher import dialogs
from gslauncher.page import Entry, IconPage
from gslauncher.pages import bluetooth


def dev(n, name, paired=False, connected=False, sound=False):
    return {"address": "AA:BB:CC:00:00:%02X" % n, "name": name, "paired": paired, "connected": connected, "sound": sound, "icon": ""}


PAD, HEAD, KEYS = dev(1, "Pad", True, True), dev(2, "Headphones", True, sound=True), dev(3, "Keyboard")


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.devices, a.scanning, a.trouble, a.going = [PAD, HEAD, KEYS], False, "", None
    answers, ask = a.helper.answers, a.helper.ask

    def answer(do, f):
        answers[do] = lambda **x: {"ok": False, "error": a.trouble} if a.trouble else {"ok": True, "value": f(**x)}

    def scan(to):
        a.scanning = to
        return to

    def later(do, then=None, **args):
        if do == "bluetooth-connect":
            a.helper.asked.append((do, args))
            a.going = then
        else:
            ask(do, then, **args)
    answer("bluetooth-list", lambda: {"devices": a.devices, "scanning": a.scanning}), answer("bluetooth-scan", scan)
    answer("bluetooth-info", lambda address: {**next(d for d in a.devices if d["address"] == address), "battery": 80 if address == PAD["address"] else None})
    a.helper.ask = later
    return a


def end(app, value):
    then, app.going = app.going, None
    then({"ok": True, "value": value})
    app.wait(0.1)


def asked(app, do):
    return [args for d, args in app.helper.asked if d == do]


def labels(app):
    return [r.label for r in app.page.rows]


def tell(app, **event):
    app.helper.waiting = [{"event": "bluetooth-ask", "name": "Keyboard", **event}]
    app.wait(0.1)


def test_list(app):
    bluetooth.open(app)
    assert labels(app) == ["Pad", "Headphones", "Keyboard"] and [r.active for r in app.page.rows] == [True, False, False]
    assert [r.value for r in app.page.rows] == ["", "Paired", ""] and not asked(app, "bluetooth-scan")


def test_scanning(app):
    app.devices = []
    bluetooth.open(app)                             # nothing there yet: looks by itself
    assert asked(app, "bluetooth-scan") == [{"to": True}] and app.page.title == "Bluetooth scanning..."
    app.devices = [KEYS]
    app.helper.waiting = [{"event": "bluetooth"}]
    app.wait(0.1)
    assert labels(app) == ["Keyboard"]
    app.press(X)
    assert asked(app, "bluetooth-scan")[-1] == {"to": False} and app.page.title == "Bluetooth"
    app.press(X, B)
    assert asked(app, "bluetooth-scan")[-1] == {"to": False} and app.page is app.home


def test_the_choice_stays_on_its_device_while_the_list_changes(app):
    bluetooth.open(app)
    app.press(DOWN, DOWN)
    app.devices = [PAD, HEAD, dev(9, "A new one"), dev(8, "Beam"), KEYS]
    app.helper.waiting = [{"event": "bluetooth"}]
    app.wait(0.1)
    assert app.page.row.label == "Keyboard"


def test_connecting(app):
    bluetooth.open(app)
    app.press(DOWN, DOWN, A)
    assert asked(app, "bluetooth-connect") == [{"address": KEYS["address"]}] and app.page.busy == "Connecting Keyboard"
    app.press(A, X, Y)
    assert len(asked(app, "bluetooth-connect")) == 1
    app.devices = [PAD, dev(3, "Keyboard", True, True), HEAD]
    end(app, "ok")
    assert app.page.row.label == "Keyboard" and app.page.row.active and not app.page.busy


@pytest.mark.parametrize("why, says", [("sound", "Sound over Bluetooth comes with a later update."), ("gone", "Is it switched on"), ("refused", "refused"), ("timeout", "in time"),
                                       ("useless", "nothing the GameShell can use"), ("other", "did not work")])
def test_why_it_did_not_work(app, why, says):
    bluetooth.open(app)
    app.press(DOWN, A)
    end(app, why)
    assert says in app.message and not app.page.busy


def test_code_to_be_typed_on_the_device(app):
    bluetooth.open(app)
    app.press(DOWN, DOWN, A)
    tell(app, kind="show", code="001234")
    assert "001234" in app.page.busy
    end(app, "ok")
    assert not app.page.busy


@pytest.mark.parametrize("button, answer", [(A, "yes"), (B, "no"), (MENU, "no")])
def test_code_to_be_confirmed(app, button, answer):
    bluetooth.open(app)
    app.press(DOWN, DOWN, A)
    tell(app, kind="confirm", code="000042")
    assert isinstance(app.page, dialogs.Question) and "000042" in app.page.text
    app.press(button)
    assert asked(app, "bluetooth-answer") == [{"code": answer}] and isinstance(app.page, bluetooth.Bluetooth) and app.page.busy
    end(app, "ok" if answer == "yes" else "refused")


def test_code_to_be_typed_here(app):
    bluetooth.open(app)
    app.press(DOWN, DOWN, A)
    tell(app, kind="enter", code="")
    assert isinstance(app.page, dialogs.Keyboard)
    app.press(UP, A, A, Y)
    assert asked(app, "bluetooth-answer") == [{"code": "11"}]


def test_typing_is_given_up(app):
    bluetooth.open(app)
    app.press(DOWN, DOWN, A)
    tell(app, kind="enter", code="")
    app.press(MENU)
    assert asked(app, "bluetooth-answer") == [{"code": ""}]


def test_question_that_is_over_goes_away(app):
    """The device did not wait for the answer."""
    bluetooth.open(app)
    app.press(DOWN, DOWN, A)
    tell(app, kind="confirm", code="000042")
    end(app, "timeout")
    assert isinstance(app.page, bluetooth.Bluetooth) and not app.page.busy and "in time" in app.message
    assert not asked(app, "bluetooth-answer")


def test_leaving_while_connecting(app):
    bluetooth.open(app)
    app.press(DOWN, DOWN, A, B)
    assert asked(app, "bluetooth-cancel") == [{}] and app.page is app.home
    end(app, "cancelled")
    assert not app.message


def test_info(app):
    bluetooth.open(app)
    app.press(Y)
    assert app.page.title == "Bluetooth info" and {r.label: r.value for r in app.page.rows} == {"Name": "Pad", "Address": PAD["address"], "Paired": "Yes", "Connected": "Yes", "Battery": "80%"}
    assert app.page.hints["x"] == "Disconnect" and app.page.hints["y"] == "Forget"
    app.press(X)
    assert asked(app, "bluetooth-disconnect") == [{"address": PAD["address"]}] and isinstance(app.page, bluetooth.Bluetooth)
    app.press(DOWN, DOWN, Y)
    assert "x" not in app.page.hints and "y" not in app.page.hints
    app.press(B, UP, UP, A)
    assert app.page.title == "Bluetooth info"           # a connected one


def test_forget_asks_first(app):
    bluetooth.open(app)
    app.press(DOWN, Y, Y)
    assert isinstance(app.page, dialogs.Question) and not asked(app, "bluetooth-forget")
    app.press(B, Y, A)
    assert asked(app, "bluetooth-forget") == [{"address": HEAD["address"]}] and isinstance(app.page, bluetooth.Bluetooth)


@pytest.mark.parametrize("trouble", ["No Bluetooth was found.", "Airplane Mode is on."])
def test_offline_says_why(app, trouble):
    app.trouble = trouble
    bluetooth.open(app)
    assert app.page.empty == trouble and not app.message
    app.press(A, X, Y, B)
    assert app.page is app.home


def test_pictures(app):
    app.devices = [PAD, HEAD, KEYS, dev(4, "A device with quite a long name indeed")]
    bluetooth.open(app)
    app.press(DOWN, DOWN)
    picture("bluetooth", app)
    app.press(X)
    app.press(A)
    tell(app, kind="confirm", code="000042")
    picture("bluetooth-code", app)
    app.press(A)
    end(app, "ok")
    app.press(UP, UP, Y)
    picture("bluetooth-info", app)
