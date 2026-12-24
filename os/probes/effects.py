#!/usr/bin/python3
"""How fast games run with a picture effect of RetroArch. As root on the device, with grab.py next to it:
effects.py <core> <game> [effect...]    names as in RetroArch's menu; "none" is always the first. Two runs of different length each, so that
starting and stopping cancel out: about 28 seconds.
The menu is stopped meanwhile (so the speed is normal), sound goes out as usual, nothing of the player's is written.
A run counts only if RetroArch's log says that it took the effect. Pictures: /tmp/effects/<core>-<effect>.png"""
import os
import subprocess
import sys
import time
from pathlib import Path

FRAMES, OUT, HERE = (240, 1140), Path("/tmp/effects"), Path(__file__).parent
SHADERS = Path(os.environ.get("SHADERS", "/usr/share/gameshell/shaders"))     # others can be tried
core, game, effects = sys.argv[1], sys.argv[2], sys.argv[3:]
OUT.mkdir(exist_ok=True)
cfg = Path("/usr/share/gameshell/retroarch.cfg").read_text() + '''
config_save_on_exit = "false"
video_shader_enable = "true"
savefile_directory = "/tmp/effects"
savestate_directory = "/tmp/effects"
system_directory = "/data/bios"
history_list_enable = "false"
rgui_config_directory = "/tmp/effects"
'''
(OUT / "one.cfg").write_text(cfg)
subprocess.run(["chown", "-R", "cpi:", OUT])


def run(effect, frames):
    cmd = ["systemd-run", "--unit=effects", "--collect", "--quiet", "--pipe", "--wait", "-p", "User=cpi", "-p", "TTYPath=/dev/tty1", "-p", "RuntimeMaxSec=90",
           "-E", "PIPEWIRE_RUNTIME_DIR=/run/user/1000", "-E", "HOME=/tmp/effects", "stdbuf", "-oL", "-eL", "retroarch", "--verbose", "--config", str(OUT / "one.cfg"),
           "--max-frames=%d" % frames, "-L", "/usr/lib/arm-linux-gnueabihf/libretro/%s_libretro.so" % core, game]
    if effect != "none":
        cmd[-3:-3] = ["--set-shader", str(SHADERS / (effect + ".glslp"))]
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    lines, began, ended, shot = [], None, None, None
    for line in p.stdout:
        now = time.monotonic()
        lines.append((now, line.rstrip()))
        if "[Audio]: Started" in line:
            began = now
        if "Content ran for a total of" in line:
            ended = now
        if shot is None and began:
            shot = subprocess.Popen(["sh", "-c", "sleep %d; python3 %s/grab.py '%s/%s-%s.png'" % (frames // 100, HERE, OUT, core, effect)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.wait()
    (OUT / ("%s-%s.log" % (core, effect))).write_text("\n".join("%.2f %s" % l for l in lines))
    text = "\n".join(l for _, l in lines)
    stock = "Stock GLSL shaders will be used" in text           # said when there is no effect, or none that it can use
    took = stock == (effect == "none") and "Failed to initialize shader" not in text
    warm = int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) // 1000
    if not (began and ended):
        sys.exit("%s did not run, see its log" % effect)
    return ended - began, text.lower().count("underrun"), warm, took


subprocess.run(["systemctl", "stop", "gs-launcher"])
time.sleep(2)
try:
    print("%s, %s kHz at most" % (Path(game).name, Path("/sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq").read_text().strip()), flush=True)
    for e in ["none", *effects]:
        (a, _, _, _), (b, underruns, warm, took) = (run(e, n) for n in FRAMES)
        print("%-26s %5.2f pictures a second, %d underruns, %d °C%s" % (e, (FRAMES[1] - FRAMES[0]) / (b - a), underruns, warm, "" if took else "   EFFECT NOT TAKEN"), flush=True)
finally:
    subprocess.run(["systemctl", "start", "gs-launcher"])
