"""A system bus of our own for tests, with a pretended service on it."""
import asyncio
import contextlib
import functools
import inspect
import subprocess

from gshelper.bus import Bus


@contextlib.contextmanager
def system_bus(monkeypatch):
    p = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--nosyslog", "--print-address"], stdout=subprocess.PIPE, text=True)
    try:
        monkeypatch.setenv("DBUS_SYSTEM_BUS_ADDRESS", p.stdout.readline().strip())
        yield
    finally:
        p.terminate()
        p.wait()


def on_a_bus(service, part):
    """For tests like "async def test(service, part, ...)": service() is started on a bus, part(bus) belongs to the helper.
    All of it runs in one loop."""
    def wrap(test):
        def run(monkeypatch, **args):
            async def go():
                with system_bus(monkeypatch):
                    s = service()
                    await s.start()
                    bus = await Bus().connect()
                    p = part(bus)
                    await p.mirror.start()
                    await asyncio.wait_for(test(s, p, **args), 20)
                    s.stop(), bus.close()
                    await asyncio.gather(bus.ended(), s.bus.wait_for_disconnect(), return_exceptions=True)
            asyncio.run(go())
        functools.update_wrapper(run, test)
        own = list(inspect.signature(test).parameters.values())[2:]
        run.__signature__ = inspect.Signature([inspect.Parameter("monkeypatch", inspect.Parameter.KEYWORD_ONLY), *(p.replace(kind=p.KEYWORD_ONLY) for p in own)])
        return run
    return wrap


async def settled(true):
    for _ in range(200):
        if true():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("it did not happen")
