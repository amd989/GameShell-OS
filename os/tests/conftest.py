import re, subprocess, sys
from pathlib import Path
import pytest

SRC, OUT = Path("/src"), Path("/out")
sys.path[:0] = [str(SRC / "base"), str(SRC / "games"), str(SRC / "launcher")]
VERSIONS = dict(l.split("=", 1) for l in (SRC / "versions.env").read_text().splitlines() if "=" in l and l[0] != "#")
RELEASE = VERSIONS["KERNEL_VERSION"] + "-" + VERSIONS["KERNEL_REVISION"]


def run(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True, **kw).stdout


@pytest.fixture(scope="session")
def kernel_deb():
    found = list((OUT / "packages").glob("gs-kernel-%s_*.deb" % RELEASE))
    if not found:
        pytest.skip("no kernel package yet: run os/build.sh kernel")
    return found[0]


@pytest.fixture(scope="session")
def kernel_tree(kernel_deb, tmp_path_factory):
    d = tmp_path_factory.mktemp("kernel")
    run("dpkg-deb", "-x", kernel_deb, d)
    return d


@pytest.fixture(scope="session")
def kernel_config(kernel_tree):
    text = (kernel_tree / "usr/lib/gs-kernel" / RELEASE / "config").read_text()
    return dict(re.findall(r"^(CONFIG_\w+)=(.*)$", text, re.M))
