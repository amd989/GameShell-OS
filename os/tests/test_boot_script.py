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


def boot(card, tmp_path, env="", look=(), until=END):
    """look: (text of the script, command to run just before it)"""
    scr, cmd = tmp_path / "boot.scr", tmp_path / "boot.cmd"
    text = (SRC / "uboot/boot.cmd").read_text()
    for before, command in look:
        assert text.count(before) == 1, before
        text = text.replace(before, command + before)
    cmd.write_text(text)
    run("mkimage", "-A", "arm", "-T", "script", "-C", "none", "-d", cmd, scr)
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
        if until in line:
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


# --- deep sleep: the script runs twice, the second time in a boot loader started from a file

PARTS = ("uboot.img", "scp.img", "resume.img")
PLACES = "setenv sram 4000000; setenv cpus 5000000; setenv dog 5100000; "    # memory instead of the chip's registers
SECOND = PLACES + "setenv gs_sleep 0.1.0; "
SCP, RESUME = bytes(range(1, 252)) * 40 + b"end", bytes(range(255, 127, -1)) * 8


def with_sleep(tmp_path, *marks, folder="sleep", without=None, broken=None):
    card = make(tmp_path, {"new", *marks})
    # The sandbox crashes in bootm. That is the end of its part here anyway: the real one does not come back either.
    for name, data, kind in ((PARTS[0], b"loader" * 99, ("sandbox", "standalone")), (PARTS[1], SCP, ("or1k", "firmware")), (PARTS[2], RESUME, ("arm", "firmware"))):
        (tmp_path / "data").write_bytes(data)
        run("mkimage", "-A", kind[0], "-O", "u-boot", "-T", kind[1], "-C", "none", "-a", "0x6000000", "-e", "0x6000000", "-d", tmp_path / "data", tmp_path / name)
        whole = (tmp_path / name).read_bytes()
        if name == broken:
            whole = whole[:100] + bytes([whole[100] ^ 1]) + whole[101:]
        if name != without:
            card.put("%s/%s" % (folder, name), whole)
    return card


def word(out, address):
    return re.search(r"^%08x: ([0-9a-f]{8})" % address, out, re.M)[1]


def marks(card):
    return card.names() & {"sleep1", "sleep2", "try1", "try2"}


@pytest.mark.parametrize("before, left, new_way", [
    ((), {"sleep1"}, True),
    (("sleep1",), {"sleep1", "sleep2"}, True),
    (("sleep1", "sleep2"), {"sleep1", "sleep2", "try1"}, False),
    (("sleep2",), {"sleep2", "try1"}, False),
    (("try1", "try2"), {"try1", "try2", "sleep1"}, True),    # the kernel's marks are not its business
])
def test_the_new_way_is_tried_twice(tmp_path, before, left, new_way):
    card = with_sleep(tmp_path, *before)
    out = boot(card, tmp_path, PLACES)
    assert ("Booting kernel from Legacy Image" in out) == new_way and ("gs: kernel=" in out) != new_way
    assert marks(card) == left


@pytest.mark.parametrize("missing", PARTS)
def test_a_missing_file_starts_the_old_way(tmp_path, missing):
    card = with_sleep(tmp_path, without=missing)
    out = boot(card, tmp_path, PLACES)
    assert "gs: kernel=new" in out and "gs.sleep" not in out and "clk_ignore_unused" not in out
    assert marks(card) == {"try1"}


@pytest.mark.parametrize("env, expect", [(PLACES, "Booting kernel from Legacy Image"), (SECOND, "gs.sleep=0.1.0")])
def test_the_folder_of_before_is_used_when_the_new_one_is_not_there(tmp_path, env, expect):
    """The power went between the two renames of an update."""
    assert expect in boot(with_sleep(tmp_path, folder="sleep.old"), tmp_path, env)


def test_a_damaged_loader_starts_the_old_way_at_once(tmp_path):
    card = with_sleep(tmp_path, broken="uboot.img")
    out = boot(card, tmp_path, PLACES, [('echo "gs: tree=', "md.l 5100018 1; ")])
    assert "Bad Data CRC" in out and "Booting kernel" not in out and "gs: tree=kernel/new/lcd.dtb" in out and "gs.sleep" not in out
    assert word(out, 0x5100018) == "00000000"
    assert marks(card) == {"sleep1", "try1"}


def test_the_watchdog_runs_only_until_the_kernel(tmp_path):
    look = "md.l 5100018 1; md.l 5100014 1; md.l 5100010 1; "
    out = boot(with_sleep(tmp_path), tmp_path, PLACES, [("bootm ", look)])
    assert [word(out, 0x5100000 + n) for n in (0x18, 0x14, 0x10)] == ["000000b1", "00000001", "000014af"]
    # The second boot loader switches it off when it starts, so its script has to begin with that again.
    out = boot(with_sleep(tmp_path), tmp_path, SECOND, [('echo "gs: tree=', look)])
    assert [word(out, 0x5100000 + n) for n in (0x18, 0x14, 0x10)] == ["000000b1", "00000001", "000014af"]
    card = with_sleep(tmp_path)
    out = boot(card, tmp_path, SECOND, [("bootz ", "md.l 5100018 1 && ")])
    assert word(out, 0x5100018) == "00000000"


def test_a_start_without_sleep_leaves_the_registers_alone(tmp_path):
    out = boot(make(tmp_path, {"new"}), tmp_path, PLACES + "mw.l 5100010 77 4; mw.l 5000000 77; ",
               [('echo "gs: tree=', "md.l 5100010 1; md.l 5100014 1; md.l 5100018 1; md.l 5000000 1; ")])
    assert {word(out, a) for a in (0x5100010, 0x5100014, 0x5100018, 0x5000000)} == {"00000077"}


def test_the_second_pass_starts_crust(tmp_path):
    first = lambda data: "%08x" % int.from_bytes(data[:4], "little")
    end = 0x4010000 + (len(SCP) - 1) // 4 * 4
    look = "".join("md.l %x 1; " % a for a in (0x4000100, 0x4000200, 0x4000e00, 0x4000f00, 0x4007c00, 0x4007ffc, 0x4010000, end, 0x5000000))
    card = with_sleep(tmp_path)
    out = boot(card, tmp_path, SECOND + "mw.l 4000f00 77; mw.l 5000000 0; ", [('echo "gs: tree=', look)])
    assert [word(out, a) for a in (0x4000100, 0x4000200, 0x4000e00)] == ["00003fc0", "00003f80", "00003c80"]
    assert word(out, 0x4000f00) == "00000077"                           # 14 of them, not 15
    assert word(out, 0x4007c00) == first(RESUME) and word(out, 0x4007ffc) == first(RESUME[-4:])
    assert word(out, 0x4010000) == first(SCP)
    tail = SCP[end - 0x4010000:]
    assert bytes.fromhex(word(out, end))[::-1][:len(tail)] == tail      # to the last byte
    assert word(out, 0x5000000) == "00000001"
    assert " clk_ignore_unused gs.sleep=0.1.0" in out and marks(card) == set()


@pytest.mark.parametrize("which", PARTS[1:])
def test_damaged_crust_means_the_old_way_next(tmp_path, which):
    card = with_sleep(tmp_path, "sleep1", broken=which)
    out = boot(card, tmp_path, SECOND + "mw.l 5000000 0; ", [('echo "gs: crust', "md.l 5000000 1; ")], until="resetting")
    assert "gs: crust bad" in out and "resetting" in out and "gs: kernel=" not in out
    assert word(out, 0x5000000) == "00000000"
    assert marks(card) == {"sleep1", "sleep2"}


def test_extra_still_counts_last(tmp_path):
    card = with_sleep(tmp_path)
    card.put("gs.txt", b"extra=console=tty1 loglevel=7\r\n")
    line = next(l for l in boot(card, tmp_path, SECOND).splitlines() if l.startswith("gs: console="))
    assert line.split()[-4:] == ["clk_ignore_unused", "gs.sleep=0.1.0", "console=tty1", "loglevel=7"]


def test_without_room_for_the_mark_there_is_no_new_way(tmp_path):
    """Nothing would count the failed starts, so a bad boot loader would be started for ever."""
    card = with_sleep(tmp_path)
    card.put("boot.scr", bytes((SRC / "uboot/boot.cmd").stat().st_size + 72))    # its place is taken before the rest is
    size, n = 16 * MIB, 0
    while size >= 512:
        try:
            card.put("full%d" % n, bytes(size))
            n += 1
        except subprocess.CalledProcessError:
            subprocess.run(["mdel", "-i", card.fat, "::full%d" % n], capture_output=True, stdin=subprocess.DEVNULL)
            size //= 2
    out = boot(card, tmp_path, PLACES)
    assert "Booting kernel from Legacy Image" not in out and "gs: kernel=new" in out
