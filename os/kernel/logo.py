#!/usr/bin/python3
"""logo.py picture.png logo.ppm: the picture as the kernel wants its logo, in letters and with at most 224 colours."""
import os
import sys

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import pygame

s = pygame.image.load(sys.argv[1])
w, h = s.get_size()
dots = [tuple(s.get_at((x, y)))[:3] for y in range(h) for x in range(w)]
step = 1
while len(set(dots)) > 224:
    step *= 2
    dots = [tuple(v // step * step for v in d) for d in dots]
with open(sys.argv[2], "w") as f:
    f.write("P3\n%d %d\n255\n" % (w, h))
    f.writelines("%d %d %d\n" % d for d in dots)
