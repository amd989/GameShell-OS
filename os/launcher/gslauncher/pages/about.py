"""What this GameShell is."""
import os
import re
from pathlib import Path

from gsbase import bootstate
from gslauncher.page import ICONS, HEIGHT, Page

VERSION = Path("/usr/share/gameshell/launcher-version")


def _read(path):
    try:
        return path.read_text(errors="replace")
    except OSError:
        return ""


def facts(root, kernel, launcher):
    """[(label, value)], only what is known."""
    cpu, memory = _read(root / "proc/cpuinfo"), re.search(r"MemTotal: +(\d+)", _read(root / "proc/meminfo"))
    line = lambda name: (re.findall(r"^%s\s*: (.+)$" % name, cpu, re.M) or [""])[0].strip()
    cores = re.findall(r"^processor\s*: (\d+)$", cpu, re.M)
    speed = _read(root / "sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq").strip()
    debian = _read(root / "etc/debian_version").strip()
    build = _read(root / "usr/share/gameshell/build").strip()            # gs-release: GitHub's build number
    sleep = "" if not (root / "sys/power/mem_sleep").exists() else "deep" if bootstate.sleeps(root) else "not available"
    found = [("Processor:", line("model name")), ("CPU cores:", str(int(cores[-1]) + 1) if cores else ""), ("CPU Mhz:", str(int(speed) // 1000) if speed.isdigit() else ""),
             ("Features:", line("Features")), ("Memory:", "%d MB" % (int(memory[1]) // 1024) if memory else ""), ("Kernel:", "Linux " + kernel), ("Launcher:", launcher), ("Sleep:", sleep),
             ("Build:", build if build not in ("", "0") else ""), ("OS Image:", "Debian " + debian if debian else "")]
    return [f for f in found if f[1]]


def version():
    return _read(VERSION).strip() or "?"


class About(Page):
    title, hints = "About", {"nav": "Nav", "b": "Back"}

    def __init__(self):
        self.y, self.high, self.rows = 0, 0, facts(Path("/"), os.uname().release, version())

    def key(self, name):
        if name in ("up", "down"):
            self.y = max(0, min(self.y + (20 if name == "down" else -20), max(0, self.high - HEIGHT + 10)))
        else:
            super().key(name)

    def draw(self, c):
        c.paper()
        c.icon(ICONS % "about_bg", (230, 10 - self.y))
        for i, l in enumerate(("open source", "open hardware")):
            c.text((271, 164 + 12 * i - self.y), l, "varela", 10, c.theme.seen("Black", "White", least=100), align="center")
        y = 10
        for label, value in self.rows:
            label = c.lang.tr(label)
            x = 10 + c.measure(label, "varela", 13)[0] + 8
            lines = c.wrapped(value, "varela", 12, max(60, 222 - x))[:5]
            c.text((10, y - self.y), label, "varela", 13, "Text")
            for i, l in enumerate(lines):
                c.text((x, y - self.y + 1 + 15 * i), l, "varela", 12, "Text")
            y += max(20, 15 * len(lines) + 7)
        self.high = y


def open(app):
    app.push(About())
