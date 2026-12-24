"""TinyCloud: one switch for SSH with a password, Windows sharing of games and music, and AirPlay. Off on a new card.
On, the GameShell gets a key of its own: cpi's password for SSH and for Windows. SSH with a key file (ssh-key.txt) does
not depend on this switch."""
import asyncio
import logging
import os
import re
import secrets
import socket
from pathlib import Path

from gshelper.server import Bool, Refused, command

log = logging.getLogger("helper")
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"         # no 0/o, 1/l/i: it is read off a small screen
USB = "192.168.10.1"
# Started and stopped, never enabled: each enable or disable made systemd read all its settings again, about 5 s on the
# GameShell, and the helper starts TinyCloud at every start of the GameShell anyway (apply).
SYSTEM_UNITS = ("ssh.service", "gs-samba.service", "avahi-daemon.service", "avahi-daemon.socket")       # the socket would wake it again
OLD_LINKS = {"etc/systemd/system/multi-user.target.wants/gs-samba.service": "gs-samba.service",        # 0.3.0 to 0.3.8 enabled them
             "etc/systemd/system/multi-user.target.wants/avahi-daemon.service": "avahi-daemon.service",
             "etc/systemd/system/sockets.target.wants/avahi-daemon.socket": "avahi-daemon.socket"}
# not ssh.service: an off left it enabled only for a key file, and that SSH is not TinyCloud's
AIRPLAY_LINK = "home/cpi/.config/systemd/user/default.target.wants/gs-airplay.service"
SAMBA = ("smbpasswd", "-c", "/usr/share/gameshell/smb.conf")


async def _run(*cmd, input=None):
    p = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE if input else asyncio.subprocess.DEVNULL,
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    out = (await p.communicate(input))[0].decode(errors="replace")
    if p.returncode:
        log.warning("%s: %s", cmd[0], out.strip()[-200:])       # never the input: the key may be in it
    return p.returncode, out


def _address():
    """The Wi-Fi address, or None. Read from the kernel's table, without a program."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            import fcntl, struct
            return socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", b"wlan0"))[20:24])    # SIOCGIFADDR
    except OSError:
        return None


class TinyCloud:
    def __init__(self, state, run=_run, root=Path("/"), address=_address, name=socket.gethostname):
        self.state, self.run, self.root, self.address, self.name, self.tell = state, run, root, address, name, lambda e: None
        self.testing = lambda: False                # the speed test: nothing may be copied onto the card then (speed.py)
        self.busy = asyncio.Lock()                  # one change at a time: the start's apply and a switch ran interleaved

    @property
    def _keyfile(self):
        return self.root / "var/lib/gameshell/tinycloud-key"

    def _key(self, new=False):
        f = self._keyfile
        if not new:
            try:
                key = f.read_text().strip()
                if re.fullmatch("[%s]{4}-[%s]{4}" % (ALPHABET, ALPHABET), key):
                    return key
            except OSError:
                pass
        key = "".join(secrets.choice(ALPHABET) for _ in range(4)) + "-" + "".join(secrets.choice(ALPHABET) for _ in range(4))
        f.parent.mkdir(parents=True, exist_ok=True)
        part = f.with_name(f.name + ".part")
        with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
            out.write(key + "\n")
        os.replace(part, f)
        return key

    def _now(self):
        on = self.state.get("tinycloud", False)
        return {"on": on, "key": self._key() if on else None, "address": self.address(), "usb": USB, "name": self.name()}

    @command("tinycloud", to=Bool)
    async def tinycloud(self, to=None):
        if to is not None:
            if self.testing():
                raise Refused("The speed test is running.")
            async with self.busy:
                self.state.set("tinycloud", to)
                if not await self._apply():
                    self.state.set("tinycloud", False)
                    await self._apply()
                    raise Refused("TinyCloud could not be turned on.")
        return self._now()

    @command("tinycloud-new-key")
    async def new_key(self):
        if not self.state.get("tinycloud", False):
            raise Refused("TinyCloud is off.")
        async with self.busy:
            if not await self._passwords(self._key(new=True)):
                raise Refused("The new key could not be set.")
        return self._now()

    async def _passwords(self, key):
        """True when both took it."""
        for folder, mode in (("var/lib/gameshell/samba/private", 0o700), ("run/gs-samba", 0o755)):      # Samba makes neither itself
            (self.root / folder).mkdir(parents=True, exist_ok=True)
            os.chmod(self.root / folder, mode)
        a = (await self.run("chpasswd", input=("cpi:%s\n" % key).encode()))[0]
        b = (await self.run(*SAMBA, "-s", "-a", "cpi", input=("%s\n%s\n" % (key, key)).encode()))[0]
        return a == 0 and b == 0

    def _running(self):
        """What of TinyCloud runs now, beside SSH (which a key file may need): systemd marks each unit that runs."""
        system = [u for u in SYSTEM_UNITS[1:] if os.path.lexists(self.root / "run/systemd/units" / ("invocation:" + u))]
        return system, os.path.lexists(self.root / "run/user/1000/systemd/units/invocation:gs-airplay.service")

    async def apply(self):
        """Makes the system what the switch says. Also at every start of the helper: an off may have been cut short.
        False: the passwords could not be set."""
        async with self.busy:
            return await self._apply()

    async def _apply(self):
        dropin = self.root / "etc/ssh/sshd_config.d/00-tinycloud.conf"
        if self.state.get("tinycloud", False):
            if not await self._passwords(self._key()):
                return False
            await self.run("ssh-keygen", "-A")       # a card without ssh-key.txt has no host keys: the image has none
            dropin.write_text("# TinyCloud is on: cpi may log in with the key shown on its page\nPasswordAuthentication yes\n")
            await self.run("systemctl", "start", *SYSTEM_UNITS[:3])
            await self.run("systemctl", "reload-or-restart", "ssh.service")
            await self.run("systemctl", "--user", "-M", "cpi@", "start", "gs-airplay.service")
            return True
        links = [u for l, u in OLD_LINKS.items() if os.path.lexists(self.root / l)]
        airplay_link = os.path.lexists(self.root / AIRPLAY_LINK)
        system, airplay = self._running()
        if not dropin.exists() and not links and not airplay_link and not system and not airplay:
            return True                             # nothing of it: the start of the GameShell costs nothing more
        dropin.unlink(missing_ok=True)
        await self.run("usermod", "-L", "cpi")
        await self.run(*SAMBA, "-x", "cpi")
        await self.run("systemctl", "--user", "-M", "cpi@", "stop", "gs-airplay.service")
        if airplay_link:
            await self.run("systemctl", "--user", "-M", "cpi@", "disable", "gs-airplay.service")
        keys = self.root / "home/cpi/.ssh/authorized_keys"
        key_file = keys.exists() and keys.read_text().strip()
        off = [u for u in SYSTEM_UNITS if u != "ssh.service" or not key_file]
        await self.run("systemctl", "stop", *off)
        if [u for u in links if u in off]:
            await self.run("systemctl", "disable", *[u for u in links if u in off])     # once, from an older version
        if key_file:
            await self.run("systemctl", "reload-or-restart", "ssh.service")
        return True
