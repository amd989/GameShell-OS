"""Starts the helper: all its parts, and the socket."""
import asyncio
import logging
import signal
from pathlib import Path

from gshelper.power import Power
from gshelper.screen import Screen
from gshelper.server import Helper
from gshelper.state import State
from gshelper.status import Status
from gshelper.system import System
from gshelper.volume import Volume

SOCKET, STATE = Path("/run/gs-helper/socket"), Path("/var/lib/gameshell/helper.json")


async def _main():
    state = State(STATE)
    screen, volume, power = Screen(state), Volume(state), Power(state)
    status = Status(volume, power)
    helper = Helper([screen, volume, power, status, System(state)])
    await helper.listen(SOCKET)
    end = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, end.set)
    jobs = [asyncio.create_task(j) for j in (volume.run(), power.run_light(), power.run_battery(), status.run(), end.wait())]
    done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
    for j in done:
        j.result()                                  # one that broke ends the helper; systemd starts it again


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(_main())
