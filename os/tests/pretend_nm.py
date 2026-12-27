"""A NetworkManager for tests, on a bus of its own: networks, passwords, and everything that can go wrong. python-dbusmock's
connects at once whatever it is asked, so it cannot play a wrong password."""
import asyncio
import time

from dbus_fast import BusType, DBusError, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.constants import PropertyAccess
from dbus_fast.service import ServiceInterface, dbus_property, method, signal

N, ROOT = "org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager"
READ = PropertyAccess.READ
PSK, SAE, EAP = 0x100, 0x400, 0x200


class Ap(ServiceInterface):
    def __init__(self, ssid, strength, rsn, wpa, flags, address):
        super().__init__(N + ".AccessPoint")
        self.ssid, self.strength, self.rsn, self.wpa, self.flags, self.address = ssid, strength, rsn, wpa, flags, address
        self.seen = int(time.clock_gettime(time.CLOCK_BOOTTIME))

    @dbus_property(access=READ)
    def Ssid(self) -> "ay":
        return self.ssid

    @dbus_property(access=READ)
    def Strength(self) -> "y":
        return self.strength

    @dbus_property(access=READ)
    def RsnFlags(self) -> "u":
        return self.rsn

    @dbus_property(access=READ)
    def WpaFlags(self) -> "u":
        return self.wpa

    @dbus_property(access=READ)
    def Flags(self) -> "u":
        return self.flags

    @dbus_property(access=READ)
    def HwAddress(self) -> "s":
        return self.address

    @dbus_property(access=READ)
    def LastSeen(self) -> "i":
        return self.seen


class Address(ServiceInterface):
    def __init__(self):
        super().__init__(N + ".IP4Config")

    @dbus_property(access=READ)
    def AddressData(self) -> "aa{sv}":
        return [{"address": Variant("s", "192.168.1.117"), "prefix": Variant("u", 24)}]

    @dbus_property(access=READ)
    def Gateway(self) -> "s":
        return "192.168.1.1"


class Connection(ServiceInterface):
    def __init__(self, nm, settings, memory=False):
        super().__init__(N + ".Settings.Connection")
        self.nm, self.settings, self.memory = nm, settings, memory

    @dbus_property(access=READ)
    def Unsaved(self) -> "b":
        return self.memory

    @method()
    def GetSettings(self) -> "a{sa{sv}}":
        return {name: {k: v for k, v in part.items() if k != "psk"} for name, part in self.settings.items()}

    @method()
    def Update2(self, settings: "a{sa{sv}}", flags: "u", args: "a{sv}") -> "a{sv}":
        if "psk" not in settings.get("802-11-wireless-security", {"psk": 0}):
            raise DBusError(N + ".Settings.Connection.InvalidProperty", "the password would be lost")
        self.settings, self.memory = settings, not flags & 1
        return {}

    @method()
    def Delete(self):
        self.nm.remove(self)


class Active(ServiceInterface):
    def __init__(self, connection, ap):
        super().__init__(N + ".Connection.Active")
        self.connection, self.ap, self.state = connection, ap, 1

    @dbus_property(access=READ)
    def State(self) -> "u":
        return self.state

    @dbus_property(access=READ)
    def Connection(self) -> "o":
        return self.connection


class Device(ServiceInterface):
    def __init__(self, nm):
        super().__init__(N + ".Device")
        self.nm, self.state, self.active = nm, 30, "/"

    @dbus_property(access=READ)
    def DeviceType(self) -> "u":
        return 2

    @dbus_property(access=READ)
    def State(self) -> "u":
        return self.state

    @dbus_property(access=READ)
    def ActiveConnection(self) -> "o":
        return self.active

    @dbus_property(access=READ)
    def Ip4Config(self) -> "o":
        return ROOT + "/IP4Config/1" if self.state == 100 else "/"

    @signal()
    def StateChanged(self, new, old, reason) -> "uuu":
        return [new, old, reason]

    @method()
    def Disconnect(self):
        self.nm.asked.append("disconnect")
        self.nm.end()

    def to(self, state, reason=0):
        old, self.state = self.state, state
        self.emit_properties_changed({"State": state, "Ip4Config": self.Ip4Config})
        self.StateChanged(state, old, reason)


class Wireless(ServiceInterface):
    def __init__(self, nm):
        super().__init__(N + ".Device.Wireless")
        self.nm, self.last, self.ap = nm, 5, "/"

    @dbus_property(access=READ)
    def HwAddress(self) -> "s":
        return "B8:27:EB:00:00:01"

    @dbus_property(access=READ)
    def LastScan(self) -> "x":
        return self.last

    @dbus_property(access=READ)
    def ActiveAccessPoint(self) -> "o":
        return self.ap

    @method()
    def RequestScan(self, options: "a{sv}"):
        self.nm.asked.append("scan")
        if self.nm.busy:
            raise DBusError(N + ".Device.NotAllowed", "Scanning not allowed immediately following previous scan")
        asyncio.get_running_loop().call_later(0.05, self.scanned, [bytes(s) for s in options["ssids"].value] if "ssids" in options else [])

    def scanned(self, called=()):
        for found in self.nm.later:
            self.nm.network(*found)
        for ssid in called:
            if ssid in self.nm.hidden and not any(a.ssid == ssid for a in self.nm.aps.values()):
                self.nm.network(ssid, 50, self.nm.hidden[ssid])
        self.last += 1
        self.emit_properties_changed({"LastScan": self.last})


class Manager(ServiceInterface):
    def __init__(self, nm):
        super().__init__(N)
        self.nm, self.on = nm, True

    @dbus_property(access=READ)
    def WirelessEnabled(self) -> "b":
        return self.on

    @method()
    def ActivateConnection(self, connection: "o", device: "o", specific: "o") -> "o":
        self.nm.asked.append("known " + connection.rpartition("/")[2])
        return self.nm.activate(connection, specific)

    @method()
    def AddAndActivateConnection2(self, settings: "a{sa{sv}}", device: "o", specific: "o", options: "a{sv}") -> "ooa{sv}":
        self.nm.asked.append("new")
        c = self.nm.profile(settings, memory=options["persist"].value == "memory")
        return [c, self.nm.activate(c, specific), {}]


class Nm:
    """passwords: the right one of each network. what can be told to go wrong: busy, silent (no address), stuck, deaf (gone)."""
    def __init__(self, chip=True):
        self.chip = chip
        self.passwords, self.asked, self.later, self.count = {}, [], [], 0
        self.busy = self.silent = self.stuck = False
        self.hidden = {}                            # networks that answer only to their name: {ssid: kind}
        self.aps, self.connections, self.active, self.job = {}, {}, None, None

    async def start(self):
        self.bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self.manager, self.device, self.wireless = Manager(self), Device(self), Wireless(self)
        self.bus.export(ROOT, self.manager)
        self.bus.export(ROOT + "/IP4Config/1", Address())
        if self.chip:
            self.bus.export(ROOT + "/Devices/2", self.device)
            self.bus.export(ROOT + "/Devices/2", self.wireless)
        await self.bus.request_name(N)

    def stop(self):
        self.bus.disconnect()

    def _number(self):
        self.count += 1
        return self.count

    def network(self, ssid, strength=50, kind="wpa2", password="12345678"):
        rsn = {"open": 0, "wpa2": PSK, "wpa3": SAE, "wpa2+wpa3": PSK | SAE, "company": EAP, "wep": 0}[kind]
        path, n = ROOT + "/AccessPoint/%d" % self._number(), self.count
        ap = self.aps[path] = Ap(ssid, strength, rsn, 0, int(kind != "open"), "00:11:22:33:44:%02X" % n)
        self.passwords[ssid] = password if rsn else None
        self.bus.export(path, ap)
        return path

    def gone(self, path):
        self.bus.unexport(path)
        del self.aps[path]

    def profile(self, settings, memory=False):
        path = ROOT + "/Settings/%d" % self._number()
        self.connections[path] = Connection(self, settings, memory)
        self.bus.export(path, self.connections[path])
        return path

    def known(self, ssid, password="12345678", id="x"):
        return self.profile({"connection": {"id": Variant("s", id), "type": Variant("s", "802-11-wireless")}, "802-11-wireless": {"ssid": Variant("ay", ssid)},
                             "802-11-wireless-security": {"key-mgmt": Variant("s", "wpa-psk"), "psk": Variant("s", password)}})

    def remove(self, connection):
        path = next(p for p, c in self.connections.items() if c is connection)
        self.asked.append("delete " + path.rpartition("/")[2])
        if self.active and self.bus_active.connection == path:
            self.end()
        self.bus.unexport(path)
        del self.connections[path]

    def end(self):
        """No connection any more."""
        if self.job:
            self.job.cancel()
        if self.active:
            self.bus_active.state = 4
            self.bus_active.emit_properties_changed({"State": 4})
            self.bus.unexport(self.active)
        self.active, self.device.active, self.wireless.ap = None, "/", "/"
        self.device.emit_properties_changed({"ActiveConnection": "/"})
        self.wireless.emit_properties_changed({"ActiveAccessPoint": "/"})

    def activate(self, connection, specific):
        self.end()
        s = self.connections[connection].settings
        ssid = bytes(s["802-11-wireless"]["ssid"].value)
        ap = next((p for p, a in self.aps.items() if a.ssid == ssid and specific in ("/", p)), None)
        self.active = ROOT + "/ActiveConnection/%d" % self._number()
        self.bus_active = Active(connection, ap)
        self.bus.export(self.active, self.bus_active)
        self.device.active = self.active
        self.device.emit_properties_changed({"ActiveConnection": self.active})
        self.job = asyncio.get_running_loop().create_task(self._connect(ssid, s.get("802-11-wireless-security", {}), ap))
        return self.active

    async def _connect(self, ssid, security, ap):
        async def steps(*states):
            for s in states:
                await asyncio.sleep(0.005)
                self.device.to(s)
        await steps(40, 50)
        if self.stuck:
            await asyncio.sleep(1000)
        reason = 0
        rsn = self.aps[ap].rsn if ap else 0
        ways = {"wpa-psk": PSK, "sae": SAE}.get(getattr(security.get("key-mgmt"), "value", None), 0)
        if not ap:
            reason = 53
        elif bool(rsn) != bool(ways) or rsn and not rsn & ways:
            reason = 10
        elif rsn and security["psk"].value != self.passwords[ssid]:
            await steps(60, 50, 60)
            reason = self.no or 7
        elif self.silent:
            await steps(70)
            reason = 5
        if reason:
            self.device.to(120, reason)
            self.job = None
            self.end()
            return self.device.to(30)
        await steps(70, 80, 90)
        self.wireless.ap = ap
        self.wireless.emit_properties_changed({"ActiveAccessPoint": ap})
        self.device.to(100)
        self.bus_active.state = 2
        self.bus_active.emit_properties_changed({"State": 2})
        self.job = None

    no = 0                                          # another reason for a wrong password than 7
