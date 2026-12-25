#!/usr/bin/env python3
"""The round for Sleep on a GameShell, as root (docs/os/stage-6-sleep-checklist.md). Wi-Fi goes while it sleeps, so start the long
ones with: systemd-run --unit=sleep-round --collect -p StandardOutput=file:/var/log/sleep-round.txt python3 sleep_round.py hundred
  state           which start this is, what it can, how often it slept, the marks on the first part
  lock            a stopped program with a watchdog of 5 s lives on; with the helper's lock a press does not switch off (press it)
  sleeps N [S]    N sleeps of S seconds (12), woken by the clock, with nothing woken in between; then what changed
  hundred         sleeps 100
  silent          one sleep after which nobody reports: Crust has to restart the GameShell
  low             as if the battery were at 4 %, for 30 s: Sleep in Home refuses, and a press only makes the green light blink fast
  clear           the made-up readings away"""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

TEST, BOOT = Path("/run/gs-sleep-test.json"), Path("/boot")


def read(p):
    try:
        return Path(p).read_text().strip()
    except OSError as e:
        return "(%s)" % e.strerror


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def ask(do, wait_for=None, seconds=30, **args):
    """The helper's answer; then the event, when one is named."""
    with socket.socket(socket.AF_UNIX) as s:
        s.connect("/run/gs-helper/socket")
        s.sendall(json.dumps({"id": 1, "do": do, **args}).encode() + b"\n")
        s.settimeout(seconds)
        answer = None
        for line in s.makefile():
            m = json.loads(line)
            if m.get("id") == 1:
                answer = m
                if not wait_for or not m["ok"]:
                    return m, None
            if answer and m.get("event") == wait_for:
                return answer, m
    sys.exit("the helper ended meanwhile: journalctl -b -u gs-helper")


def facts():
    return {"start": read("/proc/sys/kernel/random/boot_id"), "menu": sh("systemctl", "show", "-P", "MainPID", "gs-launcher.service"),
            "restarts": sh("systemctl", "show", "-P", "NRestarts", "gs-launcher.service"), "failed units": sh("systemctl", "--failed", "--plain", "--no-legend"),
            "slept": int(read("/sys/power/suspend_stats/success")), "refused": int(read("/sys/power/suspend_stats/fail"))}


def state():
    print("command line:", read("/proc/cmdline"))
    print("kinds of sleep:", read("/sys/power/mem_sleep"), "| cores:", read("/sys/devices/system/cpu/online"))
    print("marks:", sorted(str(p.relative_to(BOOT)) for p in [*BOOT.glob("sleep*"), *BOOT.glob("sleep/*")]))
    print("helper:", ask("sleep-state")[0], "| locks:", sh("systemd-inhibit", "--list", "--no-legend"))
    print(facts())


def lock():
    unit = "gs-watchdog-test"
    subprocess.run(["systemd-run", "-q", "--unit=" + unit, "--collect", "-p", "Type=notify", "-p", "NotifyAccess=all", "-p", "WatchdogSec=5", "sh", "-c",
                    "systemd-notify --ready; while :; do systemd-notify WATCHDOG=1; sleep 1; done"], check=True)
    pid = sh("systemctl", "show", "-P", "MainPID", unit)
    try:
        subprocess.run(["systemctl", "service-watchdogs", "no"], check=True), subprocess.run(["systemctl", "freeze", unit], check=True)
        time.sleep(12)
        subprocess.run(["systemctl", "thaw", unit], check=True)
        time.sleep(3)
    finally:
        subprocess.run(["systemctl", "service-watchdogs", "yes"])
    time.sleep(8)
    print("stopped for 12 s with a watchdog of 5 s:", "lives on" if sh("systemctl", "show", "-P", "MainPID", unit) == pid else "WAS ENDED")
    subprocess.run(["systemctl", "stop", unit])


def sleeps(n, seconds=12):
    TEST.write_text(json.dumps({"battery": 50, "every": seconds, "looks": n}))
    before, wall = facts(), time.time()
    try:
        answer, event = ask("sleep", "awake", seconds=n * 30 + 60)
    finally:
        TEST.unlink(missing_ok=True)
    after = facts()
    print("answer:", answer, "event:", event)
    print("slept %d of %d times, refused %d, in %d s" % (after["slept"] - before["slept"], n, after["refused"] - before["refused"], time.time() - wall))
    print("changed:", {k: (before[k], after[k]) for k in before if before[k] != after[k] and k not in ("slept", "refused")} or "nothing")
    print("in the log:", sh("journalctl", "-q", "-p", "3", "--since", "@%d" % wall) or "nothing bad")
    time.sleep(20)
    print("Wi-Fi:", sh("nmcli", "-t", "-f", "DEVICE,STATE", "device"))
    print(sh("gs-check"), flush=True)


def silent():
    TEST.write_text('{"every": 12, "looks": 1, "silent": true}')
    print("asleep; it has to restart by itself about 36 s after waking", flush=True)
    ask("sleep", "awake", seconds=120)


def low():
    TEST.write_text('{"battery": 4}')
    print(ask("sleep")[0], flush=True)
    time.sleep(30)
    TEST.unlink(missing_ok=True)


def main(what="help", *more):
    if what == "clear":
        TEST.unlink(missing_ok=True)
    elif what == "sleeps":
        sleeps(*map(int, more))
    elif what == "hundred":
        sleeps(100)
    elif what in ("state", "lock", "silent", "low"):
        globals()[what]()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:])
