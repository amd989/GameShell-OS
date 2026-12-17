"""Pages, lists, dialogs: what the buttons do, what happens when a page breaks, and how it all looks."""
import math
import string

import pytest

from launcher_kit import A, B, DOWN, LEFT, MENU, RIGHT, SELECT, START, UP, X, Y, make, picture
from gslauncher import dialogs
from gslauncher.page import Entry, IconPage, ListPage, Page, Row

MENU_ICONS = "Menu/GameShell/%s.png"


def home_page(names=("Settings", "Retro Games", "RetroArch", "Reload UI", "PowerOFF")):
    done = []
    page = IconPage("GameShell", [Entry(n, MENU_ICONS % n, lambda n=n: done.append(n)) for n in names])
    page.done = done
    return page


@pytest.fixture
def home(tmp_path):
    return make(tmp_path, home_page())


def rows(n):
    return [Row("Row %d" % i, raw=True) for i in range(n)]


@pytest.fixture
def listed(home):
    home.push(ListPage("Setting List", rows(20)))
    return home


# ---- icons
def test_choice_starts_on_the_second_icon_and_wraps(home):
    assert home.page.at == 1
    home.press(LEFT, LEFT)
    assert home.page.at == 4
    home.press(RIGHT)
    assert home.page.at == 0


def test_row_slides_100_pixels_along_a_sine(home):
    p = home.page
    home.run_once([RIGHT], 200.0)
    assert p.moving and p.progress == 0
    home.run_once([], 200.0 + 10 / 60)
    assert p.progress == pytest.approx(1 - math.cos(math.pi / 4))
    home.run_once([], 200.0 + 21 / 60)
    assert p.progress == 1 and not p.moving
    assert [p._scroll(i) for i in range(5)] == [0, 0, 100, 200, 200]        # to and from the ends only the ring moves


def test_a_button_during_a_slide_is_not_lost(home):
    home.run_once([RIGHT], 200.0)
    home.run_once([RIGHT], 200.1)
    assert home.page.at == 3


def test_one_and_two_icons_stand_in_the_middle():
    assert IconPage("", [Entry("a")])._x(0) == 160 and IconPage("", [Entry("a")]).at == 0
    two = IconPage("", [Entry("a"), Entry("b")])
    assert (two._x(0) + two._x(1)) / 2 == 160


def test_a_folder_without_entries_can_be_left(home):
    home.push(IconPage("Empty", []))
    home.press(A, LEFT, RIGHT, B)
    assert home.page is home.home


def test_a_and_start_open_b_and_menu_go_back(home):
    home.press(A, RIGHT, START)
    assert home.page.done == ["Retro Games", "RetroArch"]
    home.press(B, MENU)
    assert home.page is home.home


def test_keys_follow_the_layout(home):
    home.layout = "snes"
    home.press(B)                               # the same place as before, now called A
    assert home.page.done == ["Retro Games"]


# ---- lists
def test_list_scrolls_one_row_when_the_choice_would_leave(listed):
    p = listed.page
    listed.press(*[DOWN] * 5)
    assert (p.at, p.top) == (5, 0)
    listed.press(DOWN)
    assert (p.at, p.top) == (6, 1)              # 6.5 rows fit, the choice is never on the half one
    listed.press(*[UP] * 5)
    assert (p.at, p.top) == (1, 1)
    listed.press(UP, UP)
    assert (p.at, p.top) == (0, 0)              # no wrap


def test_one_press_is_one_row_however_fast(listed):
    """0.5 jumped when somebody tapped quickly. The owner did not like it."""
    for i in range(8):
        listed.run_once([DOWN], 200 + i * 0.05)
        assert listed.page.at == i + 1


def test_holding_gets_faster_little_by_little(listed):
    listed.page.set_rows(rows(200))
    listed.run_once([DOWN], 200)
    steps, at = [], listed.page.at
    for i in range(20):
        listed.run_once([DOWN + "*"], 200.3 + i * 0.15)
        steps.append(listed.page.at - at)
        at = listed.page.at
    assert steps == [1] * 4 + [2] * 4 + [3] * 4 + [4] * 4 + [5] * 4
    listed.run_once([DOWN], 204)                # let go and pressed again
    assert listed.page.at == at + 1


def test_holding_works_for_the_other_layout_and_other_pages(home):
    home.run_once([RIGHT + "*"], 200)
    assert home.page.at == 2
    home.layout = "snes"
    home.run_once([B + "*"], 201)
    assert home.page.done == []                 # holding A or B does nothing more: it would open and leave pages


def test_no_press_is_lost(listed):
    listed.run_once([DOWN] * 5, 200)
    assert listed.page.at == 5


def test_new_rows_keep_the_choice_on_its_row(listed):
    p = listed.page
    p.choose(7)
    p.set_rows(rows(3)[:1] + [Row("new")] + rows(20)[1:], same=lambda r: r.label == "Row 7")
    assert p.row.label == "Row 7"
    p.set_rows([])
    assert p.row is None
    listed.press(UP, DOWN, A)


# ---- a page that breaks
class Broken(Page):
    title = "Wi-Fi"

    def __init__(self, where):
        def bad(*_): raise RuntimeError("as planned")
        setattr(self, where, bad)


@pytest.mark.parametrize("where", ["enter", "draw", "tick", "key", "event", "leave"])
def test_a_page_that_breaks_is_left_with_a_sentence(home, where):
    home.push(ListPage("Setting List", rows(3)))
    home.push(Broken(where))
    home.helper.waiting = [{"event": "wifi"}]
    home.wait(0.1)
    if where in ("key", "leave"):
        home.press(B if where == "leave" else DOWN)
    assert home.page.title == "Setting List" and home.message == "Wi-Fi did not work."
    home.press(A)
    assert not home.message
    home.press(B)
    assert home.page is home.home


def test_home_that_breaks_ends_the_launcher(tmp_path):
    """Then systemd starts it again, and after three times the plain list."""
    with pytest.raises(RuntimeError):
        make(tmp_path, Broken("enter"))


# ---- asking the helper
def test_an_answer_belongs_to_the_page_that_asked(home):
    got, late = [], []
    home.helper.ask = lambda do, then, **a: late.append(then)
    home.push(ListPage("Setting List", rows(3)))
    home.do("brightness", got.append, to=3)
    late[-1]({"ok": True, "value": 3})
    assert got == [3]
    home.do("brightness", got.append)
    late[-1]({"ok": False, "error": "It is raining."})
    assert home.message == "It is raining." and got == [3]
    home.message = ""
    home.do("brightness", got.append)
    home.press(B)
    late[-1]({"ok": True, "value": 9})
    assert got == [3] and not home.message


def test_an_answer_that_breaks_its_page(home):
    home.push(ListPage("Setting List", rows(3)))
    home.do("brightness", lambda v: 1 / 0)
    assert home.page is home.home and "did not work" in home.message


# ---- messages and questions
def test_a_message_takes_one_press(home):
    home.say("Something")
    home.press(A)
    assert not home.message and not home.page.done


def test_a_short_message_goes_away_by_itself_and_takes_no_press(home):
    home.say("Add to favourite list", 0.6)
    home.run_once([A], home.now + 0.1)
    assert home.page.done == ["Retro Games"]
    home.say("Again", 0.6)
    home.wait(1)
    assert not home.message


def test_question_goes_back_one_level(home):
    said = []
    home.push(ListPage("Setting List", rows(3)))
    for key, answers in ((B, 0), (MENU, 0), (A, 1), (START, 2)):
        home.ask("Confirm Power OFF?", "Yes", lambda: said.append(1))
        home.press(key)
        assert home.page.title == "Setting List" and len(said) == answers


# ---- the keyboard
@pytest.fixture
def keyboard(home):
    home.keyboard("Enter wifi password", lambda t: setattr(home, "typed_text", t))
    home.typed_text = None
    return home


def test_keyboard_has_every_printable_character():
    there = set("".join("".join(rows) for rows in dialogs.KEYS)) - {dialogs.LEFT, dialogs.RIGHT}
    assert there == set(string.printable[:95])


def test_keyboard_types_moves_and_deletes(keyboard):
    k = keyboard.page
    keyboard.press(A, RIGHT, A, RIGHT, A)                       # starts on q
    assert k.text == "qwe"
    keyboard.press(B)
    assert k.text == "qw" and k.cursor == 2
    k._type(dialogs.LEFT), k._type("-")
    assert k.text == "q-w" and k.cursor == 2
    k.cursor = 0
    keyboard.press(B)                                           # 0.5 deleted the letter behind the cursor here
    assert k.text == "q-w"
    keyboard.press(Y)
    assert keyboard.typed_text == "q-w" and keyboard.page is keyboard.home


def test_keyboard_runs_on_to_the_next_row(keyboard):
    k = keyboard.page
    keyboard.press(LEFT)
    assert k.chosen == "0"
    keyboard.press(RIGHT, UP, UP)
    assert k.chosen == dialogs.LEFT


def test_keyboard_sections_go_there_and_back(keyboard):
    seen = []
    for _ in range(5):
        seen.append(keyboard.page.section)
        keyboard.press(X)
    assert seen == [0, 1, 2, 1, 0]
    keyboard.page.section = 0
    keyboard.press("l")
    assert keyboard.page.section == 0
    keyboard.press("h", "h", "h")
    assert keyboard.page.section == 2


def test_keyboard_menu_says_nothing(keyboard):
    keyboard.press(A, MENU)
    assert keyboard.typed_text is None and keyboard.page is keyboard.home


def test_keyboard_stops_at_64_letters(keyboard):
    for _ in range(80):
        keyboard.page._type("x")
    assert len(keyboard.page.text) == 64


# ---- the rest
def test_the_code(home):
    home.press(UP, UP, DOWN, DOWN, LEFT, LEFT, RIGHT, RIGHT, A, B)
    assert type(home.page).__name__ == "Credits"
    picture("credits", home)
    home.press(A)
    assert home.page is home.home


def test_title_bar_follows_the_helper(home):
    home.helper.waiting = [{"event": "status", "battery": None, "wifi": 10, "airplane": True}]
    home.wait(1)
    assert home.status.battery is None and home.status.wifi == 10 and home.status.volume == 60


def test_screen_is_drawn_only_when_something_changed(home):
    home.wait(1)
    assert not home.run_once([], home.now + 1) and home.run_once([RIGHT], home.now + 1)


# ---- pictures
def test_pictures_of_the_home_page(home):
    home.wait(1)
    picture("home", home)
    home.press(RIGHT)
    picture("home-retroarch", home)
    home.run_once([RIGHT], home.now + 1)
    home.run_once([], home.now + 10 / 60)
    picture("home-sliding", home)


def test_picture_of_letters_instead_of_an_icon(tmp_path):
    picture("home-letters", make(tmp_path, IconPage("GameShell", [Entry("Settings", MENU_ICONS % "Settings"), Entry("my game")])))


def test_pictures_of_lists(listed):
    listed.page.set_rows([Row("Wi-Fi"), Row("Screen dimming", "10 seconds"), Row("Balanced", active=True), Row("Low Battery", readonly=True)])
    picture("list", listed)
    listed.page.set_rows(rows(20))
    listed.press(*[DOWN] * 9)
    picture("list-scrolled", listed)
    listed.page.empty = "Please upload data over Wi-Fi"
    listed.page.set_rows([])
    picture("list-empty", listed)


def test_pictures_of_dialogs(listed):
    listed.say("Add to favourite list")
    picture("message", listed)
    listed.say("Nothing could be saved: the GAMES part of the card cannot be written. Start the GameShell again, it checks the card then.")
    picture("message-long", listed)
    listed.message = ""
    listed.ask("Confirm Power OFF?", "Yes", None)
    picture("question", listed)


def test_pictures_of_the_keyboard(keyboard):
    for c in "clockwork":
        keyboard.page._type(c)
    picture("keyboard", keyboard)
    keyboard.press(X, X)
    picture("keyboard-signs", keyboard)


def test_picture_of_the_volume(home):
    home.helper.waiting = [{"event": "volume", "value": 6}]
    home.wait(0.1)
    picture("volume", home)
    home.wait(2)
    assert home.loud is None


def test_picture_in_japanese(tmp_path):
    picture("home-japanese", make(tmp_path, home_page(), "01_日本語.ini"))


def test_pictures_of_05s_home(tmp_path):
    """Stage 4b: Home with all of 0.5's entries, and the insides of Indie Games and Utils."""
    from conftest import SRC
    from gslauncher.main import Menu
    ours = SRC / "launcher/files/usr/share/gameshell/menu"
    app = make(tmp_path, Menu("GameShell", [ours, tmp_path / "home/apps/Menu"]))
    app.press(RIGHT)
    assert app.page.entries[app.page.at].name == "Indie Games"
    picture("home-indie-games", app)
    app.press(A)
    assert app.page.title == "Indie Games"
    picture("indie-games", app)
    app.press(B, RIGHT, RIGHT, RIGHT, RIGHT, RIGHT, RIGHT, RIGHT, RIGHT, RIGHT, A)       # Warehouse came after Indie Games
    assert app.page.title == "Utils"
    picture("utils", app)
