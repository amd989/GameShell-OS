"""The emulators we build: for the right processor, complete, with their licenses, without anybody's BIOS."""
import re
import shutil
import struct
import subprocess
import sys
import tarfile
from pathlib import Path
import pytest
from conftest import OUT, SRC, run
from gsgames.systems import ENTRIES
from gslauncher import menu

pytestmark = pytest.mark.skipif(not shutil.which("qemu-arm"), reason="runs in the emulators' container")
COLUMNS = ("name", "part", "url", "commit", "license", "share", "texts", "out")
ROWS = [dict(zip(COLUMNS, l.split("\t")), kind=kind) for list_, kind in (("sources.tsv", "gs-emu"), ("apps.tsv", "gs-app"), ("extras.tsv", "gs-extra"))
        for l in (SRC / "emulators" / list_).read_text().splitlines() if l[0] != "#"]
NAMES = list(dict.fromkeys(r["name"] for r in ROWS))
KIND = {r["name"]: r["kind"] for r in ROWS}         # programs that are not emulators are gs-app- packages
# BIOS files that may be passed on: a free one for Game Boy Advance, and Sinclair's with Amstrad's permission
FREE = re.compile(r"(^|/)(open_gba_bios\.bin|fuse/roms/[\w.+-]+\.rom)$")


@pytest.fixture(scope="module", params=NAMES)
def name(request):
    return request.param


@pytest.fixture(scope="module")
def package(name, tmp_path_factory):
    found = list((OUT / "packages").glob("%s-%s_*.deb" % (KIND[name], name)))
    if not found:
        pytest.skip("not built yet: os/build.sh emulators " + name)
    d = tmp_path_factory.mktemp(name)
    run("dpkg-deb", "-x", found[0], d)
    run("dpkg-deb", "-e", found[0], d / "DEBIAN")
    return d


def programs(package):
    return [p for p in package.rglob("*") if p.is_file() and p.read_bytes()[:4] == b"\x7fELF"]


def test_built_for_this_processor(package):
    assert programs(package)
    for p in programs(package):
        head, attributes = run("readelf", "-h", p), run("readelf", "-A", p)
        assert "Machine:                           ARM" in head
        assert "VFP registers" in attributes and "Tag_CPU_arch: v7" in attributes and "NEON" in attributes


def test_every_library_is_in_debian(package):
    for p in programs(package):
        for lib in re.findall(r"Shared library: \[(.+?)\]", run("readelf", "-d", p)):
            assert Path("/usr/lib/arm-linux-gnueabihf", lib).exists() or Path("/usr/lib", lib).exists(), (p.name, lib)


def test_retroarch_can_load_it(package):
    for so in package.glob("usr/lib/*/libretro/*.so"):
        told = run("qemu-arm", "-L", "/", "/tmp/load", so).split("|")
        assert told[0] == "1" and told[1]


def test_stripped(package):
    for p in programs(package):
        assert ".debug_info" not in run("readelf", "-S", "-W", p)


def test_extras_bring_their_marker(package, name):
    """The marker is what "added" means; the games package holds the table that knows what to do with it."""
    marks = [p.name for p in package.glob("usr/share/gameshell/extras/*")]
    assert marks == ([name] if KIND[name] == "gs-extra" else [])
    if marks:
        assert re.search(r"^Depends: .*\bgs-games\b", (package / "DEBIAN/control").read_text(), re.M)


def test_lowres_brings_its_entry_of_home(package, name):
    if name == "devilutionx":
        return
    if name != "lowres-nx":
        assert not (package / "usr/share/gameshell/menu").exists()
        return
    e = menu.emulator(package / "usr/share/gameshell/menu/52_LowResNX")
    assert (e.folder, e.types) == ("LowResNX", ("nx",))
    program = "/usr/lib/gameshell/lowres-nx/LowResNX"
    assert e.run == "own:%s -disabledev yes -fullscreen yes -zoom 1 -mapping 1 -disabledelay yes" % program
    assert (package / program[1:]).stat().st_mode & 0o111


def test_devilutionx_brings_its_entry_of_home_without_libmpq(package, name):
    if name != "devilutionx":
        return
    menu_ = package / "usr/share/gameshell/menu"
    assert (menu_ / "34_DevilutionX.app").read_text().strip() == "devilutionx"
    assert not (menu_ / "DevilutionX.png").exists()        # Home's own grey icon, in the skin; one here would win over it
    here = package / "usr/lib/gameshell/devilutionx"
    assert (here / "devilutionx").stat().st_mode & 0o111 and (here / "unpack_and_minify_mpq").stat().st_mode & 0o111
    assert (here / "assets/fonts").is_dir()
    # an MPQ reader (the GPL's libmpq) only in the separate tool, never in the game; the build checks the symbols
    assert b"(listfile)" not in (here / "devilutionx").read_bytes() and b"(listfile)" in (here / "unpack_and_minify_mpq").read_bytes()


def test_license_travels_along(package, name):
    text = next(package.glob("usr/share/doc/*/copyright")).read_text(errors="replace")
    for r in (r for r in ROWS if r["name"] == name):
        assert r["url"] in text and r["commit"] in text and "May be passed on: " + r["share"] in text
    assert len(text) > 1000                     # the license itself, not only its name


def test_no_bios_inside(package, name):
    with tarfile.open(next((OUT / "sources").glob(name + "-????????????.tar.xz"))) as t:
        source = [m.name for m in t if m.isfile()]
    files = [str(p) for p in package.rglob("*") if p.is_file()] + source
    bad = re.compile(r"(\.rom|bios[^/]*\.bin|scph\d+[^/]*|kick\d+[^/]*|coleco[^/]*\.(rom|bin|col))$", re.I)
    assert [f for f in files if bad.search(f) and not FREE.search(f)] == []
    assert len(source) > 10


def test_source_is_there_to_publish(name):
    for r in [r for r in ROWS if r["name"] == name][:1]:
        assert (OUT / "sources" / ("%s-%s.tar.xz" % (name, r["commit"][:12]))).exists()


def test_our_changes_are_published(package, name):
    ours = {p.name for p in (SRC / "emulators/patches" / name).glob("*.patch")}
    assert {p.name for p in package.glob("usr/share/doc/*/patches/*")} == ours


def test_license_page_is_complete(name):
    page = Path("/docs/os/licenses.md").read_text()
    for r in (r for r in ROWS if r["name"] == name):
        assert r["url"] in page and r["commit"] in page and r["share"] in page


def test_every_source_is_pinned():
    for r in ROWS:
        assert re.fullmatch(r"[0-9a-f]{40}", r["commit"]) and r["share"] in ("freely", "free of charge only") and len(r) == 9


# ---- really playing, on this PC: the ARM RetroArch of the image, with our emulators, without screen and sound
IMAGE = Path("/work/os/rootfs")


def play(core, game, tmp, frames=60):
    """core: one of our packages, or the name of Debian's, which are in the image."""
    ours = list((OUT / "packages").glob("gs-emu-%s_*.deb" % core))
    if ours:
        run("dpkg-deb", "-x", ours[0], tmp / core)
    so = next((tmp / core).glob("usr/lib/*/libretro/*.so")) if ours else IMAGE / ("usr/lib/arm-linux-gnueabihf/libretro/%s_libretro.so" % core)
    cfg = tmp / "quiet.cfg"
    cfg.write_text("".join('%s_driver = "null"\n' % d for d in ("video", "audio", "input", "input_joypad")) + 'config_save_on_exit = "false"\nsort_savefiles_enable = "false"\nsavefile_directory = "%s"\n' % tmp)
    return subprocess.run(["timeout", "60", "qemu-arm", "-cpu", "cortex-a7", "-L", IMAGE, IMAGE / "usr/bin/retroarch", "--verbose", "--config", cfg,
                           "--max-frames=%d" % frames, "-L", so, game],
                          env={"HOME": str(tmp), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True, errors="replace")


@pytest.mark.skipif(not (IMAGE / "usr/bin/retroarch").exists(), reason="no image with RetroArch: run os/build.sh image")
def test_game_gear_game_with_extra_bytes_at_its_end(tmp_path):
    """0.5 played these; the current Gearsystem refused them until our patch."""
    game = tmp_path / "a.gg"
    game.write_bytes(bytes(65536) + b"x" * 203)
    r = play("gearsystem", game, tmp_path)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]


def test_gpsp_saves_in_the_saves_folder(save_games, tmp_path):
    """With no save yet it went on to keep them beside the game."""
    code, out = alone("gpsp-standalone", "gpsp", save_games / "MGBA/savetest.gba", tmp_path)
    assert code == 0 and (tmp_path / "saves/savetest.sav").read_bytes()[:2] == b"GS"
    assert not (save_games / "MGBA/savetest.sav").exists()


def alone(package, program, game, tmp, seconds=6):
    """A standalone program for some seconds, then the system "switches off". Returns the exit code and what it printed."""
    run("dpkg-deb", "-x", next((OUT / "packages").glob("gs-emu-%s_*.deb" % package)), tmp / "pack")
    (tmp / "saves").mkdir()
    for f in ("open_gba_bios.bin", "game_config.txt"):
        if (tmp / "pack/usr/share/gameshell/gpsp" / f).exists():
            shutil.copy(tmp / "pack/usr/share/gameshell/gpsp" / f, tmp / f.replace("open_", ""))
    exe = shutil.copy(next((tmp / "pack").glob("usr/lib/gameshell/*/" + program)), tmp / program)
    r = subprocess.run(["timeout", "--preserve-status", "-s", "TERM", str(seconds), "qemu-arm", "-cpu", "cortex-a7", "-L", "/", exe, game],
                       cwd=tmp, capture_output=True, text=True, errors="replace",
                       env=dict(HOME=str(tmp), PATH="/usr/bin:/bin", SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="alsa", AUDIODEV="null", GS_SAVE_DIR=str(tmp / "saves")))
    return r.returncode, r.stdout + r.stderr


def test_pocketsnes_draws_and_saves_when_switched_off(tmp_path):
    """It ended in an endless loop at the first picture, and did not notice that the system switches off."""
    rom = bytearray(0x8000)                                 # LoROM; SEI, then a jump to itself
    rom[0:3] = b"\x78\x80\xfe"
    rom[0x7FC0:0x7FE0] = b"GAMESHELL TEST       " + bytes([0x20, 0x02, 0x05, 0x03, 0, 0, 0, 0xFF, 0xFF, 0, 0])      # battery, 8 KB of saves
    rom[0x7FFC:0x7FFE] = b"\x00\x80"
    game = tmp_path / "a b.sfc"
    game.write_bytes(rom)
    code, out = alone("pocketsnes", "PocketSNES", game, tmp_path)
    assert code == 0, out[-1500:]
    assert (tmp_path / "saves/a b.srm").stat().st_size == 8192


def test_gpsp_runs_its_translated_code(tmp_path):
    """It crashed at its first translated instruction on kernels since 5.8, and waited for a key because of the free BIOS."""
    game = tmp_path / "a b.gba"
    game.write_bytes(b"\xfe\xff\xff\xea" + bytes(0x10000 - 4))       # ARM: a jump to itself
    code, out = alone("gpsp-standalone", "gpsp", game, tmp_path)
    assert code == 0 and "incorrect BIOS" not in out, out[-1500:]


@pytest.fixture(scope="module")
def save_games(tmp_path_factory):
    d = tmp_path_factory.mktemp("games")
    subprocess.run([sys.executable, SRC / "probes/save_games.py", d], check=True)
    return d


@pytest.mark.skipif(not (IMAGE / "usr/bin/retroarch").exists(), reason="no image with RetroArch: run os/build.sh image")
@pytest.mark.parametrize("game, cores", [
    ("NESTOPIA/savetest.nes", ["nestopia"] * 3), ("SFC9X/savetest.sfc", ["snes9x2005-plus"] * 3), ("PicoDrive/savetest.gen", ["picodrive"] * 3),
    ("GGEAR/savetest.gg", ["gearsystem"] * 3),
    # one folder for all of them, as on 0.5: each has to go on from what another one saved
    ("MGBA/savetest.gba", ["mgba", "gpsp", "mgba", "gpsp"]), ("MGBA/savetest.gb", ["mgba", "gambatte", "mgba", "gambatte"])])
def test_saves_are_kept_and_shared(save_games, tmp_path, game, cores):
    counts = []
    for c in cores:
        r = play(c, save_games / game, tmp_path, 90)
        assert r.returncode == 0, (r.stdout + r.stderr)[-1000:]
        save = (tmp_path / "savetest.srm").read_bytes().replace(b"\0", b"") if "gen" in game else (tmp_path / "savetest.srm").read_bytes()
        assert save[:2] == b"GS"
        counts.append(save[2])
    assert [b - a for a, b in zip(counts, counts[1:])] == [1] * (len(cores) - 1)
