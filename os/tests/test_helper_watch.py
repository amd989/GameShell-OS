"""A Wi-Fi link that is dead without anybody saying so: noticed, written down, and made again. The pretend NetworkManager says
"connected" all the while, as the real one did."""
import asyncio
import logging
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import SRC
from pretend_bus import on_a_bus, settled
from pretend_nm import N, ROOT, Nm
from gshelper import watch
from gshelper.bus import Mirror
from gshelper.watch import Watch
from gshelper.wifi import Wifi

STATION = """Station 00:11:22:33:44:01 (on wlan0)
	inactive time:	0 ms
	rx packets:	314767
	tx packets:	3301
	tx failed:	17
	signal:  	-59 dBm
	tx bitrate:	14.4 MBit/s
	authorized:	yes
	connected time:	12339 seconds
	current time:	1798330942108 ms
"""
INTERRUPTS = """           CPU0       CPU1
 79:          0          0     sunxi_pio_edge   3 Edge      1c0f000.mmc cd
171:    1000          5          GICv2  93 Level     sunxi-mmc
172:      %d          0          GICv2  92 Level     sunxi-mmc
"""


class Air:
    """What is between the GameShell and the router. alive: do answers come? heals: does connecting again help?"""
    def __init__(self, nm, root):
        self.nm, self.root, self.alive, self.heals, self.asked, self.listened, self.before = nm, root, True, True, [], 0, 0
        self.traffic(100, 40)

    def traffic(self, received, sent):
        d = self.root / "sys/class/net/wlan0/statistics"
        d.mkdir(parents=True, exist_ok=True)
        for name, n in {"rx_packets": received, "tx_packets": sent, "tx_errors": 0, "tx_dropped": 6}.items():
            (d / name).write_text("%d\n" % n)
        (self.root / "proc").mkdir(exist_ok=True)
        (self.root / "proc/interrupts").write_text(INTERRUPTS % (received * 2))

    def times(self):
        """How often it was connected again."""
        return len([a for a in self.nm.asked if a.startswith("known")]) - self.before

    async def ask(self, router, own):
        self.asked.append((router, own))
        return self.alive or self.heals and self.times() > 0

    async def listen(self):
        self.listened += 1
        return {"to us": 0, "broadcast": 3, "multicast": 12}

    async def run(self, *cmd):
        return 0, STATION if "station" in cmd else "Power save: off\n"


def watched(test):
    """test(nm, w, air): connected to Home, and everything is well."""
    @on_a_bus(Nm, lambda bus: Wifi(Mirror(bus, N, "/org/freedesktop"), patience=2.0))
    async def run(nm, wifi, tmp_path):
        nm.known(b"Home"), nm.network(b"Home", 60)
        await settled(lambda: len(list(wifi.mirror.of("AccessPoint"))) == 1 and wifi.mirror.of("Settings.Connection"))
        assert await wifi.connect(b"Home".hex()) == "ok"
        air = Air(nm, tmp_path)
        air.before = air.times()
        w = Watch(wifi, SimpleNamespace(asleep=False), run=air.run, root=tmp_path, ask=air.ask, listen=air.listen)
        await test(nm, w, air)
    run.__name__ = test.__name__
    return run


async def looks(w, n):
    for _ in range(n):
        await w.look()


# ---- a dead link
@watched
async def test_a_dead_link_is_made_again(nm, w, air):
    await w.look()
    air.alive = False
    await looks(w, 3)
    assert air.times() == 0                         # it may be the router that restarts
    await w.look()
    assert air.times() == 1 and w.wifi.strength() == 60
    await looks(w, 10)
    assert air.times() == 1


@watched
async def test_the_router_is_asked_from_our_own_address(nm, w, air):
    await w.look()
    assert air.asked == [("192.168.1.1", "192.168.1.117")]


@watched
async def test_an_answer_in_between_starts_the_count_again(nm, w, air):
    for _ in range(4):
        air.alive = False
        await looks(w, 3)
        air.alive = True
        await w.look()
    assert air.times() == 0 and not air.listened


@watched
async def test_a_router_that_stays_silent_is_tried_less_and_less(nm, w, air):
    air.alive = air.heals = False
    when, last = [], 0
    for i in range(1, 150):
        await w.look()
        if air.times() != last:
            when.append(i)
            last = air.times()
    assert when == [4, 24, 84, 144]                 # looks are half a minute apart: after 2 minutes, 10, 30, 30
    air.alive = True
    await w.look()
    air.alive = False
    await looks(w, 4)
    assert air.times() == 5                         # it had answered, so this is a new time


@watched
async def test_the_address_is_gone_already(nm, w, air):
    """This is how it was found: no address, still "connected", and nobody knew the router any more."""
    await w.look()
    air.alive = False
    nm.device.emit_properties_changed({"Ip4Config": "/"})
    await settled(lambda: w.wifi._device()[1]["Ip4Config"] == "/")
    await looks(w, 4)
    assert air.asked[-1] == ("192.168.1.1", "0.0.0.0") and air.times() == 1


@watched
async def test_a_scan_that_wakes_the_link_is_enough(nm, w, air):
    air.alive = False
    scanned, nm.wireless.scanned = nm.wireless.scanned, None

    def woken(called=()):
        air.alive = True
        scanned(called)
    nm.wireless.scanned = woken
    await looks(w, 4)
    assert "scan" in nm.asked and air.times() == 0 and w.missed == 0


@watched
async def test_a_question_that_cannot_even_be_sent_is_no_answer(nm, w, air):
    async def ask(router, own):
        if air.times() == 0:
            raise OSError(105, "No buffer space available")
        return True
    w.ask = ask
    await looks(w, 4)
    assert air.times() == 1


# ---- when there is nothing to watch
@watched
async def test_not_connected(nm, w, air):
    air.alive = False
    await w.wifi.disconnect()
    await looks(w, 10)
    assert not air.asked and air.times() == 0


@watched
async def test_asleep(nm, w, air):
    """It wakes every half hour to look at the battery. Those moments do not add up."""
    air.alive = False
    await looks(w, 3)
    w.power.asleep, n = True, len(air.asked)
    await looks(w, 10)
    assert len(air.asked) == n
    w.power.asleep = False
    await looks(w, 3)
    assert air.times() == 0


@watched
async def test_it_falls_asleep_while_the_notes_are_taken(nm, w, air):
    air.alive = False

    async def listen():
        w.power.asleep = True
        return {}
    w.listen = listen
    await looks(w, 4)
    assert air.times() == 0


@watched
async def test_another_network_starts_from_the_beginning(nm, w, air):
    air.alive = False
    await looks(w, 3)
    nm.known(b"Cafe"), nm.network(b"Cafe", 50)
    await settled(lambda: len(list(w.wifi.mirror.of("AccessPoint"))) == 2)
    air.heals = False
    assert await w.wifi.connect(b"Cafe".hex()) == "ok"
    n = air.times()
    await looks(w, 3)
    assert air.times() == n


@watched
async def test_the_player_is_connecting(nm, w, air):
    """What the player does comes first."""
    nm.known(b"Cafe"), nm.network(b"Cafe", 50)
    await settled(lambda: len(list(w.wifi.mirror.of("AccessPoint"))) == 2)
    air.alive = air.heals = False
    going = []

    async def listen():
        nm.stuck = True
        going.append(asyncio.create_task(w.wifi.connect(b"Cafe".hex())))
        await settled(lambda: air.times() == 1)
        return {}
    w.listen = listen
    await looks(w, 4)
    assert air.times() == 1 and not going[0].done()
    nm.stuck = False
    await w.wifi.cancel()
    assert await going[0] == "cancelled"


# ---- what is written down
@watched
async def test_the_journal_says_what_was_there_and_names_nobody(nm, w, air):
    said, h = [], logging.Handler()
    h.emit = lambda r: said.append(r.getMessage())
    logging.getLogger("helper").addHandler(h), logging.getLogger("helper").setLevel(logging.INFO)
    try:
        await w.look()
        assert not said
        air.alive = False
        air.traffic(180, 45)
        await looks(w, 4)
        await w.look()
    finally:
        logging.getLogger("helper").removeHandler(h), logging.getLogger("helper").setLevel(logging.NOTSET)
    text = "\n".join(said)
    for part in ("rx_packets +80", "tx_packets +5", "tx_dropped +0", "irq 171 +0", "irq 172 +160", "to us 0", "broadcast 3", "multicast 12",
                 "signal -59 dBm", "tx failed 17", "power save off", "connecting again: ok", "the router answers again"):
        assert part in text, (part, text)
    assert int(re.search(r"access point heard (\d+) s ago", text)[1]) < 20                       # not 0: the computer may be busy
    assert not re.search("Home|192\\.168|([0-9A-Fa-f]{2}:){5}", text)


@watched
async def test_notes_that_cannot_be_taken_do_not_stop_the_repair(nm, w, air):
    async def broken(*_):
        raise OSError("not there")
    w.run = w.listen = broken
    nm.busy, air.alive = True, False
    (w.root / "proc/interrupts").unlink()
    await looks(w, 4)
    assert air.times() == 1


@watched
async def test_nothing_that_goes_wrong_ends_the_helper(nm, w, air):
    n = []

    async def look():
        n.append(1)
        raise ValueError("anything")
    w.look, w.every = look, 0.01
    going = asyncio.create_task(w.follow())
    await settled(lambda: len(n) > 2)
    going.cancel()


# ---- the question itself, on the network of this container
def _way():
    for line in Path("/proc/net/route").read_text().splitlines()[1:]:
        device, to, router = line.split()[:3]
        if to == "00000000":
            return device, ".".join(str(b) for b in reversed(bytes.fromhex(router)))
    pytest.skip("no network here")


def test_a_router_answers_and_nobody_does_not():
    device, router = _way()
    nobody = router.rpartition(".")[0] + ".254"
    assert asyncio.run(watch.ask(router, "0.0.0.0", device, wait=0.5)) is True
    assert asyncio.run(watch.ask(nobody, "0.0.0.0", device, wait=0.1)) is False


def test_what_comes_in_is_counted_by_whom_it_is_for():
    device, router = _way()

    async def go():
        heard = asyncio.create_task(watch.listen(device, 0.6))
        await asyncio.sleep(0.2)
        await watch.ask(router, "0.0.0.0", device, wait=0.2)
        return await heard
    n = asyncio.run(go())
    assert set(n) == {"to us", "broadcast", "multicast"} and n["to us"] >= 1
    assert asyncio.run(asyncio.wait_for(watch.listen(device, 0.1), 2)) is not None


def test_without_the_chip():
    with pytest.raises(OSError):
        asyncio.run(watch.ask("192.168.1.1", "0.0.0.0", "nosuch0"))


def test_the_helper_runs_it():
    text = (SRC / "launcher/gshelper/main.py").read_text()
    assert "Watch(wifi, power)" in text and "watch.follow()" in text
