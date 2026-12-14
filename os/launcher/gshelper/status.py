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
        self.age, self.strength = 0, None

    def _bluetooth(self):
        for f in (self.root / "sys/class/rfkill").glob("rfkill*/type"):
            if f.read_text().strip() == "bluetooth":
                return (f.parent / "soft").read_text().strip() == "0"
        return None

    async def _wifi(self):
        """Asking costs a program of its own, so not at every look."""
        if self.age >= 4 or self.strength is None:
            self.age, self.strength = 0, strength_of(await self.link())
        return self.strength

    @command("status")
    async def status(self):
        return {**self.power.battery(), "volume": self.volume.percent, "wifi": await self._wifi(),
                "bluetooth": self._bluetooth(), "airplane": self.power.airplane()}

    async def look(self):
        self.age += 1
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
