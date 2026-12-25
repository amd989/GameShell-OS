"""Deep sleep, the part that touches the hardware and systemd, against folders that stand for /sys and /dev."""
import asyncio
import os
import struct
import subprocess
import sys
import time

import pytest

from gshelper import suspend
from gshelper.suspend import Machine

REPORT, SIGN = 0x01f00110, 0x01f00114
EVENT = "LLHHi"


class GameShell:
    def __init__(self, root):
        self.root, self.commands, self.code = root, [], 0
        self.put("proc/cmdline", "quiet gs.kernel=new clk_ignore_unused gs.sleep=0.1.0 x\n")
        self.put("sys/power/mem_sleep", "s2idle [deep]\n"), self.put("sys/power/state", "")
        self.put("sys/class/rtc/rtc0/since_epoch", "1000\n"), self.put("sys/class/rtc/rtc0/wakealarm", "")
        for n, device in enumerate(("1f00000.rtc", "axp221-pek", "musb-hdrc.1.auto", "serial0-0", "axp20x-battery", "axp20x-usb", "alarmtimer.0.auto")):
            self.put("devices/%s/power/wakeup" % device, "enabled\n")
            self.put("sys/class/wakeup/wakeup%d/name" % n, device)
            (root / ("sys/class/wakeup/wakeup%d/device" % n)).symlink_to(root / "devices" / device)
        (root / "dev").mkdir()
        with open(root / "dev/mem", "wb") as f:
            f.truncate(0x01f01000)

    def put(self, name, value):
        f = self.root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(value)

    def get(self, name):
        return (self.root / name).read_text().strip()

    def register(self, address, value=None):
        with open(self.root / "dev/mem", "r+b") as f:
            f.seek(address)
            if value is None:
                return struct.unpack("<I", f.read(4))[0]
            f.write(struct.pack("<I", value))

    async def run(self, *cmd):
        self.commands.append(" ".join(cmd))
        return self.code, ""


@pytest.fixture
def gs(tmp_path):
    return GameShell(tmp_path)


@pytest.fixture
def machine(gs):
    m = Machine(gs.root, run=gs.run)
    yield m
    m.close()


@pytest.mark.parametrize("cmdline, kinds, can", [
    ("gs.sleep=0.1.0", "s2idle [deep]", True), ("gs.sleep=0.1.0", "[s2idle] deep", True),
    ("gs.kernel=new", "s2idle [deep]", False), ("gs.sleep=0.1.0", "[s2idle]", False), ("gs.sleep=", "[deep]", False)])
def test_only_a_start_with_crust_can_sleep_deeply(gs, machine, cmdline, kinds, can):
    gs.put("proc/cmdline", cmdline + "\n"), gs.put("sys/power/mem_sleep", kinds + "\n")
    assert machine.deep() is can


def test_the_watchdogs_are_off_before_anything_is_stopped(gs, machine, monkeypatch):
    monkeypatch.setattr(suspend, "LATER", 0.05)

    async def go():
        await machine.stop()
        assert gs.commands == ["systemctl service-watchdogs no", "systemctl freeze gs-launcher.service", "systemctl freeze user@1000.service"]
        gs.commands.clear()
        await machine.go_on()
        assert gs.commands == ["systemctl thaw user@1000.service", "systemctl thaw gs-launcher.service"]
        await asyncio.sleep(0.15)                   # what was stopped has to say that it lives first
        assert gs.commands[2:] == ["systemctl service-watchdogs yes"]
    asyncio.run(go())


def test_asleep_again_before_the_watchdogs_are_back(gs, machine, monkeypatch):
    monkeypatch.setattr(suspend, "LATER", 0.05)

    async def go():
        await machine.stop(), await machine.go_on(), await machine.stop()
        await asyncio.sleep(0.15)
        assert "systemctl service-watchdogs yes" not in gs.commands
    asyncio.run(go())


def test_a_systemd_that_does_not_answer(gs, monkeypatch):
    monkeypatch.setattr(suspend, "PATIENCE", 0.05)

    async def stuck(*cmd):
        await asyncio.sleep(10)
    with pytest.raises(OSError):
        asyncio.run(Machine(gs.root, run=stuck).stop())
    asyncio.run(Machine(gs.root, run=stuck).go_on())                # both are tried, and it goes on


def test_a_part_that_is_not_there_need_not_be_stopped(gs, machine):
    gs.code = 1                                     # the plain list runs instead of the launcher, for example
    asyncio.run(machine.stop())
    assert len(gs.commands) == 3


def test_everything_but_button_and_clock_is_taken_off(gs, machine):
    gs.put("devices/axp221-pek/power/wakeup", "disabled\n")
    machine.only_button()
    assert {d.name: gs.get("devices/%s/power/wakeup" % d.name) for d in (gs.root / "devices").iterdir()} == {
        "1f00000.rtc": "enabled", "axp221-pek": "enabled", "musb-hdrc.1.auto": "disabled", "serial0-0": "disabled",
        "axp20x-battery": "disabled", "axp20x-usb": "disabled", "alarmtimer.0.auto": "disabled"}


def test_the_alarm(gs, machine, monkeypatch):
    written = []
    monkeypatch.setattr(machine, "_write", lambda name, text: written.append((name, text)))
    alarm = "sys/class/rtc/rtc0/wakealarm"
    machine.alarm(1800)
    assert written == [(alarm, "0"), (alarm, "2800")] and not machine.rang()          # a new one only after the old one is gone
    gs.put("sys/class/rtc/rtc0/since_epoch", "2700\n")
    assert not machine.rang()
    gs.put("sys/class/rtc/rtc0/since_epoch", "2800\n")
    assert machine.rang()
    written.clear(), machine.alarm(None)
    assert written == [(alarm, "0")] and not machine.rang()


@pytest.mark.parametrize("refused", [False, True])
def test_the_report_comes_right_after_waking(gs, machine, monkeypatch, refused):
    order = []

    def write(name, text):
        order.append((name, text))
        assert gs.register(REPORT) == 0
        if refused and name.endswith("state"):
            raise OSError(16, "Device or resource busy")
    monkeypatch.setattr(machine, "_write", write)
    if refused:
        with pytest.raises(OSError):
            machine.sleep()
    else:
        machine.sleep()
    assert order == [("sys/power/mem_sleep", "deep"), ("sys/power/state", "mem")]
    assert gs.register(REPORT) == 0x600d600d


def test_the_round_can_leave_the_report_out(gs, machine):
    machine.sleep(report=False)
    assert gs.register(REPORT) == 0 and gs.get("sys/power/state") == "mem"


def test_the_sign_is_read_once(gs, machine):
    assert not machine.failed()
    gs.register(SIGN, 0xbad5eeb0)
    assert machine.failed() and gs.register(SIGN) == 0 and not machine.failed()


def test_without_registers_nothing_breaks(gs, machine):
    (gs.root / "dev/mem").unlink()
    machine.report()
    assert not machine.failed()


def key(value, code=116, kind=1):
    return struct.pack(EVENT, 0, 0, kind, code, value)


def test_the_button(gs, machine):
    os.mkfifo(gs.root / "dev/event0")
    (gs.root / "dev/input").mkdir()
    os.rename(gs.root / "dev/event0", gs.root / "dev/input/event0")
    gs.put("sys/class/input/event1/device/name", "something else\n"), gs.put("sys/class/input/event0/device/name", "axp20x-pek\n")
    fd = machine.fileno()
    assert fd is not None and machine.presses() == []
    with open(gs.root / "dev/input/event0", "wb") as f:
        f.write(key(1) + key(0, 0, 0) + key(2) + key(0) + key(1, code=30)), f.flush()
        assert machine.presses() == [1, 0] and machine.presses() == []      # the repeats of a held key are no presses


def test_the_button_is_found_beside_a_keypad_that_goes_away(gs, machine):
    gs.put("sys/class/input/event5/device/name", "axp20x-pek\n"), gs.put("dev/input/event5", "")
    (gs.root / "sys/class/input/event2/device/name").mkdir(parents=True)         # there, and cannot be read
    assert machine.fileno() is not None


def test_no_button_no_presses(gs, machine):
    assert machine.fileno() is None and machine.presses() == []


def test_the_lock_ends_with_the_helper(gs, tmp_path):
    """The real one is systemd's. This one leaves a file while it runs, as systemd keeps the lock."""
    tool = tmp_path / "inhibit"
    tool.write_text('#!/bin/sh\necho "$@" > %s\nshift 4\n"$@"\nrm %s\n' % (tmp_path / "locked", tmp_path / "locked"))
    tool.chmod(0o755)
    program = ("import sys; from pathlib import Path; from gshelper.suspend import Machine; "
               "m = Machine(Path(sys.argv[1]), inhibit=sys.argv[2]); m.take(); m.take(); assert m.holds(); print('ready', flush=True); input()")
    p = subprocess.Popen(["python3", "-c", program, str(gs.root), str(tool)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                         env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)})
    assert p.stdout.readline() == "ready\n"
    until(lambda: (tmp_path / "locked").exists())
    assert (tmp_path / "locked").read_text().split() == ["--what=handle-power-key", "--mode=block", "--who=GameShell", "--why=Sleep", "cat"]
    p.kill(), p.wait()
    until(lambda: not (tmp_path / "locked").exists())


def test_the_lock_can_be_dropped_and_is_missed_when_it_is_gone(gs, tmp_path):
    tool = tmp_path / "inhibit"
    tool.write_text('#!/bin/sh\nshift 4\nexec "$@"\n')
    tool.chmod(0o755)
    m = Machine(gs.root, inhibit=str(tool))
    m.take()
    child = m.child
    m.drop()
    assert child.wait(5) == 0 and not m.holds()
    m.take()
    m.child.kill(), m.child.wait()
    assert not m.holds()                            # systemd was started again, for example
    m.take()
    assert m.holds()
    m.drop()


def until(true):
    for _ in range(300):
        if true():
            return
        time.sleep(0.01)
    raise AssertionError("it did not happen")
