"""gsbase.update with the real apt and dpkg, on the throwaway test container itself."""
import fcntl
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
import pytest
from conftest import SRC, run
from gsbase import update

SOURCES = Path("/etc/apt/sources.list.d")


def package(d, name, version, postinst=None, depends="", preinst=None):
    p = d / "build"
    shutil.rmtree(p, ignore_errors=True)
    (p / "DEBIAN").mkdir(parents=True), (p / "usr/share" / name).mkdir(parents=True)
    (p / "usr/share" / name / "version").write_text(version)
    (p / "DEBIAN/control").write_text("Package: %s\nVersion: %s\nArchitecture: all\nMaintainer: x\n%sDescription: test\n" % (name, version, "Depends: %s\n" % depends if depends else ""))
    if postinst:
        (p / "DEBIAN/postinst").write_text("#!/bin/sh\n" + postinst), (p / "DEBIAN/postinst").chmod(0o755)
    if preinst:
        (p / "DEBIAN/preinst").write_text("#!/bin/sh\n" + preinst), (p / "DEBIAN/preinst").chmod(0o755)
    deb = d / "packages" / ("%s_%s_all.deb" % (name, version))
    deb.parent.mkdir(exist_ok=True)
    run("dpkg-deb", "--root-owner-group", "-b", p, deb)
    return deb


@pytest.fixture
def repo():
    tmp_path = Path(tempfile.mkdtemp(dir="/srv"))       # apt reads as user _apt, which cannot look into pytest's folders
    tmp_path.chmod(0o755)
    keep = {f: f.read_bytes() for f in list(SOURCES.iterdir())}
    for f in keep:
        f.unlink()

    class Repo:
        dir = tmp_path / "repo"

        def add(self, *a, **k): return package(tmp_path, *a, **k)

        def publish(self, key="keys"):
            env = dict(os.environ, GS_KEYS=str(tmp_path / key))
            run("sh", SRC / "repo.sh", tmp_path / "packages", self.dir, env=env)
            if not (tmp_path / "trusted.asc").exists():
                shutil.copy(self.dir / "key.asc", tmp_path / "trusted.asc")
            (SOURCES / "gameshell.sources").write_text(update.source("file:%s" % self.dir, "testing", tmp_path / "trusted.asc"))
    yield Repo()
    for f in SOURCES.iterdir():
        f.unlink()
    for f, data in keep.items():
        f.write_bytes(data)
    subprocess.run(["dpkg", "--purge", "--force-all", "gs-thing", "gs-other", "gs-extra-a", "gs-extra-b", "lib-a", "lib-ab"], capture_output=True)
    shutil.rmtree("/var/lib/apt/lists", ignore_errors=True)
    shutil.rmtree(tmp_path)


def installed(name):
    r = subprocess.run(["dpkg-query", "-W", "-f", "${Version} ${db:Status-Status}", name], capture_output=True, text=True)
    return r.stdout


def test_upgrade_installs_the_newer_version(repo):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    repo.add("gs-thing", "1.1")
    repo.publish()
    assert update.check() == [("gs-thing", "1.0", "1.1")]
    assert update.install() == 0
    assert installed("gs-thing") == "1.1 installed"
    assert update.check() == []


def test_altered_repository_is_refused(repo, capsys):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    repo.add("gs-thing", "1.1")
    repo.publish()
    r = repo.dir / "dists/testing/InRelease"
    r.write_text(r.read_text().replace("testing", "tesTing", 1))
    assert update.install() == 1
    assert "trusted" in capsys.readouterr().out and installed("gs-thing") == "1.0 installed"


def test_repository_signed_by_someone_else_is_refused(repo, capsys):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    repo.publish()
    repo.add("gs-thing", "1.1")
    repo.publish(key="other-keys")
    assert update.install() == 1
    assert "trusted" in capsys.readouterr().out and installed("gs-thing") == "1.0 installed"


def test_interrupted_update_is_repaired(repo):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    half = repo.add("gs-thing", "1.1")
    repo.publish()
    run("dpkg", "--unpack", half)                       # the power went here
    assert installed("gs-thing") == "1.1 unpacked"
    assert update.install() == 0
    assert installed("gs-thing") == "1.1 installed"


def test_a_package_whose_setup_failed_is_unpacked_again(repo):
    # love on an older card: 99mmdebstrap leaves out a file its setup needs; the next gs-base lets it in again
    def settings(version, text, conffile):
        p = repo.dir.parent / "cfg"
        shutil.rmtree(p, ignore_errors=True)
        (p / "DEBIAN").mkdir(parents=True), (p / "etc/dpkg/dpkg.cfg.d").mkdir(parents=True)
        (p / "etc/dpkg/dpkg.cfg.d/gs-test-1").write_text(text)
        if conffile:
            (p / "DEBIAN/conffiles").write_text("/etc/dpkg/dpkg.cfg.d/gs-test-1\n")
        (p / "DEBIAN/control").write_text("Package: gs-other\nVersion: %s\nArchitecture: all\nMaintainer: x\nDescription: t\n" % version)
        deb = repo.dir.parent / "packages" / ("gs-other_%s_all.deb" % version)
        deb.parent.mkdir(exist_ok=True)
        run("dpkg-deb", "--root-owner-group", "-b", p, deb)
        return deb
    always = Path("/etc/dpkg/dpkg.cfg.d/gs-test-0")
    always.write_text("path-exclude=/usr/share/gs-thing/version\n")
    try:
        run("dpkg", "-i", settings("1", "# nothing yet\n", conffile=True))
        settings("2", "path-include=/usr/share/gs-thing/version\n", conffile=False)
        deb = repo.add("gs-thing", "1.0", postinst="test -f /usr/share/gs-thing/version\n")
        repo.publish()
        assert subprocess.run(["dpkg", "-i", deb], capture_output=True).returncode != 0
        assert installed("gs-thing") == "1.0 half-configured"
        assert update.install() == 0
        assert installed("gs-other") == "2 installed" and installed("gs-thing") == "1.0 installed"
    finally:
        always.unlink()


def test_offline_gives_a_clear_message(repo, capsys):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    repo.publish()
    f = SOURCES / "gameshell.sources"
    f.write_text(f.read_text().replace("file:%s" % repo.dir, "http://nowhere.invalid/repo"))
    assert update.install() == 2
    assert "No connection" in capsys.readouterr().out and installed("gs-thing") == "1.0 installed"


def test_changed_settings_file_is_kept_without_asking(repo):
    def build(version):
        p = repo.dir.parent / "conf"
        shutil.rmtree(p, ignore_errors=True)
        (p / "DEBIAN").mkdir(parents=True), (p / "etc").mkdir()
        (p / "etc/gs-other.conf").write_text("default " + version + "\n")
        (p / "DEBIAN/conffiles").write_text("/etc/gs-other.conf\n")
        (p / "DEBIAN/control").write_text("Package: gs-other\nVersion: %s\nArchitecture: all\nMaintainer: x\nDescription: t\n" % version)
        deb = repo.dir.parent / "packages" / ("gs-other_%s_all.deb" % version)
        deb.parent.mkdir(exist_ok=True)
        run("dpkg-deb", "--root-owner-group", "-b", p, deb)
        return deb
    run("dpkg", "-i", build("1"))
    Path("/etc/gs-other.conf").write_text("mine\n")
    build("2"), repo.publish()
    assert update.install() == 0
    assert installed("gs-other") == "2 installed" and Path("/etc/gs-other.conf").read_text() == "mine\n"


def test_apt_never_offers_to_remove_a_kernel(tmp_path):
    """"apt autoremove" would take the modules away from the kernel that "prev" still needs."""
    conf = SRC / "base/files/etc/apt/apt.conf.d/50gameshell"
    out = run("env", "APT_CONFIG=%s" % conf, "apt-config", "dump", "APT::NeverAutoRemove")
    kept = re.findall(r'"(.+)";', out)
    assert any(re.search(k, "gs-kernel-6.18.67-gs8") for k in kept)


# ---- with the launcher watching
@pytest.fixture
def told(tmp_path, monkeypatch):
    seen = []
    real = update.Teller.__call__

    def keep(self, **now):
        real(self, **now)
        seen.append(json.loads((tmp_path / "state.json").read_text()))
    monkeypatch.setattr(update.Teller, "__call__", keep)
    monkeypatch.setattr(update, "STATE", tmp_path / "state.json")
    return seen


def test_look_says_how_many_and_how_big(repo):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    new = repo.add("gs-thing", "1.1")
    repo.publish()
    assert update.look() == {"why": "", "packages": ["gs-thing"], "bytes": new.stat().st_size}
    (SOURCES / "gameshell.sources").write_text((SOURCES / "gameshell.sources").read_text().replace("file:%s" % repo.dir, "http://nowhere.invalid/repo"))
    assert update.look()["why"] == "offline"


def test_progress_is_told(repo, told):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    repo.add("gs-thing", "1.1"), repo.publish()
    assert update.main(["--tell", "install"]) == 0 and installed("gs-thing") == "1.1 installed"
    assert told[0] == {"phase": "looking", "percent": 0} and told[-1] == {"phase": "done", "percent": 100, "why": "", "restart": False}
    percents = [t["percent"] for t in told if t["phase"] == "installing"]
    assert len(percents) > 2 and percents == sorted(percents) and max(percents) <= 100


def test_why_it_failed_is_told(repo, told):
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    repo.add("gs-thing", "1.1", postinst="exit 1\n"), repo.publish()
    assert update.main(["--tell", "install"]) == 1 and told[-1]["why"] == "half"
    f = SOURCES / "gameshell.sources"
    good = f.read_text()
    f.write_text(good.replace("file:%s" % repo.dir, "http://nowhere.invalid/repo"))
    assert update.main(["--tell", "install"]) == 2 and told[-1]["why"] == "offline"
    f.write_text(good)
    r = repo.dir / "dists/testing/InRelease"
    r.write_text(r.read_text().replace("testing", "tesTing", 1))
    assert update.main(["--tell", "install"]) == 1 and told[-1]["why"] == "untrusted"


def test_a_crash_is_told_too(told, monkeypatch):
    monkeypatch.setattr(update, "_refresh", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        update.main(["--tell", "install"])
    assert told[-1]["phase"] == "done" and told[-1]["why"] == "half"


def test_nothing_is_told_without_the_launcher(repo, told):
    repo.add("gs-thing", "1.0"), repo.publish()
    assert update.main(["install"]) == 0 and told == []


@pytest.mark.parametrize("name", ["gs-kernel", "gs-sleep"])
def test_what_starts_the_gameshell_asks_for_a_restart(repo, told, name):
    run("dpkg", "-i", repo.add(name, "1.0"))
    repo.add(name, "1.1"), repo.publish()
    try:
        assert update.main(["--tell", "install"]) == 0 and told[-1]["restart"] is True
    finally:
        subprocess.run(["dpkg", "--purge", "--force-all", name], capture_output=True)


def test_add_and_remove_one_package(repo, told):
    repo.add("gs-thing", "1.0"), repo.add("gs-other", "1.0"), repo.publish()
    assert update.main(["--tell", "add", "gs-thing"]) == 0 and installed("gs-thing") == "1.0 installed" and told[-1]["why"] == ""
    assert update.main(["--tell", "remove", "gs-thing"]) == 0 and "installed" not in installed("gs-thing").split()
    assert installed("gs-other") == ""
    assert update.main(["--tell", "add", "gs-nothing"]) == 1 and told[-1]["why"] == "half"
    for bad in (["add"], ["add", "-o=x"], ["add", "a b"], ["remove", "../x"]):
        assert update.main(bad) == 2


def test_a_removed_emulator_stays_removed_after_an_update(repo):
    """gs-games only recommends them."""
    def games(version):
        deb = repo.add("gs-other", version)
        run("dpkg-deb", "-R", deb, repo.dir.parent / "x")
        c = repo.dir.parent / "x/DEBIAN/control"
        c.write_text(c.read_text() + "Recommends: gs-thing\n")
        run("dpkg-deb", "--root-owner-group", "-b", repo.dir.parent / "x", deb)
        shutil.rmtree(repo.dir.parent / "x")
        return deb
    conf = Path("/etc/apt/apt.conf.d/50gameshell")
    shutil.copy(SRC / "base/files/etc/apt/apt.conf.d/50gameshell", conf)
    try:
        run("dpkg", "-i", repo.add("gs-thing", "1.0"), games("1.0"))
        repo.publish()
        assert update.remove("gs-thing") == 0
        repo.add("gs-thing", "1.1"), games("1.1"), repo.publish()
        assert update.install() == 0 and installed("gs-other") == "1.1 installed" and "installed" not in installed("gs-thing").split()
    finally:
        conf.unlink()


def test_an_emulator_comes_back_from_the_card(repo, told, monkeypatch, tmp_path):
    """Until our packages have a public address, the card has them with it. Then it also works without Wi-Fi."""
    kept = Path(tempfile.mkdtemp(dir="/srv"))
    kept.chmod(0o755)
    monkeypatch.setattr(update, "KEPT", kept)
    shutil.move(repo.add("gs-thing", "1.0"), kept)
    repo.add("gs-other", "1.0"), repo.publish()
    try:
        assert update.main(["--tell", "add", "gs-thing"]) == 0 and installed("gs-thing") == "1.0 installed" and told[-1]["why"] == ""
        run("dpkg", "--purge", "gs-thing")
        f = SOURCES / "gameshell.sources"
        good = f.read_text()
        f.write_text(good.replace("file:%s" % repo.dir, "http://nowhere.invalid/repo"))
        assert update.main(["--tell", "add", "gs-thing"]) == 0 and installed("gs-thing") == "1.0 installed"
        assert update.main(["--tell", "add", "gs-other"]) == 2 and told[-1]["why"] == "offline"
        run("dpkg", "--purge", "gs-thing")
        f.write_text(good)
        repo.add("gs-thing", "1.1"), repo.publish()         # a newer one is taken instead
        assert update.main(["--tell", "add", "gs-thing"]) == 0 and installed("gs-thing") == "1.1 installed"
    finally:
        shutil.rmtree(kept)


# ---- the extras of Settings > Extras
@pytest.fixture
def extras(repo, monkeypatch, tmp_path):
    """gs-extra-a needs lib-a and lib-ab, gs-extra-b needs lib-ab and gs-thing, which is there already."""
    monkeypatch.setattr(update, "CAME", tmp_path / "gameshell/extras-came")
    run("dpkg", "-i", repo.add("gs-thing", "1.0"))
    repo.debs = [repo.add("lib-a", "1.0"), repo.add("lib-ab", "1.0"), repo.add("gs-extra-a", "1.0", depends="lib-a, lib-ab"),
                 repo.add("gs-extra-b", "1.0", depends="lib-ab, gs-thing")]
    repo.publish()
    return repo


def all_installed():
    out = run("dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n")
    return {l.split()[0] for l in out.splitlines() if l.endswith(" installed")}


def came():
    return set(update.CAME.read_text().split()) if update.CAME.exists() else set()


def test_adding_and_removing_every_extra_leaves_the_same_packages(extras, told):
    before = all_installed()
    assert update.main(["--tell", "extra-add", "gs-extra-a", "gs-extra-b"]) == 0 and told[-1]["why"] == ""
    assert all_installed() == before | {"gs-extra-a", "gs-extra-b", "lib-a", "lib-ab"} and came() == {"lib-a", "lib-ab"}
    assert update.extra_remove(["gs-extra-a"]) == 0 and all_installed() == before | {"gs-extra-b", "lib-ab"} and came() == {"lib-ab"}
    assert update.main(["--tell", "extra-remove", "gs-extra-b"]) == 0 and all_installed() == before and not came()


@pytest.fixture
def cut(extras, tmp_path, monkeypatch):
    """The power goes while lib-a is being unpacked, the first time only: dpkg is killed where a real cut leaves it, and
    gs-update does not live to repair it."""
    extras.debs[0] = extras.add("lib-a", "1.0", preinst="[ -e %s/cut ] || { touch %s/cut; kill -9 $PPID; }\n" % (tmp_path, tmp_path))
    extras.publish()
    extras.before = all_installed()
    with monkeypatch.context() as m:
        m.setattr(update, "_failed", lambda: [])
        assert update.extra_add(["gs-extra-a"]) == 1
    assert "half-installed" in installed("lib-a") and "lib-a" in came()
    return extras


def test_adding_works_after_a_power_cut_while_unpacking(cut):
    assert update.extra_size(["gs-extra-a"])["why"] == ""       # the page asks this first
    assert update.extra_add(["gs-extra-a"]) == 0
    assert all_installed() == cut.before | {"gs-extra-a", "lib-a", "lib-ab"} and came() == {"lib-a", "lib-ab"}
    assert update.extra_remove(["gs-extra-a"]) == 0 and all_installed() == cut.before and not came()


def test_a_newer_version_also_repairs_it(cut):
    (cut.dir.parent / "packages/lib-a_1.0_all.deb").unlink()
    cut.add("lib-a", "1.1"), cut.publish()
    assert update.extra_add(["gs-extra-a"]) == 0 and installed("lib-a") == "1.1 installed"


def test_removing_works_after_a_power_cut_too(cut):
    assert update.extra_remove(["gs-extra-a"]) == 0
    assert all_installed() == cut.before and not came() and installed("lib-a") in ("", " not-installed")


def test_removing_works_after_a_power_cut_without_wifi(cut):
    f = SOURCES / "gameshell.sources"
    f.write_text(f.read_text().replace("file:%s" % cut.dir, "http://nowhere.invalid/repo"))
    assert update.extra_remove(["gs-extra-a"]) == 0
    assert all_installed() == cut.before and not came() and installed("lib-a") in ("", " not-installed")


def test_an_update_repairs_it_too(cut):
    assert update.install() == 0 and installed("lib-a") == "1.0 installed"


def test_what_something_else_needs_by_now_stays(extras):
    run("dpkg", "-i", extras.add("gs-other", "1.0"))
    assert update.extra_add(["gs-extra-a"]) == 0
    extras.add("gs-other", "1.1", depends="lib-a"), extras.publish()
    assert update.install() == 0
    before = all_installed()
    assert update.extra_remove(["gs-extra-a"]) == 0 and all_installed() == before - {"gs-extra-a", "lib-ab"}


def test_what_came_with_it_is_known_even_when_adding_broke(extras):
    before = all_installed()
    extras.add("lib-a", "1.0", postinst="exit 1\n"), extras.publish()
    assert update.extra_add(["gs-extra-a"]) == 1 and {"lib-a", "lib-ab"} <= came()
    extras.add("lib-a", "1.1"), extras.publish()
    assert update.extra_add(["gs-extra-a"]) == 0 and installed("lib-a") == "1.1 installed"
    assert update.extra_remove(["gs-extra-a"]) == 0 and all_installed() == before


def test_an_automatic_package_of_ours_is_not_swept_away(extras):
    """What the image brought may look unneeded to apt."""
    run("apt-mark", "auto", "gs-thing")
    assert update.extra_add(["gs-extra-b"]) == 0 and came() == {"lib-ab"}
    assert update.extra_remove(["gs-extra-b"]) == 0
    assert installed("gs-thing") == "1.0 installed" and "installed" not in installed("lib-ab").split()


def test_the_size_is_told(extras, capsys):
    capsys.readouterr()
    assert update.main(["extra-size", "gs-extra-a"]) == 0
    size = sum(d.stat().st_size for d in extras.debs[:3])
    assert json.loads(capsys.readouterr().out) == {"why": "", "bytes": size, "room": True}
    assert installed("gs-extra-a") == installed("lib-a") == ""          # asking changes nothing
    assert update.extra_size(["gs-extra-none"])["why"] == "list"
    f = SOURCES / "gameshell.sources"
    f.write_text(f.read_text().replace("file:%s" % extras.dir, "http://nowhere.invalid/repo"))
    assert update.extra_size(["gs-extra-a"])["why"] == "offline"


def test_no_room_changes_nothing(extras, told, monkeypatch):
    before, noted = all_installed(), came()
    monkeypatch.setattr(update.shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(10 ** 9, 10 ** 9 - 10 ** 6, 10 ** 6))
    assert update.extra_size(["gs-extra-a"])["room"] is False
    assert update.main(["--tell", "extra-add", "gs-extra-a"]) == 1 and told[-1]["why"] == "space"
    assert all_installed() == before and came() == noted


@pytest.mark.parametrize("said, size", [
    ("After this operation, 300 MB of additional disk space will be used.", 300_000_000),
    ("After this operation, 1,024 kB of additional disk space will be used.", 1_024_000),
    ("After this operation, 12.5 kB of additional disk space will be used.", 12_500),
    ("After this operation, 1.2 GB of additional disk space will be used.", 1_200_000_000),
    ("After this operation, 0 B of additional disk space will be used.", 0),
    ("After this operation, 5,120 B disk space will be freed.", 0),
    ("0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.", 0),
])
def test_reading_apts_sizes(said, size):
    assert update._more_space("Reading package lists...\n%s\n" % said) == size


def test_only_extras(extras):
    before = all_installed()
    for bad in (["extra-add", "gs-emu-pcsx"], ["extra-add", "-o=x"], ["extra-add"], ["extra-remove", "gs-thing"], ["extra-size", "gs-extra-a", "gs-thing"],
                ["extra-remove"], ["extra-add", "gs-extra-"], ["extra-add", "gs-extra-a/testing"]):
        assert update.main(bad) == 2
    assert all_installed() == before


# ---- never at a raised speed (Settings > Speed)
class Answers:
    """In place of the helper: answers after a moment, or never."""
    def __init__(self, path, answer, after=0.0):
        self.asked, self.answered, self.answer, self.after = [], None, answer, after
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(str(path)), self.server.listen()
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        c, _ = self.server.accept()
        with c, c.makefile("rwb") as f:
            c_line = f.readline()
            self.asked.append(json.loads(c_line))
            time.sleep(self.after)
            if self.answer is not None:
                self.answered = time.monotonic()
                f.write(b'{"event": "volume", "value": 3}\n' + json.dumps(self.answer).encode() + b"\n"), f.flush()
            f.readline()


@pytest.fixture
def speed(tmp_path, monkeypatch):
    for name, value in (("LOCK", tmp_path / "run/lock"), ("HELPER", tmp_path / "socket"), ("BOOST", tmp_path / "boost"), ("WAIT", 5)):
        monkeypatch.setattr(update, name, value)
    (tmp_path / "boost").write_text("1\n")
    return tmp_path


def held():
    with open(update.LOCK, "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return False
        except BlockingIOError:
            return True


def test_normal_speed_before_anything_is_written(speed):
    helper = Answers(speed / "socket", {"id": 1, "ok": True, "value": None}, after=0.3)
    with pytest.raises(KeyError):
        with update.normal_speed():
            assert helper.answered and helper.asked == [{"id": 1, "do": "speed-hold"}] and held()
            raise KeyError
    assert not held() and (speed / "boost").read_text() == "1\n"        # the helper has done it, not we


@pytest.mark.parametrize("answer", ["nobody", None, {"id": 1, "ok": False, "error": "That command does not exist."}])
def test_without_an_answer_it_switches_boost_off_itself(speed, monkeypatch, answer):
    monkeypatch.setattr(update, "WAIT", 0.2)
    if answer != "nobody":
        helper = Answers(speed / "socket", answer)          # kept: its socket has to stay open
    with update.normal_speed():
        assert (speed / "boost").read_text().strip() == "0" and held()
    assert not held()


def test_a_kernel_without_the_switch_is_no_trouble(speed):
    (speed / "boost").unlink()
    with update.normal_speed():
        assert held()
    assert not (speed / "boost").exists()


def test_two_at_a_time_both_hold_it(speed):
    with update.normal_speed():
        with update.normal_speed():
            pass
        assert held()


def test_only_what_changes_something_holds_the_speed(speed, monkeypatch):
    seen = []
    for name in ("install", "add", "remove", "extra_add", "extra_remove"):
        monkeypatch.setattr(update, name, lambda *a, name=name: seen.append((name, held())) or 0)
    for name, value in (("check", []), ("look", {}), ("extra_size", {})):
        monkeypatch.setattr(update, name, lambda *a, name=name, value=value: seen.append((name, update.LOCK.exists() and held())) or value)
    for argv in (["check"], ["check", "--json"], ["extra-size", "gs-extra-a"], ["install"], ["--tell", "install"], ["add", "gs-emu-a"], ["remove", "gs-emu-a"],
                 ["extra-add", "gs-extra-a"], ["extra-remove", "gs-extra-a"]):
        assert update.main(argv) == 0
    assert seen == [("check", False), ("look", False), ("extra_size", False), ("install", True), ("install", True), ("add", True), ("remove", True),
                    ("extra_add", True), ("extra_remove", True)]
