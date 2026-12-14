"""The screen's light: 1 to 9 as on 0.5, dimmed or off while nobody uses the GameShell."""
from pathlib import Path

from gshelper.server import Int, OneOf, Refused, command


class Screen:
    def __init__(self, state, root=Path("/")):
        self.state = state
        self.light = next(iter((root / "sys/class/backlight").glob("*/brightness")), None)      # none while a TV is used
        there = self._read()
        self.value = min(9, max(1, state.get("brightness", there or 5)))
        if self.light:
            self._write(self.value)

    def _read(self):
        try:
            return int(self.light.read_text())
        except (AttributeError, OSError, ValueError):
            return None

    def _write(self, value):
        try:
            self.light.write_text(str(value))
        except (AttributeError, OSError):
            raise Refused("The light of the screen cannot be changed.")

    @command("brightness", to=Int(1, 9))
    def brightness(self, to=None):
        if to is not None:
            self._write(to)
            self.value = to
            self.state.set("brightness", to)
        return self.value

    @command("screen", to=OneOf("on", "dim", "off"))
    def screen(self, to):
        if self.light:
            self._write({"on": self.value, "dim": min(1, self.value), "off": 0}[to])
        return to

    def alone(self):
        """The launcher is gone, maybe crashed while the screen was off."""
        self.screen("on")
