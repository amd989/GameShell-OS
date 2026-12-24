#!/usr/bin/python3
"""A board description in which the processor slows down 25 °C earlier, to see it happen on a GameShell that stays cool.
Never released. python3 cool_tree.py in.dtb out.dtb (needs dtc)"""
import re
import subprocess
import sys

LESS = 25000
source, target = sys.argv[1:]
text = subprocess.run(["dtc", "-q", "-I", "dtb", "-O", "dts", source], check=True, capture_output=True, text=True).stdout
text, n = re.subn(r'temperature = <(0x[0-9a-f]+)>;(\s+hysteresis = <0x[0-9a-f]+>;\s+type = "passive";)',
                  lambda m: "temperature = <0x%x>;%s" % (int(m[1], 16) - LESS, m[2]), text)
if not n:
    sys.exit("no limits found in " + source)
subprocess.run(["dtc", "-q", "-I", "dts", "-O", "dtb", "-o", target], input=text, text=True, check=True)
print("%d limits, each %d °C lower" % (n, LESS // 1000))
