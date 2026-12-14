#!/usr/bin/python3
"""Presses the GameShell's buttons by program. As root: press.py DOWN DOWN A wait:5 MENU MENU:3.5
name: a short press. name:seconds: hold it. wait:seconds: do nothing."""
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


def send(code, value):
    for kind, c, v in ((1, code, value), (0, 0, 0)):
        u.write(struct.pack("LLHHi", 0, 0, kind, c, v))


for word in sys.argv[1:]:
    name, _, seconds = word.partition(":")
    if name == "wait":
        time.sleep(float(seconds))
        continue
    send(CODES[name], 1)
    time.sleep(float(seconds or 0.08))
    send(CODES[name], 0)
    time.sleep(0.15)
