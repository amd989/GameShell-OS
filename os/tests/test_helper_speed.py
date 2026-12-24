"""Settings > Speed, the part with the rights of root: switching, when it is right, and what is known after a freeze."""
import asyncio
import fcntl
import json

import pytest

from conftest import SRC
from gshelper.server import Refused
from gshelper.speed import Speed
from gshelper.state import State

POLICY, BOOST = "sys/devices/system/cpu/cpufreq/policy0/", "sys/devices/system/cpu/cpufreq/boost"
NOTE, LOCK, GOOD = "var/lib/gameshell/speed-run.json", "run/gs-update/lock", "run/gs-boot-ok"
OPPS = "proc/device-tree/opp-table-cpu/"
SERIAL = "0123456789abcdef"
UP = lambda khz: [("governor", "powersave"), ("boost", "1"), ("limit", str(khz)), ("governor", "ondemand")]
DOWN = [("governor", "powersave"), ("boost", "0"), ("limit", "1008000"), ("governor", "schedutil")]


class GameShell:
    """Its files, a kernel that behaves like the real one, and the programs that are started."""
    def __init__(self, root):
        self.root, self.order, self.commands, self.fails, self.warm = root, [], [], None, None
        self.put(OPPS + "opp-1008000000/opp-hz", (1008000000).to_bytes(8, "big"))
        for mhz, volts in ((1104, 1320000), (1200, 1320000), (1296, 1400000), (1392, 1400000)):
            self.turbo(mhz, volts)
        self.put("proc/device-tree/serial-number", SERIAL.encode() + b"\0")
        self.boot("one"), self.faster(True)

    def put(self, name, value):
        f = self.root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(value if isinstance(value, bytes) else str(value).encode())

    def get(self, name):
        return (self.root / name).read_text().strip()

    def turbo(self, mhz, volts):
        d = OPPS + "opp-%d000000/" % mhz
        self.put(d + "opp-hz", (mhz * 10**6).to_bytes(8, "big")), self.put(d + "opp-microvolt", volts.to_bytes(4, "big")), self.put(d + "turbo-mode", b"")

    def faster(self, there):
        """gs17, or an older kernel: that one has the switch too, but nothing behind it."""
        self.put(POLICY + "scaling_boost_frequencies", "1104000 1200000 1296000 1392000 \n" if there else "\n")
        for f in (self.root / OPPS).glob("*/turbo-mode"):
            if not there:
                f.unlink()

    def boot(self, number):
        """A start: normal speed, and nothing in /run."""
        self.put("proc/sys/kernel/random/boot_id", number + "\n"), self.put(BOOST, "0\n")
        self.put(POLICY + "scaling_max_freq", "1008000\n"), self.put(POLICY + "scaling_governor", "schedutil\n"), self.put(GOOD, "")
        (self.root / LOCK).unlink(missing_ok=True)

    def write(self, path, text):
        name = {"scaling_governor": "governor", "boost": "boost", "scaling_max_freq": "limit"}[path.name]
        self.order.append((name, text))
        if self.fails == (name, text):
            raise OSError(22, "Invalid argument")
        path.write_text(text + "\n")
        limit = self.root / POLICY / "scaling_max_freq"
        if name == "boost":
            limit.write_text("1392000\n" if text == "1" else "1008000\n")
        if name == "limit" and self.warm:
            limit.write_text("%d\n" % self.warm)
        if int(limit.read_text()) > 1200000 and self.get(POLICY + "scaling_governor") != "powersave":
            self.order.append("TOO FAST")

    async def run(self, *cmd):
        self.commands.append(cmd)
        if cmd[0] == "busctl":
            self.order.append(("watchdog", cmd[-1]))
        return 0, ""

    @property
    def normal(self):
        return (self.get(BOOST), self.get(POLICY + "scaling_max_freq"), self.get(POLICY + "scaling_governor")) == ("0", "1008000", "schedutil") \
            and not (self.root / NOTE).exists()

    def at(self, khz):
        return (self.get(BOOST), self.get(POLICY + "scaling_max_freq"), self.get(POLICY + "scaling_governor")) == ("1", str(khz), "ondemand")


@pytest.fixture
def gs(tmp_path):
    return GameShell(tmp_path)


def helper(gs, ready=True, passed=None):
    """A helper that has just started. passed: speeds that are put into its memory as if they had been tested."""
    s = Speed(State(gs.root / "var/lib/gameshell/helper.json"), gs.root, run=gs.run, write=gs.write, release="6.18.67-gs17",
              last=lambda *cmd: gs.commands.append(cmd))
    s.begin()
    if passed:
        s.keep(passed=list(passed))
    if ready:
        do(s.ready())
        do(s.settle())
    return s


def do(x):
    return asyncio.run(x)


def leave_note(gs, boot, mhz=1200, test=False):
    gs.put(NOTE, json.dumps({"mhz": mhz, "test": test, "boot": boot}))


class Update:
    """gs-update at work: it holds the lock."""
    def __init__(self, gs):
        gs.put(LOCK, "")
        self.f = open(gs.root / LOCK)
        fcntl.flock(self.f, fcntl.LOCK_SH)

    def end(self):
        self.f.close()


# ---- switching
def test_the_order_of_raising_and_lowering(gs):
    s = helper(gs, passed=[1200])
    gs.order.clear()
    do(s.choose(1200))
    assert gs.order == [("watchdog", "16000000")] + UP(1200000) and gs.at(1200000)
    assert json.loads(gs.get(NOTE)) == {"mhz": 1200, "test": False, "boot": "one"}
    gs.order.clear()
    do(s.choose(1008))
    assert gs.order == DOWN + [("watchdog", "0")] and gs.normal


def test_the_watchdog_is_systemds(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    assert ("busctl", "set-property", "org.freedesktop.systemd1", "/org/freedesktop/systemd1", "org.freedesktop.systemd1.Manager", "RuntimeWatchdogUSec",
            "t", "16000000") in gs.commands


def test_from_one_raised_speed_to_the_other(gs):
    s = helper(gs, passed=[1200, 1400])
    do(s.choose(1200)), do(s.choose(1400))
    assert gs.at(1392000) and json.loads(gs.get(NOTE))["mhz"] == 1400
    gs.order.clear()
    do(s.choose(1200))
    assert gs.at(1200000) and "TOO FAST" not in gs.order and json.loads(gs.get(NOTE))["mhz"] == 1200


def test_a_warm_gameshell_may_be_below_but_never_above(gs):
    s = helper(gs, passed=[1200])
    gs.warm = 1104000
    do(s.choose(1200))
    assert gs.get(BOOST) == "1" and gs.get(POLICY + "scaling_governor") == "ondemand"
    do(s.choose(1008))
    gs.warm = 1296000
    with pytest.raises(Refused):
        do(s.choose(1200))
    gs.warm = None
    assert gs.get(BOOST) == "0" and not (gs.root / NOTE).exists()


@pytest.mark.parametrize("step", UP(1200000), ids=lambda s: "=".join(s))
def test_a_step_that_fails_goes_back_and_is_not_repeated(gs, step):
    s = helper(gs, passed=[1200])
    gs.fails = step
    with pytest.raises(Refused, match="could not be switched on"):
        do(s.choose(1200))
    assert gs.get(BOOST) == "0" and gs.get(POLICY + "scaling_max_freq") == "1008000" and gs.get(POLICY + "scaling_governor") == "schedutil"
    assert not (gs.root / NOTE).exists() and [o for o in gs.order if o[0] == "watchdog"][-1] == ("watchdog", "0")
    gs.order.clear()
    for _ in range(10):
        do(s.settle())
    assert gs.order == [] and s.speed()["chosen"] == 1008


def test_a_failure_in_the_background_is_not_repeated_either(gs):
    s = helper(gs, passed=[1200])
    do(s.choose(1200))
    u = Update(gs)
    do(s.settle())
    gs.fails = ("boost", "1")
    u.end()
    do(s.settle())
    assert gs.normal
    gs.order.clear()
    do(s.settle()), do(s.settle())
    assert gs.order == []


def test_without_a_watchdog_it_stays_normal(gs):
    s = helper(gs, passed=[1200])

    async def broken(*cmd):
        return 1, "no such property"
    s.run = broken
    with pytest.raises(Refused):
        do(s.choose(1200))
    assert gs.normal


# ---- when
@pytest.mark.parametrize("what", ["kernel not noted as good", "no launcher", "an update", "a question", "not passed", "no such speeds"])
def test_never_raised_before_everything_is_right(gs, what):
    do(helper(gs, passed=[1200]).choose(1200))
    (gs.root / NOTE).unlink()                           # an orderly end
    gs.boot("two")
    if what == "kernel not noted as good":
        (gs.root / GOOD).unlink()
    if what == "a question":
        leave_note(gs, "one")
    if what == "no such speeds":
        gs.faster(False)
    if what == "an update":
        u = Update(gs)                                  # kept: it holds the lock
    gs.order.clear()
    s = helper(gs, ready=what != "no launcher")
    if what == "not passed":
        do(s.choose(1008)), s.keep(passed=[], chosen=1200)
    do(s.settle())
    assert gs.normal and ("boost", "1") not in gs.order or what == "not passed" and gs.normal


def test_it_comes_on_by_itself_once_everything_is_right(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    (gs.root / NOTE).unlink(), gs.boot("two"), (gs.root / GOOD).unlink()
    s = helper(gs)
    assert gs.normal
    gs.put(GOOD, "")
    do(s.settle())
    assert gs.at(1200000)


def test_only_a_speed_that_passed_can_be_chosen(gs):
    s = helper(gs, passed=[1200])
    with pytest.raises(Refused):
        do(s.choose(1400))
    gs.faster(False)
    with pytest.raises(Refused):
        do(s.choose(1200))
    assert gs.normal


def test_an_update_gets_normal_speed_before_its_answer(gs):
    s = helper(gs, passed=[1200])
    do(s.choose(1200))
    u = Update(gs)
    do(s.hold())
    assert gs.normal
    do(s.settle())
    assert gs.normal
    u.end()
    do(s.settle())
    assert gs.at(1200000)


def test_the_speed_returns_when_the_lock_is_free(gs):
    """Also after an update that never asked, because this helper was not there."""
    s = helper(gs, passed=[1200])
    u = Update(gs)
    do(s.choose(1200))
    assert gs.normal and s.speed()["chosen"] == 1200
    u.end()
    do(s.settle())
    assert gs.at(1200000)


def test_an_update_hears_when_it_did_not_work(gs):
    """gs-update then switches it off itself."""
    s = helper(gs, passed=[1200])
    do(s.choose(1200))
    gs.fails = ("boost", "0")
    with pytest.raises(Refused):
        do(s.hold())
    assert (gs.root / NOTE).exists()                    # it still runs faster: a freeze now has to be noticed


def test_a_new_helper_waits_for_an_update_that_is_still_running(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    u = Update(gs)
    s = helper(gs)
    assert gs.normal and s.speed()["news"] is None
    u.end()
    do(s.settle())
    assert gs.at(1200000)


def test_the_launcher_going_away_means_normal_speed(gs):
    s = helper(gs, passed=[1200])
    do(s.choose(1200))
    s.alone()
    do(s.settle())
    assert gs.normal
    do(s.ready()), do(s.settle())
    assert gs.at(1200000)


# ---- after a freeze
def test_an_orderly_end_leaves_no_note(gs):
    s = helper(gs, passed=[1200])
    do(s.choose(1200))
    s.close()
    assert gs.normal and gs.commands[-1][0] == "busctl" and gs.commands[-1][-1] == "0"
    gs.boot("two")
    s = helper(gs)
    assert s.speed()["news"] is None and gs.at(1200000)


def test_an_end_at_normal_speed_touches_nothing(gs):
    s = helper(gs)
    gs.order.clear(), gs.commands.clear()
    s.close()
    assert gs.order == [] and gs.commands == []


def test_an_end_in_the_middle_of_raising_leaves_no_note(gs):
    s = helper(gs, passed=[1200])

    async def scene():
        begun = asyncio.Event()

        async def slow(*cmd):
            begun.set()
            await asyncio.sleep(60)
        s.run = slow
        t = asyncio.create_task(s.choose(1200))
        await begun.wait()
        assert (gs.root / NOTE).exists()
        t.cancel()
        await asyncio.wait([t])
        s.close()
    do(scene())
    assert gs.normal


@pytest.mark.parametrize("again", [True, False])
def test_a_freeze_asks_once(gs, again):
    do(helper(gs, passed=[1200]).choose(1200))
    for boot in ("two", "three"):                       # still open after another start
        gs.boot(boot)
        s = helper(gs)
        assert s.speed()["news"] == {"what": "asks", "mhz": 1200} and gs.normal
    do(s.choose(1200 if again else 1008))
    assert s.speed()["news"] is None and (gs.at(1200000) if again else gs.normal)
    s.close(), gs.boot("four")
    s = helper(gs)
    assert s.speed()["news"] is None and (gs.at(1200000) if again else gs.normal)


def test_a_freeze_in_a_test_fails_that_speed_only(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    gs.boot("two"), leave_note(gs, "one", 1400, test=True)
    s = helper(gs)
    assert s.speed()["speeds"] == [{"mhz": 1008, "state": "passed"}, {"mhz": 1200, "state": "passed"}, {"mhz": 1400, "state": "failed"}]
    assert s.speed()["news"] == {"what": "failed", "mhz": 1400} and gs.at(1200000)
    s.seen()
    assert s.speed()["news"] is None


def test_a_speed_that_froze_when_tested_again_is_not_used(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    gs.boot("two"), leave_note(gs, "one", 1200, test=True)
    s = helper(gs)
    assert gs.normal and s.speed()["chosen"] == 1008 and s.speed()["speeds"][1]["state"] == "failed"


def test_a_restarted_helper_goes_on(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    s = helper(gs, ready=False)
    assert gs.normal and s.speed()["news"] is None
    do(s.settle())
    assert ("watchdog", "0") in gs.order
    do(s.ready()), do(s.settle())
    assert gs.at(1200000)


@pytest.mark.parametrize("note", ["", "{", "[]", '{"mhz": 9000, "test": false, "boot": "x"}', '{"mhz": 1200}'])
def test_a_damaged_note_is_a_freeze_nobody_can_say_more_about(gs, note):
    do(helper(gs, passed=[1200]).choose(1200))
    gs.boot("two"), gs.put(NOTE, note)
    s = helper(gs)
    assert s.speed()["news"] == {"what": "asks", "mhz": 1200} and gs.normal


def test_the_older_kernel_after_a_freeze(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    gs.boot("two"), gs.faster(False)
    s = helper(gs)
    assert s.speed()["speeds"] == [{"mhz": 1008, "state": "passed"}] and s.speed()["news"]["what"] == "asks" and gs.normal


# ---- what is remembered
def test_another_gameshell_forgets(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    gs.boot("two"), gs.put("proc/device-tree/serial-number", b"fedcba9876543210\0")
    s = helper(gs)                                      # with a note of the other one
    assert s.speed() == {"speeds": [{"mhz": 1008, "state": "passed"}, {"mhz": 1200, "state": "new"}, {"mhz": 1400, "state": "new"}], "chosen": 1008, "news": None}
    assert gs.normal


def test_another_table_forgets(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    (gs.root / NOTE).unlink(), gs.boot("two"), gs.turbo(1392, 1380000)
    assert [x["state"] for x in helper(gs).speed()["speeds"]] == ["passed", "new", "new"] and gs.normal


def test_the_older_kernel_forgets_nothing(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    (gs.root / NOTE).unlink(), gs.boot("two"), gs.faster(False)
    assert [x["mhz"] for x in helper(gs).speed()["speeds"]] == [1008] and gs.normal
    for mhz, volts in ((1104, 1320000), (1200, 1320000), (1296, 1400000), (1392, 1400000)):
        gs.turbo(mhz, volts)
    gs.boot("three"), gs.faster(True)
    helper(gs)
    assert gs.at(1200000)


@pytest.mark.parametrize("serial", [None, b"\0", b"0000000000000000\0"])
def test_without_a_serial_number_nothing_is_kept(gs, serial):
    (gs.root / "proc/device-tree/serial-number").unlink() if serial is None else gs.put("proc/device-tree/serial-number", serial)
    s = helper(gs, passed=[1200])
    do(s.choose(1200))
    assert gs.at(1200000)
    s.close(), gs.boot("two")
    assert helper(gs).speed()["chosen"] == 1008 and gs.normal


def test_the_serial_number_is_stored_as_a_hash_only(gs):
    do(helper(gs, passed=[1200]).choose(1200))
    for f in (gs.root / "var").rglob("*"):
        assert f.is_dir() or SERIAL not in f.read_text()


@pytest.mark.parametrize("bad", [5, {"chosen": "1200"}, {"chosen": 1200, "passed": 7}, {"chosen": 9000, "passed": [9000], "failed": [], "news": 1}])
def test_a_damaged_memory_is_an_empty_one(gs, bad):
    helper(gs, passed=[1200])
    f = gs.root / "var/lib/gameshell/helper.json"
    was = json.loads(f.read_text())
    f.write_text(json.dumps({**was, "speed": {**was["speed"], **bad} if isinstance(bad, dict) else bad}))
    assert helper(gs).speed()["chosen"] == 1008 and gs.normal


def test_a_gameshell_that_never_opened_the_page_is_left_alone(gs):
    s = helper(gs)
    do(s.settle())
    assert gs.order == [] and gs.commands == [] and not (gs.root / "var").exists()


def test_the_helper_has_the_speed():
    text = (SRC / "launcher/gshelper/main.py").read_text()
    assert text.index("speed.begin()") < text.index("helper.listen(") and "speed.follow()" in text
    assert "speed.close()" in text.split("finally:")[1]
