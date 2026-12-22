import subprocess
from pathlib import Path
import pytest
from conftest import run
from gsbase import card
from gsbase.card import next_step, part3_geometry

GB, MIB = 10 ** 9, 1 << 20
END2 = (1 + 256 + 4096) * MIB
GB8 = 7_948_206_080         # what an "8 GB" card really holds


def test_new_card_creates():
    assert next_step(2, GB8, None, pending=False) == "create"


def test_interrupted_before_format():
    assert next_step(3, GB8, None, pending=True) == "format"


def test_interrupted_before_the_part_was_made():
    assert next_step(2, GB8, None, pending=True) == "create"


def test_never_formats_without_marker():
    assert next_step(3, GB8, None, pending=False) == "mount"


@pytest.mark.parametrize("fs", ["exfat", "vfat", "ext4"])
def test_never_formats_an_existing_file_system(fs):
    assert next_step(3, GB8, fs, pending=True) == "mount"


def test_four_gb_card_is_too_small():
    assert next_step(2, 3_965_190_144, None, pending=False) == "too_small"


@pytest.mark.parametrize("size", [GB8, 15_931_539_456, 63_864_569_856, 511_999_737_856])
def test_geometry_is_aligned_and_fits(size):
    start, length = part3_geometry(size, END2)
    assert start == END2 and start % MIB == 0 and length % MIB == 0
    assert size - 2 * MIB <= start + length <= size


def test_geometry_rounds_the_start_up():
    assert part3_geometry(GB8, END2 + 512)[0] == END2 + MIB


# ---- the real thing, on a sparse file with the real sfdisk
@pytest.fixture
def disk(tmp_path):
    d = tmp_path / "disk"
    with open(d, "wb") as f:
        f.truncate(GB8)
    run("sfdisk", "-q", d, input="label: dos\nlabel-id: 0x4753364b\nstart=2048, size=524288, type=c\nstart=526336, size=8388608, type=83\n")
    return d


def parts(d):
    return [l.split(":", 1)[1].split() for l in run("sfdisk", "-d", d).splitlines() if " : start=" in l]


def test_real_partition_table(disk):
    before = parts(disk)
    card.create_part3(str(disk), told_kernel=lambda *a: None)
    after = parts(disk)
    assert after[:2] == before and len(after) == 3 and "type=7" in after[2]
    assert "label-id: 0x4753364b" in run("sfdisk", "-d", disk)      # the root= on the kernel command line depends on it


class Machine:
    """Everything prepare() asks of the system, over plain files."""
    def __init__(self, tmp_path, parts=2, size=GB8, fs=None, fail=()):
        self.boot, self.run_dir, self.data = tmp_path / "boot", tmp_path / "run", tmp_path / "data"
        for d in (self.boot, self.run_dir, self.data):
            d.mkdir()
        self.parts, self.size, self.fs, self.fail, self.done = parts, size, fs, fail, []

    def step(self, name):
        if name in self.fail:
            raise subprocess.CalledProcessError(1, name)
        self.done.append(name)

    def part_count(self): return self.parts
    def disk_bytes(self): return self.size
    def file_system(self): return self.fs
    def create(self): self.step("create"); self.parts = 3
    def format(self): self.step("format"); self.fs = "exfat"
    def check(self): self.step("check")
    def mount(self): self.step("mount")


def reason(m):
    f = m.run_dir / "gs-card.txt"
    return f.read_text().strip() if f.exists() else None


def test_first_boot(tmp_path):
    m = Machine(tmp_path)
    assert card.prepare(m) == 0
    assert m.done == ["create", "format", "check", "mount"]
    assert not (m.boot / "card-setup").exists() and reason(m) is None
    assert (m.data / "games/MGBA").is_dir() and (m.data / "saves/mupen64").is_dir() and (m.data / "music").is_dir()


@pytest.mark.parametrize("cut", ["create", "format"])
def test_power_cut_during_first_boot_is_finished_later(tmp_path, cut):
    m = Machine(tmp_path, fail=(cut,))
    card.prepare(m)
    assert (m.boot / "card-setup").exists()
    m.fail = ()
    assert card.prepare(m) == 0 and m.done[-2:] == ["check", "mount"] and m.fs == "exfat"
    assert reason(m) is None and not (m.boot / "card-setup").exists()


def test_later_boots_only_check_and_mount(tmp_path):
    m = Machine(tmp_path, parts=3, fs="exfat")
    card.prepare(m)
    assert m.done == ["check", "mount"]


def test_unreadable_part_is_left_alone(tmp_path):
    m = Machine(tmp_path, parts=3, fs=None)
    assert card.prepare(m) == 0
    assert "format" not in m.done and "create" not in m.done
    assert "not touched" in reason(m)


@pytest.mark.parametrize("broken", ["check", "mount", "create", "format"])
def test_full_or_damaged_part_does_not_stop_boot(tmp_path, broken):
    m = Machine(tmp_path, parts=2 if broken in ("create", "format") else 3,
                fs=None if broken in ("create", "format") else "exfat", fail=(broken,))
    assert card.prepare(m) == 0
    assert reason(m)


def test_damage_that_the_check_cannot_repair_still_tries_to_mount(tmp_path):
    m = Machine(tmp_path, parts=3, fs="exfat", fail=("check",))
    card.prepare(m)
    assert m.done == ["mount"]


def test_small_card_says_so(tmp_path):
    m = Machine(tmp_path, size=3_965_190_144)
    assert card.prepare(m) == 0 and m.done == []
    assert "8 GB" in reason(m)


def test_full_part_keeps_going_without_the_folders(tmp_path, monkeypatch):
    m = Machine(tmp_path, parts=3, fs="exfat")
    def full(*a, **k): raise OSError(28, "No space left on device")
    monkeypatch.setattr(Path, "mkdir", full)
    assert card.prepare(m) == 0 and "full" in reason(m)


def test_folders_are_those_of_0_5(tmp_path):
    card.prepare_folders(tmp_path)
    assert {p.name for p in (tmp_path / "games").iterdir()} == {
        "MAME", "NESTOPIA", "SFC9X", "PocketSNES", "MGBA", "PicoDrive", "GGEAR", "COLECO", "LYNX", "mupen64", "Fuse", "UAE", "PCSX"}
    assert {p.name for p in tmp_path.iterdir()} == {"games", "saves", "music", "bios", "skins"}
    card.prepare_folders(tmp_path)      # again: nothing to do, no error


# ---- a power cut in the middle of formatting: blkid already sees a file system, but it is not whole
class Cut(Exception):
    pass


def test_half_formatted_part_is_formatted_again(tmp_path):
    m = Machine(tmp_path)
    def cut():
        m.done.append("half"), setattr(m, "fs", "exfat"), setattr(m, "fail", ("check",))
        raise Cut
    whole, m.format = m.format, cut
    card.prepare(m)
    def again():
        m.fail = ()
        whole()
    m.format = again
    m.done.clear()
    card.prepare(m)
    assert m.done == ["format", "check", "mount"] and reason(m) is None
    assert not list(m.boot.iterdir())


def test_finished_part_is_not_formatted_again_because_of_a_leftover_marker(tmp_path):
    """The power went after formatting, or the marker's removal did not reach the card: there may be games by now."""
    m = Machine(tmp_path, parts=3, fs="exfat")
    (m.boot / "card-format").touch(), (m.boot / "card-setup").touch()
    card.prepare(m)
    assert "format" not in m.done and m.done[-1] == "mount"
    assert not list(m.boot.iterdir())


def test_markers_are_gone_from_the_card_before_anyone_can_store_games(tmp_path, monkeypatch):
    m, seen = Machine(tmp_path), []
    monkeypatch.setattr(card.os, "sync", lambda: seen.append(sorted(p.name for p in m.boot.iterdir())))
    m.mount = lambda: seen.append("mount")
    card.prepare(m)
    assert seen[seen.index("mount") - 1] == []


def test_real_format_cut_short(tmp_path, monkeypatch):
    """The real mkfs.exfat and fsck.exfat, with only the first MiB of the format on the card."""
    whole, part = tmp_path / "whole", tmp_path / "part"
    for f in (whole, part):
        with open(f, "wb") as o:
            o.truncate(2 * GB)
    run("mkfs.exfat", whole)
    with open(whole, "rb") as a, open(part, "r+b") as b:
        b.write(a.read(MIB))

    class Real(card.Machine):
        def __init__(self):
            self.boot, self.run_dir, self.data, self.part3 = tmp_path / "boot", tmp_path / "run", tmp_path / "data", str(part)
            for d in (self.boot, self.run_dir, self.data):
                d.mkdir()
        def part_count(self): return 3
        def disk_bytes(self): return GB8
        def mount(self): pass
    m = Real()
    assert m.file_system() == "exfat"                           # it looks finished
    (m.boot / "card-setup").touch(), (m.boot / "card-format").touch()
    card.prepare(m)
    assert reason(m) is None
    m.check()
