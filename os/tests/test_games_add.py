"""Stage 4b part 3: "Add games here", a folder in the games share where a dropped file is put where it belongs
(os/games/gsgames/add.py)."""
import zipfile
from pathlib import Path

import pytest

from gsgames import add


def zipped(path, members):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    return path


def dropped(tmp_path, name, data=b"x"):
    f = tmp_path / "games" / add.DROP / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    return f


# ---- Task 1: what a dropped file is and where it goes
def test_endings_of_one_console_have_one_home():
    assert add.HOMES["gba"] == "MGBA" and add.HOMES["sfc"] == "SFC9X" and add.HOMES["nes"] == "NESTOPIA"
    assert add.HOMES["md"] == "GGEAR" and add.HOMES["pbp"] == "PCSX"
    assert not set(add.UNSURE) & set(add.HOMES)


@pytest.mark.parametrize("name, kind, to", [
    ("Chrono Trigger.sfc", "rom", "games/SFC9X"), ("pokemon.GBA", "rom", "games/MGBA"),
    ("jelpi.p8.png", "p8", "home/.lexaloffle/pico-8/carts"), ("jelpi.p8", "p8", "home/.lexaloffle/pico-8/carts"),
    ("cat.tic", "tic", "games/TIC-80"), ("Robo.love", "love", "games/Love2D"), ("no-909.love", "no909", "games/No.909")])
def test_files_are_known_by_their_names(tmp_path, name, kind, to):
    p = add.place(dropped(tmp_path, name), tmp_path, tmp_path / "home")
    assert (p.kind, p.to) == (kind, tmp_path / to)


def test_the_pico8_zip_is_known_by_its_name_and_inside(tmp_path):
    f = zipped(tmp_path / "games" / add.DROP / "pico-8_0.2.7_raspi.zip", {"pico-8/pico8_dyn": b"elf", "pico-8/pico8.dat": b"d"})
    p = add.place(f, tmp_path, tmp_path / "home")
    assert (p.kind, p.to, p.what) == ("pico8", tmp_path / "games/PICO-8/pico-8", "PICO-8 0.2.7")


def test_a_zip_named_like_pico8_without_pico8_inside_is_not_pico8(tmp_path):
    f = zipped(tmp_path / "games" / add.DROP / "pico-8_0.2.7_raspi.zip", {"readme.txt": b"no"})
    assert isinstance(add.place(f, tmp_path, tmp_path / "home"), str)


def test_a_zip_of_roms_of_one_console_goes_to_its_folder(tmp_path):
    f = zipped(tmp_path / "games" / add.DROP / "gameboy.zip", {"a.gba": b"1", "b.gb": b"2"})
    p = add.place(f, tmp_path, tmp_path / "home")
    assert (p.kind, p.to, p.what) == ("roms-zip", tmp_path / "games/MGBA", "MGBA")


@pytest.mark.parametrize("name, says", [("game.bin", ("MGBA", "PicoDrive", "PCSX")), ("disc.iso", ("PicoDrive",)),
                                        ("set.7z", ("mupen64",)), ("readme.pdf", ()), ("mame.zip", ())])
def test_unsure_and_unknown_files_get_a_reason(tmp_path, name, says):
    f = zipped(tmp_path / "games" / add.DROP / name, {"pacman.rom": b"1", "pacman.6e": b"2"}) if name == "mame.zip" else dropped(tmp_path, name)
    reason = add.place(f, tmp_path, tmp_path / "home")
    assert isinstance(reason, str) and name in reason
    assert all(s in reason for s in says)


def test_the_drop_folders_own_files_are_ours():
    assert add.ours(add.README) and add.ours(add.NOT_SORTED) and not add.ours("x.gba")


# ---- Task 2: sorting the folder
import os
import time

NOW = 1_000_000.0


def aged(f, seconds=60):
    os.utime(f, (NOW - seconds, NOW - seconds))
    return f


def drop(tmp_path, name, data=b"x", age=60):
    return aged(dropped(tmp_path, name, data), age)


def sort(tmp_path):
    return add.sort(tmp_path / "games" / add.DROP, tmp_path, tmp_path / "home", NOW)


def left(tmp_path):
    return sorted(p.name for p in (tmp_path / "games" / add.DROP).iterdir())


def test_prepare_makes_the_folder_and_its_read_me(tmp_path):
    folder = tmp_path / "games" / add.DROP
    add.prepare(folder)
    text = (folder / add.README).read_bytes()
    assert b"pico-8_..._raspi.zip" in text and b"\r\n" in text and b"\n\n" not in text.replace(b"\r\n", b"")


def test_prepare_puts_back_a_changed_read_me(tmp_path):
    folder = tmp_path / "games" / add.DROP
    add.prepare(folder)
    (folder / add.README).write_text("mine")
    add.prepare(folder)
    assert b"PICO-8" in (folder / add.README).read_bytes()


def test_a_rom_moves_to_its_folder(tmp_path):
    drop(tmp_path, "Chrono Trigger.sfc")
    assert sort(tmp_path) == (["1 game added to SFC9X"], 0)
    assert (tmp_path / "games/SFC9X/Chrono Trigger.sfc").read_bytes() == b"x" and left(tmp_path) == []


def test_several_roms_make_one_sentence(tmp_path):
    for n in ("a.gba", "b.gba", "c.gb"):
        drop(tmp_path, n)
    assert sort(tmp_path)[0] == ["3 games added to MGBA"]


def test_a_file_still_arriving_is_left_alone(tmp_path):
    drop(tmp_path, "a.gba", age=1)
    assert sort(tmp_path) == ([], 1)
    assert left(tmp_path) == ["a.gba"]


def test_the_same_rom_again_is_just_removed(tmp_path):
    (tmp_path / "games/MGBA").mkdir(parents=True)
    (tmp_path / "games/MGBA/a.gba").write_bytes(b"x")
    drop(tmp_path, "a.gba")
    assert sort(tmp_path) == ([], 0)
    assert left(tmp_path) == [] and not (tmp_path / "games/MGBA/.Trash").exists()


def test_a_changed_rom_puts_the_old_one_in_the_trash(tmp_path):
    (tmp_path / "games/MGBA").mkdir(parents=True)
    (tmp_path / "games/MGBA/a.gba").write_bytes(b"old")
    drop(tmp_path, "a.gba", b"new")
    sort(tmp_path)
    assert (tmp_path / "games/MGBA/a.gba").read_bytes() == b"new"
    assert (tmp_path / "games/MGBA/.Trash/a.gba").read_bytes() == b"old"


def pico8_zip(tmp_path, version="0.2.7", members=None):
    f = zipped(tmp_path / "games" / add.DROP / ("pico-8_%s_raspi.zip" % version),
               members or {"pico-8/pico8_dyn": b"new", "pico-8/pico-8.txt": b"PICO-8 v%s\n" % version.encode()})
    return aged(f)


def old_pico8(tmp_path, text=b"====== PICO-8 v0.2.4c ======\n"):
    old = tmp_path / "games/PICO-8/pico-8"
    old.mkdir(parents=True)
    (old / "pico8_dyn").write_bytes(b"old")
    if text:
        (old / "pico-8.txt").write_bytes(text)
    return old


def test_pico8_is_replaced_and_the_old_one_kept(tmp_path):
    old_pico8(tmp_path)
    pico8_zip(tmp_path)
    assert sort(tmp_path) == (["PICO-8 0.2.7 added"], 0)
    assert (tmp_path / "games/PICO-8/pico-8/pico8_dyn").read_bytes() == b"new"
    assert (tmp_path / "games/PICO-8/pico-8-0.2.4c-old/pico8_dyn").read_bytes() == b"old"
    assert left(tmp_path) == []


def test_an_old_pico8_without_a_version_is_kept_as_pico_8_old(tmp_path):
    old_pico8(tmp_path, text=None)
    pico8_zip(tmp_path)
    sort(tmp_path)
    assert (tmp_path / "games/PICO-8/pico-8-old/pico8_dyn").read_bytes() == b"old"


def test_the_same_pico8_again_changes_nothing(tmp_path):
    old_pico8(tmp_path, b"PICO-8 v0.2.7\n")
    pico8_zip(tmp_path)
    assert sort(tmp_path) == (["PICO-8 0.2.7 is already here"], 0)
    assert (tmp_path / "games/PICO-8/pico-8/pico8_dyn").read_bytes() == b"old" and left(tmp_path) == []


def test_pico8_on_a_new_card(tmp_path):
    pico8_zip(tmp_path)
    sort(tmp_path)
    assert (tmp_path / "games/PICO-8/pico-8/pico8_dyn").read_bytes() == b"new"


def test_a_bad_pico8_zip_leaves_pico8_as_it_was(tmp_path):
    old_pico8(tmp_path)
    pico8_zip(tmp_path, members={"pico-8/pico8_dyn": b"new", "pico-8/../../evil": b"e"})
    assert sort(tmp_path) == ([], 0)
    assert (tmp_path / "games/PICO-8/pico-8/pico8_dyn").read_bytes() == b"old"
    assert not (tmp_path / "games/evil").exists() and not (tmp_path / "evil").exists()
    assert left(tmp_path) == [add.NOT_SORTED, "pico-8_0.2.7_raspi.zip"]
    assert "pico-8_0.2.7_raspi.zip" in (tmp_path / "games" / add.DROP / add.NOT_SORTED).read_text()


def test_a_zip_of_roms_is_unpacked_and_removed(tmp_path):
    aged(zipped(tmp_path / "games" / add.DROP / "gb.zip", {"a.gba": b"1", "inner/b.gb": b"2"}))
    assert sort(tmp_path)[0] == ["2 games added to MGBA"]
    assert (tmp_path / "games/MGBA/a.gba").read_bytes() == b"1" and (tmp_path / "games/MGBA/b.gb").read_bytes() == b"2"
    assert left(tmp_path) == []


def test_a_rom_dropped_again_is_not_read_whole(tmp_path, monkeypatch):
    (tmp_path / "games/PCSX").mkdir(parents=True)
    (tmp_path / "games/PCSX/a.pbp").write_bytes(b"x")
    drop(tmp_path, "a.pbp")
    monkeypatch.setattr(Path, "read_bytes", lambda self: (_ for _ in ()).throw(MemoryError("a 700 MB disc")))
    sort(tmp_path)
    assert left(tmp_path) == []


def test_a_zip_of_roms_is_not_read_whole(tmp_path, monkeypatch):
    aged(zipped(tmp_path / "games" / add.DROP / "gb.zip", {"a.gba": b"1"}))
    monkeypatch.setattr(zipfile.ZipFile, "read", lambda *a: (_ for _ in ()).throw(MemoryError("a 700 MB disc")))
    assert sort(tmp_path)[0] == ["1 game added to MGBA"]
    assert sorted(p.name for p in (tmp_path / "games/MGBA").iterdir()) == ["a.gba"]      # nothing half-made beside it


def test_carts_go_to_their_places(tmp_path):
    drop(tmp_path, "jelpi.p8.png")
    drop(tmp_path, "cat.tic")
    assert sorted(sort(tmp_path)[0]) == ["1 game added to PICO-8", "1 game added to TIC-80"]
    assert (tmp_path / "home/.lexaloffle/pico-8/carts/jelpi.p8.png").exists() and (tmp_path / "games/TIC-80/cat.tic").exists()


def test_what_cannot_be_placed_stays_with_its_reason(tmp_path):
    drop(tmp_path, "game.bin")
    sort(tmp_path)
    sort(tmp_path)
    note = (tmp_path / "games" / add.DROP / add.NOT_SORTED).read_bytes()
    assert left(tmp_path) == [add.NOT_SORTED, "game.bin"] and note.count(b"game.bin") == 1 and b"\r\n" in note


def test_not_sorted_is_removed_when_nothing_is_left(tmp_path):
    f = drop(tmp_path, "game.bin")
    sort(tmp_path)
    f.unlink()
    sort(tmp_path)
    assert left(tmp_path) == []


def test_the_read_me_is_never_sorted(tmp_path):
    add.prepare(tmp_path / "games" / add.DROP)
    aged(tmp_path / "games" / add.DROP / add.README)
    assert sort(tmp_path) == ([], 0) and left(tmp_path) == [add.README]


def test_the_note_is_not_written_again_when_it_is_the_same(tmp_path):
    """gs-add starts when the folder changes: a note written again would start it again, and again."""
    drop(tmp_path, "game.bin")
    sort(tmp_path)
    note = tmp_path / "games" / add.DROP / add.NOT_SORTED
    aged(note, 100)
    sort(tmp_path)
    assert note.stat().st_mtime == NOW - 100


# ---- Task 3: gs-add runs by itself
class Clock:
    def __init__(self, now=NOW):
        self.now, self.slept = now, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def run(tmp_path, clock, **kw):
    return add.main([], data=tmp_path, home=tmp_path / "home", news=tmp_path / "run/news", sleep=kw.get("sleep", clock.sleep), clock=clock)


def test_gs_add_writes_the_news(tmp_path):
    drop(tmp_path, "a.gba")
    assert run(tmp_path, Clock()) == 0
    assert (tmp_path / "run/news").read_text() == "1 game added to MGBA\n"
    assert (tmp_path / "games" / add.DROP / add.README).exists()


def test_gs_add_waits_for_files_still_arriving(tmp_path):
    drop(tmp_path, "a.gba", age=1)
    clock = Clock()
    run(tmp_path, clock)
    assert clock.slept == [5] and (tmp_path / "games/MGBA/a.gba").exists()


def test_a_file_dated_after_the_clock_is_sorted_once_it_stays_the_same(tmp_path):
    f = dropped(tmp_path, "a.gba")
    os.utime(f, (NOW + 3600, NOW + 3600))           # copied on a PC; the GameShell's clock is behind (no network)
    clock = Clock()
    run(tmp_path, clock)
    assert clock.slept == [5] and (tmp_path / "games/MGBA/a.gba").exists()


def test_gs_add_gives_up_after_ten_minutes(tmp_path):
    f, clock = drop(tmp_path, "a.gba", age=0), Clock()

    def still_copying(seconds):
        clock.sleep(seconds)
        os.utime(f, (clock.now, clock.now))
    assert run(tmp_path, clock, sleep=still_copying) == 0
    assert 600 <= clock.now - NOW <= 610 and f.exists()


def test_gs_add_without_the_games_part_does_nothing(tmp_path):
    assert add.main([], data=tmp_path / "data", home=tmp_path / "home", news=tmp_path / "news") == 0
    assert not (tmp_path / "data").exists() and not (tmp_path / "news").exists()


# ---- Task 4: the GameShell tells where to drop
def test_the_hint_names_the_address_when_tinycloud_is_on():
    assert add.hint("PICO-8", "pico-8_..._raspi.zip", {"on": True, "address": "192.168.1.117"}) == \
        "PICO-8 is not here yet. Drop pico-8_..._raspi.zip into \\\\192.168.1.117\\games\\Add games here"


@pytest.mark.parametrize("cloud", [{"on": False, "address": "192.168.1.117"}, {"on": True, "address": None}, None])
def test_the_hint_says_how_when_tinycloud_is_off(cloud):
    assert add.hint("No.909", "no-909.love", cloud) == ("No.909 is not here yet. Turn on TinyCloud and drop no-909.love into "
                                                        "games\\Add games here, or put the card in a PC and drop it there.")


def test_pico8_and_no909_name_the_file_to_drop():
    from gsgames.apps import APPS
    assert APPS["pico8"].drop == "pico-8_..._raspi.zip" and APPS["no909"].drop == "no-909.love"
    assert APPS["planet-busters"].drop == ""


def test_the_version_is_read_from_pico8s_own_manual(tmp_path):
    """The Raspberry Pi zip has pico-8_manual.txt, whose first lines say "PICO-8 v0.2.7" (seen on the owner's copy)."""
    old_pico8(tmp_path, text=None)
    (tmp_path / "games/PICO-8/pico-8/pico-8_manual.txt").write_bytes(b"===\n    PICO-8 v0.2.6b\n    https://www.pico-8.com\n")
    pico8_zip(tmp_path, members={"pico-8/pico8_dyn": b"new", "pico-8/pico-8_manual.txt": b"PICO-8 v0.2.7\n"})
    assert sort(tmp_path) == (["PICO-8 0.2.7 added"], 0)
    assert (tmp_path / "games/PICO-8/pico-8-0.2.6b-old/pico8_dyn").read_bytes() == b"old"
