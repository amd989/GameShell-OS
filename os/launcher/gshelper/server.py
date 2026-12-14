"""The socket. One JSON object in each line: a question {"id": 1, "do": "brightness", "to": 5}, its answer
{"id": 1, "ok": true, "value": 5} or {"id": 1, "ok": false, "error": "a sentence for the player"}, and events for
everybody, {"event": "volume", "value": 4}.

Only commands that a part has registered exist, with arguments of the kind it named. Nothing is ever given to a shell."""
import asyncio
import inspect
import json
import logging
import os
import shutil

log = logging.getLogger("helper")
LONGEST = 64 * 1024                                 # bytes of a question
BEHIND = 1_000_000                                  # bytes that may wait for somebody who does not read them


class Refused(Exception):
    """With a sentence for the player."""


class Int:
    def __init__(self, low, high):
        self.low, self.high = low, high

    def __call__(self, v):
        return type(v) is int and self.low <= v <= self.high


class OneOf:
    def __init__(self, *values):
        self.values = values

    def __call__(self, v):
        return type(v) in (str, int) and v in self.values


class Text:
    def __init__(self, longest):
        self.longest = longest

    def __call__(self, v):
        return type(v) is str and len(v) <= self.longest and v.isprintable()


def Bool(v):
    return type(v) is bool


def command(name, **kinds):
    def mark(f):
        f.command = (name, kinds)
        return f
    return mark


class Helper:
    def __init__(self, parts):
        self.parts, self.commands, self.clients, self.tasks = parts, {}, set(), set()
        for p in parts:
            p.tell = self.tell
            for _, f in inspect.getmembers(p, callable):
                if hasattr(f, "command"):
                    self.commands[f.command[0]] = (f, f.command[1])

    async def listen(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        self.server = await asyncio.start_unix_server(self._client, str(path), limit=LONGEST)
        try:
            shutil.chown(path, group="cpi")
        except (LookupError, OSError):
            pass                                    # tests, and an image without the user
        os.chmod(path, 0o660)

    def tell(self, event):
        line = json.dumps(event).encode() + b"\n"
        for w in list(self.clients):
            self._write(w, line)

    def _write(self, w, line):
        if w.transport.get_write_buffer_size() > BEHIND:
            self.clients.discard(w)
            w.transport.abort()
        elif not w.is_closing():
            w.write(line)

    def hang_up(self):
        for w in list(self.clients):
            w.transport.abort()

    async def _client(self, r, w):
        self.clients.add(w)
        try:
            while line := await r.readline():
                t = asyncio.create_task(self._serve(line, w))
                self.tasks.add(t)
                t.add_done_callback(self.tasks.discard)
        except (ValueError, OSError):               # a line without an end, or gone
            pass
        finally:
            self.clients.discard(w)
            w.close()
            if not self.clients:
                for p in self.parts:
                    getattr(p, "alone", lambda: None)()

    async def _serve(self, line, w):
        answer = await self.answer(line)
        self._write(w, json.dumps(answer).encode() + b"\n")

    async def answer(self, line):
        number = name = None
        try:
            try:
                q = dict(json.loads(line))
                number, name = q.pop("id", None), q.pop("do", None)
                f, kinds = self.commands[name]
            except (ValueError, TypeError, KeyError):
                raise Refused("That command does not exist.")
            needed = [n for n, p in inspect.signature(f).parameters.items() if p.default is p.empty]
            if any(n not in kinds or not kinds[n](v) for n, v in q.items()) or any(n not in q for n in needed):
                raise Refused("That is not possible.")
            value = f(**q)
            if inspect.isawaitable(value):
                value = await value
            return {"id": number, "ok": True, "value": value}
        except Refused as e:
            return {"id": number, "ok": False, "error": str(e)}
        except Exception:
            log.exception("%s", name)               # never the whole question: a password may be in it
            return {"id": number, "ok": False, "error": "That did not work."}
