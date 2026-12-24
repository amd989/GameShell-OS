import base64
import re
import stat
import pytest
import gi
gi.require_version("GLib", "2.0")
from gi.repository import GLib
from gsbase import setup

KEY = b"ssh-ed25519 " + base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0 " + b"GameShellTestKeyNotReal012345678") + b" me@pc"


def read_back(text):
    """As NetworkManager reads it."""
    k = GLib.KeyFile()
    k.load_from_data(text, len(text.encode()), GLib.KeyFileFlags.NONE)
    return k


@pytest.mark.parametrize("raw, ssid, psk", [
    (b"ssid=Home\npsk=secret123\n", "Home", "secret123"),
    (b"\xef\xbb\xbfssid=Home\r\npsk=secret123\r\n", "Home", "secret123"),       # Notepad
    ("ssid=Home\r\npsk=secret123\r\n".encode("utf-16"), "Home", "secret123"),   # Notepad, "Unicode"
    (b"ssid=Caf\xc3\xa9 2\npsk= lead and trail \n", "Café 2", " lead and trail "),
    ("ssid=Café\r\npsk=contraseña\r\n".encode("cp1252"), "Café", "contraseña"),          # Notepad, "ANSI"
    (b"ssid=a;b\\c#d\npsk=x;y\\z#=1\n", "a;b\\c#d", "x;y\\z#=1"),
    (b"ssid=12345\npsk=00000000\n", "12345", "00000000"),
    (b"SSID = Home\nPSK = secret123\ncountry = us\n", "Home", "secret123"),     # spaces as people type them
])
def test_wifi_round_trip(raw, ssid, psk):
    k = read_back(setup.nm_profile(setup.parse_wifi(raw)))
    got = k.get_string("wifi", "ssid")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]*", ssid):      # NetworkManager then takes a list of byte values
        got = bytes(k.get_integer_list("wifi", "ssid")).decode()
    assert got == ssid
    assert k.get_string("wifi-security", "psk") == psk


def test_wifi_never_gives_up():
    """After a sudden power cut the router turned it away for a minute; three tries later it stayed offline for good."""
    k = GLib.KeyFile()
    text = setup.nm_profile({"ssid": "Home", "psk": "secret123"})
    k.load_from_data(text, len(text.encode()), GLib.KeyFileFlags.NONE)
    assert k.get_value("connection", "auth-retries") == "0" == k.get_value("connection", "autoconnect-retries")     # 0: for ever


def test_open_network_has_no_security_section():
    k = read_back(setup.nm_profile(setup.parse_wifi(b"ssid=Cafe\n")))
    assert not k.has_group("wifi-security")


@pytest.mark.parametrize("line, hidden", [(b"hidden=yes", True), (b"Hidden = TRUE", True), (b"hidden=1", True), (b"hidden=no", False), (b"", False)])
def test_hidden_network(line, hidden):
    """NetworkManager finds one only when it knows that it has to ask for it by name."""
    k = read_back(setup.nm_profile(setup.parse_wifi(b"ssid=Home\npsk=secret123\n" + line + b"\n")))
    assert ("hidden" in k.get_keys("wifi")[0]) is hidden
    assert not hidden or k.get_boolean("wifi", "hidden")


def test_country():
    assert setup.parse_wifi(b"ssid=x\ncountry = us\n")["country"] == "US"


@pytest.mark.parametrize("raw", [b"", b"psk=only\n", b"ssid=\n", b"\x00\xff\xfe garbage"])
def test_file_without_a_name_is_no_network(raw):
    assert "ssid" not in setup.parse_wifi(raw)


def test_key_is_installed_for_its_owner_only(tmp_path):
    assert setup.install_ssh_key(b"\xef\xbb\xbf" + KEY + b"\r\n", tmp_path)
    f = tmp_path / ".ssh/authorized_keys"
    assert f.read_bytes() == KEY + b"\n"
    assert stat.S_IMODE(f.stat().st_mode) == 0o600 and stat.S_IMODE(f.parent.stat().st_mode) == 0o700


@pytest.mark.parametrize("raw", [b"", b"hello\n", b"-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXk\n-----END OPENSSH PRIVATE KEY-----\n",
                                 b"ssh-ed25519 not-base64! me\n"])
def test_anything_but_a_public_key_is_refused(tmp_path, raw):
    assert not setup.install_ssh_key(raw, tmp_path)
    assert not (tmp_path / ".ssh").exists()


def test_removing_the_key_file_takes_the_access_away(tmp_path):
    setup.install_ssh_key(KEY, tmp_path)
    setup.install_ssh_key(b"", tmp_path)
    assert not (tmp_path / ".ssh/authorized_keys").exists()


def test_keys_the_user_added_by_hand_stay(tmp_path):
    (tmp_path / ".ssh").mkdir()
    (tmp_path / ".ssh/authorized_keys2").write_text("mine\n")
    setup.install_ssh_key(b"", tmp_path)
    assert (tmp_path / ".ssh/authorized_keys2").exists()


class Calls(list):
    def __call__(self, *cmd): self.append(" ".join(cmd))


def test_whole_setup(tmp_path):
    boot, nm, home, calls = tmp_path / "boot", tmp_path / "nm", tmp_path / "home", Calls()
    for d in (boot, nm, home):
        d.mkdir()
    (boot / "wifi.txt").write_bytes(b"ssid=Home\npsk=secret123\ncountry=US\n")
    (boot / "ssh-key.txt").write_bytes(KEY)
    setup.apply(boot, nm, home, calls, apt_dir=tmp_path / "apt")
    assert (tmp_path / "apt/gameshell-online.sources").exists()
    f = nm / "card.nmconnection"
    assert stat.S_IMODE(f.stat().st_mode) == 0o600
    assert "ssh-keygen -A" in calls and any("start" in c and "ssh" in c for c in calls) and any("reg set US" in c for c in calls)

    (boot / "wifi.txt").unlink(), (boot / "ssh-key.txt").unlink()
    calls.clear()
    setup.apply(boot, nm, home, calls, apt_dir=tmp_path / "apt")
    assert not any("ssh" in c for c in calls)           # no key file: SSH stays off
    assert f.exists()                                   # the network that was set up once is still known


def test_unreadable_wifi_file_does_not_block_ssh(tmp_path):
    boot, calls = tmp_path, Calls()
    (tmp_path / "home").mkdir()
    (boot / "wifi.txt").mkdir()
    (boot / "ssh-key.txt").write_bytes(KEY)
    setup.apply(boot, tmp_path / "nm", tmp_path / "home", calls)
    assert any("start" in c and "ssh" in c for c in calls)


# ---- where updates come from
STABLE = """Types: deb
URIs: https://packages.alejandro.md/deb
Suites: gameshell
Components: main
Signed-By: /usr/share/keyrings/gameshell.gpg
"""


def card(tmp_path):
    boot, apt = tmp_path / "boot", tmp_path / "apt"
    boot.mkdir(), apt.mkdir()
    return boot, apt


def test_a_new_card_updates_from_stable(tmp_path):
    boot, apt = card(tmp_path)
    assert setup.apt_source(boot, apt) == "gameshell"
    assert (apt / "gameshell-online.sources").read_text() == STABLE


def test_testing_txt_switches_to_testing_and_back(tmp_path):
    boot, apt = card(tmp_path)
    (boot / "testing.txt").write_text("yes\n")
    assert setup.apt_source(boot, apt) == "gameshell-testing"
    assert "Suites: gameshell-testing\n" in (apt / "gameshell-online.sources").read_text()
    (boot / "testing.txt").unlink()
    setup.apt_source(boot, apt)
    assert (apt / "gameshell-online.sources").read_text() == STABLE


def test_testing_txt_counts_however_it_was_written(tmp_path):
    boot, apt = card(tmp_path)
    (boot / "TESTING.TXT").write_bytes(b"")                     # empty, and named by Windows
    assert setup.apt_source(boot, apt) == "gameshell-testing"


def test_a_local_source_from_deploy_keeps_the_online_one_away(tmp_path):
    boot, apt = card(tmp_path)
    (apt / "gameshell.sources").write_text("Types: deb\nURIs: file:/var/lib/gs-repo\n")
    (apt / "gameshell-online.sources").write_text(STABLE)
    assert setup.apt_source(boot, apt) is None
    assert not (apt / "gameshell-online.sources").exists() and (apt / "gameshell.sources").exists()


def test_the_source_is_not_rewritten_when_it_is_the_same(tmp_path):
    boot, apt = card(tmp_path)
    setup.apt_source(boot, apt)
    f = apt / "gameshell-online.sources"
    before = f.stat().st_mtime_ns
    setup.apt_source(boot, apt)
    assert f.stat().st_mtime_ns == before
