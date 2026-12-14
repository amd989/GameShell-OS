"""The picture, 320x240, and what the pages draw on it with."""
import unicodedata
from functools import lru_cache

import pygame

SIZE = WIDTH, HEIGHT = 320, 240


class Canvas:
    def __init__(self, theme, lang):
        self.lang, self.screen = lang, None
        self.surface = pygame.Surface(SIZE)
        self.use(theme, lang)

    def use(self, theme, lang):
        """Another skin or language, from the next picture on."""
        self.theme, self.lang = theme, lang
        self._render = lru_cache(500)(self._rendered)
        self.fit = lru_cache(500)(self._fitted)

    # ---- the display. A game needs it for itself, so it can be given away and taken back
    def open(self):
        pygame.display.init()
        self.screen = pygame.display.set_mode(SIZE, pygame.FULLSCREEN | pygame.SCALED, vsync=1)
        pygame.mouse.set_visible(False)

    def close(self):
        self.screen = None
        pygame.display.quit()

    def show(self):
        if self.screen:
            self.screen.blit(self.surface, (0, 0))
            pygame.display.flip()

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
