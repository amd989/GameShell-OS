import struct

import pytest

from gsbase import bluetooth as bt

WIFI = "08:e9:f6:00:00:10"
OWN = "08:e9:f6:00:00:11"
NOT_READY = (bt.INVALID_INDEX, b"")


def info(address):
    return 0, bytes.fromhex(address.replace(":", ""))[::-1] + bytes(274)


class Chip:
    """Answers like the kernel's management socket does."""
    def __init__(self, address, busy=0, status=0):
        self.address, self.busy, self.status, self.sent = address, busy, status, []

    def __call__(self, opcode, data=b""):
        if self.busy:
            self.busy -= 1
            return NOT_READY
        if opcode == bt.READ_INFO:
            return info(self.address) if self.address else NOT_READY
        assert opcode == bt.SET_ADDRESS
        self.sent.append(data)
        return self.status, b""


def give(chip, wifi=lambda: WIFI):
    return bt.give_address(chip, wifi, sleep=lambda s: None)


def test_the_address_is_the_one_after_the_wifi_address():
    assert bt.own_address(WIFI) == OWN


def test_the_address_stays_within_the_makers_range():
    assert bt.own_address("08:e9:f6:ff:ff:ff") == "08:e9:f6:00:00:00"


@pytest.mark.parametrize("placeholder", ["AA:AA:AA:AA:AA:AA", "43:43:A0:12:1F:AC"])
def test_a_placeholder_is_replaced(placeholder):
    chip = Chip(placeholder)
    assert give(chip) == OWN
    assert chip.sent == [bytes.fromhex("110000f6e908")]


def test_a_real_address_is_left_alone():
    chip = Chip("08:E9:F6:12:34:56")
    assert give(chip) == "08:e9:f6:12:34:56"
    assert chip.sent == []


def test_it_waits_for_the_chip_to_be_ready():
    chip = Chip("AA:AA:AA:AA:AA:AA", busy=7)
    assert give(chip) == OWN
    assert len(chip.sent) == 1


def test_a_chip_the_kernel_holds_back_for_its_placeholder_gets_one_too():
    """With its patch file the kernel sees the placeholder itself, and hides the chip until it has an address."""
    chip = Chip(None)
    assert give(chip) == OWN


def test_it_waits_for_wifi():
    answers = iter([None, None, WIFI])
    chip = Chip("AA:AA:AA:AA:AA:AA")
    assert give(chip, lambda: next(answers)) == OWN


def test_without_wifi_nothing_is_changed():
    chip = Chip("AA:AA:AA:AA:AA:AA")
    assert give(chip, lambda: None) is None
    assert chip.sent == []


def test_a_refusal_is_not_reported_as_done():
    assert give(Chip("AA:AA:AA:AA:AA:AA", status=0x0b)) is None


def test_the_answer_is_picked_out_of_other_events():
    done = struct.pack("<HHHHB", 1, 0, 5, bt.READ_INFO, 0) + b"xy"
    refused = struct.pack("<HHHHB", 2, 0, 3, bt.READ_INFO, 0x11)
    other_event = struct.pack("<HHH", 6, 0, 4) + bytes(4)
    other_command = struct.pack("<HHHHB", 1, 0, 3, bt.SET_ADDRESS, 0)
    assert bt.answer(done, bt.READ_INFO) == (0, b"xy")
    assert bt.answer(refused, bt.READ_INFO) == (0x11, b"")
    assert bt.answer(other_event, bt.READ_INFO) is None
    assert bt.answer(other_command, bt.READ_INFO) is None


def test_wifi_address_is_the_chips_own_not_the_random_one_used_while_scanning(tmp_path):
    phy = tmp_path / "sys/class/ieee80211/phy0"
    phy.mkdir(parents=True)
    (phy / "macaddress").write_text(WIFI + "\n")
    net = tmp_path / "sys/class/net/wlan0"
    net.mkdir(parents=True)
    (net / "address").write_text("02:11:22:33:44:55\n")
    assert bt.wifi_address(tmp_path) == WIFI


def test_no_wifi_chip(tmp_path):
    assert bt.wifi_address(tmp_path) is None


# ---- a patch file for the chip, brought by the user: we have no right to ship one

def patch(text=b"BCM43438A1 26MHz AP6212A1_CL1", end=b"\x4e\xfc\x04\xff\xff\xff\xff"):
    return b"\x4c\xfc" + bytes([len(text)]) + text + end


@pytest.fixture
def card(tmp_path):
    (tmp_path / "boot").mkdir()
    return tmp_path / "boot"


@pytest.mark.parametrize("name, wanted", [
    ("bcm43438a1.hcd", "BCM43430A1.hcd"),       # as it is called on a 0.5 card, and the name the kernel asks for
    ("BCM43438A1.HCD", "BCM43430A1.hcd"),
    ("bcm43438a0.hcd", "BCM4343A0.hcd"),        # older GameShells
])
def test_patch_file_from_the_card_is_put_where_the_kernel_looks(card, tmp_path, name, wanted):
    (card / name).write_bytes(patch())
    assert bt.use_patches(card, tmp_path / "fw")
    assert [f.name for f in (tmp_path / "fw").iterdir()] == [wanted]
    assert (tmp_path / "fw" / wanted).read_bytes() == patch()


def test_same_patch_file_again_changes_nothing(card, tmp_path):
    (card / "bcm43438a1.hcd").write_bytes(patch())
    bt.use_patches(card, tmp_path / "fw")
    assert not bt.use_patches(card, tmp_path / "fw")


def test_half_written_copy_is_replaced(card, tmp_path):
    (card / "bcm43438a1.hcd").write_bytes(patch())
    bt.use_patches(card, tmp_path / "fw")
    (tmp_path / "fw/BCM43430A1.hcd").write_bytes(patch()[:9])       # power cut
    assert bt.use_patches(card, tmp_path / "fw")
    assert (tmp_path / "fw/BCM43430A1.hcd").read_bytes() == patch()


def test_taking_the_file_off_the_card_undoes_it(card, tmp_path):
    (card / "bcm43438a1.hcd").write_bytes(patch())
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw/brcmfmac43430-sdio.txt").write_text("not ours to touch")
    bt.use_patches(card, tmp_path / "fw")
    (card / "bcm43438a1.hcd").unlink()
    assert bt.use_patches(card, tmp_path / "fw")
    assert [f.name for f in (tmp_path / "fw").iterdir()] == ["brcmfmac43430-sdio.txt"]


@pytest.mark.parametrize("raw", [
    b"", b"<html>not found</html>", patch()[:-1], patch() + b"\0",
    patch(end=b""),                                                 # no command that starts it
    patch(b"BCM43430A1 37.4MHz Raspberry Pi 3"),                    # another crystal: the chip would stop answering
])
def test_wrong_file_is_refused(card, tmp_path, raw):
    (card / "bcm43438a1.hcd").write_bytes(raw)
    assert not bt.use_patches(card, tmp_path / "fw")
    assert not list(tmp_path.glob("fw/*"))


def test_unreadable_file_is_no_patch(card, tmp_path):
    (card / "bcm43438a1.hcd").mkdir()
    assert not bt.use_patches(card, tmp_path / "fw")


def test_chip_is_started_anew(tmp_path):
    d = tmp_path / "bus/serial/drivers/hci_uart_bcm"
    d.mkdir(parents=True)
    (d / "serial0-0").mkdir()
    bt.restart_chip(tmp_path, sleep=lambda s: None)
    assert (d / "unbind").read_text() == (d / "bind").read_text() == "serial0-0"


def test_chip_that_was_not_found_yet_is_left_alone(tmp_path):
    bt.restart_chip(tmp_path, sleep=lambda s: None)
    assert not list(tmp_path.iterdir())
