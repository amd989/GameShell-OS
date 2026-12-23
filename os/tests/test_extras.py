"""Stage 6: what D.E.O.T. V2 had on top of ClockworkOS 0.5, added from Settings > Extras."""
import subprocess

from conftest import SRC, VERSIONS
from gsgames import extras
from gsgames.systems import ENTRIES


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
        ("pcsx-rearmed", "PlayStation (RetroArch)"), ("drastic", "Nintendo DS"), ("lowres-nx", "LowRes NX")]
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
