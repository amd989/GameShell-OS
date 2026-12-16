"""Straight to the display driver and the keypad. SDL would load the whole 3D driver (116 MB from the card, at every start)
only to show a flat picture.

Two buffers in the display's own memory: one is shown, the other is written and then swapped in between two refreshes.
On a TV the picture keeps the GameShell's 240 lines and is as wide as the TV at that size (426 on a 16:9 one). The buffers
are that small and the display engine shows them 3 times as big, with sharp pixels (kernel patch 0009), over a black
picture the size of the TV: enlarging on the processor made the menu lag."""
import ctypes
import fcntl
import logging
import mmap
import os
import select
import struct
import time
from collections import deque
from pathlib import Path

import pygame

from gsgames.play import EVENT, keypads

log = logging.getLogger("launcher")
MODE = "I10H3I32s"                                  # struct drm_mode_modeinfo
DRM = Path("/sys/class/drm")
KDSETMODE, KDSKBMODE = 0x4B3A, 0x4B45
CODES = {1: "escape", 28: "return", 57: "space", 14: "backspace", 103: "up", 108: "down", 105: "left", 106: "right"}
CODES |= {first + i: c for first, row in ((16, "qwertyuiop"), (30, "asdfghjkl"), (44, "zxcvbnm")) for i, c in enumerate(row)}


def picture_size(width, height):
    """The launcher's picture for a screen this size: 240 lines like the GameShell's, and as wide as the screen at the same
    size, from 320 up to 16:9."""
    n = max(1, min(width // 320, height // 240))
    return min(width // n, 240 * 16 // 9), 240


def fit(width, height, w=320, h=240):
    """(x, y, times): the picture as many times as big as fits, in the middle of a screen this size."""
    n = max(1, min(width // w, height // h))
    return (width - w * n) // 2, (height - h * n) // 2, n


def plane_request(plane, crtc, fb, x, y, n, w=320, h=240):
    """struct drm_mode_set_plane: the w x h picture shown n times as big at x, y. The source is 16.16 fixed point."""
    return struct.pack("4I2i6I", plane, crtc, fb, 0, x, y, w * n, h * n, 0, 0, h << 16, w << 16)


def put(picture, memory, width, height, pitch):
    """The picture into a buffer: in the middle, as many times as big as fits."""
    n = max(1, min(width // picture.get_width(), height // picture.get_height()))
    if n > 1:
        picture = pygame.transform.scale(picture, (picture.get_width() * n, picture.get_height() * n))
    w, h = picture.get_size()
    line = w * 4
    start = (height - h) // 2 * pitch + (width - w) // 2 * 4
    source = picture.get_view("0")
    if picture.get_pitch() == pitch == line:
        memory[start:start + h * pitch] = source.raw
        return
    raw, step = source.raw, picture.get_pitch()
    for y in range(h):
        memory[start + y * pitch:start + y * pitch + line] = raw[y * step:y * step + line]


class Screen:
    def __init__(self, wait=20.0):
        end = time.monotonic() + wait
        while (card := self._card()) is None:       # at the start it may not be set up yet, or not be ours yet
            if time.monotonic() > end:
                raise OSError("there is no display")
            time.sleep(0.05)
        self.fd = os.open(card, os.O_RDWR | os.O_CLOEXEC)
        try:
            self._set_up()
        except BaseException:
            os.close(self.fd)
            raise

    @staticmethod
    def _card():
        for c in sorted(DRM.glob("card[0-9]*-*")):
            card = "/dev/dri/" + c.name.split("-")[0]
            try:
                if (c / "status").read_text().strip() == "connected" and os.access(card, os.R_OK | os.W_OK):
                    return card
            except OSError:
                pass
        return None

    def _io(self, nr, data):
        b = bytearray(data)
        fcntl.ioctl(self.fd, 0xC0000000 | len(b) << 16 | 0x64 << 8 | nr, b)
        return b

    def _set_up(self):
        res = struct.unpack("4Q8I", self._io(0xA0, bytes(64)))
        crtcs, connectors, encoders = ((ctypes.c_uint32 * n)() for n in res[5:8])
        self._io(0xA0, struct.pack("4Q8I", 0, *(ctypes.addressof(a) for a in (crtcs, connectors, encoders)), 0, *res[5:8], 0, 0, 0, 0))
        for self.connector in connectors:
            ask = lambda e, m, n_m, n_e: struct.pack("4Q12I", e, m, 0, 0, n_m, 0, n_e, 0, self.connector, 0, 0, 0, 0, 0, 0, 0)
            c = struct.unpack("4Q12I", self._io(0xA7, ask(0, 0, 0, 0)))
            if c[11] != 1 or not c[4]:              # not connected, or without a size
                continue
            modes, encs = ctypes.create_string_buffer(68 * c[4]), (ctypes.c_uint32 * c[6])()
            self._io(0xA7, ask(ctypes.addressof(encs), ctypes.addressof(modes), c[4], c[6]))
            _, _, self.crtc, possible, _ = struct.unpack("5I", self._io(0xA6, struct.pack("5I", c[7] or encs[0], 0, 0, 0, 0)))
            self.crtc = self.crtc or next(x for i, x in enumerate(crtcs) if possible >> i & 1)
            self.mode = modes.raw[:68]              # the first one is the one the screen likes best
            break
        else:
            raise OSError("no screen is connected")
        info = struct.unpack("=" + MODE, self.mode)
        self.width, self.height = info[1], info[6]
        self.index = list(crtcs).index(self.crtc)
        self.picture = picture_size(self.width, self.height)
        self.x, self.y, self.times = fit(self.width, self.height, *self.picture)
        self.plane = self._plane() if self.times > 1 else None
        size = self.picture if self.plane else (self.width, self.height)
        self.buffers = [self._buffer(*size), self._buffer(*size)]
        self.back, self.shown, self.flipping = 0, False, False

    def _plane(self):
        """A plane of our CRTC besides its main one (the first of them), for the display engine to enlarge."""
        n = struct.unpack("QIi", self._io(0xB5, struct.pack("QIi", 0, 0, 0)))[1]
        ids = (ctypes.c_uint32 * n)()
        self._io(0xB5, struct.pack("QIi", ctypes.addressof(ids), n, 0))
        ours = [p for p in ids if struct.unpack("6IQ", self._io(0xB6, struct.pack("6IQ", p, 0, 0, 0, 0, 0, 0)))[3] >> self.index & 1]
        return ours[1] if len(ours) > 1 else None

    def _buffer(self, width=None, height=None):
        width, height = width or self.width, height or self.height
        *_, handle, pitch, size = struct.unpack("6IQ", self._io(0xB2, struct.pack("6IQ", height, width, 32, 0, 0, 0, 0)))
        fb = struct.unpack("7I", self._io(0xAE, struct.pack("7I", 0, width, height, pitch, 32, 24, handle)))[0]
        offset = struct.unpack("IIQ", self._io(0xB3, struct.pack("IIQ", handle, 0, 0)))[2]
        memory = mmap.mmap(self.fd, size, offset=offset)
        memory[:] = bytes(size)
        return fb, pitch, memory

    def show(self, picture):
        if self.plane:
            try:
                return self._show_on_plane(picture)
            except OSError as e:                    # the display engine would not: as before, on the processor
                log.warning("the display engine cannot enlarge the picture (%s): the processor does", e)
                self._without_plane()
        self._flipped()
        fb, pitch, memory = self.buffers[self.back]
        put(picture, memory, self.width, self.height, pitch)
        if self.shown:
            self._io(0xB0, struct.pack("4IQ", self.crtc, fb, 1, 0, 0))      # at the next refresh, and tell us
            self.flipping = True
        else:
            one = (ctypes.c_uint32 * 1)(self.connector)
            self._io(0xA2, struct.pack("Q7I", ctypes.addressof(one), 1, self.crtc, fb, 0, 0, 0, 1) + self.mode)
            self.shown = True
        self.back = 1 - self.back

    def _show_on_plane(self, picture):
        fb, pitch, memory = self.buffers[self.back]
        put(picture, memory, *self.picture, pitch)
        if not self.shown:                          # black the size of the TV below it, once
            black, _, self.black = self._buffer()
            one = (ctypes.c_uint32 * 1)(self.connector)
            self._io(0xA2, struct.pack("Q7I", ctypes.addressof(one), 1, self.crtc, black, 0, 0, 0, 1) + self.mode)
            self.shown = True
        self._io(0xB7, plane_request(self.plane, self.crtc, fb, self.x, self.y, self.times, *self.picture))  # waits for the refresh
        self.back = 1 - self.back

    def _without_plane(self):
        for _, _, memory in self.buffers:
            memory.close()
        self.plane, self.shown = None, False
        self.buffers = [self._buffer(), self._buffer()]

    def _flipped(self):
        """Waits until the last picture is on the screen: never more pictures than the screen can show."""
        if self.flipping:
            if select.select([self.fd], [], [], 0.2)[0]:
                os.read(self.fd, 1024)
            self.flipping = False

    def close(self):
        """The console comes back by itself, or the next program takes the screen."""
        self._flipped()
        for _, _, memory in self.buffers:
            memory.close()
        if getattr(self, "black", None):
            self.black.close()
        os.close(self.fd)


class Keys:
    """What is pressed on the keypad, with the old launcher's pace when a button is held."""
    delay, interval, look_every = 0.247, 0.148, 3.0

    def __init__(self, find=keypads):
        self.find, self.fds, self.held, self.again, self.looked = find, {}, None, 0.0, 0.0

    def open(self):
        self._look()
        self.flush()

    def close(self):
        for fd in self.fds.values():
            os.close(fd)
        self.fds, self.held = {}, None

    def _look(self):
        """A keypad can be plugged in later."""
        self.looked = time.monotonic()
        for path in self.find():
            if path not in self.fds:
                try:
                    self.fds[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                except OSError:
                    pass                            # not ours yet: the next look is soon

    def flush(self):
        while self._read(0):
            pass
        self.held = None

    def _read(self, wait, also=()):
        """New presses and releases, [(name, down)]."""
        found, size = [], struct.calcsize(EVENT)
        for fd in select.select([*self.fds.values(), *also], [], [], wait)[0]:
            if fd in also:
                self.woken = True
                continue
            try:
                raw = os.read(fd, size * 64)
            except BlockingIOError:
                continue
            except OSError:                         # unplugged
                self.fds = {p: f for p, f in self.fds.items() if f != fd}
                os.close(fd)
                continue
            for _, _, kind, code, value in struct.iter_unpack(EVENT, raw[:len(raw) // size * size]):
                if kind == 1 and value < 2 and code in CODES:
                    found.append((CODES[code], bool(value)))
        return found

    def get(self, wait, also=()):
        """Names of the buttons pressed, after waiting at most so many seconds for one, or until something is to be read
        from one of the others. A star behind the name: it is still held down."""
        self.woken = False
        if time.monotonic() - self.looked > (self.look_every if self.fds else 0.2):
            self._look()
        end, pressed = time.monotonic() + wait, []
        while True:
            now = time.monotonic()
            until = min(end, self.again) if self.held else end
            for name, down in self._read(max(0.0, until - now), also):
                if down:
                    pressed.append(name)
                    self.held, self.again = name, time.monotonic() + self.delay
                elif name == self.held:
                    self.held = None
            now = time.monotonic()
            if self.held and not pressed and now >= self.again:
                pressed.append(self.held + "*")
                self.again = now + self.interval
            if pressed or self.woken or now >= end:
                return pressed


class Display:
    """Both together, and the text console behind them kept quiet: it would show what is typed."""
    def __init__(self):
        self.screen, self._keys = None, Keys()

    def open(self):
        self.screen = Screen()                      # until then the kernel's logo stays
        try:                                        # black, without a cursor: it can be seen for a moment before a game
            os.write(0, b"\x1b[2J\x1b[H\x1b[?25l")
        except OSError:
            pass
        self._console(1, 4)                         # KD_GRAPHICS, K_OFF
        self._keys.open()

    def close(self):
        self._keys.close()
        if self.screen:
            self.screen.close()
        self.screen = None
        self._console(0, 3)                         # KD_TEXT, K_UNICODE

    @staticmethod
    def _console(mode, keyboard):
        for what, value in ((KDSKBMODE, keyboard), (KDSETMODE, mode)):
            try:
                fcntl.ioctl(0, what, value)
            except OSError:
                pass                                # not started on a console

    @property
    def width(self):
        """How wide the launcher's picture is: 320 on the GameShell, more on a wide TV."""
        return self.screen.picture[0]

    def show(self, picture):
        self.screen.show(picture)

    def keys(self, wait, also=()):
        return self._keys.get(wait, also)

    def flush(self):
        self._keys.flush()
