"""Skins, fonts, languages and the 320x240 picture. Everything here must survive files that other people made."""
import pygame
import pytest

from conftest import SRC
from gslauncher.canvas import Canvas
from gslauncher.lang import Lang, languages
from gslauncher.theme import Theme, skins

SHARE = SRC / "launcher/files/usr/share/gameshell"
DEFAULT, LANGS = SHARE / "skins/default", SHARE / "langs"
SYS = "sys.py/gameshell/icons/sys.png"


@pytest.fixture
def skin(tmp_path):
    def make(ini):
        (tmp_path / "skin").mkdir()
        (tmp_path / "skin/config.ini").write_bytes(ini if isinstance(ini, bytes) else ini.encode())
        return tmp_path / "skin"
    return make


def test_colours_of_the_classic_skin():
    t = Theme(None, DEFAULT)
    assert t.color("Front") == (131, 199, 219) and t.color("High") == (51, 166, 255) and t.color("TitleBg") == (228, 228, 228)
    assert not t.trouble


def test_a_skin_replaces_only_what_it_has(skin):
    """D.E.O.T.'s way of writing it, with spaces and tabs."""
    t = Theme(skin("[Colors]\nHigh \t\t= #33A6FF \nFront \t\t= #15463C\nBlack \t\t= #000000"), DEFAULT)
    assert t.color("Front") == (0x15, 0x46, 0x3C) and t.color("Line") == (169, 169, 169)
    assert t.icon(SYS).get_size() == (18, 36)


@pytest.mark.parametrize("ini", ["", "garbage", "[Colors]\nFront=#zz\n", "[Colors]\nFront=\n", "[Colors]\nFront=%(x)s\n", b"\xff\xfe\x00"])
def test_a_damaged_skin_is_the_default(skin, ini):
    assert Theme(skin(ini), DEFAULT).color("Front") == (131, 199, 219)


def test_a_picture_that_cannot_be_read_comes_from_the_default(skin):
    folder = skin("")
    (folder / SYS).parent.mkdir(parents=True)
    (folder / SYS).write_bytes(b"not a picture")
    assert Theme(folder, DEFAULT).icon(SYS).get_size() == (18, 36)


def test_a_picture_that_nobody_has_is_none():
    assert Theme(None, DEFAULT).icon("Menu/GameShell/No such.png") is None


def test_a_font_that_cannot_be_read_comes_from_the_default(skin):
    folder = skin("[Font_Paths]\nvarela = Broken\n")
    (folder / "truetype").mkdir()
    (folder / "truetype/Broken.ttf").write_bytes(b"not a font")
    assert Theme(folder, DEFAULT).font("varela", 15).width("Settings") == Theme(None, DEFAULT).font("varela", 15).width("Settings")


def test_skin_folder_that_is_gone(tmp_path):
    t = Theme(tmp_path / "nowhere", DEFAULT)
    assert t.trouble and t.color("Front") == (131, 199, 219)


def test_list_of_skins(tmp_path):
    (tmp_path / "a/Blue").mkdir(parents=True), (tmp_path / "b/Red").mkdir(parents=True), (tmp_path / "a/.hidden").mkdir(), (tmp_path / "a/x.txt").touch()
    assert skins([tmp_path / "a", tmp_path / "none", tmp_path / "b"]) == [("Default", None), ("Blue", tmp_path / "a/Blue"), ("Red", tmp_path / "b/Red")]


# ---- languages
def test_translation():
    assert Lang(LANGS, "07_Deutsch.ini").tr("Settings") == "Einstellungen"


def test_untranslated_text_stays_english():
    assert Lang(LANGS, "07_Deutsch.ini").tr("No such sentence") == "No such sentence"


def test_percent_signs():
    assert Lang(LANGS, "00_English.ini").tr("BATOver5Pct") == "Battery must over 5%"


@pytest.mark.parametrize("name", ["", "99_None.ini", "../../etc/passwd", "\0"])
def test_unknown_language_is_english(name):
    l = Lang(LANGS, name)
    assert l.tr("Nav") == "Nav" and l.file == "00_English.ini"


def test_a_damaged_language_file_is_english(tmp_path):
    (tmp_path / "00_English.ini").write_text("[Langs]\nNav=Nav\nDel=Delete\n")
    (tmp_path / "01_Bad.ini").write_bytes(b"\xff\xff no section")
    assert Lang(tmp_path, "01_Bad.ini").tr("Del") == "Delete"


def test_ten_languages_in_the_order_of_0_5():
    assert [shown for _, shown in languages(LANGS)] == ["English", "日本語", "한국어", "简体中文", "繁体中文", "Spanish", "French", "Deutsch", "Bulgarian", "Russian"]


@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_every_translation_can_be_drawn(file, shown):
    c = Canvas(Theme(None, DEFAULT), Lang(LANGS, file))
    for text in list(c.lang.texts.values()) + [shown]:
        assert "?" not in c.drawable(text, "varela", 15).replace("?", "", text.count("?")), text


# ---- the picture
@pytest.fixture
def canvas():
    return Canvas(Theme(None, DEFAULT), Lang(LANGS, "00_English.ini"))


@pytest.mark.parametrize("text", ["ライト兄弟", "Café [b1] 100%", "\x00\n\t", "x" * 5000, "🎮", "", "\udcff.gba"])
def test_any_name_can_be_drawn_within_its_width(canvas, text):
    assert canvas.text((0, 0), text, "varela", 15, "Text", width=200).width <= 200


def test_a_name_that_is_too_long_ends_with_dots(canvas):
    assert canvas.fit("x" * 100, "varela", 15, 100).endswith("..") and canvas.fit("short", "varela", 15, 100) == "short"


def test_text_is_where_it_should_be(canvas):
    canvas.surface.fill((255, 255, 255))
    canvas.text((310, 100), "12:14", "varela", 12, "Text", align="right")
    box = canvas.ink((0, 0, 320, 240), (255, 255, 255))
    assert 305 <= box.right <= 310 and 100 <= box.top and box.bottom <= 118


@pytest.mark.parametrize("text", ["mame2003-plus", "snes9x2005-plus", "a much longer name in bold letters", "Home"])
def test_bold_text_is_whole(canvas, text):
    s = canvas.theme.font("varela", 13).render(text, (0, 0, 0), True)
    assert pygame.mask.from_surface(s, 20).get_bounding_rects() and max(r.right for r in pygame.mask.from_surface(s, 20).get_bounding_rects()) < s.get_width()


def test_rounded_box(canvas):
    canvas.surface.fill((255, 255, 255))
    canvas.box((10, 10, 100, 27), "Front", 4)
    assert canvas.surface.get_at((10, 10))[:3] != (131, 199, 219) and canvas.surface.get_at((50, 20))[:3] == (131, 199, 219)


def test_japanese_chinese_and_korean_have_their_own_letters():
    """The same sign looks different in these languages; Noto has a face for each."""
    looks = set()
    for f in ("01_日本語.ini", "02_한국어.ini", "03_简体中文.ini", "04_繁体中文.ini"):
        c = Canvas(Theme(None, DEFAULT), Lang(LANGS, f))
        c.surface.fill((255, 255, 255))
        c.text((0, 0), "骨直", "varela", 40, "Black")
        looks.add(bytes(c.surface.get_buffer()))
    assert len(looks) >= 3


@pytest.mark.parametrize("kind, size", [("varela", 15), ("veramono", 24), ("cjk", 15)])
def test_letters_are_drawn_whole(canvas, kind, size):
    """From the top of the X to the bottom of the g, inside the height that measure() promises."""
    heights = []
    for text in ("X", "Xg"):
        canvas.surface.fill((255, 255, 255))
        canvas.text((0, 50), text, kind, size, "Black")
        ink = canvas.ink((0, 0, 320, 240), (255, 255, 255))
        assert 50 <= ink.top and ink.bottom <= 51 + canvas.measure(text, kind, size)[1]
        heights.append(ink.height)
    assert heights[0] >= 0.65 * size and heights[1] >= 0.85 * size
