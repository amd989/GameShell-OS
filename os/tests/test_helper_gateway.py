"""Network over the USB cable: the gadget, and which way leads to the internet."""
import asyncio
import os
import shutil
from types import SimpleNamespace

import pytest

from conftest import SRC
from gshelper import usbnet
from gshelper.gateway import Gateway
from gshelper.server import Refused


# ---- the gadget. A folder stands for configfs: there, rmdir also removes a folder that has only its own files in it
@pytest.fixture
def gadget(tmp_path):
    class G:
        config, udc, removed = tmp_path / "usb_gadget", tmp_path / "udc", []

        def rmdir(self, p):
            assert not [x for x in os.scandir(p) if x.is_symlink()], "%s is still used" % p
            mine = [x.name for x in os.scandir(p) if x.is_dir() and x.name not in ("strings", "configs", "functions", "os_desc", "interface.ncm")]
            assert not mine, (p, mine)
            self.removed.append(str(p))
            shutil.rmtree(p)

        def up(self): usbnet.up(self.config, self.udc, "08:e9:f6:bb:6e:ac", self.rmdir)

        def down(self): usbnet.down(self.config, self.rmdir)
    g = G()
    g.config.mkdir(), (g.udc / "musb-hdrc.2.auto").mkdir(parents=True)
    return g


def test_gadget_is_made(gadget):
    gadget.up()
    g = gadget.config / "gameshell"
    read = lambda n: (g / n).read_text()
    assert read("UDC") == "musb-hdrc.2.auto" and read("configs/c.1/MaxPower") == "500"
    assert (g / "configs/c.1/ncm.usb0").resolve() == (g / "functions/ncm.usb0").resolve() and (g / "os_desc/c.1").is_symlink()
    here, there = read("functions/ncm.usb0/dev_addr"), read("functions/ncm.usb0/host_addr")
    assert here != there and all(int(a[:2], 16) & 3 == 2 for a in (here, there))           # addresses of our own making, always the same for this GameShell
    assert read("os_desc/use") == "1" and read("os_desc/qw_sign") == "MSFT100" and read("functions/ncm.usb0/os_desc/interface.ncm/compatible_id") == "WINNCM"


def test_gadget_is_taken_down_whole(gadget):
    gadget.up(), gadget.down()
    assert not (gadget.config / "gameshell").exists() and gadget.removed[-1].endswith("gameshell")
    gadget.down()                                   # nothing there


def test_half_a_gadget_is_left_from_before(gadget):
    (gadget.config / "gameshell/functions/ncm.usb0").mkdir(parents=True)
    (gadget.config / "gameshell/strings/0x409").mkdir(parents=True)
    gadget.up()
    assert (gadget.config / "gameshell/UDC").read_text() == "musb-hdrc.2.auto"


def test_without_a_usb_port(gadget):
    shutil.rmtree(gadget.udc)
    with pytest.raises(SystemExit):
        gadget.up()
    assert not (gadget.config / "gameshell").exists()


def test_addresses_are_handed_out_but_no_way_to_the_internet():
    """The PC must not send its own traffic to the GameShell."""
    unit = (SRC / "launcher/files/usr/lib/systemd/system/gs-usb-network.service").read_text()
    line = next(l for l in unit.splitlines() if l.startswith("ExecStart="))
    assert "--interface=usb0" in line and "--port=0" in line and "--dhcp-option=3 " in line + " " and "--dhcp-option=6 " in line + " " and "192.168.10.2" in line
    assert "ConditionPathExistsGlob=/sys/class/udc/*" in unit


# ---- the gateway
class Runs:
    def __init__(self):
        self.commands, self.usb, self.wifi, self.there = [], False, True, True

    async def __call__(self, *cmd):
        c = " ".join(cmd)
        self.commands.append(c)
        if c == "ip -4 route show default":
            return 0, ("default via 192.168.10.23 dev usb0 metric 50 \n" if self.usb else "") + ("default via 192.168.1.1 dev wlan0 proto dhcp metric 600 \n" if self.wifi else "")
        if c.startswith("ip route replace"):
            self.usb = True
        if c.startswith("ip route del"):
            self.usb = False
        if c.startswith("ip -4 neigh"):
            return 0, "192.168.10.23 lladdr 4a:e9:f6:bb:6e:ac REACHABLE \n" if self.there else "192.168.10.23 FAILED \n"
        return 0, ""


@pytest.fixture
def gw(tmp_path):
    (tmp_path / "sys/class/udc/x").mkdir(parents=True), (tmp_path / "run/gs-usb-network").mkdir(parents=True), (tmp_path / "etc").mkdir()
    g = Gateway(SimpleNamespace(strength=lambda: 80), Runs(), tmp_path)
    g.poke, g.patience = lambda address: None, 0.05
    g.cable = lambda on: (tmp_path / "sys/class/udc/x/state").write_text("configured\n" if on else "not attached\n")
    g.lease = tmp_path / "run/gs-usb-network/leases"
    g.lease.write_text("1797283039 4a:e9:f6:bb:6e:ac 192.168.10.23 PC 01:4a\n")
    g.resolv = tmp_path / "etc/resolv.conf"
    g.resolv.write_text("nameserver 192.168.1.1\n")
    g.cable(True)
    return g


def do(x):
    return asyncio.run(x)


def changes(g):
    return [c for c in g.run.commands if c.startswith("ip route")]


def test_what_is_in_use(gw):
    assert do(gw.gateway()) == {"active": "wifi", "address": "192.168.1.1"}
    gw.run.wifi = False
    assert do(gw.gateway()) == {"active": None, "address": None}


def test_over_the_cable(gw):
    """The way over Wi-Fi is not touched: it is only used less."""
    assert do(gw.gateway("usb")) == {"active": "usb", "address": "192.168.10.23"}
    assert changes(gw) == ["ip route replace default via 192.168.10.23 dev usb0 metric 50"]
    assert do(gw.gateway("wifi")) == {"active": "wifi", "address": "192.168.1.1"} and changes(gw)[-1] == "ip route del default dev usb0"


def test_a_computer_that_does_not_answer_changes_nothing(gw):
    gw.run.there = False
    with pytest.raises(Refused, match="does not answer"):
        do(gw.gateway("usb"))
    assert changes(gw) == []


def test_no_cable(gw):
    gw.cable(False)
    with pytest.raises(Refused, match="USB cable"):
        do(gw.gateway("usb"))
    (gw.root / "sys/class/udc/x/state").unlink()
    with pytest.raises(Refused, match="USB cable"):
        do(gw.gateway("usb"))


def test_a_computer_without_an_address_from_us(gw):
    """Set by hand, as 0.5 wanted it: 192.168.10.2."""
    gw.lease.unlink()
    do(gw.gateway("usb"))
    assert "ip route replace default via 192.168.10.2 dev usb0 metric 50" in gw.run.commands


def test_wifi_that_is_not_connected(gw):
    gw.run.wifi, gw.run.usb, gw.wifi.strength = False, True, lambda: None
    with pytest.raises(Refused, match="Wi-Fi is not connected"):
        do(gw.gateway("wifi"))
    assert changes(gw) == []                        # the cable stays in use


def test_names_need_somebody_to_ask(gw):
    """Without Wi-Fi nobody has told us a name server."""
    do(gw.gateway("usb"))
    assert gw.resolv.read_text() == "nameserver 192.168.1.1\n"
    gw.resolv.write_text("# nothing\n")
    do(gw.gateway("usb"))
    assert "nameserver 192.168.10.23\n" in gw.resolv.read_text()


def test_clear(gw):
    do(gw.gateway("usb"))
    assert do(gw.clear()) == {"active": "wifi", "address": "192.168.1.1"}
    assert do(gw.clear()) == {"active": "wifi", "address": "192.168.1.1"} and len(changes(gw)) == 2


def test_an_update_over_the_cable_does_not_cut_itself_off():
    assert "restart gs-usb-network" not in (SRC / "launcher/postinst").read_text()
