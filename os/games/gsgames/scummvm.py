"""The ScummVM extra. ScummVM has a list of games of its own: before it opens, what is new in games/SCUMMVM is added to
that list, and every game gets the keypad's keys.

Its settings (read in the source of 2.9.0) keep two kinds of keys. Those under [keymapper] count everywhere; a game's own
keys are read only from that game's section. Many engines have names of their own for the two mouse buttons."""
import json
import os
import subprocess
from pathlib import Path

PROGRAM = "/usr/games/scummvm"
LOOK = 120                              # seconds to look through one folder; a CD on a slow card takes a few

# On the keypad A is j, B is k, START is RETURN and MENU is ESCAPE. The JOY_ names are ScummVM's own: a game pad stays.
LEFT, RIGHT = "MOUSE_LEFT JOY_A j", "MOUSE_RIGHT JOY_B k"
NONE = "NONE"                           # no key: it ignores names it does not know, but does not save an empty line
GLOBAL = {
    "scummvm": {"fullscreen": "true", "kbdmouse_speed": "1"},      # half of its own speed: buttons are 13 pixels high
    "keymapper": {
        "keymap_global_VMOUSEUP": "JOY_LEFT_STICK_Y- UP", "keymap_global_VMOUSEDOWN": "JOY_LEFT_STICK_Y+ DOWN",
        "keymap_global_VMOUSELEFT": "JOY_LEFT_STICK_X- LEFT", "keymap_global_VMOUSERIGHT": "JOY_LEFT_STICK_X+ RIGHT",
        "keymap_global_MENU": "C+F5 JOY_START RETURN", "keymap_gui_INTRCT": "JOY_A j", "keymap_gui_CLOS": "ESCAPE JOY_Y k",
    },
}
ARROWS = "UP DOWN LEFT RIGHT"
# engine: (the names of its keys, what else of it uses START or the arrows, which are the menu and the pointer here)
ENGINES = {
    "agos": ("agos-main", {"game-shortcuts": "WLKFORWARD TRNBACK TRNLEFT TRNRIGHT"}),
    "asylum": ("asylum", {"asylum": ARROWS}),
    "bbvs": ("bbvs-default", {}),
    "cge": ("Soltys", {}),
    "cge2": ("Sfinx", {}),
    "cine": ("cine-default", {"mouse-shortcuts": "MOUSELEFT", "game-shortcuts": "MENUUP MENUDOWN"}),
    "composer": ("composer-engine", {}),
    "cruise": ("cruise-default", {}),
    "draci": ("draci-default", {}),
    "groovie": ("groovie-engine", {}),
    "hopkins": ("hopkins-default", {}),
    "hugo": ("hugo-default", {"game-shortcuts": "MOVETOP MOVEBOTTOM MOVELEFT MOVERIGHT"}),
    "illusions": ("illusions-default", {"game-shortcuts": "CRSRUP CRSRDOWN CRSRLEFT CRSRRIGHT"}),
    "kyra": ("lolmouse", {"lolkeyb": "MVF MVB SLL SLR"}),           # Lands of Lore; the Kyrandia games use engine-default
    "lure": ("lure-default", {}),                                   # the arrows fight
    "made": ("made-default", {"game-shortcuts": "CRSORUP CRSORDOWN CRSORLEFT CRSORRIGHT"}),
    "mads": ("mads-default", {}),
    "mtropolis": ("mtropolis", {}),
    "nancy": ("nancy-main", {"nancy-main": ARROWS}),
    "parallaction": ("parallaction", {}),
    "sky": ("sky-main", {"sky-main": "CONFIRM"}),
    "stark": ("stark-default", {"game-shortcuts": "SCROLLUPINV SCROLLDOWNINV SCROLLUPINVPREVDILOG SCROLLDOWNINVNEXTDILOG SELECTDILOG"}),
    "sword1": ("sword1-default", {}),
    "tinsel": ("tinsel-default", {"game-shortcuts": "MOVEUP MOVEDOWN MOVELEFT MOVERIGHT ACTION"}),
    "toon": ("toon-default", {}),
    "touche": ("touche-default", {}),
    "trecision": ("trecision-default", {}),
    "tsage": ("tsage-default", {"game-shortcuts": "RETURN " + ARROWS}),
    "tucker": ("tucker-default", {}),
    "zvision": ("zvision", {"zvision-game": ARROWS}),
    "mohawk": ("", {"riven": ARROWS}),
    "twp": ("", {"{game}": ARROWS}),
}
# engines whose buttons are called something else
BUTTONS = {
    "bladerunner": {"bladerunner-common_LCLK": LEFT, "bladerunner-gameplay_COMBAT": RIGHT, "bladerunner-kia_KIATOGGLECLUEPRIVACY": RIGHT},
    "dragons": {"dragons_LCLK": LEFT, "dragons_CHANGECOMMAND": RIGHT},
    "hdb": {"hdb_LCLK": LEFT, "hdb_USE": RIGHT},
    "mohawk": {"myst_INTRCT": LEFT, "riven_INTRCT": LEFT},
    "pegasus": {"pegasus_INTRCT": "MOUSE_LEFT MOUSE_RIGHT JOY_A j"},
    "twp": {"{game}_ACTION": LEFT, "{game}_SELECTHIGHLIGHTEDVERB": RIGHT},
    "vcruise": {"vcruise_LCLK": LEFT},
}


def _keys(game, engine):
    """{line's name: value} for the section of one game."""
    keymap, free = ENGINES.get(engine, ("", {}))
    keys = {"engine-default_LCLK": LEFT, "engine-default_RCLK": RIGHT, "engine-default_RETURN": NONE}
    if keymap:
        keys.update({keymap + "_LCLK": LEFT, keymap + "_RCLK": RIGHT})
    keys.update(BUTTONS.get(engine, {}))
    keys.update({"%s_%s" % (k, action): NONE for k, actions in free.items() for action in actions.split()})
    return {"keymap_" + k.replace("{game}", game): v for k, v in keys.items()}


# ---- its settings, line by line: configparser would drop ScummVM's comments and the case of its names
def _sections(lines):
    """[(name, first line after its heading, line after its last)]"""
    heads = [n for n, l in enumerate(lines) if l.startswith("[") and "]" in l]
    return [(lines[n][1:lines[n].index("]")], n + 1, end) for n, end in zip(heads, heads[1:] + [len(lines)])]


def _values(lines, start, end):
    return {k.strip(): v.strip() for k, _, v in (l.partition("=") for l in lines[start:end] if "=" in l)}


def _read(ini):
    try:
        return ini.read_text(encoding="utf-8", errors="surrogateescape").splitlines()
    except FileNotFoundError:
        return []


def _set_keys(ini):
    """Our lines where the file has none of that name: what the player chose in ScummVM stays."""
    old = _read(ini)
    lines = list(old)
    for name in GLOBAL:
        if name not in [s for s, _, _ in _sections(lines)]:
            lines += ([""] if lines and lines[-1].strip() else []) + ["[%s]" % name]
    for name, start, end in reversed(_sections(lines)):             # from the end: the places before stay true
        has = _values(lines, start, end)
        ours = GLOBAL.get(name) or (_keys(name, has.get("engineid", "")) if "gameid" in has else {})
        while end > start and not lines[end - 1].strip():
            end -= 1
        lines[end:end] = ["%s=%s" % (k, v) for k, v in ours.items() if k not in has]
    if lines != old:
        ini.parent.mkdir(parents=True, exist_ok=True)
        new = ini.with_name(ini.name + ".new")
        new.write_text("\n".join(lines) + "\n", encoding="utf-8", errors="surrogateescape")
        os.replace(new, ini)


# ---- its games
def _state(folder):
    """Tells whether a folder changed. Not by its time: Windows leaves that alone when it adds files on exFAT."""
    sizes = [f.stat().st_size for f in folder.rglob("*") if f.is_file()]
    return [len(sizes), sum(sizes)]


def _looked(file):
    try:
        found = json.loads(file.read_text())
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def unknown_folders(folder, ini, looked):
    """{folder of games/SCUMMVM: its state} for those that ScummVM does not list and that were not looked through as
    they are now."""
    lines, before = _read(ini), _looked(looked)
    known = [Path(_values(lines, a, b).get("path", "/")) for _, a, b in _sections(lines)]
    found = {}
    for f in sorted(folder.iterdir()) if folder.is_dir() else ():
        if f.is_dir() and not f.name.startswith(".") and not any(p == f or f in p.parents for p in known):
            state = _state(f)
            if before.get(f.name) != state:
                found[f] = state
    return found


def ready(home, data, run=subprocess.run):
    """Everything before ScummVM opens: new games on its list, and keys for all of them. Returns the names of folders that
    took too long to look through; they wait until something in them has changed."""
    ini, looked = home / ".config/scummvm/scummvm.ini", home / ".local/share/gameshell/scummvm/looked.json"
    _set_keys(ini)
    slow = []
    env = dict(os.environ, HOME=str(home), SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    for folder, state in unknown_folders(data / "games/SCUMMVM", ini, looked).items():
        try:
            run([PROGRAM, "--add", "--recursive", "--path=%s" % folder], env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=LOOK)
        except subprocess.TimeoutExpired:
            slow.append(folder.name)
        looked.parent.mkdir(parents=True, exist_ok=True)
        looked.write_text(json.dumps({**_looked(looked), folder.name: state}))
    _set_keys(ini)
    return slow
