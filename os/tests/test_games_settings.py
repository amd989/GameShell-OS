"""RetroArch's settings, checked with Debian's RetroArch itself: what it writes back is what it understood."""
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
import pytest
from conftest import SRC
from gsgames import settings
from gsgames.settings import LAYOUTS, layout, run_config, set_layout, user_config

TEMPLATE = SRC / "games/files/usr/share/gameshell/retroarch.cfg"
KEPT = {"input_exit_emulator": "escape", "input_menu_toggle": "backspace"}
# the keypad's keys, as RetroArch calls them
KEYPAD = {"up", "down", "left", "right", "j", "k", "u", "i", "enter", "space", "escape", "h", "y", "o", "l",
          "backspace", "add", "subtract", "home", "end", "pageup", "pagedown"}


def read_cfg(path):
    return dict(re.findall(r'^(\w+) = "(.*)"$', Path(path).read_text(), re.M))


def through_retroarch(tmp, *appended):
    """Starts RetroArch with our template, without screen or sound; it saves all its settings when it ends."""
    cfg, quiet = tmp / "retroarch.cfg", tmp / "quiet.cfg"
    cfg.write_text(TEMPLATE.read_text())
    quiet.write_text("".join('%s_driver = "null"\n' % d for d in ("video", "audio", "input", "input_joypad")))
    with open(quiet, "a") as f:     # with no screen at all, RetroArch only ends by itself from its first-start page
        f.write('rgui_show_start_screen = "true"\n')
    add = "|".join([str(quiet), *map(str, appended)])
    subprocess.run(["timeout", "-s", "TERM", "4", "retroarch", "--menu", "--config", cfg, "--appendconfig", add],
                   env={"HOME": str(tmp), "PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL, capture_output=True)
    return read_cfg(cfg)


@pytest.fixture(scope="module")
def understood(tmp_path_factory):
    got = through_retroarch(tmp_path_factory.mktemp("ra"))
    assert len(got) > 500, "RetroArch did not write its settings"
    return got


def test_no_button_is_a_shortcut_by_accident(understood):
    keys = {k: v for k, v in understood.items() if k.startswith("input_") and v in KEYPAD and not re.search(r"player\d", k)}
    assert keys == KEPT


def test_buttons_of_the_first_player(understood):
    want = dict(up="up", down="down", left="left", right="right", start="enter", select="space", l="h", r="l", l2="y", r2="o",
                **LAYOUTS["xbox"])
    assert {k: understood["input_player1_" + k] for k in want} == want


def test_no_other_player_gets_our_buttons(understood):
    assert [k for k, v in understood.items() if re.match(r"input_player([2-9]|1\d)_", k) and v in KEYPAD] == []


@pytest.mark.parametrize("key, value", [
    ("audio_device", "default"), ("audio_latency", "64"), ("audio_out_rate", "48000"), ("audio_resampler", "nearest"),
    ("video_smooth", "true"), ("aspect_ratio_index", "0"), ("autosave_interval", "10"), ("savestate_auto_save", "false"),
    ("sort_savestates_enable", "true"), ("sort_savefiles_enable", "false"), ("config_save_on_exit", "true"), ("menu_driver", "rgui"),
    ("video_shader_enable", "true"),        # off, RetroArch hides "Load Preset"; without a preset nothing is drawn differently
    ("quit_press_twice", "false"), ("menu_unified_controls", "true"), ("video_font_size", "12.000000"),
    ("menu_show_online_updater", "false"), ("menu_show_core_updater", "false"), ("libretro_info_path", "/usr/share/libretro/info"),
    ("libretro_directory", "/usr/lib/arm-linux-gnueabihf/libretro"),
])
def test_understood_by_retroarch(understood, key, value):
    assert understood[key].rstrip("/") == value


def test_screen_and_keypad_without_a_desktop():
    ours = read_cfg(TEMPLATE)
    assert (ours["video_driver"], ours["video_context_driver"], ours["input_driver"], ours["audio_driver"]) == ("gl", "kms", "udev", "alsathread")


def test_settings_of_one_game(tmp_path):
    saves, states, bios = tmp_path / "RPG #1 (best)", tmp_path / "st é", tmp_path / "bios"
    for d in (saves, states, bios):
        d.mkdir()
    one = tmp_path / "one.cfg"
    one.write_text(run_config(saves, states, bios, "snes"))
    got = through_retroarch(tmp_path, one)
    folders = [got[k + "_directory"].replace("~", str(tmp_path), 1) for k in ("savefile", "savestate", "system")]
    assert folders == [str(saves), str(states), str(bios)]
    assert {k: got["input_player1_" + k] for k in "abxy"} == LAYOUTS["snes"] == dict(a="k", b="j", x="i", y="u")


def test_layout_is_0_5s_until_chosen(tmp_path):
    assert layout(tmp_path) == "xbox"
    set_layout(tmp_path, "snes")
    assert layout(tmp_path) == "snes"
    (tmp_path / ".config/gameshell/buttons").write_text("\x00\x00")     # cut short by a power cut
    assert layout(tmp_path) == "xbox"


def test_users_own_settings_are_kept(tmp_path):
    mine = user_config(tmp_path, TEMPLATE)
    assert mine == tmp_path / ".config/retroarch/retroarch.cfg" and mine.read_text() == TEMPLATE.read_text()
    mine.write_text('video_smooth = "false"\n')
    assert user_config(tmp_path, TEMPLATE).read_text() == 'video_smooth = "false"\n'


def test_empty_settings_after_a_power_cut_are_replaced(tmp_path):
    mine = user_config(tmp_path, TEMPLATE)
    mine.write_bytes(b"")
    assert user_config(tmp_path, TEMPLATE).read_text() == TEMPLATE.read_text()


def test_one_place_decides_about_sound():
    conf = (SRC / "games/files/etc/asound.conf").read_text()
    r = subprocess.run(["grep", "-c", "^pcm.!default", "-"], input=conf, capture_output=True, text=True)
    assert r.stdout.strip() == "1" and "type pipewire" in conf


def test_volume_keys_belong_to_the_helper(tmp_path):
    """RetroArch would count them a second time. Also when the player's own settings still have them."""
    lines = run_config(tmp_path, tmp_path, tmp_path, "xbox").splitlines()
    assert 'input_volume_up = "nul"' in lines and 'input_volume_down = "nul"' in lines


# ---- effects and filters in RetroArch's menu
@pytest.fixture
def card(tmp_path, monkeypatch):
    """What is installed, and an empty home."""
    links = {}
    for name in ("shaders/GameShell", "filters/video/RetroArch", "filters/audio/RetroArch"):
        links[name] = tmp_path / "usr" / name.replace("/", "-")
        links[name].mkdir(parents=True)
        (links[name] / "one").touch()
    assert list(settings.LINKS) == list(links)
    monkeypatch.setattr(settings, "LINKS", links)
    (tmp_path / "home").mkdir()
    return tmp_path / "home"


def test_effects_and_filters_are_offered(card):
    for _ in range(2):
        settings.offer(card)
        for name, target in settings.LINKS.items():
            at = card / ".config/retroarch" / name
            assert at.is_symlink() and at.resolve() == target.resolve() and (at / "one").exists()


def test_the_installed_folder_is_the_one_we_fill():
    assert str(settings.LINKS["shaders/GameShell"]) == "/usr/share/gameshell/shaders" and (SRC / "games/files/usr/share/gameshell/shaders/Sharp.glslp").exists()
    assert "/usr/lib/arm-linux-gnueabihf/retroarch/filters/video" == str(settings.LINKS["filters/video/RetroArch"])


def test_what_is_not_installed_is_not_offered(card, monkeypatch):
    monkeypatch.setitem(settings.LINKS, "filters/video/RetroArch", card / "nowhere")
    settings.offer(card)
    assert sorted(f.name for f in (card / ".config/retroarch").rglob("*") if f.is_symlink()) == ["GameShell", "RetroArch"]


@pytest.mark.parametrize("kind", ["folder", "file", "link", "broken link"])
def test_the_players_own_of_that_name_stays(card, kind):
    at = card / ".config/retroarch/shaders/GameShell"
    at.parent.mkdir(parents=True)
    if kind == "folder":
        at.mkdir()
        (at / "mine.glslp").write_text("mine")
    elif kind == "file":
        at.write_text("mine")
    else:
        at.symlink_to(card if kind == "link" else card / "nowhere")
    before = at.lstat()
    settings.offer(card)
    assert (at.lstat().st_ino, at.lstat().st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
    assert (card / ".config/retroarch/filters/video/RetroArch").is_symlink()


def test_a_folder_that_cannot_be_written_stops_nothing(card, capsys):
    (card / ".config/retroarch").mkdir(parents=True)
    (card / ".config/retroarch/shaders").write_text("not a folder")
    settings.offer(card)
    assert (card / ".config/retroarch/filters/audio/RetroArch").is_symlink() and "GameShell" in capsys.readouterr().out


def test_no_setting_is_written(card):
    mine = user_config(card, TEMPLATE)
    before = mine.read_bytes()
    settings.offer(card)
    assert mine.read_bytes() == before


# ---- Settings > Restore RetroArch
WHEN = datetime(2026, 12, 24, 13, 10, 59)


@pytest.fixture
def used(tmp_path):
    """A home after some weeks."""
    files = {"retroarch.cfg": 'video_driver = "broken"', "retroarch-core-options.cfg": "old", "config/mGBA/a game.glslp": "effect", "config/remaps/mGBA/mGBA.rmp": "keys",
             "content_history.lpl": "list", "cheats/one.cht": "cheat", "playlists/mine.lpl": "mine", "states/mGBA/a.state": "state", "saves/a.srm": "save", "shaders/mine.glslp": "mine"}
    for name, text in files.items():
        f = tmp_path / ".config/retroarch" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    set_layout(tmp_path, "snes")
    return tmp_path


def contents(folder):
    return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob("*") if f.is_file()}


def test_restore_moves_what_can_break_a_picture(used):
    before = contents(used)
    to = settings.restore(used, WHEN)
    assert to == used / ".config/retroarch/before/2026-12-24 13.10"
    gone = {k for k in before if re.match(r"\.config/retroarch/(retroarch\.cfg|retroarch-core-options\.cfg|config/)", k)}
    assert len(gone) == 4 and contents(to) == {k.removeprefix(".config/retroarch/"): before[k] for k in gone}
    assert {k: v for k, v in contents(used).items() if "/before/" not in k} == {k: v for k, v in before.items() if k not in gone}
    assert layout(used) == "snes"


def test_after_restore_ours_are_written(used):
    settings.restore(used, WHEN)
    assert user_config(used, TEMPLATE).read_text() == TEMPLATE.read_text()


def test_twice_in_a_minute_keeps_both(used):
    """Or when the clock was set back."""
    first = settings.restore(used, WHEN)
    user_config(used, TEMPLATE)
    second = settings.restore(used, WHEN)
    assert second.name == first.name + " (2)" and "broken" in (first / "retroarch.cfg").read_text() and (second / "retroarch.cfg").read_text() == TEMPLATE.read_text()


def test_the_guides_way_back(used):
    """Restore, RetroArch used since then, and now the old settings are wanted again after all."""
    old = {k: v for k, v in contents(used / ".config/retroarch").items() if not k.startswith("before/")}
    first = settings.restore(used, WHEN)
    user_config(used, TEMPLATE)
    (used / ".config/retroarch/config/mGBA").mkdir(parents=True)
    (used / ".config/retroarch/config/mGBA/mGBA.opt").write_text("new")
    settings.restore(used, WHEN)                    # "choose Restore RetroArch once more", then the command
    guide = Path("/docs/guide.md").read_text()
    line, = [l for l in guide.splitlines() if l.startswith("mv ~/.config/retroarch/before/")]
    r = subprocess.run(["bash", "-c", line.replace("2026-12-24 13.10", first.name)], env={"HOME": str(used), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert {k: v for k, v in contents(used / ".config/retroarch").items() if not k.startswith("before/")} == old


def test_nothing_to_restore(tmp_path):
    assert settings.restore(tmp_path, WHEN) is None and not (tmp_path / ".config").exists()


def test_a_power_cut_in_the_middle(used, monkeypatch):
    """The settings file goes last: as long as it is there, a second Restore finishes the first."""
    real, done = os.rename, []

    def rename(a, b):
        if done:
            raise OSError("no power")
        done.append(a)
        real(a, b)
    monkeypatch.setattr(settings.os, "rename", rename)
    with pytest.raises(OSError):
        settings.restore(used, WHEN)
    monkeypatch.undo()
    assert (used / ".config/retroarch/retroarch.cfg").exists()
    settings.restore(used, WHEN)
    assert not any((used / ".config/retroarch" / n).exists() for n in ("retroarch.cfg", "retroarch-core-options.cfg", "config"))
