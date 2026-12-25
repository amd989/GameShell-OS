"""Home from folders: ours and the user's, with the names and kinds of entries of ClockworkOS 0.5."""
import re
import os

import pytest

from conftest import SRC
from gslauncher import menu
from gsgames.systems import ENTRIES


@pytest.fixture
def folders(tmp_path):
    ours, users = tmp_path / "ours", tmp_path / "users"
    for name, page in (("10_Settings", "settings"), ("20_Retro Games", "retro"), ("30_RetroArch", "retroarch"), ("90_Reload UI", "reload"), ("99_PowerOFF", "power")):
        put(ours / (name + ".page"), page)
    users.mkdir()
    return ours, users


def put(path, text="", mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode())
    path.chmod(mode)
    return path


def names(folders):
    return [e.name for e in menu.read(folders)]


def test_order_and_names(folders):
    assert names(folders) == ["Settings", "Retro Games", "RetroArch", "Reload UI", "PowerOFF"]
    put(folders[1] / "31_CaveStory.sh"), put(folders[1] / "21_Indie Games/02_Planet-Busters/Planet-Busters.sh"), put(folders[1] / "NoNumber.sh")
    assert names(folders) == ["Settings", "Retro Games", "Indie Games", "RetroArch", "CaveStory", "Reload UI", "NoNumber", "PowerOFF"]


def test_kinds(folders):
    u = folders[1]
    put(u / "31_CaveStory.sh"), put(u / "32_Doom/Doom.sh"), put(u / "33_Tools/01_One.sh"), put(u / "34_NES/action.config", "ROM=/home/cpi/games/NESTOPIA\nROM_SO=x_libretro.so\nEXT=nes\n")
    put(u / "35_Other/readme.txt"), put(u / "notes.txt"), put(u / ".hidden.sh")
    kinds = {e.name: e.kind for e in menu.read(folders)}
    assert {k: kinds[k] for k in ("Settings", "CaveStory", "Doom", "Tools", "NES", "Other")} == {
        "Settings": "page", "CaveStory": "program", "Doom": "program", "Tools": "folder", "NES": "emulator", "Other": "folder"}
    assert "notes.txt" not in kinds and "notes" not in kinds and ".hidden" not in kinds
    tools = next(e for e in menu.read(folders) if e.name == "Tools")
    assert [e.name for e in menu.read([tools.path])] == ["One"]


def test_built_in_entries_win(folders):
    put(folders[1] / "10_Settings/Settings.sh"), put(folders[1] / "99_PowerOFF.page", "settings")
    assert names(folders) == ["Settings", "Retro Games", "RetroArch", "Reload UI", "PowerOFF"]
    assert next(e for e in menu.read(folders) if e.name == "Settings").kind == "page"


def test_a_page_comes_only_from_us(folders):
    put(folders[1] / "50_Mine.page", "settings")
    assert "Mine" not in names(folders)


def test_the_users_retro_games_go_into_ours(folders):
    put(folders[1] / "20_Retro Games/40_Vectrex/action.config", "ROM=/home/cpi/games/VECTREX\nROM_SO=/home/cpi/apps/emulators/vecx_libretro.so\nEXT=vec,bin\nLAUNCHER=retroarch -L\n")
    put(folders[1] / "20_Retro Games/30_MGBA/action.config", "ROM=/home/cpi/games/MGBA\nROM_SO=x\nEXT=gba\n")
    assert names(folders).count("Retro Games") == 1
    all_of_them = menu.systems(folders[1])
    assert [e.name for e, _ in all_of_them] == [e.name for e in ENTRIES] + ["Vectrex"]


# ---- action.config
def config(tmp_path, text):
    return menu.emulator(put(tmp_path / "40_My System/action.config", text).parent)


def test_action_config_of_0_5(tmp_path):
    e = config(tmp_path, "ROM=/home/cpi/games/MAME\nROM_SO=/home/cpi/apps/emulators/mame2003_plus_libretro.so\nEXT=zip\nLAUNCHER=retroarch -L\n"
                         "TITLE=MAME Roms\nEXCLUDE=neogeo.zip\nSO_URL=https://example.org/x.zip\r\n")
    assert (e.name, e.folder, e.types, e.run, e.hide) == ("My System", "MAME", ("zip",), "core:mame2003_plus", ("neogeo.zip",))


@pytest.mark.parametrize("so, launcher, run", [
    ("/home/cpi/apps/emulators/PocketSNES", "", "alone:pocketsnes"), ("/home/cpi/apps/emulators/gpsp/gpsp", "", "alone:gpsp"),
    ("/home/cpi/apps/emulators/.pcsx/pcsx", "", "alone:pcsx"), ("/opt/emu", "nice -n 1", "own:nice -n 1 /opt/emu"), ("", "/opt/my emu.sh", "own:/opt/my emu.sh")])
def test_other_programs(tmp_path, so, launcher, run):
    assert config(tmp_path, "ROM=/data/x\nROM_SO=%s\nLAUNCHER=%s\nEXT=A,b, .c\n" % (so, launcher)).run == run


def test_games_somewhere_else_keep_their_place(tmp_path):
    e = config(tmp_path, "ROM=/media/stick/games/\nROM_SO=x_libretro.so\nEXT=A,b, .c\n")
    assert e.folder == "/media/stick/games" and e.types == ("a", "b", "c")


@pytest.mark.parametrize("text", ["", "ROM=\n", "ROM=/home/cpi/games/X\n", "EXT=zip\n", "ROM=/home/cpi/games/X\nEXT=zip\n", b"\xff\xfe=\xff", "ROM=/x\nROM_SO=a_libretro.so\nEXT=zip\nFILETYPE=dir\n"])
def test_an_action_config_that_says_too_little(tmp_path, text):
    assert config(tmp_path, text) is None


# ---- things that go wrong
def test_a_strange_entry_does_not_stop_the_menu(folders):
    u = folders[1]
    (u / "40_Empty").mkdir()
    (u / "41_Loop").symlink_to(u)
    (u / "42_Gone.sh").symlink_to(u / "nowhere")
    (u / os.fsdecode(b"43_\xff\xfe.sh")).write_text("")
    put(u / "44_Bad/action.config", b"\xff\xff"), put(u / "_.sh"), put(u / "45_.sh"), put(u / "a_b_c.sh")
    found = names(folders)
    assert "PowerOFF" in found and "Gone" not in found and "Bad" not in found


def test_no_folder_of_the_user(folders, tmp_path):
    assert len(menu.read([folders[0], tmp_path / "none"])) == 5
    assert len(menu.systems(tmp_path / "none")) == 15


def test_icons(folders):
    put(folders[1] / "32_Doom/Doom.sh"), put(folders[1] / "32_Doom/Doom.png", "x"), put(folders[1] / "31_CaveStory.sh")
    icons = {e.name: e.icon for e in menu.read(folders)}
    assert icons["Doom"] == str(folders[1] / "32_Doom/Doom.png") and icons["CaveStory"] == "Menu/GameShell/CaveStory.png"


def test_a_launcher_that_hangs_at_every_start_gives_way_to_the_list():
    """Not only one that crashes at once: so many starts fit into the interval, however slowly each of them fails."""
    unit = (SRC / "launcher/files/usr/lib/systemd/system/gs-launcher.service").read_text()
    n = lambda name: int(re.search(r"^%s=(\d+)$" % name, unit, re.M)[1])
    assert n("StartLimitBurst") * (n("TimeoutStartSec") + n("RestartSec") + 5) < n("StartLimitIntervalSec") and "OnFailure=gs-list.service" in unit


def test_app_files_are_entries_of_ours_only(folders):
    put(folders[0] / "31_Cave Story.app", "cavestory\n")
    put(folders[1] / "32_Mine.app", "cavestory\n")
    found = {e.name: e for e in menu.read(folders)}
    assert found["Cave Story"].kind == "app" and found["Cave Story"].path == folders[0] / "31_Cave Story.app"
    assert "Mine" not in found


def test_our_folders_hold_apps_and_take_the_players_folder_of_the_same_name(folders):
    """Indie Games is ours, with .app entries; a player's own 21_Indie Games from 0.5 (Planet-Busters.sh) joins it."""
    put(folders[0] / "21_Indie Games/41_2048.app", "2048\n")
    put(folders[1] / "21_Indie Games/02_Planet-Busters/Planet-Busters.sh")
    indie = next(e for e in menu.read(folders) if e.name == "Indie Games")
    inside = menu.read(menu.inside(indie, folders[1]))
    assert [(e.name, e.kind) for e in inside] == [("Planet-Busters", "program"), ("2048", "app")]


def test_a_players_folder_alone_holds_no_apps(folders):
    put(folders[1] / "70_Mine/01_X.app", "2048\n"), put(folders[1] / "70_Mine/02_Y.sh")
    mine = next(e for e in menu.read(folders) if e.name == "Mine")
    assert [e.name for e in menu.read(menu.inside(mine, folders[1]))] == ["Y"]


# ---- stage 4b: Home as on 0.5
OURS = SRC / "launcher/files/usr/share/gameshell/menu"
SKIN = SRC / "launcher/files/usr/share/gameshell/skins/default"


def test_home_is_in_05s_order():
    assert [e.name for e in menu.read([OURS])] == ["Settings", "Retro Games", "Indie Games", "Warehouse", "RetroArch", "Cave Story", "FreeDM",
                                                   "ChocoDM", "PICO-8", "TIC-80", "Love2D", "Utils", "Reload UI", "Music Player",
                                                   "TinyCloud", "Sleep", "PowerOFF"]


def test_indie_games_and_utils_in_05s_order():
    home = {e.name: e for e in menu.read([OURS])}
    assert [e.name for e in menu.read([home["Indie Games"].path])] == ["Planet-Busters", "OpenTyrian", "No.909", "FloppyBird",
                                                                        "NyanCat", "2048", "Hurrican", "GSPLauncher"]
    assert [e.name for e in menu.read([home["Utils"].path])] == ["DinguxCommander"]
    assert all(e.kind == "app" for name in ("Indie Games", "Utils") for e in menu.read([home[name].path]))


def test_chocodm_and_love2d_are_05s_lists():
    home = {e.name: e for e in menu.read([OURS])}
    choco, love = menu.emulator(home["ChocoDM"].path), menu.emulator(home["Love2D"].path)
    assert (choco.folder, choco.types, choco.run) == ("ChocoDM", ("wad",), "own:chocolate-doom -iwad")
    assert (love.folder, love.types, love.run) == ("Love2D", ("love",), "own:love")


def test_entries_in_a_folder_have_their_icons_in_its_folder_of_the_skin(folders):
    """As 0.5's skin has them: Menu/GameShell/21_Indie Games/2048.png."""
    put(folders[0] / "21_Indie Games/41_2048.app", "2048\n")
    indie = next(e for e in menu.read(folders) if e.name == "Indie Games")
    assert [e.icon for e in menu.read(menu.inside(indie, folders[1]), indie.path.name + "/")] == ["Menu/GameShell/21_Indie Games/2048.png"]


def test_every_entry_of_ours_has_an_icon():
    def walk(folder, inner=""):
        for e in menu.read([folder], inner):
            yield e
            if e.kind == "folder":
                yield from walk(e.path, e.path.name + "/")
    lacking = [e.name for e in walk(OURS) if not (e.icon.startswith("/") or (SKIN / e.icon).is_file())]
    assert lacking == []
