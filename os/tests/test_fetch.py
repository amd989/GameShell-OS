"""Stage 4b: game data the player asked to download (os/games/gsgames/fetch.py): checked before it is used, nothing
half-written left behind."""
import hashlib
import http.server
import io
import threading
import time
import zipfile

import pytest

from gsgames import fetch
from gsgames.fetch import Failed, Fetch


def archive():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("CaveStory/Doukutsu.exe", b"MZ" + bytes(2000))
        z.writestr("CaveStory/data/Arms.pbm", b"BM" + bytes(5000))
    return b.getvalue()


ZIP = archive()


class Server:
    def __init__(self, body, slow=0.0):
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                for i in range(0, len(body), 512):
                    if outer.closing:
                        return
                    self.wfile.write(body[i:i + 512])
                    time.sleep(slow)

            def log_message(self, *a):
                pass
        self.closing = False
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = "http://127.0.0.1:%d/cavestoryen.zip" % self.httpd.server_port

    def close(self):
        self.closing = True
        self.httpd.shutdown()


@pytest.fixture
def served():
    s = Server(ZIP)
    yield s
    s.close()


def row(url, digest=hashlib.sha256(ZIP).hexdigest()):
    return Fetch(url=url, sha256=digest, size=len(ZIP), into="games/nxengine/cavestory", strip=1, site="cavestory.org")


def leftovers(data):
    return sorted(p.name for p in data.rglob("*") if p.name.startswith(".download") or p.name.endswith(".part"))


def test_get_unpacks_when_the_checksum_matches(tmp_path, served):
    seen = []
    fetch.get(row(served.url), tmp_path, lambda done, total: seen.append((done, total)), threading.Event())
    assert (tmp_path / "games/nxengine/cavestory/Doukutsu.exe").read_bytes()[:2] == b"MZ"
    assert (tmp_path / "games/nxengine/cavestory/data/Arms.pbm").is_file()
    assert seen[-1] == (len(ZIP), len(ZIP)) and leftovers(tmp_path) == []


def test_get_refuses_a_wrong_checksum_and_leaves_nothing(tmp_path, served):
    with pytest.raises(Failed) as e:
        fetch.get(row(served.url, "0" * 64), tmp_path, lambda *a: None, threading.Event())
    assert str(e.value) == "The download was not what was expected. Nothing was changed."
    assert not (tmp_path / "games/nxengine").exists() and leftovers(tmp_path) == []


def test_stopping_halfway_leaves_nothing(tmp_path):
    """B during the download, or Wi-Fi gone: nothing half-written counts as installed (Review Focus 2)."""
    s = Server(ZIP, slow=0.01)
    stop = threading.Event()
    threading.Timer(0.1, stop.set).start()
    try:
        with pytest.raises(Failed) as e:
            fetch.get(row(s.url), tmp_path, lambda *a: None, stop)
    finally:
        s.close()
    assert str(e.value) == "The download was stopped. Nothing was changed."
    assert not (tmp_path / "games/nxengine").exists() and leftovers(tmp_path) == []


def test_a_part_file_from_before_is_not_used(tmp_path, served):
    (tmp_path / ".download-cavestoryen.zip.part").write_bytes(b"old and wrong")
    fetch.get(row(served.url), tmp_path, lambda *a: None, threading.Event())
    assert (tmp_path / "games/nxengine/cavestory/data/Arms.pbm").is_file() and leftovers(tmp_path) == []


def test_no_network_says_so(tmp_path):
    with pytest.raises(Failed) as e:
        fetch.get(row("http://127.0.0.1:9/cavestoryen.zip"), tmp_path, lambda *a: None, threading.Event())
    assert str(e.value) == "The download did not work. Is Wi-Fi connected?"
    assert leftovers(tmp_path) == []


def test_files_already_there_stay(tmp_path, served):
    """A player's own save next to the game files is not removed by unpacking."""
    (tmp_path / "games/nxengine/cavestory").mkdir(parents=True)
    (tmp_path / "games/nxengine/cavestory/Profile.dat").write_text("mine")
    fetch.get(row(served.url), tmp_path, lambda *a: None, threading.Event())
    assert (tmp_path / "games/nxengine/cavestory/Profile.dat").read_text() == "mine"
    assert (tmp_path / "games/nxengine/cavestory/Doukutsu.exe").is_file()
