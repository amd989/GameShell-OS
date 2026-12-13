"""The text console on a TV: the same letters, only bigger."""
import struct

from gsbase import console


def glyph(rows, pitch=32):
    return bytes(rows) + bytes(pitch - len(rows))


def test_each_dot_becomes_a_block():
    data = glyph([0b10100000, 0b01000000])                  # one letter, 3 wide and 2 high
    big = console.enlarge(data, 3, 2, 1, 4)                 # 12 x 8: two bytes a row
    assert len(big) == 2 * 32
    assert big[:8] == b"\xf0\xf0" * 4 and big[8:16] == b"\x0f\x00" * 4 and big[16:] == bytes(48)


def test_letters_do_not_mix():
    data = glyph([0x80]) + glyph([0x00]) + glyph([0x80])
    big = console.enlarge(data, 1, 1, 3, 8)
    assert [big[i * 32:i * 32 + 8] for i in range(3)] == [b"\xff" * 8, bytes(8), b"\xff" * 8]


def test_how_much_bigger():
    assert console.factor(240, 8) == 1                      # the built-in screen
    assert [console.factor(h, 8) for h in (480, 720, 1080, 2160)] == [2, 3, 4, 4]      # letters stop at 32 high
    assert console.factor(1080, 32) == 1                    # done already: the menu was only restarted


def test_fit_sets_the_enlarged_font():
    calls = []
    def ioctl(fd, request, op):
        kind, flags, w, h, n, ptr = struct.unpack(console.OP, op)
        calls.append((kind, w, h, n))
        return struct.pack(console.OP, kind, flags, 6, 8, 256, ptr)
    console.fit(0, 1080, ioctl)
    assert [c[0] for c in calls] == [console.GET, console.SET] and calls[1] == (console.SET, 24, 32, 256)
    calls.clear()
    console.fit(0, 240, ioctl)
    assert [c[0] for c in calls] == [console.GET]
