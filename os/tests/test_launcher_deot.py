"""D.E.O.T.'s look: its two themes, dark and light, and what has to be readable on a dark one."""
import pygame
import pytest

from launcher_kit import A, DEFAULT, DOWN, LANGS, SHARE, make, picture
from gslauncher import dialogs, menu
from gslauncher.lang import Lang, read
from gslauncher.page import Entry, IconPage, ListPage, Row
from gslauncher.pages import about, airplane, fetch, music, settings, skins, storage
from gslauncher.theme import COLORS, Theme

LOOKS = ("deot", "deot-light")
HOME = "Menu/GameShell/"


def app_in(tmp_path, look, names=("Settings", "Retro Games", "RetroArch"), **how):
    a = make(tmp_path, IconPage("GameShell", [Entry(n, HOME + n + ".png") for n in names]), skin=SHARE / "skins" / look, **how)
    a.default_skin = DEFAULT
    return a


def far(one, other):
    return sum(abs(a - b) for a, b in zip(one[:3], other[:3]))


def shown(app):
    app.dirty = True
    app.run_once([], app.now)
    return app.canvas.surface


@pytest.mark.parametrize("look", LOOKS)
def test_a_look_is_whole(look):
    """Every picture of ours that the menu shows has one in this look, of the same kind."""
    folder = SHARE / "skins" / look
    ours = {p.relative_to(DEFAULT).as_posix() for p in DEFAULT.rglob("*.png")} - {"wallpaper/loading.png"}        # the kernel's
    assert not [n for n in ours if not (folder / n).exists()]
    for n in ours:
        size = lambda f: pygame.image.load(str(f / n)).get_size()
        assert size(folder) == size(DEFAULT), n
    theme = Theme(folder, DEFAULT)
    assert theme.icon("background.png").get_size() == (320, 240) and theme.dark == (look == "deot") and not theme.trouble
    assert set(theme.ini["Colors"]) == set(COLORS) and (folder / "truetype/Play-Bold.ttf").exists()
    assert not [p for p in folder.rglob("*") if "eurostile" in p.name.lower()]      # it may not be given away


@pytest.mark.parametrize("look", LOOKS)
def test_its_words_are_for_things_the_menu_says(look):
    words, english = read(SHARE / "skins" / look / "words.ini"), Lang(LANGS, "").texts
    home = {e.name for e in menu.read([SHARE / "menu"], "")}
    assert words["Retro Games"] == "PLAY" and words["TinyCloud"] == "CONNECT" and words["Utils"] == "TOOLS"
    assert not [w for w in words if w not in english and w not in home and w not in ("LowResNX", "Warehouse")]


@pytest.mark.parametrize("look", LOOKS)
def test_the_used_part_of_the_card_can_be_told_from_the_rest(tmp_path, look):
    app = app_in(tmp_path, look)
    storage.open(app)
    app.page.parts = [("Games", 100, 50)]
    s = shown(app)
    y = 25 + 14 + 46 + 8
    assert far(s.get_at((150, y)), s.get_at((290, y))) > 60 and far(s.get_at((290, y)), app.theme.color("White")) > 40


@pytest.mark.parametrize("look", LOOKS)
def test_the_download_can_be_seen_moving(tmp_path, look):
    app = app_in(tmp_path, look)
    page = fetch.Fetch.__new__(fetch.Fetch)
    page.app, page.thread, page.done, page.total = app, True, 50, 100
    with app.canvas.part(app.canvas.area):
        page.draw(app.canvas)
        assert far(app.canvas.surface.get_at((30, 107)), app.canvas.surface.get_at((290, 107))) > 60


@pytest.mark.parametrize("look", LOOKS)
def test_the_volume_bars_are_seen(tmp_path, look):
    app = app_in(tmp_path, look, ("Settings",))
    app.show_volume(5)
    assert far(shown(app).get_at((85, 25 + 100)), app.theme.color("White")) > 120


@pytest.mark.parametrize("look", LOOKS)
def test_the_music_display_is_seen(look):
    theme = Theme(SHARE / "skins" / look, DEFAULT)
    assert far(theme.color(music.ink(theme)), theme.color("Black")) > 250


def test_the_classic_look_keeps_its_colours():
    t = Theme(None, DEFAULT)
    assert music.ink(t) == "White" and t.seen("Front", "Line") == "Front" and t.seen("Front", "White", least=100) == "Front"
    assert t.seen("Black", "White", "Line", 100) == "Black" and t.seen("Black", "TitleBg", least=100) == "Black"


@pytest.mark.parametrize("look", LOOKS)
def test_choosing_it_and_going_back(tmp_path, look):
    app = make(tmp_path, IconPage("GameShell", [Entry("Retro Games", HOME + "Retro Games.png"), Entry("Utils", HOME + "Utils.png")]))
    app.default_skin = DEFAULT
    before = pygame.image.tobytes(shown(app), "RGB")
    (app.data / "skins/Mine").mkdir(parents=True)
    skins.open(app)
    assert [r.label for r in app.page.rows] == ["Default", "D.E.O.T.", "D.E.O.T. Light", "Mine"]
    app.press(*[DOWN] * (1 + LOOKS.index(look)), A)
    chosen = SHARE / "skins" / look
    assert app.state.get("skin", "") == str(chosen) and app.page.rows[1 + LOOKS.index(look)].active
    assert app.tr("Retro Games") == "PLAY" and app.theme.color("White") != (255, 255, 255)
    assert skins.place(app.user, app.data, str(chosen)) == chosen           # it is on the system: no copy is made
    app.back()
    green = pygame.image.tobytes(shown(app), "RGB")
    skins.open(app)
    app.press(*["up"] * 3, A)
    assert app.tr("Retro Games") == "Retro Games" and app.theme.color("White") == (255, 255, 255)
    app.back()
    assert pygame.image.tobytes(shown(app), "RGB") == before != green       # the icons too


def test_a_large_icon_belongs_to_its_theme(tmp_path):
    """Seen in the review: one that had to be made smaller stayed when the theme was changed."""
    big = tmp_path / "skin/Menu/GameShell"
    big.mkdir(parents=True)
    pygame.image.save(pygame.Surface((120, 120)), str(big / "Settings.png"))
    app = make(tmp_path, IconPage("GameShell", [Entry("Settings", HOME + "Settings.png")]))
    before = pygame.image.tobytes(shown(app), "RGB")
    app.use(theme=Theme(tmp_path / "skin", DEFAULT))
    assert pygame.image.tobytes(shown(app), "RGB") != before
    app.use(theme=Theme(None, DEFAULT))
    assert pygame.image.tobytes(shown(app), "RGB") == before


def test_a_theme_with_black_and_white_the_other_way_round(tmp_path):
    (tmp_path / "skin").mkdir()
    (tmp_path / "skin/config.ini").write_text("[Colors]\nWhite=#000000\nBlack=#ffffff\nText=#ffffff\n")
    app = make(tmp_path, IconPage("GameShell", [Entry("Settings")]), skin=tmp_path / "skin")
    assert music.ink(app.theme) == "White"
    airplane.open(app)
    app.page.on = True
    s = shown(app).subsurface((150, 60, 140, 60))
    assert min(sum(s.get_at((x, y))[:3]) for x in range(140) for y in range(60)) < 300         # there is something to read


@pytest.mark.parametrize("look", LOOKS)
def test_pictures(tmp_path, look):
    app = app_in(tmp_path, look)
    picture(look + "-home", app)
    settings.open(app)
    picture(look + "-settings", app)
    app.say("Launching")
    picture(look + "-message", app)
    app.message = ""
    about.open(app)
    app.page.rows = [("Launcher", "0.8.0")]
    picture(look + "-about", app)
    app.back()
    app.push(dialogs.Keyboard("Enter wifi password", lambda t: None))
    app.press(A, DOWN, A)
    picture(look + "-keyboard", app)
    (tmp_path / "wide").mkdir()
    picture(look + "-wide", app_in(tmp_path / "wide", look, ("DevilutionX", "PICO-8", "Sleep", "Warehouse", "TinyCloud"), width=426))
