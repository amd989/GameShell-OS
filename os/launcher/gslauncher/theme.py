"""Skins, in the folders and with the config.ini of ClockworkOS 0.5: colours, fonts, pictures. Whatever a skin does not
have, or has broken, comes from the default one."""
import configparser
import math
import re
import struct
from functools import lru_cache
from pathlib import Path

import pygame
from pygame import _freetype as freetype             # pygame.freetype itself also loads pygame.font

from gslauncher.lang import read

COLORS = {"High": (51, 166, 255), "Text": (83, 83, 83), "ReadOnlyText": (130, 130, 130), "Front": (131, 199, 219),
          "URL": (51, 166, 255), "Line": (169, 169, 169), "TitleBg": (228, 228, 228), "Active": (175, 90, 0),
          "Disabled": (204, 204, 204), "White": (255, 255, 255), "Black": (0, 0, 0)}
FONTS = {"varela": "VarelaRound-Regular", "veramono": "VeraMono"}
VERA = Path("/usr/share/fonts/truetype/ttf-bitstream-vera/VeraMono.ttf")
CJK = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")


MOST = 2_100_000                                    # dots in a picture, as in full HD: a larger one takes the memory the games need


def _load(file):
    """A picture, unless it is too large: what its first bytes say, or for other kinds than PNG the size of the file."""
    with open(file, "rb") as f:
        head = f.read(24)
    if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) == 24:
        w, h = struct.unpack(">II", head[16:])
        large = w * h > MOST
    else:
        large = file.stat().st_size > 500_000
    if large:
        raise ValueError("too large")
    s = pygame.image.load(str(file))
    same = pygame.Surface(s.get_size(), pygame.SRCALPHA, 32)        # one kind for all, which is drawn fast
    same.blit(s, (0, 0))
    return same


class Font:
    """One font in one size. Letters sit on a line of their own height, as the old launcher placed them."""
    def __init__(self, path, size, face=0):
        self.font = freetype.Font(str(path), size, face)
        self.font.origin = True                     # render_to() gets the line the letters stand on
        self.up, self.height = self.font.get_sized_ascender(), self.font.get_sized_ascender() - self.font.get_sized_descender()

        self.look = lru_cache(1000)(self._look)     # asking takes 1 ms on the GameShell, and a page asks a hundred times

    def _look(self, text):
        """(has it every letter, how wide is it)"""
        metrics = self.font.get_metrics(text) if text else []
        return all(m is not None for m in metrics), round(sum(m[4] for m in metrics if m))

    def has(self, text):
        return self.look(text)[0]

    def width(self, text):
        return self.look(text)[1]

    def render(self, text, color, strong=False):
        style = freetype.STYLE_STRONG if strong else freetype.STYLE_NORMAL
        wide = self.font.get_rect(text, style=style).right if strong and text else self.width(text)         # every bold letter is a bit wider
        s = pygame.Surface((max(1, wide + 2), self.height + 1), pygame.SRCALPHA)
        self.font.render_to(s, (0, self.up), text, color, style=style)
        return s


def _ini(folder):
    p = configparser.ConfigParser(interpolation=None, strict=False)
    p.optionxform = str
    try:
        p.read_string((folder / "config.ini").read_bytes().decode("utf-8-sig", "replace"))
    except (OSError, configparser.Error):
        pass
    return {name: dict(p[name]) for name in p.sections()}


class Theme:
    def __init__(self, folder, default):
        freetype.init()
        self.trouble = "" if folder is None or folder.is_dir() else "The skin is not there any more."
        self.folders = ([folder] if folder and folder.is_dir() else []) + [default]
        self.ini = _ini(self.folders[0])
        self.words = read(self.folders[0] / "words.ini")            # instead of the English ones
        self.colors, self.icons, self.fonts = dict(COLORS), {}, {}
        for name, value in self.ini.get("Colors", {}).items():
            m = re.fullmatch(r"\s*#?([0-9a-fA-F]{6})(\s.*)?", value)        # 0.5 took one with a remark behind it
            if name in COLORS and m:
                self.colors[name] = tuple(bytes.fromhex(m[1]))

    def color(self, name):
        return self.colors.get(name, (255, 0, 0)) if isinstance(name, str) else name

    @property
    def dark(self):
        """Its white is a dark colour, as in D.E.O.T.'s skin."""
        return sum(self.color("White")) < 384

    def seen(self, name, on, other="Text", least=60):
        """This colour, or the other one when it cannot be told from what it is drawn on."""
        return name if math.dist(self.color(name), self.color(on)) >= least else other

    def icon(self, name, most=None):
        """A picture by its place in a skin, or None. One larger than `most` dots is made that size."""
        if (name, most) not in self.icons:
            self.icons[name, most] = None
            for f in self.folders:
                try:
                    s = _load(f / name)
                    self.icons[name, most] = pygame.transform.smoothscale(s, (most, most)) if most and max(s.get_size()) > most else s
                    break
                except (OSError, ValueError, pygame.error):
                    continue
        return self.icons[name, most]

    def font(self, kind, size, face=0):
        key = (kind, size, face)
        if key not in self.fonts:
            self.fonts[key] = self._font(kind, size, face)
        return self.fonts[key]

    def _font(self, kind, size, face):
        if kind == "cjk":
            return Font(CJK, size, face)
        own = self.ini.get("Font_Paths", {}).get(kind, "").strip()
        names = ([own] if own and "/" not in own else []) + [FONTS[kind]]
        for f in self.folders:
            for n in names:
                try:
                    return Font(f / "truetype" / (n + ".ttf"), size)
                except (OSError, pygame.error):
                    continue
        return Font(VERA, size)


def skins(homes):
    """[(name, folder)], "Default" first."""
    found = [("Default", None)]
    for h in homes:
        if h.is_dir():
            found += [(d.name, d) for d in sorted(h.iterdir(), key=lambda d: d.name.casefold()) if d.is_dir() and not d.name.startswith(".")]
    return found
