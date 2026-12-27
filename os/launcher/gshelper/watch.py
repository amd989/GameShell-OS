"""Is the Wi-Fi link alive? It can die without a word: the chip and NetworkManager go on saying "connected", no answer comes any
more, and an hour later the address runs out. So the router is asked twice a minute. When it stays silent, what can be seen of the
link goes into the journal, without names and addresses, and the connection is made again."""
import asyncio
import logging
import socket
import struct
import time
from pathlib import Path

from gshelper.bus import Failed
from gshelper.server import Refused
from gshelper.updates import _run

log = logging.getLogger("helper")
DEVICE = "wlan0"
EVERY = 30                                          # seconds between two looks
MISSED = 4, 20, 60                                  # looks without an answer before the first try, the second, and all others
COUNTERS = "rx_packets", "tx_packets", "tx_errors", "tx_dropped"
STATION = "signal", "tx bitrate", "rx bitrate", "tx failed", "inactive time", "connected time", "power save"      # nothing else of what iw says: it has addresses
ARP, ALL = 0x0806, 0x0003
KINDS = {0: "to us", 1: "broadcast", 2: "multicast"}                # Linux' PACKET_HOST and so on


def _open(device, protocol):
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0)
    try:
        s.setblocking(False)
        s.bind((device, protocol))
    except OSError:
        s.close()
        raise
    return s


async def ask(router, own, device=DEVICE, wait=1.0):
    """Does the router answer? By ARP, which none can refuse, and not through Linux' list of neighbours: that remembers."""
    loop, router = asyncio.get_running_loop(), socket.inet_aton(router)
    with _open(device, ARP) as s:
        mac = s.getsockname()[4]
        question = b"\xff" * 6 + mac + struct.pack("!HHHBBH", ARP, 1, 0x0800, 6, 4, 1) + mac + socket.inet_aton(own) + bytes(6) + router
        for _ in range(3):                          # one is easily lost
            try:
                async with asyncio.timeout(wait):
                    await loop.sock_sendall(s, question)
                    while True:
                        a = await loop.sock_recv(s, 100)
                        if a[:6] == mac and a[20:22] == b"\0\2" and a[28:32] == router:         # to us: what it tells everybody proves little
                            return True
            except TimeoutError:
                pass
    return False


async def listen(device=DEVICE, seconds=20.0):
    """How much comes in, by whom it is for. Each kind has a key of its own, so one may still work when the other does not."""
    loop, heard = asyncio.get_running_loop(), dict.fromkeys(KINDS.values(), 0)
    with _open(device, ALL) as s:
        try:
            async with asyncio.timeout(seconds):
                while True:
                    _, sender = await loop.sock_recvfrom(s, 1)
                    if sender[2] in KINDS:
                        heard[KINDS[sender[2]]] += 1
        except TimeoutError:
            return heard


class Watch:
    def __init__(self, wifi, power, run=_run, root=Path("/"), ask=ask, listen=listen):
        self.wifi, self.power, self.run, self.root, self.ask, self.listen, self.every = wifi, power, run, root, ask, listen, EVERY
        self._begin(None)

    def _begin(self, connection):
        self.connection, self.router, self.own = connection, None, "0.0.0.0"
        self.missed, self.tries, self.good, self.then = 0, 0, time.monotonic(), self._counters()

    def _counters(self):
        found = {}
        for name in COUNTERS:
            try:
                found[name] = int((self.root / "sys/class/net" / DEVICE / "statistics" / name).read_text())
            except (OSError, ValueError):
                pass
        try:
            for line in (self.root / "proc/interrupts").read_text().splitlines():
                w = line.split()
                if w and w[-1] == "sunxi-mmc":      # the card's, and the Wi-Fi chip's
                    found["irq " + w[0].strip(":")] = sum(int(x) for x in w[1:] if x.isdigit())
        except OSError:
            pass
        return found

    def _where(self):
        """The router and our own address. Once the address has run out nobody knows the router any more, so it is remembered."""
        mirror = self.wifi.mirror
        ip = mirror.get(self.wifi._device()[1].get("Ip4Config"), "IP4Config")
        self.router = ip.get("Gateway") or self.router
        self.own = (ip.get("AddressData") or [{}])[0].get("address", "0.0.0.0")

    async def _answers(self):
        try:
            return await self.ask(self.router, self.own)
        except OSError:                             # it could not even be sent
            return False

    async def look(self):
        connection = self.wifi._active()[0]
        if self.power.asleep or not connection or self.wifi.job.task:
            self._begin(None)
            return
        if connection != self.connection:
            self._begin(connection)
        self._where()
        if not self.router:                         # a network without a way out
            return
        if await self._answers():
            self._well("the router answers again")
            return
        self.missed += 1
        if self.missed >= MISSED[min(self.tries, len(MISSED) - 1)]:
            await self._repair(connection)

    def _well(self, say):
        if self.tries:
            log.warning("Wi-Fi: %s", say)
        self.missed, self.tries, self.good, self.then = 0, 0, time.monotonic(), self._counters()

    async def _repair(self, connection):
        self.missed, self.tries = 0, self.tries + 1
        log.warning("Wi-Fi: connected, but the router has not answered for %d s. %s", time.monotonic() - self.good, await self._notes())
        if await self._answers():
            self._well("the router answers again after looking for networks")
        elif not self.power.asleep:
            log.warning("Wi-Fi: connecting again: %s", await self.wifi.again(connection) or "left to the player")

    # ---- what can be seen of it
    async def _notes(self):
        now = self._counters()
        said = ["%s %+d" % (name, n - self.then.get(name, n)) for name, n in now.items()]
        heard, _ = await asyncio.gather(self.listen(), self._answers(), return_exceptions=True)
        if isinstance(heard, dict):
            said += ["%s %d" % x for x in heard.items()]
        for what in (("station", "dump"), ("get", "power_save")):
            try:
                lines = (await self.run("iw", "dev", DEVICE, *what))[1].splitlines()
            except OSError:
                continue
            pairs = [(k.strip().lower(), v.strip()) for k, _, v in (l.partition(":") for l in lines)]
            said += ["%s %s" % (k, v) for k, v in pairs if k in STATION]
        said.append(await self._scan())
        return ", ".join(said)

    async def _scan(self):
        try:
            await self.wifi.look_around()
        except (Failed, Refused):
            return "no scan"
        seen = self.wifi.mirror.get(self.wifi._active()[1], "AccessPoint").get("LastSeen", -1)
        return "access point " + ("heard %d s ago" % max(0, time.clock_gettime(time.CLOCK_BOOTTIME) - seen) if seen >= 0 else "not heard")

    async def follow(self):
        while True:
            try:
                await self.look()
            except Exception as e:                  # whatever it is: this must not end the helper
                log.warning("watching Wi-Fi: %r", e)
            await asyncio.sleep(self.every)
