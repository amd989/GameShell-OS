"""Small things over a page: a message, a question, the keyboard, the countdown."""
import math

from gslauncher.page import BACK, HEIGHT, OK, WIDTH, Page

MESSAGE = ("veramono", 20)
LEFT, RIGHT, SPACE = "\x01", "\x02", " "
KEYS = (("1234567890", "qwertyuiop", "asdfghjkl", LEFT + "zxcvbnm" + RIGHT),
        ("1234567890", "QWERTYUIOP", "ASDFGHJKL", LEFT + "ZXCVBNM" + RIGHT),
        ("!@#$%^&*()", "-_+=~`[]{}", "|\\:;\"'<>,.", LEFT + "?/" + RIGHT + SPACE))


def message(c, text, font=MESSAGE, border="Black", padding=5):
    """A box in the middle of the page."""
    for font in (font, (font[0], 15), (font[0], 12)):
        lines, high = c.wrapped(text, *font, 280), c.measure("X", *font)[1]
        if len(lines) * high <= HEIGHT - 30:
            break
    w, h = max(c.measure(l, *font)[0] for l in lines) + 2 * padding, len(lines) * high + 2 * padding
    x, y = (c.width - w) / 2, max(0, (HEIGHT - h) / 2)
    c.box((x, y, w, h), "White")
    c.box((x, y, w, h), c.theme.seen(border, "White", "Line", 100), border=1)
    for i, l in enumerate(lines):
        if y + (i + 1) * high > HEIGHT - 4:
            break
        c.text((x + padding, y + padding + i * high), l, *font, "Text")


class Question(Page):
    """Drawn over the page it is about."""
    wide = True
    def __init__(self, text, yes, do, no="Cancel", title="ConfirmQ", refuse=None):
        self.text, self.do, self.title, self.refuse = text, do, title, refuse       # refuse(): when No is an answer too
        self.hints = {"nav": "Nav", "b": no, "a": yes}

    def key(self, name):
        if name in OK:
            self.app.back()
            self.do()
        elif name in BACK:
            self.app.back()
            if self.refuse:
                self.refuse()

    def draw(self, c):
        below = self.app.below(self)
        with c.fitting(below):
            below.draw(c)
        message(c, c.lang.tr(self.text), border="Text", padding=10)


class Countdown(Page):
    """Before the GameShell switches itself off. Any button stops it; the app does that, as the screen was dark before."""
    title, hints, full = "Power OFF", {}, True
    nap = 0.1

    def __init__(self, do, seconds=10):
        self.do, self.seconds, self.end = do, seconds, None

    def enter(self):
        self.end = self.end or self.app.now + self.seconds

    @property
    def left(self):
        return max(0.0, self.end - self.app.now)

    def tick(self, now):
        if self.left == 0 and self.do:
            do, self.do = self.do, None
            do()
        return True

    def draw(self, c):
        c.surface.fill((0, 0, 0))
        for text, size, y in (("System shutdown in", 15, 15), (str(math.ceil(self.left)), 120, 120), ("Press any key to stop countdown", 12, 225)):
            text = c.lang.tr(text)
            c.text((160, y - c.measure(text, "varela", size)[1] / 2), text, "varela", size, (255, 255, 255), align="center")


class Keyboard(Page):
    hints = {"nav": "Nav", "y": "Done", "x": "ABC", "b": "Backspace", "a": "Enter"}
    most = 64

    def __init__(self, title, do, text=""):
        self.title, self.do, self.text, self.cursor = title, do, text, len(text)
        self.section, self.way, self.row, self.column = 0, 1, 1, 0

    @property
    def chosen(self):
        return KEYS[self.section][self.row][self.column]

    def _to(self, section):
        if 0 <= section < len(KEYS):
            self.section = section
            self.column = min(self.column, len(KEYS[section][self.row]) - 1)

    def key(self, name):
        rows = KEYS[self.section]
        if name in ("up", "down"):
            self.row = (self.row + (1 if name == "down" else -1)) % len(rows)
            self.column = min(self.column, len(rows[self.row]) - 1)
        elif name == "right":
            self.column += 1
            if self.column == len(rows[self.row]):
                self.row, self.column = (self.row + 1) % len(rows), 0
        elif name == "left":
            self.column -= 1
            if self.column < 0:
                self.row = (self.row - 1) % len(rows)
                self.column = len(rows[self.row]) - 1
        elif name in OK:
            self._type(self.chosen)
        elif name == "b":
            if self.cursor:
                self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
                self.cursor -= 1
        elif name == "x":                               # there and back: 0, 1, 2, 1, 0
            if not 0 <= self.section + self.way < len(KEYS):
                self.way = -self.way
            self._to(self.section + self.way)
        elif name in ("lk1", "lk5"):
            self._to(self.section + (1 if name == "lk1" else -1))
        elif name == "y":
            self.app.back()
            self.do(self.text)
        elif name == "menu":
            self.app.back()

    def _type(self, k):
        if k == LEFT:
            self.cursor = max(0, self.cursor - 1)
        elif k == RIGHT:
            self.cursor = min(len(self.text), self.cursor + 1)
        elif len(self.text) < self.most:
            self.text = self.text[:self.cursor] + k + self.text[self.cursor:]
            self.cursor += 1

    def draw(self, c):
        c.paper()
        c.box((4, 4, 312, 60), "TitleBg", 4)
        one = c.measure("X", "veramono", 24)[0]
        fits = 300 // one                               # letters in a line; two lines are shown
        first = max(0, self.cursor // fits - 1) * fits
        for n in range(2):
            c.text((9, 4 + 28 * n), self.text[first + n * fits:first + (n + 1) * fits], "veramono", 24, (8, 135, 174))
        at = self.cursor - first
        c.text((9 + at % fits * one, 4 + 28 * (at // fits)), "_", "veramono", 24, c.theme.seen("Black", "TitleBg", least=100))
        for r, (keys, y) in enumerate(zip(KEYS[self.section], (84, 113, 142, 171))):
            shown = [(k, 22 if k in (LEFT, RIGHT) else c.measure("Space", "veramono", 15)[0] if k == SPACE else one) for k in keys]
            x = (WIDTH - sum(w for _, w in shown) - 15 * (len(shown) - 1)) / 2
            for n, (k, w) in enumerate(shown):
                if (r, n) == (self.row, self.column):
                    c.box((x - 3, y - 15, w + 6, 30), "Front" if c.theme.dark else (126, 206, 244), 3)
                if k in (LEFT, RIGHT):
                    c.icon("sys.py/gameshell/icons/%s.png" % ("_L" if k == LEFT else "_R"), (x + w / 2, y), center=True)
                else:
                    text, size = ("Space", 15) if k == SPACE else (k, 24)
                    c.text((x, y - c.measure(text, "veramono", size)[1] / 2), text, "veramono", size, "Text", strong=k == SPACE)
                x += w + 15
