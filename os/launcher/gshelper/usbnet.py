"""Shows the GameShell to a computer at its USB port as a network card. The kind is NCM: Linux, macOS and Windows 11 know it
without a driver. Linux builds it from folders in configfs."""
import os
import sys
from pathlib import Path

CONFIG, UDC, NAME = Path("/sys/kernel/config/usb_gadget"), Path("/sys/class/udc"), "gameshell"


def _addresses(wifi):
    """Two of our own making for the two ends of the cable, always the same, so that a computer knows us again."""
    tail = wifi.lower().split(":")[1:]
    return ":".join(["4a", *tail]), ":".join(["4e", *tail])


def up(config, udc, wifi, rmdir=os.rmdir):
    ports = sorted(p.name for p in udc.glob("*"))
    if not ports:
        sys.exit("There is no USB port for this.")
    down(config, rmdir)
    g = config / NAME

    def put(name, value):
        (g / name).parent.mkdir(parents=True, exist_ok=True)
        (g / name).write_text(value)
    g.mkdir()
    put("idVendor", "0x1d6b"), put("idProduct", "0x0104"), put("bcdUSB", "0x0200")           # the Linux Foundation's, for gadgets
    put("strings/0x409/manufacturer", "GameShell OS"), put("strings/0x409/product", "GameShell"), put("strings/0x409/serialnumber", wifi.replace(":", ""))
    here, there = _addresses(wifi)
    put("functions/ncm.usb0/dev_addr", here), put("functions/ncm.usb0/host_addr", there)
    # this is how Windows recognises the kind
    put("os_desc/use", "1"), put("os_desc/b_vendor_code", "0xcd"), put("os_desc/qw_sign", "MSFT100")
    put("functions/ncm.usb0/os_desc/interface.ncm/compatible_id", "WINNCM")
    put("configs/c.1/strings/0x409/configuration", "network"), put("configs/c.1/MaxPower", "500")
    (g / "configs/c.1/ncm.usb0").symlink_to(g / "functions/ncm.usb0")
    (g / "os_desc/c.1").symlink_to(g / "configs/c.1")
    put("UDC", ports[0])


def down(config, rmdir=os.rmdir):
    """Also what is left of one that was never finished. The order is the kernel's."""
    g = config / NAME
    if not g.exists():
        return
    try:
        (g / "UDC").write_text("\n")
    except OSError:                                 # it was not in use
        pass
    for link in [*g.glob("os_desc/*"), *g.glob("configs/*/*")]:
        if link.is_symlink():
            link.unlink()
    for pattern in ("configs/*/strings/*", "configs/*", "functions/*", "strings/*"):
        for p in g.glob(pattern):
            if p.is_dir():
                rmdir(p)
    rmdir(g)


def main(argv):
    if argv == ["down"]:
        return down(CONFIG)
    chip = next(iter(sorted(Path("/sys/class/ieee80211").glob("phy*/macaddress"))), None)
    up(CONFIG, UDC, chip.read_text().strip() if chip else "00:00:00:00:00:01")
