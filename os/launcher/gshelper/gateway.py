"""Network gateway switch: does the way to the internet lead over Wi-Fi, or over the USB cable and the computer there?"""
import asyncio
import re
import socket
from pathlib import Path

from gshelper.server import OneOf, Refused, command
from gshelper.updates import _run

BY_HAND = "192.168.10.2"                            # what 0.5 expected the computer to have


def _poke(address):
    """Any packet makes Linux look for the other side. An answer to ping is not asked for: Windows gives none."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.sendto(b"?", (address, 9))
        except OSError:
            pass


class Gateway:
    def __init__(self, wifi, run=_run, root=Path("/")):
        self.wifi, self.run, self.root, self.tell = wifi, run, root, lambda e: None
        self.poke, self.patience = _poke, 2.0

    async def _now(self):
        """The way with the lowest metric is the one in use; the first in the list."""
        out = (await self.run("ip", "-4", "route", "show", "default"))[1]
        ways = re.findall(r"^default via (\S+) dev (\S+)(?:.* metric (\d+))?", out, re.M)
        if not ways:
            return {"active": None, "address": None}
        address, device, _ = min(ways, key=lambda w: int(w[2] or 0))
        return {"active": "usb" if device == "usb0" else "wifi", "address": address}

    def _cable(self):
        try:
            return any(f.read_text().strip() == "configured" for f in (self.root / "sys/class/udc").glob("*/state"))
        except OSError:
            return False

    async def _computer(self):
        """Its address, if it is there."""
        try:
            known = [l.split()[2] for l in (self.root / "run/gs-usb-network/leases").read_text().splitlines()]
        except (OSError, IndexError):
            known = []
        for address in [*reversed(known), BY_HAND]:
            self.poke(address)
            for _ in range(10):
                await asyncio.sleep(self.patience / 10)
                out = (await self.run("ip", "-4", "neigh", "show", address, "dev", "usb0"))[1]
                if "lladdr" in out and "FAILED" not in out:
                    return address
        return None

    @command("gateway", to=OneOf("usb", "wifi"))
    async def gateway(self, to=None):
        if to == "usb":
            await self._over_usb()
        elif to == "wifi":
            if self.wifi.strength() is None:
                raise Refused("Wi-Fi is not connected")
            return await self.clear()
        return await self._now()

    async def _over_usb(self):
        if not self._cable():
            raise Refused("There is no computer at the USB cable.")
        address = await self._computer()
        if not address:
            raise Refused("The computer at the USB cable does not answer.")
        # less than the 600 of Wi-Fi, so it comes first; the other way stays for when this one is gone
        await self.run("ip", "route", "replace", "default", "via", address, "dev", "usb0", "metric", "50")
        f = self.root / "etc/resolv.conf"
        try:
            if not re.search(r"^nameserver", f.read_text(), re.M):
                f.write_text("# by the network gateway switch\nnameserver %s\nnameserver 1.1.1.1\n" % address)
        except OSError:
            pass

    @command("gateway-clear")
    async def clear(self):
        if "dev usb0" in (await self.run("ip", "-4", "route", "show", "default"))[1]:
            await self.run("ip", "route", "del", "default", "dev", "usb0")
        return await self._now()
