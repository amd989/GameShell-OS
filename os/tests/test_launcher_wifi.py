"""The Wi-Fi page. The helper's side is in test_helper_wifi.py."""
import pytest

from launcher_kit import A, B, DOWN, LEFT, MENU, RIGHT, SELECT, START, UP, X, Y, make, picture
from gslauncher import dialogs
from gslauncher.page import Entry, IconPage
from gslauncher.pages import wifi


def net(name, strength=60, kind="password", known=False, connected=False):
    return {"network": name.encode().hex(), "name": name, "strength": strength, "kind": kind, "known": known, "connected": connected}


HOME, CAFE, OPEN, WORK = net("Home", 88, known=True, connected=True), net("Cafe", 71), net("Station", 40, "open"), net("Work", 20, "other")


class Wifi:
    """Answers like the helper, some of it later: end() is the moment a connection is there or has failed."""
    def __init__(self, app):
        self.app, self.networks, self.going, self.found = app, [HOME, CAFE, OPEN, WORK], None, None
        ask = app.helper.ask

        def later(do, then=None, **args):
            if do in ("wifi-connect", "wifi-scan", "wifi-find") and not self.trouble:
                app.helper.asked.append((do, args))
                self.going = then
            else:
                ask(do, then, **args)
        app.helper.ask = later
        self.trouble = ""
        self.answer("wifi-list", lambda: {"networks": self.networks})
        self.answer("wifi-info", lambda network: {**next(n for n in self.networks if n["network"] == network), "address": "192.168.1.117" if network == HOME["network"] else None,
                                                  "mac": "B8:27:EB:00:00:01", "router": "00:11:22:33:44:01"})

    def answer(self, do, f):
        self.app.helper.answers[do] = lambda **a: {"ok": False, "error": self.trouble} if self.trouble else {"ok": True, "value": f(**a)}

    def end(self, value):
        then, self.going = self.going, None
        then({"ok": True, "value": value})
        self.app.wait(0.1)


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.wifi = Wifi(a)
    return a


def asked(app, do):
    return [args for d, args in app.helper.asked if d == do]


def labels(app):
    return [r.label for r in app.page.rows]


def type_in(app, word):
    """With the keyboard on the screen: its first letter is q."""
    for letter in word:
        assert letter == "q"
        app.press(A)


def test_list(app):
    wifi.open(app)
    assert labels(app) == ["Home", "Cafe", "Station", "Work"] and app.page.rows[0].active and not asked(app, "wifi-scan")


def test_nothing_found_yet_looks_by_itself(app):
    app.wifi.networks = []
    wifi.open(app)
    assert asked(app, "wifi-scan") == [{}] and app.page.busy == "Wifi scanning..."
    app.wifi.end({"networks": [CAFE]})
    assert labels(app) == ["Cafe"] and not app.page.busy
    app.wifi.networks = []
    app.press(X)
    app.wifi.end({"networks": []})
    assert labels(app) == [] and len(asked(app, "wifi-scan")) == 2


def test_the_choice_stays_on_its_network(app):
    wifi.open(app)
    app.press(DOWN)
    app.wifi.networks = [HOME, OPEN, WORK, CAFE]
    app.helper.waiting = [{"event": "wifi"}]
    app.wait(0.1)
    assert labels(app)[3] == "Cafe" and app.page.row.label == "Cafe"


def test_connected_network_shows_its_address(app):
    wifi.open(app)
    app.press(A)
    assert app.message == "192.168.1.117"


def test_open_and_known_networks_need_no_keyboard(app):
    app.wifi.networks = [net("Old", known=True), OPEN]
    wifi.open(app)
    app.press(A)
    assert asked(app, "wifi-connect") == [{"network": b"Old".hex()}] and "Connecting" in app.page.busy
    app.wifi.networks = [net("Old", known=True, connected=True), OPEN]
    app.wifi.end("ok")
    assert app.page.rows[0].active and not app.page.busy
    app.press(DOWN, A)
    assert asked(app, "wifi-connect")[-1] == {"network": OPEN["network"]}


def test_password(app):
    wifi.open(app)
    app.press(DOWN, A)
    assert isinstance(app.page, dialogs.Keyboard) and app.page.title == "Enter wifi password"
    type_in(app, "q" * 8)
    app.press(Y)
    assert asked(app, "wifi-connect") == [{"network": CAFE["network"], "password": "q" * 8}]


def test_password_shorter_than_eight_is_not_tried(app):
    wifi.open(app)
    app.press(DOWN, A)
    type_in(app, "q" * 7)
    app.press(Y)
    assert not asked(app, "wifi-connect") and app.message == "A Wi-Fi password has at least 8 letters."
    assert isinstance(app.page, dialogs.Keyboard) and app.page.text == "q" * 7                  # nothing has to be typed again
    app.press(B, A, Y)
    assert asked(app, "wifi-connect")[0]["password"] == "q" * 8


def test_wrong_password_can_be_corrected(app):
    wifi.open(app)
    app.press(DOWN, A)
    type_in(app, "q" * 8)
    app.press(Y)
    app.wifi.end("password")
    assert "password" in app.message and isinstance(app.page, dialogs.Keyboard) and app.page.text == "q" * 8
    app.press(B, MENU)                              # the first button only closes the message
    assert isinstance(app.page, wifi.Wifi) and not app.page.busy


def test_wrong_password_of_a_known_network(app):
    app.wifi.networks = [net("Old", known=True)]
    wifi.open(app)
    app.press(A)
    app.wifi.end("password")
    assert isinstance(app.page, dialogs.Keyboard) and app.page.text == ""


@pytest.mark.parametrize("why, says", [("gone", "not there any more"), ("address", "address"), ("other", "did not work")])
def test_why_it_failed(app, why, says):
    wifi.open(app)
    app.press(DOWN, DOWN, A)
    app.wifi.end(why)
    assert says in app.message and isinstance(app.page, wifi.Wifi)
    app.press(B)
    assert isinstance(app.page, wifi.Wifi) and not app.message


def test_network_that_is_not_supported(app):
    wifi.open(app)
    app.press(DOWN, DOWN, DOWN, A)
    assert app.message == "This kind of network is not supported." and not asked(app, "wifi-connect")


def test_leaving_while_connecting(app):
    wifi.open(app)
    app.press(DOWN, DOWN, A)
    app.press(A, X, Y, UP)                          # nothing of that now
    assert len(asked(app, "wifi-connect")) == 1 and app.page.row.label == "Station"
    app.press(B)
    assert asked(app, "wifi-cancel") == [{}] and app.page is app.home
    app.wifi.end("cancelled")
    assert not app.message and app.page is app.home


def test_leaving_while_scanning(app):
    wifi.open(app)
    app.press(X, B)
    assert app.page is app.home
    app.wifi.end({"networks": []})


@pytest.mark.parametrize("trouble", ["No Wi-Fi was found.", "Airplane Mode is on."])
def test_no_wifi_chip_and_airplane_mode_say_so(app, trouble):
    app.wifi.trouble = trouble
    wifi.open(app)
    assert app.page.empty == trouble and labels(app) == [] and not app.message
    app.press(A, X, Y)
    app.press(B)
    if app.page is not app.home:
        app.press(B)
    assert app.page is app.home


def test_info(app):
    wifi.open(app)
    app.press(Y)
    rows = {r.label: r.value for r in app.page.rows}
    assert app.page.title == "Wifi info" and rows == {"Name": "Home", "IP": "192.168.1.117", "Signal": "88%", "MAC ADDR": "B8:27:EB:00:00:01", "BSSID": "00:11:22:33:44:01"}
    assert app.page.hints["x"] == "Disconnect" and app.page.hints["y"] == "Forget"
    app.press(B, DOWN, Y)
    rows = {r.label: r.value for r in app.page.rows}
    assert rows["IP"] == "Not Connected" and "x" not in app.page.hints and "y" not in app.page.hints
    app.press(X, Y)
    assert not asked(app, "wifi-disconnect") and not asked(app, "wifi-forget")


def test_disconnect_and_forget_ask_first(app):
    app.wifi.answer("wifi-forget", lambda network: True)
    wifi.open(app)
    app.press(Y, X)
    assert isinstance(app.page, dialogs.Question)
    app.press(B, X, A)
    assert asked(app, "wifi-disconnect") == [{}] and isinstance(app.page, wifi.Wifi)
    app.press(Y, Y)
    assert isinstance(app.page, dialogs.Question) and not asked(app, "wifi-forget")
    app.press(A)
    assert asked(app, "wifi-forget") == [{"network": HOME["network"]}] and isinstance(app.page, wifi.Wifi) and "wifi.txt" in app.message


# ---- networks that do not say their name
def test_a_hidden_network(app):
    """(clockworkpi/launcher issue 88)"""
    wifi.open(app)
    assert app.page.hints["select"] == "Hidden"
    app.press(SELECT)
    assert app.page.title == "Enter the network name"
    type_in(app, "qq")
    app.press(Y)
    assert asked(app, "wifi-find") == [{"called": "qq"}] and "qq" in app.page.busy
    app.wifi.end(net("qq"))
    assert app.page.title == "Enter wifi password" and not asked(app, "wifi-connect")
    type_in(app, "qqqqqqqq")
    app.press(Y)
    assert asked(app, "wifi-connect") == [{"network": net("qq")["network"], "password": "qqqqqqqq"}]
    app.wifi.end("ok")
    assert isinstance(app.page, wifi.Wifi) and not app.page.busy


def test_an_open_hidden_network_needs_no_password(app):
    wifi.open(app)
    app.press(SELECT, A, Y)
    app.wifi.end(net("q", kind="open"))
    assert asked(app, "wifi-connect") == [{"network": net("q")["network"]}]


def test_no_hidden_network_of_that_name(app):
    wifi.open(app)
    app.press(SELECT, A, Y)
    app.wifi.end(None)
    assert app.message == "No network answers to this name." and app.page.text == "q"          # to correct it
    app.press(A, MENU)
    assert isinstance(app.page, wifi.Wifi) and not app.page.busy


def test_no_name_is_not_looked_for(app):
    wifi.open(app)
    app.press(SELECT, Y)
    assert isinstance(app.page, wifi.Wifi) and not asked(app, "wifi-find")


def test_menu_button_in_the_keyboard(app):
    wifi.open(app)
    app.press(DOWN, A, MENU)
    assert isinstance(app.page, wifi.Wifi) and not asked(app, "wifi-connect")


def test_pictures(app):
    app.wifi.networks = [HOME, CAFE, OPEN, net("A very long name of a netwörk 5", 35, known=True), WORK, net("咖啡", 12), net("Last", 3)]
    wifi.open(app)
    app.press(DOWN)
    picture("wifi", app)
    app.press(X)
    picture("wifi-scanning", app)
    app.wifi.end({"networks": app.wifi.networks})
    app.press(DOWN, DOWN, A)
    picture("wifi-connecting", app)
    app.wifi.end("password")
    picture("wifi-wrong-password", app)
    app.press(A, MENU, UP, UP, UP, Y)
    picture("wifi-info", app)
    app.press(B, B)
    app.wifi.trouble = "Airplane Mode is on."
    wifi.open(app)
    picture("wifi-airplane", app)
