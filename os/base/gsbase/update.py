"""System updates: Debian's and ours, through apt. Nothing is ever asked; changed settings files are kept."""
import os
import re
import subprocess
import sys

ENV = dict(os.environ, DEBIAN_FRONTEND="noninteractive", LC_ALL="C.UTF-8")
APT = ["apt-get", "-y", "-q", "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold",
       "-o", "DPkg::Lock::Timeout=60"]
OFFLINE = re.compile(r"Could not resolve|Temporary failure resolving|Could not connect|Network is unreachable|Connection timed out")
UNTRUSTED = re.compile(r"NO_PUBKEY|BADSIG|not signed|Sub-process /usr/bin/sqv|signature|Missing key|not trusted", re.I)


def source(uri, suite, key):
    """The apt source for our packages, accepted only with this one key."""
    return "Types: deb\nURIs: %s\nSuites: %s\nComponents: main\nSigned-By: %s\n" % (uri, suite, key)


def _run(cmd):
    r = subprocess.run(cmd, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return r.returncode, r.stdout


def _refresh():
    """0, or the exit code after saying what is wrong. (By default apt calls a half-failed refresh a success.)"""
    code, out = _run(APT + ["-o", "APT::Update::Error-Mode=any", "update"])
    if code == 0:
        return 0
    if OFFLINE.search(out):
        print("No connection: check Wi-Fi and try again.")
        return 2
    if UNTRUSTED.search(out):
        print("The update source could not be trusted. Nothing was installed.")
    else:
        print("The list of updates could not be fetched. Nothing was installed.")
    print(out[-1500:])
    return 1


def check():
    """[(package, installed, available)]"""
    _refresh()
    out = _run(APT + ["-s", "full-upgrade"])[1]
    return re.findall(r"^Inst (\S+) \[(\S+)\] \((\S+)", out, re.M)


def install():
    # whatever an earlier power cut left half done comes first
    _run(["dpkg", "--force-confdef", "--force-confold", "--configure", "-a"])
    _run(APT + ["-f", "install"])
    code = _refresh()
    if code:
        return code
    code, out = _run(APT + ["full-upgrade"])
    print(out[-3000:])
    _run(["apt-get", "clean"])
    print("Up to date." if code == 0 else "The update did not finish. Run it again.")
    return 0 if code == 0 else 1


def main(argv):
    if os.geteuid():
        print("gs-update needs root: sudo gs-update")
        return 1
    if argv == ["check"]:
        for p in check():
            print("%s %s -> %s" % p)
        return 0
    if argv == ["install"]:
        return install()
    print("usage: gs-update check|install")
    return 2
