"""packages.alejandro.md keeps one file per package version, and refuses the same version with other contents. Before a
release goes out, every package must either be new there or be byte for byte the file it has.

    python3 pool.py check <base url, e.g. https://packages.alejandro.md/deb> <deb...>   exit 1 on a clash
    python3 pool.py same <deb> <deb>    exit 0 when two builds carry the same files (times aside), else 1
"""
import hashlib
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path


def path(deb_name, source=None):
    """Where reprepro keeps a package: pool/main/<l or libl>/<source>/<file>."""
    source = source or deb_name.split("_")[0]
    prefix = source[:4] if source.startswith("lib") else source[0]
    return "pool/main/%s/%s/%s" % (prefix, source, deb_name)


def _source(deb):
    try:
        field = subprocess.run(["dpkg-deb", "-f", str(deb), "Source"], capture_output=True, text=True).stdout.strip()
    except OSError:
        field = ""
    return field.split(" ")[0] or None


def clashes(debs, fetch, source=lambda deb: None):
    """The packages whose version is published with other contents. fetch(pool path) gives its bytes, or None."""
    found = []
    for deb in debs:
        deb = Path(deb)
        there = fetch(path(deb.name, source(deb)))
        if there is not None and there != deb.read_bytes():
            found.append(deb.name)
    return found


def _members(deb, part):
    out = subprocess.run(["dpkg-deb", part, str(deb)], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=__import__("io").BytesIO(out)) as t:
        return sorted((m.name, m.type, m.mode, m.linkname, hashlib.sha256(t.extractfile(m).read()).hexdigest() if m.isfile() else "")
                      for m in t.getmembers())


def same(a, b):
    """The same control files and the same files with the same modes; times of the build do not count."""
    return all(_members(a, part) == _members(b, part) for part in ("--ctrl-tarfile", "--fsys-tarfile"))


def _fetch(base):
    def get(p):
        try:
            # with a name of its own: Cloudflare refuses Python's
            ask = urllib.request.Request("%s/%s" % (base.rstrip("/"), p), headers={"User-Agent": "gameshell-os-release-check/1"})
            with urllib.request.urlopen(ask, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
    return get


def main(argv):
    if argv[1] == "check":
        found = clashes(argv[3:], _fetch(argv[2]), _source)
        for name in found:
            print("%s: this version is published with other contents. Raise its version (versions.env, a recipe's "
                  "REVISION, KERNEL_REVISION) or take it from the last release." % name)
        return 1 if found else 0
    if argv[1] == "same":
        return 0 if same(argv[2], argv[3]) else 1
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
