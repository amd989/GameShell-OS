"""The plain list: what it shows, what keys do, and that nothing typed during a game reaches it."""
import os
import pty
import threading
import time
import pytest
from gsgames import screen, settings
from gsgames.screen import Action, Model, fit, keys, loop


def files(folder, *names):
    folder.mkdir(parents=True, exist_ok=True)
    for n in names:
        (folder / n).write_bytes(b"")


@pytest.fixture
def m(tmp_path):
    files(tmp_path / "games/MGBA", "a.gba", "b.gba", "c.gb")
    files(tmp_path / "games/MGBA/RPG", "long quest.gba")
    files(tmp_path / "games/SFC9X", *("game %02d.sfc" % i for i in range(60)))
    return Model(tmp_path / "games", tmp_path / "home")


def go(m, label):
    """Moves to the line that contains this."""
    for _ in range(100):
        if label in chosen(m):
            return
        m.key("down")
    raise AssertionError("%s is not in %s" % (label, m.lines(30, 53)))


def chosen(m):
    return next(l for l in m.lines(30, 53) if l.startswith(">"))


def test_first_page(m):
    text = "\n".join(m.lines(30, 53))
    names = [l.strip("> ").split("  ")[0] for l in m.lines(30, 53)[2:]]
    assert names[:15] == ["MAME", "NESTOPIA", "SFC9X", "PocketSNES+", "MGBA", "GPSP", "gpSP+", "PicoDrive+", "GGEAR", "Coleco",
                          "LYNX", "mupen64+", "Fuse", "UAE+", "Pcsx+"]
    for l in ("RetroArch", "Buttons", "Hardware test", "Switch off"):
        assert l in text
    go(m, "MGBA")
    assert chosen(m).split()[-1] == "4"         # games, with those in subfolders


def test_start_a_game(m, tmp_path):
    go(m, "MGBA")
    assert m.key("j") is None
    assert [l[2:].strip() for l in m.lines(30, 53)[2:6]] == ["RPG/", "a.gba", "b.gba", "c.gb"]
    go(m, "b.gba")
    a = m.key("enter")
    assert (a.kind, a.entry.name, a.path) == ("play", "MGBA", tmp_path / "games/MGBA/b.gba")


def test_subfolder_and_back(m, tmp_path):
    go(m, "MGBA"); m.key("j"); go(m, "RPG"); m.key("j")
    assert m.key("j").path == tmp_path / "games/MGBA/RPG/long quest.gba"
    m.key("k")
    assert "RPG/" in chosen(m)
    m.key("escape")
    assert "MGBA" in chosen(m)
    assert m.key("escape") is None and "MGBA" in chosen(m)      # nothing further back


def test_the_other_folders_of_a_system(m, tmp_path):
    files(tmp_path / "games/GBA", "z.gba")
    go(m, "MGBA"); m.key("j")
    assert m.lines(30, 53)[2][2:].strip() == "GBA/"
    m.key("j")
    assert m.lines(30, 53)[0].startswith("MGBA/GBA") and m.key("j").path == tmp_path / "games/GBA/z.gba"


def test_place_is_kept_after_a_game(m):
    go(m, "SFC9X"); m.key("j"); go(m, "game 41")
    before = m.lines(30, 53)
    assert m.key("j").kind == "play"
    m.refresh()
    assert m.lines(30, 53) == before


def test_jump_a_page(m):
    go(m, "SFC9X"); m.key("j")
    shown = len(m.lines(12, 53)) - 2
    m.key("right")
    assert "game %02d" % shown in next(l for l in m.lines(12, 53) if l.startswith(">"))
    m.key("left"); m.key("left")
    assert "game 00" in chosen(m)
    m.key("up")
    assert "game 59" in chosen(m)               # round the corner


def test_other_actions(m):
    for label, kind in (("RetroArch", "retroarch"), ("Hardware test", "test"), ("Switch off", "off")):
        go(m, label)
        assert m.key("j") == Action(kind)


def test_empty_system_says_where_to_put_games(m):
    go(m, "LYNX"); m.key("j")
    text = " ".join(" ".join(m.lines(30, 53)).split())
    assert "games/LYNX" in text and "lnx" in text
    assert m.key("j") is None


def test_list_got_shorter_meanwhile(m, tmp_path):
    go(m, "MGBA"); m.key("j"); go(m, "c.gb")
    (tmp_path / "games/MGBA/c.gb").unlink()
    m.refresh()
    assert "b.gba" in chosen(m)


def test_switching_the_layout_swaps_a_and_b(m, tmp_path):
    go(m, "Buttons")
    assert "xbox" in chosen(m)
    assert m.key("j") is None and "snes" in chosen(m)
    assert settings.layout(tmp_path / "home") == "snes"
    again = Model(tmp_path / "games", tmp_path / "home")
    go(again, "MGBA")
    again.key("j")                              # now it is "back": still on the first page
    assert "MGBA" in chosen(again)
    again.key("k")
    assert "RPG/" in chosen(again)
    again.key("j")
    assert "MGBA" in chosen(again)


def test_message_is_shown_until_a_key(m):
    m.message = "Some Game did not run. Failed to load content of a rather long kind that needs two lines at least."
    lines = m.lines(30, 53)
    assert "Failed to load" in " ".join(lines) and all(len(l) <= 53 for l in lines)
    assert m.key("down") is None
    assert "MAME" in chosen(m) and "Failed" not in " ".join(m.lines(30, 53))


def test_long_names_fit():
    assert fit("é" * 40, 40) == "é" * 40                 # an accent is not a letter of its own
    assert len(fit("x" * 41, 40)) == 40 and fit("x" * 41, 40).endswith("..")
    assert fit("bad\x1b[2Jname\n", 40) == "bad?[2Jname?"            # a file name must not draw on the screen
    assert len(fit("漢" * 30, 40)) == 19 + 2                    # these are two letters wide


def test_2000_games(tmp_path):
    files(tmp_path / "games/MGBA", *("%04d.gba" % i for i in range(2000)))
    t = time.process_time()
    Model(tmp_path / "games", tmp_path).lines(30, 53)
    assert time.process_time() - t < 0.1        # the GameShell is about ten times slower than a PC


def test_keys_of_the_console():
    assert keys(b"\x1b[A\x1b[Bj\x1b") == ["up", "down", "j", "escape"]
    assert keys(b"\x1b[C\x1b[D\r \x7f+") == ["right", "left", "enter", "space", "backspace", "add"]
    assert keys(b"\x1b[5~\x1b[1~k") == ["pageup", "home", "k"]


def test_trouble_with_the_card_is_said(tmp_path):
    note = tmp_path / "gs-card.txt"
    m = Model(tmp_path / "games", tmp_path, card=note)
    assert "card" not in " ".join(m.lines(30, 53)).lower()
    note.write_text("the games part has errors; check the card in a PC\n")
    m.refresh()
    assert "errors" in " ".join(m.lines(30, 53)) and all(len(l) <= 53 for l in m.lines(30, 53))
    go(m, "LYNX"); m.key("j")
    assert "errors" in " ".join(m.lines(30, 53))


# ---- with a real terminal
def run(m, act, held=lambda: False):
    """The list on a pseudo terminal. Returns (type, ended, what it drew)."""
    master, tty = pty.openpty()
    drawn, done = [], threading.Event()

    def listen():
        while not done.is_set():
            try:
                drawn.append(os.read(master, 4096))
            except OSError:
                return
    threading.Thread(target=listen, daemon=True).start()

    def work():
        try:
            loop(m, tty, act, held=held)
        except EOFError:
            pass
        done.set()
    threading.Thread(target=work, daemon=True).start()
    time.sleep(0.2)
    return lambda b: (os.write(master, b), time.sleep(0.1)), done, drawn


def test_keys_typed_during_the_game_are_gone(m):
    go(m, "MGBA"); m.key("j"); go(m, "a.gba")
    played = []

    def act(a):
        if a.kind != "play":
            raise EOFError
        played.append(a.path.name)
        type_(b"\x1b[Bjkk\x1b\x1b")             # the player plays
    type_, done, drawn = run(m, act)
    type_(b"j")
    time.sleep(0.4)
    assert played == ["a.gba"] and "a.gba" in chosen(m)
    type_(b"\x1b[B")
    assert "b.gba" in chosen(m)                 # and afterwards it listens again


def test_held_menu_does_not_go_back(m):
    go(m, "MGBA"); m.key("j"); go(m, "a.gba")
    until = [0]

    def act(a):
        until[0] = time.time() + 0.5
    type_, done, drawn = run(m, act, held=lambda: time.time() < until[0])
    type_(b"j")
    for _ in range(3):
        type_(b"\x1b")                          # the kernel repeats a held key
    time.sleep(0.6)
    assert "a.gba" in chosen(m)


def test_the_address_appears_when_wifi_comes_up(tmp_path, monkeypatch):
    monkeypatch.setattr(screen, "IDLE", 0.1)
    now = ["no Wi-Fi"]
    m = Model(tmp_path / "games", tmp_path, title=lambda: "Retro Games   " + now[0])
    looked = []
    monkeypatch.setattr(m, "refresh", lambda: looked.append(1))
    type_, done, drawn = run(m, lambda a: None)
    now[0] = "192.168.7.8"
    time.sleep(0.5)
    assert b"192.168.7.8" in b"".join(drawn) and not looked         # without reading the whole card again


def test_a_broken_page_does_not_end_the_list(m):
    def act(a):
        raise RuntimeError("no such thing")
    type_, done, drawn = run(m, act)
    go(m, "RetroArch")
    type_(b"j")
    time.sleep(0.2)
    assert not done.is_set() and "no such thing" in m.message


def test_terminal_is_put_right(monkeypatch):
    asked = []
    monkeypatch.setattr(screen.fcntl, "ioctl", lambda fd, what, value: asked.append((what, value)))
    master, tty = pty.openpty()
    screen.restore(tty, screen.termios.tcgetattr(tty))
    assert asked == [(0x4B45, 3), (0x4B3A, 0)]  # keyboard: Unicode letters. Screen: text


def test_updates_can_be_fetched_without_the_launcher(m, tmp_path):
    """This list is what is left when the launcher does not run any more. An update may be the cure."""
    assert screen.Action("update") in [r[2] for r in m.rows]
    ran, state = [], tmp_path / "state.json"

    def run(cmd, **k):
        ran.append(cmd)
        state.write_text('{"phase": "done", "percent": 100, "why": "%s", "restart": false}' % why)
    for why, says in (("", "Up to date"), ("offline", "Wi-Fi"), ("half", "again")):
        assert says in screen.update(run, state) and not state.exists()
    # in a unit of its own: the update starts the launcher again, and that ends this list with everything it has started
    assert ran[0][:2] == ["sudo", "systemd-run"] and "--wait" in ran[0] and ran[0][-3:] == ["gs-update", "--tell", "install"]
    assert "again" in screen.update(lambda cmd, **k: None, state)
