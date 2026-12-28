"""The picture, 320x240 on the GameShell and wider on a TV, and what the pages draw on it with."""
import re
import unicodedata
from contextlib import contextmanager
from functools import lru_cache

import pygame

SIZE = WIDTH, HEIGHT = 320, 240                    # the GameShell's; a page drawn for it stands in the middle of a wider one
TITLE, FOOTER = 25, 20                              # the bars above and below a page
DOTS = (0xFF0000, 0xFF00, 0xFF, 0)                  # as the display wants them


class Canvas:
    def __init__(self, theme, lang, display=None, width=WIDTH):
        self.display = display                      # none in the tests
        self.surface = pygame.Surface((width, HEIGHT), 0, 32, DOTS)
        self.use(theme, lang)

    @property
    def width(self):
        """Of the part drawn on now."""
        return self.surface.get_width()

    @property
    def area(self):
        """Where a page draws, between the bars."""
        return pygame.Rect(0, TITLE, self.width, HEIGHT - TITLE - FOOTER)

    def use(self, theme, lang):
        """Another skin or language, from the next picture on."""
        self.theme, self.lang = theme, lang
        lang.wear(theme.words)
        self._papers, self.papered = {}, False
        self._render = lru_cache(500)(self._rendered)
        self.fit = lru_cache(500)(self._fitted)

    def paper(self):
        """What a page is drawn on: the skin's background, as wide as the whole picture, or its white."""
        whole = self.surface.get_abs_parent().get_width()
        if whole not in self._papers:
            s = None
            try:
                back = self.theme.icon("background.png")
                if back:
                    s = pygame.Surface((whole, HEIGHT), 0, self.surface)        # without transparency: drawn fast
                    s.fill(self.theme.color("White"))
                    s.blit(back if back.get_size() == s.get_size() else pygame.transform.smoothscale(back, s.get_size()), (0, 0))
            except (ValueError, pygame.error):
                s = None
            self.theme.icons.pop(("background.png", None), None)            # only the one in the right size is kept
            self._papers[whole] = s
        s = self._papers[whole]
        self.papered = bool(s)
        if s:
            self.surface.blit(s, (0, 0), (self.surface.get_abs_offset()[0], 0, *self.surface.get_size()))
        else:
            self.surface.fill(self.theme.color("White"))

    # ---- the display. A game needs it for itself, so it can be given away and taken back
    def open(self):
        if self.display:
            self.display.open()
            if self.display.width != self.width:    # the TV it starts on
                self.surface = pygame.Surface((self.display.width, HEIGHT), 0, 32, DOTS)

    def close(self):
        if self.display:
            self.display.close()

    def show(self):
        if self.display:
            self.display.show(self.surface)

    @contextmanager
    def part(self, rect):
        """Inside, 0, 0 is this part's corner, and nothing is drawn outside of it."""
        whole, self.surface = self.surface, self.surface.subsurface(rect)
        try:
            yield
        finally:
            self.surface = whole

    @contextmanager
    def fitting(self, page):
        """A page drawn for the GameShell's 320 stands in the middle of a wider part; the sides get its own paper."""
        if getattr(page, "wide", False) or self.width <= WIDTH:
            yield
            return
        left, self.papered = (self.width - WIDTH) // 2, False
        with self.part((left, 0, WIDTH, self.surface.get_height())):
            yield
            paper = self.surface.get_at((0, 0))
        for side in ((0, 0, left, self.surface.get_height()), (left + WIDTH, 0, self.width - left - WIDTH, self.surface.get_height())):
            if self.papered:
                with self.part(side):
                    self.paper()
            else:
                self.surface.fill(paper, side)

    # ---- text
    def _font(self, text, kind, size):
        f = self.theme.font(kind, size) if kind != "cjk" else None
        return f if f and f.has(text) else self.theme.font("cjk", size, self.lang.face)

    def drawable(self, text, kind, size):
        """The same text without anything that has no letter in our fonts."""
        text = "".join(c if c.isprintable() else " " if c.isspace() else "?" for c in unicodedata.normalize("NFC", text))
        f = self._font(text, kind, size)
        return text if f.has(text) else "".join(c if f.has(c) else "?" for c in text)

    def _fitted(self, text, kind, size, width):
        text = self.drawable(text[:400], kind, size)
        f = self._font(text, kind, size)
        if f.width(text) <= width:
            return text
        low, high = 0, len(text)
        while low < high:                           # the longest beginning that still fits with two dots
            middle = (low + high + 1) // 2
            low, high = (middle, high) if f.width(text[:middle] + "..") <= width else (low, middle - 1)
        return text[:low] + ".."

    def _rendered(self, text, kind, size, color, strong):
        return self._font(text, kind, size).render(text, color, strong)

    def measure(self, text, kind, size):
        f = self._font(text, kind, size)
        return f.width(text), f.height

    def text(self, pos, text, kind, size, color, align="left", width=None, strong=False):
        """pos is the top, and the left, middle or right end. Returns where the text is."""
        text = self.fit(text, kind, size, width if width is not None else 4000)
        s = self._render(text, kind, size, self.theme.color(color), strong)
        w, h = self.measure(text, kind, size)
        x = round(pos[0] - {"left": 0, "center": w / 2, "right": w}[align])
        self.surface.blit(s, (x, round(pos[1])))
        return pygame.Rect(x, round(pos[1]), min(w, width) if width is not None else w, h)

    def wrapped(self, text, kind, size, width):
        """Lines that fit; a word that is too long is cut, also text without any spaces."""
        lines = []
        for paragraph in text.split("\n"):
            line = ""
            for word in re.findall(r"[^\s\u2e80-\uffef]+\s*|[\u2e80-\uffef]\s*|\s+", self.drawable(paragraph, kind, size)):
                while self.measure((line + word).rstrip(), kind, size)[0] > width:
                    if line.strip():
                        lines.append(line.rstrip())
                        line = ""
                        continue
                    n = next(i for i in range(len(word), 0, -1) if i == 1 or self.measure(word[:i], kind, size)[0] <= width)
                    lines.append(word[:n])
                    word = word[n:]
                line += word
            lines.append(line.rstrip())
        return lines

    # ---- shapes and pictures
    def box(self, rect, color, radius=0, border=0):
        pygame.draw.rect(self.surface, self.theme.color(color), rect, border, border_radius=radius)

    def line(self, start, end, color="Line"):
        pygame.draw.line(self.surface, self.theme.color(color), start, end)

    def icon(self, name, pos, frame=0, size=None, center=False):
        """One picture of a strip of pictures below each other. size: of one of them."""
        s = self.theme.icon(name) if isinstance(name, str) else name
        if s is None:
            return
        w, h = size or s.get_size()
        x, y = (pos[0] - w / 2, pos[1] - h / 2) if center else pos
        self.surface.blit(s, (round(x), round(y)), (0, frame * h, w, h))

    def ink(self, rect, paper):
        """Where something was drawn on this paper. For tests and for centring."""
        part = self.surface.subsurface(rect)
        return pygame.mask.from_threshold(part, paper, (1, 1, 1, 255)).get_bounding_rects() and _not(part, paper)


def _not(part, paper):
    m = pygame.mask.from_threshold(part, paper, (1, 1, 1, 255))
    m.invert()
    r = m.get_bounding_rects()
    return r[0].unionall(r[1:]) if r else pygame.Rect(0, 0, 0, 0)
