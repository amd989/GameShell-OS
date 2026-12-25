"""When the GameShell goes to sleep, in which order, and what a press of the button means. The machine is pretended."""
import asyncio
import json

import pytest

from gshelper.power import Power
from gshelper.screen import Screen
from gshelper.server import Refused
from gshelper.sleep import Sleep
from gshelper.state import State

NOTE = "var/lib/gameshell/sleep.json"
B = "sys/class/power_supply/axp20x-"
LOST = "The battery is nearly empty. Save your game or charge."


class Machine:
    """What happens during each sleep is in "nights": "button", "clock", "nothing" (awake, and nobody knows why) or an error."""
    def __init__(self, gs):
        self.gs, self.order, self.nights, self.queue, self.ringing = gs, gs.order, ["button"], [], False
        self.can, self.sign, self.lock, self.reports, self.on = True, False, False, 0, {}

    def did(self, what):
        self.order.append(what)
        self.on.pop(what, lambda: None)()

    def deep(self): return self.can
    async def stop(self): self.did("stop")
    async def go_on(self): self.did("go_on")
    async def watchdogs(self): self.did("watchdogs")
    def only_button(self): self.did("only_button")
    def alarm(self, seconds): self.did("alarm %s" % seconds)
    def rang(self): return self.ringing

    def sleep(self, report=True):
        self.did("sleep" if report else "sleep silent")
        self.ringing, night = False, self.nights.pop(0)
        if isinstance(night, tuple):                # with something that happens meanwhile
            night, meanwhile = night
            meanwhile()
        if isinstance(night, OSError):
            raise night
        self.ringing = night == "clock"
        if night == "button":
            self.queue.append(1)

    def report(self): self.reports += 1

    def failed(self):
        sign, self.sign = self.sign, False
        return sign

    def presses(self):
        found, self.queue = self.queue, []
        return found

    def fileno(self): return None
    def take(self): self.lock = True
    def drop(self): self.lock = False


class GameShell:
    def __init__(self, root):
        self.root, self.order, self.told, self.now, self.commands, self.retried = root, [], [], 100.0, [], 0
        self.boot("one"), self.battery(60)
        self.put("sys/class/backlight/x/brightness", 5), self.put("sys/class/leds/x-power/brightness", 1)
        self.machine = Machine(self)
        self.testing = self.updating = False

    def put(self, name, value):
        f = self.root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("%s\n" % value)

    def get(self, name): return (self.root / name).read_text().strip()
    def boot(self, number): self.put("proc/sys/kernel/random/boot_id", number)

    def battery(self, percent, status="Discharging", usb=0):
        self.put(B + "battery/present", int(percent is not None)), self.put(B + "battery/capacity", percent or 0)
        self.put(B + "battery/status", status), self.put(B + "usb/online", usb)

    @property
    def note(self): return (self.root / NOTE).exists()

    async def nap(self, seconds):
        self.order.append("nap %s" % seconds)
        self.now += seconds


class Speed:
    def __init__(self, gs): self.gs, self.asleep = gs, False

    @property
    def testing(self): return self.gs.testing

    async def settle(self): self.gs.machine.did("speed normal" if self.asleep else "speed back")


@pytest.fixture
def gs(tmp_path):
    return GameShell(tmp_path)


def helper(gs):
    """One that has just started."""
    state = State(gs.root / "var/lib/gameshell/helper.json")
    power, screen = Power(state, gs.root, run=lambda *cmd: gs.commands.append(" ".join(cmd))), Screen(state, gs.root)
    real = screen.screen
    screen.screen = lambda to: (gs.order.append("screen " + to), real(to))[1]

    def retry():
        gs.retried += 1
    s = Sleep(state, power, screen, Speed(gs), gs.machine, gs.root, clock=lambda: gs.now, nap=gs.nap, sync=lambda: gs.machine.did("sync"), retry=retry)
    s.updating = lambda: gs.updating
    s.tell = lambda e: (gs.told.append(e), gs.order.append(e["event"]))
    s.begin()
    drop, write = s._drop_note, s._write_note
    s._drop_note = lambda: (gs.order.append("drop note"), drop())[1]
    s._write_note = lambda: (write(), gs.machine.did("note"))[0]
    return s


def do(x): return asyncio.run(x)


def press(s, held=0.1):
    do(s.pressed([1]))
    s.clock_forward(held)
    do(s.pressed([0]))


@pytest.fixture
def sleep(gs):
    s = helper(gs)
    s.clock_forward = lambda seconds: setattr(gs, "now", gs.now + seconds)
    return s


ALL = ["screen off", "stop", "speed normal", "sync", "note", "only_button", "alarm 1800", "sleep", "alarm None", "drop note", "speed back",
       "awake", "go_on", "screen on"]


def test_the_order(gs, sleep):
    gs.machine.on["sleep"] = lambda: (gs.order.append("noted" if gs.note else "NO NOTE"), gs.order.append("light " + gs.get("sys/class/leds/x-power/brightness")))
    sleep.power.light("off"), sleep.power._show(False)
    press(sleep)
    assert [o for o in gs.order if o not in ("noted", "light 1")] == ALL
    assert "noted" in gs.order and "light 1" in gs.order and not gs.note
    assert gs.told == [{"event": "awake", "error": "", "at": gs.now}]


def test_a_press_acts_when_the_button_is_let_go(gs, sleep):
    do(sleep.pressed([1]))
    assert gs.order == []
    do(sleep.pressed([0]))
    assert "sleep" in gs.order


def test_a_press_within_two_seconds_of_waking_does_nothing(gs, sleep):
    press(sleep)
    gs.order.clear()
    gs.now += 1.5
    press(sleep)
    assert gs.order == []
    gs.now += 1
    gs.machine.nights.append("button")
    press(sleep)
    assert gs.order == ALL


def test_a_long_waking_press_does_not_send_it_back(gs, sleep):
    press(sleep)
    gs.order.clear()
    gs.now += 3
    do(sleep.pressed([0]))                          # the press itself was seen while it woke up
    gs.now += 10
    assert gs.order == []
    gs.machine.nights.append("button")
    press(sleep)
    gs.order.clear()
    gs.now += 0.1
    do(sleep.pressed([1]))                          # it came late
    gs.now += 3
    do(sleep.pressed([0]))
    assert gs.order == []


@pytest.mark.parametrize("during", ["stop", "speed normal", "sync", "note", "only_button"])
def test_a_second_press_on_the_way_down_wakes(gs, sleep, during):
    gs.machine.on[during] = lambda: gs.machine.queue.extend([1, 0])
    press(sleep)
    assert "sleep" not in gs.order and gs.order[-4:] == ["speed back", "awake", "go_on", "screen on"] and not gs.note
    assert gs.told == [{"event": "awake", "error": "", "at": gs.now}]


def test_the_menu_hears_it_before_it_goes_on(gs, sleep):
    """Its countdown would else switch the GameShell off: its clock ran on for some seconds."""
    press(sleep)
    assert gs.order.index("awake") < gs.order.index("go_on") < gs.order.index("screen on")


REFUSALS = [("update", "An update is being installed. One moment, please."), ("speed test", "The speed test is running."), ("5 percent", LOST)]


def reason(gs, why):
    if why == "update":
        gs.updating = True
    elif why == "speed test":
        gs.testing = True
    elif why == "5 percent":
        gs.battery(5)
    else:
        gs.machine.can = False


@pytest.mark.parametrize("why, sentence", REFUSALS)
def test_refusals(gs, sleep, why, sentence):
    reason(gs, why)
    hurried = []
    sleep.power.hurry = hurried.append
    press(sleep)
    assert gs.order == ["sleep-refused"] and hurried == [2]
    assert gs.told == [{"event": "sleep-refused", "why": sentence, "at": gs.now}]


@pytest.mark.parametrize("why, sentence", REFUSALS + [("old way", "Sleep is not available. See Settings, Power Button.")])
def test_refusals_in_the_menu(gs, sleep, why, sentence):
    reason(gs, why)
    with pytest.raises(Refused, match=sentence):
        sleep.sleep()
    assert gs.order == [] and gs.told == []


def test_the_button_is_not_ours_when_it_shuts_down(gs, sleep):
    do(sleep.power_button("off"))
    press(sleep)
    do(sleep.power_button("sleep"))
    gs.machine.can = False
    press(sleep)
    assert gs.order == []


@pytest.mark.parametrize("status, usb", [("Charging", 1), ("Not charging", 1)])
def test_five_percent_on_the_charger_sleeps(gs, sleep, status, usb):
    gs.battery(5, status, usb)
    press(sleep)
    assert "sleep" in gs.order


def test_no_battery_no_alarm(gs, sleep):
    gs.battery(None, usb=1)
    press(sleep)
    assert "alarm 1800" not in gs.order and "sleep" in gs.order


def test_the_clock_looks_at_the_battery_and_sleeps_on(gs, sleep):
    gs.machine.nights = ["clock", "clock", "clock", "button"]
    press(sleep)
    assert gs.order.count("sleep") == 4 and gs.order.count("alarm 1800") == 4
    last = len(gs.order) - 1 - gs.order[::-1].index("sleep")
    assert "go_on" not in gs.order[:last] and "screen on" not in gs.order[:last] and gs.order[-1] == "screen on"


def test_a_charger_pulled_while_asleep(gs, sleep):
    gs.battery(5, "Charging", 1)
    gs.machine.nights = ["clock", ("clock", lambda: gs.battery(4))]
    press(sleep)
    assert gs.order.count("sleep") == 2 and gs.order[-1] == "go_on" and "screen on" not in gs.order
    assert gs.commands == ["systemctl poweroff"] and not gs.note and gs.told == []
    gs.boot("two")
    assert helper(gs).state_now()["news"] == "empty"


def test_a_press_during_the_look_wakes_for_good(gs, sleep):
    gs.machine.nights = [("clock", lambda: gs.machine.queue.append(1))]
    press(sleep)
    assert gs.order.count("sleep") == 1 and gs.order[-1] == "screen on"


def test_in_doubt_it_was_the_button(gs, sleep):
    gs.machine.nights = ["nothing"]
    press(sleep)
    assert gs.order == ALL


def test_a_kernel_that_refuses(gs, sleep):
    gs.machine.nights = [OSError(16, "busy")] * 3
    press(sleep)
    assert gs.order.count("sleep") == 3 and gs.order.count("nap 1") == 2 and gs.order[-4:] == ["speed back", "awake", "go_on", "screen on"]
    assert gs.told == [{"event": "awake", "error": "The GameShell could not go to sleep.", "at": gs.now}] and not gs.note


def test_a_kernel_that_refuses_once(gs, sleep):
    gs.machine.nights = [OSError(16, "busy"), "button"]
    press(sleep)
    assert gs.told == [{"event": "awake", "error": "", "at": gs.now}]


def test_a_press_that_stops_the_kernel_is_no_error(gs, sleep):
    gs.machine.nights = [OSError(16, "busy")]
    gs.machine.on["sleep"] = lambda: gs.machine.queue.append(1)
    press(sleep)
    assert gs.order.count("sleep") == 1 and gs.told == [{"event": "awake", "error": "", "at": gs.now}]


@pytest.mark.parametrize("where", ["stop", "speed normal", "sync", "note", "only_button", "alarm 1800"])
@pytest.mark.parametrize("error", [OSError(5, "x"), ValueError("y")])
def test_whatever_goes_wrong_everything_runs_again(gs, sleep, where, error):
    def fail():
        raise error
    gs.machine.on[where] = fail
    press(sleep)
    assert "sleep" not in gs.order and gs.order[-3:] == ["awake", "go_on", "screen on"] and not gs.note
    assert gs.told[-1]["error"] == "The GameShell could not go to sleep."


def test_the_menu_asks_and_gets_an_answer_first(gs, sleep):
    async def go():
        job = asyncio.create_task(sleep.follow())
        await asyncio.sleep(0.01)
        gs.order.clear()
        assert sleep.sleep() is True and gs.order == []
        for _ in range(100):
            await asyncio.sleep(0.01)
            if gs.told:
                break
        job.cancel()
    do(go())
    assert gs.order == ALL


def after(gs, sign, note=True, number="two"):
    """The next start, after it went to sleep and never came back."""
    if note:
        gs.put(NOTE, json.dumps({"boot": gs.get("proc/sys/kernel/random/boot_id")}))
    gs.machine.sign = sign
    gs.boot(number)
    s = helper(gs)
    s.clock_forward = lambda seconds: setattr(gs, "now", gs.now + seconds)
    return s


def test_a_failed_wake_is_said_once(gs, sleep):
    s = after(gs, sign=True)
    assert s.state_now() == {"can": True, "button": "sleep", "news": "failed"} and not gs.note
    s.seen()
    assert s.state_now()["news"] != "failed" and helper(gs).state_now()["news"] != "failed"


def test_two_in_a_row_give_the_button_back(gs, sleep):
    after(gs, sign=True)
    s = after(gs, sign=True, number="three")
    assert s.state_now()["button"] == "off" and s.state_now()["news"] == "twice"
    s._lock()
    assert not gs.machine.lock
    assert do(s.power_button("sleep")) == {"restart": False} and s.state_now()["button"] == "sleep"
    s._lock()
    assert gs.machine.lock
    s = after(gs, sign=True, number="four")         # and it counts from the beginning
    assert s.state_now()["button"] == "sleep" and s.state_now()["news"] == "failed"


def test_a_good_wake_in_between_starts_counting_again(gs, sleep):
    s = after(gs, sign=True)
    press(s)
    assert after(gs, sign=True, number="three").state_now()["button"] == "sleep"


def test_power_cut_while_asleep_says_nothing(gs, sleep):
    sleep.seen()                                    # "new"
    s = after(gs, sign=False)
    assert s.state_now() == {"can": True, "button": "sleep", "news": ""} and not gs.note


def test_a_sign_without_a_note_is_nothing(gs, sleep):
    sleep.seen()
    assert after(gs, sign=True, note=False).state_now()["news"] == ""


@pytest.mark.parametrize("text", ["", "{", "[]", '{"boot": 3}'])
def test_a_note_that_cannot_be_read_goes_away(gs, sleep, text):
    gs.put(NOTE, text)
    helper(gs)
    assert not gs.note


def test_a_helper_that_was_killed_in_between(gs, sleep):
    gs.put(NOTE, json.dumps({"boot": "one"}))
    s = helper(gs)
    assert gs.machine.reports == 1

    async def go():
        job = asyncio.create_task(s.follow())
        await asyncio.sleep(0.02)
        job.cancel()
    do(go())
    assert gs.order[:4] == ["go_on", "drop note", "screen on", "awake"] and not gs.note


def test_a_helper_that_was_killed_before_the_note(gs, sleep):
    """The game is stopped by then, and nobody else would let it go on."""
    gs.machine.on["speed normal"] = lambda: (gs.order.append("busy" if (gs.root / "run/gs-sleeping").exists() else "NOT BUSY"))
    press(sleep)
    assert "busy" in gs.order and not (gs.root / "run/gs-sleeping").exists()
    gs.put("run/gs-sleeping", "")
    s = helper(gs)
    gs.order.clear()

    async def go():
        job = asyncio.create_task(s.follow())
        await asyncio.sleep(0.02)
        job.cancel()
    do(go())
    assert gs.order[0] == "go_on" and not (gs.root / "run/gs-sleeping").exists()


def test_the_watchdogs_are_on_after_every_start(gs, sleep):
    """The helper may have been killed in the ten seconds after a waking."""
    async def go():
        job = asyncio.create_task(sleep.follow())
        await asyncio.sleep(0.02)
        job.cancel()
    do(go())
    assert gs.order == ["watchdogs"] and gs.machine.lock


def test_the_lock_follows_the_choice(gs, sleep):
    sleep._lock()
    assert gs.machine.lock
    do(sleep.power_button("off"))
    assert not gs.machine.lock                      # at once
    do(sleep.power_button("sleep"))
    assert gs.machine.lock
    gs.machine.can = False
    sleep._lock()
    assert not gs.machine.lock
    assert helper(gs).state_now() == {"can": False, "button": "sleep", "news": ""}


def test_choosing_sleep_after_an_old_start(gs, sleep):
    gs.machine.can = False
    assert do(sleep.power_button("sleep")) == {"restart": True} and gs.retried == 1
    assert do(sleep.power_button("off")) == {"restart": False} and gs.retried == 1

    def full():
        raise OSError(28, "No space left on device")
    sleep.retry = full
    with pytest.raises(Refused):
        do(sleep.power_button("sleep"))
    assert sleep.state_now()["button"] == "off"


def test_new_is_said_once_and_only_where_it_works(gs, sleep):
    gs.machine.can = False
    assert sleep.state_now()["news"] == ""
    gs.machine.can = True
    assert sleep.state_now()["news"] == "new"
    sleep.seen()
    assert sleep.state_now()["news"] == "" and helper(gs).state_now()["news"] == ""


def test_new_is_not_said_when_the_button_shuts_down(gs, sleep):
    do(sleep.power_button("off"))
    assert sleep.state_now()["news"] == ""


@pytest.mark.parametrize("kept", [None, [], {"button": "x", "failed": "1", "news": 3, "told": 0}])
def test_a_damaged_memory_is_a_new_one(gs, kept):
    State(gs.root / "var/lib/gameshell/helper.json").set("sleep", kept)
    assert helper(gs).state_now() == {"can": True, "button": "sleep", "news": "new"}


def test_the_round_can_set_the_battery(gs, sleep):
    gs.battery(None, usb=1)
    gs.put("run/gs-sleep-test.json", '{"every": 20, "looks": 2}')
    gs.machine.nights = ["clock", "clock"]
    press(sleep)
    assert gs.order.count("alarm 20") == 2 and gs.order.count("sleep") == 2 and gs.order[-1] == "screen on"
    gs.now += 5
    gs.put("run/gs-sleep-test.json", '{"battery": 4}')
    press(sleep)
    assert gs.told[-1]["event"] == "sleep-refused" and gs.told[-1]["why"] == LOST


def test_the_round_can_make_a_wake_fail(gs, sleep):
    """As in a real one, nothing at all is done after it: the note stays, and so does the count."""
    sleep._keep(failed=1)
    gs.put("run/gs-sleep-test.json", '{"every": 20, "looks": 1, "silent": true}')
    gs.machine.nights = ["clock"]
    with pytest.raises(TimeoutError):
        do(asyncio.wait_for(sleep._sleep(), 0.3))
    assert gs.order[-1] == "sleep silent" and gs.note and sleep.memory["failed"] == 1
