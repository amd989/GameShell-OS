"""RetroArch's settings: the owner's own file, plus a few lines for each game."""
import os
import shutil

# The two layouts 0.5 could switch between: which key is which button. "xbox" matches the letters printed on the GameShell.
LAYOUTS = {"xbox": dict(a="j", b="k", x="u", y="i"), "snes": dict(a="k", b="j", x="i", y="u")}


def _choice(home):
    return home / ".config/gameshell/buttons"


def layout(home):
    try:
        chosen = _choice(home).read_text().strip()
    except (OSError, UnicodeDecodeError):
        chosen = ""
    return chosen if chosen in LAYOUTS else "xbox"


def set_layout(home, name):
    _choice(home).parent.mkdir(parents=True, exist_ok=True)
    _write(_choice(home), name + "\n")


def _write(path, text):
    """All of it or nothing, also when the power goes."""
    part = path.with_name(path.name + ".part")
    with open(part, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(part, path)


def user_config(home, template):
    mine = home / ".config/retroarch/retroarch.cfg"
    if not mine.exists() or not mine.stat().st_size:
        mine.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(template, mine.with_name("new"))
        os.replace(mine.with_name("new"), mine)
    return mine


def run_config(save_dir, state_dir, bios, layout, audio="default"):
    lines = dict(savefile_directory=save_dir, savestate_directory=state_dir, system_directory=bios, audio_device=audio)
    lines.update(input_volume_up="nul", input_volume_down="nul")         # gs-helper has these keys, or they would count twice
    lines.update(("input_player1_" + button, key) for button, key in LAYOUTS[layout].items())
    return "".join('%s = "%s"\n' % l for l in lines.items())
