"""What the helper does around gs-update. The program itself is tested in test_update.py."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from gsgames import extras, systems
from gshelper.power import Power
from gshelper.server import Refused
from gshelper.state import State
from gshelper.updates import Updates


class Runs:
    """Instead of programs: answers by the first words of the command."""
    def __init__(self):
        self.commands, self.answers = [], {}

    async def __call__(self, *cmd):
        self.commands.append(cmd)
        return next((a for start, a in self.answers.items() if " ".join(cmd).startswith(start)), (0, ""))


@pytest.fixture
def up(tmp_path):
    runs = Runs()
    battery = {"battery": None, "charging": False, "usb": True}
    u = Updates(SimpleNamespace(battery=lambda: battery), runs, tmp_path / "state.json")
    u.runs, u.battery, u.file, u.told = runs, battery, tmp_path / "state.json", []
    u.tell = u.told.append
    return u


def do(x):
    return asyncio.run(x)


def write(up, **state):
    up.file.write_text(json.dumps(state))


def test_check(up):
    up.runs.answers["gs-update check"] = 0, '{"why": "", "packages": ["a", "b"], "bytes": 1234}\n'
    assert do(up.check()) == {"why": "", "count": 2, "bytes": 1234}
    up.runs.answers["gs-update check"] = 1, "Traceback"
    with pytest.raises(Refused):
        do(up.check())


def test_install_runs_in_a_unit_of_its_own_that_holds_back_switching_off(up):
    do(up.install())
    cmd = " ".join(up.runs.commands[-1])
    assert cmd.startswith("systemd-run --unit=gs-update --collect") and "systemd-inhibit --what=shutdown" in cmd and cmd.endswith("gs-update --tell install")
    assert up.busy and up.state() == {"phase": "looking", "percent": 0}


@pytest.mark.parametrize("battery, usb, charging, fine", [(None, False, False, True), (80, False, False, True), (21, False, False, True), (20, False, False, False), (5, True, False, True), (5, False, True, True)])
def test_needs_power(up, battery, usb, charging, fine):
    up.battery.update(battery=battery, usb=usb, charging=charging)
    if fine:
        return do(up.install())
    with pytest.raises(Refused, match="charg"):
        do(up.install())
    assert not up.runs.commands and not up.busy


def test_only_one_at_a_time(up):
    do(up.install())
    with pytest.raises(Refused, match="already"):
        do(up.install())
    up.file.unlink()
    up.runs.answers["systemd-run"] = 1, "Unit gs-update.service already exists"
    with pytest.raises(Refused):
        do(up.install())
    assert not up.busy


def test_progress_becomes_events(up):
    write(up, phase="loading", percent=10)
    do(up.look()), do(up.look())
    write(up, phase="done", percent=100, why="", restart=False)
    do(up.look())
    assert up.told == [{"event": "update", "phase": "loading", "percent": 10}, {"event": "update", "phase": "done", "percent": 100, "why": "", "restart": False}]
    assert not up.busy


def test_the_result_is_there_until_somebody_has_seen_it(up):
    """The helper and the launcher may both have been restarted by the update."""
    assert up.state() is None
    write(up, phase="done", percent=100, why="", restart=True)
    assert up.state()["restart"] is True
    up.seen()
    assert up.state() is None and not up.file.exists()
    write(up, phase="installing", percent=50)
    up.seen()
    assert up.state()                               # that one is not over


def test_an_update_that_was_killed_is_over(up):
    write(up, phase="installing", percent=50)
    up.runs.answers["systemctl is-active"] = 0, "active"
    do(up.look(check=True))
    assert up.busy
    up.runs.answers["systemctl is-active"] = 3, "inactive"
    do(up.look(check=True))
    assert up.state()["phase"] == "done" and up.state()["why"] == "half" and not up.busy


def test_an_update_that_is_just_starting_is_not_over(up):
    """systemd does not know the unit yet."""
    up.runs.answers["systemctl is-active"] = 3, "inactive"

    async def slow(*cmd):
        if cmd[0] == "systemd-run":
            await up.look(check=True)
            assert up.busy
        return await up.runs(*cmd)
    up.run = slow
    do(up.install())
    assert up.state()["phase"] == "looking"


def test_a_file_that_is_not_a_state(up):
    for text in ("", "[]", "{}", "nonsense"):
        up.file.write_text(text)
        assert up.state() is None and not up.busy


def test_switching_off_waits_for_the_update(up, tmp_path):
    ran = []
    p = Power(State(tmp_path / "s.json"), tmp_path, lambda *c: ran.append(c))
    p.updating = lambda: up.busy
    do(up.install())
    with pytest.raises(Refused, match="update"):
        p.power("off")
    assert not ran
    p.empty()                                       # the battery is: better now than in the middle of something without a warning
    assert ran == [("systemctl", "--check-inhibitors=no", "poweroff")]
    write(up, phase="done", percent=100, why="", restart=False)
    p.power("reboot")
    assert ran[-1] == ("systemctl", "reboot")


# ---- emulators
ALL = {"libretro-nestopia", "libretro-mgba", "libretro-gambatte", "gs-emu-bluemsx", "gs-emu-fuse", "gs-emu-gearsystem", "gs-emu-gpsp", "gs-emu-gpsp-standalone", "gs-emu-handy",
       "gs-emu-mame2003-plus", "gs-emu-mupen64plus", "gs-emu-pcsx", "gs-emu-picodrive", "gs-emu-pocketsnes", "gs-emu-snes9x2005-plus", "gs-emu-uae4arm"}


def test_every_emulator_has_its_package():
    assert set(systems.packages()) == ALL
    assert systems.packages()["gs-emu-picodrive"] == ["PicoDrive+", "GGEAR"] and systems.packages()["libretro-nestopia"] == ["NESTOPIA"]


def test_emulators(up):
    up.runs.answers["dpkg-query"] = 1, "libretro-mgba installed\ngs-emu-fuse config-files\n"
    found = do(up.emulators())
    assert {e["package"] for e in found} == ALL and [e["package"] for e in found if e["installed"]] == ["libretro-mgba"]
    assert next(e for e in found if e["package"] == "libretro-mgba")["systems"] == ["MGBA", "GPSP"]


def test_only_our_emulators_can_be_removed(up):
    for bad in ("gs-base", "bash", "../x", "", "-y", "libretro-core-info"):
        for f in (up.remove, up.add):
            with pytest.raises(Refused):
                do(f(bad))
    assert not up.runs.commands
    do(up.remove("gs-emu-fuse"))
    assert up.runs.commands[-1][-3:] == ("--tell", "remove", "gs-emu-fuse")
    up.file.unlink()
    do(up.add("libretro-mgba"))
    assert up.runs.commands[-1][-3:] == ("--tell", "add", "libretro-mgba")


# ---- extras
def there(up, *ids, unfinished=()):
    """What dpkg-query says about their packages; it knows nothing of the others."""
    up.runs.answers["dpkg-query"] = 1, "".join("gs-extra-%s installed\n" % i for i in ids) + "".join("gs-extra-%s unpacked\n" % i for i in unfinished)


def started(up):
    return [c for c in up.runs.commands if c[0] != "dpkg-query"]


def test_extras_are_listed(up):
    there(up, "vb", unfinished=["id"])                  # its setup did not finish: it can be added again
    found = do(up.extras())
    assert [e["id"] for e in found] == [x.id for x in extras.EXTRAS] and [e["id"] for e in found if e["added"]] == ["vb"]
    assert next(e for e in found if e["id"] == "drastic") == {"id": "drastic", "label": "Nintendo DS", "note": "not tested", "deot": True, "added": False}


def test_extra_size(up):
    up.runs.answers["gs-update extra-size"] = 0, 'No connection\n{"why": "", "bytes": 5, "room": true}\n'
    assert do(up.extra_size("id")) == {"why": "", "bytes": 5, "room": True}
    assert started(up) == [("gs-update", "extra-size", "gs-extra-id")]
    up.runs.answers["gs-update extra-size"] = 1, "Traceback"
    with pytest.raises(Refused):
        do(up.extra_size("id"))
    write(up, phase="installing", percent=5)
    with pytest.raises(Refused, match="already"):
        do(up.extra_size("id"))


def test_only_the_tables_ids(up):
    for bad in ("gs-extra-id", "../id", "", "-y", "id wswan"):
        for f in (up.extra_size, up.extra_add, up.extra_remove):
            with pytest.raises(Refused, match="not possible"):
                do(f(bad))
    assert not started(up)
    do(up.extra_add("id"))
    assert up.runs.commands[-1][-3:] == ("--tell", "extra-add", "gs-extra-id")
    up.file.unlink()
    do(up.extra_remove("id"))
    assert up.runs.commands[-1][-3:] == ("--tell", "extra-remove", "gs-extra-id")


def test_all_means_those_not_added_yet(up):
    deot = [x for x in extras.EXTRAS if x.deot]          # "Add everything from D.E.O.T.": only what D.E.O.T. V2 had
    there(up, *(x.id for x in deot[:-3]), unfinished=[deot[-3].id])
    do(up.extra_add("all"))
    assert up.runs.commands[-1][-4:] == ("extra-add", *(x.package for x in deot[-3:]))
    up.file.unlink()
    there(up, *(x.id for x in deot))
    with pytest.raises(Refused):
        do(up.extra_add("all"))


def test_all_cannot_be_removed(up):
    with pytest.raises(Refused, match="not possible"):
        do(up.extra_remove("all"))
    assert not started(up)


def test_an_extra_needs_power_too(up):
    up.battery.update(battery=5, usb=False)
    with pytest.raises(Refused, match="charg"):
        do(up.extra_add("id"))
    assert not started(up)


def test_nothing_that_writes_starts_during_the_test(up):
    """Settings > Speed: that test may end in a freeze."""
    up.testing = lambda: True
    package = next(iter(systems.packages()))
    for f in (up.install, lambda: up.extra_add(extras.EXTRAS[0].id), lambda: up.add(package), lambda: up.remove(package)):
        with pytest.raises(Refused, match="The speed test is running."):
            do(f())
    assert not up.busy and not [c for c in up.runs.commands if c[0] == "systemd-run"]
