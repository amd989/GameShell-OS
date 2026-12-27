"""Inside the copy of the system (check.sh): does what the added extras bring start on it? check.py <package>..."""
import ctypes
import os
import subprocess
import sys

from gsgames import extras, play

PROGRAMS = {"scummvm": ["/usr/games/scummvm"], "id": ["/usr/games/chocolate-" + p for p in ("heretic", "hexen", "strife")],
            "lowres-nx": ["/usr/lib/gameshell/lowres-nx/LowResNX"], "drastic": [],
            "devilutionx": ["/usr/lib/gameshell/devilutionx/" + p for p in ("devilutionx", "unpack_and_minify_mpq")]}


class Info(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char_p), ("version", ctypes.c_char_p), ("types", ctypes.c_char_p), ("path", ctypes.c_bool), ("whole", ctypes.c_bool)]


def core(entry):
    """RetroArch's own first question to a core: who are you, and what do you play?"""
    lib = ctypes.CDLL(str(play.CORES / (entry.run.partition(":")[2] + "_libretro.so")), mode=os.RTLD_NOW)
    info = Info()
    lib.retro_get_system_info(ctypes.byref(info))
    unknown = set(entry.types) - set(info.types.decode().lower().split("|")) - {"zip", "7z"}
    assert not unknown, "%s does not play %s, only %s" % (info.name, unknown, info.types)
    return "%s %s" % (info.name.decode(), info.version.decode())


found = []
for package in sys.argv[1:]:
    x = extras.BY_ID[package.removeprefix("gs-extra-")]
    assert x in extras.added(), x.id
    for p in PROGRAMS.get(x.id, ()):
        out = subprocess.run(["/lib/ld-linux-armhf.so.3", "--list", p], capture_output=True, text=True)
        assert out.returncode == 0 and "not found" not in out.stdout, (p, out.stdout, out.stderr)
        found.append(os.path.basename(p))
    found += [core(e) for e in x.entries if e.run.startswith("core:")]
print(", ".join(found) or "only its entry")
