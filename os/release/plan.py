"""What a release has to build: one sha256 per part (the kernel, each emulator and app) over everything that makes
it, compared with the manifest of the previous release. A part whose hash is unchanged is taken from that release.

    python3 plan.py inputs <os folder>                       the manifest of now, without assets
    python3 plan.py build <os folder> <previous manifest>    a JSON list of the parts to build (a missing file: all)
"""
import hashlib
import json
import sys
from pathlib import Path

SHARED = ("build.sh", "fetch.sh", "load.c", "armhf.cmake", "Dockerfile")       # every emulator is built with these


def _rows(path, name=None):
    rows = [l for l in path.read_text().splitlines() if l and not l.startswith("#")]
    return rows if name is None else [l for l in rows if l.split("\t")[0] == name]


def _hash(parts):
    h = hashlib.sha256()
    for label, data in sorted(parts):
        h.update(label.encode() + b"\0" + data + b"\0")
    return h.hexdigest()


def _files(src, folder):
    base = src / folder
    return [(str(f.relative_to(src)), f.read_bytes()) for f in sorted(base.rglob("*")) if f.is_file()] if base.is_dir() else []


def inputs(src):
    src = Path(src)
    e = src / "emulators"
    versions = [l for l in (src / "versions.env").read_text().splitlines() if l.startswith("KERNEL_")]
    out = {"kernel": _hash([("versions", "\n".join(versions).encode())] + _files(src, "kernel"))}
    shared = [(n, (e / n).read_bytes()) for n in SHARED if (e / n).is_file()]
    for table in ("sources.tsv", "apps.tsv"):
        for name in sorted({l.split("\t")[0] for l in _rows(e / table)}):
            recipe = e / "recipes" / (name + ".sh")
            parts = shared + [("rows", "\n".join(_rows(e / "sources.tsv", name) + _rows(e / "apps.tsv", name)).encode()),
                              ("revision", "\n".join(_rows(e / "revisions.tsv", name)).encode()),
                              ("recipe", recipe.read_bytes() if recipe.is_file() else b"")]
            out[name] = _hash(parts + _files(src, "emulators/patches/" + name))
    return out


def to_build(now, before):
    return sorted(p for p, h in now.items() if before.get(p) != h)


def manifest(hashes, assets):
    return "".join("%s\t%s\t%s\n" % (p, hashes[p], ",".join(assets.get(p, []))) for p in sorted(hashes))


def read_manifest(text):
    return {l.split("\t")[0]: l.split("\t")[1] for l in text.splitlines() if l.count("\t") >= 1}


def main(argv):
    if argv[1] == "inputs":
        sys.stdout.write(manifest(inputs(argv[2]), {}))
    elif argv[1] == "build":
        before = Path(argv[3]).read_text() if len(argv) > 3 and Path(argv[3]).is_file() else ""
        print(json.dumps(to_build(inputs(argv[2]), read_manifest(before))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
