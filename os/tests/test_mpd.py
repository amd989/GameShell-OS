"""The launcher's MPD client, and the spectrum of the RTA page."""
import math
import time

import pytest

from pretend_mpd import Mpd as Pretend
from gslauncher import spectrum
from gslauncher.mpd import Mpd, quoted, records


def wait(m, true, seconds=2.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        m.pump()
        if true():
            return
        time.sleep(0.01)
    raise AssertionError("no answer")


@pytest.fixture
def mpd(tmp_path):
    p = Pretend(tmp_path / "mpd.socket", {"a/one.mp3": "One", "a/two.flac": None, "b c/th\"ree.ogg": "Three"})
    yield p
    p.close()


def test_answers_come_to_who_asked(mpd, tmp_path):
    m, got = Mpd(tmp_path / "mpd.socket"), {}
    m.ask(["status"], lambda r: got.setdefault("status", r))
    m.ask(["lsinfo", "/"], lambda r: got.setdefault("ls", r))
    wait(m, lambda: len(got) == 2)
    assert dict(got["status"])["state"] == "stop" and records(got["ls"]) == [{"directory": "a"}, {"directory": "b c"}]


def test_names_with_quotes_and_spaces(mpd, tmp_path):
    m, got = Mpd(tmp_path / "mpd.socket"), []
    assert quoted('b c/th"ree.ogg') == '"b c/th\\"ree.ogg"'
    m.ask(["add", 'b c/th"ree.ogg'], got.append)
    wait(m, lambda: got)
    assert got == [[]] and mpd.queue == ['b c/th"ree.ogg']


def test_an_error_is_none(mpd, tmp_path):
    m, got = Mpd(tmp_path / "mpd.socket"), []
    m.ask(["delete", "7"], got.append)
    wait(m, lambda: got)
    assert got == [None]


def test_mpd_not_there(tmp_path):
    m, got = Mpd(tmp_path / "nothing.socket", again=0.05), []
    m.ask(["status"], got.append)
    assert got == [None] and not m.there
    p = Pretend(tmp_path / "nothing.socket")
    try:
        time.sleep(0.1)
        m.pump()
        m.ask(["status"], got.append)
        wait(m, lambda: len(got) == 2)
        assert m.there
        p.close()
        m.ask(["status"], got.append)
        wait(m, lambda: len(got) == 3)
        assert got[2] is None and not m.there
    finally:
        p.close()


def test_mpd_that_answers_slowly_does_not_stop_the_picture(mpd, tmp_path):
    m = Mpd(tmp_path / "mpd.socket")
    start = time.monotonic()
    for _ in range(50):
        m.ask(["status"])
        m.pump()
    assert time.monotonic() - start < 0.5


# ---- the spectrum
def tone(hz, n=512, rate=44100, loud=12000):
    return [int(loud * math.sin(2 * math.pi * hz * i / rate)) for i in range(n)]


def test_a_tone_lands_in_its_band():
    for hz in (200, 1000, 5000):
        b = spectrum.bands(tone(hz))
        i = max(range(len(b)), key=b.__getitem__)
        assert abs(spectrum.FREQUENCIES[i] - hz) / hz < 0.35, (hz, i)


def test_silence_is_flat():
    assert max(spectrum.bands([0] * 512)) == 0


def test_loud_is_at_most_full():
    assert max(spectrum.bands(tone(1000, loud=32767))) <= 1.0


def test_stereo_bytes_become_samples():
    import struct
    data = struct.pack("<4h", 100, 300, -100, -300)
    assert spectrum.samples(data) == [200, -200]


def test_fast_enough():
    start = time.process_time()
    for _ in range(20):
        spectrum.bands(tone(440))
    assert (time.process_time() - start) / 20 < 0.01            # a PC; the GameShell is about ten times slower


def test_mpd_settings_agree_with_the_pages():
    import re
    from conftest import SRC
    from gslauncher.pages import music
    conf = (SRC / "launcher/files/usr/share/gameshell/mpd.conf").read_text()
    assert re.search(r'^music_directory\s+"/data/music"', conf, re.M)
    assert re.search(r'^bind_to_address\s+"%s"' % re.escape(str(music.SOCKET)), conf, re.M)
    assert re.search(r'type\s+"pipewire"', conf) and re.search(r'path\s+"%s"' % re.escape(str(music.FIFO)), conf) and '"44100:16:2"' in conf
    unit = (SRC / "launcher/files/usr/lib/systemd/user/mpd.service.d/gameshell.conf").read_text()
    assert "ExecStart=\n" in unit and "/usr/share/gameshell/mpd.conf" in unit and "Restart=always" in unit
    post = (SRC / "launcher/postinst").read_text()
    assert "disable --now mpd.service mpd.socket" in post and "--global enable" in post and "mpd.service" in post.split("--global enable")[1].splitlines()[0]
