"""The system bus, where NetworkManager and BlueZ are. A Mirror knows what such a service shows of itself at any moment
without asking, because the service tells every change."""
import asyncio

from dbus_fast import BusType, Message, MessageType, unpack_variants
from dbus_fast.aio import MessageBus

DBUS, OBJECTS, PROPERTIES = "org.freedesktop.DBus", "org.freedesktop.DBus.ObjectManager", "org.freedesktop.DBus.Properties"


class Failed(Exception):
    """What a service answered instead of doing it. Never holds what it was asked: that may be a password."""
    def __init__(self, name, text=""):
        super().__init__("%s: %s" % (name, text))
        self.name, self.text = name, text


class Bus:
    def __init__(self):
        self.bus, self.mirrors = MessageBus(bus_type=BusType.SYSTEM), []

    async def connect(self):
        await self.bus.connect()
        self.bus.add_message_handler(self._heard)
        return self

    def close(self):
        self.bus.disconnect()

    async def ended(self):
        await self.bus.wait_for_disconnect()

    def _heard(self, m):
        for x in self.mirrors:
            x.heard(m)

    async def call(self, service, path, member, signature="", *body, serial=None):
        interface, _, name = member.rpartition(".")
        m = Message(destination=service, path=path, interface=interface, member=name, signature=signature, body=list(body), serial=serial or self.bus.next_serial())
        r = await self.bus.call(m)
        if r.message_type == MessageType.ERROR:
            raise Failed(r.error_name, str(r.body[0]) if r.body else "")
        return unpack_variants(r.body[0]) if len(r.body) == 1 else unpack_variants(r.body) or None


class News:
    """Says once that something is different, and not again until somebody has looked: there may be many changes a second."""
    def __init__(self, say):
        self.say, self.looked, self.later, self.pause = say, False, None, 1.0

    def __call__(self, *_):
        if self.looked and self.later is None:
            self.later = asyncio.get_running_loop().call_later(self.pause, self._now)

    def _now(self):
        self.looked, self.later = False, None
        self.say()


class Job:
    """Something that takes a while, such as connecting. Only one at a time: a new one ends the one before."""
    def __init__(self):
        self.task = None

    def stop(self):
        if self.task:
            self.task.cancel()

    async def cancel(self):
        """Returns when everything has been put back."""
        if self.task:
            self.task.cancel()
            await asyncio.wait([self.task])

    async def run(self, work):
        """What work returns, or "cancelled"."""
        await self.cancel()
        self.task = task = asyncio.get_running_loop().create_task(work)
        try:
            return await task
        except asyncio.CancelledError:
            if not task.cancelled():
                raise
            return "cancelled"
        finally:
            if self.task is task:
                self.task = None


class Mirror:
    def __init__(self, bus, service, root):
        self.bus, self.service, self.root = bus, service, root
        self.objects, self.owner, self.fetching = {}, None, None
        self.watchers, self.waiting, self.tasks = [], set(), set()        # watchers: f(path, interface, member, body)

    async def start(self):
        self.bus.mirrors.append(self)
        for rule in ("type='signal',sender='%s'" % self.service,
                     "type='signal',sender='%s',member='NameOwnerChanged',arg0='%s'" % (DBUS, self.service)):
            await self.bus.call(DBUS, "/org/freedesktop/DBus", DBUS + ".AddMatch", "s", rule)
        try:
            self.owner = await self.bus.call(DBUS, "/org/freedesktop/DBus", DBUS + ".GetNameOwner", "s", self.service)
        except Failed:                              # not started yet
            return
        await self._fetch()

    async def _fetch(self):
        self.fetching = self.bus.bus.next_serial()
        try:
            await self.bus.call(self.service, self.root, OBJECTS + ".GetManagedObjects", serial=self.fetching)
        except Failed:                              # ended again meanwhile, or it has nothing yet
            pass

    def heard(self, m):
        """Every message in its order. The answer to _fetch is read here too: a change that came right after it must not be
        overwritten by it."""
        if m.message_type == MessageType.METHOD_RETURN:
            if self.fetching and m.reply_serial == self.fetching:
                self.objects, self.fetching = unpack_variants(m.body[0]), None
                self._changed()
            return
        if m.message_type != MessageType.SIGNAL:
            return
        if m.member == "NameOwnerChanged" and m.sender == DBUS:
            if m.body[0] == self.service:
                self.owner, self.objects = m.body[2] or None, {}
                if self.owner:
                    t = asyncio.get_running_loop().create_task(self._fetch())
                    self.tasks.add(t)
                    t.add_done_callback(self.tasks.discard)
                self._changed()
            return
        if m.sender != self.owner:
            return
        body = unpack_variants(m.body)
        if m.interface == OBJECTS and m.member == "InterfacesAdded":
            self.objects.setdefault(body[0], {}).update(body[1])
        elif m.interface == OBJECTS and m.member == "InterfacesRemoved":
            for i in body[1]:
                self.objects.get(body[0], {}).pop(i, None)
            if not self.objects.get(body[0]):
                self.objects.pop(body[0], None)
        elif m.interface == PROPERTIES:
            p = self.objects.get(m.path, {}).get(body[0])
            if p is None:
                return
            p.update(body[1])
            for k in body[2]:
                p.pop(k, None)
        else:
            for w in list(self.watchers):
                w(m.path, m.interface, m.member, body)
            return
        for w in list(self.watchers):
            w(m.path, m.interface, m.member, body)
        self._changed()

    def _changed(self):
        for f in self.waiting:
            f.set()

    def _whole(self, kind):
        return self.service + ("." + kind if kind else "")

    def of(self, kind):
        """(path, properties) of everything of this kind. "Device" is short for "org.freedesktop.NetworkManager.Device"."""
        return [(path, i[self._whole(kind)]) for path, i in self.objects.items() if self._whole(kind) in i]

    def get(self, path, kind):
        return self.objects.get(path, {}).get(self._whole(kind), {})

    async def call(self, path, member, signature="", *body):
        return await self.bus.call(self.service, path, self._whole(member), signature, *body)

    async def until(self, true, seconds):
        """Waits for the moment that something is true, and returns what true() returned; nothing after that many seconds."""
        e = asyncio.Event()
        self.waiting.add(e)
        try:
            async with asyncio.timeout(seconds):
                while not (found := true()):
                    e.clear()
                    await e.wait()
                return found
        except TimeoutError:
            return None
        finally:
            self.waiting.discard(e)
