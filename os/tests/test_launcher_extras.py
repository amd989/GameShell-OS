"""The page Extras: what D.E.O.T. V2 had on top, added and removed one by one."""
import shutil

import pytest

from launcher_kit import A, B, DOWN, RIGHT, UP, X, Y, make, picture
from gsgames import extras as table
from gslauncher import dialogs, main, menu
from gslauncher.page import Entry, IconPage
from gslauncher.pages import extras, retro, settings


@pytest.fixture
def app(tmp_path, monkeypatch):
    marks = tmp_path / "marks"
    marks.mkdir()
    monkeypatch.setattr(table, "MARKS", marks)
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.marks, a.size = marks, {"why": "", "bytes": 114_600_000, "room": True}
    a.helper.answers["extras"] = lambda: {"ok": True, "value": [{"id": x.id, "label": x.label, "note": x.note, "deot": x.deot, "added": (marks / x.id).exists()} for x in table.EXTRAS]}
    a.helper.answers["extra-size"] = lambda extra: {"ok": True, "value": a.size}
    return a


def asked(app, do):
    return [args for d, args in app.helper.asked if d == do]


def tell(app, **state):
    app.helper.waiting = [{"event": "update", **state}]
    app.wait(0.1)


def finish(app, why=""):
    tell(app, phase="installing", percent=40)
    tell(app, phase="done", percent=100, why=why, restart=False)


def rows(app):
    return [(r.label, r.value) for r in app.page.rows]


EVERYTHING = ("Add everything from D.E.O.T.", "")


def test_the_page(app):
    (app.marks / "id").touch()
    extras.open(app)
    assert rows(app) == [EVERYTHING, ("ScummVM", "Add"), ("Heretic, Hexen, Strife", "Added"), ("WonderSwan", "Add"), ("Virtual Boy (slow)", "Add"),
                         ("PlayStation (RetroArch)", "Add"), ("Nintendo DS", "Add, not tested"), ("LowRes NX", "Add"),
                         ("DevilutionX (Diablo)", "Add")]
    (app.marks / "drastic").touch()
    app.press(B)
    extras.open(app)
    assert rows(app)[6] == ("Nintendo DS", "Added, not tested")


def test_adding_asks_with_the_size_first(app):
    extras.open(app)
    app.press(DOWN, A)
    assert asked(app, "extra-size") == [{"extra": "scummvm"}]
    assert isinstance(app.page, dialogs.Question) and app.page.text == "Add ScummVM? Download: 115 MB"
    app.press(B)
    assert isinstance(app.page, extras.Extras) and not asked(app, "extra-add")
    app.press(A, A)
    assert asked(app, "extra-add") == [{"extra": "scummvm"}]


@pytest.mark.parametrize("size, says", [(900, "0.1"), (0, "0.1"), (451_000, "0.5"), (9_940_000, "9.9"), (9_960_000, "10"), (10_400_000, "10"), (114_600_000, "115")])
def test_megabytes(size, says):
    assert extras.megabytes(size) == says


def test_only_back_works_while_it_looks(app):
    app.helper.answers["extra-size"] = None
    waiting = []
    ask = app.helper.ask
    app.helper.ask = lambda do, then=None, **args: waiting.append(then) if do == "extra-size" else ask(do, then, **args)
    extras.open(app)
    app.press(DOWN, A)
    assert app.page.busy == "Looking for it..." and len(waiting) == 1
    app.press(A, DOWN, Y)
    assert len(waiting) == 1 and app.page.at == 1 and isinstance(app.page, extras.Extras)
    app.press(B)
    waiting[0]({"ok": True, "value": app.size})
    assert app.page is app.home                         # whoever left is not asked any more


def test_everything_at_once(app):
    (app.marks / "id").touch()
    extras.open(app)
    app.press(A)
    assert asked(app, "extra-size") == [{"extra": "all"}] and app.page.text == "Add everything? Download: 115 MB"
    app.press(A)
    assert asked(app, "extra-add") == [{"extra": "all"}]
    for x in table.EXTRAS:
        (app.marks / x.id).touch()
    finish(app)
    assert isinstance(app.page, extras.Extras) and not app.message
    assert EVERYTHING not in rows(app) and all(value.startswith("Added") for _, value in rows(app)) and len(rows(app)) == 8


def test_removing_says_that_games_stay(app):
    (app.marks / "scummvm").touch()
    extras.open(app)
    app.press(DOWN, Y)
    assert app.page.text == "Remove ScummVM? Your games and saves stay."
    app.press(B)
    assert not asked(app, "extra-remove")
    app.press(Y, A)
    assert asked(app, "extra-remove") == [{"extra": "scummvm"}]


def test_a_on_an_added_row_and_y_on_a_missing_one_do_nothing(app):
    (app.marks / "scummvm").touch()
    extras.open(app)
    app.press(Y, DOWN, A, X, DOWN, Y)
    assert isinstance(app.page, extras.Extras) and not asked(app, "extra-size") and not asked(app, "extra-remove")


@pytest.mark.parametrize("size, says", [({"why": "", "bytes": 5, "room": False}, "not enough room"), ({"why": "offline", "bytes": 0, "room": True}, "Wi-Fi"),
                                        ({"why": "list", "bytes": 0, "room": True}, "Could not check"), ({"why": "new", "bytes": 0, "room": True}, "Could not check")])
def test_no_room_and_no_wifi_ask_nothing(app, size, says):
    app.size = size
    extras.open(app)
    app.press(DOWN, A)
    assert isinstance(app.page, extras.Extras) and says in app.tr(app.message) and not asked(app, "extra-add")


def test_too_little_battery(app):
    app.helper.answers["extra-add"] = {"ok": False, "error": "The battery is too low for this. Please connect the charger."}
    extras.open(app)
    app.press(DOWN, A, A)
    assert "charger" in app.message and isinstance(app.page, extras.Extras)


def test_what_went_wrong_is_said(app):
    extras.open(app)
    app.press(DOWN, A, A)
    finish(app, why="half")
    assert "not finish" in app.tr(app.message) and isinstance(app.page, extras.Extras) and app.page.at == 1


def test_the_choice_stays_on_its_row(app):
    """The row above goes when the last one was added."""
    for x in table.EXTRAS:
        if x.deot and x.id != "lowres-nx":
            (app.marks / x.id).touch()
    extras.open(app)
    app.press(*[DOWN] * 7)
    assert app.page.row.label == "LowRes NX"
    app.press(A, A)
    (app.marks / "lowres-nx").touch()
    finish(app)
    assert app.page.row.label == "LowRes NX" and app.page.at == 6


def test_the_folder_is_made_once_added(app):
    games = app.data / "games"
    extras.open(app)
    assert not list(games.iterdir())
    app.press(DOWN, DOWN, DOWN, A, A)
    (app.marks / "wswan").touch()
    finish(app)
    assert [f.name for f in games.iterdir()] == ["WSWAN"]


def test_no_folder_without_the_card(app):
    """/data is an empty place on the system's part then: a folder there would be hidden by the card later."""
    (app.marks / "wswan").touch()
    app.card = lambda: "There is no games part on this card."
    extras.open(app)
    assert not (app.data / "games/WSWAN").exists() and len(rows(app)) == 9


def test_a_card_that_can_only_be_read(app, monkeypatch):
    (app.marks / "wswan").touch()

    def readonly(*a, **k):
        raise OSError(30, "Read-only file system")
    monkeypatch.setattr(extras.Path, "mkdir", readonly)
    extras.open(app)
    assert len(rows(app)) == 9 and not app.message


def test_the_new_entry_is_there_without_a_restart(app, tmp_path):
    ours = tmp_path / "menu"
    ours.mkdir()
    for name in ("10_Settings", "20_Retro Games", "60_Music"):
        (ours / (name + ".page")).write_text(name[3:].lower())
    home = main.Menu("GameShell", [ours])
    home.app = app
    app.pages[0] = home
    names = lambda page: [e.name for e in page.entries]
    app.press(RIGHT)
    assert home.entries[home.at].name == "Music"
    extras.open(app)
    (app.marks / "lowres-nx").touch(), (app.marks / "wswan").touch()
    (ours / "52_LowResNX").mkdir()
    (ours / "52_LowResNX/action.config").write_text("ROM=/home/cpi/games/LowResNX\nEXT=nx\nLAUNCHER=/usr/games/lowres-nx\n")
    finish(app)
    assert names(home) == ["Settings", "Retro Games", "LowResNX", "Music"] and home.entries[home.at].name == "Music"
    app.press(B)
    retro.open(app)
    assert names(app.page)[-1] == "Wswan"
    app.press(B)
    home.at = 2                                         # on the one that goes
    extras.open(app)
    shutil.rmtree(ours / "52_LowResNX"), (app.marks / "wswan").unlink()
    finish(app)
    assert names(home) == ["Settings", "Retro Games", "Music"] and home.at == 2
    app.press(B, A)                                     # and it can be used


def test_pictures(app):
    (app.marks / "id").touch()
    extras.open(app)
    picture("extras", app)
    app.press(DOWN, A)
    picture("extras-question", app)
