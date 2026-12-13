#!/usr/bin/python3
"""Can pygame draw without a desktop, as user cpi, and hand the screen to another program and back?
As root: apt-get install -y python3-pygame; python3 pygame_screen.py   (starts itself as a service on tty1)"""
import glob, os, subprocess, sys, time

if "inner" not in sys.argv:
    subprocess.run(["systemctl", "stop", "gs-test"])
    r = subprocess.run(["systemd-run", "--wait", "--pipe", "--quiet", "-p", "User=cpi", "-p", "PAMName=login", "-p", "TTYPath=/dev/tty1",
                        "-p", "Environment=SDL_VIDEODRIVER=kmsdrm XDG_RUNTIME_DIR=/run/user/1000",
                        "/usr/bin/python3", os.path.abspath(__file__), "inner"])
    subprocess.run(["systemctl", "start", "gs-test"])
    sys.exit(r.returncode)

import pygame


def draw(seconds, colour):
    pygame.display.init()
    s = pygame.display.set_mode((320, 240), pygame.FULLSCREEN | pygame.SCALED, vsync=1)
    pygame.mouse.set_visible(False)
    n, start, keys, longest, last = 0, time.time(), set(), 0, time.time()
    while time.time() - start < seconds:
        for e in pygame.event.get():
            if e.type == pygame.KEYDOWN:
                keys.add(pygame.key.name(e.key))
        s.fill((20, 20, 30))
        pygame.draw.rect(s, colour, (n * 2 % 290, 90, 30, 60))
        pygame.display.flip()
        now = time.time()
        longest, last, n = max(longest, now - last), now, n + 1
    fps = n / (time.time() - start)
    print("driver %s, size %s: %.1f fps, longest gap %.0f ms, keys %s" % (pygame.display.get_driver(), s.get_size(), fps, longest * 1000, sorted(keys) or "none pressed"), flush=True)
    pygame.display.quit()
    return fps


card = next("/dev/dri/" + os.path.basename(c) for c in glob.glob("/sys/class/drm/card[0-9]") if "sun4i" in os.path.realpath(c + "/device/driver"))
first = draw(60, (255, 200, 0))
print("other program:", subprocess.run(["kmscube", "-D", card, "-c", "300"], stdin=sys.stdin, capture_output=True, text=True).stdout.strip().splitlines()[-1:], flush=True)
second = draw(10, (0, 200, 255))
mem = next(int(l.split()[1]) // 1024 for l in open("/proc/self/status") if l.startswith("VmRSS"))
print("memory %d MB" % mem)
print("PASS" if min(first, second) >= 55 and mem < 60 else "FAIL")
