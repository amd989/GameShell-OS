"""Settings > Speed: the warning, the test with its countdown, and the question after a freeze."""
import pytest

from conftest import OUT
from launcher_kit import A, B, DOWN, LANGS, LEFT, MENU, RIGHT, START, UP, X, Y, make, picture
import pygame
from gslauncher import dialogs
from gslauncher.app import Credits
from gslauncher.lang import languages
from gslauncher.page import Entry, IconPage
from gslauncher.pages import settings, speed, update

RISK = "Overclocking, at your own risk"


def state(s1200="new", s1400="new", chosen=1008, news=None):
    return {"speeds": [{"mhz": 1008, "state": "passed"}, {"mhz": 1200, "state": s1200}, {"mhz": 1400, "state": s1400}], "chosen": chosen, "news": news}


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    now(a, state())
    a.helper.answers["speed-test"] = lambda mhz: {"ok": True, "value": {1200: 60, 1400: 180}[mhz]}
    return a


def now(app, s):
    for name in ("speed", "speed-ready", "speed-set"):
        app.helper.answers[name] = {"ok": True, "value": s}


def asked(app, *names):
    return [(d, args) for d, args in app.helper.asked if d in (names or ("speed-set", "speed-test", "speed-test-stop", "speed-seen"))]


def tells(app, **event):
    app.helper.waiting.append(event)
    app.run_once([], app.now + 0.1)


def rows(app):
    return [(r.label, r.value, r.active) for r in app.page.rows]


def testing(app, mhz=1200):
    speed.open(app)
    app.press(*[DOWN] * {1200: 1, 1400: 2}[mhz], A, A)
    assert isinstance(app.page, speed.Test)


# ---- the list
def test_the_rows(app):
    speed.open(app)
    assert rows(app) == [("1008 MHz (normal)", "", True), ("1200 MHz", "Not tested", False), ("1400 MHz", "Not tested", False)]
    picture("speed", app)
    app.back()
    now(app, state("passed", "failed", chosen=1200))
    speed.open(app)
    assert rows(app) == [("1008 MHz (normal)", "", False), ("1200 MHz", "", True), ("1400 MHz", "Failed", False)]


def test_it_is_in_settings(app):
    settings.open(app)
    assert [r.label for r in app.page.rows][1:4] == ["Power Options", "Power Button", "Speed"]
    app.press(DOWN, DOWN, DOWN, A)
    assert isinstance(app.page, speed.Speed) and app.page.title == "Speed"


def test_an_older_kernel_has_no_other_speeds(app):
    now(app, {**state(), "speeds": state()["speeds"][:1]})
    speed.open(app)
    assert [r[0] for r in rows(app)] == ["1008 MHz (normal)", "This kernel has no other speeds."]
    app.press(DOWN, A)
    assert not asked(app)


def test_without_a_helper(app):
    for name in ("speed", "speed-set"):
        app.helper.answers[name] = {"ok": False, "error": "This is not possible at the moment."}
    speed.open(app)
    assert app.message == "This is not possible at the moment."
    app.press(A, A, DOWN, A)
    assert not asked(app)


# ---- the warning
def test_the_warning_comes_before_every_test(app):
    speed.open(app)
    app.press(DOWN, A)
    assert isinstance(app.page, dialogs.Question) and RISK in app.page.text and "1200 MHz" in app.page.text and "1 minute" in app.page.text
    for said in ("crash games", "lose a save", "wear the chip out", "freeze and restart"):
        assert said in app.page.text
    assert not asked(app)
    picture("speed_warning", app)
    app.press(B)
    assert isinstance(app.page, speed.Speed) and not asked(app)
    app.press(A, A)
    assert asked(app) == [("speed-test", {"mhz": 1200})]


def test_the_warning_for_1400_says_more_and_fits(app, monkeypatch):
    speed.open(app)
    app.press(DOWN, DOWN, A)
    text = app.page.text
    assert RISK in text and "1400 MHz" in text and "3 minutes" in text and "Not every GameShell can do this." in text
    drawn, real = [], app.canvas.text
    monkeypatch.setattr(app.canvas, "text", lambda at, t, *a, **k: drawn.append(t) or real(at, t, *a, **k))
    app.dirty = True
    app.run_once([], app.now)
    assert text.replace(" ", "") in "".join(drawn).replace(" ", "")
    picture("speed_warning_1400", app)


def test_a_failed_speed_can_be_tested_again_with_the_same_warning(app):
    now(app, state("failed"))
    speed.open(app)
    app.press(DOWN, A)
    assert RISK in app.page.text


def test_a_passed_speed_and_normal_switch_without_a_question(app):
    now(app, state("passed", "passed", chosen=1200))
    speed.open(app)
    app.press(DOWN, DOWN, A)
    assert asked(app) == [("speed-set", {"mhz": 1400})] and isinstance(app.page, speed.Speed)
    app.press(UP, UP, A)
    assert asked(app)[1:] == [("speed-set", {"mhz": 1008})]


def test_the_one_in_use_does_nothing(app):
    speed.open(app)
    app.press(A)
    assert not asked(app)


def test_a_speed_that_cannot_be_switched_on_says_so(app):
    now(app, state("passed"))
    app.helper.answers["speed-set"] = {"ok": False, "error": "This speed could not be switched on."}
    speed.open(app)
    app.press(DOWN, A)
    assert app.message == "This speed could not be switched on." and rows(app)[0][2]


def test_no_test_during_a_download(app, monkeypatch):
    monkeypatch.setattr(type(app.downloads), "busy", property(lambda self: True))
    speed.open(app)
    app.press(DOWN, A)
    assert app.message == "Please wait until the download is done." and isinstance(app.page, speed.Speed) and not asked(app)


# ---- the test
def test_the_countdown(app):
    testing(app)
    assert app.page.left == 60 and app.idle.busy
    tells(app, event="speed-test", mhz=1200, left=42, celsius=58)
    assert app.page.lines() == ("0:42", "58 °C")
    picture("speed_test", app)
    tells(app, event="speed-test", mhz=1200, left=41, celsius=None)
    assert app.page.lines() == ("0:41", "")
    now(app, state("passed", chosen=1200))
    tells(app, event="speed-tested", mhz=1200, result="passed")
    assert isinstance(app.page, speed.Speed) and rows(app)[1] == ("1200 MHz", "", True) and not app.idle.busy and not app.message


def test_three_minutes_for_1400(app):
    testing(app, 1400)
    assert app.page.lines()[0] == "3:00"


@pytest.mark.parametrize("result, words", [
    ("failed", "This GameShell makes mistakes at 1200 MHz. It stays at the speed it had."),
    ("warm", "Too warm to finish the test at 1200 MHz. Let it cool down and try again, or use a lower speed."), ("stopped", "")])
def test_every_other_end(app, result, words):
    testing(app)
    tells(app, event="speed-tested", mhz=1200, result=result)
    assert isinstance(app.page, speed.Speed) and app.message == words and not app.idle.busy


def test_nothing_but_b_does_anything_during_the_test(app):
    testing(app)
    before = len(app.helper.asked)
    app.press(MENU, A, START, UP, DOWN, LEFT, RIGHT, X, Y)
    assert isinstance(app.page, speed.Test) and len(app.helper.asked) == before and app.idle.busy
    app.press(B)
    assert asked(app)[-1] == ("speed-test-stop", {}) and isinstance(app.page, speed.Test)       # until the helper says that it has ended
    tells(app, event="speed-tested", mhz=1200, result="stopped")
    assert isinstance(app.page, speed.Speed) and not app.idle.busy


def test_there_is_always_a_way_out(app):
    """The helper never says that it has ended."""
    testing(app)
    app.press(B, B)
    assert isinstance(app.page, speed.Speed) and not app.idle.busy


def test_a_test_that_is_refused(app):
    app.helper.answers["speed-test"] = {"ok": False, "error": "Please turn TinyCloud off first."}
    speed.open(app)
    app.press(DOWN, A, A)
    assert isinstance(app.page, speed.Speed) and app.message == "Please turn TinyCloud off first." and not app.idle.busy


def test_the_helper_starts_again_in_the_middle(app):
    testing(app)
    tells(app, event="connected")
    assert isinstance(app.page, speed.Speed) and not app.idle.busy


def test_an_update_over_ssh_takes_the_screen(app):
    """The test ends under the page of the update. It must not come back from there."""
    testing(app)
    tells(app, event="update", phase="looking", percent=0)
    assert isinstance(app.page, update.Updating)
    tells(app, event="speed-tested", mhz=1200, result="stopped")
    assert isinstance(app.page, update.Updating) and app.idle.busy and not any(isinstance(p, speed.Test) for p in app.pages)
    tells(app, event="update", phase="done", percent=100, why="", restart=False)
    assert isinstance(app.page, speed.Speed) and not app.idle.busy


# ---- after a freeze
def test_the_menu_asks_after_a_freeze(app):
    now(app, state("passed", chosen=1200, news={"what": "asks", "mhz": 1200}))
    tells(app, event="connected")
    app.wait(0.1)
    assert isinstance(app.page, dialogs.Question) and "Use 1200 MHz again?" in app.page.text and not asked(app)
    picture("speed_again", app)
    now(app, state("passed", chosen=1200))
    app.press(A)
    assert asked(app) == [("speed-set", {"mhz": 1200})] and app.page is app.home


@pytest.mark.parametrize("no", [B, MENU])
def test_no_means_normal_speed(app, no):
    now(app, state("passed", chosen=1200, news={"what": "asks", "mhz": 1200}))
    tells(app, event="connected")
    app.wait(0.1)
    app.press(no)
    assert asked(app) == [("speed-set", {"mhz": 1008})] and app.page is app.home
    app.wait(5)
    assert app.page is app.home


def test_a_freeze_in_the_test_is_said_once(app):
    now(app, state(s1200="failed", news={"what": "failed", "mhz": 1200}))
    tells(app, event="connected")
    app.wait(0.1)
    assert app.message == "The GameShell stopped during the test at 1200 MHz. That speed is not used." and asked(app) == [("speed-seen", {})]
    app.press(A)
    app.wait(5)
    assert app.message == "" and app.page is app.home


def test_it_waits_for_home(app):
    settings.open(app)
    now(app, state("passed", chosen=1200, news={"what": "asks", "mhz": 1200}))
    tells(app, event="connected")
    app.wait(5)
    assert isinstance(app.page, settings.Settings)
    app.press(B)
    app.wait(0.1)
    assert isinstance(app.page, dialogs.Question)


def test_the_older_kernel_does_not_ask_for_a_speed_it_lacks(app):
    s = state("passed", news={"what": "asks", "mhz": 1200})
    now(app, {**s, "speeds": s["speeds"][:1]})
    tells(app, event="connected")
    app.wait(5)
    assert app.page is app.home and not app.message


def test_no_news_no_word(app):
    tells(app, event="connected")
    app.wait(5)
    assert app.page is app.home and not app.message and ("speed-ready", {}) in app.helper.asked and not asked(app)


def test_after_a_refused_switch_the_tick_is_where_the_speed_is(app):
    now(app, state("passed", "passed", chosen=1200))
    speed.open(app)
    app.helper.answers["speed-set"] = {"ok": False, "error": "This speed could not be switched on."}
    app.helper.answers["speed"] = {"ok": True, "value": state("passed", "passed", chosen=1008)}
    app.press(DOWN, DOWN, A)
    assert app.message == "This speed could not be switched on." and [r[2] for r in rows(app)] == [True, False, False]


def test_the_credits_over_the_test_do_not_keep_it_awake(app):
    testing(app)
    app.push(Credits())
    tells(app, event="speed-tested", mhz=1200, result="stopped")
    assert isinstance(app.page, Credits) and not app.idle.busy


def test_1400_without_a_battery(app):
    now(app, state("passed", "battery"))
    speed.open(app)
    assert rows(app)[2] == ("1400 MHz", "Needs a battery", False)
    picture("speed_battery", app)
    app.press(DOWN, DOWN, A)
    assert app.message.startswith("At 1400 MHz the GameShell needs more power") and not asked(app) and isinstance(app.page, speed.Speed)


def test_the_test_says_what_to_do_when_it_is_off(app):
    """Without power there is no start by itself. It happened."""
    testing(app)
    drawn, real = [], app.canvas.text
    app.canvas.text = lambda at, t, *a, **k: drawn.append(t) or real(at, t, *a, **k)
    app.dirty = True
    app.run_once([], app.now)
    assert "press the power button" in " ".join(drawn)


# ---- the other languages
@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_the_warning_is_whole_in_every_language(tmp_path, monkeypatch, file, shown):
    """It is the one text here that nobody may miss a part of."""
    app = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]), language=file)
    now(app, state())
    speed.open(app)
    app.press(DOWN, DOWN, A)
    text = app.page.text
    assert "1400" in text and "3 " in text and ("Overclocking, at your own risk" in text) == file.startswith("00")
    drawn, real = [], app.canvas.text
    monkeypatch.setattr(app.canvas, "text", lambda at, t, *a, **k: drawn.append(t) or real(at, t, *a, **k))
    app.dirty = True
    app.run_once([], app.now)
    assert text.replace(" ", "") in "".join(drawn).replace(" ", "")
    pygame.image.save(app.canvas.surface, str(OUT / "pictures" / ("speed_%s.png" % file[:2])))         # to look at
