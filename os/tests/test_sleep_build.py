"""The second boot loader and Crust (os/sleep/build.sh): what deep sleep needs of them, as far as a PC can tell."""
import re
import struct
import subprocess
from pathlib import Path

import pytest

from conftest import SRC, VERSIONS

OUT = Path("/out/sleep")
built = pytest.mark.skipif(not (OUT / "uboot.img").exists(), reason="not built yet: run os/build.sh sleep")
HEADER = 64                                         # bytes that mkimage puts before the contents
ENDS_AT = 0x53e00 - 0x50000                         # Crust runs at 0x50000, its messages are at 0x53e00


def listed(name):
    p = subprocess.run(["mkimage", "-l", str(OUT / name)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return p.stdout


def contents(name):
    data = (OUT / name).read_bytes()
    size, = struct.unpack(">I", data[12:16])
    assert len(data) == HEADER + size
    return data[HEADER:]


def ours():
    return {f.relative_to(SRC / "sleep").as_posix(): f.read_text() for f in (SRC / "sleep").rglob("*") if f.is_file()}


@built
def test_each_image_is_whole():
    loader = listed("uboot.img")
    assert "ARM U-Boot Standalone Program (uncompressed)" in loader and "4a000000" in loader.lower()
    for name in ("scp.img", "resume.img"):
        assert "Firmware (uncompressed)" in listed(name)


@built
def test_the_loader_says_which_one_it_is():
    """The start script tells the two loaders apart by this, and the system knows which set has started."""
    assert b"setenv gs_sleep %s\0" % VERSIONS["SLEEP_VERSION"].encode() in contents("uboot.img")


@built
def test_the_loader_restarts_by_itself_when_it_hangs(tmp_path):
    """The driver would switch the chip's watchdog off, long before the start script can switch it on again. Ours sets it to 16 s
    instead, and tells nobody: so nothing feeds it."""
    text = (OUT / "uboot.sym").read_text()
    places = sorted((int(a, 16), n) for a, n in re.findall(r"^(\w+) [tT] (\w+)$", text, re.M))
    begin = next(a for a, n in places if n == "sunxi_wdt_probe")
    end = next(a for a, n in places if a > begin)
    start = next(a for a, n in places if n == "sunxi_wdt_start")
    (tmp_path / "u-boot.bin").write_bytes(contents("uboot.img"))
    code = subprocess.run(["arm-linux-gnueabihf-objdump", "-D", "-b", "binary", "-m", "arm", "-M", "force-thumb", "--adjust-vma=0x4a000000",
                           "--start-address=%d" % begin, "--stop-address=%d" % end, str(tmp_path / "u-boot.bin")], capture_output=True, text=True, check=True).stdout
    assert re.search(r"\sbl?(\.w)?\s+0x%x" % start, code), code
    assert "#16000" in code or "#0x3e80" in code or "16000" in code, code
    assert "CONFIG_WATCHDOG_AUTOSTART=y" not in "\n".join(ours().values())


@built
def test_the_sizes_fit():
    assert 4096 < len(contents("scp.img")) <= ENDS_AT
    assert len(contents("resume.img")) == 0x400


@built
def test_the_start_block_is_signed_and_goes_to_the_loader():
    block = contents("resume.img")
    words = struct.unpack("<256I", block)
    assert block[4:12] == b"eGON.BT0" and words[4] == len(block)
    assert (sum(words) - words[3] + 0x5F0A6C39) & 0xFFFFFFFF == words[3]           # the chip's own start code checks this
    entry = int(re.search(r"^(\w+) \w psci_cpu_entry$", (OUT / "uboot.sym").read_text(), re.M)[1], 16)
    assert struct.pack("<I", entry) in block


@built
def test_crust_leaves_the_cards_pins_alone():
    """Its usual serial port is on the pins of the memory card."""
    config = (OUT / "crust.config").read_text()
    assert "CONFIG_SERIAL=y" not in config and "CONFIG_SOC_A33=y" in config and "CONFIG_MFD_AXP223=y" in config


def test_nothing_of_the_trial_is_left():
    text = "\n".join(ours().values())
    for note in ("RECORD_STEPS=y", "0x01f0011c", "0xc0de", "0xfa11", "0xa1000000", "0xb1000000", "setenv deep"):
        assert note not in text, note


def test_both_sides_mean_the_same_places():
    crust, loader = ours()["crust/0002-restart-when-nobody-reports.patch"], ours()["uboot/0003-r16-deep-sleep.patch"]
    assert "0x600d600d" in crust and "0xbad5eeb0" in crust and "25 * USEC_PER_SEC" in crust
    assert "0x00053e00" in loader and "0x00047c00" in loader


def test_the_authors_are_named():
    for f in ("uboot/0001-psci-1.1-definitions.patch", "uboot/0002-psci-over-scpi.patch"):
        assert "Samuel Holland <samuel@sholland.org>" in ours()[f] and "Armbian" in ours()[f]


@pytest.mark.skipif(not (OUT / "twice").exists(), reason="only after GS_TWICE=1 os/build.sh sleep")
def test_two_builds_are_the_same():
    for name in ("uboot.img", "scp.img", "resume.img"):
        assert (OUT / name).read_bytes() == (OUT / "twice" / name).read_bytes(), name


DEB = Path("/out/packages/gs-sleep_%s_all.deb" % VERSIONS["SLEEP_VERSION"])


@pytest.mark.skipif(not DEB.exists(), reason="not built yet: run os/build.sh sleep")
def test_the_package_holds_the_set(tmp_path):
    subprocess.run(["dpkg-deb", "-R", str(DEB), str(tmp_path / "p")], check=True)
    files = tmp_path / "p/usr/lib/gs-sleep"
    assert sorted(f.name for f in files.iterdir()) == ["release", "resume.img", "scp.img", "uboot.img"]
    for name in ("uboot.img", "scp.img", "resume.img"):
        assert (files / name).read_bytes() == (OUT / name).read_bytes()
    assert (files / "release").read_text().strip() == VERSIONS["SLEEP_VERSION"]
    assert "Crust" in (tmp_path / "p/usr/share/doc/gs-sleep/copyright").read_text()
    # gs-base has the program that puts it on the card, and may come later in the same update
    assert "[ ! -x /usr/sbin/gs-sleep-install ] ||" in (tmp_path / "p/DEBIAN/postinst").read_text()
