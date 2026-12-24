#!/usr/bin/python3
"""Freezes the GameShell, to see it come back by itself (Settings > Speed: the watchdog). As root: python3 freeze.py --yes
Nothing on the card changes. Without a raised speed there is no watchdog, and only the power button ends it (hold it).

Four endless loops that go before everything else, one on each core, so that systemd cannot feed the watchdog. The kernel
keeps 5 % of the time for normal programs all the same, in two ways; both are switched off until the next start."""
import glob, json, os, sys, time

if sys.argv[1:] != ["--yes"]:
    sys.exit(__doc__)
try:
    with open("/var/lib/gameshell/speed-run.json") as f:
        print("at", json.load(f)["mhz"], "MHz")
except (OSError, ValueError, KeyError):
    sys.exit("normal speed, so no watchdog: it would never come back")
servers = glob.glob("/sys/kernel/debug/sched/fair_server/cpu*/runtime")
if len(servers) != os.cpu_count():
    sys.exit("no /sys/kernel/debug/sched/fair_server: it would not freeze")
os.sync()
for name, text in [("/proc/sys/kernel/sched_rt_runtime_us", "-1")] + [(s, "0") for s in servers]:
    with open(name, "w") as f:
        f.write(text)
print("freezing at", time.strftime("%H:%M:%S"), flush=True)
time.sleep(0.5)                                     # so that this line arrives over SSH
for core in range(os.cpu_count()):
    if os.fork() == 0:
        os.sched_setaffinity(0, {core})
        os.sched_setscheduler(0, os.SCHED_FIFO, os.sched_param(99))
        while True:
            pass
