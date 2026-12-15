"""An MPD for tests: the text protocol on a Unix socket, with a queue, a library and a player state."""
import os
import socket
import threading


class Mpd:
    def __init__(self, path, library=None):
        self.path, self.library = str(path), library or {}           # {"folder/song.mp3": "Title" or None}
        self.queue, self.state, self.song, self.elapsed, self.version = [], "stop", None, 0.0, 1
        self.heard, self.updates, self.slow, self.clients = [], 0, 0.0, []
        self.later, self.reading = {}, False          # music that an update finds, a fraction of a second later
        self.s = socket.socket(socket.AF_UNIX)
        self.s.bind(self.path)
        self.s.listen()
        threading.Thread(target=self._serve, daemon=True).start()

    def close(self):
        self.s.close()
        for c in self.clients:
            try:
                c.shutdown(2)
            except OSError:
                pass
        try:
            os.unlink(self.path)
        except OSError:
            pass

    def _serve(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            self.clients.append(c)
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c):
        f = c.makefile("rwb", buffering=0)
        f.write(b"OK MPD 0.24.4\n")
        for line in f:
            line = line.decode().rstrip("\n")
            self.heard.append(line)
            word, _, rest = line.partition(" ")
            arg = rest.strip().strip('"').replace('\\"', '"')
            out = getattr(self, "_" + word, None)
            if out is None:
                f.write(b"ACK [5@0] {%s} unknown command\n" % word.encode())
                continue
            try:
                lines = out(arg) or []
            except IndexError:
                f.write(b"ACK [2@0] {%s} Bad song index\n" % word.encode())
                continue
            f.write(("".join("%s: %s\n" % kv for kv in lines) + "OK\n").encode())

    def _status(self, _):
        s = [("volume", "100"), ("playlist", str(self.version)), ("playlistlength", str(len(self.queue))), ("state", self.state)]
        if self.reading:
            s.append(("updating_db", "1"))
        if self.song is not None:
            s += [("song", str(self.song)), ("time", "%d:%d" % (self.elapsed, 200)), ("elapsed", "%.3f" % self.elapsed), ("duration", "200.000")]
        return s

    def _playlistinfo(self, _):
        out = []
        for i, f in enumerate(self.queue):
            out += [("file", f)] + ([("Title", self.library[f])] if self.library.get(f) else []) + [("Pos", str(i)), ("Id", str(i + 1))]
        return out

    def _lsinfo(self, path):
        path = "" if path in ("", "/") else path.strip("/") + "/"
        folders, files = set(), []
        for f in self.library:
            if f.startswith(path):
                rest = f[len(path):]
                if "/" in rest:
                    folders.add(path + rest.split("/")[0])
                else:
                    files.append(f)
        return [("directory", d) for d in sorted(folders)] + [("file", f) for f in files]

    def _add(self, path):
        if path not in self.library:
            raise IndexError
        self.queue.append(path)
        self.version += 1

    def _delete(self, pos):
        del self.queue[int(pos)]
        self.version += 1
        if self.song is not None and self.song >= len(self.queue):
            self.song, self.state = None, "stop"

    def _play(self, pos):
        self.queue[int(pos)]
        self.song, self.state, self.elapsed = int(pos), "play", 0.0

    def _pause(self, _):
        self.state = {"play": "pause", "pause": "play"}.get(self.state, self.state)

    def _stop(self, _):
        self.state = "stop"

    instant = False                                     # nothing new to read: done before anyone asks

    def _update(self, _):
        self.updates += 1
        if self.instant:
            return [("updating_db", "1")]
        self.reading = True

        def done():
            import time
            time.sleep(0.3)
            self.library.update(self.later)
            self.reading = False
        threading.Thread(target=done, daemon=True).start()
        return [("updating_db", "1")]

    def _setvol(self, _):
        pass
