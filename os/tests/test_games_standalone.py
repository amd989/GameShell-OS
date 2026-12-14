"""The five emulators that are programs of their own: their working folder, where they save, how they are started."""
import subprocess
import zipfile
from pathlib import Path
import pytest
from gsgames import standalone as S
from gsgames import play as P
from gsgames.systems import ENTRIES, entry
from test_games_play import dev, Device       # noqa: F401  a card with folders


@pytest.fixture
def programs(tmp_path, monkeypatch):
    """Stand-ins at the places of the real programs."""
    monkeypatch.setattr(S, "PROGRAMS", tmp_path / "programs")
    monkeypatch.setattr(S, "SHARE", tmp_path / "share")
    for p in S.WHERE.values():
        (tmp_path / "programs" / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "programs" / p).write_text("program")
    for f in ("gpsp/open_gba_bios.bin", "gpsp/game_config.txt", "uae4arm/data/x.png"):
        (tmp_path / "share" / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "share" / f).write_text("ours")


def start(dev, name, path):
    e, g = entry(name), dev.game(path)
    target = dev.data / "saves" / g.parent.relative_to(dev.data / "games")
    target.mkdir(parents=True, exist_ok=True)
    return S.start(P.emulator(e, g).split(":")[1], g, dev.home, dev.data, target)


def test_every_entry_has_a_program():
    assert {e.run.split(":")[1] for e in ENTRIES if e.run.startswith("alone:")} == set(S.WHERE)


def test_pocketsnes(dev, programs):
    s = start(dev, "PocketSNES+", "PocketSNES/RPG/a b.zip")
    assert s.argv[-1] == str(dev.data / "games/PocketSNES/RPG/a b.zip")
    assert s.env["GS_SAVE_DIR"] == str(dev.data / "saves/PocketSNES/RPG")
    assert Path(s.env["HOME"]).is_dir() and str(dev.data) not in s.env["HOME"]          # its settings stay when the card changes


def test_gpsp_has_everything_beside_it(dev, programs):
    s = start(dev, "gpSP+", "MGBA/a.gba")
    work = Path(s.argv[0]).parent                                   # it looks for its files where it was started from
    assert (work / "gba_bios.bin").read_text() == "ours" == (work / "game_config.txt").read_text()
    assert s.env["GS_SAVE_DIR"] == str(dev.data / "saves/MGBA") and s.cwd == work


def test_own_bios_wins(dev, programs):
    (dev.data / "bios/GBA_BIOS.BIN").write_text("the player's")
    s = start(dev, "gpSP+", "MGBA/a.gba")
    assert (Path(s.argv[0]).parent / "gba_bios.bin").read_text() == "the player's"
    (dev.data / "bios/GBA_BIOS.BIN").unlink()                       # and taken away again
    s = start(dev, "gpSP+", "MGBA/a.gba")
    assert (Path(s.argv[0]).parent / "gba_bios.bin").read_text() == "ours"


def test_pcsx_saves_end_up_on_the_games_part(dev, programs):
    s = start(dev, "Pcsx+", "PCSX/a.cue")
    assert s.argv[1:] == ["-cdfile", str(dev.data / "games/PCSX/a.cue")]
    dot = Path(s.env["HOME"]) / ".pcsx"
    (dot / "memcards/card1.mcd").write_text("card")
    (dot / "sstates/a.000").write_text("state")
    (dot / "bios/seen").write_text("")
    assert (dev.data / "saves/PCSX/memcards/card1.mcd").read_text() == "card"
    assert (dev.data / "saves/PCSX/sstates/a.000").exists() and (dev.data / "bios/seen").exists()


def test_second_start_keeps_settings(dev, programs):
    for name, path, kept in (("Pcsx+", "PCSX/a.cue", ".pcsx/pcsx.cfg"), ("gpSP+", "MGBA/a.gba", "gpsp.cfg")):
        s = start(dev, name, path)
        f = (Path(s.env["HOME"]) if name == "Pcsx+" else s.cwd) / kept
        f.write_text("changed by the player")
        start(dev, name, path)
        assert f.read_text() == "changed by the player"


def test_dangling_link_is_repaired(dev, programs):
    s = start(dev, "Pcsx+", "PCSX/a.cue")
    link = Path(s.env["HOME"]) / ".pcsx/memcards"
    link.unlink()
    link.symlink_to("/nowhere")
    start(dev, "Pcsx+", "PCSX/a.cue")
    assert link.resolve() == (dev.data / "saves/PCSX/memcards").resolve()


def test_a_folder_in_the_place_of_a_link_is_not_lost(dev, programs):
    s = start(dev, "Pcsx+", "PCSX/a.cue")
    link = Path(s.env["HOME"]) / ".pcsx/memcards"
    link.unlink(); link.mkdir(); (link / "card1.mcd").write_text("made by hand")
    start(dev, "Pcsx+", "PCSX/a.cue")
    assert link.is_symlink() and list(link.parent.glob("memcards.old*/card1.mcd"))


# ---- Nintendo 64
def test_mupen64plus(dev, programs):
    s = start(dev, "mupen64+", "mupen64/RPG/a.z64")
    a = s.argv
    assert a[-1] == str(dev.data / "games/mupen64/RPG/a.z64") and a[a.index("--gfx") + 1] == "mupen64plus-video-rice" and "--fullscreen" in a
    assert "Core[SaveSRAMPath]=%s/" % (dev.data / "saves/mupen64/RPG") in a and "Core[SaveStatePath]=%s/" % (dev.data / "saves/mupen64/RPG") in a
    assert s.temp is None


def packed(dev, path, *names):
    g = dev.data / "games" / path
    g.parent.mkdir(parents=True, exist_ok=True)
    if g.suffix == ".zip":
        with zipfile.ZipFile(g, "w") as z:
            for n in names:
                z.writestr(n, b"rom of " + n.encode())
    else:
        for n in names:
            (g.parent / n).write_bytes(b"rom of " + n.encode())
        subprocess.run(["bsdtar", "--format", "7zip", "-cf", g, *names], cwd=g.parent, check=True)
    return g


@pytest.mark.parametrize("file", ["a b.zip", "a b.7z"])
def test_packed_n64_game_is_unpacked(dev, programs, file):
    g = packed(dev, "mupen64/" + file, "read me.txt", "Some Game (U).n64")
    (dev.data / "saves/mupen64").mkdir(parents=True)
    s = S.start("mupen64plus", g, dev.home, dev.data, dev.data / "saves/mupen64")
    assert Path(s.argv[-1]).read_bytes() == b"rom of Some Game (U).n64" and Path(s.argv[-1]).is_relative_to(s.temp)


def test_unpacked_game_is_removed_afterwards(dev, programs, monkeypatch, tmp_path):
    g = packed(dev, "mupen64/a.zip", "a.z64")
    out = tmp_path / "seen"
    program = S.PROGRAMS / S.WHERE["mupen64plus"]
    program.write_text("#!/bin/sh\nfor a; do :; done\necho \"$a\" > %s; test -s \"$a\"\n" % out)
    program.chmod(0o755)
    assert P.play(entry("mupen64+"), g, dev.home, dev.data).ok
    seen = Path(out.read_text().strip())
    assert seen.name == "a.z64" and not seen.exists() and not seen.parent.exists()


@pytest.mark.parametrize("content", [b"this is no archive", None])
def test_damaged_archive_is_explained(dev, programs, content):
    g = packed(dev, "mupen64/a.zip", "only a text.txt")
    if content:
        g.write_bytes(content)
    r = P.play(entry("mupen64+"), g, dev.home, dev.data)
    assert not r.ok and ("unpack" if content else "no Nintendo 64 game") in r.message


# ---- Amiga
def test_uae_settings_file_and_disk_start_differently(dev, programs):
    disk, conf = start(dev, "UAE+", "UAE/a b.adf"), start(dev, "UAE+", "UAE/a b.uae")
    assert disk.argv[-2:] == ["-0", str(dev.data / "games/UAE/a b.adf")]
    assert "-config=%s" % (dev.data / "games/UAE/a b.uae") in conf.argv
    assert conf.argv.index("key_for_menu=27") > 2               # after the file: the keypad has no F12, which is the default
    assert (disk.cwd / "data/x.png").read_text() == "ours" and (disk.cwd / "conf").is_dir()
    assert (disk.cwd / "savestates").resolve() == (dev.data / "saves/UAE").resolve()
    assert "key_for_menu=27" in disk.argv and "use_gui=no" in disk.argv         # straight into the game; MENU opens its page


def test_kickstart(dev, programs):
    assert "kickstart_rom_file=:AROS" in start(dev, "UAE+", "UAE/a.adf").argv               # the free one, built in
    for f in ("kick31.rom", "Kick13.rom"):
        (dev.data / "bios" / f).touch()
    assert "kickstart_rom_file=%s" % (dev.data / "bios/Kick13.rom") in start(dev, "UAE+", "UAE/a.adf").argv
    assert not [a for a in start(dev, "UAE+", "UAE/a.uae").argv if a.startswith("kickstart")]        # the player's file says which


def test_missing_program_is_explained(dev, monkeypatch, tmp_path):
    monkeypatch.setattr(S, "PROGRAMS", tmp_path / "nothing")
    r = dev.play("Pcsx+", "PCSX/a.cue")
    assert not r.ok and "not installed" in r.message


