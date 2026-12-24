"""Warehouse, as on ClockworkOS 0.5 (docs/os/classic-apps.md, section 3): lists of games on GitHub ("warehouses"), and
the games installed from them. Here a game counts as installed when its folder is there (0.5 looked at the downloaded
archive), an update keeps what the player saved, and a removed game goes to .Trash, where a PC can bring it back."""
import http.client
import json
import shutil
import tarfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from gsgames.fetch import NO_NET, STOPPED, Failed

RAW = "raw.githubusercontent.com"
KNOWN = Path("/usr/share/gameshell/warehouse-known.json")     # games of 0.5's warehouse that do not run here, and why
EXISTED, URL_ERROR = "Warehouse existed!", "Warehouse url error!"       # 0.5's boxes


@dataclass(frozen=True)
class Item:
    title: str
    file: str                           # a list (source, dir) or the game's archive or cart
    type: str                           # "source", "dir", "launcher", "pico8", "tic80"
    shots: str = ""                     # a picture of the game, for Preview


DEFAULT = Item("github.com/clockworkpi/warehouse", "https://%s/clockworkpi/warehouse/master/index.json" % RAW, "source")
OURS = Item("github.com/amd989/gameshell-warehouse", "https://%s/amd989/gameshell-warehouse/master/index.json" % RAW, "source")
BUILT_IN = (DEFAULT, OURS)
GAMES = ("launcher", "pico8", "tic80")


def _json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1))


def _free(folder, name):
    new, n = folder / name, 1
    while new.exists():
        n += 1
        new = folder / ("%s (%d)" % (name, n))
    return new


def _trash(path, folder):
    folder.mkdir(parents=True, exist_ok=True)
    path.rename(_free(folder, path.name))


def _plain(name):
    """A name a list may give to a folder or a cart: one name, not hidden, leading nowhere else."""
    return bool(name) and "/" not in name and "\\" not in name and not name.startswith(".")


def _cart_name(url):
    return urllib.parse.unquote(PurePosixPath(urllib.parse.urlsplit(url).path).name)


def _leftover(name):
    """What a Mac leaves in a folder it packed: never part of a game."""
    return name.startswith("._") or name == ".DS_Store"


class Store:
    def __init__(self, data, home, known=KNOWN):
        self.data, self.home, self.known_file = Path(data), Path(home), Path(known)
        self.root = self.data / "games/Warehouse"
        self.lists, self.trash = self.root / ".lists", self.root / ".Trash"
        self.added, self.record = self.home / ".config/gameshell/warehouses.json", self.lists / "installed.json"

    # ---- warehouses
    def houses(self):
        added = [Item(d["title"], d["file"], "source") for d in _json(self.added, [])]
        return [*BUILT_IN, *(h for h in added if h not in BUILT_IN)]      # ours may have been added by hand before

    def add_house(self, text):
        """0.5's rules: github.com/<user>/<repo>, its master/index.json. "" when added, else the box to show."""
        text = text.strip()
        for start in ("https://", "http://"):
            if text.startswith(start):
                text = text[len(start):]
        while text.endswith(("/", ".git")):
            text = text[:-1] if text.endswith("/") else text[:-4]
        if any(h.title in text for h in BUILT_IN) or any(h.title == text for h in self.houses()):
            return EXISTED
        parts = text.split("/")
        if parts[0] != "github.com" or len(parts) != 3 or not all(parts):
            return URL_ERROR
        added = _json(self.added, [])
        added.append({"title": text, "file": "https://%s/%s/%s/master/index.json" % (RAW, parts[1], parts[2])})
        _write(self.added, added)
        return ""

    def remove_house(self, item):
        if item not in BUILT_IN:
            _write(self.added, [d for d in _json(self.added, []) if d["file"] != item.file])

    # ---- lists
    def cached(self, url):
        """Where a list, picture or archive of a warehouse lies: under .lists, in a folder for its host (so never on
        the record), at its path there."""
        parts = urllib.parse.urlsplit(url)
        path = urllib.parse.unquote(parts.path)
        return self.lists.joinpath(parts.hostname or "_", *[p for p in PurePosixPath(path).parts if p not in ("/", "", ".", "..")])

    def read(self, item):
        """The rows of a cached list; None when it is not cached. ValueError when it is broken."""
        f = self.cached(item.file)
        if not f.is_file():
            return None
        try:
            rows = json.loads(f.read_text())["list"]
            items = [Item(r["title"], r["file"], r["type"], r.get("shots", "")) for r in rows]
            return [i for i in items if i.type not in GAMES or _plain(i.title if i.type == "launcher" else _cart_name(i.file))]
        except (KeyError, TypeError) as x:
            raise ValueError(x)

    def read_quietly(self, item):
        """As read, a broken list counting as not cached (for greying a row)."""
        try:
            return self.read(item)
        except ValueError:
            return None

    def forget(self, item):
        """Update at the top: the house's lists are fetched again. Pictures stay."""
        folder = self.cached(item.file).parent
        for f in folder.rglob("*.json") if folder.is_dir() else ():
            if f != self.record:
                f.unlink()

    # ---- games
    def folder(self, item):
        return self.root / item.title

    def _cart(self, item):
        name = _cart_name(item.file)
        return (self.home / ".lexaloffle/pico-8/carts" if item.type == "pico8" else self.data / "games/TIC-80") / name

    def where(self, item):
        """What the game is on the card: its folder, or its cart."""
        return self.folder(item) if item.type == "launcher" else self._cart(item)

    def installed(self, item):
        return self.where(item).exists()

    def _note(self, item, headers):
        record = _json(self.record, {})
        if headers is None:
            record.pop(item.file, None)
        else:
            record[item.file] = {k: headers[k] for k in ("etag", "size") if headers.get(k)}
        _write(self.record, record)

    def install(self, item, archive, headers):
        """The downloaded archive (or cart) into place. An old copy goes to .Trash, after what the player saved in it was
        carried over. ValueError, and nothing changed, when the archive is broken or leads out of its folder."""
        archive = Path(archive)
        if not _plain(item.title if item.type == "launcher" else _cart_name(item.file)):
            raise ValueError("%s leads out of its folder" % item.title)
        if item.type != "launcher":
            to = self._cart(item)
            to.parent.mkdir(parents=True, exist_ok=True)
            if to.exists():
                _trash(to, to.parent / ".Trash")
            shutil.move(str(archive), str(to))
            self._note(item, headers)
            return
        temp, target = self.root / (".%s.new" % item.title), self.folder(item)
        shutil.rmtree(temp, ignore_errors=True)
        temp.mkdir(parents=True)
        try:
            try:
                with tarfile.open(archive) as t:
                    t.extractall(temp, filter="data")       # refuses names and links that lead out
            except (tarfile.TarError, OSError, EOFError) as x:
                raise ValueError(x)
            for f in sorted(temp.rglob("*"), reverse=True):
                if _leftover(f.name):
                    shutil.rmtree(f) if f.is_dir() and not f.is_symlink() else f.unlink()
            new = temp
            while (new / item.title).is_dir() and len(list(new.iterdir())) == 1:     # the archive's own folder, twice in some
                new = new / item.title
            if target.is_dir():
                for f in sorted(target.rglob("*")):
                    keep = new / f.relative_to(target)
                    if f.is_file() and not keep.exists() and not _leftover(f.name):       # saves, scores: what the game wrote
                        keep.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(f, keep)
                _trash(target, self.trash)
            new.rename(target)
        finally:
            shutil.rmtree(temp, ignore_errors=True)
        archive.unlink(missing_ok=True)
        self._note(item, headers)

    def remove(self, item):
        where = self.where(item)
        if where.exists():
            _trash(where, self.trash if item.type == "launcher" else where.parent / ".Trash")
        self._note(item, None)

    def changed(self, item, headers):
        """The archive on GitHub is not the one installed (its ETag or size differs)."""
        had = _json(self.record, {}).get(item.file)
        return had is not None and any(k in had and headers.get(k) and headers[k] != had[k] for k in ("etag", "size"))

    def known(self, item):
        return _json(self.known_file, {}).get(item.title, "")


# ---- the network
def _headers(r):
    size = r.headers.get("Content-Length")
    return {"etag": r.headers.get("ETag") or "", "size": int(size) if size else 0}


def get(url, to, progress, stop):
    """Downloads url into to (redirects followed). Returns {"etag", "size"}. Raises Failed with the sentence to show."""
    to = Path(to)
    part = to.with_name(to.name + ".part")
    try:
        to.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=20) as r, open(part, "wb") as out:
            headers, done = _headers(r), 0
            while chunk := r.read(65536):
                if stop.is_set():
                    raise Failed(STOPPED)
                out.write(chunk)
                done += len(chunk)
                progress(done, headers["size"] or done)
        if headers["size"] and done != headers["size"]:         # the connection ended early: not the whole file
            raise Failed(NO_NET)
        part.replace(to)
        return headers
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise Failed(NO_NET)
    finally:
        try:
            part.unlink(missing_ok=True)
        except OSError:                                 # its folder could not be made
            pass


def head(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
            return _headers(r)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise Failed(NO_NET)
