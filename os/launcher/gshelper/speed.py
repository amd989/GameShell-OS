"""Settings > Speed: 1200 and 1400 MHz, above the 1008 MHz that every GameShell can do. Overclocking.

One place decides which speed is right, once a second and after each command (settle), and only this one switches. A raised
speed needs: chosen and passed its test, a kernel noted as good, the launcher there, no open question, no gs-update at work.

Before the speed is raised, a note goes onto the card. An orderly end removes it. If it is still there after a start, the
GameShell froze or lost its power, and nothing is raised until the player has said so.

The self-test calculates at the new speed and compares with what came out at normal speed (os/kernel/speed-test.c). Passing it
is no proof, but a chip that cannot do it at all is found before a game or a save is at stake."""
import asyncio
import fcntl
import hashlib
import json
import logging
import os
import re
import subprocess
import time
from pathlib import Path

from gshelper.server import OneOf, Refused, command

log = logging.getLogger("helper")
NORMAL, SPEEDS = 1008, {1200: 1200000, 1400: 1392000}       # MHz as shown: kHz as the kernel has it
NORMAL_KHZ = 1008000
POLICY, BOOST = "sys/devices/system/cpu/cpufreq/policy0/", "sys/devices/system/cpu/cpufreq/boost"
NOTE, GOOD, LOCK = "var/lib/gameshell/speed-run.json", "run/gs-boot-ok", "run/gs-update/lock"     # the last two: gsbase
BATTERY, NEEDS_IT = "sys/class/power_supply/axp20x-battery/present", (1400,)
POWER = "At 1400 MHz the GameShell needs more power than USB alone gives. Put a battery in first."
WATCHDOG = ("busctl", "set-property", "org.freedesktop.systemd1", "/org/freedesktop/systemd1", "org.freedesktop.systemd1.Manager",
            "RuntimeWatchdogUSec", "t")
SIXTEEN = "16000000"                                # microseconds; the most this chip's watchdog can wait
SECONDS, SILENT = {1200: 60, 1400: 180}, 10          # of the test, at that speed; seconds without a word from the program
NOTHING = {"table": None, "chosen": NORMAL, "passed": [], "failed": [], "news": None}


async def _run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try:
        out = (await p.communicate())[0].decode(errors="replace")
    finally:
        _kill(p)                                    # waiting for it was given up
    return p.returncode, out


def _kill(p):
    if p.returncode is None:
        try:
            p.kill()
        except ProcessLookupError:
            pass


async def _start(*cmd):
    return await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)


def _last(*cmd):
    """At the very end, when nothing is waited for any more."""
    try:
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def _fsync(folder):
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Speed:
    def __init__(self, state, root=Path("/"), run=_run, write=lambda path, text: path.write_text(text), release=os.uname().release, last=_last,
                 start=_start, clock=time.monotonic, sleep=asyncio.sleep, sync=os.sync):
        self.state, self.root, self.run, self.write, self.release, self.last = state, root, run, write, release, last
        self.start, self.clock, self.sleep, self.sync = start, clock, sleep, sync
        self.tell = lambda e: None
        self.updating = self.sharing = lambda: False        # an update that only begins; TinyCloud. main.py sets both
        self.lock = asyncio.Lock()                  # one change of the speed at a time
        self.now = None                             # the raised speed that is on; 0: it should be off, but that did not work
        self.guarded = False                        # the watchdog is on
        self.broken = False                         # raising failed: not again until somebody chooses it again
        self.launcher = self.testing = self.halt = False
        self.asleep = False                         # sleep.py: normal speed on the way down and up
        self.job = self.program = None              # the test, and what it runs
        self.chip, self.table, self.memory, self.known = None, None, dict(NOTHING), False

    # ---- what the kernel says
    def _read(self, name):
        try:
            return (self.root / name).read_text().strip()
        except (OSError, ValueError):
            return ""

    def _there(self):
        """The raised speeds that this kernel has."""
        have = self._read(POLICY + "scaling_boost_frequencies").split()
        return [mhz for mhz, khz in SPEEDS.items() if str(khz) in have]

    def _power(self, mhz):
        """On USB alone (900 mA) the GameShell switched itself off two seconds into the test at 1400 MHz, and without power no
        watchdog starts it again. One busy core at that speed was fine, so it is not the chip."""
        return mhz not in NEEDS_IT or self._read(BATTERY) == "1"

    def _chip(self):
        """Stands for this one GameShell. The serial number itself is written nowhere."""
        serial = self._read("proc/device-tree/serial-number").strip("\0 \n")
        return hashlib.sha256(serial.encode()).hexdigest() if serial.strip("0") else None

    def _table(self):
        """Stands for our speeds and voltages. None: this kernel has none of them."""
        found = b""
        for d in sorted((self.root / "proc/device-tree/opp-table-cpu").glob("opp-*")):
            if (d / "turbo-mode").exists():
                found += (d / "opp-hz").read_bytes() + (d / "opp-microvolt").read_bytes()
        return hashlib.sha256(found).hexdigest() if found else None

    def _updating(self):
        """gs-update holds its lock as long as it changes something, however it ends."""
        try:
            with open(self.root / LOCK) as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return False
        except BlockingIOError:
            return True
        except OSError:
            return False

    # ---- what is remembered
    @staticmethod
    def _sound(m):
        """Is it a memory as we write it?"""
        def speeds(v):
            return type(v) is list and all(type(x) is int and x in SPEEDS for x in v)
        news = m.get("news", 0)
        return type(m.get("chosen")) is int and m["chosen"] in (NORMAL, *SPEEDS) and speeds(m.get("passed")) and speeds(m.get("failed")) and \
            (news is None or type(news) is dict and news.get("what") in ("asks", "failed") and speeds([news.get("mhz")]))

    def keep(self, **new):
        self.memory = {**self.memory, **new, "table": self.table or self.memory["table"]}
        if self.chip:                               # without a serial number: only until the next start
            self.state.set("speed", {"chip": self.chip, **self.memory})

    def _remember(self):
        self.chip, self.table = self._chip(), self._table()
        m = self.state.get("speed", {})
        # of this chip, and for this table; the older kernel has no table to compare
        self.known = bool(self.chip) and self._sound(m) and m.get("chip") == self.chip and self.table in (None, m.get("table"))
        self.memory = {k: m[k] if k != "table" else m.get(k) for k in NOTHING} if self.known else dict(NOTHING)

    # ---- the note on the card
    def _note(self):
        """None: there is none. {}: there is one, but nobody can read it."""
        f = self.root / NOTE
        if not f.exists():
            return None
        try:
            n = json.loads(f.read_bytes())
            return n if n["mhz"] in SPEEDS and type(n["test"]) is bool and type(n["boot"]) is str else {}
        except (OSError, ValueError, KeyError, TypeError):
            return {}

    def _boot(self):
        return self._read("proc/sys/kernel/random/boot_id")

    def _write_note(self, mhz, test):
        f = self.root / NOTE
        f.parent.mkdir(parents=True, exist_ok=True)
        part = f.with_suffix(".part")
        with open(part, "w") as out:
            json.dump({"mhz": mhz, "test": test, "boot": self._boot()}, out)
            out.flush()
            os.fsync(out.fileno())
        os.replace(part, f)
        _fsync(f.parent)                            # the name too: it has to be there after a freeze a moment later

    def _drop_note(self):
        f = self.root / NOTE
        try:
            if f.exists():
                f.unlink()
                _fsync(f.parent)
        except OSError as e:                        # a card that can only be read: the next start asks once more than it should
            log.warning("%s: %s", NOTE, e)

    def _froze(self, note):
        """It did not end in order. What was it doing?"""
        mhz = note.get("mhz", self.memory["chosen"])
        if not self.known or mhz not in SPEEDS:
            return                                  # a card from another GameShell
        log.warning("not switched off in order at %d MHz%s", mhz, ", in the test" if note.get("test") else "")
        if note.get("test"):
            self.keep(passed=[x for x in self.memory["passed"] if x != mhz], failed=sorted({*self.memory["failed"], mhz}),
                      chosen=NORMAL if self.memory["chosen"] == mhz else self.memory["chosen"], news={"what": "failed", "mhz": mhz})
        else:
            self.keep(news={"what": "asks", "mhz": mhz})

    def begin(self):
        """Once, before anybody can ask."""
        self._remember()
        note = self._note()
        ours = bool(note) and note["boot"] == self._boot()          # this helper was started again, not the GameShell
        if note is not None and not ours:
            try:
                self._froze(note)                   # remembered first, then the note goes
            except OSError as e:                    # a full card. The rest of this helper has to work all the same
                log.warning("not remembered: %s", e)
                note = None                         # it stays, for the next start
        if ours or self._read(BOOST) == "1":
            self.guarded = True
            self._down()
        elif note is not None:
            self._drop_note()

    # ---- switching
    def _down(self):
        """To normal speed. Every step is tried, whatever the others say. True: it is there, and the note is gone."""
        for name, text in ((POLICY + "scaling_governor", "powersave"), (BOOST, "0"), (POLICY + "scaling_max_freq", str(NORMAL_KHZ)),
                           (POLICY + "scaling_governor", "schedutil")):
            try:
                self.write(self.root / name, text)
            except OSError as e:
                if self.now != 0:                   # it is tried again every second: once is enough to read
                    log.warning("%s %s: %s", name, text, e)
        if self._read(BOOST) == "1":
            self.now = 0
            return False
        self.now = None
        self._drop_note()
        return True

    def _up(self, khz):
        """No await in here: nothing comes between the steps. The slowest speed first, so that the moment in which the
        kernel allows its highest one passes unused."""
        self.write(self.root / (POLICY + "scaling_governor"), "powersave")
        self.write(self.root / BOOST, "1")
        self.write(self.root / (POLICY + "scaling_max_freq"), str(khz))
        self.write(self.root / (POLICY + "scaling_governor"), "powersave")      # the limit is only noted, for a worker that a busy
        limit = self._read(POLICY + "scaling_max_freq")
        # processor runs later; with a governor the kernel applies it before it answers. Below is possible: slowed down by heat
        if not limit.isdigit() or int(limit) > khz:
            raise OSError("the limit is %s, not %d" % (limit, khz))
        # Not one that slows down when there is little to do: a game waits after each picture, and with ondemand the way back
        # up cost all that 1200 MHz gains. The menu is no warmer with it (docs/os/stage-6-speed-decisions.md).
        self.write(self.root / (POLICY + "scaling_governor"), "performance")

    async def _watchdog(self, on):
        if on == self.guarded:
            return
        code, out = await self.run(*WATCHDOG, SIXTEEN if on else "0")
        if code:
            log.warning("watchdog: %s", out.strip()[-200:])
            if on:
                raise OSError("no watchdog")
        self.guarded = on

    async def _lower(self):
        done = self._down()
        if done:
            await self._watchdog(False)
        return done

    async def _raise(self, mhz, test, allowed):
        """True: it is on. False: not allowed any more, or it failed; then the speed is normal again."""
        try:
            self._write_note(mhz, test)
            await self._watchdog(True)
            if allowed():                           # something may have begun while the note was written
                self._up(SPEEDS[mhz])
                self.now = mhz
                return True
        except OSError as e:
            log.warning("%d MHz: %s", mhz, e)
            self.broken = True
        self.guarded = True                         # perhaps: a "0" too many does no harm
        await self._lower()
        return False

    # ---- which speed is right
    def _wanted(self):
        mhz = self.memory["chosen"]
        fine = mhz in SPEEDS and mhz in self.memory["passed"] and self.launcher and not self.asleep and not self.broken and \
            (self.memory["news"] or {}).get("what") != "asks" and mhz in self._there() and self._power(mhz) and (self.root / GOOD).exists() and \
            not self._updating()
        return mhz if fine else None

    async def settle(self):
        async with self.lock:
            if not self.testing:
                await self._settle()

    async def _settle(self):
        want = self._wanted()
        if want is None and (self.now is not None or self.guarded):
            await self._lower()
        elif want != self.now:
            await self._raise(want, False, lambda: self._wanted() == want)

    async def follow(self):
        while True:
            await self.settle()
            await asyncio.sleep(1)

    def close(self):
        """The helper ends, in order: with the GameShell, or for an update."""
        if self.job:
            self.job.cancel()
        if self.program:
            _kill(self.program)
        if self.now is None and not self.guarded and not (self.root / NOTE).exists():       # a note: it was about to be raised
            return
        self._down()
        self.last(*WATCHDOG, "0")
        self.guarded = False

    def alone(self):
        self.launcher, self.halt = False, True

    # ---- the self-test
    def _celsius(self):
        for d in sorted((self.root / "sys/class/thermal").glob("thermal_zone*")):
            t = self._read((d / "temp").relative_to(self.root))
            if self._read((d / "type").relative_to(self.root)) == "cpu-thermal" and t.isdigit():
                return int(t) // 1000
        return None

    def _may_go_on(self, mhz):
        return not self.halt and self._power(mhz) and self.launcher and (self.root / GOOD).exists() and not self._updating()

    async def _test(self, mhz):
        result = "stopped"
        try:
            try:
                result = await self._calculate(mhz)
            except Exception:
                log.exception("speed test")
            await self._end_program()
            async with self.lock:                   # normal speed first, then something is written
                if self.now is not None or self.guarded:
                    await self._lower()
            m, others = self.memory, lambda name: [x for x in self.memory[name] if x != mhz]
            if result == "passed":
                self.keep(passed=sorted([*others("passed"), mhz]), failed=others("failed"), chosen=mhz, news=None)
            elif result == "failed":
                self.keep(passed=others("passed"), failed=sorted([*others("failed"), mhz]), chosen=NORMAL if m["chosen"] == mhz else m["chosen"])
            self.broken = False
            async with self.lock:
                await self._settle()                # to the new speed, or to the one from before
        finally:
            self.testing = False                    # only now, with everything done, may another one begin
            self.tell({"event": "speed-tested", "mhz": mhz, "result": result})

    async def _calculate(self, mhz):
        program = str(self.root / "usr/lib/gs-kernel" / self.release / "speed-test")
        async with self.lock:
            if self.now is not None or self.guarded:
                await self._lower()
            self.keep()                             # for this chip: a freeze in the very first test has to find something
            await asyncio.to_thread(self.sync)      # what others have written: nothing is on its way when it freezes
            try:
                code, out = await asyncio.wait_for(self.run(program, "sums"), 30)
            except TimeoutError:
                return "failed"
            if code or not re.fullmatch(r"[0-9a-f]{8}( [0-9a-f]{8}){3}\n", out):
                log.warning("speed-test sums: %s %s", code, out.strip()[-200:])
                return "failed"
            if not await self._raise(mhz, True, lambda: self._may_go_on(mhz)):
                return "failed" if self.broken else "stopped"
        p = self.program = await self.start(program, "run", *out.split())
        said = {"at": self.clock(), "wrong": None}
        ears = asyncio.create_task(self._listen(p, said))
        try:
            return await self._watch(mhz, p, said)
        finally:
            ears.cancel()

    async def _listen(self, p, said):
        while line := (await p.stdout.readline()).decode(errors="replace").strip():
            said["at"] = self.clock()
            if not line.startswith("round "):
                said["wrong"] = line

    async def _watch(self, mhz, p, said):
        begun = last = self.clock()
        counted, told = 0.0, -1
        while True:
            now = self.clock()
            if self._read(POLICY + "cpuinfo_cur_freq") == str(SPEEDS[mhz]):         # the real clock, not what was asked for
                counted += now - last
            last = now
            if not self._may_go_on(mhz):
                return "stopped"
            if said["wrong"] or p.returncode is not None or now - said["at"] > SILENT:
                log.warning("speed test at %d MHz: %s", mhz, said["wrong"] or ("no answer" if p.returncode is None else "it ended with %s" % p.returncode))
                return "failed"
            if counted >= SECONDS[mhz]:
                return "passed"
            if now - begun >= 2 * SECONDS[mhz]:
                return "warm"
            if int(now - begun) != told:
                told = int(now - begun)
                self.tell({"event": "speed-test", "mhz": mhz, "left": SECONDS[mhz] - int(counted), "celsius": self._celsius()})
            await self.sleep(0.25)

    async def _end_program(self):
        p, self.program = self.program, None
        if p is None:
            return
        p.stdin.close()
        try:
            await asyncio.wait_for(p.wait(), 2)
        except TimeoutError:
            _kill(p)
            await p.wait()

    # ---- commands
    @command("speed")
    def speed(self):
        there, m = self._there(), self.memory
        return {"speeds": [{"mhz": NORMAL, "state": "passed"}] +
                          [{"mhz": x, "state": "battery" if not self._power(x) else "passed" if x in m["passed"] else "failed" if x in m["failed"] else "new"} for x in there],
                "chosen": m["chosen"] if m["chosen"] in there and self._power(m["chosen"]) and not self.broken else NORMAL, "news": m["news"]}

    @command("speed-ready")
    async def ready(self):
        """The launcher is there: the player can see what happens."""
        self.launcher = True
        return self.speed()

    @command("speed-set", mhz=OneOf(NORMAL, *SPEEDS))
    async def choose(self, mhz):
        if self.testing:
            raise Refused("The speed test is running.")
        if mhz != NORMAL and (mhz not in self._there() or mhz not in self.memory["passed"]):
            raise Refused("That is not possible.")
        if not self._power(mhz):
            if (self.memory["news"] or {}).get("what") == "asks":
                self.keep(news=None)                # answered: with a battery it comes on by itself
            raise Refused(POWER)
        self.broken = False
        self.keep(chosen=mhz, news=None)
        await self.settle()
        if self.broken:
            self.keep(chosen=NORMAL)
            self.broken = False
            raise Refused("This speed could not be switched on.")
        return self.speed()

    @command("speed-test", mhz=OneOf(*SPEEDS))
    async def test(self, mhz):
        """Begins the test and answers how many seconds it takes. The rest is told in events."""
        if self.testing:
            raise Refused("The speed test is running.")
        self.testing, self.halt = True, False       # before anything is waited for: nothing else begins now, and B counts
        try:
            if mhz not in self._there():
                raise Refused("That is not possible.")
            if not self._power(mhz):
                raise Refused(POWER)
            if self._updating() or self.updating():
                raise Refused("An update is running already.")
            if self.sharing():
                raise Refused("Please turn TinyCloud off first.")
            if (await self.run("systemctl", "is-active", "gs-add.service"))[1].strip() in ("active", "activating"):
                raise Refused("New games are being put in place. One moment, please.")
            if not (self.root / GOOD).exists():
                raise Refused("The GameShell has just started. Please try again in a minute.")
        except BaseException:
            self.testing = False
            raise
        self.job = asyncio.create_task(self._test(mhz))
        return SECONDS[mhz]

    @command("speed-test-stop")
    def test_stop(self):
        self.halt = True

    @command("speed-seen")
    def seen(self):
        if (self.memory["news"] or {}).get("what") == "failed":
            self.keep(news=None)

    @command("speed-hold")
    async def hold(self):
        """gs-update has its lock and is about to write. The answer means: the speed is normal."""
        if self.testing and self.job:
            self.halt = True
            await asyncio.wait([self.job])
        async with self.lock:
            if self.now is not None and not await self._lower():
                raise Refused("That did not work.")
