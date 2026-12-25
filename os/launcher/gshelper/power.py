"""Battery, power light, airplane mode, switching off."""
import asyncio
import subprocess
import time
from pathlib import Path

from gshelper.server import Bool, OneOf, Refused, command

EMPTY, LOW = 2, (10, 5)                             # percent. 0.5 switched off below 2, without a word


def _run(*cmd):
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)


class Power:
    def __init__(self, state, root=Path("/"), run=_run):
        self.state, self.root, self.run, self.tell = state, root, run, lambda e: None
        self.updating = lambda: False
        self.mode, self.urgent, self.warned, self.shown = "on", False, 100, None
        self.asleep = False                         # sleep.py: it looks after the battery itself then
        self.hurried, self.again = 0, asyncio.Event()

    def _read(self, name, default=""):
        try:
            return (self.root / name).read_text().strip()
        except OSError:
            return default

    @command("battery")
    def battery(self):
        b = "sys/class/power_supply/axp20x-"
        usb, there = self._read(b + "usb/online") == "1", self._read(b + "battery/present") == "1"
        capacity = self._read(b + "battery/capacity")
        return {"battery": int(capacity) if there and capacity.isdigit() else None,
                "charging": there and self._read(b + "battery/status") == "Charging", "usb": usb}

    @command("notices", to=Bool)
    def notices(self, to=None):
        """Does the launcher say when the battery is low? The light blinks in any case, and an empty battery ends it all."""
        if to is not None:
            self.state.set("notices", to)
        return self.state.get("notices", True)

    def look(self):
        """Every few seconds: is the battery running out?"""
        if self.asleep:
            return
        b = self.battery()
        if b["battery"] is None or b["charging"]:
            self.urgent, self.warned = False, 100
            return
        step = min((s for s in LOW if b["battery"] < s), default=100)
        self.urgent = step < 100
        if step < self.warned and self.notices():
            self.tell({"event": "battery-low", "value": step})
        self.warned = step
        if b["battery"] <= EMPTY and not b["usb"]:      # a charger that has stopped, too warm for example, says "Not charging"
            self.empty()

    @command("power", to=OneOf("off", "reboot"))
    def power(self, to):
        if self.updating():
            raise Refused("An update is being installed. One moment, please.")
        self.run("systemctl", "poweroff" if to == "off" else "reboot")
        return to

    def empty(self):
        """The battery is. That cannot wait for anything."""
        self.run("systemctl", "--check-inhibitors=no", "poweroff") if self.updating() else self.run("systemctl", "poweroff")

    @command("wifi-saving", to=Bool)
    def wifi_saving(self, to):
        self.run("iw", "dev", "wlan0", "set", "power_save", "on" if to else "off")
        return to

    # ---- the green light
    @command("light", to=OneOf("on", "off", "blink"))
    def light(self, to):
        self.mode = to
        return to

    def alone(self):
        self.mode = "on"

    def lit(self, t):
        """Is the light on at this moment? A slow blink: the screen is off. A fast one: the battery is nearly empty, or no
        for a moment (hurry)."""
        if self.asleep:
            return True
        if self.urgent or t < self.hurried:
            return t % 0.5 < 0.25
        return self.mode == "on" or self.mode == "blink" and t % 2 < 0.4

    def hurry(self, seconds):
        """The button was pressed, and it does not go to sleep now."""
        self.hurried = time.monotonic() + seconds
        self.again.set()

    def _show(self, on):
        if on != self.shown:
            self.shown = on
            for f in (self.root / "sys/class/leds").glob("*power/brightness"):
                try:
                    f.write_text(str(int(on)))
                except OSError:
                    pass

    async def run_light(self):
        while True:
            now = time.monotonic()
            self._show(self.lit(now))
            quick = self.mode == "blink" or self.urgent or now < self.hurried
            self.again.clear()
            try:
                await asyncio.wait_for(self.again.wait(), 0.1 if quick else 1.0)
            except TimeoutError:
                pass

    async def run_battery(self):
        while True:
            self.look()
            await asyncio.sleep(10)

    # ---- radio
    @command("airplane", to=Bool)
    def airplane(self, to=None):
        radios = [f.parent for f in (self.root / "sys/class/rfkill").glob("rfkill*/soft")]
        if to is not None:
            for r in radios:
                (r / "soft").write_text(str(int(to)))
        wifi = [r for r in radios if (r / "type").read_text().strip() == "wlan"] or radios
        return bool(wifi) and all((r / "soft").read_text().strip() == "1" for r in wifi)
