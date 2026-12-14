"""What the title bar shows, told to the launcher whenever it changes."""
import asyncio
import re
from pathlib import Path

from gshelper.server import command


def strength_of(link):
    """0 to 100 from the answer of "iw dev wlan0 link", or None without a connection."""
    m = re.search(r"signal: (-?\d+)", link)
    return max(1, min(100, 2 * (int(m[1]) + 100))) if m else None


async def _link():
    p = await asyncio.create_subprocess_exec("iw", "dev", "wlan0", "link", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    return (await p.communicate())[0].decode(errors="replace")


class Status:
    def __init__(self, volume, power, root=Path("/"), link=_link):
        self.volume, self.power, self.root, self.link, self.last, self.tell = volume, power, root, link, None, lambda e: None

    def _bluetooth(self):
        for f in (self.root / "sys/class/rfkill").glob("rfkill*/type"):
            if f.read_text().strip() == "bluetooth":
                return (f.parent / "soft").read_text().strip() == "0"
        return None

    @command("status")
    async def status(self):
        return {**self.power.battery(), "volume": self.volume.percent, "wifi": strength_of(await self.link()),
                "bluetooth": self._bluetooth(), "airplane": self.power.airplane()}

    async def look(self):
        now = await self.status()
        if now != self.last:
            self.last = now
            self.tell({"event": "status", **now})

    async def run(self):
        while True:
            try:
                await self.look()
            except OSError:                         # a radio that is just being switched
                pass
            await asyncio.sleep(3)
