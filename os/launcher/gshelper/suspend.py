"""Deep sleep, the part that touches the hardware and systemd. When to sleep, and in which order, is for sleep.py.

While the GameShell is awake Crust waits for a report after each waking. If none comes, it leaves a sign in a register of the
clock chip and restarts the GameShell (os/sleep/crust/0002-restart-when-nobody-reports.patch)."""
import asyncio
import logging
import mmap
import os
import struct
import subprocess
from pathlib import Path

from gsbase import bootstate

log = logging.getLogger("helper")
CLOCK, REPORT, SIGN = 0x01f00000, 0x110, 0x114      # the clock chip, and two of its registers
REPORTED, DID_NOT_WAKE = 0x600d600d, 0xbad5eeb0
STOPPED = ("gs-launcher.service", "user@1000.service")      # the menu with the game in it; music and sound
WAKES = ("1f00000.rtc", "axp221-pek")               # the clock and the button. Nothing else may
RTC = "sys/class/rtc/rtc0/"
BUTTON, POWER_KEY, EVENT = "axp20x-pek", 116, "LLHHi"
PATIENCE = 5                                        # seconds for each systemctl
LATER = 10                                          # seconds until systemd may ask what was stopped whether it lives


async def _run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try:
        out = (await p.communicate())[0].decode(errors="replace")
    finally:
        if p.returncode is None:                    # waiting for it was given up
            p.kill()
    return p.returncode, out


class Machine:
    def __init__(self, root=Path("/"), run=_run, inhibit="systemd-inhibit"):
        self.root, self.run, self.inhibit = root, run, inhibit
        self.memory = self.child = self.button = self.due = self.later = None

    def _read(self, name):
        try:
            return (self.root / name).read_text().strip()
        except (OSError, ValueError):
            return ""

    def _write(self, name, text):
        (self.root / name).write_text(text)

    def deep(self):
        """Did this start come through the second boot loader, with Crust?"""
        return bootstate.sleeps(self.root)

    # ---- stopping everything where it is
    async def _systemctl(self, *what):
        try:
            code, out = await asyncio.wait_for(self.run("systemctl", *what), PATIENCE)
        except TimeoutError:
            raise OSError("systemctl %s: no answer" % " ".join(what))
        if code:
            log.warning("systemctl %s: %s", " ".join(what), out.strip()[-200:])

    async def stop(self):
        if self.later:
            self.later.cancel()
        await self._systemctl("service-watchdogs", "no")        # what is stopped cannot say that it lives
        for unit in STOPPED:
            await self._systemctl("freeze", unit)

    async def go_on(self):
        for unit in reversed(STOPPED):
            try:
                await self._systemctl("thaw", unit)
            except OSError as e:
                log.warning("%s", e)
        if self.later:
            self.later.cancel()
        self.later = asyncio.create_task(self._watch_again())

    async def _watch_again(self):
        await asyncio.sleep(LATER)
        await self.watchdogs()

    async def watchdogs(self):
        try:
            await self._systemctl("service-watchdogs", "yes")
        except OSError as e:
            log.warning("%s", e)

    # ---- who may wake it
    def only_button(self):
        for f in (self.root / "sys/class/wakeup").glob("*/device"):
            want = "enabled" if f.resolve().name in WAKES else "disabled"
            try:
                switch = f / "power/wakeup"
                if switch.read_text().strip() != want:
                    switch.write_text(want)
            except OSError as e:
                log.warning("%s: %s", f, e)

    def alarm(self, seconds):
        self._write(RTC + "wakealarm", "0")         # it takes no new one while there is an old one
        self.due = None
        if seconds is not None:
            self.due = int(self._read(RTC + "since_epoch")) + seconds
            self._write(RTC + "wakealarm", str(self.due))

    def rang(self):
        now = self._read(RTC + "since_epoch")
        return self.due is not None and now.isdigit() and int(now) >= self.due

    # ---- asleep
    def sleep(self, report=True):
        """Comes back when it is awake again. OSError: the kernel would not."""
        self._registers()                           # now, so that nothing has to be opened after waking
        self._write("sys/power/mem_sleep", "deep")
        try:
            self._write("sys/power/state", "mem")
        finally:
            if report:
                self.report()

    def _registers(self):
        if self.memory is None:
            with open(self.root / "dev/mem", "r+b") as f:
                self.memory = mmap.mmap(f.fileno(), 4096, offset=CLOCK)
        return self.memory

    def report(self):
        try:
            struct.pack_into("<I", self._registers(), REPORT, REPORTED)
        except (OSError, ValueError) as e:
            log.warning("the registers: %s", e)

    def failed(self):
        """Did Crust restart the GameShell because it did not wake up? The sign is taken away."""
        try:
            found = struct.unpack_from("<I", self._registers(), SIGN)[0] == DID_NOT_WAKE
            if found:
                struct.pack_into("<I", self.memory, SIGN, 0)
            return found
        except (OSError, ValueError) as e:
            log.warning("the registers: %s", e)
            return False

    # ---- the button
    def fileno(self):
        if self.button is None:
            for f in sorted((self.root / "sys/class/input").glob("event*/device/name")):
                if self._read(f.relative_to(self.root)) == BUTTON:      # the keypad may go away at this very moment
                    try:
                        self.button = os.open(self.root / "dev/input" / f.parent.parent.name, os.O_RDONLY | os.O_NONBLOCK)
                    except OSError as e:
                        log.warning("%s: %s", BUTTON, e)
                    break
        return self.button

    def presses(self):
        """What the button did since the last call: 1 pressed, 0 let go."""
        found, size = [], struct.calcsize(EVENT)
        while self.fileno() is not None:
            try:
                raw = os.read(self.button, size * 64)
            except BlockingIOError:
                break
            except OSError as e:                    # gone. fileno() finds it again
                log.warning("%s: %s", BUTTON, e)
                os.close(self.button)
                self.button = None
                break
            if not raw:
                break
            found += [v for _, _, kind, code, v in struct.iter_unpack(EVENT, raw[:len(raw) // size * size]) if kind == 1 and code == POWER_KEY and v in (0, 1)]
        return found

    # ---- systemd's lock for the button
    def holds(self):
        return self.child is not None and self.child.poll() is None

    def take(self):
        """While this child lives, a press is ours. It ends when we do, however that happens: then its input ends."""
        if not self.holds():
            self.child = subprocess.Popen((self.inhibit, "--what=handle-power-key", "--mode=block", "--who=GameShell", "--why=Sleep", "cat"),
                                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)

    def drop(self):
        if self.child:
            self.child.stdin.close()
            try:
                self.child.wait(2)
            except subprocess.TimeoutExpired:
                self.child.kill()
            self.child = None

    def close(self):
        self.drop()
        if self.button is not None:
            os.close(self.button)
            self.button = None
