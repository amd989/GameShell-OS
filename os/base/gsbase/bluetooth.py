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


def main():
    has = give_address(kernel(), wifi_address)
    print("Bluetooth address:", has or "could not be set")
    return 0 if has else 1
