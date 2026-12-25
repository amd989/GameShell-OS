"""The finished card image, read from the outside."""
import os
import re
from pathlib import Path
import pytest
from conftest import RELEASE, SRC, run
from gsgames import standalone
from gsgames.systems import ENTRIES

IMG = Path("/work/os/img/gameshell-os.img")
BUILT = IMG.with_name("release").read_text().strip() if IMG.with_name("release").exists() else None
pytestmark = pytest.mark.skipif(BUILT != RELEASE, reason="no image of kernel %s (there is: %s): run os/build.sh image" % (RELEASE, BUILT))
MIB = 1 << 20


@pytest.fixture(scope="session")
def root(tmp_path_factory):
    """Part 2 on its own, for debugfs."""
    p = tmp_path_factory.mktemp("image") / "root.img"
    run("dd", "if=%s" % IMG, "of=%s" % p, "bs=1M", "skip=257", "conv=sparse")
    return p


def debugfs(root, cmd):
    return run("debugfs", "-R", cmd, root)


def cat(root, path):
    return debugfs(root, "cat " + path)


def ls(root, path):
    return [l.split("/")[5] for l in debugfs(root, "ls -p " + path).splitlines() if l.count("/") > 5]


def fat(*args):
    return run("mdir", "-b", "-i", "%s@@1M" % IMG, *args)


def test_parts():
    d = run("sfdisk", "-d", IMG)
    p = re.findall(r"start= *(\d+), size= *(\d+), type=(\w+)", d)
    assert p == [("2048", "524288", "c"), ("526336", "8388608", "83")] and "label-id: 0x4753364b" in d


def test_bootloader_is_in_place():
    with open(IMG, "rb") as f:
        f.seek(8192 + 4)
        assert f.read(8) == b"eGON.BT0"


def test_first_part_is_ready_to_start():
    names = fat("-/", "::/").split()
    for f in ("boot.scr", "gs.txt", "README.txt", "kernel/new/zImage", "kernel/new/lcd.dtb", "kernel/new/release",
              "sleep/uboot.img", "sleep/scp.img", "sleep/resume.img", "sleep/release"):
        assert "::/" + f in names
    assert run("mtype", "-i", "%s@@1M" % IMG, "::/kernel/new/release").strip() == RELEASE


def test_boot_script_is_the_packaged_one(root):
    on_card = run("mtype", "-i", "%s@@1M" % IMG, "::/boot.scr", errors="replace")
    assert on_card == run("debugfs", "-R", "cat /usr/lib/gs-kernel/boot.scr", root, errors="replace") and "gs.video" in on_card
    assert on_card.endswith((SRC / "uboot/boot.cmd").read_text()), "older than os/uboot/boot.cmd: run os/build.sh uboot, then packages and image"


def test_no_password_anywhere(root):
    accounts = [l.split(":") for l in cat(root, "/etc/shadow").splitlines()]
    assert any(a[0] == "cpi" for a in accounts)
    assert [a[0] for a in accounts if a[1] not in ("*", "!", "!*", "!!")] == []


def test_no_host_keys_shipped(root):
    assert [f for f in ls(root, "/etc/ssh") if f.startswith("ssh_host")] == []


def test_ssh_is_off_by_default(root):
    for d in ("multi-user.target.wants", "sockets.target.wants"):
        assert [f for f in ls(root, "/etc/systemd/system/" + d) if f.startswith("ssh")] == []
    assert "PasswordAuthentication no" in cat(root, "/etc/ssh/sshd_config.d/gameshell.conf")


def test_our_services_are_on(root):
    on = ls(root, "/etc/systemd/system/multi-user.target.wants")
    for u in ("gs-card", "gs-setup", "gs-boot-ok", "gs-sound", "gs-helper", "gs-usb-network", "gs-warm", "NetworkManager"):
        assert u + ".service" in on


def test_bluetooth_gets_its_address_before_it_starts(root):
    assert "gs-bluetooth.service" in ls(root, "/etc/systemd/system/bluetooth.service.wants")


def test_root_is_at_most_70_percent_full(root):
    s = debugfs(root, "stats -h")
    total, free = (int(re.search(w + r": +(\d+)", s).group(1)) for w in ("Block count", "Free blocks"))
    assert 1 - free / total <= 0.70


def test_wifi_settings_for_both_modules(root):
    updates = ls(root, "/usr/lib/firmware/updates/brcm")
    for chip in ("43430a0", "43430"):
        assert "brcmfmac%s-sdio.clockwork,clockworkpi-cpi3.txt" % chip in updates
    assert "brcmfmac43430-sdio.AP6212.txt" in ls(root, "/usr/lib/firmware/brcm")


def test_wifi_rules_use_upstream_signature(root):
    for f in ("regulatory.db", "regulatory.db.p7s"):
        assert f + "-upstream" in debugfs(root, "stat /etc/alternatives/" + f)


def test_every_part_can_be_repaired_after_a_power_cut(root):
    sbin = ls(root, "/usr/sbin")
    for tool in ("fsck.vfat", "fsck.ext4", "fsck.exfat"):
        assert tool in sbin


def test_modules_match_the_kernel(root):
    assert RELEASE in ls(root, "/usr/lib/modules")
    assert "modules.dep" in ls(root, "/usr/lib/modules/" + RELEASE)


def test_all_emulators_are_there(root):
    cores = ls(root, "/usr/lib/arm-linux-gnueabihf/libretro")
    for what in {w for e in ENTRIES for w in (e.run, *e.run_for.values())}:
        kind, name = what.split(":")
        if kind == "core":
            assert name + "_libretro.so" in cores
        else:
            folder, _, program = ("/usr/lib/gameshell/" + standalone.WHERE[name]).rpartition("/")
            assert program in ls(root, folder)
    assert "retroarch" in ls(root, "/usr/bin")


def test_the_programs_of_home_are_there(root):
    """Stage 4b: gs-apps brings Debian's programs and ours."""
    assert "chocolate-doom" in ls(root, "/usr/games") and {"love", "love-11.5"} <= set(ls(root, "/usr/bin"))
    assert "freedm.wad" in ls(root, "/usr/share/games/doom")
    assert {"cage", "cog"} <= set(ls(root, "/usr/bin"))
    assert "2048_libretro.so" in ls(root, "/usr/lib/arm-linux-gnueabihf/libretro")


def test_every_shipped_row_of_home_finds_its_program(root):
    """Each .app entry that needs nothing from the player starts a program that is on the card."""
    from gsgames import apps
    for row in apps.APPS.values():
        if row.needs:
            continue
        if row.core:
            assert row.core + "_libretro.so" in ls(root, "/usr/lib/arm-linux-gnueabihf/libretro"), row.id
            continue
        program = row.run[0]
        where = [program.rsplit("/", 1)] if program.startswith("/") else [("/usr/bin", program), ("/usr/games", program)]
        assert any(name in ls(root, folder) for folder, name in where), row.id
    assert "gs-cavestory" in ls(root, "/usr/bin")


def test_our_emulators_can_be_brought_back(root):
    """Their packages have no public address yet."""
    there = [n for n in ls(root, "/var/lib/gameshell/packages") if n.endswith(".deb")]
    assert len(there) == 13 and all(n.startswith("gs-emu-") for n in there)


def test_launcher_starts_by_itself_and_nothing_else_wants_the_screen(root):
    early, on = ls(root, "/etc/systemd/system/sysinit.target.wants"), ls(root, "/etc/systemd/system/multi-user.target.wants")
    assert "gs-launcher.service" in early and "gs-test.service" not in on + early and "gs-list.service" not in on + early


def test_one_font_for_japanese_chinese_and_korean(root):
    assert set(ls(root, "/usr/share/fonts/opentype/noto")) - {".", ".."} == {"NotoSansCJK-Regular.ttc"}


def test_one_sound_server_for_cpi(root):
    """Stage 4a: PipeWire for everything, as cpi from the start; no PulseAudio beside it."""
    assert {"pipewire", "wireplumber", "mpd"} <= set(ls(root, "/usr/bin")) and "pulseaudio" not in ls(root, "/usr/bin")
    assert "type pipewire" in cat(root, "/etc/asound.conf")
    assert "cpi" in ls(root, "/var/lib/systemd/linger")
    assert {"pipewire.service", "mpd.service"} <= set(ls(root, "/etc/systemd/user/default.target.wants")) and "pipewire.socket" in ls(root, "/etc/systemd/user/sockets.target.wants")
    assert "filter-chain.service" not in ls(root, "/etc/systemd/user/default.target.wants")


def test_tinycloud_is_off_on_a_new_card(root):
    """Nothing listens for passwords, Windows or AirPlay until the player switches it on."""
    on = ls(root, "/etc/systemd/system/multi-user.target.wants")
    assert not {"smbd.service", "nmbd.service", "gs-samba.service", "shairport-sync.service", "avahi-daemon.service", "mpd.service"} & set(on)
    assert "00-tinycloud.conf" not in ls(root, "/etc/ssh/sshd_config.d")
    assert "/dev/null" in debugfs(root, "stat /etc/systemd/system/smbd.service") or "smbd.service" in ls(root, "/etc/systemd/system")


def test_licenses_and_our_changes_are_on_the_card(root):
    for name, patched in (("gearsystem", True), ("fuse", False)):
        there = ls(root, "/usr/share/doc/gs-emu-" + name)
        assert "copyright" in there and ("patches" in there) == patched
    assert [f for f in ls(root, "/usr/share/doc/gs-emu-gearsystem/patches") if f.endswith(".patch")]


def test_the_release_package_and_its_key_are_there(root):
    for f in ("/usr/share/keyrings/gameshell.gpg", "/usr/share/gameshell/build"):
        assert "Type: regular" in debugfs(root, "stat %s" % f), f


def test_old_bios_path_is_a_link(root):
    assert "/data/bios" in debugfs(root, "stat /home/cpi/apps/emulators/bios")


def test_no_roms_or_bios():
    """Everywhere on the card: the folder the system part was made from, and the first part."""
    names = [os.path.join(d, f) for d, _, files in os.walk("/work/os/rootfs") for f in files] + fat("-/", "::/").split()
    assert len(names) > 10000
    bad = re.compile(r"\.(nes|sfc|smc|gb|gbc|gba|z64|n64|v64|gen|smd|32x|gg|col|lnx|cue|iso|pbp|chd|adf|wad|rom)$|/(scph\d+|[a-z_]*bios[^/]*\.bin|neogeo|kick\d+)", re.I)
    allowed = ("/usr/share/gameshell/gpsp/open_gba_bios.bin",       # a free replacement, GPL-2.0
               "/usr/share/games/doom/freedm.wad")                  # FreeDM, a free game of Home (BSD-3-Clause)
    assert [n for n in names if bad.search(n) and not n.endswith(allowed)] == []


def test_our_dpkg_settings_are_in_place_as_soon_as_they_are_unpacked(root):
    """Not a settings file: one waits as .dpkg-new until gs-base is set up, and gs-base waits for love, which needs it."""
    assert "/etc/dpkg/dpkg.cfg.d/gameshell" not in cat(root, "/var/lib/dpkg/info/gs-base.conffiles")
    assert "path-include=/usr/share/man/man6" in cat(root, "/etc/dpkg/dpkg.cfg.d/gameshell")


def test_no_extra_is_on_the_card(root):
    """They are added from Settings > Extras, by who wants them."""
    assert "Package: gs-extra-" not in cat(root, "/var/lib/dpkg/status")
    assert "extras" not in ls(root, "/usr/share/gameshell")
