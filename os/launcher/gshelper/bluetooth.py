"""Bluetooth devices, through BlueZ: looking for them, pairing with the codes some of them want, connecting."""
import asyncio
import logging
import re

from dbus_fast import DBusError, Variant
from dbus_fast.service import ServiceInterface, method

from gshelper.bus import PROPERTIES, Failed, Job, News
from gshelper.server import Bool, Refused, Text, command

log = logging.getLogger("helper")
AGENT = "/gameshell/agent"
SOUND = {"0000%s-0000-1000-8000-00805f9b34fb" % u for u in ("1108", "110b", "111e")}              # headsets and speakers
WHY = {"AuthenticationTimeout": "timeout", "AuthenticationRejected": "refused", "AuthenticationFailed": "refused", "AuthenticationCanceled": "refused",
       "ConnectionAttemptFailed": "gone", "DoesNotExist": "gone"}


def Address(v):
    return type(v) is str and re.fullmatch("([0-9A-F]{2}:){5}[0-9A-F]{2}", v) is not None


class Agent(ServiceInterface):
    """BlueZ asks it while the player pairs a device. Every other device is refused."""
    def __init__(self, ask, device):
        super().__init__("org.bluez.Agent1")
        self.ask, self.device = ask, device

    def _mine(self, device):
        if device != self.device:
            raise DBusError("org.bluez.Error.Rejected", "not chosen by the player")

    @method()
    async def RequestPinCode(self, device: "o") -> "s":
        self._mine(device)
        word = await self.ask("enter", "")
        if not 1 <= len(word) <= 16:
            raise DBusError("org.bluez.Error.Rejected", "no code")
        return word

    @method()
    async def RequestPasskey(self, device: "o") -> "u":
        self._mine(device)
        word = await self.ask("enter", "")
        if not re.fullmatch("[0-9]{1,6}", word):
            raise DBusError("org.bluez.Error.Rejected", "no number")
        return int(word)

    @method()
    async def DisplayPinCode(self, device: "o", code: "s"):
        self._mine(device)
        await self.ask("show", code)

    @method()
    async def DisplayPasskey(self, device: "o", code: "u", entered: "q"):
        self._mine(device)
        await self.ask("show", "%06d" % code)

    @method()
    async def RequestConfirmation(self, device: "o", code: "u"):
        self._mine(device)
        if await self.ask("confirm", "%06d" % code) != "yes":
            raise DBusError("org.bluez.Error.Rejected", "the player said no")

    @method()
    def RequestAuthorization(self, device: "o"):
        self._mine(device)

    @method()
    def AuthorizeService(self, device: "o", uuid: "s"):
        self._mine(device)

    @method()
    def Cancel(self):
        pass

    @method()
    def Release(self):
        pass


class Bluetooth:
    def __init__(self, mirror, patience=90.0):
        self.mirror, self.patience, self.tell = mirror, patience, lambda e: None
        self.news, self.job = News(lambda: self.tell({"event": "bluetooth"})), Job()
        self.minute, self.ends, self.reply, self.shown, self.tasks = 60.0, None, None, None, set()
        mirror.watchers.append(self.news)

    # ---- what there is
    async def _adapter(self):
        path, p = next(iter(self.mirror.of("Adapter1")), (None, {}))
        if not path:
            raise Refused("No Bluetooth was found.")
        if not p.get("Powered", True):
            if p.get("PowerState") == "off-blocked":
                raise Refused("Airplane Mode is on.")
            await self._set(path, "Adapter1", "Powered", Variant("b", True))
        return path

    async def _set(self, path, kind, name, value):
        await self.mirror.bus.call(self.mirror.service, path, PROPERTIES + ".Set", "ssv", "org.bluez." + kind, name, value)

    def _find(self, address):
        return next(((path, p) for path, p in self.mirror.of("Device1") if p.get("Address") == address), (None, {}))

    def _entry(self, p):
        name = "".join(c if c.isprintable() else "�" for c in p.get("Alias", ""))
        return {"address": p["Address"], "name": name, "paired": p.get("Paired", False), "connected": p.get("Connected", False),
                "sound": bool(SOUND & set(p.get("UUIDs", []))), "icon": p.get("Icon", "")}

    @command("bluetooth-list")
    async def list(self):
        """Devices without a name are left out; there are dozens of them in every house."""
        adapter = await self._adapter()
        self.news.looked = True
        found = [self._entry(p) for _, p in self.mirror.of("Device1") if p["Address"].replace(":", "-") != p.get("Alias", "")]
        return {"devices": sorted(found, key=lambda d: (not d["connected"], not d["paired"], d["name"].lower(), d["address"])),
                "scanning": self.mirror.get(adapter, "Adapter1").get("Discovering", False)}

    @command("bluetooth-scan", to=Bool)
    async def scan(self, to):
        """On for a minute, if nobody ends it before."""
        adapter = await self._adapter()
        if self.ends:
            self.ends.cancel()
            self.ends = None
        try:
            await self.mirror.call(adapter, "Adapter1.StartDiscovery" if to else "Adapter1.StopDiscovery")
        except Failed as e:                         # it is as wanted already
            log.info("scan: %s", e.name)
        if to:
            self.ends = asyncio.get_running_loop().call_later(self.minute, self._later, lambda: self.scan(False))
        await self.mirror.until(lambda: self.mirror.get(adapter, "Adapter1").get("Discovering") == to, 3)
        return to

    def _later(self, do):
        async def quietly():
            try:
                await do()
            except (Refused, Failed):
                pass
        t = asyncio.get_running_loop().create_task(quietly())
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    def alone(self):
        """The launcher is gone: nobody is left to see what is found, or to answer."""
        self.job.stop()
        if self.ends:
            self._later(lambda: self.scan(False))

    # ---- pairing and connecting
    @command("bluetooth-connect", address=Address)
    async def connect(self, address):
        """Until it is over: "ok", "cancelled", or why it did not work. "sound": a headset, but nothing takes its sound (PipeWire is not running)."""
        await self._adapter()
        path, p = self._find(address)
        if not path:
            return "gone"
        await self.scan(False)
        return await self.job.run(self._connect(path, p))

    @command("bluetooth-cancel")
    async def cancel(self):
        await self.job.cancel()

    async def _connect(self, path, p):
        if not p.get("Paired"):
            why = await self._pair(path, self._entry(p)["name"])
            if why != "ok":
                return why
            await self._set(path, "Device1", "Trusted", Variant("b", True))
        if p.get("Connected"):
            return "ok"
        try:
            await self.mirror.call(path, "Device1.Connect")
            return "ok"
        except Failed as e:
            log.info("connecting: %s", e)
            if e.name.endswith("AlreadyConnected"):
                return "ok"
            if "profile-unavailable" in e.text or e.name.endswith("NotAvailable"):
                return "sound" if SOUND & set(p.get("UUIDs", [])) else "useless"
            return "gone" if re.search("page-timeout|abort-by|connection-timeout|host-is-down", e.text) else "other"

    async def _pair(self, path, name):
        adapter, bus, self.shown = await self._adapter(), self.mirror.bus.bus, None
        agent = Agent(lambda kind, code: self._ask(kind, code, name), path)
        bus.export(AGENT, agent)
        try:
            await self.mirror.call("/org/bluez", "AgentManager1.RegisterAgent", "os", AGENT, "KeyboardDisplay")
            await self._set(adapter, "Adapter1", "Pairable", Variant("b", True))        # without it a Bluetooth LE device forgets us at once
            async with asyncio.timeout(self.patience):
                await self.mirror.call(path, "Device1.Pair")
            return "ok"
        except TimeoutError:
            await self._stop_pairing(path)
            return "timeout"
        except asyncio.CancelledError:
            await self._stop_pairing(path)
            raise
        except Failed as e:
            log.info("pairing: %s", e)
            return "ok" if e.name.endswith("AlreadyExists") else WHY.get(e.name.rpartition(".")[2], "other")
        finally:
            for undo in (lambda: self._set(adapter, "Adapter1", "Pairable", Variant("b", False)),
                         lambda: self.mirror.call("/org/bluez", "AgentManager1.UnregisterAgent", "o", AGENT)):
                try:
                    await undo()
                except Failed:
                    pass
            bus.unexport(AGENT, agent)

    async def _stop_pairing(self, path):
        try:
            await self.mirror.call(path, "Device1.CancelPairing")
        except Failed:
            pass

    async def _ask(self, kind, code, name):
        """Tells the launcher, and waits for bluetooth-answer where there is something to answer."""
        if (kind, code) != self.shown:              # a keyboard reports every letter typed on it
            self.shown = kind, code
            self.tell({"event": "bluetooth-ask", "kind": kind, "code": code, "name": name})
        if kind != "show":
            self.shown, self.reply = None, asyncio.get_running_loop().create_future()
            return await self.reply

    @command("bluetooth-answer", code=Text(64))
    def answer(self, code):
        if self.reply and not self.reply.done():
            self.reply.set_result(code)

    # ---- one device
    def _path(self, address):
        path, _ = self._find(address)
        if not path:
            raise Refused("This device is not there any more.")
        return path

    @command("bluetooth-info", address=Address)
    def info(self, address):
        path = self._path(address)
        return {**self._entry(self.mirror.get(path, "Device1")), "battery": self.mirror.get(path, "Battery1").get("Percentage")}

    @command("bluetooth-disconnect", address=Address)
    async def disconnect(self, address):
        path = self._path(address)
        try:
            await self.mirror.call(path, "Device1.Disconnect")
        except Failed as e:
            log.info("disconnecting: %s", e)
        await self.mirror.until(lambda: not self.mirror.get(path, "Device1").get("Connected"), 5)

    @command("bluetooth-forget", address=Address)
    async def forget(self, address):
        path = self._path(address)
        await self.mirror.call(await self._adapter(), "Adapter1.RemoveDevice", "o", path)
        await self.mirror.until(lambda: not self.mirror.get(path, "Device1"), 5)
