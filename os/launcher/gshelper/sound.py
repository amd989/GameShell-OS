"""Where sound goes: the outputs PipeWire knows, the one in use, and its volume. The chip's volume stays with
gshelper.volume, in the kernel; any other output's lies in PipeWire. Each output keeps its own of the nine steps."""
import asyncio
import json
import logging
import os
import re
from pathlib import Path

from gshelper.server import Int, Refused, command

log = logging.getLogger("helper")
RUNTIME = "/run/user/1000"
FIRST = 6                                           # the step of an output that has never been used


async def _run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, env=dict(os.environ, PIPEWIRE_RUNTIME_DIR=RUNTIME), stdin=asyncio.subprocess.DEVNULL,
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out = (await p.communicate())[0]
    return p.returncode, out.decode(errors="replace")


def _cmdline():
    try:
        return Path("/proc/cmdline").read_text()
    except OSError:
        return ""


def _spawn(work):
    """Runs it now when nothing else runs (tests), else alongside."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(work)
    t = loop.create_task(work)
    _spawn.tasks.add(t)
    t.add_done_callback(_spawn.tasks.discard)


_spawn.tasks = set()


class Sound:
    def __init__(self, volume, state, run=_run, cmdline=None):
        self.volume, self.state, self.run, self.tell = volume, state, run, lambda e: None
        self.tv = "gs.video=hdmi" in (_cmdline() if cmdline is None else cmdline)
        self.objects, self.buffer, self.last, self.raised = {}, "", None, set()

    # ---- what PipeWire says
    def read(self, text):
        """pw-dump --monitor: one JSON list after the other, arriving in pieces."""
        self.buffer += text
        decoder = json.JSONDecoder()
        while True:
            self.buffer = self.buffer.lstrip()
            if not self.buffer:
                return
            try:
                found, end = decoder.raw_decode(self.buffer)
            except ValueError:
                return                              # the rest is still coming
            self.buffer = self.buffer[end:]
            self.feed(found if isinstance(found, list) else [found])

    def feed(self, objects):
        for o in objects:
            if not isinstance(o, dict) or "id" not in o:
                continue
            if o.get("info", 0) is None and "metadata" not in o or o.get("metadata", 0) is None:     # taken away
                self.objects.pop(o["id"], None)
            else:
                self.objects[o["id"]] = o
        self._changed()

    def _sinks(self):
        for o in self.objects.values():
            p = (o.get("info") or {}).get("props") or {}
            if p.get("media.class") == "Audio/Sink" and p.get("device.api") in ("alsa", "bluez5"):
                yield o["id"], p

    def _default(self):
        for o in self.objects.values():
            if (o.get("props") or {}).get("metadata.name") == "default":
                for m in o.get("metadata") or []:
                    if m.get("key") == "default.audio.sink" and isinstance(m.get("value"), dict):
                        return m["value"].get("name")
        return None

    def _kind(self, p):
        """The chip stays "chip" on a TV start until sound over HDMI exists (stage 4b): it still plays from the speaker."""
        return "bluetooth" if p.get("device.api") == "bluez5" else "chip"

    def outputs(self):
        found = sorted(self._sinks(), key=lambda s: (s[1].get("device.api") != "alsa", s[0]))
        if not found:                               # PipeWire is not there: what plays goes to the chip
            return [{"id": 0, "name": "Speaker", "kind": "chip", "active": True, "level": self.volume.level}]
        name = self._default()
        active = next((i for i, p in found if p.get("node.name") == name), found[0][0])
        return [{"id": i, "name": p.get("node.description") if self._kind(p) == "bluetooth" else "Speaker",
                 "kind": self._kind(p), "active": i == active, "level": self._level(p, self.objects.get(i))} for i, p in found]

    @command("outputs")
    def outputs_command(self):
        return self.outputs()

    def active(self):
        return next(o for o in self.outputs() if o["active"])

    def _level(self, p, node=None):
        if p.get("device.api") == "alsa":
            return self.volume.level
        props = ((node or {}).get("info") or {}).get("params", {}).get("Props") or [{}]
        volumes = props[0].get("channelVolumes") if isinstance(props[0], dict) else None
        if volumes:                                 # the headset's own buttons may have changed it; wpctl's scale is the cube root
            return max(0, min(9, round(9 * (sum(volumes) / len(volumes)) ** (1 / 3))))
        return self.state.get("levels", {}).get(p.get("node.name"), FIRST)

    def _radio(self):
        """The chip shares its radio between Wi-Fi and Bluetooth. Android tells Broadcom chips which link carries music
        (vendor command Set ACL Priority, high); Linux never does, and music on a headset broke up whenever Wi-Fi took
        its turn (owner, 2026-12-15). Once for each connection: it ends with the connection."""
        now = {p.get("api.bluez5.address") for _, p in self._sinks() if p.get("device.api") == "bluez5"} - {None}
        for address in sorted(now - self.raised):
            _spawn(self._priority(address))
        self.raised = now

    async def _priority(self, address):
        code, out = await self.run("hcitool", "con")
        m = re.search(r"ACL %s handle (\d+)" % re.escape(address), out, re.I)
        if code == 0 and m:
            h = int(m[1])
            lo, hi = "0x%02x" % (h & 0xff), "0x%02x" % (h >> 8)
            await self.run("hcitool", "cmd", "0x3f", "0x057", lo, hi, "0xff")
            # a headset that is switched off says nothing: the link ends after the supervision timeout, 20 s unless
            # told otherwise (the speaker took over after almost 30 s). 5 s as Android: 8000 slots of 0.625 ms. Only
            # the side that made the connection may set it: when the headset called the GameShell, its own value stays
            await self.run("hcitool", "lst", address, "8000")

    def _changed(self):
        self._radio()
        a = self.active()
        now = {"event": "output", "id": a["id"], "kind": a["kind"], "name": a["name"], "level": a["level"]}
        if now == self.last:
            return
        moved = not self.last or self.last["id"] != now["id"]
        self.last = now
        if moved and a["kind"] == "bluetooth":
            _spawn(self.run("wpctl", "set-volume", str(a["id"]), "%.2f" % (a["level"] / 9)))
        self.tell(now)

    # ---- the player
    @command("output", to=Int(1, 1 << 30))
    async def output(self, to):
        found = dict(self._sinks())
        if to not in found:
            raise Refused("That output is not there any more.")
        await self._choose(found[to]["node.name"])
        return to

    async def _choose(self, name):
        """What wpctl set-default does. Its own says "Node not found" for every output on 32-bit ARM (0.5.8)."""
        await self.run("pw-metadata", "0", "default.configured.audio.sink", json.dumps({"name": name}), "Spa:String:JSON")

    def handles(self):
        """Is the volume of the output in use PipeWire's, not the chip's?"""
        return self.active()["kind"] == "bluetooth"

    def set(self, level):
        a = self.active()
        p = dict(self._sinks()).get(a["id"], {})
        levels = dict(self.state.get("levels", {}))
        levels[p.get("node.name", "")] = level
        self.state.set("levels", levels)
        _spawn(self.run("wpctl", "set-volume", str(a["id"]), "%.2f" % (level / 9)))
        self._changed()
        return level

    async def follow(self):
        """PipeWire's own report of every change. When it ends, PipeWire ended: then only the chip is there."""
        while True:
            try:
                p = await asyncio.create_subprocess_exec("pw-dump", "--monitor", "--no-colors", env=dict(os.environ, PIPEWIRE_RUNTIME_DIR=RUNTIME),
                                                         stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
                while chunk := await p.stdout.read(65536):
                    self.read(chunk.decode(errors="replace"))
                await p.wait()
            except OSError as e:
                log.warning("pw-dump: %s", e)
            self.objects, self.buffer = {}, ""
            self._changed()
            await asyncio.sleep(2)
