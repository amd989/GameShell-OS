"""What the package gs-games does when it is installed, also a second time and on a device in trouble."""
import os
import subprocess
from conftest import SRC


def install(root):
    return subprocess.run(["sh", SRC / "games/postinst", "configure"], env={"DPKG_ROOT": str(root), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)


def test_twice_without_a_games_part(tmp_path):
    """The link leads nowhere while the games part is missing. The second update stopped there, and blocked all others."""
    (tmp_path / "home/cpi").mkdir(parents=True)
    for _ in range(2):
        r = install(tmp_path)
        assert r.returncode == 0, r.stderr
        assert os.readlink(tmp_path / "home/cpi/apps/emulators/bios") == "/data/bios"


def test_the_players_own_folder_stays(tmp_path):
    (tmp_path / "home/cpi/apps/emulators/bios").mkdir(parents=True)
    (tmp_path / "home/cpi/apps/emulators/bios/mine.bin").touch()
    assert install(tmp_path).returncode == 0 and (tmp_path / "home/cpi/apps/emulators/bios/mine.bin").exists()


def test_before_the_user_exists(tmp_path):
    assert install(tmp_path).returncode == 0 and not (tmp_path / "home").exists()
