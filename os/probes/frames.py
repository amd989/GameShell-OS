#!/usr/bin/python3
"""How many new pictures a second does the display get, from any program? As root: frames.py [seconds]
Reads which picture the display driver shows, over and over. A program that waits for the screen changes it at every turn."""
import glob, re, subprocess, sys, time

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10
found = glob.glob("/sys/kernel/debug/dri/*/state")
if not found:
    subprocess.run(["mount", "-t", "debugfs", "none", "/sys/kernel/debug"])
    found = glob.glob("/sys/kernel/debug/dri/*/state")
if not found:
    sys.exit("the display driver does not tell which picture it shows")
shown = re.compile(rb"^\s*fb=([1-9]\d*)", re.M)
temp = lambda: int(open("/sys/class/thermal/thermal_zone0/temp").read()) // 1000
last, changes, looks, warmest, start = None, 0, 0, 0, time.monotonic()
while time.monotonic() - start < seconds:
    with open(found[0], "rb") as f:
        now = shown.findall(f.read())
    changes += last is not None and now != last
    last, looks = now, looks + 1
    if looks % 100 == 0:
        warmest = max(warmest, temp())
    time.sleep(0.003)
t = time.monotonic() - start
print("%.1f new pictures a second over %.0f s (looked %.0f times a second), warmest %d °C" % (changes / t, t, looks / t, warmest))
