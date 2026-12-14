#!/usr/bin/python3
"""How fast is the launcher, on the GameShell itself? As root, with the launcher on its home page: launcher_speed.py [times]
Presses buttons by program and watches which picture the display shows, as frames.py does. It ends where it began."""
import fcntl, glob, re, statistics, struct, subprocess, sys, time

times = int(sys.argv[1]) if len(sys.argv) > 1 else 10
state = [f for f in glob.glob("/sys/kernel/debug/dri/*/state")]
if not state:
    subprocess.run(["mount", "-t", "debugfs", "none", "/sys/kernel/debug"])
    state = glob.glob("/sys/kernel/debug/dri/*/state")
f = [open(s, "rb", buffering=0) for s in state if re.search(rb"fb=[1-9]", open(s, "rb").read())][0]


def shown():
    f.seek(0)
    return re.search(rb"^\s*fb=([1-9]\d*)", f.read(), re.M)[1]


u = open("/dev/uinput", "wb", buffering=0)
fcntl.ioctl(u, 0x40045564, 1)
for c in range(1, 120):
    fcntl.ioctl(u, 0x40045565, c)
fcntl.ioctl(u, 0x405C5503, struct.pack("HHHH80sI", 3, 0x4242, 0xE131, 1, b"GameShell keypad (program)", 0))
fcntl.ioctl(u, 0x5501)
time.sleep(3)
KEY = dict(UP=103, DOWN=108, LEFT=105, RIGHT=106, A=36, B=37)


def event(code, value):
    u.write(struct.pack("LLHHi", 0, 0, 1, code, value) + struct.pack("LLHHi", 0, 0, 0, 0, 0))


def press(name):
    """Milliseconds until the first new picture."""
    before = shown()
    t = time.monotonic()
    event(KEY[name], 1), event(KEY[name], 0)
    while shown() == before and time.monotonic() - t < 2:
        pass
    return (time.monotonic() - t) * 1000


def slide(name):
    """New pictures a second while the row of icons moves."""
    press(name)
    seen, last, t, end = 1, shown(), time.monotonic(), time.monotonic()
    while time.monotonic() - t < 0.6:
        now = shown()
        if now != last:
            seen, last, end = seen + 1, now, time.monotonic()
    return seen / (end - t)


def report(what, values, unit):
    print("%-34s %6.1f %s, worst %.1f" % (what, statistics.median(values), unit, max(values) if unit == "ms" else min(values)))


def pss():
    total = 0
    for p in subprocess.run(["pgrep", "-f", "gs-launcher|gs-helper"], capture_output=True, text=True).stdout.split():
        try:
            m = re.search(r"^Pss: +(\d+)", open("/proc/%s/smaps_rollup" % p).read(), re.M)
            kb = int(m[1]) if m else 0
        except OSError:
            continue
        total += kb
    return total / 1024


slides = [slide(n) for n in ["RIGHT", "LEFT"] * times]
report("sliding icons", slides, "pictures a second")
press("LEFT"), time.sleep(0.6), press("A"), time.sleep(0.6)         # Settings
presses = []
for n in ["DOWN"] * times + ["UP"] * times:
    presses.append(press(n))
    time.sleep(0.35)
report("button to picture, in a list", presses, "ms")
opened = []
for _ in range(times):
    time.sleep(0.5)
    opened.append(press("B"))
    time.sleep(0.5)
    opened.append(press("A"))
report("button to picture, other page", opened, "ms")
time.sleep(0.5), press("B"), time.sleep(0.5), press("RIGHT")
print("%-34s %6.1f MB" % ("memory of launcher and helper", pss()))
up = subprocess.run(["systemctl", "show", "-P", "ActiveEnterTimestampMonotonic", "gs-launcher"], capture_output=True, text=True).stdout
print("%-34s %6.1f s" % ("menu after the kernel started", int(up) / 1e6))
