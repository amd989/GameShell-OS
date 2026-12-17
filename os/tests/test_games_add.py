"""Stage 4b part 3: "Add games here", a folder in the games share where a dropped file is put where it belongs
(os/games/gsgames/add.py)."""
import zipfile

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
