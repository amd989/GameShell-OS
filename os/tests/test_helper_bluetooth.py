"""Bluetooth devices, against a pretend BlueZ on a real bus."""
import asyncio

import pytest

from pretend_bluez import HEADSET, N, Bluez, path_of
from pretend_bus import on_a_bus, settled
from gshelper.bluetooth import Bluetooth
from gshelper.bus import Mirror
from gshelper.server import Refused

PAD, HEAD, OTHER = "AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02", "AA:BB:CC:00:00:03"


def bluez(**options):
    def part(bus):
        b = Bluetooth(Mirror(bus, N, "/"), patience=2.0)
        b.told = []
        b.tell = b.told.append
        return b

    class Here(Bluez):
        def __init__(self):
            super().__init__(**options)
    return on_a_bus(Here, part)


async def ready(bz, b, *addresses):
    bz.helper = b.mirror.bus.bus.unique_name
    await settled(lambda: len(b.mirror.of("Device1")) == len(bz.devices))


def asks(b):
    return [e for e in b.told if e["event"] == "bluetooth-ask"]


# ---- the list
@bluez()
async def test_list(bz, b):
    bz.device(PAD, "Pad"), bz.device(HEAD, "Headset", [HEADSET], icon="audio-headset", paired=True), bz.device(OTHER, "")
    bz.device("AA:BB:CC:00:00:04", "a\nb")._connected(True)
    await ready(bz, b)
    d = (await b.list())["devices"]
    assert [(x["name"], x["paired"], x["connected"], x["sound"]) for x in d] == [("a�b", False, True, False), ("Headset", True, False, True), ("Pad", False, False, False)]


@bluez(chip=False)
async def test_no_chip(bz, b):
    for f in (b.list, lambda: b.scan(True), lambda: b.connect(PAD)):
        with pytest.raises(Refused, match="No Bluetooth was found"):
            await f()


@bluez()
async def test_airplane_mode_and_switched_off(bz, b):
    bz.adapter.power = "off-blocked"
    bz.adapter.emit_properties_changed({"PowerState": "off-blocked", "Powered": False})
    await settled(lambda: not b.mirror.get("/org/bluez/hci0", "Adapter1")["Powered"])
    with pytest.raises(Refused, match="Airplane Mode is on"):
        await b.list()
    bz.adapter.power = "off"
    bz.adapter.emit_properties_changed({"PowerState": "off"})
    await settled(lambda: b.mirror.get("/org/bluez/hci0", "Adapter1")["PowerState"] == "off")
    await b.list()                                  # only off: then on
    assert bz.asked == ["power True"]


# ---- scanning
@bluez()
async def test_scanning_ends_when_asked_or_after_a_minute(bz, b):
    bz.around = [{"address": PAD}]
    assert await b.scan(True) is True and (await b.list())["scanning"]
    await settled(lambda: len(b.mirror.of("Device1")) == 1)
    assert await b.scan(True) is True               # again: still one
    assert await b.scan(False) is False and not bz.adapter.discovering
    assert await b.scan(False) is False
    b.minute = 0.05
    await b.scan(True)
    await settled(lambda: not bz.adapter.discovering)


@bluez()
async def test_scanning_ends_when_the_launcher_is_gone(bz, b):
    await b.scan(True)
    b.alone()
    await settled(lambda: not bz.adapter.discovering)


@bluez()
async def test_changes_are_told_to_whoever_looked(bz, b):
    b.news.pause = 0.02
    await b.list()
    bz.device(PAD), bz.device(HEAD)
    await settled(lambda: b.told == [{"event": "bluetooth"}])


# ---- pairing
@bluez()
async def test_new_device(bz, b):
    bz.around = [{"address": PAD}]
    await b.scan(True)
    await settled(lambda: b.mirror.of("Device1"))
    bz.helper = b.mirror.bus.bus.unique_name
    assert await b.connect(PAD) == "ok"
    d = bz.device(PAD)
    assert d.paired and d.trusted and d.connected and bz.asked == ["pair", "connect"]
    assert bz.agent is None and not bz.adapter.pairable and bz.capability == "KeyboardDisplay"


@bluez()
async def test_a_paired_device_is_connected_not_paired_again(bz, b):
    bz.device(PAD, paired=True)
    await ready(bz, b)
    assert await b.connect(PAD) == "ok" and bz.asked == ["connect"] and bz.device(PAD).paired


QUESTIONS = {
    "show a number": (("DisplayPasskey", "uq", 1234, 0), {"kind": "show", "code": "001234"}, None, None),
    "show a word": (("DisplayPinCode", "s", "0417"), {"kind": "show", "code": "0417"}, None, None),
    "confirm": (("RequestConfirmation", "u", 42), {"kind": "confirm", "code": "000042"}, "yes", None),
    "type a word": (("RequestPinCode",), {"kind": "enter", "code": ""}, "1234", "1234"),
    "type a number": (("RequestPasskey",), {"kind": "enter", "code": ""}, "0099", 99),
}


@pytest.mark.parametrize("which", QUESTIONS)
@bluez()
async def test_codes(bz, b, which):
    question, shown, answer, reply = QUESTIONS[which]
    bz.device(PAD, asks=[question])
    await ready(bz, b)
    going = asyncio.create_task(b.connect(PAD))
    await settled(lambda: asks(b))
    assert asks(b) == [{"event": "bluetooth-ask", "name": "Pad", **shown}]
    if answer:
        b.answer(answer)
    assert await going == "ok" and bz.answers == [reply]


@bluez()
async def test_the_same_code_is_shown_once(bz, b):
    """A keyboard reports every letter that was typed."""
    bz.device(PAD, asks=[("DisplayPasskey", "uq", 1234, n) for n in range(4)])
    await ready(bz, b)
    assert await b.connect(PAD) == "ok" and len(asks(b)) == 1


@pytest.mark.parametrize("question, answer", [(("RequestConfirmation", "u", 42), "no"), (("RequestPasskey",), "word"), (("RequestPasskey",), ""), (("RequestPinCode",), "x" * 17)])
@bluez()
async def test_a_code_that_is_refused(bz, b, question, answer):
    bz.device(PAD, asks=[question])
    await ready(bz, b)
    going = asyncio.create_task(b.connect(PAD))
    await settled(lambda: asks(b))
    b.answer(answer)
    assert await going == "refused" and bz.agent is None and not bz.device(PAD).paired


@bluez()
async def test_a_new_device_asking_by_itself_is_refused(bz, b):
    """Only what the player chose may pair."""
    bz.device(PAD, asks=[("RequestConfirmation", "u", 42)]), bz.device(OTHER)
    await ready(bz, b)
    going = asyncio.create_task(b.connect(PAD))
    await settled(lambda: asks(b))
    for question in (("RequestAuthorization",), ("RequestConfirmation", "u", 7), ("AuthorizeService", "s", "x"), ("RequestPinCode",), ("DisplayPinCode", "s", "1")):
        with pytest.raises(Exception):
            await bz.ask(*question, device=OTHER)
    assert len(asks(b)) == 1 and set(bz.answers) == {"org.bluez.Error.Rejected"}
    await bz.ask("RequestAuthorization", device=PAD)
    b.answer("yes")
    assert await going == "ok"


@pytest.mark.parametrize("error, why", [(("AuthenticationTimeout", ""), "timeout"), (("AuthenticationRejected", ""), "refused"), (("AuthenticationFailed", ""), "refused"),
                                        (("ConnectionAttemptFailed", "Page Timeout"), "gone"), (("Failed", "?"), "other"), (("AlreadyExists", ""), "ok")])
@bluez()
async def test_why_pairing_failed(bz, b, error, why):
    bz.device(PAD).refuses = error
    await ready(bz, b)
    assert await b.connect(PAD) == why and bz.agent is None and not bz.adapter.pairable


@pytest.mark.parametrize("address, error, why", [(HEAD, ("Failed", "br-connection-profile-unavailable"), "sound"), (HEAD, ("NotAvailable", "br-connection-profile-unavailable"), "sound"),
                                                 (PAD, ("NotAvailable", "br-connection-profile-unavailable"), "useless"), (PAD, ("Failed", "br-connection-page-timeout"), "gone"),
                                                 (PAD, ("Failed", "le-connection-abort-by-local"), "gone"), (PAD, ("Failed", "br-connection-key-missing"), "other"),
                                                 (PAD, ("AlreadyConnected", ""), "ok")])
@bluez()
async def test_why_connecting_failed(bz, b, address, error, why):
    bz.device(PAD, paired=True), bz.device(HEAD, "Headset", [HEADSET], paired=True)
    bz.device(address).connect_error = error
    await ready(bz, b)
    assert await b.connect(address) == why


@bluez()
async def test_cancel(bz, b):
    bz.device(PAD, asks=[("RequestConfirmation", "u", 42)])
    await ready(bz, b)
    for stop in (b.cancel, lambda: asyncio.sleep(0, b.alone())):
        going = asyncio.create_task(b.connect(PAD))
        n = len(asks(b))
        await settled(lambda: len(asks(b)) > n)
        await stop()
        assert await going == "cancelled"
        await settled(lambda: bz.agent is None and not bz.adapter.pairable)
        assert bz.asked[-1] == "cancel"
    await b.cancel()


@bluez()
async def test_nobody_answers(bz, b):
    bz.device(PAD, asks=[("RequestConfirmation", "u", 42)])
    b.patience = 0.1
    await ready(bz, b)
    assert await b.connect(PAD) == "timeout" and bz.agent is None


@bluez()
async def test_device_that_is_not_there(bz, b):
    assert await b.connect(PAD) == "gone"
    with pytest.raises(Refused):
        b.info(PAD)


# ---- one device
@bluez()
async def test_disconnect_forget_info(bz, b):
    bz.device(PAD, paired=True)._connected(True)
    await ready(bz, b)
    assert b.info(PAD) == {"address": PAD, "name": "Pad", "paired": True, "connected": True, "sound": False, "icon": "input-gaming", "battery": None}
    await b.disconnect(PAD)
    assert not bz.device(PAD).connected
    await b.forget(PAD)
    assert path_of(PAD) not in bz.devices


@bluez()
async def test_a_headset_connects_and_plays(bz, b):
    """PipeWire takes its sound, so connecting simply works."""
    bz.device(HEAD, "Headset", [HEADSET], paired=True)
    await ready(bz, b)
    assert await b.connect(HEAD) == "ok" and bz.device(HEAD).connected
