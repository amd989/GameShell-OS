#!/usr/bin/python3
"""Does every button arrive in pygame? Shows them all; each lights up when pressed. Ends when all are green, or after three minutes.
As root: apt-get install -y python3-pygame; python3 buttons.py   (starts itself as a service on tty1)"""
import os, subprocess, sys, time

if "inner" not in sys.argv:
    subprocess.run(["systemctl", "stop", "gs-test"])
    r = subprocess.run(["systemd-run", "--wait", "--pipe", "--quiet", "-p", "User=cpi", "-p", "PAMName=login", "-p", "TTYPath=/dev/tty1",
                        "-p", "RuntimeMaxSec=200", "-p", "Environment=SDL_VIDEODRIVER=kmsdrm XDG_RUNTIME_DIR=/run/user/1000",
                        "/usr/bin/python3", os.path.abspath(__file__), "inner"])
    subprocess.run(["systemctl", "start", "gs-test"])
    sys.exit(r.returncode)

import pygame

# label, what the keypad sends, where it is drawn. LK3 and SHIFT send nothing alone, they change what the others send
SHIFTED = ["home", "page up", "page down", "end", "[-]", "[+]", "backspace", "-", "=", "+"]
B = [("UP", "up", 35, 60), ("LEFT", "left", 4, 92), ("RIGHT", "right", 66, 92), ("DOWN", "down", 35, 124),
     ("X", "u", 226, 60), ("Y", "i", 195, 92), ("A", "j", 257, 92), ("B", "k", 226, 124),
     ("SELECT", "space", 98, 172), ("START", "return", 162, 172), ("MENU", "escape", 130, 140),
     ("LK1", "h", 4, 206), ("LK2", "y", 67, 206), ("LK3", "shifted", 130, 206), ("LK4", "o", 193, 206), ("LK5", "l", 256, 206)]

pygame.display.init(); pygame.font.init()
s = pygame.display.set_mode((320, 240), pygame.FULLSCREEN | pygame.SCALED, vsync=1)
pygame.mouse.set_visible(False)
font, clock, start, seen, held, last = pygame.font.Font(None, 20), pygame.time.Clock(), time.time(), [], set(), ""
done = None
while time.time() - start < 180 and not (done and time.time() - done > 2):
    for e in pygame.event.get():
        if e.type == pygame.KEYDOWN:
            last = pygame.key.name(e.key)
            for k in [last] + ["shifted"] * (last in SHIFTED):
                held.add(k)
                if k not in seen:
                    seen.append(k)
        elif e.type == pygame.KEYUP:
            held -= {pygame.key.name(e.key), "shifted"}
    left = [b for b in B if b[1] not in seen]
    if not left and not done:
        done = time.time()
    s.fill((20, 20, 30))
    s.blit(font.render("All there. Thank you!" if done else "Press every button once (%d left)" % len(left), True, (255, 255, 255)), (8, 8))
    s.blit(font.render("LK3: hold it and press LK1      last: " + last, True, (170, 170, 170)), (8, 28))
    for label, key, x, y in B:
        colour = (255, 200, 0) if key in held else (40, 150, 70) if key in seen else (70, 70, 90)
        pygame.draw.rect(s, colour, (x, y, 60, 28), border_radius=5)
        t = font.render(label, True, (255, 255, 255))
        s.blit(t, (x + 30 - t.get_width() // 2, y + 8))
    pygame.display.flip()
    clock.tick(60)
print("pressed, in order: %s" % seen)
print("missing: %s" % ([b[0] for b in B if b[1] not in seen] or "none"))
print("not on our list: %s" % ([k for k in seen if k not in [b[1] for b in B] + SHIFTED] or "none"))
