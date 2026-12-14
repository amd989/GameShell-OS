"""A Bluetooth address of its own.

The chip has none stored and answers with a placeholder, the same on every GameShell. Its Wi-Fi half does have its own,
so Bluetooth takes the next one. Has to happen before bluetoothd starts: pairings belong to an address.
"""
import ctypes
import os
import socket
import struct
import time
from pathlib import Path

# chip A1 (newer GameShells) and chip A0; the kernel knows them too, but only looks once it has loaded a patch file
PLACEHOLDERS = ("aa:aa:aa:aa:aa:aa", "43:43:a0:12:1f:ac")
READ_INFO, SET_ADDRESS = 0x0004, 0x0039             # from BlueZ, doc/mgmt-api.txt
INVALID_INDEX = 0x11


def own_address(wifi):
    b = bytes.fromhex(wifi.replace(":", ""))
    return (b[:3] + ((int.from_bytes(b[3:], "big") + 1) % (1 << 24)).to_bytes(3, "big")).hex(":")


def wifi_address(root=Path("/")):
    """The chip's own address. /sys/class/net/wlan0/address can be a random one while it looks for networks."""
    for f in sorted((root / "sys/class/ieee80211").glob("phy*/macaddress")):
        return f.read_text().strip().lower()
    return None


def answer(packet, opcode):
    """(status, data) if this packet from the kernel answers that command, else None."""
    event, _, _ = struct.unpack_from("<HHH", packet)
    if event not in (1, 2) or struct.unpack_from("<H", packet, 6)[0] != opcode:
        return None
    return packet[8], packet[9:] if event == 1 else b""


def give_address(ask, wifi, sleep=time.sleep, tries=60):
    """The address the chip has in the end, or None if it still has the placeholder."""
    for _ in range(tries):
        status, data = ask(READ_INFO)
        if status == 0 and (has := data[5::-1].hex(":")) not in PLACEHOLDERS:
            return has
        # no such chip: it is still starting, or the kernel holds it back until it gets an address
        if status in (0, INVALID_INDEX) and (w := wifi()):
            own = own_address(w)
            if ask(SET_ADDRESS, bytes.fromhex(own.replace(":", ""))[::-1])[0] == 0:
                return own
        sleep(0.5)
    return None


def kernel(index=0):
    """A function that sends a command to the kernel's Bluetooth management socket and returns the answer."""
    s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW | socket.SOCK_CLOEXEC, socket.BTPROTO_HCI)
    # Python's own bind() cannot choose the channel: 0xffff is "no device", 3 is the management channel
    address = struct.pack("<HHH", socket.AF_BLUETOOTH, 0xffff, 3)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.bind(s.fileno(), address, len(address)):
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))
    s.settimeout(10)

    def ask(opcode, data=b""):
        s.send(struct.pack("<HHH", opcode, index, len(data)) + data)
        while (a := answer(s.recv(1024), opcode)) is None:
            pass
        return a
    return ask


# as the files are called on a 0.5 card, and the names the kernel asks for: chip A1 (newer GameShells) and A0
PATCHES = {"bcm43438a1.hcd": "BCM43430A1.hcd", "bcm43438a0.hcd": "BCM4343A0.hcd"}
WRITE, START = 0xfc4c, 0xfc4e


def is_patch(raw):
    """A chain of "write this" commands that ends exactly with "start it". Files for another crystal (the Raspberry Pi's
    is 37.4 MHz) look the same, but with one of those the chip stops answering."""
    commands, i = [], 0
    while i + 3 <= len(raw):
        opcode, size = struct.unpack_from("<HB", raw, i)
        commands.append(opcode)
        i += 3 + size
    return i == len(raw) and commands[-1:] == [START] and set(commands[:-1]) == {WRITE} and b"26MHz" in raw.replace(b" ", b"")


def _read(f):
    try:
        return f.read_bytes()
    except OSError:
        return b""


def use_patches(card, firmware):
    """Makes the chip's patch files the same as those on the card. True if that changed anything."""
    on_card = {f.name.lower(): f for f in card.glob("*")}
    changed = False
    for name, wanted in PATCHES.items():
        raw, f = _read(on_card.get(name, card / name)), firmware / wanted
        if raw and not is_patch(raw):
            print(name, "is not a patch file for this chip, not used")
        if not is_patch(raw):
            changed |= f.exists()
            f.unlink(missing_ok=True)
        elif _read(f) != raw:
            firmware.mkdir(parents=True, exist_ok=True)
            f.write_bytes(raw)
            changed = True
    return changed


def restart_chip(sys=Path("/sys"), sleep=time.sleep):
    """The chip only takes a patch file while it starts. If the kernel has not found it yet, there is nothing to do."""
    driver = sys / "bus/serial/drivers/hci_uart_bcm"
    for device in [d.name for d in driver.glob("serial*")]:
        (driver / "unbind").write_text(device)
        sleep(1)
        (driver / "bind").write_text(device)


def main():
    try:
        if use_patches(Path("/boot"), Path("/usr/lib/firmware/updates/brcm")):
            print("Bluetooth patch file changed, starting the chip anew")
            restart_chip()
    except OSError as e:                # a full or broken card: Bluetooth works without it too
        print("Bluetooth patch file:", e)
    has = give_address(kernel(), wifi_address)
    print("Bluetooth address:", has or "could not be set")
    return 0 if has else 1
