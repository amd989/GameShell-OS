"""The volume in 0.5's nine steps, and the keys for it: Shift+START and Shift+SELECT, everywhere, games included."""
import asyncio
import os
import struct
import subprocess

from gsbase.sound import _amixer
from gsgames.play import keypads
from gshelper.server import Bool, Int, Refused, command

CONTROL, SPEAKER = "Headphone Playback Volume", "Speaker Switch"       # the first one is the speaker's volume, too
FULL = 63
MIDDLE = (0, 10, 30, 45, 55, 65, 78, 88, 93, 98)                        # percent, by step
ENDS = (0, 20, 40, 50, 60, 70, 85, 90, 95, 100)
EVENT = "LLHHi"
KEYS = {78: 1, 74: -1}                                                  # keypad plus, keypad minus


def level(percent):
    return next(i for i, e in enumerate(ENDS) if percent <= e)


def _plugged():
    """Is a plug in that the board can notice?"""
    r = subprocess.run(["amixer", "-c0", "cget", "iface=CARD,name='Headphone Jack'"], capture_output=True, text=True)
    return "values=on" in r.stdout


class Volume:
    rescan = 5.0                                                        # seconds between looks for a keypad

    def __init__(self, state, mixer=_amixer, keypads=keypads, plugged=_plugged):
        self.state, self.mixer, self.keypads, self.plugged, self.tell = state, mixer, keypads, plugged, lambda e: None
        self.sound = None                                               # gshelper.sound: when an output other than the chip plays
        kept = state.get("volume", -1)
        self.level = kept if 0 <= kept <= 9 else level(self._percent())
        if kept == self.level:
            mixer("cset", CONTROL, self._raw())
        self.only = state.get("headphones", False) and mixer("cset", SPEAKER, "off") is not None

    def _percent(self):
        try:
            return round(int((self.mixer("cget", CONTROL) or "0").split(",")[0]) * 100 / FULL)
        except ValueError:
            return 0

    def _raw(self):
        return str(round(MIDDLE[self.level] * FULL / 100))

    @property
    def percent(self):
        return MIDDLE[self.sound.active()["level"] if self.sound else self.level]

    def _other(self):
        return self.sound is not None and self.sound.handles()

    @command("volume", to=Int(0, 9), step=Int(-1, 1))
    def volume(self, to=None, step=0):
        if self._other():
            now = self.sound.active()["level"]
            new = max(0, min(9, (now if to is None else to) + step))
            return self.sound.set(new) if to is not None or step else now
        new = max(0, min(9, (self.level if to is None else to) + step))
        if to is not None or step:
            old, self.level = self.level, new
            if self.mixer("cset", CONTROL, self._raw()) is None:
                self.level = old
                raise Refused("The sound chip does not answer.")
            self.state.set("volume", new)
        return self.level

    @command("headphones", to=Bool)
    def headphones(self, to=None):
        """The board cannot notice a plug with a microphone. So the player can say: no speaker."""
        if to is not None:
            if self.mixer("cget", SPEAKER) is None:
                raise Refused("The speaker cannot be switched off with this kernel.")
            if to or not self.plugged():                                # else the kernel does it, when the plug goes
                self.mixer("cset", SPEAKER, "off" if to else "on")
            self.only = to
            self.state.set("headphones", to)
        return self.only

    def key(self, step):
        try:
            self.volume(step=step)
        except Refused:
            return
        self.tell({"event": "volume", "value": self.sound.active()["level"] if self._other() else self.level})

    async def run(self):
        """Reads along on the keypad. It can be unplugged, and it can come later than this program."""
        loop, reading = asyncio.get_running_loop(), {}

        def read(fd, size=struct.calcsize(EVENT)):
            try:
                raw = os.read(fd, size * 64)
            except BlockingIOError:
                return
            except OSError:
                raw = b""
            if not raw:
                loop.remove_reader(fd)
                os.close(fd)
                reading.pop(next((k for k, v in reading.items() if v == fd), None), None)
                return
            for _, _, kind, code, value in struct.iter_unpack(EVENT, raw[:len(raw) // size * size]):
                if kind == 1 and value and code in KEYS:
                    self.key(KEYS[code])
        try:
            while True:
                for k in self.keypads():
                    if k not in reading:
                        try:
                            reading[k] = os.open(k, os.O_RDONLY | os.O_NONBLOCK)
                        except OSError:
                            continue
                        loop.add_reader(reading[k], read, reading[k])
                await asyncio.sleep(self.rescan)
                if self.only and self.mixer("cget", SPEAKER) == "on":   # by the kernel, after a plug went in and out
                    self.mixer("cset", SPEAKER, "off")
        finally:
            for fd in reading.values():
                loop.remove_reader(fd)
                os.close(fd)
