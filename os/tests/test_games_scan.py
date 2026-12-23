"""The fifteen systems, and finding their games on the card."""
import os
from pathlib import Path
import pytest
from gsbase import card
from gsgames.scan import count, listing, trash
from gsgames.systems import ENTRIES, emulator, entry, locate

DESIGN = Path("/docs/superpowers/specs/2026-12-12-gameshell-os-design.md")


def table_in_design():
    part = DESIGN.read_text().split("**Retro Games** (names")[1].split("In each list:")[0]
    rows = [[c.strip() for c in l.strip("|").split("|")] for l in part.splitlines() if l.startswith("|")][2:]
    return [(r[0], set(r[3].split(" (")[0].split())) for r in rows]


def files(folder, *names):
    folder.mkdir(parents=True, exist_ok=True)
    for n in names:
        (folder / n).write_bytes(b"x")


def test_the_designs_table():
    assert len(table_in_design()) == 15
    assert [(e.name, set(e.types)) for e in ENTRIES] == table_in_design()


def test_every_folder_is_made_on_the_card():
    assert {e.folder for e in ENTRIES} == set(card.SYSTEMS)


def test_unknown_entry():
    with pytest.raises(KeyError):
        entry("Dreamcast")


@pytest.mark.parametrize("name, game, what", [
    ("GPSP", "a.GBC", "core:gambatte"), ("GPSP", "a.gb", "core:gambatte"), ("GPSP", "a.gbx", "core:mgba"),
    ("GPSP", "a.gba", "core:gpsp"), ("GGEAR", "a.md", "core:picodrive"), ("GGEAR", "a.gg", "core:gearsystem"),
    ("gpSP+", "a.gba", "alone:gpsp"), ("MGBA", "a.gb", "core:mgba"),
])
def test_which_emulator(name, game, what):
    assert emulator(entry(name), Path(game)) == what


def test_listing_ignores_case_and_junk(tmp_path):
    files(tmp_path / "MGBA", "B.GBA", "a.gba", "._a.gba", ".hidden", "a.srm", "a.state", "Thumbs.db", "gba")
    (tmp_path / "MGBA/.Trashes").mkdir()
    assert listing(entry("MGBA"), tmp_path) == ([], ["a.gba", "B.GBA"])


def test_neogeo_is_hidden(tmp_path):
    files(tmp_path / "MAME", "neogeo.zip", "NeoGeo.zip", "robby.zip")
    assert listing(entry("MAME"), tmp_path) == ([], ["robby.zip"])


def test_subfolders(tmp_path):
    files(tmp_path / "SFC9X", "top.sfc")
    files(tmp_path / "SFC9X/RPG/Old", "deep.zip")
    files(tmp_path / "SFC9X/RPG", "x.zip")
    e = entry("SFC9X")
    assert listing(e, tmp_path) == (["RPG"], ["top.sfc"])
    assert listing(e, tmp_path, "RPG") == (["Old"], ["x.zip"])
    assert listing(e, tmp_path, "RPG/Old") == ([], ["deep.zip"])


@pytest.mark.parametrize("sub", ["..", "../..", "RPG/../..", "/etc"])
def test_no_way_out_of_the_folder(tmp_path, sub):
    files(tmp_path / "SFC9X/RPG")
    with pytest.raises(ValueError):
        listing(entry("SFC9X"), tmp_path, sub)


def test_missing_folder_is_empty_not_an_error(tmp_path):
    assert listing(entry("LYNX"), tmp_path) == ([], [])


def test_damaged_folder_does_not_hide_the_others(tmp_path, monkeypatch):
    files(tmp_path / "MGBA", "a.gba")
    real = os.scandir

    def broken(p):
        if "LYNX" in str(p):
            raise OSError(5, "Input/output error")
        return real(p)
    monkeypatch.setattr(os, "scandir", broken)
    assert listing(entry("LYNX"), tmp_path) == ([], []) and listing(entry("MGBA"), tmp_path) == ([], ["a.gba"])


def test_saves_mame_keeps_next_to_its_games_are_not_a_folder_of_games(tmp_path):
    files(tmp_path / "MAME/mame2003-plus/nvram", "robby.nv")
    assert listing(entry("MAME"), tmp_path) == ([], [])


# ---- D.E.O.T. V2 sorted some games into other folders
def test_the_other_folders_are_listed_first(tmp_path):
    files(tmp_path / "MGBA", "a.gba"), files(tmp_path / "MGBA/RPG", "b.gba"), files(tmp_path / "GBA", "c.gba"), files(tmp_path / "GB", "d.gb")
    assert listing(entry("MGBA"), tmp_path) == ([":GBA", ":GB", "RPG"], ["a.gba"])
    assert listing(entry("MGBA"), tmp_path, ":GBA") == ([], ["c.gba"]) and count(entry("MGBA"), tmp_path) == 4
    assert listing(entry("MGBA"), tmp_path, "RPG") == ([], ["b.gba"])


def test_they_are_listed_without_0_5s_folder_too(tmp_path):
    files(tmp_path / "MegaDrive/RPG", "a.bin")
    assert listing(entry("PicoDrive+"), tmp_path) == ([":MegaDrive"], [])
    assert listing(entry("PicoDrive+"), tmp_path, ":MegaDrive/RPG") == ([], ["a.bin"])


def test_without_them_nothing_changes(tmp_path):
    files(tmp_path / "MGBA", "a.gba"), files(tmp_path / "GBC")
    assert listing(entry("MGBA"), tmp_path) == ([":GBC"], ["a.gba"])
    assert listing(entry("gpSP+"), tmp_path) == ([], ["a.gba"])


def test_which_entries_look_elsewhere():
    assert {e.name: e.also for e in ENTRIES if e.also} == {
        "MGBA": ("GBA", "GB", "GBC", "GPSP"), "GPSP": ("GBA", "GB", "GBC", "GPSP"), "gpSP+": ("GBA", "GPSP"), "PicoDrive+": ("MegaDrive",)}


@pytest.mark.parametrize("sub", [":SFC9X", ":..", ":GBA/../..", ":/etc", ":GBA//etc", ":"])
def test_no_way_out_through_them(tmp_path, sub):
    with pytest.raises(ValueError):
        listing(entry("MGBA"), tmp_path, sub)
    with pytest.raises(ValueError):
        locate(entry("MGBA"), tmp_path, sub)


def test_a_deleted_game_goes_to_the_trash_of_its_own_folder(tmp_path):
    files(tmp_path / "GBA/RPG", "a.gba"), files(tmp_path / "MGBA", "a.gba")
    assert trash(entry("MGBA"), locate(entry("MGBA"), tmp_path, ":GBA/RPG/a.gba"), tmp_path) == tmp_path / "GBA/.Trash/a.gba"
    assert (tmp_path / "MGBA/a.gba").exists() and not (tmp_path / "MGBA/.Trash").exists()
