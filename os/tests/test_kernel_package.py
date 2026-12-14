from conftest import RELEASE, run

WANTED = ["SUN4I_GPADC", "EXFAT_FS", "ZRAM", "INPUT_UINPUT", "USB_CONFIGFS", "USB_CONFIGFS_ECM",
          "USB_CONFIGFS_RNDIS", "DRM_ITE_IT66121", "DRM_DISPLAY_CONNECTOR", "I2C_CHARDEV", "LEDS_TRIGGER_TIMER",
          "USER_NS", "IPC_NS", "SECCOMP_FILTER", "SYSVIPC", "POSIX_MQUEUE"]


def test_kernel_options(kernel_config):
    missing = [o for o in WANTED if kernel_config.get("CONFIG_" + o) not in ("y", "m")]
    assert missing == []


def test_two_kernels_can_coexist(kernel_deb):
    files = [l.split(None, 5)[5] for l in run("dpkg-deb", "-c", kernel_deb).splitlines()]
    files = [f for f in files if not f.split(" -> ")[0].endswith("/")]
    assert files and [f for f in files if RELEASE not in f] == []


def test_dtb_has_thermal_zone(kernel_tree):
    dtb = kernel_tree / "usr/lib/gs-kernel" / RELEASE / "lcd.dtb"
    assert "cpu-thermal" in run("dtc", "-q", "-I", "dtb", "-O", "dts", dtb)
