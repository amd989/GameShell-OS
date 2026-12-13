#!/usr/bin/python3
"""How long packets of sound wait for the radio: bluetooth_link.py <address> [idle|scans|busy|awake|off]...      Run as root.

Plays a quiet tone with bluez-alsa for a minute each with Wi-Fi idle, looking for networks, downloading, without its
power saving, and off. Run it as a service, because SSH goes away meanwhile.
A headset keeps roughly 0.1 to 0.2 s of sound in store: a packet that waits longer can be heard as a cut.
"""
import collections
import math
import struct
import subprocess
import sys
import time
import wave

SECONDS = 60


def sh(c):
    """Never longer than 25 s: with Wi-Fi starved by Bluetooth, a download can hang for many minutes."""
    subprocess.run(["timeout", "-k", "2", "25", "sh", "-c", c], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def waits(capture):
    """Seconds between handing each sound packet to the chip and the chip saying it is out."""
    pending, found = collections.defaultdict(collections.deque), []
    with open(capture, "rb") as f:
        f.seek(16)
        while len(head := f.read(24)) == 24:
            _, size, kind, _, t = struct.unpack(">IIIIq", head)
            data, kind = f.read(size), kind & 0xffff
            if kind == 4:                                   # sound on its way to the chip
                pending[struct.unpack_from("<H", data)[0] & 0xfff].append((t, size))
            elif kind == 3 and data[0] == 0x13:             # "so many packets are out"
                for n in range(data[2]):
                    handle, count = struct.unpack_from("<HH", data, 3 + 4 * n)
                    queue = pending[handle & 0xfff]
                    for _ in range(min(count, len(queue))):
                        sent, size = queue.popleft()
                        if size > 200:
                            found.append((t - sent) / 1e6)
    return found


def measure(name, device, meanwhile=None):
    monitor = subprocess.Popen(["btmon", "-w", "/tmp/link.snoop"], stdout=subprocess.DEVNULL)
    time.sleep(1)
    player = subprocess.Popen(["aplay", "-q", "-D", "bluealsa:DEV=" + device, "/tmp/quiet.wav"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.monotonic() + 2 * SECONDS
    while player.poll() is None:
        if time.monotonic() > end:
            player.kill()
        if meanwhile:
            sh(meanwhile)
        time.sleep(1)
    monitor.terminate()
    monitor.wait()
    w = sorted(waits("/tmp/link.snoop"))
    if not w:
        return print("%-12s nothing was sent (player ended with %s)" % (name, player.returncode), flush=True)
    print("%-12s %5d packets, half within %3.0f ms, 99%% within %3.0f ms, longest %4.0f ms, over 100 ms: %d, over 200 ms: %d"
          % (name, len(w), w[len(w) // 2] * 1e3, w[len(w) * 99 // 100] * 1e3, w[-1] * 1e3,
             sum(x > .1 for x in w), sum(x > .2 for x in w)), flush=True)


CASES = {           # name: (before, meanwhile, after)
    "idle": ("true", None, "true"),
    "scans": ("true", "nmcli device wifi rescan; sleep 8", "true"),
    "busy": ("true", "apt-get -qq -d --reinstall -o Dir::Cache::archives=/tmp install linux-libc-dev libc6-dev "
                     "perl-modules-5.40; rm -f /tmp/*.deb; sleep 1", "true"),
    "awake": ("iw dev wlan0 set power_save off", None, "iw dev wlan0 set power_save on"),
    "off": ("nmcli radio wifi off", None, "nmcli radio wifi on"),
}


def main(device, names):
    with wave.open("/tmp/quiet.wav", "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(44100)
        f.writeframes(b"".join(struct.pack("<hh", *[int(500 * math.sin(2 * math.pi * 330 * n / 44100))] * 2)
                               for n in range(44100)) * SECONDS)
    sh("systemctl start bluealsa"), time.sleep(2)
    sh("bluetoothctl connect " + device), time.sleep(4)
    for name in names or CASES:
        before, meanwhile, after = CASES[name]
        sh(before), time.sleep(3)
        try:
            measure(name, device, meanwhile)
        finally:
            sh(after)


main(sys.argv[1], sys.argv[2:])
