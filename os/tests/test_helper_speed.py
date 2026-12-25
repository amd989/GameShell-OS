"""Settings > Speed, the part with the rights of root: switching, when it is right, and what is known after a freeze."""
import asyncio
import fcntl
import json

import pytest

from conftest import SRC
from gshelper import speed
from gshelper.server import Refused
from gshelper.speed import Speed
from gshelper.state import State

POLICY, BOOST = "sys/devices/system/cpu/cpufreq/policy0/", "sys/devices/system/cpu/cpufreq/boost"
NOTE, LOCK, GOOD = "var/lib/gameshell/speed-run.json", "run/gs-update/lock", "run/gs-boot-ok"
OPPS = "proc/device-tree/opp-table-cpu/"
SERIAL = "0123456789abcdef"
BATTERY = "sys/class/power_supply/axp20x-battery/present"
POWER = "At 1400 MHz the GameShell needs more power than USB alone gives."
UP = lambda khz: [("governor", "powersave"), ("boost", "1"), ("limit", str(khz)), ("governor", "powersave"), ("governor", "performance")]
DOWN = [("governor", "powersave"), ("boost", "0"), ("limit", "1008000"), ("governor", "schedutil")]


class GameShell:
    """Its files, a kernel that behaves like the real one, and the programs that are started."""
    def __init__(self, root):
        self.root, self.order, self.commands, self.fails, self.warm, self.asked, self.late = root, [], [], None, None, 1008000, None
        self.put(OPPS + "opp-1008000000/opp-hz", (1008000000).to_bytes(8, "big"))
        for mhz, volts in ((1104, 1320000), (1200, 1320000), (1296, 1400000), (1392, 1400000)):
            self.turbo(mhz, volts)
        self.put("proc/device-tree/serial-number", SERIAL.encode() + b"\0")
        self.boot("one"), self.faster(True), self.put(BATTERY, "1\n")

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
        limit = self.root / POLICY / "scaling_max_freq"
        if name != "limit":
            path.write_text(text + "\n")
        if name == "boost":
            limit.write_text("1392000\n" if text == "1" else "1008000\n")
        if name == "limit":                         # a busy kernel does that later (a workqueue), or with the next governor at once
            self.asked = self.late = int(text)
        if name == "governor" and self.late:
            limit.write_text("%d\n" % (self.warm or self.late))
            self.late = None
        if int(limit.read_text()) > self.asked and self.get(POLICY + "scaling_governor") != "powersave":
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
        return (self.get(BOOST), self.get(POLICY + "scaling_max_freq"), self.get(POLICY + "scaling_governor")) == ("1", str(khz), "performance")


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
    assert gs.get(BOOST) == "1" and gs.get(POLICY + "scaling_governor") == "performance"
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


def test_everybody_can_ask_whether_something_is_changed(gs):
    """gs-update over SSH tells the helper nothing, but it holds its lock."""
    s = helper(gs)
    assert not s.locked()
    u = Update(gs)
    assert s.locked()
    u.end()
    assert not s.locked()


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
    for joined in ("speed.updating = lambda: updates.busy", "power.updating = sleep.updating = lambda: updates.busy or speed.locked()", "updates.testing = cloud.testing = lambda: speed.testing", "speed.sharing = lambda:"):
        assert joined in text


# ---- the self-test
PROGRAM = "/usr/lib/gs-kernel/6.18.67-gs17/speed-test"
SUMS = "11111111 22222222 33333333 44444444"


class Program:
    """speed-test run: a round each half second, until its input is closed. It lives by the pretended clock."""
    def __init__(self, bench):
        self.bench, self.returncode, self.stdout, self.rounds, self.stdin = bench, None, asyncio.StreamReader(), 0, self
        self.closed = self.killed = False

    def say(self, line):
        self.stdout.feed_data(line.encode() + b"\n")

    def ends(self, code):
        self.returncode = code
        self.stdout.feed_eof()

    def close(self):
        self.closed = True
        if self.returncode is None and not self.bench.deaf:
            self.ends(0)

    def kill(self):
        self.killed = True
        if self.returncode is None:
            self.ends(-9)

    async def wait(self):
        while self.returncode is None:
            await asyncio.sleep(0.01)
        return self.returncode


class Bench:
    """A helper with a pretended clock. each(seconds since the program began) may change anything."""
    def __init__(self, gs, each=lambda t: None, passed=None, sums=(0, SUMS + "\n"), silent=False, deaf=False, chosen=None):
        self.gs, self.each, self.sums, self.silent, self.deaf = gs, each, sums, silent, deaf
        self.t, self.began, self.program, self.events, self.adding = 1000.0, None, None, [], "inactive"
        gs.put("sys/class/thermal/thermal_zone0/type", "cpu-thermal\n"), gs.put("sys/class/thermal/thermal_zone0/temp", "58200\n")
        self.s = helper(gs, passed=passed)
        if chosen:
            do(self.s.choose(chosen))
        self.s.run, self.s.start, self.s.clock, self.s.sleep, self.s.sync = self.run, self.start, lambda: self.t, self.sleep, lambda: gs.order.append("sync")
        self.s.tell = self.events.append
        gs.order.clear()

    async def run(self, *cmd):
        if cmd[0] == str(self.gs.root / PROGRAM[1:]):
            assert self.gs.normal
            self.gs.order.append(cmd[1])
            return self.sums
        if cmd[:2] == ("systemctl", "is-active"):
            return 0 if self.adding == "active" else 3, self.adding + "\n"
        return await self.gs.run(*cmd)

    async def start(self, *cmd):
        assert cmd == (str(self.gs.root / PROGRAM[1:]), "run", *SUMS.split()) and self.program is None
        assert json.loads(self.gs.get(NOTE)) == {"mhz": self.mhz, "test": True, "boot": "one"}
        self.gs.order.append("run")
        self.began, self.program = self.t, Program(self)
        self.runs_at(self.s_khz)
        return self.program

    def runs_at(self, khz):
        self.gs.put(POLICY + "cpuinfo_cur_freq", "%d\n" % khz)

    async def sleep(self, seconds):
        self.t += seconds
        p = self.program
        if p and p.returncode is None:
            if not self.silent and int((self.t - self.began) * 2) > p.rounds:
                p.rounds += 1
                p.say("round %d" % p.rounds)
            self.each(self.t - self.began)
        for _ in range(5):
            await asyncio.sleep(0)

    def test(self, mhz=1200):
        self.mhz, self.s_khz = mhz, {1200: 1200000, 1400: 1392000}[mhz]

        async def scene():
            seconds = await self.s.test(mhz)
            await asyncio.wait_for(self.s.job, 20)
            return seconds
        self.seconds = do(scene())
        assert not self.s.testing and (self.program is None or self.program.returncode is not None)
        return self.events[-1]["result"]

    async def reaches(self, seconds):
        while not self.program or self.lasted < seconds:
            assert not self.s.job.done(), self.events
            await asyncio.sleep(0)

    @property
    def lasted(self):
        return self.t - self.began

    def state(self, mhz=1200):
        return next(x["state"] for x in self.s.speed()["speeds"] if x["mhz"] == mhz)


@pytest.mark.parametrize("mhz, khz, seconds", [(1200, 1200000, 60), (1400, 1392000, 180)])
def test_passed_is_used_at_once(gs, mhz, khz, seconds):
    b = Bench(gs)
    assert b.test(mhz) == "passed" and b.seconds == seconds and b.lasted == seconds
    assert gs.at(khz) and b.s.speed()["chosen"] == mhz and b.state(mhz) == "passed" and json.loads(gs.get(NOTE))["test"] is False
    assert gs.order[:gs.order.index("run") + 1] == ["sync", "sums", ("watchdog", "16000000")] + UP(khz) + ["run"]
    assert b.program.closed and not b.program.killed


def test_every_second_it_says_how_far_it_is(gs):
    b = Bench(gs)
    b.test()
    steps = b.events[:-1]
    assert b.events[-1] == {"event": "speed-tested", "mhz": 1200, "result": "passed"}
    assert steps[0] == {"event": "speed-test", "mhz": 1200, "left": 60, "celsius": 58} and [e["left"] for e in steps] == list(range(60, 0, -1))


def test_only_time_at_that_speed_counts(gs):
    b = Bench(gs)
    b.each = lambda t: b.runs_at(1200000 if int(t * 4) % 2 else 1104000)
    assert b.test() == "passed" and 119 <= b.lasted <= 120
    b = Bench(gs)
    b.each = lambda t: b.runs_at(1392000 if int(t * 4) % 3 == 0 else 1296000)
    assert b.test(1400) == "warm" and b.lasted == 360 and b.state(1400) == "new" and gs.at(1200000)


def wrong(b, t):
    if t == 20:
        b.program.say("wrong 2 neon")


def ended(b, t):
    if t == 20:
        b.program.ends(0)


def killed(b, t):
    if t == 20:
        b.program.ends(-9)


def silent(b, t):
    b.silent = t >= 20


@pytest.mark.parametrize("what, at", [(wrong, 20), (ended, 20), (killed, 20), (silent, 30)])
def test_a_program_that_ends_or_says_nothing_has_failed(gs, what, at):
    b = Bench(gs)
    b.each = lambda t: what(b, t)
    assert b.test() == "failed" and at <= b.lasted <= at + 1
    assert gs.normal and b.state() == "failed" and b.s.speed()["chosen"] == 1008


@pytest.mark.parametrize("sums", [(1, "wrong\n"), (0, ""), (0, "11111111 2222\n"), (-11, "")])
def test_sums_that_fail_at_normal_speed(gs, sums):
    b = Bench(gs, sums=sums)
    assert b.test() == "failed" and b.program is None and ("boost", "1") not in gs.order


def test_a_program_that_does_not_end_is_killed(gs):
    b = Bench(gs, deaf=True)
    assert b.test() == "passed" and b.program.killed


@pytest.mark.parametrize("step", UP(1392000), ids=lambda s: "=".join(s))
def test_a_kernel_that_refuses_the_speed_has_failed_too(gs, step):
    b = Bench(gs, passed=[1200], chosen=1200)
    gs.fails = step
    assert b.test(1400) == "failed" and b.program is None
    gs.fails = None
    do(b.s.choose(1200))
    assert gs.at(1200000)


def test_what_was_chosen_before_returns_after_a_failure(gs):
    b = Bench(gs, passed=[1200], chosen=1200)
    b.each = lambda t: wrong(b, t)
    assert b.test(1400) == "failed"
    assert gs.at(1200000) and b.s.speed()["chosen"] == 1200 and b.state(1400) == "failed" and b.state(1200) == "passed"


def test_a_speed_that_fails_when_tested_again_is_not_used(gs):
    b = Bench(gs, passed=[1200], chosen=1200)
    b.each = lambda t: wrong(b, t)
    assert b.test(1200) == "failed" and gs.normal and b.s.speed()["chosen"] == 1008 and b.state() == "failed"


def test_a_failed_speed_can_pass_later(gs):
    b = Bench(gs)
    b.each = lambda t: wrong(b, t)
    b.test()
    b = Bench(gs)
    assert b.test() == "passed" and b.state() == "passed"


def stops(b, t):
    if t == 20:
        b.s.test_stop()


def alone(b, t):
    if t == 20:
        b.s.alone()


def test_b_changes_nothing(gs):
    b = Bench(gs, passed=[1200], chosen=1200)
    b.each = lambda t: stops(b, t)
    assert b.test(1400) == "stopped" and b.lasted <= 21
    assert gs.at(1200000) and b.state(1400) == "new" and b.s.speed()["chosen"] == 1200


def test_the_launcher_going_away_stops_it(gs):
    b = Bench(gs)
    b.each = lambda t: alone(b, t)
    assert b.test() == "stopped" and b.lasted <= 21 and gs.normal and b.state() == "new"


def test_an_update_over_ssh_stops_it(gs):
    b = Bench(gs, passed=[1200], chosen=1200)
    b.mhz, b.s_khz = 1400, 1392000

    async def scene():
        await b.s.test(1400)
        await b.reaches(5)
        u = Update(gs)
        await b.s.hold()
        assert b.program.returncode is not None and gs.normal and not b.s.testing
        u.end()
        await b.s.settle()
    do(scene())
    assert b.events[-1]["result"] == "stopped" and gs.at(1200000) and b.state(1400) == "new"


@pytest.mark.parametrize("what, words", [
    ("update", "An update is running already."), ("unit", "An update is running already."), ("adding", "New games are being put in place. One moment, please."),
    ("starting", "New games are being put in place. One moment, please."), ("tinycloud", "Please turn TinyCloud off first."),
    ("kernel", "The GameShell has just started. Please try again in a minute."), ("no such speed", "That is not possible.")])
def test_it_does_not_start_while_something_is_written(gs, what, words):
    b = Bench(gs)
    if what == "update":
        u = Update(gs)                                      # kept: it holds the lock
    if what == "unit":
        b.s.updating = lambda: True
    if what in ("adding", "starting"):
        b.adding = "active" if what == "adding" else "activating"
    if what == "tinycloud":
        b.s.sharing = lambda: True
    if what == "kernel":
        (gs.root / GOOD).unlink()
    if what == "no such speed":
        gs.faster(False)
    with pytest.raises(Refused) as e:
        do(b.s.test(1200))
    assert str(e.value) == words and not b.s.testing and gs.normal and b.events == []


def test_one_test_at_a_time_and_no_other_speed_meanwhile(gs):
    b = Bench(gs, passed=[1200])
    seen = []

    async def scene():
        b.mhz, b.s_khz = 1400, 1392000
        await b.s.test(1400)
        for f in (b.s.test, b.s.choose):
            with pytest.raises(Refused, match="The speed test is running."):
                await f(1200)
            seen.append(f)
        b.s.test_stop()
        await b.s.job
    do(scene())
    assert len(seen) == 2


def test_the_test_writes_nothing(gs):
    b = Bench(gs)
    state = {}

    def look(t):
        now = {f: (f.stat().st_mtime_ns, f.read_bytes()) for f in (gs.root / "var").rglob("*") if f.is_file()}
        assert not state or now == state.setdefault("first", now)
        state.setdefault("first", now)
    b.each = look
    assert b.test() == "passed" and len(state["first"]) == 2      # the memory and the note, both from before


def test_the_very_first_test_freezes(gs):
    """Nothing was ever remembered before it."""
    b = Bench(gs)
    frozen = []

    def freeze(t):
        if t == 20:
            frozen.append({f: f.read_bytes() for f in (gs.root / "var").rglob("*") if f.is_file()})
            b.s.test_stop()
    b.each = freeze
    b.test()
    for f, data in frozen[0].items():
        f.write_bytes(data)
    gs.boot("two")
    s = helper(gs)
    assert s.speed()["news"] == {"what": "failed", "mhz": 1200} and s.speed()["speeds"][1]["state"] == "failed" and gs.normal


def test_the_helper_ending_in_a_test_is_no_freeze(gs):
    b = Bench(gs)
    b.mhz, b.s_khz = 1200, 1200000

    async def scene():
        await b.s.test(1200)
        await b.reaches(5)
        b.s.close()
    do(scene())                                             # and asyncio.run ends the job, as at the real end
    assert gs.normal and b.program.returncode is not None
    gs.boot("two")
    assert helper(gs).speed()["news"] is None


def test_a_broken_helper_part_does_not_leave_the_speed_up(gs):
    b = Bench(gs)
    b.each = lambda t: 1 / 0
    assert b.test() == "stopped" and gs.normal


@pytest.mark.parametrize("line, result", [("round 1", "passed"), ("wrong 0 int", "failed")])
def test_with_a_real_program(gs, monkeypatch, line, result):
    """Pipes, the end by closing the input: nothing pretended but what it calculates."""
    monkeypatch.setattr(speed, "SECONDS", {1200: 1, 1400: 1})
    f = gs.root / PROGRAM[1:]
    f.parent.mkdir(parents=True)
    f.write_text("#!/bin/sh\nif [ $1 = sums ]; then echo %s; exit; fi\necho %s\n[ '%s' = 'round 1' ] || exit 1\ncat >/dev/null\n: > %s/ended\n" % (SUMS, line, line, gs.root))
    f.chmod(0o755)
    gs.put(POLICY + "cpuinfo_cur_freq", "1200000\n")
    s = helper(gs)
    s.run = lambda *cmd: gs.run(*cmd) if cmd[0] in ("busctl", "systemctl") else speed._run(*cmd)
    seen = []
    s.tell = seen.append

    async def scene():
        await s.test(1200)
        await asyncio.wait_for(s.job, 20)
    do(scene())
    assert seen[-1]["result"] == result and (gs.root / "ended").exists() == (result == "passed")


def test_a_test_begins_only_when_the_last_one_is_over(gs):
    """Also while the speed from before is being switched on again: nothing of the first may reach the second."""
    b = Bench(gs, passed=[1200], chosen=1200)
    b.mhz, b.s_khz = 1400, 1392000
    refused = []

    async def scene():
        real = b.s.run

        async def run(*cmd):
            if cmd[0] == "busctl" and cmd[-1] != "0" and b.program:             # the speed from before comes back
                with pytest.raises(Refused, match="The speed test is running."):
                    await b.s.test(1200)
                refused.append(1)
            return await real(*cmd)
        b.s.run = run
        await b.s.test(1400)
        await b.reaches(5)
        b.s.test_stop()
        await b.s.job
    do(scene())
    assert refused and not b.s.testing and gs.at(1200000)


def test_b_right_at_the_start_counts(gs):
    b = Bench(gs)
    b.mhz, b.s_khz = 1200, 1200000

    async def scene():
        real = b.s.run

        async def run(*cmd):
            if cmd[0] == "systemctl":
                b.s.test_stop()
            return await real(*cmd)
        b.s.run = run
        await b.s.test(1200)
        await b.s.job
    do(scene())
    assert b.events[-1]["result"] == "stopped" and b.program is None and gs.normal


@pytest.mark.parametrize("test", [True, False])
def test_a_card_that_takes_no_writes_does_not_stop_the_helper(gs, monkeypatch, test):
    """A freeze can leave such a card. Volume keys, Wi-Fi and switching off are this helper's too."""
    do(helper(gs, passed=[1200]).choose(1200))
    gs.boot("two"), leave_note(gs, "one", 1200, test=test)

    def full(*a):
        raise OSError(28, "No space left on device")
    with monkeypatch.context() as m:
        m.setattr(State, "set", full)
        s = helper(gs)
        assert s.speed()["news"]["what"] == ("failed" if test else "asks") and gs.get(BOOST) == "0"
    assert (gs.root / NOTE).exists()                        # what could not be remembered is not thrown away
    with monkeypatch.context() as m:
        m.setattr(type(gs.root), "unlink", full)
        assert helper(gs).speed()["news"] and gs.get(BOOST) == "0"


# ---- 1400 MHz needs a battery: on USB alone the GameShell switched itself off, and no watchdog helps then
@pytest.mark.parametrize("there", ["0\n", None])
def test_without_a_battery_1400_is_not_there(gs, there):
    do(helper(gs, passed=[1200, 1400]).choose(1400))
    gs.boot("two"), leave_note(gs, "two", 1400)
    gs.put(BATTERY, there) if there else (gs.root / BATTERY).unlink()
    s = helper(gs)
    assert gs.normal and s.speed()["chosen"] == 1008 and [x["state"] for x in s.speed()["speeds"]] == ["passed", "passed", "battery"]
    with pytest.raises(Refused, match=POWER):
        do(s.choose(1400))
    with pytest.raises(Refused, match=POWER):
        do(s.test(1400))
    assert not s.testing and gs.normal
    do(s.choose(1200))
    assert gs.at(1200000)


def test_it_goes_down_with_the_battery_and_up_again(gs):
    s = helper(gs, passed=[1400])
    do(s.choose(1400))
    gs.put(BATTERY, "0\n"), do(s.settle())
    assert gs.normal
    gs.put(BATTERY, "1\n"), do(s.settle())
    assert gs.at(1392000) and s.speed()["chosen"] == 1400


def test_a_battery_taken_out_stops_the_test(gs):
    b = Bench(gs)
    b.mhz, b.s_khz = 1400, 1392000

    async def scene():
        await b.s.test(1400)
        await b.reaches(5)
        gs.put(BATTERY, "0\n")
        await b.s.job
    do(scene())
    assert b.events[-1]["result"] == "stopped" and gs.normal and 1400 not in b.s.memory["failed"]


def test_yes_to_1400_without_a_battery_is_not_asked_for_ever(gs):
    do(helper(gs, passed=[1400]).choose(1400))
    gs.boot("two"), leave_note(gs, "one", 1400), gs.put(BATTERY, "0\n")
    s = helper(gs)
    assert s.speed()["news"]["what"] == "asks"
    with pytest.raises(Refused, match=POWER):
        do(s.choose(1400))
    assert s.speed()["news"] is None and gs.normal


def test_normal_speed_while_asleep(gs):
    s = helper(gs, passed=(1200,))
    do(s.choose(1200))
    assert gs.at(1200000)
    s.asleep = True
    do(s.settle()), do(s.settle())
    assert gs.normal
    s.asleep = False
    do(s.settle())
    assert gs.at(1200000)
