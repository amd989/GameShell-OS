#!/usr/bin/python3
"""Does the CPU slow down before it gets too hot? Run as root on the device: python3 heat.py [--3d] [seconds]
With --3d the 3D chip works too (a turning cube on the screen), as it does in games.
Must print PASS before any emulator runs on it."""
import glob, multiprocessing, subprocess, sys, time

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

numbers = [int(a) for a in sys.argv[1:] if a.isdigit()]
seconds = numbers[0] if numbers else 600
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
