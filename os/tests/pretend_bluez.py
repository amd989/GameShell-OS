"""A BlueZ for tests: devices that want a code, refuse, are gone, or have nothing we can use. python-dbusmock's never asks
its agent anything."""
import asyncio

from dbus_fast import BusType, DBusError, Message, MessageType, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.constants import PropertyAccess
from dbus_fast.service import ServiceInterface, dbus_property, method

N, ADAPTER = "org.bluez", "/org/bluez/hci0"
READ = PropertyAccess.READ
HEADSET = "0000110b-0000-1000-8000-00805f9b34fb"
PAD = "00001124-0000-1000-8000-00805f9b34fb"


def fail(name, text=""):
    raise DBusError(N + ".Error." + name, text)


class Adapter(ServiceInterface):
    def __init__(self, bz):
        super().__init__(N + ".Adapter1")
        self.bz, self.discovering, self.power, self.pairable = bz, False, "on", False

    @dbus_property(access=READ)
    def Discovering(self) -> "b":
        return self.discovering

    @dbus_property(access=READ)
    def PowerState(self) -> "s":
        return self.power

    @dbus_property()
    def Powered(self) -> "b":
        return self.power == "on"

    @Powered.setter
    def Powered(self, on: "b"):
        self.bz.asked.append("power %s" % on)
        self.power = "on" if on else "off"
        self.emit_properties_changed({"Powered": on, "PowerState": self.power})

    @dbus_property()
    def Pairable(self) -> "b":
        return self.pairable

    @Pairable.setter
    def Pairable(self, on: "b"):
        self.pairable = on
        self.emit_properties_changed({"Pairable": on})

    @method()
    def StartDiscovery(self):
        if self.discovering:
            fail("InProgress")
        self._discovering(True)
        for d in self.bz.around:
            self.bz.device(**d)

    @method()
    def StopDiscovery(self):
        if not self.discovering:
            fail("Failed", "No discovery started")
        self._discovering(False)

    def _discovering(self, on):
        self.discovering = on
        self.emit_properties_changed({"Discovering": on})

    @method()
    def RemoveDevice(self, path: "o"):
        if path not in self.bz.devices:
            fail("DoesNotExist")
        self.bz.gone(path)


class AgentManager(ServiceInterface):
    def __init__(self, bz):
        super().__init__(N + ".AgentManager1")
        self.bz = bz

    @method()
    def RegisterAgent(self, path: "o", capability: "s"):
        self.bz.agent, self.bz.capability = path, capability

    @method()
    def UnregisterAgent(self, path: "o"):
        self.bz.agent = None


class Device(ServiceInterface):
    def __init__(self, bz, address, name, uuids, asks, paired, icon):
        super().__init__(N + ".Device1")
        self.bz, self.address, self.called, self.uuids, self.asks, self.paired, self.icon = bz, address, name, uuids, asks, paired, icon
        self.connected = self.trusted = False
        self.refuses = self.connect_error = None                # (name, text)

    @dbus_property(access=READ)
    def Address(self) -> "s":
        return self.address

    @dbus_property(access=READ)
    def Alias(self) -> "s":
        return self.called or self.address.replace(":", "-")

    @dbus_property(access=READ)
    def Icon(self) -> "s":
        return self.icon

    @dbus_property(access=READ)
    def UUIDs(self) -> "as":
        return self.uuids

    @dbus_property(access=READ)
    def RSSI(self) -> "n":
        return -60

    @dbus_property(access=READ)
    def Paired(self) -> "b":
        return self.paired

    @dbus_property(access=READ)
    def Connected(self) -> "b":
        return self.connected

    @dbus_property()
    def Trusted(self) -> "b":
        return self.trusted

    @Trusted.setter
    def Trusted(self, on: "b"):
        self.trusted = on

    @method()
    async def Pair(self):
        self.bz.asked.append("pair")
        if self.paired:
            fail("AlreadyExists", "Already Exists")
        if self.bz.adapter.discovering:
            fail("InProgress", "still scanning")
        if not self.bz.adapter.pairable:
            fail("Failed", "the key would not be kept")
        if self.refuses:
            fail(*self.refuses)
        self.going = asyncio.current_task()
        try:
            for question in self.asks:
                await self.bz.ask(*question, device=self.address)
        except asyncio.CancelledError:
            fail("AuthenticationCanceled", "Authentication Canceled")
        self.paired = True
        self.emit_properties_changed({"Paired": True})

    @method()
    def CancelPairing(self):
        self.bz.asked.append("cancel")
        self.going.cancel()

    @method()
    def Connect(self):
        self.bz.asked.append("connect")
        if self.connect_error:
            fail(*self.connect_error)
        self._connected(True)

    @method()
    def Disconnect(self):
        self._connected(False)

    def _connected(self, on):
        self.connected = on
        self.emit_properties_changed({"Connected": on})


def path_of(address):
    return ADAPTER + "/dev_" + address.replace(":", "_")


class Bluez:
    """around: what a scan finds, as arguments of device()."""
    def __init__(self, chip=True):
        self.chip, self.devices, self.around, self.asked, self.answers, self.agent = chip, {}, [], [], [], None

    async def start(self):
        self.bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self.adapter = Adapter(self)
        self.bus.export("/org/bluez", AgentManager(self))
        if self.chip:
            self.bus.export(ADAPTER, self.adapter)
        await self.bus.request_name(N)

    def stop(self):
        self.bus.disconnect()

    def device(self, address, name="Pad", uuids=(PAD,), asks=(), paired=False, icon="input-gaming"):
        if path_of(address) not in self.devices:
            d = self.devices[path_of(address)] = Device(self, address, name, list(uuids), asks, paired, icon)
            self.bus.export(path_of(address), d)
        return self.devices[path_of(address)]

    def gone(self, path):
        self.bus.unexport(path)
        del self.devices[path]

    async def ask(self, member, signature="", *more, device):
        """A question to the agent of whoever pairs, like "RequestConfirmation", "u", 123456."""
        m = Message(destination=self.helper, path=self.agent, interface=N + ".Agent1", member=member, signature="o" + signature, body=[path_of(device), *more])
        r = await self.bus.call(m)
        if r.message_type == MessageType.ERROR:
            self.answers.append(r.error_name)
            fail("AuthenticationRejected" if r.error_name.endswith("Rejected") else "AuthenticationCanceled")
        self.answers.append(r.body[0] if r.body else None)
