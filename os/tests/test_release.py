"""Stage 5: the first release. Scripts under os/release/, the release package and the workflows."""
import subprocess

import pytest

from conftest import SRC


def public(*paths):
    return subprocess.run(["sh", str(SRC / "release/check-public.sh")], input="".join(p + "\n" for p in paths),
                          capture_output=True, text=True)


def test_a_clean_list_passes():
    assert public("README.md", "os/build.sh", "os/tests/data/cart.p8.png").returncode == 0


@pytest.mark.parametrize("path", [".superpowers/sdd/x.md", "games/Zelda.gba", "os/base/BCM4343A0.hcd", "keys/id_ed25519",
                                  "os/out/a.deb"])
def test_private_things_are_refused(path):
    r = public(path)
    assert r.returncode == 1 and path in r.stdout


def test_a_public_key_is_fine():
    assert public("keys/id_ed25519.pub").returncode == 0
