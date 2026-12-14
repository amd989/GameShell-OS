"""boot.cmd, run by U-Boot's own sandbox build against a real FAT partition."""
import re, subprocess, threading
from pathlib import Path
import pytest
from conftest import SRC, VERSIONS, run

SANDBOX = Path("/work/os/u-boot-sandbox-%s/u-boot" % VERSIONS["UBOOT_VERSION"])
END = "gs: the kernel did not start"
MIB = 1 << 20


class Card:
    def __init__(self, path):
        self.img = path
        with open(path, "wb") as f:
            f.truncate(40 * MIB)
        run("sfdisk", "-q", path, input="label: dos\nstart=2048, size=65536, type=c\n")
        run("mkfs.vfat", "--offset", "2048", "-F", "32", "-s", "1", path, "32768")
        self.fat = "%s@@1M" % path

    def put(self, name, data=b"x"):
        parts = name.split("/")[:-1]
        for i in range(len(parts)):
            subprocess.run(["mmd", "-i", self.fat, "-D", "s", "::" + "/".join(parts[:i + 1])],
                           capture_output=True, stdin=subprocess.DEVNULL)
        subprocess.run(["mcopy", "-o", "-i", self.fat, "-", "::" + name], input=data, check=True, capture_output=True)

    def names(self):
        return set(run("mdir", "-b", "-i", self.fat, "::/").replace("::/", "").split())


def boot(card, tmp_path, env=""):
    scr = tmp_path / "boot.scr"
    run("mkimage", "-A", "arm", "-T", "script", "-C", "none", "-d", SRC / "uboot/boot.cmd", scr)
    card.put("boot.scr", scr.read_bytes())
    cmd = (env + "setenv kernel_addr_r 2000000; setenv fdt_addr_r 3000000; setenv scriptaddr 3100000; setenv devtype host; "
           "setenv devnum 0; host bind 0 %s; load host 0:1 ${scriptaddr} boot.scr; source ${scriptaddr}" % card.img)
    p = subprocess.Popen([str(SANDBOX), "-d", str(SANDBOX.parent / "u-boot.dtb"), "-c", cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="replace", cwd=tmp_path)
    timer = threading.Timer(30, p.kill)
    timer.start()
    out = []
    for line in p.stdout:
        out.append(line)
        if END in line:
            break
    timer.cancel(), p.kill(), p.wait()
    out = re.sub(r"\x1b\[[0-9;]*m|\r", "", "".join(out))
    print(out)                              # pytest shows it when a test fails
    return out


def make(tmp_path, files, gs=None):
    card = Card(tmp_path / "card.img")
    for f in files:
        if f in ("new", "prev"):
            card.put("kernel/%s/zImage" % f), card.put("kernel/%s/lcd.dtb" % f)
        else:
            card.put(f)
    if gs is not None:
        card.put("gs.txt", gs.encode())
    return card


@pytest.mark.parametrize("files, gs, expect, left", [
    ({"new", "prev"}, "", "new", {"try1"}),
    ({"new", "prev", "try1"}, "", "new", {"try1", "try2"}),
    ({"new", "prev", "try1", "try2"}, "", "prev", {"try1", "try2"}),
    ({"prev"}, "", "prev", set()),
    ({"new", "prev"}, "kernel=prev\r\n", "prev", set()),
    ({"new"}, "kernel=prev\r\n", "new", {"try1"}),
    ({"new", "try1", "try2"}, "", "new", {"try1", "try2"}),   # nothing to go back to
])
def test_kernel_choice(tmp_path, files, gs, expect, left):
    card = make(tmp_path, files, gs)
    out = boot(card, tmp_path)
    assert "gs: kernel=%s\n" % expect in out
    assert re.search(r"rootwait .* gs\.kernel=%s\s" % expect, out)
    assert card.names() & {"try1", "try2"} == left


def test_a_kernel_that_cannot_be_loaded_starts_over(tmp_path):
    """The board would sit there dark if the script just ended. (The sandbox itself crashes in bootz, so this
    takes the other way to fail: half a kernel folder.)"""
    card = Card(tmp_path / "card.img")
    card.put("kernel/new/zImage")
    out = boot(card, tmp_path)
    assert END in out
    assert (SRC / "uboot/boot.cmd").read_text().split(END)[1].split() == ['"', "sleep", "3", "reset"]


def test_the_start_is_quiet(tmp_path):
    """No text over the logo: it goes to the serial port, and little of it, because that port is slow."""
    line = next(l for l in boot(make(tmp_path, {"new"}), tmp_path).splitlines() if l.startswith("gs: console="))
    words = line.split()[1:]
    assert "console=tty1" not in words and "console=ttyS0,115200n8" in words and "quiet" in words
    assert words.index("loglevel=5") > words.index("quiet")             # at 4 and below the kernel leaves its logo out
    assert "fbcon=logo-pos:center" in words and "fbcon=logo-count:1" in words and "vt.global_cursor_default=0" in words


def test_text_can_be_had_back(tmp_path):
    line = next(l for l in boot(make(tmp_path, {"new"}, "extra=console=tty1 loglevel=7\r\n"), tmp_path).splitlines() if l.startswith("gs: console="))
    assert line.split()[-2:] == ["console=tty1", "loglevel=7"]          # the last one counts


def test_extra_and_dclk_reach_the_command_line(tmp_path):
    out = boot(make(tmp_path, {"new"}, "dclk=12\r\nextra=foo=1 bar\r\n"), tmp_path)
    assert "sun4i_tcon.dclk_min_div=12 " in out and "foo=1 bar" in out


@pytest.mark.parametrize("gs", [None, "", "kernel=new\n"])
def test_clock_divider_is_6_unless_set(tmp_path, gs):
    assert "sun4i_tcon.dclk_min_div=6 " in boot(make(tmp_path, {"new"}, gs), tmp_path)


@pytest.mark.parametrize("gs, plugged, hdmi_file, expect", [
    (None, "1", True, "hdmi"),                  # a TV is connected
    (None, "0", True, "lcd"),
    (None, None, True, "lcd"),                  # the pin cannot be read
    (None, "1", False, "lcd"),                  # a kernel without HDMI support
    ("video=lcd\r\n", "1", True, "lcd"),
    ("video=hdmi\r\n", "0", True, "hdmi"),
    ("video=nonsense\r\n", "1", True, "hdmi"),  # as if it were not there
])
def test_screen_or_tv(tmp_path, gs, plugged, hdmi_file, expect):
    card = make(tmp_path, {"new"}, gs)
    if hdmi_file:
        card.put("kernel/new/hdmi.dtb")
    out = boot(card, tmp_path, "setenv plugged %s; " % plugged if plugged else "")
    assert re.search(r"^gs: .* gs\.video=%s\b" % expect, out, re.M)
    assert "gs: tree=kernel/new/%s.dtb" % expect in out


def test_a_damaged_system_part_is_repaired_without_asking(tmp_path):
    """There is nobody to answer: systemd would stop in a locked rescue shell, with a dark screen."""
    assert " fsck.repair=yes " in boot(make(tmp_path, {"new"}), tmp_path)
