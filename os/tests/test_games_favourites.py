"""Favourites, the trash, and what may lie beside a game."""
import os

import pytest

from gsgames import scan
from gsgames.favourites import Favourites
from gsgames.systems import entry

MGBA = entry("MGBA")


def test_add_remove_list(tmp_path):
    f = Favourites(tmp_path / "x/favourites.json")
    f.add("MGBA", "b.gba"), f.add("MGBA", "sub/a.gba"), f.add("MGBA", "b.gba"), f.add("MAME", "c.zip")
    assert f.list("MGBA") == ["sub/a.gba", "b.gba"] and f.has("MGBA", "sub/a.gba") and not f.has("GPSP", "b.gba")
    f.remove("MGBA", "b.gba"), f.remove("MGBA", "never there")
    assert Favourites(tmp_path / "x/favourites.json").list("MGBA") == ["sub/a.gba"]


@pytest.mark.parametrize("bad", [b"", b"{", b"[]", b'{"MGBA": "b.gba"}', b'{"MGBA": [1, null]}', b"\xff"])
def test_a_damaged_file_is_an_empty_one(tmp_path, bad):
    (tmp_path / "f.json").write_bytes(bad)
    f = Favourites(tmp_path / "f.json")
    assert f.list("MGBA") == []
    f.add("MGBA", "a.gba")
    assert Favourites(tmp_path / "f.json").list("MGBA") == ["a.gba"]


def test_power_cut_while_saving(tmp_path, monkeypatch):
    f = Favourites(tmp_path / "f.json")
    f.add("MGBA", "a.gba")
    def cut(*a): raise KeyboardInterrupt
    monkeypatch.setattr(os, "replace", cut)
    with pytest.raises(KeyboardInterrupt):
        f.add("MGBA", "b.gba")
    assert Favourites(tmp_path / "f.json").list("MGBA") == ["a.gba"]


# ---- beside a game
def test_alias_and_picture(tmp_path):
    for name, what in (("a.gba", b""), ("a.alias", " Super Game \n".encode()), ("A.png", b""), ("b.gba", b""), ("b.jpg", b""), ("c.gba", b""), ("c.alias", b"\xff\xfe"), ("d.alias", b"")):
        (tmp_path / name).write_bytes(what)
    x = scan.extras(tmp_path)
    assert x["a"].alias == "Super Game" and x["a"].picture == tmp_path / "A.png"
    assert x["b"].alias == "" and x["b"].picture == tmp_path / "b.jpg" and x["d"].alias == ""
    assert "�" not in x["c"].alias
    assert scan.extras(tmp_path / "none") == {}


# ---- trash
def test_trash(tmp_path):
    folder = tmp_path / "MGBA"
    (folder / "sub").mkdir(parents=True)
    for text in ("one", "two", "three"):
        (folder / "sub/a b.gba").write_text(text)
        scan.trash(MGBA, folder / "sub/a b.gba", tmp_path)
    assert {p.name: p.read_text() for p in (folder / ".Trash").iterdir()} == {"a b.gba": "one", "a b (2).gba": "two", "a b (3).gba": "three"}
    assert scan.listing(MGBA, tmp_path) == (["sub"], [])            # the trash is not a folder of games
