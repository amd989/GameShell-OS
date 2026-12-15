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
SYSTEM_UNITS = ("ssh.service", "gs-samba.service", "avahi-daemon.service", "avahi-daemon.socket")       # the socket would wake it again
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
            self.state.set("tinycloud", to)
            await self.apply()
        return self._now()

    @command("tinycloud-new-key")
    async def new_key(self):
        if not self.state.get("tinycloud", False):
            raise Refused("TinyCloud is off.")
        await self._passwords(self._key(new=True))
        return self._now()

    async def _passwords(self, key):
        await self.run("chpasswd", input=("cpi:%s\n" % key).encode())
        await self.run(*SAMBA, "-s", "-a", "cpi", input=("%s\n%s\n" % (key, key)).encode())

    async def apply(self):
        """Makes the system what the switch says. Also at every start of the helper: an off may have been cut short."""
        dropin = self.root / "etc/ssh/sshd_config.d/00-tinycloud.conf"
        if self.state.get("tinycloud", False):
            await self._passwords(self._key())
            dropin.write_text("# TinyCloud is on: cpi may log in with the key shown on its page\nPasswordAuthentication yes\n")
            await self.run("systemctl", "enable", "--now", *SYSTEM_UNITS)
            await self.run("systemctl", "reload-or-restart", "ssh.service")
            await self.run("systemctl", "--user", "-M", "cpi@", "enable", "--now", "gs-airplay.service")
        else:
            dropin.unlink(missing_ok=True)
            await self.run("usermod", "-L", "cpi")
            await self.run(*SAMBA, "-x", "cpi")
            await self.run("systemctl", "--user", "-M", "cpi@", "disable", "--now", "gs-airplay.service")
            keys = self.root / "home/cpi/.ssh/authorized_keys"
            off = [u for u in SYSTEM_UNITS if u != "ssh.service" or not (keys.exists() and keys.read_text().strip())]
            await self.run("systemctl", "disable", "--now", *off)
            if "ssh.service" not in off:
                await self.run("systemctl", "reload-or-restart", "ssh.service")
