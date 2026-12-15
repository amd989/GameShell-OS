"""The Music Player: Play List, Music Library, GameShell RTA. Look and keys: docs/os/classic-apps.md, section 1."""
import time

import pytest

from launcher_kit import A, B, DOWN, LEFT, MENU, RIGHT, UP, X, Y, make, picture
from pretend_mpd import Mpd as Pretend
from gslauncher.page import Entry, IconPage
from gslauncher.pages import music


@pytest.fixture
def mpd(tmp_path):
    p = Pretend(tmp_path / "mpd.socket", {"Album/01 Intro.mp3": "Intro", "Album/02 Song with a much longer name than fits.flac": None,
                                          "Other/Ünïcödé ソング.ogg": "ソング", "single.mp3": "Single"})
    yield p
    p.close()


@pytest.fixture
def app(tmp_path, mpd, monkeypatch):
    monkeypatch.setattr(music, "SOCKET", tmp_path / "mpd.socket")
    return make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))


def settle(app, true=lambda: True):
    for _ in range(100):
        app.run_once([], app.now + 0.1)
        if true():
            return
        time.sleep(0.01)
    raise AssertionError("it did not happen")


def labels(app):
    return [r.label for r in app.page.rows]


def open_list(app):
    music.open(app)
    settle(app, lambda: app.page.ready)


def test_empty_play_list(app):
    open_list(app)
    assert app.page.title == "Play List" and labels(app) == [] and app.page.empty == "my favorite music"
    picture("music-empty", app)


def test_library_lists_folders_and_music_files(app):
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.rows)
    assert app.page.title == "Music Library" and labels(app) == ["Album", "Other", "single.mp3"]
    app.press(A)
    settle(app, lambda: labels(app)[0] == "[..]")
    assert labels(app) == ["[..]", "01 Intro.mp3", "02 Song with a much longer name than fits.flac"]
    picture("music-library", app)
    app.press(A)
    settle(app, lambda: labels(app)[0] == "Album")


def test_add_play_remove(app, mpd):
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.rows)
    app.press(A)
    settle(app, lambda: labels(app)[0] == "[..]")
    app.press(DOWN, A, DOWN, A)
    settle(app, lambda: len(mpd.queue) == 2 and [r.active for r in app.page.rows] == [False, True, True])        # bold: already in the Play List
    app.press(B)
    settle(app, lambda: len(app.page.rows) == 2)
    assert labels(app) == ["Intro", "02 Song with a much longer name than fits.flac"]           # as 0.5: the file name when there is no title
    app.press(A)
    settle(app, lambda: mpd.state == "play" and mpd.song == 0)
    mpd.elapsed = 100
    settle(app, lambda: app.page.rows[0].active and app.page.done == 0.5)
    picture("music-playlist", app)
    app.press(A)
    settle(app, lambda: mpd.state == "pause")
    app.press(DOWN, A)
    settle(app, lambda: mpd.state == "play" and mpd.song == 1)
    app.press(Y)
    settle(app, lambda: len(mpd.queue) == 1 and len(app.page.rows) == 1)


def test_music_goes_on_when_the_page_is_left(app, mpd):
    """0.5 stopped it with B; the design says it plays on while the player browses."""
    mpd.queue, mpd.song, mpd.state = ["single.mp3"], 0, "play"
    open_list(app)
    app.press(B)
    settle(app)
    assert app.page is app.home and mpd.state == "play" and "stop" not in mpd.heard


def test_music_goes_on_during_a_game(app, mpd):
    mpd.queue, mpd.song, mpd.state = ["single.mp3"], 0, "play"
    open_list(app)
    app.press(B)
    from gsgames.play import Outcome
    app.play(lambda: Outcome(True, ""))
    assert mpd.state == "play" and "pause" not in mpd.heard


def test_scan_looks_for_new_music(app, mpd):
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.rows)
    app.press(X)
    settle(app, lambda: mpd.updates == 1)


def test_spectrum_page(app, mpd, tmp_path, monkeypatch):
    import os, struct
    fifo = tmp_path / "mpd.fifo"
    os.mkfifo(fifo)
    monkeypatch.setattr(music, "FIFO", fifo)
    mpd.queue, mpd.song, mpd.state, mpd.elapsed = ["single.mp3"], 0, "play", 65
    open_list(app)
    app.press(X)
    assert app.page.title == "GameShell RTA" and app.page.nap <= 0.05
    w = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
    import math
    os.write(w, b"".join(struct.pack("<hh", v, v) for v in (int(9000 * math.sin(i / 3)) for i in range(2048))))
    settle(app, lambda: max(app.page.bars) > 0)
    picture("music-playing", app)
    os.close(w)
    app.press(B)
    assert app.page.title == "Play List" and app.page.ready


def test_mpd_not_there(app, mpd):
    mpd.close()
    open_list(app)
    assert app.page.empty == "The music player is not running." and labels(app) == []
    app.press(A, X, Y, RIGHT)
    assert app.page.title in ("Play List", "Music Library")


def test_no_music_yet(app, mpd):
    mpd.library.clear()
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.ready)
    assert "music" in app.page.empty and "GAMES" in app.page.empty


def test_5000_files_open_quickly(app, mpd):
    mpd.library.update({"Big/%04d song.mp3" % i: None for i in range(5000)})
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.rows)
    app.press(DOWN, A)
    start = time.monotonic()
    settle(app, lambda: len(app.page.rows) == 5001)
    assert time.monotonic() - start < 2.0                       # a PC; the limit on the GameShell is checked there


def test_scan_shows_new_music_after_one_press(app, mpd):
    """MPD answers "update" at once and reads afterwards."""
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.rows)
    mpd.later = {"New song.mp3": "New"}
    app.press(X)
    settle(app, lambda: "New song.mp3" in labels(app))



def test_scan_shows_music_that_mpd_found_by_itself(app, mpd):
    """auto_update: MPD reads music copied over Windows sharing by itself, after the Library has read its list. X then
    has nothing to read and MPD is done before its status is asked (owner, 2026-12-15: MP3s copied, not shown)."""
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.rows)
    mpd.library.update({"Copied song.mp3": "Copied"})          # found by MPD itself
    mpd.instant = True
    app.press(X)
    settle(app, lambda: "Copied song.mp3" in labels(app))


def test_reading_the_music_is_said(app, mpd):
    mpd.reading = True
    open_list(app)
    app.press(RIGHT)
    settle(app, lambda: app.page.ready)
    assert "Reading" in app.page.note
    mpd.reading = False
    settle(app, lambda: app.page.note == "")


def test_rta_rests_when_nothing_plays(app, mpd, tmp_path, monkeypatch):
    import os
    fifo = tmp_path / "mpd.fifo"
    os.mkfifo(fifo)
    monkeypatch.setattr(music, "FIFO", fifo)
    open_list(app)
    app.press(X)
    settle(app)
    assert app.page.nap >= 0.5 and not any(app.page.tick(app.now + 0.2 * i) for i in range(1, 10))


def rta_alone():
    class List:
        state, time, playing = "play", (0, 0), ""
    return music.Rta(List())


def steps(rta, levels, seconds, dt=1 / 25):
    seen = []
    for _ in range(round(seconds / dt)):
        rta.move(levels, dt)
        seen.append(list(rta.bars))
    return seen


def test_rta_bars_rise_quickly_but_not_in_one_jump():
    """At 10 pictures a second the bars jumped and looked choppy (owner, 2026-12-15)."""
    rta = rta_alone()
    seen = steps(rta, [100.0] * rta.BARS, 0.16)
    assert 30 < seen[0][0] < 70 and seen[-1][0] >= 90


def test_rta_bars_fall_smoothly_to_nothing():
    rta = rta_alone()
    rta.bars = [120.0] * rta.BARS
    seen = [b[0] for b in steps(rta, [0.0] * rta.BARS, 1.0)]
    assert 110 < seen[0] < 120                                  # a gentle start, faster later: gravity
    assert all(a >= b for a, b in zip(seen, seen[1:])) and seen[-1] == 0.0


def test_rta_caps_wait_at_the_top_then_fall():
    rta = rta_alone()
    steps(rta, [100.0] * rta.BARS, 0.3)
    top = rta.caps[0]
    steps(rta, [0.0] * rta.BARS, 0.2)
    assert rta.caps[0] == top and rta.bars[0] < top             # the peak stays a moment
    steps(rta, [0.0] * rta.BARS, 2.0)
    assert rta.caps[0] == 0.0


def test_rta_moves_25_times_a_second(app, mpd, tmp_path, monkeypatch):
    import os
    fifo = tmp_path / "mpd.fifo"
    os.mkfifo(fifo)
    monkeypatch.setattr(music, "FIFO", fifo)
    open_list(app)
    app.press(X)
    settle(app)
    rta = app.page
    mpd.state = "play"
    settle(app, lambda: rta.playlist.state == "play")
    out = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
    try:
        moved = 0
        for i in range(1, 101):                                 # one second, looked at every 10 ms
            os.write(out, bytes(range(256)) * 4)
            moved += bool(rta.tick(app.now + i / 100))
        assert moved >= 24 and rta.nap <= 0.02
    finally:
        os.close(out)
