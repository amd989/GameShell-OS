"""The text console on a TV. It draws 6x8 dots a letter, which fits 320x240 and is lost in a corner of 1920x1080."""
import array
import fcntl
import struct

KDFONTOP, SET, GET = 0x4B72, 0, 1
OP = "IIIIIP"                   # struct console_font_op: op, flags, width, height, number of letters, data
PITCH = 32                      # rows the kernel keeps for each letter, and so the highest letter


def factor(picture_height, letter_height):
    """As many lines of text as on the built-in screen."""
    return max(1, min(picture_height // 240, PITCH // letter_height)) if letter_height < 16 else 1


def enlarge(data, w, h, letters, k):
    """Every dot becomes k x k dots."""
    size, wide = (w + 7) // 8, (w * k + 7) // 8
    out = bytearray()
    for n in range(letters):
        for y in range(h):
            at = (n * PITCH + y) * size
            bits = int.from_bytes(data[at:at + size], "big") >> (size * 8 - w)
            row = 0
            for x in range(w - 1, -1, -1):
                row = row << k | ((1 << k) - 1) * (bits >> x & 1)
            out += (row << (wide * 8 - w * k)).to_bytes(wide, "big") * k
        out += bytes(wide * (PITCH - h * k))
    return bytes(out)


def fit(tty, picture_height, ioctl=fcntl.ioctl):
    room = array.array("B", bytes(512 * PITCH * 4))
    got = ioctl(tty, KDFONTOP, struct.pack(OP, GET, 0, 32, PITCH, 512, room.buffer_info()[0]))
    _, _, w, h, letters, _ = struct.unpack(OP, got)
    k = factor(picture_height, h)
    if k > 1:
        big = array.array("B", enlarge(room.tobytes(), w, h, letters, k))
        ioctl(tty, KDFONTOP, struct.pack(OP, SET, 0, w * k, h * k, letters, big.buffer_info()[0]))
