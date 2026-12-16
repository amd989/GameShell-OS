"""gsbase.update with the real apt and dpkg, on the throwaway test container itself."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import pytest
from conftest import SRC, run
from gsbase import update

SOURCES = Path("/etc/apt/sources.list.d")


def package(d, name, version, postinst=None):
    p = d / "build"
    shutil.rmtree(p, ignore_errors=True)
    (p / "DEBIAN").mkdir(parents=True), (p / "usr/share" / name).mkdir(parents=True)
    (p / "usr/share" / name / "version").write_text(version)
    (p / "DEBIAN/control").write_text("Package: %s\nVersion: %s\nArchitecture: all\nMaintainer: x\nDescription: test\n" % (name, version))
    if postinst:
        (p / "DEBIAN/postinst").write_text("#!/bin/sh\n" + postinst), (p / "DEBIAN/postinst").chmod(0o755)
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
    subprocess.run(["dpkg", "--purge", "--force-all", "gs-thing", "gs-other"], capture_output=True)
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


def test_new_kernel_asks_for_a_restart(repo, told):
    run("dpkg", "-i", repo.add("gs-kernel", "1.0"))
    repo.add("gs-kernel", "1.1"), repo.publish()
    try:
        assert update.main(["--tell", "install"]) == 0 and told[-1]["restart"] is True
    finally:
        subprocess.run(["dpkg", "--purge", "--force-all", "gs-kernel"], capture_output=True)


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
