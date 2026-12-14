#!/usr/bin/python3
"""Presses the GameShell's buttons by program. As root: press.py DOWN DOWN A wait:5 MENU MENU:3.5
name: a short press. name:seconds: hold it. wait:seconds: do nothing.
press.py -d stays, and takes lines of the same words from the pipe /run/press; what is done is in /run/press.done."""
import fcntl, struct, sys, time

CODES = dict(UP=103, DOWN=108, LEFT=105, RIGHT=106, A=36, B=37, X=22, Y=23, START=28, SELECT=57, MENU=1,
             LK1=35, LK2=21, LK4=24, LK5=38, SHIFT_MENU=14, SHIFT_START=78, SHIFT_SELECT=74, SHIFT_LK1=102, SHIFT_LK5=107)
u = open("/dev/uinput", "wb", buffering=0)
fcntl.ioctl(u, 0x40045564, 1)                                       # UI_SET_EVBIT, EV_KEY
for c in CODES.values():
    fcntl.ioctl(u, 0x40045565, c)                                   # UI_SET_KEYBIT
fcntl.ioctl(u, 0x405C5503, struct.pack("HHHH80sI", 3, 0x4242, 0xE131, 1, b"GameShell keypad (program)", 0))   # UI_DEV_SETUP
fcntl.ioctl(u, 0x5501)                                              # UI_DEV_CREATE
time.sleep(1.5)                                                     # until everybody has noticed the new keyboard


def key(code, value):
    u.write(struct.pack("LLHHi", 0, 0, 1, code, value) + struct.pack("LLHHi", 0, 0, 0, 0, 0))


def act(words):
    for a in words:
        name, _, seconds = a.partition(":")
        if name != "wait":
            key(CODES[name.upper()], 1)
            time.sleep(float(seconds or 0.08))
            key(CODES[name.upper()], 0)
            time.sleep(0.12)
        else:
            time.sleep(float(seconds))


if sys.argv[1:2] == ["-d"]:
    # stays plugged in, as the real keypad does: a game only listens to keypads that were there when it started
    import os
    if not os.path.exists("/run/press"):
        os.mkfifo("/run/press")
    os.chmod("/run/press", 0o666)
    with os.fdopen(os.open("/run/press", os.O_RDWR), "rb", buffering=0) as f:
        while line := f.readline():
            act(line.decode().split())
            with open("/run/press.done", "wb") as done:
                done.write(line)
else:
    act(sys.argv[1:])
    time.sleep(0.3)
