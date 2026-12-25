import pytest

import re
import sys
from pathlib import Path

from conftest import RELEASE, SRC, VERSIONS, run

WANTED = ["SUN4I_GPADC", "EXFAT_FS", "ZRAM", "INPUT_UINPUT", "USB_CONFIGFS", "USB_CONFIGFS_ECM",
          "USB_CONFIGFS_RNDIS", "DRM_ITE_IT66121", "DRM_DISPLAY_CONNECTOR", "I2C_CHARDEV", "LEDS_TRIGGER_TIMER",
          "USER_NS", "IPC_NS", "SECCOMP_FILTER", "LOGO_LINUX_CLUT224", "USB_CONFIGFS_NCM", "HZ_1000", "SYSVIPC", "POSIX_MQUEUE",
          "CPU_FREQ_GOV_POWERSAVE", "CPU_FREQ_GOV_PERFORMANCE"]


def test_kernel_options(kernel_config):
    missing = [o for o in WANTED if kernel_config.get("CONFIG_" + o) not in ("y", "m")]
    assert missing == []


def test_the_clock_can_wake_it(kernel_config):
    """gshelper/suspend.py sets the alarm through /sys/class/rtc/rtc0. Without this there is no wakealarm there, and no Sleep."""
    assert kernel_config.get("CONFIG_RTC_INTF_SYSFS") == "y"


def test_one_logo_only(kernel_config):
    assert [o for o in ("LOGO_LINUX_MONO", "LOGO_LINUX_VGA16") if kernel_config.get("CONFIG_" + o)] == []


def test_two_kernels_can_coexist(kernel_deb):
    files = [l.split(None, 5)[5] for l in run("dpkg-deb", "-c", kernel_deb).splitlines()]
    files = [f for f in files if not f.split(" -> ")[0].endswith("/")]
    assert files and [f for f in files if RELEASE not in f] == []


@pytest.mark.parametrize("tree", ["lcd", "hdmi"])
def test_speaker_can_be_switched_off(kernel_tree, tree):
    """For headphones with a microphone, which the board cannot notice."""
    dtb = kernel_tree / "usr/lib/gs-kernel" / RELEASE / (tree + ".dtb")
    assert 'simple-audio-card,pin-switches = "Speaker"' in run("dtc", "-q", "-I", "dtb", "-O", "dts", dtb)


def test_sound_over_hdmi_is_only_in_the_tv_tree(kernel_tree):
    """A card of its own, from the processor's I2S port to the HDMI chip."""
    lcd, hdmi = (run("dtc", "-q", "-I", "dtb", "-O", "dts", kernel_tree / "usr/lib/gs-kernel" / RELEASE / (t + ".dtb")) for t in ("lcd", "hdmi"))
    assert "sound-hdmi {" in hdmi and "i2s@1c22000 {" in hdmi and "sound-hdmi" not in lcd


def test_dtb_has_thermal_zone(kernel_tree):
    dtb = kernel_tree / "usr/lib/gs-kernel" / RELEASE / "lcd.dtb"
    assert "cpu-thermal" in run("dtc", "-q", "-I", "dtb", "-O", "dts", dtb)


def tree(kernel_tree, name):
    return run("dtc", "-q", "-I", "dtb", "-O", "dts", kernel_tree / "usr/lib/gs-kernel" / RELEASE / (name + ".dtb"))


@pytest.mark.parametrize("name", ["lcd", "hdmi"])
def test_the_green_light_stays_on_asleep(kernel_tree, name):
    assert "retain-state-suspended;" in tree(kernel_tree, name).split("led-power {")[1].split("};")[0]


BUTTON = Path("/work/os/linux-%s/drivers/input/misc/axp20x-pek.o" % VERSIONS["KERNEL_VERSION"])


@pytest.mark.skipif(not BUTTON.exists(), reason="this kernel was not built here")
def test_a_press_on_the_way_down_keeps_it_awake():
    """The driver alone only notes the key: the GameShell would sleep on, and wake by itself at the next look at the battery."""
    assert "pm_wakeup_dev_event" in run("arm-linux-gnueabihf-nm", "-u", BUTTON)


@pytest.mark.parametrize("name", ["lcd", "hdmi"])
def test_faster_speeds_are_off_until_asked_for(kernel_tree, name):
    opps = {int(hz): body for hz, body in re.findall(r"opp-(\d+) \{(.*?)\};", tree(kernel_tree, name).split("opp-table-cpu {")[1].split("\n\t};")[0], re.S)}
    volts = {hz // 10**6: int(re.search(r"opp-microvolt = <(0x[0-9a-f]+)>", b)[1], 16) for hz, b in opps.items()}
    assert {m: v for m, v in volts.items() if m > 1008} == {1104: 1320000, 1200: 1320000, 1296: 1400000, 1392: 1400000}
    assert volts[1008] == 1200000 and {hz // 10**6 for hz, b in opps.items() if "turbo-mode" in b} == {1104, 1200, 1296, 1392}


@pytest.mark.parametrize("name", ["lcd", "hdmi"])
def test_slowing_down_starts_with_the_faster_speeds(kernel_tree, name):
    """At 70 °C only the four new steps; at 75 °C as before, counted from 1008 MHz."""
    zone = tree(kernel_tree, name).split("cpu-thermal {")[1]
    maps, trips = zone.split("trips {")[0], zone.split("trips {")[1]
    trip = {re.search(r"phandle = <(\w+)>", b)[1]: int(re.search(r"temperature = <(\w+)>", b)[1], 16) for b in re.findall(r"cpu[\w-]+ \{(.*?)\};", trips, re.S) if "passive" in b}
    limits = {}
    for body in re.findall(r"map[\w-]+ \{(.*?)\};", maps, re.S):
        t = re.search(r"trip = <(\w+)>", body)[1]
        if t in trip:
            cells = re.search(r"cooling-device = <(.*?)>", body)[1].split()
            limits[trip[t]] = {(int(a, 16), int(b, 16)) for a, b in zip(cells[1::3], cells[2::3])}
    assert limits == {70000: {(0xffffffff, 4)}, 75000: {(4, 0xffffffff)}}


def test_a_cooler_tree_for_trying_it(kernel_tree, tmp_path):
    source = kernel_tree / "usr/lib/gs-kernel" / RELEASE / "lcd.dtb"
    run(sys.executable, SRC / "probes/cool_tree.py", source, tmp_path / "cool.dtb")
    old, new = (run("dtc", "-q", "-I", "dtb", "-O", "dts", f).splitlines() for f in (source, tmp_path / "cool.dtb"))
    changed = [(int(a.split("<")[1][:-2], 16), int(b.split("<")[1][:-2], 16)) for a, b in zip(old, new) if a != b]
    assert len(old) == len(new) and sorted(changed) == [(70000, 45000), (75000, 50000), (85000, 60000)]


def test_the_display_engine_enlarges_with_sharp_pixels():
    """Every phase of the scaler takes the source pixel only: the menu on a TV keeps its pixels (patch 0008)."""
    patch = (SRC / "kernel/patches/0008-sun4i-frontend-sharp-pixels.patch").read_text()
    kept = lambda name: re.findall(r"0x[0-9a-f]{8}", "".join(
        l for l in re.search(name + r"\[\d+\] = \{(.*?)\};", patch, re.S)[1].splitlines() if not l.startswith("-")))
    assert kept("vert_coef") == ["0x00004000"] * 32
    assert kept("horz_coef") == ["0x40000000", "0x00000000"] * 32
