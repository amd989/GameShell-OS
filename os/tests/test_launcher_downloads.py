"""Stage 4b part 3: Warehouse's downloads, owned by the launcher (os/launcher/gslauncher/downloads.py): they go on when
the player leaves the page or plays, and what they brought is unpacked only while no game runs."""
import threading
import time

from launcher_kit import make, picture
from gsgames.fetch import Failed
from gsgames.play import Outcome
from gslauncher.downloads import Downloads
from gslauncher.page import Entry, IconPage


def until(true, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if true():
            return
        time.sleep(0.01)
    raise AssertionError("it did not happen")


def fake_get(steps=(50,), fail=None, hold=None):
    def get(url, to, progress, stop):
        if hold:
            hold.wait(5)
        for s in steps:
            progress(s, 100)
        if fail:
            raise Failed(fail)
        to.write_bytes(b"archive")
        return {"etag": "1", "size": 7}
    return get


def test_a_download_reports_its_percent(tmp_path):
    hold = threading.Event()
    d = Downloads(get=fake_get(steps=(50,), hold=hold))
    d.start("Robo", "http://x/Robo.tar.gz", tmp_path / "Robo.tar.gz", lambda p, h: None)
    assert d.percent("Robo") == 0 and d.busy and d.percent("Other") is None
    hold.set()
    until(lambda: d.percent("Robo") == 100)


def test_a_finished_download_is_settled_once(tmp_path):
    done = []
    d = Downloads(get=fake_get())
    d.start("Robo", "u", tmp_path / "a", lambda p, h: done.append((p.name, h)))
    until(lambda: d.waiting("Robo"))
    d.settle()
    until(lambda: done == [("a", {"etag": "1", "size": 7})])
    until(lambda: not d.busy)
    d.settle()
    assert len(done) == 1 and d.percent("Robo") is None


def test_unpacking_waits_until_no_game_runs(tmp_path):
    app = make(tmp_path, IconPage("GameShell", [Entry("a"), Entry("b")]))
    hold, done = threading.Event(), []
    app.downloads = Downloads(get=fake_get(hold=hold))
    app.downloads.start("Robo", "u", tmp_path / "a", lambda p, h: done.append(p))

    def game():
        hold.set()
        until(lambda: app.downloads.waiting("Robo"))
        time.sleep(0.1)
        assert done == []                               # finished during the game: not unpacked yet
        return Outcome(True, "")
    app.play(game)
    assert done == []
    app.wait(0.1)
    until(lambda: done == [tmp_path / "a"])


def test_a_failed_download_says_why(tmp_path):
    d = Downloads(get=fake_get(fail="The download did not work. Is Wi-Fi connected?"))
    d.start("Robo", "u", tmp_path / "a", lambda p, h: None)
    until(lambda: d.failed("Robo"))
    assert d.failed("Robo").startswith("The download did not work") and not d.busy


def test_an_unpacking_that_fails_says_why(tmp_path):
    d = Downloads(get=fake_get())

    def broken(p, h):
        raise ValueError("bad archive")
    d.start("Robo", "u", tmp_path / "a", broken)
    until(lambda: d.waiting("Robo"))
    d.settle()
    until(lambda: d.failed("Robo"))
    assert "bad archive" in d.failed("Robo")


def test_an_unexpected_error_still_ends_the_download(tmp_path):
    def get(url, to, progress, stop):
        raise RuntimeError("something odd")
    d = Downloads(get=get)
    d.start("Robo", "u", tmp_path / "a", lambda p, h: None)
    until(lambda: d.failed("Robo"))
    assert not d.busy


def test_an_unexpected_error_still_ends_the_unpacking(tmp_path):
    d = Downloads(get=fake_get())

    def odd(p, h):
        raise KeyError("odd")
    d.start("Robo", "u", tmp_path / "a", odd)
    until(lambda: d.waiting("Robo"))
    d.settle()
    until(lambda: d.failed("Robo"))
    assert not d.busy


def test_cancel_stops_and_forgets(tmp_path):
    hold = threading.Event()
    d = Downloads(get=fake_get(hold=hold))
    d.start("Robo", "u", tmp_path / "a", lambda p, h: None)
    d.cancel("Robo")
    hold.set()
    assert d.percent("Robo") is None


def test_the_title_bar_shows_a_download(tmp_path):
    app = make(tmp_path, IconPage("GameShell", [Entry("a"), Entry("b")]))
    hold = threading.Event()
    app.downloads = Downloads(get=fake_get(hold=hold))
    app.downloads.start("Robo", "u", tmp_path / "a", lambda p, h: None)
    app.wait(0.1)
    assert app.status.downloading
    picture("title-downloading", app)
    hold.set()


def test_a_download_that_does_not_say_its_size_reports_percent_of_what_the_list_says(tmp_path):
    go, hold = threading.Event(), threading.Event()

    def get(url, to, progress, stop):
        progress(25, 25)                                # GitHub's own archives: only what came so far is known
        go.set()
        hold.wait(5)
        progress(120, 120)
        return {"etag": "", "size": 0}
    d = Downloads(get=get)
    d.start("Red", "http://x/red", tmp_path / "red", lambda p, h: None, 100)
    go.wait(5)
    assert d.percent("Red") == 25
    hold.set()
    until(lambda: d.waiting("Red"))
