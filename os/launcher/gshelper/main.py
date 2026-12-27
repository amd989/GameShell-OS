"""Starts the helper: all its parts, and the socket."""
import asyncio
import logging
import signal
from pathlib import Path

from gshelper.bluetooth import Bluetooth
from gshelper.bus import Bus, Mirror
from gshelper.gateway import Gateway
from gshelper.power import Power
from gshelper.screen import Screen
from gshelper.server import Helper
from gshelper.sleep import Sleep
from gshelper.sound import Sound
from gshelper.speed import Speed
from gshelper.state import State
from gshelper.suspend import Machine
from gshelper.tinycloud import TinyCloud
from gshelper.status import Status
from gshelper.system import System
from gshelper.updates import Updates
from gshelper.volume import Volume
from gshelper.watch import Watch
from gshelper.wifi import Wifi

SOCKET, STATE = Path("/run/gs-helper/socket"), Path("/var/lib/gameshell/helper.json")


async def _main():
    state = State(STATE)
    screen, volume, power = Screen(state), Volume(state), Power(state)
    bus = Bus()
    wifi = Wifi(Mirror(bus, "org.freedesktop.NetworkManager", "/org/freedesktop"))
    bluetooth = Bluetooth(Mirror(bus, "org.bluez", "/"))
    updates = Updates(power)
    sound = Sound(volume, state)
    cloud = TinyCloud(state)
    speed = Speed(state)
    volume.sound = sound
    machine = Machine()
    sleep = Sleep(state, power, screen, speed, machine)
    speed.updating = lambda: updates.busy
    power.updating = sleep.updating = lambda: updates.busy or speed.locked()        # also one over SSH
    updates.testing = cloud.testing = lambda: speed.testing
    speed.sharing = lambda: state.get("tinycloud", False) or cloud.busy.locked()
    status = Status(volume, power, wifi)
    watch = Watch(wifi, power)
    helper = Helper([screen, volume, power, wifi, bluetooth, status, updates, sound, cloud, Gateway(wifi), System(state), speed, sleep])
    speed.begin()
    sleep.begin()
    try:
        await _serve(helper, cloud, bus, wifi, bluetooth, volume, power, status, updates, sound, speed, sleep, watch)
    finally:
        machine.close()
        speed.close()                               # normal speed, and no note that looks like a freeze


async def _serve(helper, cloud, bus, wifi, bluetooth, volume, power, status, updates, sound, speed, sleep, watch):
    await helper.listen(SOCKET)
    asyncio.get_running_loop().create_task(cloud.apply())        # an off may have been cut short
    await bus.connect()
    await wifi.mirror.start()
    await bluetooth.mirror.start()
    end = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, end.set)
    jobs = [asyncio.create_task(j) for j in (volume.run(), power.run_light(), power.run_battery(), status.run(), updates.follow(), sound.follow(), speed.follow(), sleep.follow(), watch.follow(), bus.ended(), end.wait())]
    done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
    for j in done:
        j.result()                                  # one that broke ends the helper; systemd starts it again


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(_main())
