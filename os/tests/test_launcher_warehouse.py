"""Stage 4b part 3: the Warehouse page, 0.5's (docs/os/classic-apps.md, section 3) with the design's fixes."""
import json
import threading
import time

import pytest

from conftest import SRC
from launcher_kit import A, B, DEFAULT as SKIN, X, Y, DOWN, make, picture
from gsgames import play
from gsgames.fetch import Failed
from gsgames.warehouse import DEFAULT, OURS, THEMES, Item, Store
from gslauncher import dialogs, menu
from gslauncher.downloads import Downloads
from gslauncher.page import Entry, IconPage
from gslauncher.pages import skins, warehouse

RAW = "https://raw.githubusercontent.com/clockworkpi/warehouse/master/"
JAM = Item("GameJam 19q4", RAW + "GameJam%2019q4/index.json", "dir")
ROBO = Item("Robo", RAW + "GameJam%2019q4//Robo/file/Robo.tar.gz", "launcher", RAW + "GameJam%2019q4//Robo/shots/Robo.png")
OMAMORI = Item("Omamori", RAW + "GameJam%2019q4//Omamori/file/Omamori.tar.gz", "launcher")
CAT = Item("Cat at home", RAW + "GameJam%2019q4/Cat%20at%20home/file/robot_finally02.tic", "tic80")


def until(app, true, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.run_once([], app.now + 0.1)
        if true():
            return
        time.sleep(0.01)
    raise AssertionError("it did not happen")


def listed(store, item, rows):
    f = store.cached(item.file)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"list": [{"title": r.title, "file": r.file, "type": r.type, "shots": r.shots, "author": r.author} for r in rows]}))


class Net:
    """A pretend GitHub: lists by address, everything else an archive. hold: downloads wait for it."""
    def __init__(self):
        self.lists, self.hold, self.fail, self.heads, self.crash = {}, None, "", {}, None

    def get(self, url, to, progress, stop):
        if self.hold:
            self.hold.wait(5)
        if self.fail:
            raise Failed(self.fail)
        if self.crash:
            raise self.crash
        progress(50, 100)
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_text(json.dumps({"list": self.lists[url]})) if url in self.lists else to.write_bytes(b"archive")
        return {"etag": "1", "size": 7}

    def head(self, url):
        return self.heads.get(url, {"etag": "1", "size": 7})


@pytest.fixture
def app(tmp_path, monkeypatch):
    a = make(tmp_path, IconPage("GameShell", [Entry("a"), Entry("b")]))
    a.net, a.store = Net(), Store(a.data, a.user, tmp_path / "known.json")
    (tmp_path / "known.json").write_text(json.dumps({"Omamori": "It stops at once: it needs a newer LOVE."}))
    a.downloads = Downloads(get=a.net.get)
    installed = []
    monkeypatch.setattr(a.store, "install", lambda item, archive, headers: installed.append(item.title) or a.store.folder(item).mkdir(parents=True))
    a.installed = installed
    warehouse.open(a, store=a.store, get=a.net.get, head=a.net.head)
    return a


def labels(app):
    return [r.label for r in app.page.rows]


def test_home_has_warehouse_after_indie_games():
    names = [e.name for e in menu.read([SRC / "launcher/files/usr/share/gameshell/menu"])]
    assert names[names.index("Indie Games") + 1] == "Warehouse" and names[names.index("Warehouse") + 1] == "RetroArch"


def test_the_top_level_lists_houses_and_add(app):
    app.store.add_house("github.com/a/b")
    app.page.enter()
    assert labels(app) == [DEFAULT.title, OURS.title, "github.com/a/b", "Theme Manager", "Add new warehouse..."]
    assert app.page.hints == {"nav": "Nav", "y": "Update", "x": "Remove", "b": "Back", "a": "Select"}


def test_opening_an_uncached_house_loads_it(app):
    app.net.lists[DEFAULT.file] = [{"title": JAM.title, "file": JAM.file, "type": "dir"}]
    app.net.hold = threading.Event()
    app.press(A)
    assert isinstance(app.page, warehouse.Loading)
    picture("warehouse-loading", app)
    app.net.hold.set()
    until(app, lambda: isinstance(app.page, warehouse.Warehouse) and labels(app) == [JAM.title])
    assert app.page.hints == {"nav": "Nav", "b": "Back", "a": "Select"}


def test_a_list_that_cannot_be_fetched_says_so(app):
    app.net.fail = "The download did not work. Is Wi-Fi connected?"
    app.press(A)
    until(app, lambda: app.page.text == "Fetch house failed")
    app.press(B)
    assert isinstance(app.page, warehouse.Warehouse) and labels(app)[0] == DEFAULT.title


def test_a_list_that_fails_oddly_says_so(app):
    app.net.crash = RuntimeError("odd")
    app.press(A)
    until(app, lambda: app.page.text == "Fetch house failed")


def test_warehouse_needs_the_games_part(app):
    app.back()
    app.card = lambda: "the games part has errors; check the card in a PC"
    warehouse.open(app, store=app.store, get=app.net.get, head=app.net.head)
    assert "errors" in app.message and not isinstance(app.page, warehouse.Warehouse)


def test_a_broken_cached_list_says_so(app):
    app.store.cached(DEFAULT.file).parent.mkdir(parents=True)
    app.store.cached(DEFAULT.file).write_text("{")
    app.press(A)
    assert app.message == "Open house failed"


def games(app, rows=(ROBO, OMAMORI, CAT)):
    listed(app.store, DEFAULT, [JAM])
    listed(app.store, JAM, rows)
    app.press(A, A)
    return app.page


def test_a_game_row_is_grey_until_installed_and_shows_percent(app):
    games(app)
    assert [r.readonly for r in app.page.rows] == [True, True, True]
    assert app.page.hints == {"nav": "Nav", "y": "Preview", "x": "Remove", "b": "Back", "a": "Select"}
    app.net.hold = threading.Event()
    app.press(A)
    until(app, lambda: app.page.rows[0].value == "0%")
    picture("warehouse-games", app)
    app.net.hold.set()
    until(app, lambda: app.installed == ["Robo"] and not app.page.rows[0].readonly and app.page.rows[0].value == "")


def test_a_failed_game_download_is_said(app):
    games(app)
    app.net.fail = "The download did not work. Is Wi-Fi connected?"
    app.press(A)
    until(app, lambda: app.message == app.net.fail)
    assert app.page.rows[0].value == ""


def test_a_changing_level_starts_at_the_top(app):
    games(app)
    app.press(DOWN, DOWN)
    app.press(B)
    assert app.page.at == 0
    app.press(A)
    assert app.page.at == 0 and labels(app)[0] == "Robo"


def test_remove_asks_with_the_games_name(app, monkeypatch):
    games(app)
    app.store.folder(ROBO).mkdir(parents=True)
    removed = []
    monkeypatch.setattr(app.store, "remove", lambda item: removed.append(item.title))
    app.page.enter()
    app.press(X)
    assert isinstance(app.page, dialogs.Question) and app.page.text == "Remove Robo?"
    picture("warehouse-remove", app)
    app.press(A)
    assert removed == ["Robo"]


def test_the_built_in_warehouses_cannot_be_removed(app):
    app.press(X)
    assert isinstance(app.page, warehouse.Warehouse)
    app.press(DOWN, X)
    assert isinstance(app.page, warehouse.Warehouse) and labels(app)[:2] == [DEFAULT.title, OURS.title]


def test_update_at_the_top_forgets_the_lists(app):
    listed(app.store, DEFAULT, [JAM])
    app.press(Y)
    assert app.message == "Done" and app.store.read(DEFAULT) is None


def test_add_warehouse_opens_the_keyboard_prefilled(app):
    app.press(DOWN, DOWN, DOWN, A)
    assert isinstance(app.page, dialogs.Keyboard) and app.page.text == DEFAULT.title and app.page.title == "Enter warehouse addr"
    app.page.text = "github.com/a/b"
    app.press(Y)                                        # Done
    assert labels(app) == [DEFAULT.title, OURS.title, "github.com/a/b", "Theme Manager", "Add new warehouse..."]


def test_a_known_game_says_why_instead_of_starting(app, monkeypatch):
    games(app)
    app.store.folder(OMAMORI).mkdir(parents=True)
    app.page.enter()
    started = []
    monkeypatch.setattr(play, "run_love", lambda *a: started.append(a) or play.Outcome(True, ""))
    app.press(DOWN, A)
    assert app.message == "It stops at once: it needs a newer LOVE." and started == []


def test_an_installed_love_game_runs_through_love(app, monkeypatch):
    games(app)
    app.store.folder(ROBO).mkdir(parents=True)
    (app.store.folder(ROBO) / "Robo.love").write_bytes(b"love")
    app.page.enter()
    started = []
    monkeypatch.setattr(play, "run_love", lambda love, name: started.append((love.name, name)) or play.Outcome(True, ""))
    app.press(A)
    assert started == [("Robo.love", "Robo")]


def test_a_macs_leftover_love_file_is_not_the_game(app, monkeypatch):
    games(app)
    app.store.folder(ROBO).mkdir(parents=True)
    (app.store.folder(ROBO) / "._Robo.love").write_bytes(b"x")
    (app.store.folder(ROBO) / "Robo.love").write_bytes(b"love")
    app.page.enter()
    started = []
    monkeypatch.setattr(play, "run_love", lambda love, name: started.append(love.name) or play.Outcome(True, ""))
    app.press(A)
    assert started == ["Robo.love"]


def test_a_changed_game_offers_an_update(app):
    games(app)
    app.store.folder(ROBO).mkdir(parents=True)
    app.store._note(ROBO, {"etag": "1", "size": 7})
    app.net.heads[ROBO.file] = {"etag": "2", "size": 7}
    app.press(B, A)                                     # opened again: installed games are asked about
    until(app, lambda: app.page.rows[0].value == "New")
    app.press(A)
    assert isinstance(app.page, dialogs.Question) and app.page.text == "Update Robo?"


def test_preview_shows_the_games_picture(app, tmp_path):
    import pygame
    games(app)
    shot = app.store.cached(ROBO.shots)
    shot.parent.mkdir(parents=True)
    pygame.image.save(pygame.Surface((120, 90)), str(shot))
    app.press(Y)
    assert isinstance(app.page, warehouse.Preview) and app.page.title == "Preview"


def test_a_wide_warehouse(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("a"), Entry("b")]), width=426)
    warehouse.open(a, store=Store(a.data, a.user, tmp_path / "none.json"))
    picture("wide-warehouse", a)


def test_warehouse_top_picture(app):
    app.store.add_house("github.com/a/b")
    app.page.enter()
    picture("warehouse-top", app)


# ---- themes
RED = Item("Red", "https://codeload.github.com/a/red/tar.gz/0123abc", "theme", "https://x/red.png", author="stingray")
BLUE = Item("Blue", "https://codeload.github.com/a/blue/tar.gz/0123abc", "theme")


def themes(app, *here):
    """The list of themes, open; here: those already on the card, each with its own colour."""
    app.default_skin = SKIN
    listed(app.store, THEMES, [RED, BLUE])
    for item in here:
        wearable(app, item)
    app.press(DOWN, DOWN, A)
    assert labels(app) == ["Red", "Blue"]


def wearable(app, item):
    app.store.where(item).mkdir(parents=True)
    (app.store.where(item) / "config.ini").write_text("[Colors]\nFront = %s\n" % {"Red": "#ff0000", "Blue": "#0000ff"}[item.title])


def test_a_theme_is_downloaded_then_put_on(app, monkeypatch):
    themes(app)
    assert [r.readonly for r in app.page.rows] == [True, True] and app.page.hints == warehouse.GAME_HINTS
    monkeypatch.setattr(app.store, "install", lambda item, archive, headers: wearable(app, item))
    app.press(A)
    until(app, lambda: not app.page.rows[0].readonly)
    assert app.state.get("skin", "") == "" and not app.page.rows[0].active       # only when asked for
    app.press(A)
    assert app.theme.color("Front") == (255, 0, 0) and app.state.get("skin", "") == str(app.store.where(RED))
    assert [r.active for r in app.page.rows] == [True, False] and not app.message
    picture("warehouse-themes", app)
    app.back()
    skins.open(app)
    assert [r.label for r in app.page.rows if r.active] == ["Red"]


def test_a_themes_maker_is_named(app):
    themes(app)
    assert [r.value for r in app.page.rows] == ["by stingray", ""]
    app.net.hold = threading.Event()
    app.press(A)
    until(app, lambda: app.page.rows[0].value == "0%")
    app.net.hold.set()
    until(app, lambda: app.page.rows[0].value == "by stingray")


def test_a_theme_that_is_on_is_not_put_on_again(app, monkeypatch):
    themes(app, RED)
    app.press(A)
    monkeypatch.setattr(skins, "wear", lambda *a: 1 / 0)
    app.press(A)
    assert app.page.rows[0].active and not app.message


def test_a_theme_that_breaks_the_launcher_is_taken_back(app, monkeypatch):
    themes(app, RED)
    monkeypatch.setattr(app, "use", lambda **k: False)
    app.press(A)
    assert "cannot be used" in app.message and app.state.get("skin", "") == "" and not app.page.rows[0].active


def test_a_removed_theme_that_was_on_gives_the_default_back(app):
    themes(app, RED, BLUE)
    app.press(A, DOWN, X, A)
    assert not app.store.installed(BLUE) and app.theme.color("Front") == (255, 0, 0)        # another one: nothing changes
    app.page.choose(0)
    app.press(X)
    assert app.page.text == "Remove Red?"
    app.press(A)
    assert not app.store.installed(RED) and app.state.get("skin", "?") == "" and app.theme.color("Front") == (131, 199, 219)
    assert [r.readonly for r in app.page.rows] == [True, True]


def test_a_theme_on_its_way_says_so(app):
    themes(app)
    app.net.hold = threading.Event()
    app.press(A, A)
    assert app.message == "Getting the theme now"
    app.net.hold.set()


def test_update_forgets_the_list_of_themes_too(app):
    listed(app.store, THEMES, [RED])
    app.press(DOWN, DOWN, Y)
    assert app.message == "Done" and app.store.read(THEMES) is None


def test_the_row_of_themes_cannot_be_removed(app):
    app.press(DOWN, DOWN, X)
    assert isinstance(app.page, warehouse.Warehouse)


@pytest.mark.parametrize("depth", [32, 8])
def test_a_large_preview_is_made_to_fit(app, depth):
    import pygame
    themes(app)
    shot = app.store.cached(RED.shots)
    shot.parent.mkdir(parents=True)
    pygame.image.save(pygame.Surface((1725, 1761), 0, depth), str(shot))
    app.press(Y)
    assert app.page.picture.get_size() == (191, 195)
