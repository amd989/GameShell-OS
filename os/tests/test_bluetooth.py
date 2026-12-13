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
