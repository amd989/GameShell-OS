"""Where sound goes: the outputs PipeWire knows, the one in use, and its volume. The chip's volume stays with
gshelper.volume, in the kernel; any other output's lies in PipeWire. Each output keeps its own of the nine steps."""
import asyncio
import json
import logging
import os
import re

from gshelper.server import Int, Refused, command

log = logging.getLogger("helper")
RUNTIME = "/run/user/1000"
FIRST = 6                                           # the step of an output that has never been used
CHIP = "alsa_output.platform-sound."
HDMI = "alsa_output.platform-sound-hdmi."           # the device tree's sound-hdmi; it is there only on a TV start


async def _run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, env=dict(os.environ, PIPEWIRE_RUNTIME_DIR=RUNTIME), stdin=asyncio.subprocess.DEVNULL,
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out = (await p.communicate())[0]
    return p.returncode, out.decode(errors="replace")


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
    def __init__(self, volume, state, run=_run):
        self.volume, self.state, self.run, self.tell = volume, state, run, lambda e: None
        self.settled = False                        # on a TV start: has the sound moved to the TV, or the player chosen?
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

    def _default(self, key="default.audio.sink"):
        """The output in use; or, with "default.configured.audio.sink", the one the player chose, maybe on an earlier day."""
        for o in self.objects.values():
            if (o.get("props") or {}).get("metadata.name") == "default":
                for m in o.get("metadata") or []:
                    if m.get("key") == key and isinstance(m.get("value"), dict):
                        return m["value"].get("name")
        return None

    def _kind(self, p):
        if p.get("device.api") == "bluez5":
            return "bluetooth"
        return "hdmi" if str(p.get("node.name")).startswith(HDMI) else "chip"

    def _name(self, p):
        return {"bluetooth": p.get("node.description"), "hdmi": "HDMI"}.get(self._kind(p), "Speaker")

    def outputs(self):
        found = sorted(self._sinks(), key=lambda s: (("chip", "hdmi", "bluetooth").index(self._kind(s[1])), s[0]))
        if not found:                               # PipeWire is not there: what plays goes to the chip
            return [{"id": 0, "name": "Speaker", "kind": "chip", "active": True, "level": self.volume.level}]
        name = self._default()
        active = next((i for i, p in found if p.get("node.name") == name), found[0][0])
        return [{"id": i, "name": self._name(p),
                 "kind": self._kind(p), "active": i == active, "level": self._level(p, self.objects.get(i))} for i, p in found]

    @command("outputs")
    def outputs_command(self):
        return self.outputs()

    def active(self):
        return next(o for o in self.outputs() if o["active"])

    def _level(self, p, node=None):
        kind, kept = self._kind(p), self.state.get("levels", {}).get(p.get("node.name"), FIRST)
        if kind == "chip":
            return self.volume.level
        if kind == "hdmi":                          # only our keys change it, and PipeWire starts it at 100 percent
            return kept
        now = self._pipewire_level(node)            # the headset's own buttons may have changed it
        return kept if now is None else now

    def _pipewire_level(self, node):
        """The step PipeWire has for an output, None before it has one. wpctl's scale is the cube root."""
        props = ((node or {}).get("info") or {}).get("params", {}).get("Props") or [{}]
        volumes = props[0].get("channelVolumes") if isinstance(props[0], dict) else None
        return max(0, min(9, round(9 * (sum(volumes) / len(volumes)) ** (1 / 3)))) if volumes else None

    def _hdmi_volume(self, a, moved):
        """PipeWire forgets a volume, and says "ok", for an output where nothing has played yet; then it starts at 100
        percent. So: a moment of silence first, and the volume as soon as PipeWire has one."""
        now = self._pipewire_level(self.objects.get(a["id"]))
        if now is None and moved:
            name = dict(self._sinks())[a["id"]]["node.name"]
            _spawn(self.run("timeout", "0.5", "pw-play", "--target", name, "--raw", "--rate", "48000", "--channels", "2",
                            "--format", "s16", "/dev/zero"))
        elif now is not None and now != a["level"]:
            _spawn(self.run("wpctl", "set-volume", str(a["id"]), "%.2f" % (a["level"] / 9)))

    def _to_the_tv(self):
        """HDMI ranks above the speaker (50-gameshell.conf). But a speaker the player once chose comes before any rank,
        and somebody who starts on a TV wants to hear it there. Once for each start: after that the choice is the player's."""
        tv = next((p["node.name"] for _, p in self._sinks() if self._kind(p) == "hdmi"), None)
        if self.settled or tv is None:
            return
        # PipeWire's parts come in any order at the start, the saved choice maybe last: so this looks at every change
        if str(self._default("default.configured.audio.sink")).startswith(CHIP):
            self.settled = True
            _spawn(self._choose(tv))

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
        self._to_the_tv()
        a = self.active()
        now = {"event": "output", "id": a["id"], "kind": a["kind"], "name": a["name"], "level": a["level"]}
        moved = not self.last or self.last["id"] != now["id"]
        if a["kind"] == "hdmi":
            self._hdmi_volume(a, moved)
        if now == self.last:
            return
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
        self.settled = True
        await self._choose(found[to]["node.name"])
        return to

    async def _choose(self, name):
        """What wpctl set-default does. Its own says "Node not found" for every output on 32-bit ARM (0.5.8)."""
        await self.run("pw-metadata", "0", "default.configured.audio.sink", json.dumps({"name": name}), "Spa:String:JSON")

    def handles(self):
        """Is the volume of the output in use PipeWire's, not the chip's?"""
        return self.active()["kind"] != "chip"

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
