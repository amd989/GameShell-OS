"""The bars of the RTA page: how loud the music is in a few bands, from MPD's raw output (44.1 kHz, 16 bit, stereo).
Goertzel filters, one per band, instead of a whole FFT: no numpy on the GameShell, and only the bands are wanted."""
import math
import struct

COUNT = 13                                          # bands; the page draws two bars for each
FREQUENCIES = [60 * (10000 / 60) ** (i / (COUNT - 1)) for i in range(COUNT)]
RATE, SIZE = 44100, 256
WINDOW = [0.5 - 0.5 * math.cos(2 * math.pi * i / (SIZE - 1)) for i in range(SIZE)]
COEFFS = [2 * math.cos(2 * math.pi * f / RATE) for f in FREQUENCIES]


def samples(data):
    """Bytes of 16 bit stereo as one channel."""
    n = len(data) // 4
    v = struct.unpack("<%dh" % (2 * n), data[:4 * n])
    return [(v[i] + v[i + 1]) // 2 for i in range(0, 2 * n, 2)]


def bands(values):
    """0 to 1 for each band, from the last SIZE values."""
    values = values[-SIZE:]
    n = len(values)
    if not n:
        return [0.0] * COUNT
    x = [v * w for v, w in zip(values, WINDOW)]
    full = n / 4 * 32768                            # a full scale sine through the window
    out = []
    for c in COEFFS:
        s1 = s2 = 0.0
        for v in x:
            s1, s2 = v + c * s1 - s2, s1
        power = s1 * s1 + s2 * s2 - c * s1 * s2
        out.append(min(1.0, 2.5 * math.sqrt(max(0.0, power)) / full) ** 0.5)       # music spreads over the bands; one band alone is rarely loud
    return out
