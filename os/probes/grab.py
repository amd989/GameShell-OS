#!/usr/bin/python3
"""A picture of what the GameShell's screen shows at this moment, from any program. As root: grab.py picture.png [plane id]
Asks the display driver for the picture it shows and reads it. Not a photo: it cannot tell whether the panel is lit."""
import ctypes, fcntl, mmap, os, struct, sys, zlib

card = next(c for c in ("/dev/dri/card0", "/dev/dri/card1") if os.path.exists(c) and os.path.exists("/sys/class/drm/%s-DPI-1" % c[-5:]) or
            [d for d in os.listdir("/sys/class/drm") if d.startswith(c[-5:] + "-")])
fd = os.open(card, os.O_RDWR)


def io(nr, data):
    b = bytearray(data)
    fcntl.ioctl(fd, 0xC0000000 | len(b) << 16 | 0x64 << 8 | nr, b)
    return b


fcntl.ioctl(fd, 0x4010640D, struct.pack("QQ", 2, 1))                                # SET_CLIENT_CAP: all planes
n = struct.unpack("QI", io(0xB5, struct.pack("QIi", 0, 0, 0))[:12])[1]              # GETPLANERESOURCES
ids = (ctypes.c_uint32 * n)()
io(0xB5, struct.pack("QIi", ctypes.addressof(ids), n, 0))
want = int(sys.argv[2]) if len(sys.argv) > 2 else None                            # a plane by its id: on a TV the menu is on its own
for p in ids:
    _, crtc, fb = struct.unpack("3I", io(0xB6, struct.pack("6IQ", p, 0, 0, 0, 0, 0, 0))[:12])      # GETPLANE
    if crtc and fb and want in (None, p):
        break
else:
    sys.exit("nothing is shown")
_, w, h, pitch, bpp, depth, handle = struct.unpack("7I", io(0xAD, struct.pack("7I", fb, 0, 0, 0, 0, 0, 0)))   # GETFB
offset = struct.unpack("IIQ", io(0xB3, struct.pack("IIQ", handle, 0, 0)))[2]        # MAP_DUMB
m = mmap.mmap(fd, pitch * h, mmap.MAP_SHARED, mmap.PROT_READ, offset=offset)
rows = []
for y in range(h):
    line = m[y * pitch:y * pitch + w * bpp // 8]
    if bpp == 32:
        rgb = bytearray(w * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = line[2::4], line[1::4], line[0::4]
    else:
        rgb = b"".join(bytes(((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)) for v in struct.unpack("<%dH" % w, line))
    rows.append(b"\0" + bytes(rgb))
chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))
print("%dx%d, %d bits" % (w, h, bpp))
