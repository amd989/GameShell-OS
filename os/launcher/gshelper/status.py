"""What the title bar shows, told to the launcher whenever it changes."""
import asyncio
from pathlib import Path

from gshelper.server import command


class Status:
    def __init__(self, volume, power, wifi, root=Path("/")):
        self.volume, self.power, self.wifi, self.root, self.last, self.tell = volume, power, wifi, root, None, lambda e: None

    def _bluetooth(self):
        for f in (self.root / "sys/class/rfkill").glob("rfkill*/type"):
            if f.read_text().strip() == "bluetooth":
                return (f.parent / "soft").read_text().strip() == "0"
        return None

    @command("status")
    def status(self):
        return {**self.power.battery(), "volume": self.volume.percent, "wifi": self.wifi.strength(),
                "bluetooth": self._bluetooth(), "airplane": self.power.airplane()}

    def look(self):
        now = self.status()
        if now != self.last:
            self.last = now
            self.tell({"event": "status", **now})

    async def run(self):
        while True:
            try:
                self.look()
            except OSError:                         # a radio that is just being switched
                pass
            await asyncio.sleep(3)
