#!/usr/bin/python3
"""Headphones and speaker. Run as root: python3 jack.py [seconds]
Plays a quiet steady tone and prints each change of the raw sensor, what the kernel makes of it, and the amplifier pin."""
import fcntl, glob, math, mmap, os, struct, subprocess, sys, time

seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 60
jack = next(("/dev/input/" + n.split("/")[4] for n in glob.glob("/sys/class/input/event*/device/name") if "jack" in open(n).read().lower()), None)
if not jack:
    sys.exit("NO JACK DEVICE (kernel gs1 has none)")
for name, value in (("AIF1 DA0 Playback Volume", "160,160"), ("DAC Playback Volume", "160,160"), ("AIF1 Slot 0 Digital DAC Playback Switch", "on,on"),
                    ("DAC Playback Switch", "on,on"), ("Headphone Source Playback Route", "0,0"), ("Headphone Playback Switch", "on,on"), ("Headphone Playback Volume", "45")):
    subprocess.run(["amixer", "-q", "-c0", "cset", "name='%s'" % name, value], stderr=subprocess.DEVNULL)
second = b"".join(struct.pack("<hh", *[int(2500 * math.sin(2 * math.pi * 440 * n / 48000))] * 2) for n in range(48000))
play = subprocess.Popen(["aplay", "-q", "-D", "plughw:0", "-t", "raw", "-f", "S16_LE", "-r", "48000", "-c", "2"], stdin=subprocess.PIPE)
if os.fork() == 0:                      # one stream: between two files the amplifier would switch off for a moment
    for _ in range(seconds):
        play.stdin.write(second)
    play.stdin.close()
    os._exit(0)
play.stdin.close()
prcm = mmap.mmap(os.open("/dev/mem", os.O_RDONLY | os.O_SYNC), 4096, mmap.MAP_SHARED, mmap.PROT_READ, offset=0x01f01000)
sensor = lambda: struct.unpack_from("<I", prcm, 0x5cc)[0] & 31
fd = os.open(jack, os.O_RDONLY)
kernel = lambda: "in" if fcntl.ioctl(fd, 0x8001451B, b"\0")[0] >> 2 & 1 else "out"         # EVIOCGSW, SW_HEADPHONE_INSERT
amp = lambda: next((l.split(")")[1].split()[1] for l in open("/sys/kernel/debug/gpio") if "gpio-3 " in l and "enable" in l), "?")
start, last = time.time(), None
while play.poll() is None:
    now = (sensor(), kernel(), amp())
    if now != last:
        print("%5.1f s  sensor %2d, headphones %s, amplifier pin %s" % (time.time() - start, *now), flush=True)
    last = now
    time.sleep(0.1)
