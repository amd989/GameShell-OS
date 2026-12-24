#!/usr/bin/python3
"""Does the CPU slow down before it gets too hot? Run as root on the device: python3 heat.py [--3d] [seconds]
With --3d the 3D chip works too (a turning cube on the screen), as it does in games.
Must print PASS before any emulator runs on it.

--speed 1200 or --speed 1400: at that speed (Settings > Speed), which must have passed its own test. The load is then the
kernel's speed-test, which also finds wrong results. Stop the launcher first when --3d is wanted: this takes its place."""
import glob, json, multiprocessing, os, socket, subprocess, sys, threading, time

NORMAL, WARM, LIMIT, STOP = 1008000, 75, 95, 100


def read(p):
    with open(p) as f:
        return f.read().strip()


def busy(until):
    x = 1.0001
    while time.time() < until.value:
        for _ in range(20000):
            x = x * 1.0000001 % 7


zones = [z for z in glob.glob("/sys/class/thermal/thermal_zone*") if read(z + "/type") == "cpu-thermal"]
coolers = [c for c in glob.glob("/sys/class/thermal/cooling_device*") if read(c + "/type").startswith("cpufreq")]
if not zones or not coolers:
    sys.exit("FAIL: %s" % ("no temperature sensor" if not zones else "nothing can slow the CPU"))
temp = lambda: int(read(zones[0] + "/temp")) / 1000
speed = lambda: int(read("/sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq"))

raised = int(sys.argv[sys.argv.index("--speed") + 1]) if "--speed" in sys.argv else None
numbers = [int(a) for n, a in enumerate(sys.argv) if n and a.isdigit() and sys.argv[n - 1] != "--speed"]
seconds = numbers[0] if numbers else 600


class Helper:
    """Its socket stays open: without a launcher the helper goes back to normal speed."""
    def __init__(self):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect("/run/gs-helper/socket")
        self.lines, self.number = self.s.makefile("rb"), 0

    def ask(self, do, **args):
        self.number += 1
        self.s.sendall(json.dumps({"id": self.number, "do": do, **args}).encode() + b"\n")
        while line := self.lines.readline():
            a = json.loads(line)
            if a.get("id") == self.number:
                if not a["ok"]:
                    sys.exit("FAIL: %s: %s" % (do, a["error"]))
                return a["value"]
        sys.exit("FAIL: the helper is gone")

    def listen(self):
        threading.Thread(target=lambda: [None for _ in self.lines], daemon=True).start()      # events that nobody reads end the connection


def at_speed(mhz):
    khz = {1200: "1200000", 1400: "1392000"}[mhz]
    program = "/usr/lib/gs-kernel/%s/speed-test" % os.uname().release
    clock = lambda: read("/sys/devices/system/cpu/cpufreq/policy0/cpuinfo_cur_freq")
    helper = Helper()
    now = helper.ask("speed-ready")
    if now["news"] or {"mhz": mhz, "state": "passed"} not in now["speeds"]:
        sys.exit("FAIL: first the self-test in Settings > Speed: %s" % now)
    helper.ask("speed-set", mhz=1008)
    sums = subprocess.run([program, "sums"], check=True, capture_output=True, text=True).stdout.split()
    helper.ask("speed-set", mhz=mhz)
    helper.listen()
    cube = subprocess.Popen(["kmscube"], stdout=subprocess.DEVNULL) if "--3d" in sys.argv else None
    p = subprocess.Popen([program, "run", *sums], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    said = ["", 0]

    def listen():
        for line in p.stdout:
            said[0] = line.strip()
            said[1] += line.startswith("round ")
    threading.Thread(target=listen, daemon=True).start()
    start, peak, looks, there, total, why = time.time(), 0, 0, 0, 0, ""
    print("seconds,temperature,mhz,rounds")
    try:
        while time.time() - start < seconds and not why:
            for _ in range(10):
                f = clock()
                looks, there, total = looks + 1, there + (f == khz), total + int(f)
                time.sleep(0.5)
            t = temp()
            peak = max(peak, t)
            print("%d,%.1f,%d,%d" % (time.time() - start, t, int(f) // 1000, said[1]), flush=True)
            if p.poll() is not None or said[0].startswith("wrong"):
                why = "wrong result or a dead program: %s" % said[0]
            elif cube and cube.poll() is not None:
                why = "the cube stopped, code %s" % cube.returncode
            elif t >= STOP:
                why = "too hot"
    finally:
        p.stdin.close()
        if cube:
            cube.terminate()
    if not why and peak > LIMIT:
        why = "too hot"
    if not why and not there:
        why = "the speed was never reached"
    print("%s: %speak %.1f °C, %d %% of the time at %d MHz, %d MHz on average, %d rounds" % (
        "FAIL" if why else "PASS", why + ", " if why else "", peak, 100 * there / looks, int(khz) // 1000, total / looks / 1000, said[1]))
    sys.exit(bool(why))


if raised:
    at_speed(raised)
cube = subprocess.Popen(["kmscube"], stdout=subprocess.DEVNULL) if "--3d" in sys.argv else None
start = time.time()
until = multiprocessing.Value("d", start + seconds)
work = [multiprocessing.Process(target=busy, args=(until,), daemon=True) for _ in range(4)]
for w in work:
    w.start()
peak, warm, slowed = 0, False, False
print("seconds,temperature,mhz")
try:
    while time.time() < until.value:
        t, f = temp(), speed()
        if cube and cube.poll() is not None:
            sys.exit("FAIL: the cube stopped, code %s" % cube.returncode)
        print("%d,%.1f,%d" % (time.time() - start, t, f // 1000), flush=True)
        peak, warm = max(peak, t), warm or t >= WARM
        slowed = slowed or (warm and f < NORMAL)
        if t >= STOP:
            print("stopping: %.0f °C" % t)
            break
        time.sleep(5)
    if not warm:                    # never got warm enough to see it happen: ask for it
        c = coolers[0]
        was = read(c + "/cur_state")
        with open(c + "/cur_state", "w") as f:
            f.write(read(c + "/max_state"))
        until.value = time.time() + 10
        time.sleep(5)
        slowed = speed() < NORMAL
        print("asked for the slowest speed: %d MHz" % (speed() // 1000))
        with open(c + "/cur_state", "w") as f:
            f.write(was)
finally:
    until.value = 0
    if cube:
        cube.terminate()
ok = peak <= LIMIT and slowed
print("%s: peak %.1f °C, %s" % ("PASS" if ok else "FAIL", peak, "slows down" if slowed else "did NOT slow down"))
sys.exit(not ok)
