"""Wi-Fi and SSH from the card's first part, which any PC can write: wifi.txt and ssh-key.txt."""
import base64
import binascii
import os
import re
import subprocess
from pathlib import Path


def _text(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:              # "ANSI" in Notepad
        return raw.decode("cp1252", "replace")


def parse_wifi(raw):
    out = {}
    for line in _text(raw).splitlines():
        key, eq, value = line.partition("=")
        if key.endswith(" "):               # "psk = x" is typed for looks; in "psk= x" the space is part of it
            value = value.strip()
        key = key.strip().lower()
        if eq and value and key in ("ssid", "psk", "country"):
            out[key] = value.strip().upper() if key == "country" else value
    return out


def _escape(value):
    """GLib key file rules: backslashes, and spaces at the start."""
    value = value.replace("\\", "\\\\").replace("\t", "\\t")
    lead = len(value) - len(value.lstrip(" "))
    return "\\s" * lead + value[lead:]


def nm_profile(wifi):
    ssid = wifi["ssid"]
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]*", ssid):
        ssid = "".join("%d;" % b for b in ssid.encode())
    # 0 tries: never give up. A router that still remembers the last connection, or is just starting, says no for a while
    lines = ["[connection]", "id=card", "type=wifi", "autoconnect-retries=0", "auth-retries=0", "[wifi]", "mode=infrastructure", "ssid=" + ssid]
    if "psk" in wifi:
        lines += ["[wifi-security]", "key-mgmt=wpa-psk", "psk=" + _escape(wifi["psk"])]
    return "\n".join(lines + ["[ipv4]", "method=auto", "[ipv6]", "method=auto", ""])


def _is_public_key(line):
    f = line.split()
    if len(f) < 2 or not re.fullmatch(r"(ssh|ecdsa|sk-ssh|sk-ecdsa)-[\w@.-]+", f[0]):
        return False
    try:
        blob = base64.b64decode(f[1], validate=True)
    except (binascii.Error, ValueError):
        return False
    return blob[4:4 + int.from_bytes(blob[:4], "big")] == f[0].encode()


def install_ssh_key(raw, home):
    keys = [l.strip() for l in _text(raw).splitlines() if _is_public_key(l.strip())]
    d = home / ".ssh"
    f = d / "authorized_keys"
    if not keys:
        f.unlink(missing_ok=True)
        return False
    d.mkdir(mode=0o700, exist_ok=True)
    f.write_text("\n".join(keys) + "\n")
    f.chmod(0o600)
    owner = home.stat()
    for p in (d, f):
        os.chown(p, owner.st_uid, owner.st_gid)
    return True


def _read(f):
    try:
        return f.read_bytes()
    except OSError:
        return b""


def apply(boot, nm_dir, home, run):
    wifi = parse_wifi(_read(boot / "wifi.txt"))
    if "ssid" in wifi:
        f = nm_dir / "card.nmconnection"
        f.unlink(missing_ok=True)
        with open(os.open(f, os.O_WRONLY | os.O_CREAT, 0o600), "w") as out:
            out.write(nm_profile(wifi))
    if re.fullmatch("[A-Z]{2}", wifi.get("country", "")):
        run("iw", "reg", "set", wifi["country"])
    if install_ssh_key(_read(boot / "ssh-key.txt"), home):
        run("ssh-keygen", "-A")
        run("systemctl", "start", "--no-block", "ssh.service")


def main():
    def run(*cmd):
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        if r.returncode:
            print("failed:", " ".join(cmd))
    apply(Path("/boot"), Path("/etc/NetworkManager/system-connections"), Path("/home/cpi"), run)
    return 0
