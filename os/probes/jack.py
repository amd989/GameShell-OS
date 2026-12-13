#!/usr/bin/python3
"""Plays a quiet tone and shows what the headphone socket and the speaker amplifier do. Run as root: python3 jack.py [seconds]"""
import fcntl, glob, math, os, select, struct, subprocess, sys, time, wave

SW_HEADPHONE, EV_SW = 2, 5
dev = None
for n in glob.glob("/sys/class/input/event*/device/name"):
    if "jack" in open(n).read().lower():
        dev = "/dev/input/" + n.split("/")[4]
amp = lambda: next((l.split(")")[1].split()[1] for l in open("/sys/kernel/debug/gpio") if "gpio-3 " in l and "enable" in l), "?")
print("socket:", open("/sys/class/input/%s/device/name" % os.path.basename(dev)).read().strip() if dev else "NO JACK DEVICE (kernel gs1 has none)")
seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 60
with wave.open("/tmp/tone.wav", "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(48000)
    w.writeframes(b"".join(struct.pack("<hh", *[int(2500 * math.sin(2 * math.pi * 440 * n / 48000))] * 2) for n in range(48000 * 2)))
for name, value in (("AIF1 DA0 Playback Volume", "160,160"), ("DAC Playback Volume", "160,160"), ("AIF1 Slot 0 Digital DAC Playback Switch", "on,on"),
                    ("DAC Playback Switch", "on,on"), ("Headphone Source Playback Route", "0,0"), ("Headphone Playback Switch", "on,on"), ("Headphone Playback Volume", "45")):
    subprocess.run(["amixer", "-q", "-c0", "cset", "name='%s'" % name, value], stderr=subprocess.DEVNULL)
play = subprocess.Popen(["sh", "-c", "while :; do aplay -q -D plughw:0 /tmp/tone.wav || exit; done"], start_new_session=True)
try:
    fd = os.open(dev, os.O_RDONLY) if dev else None
    if fd is not None:
        state = fcntl.ioctl(fd, 0x8001451B, b"\0")              # EVIOCGSW: how it is now
        print("at start: headphones", "in" if state[0] >> SW_HEADPHONE & 1 else "out")
    end, last = time.time() + seconds, None
    while time.time() < end:
        if fd is not None and select.select([fd], [], [], 0.3)[0]:
            for _, _, kind, code, value in struct.iter_unpack("llHHi", os.read(fd, 16 * 64)):
                if (kind, code) == (EV_SW, SW_HEADPHONE):
                    print("%s headphones %s" % (time.strftime("%H:%M:%S"), "in" if value else "out"), flush=True)
        elif fd is None:
            time.sleep(0.3)
        if amp() != last:
            last = amp()
            print("%s amplifier pin: %s" % (time.strftime("%H:%M:%S"), last), flush=True)
finally:
    os.killpg(play.pid, 15)
