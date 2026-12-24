"""Dimming, dark screen, switching off by itself, and the pages about it. The times are 0.5's."""
import pytest

from launcher_kit import A, B, DOWN, MENU, RIGHT, UP, X, Y, make, picture
from gslauncher.dialogs import Countdown
from gslauncher.idle import DEFAULT, PROFILES, Idle
from gslauncher.page import Entry, IconPage
from gslauncher.pages import power, power_options


def run(idle, until, step=0.5):
    """{what happened: after how many seconds}"""
    found, t = {}, 0.0
    while t <= until:
        what = idle.tick(t)
        if what:
            found.setdefault(what, t)
        t += step
    return found


@pytest.mark.parametrize("profile, dim, off, countdown", [("supersaving", 10, 40, 160), ("powersaving", 40, 160, 460),
                                                          ("server", 40, 160, None), ("balance_saving", 40, None, None)])
def test_times_without_a_key(profile, dim, off, countdown):
    wanted = {k: v for k, v in (("dim", dim), ("off", off), ("countdown", countdown)) if v}
    assert run(Idle(profile, 0.0), 1000) == wanted


def test_key_while_dimmed_counts_and_wakes():
    i = Idle("supersaving", 0.0)
    run(i, 12)
    assert i.state == "dim" and i.key(12.5) == "use" and i.state == "on"
    assert i.tick(22) is None and i.tick(22.6) == "dim"


def test_key_with_the_screen_off_only_wakes():
    i = Idle("supersaving", 0.0)
    run(i, 41)
    assert i.state == "off" and i.key(42) == "swallow" and i.state == "on" and i.key(42.1) == "use"


def test_any_key_stops_the_countdown():
    i = Idle("supersaving", 0.0)
    run(i, 161)
    assert i.state == "countdown" and i.key(163) == "swallow" and i.state == "on"


def test_coming_back_from_a_long_game_does_not_dim_at_once():
    i = Idle("supersaving", 0.0)
    i.back(5000.0)
    assert i.tick(5001) is None and i.tick(5010.1) == "dim"


def test_nothing_is_switched_off_during_an_update():
    i = Idle("supersaving", 0.0)
    i.busy = True
    assert run(i, 1000) == {"dim": 10}
    i.busy = False
    assert i.tick(1001) is None                     # the time starts anew, and does not run out at once


def test_unknown_profile_is_the_default():
    for name in ("", "turbo", None, 7):
        assert Idle(name, 0.0).profile == DEFAULT == "balance_saving"
    assert set(PROFILES) == {"supersaving", "powersaving", "server", "balance_saving"}


def test_plugged_in_it_stays_on():
    """It switched itself off while it was charging (clockworkpi/launcher issue 177)."""
    i = Idle("supersaving", 0.0)
    i.plugged = True
    assert run(i, 1000) == {"dim": 10, "off": 40}                   # the screen still rests
    i.plugged = False                                               # the time starts when the plug is pulled
    assert i.tick(1001) is None and i.tick(1119) is None and i.tick(1121) == "countdown"


# ---- in the launcher
@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.idle = Idle("supersaving", a.now)
    return a


def asked(app, do):
    return [args for d, args in app.helper.asked if d == do]


def pass_time(app, seconds, step=0.5):
    for _ in range(int(seconds / step)):
        app.run_once([], app.now + step)


def test_screen_and_light_follow(app):
    pass_time(app, 11)
    assert asked(app, "screen") == [{"to": "dim"}]
    pass_time(app, 31)
    assert asked(app, "screen")[-1] == {"to": "off"} and asked(app, "light")[-1] == {"to": "blink"}
    at = app.page.at
    app.run_once([RIGHT], app.now + 1)
    assert asked(app, "screen")[-1] == {"to": "on"} and asked(app, "light")[-1] == {"to": "on"} and app.page.at == at
    app.run_once([RIGHT], app.now + 1)
    assert app.page.at != at


def test_nothing_is_drawn_while_the_screen_is_off(app):
    pass_time(app, 42)
    app.helper.waiting = [{"event": "status", "volume": 10}]
    assert not app.run_once([], app.now + 1)
    assert app.run_once([UP], app.now + 1)


def test_holding_a_button_is_using_it(app):
    for _ in range(100):
        app.run_once([DOWN + "*"], app.now + 0.15)
    assert not asked(app, "screen")


def test_countdown_to_the_end(app):
    pass_time(app, 161)
    assert isinstance(app.page, Countdown) and asked(app, "screen")[-1] == {"to": "on"}
    left = app.page.left
    pass_time(app, 3)
    assert left - 3 <= app.page.left + 0.01 <= left and not asked(app, "power")
    pass_time(app, 10)
    assert asked(app, "power") == [{"to": "off"}] and app.farewell == "seeyou"


def test_countdown_stopped(app):
    pass_time(app, 163)
    app.run_once([A], app.now + 1)
    assert app.page is app.home and not asked(app, "power")
    pass_time(app, 5)
    assert app.page is app.home


def test_the_charger_keeps_it_on(app):
    app.helper.waiting = [{"event": "status", "battery": 50, "charging": True, "usb": True}]
    pass_time(app, 400)
    assert not isinstance(app.page, Countdown) and not asked(app, "power")
    app.helper.waiting = [{"event": "status", "charging": False}]   # full, and still plugged in
    pass_time(app, 400)
    assert not asked(app, "power")
    app.helper.waiting = [{"event": "status", "usb": False}]
    pass_time(app, 118)
    assert not isinstance(app.page, Countdown)
    pass_time(app, 15)
    assert asked(app, "power") == [{"to": "off"}]


def test_the_charger_stops_the_countdown(app):
    pass_time(app, 163)
    assert isinstance(app.page, Countdown)
    app.helper.waiting = [{"event": "status", "usb": True}]
    pass_time(app, 20)
    assert app.page is app.home and not asked(app, "power")


def test_the_clock_being_set_changes_nothing(app, monkeypatch):
    import time
    pass_time(app, 5)
    monkeypatch.setattr(time, "time", lambda: 4e9)
    pass_time(app, 4)
    assert not asked(app, "screen")


def test_a_message_is_still_there_after_waking(app):
    app.say("The game did not react.")
    pass_time(app, 42)
    app.run_once([A], app.now + 1)
    assert app.message


# ---- choosing a profile
def test_power_options(app):
    power_options.open(app)
    assert [r.label for r in app.page.rows] == ["Power saving", "Balanced", "Server", "Performance"]
    assert [r.active for r in app.page.rows] == [True, False, False, False]
    app.press(DOWN, A)
    assert app.state.get("power", "") == "powersaving" and app.idle.profile == "powersaving" and app.page.rows[1].active
    assert asked(app, "wifi-saving")[-1] == {"to": False}
    app.wait(2)
    app.press(UP, A)
    assert asked(app, "wifi-saving")[-1] == {"to": True}


def test_power_options_detail(app):
    power_options.open(app)
    app.press(Y)
    assert [(r.label, r.value) for r in app.page.rows] == [("Screen Dimming", "10 seconds"), ("Screen Off", "30 seconds"), ("Power Off", "2 minutes")]
    app.press(B, DOWN, DOWN, Y)
    assert [r.value for r in app.page.rows] == ["40 seconds", "2 minutes", "Never"]


# ---- switching off by hand
@pytest.mark.parametrize("battery, shown", [(None, "seeyou"), (70, "seeyou"), (19, "gameover"), (20, "seeyou")])
def test_farewell(app, battery, shown):
    app.status.battery = battery
    power.open(app)
    app.press(A)
    assert asked(app, "power") == [{"to": "off"}] and app.farewell == shown


def test_reboot_and_cancel(app):
    power.open(app)
    app.press(B)
    assert app.page is app.home and not asked(app, "power")
    power.open(app)
    app.press(X)
    assert asked(app, "power") == [{"to": "reboot"}]


def test_power_button_shows_the_farewell_too(app):
    app.ending = True
    app.goodbye()
    assert app.farewell == "seeyou"


# ---- pictures
def test_pictures(app):
    power_options.open(app)
    picture("power-options", app)
    app.press(Y)
    picture("power-options-detail", app)
    app.press(B, B)
    power.open(app)
    picture("power-off", app)
    app.press(B)
    app.push(Countdown(lambda: None))
    app.wait(3)
    picture("countdown", app)
    app.back()
    app.status.battery = 10
    app.goodbye()
    picture("game-over", app)
    app.farewell, app.status.battery = "", 70
    app.goodbye()
    picture("see-you", app)


def test_a_dark_screen_lets_the_processor_rest(tmp_path):
    """The clock and the battery go on changing, but there is nothing to draw. This used to keep one core busy."""
    app = make(tmp_path, IconPage("GameShell", [Entry("a"), Entry("b")]))
    app.still = False
    app.run_once([], app.now)
    assert app.patience == app.page.nap
    app.dirty = True
    assert app.patience == 0
    for dark in ("off", "farewell"):
        app.idle.state, app.farewell = ("off", "") if dark == "off" else ("on", "seeyou")
        app.helper.waiting = [{"event": "status", "battery": 3}]
        app.run_once([], app.now + 70)
        assert app.dirty and app.patience > 0, dark
