"""Brightness, volume, power light, battery, against folders that stand for /sys."""
import asyncio
import os
import struct
from types import SimpleNamespace

import pytest

from gshelper.power import Power
from gshelper.screen import Screen
from gshelper.server import Refused
from gshelper.state import State
from gshelper.status import Status
from gshelper.system import System
from gshelper.volume import MIDDLE, Volume, level


@pytest.fixture
def sysfs(tmp_path):
    def put(name, value):
        f = tmp_path / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(str(value) + "\n")
        return f
    put("sys/class/backlight/gameshell/brightness", 5), put("sys/class/backlight/gameshell/max_brightness", 9)
    put("sys/class/leds/gameshell:green:power/brightness", 1)
    for n, kind in ((0, "wlan"), (1, "bluetooth")):
        put("sys/class/rfkill/rfkill%d/type" % n, kind), put("sys/class/rfkill/rfkill%d/soft" % n, 0)
    put("sys/class/power_supply/axp20x-battery/present", 1), put("sys/class/power_supply/axp20x-battery/capacity", 70)
    put("sys/class/power_supply/axp20x-battery/status", "Discharging"), put("sys/class/power_supply/axp20x-usb/online", 0)
    put.root = tmp_path
    put.read = lambda name: (tmp_path / name).read_text().strip()
    return put


BRIGHT = "sys/class/backlight/gameshell/brightness"


# ---- what is kept over a restart
def test_state_survives_and_a_damaged_file_is_an_empty_one(tmp_path):
    State(tmp_path / "s.json").set("volume", 4)
    assert State(tmp_path / "s.json").get("volume", 6) == 4
    for bad in (b"", b"{", b"[]", b"\xff", b'{"volume": "loud"}'):
        (tmp_path / "s.json").write_bytes(bad)
        assert State(tmp_path / "s.json").get("volume", 6) == 6
    State(tmp_path / "s.json").set("volume", 3)
    assert not list(tmp_path.glob("*.part"))


# ---- brightness
@pytest.fixture
def screen(sysfs):
    return Screen(State(sysfs.root / "s.json"), sysfs.root)


def test_waking_restores_the_brightness_that_was_set(screen, sysfs):
    screen.brightness(7)
    for to, shown in (("dim", "1"), ("off", "0"), ("on", "7"), ("off", "0"), ("on", "7")):
        screen.screen(to)
        assert sysfs.read(BRIGHT) == shown
    screen.screen("off")
    assert Screen(State(sysfs.root / "s.json"), sysfs.root).brightness() == 7 and sysfs.read(BRIGHT) == "7"


def test_dimming_never_makes_it_brighter(screen, sysfs):
    screen.brightness(1)
    screen.screen("dim")
    assert sysfs.read(BRIGHT) == "1"


def test_first_start_takes_what_is_there(screen):
    assert screen.brightness() == 5


def test_on_a_tv_there_is_no_backlight(sysfs, tmp_path):
    s = Screen(State(tmp_path / "x.json"), tmp_path / "nothing")
    s.screen("off"), s.screen("on")
    with pytest.raises(Refused):
        s.brightness(4)


def test_without_a_launcher_the_screen_is_on(screen, sysfs):
    screen.brightness(7), screen.screen("off"), screen.alone()
    assert sysfs.read(BRIGHT) == "7"


# ---- volume
class Mixer(dict):
    def __call__(self, what, name, *to):
        if name not in self:
            return None
        if what == "cset":
            self[name] = to[0]
        return self[name]


HP, SPEAKER = "Headphone Playback Volume", "Speaker Switch"


@pytest.fixture
def volume(tmp_path):
    m = Mixer({HP: "50", SPEAKER: "on"})
    v = Volume(State(tmp_path / "s.json"), m, keypads=lambda: [], plugged=lambda: False)
    v.said = []
    v.tell = v.said.append
    v.m = m
    return v


def test_nine_steps_of_0_5():
    assert MIDDLE == (0, 10, 30, 45, 55, 65, 78, 88, 93, 98)
    assert [level(p) for p in (0, 1, 20, 21, 50, 51, 70, 85, 90, 95, 96, 100)] == [0, 1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9]


def test_steps_stop_at_both_ends(volume):
    assert volume.volume() == 6
    assert [volume.volume(step=1) for _ in range(4)] == [7, 8, 9, 9]
    assert volume.m[HP] == "62"
    assert [volume.volume(step=-1) for _ in range(10)][-2:] == [0, 0] and volume.m[HP] == "0"


def test_level_is_restored_at_the_start(volume, tmp_path):
    volume.volume(3), volume.headphones(True)
    m = Mixer({HP: "50", SPEAKER: "on"})
    assert Volume(State(tmp_path / "s.json"), m, keypads=lambda: []).volume() == 3 and m == {HP: "28", SPEAKER: "off"}


def test_headphones_only_stays_when_the_kernel_switches_the_speaker_back_on(volume):
    """It does so whenever a plug without a microphone goes in and out again."""
    async def main():
        volume.rescan = 0.02
        volume.headphones(True)
        task = asyncio.create_task(volume.run())
        volume.m[SPEAKER] = "on"
        await asyncio.sleep(0.1)
        task.cancel()
    asyncio.run(main())
    assert volume.m[SPEAKER] == "off"


def test_both_again_does_not_switch_the_speaker_on_while_a_plug_is_in(volume):
    volume.headphones(True)
    volume.plugged = lambda: True
    assert volume.headphones(False) is False and volume.m[SPEAKER] == "off"         # the kernel does it when the plug goes
    volume.headphones(True)
    volume.plugged = lambda: False
    volume.headphones(False)
    assert volume.m[SPEAKER] == "on"


def test_kernel_without_the_speaker_switch(tmp_path):
    v = Volume(State(tmp_path / "s.json"), Mixer({HP: "50"}), keypads=lambda: [])
    with pytest.raises(Refused):
        v.headphones(True)
    assert v.headphones() is False and v.volume(4) == 4


def test_no_sound_chip(tmp_path):
    v = Volume(State(tmp_path / "s.json"), Mixer(), keypads=lambda: [])
    with pytest.raises(Refused):
        v.volume(4)


def press(code, *values):
    return b"".join(struct.pack("LLHHi", 0, 0, 1, code, v) for v in values)


def test_volume_keys_work_while_a_game_has_the_keypad(volume, tmp_path):
    """Keypad plus and minus are Shift+START and Shift+SELECT. Reading along takes nothing away from the game."""
    async def main():
        os.mkfifo(tmp_path / "keys")
        w = os.open(tmp_path / "keys", os.O_RDWR)
        volume.keypads = lambda: [tmp_path / "keys"]
        task = asyncio.create_task(volume.run())
        await asyncio.sleep(0.05)
        os.write(w, press(78, 1, 0) + press(78, 1, 2, 2, 0) + press(30, 1, 0))      # twice, the second time held
        await asyncio.sleep(0.05)
        assert volume.volume() == 9
        os.write(w, press(74, 1, 0) + b"\0\0\0")                                    # and half an event
        await asyncio.sleep(0.05)
        assert volume.volume() == 8
        task.cancel()
    asyncio.run(main())
    assert volume.said[-1] == {"event": "volume", "value": 8}


def test_keypad_that_is_plugged_in_later(volume, tmp_path):
    async def main():
        volume.rescan = 0.02
        task = asyncio.create_task(volume.run())
        await asyncio.sleep(0.05)
        os.mkfifo(tmp_path / "keys")
        w = os.open(tmp_path / "keys", os.O_RDWR)
        volume.keypads = lambda: [tmp_path / "keys"]
        await asyncio.sleep(0.1)
        os.write(w, press(74, 1, 0))
        await asyncio.sleep(0.05)
        task.cancel()
    asyncio.run(main())
    assert volume.volume() == 5


# ---- battery, light, airplane mode
@pytest.fixture
def power(sysfs):
    p = Power(State(sysfs.root / "s.json"), sysfs.root, run=lambda *c: p.ran.append(c))
    p.ran, p.said = [], []
    p.tell = p.said.append
    return p


def battery(sysfs, capacity, status="Discharging", present=1, usb=0):
    b = "sys/class/power_supply/axp20x-"
    sysfs(b + "battery/capacity", capacity), sysfs(b + "battery/status", status), sysfs(b + "battery/present", present), sysfs(b + "usb/online", usb)


def test_battery(power, sysfs):
    assert power.battery() == {"battery": 70, "charging": False, "usb": False}
    battery(sysfs, 30, "Charging", usb=1)
    assert power.battery() == {"battery": 30, "charging": True, "usb": True}


def test_no_battery_is_not_an_empty_battery(power, sysfs):
    """As on the owner's GameShell: PRESENT is 0, and the driver still says "Charging"."""
    battery(sysfs, 0, "Charging", present=0, usb=1)
    assert power.battery() == {"battery": None, "charging": False, "usb": True}
    power.look()
    assert not power.ran and not power.said


@pytest.mark.parametrize("capacity, status, off", [(2, "Discharging", True), (0, "Discharging", True), (3, "Discharging", False), (2, "Charging", False)])
def test_empty_battery_switches_off(power, sysfs, capacity, status, off):
    battery(sysfs, capacity, status)
    power.look()
    assert bool(power.ran) == off and (not off or power.ran == [("systemctl", "poweroff")])


def test_an_empty_battery_does_not_matter_at_the_charger(power, sysfs):
    """Worn out, or too warm: the charger has stopped, and the driver says "Not charging"."""
    battery(sysfs, 1, "Not charging", usb=1)
    power.look()
    assert not power.ran


def test_low_battery_is_said_once_for_each_step(power, sysfs):
    for c in (11, 9, 9, 8, 4, 4, 3):
        battery(sysfs, c)
        power.look()
    assert [e["value"] for e in power.said] == [10, 5] and power.urgent
    battery(sysfs, 4, "Charging", usb=1)
    power.look()
    assert not power.urgent
    battery(sysfs, 4)
    power.look()
    assert [e["value"] for e in power.said] == [10, 5, 5]


def test_light(power, sysfs):
    light = lambda t: power.lit(t)
    assert all(light(t / 10) for t in range(40))
    power.light("blink")
    assert [light(t) for t in (0.0, 0.3, 0.5, 1.9, 2.1, 2.5)] == [True, True, False, False, True, False]
    power.urgent = True
    assert [light(t) for t in (0.0, 0.2, 0.3, 0.5)] == [True, True, False, True]
    power.urgent = False
    power.light("off")
    assert not light(0)


def test_without_a_launcher_the_light_is_on(power):
    power.light("off"), power.alone()
    assert power.lit(1.0)


def test_status_is_told_when_it_changes(power, volume, sysfs):
    s = Status(volume, power, SimpleNamespace(strength=lambda: 70), sysfs.root)
    said = []
    s.tell = said.append
    assert s.status() == {"battery": 70, "charging": False, "usb": False, "volume": 78, "wifi": 70, "bluetooth": True, "airplane": False}
    s.look(), s.look()
    sysfs("sys/class/rfkill/rfkill1/soft", 1)
    s.look()
    assert [e["bluetooth"] for e in said] == [True, False] and said[0]["event"] == "status"


def test_airplane_mode(power, sysfs):
    assert power.airplane() is False
    assert power.airplane(True) is True and sysfs.read("sys/class/rfkill/rfkill0/soft") == sysfs.read("sys/class/rfkill/rfkill1/soft") == "1"
    assert power.airplane(False) is False
    sysfs("sys/class/rfkill/rfkill1/soft", 1)           # only Bluetooth is off: that is not airplane mode
    assert power.airplane() is False


def test_switching_off(power):
    power.power("off"), power.power("reboot")
    assert power.ran == [("systemctl", "poweroff"), ("systemctl", "reboot")]


# ---- system
def test_timezone(tmp_path):
    z = tmp_path / "usr/share/zoneinfo"
    (z / "Europe").mkdir(parents=True), (tmp_path / "etc").mkdir()
    (z / "Europe/Paris").write_bytes(b"TZif2"), (z / "zone.tab").write_text("no zone")
    s = System(State(tmp_path / "s.json"), tmp_path)
    assert s.timezone("Europe/Paris") == "Europe/Paris" and os.readlink(tmp_path / "etc/localtime") == "/usr/share/zoneinfo/Europe/Paris"
    assert (tmp_path / "etc/timezone").read_text() == "Europe/Paris\n"
    for bad in ("Europe", "zone.tab", "../../etc/passwd", "/etc/passwd", "", "Europe/Paris/..", "Nowhere"):
        with pytest.raises(Refused):
            s.timezone(bad)
    assert os.readlink(tmp_path / "etc/localtime").endswith("Europe/Paris")


def test_notices_can_be_switched_off(power, sysfs):
    assert power.notices() is True and power.notices(False) is False
    battery(sysfs, 4)
    power.look()
    assert not power.said and power.urgent                      # no message; the light still blinks
    battery(sysfs, 1)
    power.look()
    assert power.ran                                            # and it is still switched off before it is empty


# ---- asleep, and a refusal to sleep
def test_the_light_hurries_for_a_moment(sysfs):
    power = Power(State(sysfs.root / "s.json"), sysfs.root)
    shown = []
    power._show = shown.append

    async def go():
        job = asyncio.create_task(power.run_light())
        await asyncio.sleep(0.05)
        power.hurry(0.6)                            # at once, not at the next look a second later
        await asyncio.sleep(0.9)
        job.cancel()
    asyncio.run(go())
    changes = [a for a, b in zip(shown, shown[1:]) if a != b]
    assert len(changes) >= 2 and shown[-1] is True


def test_asleep_the_light_is_on_and_the_battery_is_not_ours(sysfs):
    said, power = [], Power(State(sysfs.root / "s.json"), sysfs.root, run=lambda *cmd: said.append(cmd))
    power.tell, power.asleep = said.append, True
    power.light("off")
    sysfs("sys/class/power_supply/axp20x-battery/capacity", 1)
    power.look()                                    # Sleep looks after it, and ends the game properly
    assert said == [] and all(power.lit(t / 10) for t in range(30))
    power.asleep = False
    power.look()
    assert ("systemctl", "poweroff") in said
