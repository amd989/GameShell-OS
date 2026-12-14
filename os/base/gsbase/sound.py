"""Switches the sound chip on at every start. On a new card all its switches are off, and then it does not only stay
silent: it stops, and every program that plays sound waits for it forever. The volume is set once and then left alone:
alsa-restore keeps what the owner chose."""
import re
import subprocess
import sys
import time
from pathlib import Path

SWITCHES = (("AIF1 Slot 0 Digital DAC Playback Switch", "on,on"), ("DAC Playback Switch", "on,on"),
            ("Headphone Source Playback Route", "0,0"), ("Headphone Playback Switch", "on,on"))
# the first two stay at full, the last one is the volume
VOLUMES = (("AIF1 DA0 Playback Volume", "160,160"), ("DAC Playback Volume", "160,160"), ("Headphone Playback Volume", "50"))


def value(text):
    m = re.search(r"^  : values=(.*)$", text, re.M)
    return m and m.group(1)


def _amixer(what, name, *to):
    r = subprocess.run(["amixer", "-c0", what, "name='%s'" % name, *to], capture_output=True, text=True)
    return value(r.stdout) if r.returncode == 0 else None


def setup(mixer=_amixer):
    """Returns the controls that are not there."""
    new_card = set((mixer("cget", VOLUMES[0][0]) or "").split(",")) == {"0"}
    return [name for name, to in SWITCHES + (VOLUMES if new_card else ()) if mixer("cset", name, to) is None]


def main():
    for _ in range(50):
        if Path("/proc/asound/card0").exists():
            break
        time.sleep(0.2)
    missing = setup()
    if missing:
        print("the sound chip has no: " + ", ".join(missing), file=sys.stderr)
    return 1 if missing else 0
