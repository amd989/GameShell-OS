"""TinyCloud in the helper: one switch for SSH passwords, Windows sharing and AirPlay, with a key of this GameShell."""
import asyncio
import re

import pytest

from gshelper.server import Refused
from gshelper.state import State
from gshelper.tinycloud import ALPHABET, TinyCloud


class Runs(list):
    """Instead of programs. Records (command, what went to its input)."""
    def __init__(self):
        super().__init__()
        self.enabled, self.active = set(), set()

    async def __call__(self, *cmd, input=None):
        self.append((cmd, input))
        await asyncio.sleep(0)                      # a program takes time: other work goes on meanwhile, as on the GameShell
        units = [c for c in cmd if c.endswith((".service", ".socket"))]
        if "enable" in cmd or "disable" in cmd:
            (self.enabled.update if "enable" in cmd else self.enabled.difference_update)(units)
        if "start" in cmd or ("enable" in cmd and "--now" in cmd):
            self.active.update(units)
        if "stop" in cmd or ("disable" in cmd and "--now" in cmd):
            self.active.difference_update(units)
        return 0, ""

    def ran(self, *start):
        return [c for c, _ in self if c[:len(start)] == start]


@pytest.fixture
def tc(tmp_path):
    (tmp_path / "etc/ssh/sshd_config.d").mkdir(parents=True), (tmp_path / "var/lib/gameshell").mkdir(parents=True), (tmp_path / "home/cpi/.ssh").mkdir(parents=True)
    t = TinyCloud(State(tmp_path / "var/lib/gameshell/helper.json"), Runs(), tmp_path, address=lambda: "192.168.1.117", name=lambda: "gameshell")
    t.root = tmp_path
    return t


def do(x):
    return asyncio.run(x)


def dropin(tc):
    return tc.root / "etc/ssh/sshd_config.d/00-tinycloud.conf"


def test_off_on_a_new_card(tc):
    assert do(tc.tinycloud()) == {"on": False, "key": None, "address": "192.168.1.117", "usb": "192.168.10.1", "name": "gameshell"}
    assert not dropin(tc).exists() and not tc.run


def test_on_makes_a_key_once_and_shows_it(tc):
    key = do(tc.tinycloud(True))["key"]
    assert re.fullmatch("[%s]{4}-[%s]{4}" % (ALPHABET, ALPHABET), key)
    assert (tc.root / "var/lib/gameshell/tinycloud-key").stat().st_mode & 0o777 == 0o600
    do(tc.tinycloud(False))
    assert do(tc.tinycloud(True))["key"] == key
    t2 = TinyCloud(State(tc.root / "var/lib/gameshell/helper.json"), Runs(), tc.root, address=lambda: None, name=lambda: "gameshell")
    assert do(t2.tinycloud())["key"] == key and do(t2.tinycloud())["on"]


def test_on_starts_ssh_passwords_samba_and_airplay(tc):
    key = do(tc.tinycloud(True))["key"]
    assert ("chpasswd",) in [c for c, _ in tc.run] and ("cpi:%s\n" % key).encode() in [i for _, i in tc.run]
    assert any(c[0] == "smbpasswd" and "-a" in c for c, _ in tc.run) and ("%s\n%s\n" % (key, key)).encode() in [i for _, i in tc.run]
    assert re.search(r"^PasswordAuthentication yes$", dropin(tc).read_text(), re.M)
    assert {"ssh.service", "gs-samba.service", "avahi-daemon.service"} <= tc.run.active
    assert tc.run.ran("systemctl", "--user", "-M", "cpi@", "start", "gs-airplay.service")
    assert all(isinstance(a, str) for c, _ in tc.run for a in c) and not any(c[0] in ("sh", "bash") for c, _ in tc.run)    # no shell


def test_off_stops_them_and_refuses_passwords_again(tc):
    do(tc.tinycloud(True))
    tc.run.clear()
    assert do(tc.tinycloud(False))["on"] is False
    assert not dropin(tc).exists() and tc.run.ran("usermod", "-L", "cpi") and any(c[0] == "smbpasswd" and "-x" in c for c, _ in tc.run)
    assert not {"gs-samba.service", "avahi-daemon.service", "avahi-daemon.socket", "ssh.service"} & tc.run.active
    assert tc.run.ran("systemctl", "--user", "-M", "cpi@", "stop", "gs-airplay.service")


def test_ssh_key_file_works_whatever_the_switch_says(tc):
    (tc.root / "home/cpi/.ssh/authorized_keys").write_text("ssh-ed25519 AAAA me\n")
    tc.run.active.add("ssh.service")                    # started by gs-setup at every start
    do(tc.tinycloud(True)), do(tc.tinycloud(False))
    assert "ssh.service" in tc.run.active


def test_state_after_a_restart_is_what_the_page_says(tc):
    """Switched off while on, or a power cut in the middle: at the start the helper makes the system match the switch."""
    do(tc.tinycloud(True))
    tc.state.set("tinycloud", False)                # as if the off had been cut short after saving
    do(tc.apply())
    assert not dropin(tc).exists() and "gs-samba.service" not in tc.run.active
    tc.state.set("tinycloud", True)
    dropin(tc).unlink(missing_ok=True)
    do(tc.apply())
    assert dropin(tc).exists() and "gs-samba.service" in tc.run.active


def test_new_key_replaces_the_old_everywhere(tc):
    old = do(tc.tinycloud(True))["key"]
    new = do(tc.new_key())["key"]
    assert new != old and ("cpi:%s\n" % new).encode() in [i for _, i in tc.run] and ("%s\n%s\n" % (new, new)).encode() in [i for _, i in tc.run]


def test_new_key_while_off_is_refused(tc):
    from gshelper.server import Refused
    with pytest.raises(Refused):
        do(tc.new_key())


def test_the_key_never_reaches_the_log(tc, caplog):
    import logging
    caplog.set_level(logging.DEBUG)
    key = do(tc.tinycloud(True))["key"]
    assert key not in caplog.text and all(key not in " ".join(c) for c, _ in tc.run)


def test_settings_of_the_services():
    from conftest import SRC
    smb = (SRC / "launcher/files/usr/share/gameshell/smb.conf").read_text()
    # 0.5 shared games and music; bios, saves and skins came with the first release (owner, 2026-12-22). Not the system.
    assert re.findall(r"^\[(.+)\]$", smb, re.M) == ["global", "games", "music", "bios", "saves", "skins"]
    for share in ("games", "music", "bios", "saves", "skins"):
        path = "/data/" + share
        part = smb.split("[%s]" % share)[1].split("\n[")[0]
        assert re.search(r"path = %s" % path, part) and "valid users = cpi" in part and "read only = no" in part and "force user = cpi" in part
    assert "map to guest = never" in smb and "private dir = /var/lib/gameshell/samba/private" in smb
    assert "state directory = /var/lib/gameshell/samba\n" in smb        # smbd makes the state folder 0755: not where the passwords are
    # /run is empty after every start, and Debian's own Samba (switched off) is what made /run/samba: everything of ours
    # under /run lies in the unit's RuntimeDirectory. Without it smbd stopped at "Failed to create pipe directory".
    assert "ncalrpc dir = /run/gs-samba/ncalrpc" in smb and "/run/samba" not in smb
    unit = (SRC / "launcher/files/usr/lib/systemd/system/gs-samba.service").read_text()
    assert "/usr/share/gameshell/smb.conf" in unit and "--foreground" in unit
    air = (SRC / "launcher/files/usr/lib/systemd/user/gs-airplay.service").read_text()
    assert "shairport-sync" in air and "-o alsa" in air and "default" in air
    post = (SRC / "launcher/postinst").read_text()
    assert "mask --now smbd.service nmbd.service" in post       # masking alone leaves the one that runs and "disable --now shairport-sync.service" in post
    control = (SRC / "launcher/build.sh").read_text()
    assert re.search(r"Depends:.*samba.*shairport-sync", control)          # our apt settings install no recommendations


def test_ssh_can_start_on_a_card_without_a_key_file(tc):
    """The image has no host keys; only a key file made them until now."""
    do(tc.tinycloud(True))
    cmds = [c for c, _ in tc.run]
    keygen = cmds.index(("ssh-keygen", "-A"))
    assert keygen < next(i for i, c in enumerate(cmds) if c[:2] == ("systemctl", "start"))


def test_samba_has_its_folders_before_the_first_password(tc):
    do(tc.tinycloud(True))
    private = tc.root / "var/lib/gameshell/samba/private"
    assert private.is_dir() and private.stat().st_mode & 0o777 == 0o700 and (tc.root / "run/gs-samba").is_dir()


def test_a_key_that_cannot_be_set_is_not_shown(tc):
    from gshelper.server import Refused
    class Broken(Runs):                             # its own class: setting Runs.__call__ broke every later test
        async def __call__(self, *cmd, input=None):
            self.append((cmd, input))
            return (1, "no") if cmd[0] in ("chpasswd", "smbpasswd") else (0, "")
    tc.run = Broken()
    with pytest.raises(Refused):
        do(tc.tinycloud(True))
    assert tc.state.get("tinycloud", True) is False and not dropin(tc).exists()


def test_nothing_to_do_at_the_start_when_it_is_off(tc):
    """At every start the helper checks; on a card where it was never on, that must cost nothing beside the launcher."""
    do(tc.apply())
    assert tc.run == []


def test_switching_reloads_nothing(tc):
    """Each enable or disable made systemd read all its settings again, about 5 s on the GameShell: off took 12 s
    (owner, 2026-12-15). The helper starts TinyCloud at every start of the GameShell anyway."""
    do(tc.tinycloud(True)), do(tc.tinycloud(False))
    assert not [c for c, _ in tc.run if {"enable", "disable", "daemon-reload"} & set(c)]


def test_links_of_an_older_version_go_with_the_first_off(tc):
    """0.3.0 to 0.3.8 enabled the services: a card that had TinyCloud on would start them at boot even when off."""
    wants = tc.root / "etc/systemd/system/multi-user.target.wants"
    wants.mkdir(parents=True)
    (wants / "gs-samba.service").symlink_to("/usr/lib/systemd/system/gs-samba.service")
    tc.state.set("tinycloud", True)
    do(tc.tinycloud(False))
    assert [c for c, _ in tc.run if "disable" in c and "gs-samba.service" in c]


def test_a_start_with_it_off_stops_what_still_runs(tc):
    """A helper started again while Samba runs (an off cut short): it is stopped, without a list of links to go by."""
    units = tc.root / "run/systemd/units"
    units.mkdir(parents=True)
    (units / "invocation:gs-samba.service").symlink_to("0123")
    tc.run.active.add("gs-samba.service")
    do(tc.apply())
    assert "gs-samba.service" not in tc.run.active


def test_an_ssh_link_for_a_key_file_is_not_tinyclouds(tc):
    """Older versions left ssh.service enabled when a key file was there (the owner's GameShell): that is the key
    file's SSH, and a start with TinyCloud off still has nothing to do."""
    wants = tc.root / "etc/systemd/system/multi-user.target.wants"
    wants.mkdir(parents=True)
    (wants / "ssh.service").symlink_to("/usr/lib/systemd/system/ssh.service")
    (tc.root / "home/cpi/.ssh/authorized_keys").write_text("ssh-ed25519 AAAA me\n")
    do(tc.apply())
    assert tc.run == []


def test_a_switch_during_the_start_waits_for_it(tc):
    """Turned off while the helper's start still turned it on: both ran interleaved and AirPlay and passwords stayed on
    (seen on the GameShell, 2026-12-15). One change at a time; the last word counts."""
    tc.state.set("tinycloud", True)

    async def both():
        start = asyncio.ensure_future(tc.apply())
        await asyncio.sleep(0)
        await tc.tinycloud(False)
        await start
    do(both())
    assert not dropin(tc).exists() and not {"gs-samba.service", "avahi-daemon.service"} & tc.run.active
    assert tc.run.ran("systemctl", "--user", "-M", "cpi@", "stop", "gs-airplay.service")
    last_start = max(i for i, (c, _) in enumerate(tc.run) if "start" in c)
    assert last_start < max(i for i, (c, _) in enumerate(tc.run) if "stop" in c)


def test_nothing_that_writes_starts_during_the_test(tc):
    """Settings > Speed: that test may end in a freeze."""
    tc.testing = lambda: True
    with pytest.raises(Refused, match="The speed test is running."):
        do(tc.tinycloud(True))
    assert do(tc.tinycloud())["on"] is False and not tc.run
