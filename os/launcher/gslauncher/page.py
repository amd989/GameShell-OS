"""What a page is, and the two kinds that most pages are: a row of icons and a list."""
import math
from dataclasses import dataclass
from typing import Any, Callable

import pygame

ICONS = "sys.py/gameshell/icons/%s.png"
OK, BACK = ("a", "start"), ("b", "menu")
AREA = pygame.Rect(0, 25, 320, 195)                 # where a page draws on the GameShell; its own corner is 0, 0
WIDTH, HEIGHT = AREA.size                           # on a TV a page is as high, and can be wider (canvas.area)
SLIDE = 20 / 60                                     # seconds; the old launcher took twenty pictures for it


class Page:
    title = ""
    hints: dict = {"nav": "Nav", "b": "Back", "a": "Enter"}
    app: Any = None
    full = False                                    # True: the page covers the title bar and the footer
    wide = False                                    # True: it draws as wide as its part; else 320 in the middle
    nap = 0.5                                       # seconds between two ticks when nothing happens

    def enter(self):
        """Shown for the first time, or again after the page above it was closed."""

    def leave(self):
        """Closed for good."""

    def key(self, name):
        if name in BACK:
            self.app.back()

    def event(self, event):
        """Something the helper reported."""

    def tick(self, now):
        """Returns True when the page has to be drawn again."""
        return False

    @property
    def moving(self):
        """True while the page wants to be drawn as often as possible."""
        return False

    def draw(self, c):
        pass


@dataclass
class Entry:
    name: str
    icon: Any = None                                # a place in a skin, or a picture
    do: Callable | None = None


class IconPage(Page):
    hints = {"nav": "Nav", "a": "Enter"}
    wide = True

    def __init__(self, title, entries):
        self.title, self.entries = title, entries
        self.at = 1 if len(entries) > 1 else 0      # as in the old launcher
        self.old, self.since = None, None

    @staticmethod
    def _slots(width):
        """Icons in view: 3 on the GameShell, 4 on a wide TV."""
        return max(1, width // 100)

    def _scroll(self, at, width=WIDTH):
        """The choice stays second when it can (in the middle of 3), the row stops at both ends."""
        k = self._slots(width)
        return 100 * max(0, min(at - (k - 1) // 2, len(self.entries) - k))

    def _x(self, i, width=WIDTH):
        shown = min(len(self.entries), self._slots(width))
        return (width - 100 * (shown - 1)) / 2 + 100 * i

    @property
    def progress(self):
        """0 to 1 along a sine curve, 1 when nothing moves."""
        if self.since is None:
            return 1.0
        return 1 - math.cos(min(1.0, (self.app.now - self.since) / SLIDE) * math.pi / 2)

    @property
    def moving(self):
        return self.since is not None

    def tick(self, now):
        if self.since is not None and now - self.since >= SLIDE:
            self.since = None
            return True
        return self.moving

    def key(self, name):
        n = len(self.entries)
        if name in ("left", "right") and n > 1:
            self.old, self.at = self.at, (self.at + (1 if name == "right" else -1)) % n
            self.since = self.app.now
        elif name in OK and self.entries:
            do = self.entries[self.at].do
            if do:
                do()
        else:
            super().key(name)

    def draw(self, c):
        c.surface.fill(c.theme.color("White"))
        p, width = self.progress, c.width
        scroll = self._scroll(self.at, width)
        if p < 1:
            scroll = self._scroll(self.old, width) + (scroll - self._scroll(self.old, width)) * p
        for i, e in enumerate(self.entries):
            up = 20 if i == self.at and len(self.entries) > 1 else 0
            if p < 1:
                up = 20 * p if i == self.at else 20 * (1 - p) if i == self.old else 0
            x, y = self._x(i, width) - scroll, 97.5 - up
            if not -60 < x < width + 60:
                continue
            icon = c.theme.icon(e.icon) if isinstance(e.icon, str) else e.icon
            if icon:
                if max(icon.get_size()) > 80:
                    icon = e.icon = pygame.transform.smoothscale(icon, (80, 80))
                c.icon(icon, (x, y), center=True)
            else:
                self._letters(c, e.name, x, y)
            c.text((x, y + 46), c.lang.tr(e.name), "varela", 15, "Text", align="center", width=120)
            if i == self.at and p == 1:
                c.icon(ICONS % "blueselector", (x, y), center=True)

    def _letters(self, c, name, x, y):
        """No picture: the first two letters in an empty ring."""
        c.icon("sys.py/gameshell/blank.png", (x, y), center=True)
        text = (name[:1].upper() + name[1:2].lower()) or "Gs"
        c.text((x, y - c.measure(text, "varela", 40)[1] / 2), text, "varela", 40, "Text", align="center", width=70)


@dataclass
class Row:
    label: str
    value: str = ""
    icon: tuple | None = None                       # (strip of pictures, which one)
    active: bool = False                            # the chosen one of several: ticked and bold
    readonly: bool = False
    do: Callable | None = None
    raw: bool = False                               # a name, not to be translated
    data: Any = None


class ListPage(Page):
    """Its right side keeps the GameShell's distances to the right edge, however wide the page is."""
    wide = True
    row_height, label_x, scrollbar = 30, 10, "right"
    label_font, value_font = ("varela", 15), ("varela", 12)
    empty = ""                                      # what to say when there is nothing to show
    step = 1                                        # rows that Left and Right jump; 1: they do nothing

    def __init__(self, title="", rows=()):
        if title:
            self.title = title
        self.rows, self.at, self.top = list(rows), 0, 0
        self.held = 0                               # how often the button in use has repeated itself

    # ---- choosing
    def set_rows(self, rows, same=None):
        """New rows; the choice stays on the row for which same(row) is true, else at its place."""
        self.rows = list(rows)
        found = next((i for i, r in enumerate(self.rows) if same(r)), None) if same else None
        self.choose(self.at if found is None else found)

    def choose(self, at):
        self.at = max(0, min(at, len(self.rows) - 1))
        full = HEIGHT // self.row_height
        self.top = max(0, min(max(self.top, self.at - full + 1), self.at))

    @property
    def row(self):
        return self.rows[self.at] if self.rows else None

    def key(self, name):
        if name in ("up", "down"):
            self.held = self.held + 1 if self.app.holding else 0
            rows = min(5, 1 + max(0, self.held - 1) // 4)           # one press is one row; holding gets faster
            self.choose(self.at + (rows if name == "down" else -rows))
        elif name in ("left", "right") and self.step > 1:
            self.choose(self.at + (self.step if name == "right" else -self.step))
        elif name in OK:
            if self.row and self.row.do:
                self.row.do()
        else:
            super().key(name)

    # ---- drawing
    @property
    def long(self):
        return len(self.rows) * self.row_height > HEIGHT

    def draw(self, c):
        c.surface.fill(c.theme.color("White"))
        if not self.rows:
            return self.draw_empty(c)
        left, w = 11 if self.scrollbar == "left" else 2, c.width
        c.box((left, (self.at - self.top) * self.row_height + 1, (w - 15 if self.long else w - 4) if left == 2 else w - 14, self.row_height - 3), "Front", 4)
        for i, r in enumerate(self.rows[self.top:self.top + HEIGHT // self.row_height + 1]):
            y = i * self.row_height
            self.draw_row(c, r, y)
            c.line((0, y + self.row_height - 1), (w, y + self.row_height - 1))
        if self.long:
            total = len(self.rows) * self.row_height
            h = max(6, HEIGHT * HEIGHT / total - 4)
            x = 2 if self.scrollbar == "left" else w - 9
            c.box((x, 2 + int((HEIGHT - 4 - h) * self.at / max(1, len(self.rows) - 1)), 7, h), "Front", 3)

    def draw_row(self, c, r, y):
        w = c.width
        color, right = "ReadOnlyText" if r.readonly else "Text", w - 12 if self.long and self.scrollbar == "right" else w - 5
        if r.icon:
            c.icon(r.icon[0], (12, y + self.row_height / 2), r.icon[1], (18, 18), center=True)
        if r.active:
            c.icon(ICONS % "done", (w - 30, y + self.row_height / 2 - 9), 0, (18, 18))
            right = w - 35
        middle = lambda font, text: y + (self.row_height - 1 - c.measure(text, *font)[1]) / 2
        if r.value:
            value = r.value if r.raw else c.lang.tr(r.value)
            right = c.text((right, middle(self.value_font, value)), value, *self.value_font, color, align="right", width=w - 130).left - 8
        label = r.label if r.raw else c.lang.tr(r.label)
        c.text((self.label_x, middle(self.label_font, label)), label, *self.label_font, color, width=right - self.label_x, strong=r.active)

    def draw_empty(self, c):
        lines = c.wrapped(c.lang.tr(self.empty), "varela", 16, WIDTH - 40) if self.empty else []
        y = (HEIGHT - 80 - 22 * len(lines)) / 2
        c.icon(ICONS % "empty", (c.width / 2, y + 35), center=True)
        for i, l in enumerate(lines):
            c.text((c.width / 2, y + 84 + 22 * i), l, "varela", 16, "Disabled", align="center")
