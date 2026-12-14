"""gsbase.update with the real apt and dpkg, on the throwaway test container itself."""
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
