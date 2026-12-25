"""Is this GameShell all right? One line per thing that can be read by a program."""
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from gsbase import bootstate

HOT, COLD = 95, 10          # °C: outside of this the sensor is broken or the board is in trouble
NORMAL, FASTER = 1008000, {1200: 1200000, 1400: 1392000}       # kHz; what Settings > Speed offers
MB = 1 << 20


@dataclass(frozen=True)
class Result:
    name: str
    status: str             # "ok" | "bad" | "info"
    detail: str


class System:
    """Files below a root folder, so tests can bring their own."""
    def __init__(self, root, failed_units):
        self.root, self.failed_units = Path(root), failed_units

    def find(self, pattern):
        return sorted(self.root.glob(pattern))

    def read(self, pattern):
        """The first readable match, or None."""
        for f in self.find(pattern):
            try:
                return f.read_text(errors="replace").strip()
            except OSError:
                pass
        return None


def _zone(s):
    for z in s.find("sys/class/thermal/thermal_zone*"):
        if s.read(str((z / "type").relative_to(s.root))) == "cpu-thermal":
            return z
    return None


def temperature(s):
    z = _zone(s)
    if not z:
        return "bad", "no sensor"
    t = int((z / "temp").read_text()) / 1000
    return "ok" if COLD <= t <= HOT else "bad", "%d °C" % round(t)


def cooling(s):
    z = _zone(s)
    return ("ok", "slows the CPU") if z and list(z.glob("cdev[0-9]*")) else ("bad", "nothing slows the CPU down")


def _raised(s):
    """The speed that the helper says it has switched on (gshelper/speed.py), or None."""
    try:
        return FASTER.get(json.loads(s.read("var/lib/gameshell/speed-run.json"))["mhz"])
    except (KeyError, TypeError, ValueError):
        return None


def cpu_max(s):
    """The limit in use. (cpuinfo_max_freq stays at the highest speed once a raised one was on.)"""
    khz = s.read("sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq")
    if not khz:
        return "bad", "unknown"
    limit, wanted = int(khz), _raised(s) or NORMAL
    if limit == wanted:
        return "ok", "%d MHz" % (limit // 1000)
    warm = any(s.read(str((d / "cur_state").relative_to(s.root))) not in (None, "0") for d in s.find("sys/class/thermal/cooling_device*")
               if (s.read(str((d / "type").relative_to(s.root))) or "").startswith("cpufreq"))
    return "ok" if limit < wanted and warm else "bad", "%d MHz, not %d%s" % (limit // 1000, wanted // 1000, ": slowed down by heat" if limit < wanted and warm else "")


def on_tv(s):
    return "gs.video=hdmi" in (s.read("proc/cmdline") or "").split()


def screen(s):
    if on_tv(s):
        for c in s.find("sys/class/drm/card*-HDMI*/status"):
            modes = (c.parent / "modes").read_text().split()
            if c.read_text().strip() == "connected" and modes:
                return "ok", "HDMI " + modes[0]
        return "bad", "started for HDMI, but there is no picture size"
    for c in s.find("sys/class/drm/card*-*/status"):
        if c.read_text().strip() == "connected" and "320x240" in (c.parent / "modes").read_text().split():
            return "ok", "320x240"
    return "bad", "not found"


def keypad(s):
    for v in s.find("sys/bus/usb/devices/*/idVendor"):
        if v.read_text().strip() == "4242" and (v.parent / "idProduct").read_text().strip() == "e131":
            return "ok", "found"
    return "bad", "not found"


def exists(pattern):
    def look(s):
        found = s.find(pattern)
        return ("ok", found[0].name) if found else ("bad", "not found")
    return look


def backlight(s):
    if on_tv(s):
        return "info", "off, the picture is on HDMI"
    return exists("sys/class/backlight/*")(s)


def sound(s):
    return ("ok", "found") if "sun8i" in (s.read("proc/asound/cards") or "") else ("bad", "not found")


def wifi(s):
    found = s.find("sys/class/net/*/wireless")
    if not found:
        return "bad", "not found"
    up = s.read("sys/class/net/%s/operstate" % found[0].parent.name) == "up"
    return "ok", "connected" if up else "not connected"


def battery(s):
    d = "sys/class/power_supply/axp20x-battery/"
    if s.read(d + "present") != "1":
        return "info", "not detected"
    return "info", "%s %%, %s" % (s.read(d + "capacity"), (s.read(d + "status") or "unknown").lower())


def games_part(s):
    reason = s.read("run/gs-card.txt")
    if reason:
        return "bad", reason
    for line in (s.read("proc/mounts") or "").splitlines():
        _, where, _, options = line.split()[:4]
        if where == "/data":
            if "rw" not in options.split(","):
                return "bad", "read only"
            v = os.statvfs(s.root / "data")
            free = v.f_bavail * v.f_frsize // MB
            return "ok" if free >= 100 else "bad", "%d MB free" % free
    return "bad", "not mounted"


def kernel(s):
    words = (s.read("proc/cmdline") or "").split()
    if "gs.kernel=new" in words:
        return "ok", "new"
    return "bad", "prev: the newest kernel did not start" if "gs.kernel=prev" in words else "unknown"


def sleep(s):
    return ("ok", "deep") if bootstate.sleeps(s.root) else ("bad", "started the old way")


def failed_units(s):
    failed = s.failed_units()
    return "bad" if failed else "ok", ", ".join(failed) or "none"


def memory(s):
    m = dict(l.split(":") for l in (s.read("proc/meminfo") or "").splitlines() if ":" in l)
    if "MemTotal" not in m:
        return "info", "unknown"
    free, total = (int(m[k].split()[0]) // 1024 for k in ("MemAvailable", "MemTotal"))
    return "info", "%d of %d MB free" % (free, total)


CHECKS = {"temperature": temperature, "cooling": cooling, "cpu_max": cpu_max, "screen": screen, "keypad": keypad,
          "backlight": backlight, "sound": sound,
          "3d": exists("sys/bus/platform/drivers/lima/*.gpu"), "wifi": wifi,
          "bluetooth": exists("sys/class/bluetooth/hci*"), "battery": battery, "games_part": games_part,
          "kernel": kernel, "sleep": sleep, "failed_units": failed_units, "memory": memory}


def _systemd_failed():
    o = subprocess.run(["systemctl", "--failed", "--plain", "--no-legend"], capture_output=True, text=True).stdout
    return [l.split()[0] for l in o.splitlines() if l.strip()]


def run_all(root=Path("/"), failed_units=_systemd_failed):
    s, results = System(root, failed_units), []
    for name, look in CHECKS.items():
        try:
            results.append(Result(name, *look(s)))
        except Exception as e:      # one broken check must not hide the others
            results.append(Result(name, "bad", "check failed: %s: %s" % (type(e).__name__, e)))
    return results


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    results = run_all()
    if "--json" in argv:
        print(json.dumps([asdict(r) for r in results], ensure_ascii=False))
    else:
        for r in results:
            print("%-4s  %-13s %s" % (r.status.upper() if r.status == "bad" else r.status, r.name, r.detail))
    return 1 if any(r.status == "bad" for r in results) else 0
