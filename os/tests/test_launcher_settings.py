"""The simple pages of Settings. What each shows and does is in docs/os/classic-launcher.md, section 2."""
import ast
import os
import re

import pygame
import pytest

from conftest import OUT, SRC
from launcher_kit import A, B, DEFAULT, DOWN, LANGS, LEFT, RIGHT, UP, X, Y, make, picture
from gsgames import settings as games_settings
from gsgames.extras import EXTRAS
from gslauncher import bars
from gslauncher.lang import Lang, languages
from gslauncher.page import Entry, IconPage
from gslauncher.pages import about, airplane, brightness, buttons, games, languages as language_page, notification, settings, skins, sound, storage, timezone, wifi
from gslauncher.theme import Theme


@pytest.fixture
def app(tmp_path):
    a = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]))
    a.langs, a.default_skin = LANGS, DEFAULT
    return a


def asked(app, do):
    return [args for d, args in app.helper.asked if d == do]


def labels(app):
    return [r.label for r in app.page.rows]


# ---- the list
def test_settings_list_is_0_5s(app):
    settings.open(app)
    assert labels(app) == ["Airplane Mode", "Power Options", "Power Button", "Speed", "Wi-Fi", "Bluetooth", "Sound Volume", "BackLight Brightness", "Storage", "Timezone",
                           "Languages", "Notification", "Update", "Retroarch cores manager", "Restore RetroArch", "Extras", "About", "Power OFF", "Buttons Layout", "Theme Manager",
                           "Network gateway switch"]


# 0.5's names stay the keys, so its translations keep working. This is what English shows for them.
SHOWN = ["Airplane Mode", "Power Options", "Power Button", "Speed", "Wi-Fi", "Bluetooth", "Volume", "Brightness", "Storage", "Time Zone", "Language", "Notifications", "Update",
         "RetroArch Cores", "Restore RetroArch", "Extras", "About", "Power Off", "Button Layout", "Themes", "Internet Connection"]


def test_settings_reads_well_in_english(app):
    settings.open(app)
    assert [app.tr(l) for l in labels(app)] == SHOWN
    assert sorted(set(labels(app)) - set(Lang(LANGS, "00_English.ini").texts)) == []        # translators find them all


@pytest.mark.parametrize("at", range(len(SHOWN)))
def test_a_page_is_called_what_the_list_calls_it(app, monkeypatch, at):
    settings.open(app)
    app.page.choose(at)
    monkeypatch.setattr(app, "do", lambda *a, **k: None)                                     # the helper has not answered yet
    app.press(A)
    assert app.tr(app.page.title) == SHOWN[at]


def test_a_page_that_cannot_be_loaded(app, monkeypatch):
    def broken(name): raise SyntaxError("as planned")
    monkeypatch.setattr(settings.importlib, "import_module", broken)
    settings.open(app)
    app.press(A)
    assert "did not work" in app.message and app.page is app.home


# ---- sound and light
def test_sound(app):
    app.helper.answers.update(volume=lambda to=None, step=0: {"ok": True, "value": 6 if to is None else to}, headphones=lambda to=None: {"ok": True, "value": bool(to)})
    sound.open(app)
    assert app.page.value == 6
    app.press(RIGHT, RIGHT, RIGHT, RIGHT)
    assert app.page.value == 9 and asked(app, "volume")[-1] == {"to": 9}
    app.press(*[LEFT] * 12)
    assert app.page.value == 0
    app.press(A)
    assert asked(app, "headphones")[-1] == {"to": True} and app.page.only
    app.press(A)
    assert asked(app, "headphones")[-1] == {"to": False}


def test_no_headphones_button_for_hdmi():
    from gslauncher.pages.sound import Sound
    page = Sound()
    page.outputs, page.at = [{"id": 46, "name": "Speaker", "kind": "chip"}, {"id": 50, "name": "HDMI", "kind": "hdmi"}], 1
    page._hints()
    assert "a" not in page.hints
    page.at = 0
    page._hints()
    assert "a" in page.hints


def test_sound_shows_and_chooses_the_output(app):
    outs = [{"id": 46, "name": "Speaker", "kind": "chip", "active": True, "level": 6}, {"id": 90, "name": "KAKAO FRIENDS", "kind": "bluetooth", "active": False, "level": 4}]
    app.helper.answers.update(volume={"ok": True, "value": 6}, headphones={"ok": True, "value": False}, outputs={"ok": True, "value": outs})
    sound.open(app)
    assert [o["name"] for o in app.page.outputs] == ["Speaker", "KAKAO FRIENDS"] and app.page.at == 0
    picture("sound-outputs", app)
    app.press(DOWN)
    assert asked(app, "output")[-1] == {"to": 90}
    outs[0]["active"], outs[1]["active"] = False, True
    app.helper.waiting = [{"event": "output", "id": 90, "kind": "bluetooth", "name": "KAKAO FRIENDS", "level": 4}]
    app.wait(0.1)
    assert app.page.value == 4 and app.page.at == 1 and app.page.hints.get("a") is None             # "Wired headphones only" is for the chip
    picture("sound-bluetooth-active", app)
    app.press(UP)
    assert asked(app, "output")[-1] == {"to": 46}


def test_sound_with_one_output_shows_no_list(app):
    app.helper.answers.update(volume={"ok": True, "value": 6}, headphones={"ok": True, "value": False},
                              outputs={"ok": True, "value": [{"id": 46, "name": "Speaker", "kind": "chip", "active": True, "level": 6}]})
    sound.open(app)
    app.press(DOWN, UP)
    assert not asked(app, "output") and app.page.hints["a"] == "Headphones"


def test_sound_has_no_note_about_bluetooth_any_more(app):
    """Stage 3 said there that its sound came later. Now it plays."""
    head = {"address": "AA:BB:CC:00:00:02", "name": "Headset", "paired": True, "connected": False, "sound": True, "icon": ""}
    app.helper.answers.update(volume={"ok": True, "value": 6}, headphones={"ok": True, "value": False}, **{"bluetooth-list": {"ok": True, "value": {"devices": [head], "scanning": False}}})
    sound.open(app)
    assert not hasattr(app.page, "note") and not app.message        # it plays now: the note of stage 3 is gone


def test_knob_moves_with_the_volume_keys(app):
    """0.5's did not. And no bars are drawn over it."""
    app.helper.answers.update(volume={"ok": True, "value": 6}, headphones={"ok": True, "value": False})
    sound.open(app)
    app.helper.waiting = [{"event": "volume", "value": 3}]
    app.wait(0.1)
    assert app.page.value == 3 and app.loud is None


def test_brightness(app):
    app.helper.answers["brightness"] = lambda to=None: {"ok": True, "value": to or 5}
    brightness.open(app)
    app.press(*[RIGHT] * 6)
    assert app.page.value == 9
    app.press(*[LEFT] * 12)
    assert app.page.value == 1 and asked(app, "brightness")[-1] == {"to": 1}


def test_brightness_on_a_tv(app):
    app.helper.answers["brightness"] = {"ok": False, "error": "The light of the screen cannot be changed."}
    brightness.open(app)
    assert "cannot be changed" in app.message
    app.press(A, RIGHT, LEFT)


# ---- airplane mode
def test_airplane(app):
    app.helper.answers["airplane"] = lambda to=None: {"ok": True, "value": bool(to)}
    airplane.open(app)
    assert app.page.on is False
    app.press(A)
    assert asked(app, "airplane")[-1] == {"to": True} and app.page.on is True
    app.press(X)
    assert asked(app, "airplane")[-1] == {"to": False} and app.page.on is False


# ---- storage, about
def test_storage(app, monkeypatch):
    sizes = {"/": (4e9, 1e9, 3e9), str(app.data): (32e9, 24e9, 8e9)}
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda p: sizes[str(p)])
    storage.open(app)
    assert app.page.parts == [("Games", 32e9, 24e9), ("System", 4e9, 1e9)]
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda p: (_ for _ in ()).throw(OSError()) if str(p) != "/" else sizes["/"])
    app.press(B)
    storage.open(app)
    assert app.page.parts == [("System", 4e9, 1e9)]


CPUINFO = """processor	: 0
model name	: ARMv7 Processor rev 5 (v7l)
Features	: half thumb fastmult vfp edsp neon vfpv3 tls vfpv4 idiva idivt vfpd32 lpae evtstrm

processor	: 3
model name	: ARMv7 Processor rev 5 (v7l)
"""


def test_about(app, tmp_path):
    for name, text in (("proc/cpuinfo", CPUINFO), ("proc/meminfo", "MemTotal:        1024000 kB\n"), ("etc/debian_version", "13.2\n"),
                       ("sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq", "1008000\n")):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    rows = dict(about.facts(tmp_path, kernel="6.18.67-gs12", launcher="0.1.9"))
    assert rows["Processor:"] == "ARMv7 Processor rev 5 (v7l)" and rows["CPU cores:"] == "4" and rows["CPU Mhz:"] == "1008"
    assert rows["Memory:"] == "1000 MB" and rows["Kernel:"] == "Linux 6.18.67-gs12" and rows["Launcher:"] == "0.1.9" and rows["OS Image:"] == "Debian 13.2"
    assert "Features:" in rows
    assert dict(about.facts(tmp_path / "nothing", "x", "y")).keys() == {"Kernel:", "Launcher:"}


def test_about_says_whether_it_can_sleep(tmp_path):
    for name, text in (("proc/cmdline", "gs.sleep=0.1.0"), ("sys/power/mem_sleep", "s2idle [deep]")):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    assert dict(about.facts(tmp_path, "x", "y"))["Sleep:"] == "deep"
    (tmp_path / "sys/power/mem_sleep").write_text("[s2idle]")
    assert dict(about.facts(tmp_path, "x", "y"))["Sleep:"] == "not available"


def test_about_shows_the_build(tmp_path):
    (tmp_path / "usr/share/gameshell").mkdir(parents=True)
    (tmp_path / "usr/share/gameshell/build").write_text("42\n")
    assert dict(about.facts(tmp_path, "x", "y"))["Build:"] == "42"
    (tmp_path / "usr/share/gameshell/build").write_text("0\n")         # built on a PC, not by GitHub
    assert "Build:" not in dict(about.facts(tmp_path, "x", "y"))


# ---- time zone
@pytest.fixture
def zones(tmp_path, monkeypatch):
    z = tmp_path / "zoneinfo"
    for f in ("Europe/Berlin", "Europe/Paris", "America/Argentina/Ushuaia", "America/New_York", "UTC", "posix/Europe/Berlin", "right/UTC", "tzdata.zi", "zone.tab", "leapseconds"):
        (z / f).parent.mkdir(parents=True, exist_ok=True)
        (z / f).write_bytes(b"TZif")
    (tmp_path / "localtime").symlink_to(z / "Europe/Berlin")
    monkeypatch.setattr(timezone, "ZONES", z)
    monkeypatch.setattr(timezone, "NOW", tmp_path / "localtime")
    return z


def test_timezone(app, zones):
    timezone.open(app)
    assert labels(app) == ["America", "Europe", "UTC"] and app.page.row.label == "Europe"
    app.press(A)
    assert labels(app) == ["[..]", "Berlin", "Paris"] and app.page.row.label == "Berlin" and app.page.row.active
    app.press(DOWN, A)
    assert asked(app, "timezone") == [{"to": "Europe/Paris"}]
    (zones.parent / "localtime").unlink(), (zones.parent / "localtime").symlink_to(zones / "Europe/Paris")
    app.press(UP, UP, A)
    assert app.page.title == "Timezone Selection" and labels(app)[0] == "America"
    app.press(B)
    assert app.page is app.home


def test_timezone_in_a_deeper_folder(app, zones):
    timezone.open(app)
    app.press(UP, A, DOWN)
    assert labels(app) == ["[..]", "Argentina", "New_York"]
    app.press(A, DOWN, A)
    assert asked(app, "timezone") == [{"to": "America/Argentina/Ushuaia"}]


# ---- languages and skins: at once, without a restart
def test_language(app):
    language_page.open(app)
    assert labels(app)[:2] == ["English", "日本語"] and app.page.rows[0].active
    app.press(*[DOWN] * 7, A)
    assert app.tr("Settings") == "Einstellungen" and app.canvas.lang is app.lang and app.state.get("language", "") == "07_Deutsch.ini"
    assert app.page.rows[7].active and not app.page.rows[0].active
    app.press(A)                                            # the active one: nothing


LOOKS = [name for name, _ in skins.OURS]


def test_skin(app):
    blue = app.user / "skins/Blue"
    blue.mkdir(parents=True)
    (blue / "config.ini").write_text("[Colors]\nFront = #0000ff\n")
    (app.data / "skins/Red").mkdir(parents=True)
    skins.open(app)
    assert labels(app) == ["Default", *LOOKS, "Blue", "Red"] and app.page.rows[0].active
    app.press(*[DOWN] * 3, A)
    assert app.theme.color("Front") == (0, 0, 255) and app.canvas.theme is app.theme and app.state.get("skin", "") == str(blue) and app.page.rows[3].active
    app.press(*[UP] * 3, A)
    assert app.theme.color("Front") == (131, 199, 219) and app.state.get("skin", "?") == ""
    (app.data / "skins/New").mkdir()
    app.press(X)
    assert labels(app) == ["Default", *LOOKS, "Blue", "New", "Red"]


def test_a_skin_from_the_games_drive_is_kept_on_the_system(app):
    """At the start that drive is not there yet, and the menu does not wait for it."""
    red = app.data / "skins/Red"
    (red / "truetype").mkdir(parents=True), (red / "sys.py").mkdir()
    (red / "config.ini").write_text("[Colors]\nFront = #ff0000\n"), (red / "truetype/NotoSansCJK-Regular.ttf").write_bytes(b"x" * 100), (red / "truetype/Mine.ttf").touch()
    skins.open(app)
    app.press(*[DOWN] * 3, A)
    assert app.theme.color("Front") == (255, 0, 0) and app.state.get("skin", "") == str(red) and app.page.rows[3].active
    kept = skins.place(app.user, app.data, str(red))
    assert kept.is_relative_to(app.user) and (kept / "config.ini").exists() and (kept / "truetype/Mine.ttf").exists()
    assert not (kept / "truetype/NotoSansCJK-Regular.ttf").exists()                 # 19 MB, and we have it
    assert skins.place(app.user, app.data, "/home/cpi/skins/Blue") == skins.Path("/home/cpi/skins/Blue") and skins.place(app.user, app.data, "") is None
    assert not list(app.user.rglob("*.part"))


@pytest.mark.parametrize("name", ["Red", "Blue"])
def test_a_skin_from_the_games_drive_brings_its_own_letters(app, name):
    """Seen with CanisMinor and Kawaii: a font is opened again by its path, so the menu ended when the copy got its name."""
    for n in ("Blue", "Red"):
        (app.data / "skins" / n / "truetype").mkdir(parents=True)
        (app.data / "skins" / n / "truetype/VarelaRound-Regular.ttf").write_bytes((DEFAULT.with_name("deot") / "truetype/Play-Bold.ttf").read_bytes())
    skins.open(app)
    before = app.theme.font("varela", 16).width("Settings")
    at = [r.label for r in app.page.rows].index(name)
    app.press(*[DOWN] * at, A)
    assert app.page.rows[at].active and not app.message and app.state.get("skin", "").endswith(name)
    assert app.theme.font("varela", 16).width("Settings") != before
    app.press(*[UP] * at, *[DOWN] * (7 - at), A)            # the other one, then a page not seen yet
    assert app.state.get("skin", "").endswith("Blue" if name == "Red" else "Red") and not app.message
    app.back()
    about.open(app)
    app.press(DOWN)
    assert not app.message and all(f == skins.place(app.user, app.data, app.state.get("skin", "")) or f == app.default_skin for f in app.theme.folders)


def test_a_skin_that_breaks_the_launcher_is_taken_back(app, monkeypatch):
    (app.user / "skins/Bad").mkdir(parents=True)
    skins.open(app)
    old, real = app.theme, app.canvas.use
    def use(theme, lang):
        real(theme, lang)
        if theme is not old:
            theme.icon = lambda name: 1 / 0
    monkeypatch.setattr(app.canvas, "use", use)
    app.press(*[DOWN] * 3, A)
    assert app.theme is old and app.canvas.theme is old and app.state.get("skin", "") == "" and "cannot be used" in app.message


@pytest.mark.parametrize("killed", [False, True])
def test_a_refused_skin_does_not_take_the_place_of_the_one_in_use(app, monkeypatch, killed):
    """Both from the GAMES drive, where only one is kept on the system."""
    for name, color in (("Aa", "#ff0000"), ("Bb", "#0000ff")):
        (app.data / "skins" / name).mkdir(parents=True)
        (app.data / "skins" / name / "config.ini").write_text("[Colors]\nFront = %s\n" % color)
    skins.open(app)
    app.press(*[DOWN] * 3, A)
    good = app.theme
    def use(theme=None, lang=None):
        if killed:
            raise KeyboardInterrupt
        return False
    monkeypatch.setattr(app, "use", use)
    if killed:
        with pytest.raises(KeyboardInterrupt):
            app.press(DOWN, A)
    else:
        app.press(DOWN, A)
    assert app.state.get("skin", "") == str(app.data / "skins/Aa") and app.theme is good
    at_the_next_start = skins.place(app.user, app.data, app.state.get("skin", ""))
    assert Theme(at_the_next_start, DEFAULT).color("Front") == (255, 0, 0)
    assert [d.name for d in at_the_next_start.parent.iterdir() if d.name.startswith("skin")] == ["skin"]


def test_a_skin_with_pictures_of_another_size(app):
    bad = app.user / "skins/Odd/sys.py/gameshell/icons"
    bad.mkdir(parents=True)
    pygame.image.save(pygame.Surface((3, 2)), str(bad / "blueselector.png"))
    skins.open(app)
    app.press(*[DOWN] * 3, A)
    app.draw()


# ---- buttons, notifications
def test_buttons(app):
    buttons.open(app)
    app.press(A)
    assert games_settings.layout(app.user) == "snes" and app.layout == "snes"
    app.press(B)                                            # this key is called A now
    assert games_settings.layout(app.user) == "xbox" and app.layout == "xbox"


def test_notification(app):
    app.helper.answers["notices"] = lambda to=None: {"ok": True, "value": True if to is None else to}
    notification.open(app)
    assert labels(app) == ["Low Battery", "Battery percentage"] and app.page.rows[0].active
    app.press(A)
    assert asked(app, "notices")[-1] == {"to": False} and not app.page.rows[0].active and app.page.rows[0].readonly


def test_battery_percentage(app, tmp_path):
    """(clockworkpi/launcher issue 178) Off at first: the title bar is 0.5's."""
    app.helper.answers["notices"] = lambda to=None: {"ok": True, "value": True}
    assert not app.status.percent
    notification.open(app)
    app.press(DOWN, A)
    assert app.status.percent and app.page.rows[1].active and app.page.at == 1 and app.state.get("percent", False)
    assert not [a for a in asked(app, "notices") if a]                                          # the other one is left alone
    picture("notification-percentage", app)
    again = make(tmp_path, IconPage("GameShell", [Entry("Settings")]))
    assert again.status.percent
    app.press(A)
    assert not app.status.percent and not app.page.rows[1].active


def test_low_battery_is_shown(app):
    app.helper.waiting = [{"event": "battery-low", "value": 10}]
    app.wait(0.1)
    assert app.message == "The battery is low: 10 % left"


# ---- words
def words_in_the_code():
    """Every sentence that the launcher or the helper may show."""
    found = {x.label for x in EXTRAS}                   # the page Extras shows them
    names = ("title", "empty", "error")
    for f in [*(SRC / "launcher/gslauncher").rglob("*.py"), *(SRC / "launcher/gshelper").glob("*.py")]:
        tree = ast.parse(f.read_text())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                name = getattr(n.func, "attr", getattr(n.func, "id", ""))
                args = {"tr": n.args[:1], "say": n.args[:1], "Refused": n.args[:1], "ask": n.args[:2] if getattr(n.func, "attr", "") == "ask" and len(n.args) > 2 else [],
                        "Row": [c for a in n.args[:2] for c in (a.values if isinstance(a, ast.BoolOp) else [a])], "keyboard": n.args[:1], "Question": n.args[:2]}.get(name, [])
                if not any(k.arg == "raw" for k in n.keywords):
                    found |= {a.value for a in args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
                found |= {k.value.value for k in n.keywords if k.arg in ("title", "no", "error", "empty", "busy") and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str)}
            elif isinstance(n, ast.Assign):
                targets = [getattr(t, "attr", getattr(t, "id", "")) for x in n.targets for t in (x.elts if isinstance(x, ast.Tuple) else [x])]
                values = n.value.elts if isinstance(n.value, ast.Tuple) else [n.value]
                if targets[0].isupper() and "gslauncher" in str(f):         # WHY = {"gone": "This network is not there any more."}
                    found |= {x.value for v in values for x in (v.values if isinstance(v, ast.Dict) else [v])
                              if isinstance(x, ast.Constant) and isinstance(x.value, str) and re.fullmatch(r"[A-Z][a-z].* .*[a-z].*", x.value)}
                for t, v in zip(targets, values):
                    if t in names and isinstance(v, ast.Constant) and isinstance(v.value, str):
                        found.add(v.value)
                    if t == "hints" and isinstance(v, ast.Dict):
                        found |= {x.value for x in v.values if isinstance(x, ast.Constant)}
    return {w for w in found if re.search("[a-zA-Z]{2}", w)}


def sentences_of_home():
    """What the programs of Home may say, filled in when the launcher shows it: each row's copy sentence and its
    download question, and the download's failures."""
    from gsgames import apps, fetch
    from gslauncher.pages.fetch import question
    said = {apps.NO_GAMES, fetch.STOPPED, fetch.WRONG, fetch.NO_NET}
    for row in apps.APPS.values():
        if row.needs:
            said.add(apps.lacking(row))
        if row.fetch:
            said.add(question(row))
    return said


def test_every_sentence_of_home_is_in_the_english_file():
    known = set(Lang(LANGS, "00_English.ini").texts)
    assert sorted(sentences_of_home() - known) == []


def test_every_sentence_is_in_the_english_file():
    """So that somebody who translates finds them all in one place."""
    known = set(Lang(LANGS, "00_English.ini").texts)
    assert sorted(words_in_the_code() - known) == []


@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_translations_keep_their_gaps(file, shown):
    english, other = Lang(LANGS, "00_English.ini").texts, Lang(LANGS, file).texts
    for key, text in other.items():
        if re.search(r"%[sd]", english.get(key, "")):
            assert re.findall(r"%[sd]", text) == re.findall(r"%[sd]", english[key]), key


@pytest.mark.parametrize("file, shown", languages(LANGS)[1:])
def test_hidden_networks_favourites_and_the_percentage_in_every_language(file, shown):
    english, other = Lang(LANGS, "00_English.ini").texts, Lang(LANGS, file).texts
    assert [k for k in ("Battery percentage", "Enter the network name", "Hidden", "Looking for", "No network answers to this name.", "Right opens the list",
                        "ADdFavList") if other[k] == english[k]] == []


@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_the_title_above_the_keyboard_is_whole_in_every_language(app, monkeypatch, file, shown):
    app.use(lang=Lang(LANGS, file))
    written, text, title = [], app.canvas.text, app.tr("Enter the network name")
    monkeypatch.setattr(app.canvas, "text", lambda pos, t, *a, **k: (written.append((t, a[:2], k.get("width"))), text(pos, t, *a, **k))[1])
    bars.title(app.canvas, title, app.status)
    (font, width), = [(f, w) for t, f, w in written if t == title]
    assert app.canvas.fit(title, *font, width) == title


@pytest.mark.parametrize("page", [wifi.Wifi, games.Folder])
@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_the_longest_footers_fit_in_every_language(app, monkeypatch, file, shown, page):
    """Five buttons and the D-pad: none may run into another or out of the screen."""
    app.use(lang=Lang(LANGS, file))
    spans, icon, text = [], app.canvas.icon, app.canvas.text

    def drawn(name, pos, *a, **k):
        if name == bars.FOOTER:
            spans.append((pos[0] - 9, pos[0] + 9))
        return icon(name, pos, *a, **k)

    def written(*a, **k):
        r = text(*a, **k)
        spans.append((r.left, r.right))
        return r
    monkeypatch.setattr(app.canvas, "icon", drawn), monkeypatch.setattr(app.canvas, "text", written)
    bars.footer(app.canvas, page.hints)
    spans.sort()
    assert len([s for s in spans if s[1] - s[0] == 18]) >= 5 and spans[0][0] >= 0 and spans[-1][1] <= app.canvas.width
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), spans


# ---- pictures
def test_pictures(app, monkeypatch, zones):
    app.helper.answers.update(volume={"ok": True, "value": 6}, headphones={"ok": True, "value": True}, brightness={"ok": True, "value": 3},
                              airplane=lambda to=None: {"ok": True, "value": bool(to)}, notices={"ok": True, "value": True})
    sizes = {"/": (4e9, 1.2e9, 2.8e9), str(app.data): (32e9, 24e9, 8e9)}
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda p: sizes[str(p)])
    monkeypatch.setattr(about, "facts", lambda *a: [("Processor:", "ARMv7 Processor rev 5 (v7l)"), ("CPU cores:", "4"), ("CPU Mhz:", "1008"),
                                                    ("Features:", "half thumb fastmult vfp edsp neon vfpv3 tls vfpv4"), ("Memory:", "1000 MB"), ("Kernel:", "Linux 6.18.67-gs12"),
                                                    ("Launcher:", "0.2.0"), ("OS Image:", "Debian 13.2")])
    for name, page in (("settings", settings), ("sound", sound), ("brightness", brightness), ("storage", storage), ("timezone", timezone), ("languages", language_page),
                       ("notification", notification), ("buttons", buttons), ("skins", skins), ("about", about), ("airplane", airplane)):
        page.open(app)
        app.wait(2)
        picture(name, app)
        if page is airplane:
            app.press(A)
            app.wait(2)
            picture("airplane-on", app)
        app.press(B)


def test_pictures_in_german(app):
    """The longest words of all."""
    language_page.open(app)
    app.press(*[DOWN] * 7, A, B)
    app.wait(2)
    settings.open(app)
    picture("settings-german", app)


# ---- Restore RetroArch
def restoring(app):
    settings.open(app)
    app.page.choose(labels(app).index("Restore RetroArch"))
    app.press(A)
    return app.user / ".config/retroarch"


def test_restore_asks_first(app):
    f = restoring(app) / "retroarch.cfg"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("mine")
    assert app.page.text == "Put RetroArch's settings back to how they came? Your games and saves stay." and app.page.title == "Restore RetroArch"
    picture("retroarch_restore", app)
    app.press(B)
    assert f.read_text() == "mine" and not (f.parent / "before").exists()
    app.press(A, A)
    assert not f.exists() and [d.name for d in (f.parent / "before").glob("*/*")] == ["retroarch.cfg"]
    assert app.message == "Done. RetroArch starts with our settings next time."


def test_restore_without_anything_to_put_away(app):
    assert not restoring(app).exists()
    app.press(A)
    assert app.message.startswith("Done.") and not (app.user / ".config/retroarch").exists()


def test_restore_that_does_not_work(app):
    at = restoring(app)
    at.mkdir(parents=True)
    (at / "retroarch.cfg").write_text("mine")
    (at / "before").write_text("not a folder")
    app.press(A)
    assert app.message == "That did not work." and (at / "retroarch.cfg").read_text() == "mine"


@pytest.mark.parametrize("file, shown", languages(LANGS))
def test_restores_question_is_whole_in_every_language(tmp_path, file, shown):
    app = make(tmp_path, IconPage("GameShell", [Entry("Settings"), Entry("Retro Games")]), language=file)
    restoring(app)
    text, drawn, real = app.tr(app.page.text), [], app.canvas.text
    assert ("Your games and saves stay." in text) == file.startswith("00")
    app.canvas.text = lambda at, t, *a, **k: drawn.append(t) or real(at, t, *a, **k)
    app.dirty = True
    app.run_once([], app.now)
    assert text.replace(" ", "") in "".join(drawn).replace(" ", "")
    pygame.image.save(app.canvas.surface, str(OUT / "pictures" / ("restore_%s.png" % file[:2])))         # to look at
