"""Music Player: Play List, Music Library and the RTA, as on ClockworkOS 0.5 (docs/os/classic-apps.md, section 1).
MPD plays; these pages only ask it things. Music goes on when they are left, also during a game."""
import os
import time
from pathlib import Path

from gslauncher.mpd import Mpd, records
from gslauncher.page import BACK, HEIGHT, ICONS, OK, ListPage, Page, Row
from gslauncher import spectrum

SOCKET, FIFO = Path("/run/user/1000/mpd.socket"), Path("/run/user/1000/mpd.fifo")
POLL = 0.85
SYS = ICONS % "sys"
GONE = "The music player is not running."


def client(app):
    if getattr(app, "mpd", None) is None:
        app.mpd = Mpd(SOCKET)
    return app.mpd


def name(entry):
    return entry.get("Title") or os.path.basename(entry.get("file", "")) or "NoName"


class Playlist(ListPage):
    title, label_x, nap = "Play List", 7, POLL
    hints = {"nav": "Nav", "y": "Remove", "x": "RTA", "b": "Back", "a": "Play/Pause"}
    empty = "my favorite music"

    def __init__(self):
        super().__init__()
        self.ready, self.state, self.song, self.done, self.version, self.looked = False, "stop", None, 0.0, None, 0.0
        self.time = (0, 0)

    def enter(self):
        self.mpd = client(self.app)
        self.version = None                         # read the list again: the Library may have added to it
        self._look()

    def _look(self):
        self.looked = self.app.now
        self.mpd.ask(["status"], self._status)

    def tick(self, now):
        self.mpd.pump()
        if now - self.looked >= POLL:
            self._look()
        return False

    def _status(self, pairs):
        self.app.dirty = True
        if pairs is None:
            self.rows, self.empty, self.ready = [], GONE, True
            return
        s = dict(pairs)
        self.empty, self.state = "my favorite music", s.get("state", "stop")
        self.song = int(s["song"]) if "song" in s and self.state != "stop" else None
        try:
            elapsed, total = float(s.get("elapsed", 0)), float(s.get("duration", 0))
        except ValueError:
            elapsed = total = 0.0
        self.done, self.time = (elapsed / total if total else 0.0), (elapsed, total)
        if s.get("playlist") != self.version:
            self.version = s.get("playlist")
            self.mpd.ask(["playlistinfo"], self._list)
        else:
            self._mark()

    def _list(self, pairs):
        if pairs is None:
            return
        self.set_rows([Row(name(e), raw=True, data=e) for e in records(pairs) if "file" in e])
        self._mark()

    def _mark(self):
        for i, r in enumerate(self.rows):
            r.active = i == self.song
        self.ready, self.app.dirty = True, True

    @property
    def playing(self):
        return self.rows[self.song].label if self.song is not None and self.song < len(self.rows) else ""

    def key(self, name):
        if not self.mpd.there and name in ("a", "start", "x", "y", "right"):
            return                                  # nothing to play, show or browse
        if name in OK:
            if self.rows:
                at = self.at
                if self.song == at and self.state in ("play", "pause"):
                    self.mpd.ask(["pause"], lambda _: self._look())
                else:
                    self.mpd.ask(["play", str(at)], lambda _: self._look())
        elif name == "y":
            if self.rows:
                self.mpd.ask(["delete", str(self.at)], lambda _: self._look())
        elif name == "x":
            self.app.push(Rta(self))
        elif name == "right":
            self.app.push(Library())
        elif name == "left":
            pass
        else:
            super().key(name)

    def draw_row(self, c, r, y):
        middle = y + (self.row_height - 1 - c.measure(r.label, *self.label_font)[1]) / 2
        c.text((self.label_x, middle), r.label, *self.label_font, "Text", width=c.width - (15 if self.long else 4) - self.label_x, strong=r.active)
        if r.active and self.done > 0:
            c.box((0, y + 28, int(c.width * min(1.0, self.done)), 2), "Active")

    def draw_empty(self, c):
        if self.empty != "my favorite music":
            return super().draw_empty(c)
        c.icon(ICONS % "heart", (c.width / 2, HEIGHT / 2), center=True)
        c.text((c.width / 2, HEIGHT / 2 + 41), c.lang.tr(self.empty), "varela", 18, "Disabled", align="center")


class Library(ListPage):
    title, label_x = "Music Library", 22
    hints = {"nav": "Nav", "x": "Scan", "b": "Back", "a": "Add to Playlist"}

    def __init__(self):
        super().__init__()
        self.path, self.queued, self.ready, self.note, self.asked = [], set(), False, "", 0.0

    def enter(self):
        self.mpd = client(self.app)
        self._look()
        self.mpd.ask(["status"], self._reading)

    def _reading(self, pairs):
        """MPD reads new music after it has answered "update"; meanwhile it says so in its status."""
        busy = pairs is not None and "updating_db" in dict(pairs)
        if self.note and not busy:
            self._look()                            # done: now the list has the new music
        self.note, self.app.dirty = "Reading the music..." if busy else "", True

    def _look(self, choose=None):
        self.mpd.ask(["playlistinfo"], self._queued)
        self.mpd.ask(["lsinfo", "/".join(self.path) or "/"], lambda pairs: self._list(pairs, choose))

    def tick(self, now):
        self.mpd.pump()
        if self.note and now - self.asked >= 0.5:
            self.asked = now
            self.mpd.ask(["status"], self._reading)
        return False

    def draw(self, c):
        super().draw(c)
        if self.note:
            from gslauncher import dialogs
            dialogs.message(c, c.lang.tr(self.note), ("veramono", 12), padding=10)

    def _queued(self, pairs):
        self.queued = {e["file"] for e in records(pairs) if "file" in e} if pairs else set()
        for r in self.rows:
            r.active = isinstance(r.data, dict) and r.data.get("file") in self.queued

    def _list(self, pairs, choose):
        self.ready, self.app.dirty = True, True
        if pairs is None:
            self.empty = GONE if not self.mpd.there else self.empty
            return
        entries = records(pairs)
        folders = sorted((e for e in entries if "directory" in e), key=lambda e: e["directory"].casefold())
        files = sorted((e for e in entries if "file" in e), key=lambda e: e["file"].casefold())
        rows = [Row("[..]", raw=True, do=self._up)] if self.path else []
        rows += [Row(os.path.basename(e["directory"]), icon=(SYS, 0), raw=True, data=e, do=lambda e=e: self._into(e["directory"])) for e in folders]
        rows += [Row(os.path.basename(e["file"]), icon=(SYS, 1), raw=True, data=e, active=e["file"] in self.queued, do=lambda e=e: self._add(e["file"])) for e in files]
        self.empty = "Copy music to the folder music on the GAMES drive, then press X." if not rows else ""
        self.set_rows(rows, same=lambda r: choose is not None and isinstance(r.data, dict) and r.data.get("directory") == choose)
        if choose is None:
            self.choose(0)

    def _into(self, folder):
        self.path = folder.split("/")
        self._look()

    def _up(self):
        left = "/".join(self.path)
        self.path = self.path[:-1]
        self._look(left)

    def _add(self, file):
        self.mpd.ask(["add", file], lambda _: self.mpd.ask(["playlistinfo"], self._queued))

    def key(self, name):
        if name == "x":
            self.mpd.ask(["update"])                # 0.5 only read the list again; new music came only with a restart
            # reading until MPD says otherwise: with nothing new it is done before its status is asked, and music it
            # found by itself (auto_update) is only shown when the list is read again
            self.note, self.app.dirty = "Reading the music...", True
            self.mpd.ask(["status"], self._reading)
        elif name == "left":
            self.app.back()
        elif name in ("right", "y"):
            pass
        else:
            super().key(name)

    def draw_row(self, c, r, y):
        if r.icon:
            c.icon(r.icon[0], (12, y + self.row_height / 2), r.icon[1], (18, 18), center=True)
        middle = y + (self.row_height - 1 - c.measure(r.label, *self.label_font)[1]) / 2
        c.text((self.label_x, middle), r.label, *self.label_font, "Text", width=c.width - (15 if self.long else 4) - self.label_x, strong=r.active)


def ink(theme):
    """What the display is drawn with on its black: the white, or the text's colour where the two are alike."""
    return theme.seen("White", "Black")


class Rta(Page):
    """GameShell RTA: what the music looks like, from MPD's raw output."""
    title, hints = "GameShell RTA", {"nav": "Nav", "b": "Back"}
    BARS, EVERY = 26, 1 / 25                        # a picture costs about 14 ms at the slowest clock, 6 ms at the fastest
    RISE = 0.04                                     # a bar goes half the way up in this many seconds
    FALL, CAP_FALL, CAP_WAIT = 600.0, 300.0, 0.3    # gravity in pixels a second squared; a peak stays a moment

    @property
    def nap(self):
        """Often while music plays; else the bars only fall once and stay."""
        return 0.02 if self.playlist.state == "play" or any(self.bars) or any(self.caps) else 0.5

    def __init__(self, playlist):
        self.playlist, self.fd, self.data = playlist, None, b""
        self.bars, self.caps, self.shown, self.scroll = [0.0] * self.BARS, [0.0] * self.BARS, 0.0, 0
        self.speed, self.cap_speed, self.cap_wait = [0.0] * self.BARS, [0.0] * self.BARS, [0.0] * self.BARS

    def move(self, levels, dt):
        """Towards these heights over dt seconds: up quickly but not in one jump, down with gravity. Measured by the
        clock, so a late picture does not make the bars slower. At 10 pictures a second they jumped and looked choppy."""
        up = 1 - 0.5 ** (dt / self.RISE)
        for i, target in enumerate(levels):
            b = self.bars[i]
            if target >= b:
                self.bars[i], self.speed[i] = b + (target - b) * up, 0.0
            else:
                self.speed[i] += self.FALL * dt
                self.bars[i] = max(target, b - self.speed[i] * dt, 0.0)
            if self.bars[i] >= self.caps[i]:
                self.caps[i], self.cap_speed[i], self.cap_wait[i] = self.bars[i], 0.0, self.CAP_WAIT
            elif self.cap_wait[i] > 0:
                self.cap_wait[i] -= dt
            else:
                self.cap_speed[i] += self.CAP_FALL * dt
                self.caps[i] = max(self.bars[i], self.caps[i] - self.cap_speed[i] * dt, 0.0)

    def enter(self):
        try:
            self.fd = os.open(FIFO, os.O_RDONLY | os.O_NONBLOCK)
        except OSError:
            self.fd = None

    def leave(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def key(self, name):
        if name in BACK:
            self.app.back()

    def tick(self, now):
        self.playlist.tick(now)                     # time and title
        if self.fd is None:
            return False
        try:
            while chunk := os.read(self.fd, 65536):
                self.data = (self.data + chunk)[-4 * spectrum.SIZE:]
        except BlockingIOError:
            pass
        except OSError:
            return False
        if now - self.shown < self.EVERY - 0.002:
            return False
        dt, self.shown = min(now - self.shown, 0.1), now
        playing = self.playlist.state == "play"
        if not playing and not any(self.bars) and not any(self.caps) and self.playlist.time == getattr(self, "drawn", None):
            return False                            # nothing moves: no picture
        self.drawn = self.playlist.time
        b = spectrum.bands(spectrum.samples(self.data)) if playing else [0.0] * spectrum.COUNT
        self.move([b[min(len(b) - 1, i * len(b) // self.BARS)] * 121 for i in range(self.BARS)], dt)
        self.scroll += 1
        return True

    def draw(self, c):
        c.surface.fill(c.theme.color("Black"))
        color = ink(c.theme)
        for i, (v, cap) in enumerate(zip(self.bars, self.caps)):
            x = 6 + 12 * i
            c.box((x, int(121 - v), 10, int(v) + 2), color)
            c.box((x, int(121 - cap), 10, 2), color)
        c.icon(ICONS % "tape", (43, 159), center=True)
        elapsed, total = self.playlist.time
        clock = lambda s: "%02d:%02d" % divmod(int(s), 60) if s <= 3600 else "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)
        c.text((90, 140), c.lang.tr("Time:"), "veramono", 12, color)
        c.text((135, 140), "%s-%s" % (clock(elapsed), clock(total)), "veramono", 12, color)
        c.text((90, 167), c.lang.tr("Title:"), "veramono", 12, color)
        c.text((135, 165), self.playlist.playing or c.lang.tr("Untitled"), "cjk", 12, color, width=180)


def open(app):
    app.push(Playlist())
