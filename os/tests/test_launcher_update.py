"""The pages Update and Retroarch cores manager."""
import pytest

from launcher_kit import A, B, DOWN, MENU, X, Y, make, picture
from gslauncher import dialogs
from gslauncher.page import Entry, IconPage
from gslauncher.pages import cores, update


def ours(package, systems, installed=True):
    return {"package": package, "systems": systems, "installed": installed}


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.found = {"why": "", "count": 5, "bytes": 12_300_000}
    a.emulators = [ours("gs-emu-mame2003-plus", ["MAME"]), ours("libretro-mgba", ["MGBA", "GPSP"]), ours("gs-emu-fuse", ["Fuse"], False)]
    a.helper.answers.update({"updates-check": lambda: {"ok": True, "value": a.found}, "emulators": lambda: {"ok": True, "value": a.emulators}})
    return a


def asked(app, do):
    return [args for d, args in app.helper.asked if d == do]


def tell(app, **state):
    app.helper.waiting = [{"event": "update", **state}]
    app.wait(0.1)


def test_update(app):
    update.open(app)
    app.press(X)
    assert isinstance(app.page, dialogs.Question) and "5" in app.page.text and "12.3 MB" in app.page.text
    app.press(B)
    assert not asked(app, "updates-install")
    app.press(A, A)
    assert asked(app, "updates-install") == [{}]


def test_nothing_new(app):
    app.found = {"why": "", "count": 0, "bytes": 0}
    update.open(app)
    app.press(X)
    assert app.message == "Everything is up to date." and isinstance(app.page, update.Update)


@pytest.mark.parametrize("why, says", [("offline", "Wi-Fi"), ("untrusted", "trusted"), ("list", "Could not check")])
def test_why_it_could_not_look(app, why, says):
    app.found = {"why": why, "count": 0, "bytes": 0}
    update.open(app)
    app.press(X)
    assert says in app.tr(app.message)


def test_too_little_battery(app):
    app.helper.answers["updates-install"] = {"ok": False, "error": "The battery is too low for this. Please connect the charger."}
    update.open(app)
    app.press(X, A)
    assert "charger" in app.message


def test_while_it_runs_nothing_else_can_be_done(app):
    update.open(app)
    tell(app, phase="looking", percent=0)
    page = app.page
    assert isinstance(page, update.Updating) and app.idle.busy
    app.press(B, MENU, A, X)
    tell(app, phase="installing", percent=40)
    assert app.page is page and page.percent == 40
    tell(app, phase="done", percent=100, why="", restart=False)
    assert isinstance(app.page, update.Update) and not app.idle.busy and app.message == "Everything is up to date." and asked(app, "update-seen") == [{}]


@pytest.mark.parametrize("why, says", [("half", "not finish"), ("space", "not enough room"), ("offline", "Wi-Fi"), ("untrusted", "trusted")])
def test_what_went_wrong(app, why, says):
    tell(app, phase="installing", percent=4)
    tell(app, phase="done", percent=100, why=why, restart=False)
    assert says in app.tr(app.message) and app.page is app.home


def test_kernel_update_offers_a_restart(app):
    tell(app, phase="installing", percent=4)
    tell(app, phase="done", percent=100, why="", restart=True)
    assert isinstance(app.page, dialogs.Question) and "start again" in app.page.text
    app.press(A)
    assert asked(app, "power") == [{"to": "reboot"}]


def test_launcher_restarts_itself_after_its_own_update(app):
    """The new one asks what is going on, and shows it."""
    app.helper.answers["update-state"] = {"ok": True, "value": {"phase": "installing", "percent": 70}}
    app.report({"event": "connected"})
    assert isinstance(app.page, update.Updating) and app.page.percent == 70
    tell(app, phase="done", percent=100, why="", restart=False)
    assert app.page is app.home and app.message


def test_result_of_an_update_that_ended_while_the_launcher_restarted(app):
    app.helper.answers["update-state"] = {"ok": True, "value": {"phase": "done", "percent": 100, "why": "", "restart": False}}
    app.report({"event": "connected"})
    assert app.page is app.home and app.message == "Everything is up to date." and asked(app, "update-seen")
    app.helper.answers["update-state"] = {"ok": True, "value": None}
    app.message = ""
    app.report({"event": "connected"})
    assert not app.message


# ---- emulators
def labels(app):
    return [(r.label, r.active, r.readonly) for r in app.page.rows]


def test_cores(app):
    (app.user / "apps/emulators").mkdir(parents=True)
    for f in ("mine_libretro.so", "thing.bin", "notes.txt"):
        (app.user / "apps/emulators" / f).write_text("x")
    cores.open(app)
    assert labels(app) == [("mame2003-plus", True, False), ("mgba", True, False), ("fuse", False, True), ("mine_libretro.so", False, False), ("thing.bin", False, False)]
    assert app.page.rows[1].value == "MGBA, GPSP"


def test_remove_and_bring_back(app):
    cores.open(app)
    app.press(A)
    assert isinstance(app.page, cores.Cores)            # it is there already
    app.press(Y)
    assert isinstance(app.page, dialogs.Question)
    app.press(B)
    assert not asked(app, "emulator-remove")
    app.press(Y, A)
    assert asked(app, "emulator-remove") == [{"package": "gs-emu-mame2003-plus"}]
    app.press(DOWN, DOWN, Y)
    assert isinstance(app.page, cores.Cores)            # nothing to remove
    app.press(A, A)
    assert asked(app, "emulator-add") == [{"package": "gs-emu-fuse"}]


def test_the_result_of_an_emulator_is_not_called_an_update(app):
    cores.open(app)
    app.press(Y, A)
    tell(app, phase="installing", percent=4)
    app.emulators = [ours("gs-emu-mame2003-plus", ["MAME"], False)]
    tell(app, phase="done", percent=100, why="", restart=False)
    assert isinstance(app.page, cores.Cores) and not app.message and labels(app) == [("mame2003-plus", False, True)]


def test_users_own_file_is_deleted(app):
    d = app.user / "apps/emulators"
    d.mkdir(parents=True)
    (d / "mine_libretro.so").write_text("x"), (d / "bios").symlink_to("/nowhere")
    app.emulators = []
    cores.open(app)
    app.press(Y, A)
    assert not (d / "mine_libretro.so").exists() and labels(app) == [] and (d / "bios").is_symlink()


def test_pictures(app):
    update.open(app)
    picture("update", app)
    app.press(X)
    picture("update-found", app)
    tell(app, phase="loading", percent=40)
    picture("updating", app)
    tell(app, phase="done", percent=100, why="", restart=False)
    app.press(A)
    cores.open(app)
    app.press(DOWN)
    picture("cores", app)
