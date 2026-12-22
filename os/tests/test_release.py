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


# ---- gs-release: the build number and the key of the updates
def test_the_key_is_the_owners():
    out = subprocess.run(["gpg", "--show-keys", "--with-colons", str(SRC / "release/alejandro-md.asc")], capture_output=True, text=True).stdout
    assert any(l.startswith("fpr:") and l.rstrip(":").endswith("7802971A833983DD60CD4C1F68A66E3B0EA6F825") for l in out.splitlines())


def test_gs_release_carries_the_build_and_the_key(tmp_path):
    subprocess.run(["sh", str(SRC / "release/package.sh"), str(tmp_path)], env={"GS_BUILD": "42", "PATH": "/usr/bin:/bin"}, check=True)
    deb = next(tmp_path.glob("gs-release_*.deb"))
    fields = subprocess.run(["dpkg-deb", "-f", str(deb)], capture_output=True, text=True).stdout
    assert "Package: gs-release" in fields and "Version: 42" in fields
    files = subprocess.run(["dpkg-deb", "-c", str(deb)], capture_output=True, text=True).stdout
    assert "./usr/share/gameshell/build" in files and "./usr/share/keyrings/gameshell.gpg" in files
