"""Stage 6: what D.E.O.T. V2 had on top of ClockworkOS 0.5, added from Settings > Extras."""
import subprocess

import re
import sys

import pytest

from conftest import SRC, VERSIONS
from gsgames import add, apps, extra_start, extras, play as P
from gsgames.scan import listing
from gsgames.systems import ENTRIES
from gslauncher import menu
from test_games_play import dev                                 # noqa: F401


def marked(folder, *ids):
    """A folder of markers, as the packages of these extras bring them."""
    marks = folder / "marks"
    marks.mkdir(exist_ok=True)
    for i in ids:
        (marks / i).touch()
    return marks


# ---- the table
def test_the_table():
    assert [(x.id, x.label) for x in extras.EXTRAS] == [
        ("scummvm", "ScummVM"), ("id", "Heretic, Hexen, Strife"), ("wswan", "WonderSwan"), ("vb", "Virtual Boy (slow)"),
        ("pcsx-rearmed", "PlayStation (RetroArch)"), ("drastic", "Nintendo DS"), ("lowres-nx", "LowRes NX"),
        ("devilutionx", "DevilutionX (Diablo)")]
    assert [x.id for x in extras.EXTRAS if not x.deot] == ["devilutionx"]      # D.E.O.T. V2 did not have it
    ours = {e.name.casefold() for e in ENTRIES}
    assert not ours & {e.name.casefold() for x in extras.EXTRAS for e in x.entries}
    assert [e.name for x in extras.EXTRAS for e in x.entries] == ["SCUMMVM", "id", "Wswan", "Virtual Boy", "PCSX", "Drastic+"]
    assert extras.BY_ID["vb"].package == "gs-extra-vb"


def test_what_is_dropped_goes_into_a_folder_of_that_extra():
    for x in extras.EXTRAS:
        assert set(x.drops.values()) <= set(x.folders), x.id
        assert {e.folder for e in x.entries} <= set(x.folders), x.id


def test_added_means_the_marker_is_there(tmp_path):
    marks = marked(tmp_path)
    assert extras.added(marks) == ()
    marked(tmp_path, "vb", "id", "unknown")
    assert [x.id for x in extras.added(marks)] == ["id", "vb"]
    assert extras.added(tmp_path / "nowhere") == ()


# ---- the small packages
def deb(f, *what):
    return subprocess.run(["dpkg-deb", *what[:1], str(f), *what[1:]], capture_output=True, text=True, check=True).stdout


def test_the_small_packages(tmp_path):
    subprocess.run(["sh", str(SRC / "extras/build.sh")], env={"GS_OUT": str(tmp_path), "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)
    version = VERSIONS["EXTRAS_VERSION"]
    small = [x for x in extras.EXTRAS if not x.built]
    assert {f.name for f in tmp_path.iterdir()} == {"%s_%s_all.deb" % (x.package, version) for x in small} and len(small) == 5
    for x in small:
        f = tmp_path / ("%s_%s_all.deb" % (x.package, version))
        assert deb(f, "-f", "Depends").strip() == ", ".join(("gs-games", *x.depends))
        assert not deb(f, "-f", "Recommends").strip()
        assert "./usr/share/gameshell/extras/%s\n" % x.id in deb(f, "-c")


def test_only_the_extras_page_brings_them():
    """Not the image, and no package of ours: an update must not bring what nobody asked for."""
    for script in ("image/build.sh", "games/build.sh", "apps/build.sh", "launcher/build.sh", "base/build.sh"):
        assert "gs-extra" not in (SRC / script).read_text(), script


# ---- the entries in Retro Games
ENTRY = {e.name: e for x in extras.EXTRAS for e in x.entries}
SKIN = SRC / "launcher/files/usr/share/gameshell/skins/default"


def test_added_extras_come_after_0_5s(tmp_path):
    marks = marked(tmp_path, "wswan", "id")
    assert [e.name for e, _ in menu.systems(tmp_path / "Menu", marks)] == [e.name for e in ENTRIES] + ["id", "Wswan"]


def test_the_players_own_entry_comes_back(tmp_path):
    own = tmp_path / "Menu/20_Retro Games/30_PCSX/action.config"
    own.parent.mkdir(parents=True)
    own.write_text("ROM=/home/cpi/games/PCSX\nROM_SO=/home/cpi/apps/emulators/pcsx_rearmed_libretro.so\nEXT=cue\n")
    found = lambda marks: [e.types for e, _ in menu.systems(tmp_path / "Menu", marks) if e.name == "PCSX"]
    assert found(marked(tmp_path)) == [("cue",)]
    assert found(marked(tmp_path, "pcsx-rearmed")) == [ENTRY["PCSX"].types]


def test_every_entry_has_its_icon(tmp_path):
    marks = marked(tmp_path, *extras.BY_ID)
    assert [icon for _, icon in menu.systems(tmp_path / "Menu", marks) if not (SKIN / icon).is_file()] == []
    assert (SKIN / "Menu/GameShell/LowResNX.png").is_file()


def test_devilutionx_icon_is_one_of_the_family():
    # owner, 2026-12-27: DevilutionX's own coloured picture "does not follow the rest": Home's icons are one grey
    import pygame
    icon = pygame.image.load(str(SKIN / "Menu/GameShell/DevilutionX.png"))
    seen = {tuple(icon.get_at((x, y)))[:3] for x in range(80) for y in range(80) if icon.get_at((x, y)).a}
    assert icon.get_size() == (80, 80) and seen == {(83, 83, 83)}
    assert icon.get_at((40, 1)).a == 255 and icon.get_at((8, 40)).a == 0           # the ring, and nothing behind it


def test_dropped_files_of_an_added_extra_are_sorted(tmp_path, monkeypatch):
    assert add.homes(marked(tmp_path))["gba"] == "MGBA" and "ws" not in add.homes(marked(tmp_path))
    marks = marked(tmp_path, "wswan")
    assert add.homes(marks)["ws"] == "WSWAN" and "ws" not in add.homes(tmp_path / "none")
    monkeypatch.setattr(extras, "MARKS", marks)
    p = add.place(tmp_path / "a.WSC", tmp_path, tmp_path / "home")
    assert (p.kind, p.to) == ("rom", tmp_path / "games/WSWAN")
    assert "WSWAN" in add.place(tmp_path / "a.7z", tmp_path, tmp_path / "home")


def test_diablos_files_go_to_devilutionx_once_it_is_added(tmp_path, monkeypatch):
    assert "mpq" not in add.homes(marked(tmp_path))
    monkeypatch.setattr(extras, "MARKS", marked(tmp_path, "devilutionx"))
    p = add.place(tmp_path / "DIABDAT.MPQ", tmp_path, tmp_path / "home")
    assert (p.kind, p.to) == ("rom", tmp_path / "games/DevilutionX")


def test_a_missing_program_names_the_extras_page(dev, tmp_path, monkeypatch):
    monkeypatch.setattr(extra_start, "GAMES", tmp_path / "nothing")
    for name, game in (("Wswan", "WSWAN/a.ws"), ("id", "id/heretic.wad")):
        r = P.play(ENTRY[name], dev.game(game), dev.home, dev.data)
        assert not r.ok and r.message.endswith("It can be added again in Settings, Extras."), r.message


def test_a_core_of_an_extra_runs_as_every_core(dev):
    (dev.tmp / "cores/mednafen_wswan_libretro.so").touch()
    assert P.play(ENTRY["Wswan"], dev.game("WSWAN/a.ws"), dev.home, dev.data).ok
    assert (dev.data / "saves/WSWAN").is_dir()


# ---- Heretic, Hexen and Strife
@pytest.fixture
def ids(tmp_path, monkeypatch):
    """Starts a file of games/id, with its programs there; other files lie beside it."""
    (tmp_path / "bin").mkdir()
    for n in ("heretic", "hexen", "strife"):
        (tmp_path / "bin" / ("chocolate-" + n)).touch()
    monkeypatch.setattr(extra_start, "GAMES", tmp_path / "bin")
    monkeypatch.setattr(apps, "SETTINGS", SRC / "games/files/usr/share/gameshell/apps")
    folder = tmp_path / "games/id"
    folder.mkdir(parents=True)

    def start(name, *beside):
        for n in (name, *beside):
            (folder / n).touch()
        return extra_start.start("id", folder / name, tmp_path / "home", tmp_path, tmp_path / "saves/id")
    start.folder, start.programs, start.home = folder, tmp_path / "bin", tmp_path / "home"
    return start


@pytest.mark.parametrize("name, program", [("heretic.wad", "heretic"), ("HERETIC1.WAD", "heretic"), ("hexen.wad", "hexen"),
                                           ("strife1.wad", "strife")])
def test_the_program_comes_from_the_name(ids, tmp_path, name, program):
    s = ids(name)
    assert s.argv == [str(ids.programs / ("chocolate-" + program)), "-iwad", str(ids.folder / name), "-savedir", str(tmp_path / "saves/id")]


def test_strifes_demo_is_not_for_this_program(ids):
    with pytest.raises(P.CannotStart, match="The demo of Strife does not run in this program. It plays the full game, strife1.wad, version 1.2 or later."):
        ids("STRIFE0.WAD")


def test_hexens_second_part_needs_the_first(ids):
    with pytest.raises(P.CannotStart, match="hexdd.wad needs hexen.wad beside it."):
        ids("hexdd.wad")
    argv = ids("HEXDD.WAD", "Hexen.wad").argv
    assert argv[0].endswith("chocolate-hexen") and argv[1:5] == ["-iwad", str(ids.folder / "Hexen.wad"), "-file", str(ids.folder / "HEXDD.WAD")]


def test_another_wad_says_which_are_expected(ids):
    with pytest.raises(P.CannotStart) as x:
        ids("doom2.wad")
    assert str(x.value) == "This entry plays Heretic, Hexen and Strife. The file's name has to begin with heretic, hexen or strife."


def test_the_voices_of_strife_are_no_game(ids, tmp_path):
    ids("strife1.wad", "voices.wad")
    assert listing(ENTRY["id"], tmp_path / "games") == ([], ["strife1.wad"])


def keys(home, name):
    text = (home / ".local/share/chocolate-doom" / name).read_text()
    return {k: int(v) for k, v in re.findall(r"^(\w+)\s+(\d+)$", text, re.M)}


def test_the_keypads_keys(ids):
    ids("heretic.wad")
    base = {"key_fire": 36, "key_use": 37, "key_strafe": 22}
    assert keys(ids.home, "heretic.cfg") == {**base, "key_speed": 23, "key_useartifact": 28, "key_invleft": 21, "key_invright": 24}
    assert keys(ids.home, "hexen.cfg") == {**base, "key_jump": 23, "joyb_speed": 29, "key_useartifact": 28, "key_invleft": 21, "key_invright": 24}
    assert keys(ids.home, "strife.cfg") == {**base, "key_jump": 23, "joyb_speed": 29, "key_invUse": 28, "key_invLeft": 21, "key_invRight": 24, "key_invDrop": 38}
    for n in ("heretic", "hexen"):                              # weapons as in FreeDM: Shift+A back, Shift+B on
        assert keys(ids.home, "chocolate-%s.cfg" % n) == {"fullscreen": 1, "key_map_toggle": 57, "key_prevweapon": 35, "key_nextweapon": 38}
    assert keys(ids.home, "chocolate-strife.cfg") == {"fullscreen": 1, "key_map_toggle": 57, "key_nextweapon": 35}


def test_the_players_own_keys_stay(ids):
    f = ids.home / ".local/share/chocolate-doom/hexen.cfg"
    f.parent.mkdir(parents=True)
    f.write_text("key_fire 57\n")
    ids("hexen.wad")
    assert f.read_text() == "key_fire 57\n"


# ---- Drastic+
def test_drastic_is_the_players_own_copy(tmp_path):
    game, home = tmp_path / "games/NDS/a.nds", tmp_path / "home"
    game.parent.mkdir(parents=True), game.touch()
    start = lambda: extra_start.start("drastic", game, home, tmp_path, tmp_path / "saves/NDS")
    with pytest.raises(P.CannotStart) as x:
        start()
    assert str(x.value) == "DraStic cannot be included. Copy your own drastic folder, all of it, to games/NDS/drastic on the GAMES drive."
    for folder in (tmp_path / "games/NDS/drastic", home / "apps/emulators/drastic"):        # the second one wins
        folder.mkdir(parents=True), (folder / "drastic").touch()
        s = start()
        assert (s.argv, s.cwd, s.fallback) == ([str(folder / "drastic"), str(game)], folder, "cage")
    assert listing(ENTRY["Drastic+"], tmp_path / "games") == ([], ["a.nds"])


@pytest.mark.parametrize("ends, starts", [("sys.exit(1)", 2), ("time.sleep(0.5); sys.exit(1)", 1), ("pass", 1)])
def test_drastic_is_started_again_inside_cage(dev, tmp_path, monkeypatch, ends, starts):
    monkeypatch.setattr(P, "QUICK", 0.4)
    folder, log = dev.home / "apps/emulators/drastic", tmp_path / "starts"
    folder.mkdir(parents=True)
    (folder / "drastic").write_text("#!%s\nimport os, sys, time\nopen(%r, 'a').write(os.getcwd() + chr(10))\n%s\n" % (sys.executable, str(log), ends))
    (folder / "drastic").chmod(0o755)
    caged = []
    monkeypatch.setattr(P, "_caged", lambda argv, env: caged.append(argv) or (argv, env))
    P.play(ENTRY["Drastic+"], dev.game("NDS/a.nds"), dev.home, dev.data)
    assert log.read_text().splitlines() == [str(folder)] * starts and len(caged) == starts - 1
