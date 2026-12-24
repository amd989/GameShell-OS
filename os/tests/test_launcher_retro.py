"""Retro Games: lists, favourites, deleting, pictures, and a card that is not ready."""
import time

import pygame
import pytest

from launcher_kit import A, B, DOWN, LEFT, RIGHT, SELECT, UP, X, Y, make, picture
from gsgames import play
from gsgames.play import Outcome
from gsgames.systems import entry
from gslauncher import card
from gslauncher.page import Entry, IconPage
from gslauncher.pages import games, retro


@pytest.fixture
def app(tmp_path, monkeypatch):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.card = lambda: ""
    a.played = []
    monkeypatch.setattr(play, "play", lambda e, g, home=None, data=None: a.played.append((e.name, g)) or Outcome(True, ""))
    a.folder = tmp_path / "data/games/MGBA"
    (a.folder / "Puzzle").mkdir(parents=True)
    for name in ("Alpha.gba", "beta.gb", "Gamma [b1].gbc", "ライト兄弟.gba", "readme.txt", "Puzzle/Tiles.gb"):
        (a.folder / name).write_bytes(b"x")
    return a


@pytest.fixture
def page(app):
    games.open(app, entry("MGBA"))
    return app.page


def names(p):
    return [r.label for r in p.rows]


def test_list(app, page):
    assert names(page) == ["Puzzle", "Alpha.gba", "beta.gb", "Gamma [b1].gbc", "ライト兄弟.gba"]
    app.press(DOWN, A)
    assert app.played == [("MGBA", app.folder / "Alpha.gba")] and page.at == 1
    app.press(UP, A)
    assert app.page.title == "Puzzle" and names(app.page) == ["Tiles.gb"]
    app.press(A)
    assert app.played[-1] == ("MGBA", app.folder / "Puzzle/Tiles.gb")


def test_place_is_kept_when_new_games_come(app, page):
    app.press(DOWN, DOWN)
    (app.folder / "Aardvark.gba").touch()
    pygame.image.save(pygame.Surface((40, 30)), str(app.folder / "beta.png"))       # and a picture for the chosen one
    app.press(X)
    assert page.row.label == "beta.gb" and "Aardvark.gba" in names(page)


# ---- favourites
def test_select_makes_a_favourite_and_y_takes_it_back(app, page):
    """It stays in the list too (clockworkpi/launcher issue 279), and what is said names the way to it (280)."""
    app.press(DOWN, SELECT)
    assert app.message == "Add to favourite list\nRight opens the list"
    app.wait(2.1)
    assert not app.message and page.row.label == "Alpha.gba" and page.favourite(page.row) and not page.favourite(page.rows[2])
    app.press(SELECT)                                                   # once more changes nothing
    app.wait(2.1)
    assert app.favourites.list("MGBA") == ["Alpha.gba"]
    app.press(RIGHT)
    assert app.page.title == "FavouriteGames" and names(app.page) == ["Alpha.gba"]
    app.press(A)
    assert app.played == [("MGBA", app.folder / "Alpha.gba")]
    app.press(Y)
    app.wait(1)
    assert names(app.page) == []
    app.press(LEFT)
    assert "Alpha.gba" in names(page) and not page.favourite(page.row)


def test_a_favourite_from_a_subfolder(app, page):
    app.press(A, SELECT)
    app.wait(2.1)
    assert names(app.page) == ["Tiles.gb"] and app.page.favourite(app.page.row)
    app.press(B, RIGHT, A)
    assert app.played == [("MGBA", app.folder / "Puzzle/Tiles.gb")]


def test_a_folder_cannot_be_a_favourite_or_deleted(app, page):
    app.press(SELECT, Y)
    assert app.page is page and names(page)[0] == "Puzzle" and not app.message


def test_a_favourite_that_is_gone_is_not_shown_and_not_forgotten(app, page):
    """A card that is read badly, or games on another card."""
    app.press(DOWN, SELECT)
    app.wait(1)
    (app.folder / "Alpha.gba").rename(app.folder / "x")
    app.press(RIGHT)
    assert names(app.page) == []
    app.press(B)
    (app.folder / "x").rename(app.folder / "Alpha.gba")
    app.press(RIGHT)
    assert names(app.page) == ["Alpha.gba"]


# ---- deleting
def test_delete_asks_and_moves_to_trash(app, page):
    (app.data / "saves/MGBA").mkdir(parents=True), (app.data / "saves/MGBA/Alpha.srm").touch()
    app.press(DOWN, Y)
    assert app.page.text == "ConfirmDeleteQ"
    app.press(B)
    assert (app.folder / "Alpha.gba").exists() and app.page is page
    app.press(Y, A)
    assert not (app.folder / "Alpha.gba").exists() and (app.folder / ".Trash/Alpha.gba").exists()
    assert app.page is page and page.row.label == "beta.gb" and (app.data / "saves/MGBA/Alpha.srm").exists()


def test_delete_on_a_card_that_can_only_be_read(app, page, monkeypatch):
    def no(*a): raise OSError(30, "Read-only file system")
    monkeypatch.setattr(games.scan, "trash", no)
    app.press(DOWN, Y, A)
    assert "could not be deleted" in app.message and app.page is page


# ---- beside a game
# ---- the folders of D.E.O.T. V2
def test_the_same_name_in_two_folders_is_two_games(app):
    gba = app.folder.parent / "GBA"
    gba.mkdir()
    (gba / "Alpha.gba").write_bytes(b"theirs"), (gba / "Zelo.gba").write_bytes(b"x")
    games.open(app, entry("MGBA"))
    page = app.page
    assert names(page)[:3] == ["GBA", "Puzzle", "Alpha.gba"]            # called as the folder
    app.press(A)
    assert app.page.title == "GBA" and names(app.page) == ["Alpha.gba", "Zelo.gba"]
    app.press(A)
    assert app.played[-1] == ("MGBA", gba / "Alpha.gba")
    app.press(SELECT)                                                   # a favourite of this one only
    app.wait(2.1)
    assert [app.page.favourite(r) for r in app.page.rows] == [True, False]
    app.press(B)
    assert not any(app.page.favourite(r) for r in app.page.rows)
    app.press(RIGHT, A)
    assert app.played[-1] == ("MGBA", gba / "Alpha.gba")
    app.press(Y)
    app.wait(1)
    app.press(LEFT, A, Y, A)
    assert not (gba / "Alpha.gba").exists() and (gba / ".Trash/Alpha.gba").exists() and (app.folder / "Alpha.gba").exists()


def test_alias_and_picture(app, page):
    (app.folder / "Alpha.alias").write_text("The First One")
    pygame.image.save(pygame.Surface((400, 300)), str(app.folder / "Alpha.png"))
    app.press(X, DOWN)
    assert "The First One" in names(page) and page.picture is None
    end = time.monotonic() + 5
    while page.picture is None and time.monotonic() < end:
        app.wait(0.1)
        time.sleep(0.01)
    assert page.picture.get_size() == (112, 84)
    app.press(DOWN)
    assert page.picture is None


def test_a_damaged_picture(app, page):
    (app.folder / "Alpha.png").write_bytes(b"not a picture")
    app.press(X, DOWN)
    for _ in range(20):
        app.wait(0.1)
        time.sleep(0.01)
    assert page.picture is None and app.page is page


# ---- big and broken
def test_three_thousand_games_open_fast(app):
    folder = app.data / "games/MAME"
    folder.mkdir()
    for i in range(3000):
        (folder / ("game number %04d with quite a long name.zip" % i)).touch()
    t = time.monotonic()
    games.open(app, entry("MAME"))
    app.draw()
    assert len(app.page.rows) == 3000 and time.monotonic() - t < 1.0        # what counts is measured on the GameShell


def test_games_part_not_ready(app):
    app.card = lambda: card.CHECKING
    games.open(app, entry("MGBA"))
    assert app.page.rows == [] and app.page.empty == card.CHECKING
    app.card = lambda: ""
    app.wait(1.1)
    assert len(app.page.rows) == 5


def test_what_the_card_says(tmp_path):
    note = tmp_path / "gs-card.txt"
    assert card.trouble(tmp_path, note, lambda p: False) == card.CHECKING
    note.write_text("the card is smaller than 8 GB: no room for games\n")
    assert card.trouble(tmp_path, note, lambda p: False) == "the card is smaller than 8 GB: no room for games"
    assert card.trouble(tmp_path, note, lambda p: True) == ""


def test_errors_on_the_card_are_said_once(app, tmp_path):
    app.card_note = tmp_path / "gs-card.txt"
    app.card_note.write_text("the games part has errors; check the card in a PC\n")
    retro.open(app)
    assert "errors" in app.message
    app.press(A, B)
    retro.open(app)
    assert not app.message


def test_empty_system_names_folder_and_endings(app):
    games.open(app, entry("LYNX"))
    assert "games/LYNX" in app.page.empty and "lnx" in app.page.empty


# ---- pictures
def test_pictures(app, page):
    retro.open(app)
    app.wait(1)
    picture("retro", app)
    app.press(B)
    picture("games", app)
    app.press(DOWN, DOWN, DOWN, DOWN)
    picture("games-japanese", app)
    app.press(Y)
    picture("delete", app)
    app.press(B, RIGHT)
    picture("favourites-empty", app)


def test_picture_of_favourites(app, page):
    app.press(DOWN, SELECT)
    picture("favourite-added", app)
    app.wait(2.1)
    app.press(DOWN, DOWN, SELECT)
    app.wait(2.1)
    app.press(UP)
    picture("games-favourites", app)


def test_picture_beside_a_game(app, page):
    s = pygame.Surface((200, 220))
    s.fill((200, 60, 60))
    (app.folder / "Gamma [b1].alias").write_text("A game with a rather long name that has to be cut")
    pygame.image.save(s, str(app.folder / "Gamma [b1].png"))
    app.press(X, DOWN, DOWN, DOWN)
    end = time.monotonic() + 5
    while page.picture is None and time.monotonic() < end:
        app.wait(0.1)
        time.sleep(0.01)
    picture("games-picture", app)


def test_picture_of_an_empty_system(app):
    games.open(app, entry("LYNX"))
    picture("games-empty", app)
