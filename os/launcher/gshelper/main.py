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
from gshelper.sound import Sound
from gshelper.state import State
from gshelper.tinycloud import TinyCloud
from gshelper.status import Status
from gshelper.system import System
from gshelper.updates import Updates
from gshelper.volume import Volume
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
    volume.sound = sound
    power.updating = lambda: updates.busy
    status = Status(volume, power, wifi)
    helper = Helper([screen, volume, power, wifi, bluetooth, status, updates, sound, cloud, Gateway(wifi), System(state)])
    await helper.listen(SOCKET)
    asyncio.get_running_loop().create_task(cloud.apply())        # an off may have been cut short
    await bus.connect()
    await wifi.mirror.start()
    await bluetooth.mirror.start()
    end = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, end.set)
    jobs = [asyncio.create_task(j) for j in (volume.run(), power.run_light(), power.run_battery(), status.run(), updates.follow(), sound.follow(), bus.ended(), end.wait())]
    done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
    for j in done:
        j.result()                                  # one that broke ends the helper; systemd starts it again


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(_main())
