"""packages.alejandro.md keeps one file per package version, and refuses the same version with other contents. Before a
release goes out, every package must either be new there or be byte for byte the file it has.

    python3 pool.py check <base url, e.g. https://packages.alejandro.md/deb> <deb...>   exit 1 on a clash
    python3 pool.py same <deb> <deb>    exit 0 when two builds carry the same files (times aside), else 1
"""
import hashlib
import io
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path


SUITES = ("gameshell", "gameshell-testing")


def clashes(debs, published):
    """The packages whose version is published with other contents. published: file name -> sha256."""
    debs = [Path(d) for d in debs]
    return [d.name for d in debs if published.get(d.name, None) not in (None, hashlib.sha256(d.read_bytes()).hexdigest())]


def published(base):
    """What the two suites hold, from their indexes. Never by asking for a package: Cloudflare keeps a "not found" for
    four hours, which would hide the package from every GameShell once it is published."""
    found = {}
    for suite in SUITES:
        # with a name of its own: Cloudflare refuses Python's
        ask = urllib.request.Request("%s/dists/%s/main/binary-armhf/Packages" % (base.rstrip("/"), suite),
                                     headers={"User-Agent": "gameshell-os-release-check/1"})
        with urllib.request.urlopen(ask, timeout=60) as r:
            text = r.read().decode()
        for entry in text.split("\n\n"):
            fields = dict(l.split(": ", 1) for l in entry.splitlines() if ": " in l and not l.startswith(" "))
            if "Filename" in fields:
                found[fields["Filename"].rsplit("/", 1)[-1]] = fields["SHA256"]
    return found


def _members(deb, part):
    out = subprocess.run(["dpkg-deb", part, str(deb)], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(out)) as t:
        return sorted((m.name, m.type, m.mode, m.linkname, hashlib.sha256(t.extractfile(m).read()).hexdigest() if m.isfile() else "")
                      for m in t.getmembers())


def same(a, b):
    """The same control files and the same files with the same modes; times of the build do not count."""
    return all(_members(a, part) == _members(b, part) for part in ("--ctrl-tarfile", "--fsys-tarfile"))


def main(argv):
    if argv[1] == "check":
        found = clashes(argv[3:], published(argv[2]))
        for name in found:
            print("%s: this version is published with other contents. Raise its version (versions.env, a recipe's "
                  "REVISION, KERNEL_REVISION) or take it from the last release." % name)
        return 1 if found else 0
    if argv[1] == "same":
        return 0 if same(argv[2], argv[3]) else 1
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
