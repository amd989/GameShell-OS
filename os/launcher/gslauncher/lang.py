"""Translations, in the files of ClockworkOS 0.5: the English sentence, or a short name for it, and what to show."""
import configparser

ENGLISH = "00_English.ini"
FACES = {"日本語": 0, "한국어": 1, "简体中文": 2, "繁体中文": 3}        # which of Noto's faces writes this language


def _read(file):
    p = configparser.ConfigParser(interpolation=None, strict=False, delimiters=("=",), comment_prefixes=(";",))
    p.optionxform = str
    try:
        p.read_string(file.read_bytes().decode("utf-8-sig"))
        return {k: v.replace("%%", "%") for k, v in p["Langs"].items()}
    except (OSError, ValueError, KeyError, configparser.Error):
        return {}


def _shown(file_name):
    return file_name.rpartition(".")[0].partition("_")[2]


def languages(folder):
    """[(file, its name in that language)]"""
    return [(f.name, _shown(f.name)) for f in sorted(folder.glob("*_*.ini"))]


class Lang:
    def __init__(self, folder, name):
        self.file = name if name in [f for f, _ in languages(folder)] else ENGLISH
        self.texts = {**_read(folder / ENGLISH), **_read(folder / self.file)}
        self.face = FACES.get(_shown(self.file), 0)

    def tr(self, text):
        return self.texts.get(text, text)
