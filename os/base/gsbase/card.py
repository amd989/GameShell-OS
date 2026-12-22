"""The card's third part: games, music and saves, in a format a PC can open.

The image has only two parts. The first boot makes the third one, over the rest of the card. The marker "card-setup"
on the first part says that this has begun and not ended. Only with that marker, and only when the part holds no
file system at all, is it ever formatted. A second marker, "card-format", is there only while it is being formatted:
after a power cut in between, the part looks like a file system but is not whole, and holds nothing yet.
"""
import os
import subprocess
from pathlib import Path

MIB = 1 << 20
DISK_ID = "4753364b"                    # the image's disk id, also in root= on the kernel command line
SMALLEST = 7_400_000_000                # what cards sold as 8 GB hold at least
SYSTEMS = ("MAME", "NESTOPIA", "SFC9X", "PocketSNES", "MGBA", "PicoDrive", "GGEAR", "COLECO", "LYNX", "mupen64",
           "Fuse", "UAE", "PCSX")       # 0.5's folder names


def next_step(parts, disk_bytes, part3_fs, pending):
    if parts < 3:
        return "create" if disk_bytes >= SMALLEST else "too_small"
    return "format" if pending and part3_fs is None else "mount"


def part3_geometry(disk_bytes, part2_end):
    start = -(-part2_end // MIB) * MIB
    return start, (disk_bytes - start) // MIB * MIB


def _tell_kernel(disk):
    subprocess.run(["partx", "--add", "--nr", "3", disk], check=True)
    subprocess.run(["udevadm", "settle", "--timeout=10"])


def create_part3(disk, told_kernel=_tell_kernel):
    dump = subprocess.run(["sfdisk", "-d", disk], check=True, capture_output=True, text=True).stdout
    ends = []
    for l in dump.splitlines():
        if " : start=" in l:
            f = dict(p.split("=") for p in l.split(":", 1)[1].replace(" ", "").split(",") if "=" in p)
            ends.append(int(f["start"]) + int(f["size"]))
    with open(disk, "rb") as f:
        size = f.seek(0, os.SEEK_END)
    start, length = part3_geometry(size, max(ends) * 512)
    subprocess.run(["sfdisk", "-q", "--append", "--no-reread", "--no-tell-kernel", disk], check=True, text=True,
                   input="start=%d, size=%d, type=7\n" % (start // 512, length // 512))
    told_kernel(disk)


def prepare_folders(data):
    for top in ("games", "saves"):
        for s in SYSTEMS:
            (data / top / s).mkdir(parents=True, exist_ok=True)
    for top in ("music", "bios", "skins"):
        (data / top).mkdir(exist_ok=True)


class Machine:
    boot, run_dir, data = Path("/boot"), Path("/run"), Path("/data")

    def __init__(self):
        part2 = os.path.realpath("/dev/disk/by-partuuid/%s-02" % DISK_ID)
        self.disk = "/dev/" + Path("/sys/class/block", Path(part2).name).resolve().parent.name
        self.part3 = "/dev/disk/by-partuuid/%s-03" % DISK_ID

    def part_count(self):
        name = Path(self.disk).name
        return len(list(Path("/sys/class/block", name).glob(name + "p*")))

    def disk_bytes(self):
        return int(Path("/sys/class/block", Path(self.disk).name, "size").read_text()) * 512

    def file_system(self):
        o = subprocess.run(["blkid", "-p", "-o", "value", "-s", "TYPE", self.part3], capture_output=True, text=True)
        return o.stdout.strip() or None

    def create(self):
        create_part3(self.disk)

    def format(self):
        subprocess.run(["mkfs.exfat", "-L", "GAMES", self.part3], check=True)

    def check(self):
        if subprocess.run(["fsck.exfat", "-p", self.part3]).returncode > 1:    # 1: it found something and repaired it
            raise subprocess.CalledProcessError(2, "fsck.exfat")

    def mount(self):
        self.data.mkdir(exist_ok=True)
        subprocess.run(["mount", "-t", "exfat", "-o", "uid=cpi,gid=cpi,umask=022,noatime", self.part3, str(self.data)], check=True)


def _prepare(m):
    """Returns what is wrong, or None."""
    marker, formatting = m.boot / "card-setup", m.boot / "card-format"
    step = next_step(m.part_count(), m.disk_bytes(), m.file_system(), marker.exists())
    if step == "too_small":
        return "the card is smaller than 8 GB: no room for games"
    if step == "create":
        marker.write_text("The games part is being made. Do not remove this file.\r\n")
        os.sync()
        m.create()
        step = next_step(m.part_count(), m.disk_bytes(), m.file_system(), True)
    if step == "mount" and formatting.exists():
        try:
            m.check()                       # whole after all: the power went just after formatting
        except subprocess.CalledProcessError:
            step = "format"
    if step == "format":
        formatting.write_text("The games part is being formatted. Do not remove this file.\r\n")
        os.sync()
        m.format()
        os.sync()
    if m.file_system() is None:
        return "the games part is damaged; it was not touched. Look at the card in a PC"
    if formatting.exists() or marker.exists():
        formatting.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        os.sync()                           # before anyone can store a game there
    wrong = None
    try:
        m.check()
    except subprocess.CalledProcessError:
        wrong = "the games part has errors; check the card in a PC"
    m.mount()
    try:
        prepare_folders(m.data)
    except OSError:
        wrong = wrong or "the games part is full"
    return wrong


def prepare(m):
    """Nothing that goes wrong here may keep the GameShell from starting."""
    try:
        wrong = _prepare(m)
    except Exception as e:
        wrong = "the games part could not be set up: %s" % e
    note = m.run_dir / "gs-card.txt"
    note.unlink(missing_ok=True)
    if wrong:
        note.write_text(wrong + "\n")
        print(wrong)
    return 0


def main():
    return prepare(Machine())
