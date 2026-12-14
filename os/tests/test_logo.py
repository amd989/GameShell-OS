"""The picture that is on the screen from the kernel's first moment until the menu."""
import subprocess
import sys

from conftest import SRC

LOADING = SRC / "launcher/files/usr/share/gameshell/skins/default/wallpaper/loading.png"


def test_logo_is_what_the_kernel_takes(tmp_path):
    """Letters and numbers (P3), at most 224 colours, the size of the screen."""
    subprocess.run([sys.executable, SRC / "kernel/logo.py", LOADING, tmp_path / "logo.ppm"], check=True)
    words = (tmp_path / "logo.ppm").read_text().split()
    assert words[:4] == ["P3", "320", "240", "255"] and len(words) == 4 + 320 * 240 * 3
    dots = set(zip(words[4::3], words[5::3], words[6::3]))
    assert 2 <= len(dots) <= 224
    middle = [words[4 + (120 * 320 + x) * 3] for x in range(320)]
    assert len(set(middle)) > 1                                 # something is drawn there
