"""The power button puts the GameShell to sleep, and wakes it where the player was. What touches the hardware is in suspend.py.

Before it sleeps, a note goes onto the card, and it goes away after waking. A start that finds the note, and Crust's sign that
nobody reported, comes after a wake that failed. After two of those in a row the button shuts down again, until the player
chooses Sleep once more. The note without the sign: the power was cut while it was asleep.

The game, the menu and the sound are stopped first and go on last, so they never see the screen or the keypad missing."""
import asyncio
import json
import logging
import os
import time
from pathlib import Path

from gsbase import bootstate
from gshelper.server import OneOf, Refused, command
from gshelper.speed import _fsync

log = logging.getLogger("helper")
NOTE = "var/lib/gameshell/sleep.json"
BUSY = "run/gs-sleeping"                            # something may be stopped. For a helper that is started again meanwhile
TEST = "run/gs-sleep-test.json"                     # os/probes/sleep_round.py: battery, every, looks, silent
LOW, EVERY = 5, 1800                                # percent; seconds between two looks at the battery
CALM = 2                                            # seconds after waking in which a press is the one that woke it
TRIES = 3                                           # when the kernel refuses, a second apart
UPDATE, TESTING = "An update is being installed. One moment, please.", "The speed test is running."
EMPTY = "The battery is nearly empty. Save your game or charge."
OLD_WAY, FAILED = "Sleep is not available. See Settings, Power Button.", "The GameShell could not go to sleep."



def _retry():
    if not os.path.ismount(bootstate.BOOT):
        raise OSError("%s is not there" % bootstate.BOOT)
    bootstate.retry_sleep(bootstate.BOOT, bootstate.SLEEP, (bootstate.SLEEP / "release").read_text().strip())


class Sleep:
    def __init__(self, state, power, screen, speed, machine, root=Path("/"), clock=time.monotonic, nap=asyncio.sleep, sync=os.sync, retry=_retry):
        self.state, self.power, self.screen, self.speed, self.machine, self.root = state, power, screen, speed, machine, root
        self.clock, self.nap, self.sync, self.retry = clock, nap, sync, retry
        self.tell, self.updating = lambda e: None, lambda: False
        self.event, self.heard, self.reading = asyncio.Event(), [], None
        self.asked = self.interrupted = self.down = False
        self.woke = -CALM                           # when it woke last

    # ---- what is remembered
    @property
    def memory(self):
        m = self.state.get("sleep", {})
        return {"button": "off" if m.get("button") == "off" else "sleep", "failed": m["failed"] if type(m.get("failed")) is int else 0,
                "news": m["news"] if m.get("news") in ("failed", "twice", "empty") else "", "told": m.get("told") is True}

    def _keep(self, **new):
        try:
            self.state.set("sleep", {**self.memory, **new})
        except OSError as e:                        # a full card
            log.warning("not remembered: %s", e)

    # ---- the note on the card
    def _boot(self):
        return (self.root / "proc/sys/kernel/random/boot_id").read_text().strip()

    def _write_note(self):
        f = self.root / NOTE
        f.parent.mkdir(parents=True, exist_ok=True)
        part = f.with_suffix(".part")
        with open(part, "w") as out:
            json.dump({"boot": self._boot()}, out)
            out.flush()
            os.fsync(out.fileno())
        os.replace(part, f)
        _fsync(f.parent)

    def _drop_note(self):
        f = self.root / NOTE
        if f.exists():
            f.unlink()
            _fsync(f.parent)

    def begin(self):
        """Once, before anybody can ask."""
        f = self.root / NOTE
        try:
            note = json.loads(f.read_bytes())["boot"] if f.exists() else None
        except (OSError, ValueError, KeyError, TypeError):
            note = ""
        self.interrupted = (self.root / BUSY).exists()
        if note and note == self._boot():           # this helper was started again, not the GameShell
            self.interrupted = True
            self.machine.report()
            return
        sign = self.machine.failed()
        if note and sign:
            times = self.memory["failed"] + 1
            log.warning("it did not wake up and was restarted, %d in a row", times)
            self._keep(failed=times, news="twice" if times > 1 else "failed", **({"button": "off"} if times > 1 else {}))
        self._try(self._drop_note)

    # ---- may it?
    def _test(self):
        try:
            t = json.loads((self.root / TEST).read_bytes())
            return t if type(t) is dict else {}
        except (OSError, ValueError):
            return {}

    def _low(self):
        """Too little in the battery to sleep on, and no charger?"""
        test = self._test()
        if "battery" in test:
            return test["battery"] <= LOW
        b = self.power.battery()
        return b["battery"] is not None and b["battery"] <= LOW and not b["charging"] and not b["usb"]

    def _why_not(self):
        return UPDATE if self.updating() else TESTING if self.speed.testing else EMPTY if self._low() else None

    # ---- the way down, and up again
    @staticmethod
    def _try(step, *args):
        try:
            step(*args)
        except Exception as e:                      # whatever it is: the next steps bring the game back
            log.warning("%s: %s", getattr(step, "__name__", step), e)

    def _presses(self):
        found, self.heard = self.heard + self.machine.presses(), []
        return found

    async def _sleep(self):
        error, empty = "", False
        try:
            self.power.asleep = self.speed.asleep = True
            self.power._show(True)                  # it stays on: the sign that the GameShell sleeps
            self.screen.screen("off")
            (self.root / BUSY).parent.mkdir(exist_ok=True)
            (self.root / BUSY).touch()
            await self.machine.stop()
            await self.speed.settle()
            await asyncio.to_thread(self.sync)
            self._write_note()
            self.machine.only_button()
            empty = await self._nights()
        except Exception:
            log.exception("sleep")
            error = FAILED
        self._try(self.machine.alarm, None)
        if empty:
            self._keep(news="empty")
        self._try(self._drop_note)
        self.power.asleep = self.speed.asleep = False
        try:
            await self.speed.settle()
        except Exception:
            log.exception("speed")
        if not empty:                               # first: the menu's clock ran on, and its countdown would switch off
            self.tell({"event": "awake", "error": error, "at": self.clock()})
        await self._go_on()
        self._presses()                             # whatever was pressed until now meant this waking
        self.woke, self.down = self.clock(), False
        if empty:                                   # after the game goes on: it writes its save when it is ended
            self.power.empty()
            return
        self._try(self.screen.screen, "on")

    async def _go_on(self):
        try:
            await self.machine.go_on()
            (self.root / BUSY).unlink(missing_ok=True)
        except Exception:
            log.exception("going on")

    async def _nights(self):
        """Asleep until the button is pressed. True: until the battery was empty."""
        test, refused, looks = self._test(), 0, 0
        while True:
            every = test.get("every") or (EVERY if self.power.battery()["battery"] is not None else None)
            self.machine.alarm(every)
            while True:
                if 1 in self._presses():
                    return False
                try:
                    await asyncio.to_thread(self.machine.sleep, not test.get("silent"))
                    break
                except OSError as e:
                    refused += 1
                    log.warning("the kernel refuses to sleep: %s", e)
                    if 1 in self._presses():        # that is why
                        return False
                    if refused == TRIES:
                        raise
                await self.nap(1)
            if test.get("silent"):                  # as if it had not come back: nothing more is done, and Crust restarts it
                await asyncio.Event().wait()
            refused, looks = 0, looks + 1
            self._keep(failed=0)
            # not the clock, for certain: then it was the button, even if nobody heard it
            pressed = 1 in self._presses()
            if pressed or not self.machine.rang() or looks == test.get("looks"):
                return False
            if self._low():
                return True

    # ---- the button
    async def pressed(self, values):
        """It acts when the button is let go: whoever holds it for long wants to switch off."""
        for v in values:
            if v:
                self.down = self.clock() - self.woke >= CALM
            elif self.down:
                self.down = False
                await self._button()

    async def _button(self):
        if self.memory["button"] != "sleep" or not self.machine.deep():
            return                                  # systemd shuts down
        why = self._why_not()
        if why is None:
            await self._sleep()
        else:
            self.power.hurry(2)
            self.tell({"event": "sleep-refused", "why": why, "at": self.clock()})

    def _lock(self):
        try:
            self.machine.take() if self.memory["button"] == "sleep" and self.machine.deep() else self.machine.drop()
        except OSError as e:
            log.warning("the lock for the button: %s", e)

    def _hear(self):
        self.heard += self.machine.presses()
        self.event.set()

    def _listen(self):
        fd = self.machine.fileno()
        if fd != self.reading:
            loop = asyncio.get_running_loop()
            if self.reading is not None:
                loop.remove_reader(self.reading)
            if fd is not None:
                loop.add_reader(fd, self._hear)
            self.reading = fd

    async def follow(self):
        if self.interrupted:
            await self._go_on()
            self._try(self._drop_note)
            self._try(self.screen.screen, "on")
            self.woke = self.clock()
            self.tell({"event": "awake", "error": "", "at": self.clock()})
        else:
            await self.machine.watchdogs()
        while True:
            self._lock()
            self._listen()
            try:
                await asyncio.wait_for(self.event.wait(), 5)
            except TimeoutError:
                continue
            self.event.clear()
            if self.asked:
                self.asked = False
                await self._sleep()
            heard, self.heard = self.heard, []
            await self.pressed(heard)

    # ---- commands
    @command("sleep")
    def sleep(self):
        """The answer comes first, then it goes to sleep."""
        why = self._why_not() if self.machine.deep() else OLD_WAY
        if why:
            raise Refused(why)
        self.asked = True
        self.event.set()
        return True

    @command("power-button", to=OneOf("sleep", "off"))
    async def power_button(self, to):
        restart = to == "sleep" and not self.machine.deep()
        if restart:
            try:
                await asyncio.to_thread(self.retry)
            except OSError as e:
                log.warning("sleep: %s", e)
                raise Refused("That did not work.")
        self._keep(button=to, failed=0, news="", told=True)
        self._lock()
        return {"restart": restart}

    @command("sleep-state")
    def state_now(self):
        m, can = self.memory, self.machine.deep()
        return {"can": can, "button": m["button"], "news": m["news"] or ("new" if can and m["button"] == "sleep" and not m["told"] else "")}

    @command("sleep-seen")
    def seen(self):
        self._keep(news="", told=True)
