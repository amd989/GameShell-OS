"""The picture effects that RetroArch's menu offers: names, files, licenses, and whether a GLES 2 chip can read them."""
import re
import subprocess
from pathlib import Path

import pytest

from conftest import SRC

FOLDER = SRC / "games/files/usr/share/gameshell/shaders"
NAMES = {"Sharp": "sharp-bilinear-simple", "Game Boy Advance colors": "gba-color", "Game Boy Color colors": "gbc-color", "LCD grid": "zfast_lcd",
         "LCD lines": "lcd1x", "Scanlines (TV)": "sharp-bilinear-scanlines", "Old TV (TV)": "zfast_crt"}
COMMIT = "69d34290a8bb300764b7fcf4171c820874c6e09a"


def test_the_menu_shows_these_names():
    assert sorted(f.stem for f in FOLDER.glob("*.glslp")) == sorted(NAMES)
    assert sorted(f.stem for f in (FOLDER / "shaders").iterdir()) == sorted(NAMES.values())


@pytest.mark.parametrize("name", NAMES)
def test_a_preset_leads_to_its_effect(name):
    lines = dict(re.findall(r"^(\w+) = (.+)$", (FOLDER / (name + ".glslp")).read_text(), re.M))
    assert lines["shaders"] == "1" and lines["shader0"] == "shaders/%s.glsl" % NAMES[name]
    assert (FOLDER / lines["shader0"]).is_file() and lines["filter_linear0"] in ("true", "false")


@pytest.mark.parametrize("part, stage", [("VERTEX", "vert"), ("FRAGMENT", "frag")])
@pytest.mark.parametrize("file", NAMES.values())
def test_the_chip_can_read_it(tmp_path, file, part, stage):
    """With the lines that RetroArch puts in front."""
    whole = tmp_path / ("effect." + stage)
    whole.write_text("#version 100\n#define %s\n#define PARAMETER_UNIFORM\n%s" % (part, (FOLDER / "shaders" / (file + ".glsl")).read_text()))
    r = subprocess.run(["glslangValidator", whole], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("file", NAMES.values())
def test_its_license_is_named(file):
    assert re.search("public domain|GNU General Public License", (FOLDER / "shaders" / (file + ".glsl")).read_text(), re.I)
    text = Path("/docs/os/licenses.md").read_text()
    assert "/%s.glsl`" % file in text and COMMIT in text
