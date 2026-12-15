"""Talks to MPD, the program that plays the music, and never waits for it: the picture has to keep moving.
Answers come to whoever asked, from pump(); an answer is a list of (key, value), or None when MPD refused or is gone."""
import socket
import time


def quoted(text):
    return '"%s"' % text.replace("\\", "\\\\").replace('"', '\\"')


def records(pairs, starts=("file", "directory", "playlist")):
    """MPD's list of key: value lines as one dict per entry."""
    found = []
    for k, v in pairs or ():
        if k in starts or not found:
            found.append({})
        found[-1][k] = v
    return found


class Mpd:
    def __init__(self, path, again=2.0):
        self.path, self.again, self.sock, self.next_try = str(path), again, None, 0.0
        self.waiting, self.buffer, self.unsent, self.pairs = [], b"", b"", []

    @property
    def there(self):
        return self.sock is not None

    def _connect(self):
        if time.monotonic() < self.next_try:
            return
        self.next_try = time.monotonic() + self.again
        s = socket.socket(socket.AF_UNIX)
        s.setblocking(False)
        try:
            s.connect(self.path)
        except OSError:
            s.close()
            return
        self.sock, self.buffer, self.unsent, self.pairs = s, b"", b"", []
        self.waiting = [None]                       # MPD greets first: "OK MPD 0.24.4"

    def _lost(self):
        if self.sock:
            self.sock.close()
        self.sock, waiting, self.waiting = None, self.waiting, []
        for then in waiting:
            if then:
                then(None)

    def ask(self, words, then=None):
        if not self.sock:
            self._connect()
        if not self.sock:
            if then:
                then(None)
            return
        self.waiting.append(then)
        self.unsent += (" ".join([words[0], *map(quoted, words[1:])]) + "\n").encode()
        self.pump()

    def pump(self):
        if not self.sock:
            return
        try:
            while self.unsent:
                self.unsent = self.unsent[self.sock.send(self.unsent):]
        except BlockingIOError:
            pass
        except OSError:
            return self._lost()
        while self.sock:
            try:
                data = self.sock.recv(65536)
            except BlockingIOError:
                break
            except OSError:
                data = b""
            if not data:
                return self._lost()
            self.buffer += data
            *lines, self.buffer = self.buffer.split(b"\n")
            for line in lines:
                self._line(line.decode("utf-8", "replace"))

    def _line(self, line):
        if line.startswith("OK") or line.startswith("ACK"):
            then = self.waiting.pop(0) if self.waiting else None
            pairs, self.pairs = self.pairs, []
            if then:
                then(None if line.startswith("ACK") else pairs)
        else:
            k, _, v = line.partition(": ")
            self.pairs.append((k, v))
