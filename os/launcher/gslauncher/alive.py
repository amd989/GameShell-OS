"""Tells systemd that the launcher is there and does not hang. If it does hang, systemd starts it again."""
import os
import socket
import threading
import time
from contextlib import contextmanager


class Alive:
    def __init__(self, env=os.environ, every=5.0):
        self.address, self.every, self.last = env.get("NOTIFY_SOCKET"), every, 0.0

    def _say(self, what):
        if self.address:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
                try:
                    s.sendto(what, self.address.replace("@", "\0", 1))
                except OSError:
                    pass

    def ready(self):
        self._say(b"READY=1")

    def beat(self):
        now = time.monotonic()
        if now - self.last >= self.every:
            self.last = now
            self._say(b"WATCHDOG=1")

    @contextmanager
    def during_a_game(self):
        """The loop stands still while somebody plays."""
        over = threading.Event()

        def run():
            while not over.wait(self.every):
                self._say(b"WATCHDOG=1")
        t = threading.Thread(target=run, daemon=True)
        t.start()
        try:
            yield
        finally:
            over.set()
            t.join()
