"""System updates: Debian's and ours, through apt. Nothing is ever asked; changed settings files are kept."""
import contextlib
import fcntl
import io
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

ENV = dict(os.environ, DEBIAN_FRONTEND="noninteractive", LC_ALL="C.UTF-8")
APT = ["apt-get", "-y", "-q", "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold",
       "-o", "DPkg::Lock::Timeout=60"]
OFFLINE = re.compile(r"Could not resolve|Temporary failure resolving|Could not connect|Network is unreachable|Connection timed out")
UNTRUSTED = re.compile(r"NO_PUBKEY|BADSIG|not signed|Sub-process /usr/bin/sqv|signature|Missing key|not trusted", re.I)

FULL = re.compile(r"enough free space|No space left")
STATE = Path("/run/gs-update/state.json")           # for the launcher, see Teller
KEPT = Path("/var/lib/gameshell/packages")         # our emulators, as they came with the card
NAME = re.compile(r"[a-z0-9][a-z0-9+.-]+")
EXTRA = re.compile(r"gs-extra-[a-z0-9]+(-[a-z0-9]+)*")       # what Settings > Extras adds and removes, nothing else
CAME = Path("/var/lib/gameshell/extras-came")      # one package a line: what extras brought along, and take away again
LOCK = Path("/run/gs-update/lock")                  # held while something is changed; the helper looks at it
HELPER, WAIT = Path("/run/gs-helper/socket"), 10    # seconds for its answer
BOOST = Path("/sys/devices/system/cpu/cpufreq/boost")
SPARE = 200_000_000                                 # bytes that stay free on the system's part of the card after adding


def source(uri, suite, key):
    """The apt source for our packages, accepted only with this one key."""
    return "Types: deb\nURIs: %s\nSuites: %s\nComponents: main\nSigned-By: %s\n" % (uri, suite, key)


class Teller:
    """How far it is, for the launcher: {"phase": "looking", "loading" or "installing", "percent": 0 to 100}, and in the end
    {"phase": "done", "percent": 100, "why": "", "restart": False}. why: "offline", "untrusted", "list", "space" or "half"."""
    def __init__(self):
        self.last = None

    def __call__(self, **now):
        if now == self.last:
            return
        self.last = now
        STATE.parent.mkdir(parents=True, exist_ok=True)
        part = STATE.with_suffix(".part")
        part.write_text(json.dumps(now))
        os.replace(part, STATE)


def silent(**now):
    pass


def _run(cmd):
    r = subprocess.run(cmd, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return r.returncode, r.stdout


def _watched(cmd, tell):
    """As _run, with apt's own reports about its progress: "dlstatus:1:12.5:text" and "pmstatus:package:50.0:text"."""
    if tell is silent:
        return _run(cmd)
    r, w = os.pipe()

    def read():
        with open(r, errors="replace") as f:
            for line in f:
                if m := re.match(r"(dl|pm)status:[^:]*:([0-9.]+):", line):
                    tell(phase="loading" if m[1] == "dl" else "installing", percent=min(100, int(float(m[2]))))
    t = threading.Thread(target=read, daemon=True)
    t.start()
    with tempfile.TemporaryFile("w+", errors="replace") as out:
        code = subprocess.run(cmd + ["-o", "APT::Status-Fd=%d" % w], env=ENV, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, pass_fds=(w,)).returncode
        os.close(w)
        t.join(2)                                   # not for ever: something that the packages started may hold the other end
        out.seek(0)
        return code, out.read()


def _refresh():
    """Why the list of updates could not be fetched, or nothing. (By default apt calls a half-failed refresh a success.)"""
    code, out = _run(APT + ["-o", "APT::Update::Error-Mode=any", "update"])
    if code == 0:
        return ""
    if OFFLINE.search(out):
        print("No connection: check Wi-Fi and try again.")
        return "offline"
    if UNTRUSTED.search(out):
        print("The update source could not be trusted. Nothing was installed.")
        why = "untrusted"
    else:
        print("The list of updates could not be fetched. Nothing was installed.")
        why = "list"
    print(out[-1500:])
    return why


def _planned():
    """[(package, installed or "", available)]"""
    out = _run(APT + ["-s", "full-upgrade"])[1]
    return re.findall(r"^Inst (\S+) (?:\[(\S+)\] )?\((\S+)", out, re.M)


def _failed():
    """[package=version] whose own setup failed, or that were being unpacked when the power went; not those only waiting
    for them."""
    out = _run(["dpkg-query", "-W", "-f", "${db:Status-Status} ${binary:Package}=${Version}\n"])[1]
    return re.findall(r"^half-(?:configured|installed) (\S+)$", out, re.M)


def _unpack_again(failed):
    """The same versions, fetched and unpacked once more (apt itself will not reinstall a half set up package)."""
    with tempfile.TemporaryDirectory() as d:
        os.chmod(d, 0o755)
        for p in failed:
            for wanted in (p, p.partition("=")[0]):         # that version may be gone from the source by now
                if subprocess.run(["apt-get", "-q", "download", wanted], cwd=d, env=ENV, stdin=subprocess.DEVNULL, capture_output=True).returncode == 0:
                    break
        debs = sorted(str(p) for p in Path(d).glob("*.deb"))
        if debs:
            _run(["dpkg", "--force-confdef", "--force-confold", "-i"] + debs)


def _helper_has_done_it():
    """Asks the helper for normal speed. True once it says that the processor is there."""
    end = time.monotonic() + WAIT
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(WAIT)
            s.connect(str(HELPER))
            s.sendall(b'{"id": 1, "do": "speed-hold"}\n')
            with s.makefile("rb") as f:
                while time.monotonic() < end and (line := f.readline()):
                    answer = json.loads(line)
                    if answer.get("id") == 1:       # anything else is an event for everybody
                        return answer.get("ok") is True
    except (OSError, ValueError, AttributeError):
        pass
    return False


@contextlib.contextmanager
def normal_speed():
    """Nothing is written at a raised speed (Settings > Speed). The lock ends with this program, however it ends, and with
    that the chosen speed returns. It comes first: the helper must not raise the speed again after its answer."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a") as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        if not _helper_has_done_it() and BOOST.exists():
            with contextlib.suppress(OSError):
                BOOST.write_text("0")
        yield


def check():
    """[(package, installed, available)]"""
    _refresh()
    return [p for p in _planned() if p[1]]


def look():
    """The same for the launcher, with the size of the download."""
    why = _refresh()
    uris = _run(APT + ["--print-uris", "full-upgrade"])[1]
    return {"why": why, "packages": [p[0] for p in _planned()], "bytes": sum(int(n) for n in re.findall(r"^'\S+' \S+ (\d+) ", uris, re.M))}


def _work(tell, *command, before=None):
    """Exit code: 0, 1 it did not work, 2 no connection. before: called when everything is in order and fetched, right
    before apt changes anything; gives a reason to stop or "", and the command."""
    tell(phase="looking", percent=0)
    why, restart = "half", False
    try:
        # whatever an earlier power cut left half done comes first
        _run(["dpkg", "--force-confdef", "--force-confold", "--configure", "-a"])
        _run(APT + ["-f", "install"])
        if command[0] != "remove":
            found = _refresh()
            if command[0] == "install" and (found or not _run(["apt-cache", "madison", command[1]])[1].strip()):
                if kept := sorted(KEPT.glob(command[1] + "_*.deb")):           # no source has it, or none can be reached
                    found, command = "", ("install", str(kept[-1]))
            if found:
                why = found
                return 2 if why == "offline" else 1
            if failed := _failed():
                # unpacked again: a file the dpkg settings of that time left out may be let in now
                _unpack_again(failed)
        if before:
            why, command = before()
            if why:
                return 1
            why = "half"
        restart = command[0] == "full-upgrade" and any(p[0].startswith(("gs-kernel", "gs-sleep")) for p in _planned())
        code, out = _watched(APT + list(command), tell)
        if code and (failed := _failed()):
            # the update may just have brought the dpkg settings that let in what their setup needs (love, gs-base 0.3.6)
            _unpack_again(failed)
            code, out = _watched(APT + list(command), tell)
        print(out[-3000:])
        _run(["apt-get", "clean"])
        if code == 0:
            why = ""
        elif FULL.search(out):
            why = "space"
        elif OFFLINE.search(out):
            why = "offline"
        return 1 if why else 0
    finally:
        tell(phase="done", percent=100, why=why, restart=restart and not why)


def install(tell=silent):
    code = _work(tell, "full-upgrade")
    if code == 0:
        print("Up to date.")
    elif code == 1:
        print("The update did not finish. Run it again.")
    return code


def add(name, tell=silent):
    return _work(tell, "install", name)


def remove(name, tell=silent):
    return _work(tell, "remove", name)


# ---- extras
def _ask(names):
    """What apt would do to install these. It prints addresses in place of installing."""
    return _run(APT + ["--print-uris", "install", *names])[1]


def _more_space(out):
    """Bytes that apt says it would use up on the card, without the download."""
    m = re.search(r"^After this operation, ([\d.,]+) ([kMGT]?)B of additional disk space will be used", out, re.M)
    return int(float(m[1].replace(",", "")) * 1000 ** " kMGT".index(m[2] or " ")) if m else 0


def _size(out):
    """(bytes to fetch, whether there is room for them and for what is in them)"""
    fetch = sum(int(n) for n in re.findall(r"^'\S+' \S+ (\d+) ", out, re.M))
    return fetch, shutil.disk_usage("/").free >= fetch + _more_space(out) + SPARE


def _came():
    try:
        return set(CAME.read_text().split())
    except OSError:
        return set()


def _note(packages):
    CAME.parent.mkdir(parents=True, exist_ok=True)
    part = CAME.with_name(CAME.name + ".part")
    part.write_text("".join(p + "\n" for p in sorted(packages)))
    os.replace(part, CAME)


def _states(packages):
    """{package: state} of those that dpkg knows, half installed ones too."""
    out = _run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n", *packages])[1] if packages else ""
    states = dict(l.split() for l in out.splitlines() if re.fullmatch(r"[a-z0-9][a-z0-9+.-]+ [a-z-]+", l))
    return {p: s for p, s in states.items() if s not in ("not-installed", "config-files")}


def extra_size(names):
    """For the launcher, before it asks the player."""
    with contextlib.redirect_stdout(io.StringIO()):
        why = _refresh()
    out = _ask(names)
    if not why and not re.search(r"^\d+ upgraded, ", out, re.M):         # one of them is in no list
        why = "list"
    fetch, room = _size(out)
    return {"why": why, "bytes": fetch, "room": room}


def extra_add(names, tell=silent):
    def before():
        if failed := [p.partition("=")[0] for p in _failed()]:
            # apt would only try the same version again; a repaired one may be out by now. It stays "automatic".
            auto = _run(["apt-mark", "showauto", *failed])[1].split()
            _run(APT + ["--only-upgrade", "install", *failed])
            if auto:
                _run(["apt-mark", "auto", *auto])
        if not _size(_ask(names))[1]:
            print("There is not enough room on the card. Nothing was installed.")
            return "space", None
        # what is new comes along with the extras. Noted first: adding may break in the middle.
        new = re.findall(r"^Inst (\S+) \((?:\S+)", _run(APT + ["-s", "install", *names])[1], re.M)
        _note(_came() | {p.partition(":")[0] for p in new} - set(names))
        return "", ("install", *names)
    return _work(tell, "install", *names, before=before)


def extra_remove(names, tell=silent):
    def goes(*options):
        return {p.partition(":")[0] for p in re.findall(r"^Remv (\S+)", _run(APT + ["-s", *options])[1], re.M)}

    def before():
        # unpacking was cut off by the power: apt takes such a package away only when it has its file again
        if broken := [p.partition("=")[0].partition(":")[0] for p in _failed()]:
            _unpack_again(_failed())
            still = [p for p, s in _states({*names, *_came()} & set(broken)).items() if s == "half-installed"]
            if still:                               # no Wi-Fi. It is on its way out anyway
                _run(["dpkg", "--force-remove-reinstreq", "--force-depends", "--remove", *still])
        here = sorted(_states(names))               # adding may have stopped before the extra itself
        # apt knows what nobody needs any more; of that only what extras brought may go
        unneeded = goes("-o", "APT::AutoRemove::RecommendsImportant=false", "-o", "APT::AutoRemove::SuggestsImportant=false",
                        "--auto-remove", "remove", *here)
        along = sorted(unneeded & _came() - set(names))
        if not goes("remove", *here, *along) <= {*names, *along}:       # something else would go with them
            along = []
        return "", ("remove", *here, *along)
    code = _work(tell, "remove", *names, before=before)
    _note(_states(_came()))
    return code


def main(argv):
    tell = silent
    if argv[:1] == ["--tell"]:                      # the launcher started it and wants to know
        tell, argv = Teller(), argv[1:]
    good = argv in (["check"], ["check", "--json"], ["install"]) or len(argv) == 2 and argv[0] in ("add", "remove") and NAME.fullmatch(argv[1])
    extra = len(argv) > 1 and argv[0] in ("extra-size", "extra-add", "extra-remove") and all(EXTRA.fullmatch(a) for a in argv[1:])
    if not good and not extra:
        print("usage: gs-update check|install|add <package>|remove <package>|extra-size|extra-add|extra-remove gs-extra-<name>...")
        return 2
    if os.geteuid():
        print("gs-update needs root: sudo gs-update")
        return 1
    if argv[0] == "extra-size":
        print(json.dumps(extra_size(argv[1:])))
        return 0
    if argv == ["check", "--json"]:
        with contextlib.redirect_stdout(io.StringIO()):
            found = look()
        print(json.dumps(found))
        return 0
    if argv == ["check"]:
        for p in check():
            print("%s %s -> %s" % p)
        return 0
    with normal_speed():
        if argv == ["install"]:
            return install(tell)
        if extra:
            return (extra_add if argv[0] == "extra-add" else extra_remove)(argv[1:], tell)
        return (add if argv[0] == "add" else remove)(argv[1], tell)
