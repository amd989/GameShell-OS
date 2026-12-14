"""The helper runs as root, so it only knows a fixed list of commands, and nothing anybody sends may stop it."""
import asyncio
import json
import socket
import threading
import time

import pytest

from gshelper import server
from gshelper.server import Int, OneOf, Refused, Text, command
from gslauncher.client import Client


class Part:
    """Some commands, as the real parts register them."""
    def __init__(self):
        self.level, self.closed = 5, False

    @command("brightness", to=Int(1, 9))
    def brightness(self, to=None):
        self.level = to or self.level
        return self.level

    @command("screen", to=OneOf("on", "off"))
    def screen(self, to):
        return to

    @command("name", to=Text(5))
    async def name(self, to):
        await asyncio.sleep(0.01)
        return to

    @command("no")
    def no(self):
        raise Refused("It is raining.")

    @command("bug")
    def bug(self):
        return 1 / 0

    @command("slow")
    async def slow(self):
        await asyncio.sleep(30)


@pytest.fixture
def helper(tmp_path):
    """Runs in a thread of its own, as it has a process of its own on the device."""
    h = server.Helper([Part()])
    loop, ready = asyncio.new_event_loop(), threading.Event()

    async def main():
        await h.listen(tmp_path / "socket")
        ready.set()
    threading.Thread(target=lambda: (loop.create_task(main()), loop.run_forever()), daemon=True).start()
    assert ready.wait(5)
    h.path, h.loop = tmp_path / "socket", loop
    yield h
    loop.call_soon_threadsafe(loop.stop)


class Raw:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(str(path))
        self.s.settimeout(5)
        self.f = self.s.makefile("rb")

    def send(self, data):
        self.s.sendall(data if isinstance(data, bytes) else json.dumps(data).encode() + b"\n")

    def answer(self):
        return json.loads(self.f.readline())


def test_question_and_answer(helper):
    r = Raw(helper.path)
    r.send({"id": 7, "do": "brightness"})
    assert r.answer() == {"id": 7, "ok": True, "value": 5}
    r.send({"id": 8, "do": "brightness", "to": 9})
    assert r.answer()["value"] == 9
    r.send({"id": 9, "do": "name", "to": "ok"})
    assert r.answer() == {"id": 9, "ok": True, "value": "ok"}


@pytest.mark.parametrize("line", [b"\n", b"{}\n", b"[1]\n", b"7\n", b"\xff\xfe\n", b'{"do":"rm"}\n', b'{"do":["brightness"]}\n',
    b'{"do":"brightness","to":"5; reboot"}\n', b'{"do":"brightness","to":99}\n', b'{"do":"brightness","to":0}\n', b'{"do":"brightness","to":true}\n',
    b'{"do":"brightness","path":"/etc"}\n', b'{"do":"screen"}\n', b'{"do":"screen","to":"dim"}\n', b'{"do":"name","to":"123456"}\n', b'{"do":"name","to":"a\\nb"}\n',
    b'{"do":"brightness","self":1}\n'])
def test_nonsense_is_refused_and_the_next_request_works(helper, line):
    r = Raw(helper.path)
    r.send(line)
    assert r.answer()["ok"] is False
    r.send({"id": 1, "do": "brightness"})
    assert r.answer() == {"id": 1, "ok": True, "value": 5}


def test_a_sentence_for_the_player(helper):
    r = Raw(helper.path)
    r.send({"id": 1, "do": "no"})
    assert r.answer() == {"id": 1, "ok": False, "error": "It is raining."}
    r.send({"id": 2, "do": "bug"})
    a = r.answer()
    assert a["ok"] is False and "division" not in a["error"]


def test_an_endless_line_ends_only_its_sender(helper):
    bad, good = Raw(helper.path), Raw(helper.path)
    try:
        bad.send(b"x" * 3_000_000)
    except OSError:
        pass
    good.send({"id": 1, "do": "brightness"})
    assert good.answer()["ok"]


def test_a_client_that_never_reads_does_not_stop_the_others(helper):
    lazy, good = Raw(helper.path), Raw(helper.path)
    for r in (lazy, good):
        r.send({"id": 0, "do": "brightness"})
        assert r.answer()["ok"]                                 # now the helper knows them both
    for _ in range(50):
        helper.loop.call_soon_threadsafe(helper.tell, {"event": "x", "value": "y" * 100_000})
        assert good.answer()["event"] == "x"
    good.send({"id": 1, "do": "brightness"})
    assert good.answer()["ok"]
    assert len(helper.clients) == 1                             # the other one was hung up on
    assert lazy


def test_a_slow_command_does_not_hold_up_the_next(helper):
    r = Raw(helper.path)
    r.send({"id": 1, "do": "slow"})
    r.send({"id": 2, "do": "brightness"})
    assert r.answer()["id"] == 2


def test_parts_hear_when_nobody_is_there_any_more(helper):
    """A launcher that crashed with the screen off must not leave it off."""
    part = next(iter(helper.parts))
    part.alone = lambda: setattr(part, "closed", True)
    a, b = Raw(helper.path), Raw(helper.path)
    for r in (a, b):
        r.send({"do": "brightness"}), r.answer()
    a.f.close(), a.s.close()
    time.sleep(0.1)
    assert not part.closed
    b.f.close(), b.s.close()
    time.sleep(0.1)
    assert part.closed


def test_socket_is_for_the_owner_and_the_group_only(helper):
    assert helper.path.stat().st_mode & 0o777 == 0o660


# ---- the launcher's side
def until(client, what, seconds=3):
    got, end = [], time.monotonic() + seconds
    while time.monotonic() < end and not what(got):
        got += client.events()
        time.sleep(0.01)
    return got


def test_client_gets_answers_and_events(helper):
    c, said = Client(helper.path), []
    c.ask("brightness", said.append, to=3)
    until(c, lambda _: said)
    assert said == [{"ok": True, "value": 3}]
    helper.loop.call_soon_threadsafe(helper.tell, {"event": "volume", "value": 4})
    assert {"event": "volume", "value": 4} in until(c, lambda got: {"event": "volume", "value": 4} in got)


def test_client_never_waits_without_a_helper(tmp_path):
    c, said = Client(tmp_path / "none"), []
    t = time.monotonic()
    c.ask("brightness", said.append)
    c.events()
    assert time.monotonic() - t < 0.05 and said[0]["ok"] is False and said[0]["error"]


def test_client_comes_back_when_the_helper_does(helper, tmp_path):
    c = Client(helper.path, again=0.05)
    said = []
    c.ask("slow", said.append)
    until(c, lambda _: False, 0.1)
    helper.loop.call_soon_threadsafe(helper.hang_up)            # as if it had crashed
    until(c, lambda _: said)
    assert said[0]["ok"] is False
    time.sleep(0.1)
    assert {"event": "connected"} in until(c, bool)             # so that the launcher asks for everything again
    c.ask("brightness", said.append)
    until(c, lambda _: len(said) == 2)
    assert said[1]["ok"]
