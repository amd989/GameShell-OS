"""Updates, emulators that are removed or brought back, and extras. gs-update does the work, in a unit of its own: this helper and the
launcher may both be replaced by the update that they show."""
import asyncio
import json
import logging
from pathlib import Path

from gsgames import extras, systems
from gshelper.server import Refused, Text, command

log = logging.getLogger("helper")
ENOUGH = 20                                         # percent of the battery
# Switching off waits for it. If that happens all the same, it may still finish: no signal kills it for ten minutes.
UNIT = ("systemd-run", "--unit=gs-update", "--collect", "-q", "-p", "KillSignal=SIGCONT", "-p", "TimeoutStopSec=600",
        "systemd-inhibit", "--what=shutdown:handle-power-key", "--who=GameShell", "--why=An update is being installed", "gs-update", "--tell")


async def _run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    out = (await p.communicate())[0].decode(errors="replace")
    return p.returncode, out


class Updates:
    def __init__(self, power, run=_run, file=Path("/run/gs-update/state.json")):
        self.power, self.run, self.file, self.tell, self.last = power, run, file, lambda e: None, None
        self.starting = False                       # systemd does not know the unit yet
        self.testing = lambda: False                # the speed test: it may end in a freeze (speed.py)

    @command("update-state")
    def state(self):
        """What gs-update says, or None when nothing is going on and nothing is new."""
        try:
            s = json.loads(self.file.read_text())
            return s if s["phase"] and s["percent"] >= 0 else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    @property
    def busy(self):
        s = self.state()
        return bool(s) and s["phase"] != "done"

    @command("update-seen")
    def seen(self):
        if not self.busy:
            self.file.unlink(missing_ok=True)

    def _write(self, **state):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        part = self.file.with_suffix(".helper")
        part.write_text(json.dumps(state))
        part.rename(self.file)

    async def _start(self, *what):
        if self.busy:
            raise Refused("An update is running already.")
        if self.testing():
            raise Refused("The speed test is running.")
        b = self.power.battery()
        if not (b["battery"] is None or b["charging"] or b["usb"] or b["battery"] > ENOUGH):
            raise Refused("The battery is too low for this. Please connect the charger.")
        self._write(phase="looking", percent=0)
        self.starting = True
        try:
            code, out = await self.run(*UNIT, *what)
        finally:
            self.starting = False
        if code:
            log.warning("gs-update: %s", out)
            self.file.unlink(missing_ok=True)
            raise Refused("An update is running already.")

    @command("updates-check")
    async def check(self):
        code, out = await self.run("gs-update", "check", "--json")
        try:
            found = json.loads(out)
            return {"why": found["why"], "count": len(found["packages"]), "bytes": found["bytes"]}
        except (ValueError, KeyError, TypeError):
            log.warning("gs-update check: %s", out[-500:])
            raise Refused("Checking update failed")

    @command("updates-install")
    async def install(self):
        await self._start("install")

    # ---- emulators
    @command("emulators")
    async def emulators(self):
        ours = systems.packages()
        out = (await self.run("dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n", *ours))[1]
        there = {l.split()[0] for l in out.splitlines() if l.endswith(" installed")}
        return [{"package": p, "systems": names, "installed": p in there} for p, names in ours.items()]

    @staticmethod
    def _ours(package):
        if package not in systems.packages():
            raise Refused("That is not possible.")

    @command("emulator-remove", package=Text(60))
    async def remove(self, package):
        self._ours(package)
        await self._start("remove", package)

    @command("emulator-add", package=Text(60))
    async def add(self, package):
        self._ours(package)
        await self._start("add", package)

    # ---- extras (gsgames/extras.py)
    async def _added(self):
        """Those that are installed. Not by their marker file: it is there before the setup, and what did not finish can be
        added again."""
        out = (await self.run("dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n", *(x.package for x in extras.EXTRAS)))[1]
        ready = {l.split()[0] for l in out.splitlines() if l.endswith(" installed")}
        return [x for x in extras.EXTRAS if x.package in ready]

    @command("extras")
    async def extras(self):
        there = await self._added()
        return [{"id": x.id, "label": x.label, "note": x.note, "deot": x.deot, "added": x in there} for x in extras.EXTRAS]

    async def _packages(self, extra):
        """The packages of one extra, or of "all": those of D.E.O.T. that are not added yet. Nothing but the table's gets through."""
        there = await self._added() if extra == "all" else ()
        found = [x.package for x in extras.EXTRAS if x.id == extra or extra == "all" and x.deot and x not in there]
        if not found:
            raise Refused("That is not possible.")
        return found

    @command("extra-size", extra=Text(40))
    async def extra_size(self, extra):
        packages = await self._packages(extra)
        if self.busy:
            raise Refused("An update is running already.")
        code, out = await self.run("gs-update", "extra-size", *packages)
        try:
            found = json.loads(out.strip().rpartition("\n")[2])
            return {"why": found["why"], "bytes": found["bytes"], "room": found["room"]}
        except (ValueError, KeyError, TypeError):
            log.warning("gs-update extra-size: %s", out[-500:])
            raise Refused("Checking update failed")

    @command("extra-add", extra=Text(40))
    async def extra_add(self, extra):
        await self._start("extra-add", *await self._packages(extra))

    @command("extra-remove", extra=Text(40))
    async def extra_remove(self, extra):
        if extra == "all":
            raise Refused("That is not possible.")
        await self._start("extra-remove", *await self._packages(extra))

    # ---- how far it is
    async def look(self, check=False):
        if check and self.busy and not self.starting and (await self.run("systemctl", "is-active", "--quiet", "gs-update.service"))[0]:
            if self.busy and not self.starting:     # still: it was killed
                self._write(phase="done", percent=100, why="half", restart=False)
        now = self.state()
        if now != self.last:
            self.last = now
            if now:
                self.tell({"event": "update", **now})

    async def follow(self):
        n = 0
        while True:
            n += 1
            await self.look(check=n % 10 == 0)
            await asyncio.sleep(0.5 if self.busy else 2)
