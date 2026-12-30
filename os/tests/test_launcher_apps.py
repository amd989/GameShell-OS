"""Stage 4b: Home's programs in the launcher: started, or what is missing said, or their data offered for download."""
import hashlib
import time

import pytest

from conftest import SRC
from launcher_kit import A, B, make, picture
from test_fetch import ZIP, Server
from gsgames import apps, play
from gsgames.apps import App
from gsgames.fetch import Fetch
from gslauncher import card, main
from gslauncher.pages import fetch as page


@pytest.fixture
def served():
    s = Server(ZIP, slow=0.002)
    yield s
    s.close()


@pytest.fixture
def world(tmp_path, monkeypatch, served):
    data = tmp_path / "data"
    (data / "games").mkdir(parents=True)
    ours = tmp_path / "menu"
    ours.mkdir()
    (ours / "31_Cave Story.app").write_text("cavestory\n")
    row = App("cavestory", "Cave Story", ("nxengine-evo",), needs=("data/Arms.pbm",), folder="nxengine/cavestory",
              copy="games/nxengine/cavestory", fetch=Fetch(served.url, hashlib.sha256(ZIP).hexdigest(), len(ZIP),
                                                         "games/nxengine/cavestory", 1, "cavestory.org"))
    monkeypatch.setitem(apps.APPS, "cavestory", row)
    monkeypatch.setattr(main, "DATA", data)
    started = []
    monkeypatch.setattr(play, "run_app", lambda r, d=None, h=None: started.append(r.id) or play.Outcome(True, ""))
    app = make(tmp_path, main.Menu("GameShell", [ours, tmp_path / "users"]))
    app.started, app.data = started, data
    app.card = lambda: ""                               # the games part is there; a real card's mount is not
    return app


def settle(app, true, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.run_once([], app.now + 0.1)
        if true():
            return
        time.sleep(0.02)
    raise AssertionError("it did not happen")


def test_the_page_asks_then_downloads_then_starts(world):
    world.press(A)
    assert isinstance(world.page, page.Fetch)
    assert world.page.question == "Cave Story's game files are not here. Download them from cavestory.org (about 1 MB)?"
    picture("fetch-question", world)
    world.press(A)
    settle(world, lambda: world.started == ["cavestory"])
    assert (world.data / "games/nxengine/cavestory/data/Arms.pbm").is_file()
    assert not isinstance(world.page, page.Fetch)


def test_b_stops_the_download_and_nothing_stays(world, monkeypatch):
    world.press(A, A, wait=0.01)
    world.press(B, wait=0.01)
    settle(world, lambda: not isinstance(world.page, page.Fetch))
    assert world.started == [] and not (world.data / "games/nxengine").exists()


def test_without_wifi_the_page_says_what_to_copy(world):
    world.status.wifi = 0
    world.press(A)
    assert world.page.question == apps.missing(apps.APPS["cavestory"], world.data)
    assert world.page.hints.get("a") is None


def test_files_already_there_start_at_once(world):
    (world.data / "games/nxengine/cavestory/data").mkdir(parents=True)
    (world.data / "games/nxengine/cavestory/data/Arms.pbm").write_text("")
    world.press(A)
    assert world.started == ["cavestory"]


def test_a_row_without_download_says_what_to_copy(world, monkeypatch):
    monkeypatch.setitem(apps.APPS, "cavestory", App("cavestory", "Bean", ("bean",), needs=("bean",), folder="Bean", copy="apps/Menu/60_Utils/02_Bean"))
    world.press(A)
    assert world.message == apps.missing(apps.APPS["cavestory"], world.data) and world.started == []


def test_a_games_part_not_ready_is_said_before_anything(world):
    # /data is always there on the card, as an empty mount point: is_dir() said yes, and Cave Story offered a download
    world.card = lambda: card.CHECKING
    world.press(A)
    assert world.message == card.CHECKING and world.started == [] and not isinstance(world.page, page.Fetch)


def test_a_program_that_does_not_use_the_games_part_starts_anyway(world, monkeypatch):
    monkeypatch.setitem(apps.APPS, "cavestory", App("cavestory", "Hurrican", ("hurrican",), home="{home}/.local/share/hurrican"))
    world.card = lambda: card.CHECKING
    world.press(A)
    assert world.started == ["cavestory"]


def test_which_rows_use_the_games_part():
    uses = {i for i, r in apps.APPS.items() if apps.uses_games(r)}
    assert uses == {"cavestory", "pico8", "tic80", "planet-busters", "opentyrian", "no909", "floppybird", "nyancat",
                    "2048", "gsplauncher", "devilutionx"}


def seen_while_starting(app, monkeypatch):
    """What stands on the screen when the launcher gives it away, and stays there until the program draws."""
    seen = []
    monkeypatch.setattr(app.canvas, "close", lambda: seen.append(app.message))
    app.press(A)
    return seen


def test_a_long_first_start_says_why(world, monkeypatch):
    monkeypatch.setitem(apps.APPS, "cavestory", App("cavestory", "DevilutionX", ("hurrican",)))
    monkeypatch.setattr(apps, "opening", lambda row, data: "Unpacking Diablo's files. This takes a few minutes, only once.")
    assert seen_while_starting(world, monkeypatch) == ["Unpacking Diablo's files. This takes a few minutes, only once."]
    assert world.started == ["cavestory"] and world.message == ""
    world.say("Unpacking Diablo's files. This takes a few minutes, only once.")
    picture("unpacking", world)


def test_every_other_start_says_launching(world, monkeypatch):
    monkeypatch.setitem(apps.APPS, "cavestory", App("cavestory", "Hurrican", ("hurrican",)))
    assert seen_while_starting(world, monkeypatch) == ["Launching"]


# ---- Add games here
@pytest.fixture
def lacking(tmp_path, monkeypatch):
    data = tmp_path / "data"
    (data / "games").mkdir(parents=True)
    ours = tmp_path / "menu"
    ours.mkdir()
    (ours / "50_PICO-8.app").write_text("pico8\n")
    (ours / "60_Planet-Busters.app").write_text("planet-busters\n")
    monkeypatch.setattr(main, "DATA", data)
    app = make(tmp_path, main.Menu("GameShell", [ours, tmp_path / "users"]))
    app.card = lambda: ""
    return app


def test_pico8_without_its_files_says_where_to_drop_them(lacking):
    lacking.helper.answers["tinycloud"] = {"ok": True, "value": {"on": True, "address": "10.0.0.2", "key": "k", "usb": "", "name": ""}}
    lacking.press("left", A)                            # Home starts on its second entry
    assert lacking.message == "PICO-8 is not here yet. Drop pico-8_..._raspi.zip into \\\\10.0.0.2\\games\\Add games here"


def test_without_tinycloud_it_says_how(lacking):
    lacking.helper.answers["tinycloud"] = {"ok": False, "error": "no helper"}
    lacking.press("left", A)
    assert lacking.message.startswith("PICO-8 is not here yet. Turn on TinyCloud")


def test_an_entry_without_a_drop_keeps_its_copy_sentence(lacking):
    lacking.press(A)
    assert lacking.message == apps.COPY % (apps.APPS["planet-busters"].copy, "Planet-Busters")


def test_news_of_gs_add_is_shown_once(lacking, tmp_path):
    lacking.news = tmp_path / "news"
    lacking.news.write_text("PICO-8 0.2.7 added\n2 games added to MGBA\n")
    lacking.wait(0.1)
    assert lacking.message == "PICO-8 0.2.7 added, 2 games added to MGBA" and not lacking.news.exists()
    lacking.wait(5)
    assert lacking.message == ""
