"""The plain list on the text console. Until there is a launcher (stage 3), this is the menu.

Model knows what is shown and what a key does, without a screen. loop() draws it, reads the keypad, and puts the
terminal right after a game: the emulators switch it to pictures, and what was typed in a game waits in its queue.
"""
import fcntl
import json
import os
import re
import select
import subprocess
import sys
import termios
import textwrap
import time
import tty as terminal
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from gsgames import settings
from gsgames.scan import count, listing
from gsgames.systems import ENTRIES, Entry, locate

NAMES = {b"\x1b[A": "up", b"\x1b[B": "down", b"\x1b[C": "right", b"\x1b[D": "left", b"\x1b[1~": "home", b"\x1b[4~": "end",
         b"\x1b[5~": "pageup", b"\x1b[6~": "pagedown", b"\x1b": "escape", b"\r": "enter", b"\n": "enter", b" ": "space",
         b"\x7f": "backspace", b"+": "add", b"-": "subtract"}


IDLE = 10                               # seconds without a key, then the first line is looked at again


def keys(raw):
    """The keypad's keys, by the names RetroArch uses too."""
    return [NAMES.get(k, k.decode("latin-1")) for k in re.findall(rb"\x1b\[[0-9]*[A-Z~]|.", raw, re.S)]


def _wide(c):
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def fit(name, width):
    """A name that takes at most this many letters of the console, and cannot do anything else to it."""
    name = "".join(c if c.isprintable() else "?" for c in unicodedata.normalize("NFC", name))
    if sum(map(_wide, name)) <= width:
        return name
    while sum(map(_wide, name)) > width - 2:
        name = name[:-1]
    return name + ".."


@dataclass(frozen=True)
class Action:
    kind: str                           # "play", "retroarch", "update", "test", "off"
    entry: Entry | None = None
    path: Path | None = None


class Model:
    """title(): the first line, asked for again while nobody presses anything. card: the file that says what is wrong with
    the games part, if something is."""
    def __init__(self, games, home, title=lambda: "Retro Games", card=Path("/run/gs-card.txt")):
        self.games, self.home, self.ask_title, self.card, self.message = games, home, title, card, ""
        self.entry, self.sub = None, ""
        self.places = {}                # (entry, folder) -> chosen line
        self.page = 10
        self.refresh()

    def refresh(self):
        """Looks at the card again. Rows are (what is shown, what is beside it, what A does)."""
        self.tick()
        try:
            self.trouble = self.card.read_text().strip()
        except OSError:
            self.trouble = ""
        if self.entry is None:
            self.rows = [(e.name, str(count(e, self.games) or "-"), e) for e in ENTRIES]
            self.rows += [("RetroArch", "", Action("retroarch")), ("Buttons", settings.layout(self.home), "buttons"),
                          ("Update", "", Action("update")), ("Hardware test", "", Action("test")), ("Switch off", "", Action("off"))]
        else:
            folders, games = listing(self.entry, self.games, self.sub)
            top = locate(self.entry, self.games, self.sub)
            self.rows = [(f.removeprefix(":") + "/", "", f) for f in folders] + [(g, "", Action("play", self.entry, top / g)) for g in games]

    def tick(self):
        self.title = self.ask_title()

    @property
    def here(self):
        return (self.entry and self.entry.name, self.sub)

    @property
    def at(self):
        return max(0, min(self.places.get(self.here, 0), len(self.rows) - 1))

    def key(self, name):
        if self.message:
            self.message = ""
            return None
        button = {v: k for k, v in settings.LAYOUTS[settings.layout(self.home)].items()}.get(name, name)
        if button in ("a", "enter"):
            return self._open()
        if button in ("b", "escape"):
            self._back()
        elif self.rows and button in ("up", "down"):
            self.places[self.here] = (self.at + (1 if button == "down" else -1)) % len(self.rows)
        elif button in ("left", "right"):
            self.places[self.here] = max(0, min(self.at + (self.page if button == "right" else -self.page), len(self.rows) - 1))
        return None

    def _open(self):
        what = self.rows[self.at][2] if self.rows else None
        if isinstance(what, Action):
            return what
        if what == "buttons":
            settings.set_layout(self.home, "xbox" if settings.layout(self.home) == "snes" else "snes")
        elif isinstance(what, Entry):
            self.entry, self.sub = what, ""
        elif what:
            self.sub = self.sub + "/" + what if self.sub else what
        self.refresh()
        return None

    def _back(self):
        if self.sub:
            self.sub = self.sub.rpartition("/")[0]
        else:
            self.entry = None
        self.refresh()

    def lines(self, height, width):
        """The whole screen. The chosen line starts with ">"."""
        title = self.title if self.entry is None else "/".join(filter(None, (self.entry.name, self.sub.removeprefix(":"))))
        head = [fit(title, width)] + textwrap.wrap("Card: " + self.trouble if self.trouble else "", width) + [""]
        self.page = max(1, height - len(head))
        if self.message or not self.rows:
            say = self.message or ("No games here yet. Copy them to the folder games/%s on the GAMES drive. Their names have to end in: %s"
                                   % (self.entry.folder, " ".join(self.entry.types)))
            return head + textwrap.wrap(say, width)[:self.page]
        first = self.at // self.page * self.page
        out = []
        for i, (label, beside, _) in enumerate(self.rows[first:first + self.page], first):
            room = width - 4 - len(beside)
            label = fit(label, room)
            out.append("%s %s%s  %s" % (">" if i == self.at else " ", label, " " * (room - sum(map(_wide, label)) - 1), beside))
        return head + [l.rstrip() for l in out]


UPDATE = "Looking for updates and installing them. This takes some minutes. Please do not switch off."
RESULT = {"": "Up to date. If the launcher was repaired, it starts by itself or after switching off and on.", "offline": "No connection. Wi-Fi is set up in wifi.txt on the BOOT drive.",
          "untrusted": "The source of the updates cannot be trusted. Nothing was installed.", "space": "There is not enough room on the card for this."}


def update(run=subprocess.run, state=Path("/run/gs-update/state.json")):
    """In a unit of its own: when the launcher can run again it ends this list, and everything that was started from it."""
    run(["sudo", "systemd-run", "--unit=gs-update", "--collect", "--wait", "-q", "systemd-inhibit", "--what=shutdown:handle-power-key", "gs-update", "--tell", "install"])
    try:
        why = json.loads(state.read_text())["why"]
        run(["sudo", "rm", "-f", str(state)])
        state.unlink(missing_ok=True)
    except (OSError, ValueError, KeyError):
        why = "half"
    return RESULT.get(why, "That did not finish. Please try it again.")


def restore(tty, attributes):
    """After a game, also a crashed one: letters instead of pictures, a keyboard that types, our own way of reading it."""
    for what, value in ((0x4B45, 3), (0x4B3A, 0)):      # KDSKBMODE, K_UNICODE; KDSETMODE, KD_TEXT
        try:
            fcntl.ioctl(tty, what, value)
        except OSError:
            pass                                        # not a console
    termios.tcsetattr(tty, termios.TCSAFLUSH, attributes)


def draw(m, tty):
    size = os.get_terminal_size(tty)
    lines = m.lines(size.lines - 1 or 29, size.columns or 53)
    text = "\x1b[1;33m%s\x1b[0m\x1b[K\r\n" % lines[0]
    text += "".join(("\x1b[7m%s\x1b[0m\x1b[K\r\n" if l.startswith(">") else "%s\x1b[K\r\n") % l for l in lines[1:])
    data = ("\x1b[?25l\x1b[H" + text + "\x1b[J").encode()
    while data:
        data = data[os.write(tty, data):]


def loop(m, tty, act, held=lambda: False):
    """act(action) plays the game and may return a sentence to show. held(): is a key down at this moment?"""
    terminal.setcbreak(tty)
    mine = termios.tcgetattr(tty)
    while True:
        draw(m, tty)
        if not select.select([tty], [], [], IDLE)[0]:
            m.tick()                    # the address, once Wi-Fi is up
            continue
        raw = os.read(tty, 64)
        if not raw:                     # the terminal went away: let systemd start us again
            sys.exit(1)
        for k in keys(raw):
            a = m.key(k)
            if a is None:
                continue
            if a.kind == "update":
                m.message = UPDATE
                draw(m, tty)
            try:
                m.message = act(a) or ""
            except EOFError:
                raise
            except Exception as e:      # whatever it was, the list goes on
                m.message = "That did not work: %s" % e
            end = time.monotonic() + 10
            while held() and time.monotonic() < end:
                time.sleep(0.05)
            restore(tty, mine)
            m.refresh()
            break                       # what was typed before that belonged to the game
