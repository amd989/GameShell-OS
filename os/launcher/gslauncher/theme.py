"""Skins, in the folders and with the config.ini of ClockworkOS 0.5: colours, fonts, pictures. Whatever a skin does not
have, or has broken, comes from the default one."""
import configparser
import re
from pathlib import Path

import pygame
import pygame.freetype

COLORS = {"High": (51, 166, 255), "Text": (83, 83, 83), "ReadOnlyText": (130, 130, 130), "Front": (131, 199, 219),
          "URL": (51, 166, 255), "Line": (169, 169, 169), "TitleBg": (228, 228, 228), "Active": (175, 90, 0),
          "Disabled": (204, 204, 204), "White": (255, 255, 255), "Black": (0, 0, 0)}
FONTS = {"varela": "VarelaRound-Regular", "veramono": "VeraMono"}
VERA = Path("/usr/share/fonts/truetype/ttf-bitstream-vera/VeraMono.ttf")
CJK = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")


class Font:
    """One font in one size. Letters sit on a line of their own height, as the old launcher placed them."""
    def __init__(self, path, size, face=0):
        self.font = pygame.freetype.Font(str(path), size, face)
        self.font.origin = True                     # render_to() gets the line the letters stand on
        self.up, self.height = self.font.get_sized_ascender(), self.font.get_sized_ascender() - self.font.get_sized_descender()

    def has(self, text):
        return all(m is not None for m in self.font.get_metrics(text))

    def width(self, text):
        return round(sum(m[4] for m in self.font.get_metrics(text) if m)) if text else 0

    def render(self, text, color, strong=False):
        s = pygame.Surface((max(1, self.width(text) + 2 + self.height // 8 * strong), self.height + 1), pygame.SRCALPHA)
        self.font.render_to(s, (0, self.up), text, color, style=pygame.freetype.STYLE_STRONG if strong else pygame.freetype.STYLE_NORMAL)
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
        pygame.freetype.init()
        self.trouble = "" if folder is None or folder.is_dir() else "The skin is not there any more."
        self.folders = ([folder] if folder and folder.is_dir() else []) + [default]
        self.ini = _ini(self.folders[0])
        self.colors, self.icons, self.fonts = dict(COLORS), {}, {}
        for name, value in self.ini.get("Colors", {}).items():
            m = re.fullmatch(r"\s*#?([0-9a-fA-F]{6})\s*", value)
            if name in COLORS and m:
                self.colors[name] = tuple(bytes.fromhex(m[1]))

    def color(self, name):
        return self.colors.get(name, (255, 0, 0)) if isinstance(name, str) else name

    def icon(self, name):
        """A picture by its place in a skin, or None."""
        if name not in self.icons:
            self.icons[name] = None
            for f in self.folders:
                try:
                    self.icons[name] = pygame.image.load(str(f / name))
                    break
                except (OSError, pygame.error):
                    continue
        s = self.icons[name]
        if s and pygame.display.get_surface() and not s.get_flags() & pygame.SRCALPHA:
            s = self.icons[name] = s.convert_alpha()
        return s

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
