"""On a TV the menu is as wide as the screen with the GameShell's own pixels: 426x240, shown 3 times as big. The frame,
Home and the lists use the whole width; a page drawn for 320 stands in the middle."""
import struct

import pygame

from launcher_kit import A, DOWN, RIGHT, make, picture
from test_launcher_pages import home_page, rows
from gslauncher.app import Credits
from gslauncher.display import fit, picture_size, plane_request
from gslauncher.page import IconPage, ListPage


def test_the_picture_is_as_wide_as_the_screen_at_the_lcd_height():
    assert picture_size(320, 240) == (320, 240)         # the GameShell itself
    assert picture_size(1280, 720) == (426, 240)        # a TV: 1278x720 at three times
    assert picture_size(1920, 1080) == (426, 240)       # never wider than 16:9
    assert picture_size(1024, 768) == (341, 240)
    assert picture_size(640, 480) == (320, 240)


def test_the_wide_picture_fills_a_tv():
    assert fit(1280, 720, 426) == (1, 0, 3)


def test_the_display_engine_enlarges_the_wide_picture():
    plane, crtc, fb, flags, x, y, w, h, sx, sy, sh, sw = struct.unpack("4I2i6I", plane_request(37, 49, 7, 1, 0, 3, 426))
    assert (x, y, w, h) == (1, 0, 1278, 720)
    assert (sw, sh) == (426 << 16, 240 << 16)


class Screen:
    """A display that is 426 wide, without a screen."""
    width = 426

    def open(self):
        pass

    def close(self):
        pass

    def show(self, picture):
        self.shown = picture.get_size()


def test_the_canvas_takes_the_width_of_the_display(tmp_path):
    app = make(tmp_path, home_page())
    app.canvas.display = Screen()
    app.canvas.open()
    assert app.canvas.surface.get_size() == (426, 240)
    app.dirty = True
    app.run_once([], app.now)
    assert app.canvas.display.shown == (426, 240)


def test_the_lcd_keeps_its_three_icons():
    page = home_page()
    assert [page._x(i) - page._scroll(page.at) for i in range(3)] == [60, 160, 260]


def test_a_wide_home_shows_four_icons_with_the_choice_second():
    page = home_page()
    assert [page._x(i, 426) - page._scroll(page.at, 426) for i in range(4)] == [63, 163, 263, 363]
    page.at = 3                                         # near the end the row stops: the last icon at the right
    assert [page._x(i, 426) - page._scroll(3, 426) for i in range(1, 5)] == [63, 163, 263, 363]


def test_few_icons_stand_in_the_middle_of_a_wide_home():
    one = IconPage("", home_page().entries[:1])
    assert one._x(0, 426) - one._scroll(0, 426) == 213
    two = IconPage("", home_page().entries[:2])
    assert (two._x(0, 426) + two._x(1, 426)) / 2 - two._scroll(two.at, 426) == 213


def place(tmp_path, name):
    (tmp_path / name).mkdir()
    return tmp_path / name


def test_a_page_drawn_for_320_stands_in_the_middle(tmp_path):
    narrow, wide = make(place(tmp_path, "n"), Credits()), make(place(tmp_path, "w"), Credits(), width=426)
    for app in (narrow, wide):
        app.dirty = True
        app.run_once([], app.now)
    page = pygame.Rect(0, 25, 320, 195)
    left, right = wide.canvas.surface.subsurface(page.move(53, 0)), narrow.canvas.surface.subsurface(page)
    assert pygame.image.tobytes(left, "RGB") == pygame.image.tobytes(right, "RGB")
    white = wide.theme.color("White")
    assert {wide.canvas.surface.get_at((x, 120))[:3] for x in (0, 52, 373, 425)} == {white}


def test_the_background_goes_on_beside_such_a_page(tmp_path):
    skin = place(tmp_path, "skin")
    s = pygame.Surface((426, 240))
    s.fill((200, 0, 0)), s.fill((0, 200, 0), (213, 0, 213, 240))
    pygame.image.save(s, str(skin / "background.png"))
    app = make(place(tmp_path, "w"), Credits(), width=426, skin=skin)
    app.dirty = True
    app.run_once([], app.now)
    seen = [app.canvas.surface.get_at((x, 210))[:3] for x in (0, 52, 53, 372, 373, 425)]
    assert seen == [(200, 0, 0)] * 3 + [(0, 200, 0)] * 3


def test_wide_pictures(tmp_path):
    home = make(place(tmp_path, "h"), home_page(), width=426)
    picture("wide-home", home)
    listed = make(place(tmp_path, "l"), ListPage("Settings", rows(12)), width=426)
    listed.press(DOWN, DOWN)
    picture("wide-list", listed)
    home.say("Launching")
    picture("wide-message", home)
    picture("wide-credits", make(place(tmp_path, "c"), Credits(), width=426))


def test_the_farewell_stands_in_the_middle_of_a_tv(tmp_path):
    narrow, wide = make(place(tmp_path, "n"), home_page()), make(place(tmp_path, "w"), home_page(), width=426)
    for app in (narrow, wide):
        app.goodbye()
    whole = pygame.Rect(0, 0, 320, 240)
    middle, lcd = wide.canvas.surface.subsurface(whole.move(53, 0)), narrow.canvas.surface.subsurface(whole)
    assert pygame.image.tobytes(middle, "RGB") == pygame.image.tobytes(lcd, "RGB")
    paper = tuple(lcd.get_at((0, 0)))
    assert {tuple(wide.canvas.surface.get_at((x, y))) for x in (0, 52, 373, 425) for y in (0, 120, 239)} == {paper}
