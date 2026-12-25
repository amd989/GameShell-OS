"""Stage 5: the first release. Scripts under os/release/, the release package and the workflows."""
import os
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


# ---- programs are marked executable in git: Windows cannot show that they are not
def modes(*lines):
    return subprocess.run(["sh", str(SRC / "release/check-modes.sh")], input="".join(l + "\n" for l in lines), capture_output=True, text=True)


def test_programs_must_be_executable_in_git():
    r = modes("100644 aaaa 0\tos/games/files/usr/bin/gs-play", "100755 aaaa 0\tos/base/files/usr/sbin/gs-card", "100644 aaaa 0\tos/launcher/postinst",
              "100644 aaaa 0\tos/build.sh")
    assert r.returncode == 1
    assert "os/games/files/usr/bin/gs-play" in r.stdout and "os/launcher/postinst" in r.stdout and "os/build.sh" in r.stdout
    assert "gs-card" not in r.stdout


def test_other_files_need_not_be():
    assert modes("100644 aaaa 0\tos/README.md", "100644 aaaa 0\tos/emulators/recipes/gpsp.sh", "100755 aaaa 0\tos/deploy.sh").returncode == 0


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


# ---- what a release rebuilds
import shutil
import sys
sys.path.insert(0, str(SRC / "release"))
import plan                                                     # noqa: E402


def names(table):
    return {l.split("\t")[0] for l in (SRC / "emulators" / table).read_text().splitlines() if l and not l.startswith("#")}


def test_every_emulator_app_and_package_is_a_part():
    assert set(plan.inputs(SRC)) == {"kernel", "gs-games", "gs-launcher", "gs-base", "gs-apps", "gs-extras", "gs-sleep"} | names("sources.tsv") | names("apps.tsv") | names("extras.tsv")


@pytest.fixture
def tree(tmp_path):
    t = tmp_path / "os"
    shutil.copytree(SRC, t, ignore=shutil.ignore_patterns("out", "tests", "__pycache__"))
    return t


# packages.alejandro.md refuses a version it has with other contents: a part is built again only with a new version
def test_a_new_revision_rebuilds_only_its_emulator(tree):
    before = plan.inputs(tree)
    rev = tree / "emulators/revisions.tsv"
    rev.write_text(rev.read_text() + "gpsp\t99\tnew\n")
    assert plan.to_build(plan.inputs(tree), before) == ["gpsp"]


def test_a_new_kernel_revision_rebuilds_the_kernel(tree):
    before = plan.inputs(tree)
    v = tree / "versions.env"
    v.write_text(v.read_text().replace("KERNEL_REVISION=", "KERNEL_REVISION=x"))
    assert plan.to_build(plan.inputs(tree), before) == ["kernel"]


def test_a_new_package_version_rebuilds_that_package(tree):
    before = plan.inputs(tree)
    v = tree / "versions.env"
    v.write_text(v.read_text().replace("GAMES_VERSION=", "GAMES_VERSION=9"))
    assert plan.to_build(plan.inputs(tree), before) == ["gs-games"]


def test_a_new_extras_version_rebuilds_them(tree):
    before = plan.inputs(tree)
    v = tree / "versions.env"
    v.write_text(v.read_text().replace("EXTRAS_VERSION=", "EXTRAS_VERSION=9"))
    assert plan.to_build(plan.inputs(tree), before) == ["gs-extras"]


@pytest.mark.parametrize("line", ["SLEEP_VERSION=", "CRUST_SHA256=", "UBOOT_VERSION="])
def test_what_deep_sleep_is_made_of_rebuilds_it(tree, line):
    before = plan.inputs(tree)
    v = tree / "versions.env"
    v.write_text(v.read_text().replace("\n" + line, "\n" + line + "9"))
    assert plan.to_build(plan.inputs(tree), before) == ["gs-sleep"]


def test_deep_sleep_comes_back_with_its_changes(tmp_path):
    (tmp_path / "packages").mkdir(), (tmp_path / "sources").mkdir()
    for f in ("packages/gs-sleep_1_all.deb", "sources/gs-sleep-changes-1.tar.xz", "sources/crust-499a.tar.gz"):
        (tmp_path / f).write_text("x")
    assert plan.assets(tmp_path, ["gs-sleep"])["gs-sleep"] == ["gs-sleep-changes-1.tar.xz", "gs-sleep_1_all.deb"]


def test_deep_sleep_is_built_for_a_release():
    text = "\n".join(s.get("run", "") for s in steps("release"))
    assert text.index("os/build.sh sleep") < text.index("os/build.sh packages")
    # two compilers and the board's tree go into it: an unchanged version is taken from the last release and not compared
    assert "gs-sleep" not in re.search(r"mkdir -p fresh && cp (.*?) fresh/", text, re.S)[1]


def test_an_extra_we_build_is_a_part(tree):
    before = plan.inputs(tree)
    with open(tree / "emulators/extras.tsv", "a") as f:
        f.write("new-extra\t.\thttps://x\tabc\tMIT\tfreely\tLICENSE\t-\n")
    assert plan.to_build(plan.inputs(tree), before) == ["new-extra"]


def test_a_change_without_a_new_version_rebuilds_nothing(tree):
    before = plan.inputs(tree)
    (tree / "emulators/build.sh").write_text((tree / "emulators/build.sh").read_text() + "\n")
    patch = next((tree / "kernel").rglob("*.patch"))
    patch.write_text(patch.read_text() + "\n")
    assert plan.to_build(plan.inputs(tree), before) == []


def test_without_an_earlier_release_everything_is_built():
    now = plan.inputs(SRC)
    assert plan.to_build(now, {}) == sorted(now)


def test_the_manifest_reads_back():
    h = {"kernel": "ab", "gpsp": "cd"}
    assert plan.read_manifest(plan.manifest(h, {"kernel": ["gs-kernel_1_armhf.deb"], "gpsp": []})) == h


def test_unchanged_parts_name_their_assets():
    now = {"kernel": "k1", "gpsp": "g2", "pcsx": "p1"}
    before = plan.manifest({"kernel": "k1", "gpsp": "g1", "pcsx": "p1"},
                           {"kernel": ["gs-kernel_1_armhf.deb"], "gpsp": ["gs-emu-gpsp_1_armhf.deb"], "pcsx": ["gs-emu-pcsx_1_armhf.deb", "pcsx-56fef013c5f0.tar.xz"]})
    assert plan.reused(now, before) == ["gs-emu-pcsx_1_armhf.deb", "gs-kernel_1_armhf.deb", "pcsx-56fef013c5f0.tar.xz"]


def test_the_manifest_names_each_parts_files(tmp_path):
    (tmp_path / "packages").mkdir(), (tmp_path / "sources").mkdir()
    for f in ("packages/gs-kernel_6_armhf.deb", "packages/gs-kernel-6.18-gs15_6_armhf.deb", "packages/gs-emu-gpsp_1_armhf.deb",
              "packages/gs-emu-gpsp-standalone_1_armhf.deb", "packages/gs-app-2048_1_armhf.deb", "sources/gpsp-0cc75527568f.tar.xz",
              "sources/gpsp-standalone-20f464bba5c5.tar.xz", "packages/gs-games_1_all.deb", "packages/gs-games-extra_1_all.deb",
              "packages/gs-extra-vb_1_all.deb", "packages/gs-extra-id_1_all.deb", "packages/gs-extra-lowres-nx_1_armhf.deb"):
        (tmp_path / f).write_text("x")
    a = plan.assets(tmp_path, ["kernel", "gpsp", "gpsp-standalone", "2048", "gs-games", "gs-extras", "lowres-nx"])
    assert a["gs-extras"] == ["gs-extra-id_1_all.deb", "gs-extra-vb_1_all.deb"] and a["lowres-nx"] == ["gs-extra-lowres-nx_1_armhf.deb"]
    assert a["gs-games"] == ["gs-games_1_all.deb"]
    assert a["kernel"] == ["gs-kernel-6.18-gs15_6_armhf.deb", "gs-kernel_6_armhf.deb"]
    assert a["gpsp"] == ["gpsp-0cc75527568f.tar.xz", "gs-emu-gpsp_1_armhf.deb"]
    assert a["gpsp-standalone"] == ["gpsp-standalone-20f464bba5c5.tar.xz", "gs-emu-gpsp-standalone_1_armhf.deb"]
    assert a["2048"] == ["gs-app-2048_1_armhf.deb"]


def test_notes_group_the_commits():
    out = subprocess.run(["sh", str(SRC / "release/notes.sh"), "--testing"], capture_output=True, text=True,
                         input="feat(warehouse): x\nfix(games): y\ndocs: z\nMerge branch 'a'\n").stdout
    assert out.splitlines()[0] == "**Testing build, not tried by the owner yet.**"
    assert "## New\n\n- x\n" in out and "## Fixed\n\n- y\n" in out and "z" not in out and "Merge" not in out


def test_promoted_notes_say_nothing_of_testing():
    out = subprocess.run(["sh", str(SRC / "release/notes.sh")], capture_output=True, text=True, input="perf: faster\n").stdout
    assert "Testing" not in out and "## Other\n\n- faster\n" in out


# ---- the workflows
from pathlib import Path                                        # noqa: E402

import yaml                                                     # noqa: E402

WORKFLOWS = Path("/github/workflows")


def workflow(name):
    w = yaml.safe_load((WORKFLOWS / name).read_text())
    return w, w.get("on", w.get(True))                          # YAML reads a bare on as true


def run_text(job):
    return "\n".join(s.get("run", "") for s in job["steps"])


def test_documents_alone_make_no_release():
    _, on = workflow("build.yml")
    assert on["push"]["branches"] == ["main"] and {"docs/**", "**/*.md"} <= set(on["push"]["paths-ignore"])


def test_every_build_is_a_prerelease_then_published():
    w, _ = workflow("build.yml")
    text = run_text(w["jobs"]["release"])
    for needed in ("--prerelease", "manifest.tsv", "debian-packages.txt", "notes.sh --testing", "repos/amd989/packages/dispatches"):
        assert needed in text, needed


def test_emulators_build_side_by_side():
    w, _ = workflow("build.yml")
    job = w["jobs"]["emulators"]
    assert "needs.plan.outputs.emulators" in str(job["strategy"]["matrix"]) and job["strategy"]["fail-fast"] is False


def test_promoting_publishes_to_stable():
    w, on = workflow("promote.yml")
    assert on["release"]["types"] == ["released"]
    text = "\n".join(run_text(j) for j in w["jobs"].values())
    assert "notes.sh" in text and "--testing" not in text and "repos/amd989/packages/dispatches" in text


def test_our_packages_are_not_built_as_emulators():
    w, _ = workflow("build.yml")
    assert 'startswith("gs-")' in run_text(w["jobs"]["plan"])


def test_the_extras_are_published():
    w, _ = workflow("build.yml")
    upload = next(s for s in w["jobs"]["emulators"]["steps"] if "upload-artifact" in s.get("uses", ""))
    assert "os/out/packages/gs-extra-${{ matrix.name }}_*.deb" in upload["with"]["path"].splitlines()
    fresh = next(s["run"] for s in w["jobs"]["release"]["steps"] if "mkdir -p fresh" in s.get("run", ""))
    assert "os/out/packages/gs-extra-*_all.deb" in fresh.split("mkdir -p fresh")[1]


def test_unchanged_parts_replace_what_was_just_built():
    w, _ = workflow("build.yml")
    names = [s.get("name", "") for s in w["jobs"]["release"]["steps"]]
    text = [s.get("run", "") for s in w["jobs"]["release"]["steps"]]
    packages = next(i for i, t in enumerate(text) if "os/build.sh packages" in t)
    reuse = next(i for i, t in enumerate(text) if "plan.py reuse" in t)
    image = next(i for i, t in enumerate(text) if "os/build.sh image" in t)
    assert packages < reuse < image, names


# ---- the guide and the checklist
import re                                                       # noqa: E402

DOCS = Path("/docs")
GUIDE = ["Write the card", "First start", "Add games", "Coming from D.E.O.T.", "Speed", "Sleep", "BIOS files", "Updates", "Testing builds", "SSH", "Bluetooth",
         "What differs from 0.5", "Licenses"]


def test_the_guide_has_its_sections():
    headings = re.findall(r"^## (.+)$", (DOCS / "guide.md").read_text(), re.M)
    assert [h for h in headings if h in GUIDE] == GUIDE


def test_the_guide_warns_about_overclocking():
    part = (DOCS / "guide.md").read_text().split("## Speed")[1].split("\n## ")[0]
    for needed in ("at your own risk", "heatsink", "not proof", "1392", "pull", "apt"):
        assert needed in part, needed


def test_the_guide_explains_sleep():
    part = " ".join((DOCS / "guide.md").read_text().split("## Sleep")[1].split("\n## ")[0].split())
    for needed in ("not off", "less than a day", "1200 mAh", "Calculated", "Wi-Fi", "Power Off", "Settings, Power Button", "one GameShell", "5 %", "restarts by itself", "save"):
        assert needed in part, needed


def test_the_licences_name_what_wakes_it():
    text = (DOCS / "os/licenses.md").read_text()
    crust = re.search(r"^CRUST_COMMIT=(\w+)$", (SRC / "versions.env").read_text(), re.M)[1]
    line = next(l for l in text.splitlines() if "crust-firmware/crust" in l)
    assert crust in line and "BSD-3-Clause or GPL-2.0-only" in line
    line = next(l for l in text.splitlines() if l.startswith("|") and "github.com/u-boot/u-boot" in l)
    assert "GPL-2.0-or-later" in line and "Samuel Holland" in text and "Armbian" in text


def test_the_guide_says_never_sold():
    text = (DOCS / "guide.md").read_text()
    for needed in ("never be sold", "testing.txt", "ssh-key.txt"):
        assert needed in text, needed


# Part 1 of the design: every entry of Home, Retro Games, Indie Games and Settings is somewhere on the checklist.
LEFT_OUT = {"Bean",                                     # owner, 2026-12-16: kept out
            "GPU driver switch (one good driver now)", "Switch to LauncherGo (no license)"}     # dropped in the design


def part_1_names():
    design = (DOCS / "superpowers/specs/2026-12-12-gameshell-os-design.md").read_text()
    part = design.split("## Feature list, part 1")[1].split("## Feature list, part 2")[0]
    names = set()
    for label in ("Home**, in 0.5's order:", "Indie Games:**", "Settings:**"):
        line = re.split(r"\n\*\*|\n\n|Dropped with", part.split(label)[1])[0].replace("\n", " ")
        names |= {n.strip(" .") for n in re.split(r",(?![^(]*\))", line)}
    names |= {row.split("|")[1].strip() for row in part.splitlines() if row.startswith("| ") and not row.startswith("| Entry")}
    return {re.sub(r" \(.*\)$", "", n) for n in names if n and n not in LEFT_OUT and not n.startswith("---")}


def test_the_checklist_covers_part_1():
    checklist = (DOCS / "os/stage-5-checklist.md").read_text()
    missing = sorted(n for n in part_1_names() if n.lower() not in checklist.lower())
    assert missing == []


# ---- what is published already must come back byte for byte
import pool                                                     # noqa: E402


def sha(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def test_a_published_version_with_other_bytes_is_refused(tmp_path):
    same, other, new = tmp_path / "gs-games_1_all.deb", tmp_path / "gs-base_1_all.deb", tmp_path / "gs-release_7_all.deb"
    same.write_bytes(b"a"), other.write_bytes(b"mine"), new.write_bytes(b"n")
    assert pool.clashes([same, other, new], {"gs-games_1_all.deb": sha(b"a"), "gs-base_1_all.deb": sha(b"theirs")}) == ["gs-base_1_all.deb"]


def test_the_check_reads_the_index_and_asks_for_no_package(tmp_path):
    # Cloudflare answers Python's own name with 403. And it keeps a "not found" for four hours: asking for a package
    # before it is published hides it from every GameShell, and from the publisher's own check, for that long.
    import http.server, threading
    asked = []

    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            ok = "Python-urllib" not in self.headers["User-Agent"] and self.path in site.files
            self.send_response(200 if ok else 403), self.end_headers(), self.wfile.write(site.files.get(self.path, b"") if ok else b"")

        def log_message(self, *a):
            pass
    site = http.server.HTTPServer(("127.0.0.1", 0), Site)
    entry = "Package: gs-games\nFilename: pool/main/g/gs-games/gs-games_1_all.deb\nSize: 1\nSHA256: %s\nDescription: x\n\n"
    site.files = {"/deb/dists/gameshell/main/binary-armhf/Packages": b"",
                  "/deb/dists/gameshell-testing/main/binary-armhf/Packages": (entry % sha(b"a")).encode()}
    threading.Thread(target=site.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/deb" % site.server_port
    ours, new = tmp_path / "gs-games_1_all.deb", tmp_path / "gs-base_1_all.deb"
    ours.write_bytes(b"a"), new.write_bytes(b"n")
    assert pool.main(["pool.py", "check", base, str(ours), str(new)]) == 0
    ours.write_bytes(b"b")
    assert pool.main(["pool.py", "check", base, str(ours), str(new)]) == 1
    assert set(asked) == set(site.files)
    site.files.clear()
    with pytest.raises(Exception):                      # an index that cannot be read stops the release
        pool.main(["pool.py", "check", base, str(ours)])
    site.shutdown()


def make_deb(folder, name, files, when):
    root = folder / ("root-%d" % len(list(folder.iterdir())))
    (root / "DEBIAN").mkdir(parents=True)
    (root / "DEBIAN/control").write_text("Package: %s\nVersion: 1\nArchitecture: all\nMaintainer: x\nDescription: x\n" % name)
    for f, data in files.items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_bytes(data)
    for p in root.rglob("*"):
        os.utime(p, (when, when))
    out = folder / ("%s.deb" % root.name)
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(root), str(out)], check=True, capture_output=True)
    return out


def test_the_same_files_built_again_are_the_same_package(tmp_path):
    a = make_deb(tmp_path, "gs-games", {"usr/share/x": b"1"}, 1_000_000)
    b = make_deb(tmp_path, "gs-games", {"usr/share/x": b"1"}, 2_000_000)
    c = make_deb(tmp_path, "gs-games", {"usr/share/x": b"2"}, 1_000_000)
    assert a.read_bytes() != b.read_bytes() and pool.same(a, b) and not pool.same(a, c)


def steps(job):
    w, _ = workflow("build.yml")
    return w["jobs"][job]["steps"]


def test_a_release_that_cannot_be_read_stops_the_build():
    text = run_text({"steps": steps("plan")})
    assert "|| true" not in text and "2>/dev/null" not in text


def test_reused_files_always_come_from_the_release():
    text = run_text({"steps": steps("release")})
    assert "--clobber" in text and '[ -e "parts/$a" ]' not in text


def test_nothing_goes_out_that_clashes_with_the_pool():
    text = [s.get("run", "") for s in steps("release")]
    check = next(i for i, t in enumerate(text) if "pool.py check https://packages.alejandro.md/deb" in t)
    create = next(i for i, t in enumerate(text) if "gh release create" in t)
    assert check < create or text[check].index("pool.py check") < text[check].index("gh release create")


def test_our_reused_packages_must_be_what_was_just_built():
    assert "pool.py same" in run_text({"steps": steps("release")})


def test_the_kernel_comes_back_with_its_changes(tmp_path):
    (tmp_path / "packages").mkdir(), (tmp_path / "sources").mkdir()
    for f in ("packages/gs-kernel_6_armhf.deb", "sources/gs-kernel-changes-6.18.67-gs15.tar.xz", "sources/linux-6.18.67.tar.xz"):
        (tmp_path / f).write_text("x")
    assert plan.assets(tmp_path, ["kernel"])["kernel"] == ["gs-kernel-changes-6.18.67-gs15.tar.xz", "gs-kernel_6_armhf.deb"]


def test_deploy_takes_the_online_source_away_before_it_updates():
    text = (SRC / "deploy.sh").read_text()
    assert "rm -f /etc/apt/sources.list.d/gameshell-online.sources" in text
    assert text.index("gameshell-online.sources") < text.index("gs-update install")


def test_the_boot_script_tests_find_their_u_boot():
    text = [s.get("run", "") for s in steps("test")]
    uboot = next(i for i, t in enumerate(text) if "os/build.sh uboot" in t)
    assert uboot < next(i for i, t in enumerate(text) if "os/build.sh test" in t)


def test_programs_are_checked_before_the_tests():
    assert "check-modes.sh" in run_text({"steps": steps("test")})


def test_everything_is_tested_again_once_it_is_built():
    text = [s.get("run", "") for s in steps("release")]
    image = next(t for t in text if "os/build.sh image" in t)
    after = image.split("os/build.sh image")[1]
    assert "bash os/build.sh test\n" in after + "\n"               # all of it: the kernel's and the image's tests skip without them


def test_the_emulators_are_tested_where_they_are_there():
    # their tests need the built emulators: not before the build, but always before publishing
    assert "--ignore /src/tests/test_emulators.py" in run_text({"steps": steps("test")})
    assert "--ignore" not in run_text({"steps": steps("release")})


def test_gs_base_is_the_same_in_every_build():
    """The boot script carried the time of its build, so gs-base "changed" without a change and build 6 stopped."""
    assert re.search(r"^SOURCE_DATE_EPOCH=\d+ mkimage ", (SRC / "uboot/build.sh").read_text(), re.M)
    assert re.search(r"find etc -type f .*\| LC_ALL=C sort \|", (SRC / "base/build.sh").read_text())
