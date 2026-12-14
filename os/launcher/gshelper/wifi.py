"""Wi-Fi, through NetworkManager. A network is named by its SSID in hexadecimal digits, since an SSID may be any bytes."""
import asyncio
import logging
import re

from dbus_fast import Variant

from gshelper.bus import Failed
from gshelper.server import Refused, Text, command

log = logging.getLogger("helper")
ROOT = "/org/freedesktop/NetworkManager"
WIFI, READY, FAILED = 2, 2, 120                     # kind of device; state of a connection; state of a device
PSK, COMPANY, SAE, OWE_TOO = 0x100, 0x2200, 0x400, 0x1000
NEED_PASSWORD = 60
# why a device failed, NetworkManager's NMDeviceStateReason
WHY = {7: "password", 8: "password", 9: "password", 53: "gone", 5: "address", 6: "address", 15: "address", 16: "address", 17: "address"}


def shown(ssid):
    """An SSID as it can be shown. Nothing for one without a name."""
    text = bytes(ssid).strip(b"\0").decode("utf-8", "replace")
    return "".join(c if c.isprintable() else "�" for c in text)


def Network(v):
    return type(v) is str and re.fullmatch("([0-9a-f]{2}){1,32}", v) is not None


def ways(ap):
    """How one gets in, for NetworkManager's key-mgmt: "" an open one, None not at all from here."""
    flags = ap.get("RsnFlags", 0) | ap.get("WpaFlags", 0)
    if flags & PSK:
        return "wpa-psk"                            # also for those that speak WPA3 as well; NetworkManager takes the best
    if flags & SAE:
        return "sae"
    if flags & COMPANY:
        return None
    return None if ap.get("Flags", 0) & 1 and not flags & OWE_TOO or flags & 0x800 else ""


def profile(ssid, way, password, tries):
    """tries: how often in a row a password may be refused; 0 for always, because a router that is just starting says no
    for a while."""
    p = {"connection": {"id": Variant("s", shown(ssid)), "type": Variant("s", "802-11-wireless"), "auth-retries": Variant("i", tries),
                        "autoconnect-retries": Variant("i", 0)},
         "802-11-wireless": {"ssid": Variant("ay", ssid), "mode": Variant("s", "infrastructure")},
         "ipv4": {"method": Variant("s", "auto")}, "ipv6": {"method": Variant("s", "auto")}}
    if way:
        p["802-11-wireless-security"] = {"key-mgmt": Variant("s", way), "psk": Variant("s", password)}
    return p


class Wifi:
    def __init__(self, nm, patience=45.0):
        self.nm, self.patience, self.tell, self.job = nm, patience, lambda e: None, None
        self.looked, self.later, self.pause = False, None, 1.0
        nm.watchers.append(self._heard)

    # ---- what there is
    def _device(self):
        return next(((path, p) for path, p in self.nm.of("Device") if p.get("DeviceType") == WIFI), (None, {}))

    def _ready(self):
        path, _ = self._device()
        if not self.nm.get(ROOT, "").get("WirelessEnabled", True):
            raise Refused("Airplane Mode is on.")
        if not path:
            raise Refused("No Wi-Fi was found.")
        return path

    def _active(self):
        """(the connection in use, its access point), as paths."""
        path, p = self._device()
        a = p.get("ActiveConnection", "/")
        if self.nm.get(a, "Connection.Active").get("State") != READY:
            return None, None
        return self.nm.get(a, "Connection.Active").get("Connection"), self.nm.get(path, "Device.Wireless").get("ActiveAccessPoint")

    def strength(self):
        """1 to 100 of the network in use, or None."""
        s = self.nm.get(self._active()[1], "AccessPoint").get("Strength")
        return None if s is None else max(1, s)

    async def _known(self):
        """{ssid: [(path, name of the profile)]}"""
        found = {}
        for path, _ in self.nm.of("Settings.Connection"):
            try:
                s = await self.nm.call(path, "Settings.Connection.GetSettings")
            except Failed:                          # deleted just now
                continue
            if s.get("connection", {}).get("type") == "802-11-wireless":
                found.setdefault(bytes(s["802-11-wireless"]["ssid"]), []).append((path, s["connection"].get("id")))
        return found

    def _networks(self):
        """{ssid: its strongest access point}"""
        best = {}
        for path, p in self.nm.of("AccessPoint"):
            ssid = bytes(p.get("Ssid", b""))
            if shown(ssid) and (ssid not in best or p.get("Strength", 0) > best[ssid][1].get("Strength", 0)):
                best[ssid] = path, p
        return best

    def _entry(self, ssid, ap, known):
        connection, at = self._active()
        way = ways(ap)
        here = bytes(self.nm.get(at, "AccessPoint").get("Ssid", b"")) == ssid if at else False
        strength = (self.strength() or 0) if here else ap.get("Strength", 0)
        return {"network": ssid.hex(), "name": shown(ssid), "strength": strength, "kind": "other" if way is None else "password" if way else "open",
                "known": ssid in known, "connected": here}

    @command("wifi-list")
    async def list(self):
        self._ready()
        self.looked = True
        known = await self._known()
        found = [self._entry(ssid, ap, known) for ssid, (_, ap) in self._networks().items()]
        return {"networks": sorted(found, key=lambda n: (not n["connected"], -n["strength"], n["name"]))}

    @command("wifi-scan")
    async def scan(self):
        device = self._ready()
        last = lambda: self.nm.get(device, "Device.Wireless").get("LastScan")
        before = last()
        try:
            await self.nm.call(device, "Device.Wireless.RequestScan", "a{sv}", {})
            await self.nm.until(lambda: last() != before, 15)
        except Failed as e:                         # it has just looked; the list is fresh
            log.info("scan: %s", e.name)
        return await self.list()

    @command("wifi-info", network=Network)
    async def info(self, network):
        device = self._ready()
        ssid = bytes.fromhex(network)
        _, ap = self._networks().get(ssid, (None, {}))
        e = self._entry(ssid, ap, await self._known())
        if e["connected"]:
            ap = self.nm.get(self._active()[1], "AccessPoint")
        ip = self.nm.get(self.nm.get(device, "Device").get("Ip4Config"), "IP4Config").get("AddressData") or [{}]
        return {**e, "address": ip[0].get("address") if e["connected"] else None, "mac": self.nm.get(device, "Device.Wireless").get("HwAddress"), "router": ap.get("HwAddress")}

    def _heard(self, path, interface, member, body):
        """Something is different. Told once, and not again until somebody has looked: the names come and go all the time."""
        if self.looked and self.later is None:
            self.later = asyncio.get_running_loop().call_later(self.pause, self._tell)

    def _tell(self):
        self.looked, self.later = False, None
        self.tell({"event": "wifi"})

    # ---- connecting
    @command("wifi-connect", network=Network, password=Text(64))
    async def connect(self, network, password=None):
        """Until it is over: "ok", "cancelled", or why it did not work."""
        if not Network(network):
            raise Refused("That is not possible.")
        device, ssid = self._ready(), bytes.fromhex(network)
        path, ap = self._networks().get(ssid, (None, None))
        if not path:
            return "gone"
        way, old = ways(ap), (await self._known()).get(ssid, [])
        if way is None:
            raise Refused("This kind of network is not supported.")
        if password is None and way and not old:
            raise Refused("This network needs a password.")
        if password is not None and way and not (8 <= len(password) <= 63 or re.fullmatch("[0-9A-Fa-f]{64}", password)):
            raise Refused("A Wi-Fi password has at least 8 letters.")
        await self.cancel()
        self.job = job = asyncio.create_task(self._connect(device, path, ssid, way, password, old))
        try:
            return await job
        except asyncio.CancelledError:
            if not job.cancelled():
                raise
            return "cancelled"
        finally:
            if self.job is job:
                self.job = None

    @command("wifi-cancel")
    async def cancel(self):
        if self.job:
            self.job.cancel()
            await asyncio.wait([self.job])

    async def _connect(self, device, ap, ssid, way, password, old):
        before, reasons, new, why = self._active()[0], [], None, "other"

        def heard(path, interface, member, body):
            if path == device and member == "StateChanged":
                reasons.append((body[0], body[2]))
        self.nm.watchers.append(heard)
        try:
            if old and password is None:
                mine = max(old, key=lambda o: o[0] == before)[0]
                active = await self.nm.call(ROOT, "ActivateConnection", "ooo", mine, device, ap)
            else:                                   # kept in memory until it has worked
                new, active, _ = await self.nm.call(ROOT, "AddAndActivateConnection2", "a{sa{sv}}ooa{sv}", profile(ssid, way, password, 1), device, ap,
                                                    {"persist": Variant("s", "memory")})
            why = await self._outcome(active, reasons)
            if why == "ok" and new:
                await self.nm.call(new, "Settings.Connection.Update2", "a{sa{sv}}ua{sv}", profile(ssid, way, password, 0), 1, {})    # 1: to the card
                new = None
                for o, _ in old:
                    await self._delete(o)
            return why
        except Failed as e:
            log.warning("connecting: %s", e.name)
            return "other"
        finally:
            self.nm.watchers.remove(heard)
            if new:
                await self._delete(new)
            if why != "ok":
                await self._go_back(before, device)

    async def _outcome(self, active, reasons):
        state = lambda: self.nm.get(active, "Connection.Active").get("State")
        refused = lambda: len([s for s, _ in reasons if s == NEED_PASSWORD]) > 2         # a known one tries forever, see profile()
        failed = lambda: next((r for s, r in reasons if s == FAILED), None)
        there = []

        def over():
            there.append(state()) if state() else None
            return state() == READY or failed() is not None or refused() or there and not state()
        await self.nm.until(over, self.patience)
        if state() == READY:
            return "ok"
        return "password" if refused() else WHY.get(failed(), "other")

    async def _go_back(self, before, device):
        """To the network that was in use. None was: then nothing must go on trying."""
        try:
            if before and self.nm.get(before, "Settings.Connection"):
                await self.nm.call(ROOT, "ActivateConnection", "ooo", before, device, "/")
            elif self.nm.get(device, "Device").get("ActiveConnection", "/") != "/":
                await self.nm.call(device, "Device.Disconnect")
        except Failed as e:
            log.warning("going back: %s", e.name)

    async def _delete(self, path):
        try:
            await self.nm.call(path, "Settings.Connection.Delete")
        except Failed as e:
            if not e.name.endswith(("UnknownMethod", "UnknownObject")):         # gone already
                log.warning("deleting: %s", e.name)

    # ---- leaving
    @command("wifi-disconnect")
    async def disconnect(self):
        """Stays so until the next start, or until the player connects again."""
        await self.cancel()
        try:
            await self.nm.call(self._ready(), "Device.Disconnect")
        except Failed as e:
            log.info("disconnecting: %s", e.name)
        await self.nm.until(lambda: self._active()[0] is None, 5)

    @command("wifi-forget", network=Network)
    async def forget(self, network):
        """True: it is in wifi.txt on the BOOT drive, so it will be back after the next start."""
        self._ready()
        await self.cancel()
        mine = (await self._known()).get(bytes.fromhex(network), [])
        for path, _ in mine:
            await self._delete(path)
        await self.nm.until(lambda: not any(self.nm.get(p, "Settings.Connection") for p, _ in mine), 5)
        return any(name == "card" for _, name in mine)
