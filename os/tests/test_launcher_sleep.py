"""Sleep in Home, in Power OFF and as the power button's setting, and what is said afterwards."""
import re

import pytest

from conftest import SRC
from launcher_kit import A, B, DEFAULT, DOWN, LANGS, UP, X, Y, make, picture
from gshelper import sleep as helper_sleep
from gslauncher import bars, dialogs, menu
from gslauncher.lang import Lang, languages
from gslauncher.page import Entry, IconPage
from gslauncher.pages import power, power_button, settings, sleep, speed

NEW = "The power button now puts the GameShell to sleep. To switch it off, choose Power OFF in the menu. You can change this in Settings, Power Button."
FAILED = "The GameShell did not wake up properly and restarted."
TWICE = "The GameShell did not wake up properly and restarted. The power button switches it off again. To try Sleep again, choose it in Settings, Power Button."
EMPTY = "The battery was nearly empty, so the GameShell switched itself off while asleep."
NEWS = {"new": NEW, "failed": FAILED, "twice": TWICE, "empty": EMPTY}
REFUSED = [helper_sleep.UPDATE, helper_sleep.TESTING, helper_sleep.EMPTY, helper_sleep.OLD_WAY, helper_sleep.FAILED]


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    now(a)
    return a


def now(app, can=True, button="sleep", news=""):
    app.helper.answers["sleep-state"] = {"ok": True, "value": {"can": can, "button": button, "news": news}}


def asked(app, *names):
    return [(d, args) for d, args in app.helper.asked if d in (names or ("sleep", "power-button", "sleep-seen", "power"))]


def tells(app, **event):
    app.helper.waiting.append(event)
    app.run_once([], app.now + 0.1)


def rows(app):
    return [(r.label, r.active) for r in app.page.rows]


# ---- Home and Power OFF
def test_sleep_stands_right_before_power_off():
    share = SRC / "launcher/files/usr/share/gameshell"
    entries = menu.read([share / "menu"])
    assert [e.name for e in entries][-3:] == ["TinyCloud", "Sleep", "PowerOFF"]
    e = entries[-2]
    assert e.kind == "page" and e.path.read_text().strip() == "sleep" and (DEFAULT / e.icon).is_file()


def test_the_icon_is_one_of_the_family(app):
    app.pages[0] = IconPage("GameShell", [Entry(n, "Menu/GameShell/%s.png" % n) for n in ("TinyCloud", "Sleep", "PowerOFF")])
    app.pages[0].app = app
    app.press("right")
    picture("home_sleep", app)


def test_home_asks_the_helper(app):
    sleep.open(app)
    assert asked(app) == [("sleep", {})] and app.page is app.home and not app.message
    app.helper.answers["sleep"] = {"ok": False, "error": helper_sleep.EMPTY}
    sleep.open(app)
    assert app.message == helper_sleep.EMPTY


def test_power_off_offers_sleep(app):
    power.open(app)
    assert app.page.hints == {"nav": "Nav", "y": "Sleep", "x": "Reboot", "b": "Cancel", "a": "Shutdown"}
    app.helper.answers["sleep"] = {"ok": False, "error": helper_sleep.OLD_WAY}
    app.press(Y)
    assert asked(app) == [("sleep", {})] and app.page is app.home and app.message == helper_sleep.OLD_WAY


@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_the_footer_of_power_off_fits_in_every_language(app, monkeypatch, file, shown):
    app.use(lang=Lang(LANGS, file))
    power.open(app)
    spans, icon, text = [], app.canvas.icon, app.canvas.text

    def drawn(name, pos, *a, **k):
        if name == bars.FOOTER:
            spans.append((pos[0] - 9, pos[0] + 9))
        return icon(name, pos, *a, **k)

    def written(*a, **k):
        r = text(*a, **k)
        spans.append((r.left, r.right))
        return r
    monkeypatch.setattr(app.canvas, "icon", drawn), monkeypatch.setattr(app.canvas, "text", written)
    bars.footer(app.canvas, app.page.hints)
    spans.sort()
    assert len([s for s in spans if s[1] - s[0] == 18]) >= 4 and spans[0][0] >= 0 and spans[-1][1] <= app.canvas.width
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), spans


def test_the_launcher_never_runs_beside_an_older_base():
    """It asks gsbase.bootstate whether this start can sleep. Not a Depends: gs-base depends on the launcher already."""
    assert "\nBreaks: gs-base (<< 0.6.0)\n" in (SRC / "launcher/build.sh").read_text()


# ---- the setting
def test_the_setting(app):
    settings.open(app)
    labels = [r.label for r in app.page.rows]
    assert labels[labels.index("Power Options") + 1] == "Power Button"
    app.page.choose(labels.index("Power Button"))
    app.press(A)
    assert app.page.title == "Power Button" and rows(app) == [("Sleep", True), ("Shut down", False)]
    picture("power_button", app)
    app.helper.answers["power-button"] = {"ok": True, "value": {"restart": False}}
    now(app, button="off")
    app.press(DOWN, A)
    assert asked(app) == [("power-button", {"to": "off"})] and rows(app) == [("Sleep", False), ("Shut down", True)]
    app.press(A)                                    # it is chosen already
    assert len(asked(app)) == 1


def test_after_an_old_start_the_row_says_so(app):
    now(app, can=False, button="off")
    power_button.open(app)
    assert rows(app) == [("Sleep (needs a restart)", False), ("Shut down", True)]
    app.helper.answers["power-button"] = {"ok": True, "value": {"restart": True}}
    now(app, can=False)
    app.press(UP, A) if app.page.at else app.press(A)
    assert asked(app) == [("power-button", {"to": "sleep"})]
    assert isinstance(app.page, dialogs.Question) and app.page.text == "Restart now?"
    app.press(B)
    assert not asked(app, "power") and rows(app) == [("Sleep (needs a restart)", True), ("Shut down", False)]
    app.press(A, A)                                 # it can be asked for again
    assert asked(app, "power") == [("power", {"to": "reboot"})]


def test_a_choice_that_did_not_work_is_said(app):
    now(app, can=False, button="off")
    power_button.open(app)
    app.page.choose(0)
    app.helper.answers["power-button"] = {"ok": False, "error": "That did not work."}
    app.press(A)
    assert app.message == "That did not work." and isinstance(app.page, power_button.PowerButton)


# ---- what is said
@pytest.mark.parametrize("news", NEWS)
def test_each_message_is_said_once_on_home(app, news):
    now(app, news=news)
    settings.open(app)
    tells(app, event="connected")
    app.wait(5)
    assert not app.message and not asked(app)       # only on Home
    app.press(B)
    app.wait(0.1)
    app.wait(60)
    assert app.message == NEWS[news] and not asked(app)     # until a button is pressed: only then somebody has read it
    app.press(A)
    app.wait(5)
    assert not app.message and asked(app) == [("sleep-seen", {})]


def test_a_message_nobody_closed_is_not_done(app):
    """Another one came over it: closing that one does not mean this one was read."""
    now(app, news="new")
    tells(app, event="connected")
    app.wait(0.1)
    app.say("Something else.")
    app.press(A)
    assert not app.message and not asked(app)


def test_the_helper_started_again_and_it_is_still_said_once(app):
    now(app, news="new")
    tells(app, event="connected")
    app.wait(0.1)
    tells(app, event="connected")
    app.press(A)
    app.wait(5)
    assert not app.message and asked(app) == [("sleep-seen", {})]


def test_no_news_no_word(app):
    tells(app, event="connected")
    app.wait(5)
    assert not app.message and not asked(app)


def test_never_over_another_message(app):
    app.helper.answers["speed-ready"] = {"ok": True, "value": {"speeds": [], "chosen": 1008, "news": {"what": "failed", "mhz": 1200}}}
    now(app, news="new")
    tells(app, event="connected")
    app.wait(0.1)
    assert app.message == speed.STOPPED % 1200
    app.press(A)
    app.wait(0.1)
    assert app.message == NEW


def test_waking_ends_the_countdown_and_the_dark(app):
    app.idle.state, app.idle.since = "countdown", app.now
    app.push(dialogs.Countdown(lambda: app.switch("off")))
    tells(app, event="awake", error="", at=app.now)
    assert app.page is app.home and app.idle.state == "on" and not app.message
    app.wait(30)
    assert not asked(app, "power")
    app.idle.state = "off"
    tells(app, event="awake", error=helper_sleep.FAILED, at=app.now)
    assert app.idle.state == "on" and app.message == helper_sleep.FAILED and ("screen", {"to": "on"}) in app.helper.asked


@pytest.mark.parametrize("left", [0.5, 3, 6])
def test_the_clock_that_ran_on_does_not_end_the_countdown(app, left):
    """The menu's clock is about 4 s further when it goes on, and the helper's word is already waiting for it."""
    app.idle.state, app.idle.since = "countdown", app.now
    app.push(dialogs.Countdown(lambda: app.helper.ask("power", to="off")))
    app.wait(app.page.end - app.now - left)
    app.now += 4
    tells(app, event="awake", error="", at=app.now)
    app.wait(30)
    assert not asked(app, "power") and app.page is app.home


@pytest.mark.parametrize("event", [{"event": "sleep-refused", "why": helper_sleep.EMPTY}, {"event": "awake", "error": helper_sleep.FAILED}])
def test_a_refusal_from_a_game_is_not_said_an_hour_later(app, event):
    tells(app, at=app.now - 3600, **event)
    assert not app.message
    tells(app, at=app.now - 1, **event)
    assert app.message in REFUSED


def test_a_refusal_lights_the_screen(app):
    """The player pressed the button in the dark and wants to know why nothing happens."""
    app.idle.state = "off"
    tells(app, event="sleep-refused", why=helper_sleep.TESTING, at=app.now)
    assert app.idle.state == "on" and app.message == helper_sleep.TESTING


@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_all_messages_fit_in_every_language(app, monkeypatch, file, shown):
    app.use(lang=Lang(LANGS, file))
    english, real = Lang(LANGS, "00_English.ini").texts, app.canvas.text
    for text in [*NEWS.values(), *REFUSED, "Restart now?"]:
        assert file.startswith("00") or app.tr(text) != english[text], text
        drawn = []
        monkeypatch.setattr(app.canvas, "text", lambda at, t, *a, **k: drawn.append(t) or real(at, t, *a, **k))
        dialogs.message(app.canvas, app.tr(text))
        assert re.sub(r"\s", "", app.tr(text)) in re.sub(r"\s", "", "".join(drawn)), text


def test_the_longest_message(app):
    now(app, news="twice")
    tells(app, event="connected")
    app.wait(0.1)
    picture("sleep_twice", app)
