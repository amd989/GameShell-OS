"""Programs of Home that are not games of a list: Cave Story, TIC-80, the indie games, the utils. A menu file
<name>.app names a row of APPS, as <name>.page names a page of the launcher. Rows of programs the player adds say what
to copy from their 0.5 card, and where."""
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from gsgames.fetch import Fetch

SETTINGS = Path("/usr/share/gameshell/apps")      # <id>/..., copied into the player's home on first start
ALONE = "/usr/lib/gameshell"
NO_GAMES = "The games part of the card is not there."
COPY = "Copy %s from your 0.5 card into games/%s on the GAMES drive."
PUT = "Put %s into games/%s on the GAMES drive."


@dataclass(frozen=True)
class App:
    id: str
    name: str
    run: tuple                          # the command; {found}, {games}, {data} and {home} are filled in
    needs: tuple = ()                   # files in games/<folder>, or one folder below it
    folder: str = ""                    # in games/ on the GAMES drive
    copy: str = ""                      # 0.5's folder, for the sentence when the files are missing
    cage: str = ""                      # "": straight on the screen; "wayland" or "x11" (Xwayland) inside cage
    tv_cage: str = ""                   # as cage, on a TV only: there a fixed 320x240 needs gs-fit to fill the screen
    env: Mapping = field(default_factory=dict)
    home: str = ""                      # where it runs, and may write; empty: the folder its files were found in
    fetch: Fetch | None = None          # a download the player may ask for
    drop: str = ""                      # the file to drop into Add games here, when gs-add can place it
    fallback: str = ""                  # "cage": started again inside cage when it ends at once with an error
    core: str = ""                      # a libretro core: run is the content, started like a game of RetroArch
    extra: str = ""                     # the extra whose package brings its entry of Home (gsgames.extras)
    opening: str = ""                   # what the screen says when a start takes minutes: "<command> --ready {found}" ends with 1


GLES = {"LOVE_GRAPHICS_USE_OPENGLES": "1"}         # LÖVE's desktop OpenGL is not there on this chip
INDIE = "apps/Menu/21_Indie Games/"

# Keys on the GameShell's keypad: A = J, B = K, X = U, Y = I, START = Enter, SELECT = Space, MENU = Escape, L/R = H/L
# (Lightkey only). Programs we build have them as their own defaults (os/emulators/recipes); Debian's get a settings file.
_ROWS = [
    # gs-cavestory extracts Doukutsu.exe once and shows NXEngine-evo the files. A jump, B fire, X/Y weapon back/on,
    # SELECT inventory, START (Enter) menus, L strafe, R map.
    App("cavestory", "Cave Story", ("gs-cavestory", "{found}"), needs=("Doukutsu.exe", "data"), folder="nxengine/cavestory",
        copy="games/nxengine/cavestory", home="{home}",
        fetch=Fetch("https://www.cavestory.org/downloads/cavestoryen.zip",
                    "aa87fa30bee9b4980640c7e104791354e0f1f6411ee0d45a70af70046aa0685f", 1136575,
                    "games/nxengine/cavestory", strip=1, site="cavestory.org")),
    # Chocolate Doom, Debian's, with FreeDM: its keys come from SETTINGS/freedm. A fire, B use, X strafe, Y run.
    App("freedm", "FreeDM", ("chocolate-doom", "-iwad", "/usr/share/games/doom/freedm.wad"), home="{home}"),
    # PICO-8, bought by the player; straight on the screen when its SDL can, else inside cage.
    App("pico8", "PICO-8", ("{found}/pico8_dyn", "-splore"), needs=("pico8_dyn",), folder="PICO-8", copy="games/PICO-8",
        home="{home}", fallback="cage", drop="pico-8_..._raspi.zip"),
    # TIC-80 Pro in Surf, cartridges in games/TIC-80. Its buttons A B X Y are the keypad's.
    # It stops with "is not a folder" when --fs names nothing: running there makes the folder on a new card.
    App("tic80", "TIC-80", (ALONE + "/tic80/tic80", "--fullscreen", "--skip", "--fs={games}/TIC-80", "--cmd=surf"),
        home="{games}/TIC-80"),
    # A open, B up a folder, X select, Y operations, START copy to the other side, MENU its own menu, L/R a page.
    App("dinguxcommander", "DinguxCommander", (ALONE + "/commander/commander",), home="{home}"),
    # Built for 0.5: its own old libraries; libmad wants a stack that runs code (execstack), its old ALSA the chip by name.
    App("planet-busters", "Planet-Busters", ("{found}/planet_busters",), needs=("planet_busters",), folder="Planet-Busters",
        copy=INDIE + "02_Planet-Busters", cage="x11",
        env={"SDL_AUDIODRIVER": "alsa", "AUDIODEV": "plughw:0", "GLIBC_TUNABLES": "glibc.rtld.execstack=2"}),
    # A fire, B change fire, X/Y left/right sidekick, START menus.
    App("opentyrian", "OpenTyrian", (ALONE + "/opentyrian/opentyrian", "-t", "{found}"), needs=("tyrian1.lvl",),
        folder="OpenTyrian", copy=INDIE + "34_OpenTyrian/OpenTyrian", home="{home}",
        fetch=Fetch("https://camanis.net/tyrian/tyrian21.zip",
                    "7790d09a2a3addcd33c66ef063d5900eb81cc9c342f4807eb8356364dd1d9277", 4754048,
                    "games/OpenTyrian", strip=1, site="camanis.net")),
    App("no909", "No.909", ("love", "{found}/no-909.love"), needs=("no-909.love",), folder="No.909", tv_cage="wayland",
        copy=INDIE + "35_No.909", env=GLES, home="{home}", drop="no-909.love"),
    # ChaiLove and 2048 are cores: the keys are RetroArch's, as for every game.
    App("floppybird", "FloppyBird", ("{found}/FloppyBird.chailove",), needs=("FloppyBird.chailove",), folder="FloppyBird",
        copy=INDIE + "39_FloppyBird", home="{home}", core="chailove"),
    App("nyancat", "NyanCat", ("{found}/ChaiLove-NyanCat/main.chai",), needs=("ChaiLove-NyanCat/main.chai",),
        folder="NyanCat", copy=INDIE + "40_NyanCat", home="{home}", core="chailove"),
    App("2048", "2048", (), home="{home}", core="2048"),
    # It writes Game_Log.txt where it starts. A jump, B shoot, X lightning, Y grenade, SELECT power line, START weapon,
    # L smart bomb.
    App("hurrican", "Hurrican", (ALONE + "/hurrican/hurrican", "-L", "--pathdata", ALONE + "/hurrican"),
        home="{home}/.local/share/hurrican"),
    # Diablo, an extra: the entry of Home comes with it. gs-devilutionx unpacks the player's .mpq files once (DevilutionX
    # is built without libmpq, see its recipe). Keys are DevilutionX's own for the GameShell: B attack, talk; A spell;
    # Y pick up, open; X cast; START menus; L/R health, mana; SELECT with the D-pad moves a pointer.
    App("devilutionx", "DevilutionX", ("gs-devilutionx", "{found}", "{data}/saves/DevilutionX"), needs=("diabdat.mpq",),
        folder="DevilutionX", home="{home}", drop="DIABDAT.MPQ", extra="devilutionx",
        opening="Unpacking Diablo's files. This takes a few minutes, only once."),
    # 0.5's GSP games, in a browser without a window around it. Its pages read their lists from files, as 0.5's nwjs let them.
    App("gsplauncher", "GSPLauncher", ("cog", "--allow-file-access-from-file-urls=true", "file://{found}/index.html"), needs=("index.html",), folder="GSP",
        copy="games/GSP", cage="wayland", home="{home}"),
]
APPS = {a.id: a for a in _ROWS}


def where(app, data):
    """The folder that holds all of the row's files: games/<folder>, or one folder below it (0.5's folder copied as
    it is). None when they are not there."""
    top = Path(data) / "games" / app.folder
    has = lambda d: all(_there(d, n) for n in app.needs)
    if has(top):
        return top
    try:
        below = sorted(d for d in top.iterdir() if d.is_dir())
    except OSError:
        return None
    return next((d for d in below if has(d)), None)


def _there(d, name):
    """name in folder d; a file of d's own also in other letters (DIABDAT.MPQ from Windows for diabdat.mpq)."""
    if (d / name).exists():
        return True
    try:
        return "/" not in name and any(f.name.lower() == name.lower() for f in d.iterdir())
    except OSError:
        return False


def uses_games(app):
    """Whether the row needs the games part of the card: its files, a download, saves, or a folder there."""
    return bool(app.needs or app.fetch or app.core or any("{games}" in a or "{data}" in a for a in (*app.run, app.home)))


def missing(app, data):
    """What the player must add before the row can run, in one sentence; "" when nothing."""
    if not app.needs:
        return ""
    if not Path(data).is_dir():
        return NO_GAMES
    return "" if where(app, data) else lacking(app)


def opening(app, data):
    """What the launcher says in place of "Launching" while the row starts; "" when this start is a quick one."""
    if not app.opening:
        return ""
    try:
        r = subprocess.run([app.run[0], "--ready", str(where(app, data))], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return app.opening if r.returncode == 1 else ""


def lacking(app):
    """The sentence for a row whose files are not there: from the 0.5 card, or the files themselves."""
    return COPY % (app.copy, app.folder) if app.copy else PUT % (app.drop or " and ".join(app.needs), app.folder)


# PICO-8 listens to Z and X; the keypad's A and B type J and K (SDL scancodes 13 and 14), as 0.5's config.txt had them
KEYS = "button_keys 0 0 0 0 13 14 0 0 0 0 0 0 0"


def pico8_keys(home):
    """PICO-8's A and B on the keypad's, unless the player chose keys. Before every start: it writes config.txt when it
    ends, all zeros when it had none."""
    f = Path(home) / ".lexaloffle/pico-8/config.txt"
    try:
        lines = f.read_text().splitlines()
    except OSError:
        lines = []
    mine = [l for l in lines if l.split()[:1] == ["button_keys"]]
    if any(n != "0" for l in mine for n in l.split()[1:]):
        return
    lines = [KEYS if l in mine else l for l in lines] if mine else lines + [KEYS]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("".join(l + "\n" for l in lines))


def first_settings(app, home):
    """The row's settings files (SETTINGS/<id>/, as they lie in a home) into the player's home, each only when the
    player has none: their own changes stay."""
    ours = SETTINGS / app.id
    for f in sorted(ours.rglob("*")) if ours.is_dir() else ():
        to = Path(home) / f.relative_to(ours)
        if f.is_file() and not to.exists():
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, to)
