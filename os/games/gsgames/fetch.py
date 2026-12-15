"""Game data the player asked to download (Cave Story, Tyrian): from the one address in the row, checked against its
SHA-256 before anything is unpacked. A download that stops halfway leaves nothing behind."""
import hashlib
import os
import shutil
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

STOPPED = "The download was stopped. Nothing was changed."
WRONG = "The download was not what was expected. Nothing was changed."
NO_NET = "The download did not work. Is Wi-Fi connected?"


class Failed(Exception):
    pass


@dataclass(frozen=True)
class Fetch:
    url: str
    sha256: str
    size: int                           # bytes, for the question and the progress bar
    into: str                           # relative to the GAMES drive, for example "games/nxengine/cavestory"
    strip: int = 0                      # leading folders of the archive to drop
    site: str = ""                      # named in the question


def _names(f, data):
    name = PurePosixPath(f.url).name or "download"
    return data / (".download-%s.part" % name), data / (".download-%s" % name)


def _clean(*paths):
    for p in paths:
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)


def _download(f, part, progress, stop):
    digest, done = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(f.url, timeout=20) as r, open(part, "wb") as out:
            total = int(r.headers.get("Content-Length") or f.size)
            while chunk := r.read(65536):
                if stop.is_set():
                    raise Failed(STOPPED)
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                progress(done, total)
    except (urllib.error.URLError, OSError, ValueError):
        raise Failed(NO_NET)
    if stop.is_set():
        raise Failed(STOPPED)
    if digest.hexdigest() != f.sha256:
        raise Failed(WRONG)


def _unpack(f, part, temp):
    with zipfile.ZipFile(part) as z:
        for m in z.infolist():
            parts = PurePosixPath(m.filename).parts[f.strip:]
            if not parts or m.is_dir():
                continue
            if any(p in ("..", "") for p in parts) or PurePosixPath(m.filename).is_absolute():
                raise Failed(WRONG)
            dest = temp.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(m) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)


def _place(temp, target):
    """Into place: whole when the folder is new; file by file beside what is there (the player's saves stay)."""
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(temp, target)
        return
    for src in sorted(temp.rglob("*")):
        if src.is_file():
            dest = target / src.relative_to(temp)
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src, dest)


def get(f, data, progress, stop):
    """Downloads, checks and unpacks f into data/f.into. Raises Failed with the sentence to show."""
    data = Path(data)
    part, temp = _names(f, data)
    _clean(part, temp)
    try:
        _download(f, part, progress, stop)
        try:
            _unpack(f, part, temp)
        except (zipfile.BadZipFile, OSError):
            raise Failed(WRONG)
        _place(temp, data / f.into)
    finally:
        _clean(part, temp)
