"""The ScummVM extra: new folders of games/SCUMMVM are added to ScummVM's own list, and each game gets the keypad's keys."""
import subprocess

import pytest

from gsgames import apps, extras, play as P, scummvm
from gslauncher import page
from gslauncher.pages import retro
from launcher_kit import A, make
from test_games_play import dev                                 # noqa: F401


@pytest.fixture
def scumm(tmp_path):
    """A home, a data folder and a stand-in for `scummvm --add`, which writes a section as the real one does."""
    class S:
        home, data, ran = tmp_path / "home", tmp_path / "data", []
        games, ini = data / "games/SCUMMVM", home / ".config/scummvm/scummvm.ini"
        engine, knows = "scumm", True

        def folder(self, name, files=("000.LFL",)):
            (self.games / name).mkdir(parents=True, exist_ok=True)
            for f in files:
                (self.games / name / f).write_text("x")
            return self.games / name

        def run(self, argv, **more):
            self.ran.append(argv)
            self.env = more["env"]
            path = argv[-1].removeprefix("--path=")
            if self.knows:
                with self.ini.open("a") as f:
                    f.write("\n[%s]\ndescription=A game\npath=%s/\nengineid=%s\ngameid=x\n\n" % (path.rpartition("/")[2].lower(), path, self.engine))
            return subprocess.CompletedProcess(argv, 0)

        def ready(self):
            before = len(self.ran)
            assert scummvm.ready(self.home, self.data, self.run) == []
            return [a[-1].rpartition("/")[2] for a in self.ran[before:]]

        def section(self, name):
            lines = self.ini.read_text().splitlines()
            rest = lines[lines.index("[%s]" % name) + 1:]
            rest = rest[:next((n for n, l in enumerate(rest) if l.startswith("[")), len(rest))]
            return dict(l.split("=", 1) for l in rest if "=" in l)
    s = S()
    s.home.mkdir(), s.games.mkdir(parents=True)
    s.ran = []
    return s


# ---- games
def test_new_folders_are_added(scumm):
    known = scumm.folder("Monkey Island")
    scumm.ini.parent.mkdir(parents=True)
    scumm.ini.write_text("[scummvm]\nversioninfo=2.9.0\n\n[monkey]\npath=%s/CD\ngameid=monkey\n" % known)
    new = scumm.folder("Tentacle")
    (scumm.games / "readme.txt").touch()
    assert scumm.ready() == ["Tentacle"]
    assert scumm.ran == [["/usr/games/scummvm", "--add", "--recursive", "--path=%s" % new]]
    assert (scumm.env["SDL_VIDEODRIVER"], scumm.env["SDL_AUDIODRIVER"]) == ("dummy", "dummy")


def test_a_folder_it_does_not_know_is_searched_once(scumm):
    scumm.knows = False
    scumm.folder("Holiday")
    assert scumm.ready() == ["Holiday"] and scumm.ready() == []
    scumm.folder("Holiday", ["000.LFL", "001.LFL"])             # Windows does not touch an exFAT folder's time
    assert scumm.ready() == ["Holiday"] and scumm.ready() == []


def test_a_game_taken_off_the_list_does_not_come_back(scumm):
    scumm.folder("Tentacle")
    scumm.ready()
    scumm.ini.write_text("[scummvm]\n")
    assert scumm.ready() == []


def test_a_search_that_takes_too_long_is_not_repeated_at_every_start(scumm):
    scumm.folder("Tentacle"), scumm.folder("Everything")

    def hangs(argv, **more):
        assert more["timeout"]
        if argv[-1].endswith("Everything"):
            raise subprocess.TimeoutExpired(argv, more["timeout"])
        return scumm.run(argv, **more)
    assert scummvm.ready(scumm.home, scumm.data, hangs) == ["Everything"]           # to tell the player
    assert scumm.ready() == []
    scumm.folder("Everything", ("A.DAT", "B.DAT"))
    assert scumm.ready() == ["Everything"]                      # changed since


def test_a_broken_note_of_what_was_looked_at_is_no_trouble(scumm):
    scumm.folder("Tentacle")
    note = scumm.home / ".local/share/gameshell/scummvm/looked.json"
    note.parent.mkdir(parents=True)
    for text in ("", "[1]", "{"):
        note.write_text(text)
        scumm.ini.unlink(missing_ok=True)
        assert scumm.ready() == ["Tentacle"]


# ---- keys
def test_the_pointer_is_on_the_d_pad(scumm):
    scumm.ready()
    assert scumm.section("scummvm") == {"fullscreen": "true", "kbdmouse_speed": "1"}        # a tap moves it 10 pixels, not 25
    keys = scumm.section("keymapper")
    assert [keys["keymap_global_VMOUSE" + d].split()[-1] for d in ("UP", "DOWN", "LEFT", "RIGHT")] == ["UP", "DOWN", "LEFT", "RIGHT"]
    assert "RETURN" in keys["keymap_global_MENU"].split() and "j" in keys["keymap_gui_INTRCT"].split()
    assert {"ESCAPE", "k"} <= set(keys["keymap_gui_CLOS"].split())


def test_each_game_gets_the_keys(scumm):
    scumm.folder("Tentacle")
    scumm.ready()
    game = scumm.section("tentacle")
    assert game["keymap_engine-default_LCLK"] == "MOUSE_LEFT JOY_A j" and game["keymap_engine-default_RCLK"] == "MOUSE_RIGHT JOY_B k"
    assert game["keymap_engine-default_RETURN"] == "NONE" and game["gameid"] == "x"
    text = scumm.ini.read_text().replace("MOUSE_LEFT JOY_A j", "MOUSE_LEFT u")          # the player's choice in ScummVM
    scumm.ini.write_text(text)
    scumm.ready()
    assert scumm.ini.read_text() == text


@pytest.mark.parametrize("engine, clicks", [
    ("sky", {"sky-main_LCLK": "j", "sky-main_RCLK": "k", "sky-main_CONFIRM": "NONE"}),
    ("mohawk", {"myst_INTRCT": "j", "riven_INTRCT": "j", "riven_UP": "NONE"}),
    ("twp", {"game_ACTION": "j", "game_SELECTHIGHLIGHTEDVERB": "k", "game_UP": "NONE"}),       # it names its keys after the game's section
    ("dragons", {"dragons_LCLK": "j", "dragons_CHANGECOMMAND": "k"}),
])
def test_engines_with_names_of_their_own(scumm, engine, clicks):
    scumm.engine = engine
    scumm.folder("Game")
    scumm.ready()
    found = scumm.section("game")
    assert {k: found["keymap_" + k].split()[-1] for k in clicks} == clicks
    if engine == "dragons":                                                             # walked with the arrows: they stay
        assert "keymap_dragons_UP" not in found


def test_no_line_is_empty(scumm):
    """ScummVM leaves empty ones out when it writes its file: START was the game's own again after the first time."""
    for scumm.engine in scummvm.ENGINES:
        scumm.folder(scumm.engine)
        scumm.ready()
    assert not [l for l in scumm.ini.read_text().splitlines() if l.endswith("=")]


def test_the_players_settings_stay(scumm):
    scumm.ini.parent.mkdir(parents=True)
    old = "# mine\n[scummvm]\nfullscreen=false\nMixedCase=Yes\n\n[keymapper]\nkeymap_global_MENU=C+F5\n\n[loom]\ngameid=loom\npath=/elsewhere\n"
    scumm.ini.write_text(old)
    scumm.ready()
    new = scumm.ini.read_text().splitlines()
    assert [l for l in new if l in old.splitlines()] == old.splitlines()
    assert "fullscreen=true" not in new and "keymap_global_MENU" not in [l.partition("=")[0] for l in new if "RETURN" in l]
    assert scumm.section("loom")["keymap_engine-default_LCLK"].endswith("j")


def test_no_games_yet_still_opens_it(scumm):
    scumm.games.rmdir()
    assert scumm.ready() == [] and scumm.ini.is_file()


# ---- opening it
def test_it_opens_with_our_saves_folder(dev, monkeypatch):
    opened = []
    monkeypatch.setattr(scummvm, "PROGRAM", "/bin/true")
    monkeypatch.setattr(scummvm, "ready", lambda home, data: opened.append((home, data)) or slow)
    slow = []
    monkeypatch.setattr(P, "_run", lambda c: opened.append(c) or (0, 9, type("M", (), {"killed": False, "asked": 1, "pressed": True})()))
    assert P.run_extra(extras.BY_ID["scummvm"], dev.data, dev.home).ok
    assert opened[0] == (dev.home, dev.data)
    assert opened[1].argv == ["scummvm", "--savepath=%s/saves/SCUMMVM" % dev.data] and opened[1].cwd == dev.home
    assert (dev.data / "saves/SCUMMVM").is_dir()
    slow.append("Everything")
    r = P.run_extra(extras.BY_ID["scummvm"], dev.data, dev.home)
    assert r.ok and r.message == "Looking through Everything took too long. Give each game a folder of its own."


def test_without_the_program_it_names_the_extras_page(dev, monkeypatch):
    monkeypatch.setattr(scummvm, "PROGRAM", str(dev.tmp / "nothing"))
    r = P.run_extra(extras.BY_ID["scummvm"], dev.data, dev.home)
    assert not r.ok and r.message == "ScummVM is not installed. It can be added again in Settings, Extras."


def test_a_card_that_cannot_be_written_is_said(dev, monkeypatch):
    monkeypatch.setattr(scummvm, "PROGRAM", "/bin/true")
    (dev.data / "saves").rmdir() if (dev.data / "saves").is_dir() else None
    (dev.data / "saves").write_text("not a folder")
    r = P.run_extra(extras.BY_ID["scummvm"], dev.data, dev.home)
    assert not r.ok and r.message == P.NO_SAVES


def test_its_entry_opens_the_program_and_asks_the_card_first(tmp_path, monkeypatch):
    app = make(tmp_path, page.IconPage("GameShell", [page.Entry("Retro Games")]))
    marks, ran = tmp_path / "marks", []
    marks.mkdir(), (marks / "scummvm").touch()
    monkeypatch.setattr(extras, "MARKS", marks)
    monkeypatch.setattr(P, "run_extra", lambda x, data, home: ran.append((x.id, data, home)) or P.Outcome(True, ""))
    app.card = lambda: "no card"
    retro.open(app)
    app.page.at = [e.name for e in app.page.entries].index("SCUMMVM")
    app.press(A)
    assert app.message == "no card" and not ran
    app.press(A)
    app.card = lambda: ""
    app.press(A)
    assert ran == [("scummvm", app.data, app.user)]
