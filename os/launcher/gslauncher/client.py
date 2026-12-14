"""Talks to the helper, and never waits for it: the picture has to keep moving."""
import json
import logging
import socket
import time

log = logging.getLogger("launcher")
NOT_THERE = "This is not possible at the moment."


class Client:
    def __init__(self, path, again=2.0):
        self.path, self.again, self.sock = str(path), again, None
        self.number, self.waiting, self.buffer, self.unsent, self.next_try = 0, {}, b"", b"", 0.0
        self.news = []
        self._connect()

    def _connect(self):
        self.next_try = time.monotonic() + self.again
        s = socket.socket(socket.AF_UNIX)
        s.setblocking(False)
        try:
            s.connect(self.path)
        except OSError:
            s.close()
            return
        self.sock, self.buffer, self.unsent = s, b"", b""
        self.news.append({"event": "connected"})

    def _lost(self):
        if self.sock:
            self.sock.close()
        self.sock = None
        waiting, self.waiting = self.waiting, {}
        for then in waiting.values():
            then({"ok": False, "error": NOT_THERE})

    def ask(self, do, then=None, **args):
        """then(answer) is called later, from events()."""
        if not self.sock:
            if then:
                then({"ok": False, "error": NOT_THERE})
            return
        self.number += 1
        if then:
            self.waiting[self.number] = then
        self.unsent += json.dumps({"id": self.number, "do": do, **args}).encode() + b"\n"
        self._send()

    def _send(self):
        try:
            while self.unsent:
                self.unsent = self.unsent[self.sock.send(self.unsent):]
        except BlockingIOError:
            pass
        except OSError:
            self._lost()

    def files(self):
        """What to watch for answers."""
        return [self.sock] if self.sock else []

    def events(self):
        """What happened since the last time. Answers go to those who asked."""
        if not self.sock:
            if time.monotonic() >= self.next_try:
                self._connect()
            if not self.sock:
                return []
        self._send()
        found, self.news = self.news, []
        while self.sock:
            try:
                data = self.sock.recv(65536)
            except BlockingIOError:
                break
            except OSError:
                data = b""
            if not data:
                self._lost()
                break
            self.buffer += data
            *lines, self.buffer = self.buffer.split(b"\n")
            for l in lines:
                try:
                    a = json.loads(l)
                except ValueError:
                    continue
                if "event" in a:
                    found.append(a)
                elif (then := self.waiting.pop(a.pop("id", None), None)):
                    then(a)
        return found
