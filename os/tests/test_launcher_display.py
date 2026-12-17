"""The launcher's own way to the screen and the keypad. The display driver itself is only on the device."""
import os
import struct
import time

import pytest

from launcher_kit import make
from gslauncher.display import CODES, Keys, fit, plane_request, put


def frame(app_color=(1, 2, 3)):
    import pygame
    s = pygame.Surface((320, 240), 0, 32, (0xFF0000, 0xFF00, 0xFF, 0))
    s.fill(app_color)
    s.set_at((0, 0), (255, 0, 0))
    s.set_at((319, 239), (0, 0, 255))
    return s


def pixel(memory, pitch, x, y):
    b, g, r, _ = memory[y * pitch + x * 4:y * pitch + x * 4 + 4]
    return r, g, b


def test_picture_in_a_buffer_of_the_same_size():
    memory = bytearray(1280 * 240)
    put(frame(), memory, 320, 240, 1280)
    assert pixel(memory, 1280, 0, 0) == (255, 0, 0) and pixel(memory, 1280, 5, 5) == (1, 2, 3) and pixel(memory, 1280, 319, 239) == (0, 0, 255)


def test_lines_of_the_buffer_can_be_longer(): 
    memory = bytearray(1536 * 240)
    put(frame(), memory, 320, 240, 1536)
    assert pixel(memory, 1536, 319, 239) == (0, 0, 255) and pixel(memory, 1536, 0, 1) == (1, 2, 3)


def test_picture_on_a_tv_is_in_the_middle_three_times_as_big():
    memory = bytearray(5120 * 720)
    put(frame(), memory, 1280, 720, 5120)
    assert pixel(memory, 5120, 160, 0) == pixel(memory, 5120, 162, 2) == (255, 0, 0) and pixel(memory, 5120, 163, 0) == (1, 2, 3)
    assert pixel(memory, 5120, 159, 0) == (0, 0, 0) and pixel(memory, 5120, 1119, 719) == (0, 0, 255) and pixel(memory, 5120, 1120, 719) == (0, 0, 0)


def test_fit_says_where_the_picture_goes_and_how_big():
    assert fit(320, 240) == (0, 0, 1)
    assert fit(1280, 720) == (160, 0, 3)                # a TV: 960x720 in the middle
    assert fit(1024, 768) == (32, 24, 3)
    assert fit(640, 480) == (0, 0, 2)


def test_the_display_engine_is_asked_to_enlarge_the_small_picture():
    # struct drm_mode_set_plane: the source is 16.16 fixed point, and its height comes before its width
    plane, crtc, fb, flags, x, y, w, h, sx, sy, sh, sw = struct.unpack("4I2i6I", plane_request(37, 49, 7, 160, 0, 3))
    assert (plane, crtc, fb, flags) == (37, 49, 7, 0)
    assert (x, y, w, h) == (160, 0, 960, 720)
    assert (sx, sy, sh, sw) == (0, 0, 240 << 16, 320 << 16)


# ---- the keypad
class Pad:
    def __init__(self, path):
        os.mkfifo(path)
        self.path, self.fd = path, os.open(path, os.O_RDWR)

    def send(self, *events):
        for code, value in events:
            os.write(self.fd, struct.pack("LLHHi", 0, 0, 1, code, value) + struct.pack("LLHHi", 0, 0, 0, 0, 0))


@pytest.fixture
def pad(tmp_path):
    return Pad(tmp_path / "event0")


@pytest.fixture
def keys(pad):
    k = Keys(lambda: [pad.path])
    k.delay, k.interval = 0.06, 0.03
    k.open()
    yield k
    k.close()


def test_every_button_has_a_name():
    assert {"up", "down", "left", "right", "return", "escape", "space", "j", "k", "u", "i", "h", "y", "o", "l"} <= set(CODES.values())


def test_presses_arrive_in_order(keys, pad):
    pad.send((108, 1), (108, 0), (36, 1), (36, 0), (1, 1), (1, 0), (200, 1))
    assert keys.get(0.5) == ["down", "j", "escape"]
    t = time.monotonic()
    assert keys.get(0.05) == [] and 0.04 < time.monotonic() - t < 0.5


def test_holding_repeats_and_letting_go_stops(keys, pad):
    pad.send((108, 1), (108, 2), (108, 2))             # what the kernel repeats does not count, it is much faster
    got, end = [], time.monotonic() + 0.2
    while time.monotonic() < end:
        got += keys.get(0.01)
    assert 4 <= len(got) <= 7 and got[0] == "down" and set(got[1:]) == {"down*"}
    pad.send((108, 0))
    keys.get(0.01)
    assert keys.get(0.1) == []


def test_another_button_takes_over(keys, pad):
    pad.send((108, 1), (36, 1), (36, 0))
    keys.get(0.01)
    assert keys.get(0.1) == []                          # the last one pressed is not held any more


def test_what_was_pressed_before_does_not_count(pad):
    pad.send((108, 1), (108, 0))
    k = Keys(lambda: [pad.path])
    k.open()
    assert k.get(0.05) == []
    k.close()


def test_keypad_that_goes_and_comes(tmp_path, pad):
    there = [pad.path]
    k = Keys(lambda: there)
    k.look_every = 0.02
    k.open()
    second = Pad(tmp_path / "event1")
    there.append(second.path)
    time.sleep(0.03)
    k.get(0.01)
    second.send((36, 1), (36, 0))
    assert k.get(0.5) == ["j"]
    k.close()
    assert k.get(0.01) == []


def test_somebody_else_can_wake_it(keys):
    """The helper, when the volume was changed. So the launcher can sleep longer and needs nothing while idle."""
    r, w = os.pipe()
    os.write(w, b"x")
    t = time.monotonic()
    assert keys.get(2, also=[r]) == [] and time.monotonic() - t < 1


def test_right_after_the_start_the_keypad_is_looked_for_often(tmp_path):
    """The launcher starts before the system has set up its devices."""
    there = []
    k = Keys(lambda: there)
    k.open()
    late = Pad(tmp_path / "late")
    there.append(late.path)
    end = time.monotonic() + 1
    while not k.fds and time.monotonic() < end:
        k.get(0.05)
    assert k.fds and time.monotonic() < end - 0.4
    k.close()


def test_a_display_that_may_not_be_used_yet(tmp_path, monkeypatch):
    """At the start it belongs to root until udev has given it to the group "video"."""
    from gslauncher import display
    (tmp_path / "card1-DPI-1").mkdir(), (tmp_path / "card1-DPI-1/status").write_text("connected\n")
    allowed = []
    monkeypatch.setattr(display, "DRM", tmp_path)
    monkeypatch.setattr(display.os, "access", lambda path, how: allowed.append(path) or len(allowed) > 2)
    monkeypatch.setattr(display.os, "open", lambda path, how: (_ for _ in ()).throw(FileNotFoundError(path)))
    with pytest.raises(FileNotFoundError):
        display.Screen()
    assert allowed == ["/dev/dri/card1"] * 3
    monkeypatch.setattr(display.os, "access", lambda *a: False)
    with pytest.raises(OSError, match="display"):
        display.Screen(wait=0.1)


def test_half_an_event(keys, pad):
    os.write(pad.fd, b"\0" * 5)
    keys.get(0.02)


# ---- how the app uses them
def test_app_waits_only_when_nothing_moves(tmp_path):
    from gslauncher.page import Entry, IconPage
    app = make(tmp_path, IconPage("GameShell", [Entry("a"), Entry("b"), Entry("c")]))
    waits = []

    class Display:
        width = 320

        def keys(self, wait, also=()):
            waits.append(wait)
            if len(waits) == 1:
                return ["right"]
            app.ending = len(waits) > 4
            return []
        open = close = flush = lambda self: None
        show = lambda self, s: None
    app.canvas.display = Display()
    app.clock = iter([100 + i * 0.01 for i in range(50)]).__next__
    app.run()
    assert waits[0] > 0 and waits[1:4] == [0, 0, 0]
