import pytest

import re

from conftest import RELEASE, SRC, run

WANTED = ["SUN4I_GPADC", "EXFAT_FS", "ZRAM", "INPUT_UINPUT", "USB_CONFIGFS", "USB_CONFIGFS_ECM",
          "USB_CONFIGFS_RNDIS", "DRM_ITE_IT66121", "DRM_DISPLAY_CONNECTOR", "I2C_CHARDEV", "LEDS_TRIGGER_TIMER",
          "USER_NS", "IPC_NS", "SECCOMP_FILTER", "LOGO_LINUX_CLUT224", "USB_CONFIGFS_NCM", "HZ_1000", "SYSVIPC", "POSIX_MQUEUE"]


def test_kernel_options(kernel_config):
    missing = [o for o in WANTED if kernel_config.get("CONFIG_" + o) not in ("y", "m")]
    assert missing == []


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


def test_the_display_engine_enlarges_with_sharp_pixels():
    """Every phase of the scaler takes the source pixel only: the menu on a TV keeps its pixels (patch 0008)."""
    patch = (SRC / "kernel/patches/0008-sun4i-frontend-sharp-pixels.patch").read_text()
    kept = lambda name: re.findall(r"0x[0-9a-f]{8}", "".join(
        l for l in re.search(name + r"\[\d+\] = \{(.*?)\};", patch, re.S)[1].splitlines() if not l.startswith("-")))
    assert kept("vert_coef") == ["0x00004000"] * 32
    assert kept("horz_coef") == ["0x40000000", "0x00000000"] * 32
