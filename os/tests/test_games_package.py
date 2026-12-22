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


UNITS = SRC / "games/files/usr/lib/systemd/system"


def unit(name):
    return dict(l.split("=", 1) for l in (UNITS / name).read_text().splitlines() if "=" in l and not l.startswith("#"))


def test_gs_add_watches_the_drop_folder():
    u = unit("gs-add.path")
    assert u["PathChanged"] == "/data/games/Add games here" and u["Unit"] == "gs-add.service"
    assert u["WantedBy"] == "multi-user.target" and "DirectoryNotEmpty" not in u     # the read-me is always there


def test_no_path_unit_waits_for_a_service_that_waits_for_it():
    # systemd starts .path, .socket and .timer units before basic.target, and a service waits for basic.target: a
    # watcher ordered after such a service (gs-add.path after gs-card) is a loop, and systemd breaks it by dropping
    # the service. The games part was then not mounted at start. Such a watcher must leave the default order.
    services = {f.name: f.read_text() for f in SRC.glob("*/files/usr/lib/systemd/system/*.service")}
    for f in [f for kind in ("path", "socket", "timer") for f in SRC.glob("*/files/usr/lib/systemd/system/*." + kind)]:
        text = f.read_text()
        after = [w for l in text.splitlines() if l.startswith("After=") for w in l[6:].split()]
        waits = [a for a in after if a in services and "DefaultDependencies=no" not in services[a]]
        assert not waits or "DefaultDependencies=no" in text, "%s waits for %s" % (f.name, waits)
        if "DefaultDependencies=no" in text:
            assert "Conflicts=shutdown.target" in text and "Before=shutdown.target" in text      # stopped at shutdown still


def test_gs_add_runs_as_cpi_after_the_card():
    u = unit("gs-add.service")
    assert u["User"] == "cpi" and "gs-card.service" in u["After"] and u["ExecStart"] == "/usr/bin/gs-add"
    assert u["RuntimeDirectory"] == "gs-add" and u["RuntimeDirectoryPreserve"] == "yes"
    assert u["WantedBy"] == "multi-user.target"       # once at start too: files copied with the card in a PC


def test_the_games_package_turns_gs_add_on():
    text = (SRC / "games/postinst").read_text()
    assert "systemctl enable gs-add.path gs-add.service" in text and "systemctl start gs-add.path" in text      # on a running device too
    assert "systemctl --no-block start gs-add.service" in text      # which makes the folder and its read-me at once


def test_warehouse_python_games_find_python():
    build = (SRC / "games/build.sh").read_text()
    depends = next(l for l in build.splitlines() if l.startswith("Depends:"))
    assert "python-is-python3" in depends and "python3-pygame" in depends      # Diner Mafia and Robosses start "python main.py"
