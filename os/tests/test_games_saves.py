"""Where a game keeps its saves, and bringing along those of a 0.5 card."""
from pathlib import Path
import pytest
from gsgames import saves
from gsgames.saves import bring_over, save_dir
from gsgames.systems import entry

G, S = Path("/data/games"), Path("/data/saves")


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.mark.parametrize("name, game, where", [
    ("SFC9X", "SFC9X/a.zip", "SFC9X"), ("SFC9X", "SFC9X/RPG/a.zip", "SFC9X/RPG"), ("GPSP", "MGBA/x/y/a.gba", "MGBA/x/y"),
])
def test_saves_follow_subfolders(name, game, where):
    assert save_dir(entry(name), G / game, G, S) == S / where


def test_0_5s_own_path_leads_to_the_same_place(tmp_path):
    """/home/cpi/games is a link to /data/games."""
    g = put(tmp_path / "data/games/MGBA/RPG/a.gba", b"")
    (tmp_path / "home").mkdir()
    (tmp_path / "home/games").symlink_to(tmp_path / "data/games")
    by_home = tmp_path / "home/games/MGBA/RPG/a.gba"
    for game in (g, by_home):
        assert save_dir(entry("MGBA"), game, tmp_path / "data/games", S) == S / "MGBA/RPG"


def test_saves_follow_the_other_folders(tmp_path):
    """D.E.O.T.'s folder GBA: another save than a game of the same name in MGBA has."""
    put(tmp_path / "data/games/GBA/RPG/a.gba", b"")
    (tmp_path / "home").mkdir()
    (tmp_path / "home/games").symlink_to(tmp_path / "data/games")
    for games in ("data/games", "home/games"):
        assert save_dir(entry("MGBA"), tmp_path / games / "GBA/RPG/a.gba", tmp_path / "data/games", S) == S / "GBA/RPG"
    assert save_dir(entry("SFC9X"), tmp_path / "data/games/GBA/RPG/a.gba", tmp_path / "data/games", S) == S / "SFC9X"


def test_deots_save_beside_the_game_is_brought_over(tmp_path):
    game = put(tmp_path / "games/GBA/a.gba", b"game")
    put(tmp_path / "games/GBA/a.srm", b"hero")
    where = save_dir(entry("GPSP"), game, tmp_path / "games", tmp_path / "saves")
    assert bring_over(game, where) == [tmp_path / "saves/GBA/a.srm"]


def test_a_game_from_elsewhere_still_has_a_place():
    assert save_dir(entry("SFC9X"), Path("/tmp/a.zip"), G, S) == S / "SFC9X"


def test_old_save_is_brought_over(tmp_path):
    game, new = put(tmp_path / "games/a [b1].gba", b"game"), tmp_path / "saves"
    old = put(tmp_path / "games/a [b1].srm", b"hero level 9")
    clock = put(tmp_path / "games/a [b1].rtc", b"noon")
    put(tmp_path / "games/a [b1].state", b"of another version")
    assert bring_over(game, new) == [new / "a [b1].srm", new / "a [b1].rtc"]
    assert (new / old.name).read_bytes() == b"hero level 9" == old.read_bytes() and (new / clock.name).exists()
    assert sorted(p.name for p in new.iterdir()) == ["a [b1].rtc", "a [b1].srm"]


def test_old_save_of_the_standalone_gpsp(tmp_path):
    game = put(tmp_path / "games/a.gba", b"game")
    put(tmp_path / "games/a.sav", b"0.5 kept it beside the game")
    bring_over(game, tmp_path / "saves")
    assert (tmp_path / "saves/a.sav").read_bytes() == b"0.5 kept it beside the game"


def test_old_save_of_gpsp_in_retroarch(tmp_path):
    """0.5's gpSP wrote <game>.sav in RetroArch too. Today's looks for <game>.srm."""
    game, new = put(tmp_path / "games/a.GBA", b"game"), tmp_path / "saves"
    put(tmp_path / "games/a.sav", b"old")
    assert bring_over(game, new) == [new / "a.sav", new / "a.srm"] and (new / "a.srm").read_bytes() == b"old"
    (new / "a.srm").write_bytes(b"newer")
    assert bring_over(game, new) == [] and (new / "a.srm").read_bytes() == b"newer"


def test_mgbas_own_save_comes_before_gpsps(tmp_path):
    game, new = put(tmp_path / "games/a.gba", b"game"), tmp_path / "saves"
    put(tmp_path / "games/a.sav", b"of gpSP")
    put(tmp_path / "games/a.srm", b"of mGBA")
    bring_over(game, new)
    assert (new / "a.srm").read_bytes() == b"of mGBA" and (new / "a.sav").read_bytes() == b"of gpSP"


def test_newer_save_is_never_replaced(tmp_path):
    game, new = put(tmp_path / "games/a.gba", b"game"), put(tmp_path / "saves/a.srm", b"new")
    put(tmp_path / "games/a.srm", b"old")
    assert bring_over(game, new.parent) == [] and new.read_bytes() == b"new"


def test_the_game_of_another_name_is_left_alone(tmp_path):
    put(tmp_path / "games/b.srm", b"other")
    assert bring_over(put(tmp_path / "games/a.gba", b""), tmp_path / "saves") == []


def test_mames_own_folder(tmp_path):
    game, new = put(tmp_path / "games/robby.zip", b""), tmp_path / "saves"
    put(tmp_path / "games/mame2003-plus/nvram/robby.nv", b"old scores")
    put(tmp_path / "games/mame2003-plus/hi/other.hi", b"x")
    put(new / "mame2003-plus/hi/other.hi", b"newer")
    assert bring_over(game, new) == [new / "mame2003-plus/nvram/robby.nv"]
    assert (new / "mame2003-plus/hi/other.hi").read_bytes() == b"newer"


def test_power_cut_while_copying(tmp_path, monkeypatch):
    game, new = put(tmp_path / "games/a.gba", b"game"), tmp_path / "saves"
    put(tmp_path / "games/a.srm", b"precious")

    def cut(*_):
        raise KeyboardInterrupt
    monkeypatch.setattr(saves.os, "replace", cut)
    with pytest.raises(KeyboardInterrupt):
        bring_over(game, new)
    assert not (new / "a.srm").exists()
    monkeypatch.undo()
    assert bring_over(game, new) == [new / "a.srm"]
    assert [p.name for p in new.iterdir()] == ["a.srm"] and (new / "a.srm").read_bytes() == b"precious"


def test_a_card_that_cannot_be_written_does_not_stop_the_game(tmp_path, monkeypatch):
    game = put(tmp_path / "games/a.gba", b"game")
    put(tmp_path / "games/a.srm", b"precious")

    def full(*_):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(saves.os, "replace", full)
    assert bring_over(game, tmp_path / "saves") == []
