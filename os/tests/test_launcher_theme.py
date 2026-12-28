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


def test_a_colour_with_a_remark_behind_it(skin):
    """Kawaii's way of writing it, which 0.5 took."""
    t = Theme(skin("[Colors]\nHigh =         #ef8fcf\t\t          # Font color of free space\nFront = #ffd1f3 ; list\nLine = #ffb2eb1\n"), DEFAULT)
    assert t.color("High") == (0xEF, 0x8F, 0xCF) and t.color("Front") == (0xFF, 0xD1, 0xF3) and t.color("Line") == (169, 169, 169)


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


# ---- a background, as 0.5's skins could have
def backed(folder, size=(320, 240)):
    """Red at the left, green at the right, blue below."""
    s = pygame.Surface(size)
    s.fill((200, 0, 0)), s.fill((0, 200, 0), (size[0] // 2, 0, size[0], size[1])), s.fill((0, 0, 200), (0, size[1] * 3 // 4, size[0], size[1]))
    pygame.image.save(s, str(folder / "background.png"))
    return folder


def test_paper_without_a_background_is_the_skins_white(skin):
    c = Canvas(Theme(skin("[Colors]\nWhite=#102030"), DEFAULT), Lang(LANGS, ""))
    c.paper()
    assert {c.surface.get_at(p)[:3] for p in ((0, 0), (160, 120), (319, 239))} == {(0x10, 0x20, 0x30)}


@pytest.mark.parametrize("size", [(320, 240), (640, 480), (100, 300)])
@pytest.mark.parametrize("width", [320, 426])
def test_paper_is_the_background_from_the_pages_corner(skin, size, width):
    c = Canvas(Theme(backed(skin(""), size), DEFAULT), Lang(LANGS, ""), width=width)
    seen = lambda *at: "rgb"[max(range(3), key=lambda i: c.surface.get_at(at)[i])]
    with c.part(c.area):
        c.paper()
        assert (seen(2, 2), seen(width - 2, 2), seen(2, 170), seen(2, 190)) == ("r", "g", "r", "b")
        with c.part((width - 100, 0, 100, 195)):        # a part of the page shows its part of the picture
            c.paper()
            assert seen(0, 0) == "g"


def test_a_clear_background_lets_the_white_through(skin):
    folder = skin("[Colors]\nWhite=#102030")
    pygame.image.save(pygame.Surface((320, 240), pygame.SRCALPHA), str(folder / "background.png"))
    c = Canvas(Theme(folder, DEFAULT), Lang(LANGS, ""))
    c.paper()
    assert c.surface.get_at((9, 9))[:3] == (0x10, 0x20, 0x30)


def test_a_background_too_large_for_the_memory_is_none(skin):
    folder = skin("")
    pygame.image.save(pygame.Surface((3000, 2000)), str(folder / "background.png"))
    c = Canvas(Theme(folder, DEFAULT), Lang(LANGS, ""))
    c.paper()
    assert c.surface.get_at((9, 9))[:3] == (255, 255, 255)


def test_a_damaged_background_is_none(skin):
    folder = skin("")
    (folder / "background.png").write_bytes(b"no picture")
    c = Canvas(Theme(folder, DEFAULT), Lang(LANGS, ""))
    c.paper()
    assert c.surface.get_at((9, 9))[:3] == (255, 255, 255)


# ---- a skin's own words
def test_a_skins_words_are_for_english(skin):
    folder = skin("")
    (folder / "words.ini").write_text("[Langs]\nSettings=SETTINGS\n%s GB of %s GB used=100% GONE\n", encoding="utf-8")
    english, german = Canvas(Theme(folder, DEFAULT), Lang(LANGS, "")), Canvas(Theme(folder, DEFAULT), Lang(LANGS, "07_Deutsch.ini"))
    assert english.lang.tr("Settings") == "SETTINGS" and english.lang.tr("Nav") == "Nav" and german.lang.tr("Settings") == "Einstellungen"
    assert english.lang.tr("%s GB of %s GB used") % (1, 2)              # words that lack a place for a number would break the page
    english.use(Theme(None, DEFAULT), english.lang)
    assert english.lang.tr("Settings") == "Settings"


@pytest.mark.parametrize("bad", ["LOW, %s left of 100%", "%s LEFT %\\n", "LOW", "%s %s", "%d LEFT", "%(x)s"])
def test_words_that_cannot_be_filled_in_are_not_used(skin, bad):
    folder, sentence = skin(""), "The battery is low: %s left"
    (folder / "words.ini").write_text("[Langs]\n%s=%s\nSettings=100%%\n" % (sentence, bad), encoding="utf-8")
    lang = Canvas(Theme(folder, DEFAULT), Lang(LANGS, "")).lang
    assert lang.tr(sentence) % "5 %" == "The battery is low: 5 % left"


def test_damaged_words_are_none(skin):
    folder = skin("")
    (folder / "words.ini").write_bytes(b"\xff\xffSettings")
    assert Canvas(Theme(folder, DEFAULT), Lang(LANGS, "")).lang.tr("Settings") == "Settings"


# ---- colours that would not be seen
def test_a_colour_that_does_not_stand_out_gives_way(skin):
    classic, dark = Theme(None, DEFAULT), Theme(skin("[Colors]\nFront=#15463C\nLine=#15463C\nWhite=#0B1016\nText=#2A8C79"), DEFAULT)
    assert classic.seen("Front", "Line") == "Front" and classic.seen("Black", "White") == "Black" and not classic.dark
    assert dark.seen("Front", "Line") == "Text" and dark.seen("Black", "White", "Line") == "Line" and dark.dark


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
