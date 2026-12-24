#!/usr/bin/python3
"""Work like a game: the same sums for every picture, then a wait for the next one, 60 a second. How long do the sums take?
The pauses are the point: a governor that slows down in them loses more than a raised speed gains, and no other test shows it.
As root, with the menu stopped: pulse.py 1200|1400 (which must have passed its test)"""
import json, socket, subprocess, sys, time
P = "/sys/devices/system/cpu/cpufreq/"
def get(f): return open(P + f).read().strip()
class Hold:
    def __init__(self): self.s = socket.socket(socket.AF_UNIX); self.s.connect("/run/gs-helper/socket"); self.f = self.s.makefile("rb"); self.n = 0; self.ask("speed-ready")
    def ask(self, do, **a):
        self.n += 1; self.s.sendall(json.dumps({"id": self.n, "do": do, **a}).encode() + b"\n")
        while (r := json.loads(self.f.readline())).get("id") != self.n: pass
        if not r["ok"]: sys.exit(r["error"])
def sums(n):
    x = 1
    for i in range(n): x = (x * 31 + i) & 0xffffff
    return x
def pictures(n, seconds=5):
    t = []; end = time.perf_counter() + seconds; nxt = time.perf_counter()
    while nxt < end:
        a = time.perf_counter(); sums(n); t.append(time.perf_counter() - a)
        nxt += 1 / 60; time.sleep(max(0, nxt - time.perf_counter())) if nxt > time.perf_counter() else None
        nxt = max(nxt, time.perf_counter() - 1 / 60)
    t.sort(); return 1000 * sum(t) / len(t), 1000 * t[int(len(t) * .95)]
def flat(n):                                    # without pauses
    a = time.perf_counter()
    for _ in range(100): sums(n)
    return 10 * (time.perf_counter() - a)
h = Hold(); h.ask("speed-set", mhz=1008); time.sleep(.5); sums(200000)
n = int(10 / flat(5000) * 5000)
top = int(sys.argv[1])
for _ in range(3):
    for mhz in (1008, top):
        h.ask("speed-set", mhz=mhz); time.sleep(.5)
        m, p = pictures(n)
        print("%d MHz, %s: one picture %.1f ms (slowest 5 %%: %.1f), without pauses %.1f ms" % (mhz, get("policy0/scaling_governor"), m, p, flat(n)), flush=True)
